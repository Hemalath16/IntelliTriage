
import { useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";

import {
  Activity,
  ArrowLeft,
  Search,
  UserRound,
  UserPlus,
  Eye,
  Printer,
  Users,
  X,
  CalendarDays,
  Phone,
  MapPin,
  Mail,
  RefreshCw,
  ClipboardList,
} from "lucide-react";

import { apiRequest } from "../services/api";
import "./RegisteredPatients.css";

function calculateAge(dateOfBirth) {
  if (!dateOfBirth) return "Not available";

  const birthDate = new Date(dateOfBirth);

  if (Number.isNaN(birthDate.getTime())) return "Not available";

  const today = new Date();
  let age = today.getFullYear() - birthDate.getFullYear();

  const monthDifference = today.getMonth() - birthDate.getMonth();

  if (
    monthDifference < 0 ||
    (monthDifference === 0 && today.getDate() < birthDate.getDate())
  ) {
    age--;
  }

  return age >= 0 ? age : "Not available";
}

function formatDate(date) {
  if (!date) return "Not provided";

  const parsedDate = new Date(date);

  if (Number.isNaN(parsedDate.getTime())) return date;

  return parsedDate.toLocaleDateString();
}

function getPatientName(patient) {
  return (
    `${patient.first_name || ""} ${patient.last_name || ""}`.trim() ||
    "Name not available"
  );
}

function extractPatients(response) {
  if (Array.isArray(response)) return response;
  if (Array.isArray(response?.patients)) return response.patients;
  if (Array.isArray(response?.data)) return response.data;
  if (Array.isArray(response?.data?.patients)) {
    return response.data.patients;
  }

  return [];
}

function extractVisits(response) {
  if (Array.isArray(response?.visits)) return response.visits;
  if (Array.isArray(response?.data?.visits)) {
    return response.data.visits;
  }
  if (Array.isArray(response?.data)) return response.data;

  return [];
}

function getAccessToken() {
  return (
    localStorage.getItem("access_token") ||
    localStorage.getItem("accessToken") ||
    ""
  );
}

function RegisteredPatients() {
  const navigate = useNavigate();

  const [patients, setPatients] = useState([]);
  const [searchTerm, setSearchTerm] = useState("");
  const [selectedPatient, setSelectedPatient] = useState(null);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [retryCount, setRetryCount] = useState(0);

  // Visit history states
  const [showVisitHistory, setShowVisitHistory] = useState(false);
  const [visits, setVisits] = useState([]);
  const [visitsLoading, setVisitsLoading] = useState(false);
  const [visitsError, setVisitsError] = useState("");
  const [visitRetryCount, setVisitRetryCount] = useState(0);

  // Retrieve registered patients.
  useEffect(() => {
    let isMounted = true;

    async function fetchPatients() {
      try {
        setLoading(true);
        setError("");

        const accessToken = getAccessToken();

        if (!accessToken) {
          throw new Error("Your session may have expired. Please log in again.");
        }

        const response = await apiRequest("/api/nurse/patients", {
          method: "GET",
          accessToken,
        });

        const patientRecords = extractPatients(response);

        if (isMounted) {
          setPatients(patientRecords);
        }
      } catch (err) {
        console.error("Failed to retrieve patients:", err);

        if (isMounted) {
          setPatients([]);

          if (err.status === 401) {
            setError("Your session may have expired. Please log in again.");
          } else if (err.status === 403) {
            setError("You do not have permission to access patient records.");
          } else {
            setError(
              err.message || "Unable to load patient records. Please try again."
            );
          }
        }
      } finally {
        if (isMounted) setLoading(false);
      }
    }

    fetchPatients();

    return () => {
      isMounted = false;
    };
  }, [retryCount]);

  // Retrieve visits for the selected patient using the patient UUID.
  useEffect(() => {
    if (!showVisitHistory || !selectedPatient?.id) return;

    let isMounted = true;

    async function fetchPatientVisits() {
      try {
        setVisitsLoading(true);
        setVisitsError("");
        setVisits([]);

        const accessToken = getAccessToken();

        if (!accessToken) {
          throw new Error("Your session may have expired. Please log in again.");
        }

        const endpoint =
          `/api/nurse/visits?patient_id=${encodeURIComponent(selectedPatient.id)}`;

        const response = await apiRequest(endpoint, {
          method: "GET",
          accessToken,
        });

        const patientVisits = extractVisits(response);

        if (isMounted) {
          setVisits(patientVisits);
        }
      } catch (err) {
        console.error("Failed to retrieve patient visits:", err);

        if (isMounted) {
          setVisits([]);

          if (err.status === 401) {
            setVisitsError("Your session may have expired. Please log in again.");
          } else if (err.status === 403) {
            setVisitsError("You do not have permission to view visit records.");
          } else if (err.status === 404) {
            setVisitsError("Visit records could not be found.");
          } else {
            setVisitsError(
              err.message || "Unable to load visit history. Please try again."
            );
          }
        }
      } finally {
        if (isMounted) setVisitsLoading(false);
      }
    }

    fetchPatientVisits();

    return () => {
      isMounted = false;
    };
  }, [selectedPatient?.id, showVisitHistory, visitRetryCount]);

  const clearSearch = () => {
    setSearchTerm("");
  };

  const filteredPatients = useMemo(() => {
    const search = searchTerm.toLowerCase().trim();

    if (!search) return patients;

    return patients.filter((patient) =>
      [
        patient.patient_code,
        patient.first_name,
        patient.last_name,
        patient.phone,
        patient.email,
        patient.gender,
        patient.address,
      ].some((value) =>
        String(value || "").toLowerCase().includes(search)
      )
    );
  }, [patients, searchTerm]);

  const handlePrint = (patient) => {
    setSelectedPatient(patient);

    setTimeout(() => {
      window.print();
    }, 300);
  };

  const handleCreateVisit = (patient) => {
    if (!patient?.id) {
      alert("Patient ID is missing. A valid patient record is required.");
      return;
    }

    navigate("/create-visit", {
      state: { patient },
    });
  };

  const handleViewVisitHistory = (patient) => {
    if (!patient?.id) {
      alert("Patient UUID is missing. Cannot retrieve visit history.");
      return;
    }

    setSelectedPatient(patient);
    setVisits([]);
    setVisitsError("");
    setVisitRetryCount(0);
    setShowVisitHistory(true);
  };

  const closePatientModal = () => {
    setSelectedPatient(null);
    setShowVisitHistory(false);
    setVisits([]);
    setVisitsError("");
  };

  const handleRetry = () => {
    setRetryCount((previous) => previous + 1);
  };

  const handleVisitRetry = () => {
    setVisitRetryCount((previous) => previous + 1);
  };

  return (
    <div className="registered-patients-page">

      <header className="registered-topbar">
        <div className="registered-brand">
          <div className="registered-brand-icon">
            <Activity size={25} />
          </div>

          <div>
            <h2>IntelliTriage</h2>
            <span>CLINICAL CARE SYSTEM</span>
          </div>
        </div>

        <button
          type="button"
          className="registered-back-button"
          onClick={() => navigate("/dashboard")}
        >
          <ArrowLeft size={17} />
          Dashboard
        </button>
      </header>

      <main className="registered-content">

        <div className="registered-heading">
          <div>
            <span className="registered-eyebrow">
              PATIENT MANAGEMENT
            </span>

            <h1>Registered Patients</h1>

            <p>
              View and search patient registration records.
            </p>
          </div>

          <button
            type="button"
            className="registered-add-button"
            onClick={() => navigate("/patient-registration")}
          >
            <UserPlus size={18} />
            Register New Patient
          </button>
        </div>

        <div className="registered-summary-card">
          <div className="registered-summary-icon">
            <Users size={25} />
          </div>

          <div>
            <span>Total Patients</span>
            <h2>{patients.length}</h2>
          </div>
        </div>

        <section className="registered-table-card">

          <div className="registered-table-heading">
            <div>
              <h3>Patient Records</h3>

              <p>
                Search using Patient Code, name, phone number,
                email, gender or address.
              </p>
            </div>

            <div className="registered-search">
              <Search size={18} />

              <input
                type="text"
                placeholder="Search name, code, phone, email..."
                value={searchTerm}
                onChange={(event) => setSearchTerm(event.target.value)}
                aria-label="Search registered patients"
              />

              {searchTerm && (
                <button
                  type="button"
                  className="registered-search-clear"
                  onClick={clearSearch}
                  aria-label="Clear patient search"
                  title="Clear search"
                >
                  <X size={16} />
                </button>
              )}
            </div>
          </div>

          {loading && (
            <div className="registered-empty">
              Loading registered patients...
            </div>
          )}

          {!loading && error && (
            <div className="registered-empty">
              <p>{error}</p>

              <button
                type="button"
                className="registered-add-button"
                onClick={handleRetry}
                style={{ marginTop: "12px" }}
              >
                <RefreshCw size={16} />
                Retry
              </button>

              {error.includes("log in") && (
                <button
                  type="button"
                  className="registered-back-button"
                  onClick={() => navigate("/login")}
                  style={{ margin: "10px auto 0" }}
                >
                  Go to Login
                </button>
              )}
            </div>
          )}

          {!loading && !error && (
            <>
              <div className="registered-table-wrapper">
                <table className="registered-table">
                  <thead>
                    <tr>
                      <th>Patient Code</th>
                      <th>Patient Name</th>
                      <th>Phone Number</th>
                      <th>Email</th>
                      <th>Gender</th>
                      <th>Date of Birth</th>
                      <th>Actions</th>
                    </tr>
                  </thead>

                  <tbody>
                    {filteredPatients.map((patient) => (
                      <tr key={patient.id}>
                        <td>
                          <span className="registered-id">
                            {patient.patient_code || "Not assigned"}
                          </span>
                        </td>

                        <td>
                          <div className="registered-name">
                            <div className="registered-avatar">
                              {patient.first_name?.charAt(0) || "P"}
                            </div>

                            <strong>{getPatientName(patient)}</strong>
                          </div>
                        </td>

                        <td>{patient.phone || "Not provided"}</td>
                        <td>{patient.email || "Not provided"}</td>
                        <td>{patient.gender || "Not provided"}</td>
                        <td>{formatDate(patient.date_of_birth)}</td>

                        <td>
                          <div className="registered-actions">
                            <button
                              type="button"
                              title="View patient"
                              aria-label="View patient details"
                              onClick={() => {
                                setSelectedPatient(patient);
                                setShowVisitHistory(false);
                              }}
                            >
                              <Eye size={17} />
                            </button>

                            <button
                              type="button"
                              title="View visit history"
                              aria-label={`View visit history for ${getPatientName(patient)}`}
                              onClick={() => handleViewVisitHistory(patient)}
                            >
                              <ClipboardList size={17} />
                            </button>

                            <button
                              type="button"
                              title="Create patient visit"
                              aria-label={`Create visit for ${getPatientName(patient)}`}
                              onClick={() => handleCreateVisit(patient)}
                            >
                              <CalendarDays size={17} />
                            </button>

                            <button
                              type="button"
                              title="Print patient details"
                              aria-label="Print patient details"
                              onClick={() => handlePrint(patient)}
                            >
                              <Printer size={17} />
                            </button>
                          </div>
                        </td>
                      </tr>
                    ))}

                    {filteredPatients.length === 0 && (
                      <tr>
                        <td colSpan="7" className="registered-empty">
                          {patients.length === 0
                            ? "No patient records are available yet."
                            : "No patients match your search. Try another search term."}
                        </td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>

              <div className="registered-table-footer">
                Showing {filteredPatients.length} of {patients.length} patients
              </div>
            </>
          )}
        </section>

        {selectedPatient && (
          <div
            className="patient-modal-overlay"
            onClick={closePatientModal}
          >
            <div
              className="patient-details-modal"
              onClick={(event) => event.stopPropagation()}
            >
              <div className="patient-modal-header">
                <div>
                  <span>
                    {showVisitHistory ? "PATIENT VISIT RECORDS" : "PATIENT PROFILE"}
                  </span>

                  <h2>
                    {showVisitHistory ? "Patient Visit History" : "Patient Details"}
                  </h2>
                </div>

                <button
                  type="button"
                  onClick={closePatientModal}
                  aria-label="Close patient details"
                >
                  <X size={21} />
                </button>
              </div>

              <div className="patient-modal-id">
                <span>Patient Code</span>

                <strong>
                  {selectedPatient.patient_code || "Not assigned"}
                </strong>
              </div>

              <div className="patient-modal-details">
                <div>
                  <UserRound size={17} />
                  <section>
                    <span>Patient Name</span>
                    <strong>{getPatientName(selectedPatient)}</strong>
                  </section>
                </div>

                <div>
                  <Phone size={17} />
                  <section>
                    <span>Phone Number</span>
                    <strong>{selectedPatient.phone || "Not provided"}</strong>
                  </section>
                </div>

                <div>
                  <Mail size={17} />
                  <section>
                    <span>Email Address</span>
                    <strong>{selectedPatient.email || "Not provided"}</strong>
                  </section>
                </div>

                <div>
                  <CalendarDays size={17} />
                  <section>
                    <span>Date of Birth</span>
                    <strong>{formatDate(selectedPatient.date_of_birth)}</strong>
                  </section>
                </div>

                <div>
                  <UserRound size={17} />
                  <section>
                    <span>Gender</span>
                    <strong>{selectedPatient.gender || "Not provided"}</strong>
                  </section>
                </div>

                <div>
                  <CalendarDays size={17} />
                  <section>
                    <span>Age</span>
                    <strong>
                      {calculateAge(selectedPatient.date_of_birth)}
                      {calculateAge(selectedPatient.date_of_birth) !== "Not available"
                        ? " years"
                        : ""}
                    </strong>
                  </section>
                </div>

                <div className="patient-modal-full">
                  <MapPin size={17} />
                  <section>
                    <span>Address</span>
                    <strong>{selectedPatient.address || "Not provided"}</strong>
                  </section>
                </div>
              </div>

              {showVisitHistory && (
                <section className="patient-visits-section">
                  <div className="patient-visits-heading">
                    <div>
                      <h3>Visit Records</h3>
                      <p>
                        Visit records associated with this patient.
                      </p>
                    </div>

                    <span className="patient-visits-count">
                      {visits.length} Visits
                    </span>
                  </div>

                  {visitsLoading && (
                    <div className="patient-visits-message">
                      Loading patient visit history...
                    </div>
                  )}

                  {!visitsLoading && visitsError && (
                    <div className="patient-visits-message patient-visits-error">
                      <p>{visitsError}</p>

                      <button
                        type="button"
                        onClick={handleVisitRetry}
                        className="patient-visit-retry"
                      >
                        <RefreshCw size={15} />
                        Retry
                      </button>
                    </div>
                  )}

                  {!visitsLoading && !visitsError && visits.length === 0 && (
                    <div className="patient-visits-message">
                      No visit records are available for this patient.
                    </div>
                  )}

                  {!visitsLoading && !visitsError && visits.length > 0 && (
                    <div className="patient-visits-list">
                      {visits.map((visit, index) => (
                        <article
                          className="patient-visit-card"
                          key={visit.id || visit.visit_id || index}
                        >
                          <div className="patient-visit-card-heading">
                            <strong>Visit {index + 1}</strong>

                            <span>
                              {visit.visit_type || "Type not specified"}
                            </span>
                          </div>

                          <div className="patient-visit-field">
                            <span>Visit UUID</span>
                            <strong>{visit.id || "Not available"}</strong>
                          </div>

                          <div className="patient-visit-field">
                            <span>Chief Complaint</span>
                            <strong>
                              {visit.chief_complaint || "Not provided"}
                            </strong>
                          </div>

                          <div className="patient-visit-field">
                            <span>Visit Date</span>
                            <strong>
                              {formatDate(
                                visit.created_at ||
                                visit.visit_date ||
                                visit.created_on
                              )}
                            </strong>
                          </div>
                        </article>
                      ))}
                    </div>
                  )}
                </section>
              )}

              <div className="patient-modal-footer">
                <button
                  type="button"
                  className="patient-modal-close"
                  onClick={closePatientModal}
                >
                  Close
                </button>

                {!showVisitHistory && (
                  <>
                    <button
                      type="button"
                      className="patient-modal-print"
                      onClick={() => handlePrint(selectedPatient)}
                    >
                      <Printer size={17} />
                      Print Details
                    </button>

                    <button
                      type="button"
                      className="patient-modal-print"
                      onClick={() => handleCreateVisit(selectedPatient)}
                    >
                      <CalendarDays size={17} />
                      Create Visit
                    </button>
                  </>
                )}

                {!showVisitHistory && (
                  <button
                    type="button"
                    className="patient-modal-history"
                    onClick={() => handleViewVisitHistory(selectedPatient)}
                  >
                    <ClipboardList size={17} />
                    Visit History
                  </button>
                )}
              </div>
            </div>
          </div>
        )}

        {selectedPatient && (
          <div className="patient-print-only">
            <h1>IntelliTriage</h1>
            <h2>Patient Details</h2>
            <hr />

            <h3>
              Patient Code: {selectedPatient.patient_code || "Not assigned"}
            </h3>

            <p>
              <strong>Patient Name:</strong> {getPatientName(selectedPatient)}
            </p>

            <p>
              <strong>Phone Number:</strong> {selectedPatient.phone || "Not provided"}
            </p>

            <p>
              <strong>Email:</strong> {selectedPatient.email || "Not provided"}
            </p>

            <p>
              <strong>Gender:</strong> {selectedPatient.gender || "Not provided"}
            </p>

            <p>
              <strong>Date of Birth:</strong> {formatDate(selectedPatient.date_of_birth)}
            </p>

            <p>
              <strong>Age:</strong> {calculateAge(selectedPatient.date_of_birth)}
            </p>

            <p>
              <strong>Address:</strong> {selectedPatient.address || "Not provided"}
            </p>

            <p>
              <strong>Record Created:</strong> {formatDate(selectedPatient.created_at)}
            </p>

            <hr />

            <p>
              This document displays patient registration information.
            </p>
          </div>
        )}
      </main>
    </div>
  );
}

export default RegisteredPatients;
