import { useCallback, useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  Activity, AlertTriangle, ArrowRight, CalendarClock, CheckCircle2,
  ClipboardCheck, Clock3, RefreshCw, ShieldCheck,
  UserRound, Users, XCircle, BrainCircuit, Stethoscope, Eye, X
} from "lucide-react";
import ClinicalTriageResult from "../../components/ClinicalTriageResult";
import PatientClinicalInformation from "../../components/PatientClinicalInformation";
import DashboardLayout from "./DashboardLayout";
import DoctorPatients from "./DoctorPatients";
import DoctorAvailability from "../DoctorAvailability";
import DoctorDiseaseManagement from "../DoctorDiseaseManagement";
import DoctorReview from "../DoctorReview";
import DashboardSectionProvider from "./DashboardSectionProvider";
import { apiRequest } from "../../services/api";
import "./DoctorDashboard.css";

const MENU_ITEMS = [
  { name: "Overview", icon: Activity },
  { name: "My Patients", icon: Users },
  { name: "My Availability", icon: CalendarClock },
  { name: "Disease Management", icon: Stethoscope },
  { name: "Clinical Review", icon: ClipboardCheck },
];

function patientName(patient = {}) {
  return `${patient.first_name || ""} ${patient.last_name || ""}`.trim() || "Patient name unavailable";
}

function formatDate(value) {
  if (!value) return "Not recorded";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "Not recorded";
  return date.toLocaleString("en-IN", {
    day: "2-digit", month: "short", year: "numeric",
    hour: "2-digit", minute: "2-digit"
  });
}

function display(value, fallback = "Not recorded") {
  return value === null || value === undefined || value === "" ? fallback : String(value);
}

function statusClass(status) {
  return String(status || "unknown").toLowerCase();
}

function isEmergency(record) {
  const triage = record?.triage_assessment;
  if (
    triage?.classification_status !== "APPROVED"
    || !triage?.protocol_version
    || !triage?.approval_reference
  ) return false;
  const urgency = triage.urgency_level;
  return String(urgency || "").trim().toLowerCase() === "emergency";
}

async function mapWithConcurrency(items, worker, concurrency = 6) {
  const output = new Array(items.length);
  let cursor = 0;
  const runners = Array.from({ length: Math.min(concurrency, items.length) }, async () => {
    while (cursor < items.length) {
      const index = cursor++;
      output[index] = await worker(items[index]);
    }
  });
  await Promise.all(runners);
  return output;
}

