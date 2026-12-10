
import { useCallback, useEffect, useMemo, useState } from "react";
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
  Download,
  Filter,
  ChevronLeft,
  ChevronRight,
  FileText
} from "lucide-react";

import { apiRequest } from "../services/api";
import "./RegisteredPatients.css";

const PAGE_SIZE = 10;

function getStaffSession() {
  try {
    return JSON.parse(
      sessionStorage.getItem("intellitriage_staff") || "{}"
    );
  } catch {
    return {};
  }
}

function formatDate(value) {
  if (!value) return "Not provided";

  const date = new Date(value);

  if (Number.isNaN(date.getTime())) {
    return "Not provided";
  }

  return date.toLocaleDateString("en-IN", {
    day: "2-digit",
    month: "short",
    year: "numeric"
  });
}

function calculateAge(value) {
  if (!value) return "Not available";

  const birth = new Date(value);

  if (Number.isNaN(birth.getTime())) {
    return "Not available";
  }

  const today = new Date();

  let age = today.getFullYear() - birth.getFullYear();

  if (
    today.getMonth() < birth.getMonth() ||
    (
      today.getMonth() === birth.getMonth() &&
      today.getDate() < birth.getDate()
    )
  ) {
    age--;
  }

  return age >= 0 ? age : "Not available";
}

function patientName(patient) {
  return (
    `${patient.first_name || ""} ${patient.last_name || ""}`.trim() ||
    "Name not available"
  );
}

function PatientDetails({
  patient,
  onClose,
  onPrint,
  canCreateVisit,
  onCreateVisit
}) {
  if (!patient) return null;

  const fields = [
    [UserRound, "Patient name", patientName(patient)],
    [Phone, "Phone number", patient.phone || "Not provided"],
    [Mail, "Email address", patient.email || "Not provided"],
    [CalendarDays, "Date of birth", formatDate(patient.date_of_birth)],
    [UserRound, "Gender", patient.gender || "Not provided"],
    [CalendarDays, "Age", `${calculateAge(patient.date_of_birth)} years`],
    [MapPin, "Address", patient.address || "Not provided"],
    [CalendarDays, "Registered on", formatDate(patient.created_at)]
  ];

  return (
    <div
      className="patient-modal-overlay"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) {
          onClose();
        }
      }}
    >
      <section
        className="patient-details-modal"
        role="dialog"
        aria-modal="true"
        aria-labelledby="patient-modal-title"
      >
        <header className="patient-modal-header">
          <div>
            <span>PATIENT REGISTRATION RECORD</span>
            <h2 id="patient-modal-title">Patient Details</h2>
          </div>

          <button
            type="button"
            onClick={onClose}
            aria-label="Close patient details"
          >
            <X size={20} />
          </button>
        </header>

        <div className="patient-modal-id">
          <span>Patient Code</span>
          <strong>
            {patient.patient_code || "Not assigned"}
          </strong>
        </div>

        <div className="patient-modal-details">
          {fields.map(([Icon, label, value]) => (
            <div key={label}>
              <Icon size={17} />

              <section>
                <span>{label}</span>
                <strong>{value}</strong>
              </section>
            </div>
          ))}
        </div>

        <footer className="patient-modal-footer">
          <button
            type="button"
            className="patient-modal-close"
            onClick={onClose}
          >
            Close
          </button>

          <button
            type="button"
            className="patient-modal-print"
            onClick={onPrint}
          >
            <Printer size={16} />
            Print
          </button>

          {canCreateVisit && (
            <button
              type="button"
              className="patient-modal-create"
              onClick={onCreateVisit}
            >
              <CalendarDays size={16} />
              Create Visit
            </button>
          )}
        </footer>
      </section>
    </div>
  );
}

