import { useCallback, useEffect, useState } from "react";
import { ArrowRight, RefreshCw, Users } from "lucide-react";
import { apiRequest } from "../services/api";
import { useDashboardNavigate } from "../pages/dashboards/DashboardSectionContext";
import "./PatientVisitPicker.css";

export default function PatientVisitPicker({ title, onContinue }) {
  const navigate = useDashboardNavigate();
  const token = sessionStorage.getItem("intellitriage_access_token") || "";
  const [patients, setPatients] = useState([]);
  const [selectedId, setSelectedId] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const selectedPatient = patients.find((patient) => String(patient.id) === selectedId) || null;

  const loadPatients = useCallback(async () => {
    if (!token) {
      navigate("/login", { replace: true });
      return;
    }
    setLoading(true);
    setError("");
    try {
      const response = await apiRequest("/api/nurse/patients", { accessToken: token });
      setPatients(Array.isArray(response?.patients) ? response.patients : []);
    } catch (requestError) {
      setError(requestError?.message || "Registered patients could not be loaded.");
      if ([401, 403].includes(requestError?.status)) navigate("/login", { replace: true });
    } finally {
      setLoading(false);
    }
  }, [navigate, token]);

  useEffect(() => {
    const timerId = window.setTimeout(() => void loadPatients(), 0);
    return () => window.clearTimeout(timerId);
  }, [loadPatients]);

  return <section className="patient-visit-picker">
    <span className="patient-visit-picker-icon"><Users size={21} /></span>
    <div className="patient-visit-picker-heading">
      <span>SELECT A REGISTERED PATIENT</span>
      <h2>{title}</h2>
      <p>Choose the patient first. The existing visit workflow will let you continue a visit or create one before assessment.</p>
    </div>
    {error && <div className="patient-visit-picker-error" role="alert">{error}<button type="button" onClick={loadPatients}>Retry</button></div>}
    <label htmlFor="assessment-patient-select">Patient
      <select id="assessment-patient-select" value={selectedId} onChange={(event) => setSelectedId(event.target.value)} disabled={loading || Boolean(error)}>
        <option value="">{loading ? "Loading registered patients…" : patients.length ? "Select a patient" : "No registered patients found"}</option>
        {patients.map((patient) => <option key={patient.id} value={patient.id}>{patient.patient_code || "No patient code"} — {`${patient.first_name || ""} ${patient.last_name || ""}`.trim() || "Unnamed patient"}</option>)}
      </select>
    </label>
    {selectedPatient && <div className="patient-visit-picker-selected"><small>Selected patient</small><strong>{`${selectedPatient.first_name || ""} ${selectedPatient.last_name || ""}`.trim() || "Unnamed patient"}</strong><span>{selectedPatient.patient_code || "Patient code unavailable"}</span></div>}
    <button type="button" className="patient-visit-picker-continue" onClick={() => onContinue(selectedPatient)} disabled={!selectedPatient || loading}>
      Continue to Create Visit <ArrowRight size={16} />
    </button>
    {loading && <span className="patient-visit-picker-loading"><RefreshCw size={14} /> Loading patient records</span>}
  </section>;
}
