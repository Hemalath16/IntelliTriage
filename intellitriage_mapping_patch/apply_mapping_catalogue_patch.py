from pathlib import Path
from datetime import datetime
import shutil
import sys

SCRIPT_DIR = Path(__file__).resolve().parent
ROOT = next(
    (
        parent for parent in (SCRIPT_DIR, *SCRIPT_DIR.parents)
        if (parent / "src" / "backend" / "routes" / "clinical_mapping_approval.py").is_file()
        and (parent / "src" / "frontend" / "src" / "pages" / "DoctorClinicalMappingApproval.jsx").is_file()
    ),
    None,
)
if ROOT is None:
    raise RuntimeError("Could not locate IntelliTriage repository root. Extract this ZIP inside the repository.")
BACKEND_FILE = ROOT / "src" / "backend" / "routes" / "clinical_mapping_approval.py"
FRONTEND_FILE = ROOT / "src" / "frontend" / "src" / "pages" / "DoctorClinicalMappingApproval.jsx"

ENDPOINT_MARKER = '@clinical_mapping_approval_bp.post("/api/doctor/clinical-routes")'
ENDPOINT = '''@clinical_mapping_approval_bp.get("/api/doctor/clinical-mapping-candidates")
def list_clinical_mapping_candidates():
    """Return model-supported disease labels to an approved doctor for review.

    Catalogue labels are candidates only. This endpoint does not approve a
    speciality mapping; approval still requires the separate doctor-reviewed
    clinical source workflow below.
    """
    user, client, doctor_speciality, failure = _doctor_context()
    if failure:
        return failure

    try:
        candidate_result = (
            client.table("ml_disease_candidate_catalogue")
            .select(
                "presentation_key, display_name, source_label, dataset_name, "
                "model_version, is_supported_by_model, review_status"
            )
            .eq("is_supported_by_model", True)
            .order("display_name")
            .limit(250)
            .execute()
        )
        candidates = candidate_result.data or []
        keys = [
            str(row.get("presentation_key") or "").strip().lower()
            for row in candidates
            if row.get("presentation_key")
        ]

        approved_keys = set()
        if keys:
            route_result = (
                client.table("clinical_specialty_routes")
                .select("presentation_key")
                .in_("presentation_key", keys)
                .eq("approval_status", "APPROVED")
                .eq("is_active", True)
                .execute()
            )
            approved_keys = {
                str(row.get("presentation_key") or "").strip().lower()
                for row in (route_result.data or [])
            }

        for candidate in candidates:
            key = str(candidate.get("presentation_key") or "").strip().lower()
            candidate["has_active_approved_mapping"] = key in approved_keys

        return jsonify({
            "candidates": candidates,
            "total": len(candidates),
            "already_mapped_count": len(approved_keys),
            "doctor_speciality": doctor_speciality,
            "note": (
                "Model-supported labels are candidates only. Each new clinical "
                "speciality mapping requires an approved doctor to review and "
                "cite an appropriate clinical source."
            ),
        }), 200
    except Exception as exc:
        print("CLINICAL MAPPING CANDIDATE LIST ERROR:", repr(exc))
        return jsonify({"error": "Unable to retrieve model-supported mapping candidates"}), 500


'''