export default function RegisteredPatients() {
  const navigate = useNavigate();

  const token = sessionStorage.getItem(
    "intellitriage_access_token"
  );

  const staff = getStaffSession();

  const role = String(staff.role || "").toLowerCase();

  const isAdmin = role === "admin";
  const canRegister = role === "receptionist";
  const canCreateVisit = role === "nurse" || role === "doctor";

  // Admin uses the protected admin API.
  // Existing staff use the existing nurse patient API.
  const endpoint = isAdmin
    ? "/api/admin/patients"
    : "/api/nurse/patients";

  const [patients, setPatients] = useState([]);
  const [searchTerm, setSearchTerm] = useState("");
  const [genderFilter, setGenderFilter] = useState("all");
  const [sort, setSort] = useState("newest");

  const [selectedPatient, setSelectedPatient] = useState(null);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [retryCount, setRetryCount] = useState(0);

  const [page, setPage] = useState(1);

  const fetchPatients = useCallback(async () => {
    if (!token) {
      navigate("/login", { replace: true });
      return;
    }

    setLoading(true);
    setError("");

    try {
      const response = await apiRequest(endpoint, {
        method: "GET",
        accessToken: token
      });

      if (!Array.isArray(response?.patients)) {
        throw new Error(
          "The server returned an unexpected patient response."
        );
      }

      setPatients(response.patients);

    } catch (err) {
      console.error("PATIENT DIRECTORY ERROR:", err);

      setPatients([]);

      if (err.status === 401) {
        setError("Your session has expired. Please log in again.");

        sessionStorage.removeItem("intellitriage_access_token");
        sessionStorage.removeItem("intellitriage_refresh_token");
        sessionStorage.removeItem("intellitriage_staff");

        navigate("/login", { replace: true });

      } else if (err.status === 403) {
        setError(
          "Your account is not authorized to view these patient records."
        );

      } else {
        setError(
          err.message ||
          "Unable to retrieve patient records. Please try again."
        );
      }

    } finally {
      setLoading(false);
    }
  }, [token, endpoint, navigate]);

  useEffect(() => {
    const timeoutId = window.setTimeout(() => {
      void fetchPatients();
    }, 0);

    return () => window.clearTimeout(timeoutId);
  }, [fetchPatients, retryCount]);

  const filteredPatients = useMemo(() => {
    let result = [...patients];

    if (genderFilter !== "all") {
      result = result.filter(
        patient =>
          String(patient.gender || "").toLowerCase() === genderFilter
      );
    }

    const query = searchTerm.trim().toLowerCase();

    if (query) {
      result = result.filter(patient => {
        const searchableFields = [
          patient.patient_code,
          patient.first_name,
          patient.last_name,
          patient.phone,
          patient.email,
          patient.gender,
          patient.address
        ];

        return searchableFields.some(value =>
          String(value || "").toLowerCase().includes(query)
        );
      });
    }

    result.sort((a, b) => {
      if (sort === "name") {
        return patientName(a).localeCompare(patientName(b));
      }

      if (sort === "oldest") {
        return new Date(a.created_at || 0) -
          new Date(b.created_at || 0);
      }

      return new Date(b.created_at || 0) -
        new Date(a.created_at || 0);
    });

    return result;
  }, [patients, genderFilter, searchTerm, sort]);

  const totalPages = Math.max(
    1,
    Math.ceil(filteredPatients.length / PAGE_SIZE)
  );

  const visiblePatients = filteredPatients.slice(
    (page - 1) * PAGE_SIZE,
    page * PAGE_SIZE
  );

  const handleCreateVisit = (patient) => {
    if (!patient?.id) {
      setError("Patient ID is missing. Cannot create a visit.");
      return;
    }

    navigate("/create-visit", {
      state: { patient }
    });
  };

  const handlePrint = (patient) => {
    setSelectedPatient(patient);

    window.setTimeout(() => {
      window.print();
    }, 300);
  };

  const exportCSV = () => {
    const headers = [
      "Patient Code",
      "First Name",
      "Last Name",
      "Date of Birth",
      "Gender",
      "Phone",
      "Email",
      "Address",
      "Registration Date"
    ];

    const keys = [
      "patient_code",
      "first_name",
      "last_name",
      "date_of_birth",
      "gender",
      "phone",
      "email",
      "address",
      "created_at"
    ];

    const quote = value =>
      `"${String(value ?? "").replace(/"/g, '""')}"`;

    const rows = [
      headers.map(quote).join(","),

      ...filteredPatients.map(patient =>
        keys.map(key => quote(patient[key])).join(",")
      )
    ];

    const csv = "\uFEFF" + rows.join("\r\n");

    const blob = new Blob(
      [csv],
      { type: "text/csv;charset=utf-8;" }
    );

    const url = URL.createObjectURL(blob);

    const link = document.createElement("a");
    link.href = url;
    link.download = "IntelliTriage_Patient_Records.csv";

    document.body.appendChild(link);
    link.click();
    link.remove();

    URL.revokeObjectURL(url);
  };

  return (
    <div className="registered-patients-page">

      {/* TOP NAVIGATION */}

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

        {/* HEADING */}

        <section className="registered-heading">
          <div>
            <span className="registered-eyebrow">
              PATIENT MANAGEMENT
            </span>

            <h1>Registered Patients</h1>

            <p>
              {isAdmin
                ? "Administrator view of patient registration records."
                : "View and search patient registration records."}
            </p>
          </div>

          {canRegister && (
            <button
              type="button"
              className="registered-add-button"
              onClick={() => navigate("/patient-registration")}
            >
              <UserPlus size={18} />
              Register New Patient
            </button>
          )}
        </section>

        {/* SUMMARY */}

        <section className="registered-summary-grid">
          <div className="registered-summary-card">
            <div className="registered-summary-icon">
              <Users size={25} />
            </div>

            <div>
              <span>Total Patients</span>
              <h2>{patients.length}</h2>
              <p>Registered patient records</p>
            </div>
          </div>

          <div className="registered-summary-card">
            <div className="registered-summary-icon">
              <Filter size={24} />
            </div>

            <div>
              <span>Filtered Results</span>
              <h2>{filteredPatients.length}</h2>
              <p>Matching current filters</p>
            </div>
          </div>

          <div className="registered-summary-card">
            <div className="registered-summary-icon">
              <FileText size={24} />
            </div>

            <div>
              <span>Current Page</span>
              <h2>{page} / {totalPages}</h2>
              <p>Patient directory pages</p>
            </div>
          </div>
        </section>

        {/* PATIENT TABLE */}

        <section className="registered-table-card">

          <div className="registered-table-heading">
            <div>
              <span className="registered-section-label">
                PATIENT DATABASE
              </span>

              <h3>Patient Records</h3>

              <p>
                Search by patient code, name, contact details or address.
              </p>
            </div>

            <div className="registered-heading-actions">
              <button
                type="button"
                className="registered-refresh-button"
                onClick={fetchPatients}
                disabled={loading}
              >
                <RefreshCw
                  size={16}
                  className={loading ? "registered-spin" : ""}
                />
                Refresh
              </button>

              <button
                type="button"
                className="registered-export-button"
                onClick={exportCSV}
                disabled={!filteredPatients.length}
              >
                <Download size={16} />
                Export CSV
              </button>
            </div>
          </div>

          {/* SEARCH AND FILTERS */}

          <div className="registered-filter-toolbar">

            <label className="registered-search">
              <Search size={18} />

              <input
                type="search"
                placeholder="Search patient code, name, phone or email..."
                value={searchTerm}
                onChange={event => {
                  setSearchTerm(event.target.value);
                  setPage(1);
                }}
                aria-label="Search patient records"
              />

              {searchTerm && (
                <button
                  type="button"
                  onClick={() => {
                    setSearchTerm("");
                    setPage(1);
                  }}
                  aria-label="Clear search"
                >
                  <X size={16} />
                </button>
              )}
            </label>

            <label className="registered-filter-select">
              <Filter size={16} />

              <select
                value={genderFilter}
                onChange={event => {
                  setGenderFilter(event.target.value);
                  setPage(1);
                }}
                aria-label="Filter by gender"
              >
                <option value="all">All genders</option>
                <option value="male">Male</option>
                <option value="female">Female</option>
                <option value="other">Other</option>
              </select>
            </label>

            <select
              className="registered-sort-select"
              value={sort}
              onChange={event => {
                setSort(event.target.value);
                setPage(1);
              }}
              aria-label="Sort patients"
            >
              <option value="newest">Newest first</option>
              <option value="oldest">Oldest first</option>
              <option value="name">Name A–Z</option>
            </select>

          </div>

          {/* TABLE CONTENT */}

          {loading ? (
            <div className="registered-state">
              <RefreshCw size={26} className="registered-spin" />
              <strong>Loading patient records</strong>
              <span>Retrieving registered patients from the database.</span>
            </div>
          ) : error ? (
            <div className="registered-state registered-error-state">
              <div className="registered-state-icon">
                <X size={24} />
              </div>

              <strong>Unable to load patient records</strong>

              <span>{error}</span>

              <button
                type="button"
                className="registered-add-button"
                onClick={() => setRetryCount(value => value + 1)}
              >
                <RefreshCw size={16} />
                Try Again
              </button>
            </div>
          ) : (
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
                    {visiblePatients.map(patient => (
                      <tr key={patient.id}>
                        <td>
                          <span className="registered-id">
                            {patient.patient_code || "Not assigned"}
                          </span>
                        </td>

                        <td>
                          <div className="registered-name">
                            <div className="registered-avatar">
                              {(patient.first_name || "P")
                                .charAt(0)
                                .toUpperCase()}
                            </div>

                            <div>
                              <strong>{patientName(patient)}</strong>
                              <span>Patient</span>
                            </div>
                          </div>
                        </td>

                        <td>{patient.phone || "—"}</td>
                        <td>{patient.email || "—"}</td>
                        <td>
                          <span className="registered-gender">
                            {patient.gender || "—"}
                          </span>
                        </td>
                        <td>{formatDate(patient.date_of_birth)}</td>

                        <td>
                          <div className="registered-actions">
                            <button
                              type="button"
                              title="View patient details"
                              aria-label="View patient details"
                              onClick={() => setSelectedPatient(patient)}
                            >
                              <Eye size={17} />
                            </button>

                            <button
                              type="button"
                              title="Print patient details"
                              aria-label="Print patient details"
                              onClick={() => handlePrint(patient)}
                            >
                              <Printer size={17} />
                            </button>

                            {canCreateVisit && (
                              <button
                                type="button"
                                title="Create patient visit"
                                aria-label="Create patient visit"
                                onClick={() => handleCreateVisit(patient)}
                              >
                                <CalendarDays size={17} />
                              </button>
                            )}
                          </div>
                        </td>
                      </tr>
                    ))}

                    {visiblePatients.length === 0 && (
                      <tr>
                        <td colSpan="7" className="registered-empty">
                          {patients.length === 0
                            ? "No patient records are available yet."
                            : "No patients match your search or filters."}
                        </td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>

              {/* PAGINATION */}

              <footer className="registered-table-footer">
                <span>
                  Showing{" "}
                  {filteredPatients.length
                    ? (page - 1) * PAGE_SIZE + 1
                    : 0}
                  {" – "}
                  {Math.min(
                    page * PAGE_SIZE,
                    filteredPatients.length
                  )}
                  {" of "}
                  {filteredPatients.length} patients
                </span>

                <div className="registered-pagination">
                  <button
                    type="button"
                    disabled={page <= 1}
                    onClick={() => setPage(value => value - 1)}
                    aria-label="Previous page"
                  >
                    <ChevronLeft size={17} />
                  </button>

                  <span>
                    Page {page} of {totalPages}
                  </span>

                  <button
                    type="button"
                    disabled={page >= totalPages}
                    onClick={() => setPage(value => value + 1)}
                    aria-label="Next page"
                  >
                    <ChevronRight size={17} />
                  </button>
                </div>
              </footer>
            </>
          )}
        </section>

        {/* PATIENT DETAILS */}

        {selectedPatient && (
          <PatientDetails
            patient={selectedPatient}
            onClose={() => setSelectedPatient(null)}
            onPrint={() => window.print()}
            canCreateVisit={canCreateVisit}
            onCreateVisit={() => handleCreateVisit(selectedPatient)}
          />
        )}

        {/* PRINT LAYOUT */}

        {selectedPatient && (
          <div className="patient-print-only">
            <h1>IntelliTriage</h1>
            <h2>Patient Registration Details</h2>
            <hr />

            <h3>{patientName(selectedPatient)}</h3>

            <p>
              <strong>Patient Code:</strong>{" "}
              {selectedPatient.patient_code || "Not assigned"}
            </p>

            <p>
              <strong>Phone:</strong>{" "}
              {selectedPatient.phone || "Not provided"}
            </p>

            <p>
              <strong>Email:</strong>{" "}
              {selectedPatient.email || "Not provided"}
            </p>

            <p>
              <strong>Gender:</strong>{" "}
              {selectedPatient.gender || "Not provided"}
            </p>

            <p>
              <strong>Date of Birth:</strong>{" "}
              {formatDate(selectedPatient.date_of_birth)}
            </p>

            <p>
              <strong>Age:</strong>{" "}
              {calculateAge(selectedPatient.date_of_birth)} years
            </p>

            <p>
              <strong>Address:</strong>{" "}
              {selectedPatient.address || "Not provided"}
            </p>

            <p>
              <strong>Registered:</strong>{" "}
              {formatDate(selectedPatient.created_at)}
            </p>
          </div>
        )}

      </main>
    </div>
  );
}
