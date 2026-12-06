
import { useState } from "react";
import { useNavigate } from "react-router-dom";

import {
  Activity,
  ArrowLeft,
  CheckCircle2,
  ClipboardList,
  HeartPulse,
  IdCard,
  Printer,
  RotateCcw,
  ShieldCheck,
  UserRound,
  Users,
} from "lucide-react";

import "./PatientRegistration.css";

const STORAGE_KEY = "intellitriage_patients";

const initialForm = {
  patient_name: "",
  phone: "",
  gender: "",
  date_of_birth: "",
  blood_group: "",
  address: "",
  medical_history: "",
};

function calculateAge(dateOfBirth) {
  if (!dateOfBirth) return "";

  const today = new Date();
  const birthDate = new Date(dateOfBirth);

  if (Number.isNaN(birthDate.getTime()) || birthDate > today) {
    return "";
  }

  let age = today.getFullYear() - birthDate.getFullYear();

  const monthDifference = today.getMonth() - birthDate.getMonth();

  if (
    monthDifference < 0 ||
    (monthDifference === 0 && today.getDate() < birthDate.getDate())
  ) {
    age--;
  }

  return age;
}

function generateDemoPatientId() {
  const year = new Date().getFullYear();
  const randomNumber = Math.floor(1000 + Math.random() * 9000);

  return `ITR-${year}-${randomNumber}`;
}

