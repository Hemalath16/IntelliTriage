import { useCallback, useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  Activity,
  AlertCircle,
  ArrowLeft,
  CalendarClock,
  CheckCircle2,
  RefreshCw,
  ShieldCheck,
  Stethoscope,
  UserCheck,
} from "lucide-react";

import DashboardLayout from "./dashboards/DashboardLayout";
import { apiRequest } from "../services/api";
import "./DoctorClinicalMappingApproval.css";

const MENU = [
  { name: "Overview", icon: Activity, path: "/dashboard" },
  { name: "My Patients", icon: UserCheck, path: "/dashboard" },
  { name: "My Availability", icon: CalendarClock, path: "/doctor/availability" },
  { name: "Clinical Routing", icon: Stethoscope, path: "/doctor/clinical-mappings" },
];

// Must match the normalization used by NurseMlPredictionPanel.jsx.
function slugifyPresentation(value) {
  return String(value || "")
    .trim()
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "_")
    .replace(/^_+|_+$/g, "");
}

function formatDate(value) {
  if (!value) return "Not recorded";
  const date = new Date(value);
  return Number.isNaN(date.getTime())
    ? "Not recorded"
    : date.toLocaleString("en-IN", {
        day: "2-digit",
        month: "short",
        year: "numeric",
        hour: "2-digit",
        minute: "2-digit",
      });
}

