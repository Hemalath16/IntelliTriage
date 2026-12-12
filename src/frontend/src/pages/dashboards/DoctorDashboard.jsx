
import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import DoctorMlPredictionHistory from "../../components/DoctorMlPredictionHistory";

import {
  Activity,
  ArrowRight,
  BrainCircuit,
  CalendarClock,
  CheckCircle,
  ClipboardCheck,
  ClipboardList,
  RefreshCw,
  ShieldCheck,
  Users,
  XCircle
} from "lucide-react";

import DashboardLayout from "./DashboardLayout";
import { apiRequest } from "../../services/api";
import "./DoctorDashboard.css";


const MENU_ITEMS = [
  { name: "Overview", icon: Activity, path: "/dashboard" },
  { name: "Patient Records", icon: Users, path: "/registered-patients" },
  { name: "Assessment History", icon: ClipboardList, path: "/assessment-history" },
  { name: "AI Triage Results", icon: BrainCircuit, path: "/ai-triage-results" },
  { name: "My Availability", icon: CalendarClock, path: "/doctor/availability" }
];


function formatDate(value) {
  if (!value) return "Not recorded";

  const date = new Date(value);

  if (Number.isNaN(date.getTime())) {
    return "Not recorded";
  }

  return date.toLocaleString("en-IN", {
    day: "2-digit",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit"
  });
}


function getPatientName(patient) {
  return (
    `${patient?.first_name || ""} ${patient?.last_name || ""}`.trim()
    || "Patient name unavailable"
  );
}


function statusClass(status) {
  return String(status || "UNKNOWN").toLowerCase();
}


