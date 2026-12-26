import { useCallback, useEffect, useMemo, useState } from "react";
import { useLocation } from "react-router-dom";
import { useDashboardNavigate, useDashboardWorkflowState } from "./dashboards/DashboardSectionContext";
import {
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  ClipboardList,
  FileText,
  Save,
  Search,
  ShieldAlert,
  UserRound,
} from "lucide-react";

import { apiRequest } from "../services/api";
import "./MedicalHistory.css";

function formatDate(value) {
  if (!value) return "Date not recorded";

  const date = new Date(value);

  if (Number.isNaN(date.getTime())) {
    return "Date not recorded";
  }

  return date.toLocaleDateString("en-IN", {
    day: "2-digit",
    month: "short",
    year: "numeric",
  });
}

export default function MedicalHistory() {
  const navigate = useDashboardNavigate();
  const location = useLocation();
  const workflowState = useDashboardWorkflowState() || location.state || {};
  const assessmentSessionId = workflowState.assessment_session_id || "";

  const token = sessionStorage.getItem("intellitriage_access_token");
  const routePatient = workflowState.patient || null;
  const visit = workflowState.visit || null;
  const visitId = workflowState.visit_id || visit?.id || "";

  const [patients, setPatients] = useState([]);
  const [selectedPatientId, setSelectedPatientId] = useState(
    routePatient?.id || ""
  );

  const [form, setForm] = useState({
    condition_name: "",
    description: "",
    diagnosed_date: "",
    status: "",
  });

  const [history, setHistory] = useState([]);
  const [patientsLoading, setPatientsLoading] = useState(false);
  const [loading, setLoading] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [search, setSearch] = useState("");

  // Keep the patient passed from the visit workflow whenever it is available.
  const patient = useMemo(
    () =>
      routePatient ||
      patients.find(
        (item) => String(item.id) === String(selectedPatientId)
      ) ||
      null,
    [routePatient, patients, selectedPatientId]
  );

  const patientId = patient?.id || "";

  const loadPatients = useCallback(async () => {
    if (!token || routePatient) return;

    setPatientsLoading(true);

    try {
      const result = await apiRequest("/api/nurse/patients", {
        accessToken: token,
      });

      setPatients(Array.isArray(result?.patients) ? result.patients : []);
    } catch (err) {
      setError(err.message || "Unable to load patient records.");
    } finally {
      setPatientsLoading(false);
    }
  }, [token, routePatient]);

  const loadHistory = useCallback(async () => {
    if (!token || !patientId) {
      setHistory([]);
      return;
    }

    setLoading(true);
    setError("");

    try {
      const result = await apiRequest(
        `/api/clinical/patients/${encodeURIComponent(patientId)}/medical-history`,
        { accessToken: token }
      );

      setHistory(
        Array.isArray(result?.medical_history) ? result.medical_history : []
      );
    } catch (err) {
      setError(err.message || "Unable to load medical history.");
    } finally {
      setLoading(false);
    }
  }, [token, patientId]);

  useEffect(() => {
    const timerId = window.setTimeout(() => {
      void loadPatients();
    }, 0);

    return () => window.clearTimeout(timerId);
  }, [loadPatients]);

  useEffect(() => {
    const timerId = window.setTimeout(() => {
      void loadHistory();
    }, 0);

    return () => window.clearTimeout(timerId);
  }, [loadHistory]);

  const update = (event) => {
    const { name, value } = event.target;

    setForm((old) => ({
      ...old,
      [name]: value,
    }));

    setError("");
    setMessage("");
  };

  const continueToClinicalAssessment = () => {
    if (!patient?.id || !visitId) {
      setError(
        "The selected patient visit is missing. Open Medical History from the active visit workflow to continue."
      );
      return;
    }

    navigate("/symptom-assessment", {
      state: {
        patient,
        visit_id: visitId,
        visit,
        assessment_session_id: assessmentSessionId,
      },
    });
  };

  const submit = async (event) => {
    event.preventDefault();

    if (!token) {
      navigate("/login", { replace: true });
      return;
    }

    if (!patient?.id) {
      setError(
        "Select a registered patient before recording medical history."
      );
      return;
    }

    if (!form.condition_name.trim()) {
      setError("Condition name is required.");
      return;
    }

    if (
      form.diagnosed_date &&
      new Date(`${form.diagnosed_date}T00:00:00`) >
        new Date(new Date().toDateString())
    ) {
      setError("Diagnosis date cannot be in the future.");
      return;
    }

    const continueAfterSave =
      event.nativeEvent?.submitter?.value === "save-and-continue";

    if (continueAfterSave && !visitId) {
      setError(
        "A visit ID is required to continue to clinical assessment. Open this page from the active patient visit."
      );
      return;
    }

    setBusy(true);
    setError("");
    setMessage("");

    try {
      await apiRequest("/api/clinical/medical-history", {
        method: "POST",
        accessToken: token,
        body: {
          patient_id: patient.id,
          condition_name: form.condition_name.trim(),
          description: form.description.trim() || null,
          diagnosed_date: form.diagnosed_date || null,
          status: form.status.trim() || null,
        },
      });

      setForm({
        condition_name: "",
        description: "",
        diagnosed_date: "",
        status: "",
      });

      if (continueAfterSave) {
        navigate("/symptom-assessment", {
          state: {
            patient,
            visit_id: visitId,
            visit,
            assessment_session_id: assessmentSessionId,
          },
        });
        return;
      }

      setMessage("Documented medical history was saved successfully.");
      await loadHistory();
    } catch (err) {
      setError(err.message || "Unable to save medical history.");
    } finally {
      setBusy(false);
    }
  };

  const filteredHistory = history.filter((item) => {
    const q = search.trim().toLowerCase();

    return (
      !q ||
      [item.condition_name, item.description, item.status]
        .join(" ")
        .toLowerCase()
        .includes(q)
    );
  });

  return (
    <div className="medical-history-page">
      <div className="medical-history-container">
        <header className="medical-history-header">
          <button
            className="medical-history-back"
            type="button"
            onClick={() =>
              visitId
                ? navigate("/visit-medical-history", {
                    state: { patient, visit_id: visitId, visit, assessment_session_id: assessmentSessionId },
                  })
                : navigate("/dashboard")
            }
          >
            <ArrowLeft size={17} />
            {visitId ? "Back to Visit Workflow" : "Back to Dashboard"}
          </button>

          <div className="medical-history-heading">
            <div className="medical-history-icon">
              <FileText size={26} />
            </div>

            <div>
              <span>CLINICAL RECORDS</span>
              <h1>Medical History</h1>
              <p>Record and review documented patient medical history.</p>
            </div>
          </div>
        </header>

        <main className="medical-history-content">
          <section className="medical-history-info">
            <ClipboardList size={21} />
            <div>
              <strong>Patient Medical History</strong>
              <p>
                Enter information documented in available records. Saved
                history will be displayed in the clinical assessment context;
                it is not automatically converted into an ML feature.
              </p>
            </div>
          </section>

          {!routePatient && (
            <section className="medical-history-form-card">
              <label
                className="medical-history-label"
                htmlFor="history-patient"
              >
                Select patient
              </label>

              <select
                id="history-patient"
                value={selectedPatientId}
                onChange={(event) => {
                  setSelectedPatientId(event.target.value);
                  setSearch("");
                  setHistory([]);
                }}
                disabled={patientsLoading}
              >
                <option value="">
                  {patientsLoading
                    ? "Loading patients…"
                    : "Choose a registered patient"}
                </option>

                {patients.map((item) => (
                  <option key={item.id} value={item.id}>
                    {item.patient_code || "No code"} — {item.first_name}{" "}
                    {item.last_name}
                  </option>
                ))}
              </select>
            </section>
          )}

          {patient && (
            <section className="medical-history-patient-card">
              <span className="medical-history-patient-avatar">
                <UserRound size={21} />
              </span>

              <div>
                <small>SELECTED PATIENT</small>
                <strong>
                  {`${patient.first_name || ""} ${
                    patient.last_name || ""
                  }`.trim()}
                </strong>
                <span>
                  {patient.patient_code || "Patient code unavailable"}
                </span>
                {visitId && <span>Visit ID: {visitId}</span>}
              </div>
            </section>
          )}

          {error && (
            <div className="medical-history-error" role="alert">
              <ShieldAlert size={17} />
              {error}
            </div>
          )}

          {message && (
            <div className="medical-history-success" role="status">
              <CheckCircle2 size={17} />
              {message}
            </div>
          )}

          <form className="medical-history-form" onSubmit={submit}>
            <div className="medical-history-section-title">
              <h2>Condition details</h2>
              <p>
                Enter information documented by a qualified healthcare
                professional.
              </p>
            </div>

            <label
              className="medical-history-label"
              htmlFor="condition_name"
            >
              Condition name <span>*</span>
            </label>

            <input
              id="condition_name"
              name="condition_name"
              value={form.condition_name}
              onChange={update}
              required
              maxLength={200}
              placeholder="Enter the documented condition"
            />

            <label className="medical-history-label" htmlFor="description">
              Description
            </label>

            <textarea
              id="description"
              name="description"
              rows="4"
              value={form.description}
              onChange={update}
              maxLength={2000}
              placeholder="Add documented details, if available"
            />

            <div className="medical-history-grid">
              <div>
                <label
                  className="medical-history-label"
                  htmlFor="diagnosed_date"
                >
                  Diagnosis date
                </label>

                <input
                  id="diagnosed_date"
                  name="diagnosed_date"
                  type="date"
                  value={form.diagnosed_date}
                  onChange={update}
                />
              </div>

              <div>
                <label className="medical-history-label" htmlFor="status">
                  Recorded status
                </label>

                <input
                  id="status"
                  name="status"
                  value={form.status}
                  onChange={update}
                  maxLength={100}
                  placeholder="e.g. active / resolved as documented"
                />
              </div>
            </div>

            <div className="medical-history-actions">
              <button
                className="medical-history-submit"
                type="submit"
                name="intent"
                value="save"
                disabled={busy || !patient?.id}
              >
                <Save size={17} />
                {busy ? "Saving…" : "Save medical history"}
              </button>

              {visitId && (
                <button
                  className="medical-history-submit medical-history-continue-submit"
                  type="submit"
                  name="intent"
                  value="save-and-continue"
                  disabled={busy || !patient?.id}
                >
                  <ArrowRight size={17} />
                  {busy ? "Saving…" : "Save & Continue to Clinical Assessment"}
                </button>
              )}
            </div>
          </form>

          {visitId && (
            <section className="medical-history-next-step">
              <div>
                <strong>Ready to continue?</strong>
                <p>
                  After reviewing or saving the documented history, continue
                  with the same patient visit to clinical evaluation and ML
                  prediction.
                </p>
              </div>
              <button
                type="button"
                onClick={continueToClinicalAssessment}
                disabled={busy}
              >
                Continue without adding another record <ArrowRight size={17} />
              </button>
            </section>
          )}

          <section className="medical-history-review">
            <div className="medical-history-history-heading">
              <div>
                <h2>Existing medical history</h2>
                <p>
                  {history.length} recorded{" "}
                  {history.length === 1 ? "entry" : "entries"}
                </p>
              </div>

              <label className="medical-history-search">
                <Search size={16} />
                <input
                  value={search}
                  onChange={(event) => setSearch(event.target.value)}
                  placeholder="Search history…"
                />
              </label>
            </div>

            {loading ? (
              <p className="medical-history-empty">Loading records…</p>
            ) : !patient ? (
              <p className="medical-history-empty">
                Select a patient to view their history.
              </p>
            ) : filteredHistory.length ? (
              <div className="medical-history-review-grid">
                {filteredHistory.map((item) => (
                  <article key={item.id}>
                    <span>
                      {formatDate(item.diagnosed_date || item.created_at)}
                    </span>
                    <strong>{item.condition_name}</strong>
                    <p>
                      {item.description || "No description recorded."}
                    </p>
                    <small>
                      {item.status || "Status not recorded"}
                    </small>
                  </article>
                ))}
              </div>
            ) : (
              <p className="medical-history-empty">
                {history.length
                  ? "No entries match this search."
                  : "No medical history records are available for this patient."}
              </p>
            )}
          </section>

          <div className="medical-history-warning">
            <ShieldAlert size={17} />
            <span>
              Only enter documented medical history. Do not use this form to
              diagnose or predict a condition. ML input requires a separately
              validated mapping of structured history data.
            </span>
          </div>
        </main>
      </div>
    </div>
  );
}