export default function DoctorDashboard({ staffName = "Doctor" }) {
  const navigate = useNavigate();
  const token = sessionStorage.getItem("intellitriage_access_token") || "";

  const [assignments, setAssignments] = useState([]);
  const [clinicalRecords, setClinicalRecords] = useState({});
  const [predictions, setPredictions] = useState({});
  const [loading, setLoading] = useState(true);
  const [busyId, setBusyId] = useState("");
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [activeSection, setActiveSection] = useState("Overview");
  const [visitedSections, setVisitedSections] = useState(() => new Set(["Overview"]));
  const [reviewAssignmentId, setReviewAssignmentId] = useState("");
  const [viewAssignment, setViewAssignment] = useState(null);
  const [pendingSummary, setPendingSummary] = useState(null);
  const [pendingSummaryState, setPendingSummaryState] = useState("IDLE");
  const [pendingSummaryError, setPendingSummaryError] = useState("");
  const [pendingSummaryRetry, setPendingSummaryRetry] = useState(0);
  const selectSection = useCallback((section) => {
    setActiveSection(section);
    setVisitedSections((previous) => new Set([...previous, section]));
  }, []);
  const navigateToSection = useCallback((path, options) => {
    const sectionByPath = { "/dashboard": "Overview", "/doctor/patients": "My Patients", "/doctor/availability": "My Availability", "/doctor/disease-management": "Disease Management" };
    const reviewMatch = path.match(/^\/doctor\/assignments\/([^/]+)\/review$/);
    if (reviewMatch) {
      setReviewAssignmentId(decodeURIComponent(reviewMatch[1]));
      selectSection("Clinical Review");
    } else if (sectionByPath[path]) selectSection(sectionByPath[path]);
    else navigate(path, options);
  }, [navigate, selectSection]);

  useEffect(() => {
    if (!viewAssignment) return undefined;
    const previousOverflow = document.body.style.overflow;
    const onKeyDown = (event) => {
      if (event.key === "Escape") setViewAssignment(null);
    };
    document.body.style.overflow = "hidden";
    window.addEventListener("keydown", onKeyDown);
    return () => {
      document.body.style.overflow = previousOverflow;
      window.removeEventListener("keydown", onKeyDown);
    };
  }, [viewAssignment]);

  useEffect(() => {
    if (!viewAssignment || !token) return undefined;

    let current = true;
    apiRequest(
      `/api/doctor/assignments/${encodeURIComponent(viewAssignment.id)}/referral-summary`,
      { accessToken: token }
    ).then((summary) => {
      if (!current) return;
      setPendingSummary(summary);
      setPendingSummaryState("READY");
    }).catch((requestError) => {
      if (!current) return;
      setPendingSummaryState(
        requestError?.status === 401
          ? "AUTH_REQUIRED"
          : [403, 404, 409].includes(requestError?.status)
            ? "FORBIDDEN"
            : "ERROR"
      );
      setPendingSummaryError(
        requestError?.status === 401
          ? "Your session has expired. Sign in again to view this referral summary."
          : [403, 404].includes(requestError?.status)
            ? "This referral summary is not available to your account."
            : requestError?.message || "The referral summary could not be loaded."
      );
    });

    return () => { current = false; };
  }, [viewAssignment, token, pendingSummaryRetry]);
  const loadDashboard = useCallback(async () => {
    if (!token) {
      navigate("/login", { replace: true });
      return;
    }

    setLoading(true);
    setError("");
    setMessage("");

    try {
      const assignmentResponse = await apiRequest("/api/doctor/assignments/me", {
        accessToken: token
      });
      const rows = Array.isArray(assignmentResponse?.assignments)
        ? assignmentResponse.assignments
        : [];

      // Normalize the assignment identifier/status once. This supports APIs
      // returning either `id` or `assignment_id` without changing the API.
      const normalizedRows = rows.map((assignment) => ({
        ...assignment,
        id: assignment.id || assignment.assignment_id || assignment.doctor_assignment_id,
        assignment_status: String(
          assignment.assignment_status || assignment.status || ""
        ).toUpperCase(),
      }));

      setAssignments(normalizedRows);

      // Load the existing nurse/receptionist-entered visit information and
      // the separate research prediction for each assignment. Each request
      // is isolated so one unavailable record does not hide other patients.
      const results = await mapWithConcurrency(normalizedRows, async (assignment) => {
        const status = assignment.assignment_status;
        const [clinicalResult, predictionResult] = await Promise.allSettled([
          status === "ACCEPTED"
            ? apiRequest(
                `/api/doctor/assignments/${encodeURIComponent(assignment.id)}/clinical-record`,
                { accessToken: token }
              )
            : Promise.resolve(null),
          status === "ACCEPTED"
            ? apiRequest(
                `/api/ml-demo/assignments/${encodeURIComponent(assignment.id)}/prediction`,
                { accessToken: token }
              )
            : Promise.resolve(null)
        ]);

        return {
          assignmentId: assignment.id,
          clinical: clinicalResult.status === "fulfilled"
            ? clinicalResult.value
            : { _loadError: clinicalResult.reason?.message || "Clinical information could not be loaded." },
          prediction: predictionResult.status === "fulfilled"
            ? predictionResult.value
            : { _loadError: predictionResult.reason?.message || "Prediction information could not be loaded." }
        };
      }, 6);

      const nextClinical = {};
      const nextPredictions = {};
      results.forEach((item) => {
        if (item.clinical) nextClinical[item.assignmentId] = item.clinical;
        if (item.prediction) nextPredictions[item.assignmentId] = item.prediction;
      });
      setClinicalRecords(nextClinical);
      setPredictions(nextPredictions);
    } catch (err) {
      setError(err.message || "Unable to load your assigned patients.");
      if ([401, 403].includes(err.status)) {
        sessionStorage.removeItem("intellitriage_access_token");
        sessionStorage.removeItem("intellitriage_refresh_token");
        sessionStorage.removeItem("intellitriage_staff");
        navigate("/login", { replace: true });
      }
    } finally {
      setLoading(false);
    }
  }, [token, navigate]);

  useEffect(() => {
    const loadTimeout = window.setTimeout(() => {
      void loadDashboard();
    }, 0);

    return () => window.clearTimeout(loadTimeout);
  }, [loadDashboard]);

  const pendingAssignments = useMemo(
    () => assignments.filter((item) => item.assignment_status === "REQUESTED"),
    [assignments]
  );
  const acceptedAssignments = useMemo(
    () => assignments.filter((item) => item.assignment_status === "ACCEPTED"),
    [assignments]
  );

  // REQUESTED items stay in the pending queue. Only accepted visits are shown
  // in the full patient-care list.
  const mappedPatients = useMemo(() => {
    const map = new Map();
    acceptedAssignments.forEach((assignment) => {
      const patientId = String(assignment.patient_id || assignment.patient?.id || "");
      if (!patientId) return;
      if (!map.has(patientId)) {
        map.set(patientId, {
          id: patientId,
          patient: assignment.patient || {},
          assignments: []
        });
      }
      map.get(patientId).assignments.push(assignment);
    });
    return Array.from(map.values());
  }, [acceptedAssignments]);

  const emergencyItems = useMemo(() => {
    return assignments.filter((assignment) =>
      assignment.assignment_status === "ACCEPTED" &&
      isEmergency(clinicalRecords[assignment.id])
    );
  }, [assignments, clinicalRecords]);

  const respondToAssignment = async (assignment, decision) => {
    if (!assignment?.id || busyId) return;
    const accepted = decision === "ACCEPTED";
    const confirmed = window.confirm(
      accepted
        ? "Accept this patient assignment?"
        : "Decline this patient assignment?"
    );
    if (!confirmed) return;

    setBusyId(assignment.id);
    setError("");
    setMessage("");
    try {
      const response = await apiRequest(
        `/api/doctor/assignments/${encodeURIComponent(assignment.id)}/respond`,
        {
          method: "PATCH",
          accessToken: token,
          body: { decision, note: null }
        }
      );
      setMessage(response?.message || `Assignment ${decision.toLowerCase()}.`);
      await loadDashboard();
    } catch (err) {
      setError(err.message || "Unable to update the assignment.");
    } finally {
      setBusyId("");
    }
  };

  const openReview = (assignment) => {
    if (!assignment?.id) {
      setError("This patient visit does not have a valid assignment ID.");
      return;
    }
    if (assignment.assignment_status !== "ACCEPTED") {
      setError("The doctor must accept this assignment before opening the full patient record.");
      return;
    }
    setReviewAssignmentId(assignment.id);
    selectSection("Clinical Review");
  };

  const patientDetails = (assignment) => {
    const clinical = clinicalRecords[assignment.id] || {};
    const pred = predictions[assignment.id] || {};
    return {
      patient: clinical.patient || assignment.patient || {},
      visit: clinical.visit || assignment.visit || {},
      symptoms: clinical.symptoms || [],
      vitals: clinical.vital_signs || null,
      observations: clinical.clinical_observations || [],
      medicalHistory: clinical.medical_history || clinical.medical_histories || [],
      triage: clinical.triage_assessment || null,
      triageResult: clinical.triage_result_trace || null,
      triageResultStatus: clinical.triage_result_status || (
        clinical._loadError
          ? "UNAVAILABLE"
          : clinical.triage_assessment
            ? "AVAILABLE"
            : "NOT_SAVED"
      ),
      prediction: pred.prediction || null,
      predictionError: pred._loadError || clinical._loadError || ""
    };
  };

  return (
    <DashboardLayout role="Doctor" staffName={staffName} menuItems={MENU_ITEMS} activeSection={activeSection} onSelectSection={selectSection}>
      <DashboardSectionProvider navigateToSection={navigateToSection}>
      <section hidden={activeSection !== "Overview"}>
      <div className="doctor-workspace">
        <header className="doctor-workspace-hero">
          <div>
            <span className="doctor-workspace-eyebrow">INTELLITRIAGE / DOCTOR WORKSPACE</span>
            <h1>Clinical Overview</h1>
            <p>Review patients mapped to your doctor account, respond to requests and document prediction feedback.</p>
          </div>
          <button type="button" className="doctor-workspace-refresh" onClick={loadDashboard} disabled={loading}>
            <RefreshCw size={16} className={loading ? "doctor-spin" : ""} />
            {loading ? "Refreshingâ€¦" : "Refresh"}
          </button>
        </header>

        {error && <div className="doctor-workspace-alert error"><XCircle size={18}/><span>{error}</span></div>}
        {message && <div className="doctor-workspace-alert success"><CheckCircle2 size={18}/><span>{message}</span></div>}

        <section className="doctor-workspace-stats" aria-label="Doctor overview counts">
          <article className="doctor-workspace-stat patients">
            <span className="doctor-workspace-stat-icon"><Users size={21}/></span>
            <span className="doctor-workspace-stat-label">Registered patients mapped to me</span>
            <strong>{loading ? "â€”" : mappedPatients.length}</strong>
            <small>Distinct patient records in your assignments</small>
          </article>
          <article className="doctor-workspace-stat emergency">
            <span className="doctor-workspace-stat-icon"><AlertTriangle size={21}/></span>
            <span className="doctor-workspace-stat-label">Emergency cases</span>
            <strong>{loading ? "â€”" : emergencyItems.length}</strong>
            <small>Only from a saved triage urgency of Emergency</small>
          </article>
          <article className="doctor-workspace-stat pending">
            <span className="doctor-workspace-stat-icon"><Clock3 size={21}/></span>
            <span className="doctor-workspace-stat-label">Pending requests</span>
            <strong>{loading ? "â€”" : pendingAssignments.length}</strong>
            <small>Awaiting your response</small>
          </article>
          <article className="doctor-workspace-stat accepted">
            <span className="doctor-workspace-stat-icon"><CheckCircle2 size={21}/></span>
            <span className="doctor-workspace-stat-label">Accepted requests</span>
            <strong>{loading ? "â€”" : acceptedAssignments.length}</strong>
            <small>Assigned patient visits in your care</small>
          </article>
        </section>

        <section className="doctor-workspace-section doctor-emergency-section" id="doctor-emergency">
          <div className="doctor-workspace-section-heading">
            <div>
              <span className="doctor-section-kicker">PRIORITY INFORMATION</span>
              <h2><AlertTriangle size={20}/> Emergency cases</h2>
              <p>Cases appear here only when a saved clinical assessment explicitly records Emergency urgency. Research prediction scores do not determine this count.</p>
            </div>
            <span className="doctor-section-count emergency-count">{loading ? "â€”" : emergencyItems.length}</span>
          </div>
          {loading ? <div className="doctor-workspace-empty">Loading assigned clinical recordsâ€¦</div>
            : emergencyItems.length === 0 ? (
              <div className="doctor-workspace-empty">
                <ShieldCheck size={25}/>
                <strong>No saved Emergency urgency records</strong>
                <p>When a mapped assignment has a stored Emergency triage assessment, its patient and visit information will appear here.</p>
              </div>
            ) : (
              <div className="doctor-emergency-list">
                {emergencyItems.map((assignment) => {
                  const data = patientDetails(assignment);
                  return (
                    <article className="doctor-emergency-card" key={assignment.id}>
                      <div className="doctor-emergency-card-top">
                        <div>
                          <strong>{patientName(data.patient)}</strong>
                          <small>{display(data.patient.patient_code)} Â· {display(data.visit.chief_complaint)}</small>
                        </div>
                        <span>EMERGENCY</span>
                      </div>
                      <p>{display(data.triage?.explanation, "No saved explanation is available.")}</p>
                      <button type="button" onClick={() => openReview(assignment)}>Open clinical review <ArrowRight size={15}/></button>
                    </article>
                  );
                })}
              </div>
            )}
        </section>

        <section className="doctor-workspace-section" id="doctor-pending">
          <div className="doctor-workspace-section-heading">
            <div>
              <span className="doctor-section-kicker">REFERRAL MANAGEMENT</span>
              <h2>Pending assignment requests</h2>
              <p>Review the assignment details and respond. Full patient information is available only after acceptance.</p>
            </div>
            <span className="doctor-section-count">{loading ? "â€”" : pendingAssignments.length}</span>
          </div>
          {loading ? <div className="doctor-workspace-empty">Loading requestsâ€¦</div>
            : pendingAssignments.length === 0 ? (
              <div className="doctor-workspace-empty"><ClipboardCheck size={24}/><strong>No pending requests</strong><p>New nurse referrals will appear here.</p></div>
            ) : (
              <div className="doctor-request-list">
                {pendingAssignments.map((assignment) => {
                  // Keep pending requests to basic assignment information only.
                  const isBusy = busyId === assignment.id;
                  return (
                    <article className="doctor-request-card" key={assignment.id}>
                      <div className="doctor-request-main">
                        <div className="doctor-request-avatar"><UserRound size={21}/></div>
                        <div className="doctor-request-info">
                          <strong>{patientName(assignment.patient)}</strong>
                          <small>{display(assignment.patient?.patient_code)} - {display(assignment.presentation_key, "Presentation not returned")}</small>
                          <span>{display(assignment.department)} Â· {display(assignment.speciality)} Â· {formatDate(assignment.created_at)}</span>
                        </div>
                        <span className="doctor-status-pill requested">REQUESTED</span>
                      </div>
                      <div className="doctor-request-actions">
                        <button type="button" className="doctor-action-view" aria-label={`View clinical overview for ${patientName(assignment.patient)}`} title="View patient clinical overview" onClick={() => {
                          setPendingSummary(null);
                          setPendingSummaryError(token ? "" : "Your session has expired. Sign in again to view this referral summary.");
                          setPendingSummaryState(token ? "LOADING" : "AUTH_REQUIRED");
                          setViewAssignment(assignment);
                        }}>
                          <Eye size={15} /> View
                        </button>

                        <button type="button" className="doctor-action-accept" disabled={Boolean(busyId)} onClick={() => respondToAssignment(assignment, "ACCEPTED")}>
                          <CheckCircle2 size={15}/>{isBusy ? "Processingâ€¦" : "Accept request"}
                        </button>
                        <button type="button" className="doctor-action-decline" disabled={Boolean(busyId)} onClick={() => respondToAssignment(assignment, "DECLINED")}>
                          <XCircle size={15}/>Decline
                        </button>
                      </div>
                    </article>
                  );
                })}
              </div>
            )}
        </section>

        <section className="doctor-workspace-section" id="doctor-accepted">
          <div className="doctor-workspace-section-heading">
            <div>
              <span className="doctor-section-kicker">ACTIVE PATIENT CARE</span>
              <h2>Accepted requests</h2>
              <p>Open the clinical record to review all recorded information and research prediction feedback.</p>
            </div>
            <span className="doctor-section-count">{loading ? "â€”" : acceptedAssignments.length}</span>
          </div>
          {loading ? <div className="doctor-workspace-empty">Loading accepted requestsâ€¦</div>
            : acceptedAssignments.length === 0 ? (
              <div className="doctor-workspace-empty"><Users size={24}/><strong>No accepted assignments</strong><p>Accept a pending referral to add the patient to your active care list.</p></div>
            ) : (
              <div className="doctor-accepted-list">
                {acceptedAssignments.map((assignment) => {
                  const data = patientDetails(assignment);
                  const pred = data.prediction;
                  const savedTriage = data.triageResult || data.triage;
                  return (
                    <article className="doctor-accepted-card" key={assignment.id}>
                      <div className="doctor-accepted-header">
                        <div>
                          <small>{display(data.patient.patient_code)}</small>
                          <h3>{patientName(data.patient)}</h3>
                          <p>{display(data.visit.chief_complaint, assignment.presentation_key || "Chief complaint not returned")}</p>
                        </div>
                        <span className="doctor-status-pill accepted">ACCEPTED</span>
                      </div>
                      <div className="doctor-accepted-meta">
                        <div><span>Department</span><strong>{display(assignment.department)}</strong></div>
                        <div><span>Speciality</span><strong>{display(assignment.speciality)}</strong></div>
                        <div><span>Visit date</span><strong>{formatDate(data.visit.created_at || assignment.created_at)}</strong></div>
                        <div><span>Prediction status</span><strong>{pred ? "Available" : "Not saved"}</strong></div>
                      </div>
                      <PatientClinicalInformation
                        key={`accepted-info-${assignment.id}`}
                        patientId={data.patient.id || assignment.patient_id}
                        value={data.patient}
                        showTitle
                      />
                      <ClinicalTriageResult
                        result={savedTriage}
                        symptoms={data.symptoms}
                        status={data.triageResultStatus}
                        loading={loading}
                        error={data.predictionError}
                        onRetry={loadDashboard}
                      />
                      {pred?.prediction_output?.length > 0 && (
                        <div className="doctor-accepted-prediction">
                          <span><BrainCircuit size={16}/> RESEARCH-ONLY PREDICTION</span>
                          <div>{pred.prediction_output.slice(0, 3).map((item, index) => <p key={`${item.condition}-${index}`}><strong>{index + 1}. {item.condition}</strong><small>Model score: {Number(item.model_score).toFixed(3)}</small></p>)}</div>
                        </div>
                      )}
                      {data.predictionError && <p className="doctor-inline-warning">{data.predictionError}</p>}
                      <button type="button" className="doctor-open-review" onClick={() => openReview(assignment)}>
                        Open complete patient record and feedback <ArrowRight size={16}/>
                      </button>
                    </article>
                  );
                })}
              </div>
            )}
        </section>

        <section className="doctor-workspace-section" id="doctor-patients">
          <div className="doctor-workspace-section-heading">
            <div>
              <span className="doctor-section-kicker">MAPPED TO THIS DOCTOR</span>
              <h2>Patients in my care</h2>
              <p>Only patients with accepted assignments are listed here. Their full clinical records are available for review.</p>
            </div>
            <span className="doctor-section-count">{loading ? "â€”" : mappedPatients.length}</span>
          </div>
          {loading ? <div className="doctor-workspace-empty">Loading mapped patientsâ€¦</div>
            : mappedPatients.length === 0 ? (
              <div className="doctor-workspace-empty"><Users size={24}/><strong>No accepted patients yet</strong><p>Accept a nurse assignment request to add the patient visit to your care list.</p></div>
            ) : (
              <div className="doctor-patient-list">
                {mappedPatients.map((group) => (
                  <article className="doctor-patient-card" key={group.id}>
                    <div className="doctor-patient-heading">
                      <span className="doctor-patient-avatar"><UserRound size={20}/></span>
                      <div className="doctor-patient-heading-info">
                        <button
                          type="button"
                          className="doctor-patient-name-open"
                          title="Open this patient's clinical record"
                          disabled={!group.assignments.some((item) => item.assignment_status === "ACCEPTED")}
                          onClick={() => {
                            const visitToOpen = group.assignments.find((item) => item.assignment_status === "ACCEPTED");
                            if (visitToOpen) openReview(visitToOpen);
                          }}
                        >
                          {patientName(group.patient)}
                        </button>
                        <small>{display(group.patient.patient_code)} Â· {group.assignments.length} linked visit(s)</small>
                      </div>
                      <button
                        type="button"
                        className="doctor-patient-open-button"
                        disabled={!group.assignments.some((item) => item.assignment_status === "ACCEPTED")}
                        onClick={() => {
                          const visitToOpen = group.assignments.find((item) => item.assignment_status === "ACCEPTED");
                          if (visitToOpen) openReview(visitToOpen);
                        }}
                      >
                        Open patient <ArrowRight size={14}/>
                      </button>
                    </div>
                    {(() => {
                      const acceptedAssignment = group.assignments.find((item) => item.assignment_status === "ACCEPTED");
                      const patientRecord = acceptedAssignment ? patientDetails(acceptedAssignment).patient : group.patient;
                      const hasLoadedClinicalInfo = ["blood_group", "height_cm", "weight_kg"]
                        .every((field) => Object.prototype.hasOwnProperty.call(patientRecord || {}, field));
                      return <PatientClinicalInformation
                        key={`mapped-info-${group.id}`}
                        patientId={group.id}
                        value={hasLoadedClinicalInfo ? patientRecord : undefined}
                        showTitle
                      />;
                    })()}
                    <div className="doctor-patient-visits">
                      {group.assignments.map((assignment) => {
                        const data = patientDetails(assignment);
                        const pred = data.prediction;
                        return (
                          <details className="doctor-patient-visit" key={assignment.id}>
                            <summary>
                              <span><strong>{display(data.visit.chief_complaint, assignment.presentation_key || "Assigned visit")}</strong><small>{formatDate(data.visit.created_at || assignment.created_at)} Â· {assignment.assignment_status}</small></span>
                              <span className={`doctor-status-pill ${statusClass(assignment.assignment_status)}`}>{assignment.assignment_status}</span>
                            </summary>
                            {data.predictionError && <p className="doctor-inline-warning">{data.predictionError}</p>}
                            {data.clinicalRecordsError && <p className="doctor-inline-warning">{data.clinicalRecordsError}</p>}
                            <div className="doctor-patient-input-grid">
                              <div><h4>Reception / patient details</h4>
                                <p><b>Patient code:</b> {display(data.patient.patient_code)}</p>
                                <p><b>Date of birth:</b> {display(data.patient.date_of_birth)}</p>
                                <p><b>Gender:</b> {display(data.patient.gender)}</p>
                                <p><b>Phone:</b> {display(data.patient.phone || data.patient.phone_number)}</p>
                                <p><b>Address:</b> {display(data.patient.address || data.patient.address_line)}</p>
                                <p><b>Chief complaint:</b> {display(data.visit.chief_complaint)}</p>
                              </div>
                              <div><h4>Symptoms recorded by nurse</h4>
                                {data.symptoms.length ? data.symptoms.map((item, i) => <p key={`${item.symptom_name}-${i}`}><b>{display(item.symptom_name)}</b> â€” {display(item.description, "No description")} Â· Duration: {display(item.duration)} Â· Severity: {display(item.severity)}</p>) : <p>No symptom records returned.</p>}
                              </div>
                              <div><h4>Latest vital signs</h4>
                                {data.vitals ? <div className="doctor-vital-grid">
                                  <p>Temperature: <b>{display(data.vitals.temperature)} Â°C</b></p>
                                  <p>Heart rate: <b>{display(data.vitals.heart_rate)} bpm</b></p>
                                  <p>Respiratory rate: <b>{display(data.vitals.respiratory_rate)}</b></p>
                                  <p>Blood pressure: <b>{display(data.vitals.systolic_bp)}/{display(data.vitals.diastolic_bp)}</b></p>
                                  <p>Oxygen saturation: <b>{display(data.vitals.oxygen_saturation)}%</b></p>
                                  <p>AVPU: <b>{display(data.vitals.avpu)}</b></p>
                                </div> : <p>No vital-sign record returned.</p>}
                              </div>
                              <div><h4>Structured observations</h4>
                                {data.observations.length ? data.observations.map((item, i) => <p key={item.observation_id || i}><b>{display(item.observation_name || item.observation_code)}</b>: {display(item.status)} {display(item.numeric_value ?? item.text_value ?? item.boolean_value, "")} {display(item.unit, "")} {item.notes ? `â€” ${item.notes}` : ""}</p>) : <p>No structured observations returned.</p>}
                              </div>
                              <div><h4>Medical history</h4>
                                {data.medicalHistory.length ? data.medicalHistory.map((item, i) => <p key={item.id || i}><b>{display(item.condition_name)}</b> â€” {display(item.description, "No description")} Â· {display(item.status)}</p>) : <p>No medical-history records returned by the current API.</p>}
                              </div>
                              <div><h4>Research-only prediction</h4>
                                {pred?.prediction_output?.length ? pred.prediction_output.map((item, i) => <p key={`${item.condition}-${i}`}><b>{i + 1}. {display(item.condition)}</b> â€” model score {Number(item.model_score).toFixed(3)}</p>) : <p>No saved prediction for this visit.</p>}
                                {pred && <small>Model: {display(pred.model_version)} Â· {display(pred.mode)} Â· {formatDate(pred.created_at)}</small>}
                              </div>
                            </div>
                            <div className="doctor-patient-visit-actions">
                              {assignment.assignment_status === "ACCEPTED" &&
                                <button type="button" onClick={() => openReview(assignment)}>Open Doctor Review <ArrowRight size={15}/></button>}
                            </div>
                            <p className="doctor-feedback-hint">Prediction feedback is recorded in Doctor Review. It is retained for later clinician-reviewed evaluation; it does not update the live model immediately.</p>
                          </details>
                        );
                      })}
                    </div>
                  </article>
                ))}
              </div>
            )}
        </section>

        <section className="doctor-workspace-availability">
          <div className="doctor-workspace-availability-icon"><CalendarClock size={23}/></div>
          <div><h2>Availability setting</h2><p>Manage your current availability and weekly duty schedule on the existing availability page.</p></div>
          <button type="button" onClick={() => selectSection("My Availability")}>Manage availability <ArrowRight size={16}/></button>
        </section>

        <aside className="doctor-workspace-safety">
          <ShieldCheck size={19}/>
          <p>IntelliTriage is a clinical decision-support project. Research-only prediction scores are not calibrated probabilities or diagnoses. Emergency counts use explicit saved triage urgency, not model predictions. Doctors remain responsible for independent clinical assessment.</p>
        </aside>
      </div>
      </section>
      {visitedSections.has("My Patients") && <section hidden={activeSection !== "My Patients"}><DoctorPatients embedded /></section>}
      {visitedSections.has("My Availability") && <section hidden={activeSection !== "My Availability"}><DoctorAvailability embedded /></section>}
      {visitedSections.has("Disease Management") && <section hidden={activeSection !== "Disease Management"}><DoctorDiseaseManagement embedded /></section>}
      {visitedSections.has("Clinical Review") && <section hidden={activeSection !== "Clinical Review"}>{reviewAssignmentId ? <DoctorReview key={reviewAssignmentId} assignmentId={reviewAssignmentId} /> : <div className="doctor-workspace-empty"><Users size={24}/><strong>Choose an accepted assignment</strong><p>Open a patient record from the overview or My Patients section to review it.</p></div>}</section>}
      {viewAssignment && (
        <div
          className="doctor-overview-modal-backdrop"
          onMouseDown={(event) => {
            if (event.target === event.currentTarget) setViewAssignment(null);
          }}
        >
          <section className="doctor-overview-modal" role="dialog" aria-modal="true" aria-labelledby="doctor-overview-title">
            <header>
              <div>
                <span>PENDING REFERRAL</span>
                <h2 id="doctor-overview-title">Patient Clinical Overview</h2>
              </div>
              <button type="button" className="doctor-overview-modal-close" aria-label="Close patient clinical overview" onClick={() => setViewAssignment(null)}><X size={19} /></button>
            </header>
            <div className="doctor-overview-patient-summary">
              <p><strong>Patient</strong>{patientName(viewAssignment.patient)}</p>
              <p><strong>Patient ID</strong>{display(viewAssignment.patient?.patient_code || viewAssignment.patient_id)}</p>
              <p><strong>Referral reference</strong>{display(viewAssignment.id)}</p>
              <p><strong>Visit reference</strong>{display(viewAssignment.visit_id)}</p>
            </div>
            {pendingSummaryState === "LOADING" && <p className="doctor-referral-summary-state" role="status">Loading authorized referral summary…</p>}
            {["AUTH_REQUIRED", "FORBIDDEN", "ERROR"].includes(pendingSummaryState) && (
              <div className="doctor-referral-summary-error" role="alert">
                <p>{pendingSummaryError}</p>
                {pendingSummaryState !== "AUTH_REQUIRED" && <button type="button" onClick={() => {
                  setPendingSummary(null);
                  setPendingSummaryError("");
                  setPendingSummaryState("LOADING");
                  setPendingSummaryRetry((value) => value + 1);
                }}>Retry</button>}
              </div>
            )}
            {pendingSummaryState === "READY"
              && pendingSummary?.assignment_id === viewAssignment.id
              && pendingSummary?.patient?.id === viewAssignment.patient_id
              && pendingSummary?.visit?.id === viewAssignment.visit_id && (
              <div className="doctor-referral-summary">
                <PatientClinicalInformation
                  key={`pending-info-${viewAssignment.id}`}
                  patientId={pendingSummary.patient.id}
                  value={pendingSummary.patient}
                />
                {pendingSummary.assessment_session_status === "NOT_LINKED" && (
                  <p className="doctor-referral-summary-state" role="status">No assessment session is linked to this referral. Session-specific clinical records are unavailable.</p>
                )}
                <section className="doctor-referral-summary-section">
                  <h3>Recorded Symptoms</h3>
                  {pendingSummary.symptoms?.length ? (
                    <ul className="doctor-referral-symptom-list">
                      {pendingSummary.symptoms.map((symptom, index) => (
                        <li key={`${symptom.symptom_name || "symptom"}-${index}`}>
                          <strong>{display(symptom.symptom_name, "Symptom")}</strong>
                          <span>Severity: {display(symptom.severity)}</span>
                          <span>Duration: {display(symptom.duration)}</span>
                          {symptom.onset_date && <span>Onset: {display(symptom.onset_date)}</span>}
                        </li>
                      ))}
                    </ul>
                  ) : <p>No recorded symptoms available.</p>}
                </section>
                <section className="doctor-referral-summary-section">
                  <h3>Vital Signs</h3>
                  <div className="doctor-referral-vitals-grid">
                    {[
                      ["Temperature", pendingSummary.vital_signs?.temperature, "°C"],
                      ["Heart rate", pendingSummary.vital_signs?.heart_rate, "bpm"],
                      ["Blood pressure", `${display(pendingSummary.vital_signs?.systolic_bp)} / ${display(pendingSummary.vital_signs?.diastolic_bp)}`, "mmHg"],
                      ["Respiratory rate", pendingSummary.vital_signs?.respiratory_rate, "breaths/min"],
                      ["Oxygen saturation", pendingSummary.vital_signs?.oxygen_saturation, "%"],
                      ["AVPU", pendingSummary.vital_signs?.avpu, ""],
                    ].map(([label, value, unit]) => {
                      const recorded = value !== null && value !== undefined && value !== "";
                      return <p key={label}><strong>{label}</strong><span>{recorded ? `${value}${unit ? ` ${unit}` : ""}` : "Not recorded"}</span></p>;
                    })}
                  </div>
                  <p className="doctor-referral-vitals-time">Recorded: {display(formatDate(pendingSummary.vital_signs?.recorded_at))}</p>
                </section>
                <ClinicalTriageResult
                  result={pendingSummary.triage_result_trace}
                  status={pendingSummary.triage_result_status}
                  noResultMessage="Triage result not available."
                  showSymptoms={false}
                />
              </div>
            )}
          </section>
        </div>
      )}
      </DashboardSectionProvider>
    </DashboardLayout>
  );
}