export default function DoctorClinicalMappingApproval() {
  const navigate = useNavigate();
  const token = sessionStorage.getItem("intellitriage_access_token") || "";

  const [profile, setProfile] = useState(null);
  const [routes, setRoutes] = useState([]);
  const [candidates, setCandidates] = useState([]);
  const [selectedCandidateKey, setSelectedCandidateKey] = useState("");
  const [presentationLabel, setPresentationLabel] = useState("");
  const [department, setDepartment] = useState("");
  const [sourceReference, setSourceReference] = useState("");
  const [reviewConfirmed, setReviewConfirmed] = useState(false);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  // Academic demo mappings are deliberately isolated from clinically approved routes.
  const [demoMappings, setDemoMappings] = useState([]);
  const [demoDisplayName, setDemoDisplayName] = useState("");
  const [demoDepartment, setDemoDepartment] = useState("");
  const [demoLoading, setDemoLoading] = useState(false);
  const [demoSaving, setDemoSaving] = useState(false);
  const [demoError, setDemoError] = useState("");
  const [demoMessage, setDemoMessage] = useState("");

  const presentationKey = selectedCandidateKey;

  const demoPresentationKey = useMemo(
    () => slugifyPresentation(demoDisplayName),
    [demoDisplayName]
  );

  const loadData = useCallback(async (refresh = false) => {
    if (!token) {
      navigate("/login", { replace: true });
      return;
    }

    if (refresh) setRefreshing(true);
    else setLoading(true);
    setError("");

    try {
      const [meResult, routeResult, candidateResult] = await Promise.all([
        apiRequest("/api/auth/me", { accessToken: token }),
        apiRequest("/api/nurse/clinical-routes", { accessToken: token }),
        apiRequest("/api/doctor/clinical-mapping-candidates", { accessToken: token }),
      ]);

      const staff = meResult?.staff || null;
      if (!staff || String(staff.role || "").toLowerCase() !== "doctor") {
        throw new Error("Only an authenticated doctor can use clinical routing approval.");
      }
      if (String(staff.approval_status || "").toLowerCase() !== "approved") {
        throw new Error("An approved doctor profile is required.");
      }

      setProfile(staff);
      setRoutes(Array.isArray(routeResult?.routes) ? routeResult.routes : []);
      setCandidates(Array.isArray(candidateResult?.candidates) ? candidateResult.candidates : []);
    } catch (err) {
      setError(err.message || "Unable to load clinical routing information.");
      if ([401, 403].includes(err.status)) {
        sessionStorage.removeItem("intellitriage_access_token");
        sessionStorage.removeItem("intellitriage_refresh_token");
        sessionStorage.removeItem("intellitriage_staff");
        navigate("/login", { replace: true });
      }
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, [token, navigate]);

  useEffect(() => {
    const timerId = window.setTimeout(() => {
      void loadData();
    }, 0);
    return () => window.clearTimeout(timerId);
  }, [loadData]);
  const loadAcademicDemoMappings = useCallback(async () => {
    if (!token) return;

    setDemoLoading(true);
    setDemoError("");

    try {
      const response = await apiRequest("/api/doctor/demo-routing/mappings", {
        accessToken: token,
      });

      // Accept the common collection keys while keeping the endpoint contract unchanged.
      const rows = Array.isArray(response)
        ? response
        : Array.isArray(response?.mappings)
          ? response.mappings
          : Array.isArray(response?.demo_mappings)
            ? response.demo_mappings
            : Array.isArray(response?.academic_mappings)
              ? response.academic_mappings
              : Array.isArray(response?.items)
                ? response.items
                : [];

      setDemoMappings(rows);
    } catch (err) {
      setDemoMappings([]);
      if (err.status === 404) {
        setDemoError("The Academic Demo Mapping API is not available yet. Ask the backend developer to publish the Part 2 endpoint.");
      } else {
        setDemoError(err.message || "Unable to load academic demo mappings.");
      }
    } finally {
      setDemoLoading(false);
    }
  }, [token]);

  useEffect(() => {
    const timerId = window.setTimeout(() => {
      void loadAcademicDemoMappings();
    }, 0);
    return () => window.clearTimeout(timerId);
  }, [loadAcademicDemoMappings]);

  const submitAcademicDemoMapping = async (event) => {
    event.preventDefault();
    setDemoError("");
    setDemoMessage("");

    const displayName = demoDisplayName.trim();
    const normalizedKey = demoPresentationKey;
    const normalizedDemoDepartment = demoDepartment.trim();

    if (!mySpeciality) {
      setDemoError("Your logged-in doctor profile does not contain a specialization.");
      return;
    }
    if (!displayName || !normalizedKey) {
      setDemoError("Enter a valid academic presentation name.");
      return;
    }
    if (!normalizedDemoDepartment) {
      setDemoError("Enter the department for this academic demonstration mapping.");
      return;
    }

    setDemoSaving(true);
    try {
      const response = await apiRequest("/api/doctor/demo-routing/mappings", {
        method: "POST",
        accessToken: token,
        body: {
          presentation_key: normalizedKey,
          display_name: displayName,
          department: normalizedDemoDepartment,
        },
      });

      setDemoMessage(response?.message || "Academic demonstration mapping saved.");
      setDemoDisplayName("");
      setDemoDepartment("");
      await loadAcademicDemoMappings();
    } catch (err) {
      setDemoError(err.message || "Unable to save the academic demo mapping.");
    } finally {
      setDemoSaving(false);
    }
  };

  const submitApproval = async (event) => {
    event.preventDefault();
    setError("");
    setMessage("");

    const speciality = String(profile?.specialization || "").trim();
    if (!speciality) {
      setError("Your approved doctor profile has no recorded specialization. Ask the administrator to correct your staff profile.");
      return;
    }
    if (!presentationLabel.trim() || !presentationKey) {
      setError("Enter the exact condition/presentation label that needs a reviewed routing mapping.");
      return;
    }
    if (!department.trim()) {
      setError("Enter the department confirmed by the reviewed clinical protocol.");
      return;
    }
    if (!sourceReference.trim()) {
      setError("Enter the real clinical protocol name, version and relevant section or URL.");
      return;
    }
    if (!reviewConfirmed) {
      setError("Confirm that you personally reviewed the cited clinical source and approve this mapping.");
      return;
    }

    setSaving(true);
    try {
      const response = await apiRequest("/api/doctor/clinical-routes", {
        method: "POST",
        accessToken: token,
        body: {
          presentation_key: presentationKey,
          department: department.trim(),
          speciality,
          source_reference: sourceReference.trim(),
          clinical_review_confirmed: true,
        },
      });

      setMessage(response?.message || "Clinical routing mapping approved and saved.");
      setSelectedCandidateKey("");
      setPresentationLabel("");
      setDepartment("");
      setSourceReference("");
      setReviewConfirmed(false);
      await loadData(true);
    } catch (err) {
      setError(err.message || "Unable to save the clinical routing mapping.");
    } finally {
      setSaving(false);
    }
  };

  const mySpeciality = String(profile?.specialization || "").trim();
  const myRoutes = routes.filter(
    (route) => String(route.speciality || "").trim().toLowerCase() === mySpeciality.toLowerCase()
  );

  return (
    <DashboardLayout role="Doctor" menuItems={MENU}>
      <main className="doctor-mapping-page">
        <header className="doctor-mapping-hero">
          <div>
            <span>DOCTOR WORKSPACE / CLINICAL GOVERNANCE</span>
            <h1>Clinical Routing Review</h1>
            <p>
              Review a real clinical source and record a speciality mapping for your own
              registered specialization. This does not diagnose patients or convert an
              AI candidate into a confirmed diagnosis.
            </p>
          </div>
          <div className="doctor-mapping-hero-actions">
            <button type="button" onClick={() => navigate("/doctor/availability")}>
              <ArrowLeft size={16} /> Availability
            </button>
            <button type="button" onClick={() => void loadData(true)} disabled={loading || refreshing}>
              <RefreshCw size={15} /> {refreshing ? "Refreshing…" : "Refresh"}
            </button>
          </div>
        </header>

        {error && <div className="doctor-mapping-alert error" role="alert"><AlertCircle size={18} />{error}</div>}
        {message && <div className="doctor-mapping-alert success" role="status"><CheckCircle2 size={18} />{message}</div>}

        <section className="doctor-mapping-panel">
          <div className="doctor-mapping-panel-heading">
            <span><ShieldCheck size={21} /></span>
            <div>
              <h2>Your approval authority</h2>
              <p>The backend identifies the approver from your login token. You cannot submit another doctor's ID.</p>
            </div>
          </div>
          {loading ? (
            <p className="doctor-mapping-muted">Loading doctor profile…</p>
          ) : (
            <div className="doctor-mapping-profile-grid">
              <div><small>Doctor</small><strong>{profile?.full_name || "Not available"}</strong></div>
              <div><small>Staff Code</small><strong>{profile?.staff_code || "Not available"}</strong></div>
              <div><small>Registered specialization</small><strong>{mySpeciality || "Missing specialization"}</strong></div>
              <div><small>Profile status</small><strong>{profile?.approval_status || "Not available"}</strong></div>
            </div>
          )}
          {!loading && !mySpeciality && (
            <p className="doctor-mapping-warning">Your staff profile has no specialization. Mapping approval is disabled until the profile is corrected.</p>
          )}
        </section>

        <section className="doctor-mapping-panel doctor-demo-panel">
          <div className="doctor-mapping-panel-heading">
            <span><Stethoscope size={21} /></span>
            <div>
              <h2>Academic Demo Mapping</h2>
              <p>
                Create a mapping for the academic nurse-to-doctor demonstration workflow.
                This section is separate from the clinically approved routing form below.
              </p>
            </div>
            <button
              type="button"
              className="doctor-demo-refresh"
              onClick={() => void loadAcademicDemoMappings()}
              disabled={demoLoading}
            >
              <RefreshCw size={14} /> {demoLoading ? "Refreshing…" : "Refresh"}
            </button>
          </div>

          <div className="doctor-demo-notice" role="note">
            <strong>ACADEMIC DEMONSTRATION ONLY</strong>
            <span>
              These mappings are for testing and demonstration. They are not clinically
              validated and must not be used to guide real patient care or clinical routing.
            </span>
          </div>

          {demoError && <div className="doctor-mapping-alert error" role="alert"><AlertCircle size={17} />{demoError}</div>}
          {demoMessage && <div className="doctor-mapping-alert success" role="status"><CheckCircle2 size={17} />{demoMessage}</div>}

          <form className="doctor-demo-form" onSubmit={submitAcademicDemoMapping}>
            <label>
              Academic presentation / disease name
              <input
                value={demoDisplayName}
                onChange={(event) => setDemoDisplayName(event.target.value)}
                placeholder="Enter the presentation name used by the demo"
                maxLength={160}
                required
              />
            </label>

            <label>
              Generated presentation key
              <input value={demoPresentationKey} readOnly placeholder="Generated automatically" />
              <small>Must match the normalized presentation key sent by the nurse demo workflow.</small>
            </label>

            <label>
              Department
              <input
                value={demoDepartment}
                onChange={(event) => setDemoDepartment(event.target.value)}
                placeholder="Enter the demo department"
                maxLength={120}
                required
              />
            </label>

            <label>
              Speciality from your doctor profile
              <input value={mySpeciality} readOnly placeholder="Loaded from the logged-in doctor profile" />
              <small>Speciality is not submitted by the browser; the backend obtains it from your authenticated doctor profile.</small>
            </label>

            {!loading && !mySpeciality && (
              <p className="doctor-mapping-warning doctor-demo-wide">
                Your doctor profile has no registered specialization. Ask the administrator to correct the profile before creating a demo mapping.
              </p>
            )}

            <button
              className="doctor-mapping-submit doctor-demo-wide"
              type="submit"
              disabled={demoSaving || loading || !mySpeciality || !demoDisplayName.trim() || !demoDepartment.trim()}
            >
              {demoSaving ? "Saving demo mapping…" : "Save Academic Demo Mapping"}
            </button>
          </form>

          <div className="doctor-demo-existing">
            <div className="doctor-demo-existing-heading">
              <div>
                <h3>Existing Academic Demo Mappings</h3>
                <p>Mappings returned by the academic demo endpoint.</p>
              </div>
              <span>DEMO ONLY</span>
            </div>

            {demoLoading ? (
              <p className="doctor-mapping-muted">Loading academic demo mappings…</p>
            ) : demoMappings.length === 0 ? (
              <div className="doctor-mapping-empty">
                No academic demo mappings were returned for this doctor.
              </div>
            ) : (
              <div className="doctor-demo-list">
                {demoMappings.map((mapping, index) => (
                  <article key={mapping.id || mapping.presentation_key || index}>
                    <div>
                      <strong>{mapping.display_name || mapping.presentation_name || mapping.presentation_key || "Unnamed presentation"}</strong>
                      <span>
                        {mapping.department || "Department not returned"} ·{" "}
                        {mapping.speciality || mapping.specialization || mySpeciality || "Speciality not returned"}
                      </span>
                      <small>Presentation key: {mapping.presentation_key || "Not returned"}</small>
                      {mapping.doctor_name && <small>Doctor: {mapping.doctor_name}</small>}
                    </div>
                    <time>{formatDate(mapping.created_at || mapping.created_on || mapping.updated_at)}</time>
                  </article>
                ))}
              </div>
            )}
          </div>
        </section>
        <section className="doctor-mapping-panel">
          <div className="doctor-mapping-panel-heading">
            <span><Stethoscope size={21} /></span>
            <div>
              <h2>Review and approve a routing mapping</h2>
              <p>
                Enter the exact condition label shown in the nurse prediction results if
                this mapping is intended for that result. The key is generated using the
                same normalization as the nurse workflow.
              </p>
            </div>
          </div>

          <form className="doctor-mapping-form" onSubmit={submitApproval}>
            <label className="doctor-mapping-wide">
              Model-supported disease / clinical presentation
              <select
                value={selectedCandidateKey}
                onChange={(event) => {
                  const key = event.target.value;
                  const selected = candidates.find((item) => item.presentation_key === key);
                  setSelectedCandidateKey(key);
                  setPresentationLabel(selected?.display_name || selected?.source_label || "");
                }}
                required
                disabled={loading || candidates.length === 0}
              >
                <option value="">Select a disease from the model catalogue</option>
                {candidates.map((candidate) => {
                  const alreadyMapped = Boolean(candidate.has_active_approved_mapping);
                  const label = candidate.display_name || candidate.source_label || candidate.presentation_key;
                  return (
                    <option
                      key={candidate.presentation_key}
                      value={candidate.presentation_key}
                      disabled={alreadyMapped}
                    >
                      {label}{alreadyMapped ? " — already clinically mapped" : ""}
                    </option>
                  );
                })}
              </select>
              <small>Choose the exact model-supported label. Existing approved mappings are disabled to prevent duplicate approvals.</small>
              {!loading && candidates.length === 0 && (
                <small>No supported disease labels were returned. Check that the ML disease catalogue is populated and marked is_supported_by_model=true.</small>
              )}
            </label>

            <label className="doctor-mapping-wide">
              Catalogue presentation key
              <input value={presentationKey} readOnly placeholder="Select a disease above" />
              <small>This exact key is sent to the nurse routing API; it is not regenerated from the display label.</small>
            </label>

            <label>
              Department confirmed by clinical source
              <input
                value={department}
                onChange={(event) => setDepartment(event.target.value)}
                placeholder="Enter the approved department"
                maxLength={120}
                required
              />
            </label>

            <label>
              Speciality
              <input value={mySpeciality} readOnly placeholder="Loaded from your doctor profile" />
              <small>Cannot be changed here; it must match your approved staff profile.</small>
            </label>

            <label className="doctor-mapping-wide">
              Clinical protocol / source reference
              <textarea
                value={sourceReference}
                onChange={(event) => setSourceReference(event.target.value)}
                placeholder="Real guideline title, issuing organization, version/year, relevant section and/or official URL"
                rows={3}
                maxLength={1000}
                required
              />
            </label>

            <label className="doctor-mapping-confirm doctor-mapping-wide">
              <input
                type="checkbox"
                checked={reviewConfirmed}
                onChange={(event) => setReviewConfirmed(event.target.checked)}
              />
              <span>I personally reviewed the cited clinical source and confirm that this department and speciality mapping is appropriate within my professional qualification.</span>
            </label>

            <div className="doctor-mapping-notice doctor-mapping-wide">
              <AlertCircle size={17} />
              <p>
                Only submit after a real clinical review. The application records your
                confirmation and source reference; it does not independently validate
                the medical correctness of the source or mapping.
              </p>
            </div>

            <button
              className="doctor-mapping-submit doctor-mapping-wide"
              type="submit"
              disabled={saving || loading || !mySpeciality || !reviewConfirmed}
            >
              {saving ? "Saving approval…" : "Approve and save mapping"}
            </button>
          </form>
        </section>

        <section className="doctor-mapping-panel">
          <div className="doctor-mapping-panel-heading">
            <span><CheckCircle2 size={21} /></span>
            <div>
              <h2>Existing approved mappings for your speciality</h2>
              <p>These mappings are available to the nurse routing workflow.</p>
            </div>
          </div>
          {loading ? (
            <p className="doctor-mapping-muted">Loading approved mappings…</p>
          ) : myRoutes.length === 0 ? (
            <div className="doctor-mapping-empty">No active approved mappings exist for {mySpeciality || "your specialization"} yet.</div>
          ) : (
            <div className="doctor-mapping-route-list">
              {myRoutes.map((route) => (
                <article key={route.presentation_key}>
                  <div>
                    <strong>{route.presentation_key}</strong>
                    <span>{route.department} · {route.speciality}</span>
                    <small>{route.source_reference}</small>
                  </div>
                  <time>{formatDate(route.approved_at)}</time>
                </article>
              ))}
            </div>
          )}
        </section>
      </main>
    </DashboardLayout>
  );
}