export default function DoctorDashboard({
  staffName = "Doctor"
}) {
  const navigate = useNavigate();

  const [assignments, setAssignments] = useState([]);
  const [loading, setLoading] = useState(true);
  const [busyId, setBusyId] = useState("");
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  const token = sessionStorage.getItem(
    "intellitriage_access_token"
  );


  const loadAssignments = useCallback(async () => {
    if (!token) {
      navigate("/login", { replace: true });
      return;
    }

    try {
      setLoading(true);
      setError("");

      const response = await apiRequest(
        "/api/doctor/assignments/me",
        { accessToken: token }
      );

      setAssignments(
        Array.isArray(response?.assignments)
          ? response.assignments
          : []
      );

    } catch (err) {
      setError(
        err.message || "Unable to load doctor assignments."
      );

      if (err.status === 401 || err.status === 403) {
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
    const timeoutId = window.setTimeout(() => {
      void loadAssignments();
    }, 0);

    return () => window.clearTimeout(timeoutId);
  }, [loadAssignments]);


  const respondToAssignment = async (
    assignment,
    decision
  ) => {
    if (!assignment?.id) {
      setError("Assignment ID is missing.");
      return;
    }

    const confirmed = window.confirm(
      decision === "ACCEPTED"
        ? "Accept this patient assignment?"
        : "Decline this patient assignment?"
    );

    if (!confirmed) return;

    try {
      setBusyId(assignment.id);
      setError("");
      setMessage("");

      const response = await apiRequest(
        `/api/doctor/assignments/${encodeURIComponent(assignment.id)}/respond`,
        {
          method: "PATCH",
          accessToken: token,
          body: {
            decision,
            note: null
          }
        }
      );

      setMessage(
        response?.message || `Assignment ${decision.toLowerCase()}.`
      );

      await loadAssignments();

    } catch (err) {
      setError(
        err.message || "Unable to update assignment."
      );
    } finally {
      setBusyId("");
    }
  };


  const openClinicalReview = (assignment) => {
    if (!assignment?.id) {
      setError("Assignment ID is missing.");
      return;
    }

    navigate(
      `/doctor/assignments/${encodeURIComponent(assignment.id)}/review`,
      {
        state: {
          assignment
        }
      }
    );
  };


  const pendingCount = assignments.filter(
    item => item.assignment_status === "REQUESTED"
  ).length;

  const acceptedCount = assignments.filter(
    item => item.assignment_status === "ACCEPTED"
  ).length;

  const completedCount = assignments.filter(
    item => item.assignment_status === "COMPLETED"
  ).length;


  return (
    <DashboardLayout
      role="Doctor"
      staffName={staffName}
      menuItems={MENU_ITEMS}
    >

      <div className="doctor-dashboard">

        <header className="doctor-dashboard-hero">
          <div>
            <span className="doctor-eyebrow">
              DOCTOR / CLINICAL WORKSPACE
            </span>

            <h1>Welcome back, Dr. {staffName}</h1>

            <p>
              Review assigned patients, respond to referrals
              and record clinical feedback.
            </p>
          </div>

          <button
            type="button"
            className="doctor-refresh-button"
            onClick={loadAssignments}
            disabled={loading}
          >
            <RefreshCw size={17} />
            {loading ? "Refreshing..." : "Refresh"}
          </button>
        </header>


        {error && (
          <div className="doctor-alert error" role="alert">
            {error}
          </div>
        )}

        {message && (
          <div className="doctor-alert success" role="status">
            {message}
          </div>
        )}


        <section className="doctor-stat-grid">

          <article className="doctor-stat-card">
            <ClipboardList size={23} />
            <span>Pending requests</span>
            <strong>{loading ? "—" : pendingCount}</strong>
          </article>

          <article className="doctor-stat-card">
            <ClipboardCheck size={23} />
            <span>Accepted assignments</span>
            <strong>{loading ? "—" : acceptedCount}</strong>
          </article>

          <article className="doctor-stat-card">
            <CheckCircle size={23} />
            <span>Completed assignments</span>
            <strong>{loading ? "—" : completedCount}</strong>
          </article>

        </section>


        <section className="doctor-section">

          <div className="doctor-section-heading">
            <div>
              <span>REFERRAL MANAGEMENT</span>
              <h2>Patient assignment requests</h2>
              <p>
                Requests sent by nurses through the approved
                speciality-routing workflow.
              </p>
            </div>

            <button
              type="button"
              onClick={loadAssignments}
              disabled={loading}
            >
              <RefreshCw size={16} />
              Refresh list
            </button>
          </div>


          {loading ? (
            <div className="doctor-empty">
              Loading assignment requests...
            </div>
          ) : assignments.length === 0 ? (
            <div className="doctor-empty">
              <ClipboardList size={32} />
              <strong>No assignment requests</strong>
              <p>
                New nurse referrals will appear here.
              </p>
            </div>
          ) : (

            <div className="doctor-assignment-list">

              {assignments.map(assignment => {
                const patient = assignment.patient || {};
                const status = assignment.assignment_status;
                const isBusy = busyId === assignment.id;

                return (
                  <article
                    className="doctor-assignment-card"
                    key={assignment.id}
                  >

                    <div className="doctor-assignment-top">
                      <div>
                        <span className="doctor-patient-code">
                          {patient.patient_code || "Patient code unavailable"}
                        </span>

                        <h3>{getPatientName(patient)}</h3>
                      </div>

                      <span
                        className={`doctor-assignment-status ${statusClass(status)}`}
                      >
                        {status || "UNKNOWN"}
                      </span>
                    </div>


                    <div className="doctor-assignment-details">

                      <div>
                        <span>Department</span>
                        <strong>
                          {assignment.department || "Not specified"}
                        </strong>
                      </div>

                      <div>
                        <span>Speciality</span>
                        <strong>
                          {assignment.speciality || "Not specified"}
                        </strong>
                      </div>

                      <div>
                        <span>Presentation</span>
                        <strong>
                          {assignment.presentation_key || "Not specified"}
                        </strong>
                      </div>

                      <div>
                        <span>Requested on</span>
                        <strong>
                          {formatDate(assignment.created_at)}
                        </strong>
                      </div>

                    </div>


                    <div className="doctor-assignment-reason">
                      <strong>Routing reason</strong>
                      <p>
                        {assignment.routing_reason || "No routing reason recorded."}
                      </p>
                    </div>


                    <div className="doctor-assignment-actions">

                      {status === "REQUESTED" && (
                        <>
                          <button
                            type="button"
                            className="doctor-accept-button"
                            disabled={isBusy}
                            onClick={() =>
                              respondToAssignment(
                                assignment,
                                "ACCEPTED"
                              )
                            }
                          >
                            <CheckCircle size={16} />
                            {isBusy ? "Processing..." : "Accept"}
                          </button>

                          <button
                            type="button"
                            className="doctor-decline-button"
                            disabled={isBusy}
                            onClick={() =>
                              respondToAssignment(
                                assignment,
                                "DECLINED"
                              )
                            }
                          >
                            <XCircle size={16} />
                            Decline
                          </button>
                        </>
                      )}


                      {status === "ACCEPTED" && (
                        <button
                          type="button"
                          className="doctor-review-button"
                          onClick={() =>
                            openClinicalReview(assignment)
                          }
                        >
                          <ClipboardCheck size={16} />
                          Open clinical review
                          <ArrowRight size={16} />
                        </button>
                      )}


                      {status === "COMPLETED" && (
                        <span className="doctor-completed-note">
                          Assignment completed
                        </span>
                      )}


                      {status === "DECLINED" && (
                        <span className="doctor-declined-note">
                          Assignment declined
                        </span>
                      )}

                    </div>

                  </article>
                );
              })}

            </div>
          )}

        </section>
        <DoctorMlPredictionHistory />


        <section className="doctor-section doctor-availability-panel">

          <div>
            <ShieldCheck size={23} />

            <div>
              <h2>Doctor availability</h2>
              <p>
                Keep your current availability and weekly
                schedule updated for nurse-facing recommendations.
              </p>
            </div>
          </div>

          <button
            type="button"
            onClick={() => navigate("/doctor/availability")}
          >
            Manage availability
            <ArrowRight size={16} />
          </button>

        </section>


        <section className="doctor-safety-note">
          <ShieldCheck size={21} />

          <p>
            IntelliTriage supports clinical decision-making
            and does not replace professional medical judgement.
            Doctors remain responsible for their clinical decisions.
            Draft evaluator findings must not be treated as a
            validated diagnosis or final urgency classification.
          </p>
        </section>

      </div>

    </DashboardLayout>
  );
}
