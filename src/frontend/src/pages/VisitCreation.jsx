
import { useCallback, useEffect, useMemo, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";

import {
  ArrowLeft,
  ArrowRight,
  CalendarDays,
  ClipboardList,
  Plus,
  Search,
  UserRound,
  RefreshCw,
  X,
  CheckCircle,
  AlertCircle,
  Clock,
} from "lucide-react";

import { apiRequest } from "../services/api";
import "./VisitCreation.css";

// --------------------------------------------------
// HELPERS
// --------------------------------------------------

function getAccessToken() {
  return sessionStorage.getItem("intellitriage_access_token") || "";
}

function getPatientName(patient) {
  if (!patient) return "Unknown patient";

  const fullName = [
    patient.first_name || "",
    patient.last_name || "",
  ]
    .join(" ")
    .trim();

  return fullName || patient.full_name || patient.name || "Unknown patient";
}

function formatDate(value) {
  if (!value) return "Date not recorded";

  const date = new Date(value);

  if (Number.isNaN(date.getTime())) {
    return "Date not recorded";
  }

  return date.toLocaleString("en-IN", {
    day: "2-digit",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function extractList(response, key) {
  if (Array.isArray(response)) return response;
  if (Array.isArray(response?.[key])) return response[key];
  if (Array.isArray(response?.data?.[key])) return response.data[key];
  if (Array.isArray(response?.data)) return response.data;
  if (Array.isArray(response?.[key]?.data)) return response[key].data;

  return [];
}

// --------------------------------------------------
// MAIN COMPONENT
// --------------------------------------------------

export default function VisitCreation() {
  const navigate = useNavigate();
  const location = useLocation();

  const initialPatient = location.state?.patient || null;

  const [visits, setVisits] = useState([]);
  const [patients, setPatients] = useState([]);

  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);

  const [search, setSearch] = useState("");
  const [patientSearch, setPatientSearch] = useState("");

  const [showCreateForm, setShowCreateForm] = useState(false);
  const [selectedPatientId, setSelectedPatientId] = useState(
    initialPatient?.id || ""
  );

  const [chiefComplaint, setChiefComplaint] = useState("");
  const [visitType, setVisitType] = useState("");

  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  // Create a lookup table so each visit can display its patient details.
  const patientMap = useMemo(() => {
    return new Map(
      patients
        .filter((patient) => patient?.id)
        .map((patient) => [String(patient.id), patient])
    );
  }, [patients]);

  // ------------------------------------------------
  // LOAD VISITS AND REGISTERED PATIENTS
  // ------------------------------------------------

  const loadData = useCallback(async () => {
    const token = getAccessToken();

    if (!token) {
      navigate("/login", { replace: true });
      return;
    }

    setLoading(true);
    setError("");

    try {
      const [visitResponse, patientResponse] = await Promise.all([
        apiRequest("/api/nurse/visits", {
          method: "GET",
          accessToken: token,
        }),
        apiRequest("/api/nurse/patients", {
          method: "GET",
          accessToken: token,
        }),
      ]);

      const patientList = extractList(patientResponse, "patients");
      const visitList = extractList(visitResponse, "visits");

      setPatients(patientList);

      // Attach patient details to each visit using patient_id.
      const patientLookup = new Map(
        patientList
          .filter((patient) => patient?.id)
          .map((patient) => [String(patient.id), patient])
      );

      const visitsWithPatients = visitList.map((visit) => {
        const relatedPatient =
          visit.patient ||
          patientLookup.get(String(visit.patient_id || ""));

        return {
          ...visit,
          id: visit.id || visit.visit_id,
          patient: relatedPatient || null,
        };
      });

      setVisits(
        visitsWithPatients.filter((visit) => visit.id)
      );
    } catch (err) {
      console.error("Unable to load nurse visits:", err);

      if (err?.status === 401) {
        sessionStorage.removeItem("intellitriage_access_token");
        sessionStorage.removeItem("intellitriage_refresh_token");
        sessionStorage.removeItem("intellitriage_staff");
        navigate("/login", { replace: true });
        return;
      }

      setError(
        err?.message ||
          "Unable to load visits and patients. Please try again."
      );
    } finally {
      setLoading(false);
    }
  }, [navigate]);

  useEffect(() => {
    const timeoutId = window.setTimeout(() => {
      void loadData();
    }, 0);

    return () => window.clearTimeout(timeoutId);
  }, [loadData]);

  // ------------------------------------------------
  // FILTER VISITS
  // ------------------------------------------------

  const filteredVisits = useMemo(() => {
    const searchValue = search.trim().toLowerCase();

    if (!searchValue) return visits;

    return visits.filter((visit) => {
      const patient = visit.patient || {};

      const searchableValues = [
        getPatientName(patient),
        patient.patient_code,
        patient.id,
        visit.id,
        visit.patient_id,
        visit.chief_complaint,
        visit.visit_type,
      ];

      return searchableValues.some((value) =>
        String(value || "").toLowerCase().includes(searchValue)
      );
    });
  }, [visits, search]);

  // ------------------------------------------------
  // FILTER REGISTERED PATIENTS FOR NEW VISIT
  // ------------------------------------------------

  const filteredPatients = useMemo(() => {
    const searchValue = patientSearch.trim().toLowerCase();

    if (!searchValue) return patients;

    return patients.filter((patient) => {
      return [
        getPatientName(patient),
        patient.patient_code,
        patient.id,
      ].some((value) =>
        String(value || "").toLowerCase().includes(searchValue)
      );
    });
  }, [patients, patientSearch]);

  // ------------------------------------------------
  // CREATE FORM CONTROLS
  // ------------------------------------------------

  const openCreateForm = () => {
    setError("");
    setSuccess("");
    setPatientSearch("");
    setChiefComplaint("");
    setVisitType("");
    setSelectedPatientId(initialPatient?.id || "");
    setShowCreateForm(true);
  };

  const closeCreateForm = () => {
    if (submitting) return;

    setShowCreateForm(false);
    setError("");
    setPatientSearch("");
  };

  // ------------------------------------------------
  // CREATE NEW VISIT
  // ------------------------------------------------

  const handleCreateVisit = async (event) => {
    event.preventDefault();

    if (submitting) return;

    setError("");
    setSuccess("");

    if (!selectedPatientId) {
      setError("Please select a patient.");
      return;
    }

    if (!chiefComplaint.trim()) {
      setError("Chief complaint is required.");
      return;
    }

    if (chiefComplaint.trim().length > 1000) {
      setError("Chief complaint must not exceed 1000 characters.");
      return;
    }

    const token = getAccessToken();

    if (!token) {
      navigate("/login", { replace: true });
      return;
    }

    setSubmitting(true);

    try {
      const requestBody = {
        patient_id: selectedPatientId,
        chief_complaint: chiefComplaint.trim(),
      };

      if (visitType.trim()) {
        requestBody.visit_type = visitType.trim();
      }

      const response = await apiRequest("/api/nurse/visits", {
        method: "POST",
        body: requestBody,
        accessToken: token,
      });

      const savedVisit =
        response?.visit?.[0] ||
        response?.visit ||
        response?.data?.visit?.[0] ||
        response?.data?.visit ||
        response?.data ||
        null;

      const savedVisitId =
        response?.visit_id ||
        response?.data?.visit_id ||
        savedVisit?.id ||
        savedVisit?.visit_id;

      if (!savedVisitId) {
        throw new Error(
          "The server response did not contain a Visit ID. Please check the backend response."
        );
      }

      setShowCreateForm(false);
      setChiefComplaint("");
      setVisitType("");
      setSelectedPatientId("");
      setPatientSearch("");

      await loadData();

      setSuccess(
        `Visit created successfully. Visit ID: ${savedVisitId}`
      );
    } catch (err) {
      console.error("Create visit error:", err);

      if (err?.status === 401) {
        sessionStorage.removeItem("intellitriage_access_token");
        sessionStorage.removeItem("intellitriage_refresh_token");
        sessionStorage.removeItem("intellitriage_staff");

        navigate("/login", { replace: true });
        return;
      }

      setError(err?.message || "Unable to create the visit.");
    } finally {
      setSubmitting(false);
    }
  };

  // ------------------------------------------------
  // OPEN EXISTING VISIT
  // ------------------------------------------------

  const openVisit = (visit) => {
    if (!visit?.id || !visit?.patient) {
      setError(
        "Patient details are unavailable for this visit. Refresh the page and try again."
      );
      return;
    }

    navigate("/symptom-assessment", {
      state: {
        patient: visit.patient,
        visit_id: visit.id,
        visit,
      },
    });
  };

  // ------------------------------------------------
  // RENDER
  // ------------------------------------------------

  return (
    <div className="visit-page">
      <main className="visit-container">
        {/* HEADER */}

        <header className="visit-header">
          <button
            type="button"
            className="visit-back-button"
            onClick={() => navigate("/dashboard")}
          >
            <ArrowLeft size={18} />
            Back to Dashboard
          </button>

          <div className="visit-title">
            <div className="visit-title-icon">
              <ClipboardList size={27} />
            </div>

            <div>
              <span className="visit-eyebrow">
                PATIENT MANAGEMENT
              </span>

              <h1>Created Visits</h1>

              <p>
                View and manage patient visits created in IntelliTriage.
              </p>
            </div>
          </div>
        </header>

        {/* SUMMARY */}

        <section className="visit-summary-grid">
          <article className="visit-summary-card">
            <span className="visit-summary-icon">
              <ClipboardList size={22} />
            </span>

            <div>
              <small>Total visits created</small>
              <strong>{loading ? "—" : visits.length}</strong>
            </div>
          </article>

          <article className="visit-summary-card">
            <span className="visit-summary-icon">
              <UserRound size={22} />
            </span>

            <div>
              <small>Patients with visits</small>
              <strong>
                {loading
                  ? "—"
                  : new Set(
                      visits.map((visit) => visit.patient_id)
                    ).size}
              </strong>
            </div>
          </article>

          <article className="visit-summary-card">
            <span className="visit-summary-icon">
              <CalendarDays size={22} />
            </span>

            <div>
              <small>Today's visits</small>
              <strong>
                {loading
                  ? "—"
                  : visits.filter((visit) => {
                      const value =
                        visit.visit_date || visit.created_at;

                      if (!value) return false;

                      return (
                        new Date(value).toDateString() ===
                        new Date().toDateString()
                      );
                    }).length}
              </strong>
            </div>
          </article>
        </section>

        {/* CREATED VISITS LIST */}

        <section className="visit-list-panel">
          <div className="visit-list-heading">
            <div>
              <span className="visit-eyebrow">
                PATIENT CARE
              </span>

              <h2>Previously Created Visits</h2>

              <p>
                Only patients with an existing visit are displayed here.
              </p>
            </div>

            <button
              type="button"
              className="visit-submit-button"
              onClick={openCreateForm}
            >
              <Plus size={19} />
              Create New Visit
            </button>
          </div>

          {/* SEARCH AND REFRESH */}

          <div className="visit-search-toolbar">
            <label className="visit-search-box">
              <Search size={19} />

              <input
                type="search"
                value={search}
                onChange={(event) => setSearch(event.target.value)}
                placeholder="Search patient name, patient ID, visit ID or complaint..."
              />

              {search && (
                <button
                  type="button"
                  onClick={() => setSearch("")}
                  aria-label="Clear search"
                >
                  <X size={17} />
                </button>
              )}
            </label>

            <button
              type="button"
              className="visit-refresh-button"
              onClick={loadData}
              disabled={loading}
            >
              <RefreshCw
                size={17}
                className={loading ? "visit-spin" : ""}
              />
              Refresh
            </button>
          </div>

          {/* ALERTS */}

          {error && (
            <div className="visit-error" role="alert">
              <AlertCircle size={18} />
              {error}

              <button
                type="button"
                onClick={() => setError("")}
                aria-label="Dismiss error"
              >
                <X size={16} />
              </button>
            </div>
          )}

          {success && (
            <div className="visit-success-message" role="status">
              <CheckCircle size={18} />
              {success}

              <button
                type="button"
                onClick={() => setSuccess("")}
                aria-label="Dismiss success message"
              >
                <X size={16} />
              </button>
            </div>
          )}

          {/* LOADING OR VISIT LIST */}

          {loading ? (
            <div className="visit-empty-state">
              <RefreshCw size={28} className="visit-spin" />
              <strong>Loading created visits...</strong>
              <p>Retrieving visit records from the backend.</p>
            </div>
          ) : filteredVisits.length === 0 ? (
            <div className="visit-empty-state">
              <ClipboardList size={38} />

              <h3>
                {visits.length === 0
                  ? "No Visits Created Yet"
                  : "No Matching Visits"}
              </h3>

              <p>
                {visits.length === 0
                  ? "Newly created patient visits will appear here."
                  : "Try another patient name, Visit ID or search term."}
              </p>

              {visits.length === 0 && (
                <button
                  type="button"
                  className="visit-submit-button"
                  onClick={openCreateForm}
                >
                  <Plus size={18} />
                  Create First Visit
                </button>
              )}
            </div>
          ) : (
            <div className="visit-table-wrapper">
              <table className="visit-table">
                <thead>
                  <tr>
                    <th>Patient Details</th>
                    <th>Visit ID</th>
                    <th>Chief Complaint</th>
                    <th>Visit Type</th>
                    <th>Visit Date</th>
                    <th>Action</th>
                  </tr>
                </thead>

                <tbody>
                  {filteredVisits.map((visit) => (
                    <tr key={visit.id}>
                      <td>
                        <div className="visit-patient-cell">
                          <span className="visit-avatar">
                            <UserRound size={19} />
                          </span>

                          <div>
                            <strong>
                              {getPatientName(visit.patient)}
                            </strong>

                            <small>
                              {visit.patient?.patient_code ||
                                "Patient code unavailable"}
                            </small>
                          </div>
                        </div>
                      </td>

                      <td>
                        <span className="visit-id-text">
                          {visit.id}
                        </span>
                      </td>

                      <td>
                        {visit.chief_complaint || "Not recorded"}
                      </td>

                      <td>
                        {visit.visit_type || "Not specified"}
                      </td>

                      <td>
                        <span className="visit-date-cell">
                          <Clock size={15} />
                          {formatDate(
                            visit.visit_date || visit.created_at
                          )}
                        </span>
                      </td>

                      <td>
                        <button
                          type="button"
                          className="visit-open-button"
                          onClick={() => openVisit(visit)}
                          disabled={!visit.patient}
                        >
                          Open Visit
                          <ArrowRight size={15} />
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          <div className="visit-list-footer">
            Showing {filteredVisits.length} of {visits.length} created visits
          </div>
        </section>

        {/* CREATE NEW VISIT MODAL */}

        {showCreateForm && (
          <div
            className="visit-modal-overlay"
            onMouseDown={(event) => {
              if (
                event.target === event.currentTarget &&
                !submitting
              ) {
                closeCreateForm();
              }
            }}
          >
            <section
              className="visit-create-modal"
              role="dialog"
              aria-modal="true"
              aria-labelledby="create-visit-title"
            >
              <div className="visit-modal-heading">
                <div>
                  <span className="visit-eyebrow">
                    NEW PATIENT VISIT
                  </span>

                  <h2 id="create-visit-title">
                    Create New Visit
                  </h2>

                  <p>
                    Select a registered patient and enter visit details.
                  </p>
                </div>

                <button
                  type="button"
                  className="visit-modal-close"
                  onClick={closeCreateForm}
                  disabled={submitting}
                  aria-label="Close form"
                >
                  <X size={21} />
                </button>
              </div>

              <form
                onSubmit={handleCreateVisit}
                className="visit-create-form"
              >
                {/* PATIENT SELECTION */}

                <div className="visit-field">
                  <label htmlFor="visit-patient-search">
                    Select Patient <span>*</span>
                  </label>

                  <label className="visit-search-box">
                    <Search size={18} />

                    <input
                      id="visit-patient-search"
                      type="search"
                      value={patientSearch}
                      onChange={(event) =>
                        setPatientSearch(event.target.value)
                      }
                      placeholder="Search registered patients..."
                    />
                  </label>

                  <select
                    value={selectedPatientId}
                    onChange={(event) =>
                      setSelectedPatientId(event.target.value)
                    }
                    required
                    disabled={submitting}
                  >
                    <option value="">
                      Select a patient
                    </option>

                    {filteredPatients.map((patient) => (
                      <option
                        key={patient.id}
                        value={patient.id}
                      >
                        {getPatientName(patient)} -{" "}
                        {patient.patient_code || "No patient code"}
                      </option>
                    ))}
                  </select>

                  {selectedPatientId && (
                    <div className="visit-selected-patient">
                      <UserRound size={18} />

                      <span>
                        Selected:{" "}
                        {getPatientName(
                          patientMap.get(String(selectedPatientId))
                        )}
                      </span>
                    </div>
                  )}
                </div>

                {/* CHIEF COMPLAINT */}

                <div className="visit-field">
                  <label htmlFor="visit-chief-complaint">
                    Chief Complaint <span>*</span>
                  </label>

                  <textarea
                    id="visit-chief-complaint"
                    value={chiefComplaint}
                    onChange={(event) =>
                      setChiefComplaint(event.target.value)
                    }
                    placeholder="Enter the patient's reported reason for visiting..."
                    rows={4}
                    maxLength={1000}
                    required
                    disabled={submitting}
                  />

                  <small>
                    {chiefComplaint.length}/1000 characters
                  </small>
                </div>

                {/* VISIT TYPE */}

                <div className="visit-field">
                  <label htmlFor="visit-type">
                    Visit Type
                    <span className="optional-label">
                      Optional
                    </span>
                  </label>

                  <input
                    id="visit-type"
                    type="text"
                    value={visitType}
                    onChange={(event) =>
                      setVisitType(event.target.value)
                    }
                    placeholder="Enter visit type if known"
                    disabled={submitting}
                  />
                </div>

                {error && (
                  <div className="visit-error" role="alert">
                    <AlertCircle size={18} />
                    {error}
                  </div>
                )}

                <div className="visit-modal-actions">
                  <button
                    type="button"
                    className="visit-reset-button"
                    onClick={closeCreateForm}
                    disabled={submitting}
                  >
                    Cancel
                  </button>

                  <button
                    type="submit"
                    className="visit-submit-button"
                    disabled={submitting || patients.length === 0}
                  >
                    {submitting ? (
                      <>
                        <RefreshCw
                          size={17}
                          className="visit-spin"
                        />
                        Creating...
                      </>
                    ) : (
                      <>
                        <Plus size={18} />
                        Create Visit
                      </>
                    )}
                  </button>
                </div>
              </form>
            </section>
          </div>
        )}
      </main>
    </div>
  );
}