REPLACEMENTS = [
    (
        '''  const [routes, setRoutes] = useState([]);\n  const [presentationLabel, setPresentationLabel] = useState("");''',
        '''  const [routes, setRoutes] = useState([]);\n  const [candidates, setCandidates] = useState([]);\n  const [selectedCandidateKey, setSelectedCandidateKey] = useState("");\n  const [presentationLabel, setPresentationLabel] = useState("");''',
        "add candidate state",
    ),
    (
        '''  const presentationKey = useMemo(\n    () => slugifyPresentation(presentationLabel),\n    [presentationLabel]\n  );''',
        '''  const presentationKey = selectedCandidateKey;''',
        "use the exact catalogue key",
    ),
    (
        '''      const [meResult, routeResult] = await Promise.all([\n        apiRequest("/api/auth/me", { accessToken: token }),\n        apiRequest("/api/nurse/clinical-routes", { accessToken: token }),\n      ]);''',
        '''      const [meResult, routeResult, candidateResult] = await Promise.all([\n        apiRequest("/api/auth/me", { accessToken: token }),\n        apiRequest("/api/nurse/clinical-routes", { accessToken: token }),\n        apiRequest("/api/doctor/clinical-mapping-candidates", { accessToken: token }),\n      ]);''',
        "load candidates with doctor profile and routes",
    ),
    (
        '''      setProfile(staff);\n      setRoutes(Array.isArray(routeResult?.routes) ? routeResult.routes : []);''',
        '''      setProfile(staff);\n      setRoutes(Array.isArray(routeResult?.routes) ? routeResult.routes : []);\n      setCandidates(Array.isArray(candidateResult?.candidates) ? candidateResult.candidates : []);''',
        "store candidate list",
    ),
    (
        '''      setMessage(response?.message || "Clinical routing mapping approved and saved.");\n      setPresentationLabel("");''',
        '''      setMessage(response?.message || "Clinical routing mapping approved and saved.");\n      setSelectedCandidateKey("");\n      setPresentationLabel("");''',
        "clear selected catalogue label after approval",
    ),
    (
        '''            <label className="doctor-mapping-wide">\n              Exact condition / clinical presentation label\n              <input\n                value={presentationLabel}\n                onChange={(event) => setPresentationLabel(event.target.value)}\n                placeholder="Enter the exact label shown in the reviewed workflow"\n                maxLength={160}\n                required\n              />\n            </label>''',
        '''            <label className="doctor-mapping-wide">\n              Model-supported disease / clinical presentation\n              <select\n                value={selectedCandidateKey}\n                onChange={(event) => {\n                  const key = event.target.value;\n                  const selected = candidates.find((item) => item.presentation_key === key);\n                  setSelectedCandidateKey(key);\n                  setPresentationLabel(selected?.display_name || selected?.source_label || "");\n                }}\n                required\n                disabled={loading || candidates.length === 0}\n              >\n                <option value="">Select a disease from the model catalogue</option>\n                {candidates.map((candidate) => {\n                  const alreadyMapped = Boolean(candidate.has_active_approved_mapping);\n                  const label = candidate.display_name || candidate.source_label || candidate.presentation_key;\n                  return (\n                    <option\n                      key={candidate.presentation_key}\n                      value={candidate.presentation_key}\n                      disabled={alreadyMapped}\n                    >\n                      {label}{alreadyMapped ? " — already clinically mapped" : ""}\n                    </option>\n                  );\n                })}\n              </select>\n              <small>Choose the exact model-supported label. Existing approved mappings are disabled to prevent duplicate approvals.</small>\n              {!loading && candidates.length === 0 && (\n                <small>No supported disease labels were returned. Check that the ML disease catalogue is populated and marked is_supported_by_model=true.</small>\n              )}\n            </label>''',
        "replace free-text disease entry with catalogue selector",
    ),
    (
        '''            <label className="doctor-mapping-wide">\n              Generated presentation key\n              <input value={presentationKey} readOnly placeholder="Generated automatically" />\n              <small>This must match the key the nurse workflow requests.</small>\n            </label>''',
        '''            <label className="doctor-mapping-wide">\n              Catalogue presentation key\n              <input value={presentationKey} readOnly placeholder="Select a disease above" />\n              <small>This exact key is sent to the nurse routing API; it is not regenerated from the display label.</small>\n            </label>''',
        "show exact catalogue key",
    ),
]


def read_text(path: Path) -> str:
    if not path.is_file():
        raise FileNotFoundError(f"Required file not found: {path}")
    return path.read_text(encoding="utf-8")


def replace_once(source: str, old: str, new: str, label: str) -> str:
    count = source.count(old)
    if count != 1:
        raise RuntimeError(f"Cannot safely apply '{label}': expected one exact match, found {count}.")
    return source.replace(old, new, 1)


def main() -> int:
    backend = read_text(BACKEND_FILE)
    frontend = read_text(FRONTEND_FILE)

    if "/api/doctor/clinical-mapping-candidates" in backend:
        print("Backend candidate endpoint already exists; no changes made.")
        return 0
    if "const [selectedCandidateKey, setSelectedCandidateKey]" in frontend:
        print("Frontend catalogue selector already exists; no changes made.")
        return 0

    if backend.count(ENDPOINT_MARKER) != 1:
        raise RuntimeError("Could not find the expected clinical mapping approval route insertion point exactly once.")
    patched_backend = backend.replace(ENDPOINT_MARKER, ENDPOINT + ENDPOINT_MARKER, 1)

    patched_frontend = frontend
    for old, new, label in REPLACEMENTS:
        patched_frontend = replace_once(patched_frontend, old, new, label)

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_dir = ROOT / ".intellitriage_backups" / f"mapping_catalogue_{stamp}"
    backup_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(BACKEND_FILE, backup_dir / BACKEND_FILE.name)
    shutil.copy2(FRONTEND_FILE, backup_dir / FRONTEND_FILE.name)

    BACKEND_FILE.write_text(patched_backend, encoding="utf-8", newline="\n")
    FRONTEND_FILE.write_text(patched_frontend, encoding="utf-8", newline="\n")

    print("MAPPING CATALOGUE PATCH APPLIED")
    print(f"Backend:  {BACKEND_FILE.relative_to(ROOT)}")
    print(f"Frontend: {FRONTEND_FILE.relative_to(ROOT)}")
    print(f"Backups:  {backup_dir.relative_to(ROOT)}")
    print("Added the doctor-authorized read-only catalogue endpoint and exact disease dropdown.")
    print("No mappings were auto-approved and no clinical speciality assignments were invented.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"PATCH NOT APPLIED: {exc}", file=sys.stderr)
        raise SystemExit(1)