function PatientRegistration() {
  const navigate = useNavigate();

  const [form, setForm] = useState(initialForm);
  const [registeredPatient, setRegisteredPatient] = useState(null);
  const [error, setError] = useState("");

  const age = calculateAge(form.date_of_birth);

  const handleChange = (event) => {
    const { name, value } = event.target;

    setForm((previousForm) => ({
      ...previousForm,
      [name]: value,
    }));

    setError("");
    setRegisteredPatient(null);
  };

  const handleReset = () => {
    setForm(initialForm);
    setRegisteredPatient(null);
    setError("");
  };

  const handleSubmit = (event) => {
    event.preventDefault();

    if (!form.patient_name.trim()) {
      setError("Please enter the patient's full name.");
      return;
    }

    if (!/^[0-9]{10}$/.test(form.phone)) {
      setError("Please enter a valid 10-digit phone number.");
      return;
    }

    if (!form.gender) {
      setError("Please select the patient's gender.");
      return;
    }

    if (!form.date_of_birth || age === "" || age < 0) {
      setError("Please enter a valid date of birth.");
      return;
    }

    if (!form.address.trim()) {
      setError("Please enter the patient's address.");
      return;
    }

    const patient = {
      ...form,
      patient_name: form.patient_name.trim(),
      address: form.address.trim(),
      medical_history: form.medical_history.trim(),
      age,
      patient_id: generateDemoPatientId(),
      registration_date: new Date().toLocaleDateString(),
    };

    try {
      // Read previously registered patients
      const savedPatients = localStorage.getItem(STORAGE_KEY);
      const existingPatients = savedPatients
        ? JSON.parse(savedPatients)
        : [];

      if (!Array.isArray(existingPatients)) {
        throw new Error("Invalid patient storage data.");
      }

      // Add the new patient to the existing records
      const updatedPatients = [
        ...existingPatients,
        patient,
      ];

      // Save all patient records
      localStorage.setItem(
        STORAGE_KEY,
        JSON.stringify(updatedPatients)
      );

      setRegisteredPatient(patient);
      setError("");
    } catch (storageError) {
      console.error("Patient storage error:", storageError);
      setError(
        "Unable to save patient details. Please check your browser storage and try again."
      );
    }
  };

  const handlePrint = () => {
    window.print();
  };

  return (
    <div className="patient-registration-page">

      {/* LEFT SIDEBAR */}
      <aside className="patient-sidebar">

        <div className="patient-brand">
          <div className="patient-brand-icon">
            <Activity size={27} />
          </div>

          <div>
            <h2>IntelliTriage</h2>
            <span>CLINICAL CARE SYSTEM</span>
          </div>
        </div>

        <div className="patient-sidebar-content">
          <div className="sidebar-heading">
            <span className="sidebar-small-title">
              PATIENT MANAGEMENT
            </span>

            <h1>
              Patient
              <br />
              Registration
            </h1>

            <p>
              Create a patient profile to begin their healthcare journey
              with IntelliTriage.
            </p>
          </div>

          <div className="registration-steps">

            <div className="registration-step active">
              <div className="step-icon">
                <UserRound size={19} />
              </div>

              <div>
                <h4>Personal Details</h4>
                <p>Basic patient information</p>
              </div>
            </div>

            <div className="registration-step">
              <div className="step-icon">
                <HeartPulse size={19} />
              </div>

              <div>
                <h4>Health Information</h4>
                <p>Blood group and medical history</p>
              </div>
            </div>

            <div className="registration-step">
              <div className="step-icon">
                <IdCard size={19} />
              </div>

              <div>
                <h4>Patient Identification</h4>
                <p>Automatic patient ID generation</p>
              </div>
            </div>

            <div className="registration-step">
              <div className="step-icon">
                <ClipboardList size={19} />
              </div>

              <div>
                <h4>Registration Complete</h4>
                <p>Review and print registration slip</p>
              </div>
            </div>

          </div>
        </div>

        <div className="patient-sidebar-footer">
          <ShieldCheck size={19} />

          <div>
            <strong>Patient Information</strong>
            <span>Handle patient details responsibly.</span>
          </div>
        </div>

      </aside>

      {/* RIGHT MAIN CONTENT */}
      <main className="patient-main">

        <header className="patient-topbar">
          <button
            type="button"
            className="patient-back-button"
            onClick={() => navigate("/dashboard")}
          >
            <ArrowLeft size={17} />
            Back to Dashboard
          </button>

          <div className="patient-topbar-status">
            <span className="status-dot"></span>
            Registration Portal
          </div>
        </header>

        <div className="patient-content">

          <div className="patient-page-heading">
            <div>
              <span className="patient-eyebrow">
                PATIENT MANAGEMENT
              </span>

              <h2>Register New Patient</h2>

              <p>
                Enter the patient's information to create a new patient
                registration record.
              </p>
            </div>

            <div className="patient-heading-icon">
              <Users size={28} />
            </div>
          </div>

          {/* AUTOMATIC PATIENT ID INFORMATION */}
          <div className="patient-id-notice">
            <div className="patient-id-icon">
              <IdCard size={23} />
            </div>

            <div>
              <strong>Automatic Patient ID Generation</strong>
              <p>
                A demo patient ID will be generated when the registration
                form is submitted.
              </p>
            </div>
          </div>

          {/* REGISTRATION FORM */}
          <form className="patient-form" onSubmit={handleSubmit}>

            <div className="patient-section-heading">
              <div className="section-heading-icon">
                <UserRound size={19} />
              </div>

              <div>
                <h3>Personal Information</h3>
                <p>Enter the patient's basic details</p>
              </div>
            </div>

            <div className="patient-form-grid">

              <div className="patient-field full-width">
                <label htmlFor="patient_name">
                  Patient Full Name <span>*</span>
                </label>

                <input
                  id="patient_name"
                  type="text"
                  name="patient_name"
                  placeholder="Enter patient's full name"
                  value={form.patient_name}
                  onChange={handleChange}
                  required
                />
              </div>

              <div className="patient-field">
                <label htmlFor="phone">
                  Phone Number <span>*</span>
                </label>

                <input
                  id="phone"
                  type="tel"
                  name="phone"
                  placeholder="Enter 10-digit phone number"
                  value={form.phone}
                  onChange={handleChange}
                  maxLength={10}
                  inputMode="numeric"
                  required
                />
              </div>

              <div className="patient-field">
                <label htmlFor="gender">
                  Gender <span>*</span>
                </label>

                <select
                  id="gender"
                  name="gender"
                  value={form.gender}
                  onChange={handleChange}
                  required
                >
                  <option value="">Select gender</option>
                  <option value="Male">Male</option>
                  <option value="Female">Female</option>
                  <option value="Other">Other</option>
                  <option value="Prefer not to say">
                    Prefer not to say
                  </option>
                </select>
              </div>

              <div className="patient-field">
                <label htmlFor="date_of_birth">
                  Date of Birth <span>*</span>
                </label>

                <input
                  id="date_of_birth"
                  type="date"
                  name="date_of_birth"
                  value={form.date_of_birth}
                  onChange={handleChange}
                  max={new Date().toISOString().split("T")[0]}
                  required
                />
              </div>

              <div className="patient-field">
                <label htmlFor="age">Age</label>

                <div className="patient-age-wrapper">
                  <input
                    id="age"
                    type="text"
                    value={age === "" ? "" : `${age} years`}
                    placeholder="Calculated automatically"
                    readOnly
                  />

                  <span className="auto-label">AUTO</span>
                </div>
              </div>

              <div className="patient-field">
                <label htmlFor="blood_group">Blood Group</label>

                <select
                  id="blood_group"
                  name="blood_group"
                  value={form.blood_group}
                  onChange={handleChange}
                >
                  <option value="">Select blood group</option>
                  <option value="A+">A+</option>
                  <option value="A-">A-</option>
                  <option value="B+">B+</option>
                  <option value="B-">B-</option>
                  <option value="AB+">AB+</option>
                  <option value="AB-">AB-</option>
                  <option value="O+">O+</option>
                  <option value="O-">O-</option>
                  <option value="Unknown">Unknown</option>
                </select>
              </div>

              <div className="patient-field full-width">
                <label htmlFor="address">
                  Residential Address <span>*</span>
                </label>

                <textarea
                  id="address"
                  name="address"
                  placeholder="Enter complete residential address"
                  value={form.address}
                  onChange={handleChange}
                  rows={3}
                  required
                />
              </div>

            </div>

            {/* MEDICAL HISTORY */}
            <div className="patient-section-heading medical-heading">
              <div className="section-heading-icon medical-icon">
                <HeartPulse size={19} />
              </div>

              <div>
                <h3>Medical History</h3>
                <p>Optional health information</p>
              </div>

              <span className="optional-tag">OPTIONAL</span>
            </div>

            <div className="patient-field full-width">
              <label htmlFor="medical_history">
                Previous Medical Conditions
              </label>

              <textarea
                id="medical_history"
                name="medical_history"
                placeholder="Enter any known medical conditions, allergies, previous surgeries, or other relevant history..."
                value={form.medical_history}
                onChange={handleChange}
                rows={4}
              />

              <small className="field-hint">
                This field is optional. It can be left blank for new patients.
              </small>
            </div>

            {error && (
              <div className="patient-error-message">
                {error}
              </div>
            )}

            <div className="patient-form-footer">
              <p>
                <span>*</span> Required fields
              </p>

              <div className="patient-form-actions">
                <button
                  type="button"
                  className="patient-reset-button"
                  onClick={handleReset}
                >
                  <RotateCcw size={17} />
                  Reset
                </button>

                <button
                  type="submit"
                  className="patient-submit-button"
                >
                  <CheckCircle2 size={18} />
                  Register Patient
                </button>
              </div>
            </div>

          </form>

          {/* REGISTRATION SUCCESS AND PRINT SLIP */}
          {registeredPatient && (
            <div className="patient-success-area">

              <div className="patient-success-message">
                <CheckCircle2 size={23} />

                <div>
                  <strong>Patient Registered Successfully!</strong>
                  <p>
                    Patient details have been saved in browser storage.
                  </p>
                </div>
              </div>

              <div className="patient-print-card">

                <div className="print-card-header">
                  <div className="print-brand-icon">
                    <Activity size={25} />
                  </div>

                  <div>
                    <h3>IntelliTriage</h3>
                    <p>Patient Registration Slip</p>
                  </div>

                  <span className="print-slip-label">REGISTRATION</span>
                </div>

                <div className="print-patient-id">
                  <span>PATIENT ID</span>
                  <strong>{registeredPatient.patient_id}</strong>
                </div>

                <div className="print-details-grid">
                  <div>
                    <span>Patient Name</span>
                    <strong>{registeredPatient.patient_name}</strong>
                  </div>

                  <div>
                    <span>Phone Number</span>
                    <strong>{registeredPatient.phone}</strong>
                  </div>

                  <div>
                    <span>Gender</span>
                    <strong>{registeredPatient.gender}</strong>
                  </div>

                  <div>
                    <span>Date of Birth</span>
                    <strong>{registeredPatient.date_of_birth}</strong>
                  </div>

                  <div>
                    <span>Age</span>
                    <strong>{registeredPatient.age} years</strong>
                  </div>

                  <div>
                    <span>Blood Group</span>
                    <strong>
                      {registeredPatient.blood_group || "Not provided"}
                    </strong>
                  </div>

                  <div className="print-full-width">
                    <span>Address</span>
                    <strong>{registeredPatient.address}</strong>
                  </div>

                  <div className="print-full-width">
                    <span>Medical History</span>
                    <strong>
                      {registeredPatient.medical_history || "Not provided"}
                    </strong>
                  </div>

                  <div>
                    <span>Registration Date</span>
                    <strong>{registeredPatient.registration_date}</strong>
                  </div>
                </div>

                <div className="print-card-footer">
                  <span>IntelliTriage Clinical Care System</span>
                  <span>Patient Registration Copy</span>
                </div>

              </div>

              <button
                type="button"
                className="patient-print-button"
                onClick={handlePrint}
              >
                <Printer size={18} />
                Print Registration Slip
              </button>

            </div>
          )}

        </div>

      </main>
    </div>
  );
}

export default PatientRegistration;
