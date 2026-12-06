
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
  Droplet,
  MapPin,
  ClipboardList,
} from "lucide-react";

import "./RegisteredPatients.css";

const STORAGE_KEY = "intellitriage_patients";

function RegisteredPatients() {
  const navigate = useNavigate();

  const [searchTerm, setSearchTerm] = useState("");
  const [selectedPatient, setSelectedPatient] = useState(null);
  const [patients, setPatients] = useState([]);

  // Load registered patients from browser storage
  useEffect(() => {
    const loadPatients = () => {
      try {
        const savedPatients = localStorage.getItem(STORAGE_KEY);

        if (savedPatients) {
          const parsedPatients = JSON.parse(savedPatients);

          setPatients(
            Array.isArray(parsedPatients) ? parsedPatients : []
          );
        } else {
          setPatients([]);
        }
      } catch (error) {
        console.error("Unable to load patient records:", error);
        setPatients([]);
      }
    };

    loadPatients();

    // Refresh when the page receives focus
    window.addEventListener("focus", loadPatients);

    // Refresh when storage changes in another browser tab
    window.addEventListener("storage", loadPatients);

    return () => {
      window.removeEventListener("focus", loadPatients);
      window.removeEventListener("storage", loadPatients);
    };
  }, []);

  // Search patients
  const filteredPatients = useMemo(() => {
    const search = searchTerm.toLowerCase().trim();

    return patients.filter((patient) =>
      [
        patient.patient_id,
        patient.patient_name,
        patient.phone,
      ].some((value) =>
        String(value || "").toLowerCase().includes(search)
      )
    );
  }, [patients, searchTerm]);

  // Print patient registration slip
  const handlePrint = (patient) => {
    setSelectedPatient(patient);

    setTimeout(() => {
      window.print();
    }, 100);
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
          className="registered-back-button"
          onClick={() => navigate("/dashboard")}
        >
          <ArrowLeft size={17} />
          Dashboard
        </button>

      </header>

      <main className="registered-content">

        {/* PAGE HEADING */}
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
            className="registered-add-button"
            onClick={() => navigate("/patient-registration")}
          >
            <UserPlus size={18} />
            Register New Patient
          </button>

        </div>

        {/* PATIENT SUMMARY */}
        <div className="registered-summary-card">

          <div className="registered-summary-icon">
            <Users size={25} />
          </div>

          <div>
            <span>Total Patients</span>
            <h2>{patients.length}</h2>
          </div>

        </div>

        {/* PATIENT RECORDS TABLE */}
        <section className="registered-table-card">

          <div className="registered-table-heading">

            <div>
              <h3>Patient Records</h3>
              <p>
                Search and manage registered patient information.
              </p>
            </div>

            <div className="registered-search">
              <Search size={18} />

              <input
                type="text"
                placeholder="Search name, ID or phone..."
                value={searchTerm}
                onChange={(event) =>
                  setSearchTerm(event.target.value)
                }
              />
            </div>

          </div>

          <div className="registered-table-wrapper">

            <table className="registered-table">

              <thead>
                <tr>
                  <th>Patient ID</th>
                  <th>Patient Name</th>
                  <th>Phone Number</th>
                  <th>Gender</th>
                  <th>Age</th>
                  <th>Blood Group</th>
                  <th>Actions</th>
                </tr>
              </thead>

              <tbody>

                {filteredPatients.map((patient) => (

                  <tr key={patient.patient_id}>

                    <td>
                      <span className="registered-id">
                        {patient.patient_id}
                      </span>
                    </td>

                    <td>
                      <div className="registered-name">

                        <div className="registered-avatar">
                          {patient.patient_name?.charAt(0) || "P"}
                        </div>

                        <strong>{patient.patient_name}</strong>

                      </div>
                    </td>

                    <td>{patient.phone}</td>

                    <td>{patient.gender}</td>

                    <td>{patient.age} years</td>

                    <td>
                      <span className="registered-blood">
                        {patient.blood_group || "Not provided"}
                      </span>
                    </td>

                    <td>
                      <div className="registered-actions">

                        <button
                          title="View patient"
                          onClick={() => setSelectedPatient(patient)}
                        >
                          <Eye size={17} />
                        </button>

                        <button
                          title="Print registration slip"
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
                        ? "No registered patients yet. Register your first patient to see the record here."
                        : "No patients found matching your search."}
                    </td>
                  </tr>

                )}

              </tbody>

            </table>

          </div>

          <div className="registered-table-footer">
            Showing {filteredPatients.length} of {patients.length} patients
          </div>

        </section>

        {/* PATIENT DETAILS MODAL */}
        {selectedPatient && (

          <div
            className="patient-modal-overlay"
            onClick={() => setSelectedPatient(null)}
          >

            <div
              className="patient-details-modal"
              onClick={(event) => event.stopPropagation()}
            >

              <div className="patient-modal-header">

                <div>
                  <span>PATIENT PROFILE</span>
                  <h2>Patient Details</h2>
                </div>

                <button
                  onClick={() => setSelectedPatient(null)}
                  aria-label="Close patient details"
                >
                  <X size={21} />
                </button>

              </div>

              <div className="patient-modal-id">
                <span>Patient ID</span>
                <strong>{selectedPatient.patient_id}</strong>
              </div>

              <div className="patient-modal-details">

                <div>
                  <UserRound size={17} />
                  <section>
                    <span>Patient Name</span>
                    <strong>{selectedPatient.patient_name}</strong>
                  </section>
                </div>

                <div>
                  <Phone size={17} />
                  <section>
                    <span>Phone Number</span>
                    <strong>{selectedPatient.phone}</strong>
                  </section>
                </div>

                <div>
                  <CalendarDays size={17} />
                  <section>
                    <span>Date of Birth</span>
                    <strong>{selectedPatient.date_of_birth}</strong>
                  </section>
                </div>

                <div>
                  <UserRound size={17} />
                  <section>
                    <span>Gender / Age</span>
                    <strong>
                      {selectedPatient.gender} / {selectedPatient.age} years
                    </strong>
                  </section>
                </div>

                <div>
                  <Droplet size={17} />
                  <section>
                    <span>Blood Group</span>
                    <strong>
                      {selectedPatient.blood_group || "Not provided"}
                    </strong>
                  </section>
                </div>

                <div>
                  <MapPin size={17} />
                  <section>
                    <span>Address</span>
                    <strong>{selectedPatient.address}</strong>
                  </section>
                </div>

                <div className="patient-modal-full">
                  <ClipboardList size={17} />
                  <section>
                    <span>Medical History</span>
                    <strong>
                      {selectedPatient.medical_history || "Not provided"}
                    </strong>
                  </section>
                </div>

              </div>

              <div className="patient-modal-footer">

                <button
                  className="patient-modal-close"
                  onClick={() => setSelectedPatient(null)}
                >
                  Close
                </button>

                <button
                  className="patient-modal-print"
                  onClick={() => handlePrint(selectedPatient)}
                >
                  <Printer size={17} />
                  Print Slip
                </button>

              </div>

            </div>

          </div>

        )}

        {/* PRINT-ONLY REGISTRATION SLIP */}
        {selectedPatient && (

          <div className="patient-print-only">

            <h1>IntelliTriage</h1>
            <h2>Patient Registration Slip</h2>

            <hr />

            <h3>
              Patient ID: {selectedPatient.patient_id}
            </h3>

            <p>
              <strong>Name:</strong> {selectedPatient.patient_name}
            </p>

            <p>
              <strong>Phone:</strong> {selectedPatient.phone}
            </p>

            <p>
              <strong>Gender:</strong> {selectedPatient.gender}
            </p>

            <p>
              <strong>Age:</strong> {selectedPatient.age} years
            </p>

            <p>
              <strong>DOB:</strong> {selectedPatient.date_of_birth}
            </p>

            <p>
              <strong>Blood Group:</strong>{" "}
              {selectedPatient.blood_group || "Not provided"}
            </p>

            <p>
              <strong>Address:</strong> {selectedPatient.address}
            </p>

            <p>
              <strong>Medical History:</strong>{" "}
              {selectedPatient.medical_history || "Not provided"}
            </p>

            <p>
              <strong>Registration Date:</strong>{" "}
              {selectedPatient.registration_date}
            </p>

          </div>

        )}

      </main>

    </div>
  );
}

export default RegisteredPatients;
