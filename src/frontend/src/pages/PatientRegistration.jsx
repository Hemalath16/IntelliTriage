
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

const initialForm = {
  first_name: "",
  last_name: "",
  date_of_birth: "",
  gender: "",
  phone: "",
  email: "",
  address: "",
};

function calculateAge(dateOfBirth) {
  if (!dateOfBirth) return "";

  const birthDate = new Date(dateOfBirth);
  const today = new Date();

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

function PatientRegistration() {
  const navigate = useNavigate();

  const [form, setForm] = useState(initialForm);
  const [previewPatient, setPreviewPatient] = useState(null);
  const [error, setError] = useState("");

  const age = calculateAge(form.date_of_birth);

  const handleChange = (event) => {
    const { name, value } = event.target;

    setForm((previousForm) => ({
      ...previousForm,
      [name]: value,
    }));

    setError("");
    setPreviewPatient(null);
  };

  const handleReset = () => {
    setForm(initialForm);
    setPreviewPatient(null);
    setError("");
  };

  const handleSubmit = (event) => {
    event.preventDefault();

    if (!form.first_name.trim() || !form.last_name.trim()) {
      setError("Please enter the patient's first name and last name.");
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

    if (form.email.trim() && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(form.email)) {
      setError("Please enter a valid email address.");
      return;
    }

    if (!form.address.trim()) {
      setError("Please enter the patient's address.");
      return;
    }

    // Frontend preview only. No database registration takes place here.
    const patientPreview = {
      ...form,
      first_name: form.first_name.trim(),
      last_name: form.last_name.trim(),
      email: form.email.trim(),
      address: form.address.trim(),
      age,
      preview_date: new Date().toLocaleDateString(),
    };

    setPreviewPatient(patientPreview);
    setError("");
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
              Enter patient details to prepare a new patient registration
              record.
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
                <h4>Patient Information</h4>
                <p>Contact and address details</p>
              </div>
            </div>

            <div className="registration-step">
              <div className="step-icon">
                <IdCard size={19} />
              </div>

              <div>
                <h4>Patient Identification</h4>
                <p>Backend-assigned Patient Code</p>
              </div>
            </div>

            <div className="registration-step">
              <div className="step-icon">
                <ClipboardList size={19} />
              </div>

              <div>
                <h4>Registration Review</h4>
                <p>Review and print details</p>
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
                Enter the patient's details using the approved patient
                registration fields.
              </p>
            </div>

            <div className="patient-heading-icon">
              <Users size={28} />
            </div>

          </div>

          {/* PATIENT CODE INFORMATION */}
          <div className="patient-id-notice">

            <div className="patient-id-icon">
              <IdCard size={23} />
            </div>

            <div>
              <strong>Patient Code Assignment</strong>
              <p>
                The Patient Code will be assigned by the backend during
                integration. It must not be generated manually in the
                frontend.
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

              <div className="patient-field">
                <label htmlFor="first_name">
                  First Name <span>*</span>
                </label>

                <input
                  id="first_name"
                  type="text"
                  name="first_name"
                  placeholder="Enter first name"
                  value={form.first_name}
                  onChange={handleChange}
                  required
                />
              </div>

              <div className="patient-field">
                <label htmlFor="last_name">
                  Last Name <span>*</span>
                </label>

                <input
                  id="last_name"
                  type="text"
                  name="last_name"
                  placeholder="Enter last name"
                  value={form.last_name}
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
                <label htmlFor="email">
                  Email Address
                </label>

                <input
                  id="email"
                  type="email"
                  name="email"
                  placeholder="Enter email address"
                  value={form.email}
                  onChange={handleChange}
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
                  Review Patient Details
                </button>

              </div>

            </div>

          </form>

          {/* FRONTEND PREVIEW */}
          {previewPatient && (

            <div className="patient-success-area">

              <div className="patient-success-message">
                <CheckCircle2 size={23} />

                <div>
                  <strong>Patient Details Validated Successfully!</strong>
                  <p>
                    This is a frontend preview only. Actual registration
                    will take place after backend integration.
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
                    <p>Patient Registration Preview</p>
                  </div>

                  <span className="print-slip-label">
                    PREVIEW
                  </span>

                </div>

                <div className="print-patient-id">
                  <span>PATIENT CODE</span>
                  <strong>To be assigned by backend</strong>
                </div>

                <div className="print-details-grid">

                  <div>
                    <span>First Name</span>
                    <strong>{previewPatient.first_name}</strong>
                  </div>

                  <div>
                    <span>Last Name</span>
                    <strong>{previewPatient.last_name}</strong>
                  </div>

                  <div>
                    <span>Phone Number</span>
                    <strong>{previewPatient.phone}</strong>
                  </div>

                  <div>
                    <span>Email Address</span>
                    <strong>
                      {previewPatient.email || "Not provided"}
                    </strong>
                  </div>

                  <div>
                    <span>Gender</span>
                    <strong>{previewPatient.gender}</strong>
                  </div>

                  <div>
                    <span>Date of Birth</span>
                    <strong>{previewPatient.date_of_birth}</strong>
                  </div>

                  <div>
                    <span>Age</span>
                    <strong>{previewPatient.age} years</strong>
                  </div>

                  <div className="print-full-width">
                    <span>Address</span>
                    <strong>{previewPatient.address}</strong>
                  </div>

                  <div>
                    <span>Preview Date</span>
                    <strong>{previewPatient.preview_date}</strong>
                  </div>

                </div>

                <div className="print-card-footer">
                  <span>IntelliTriage Clinical Care System</span>
                  <span>Not an official registration slip</span>
                </div>

              </div>

              <button
                type="button"
                className="patient-print-button"
                onClick={handlePrint}
              >
                <Printer size={18} />
                Print Preview
              </button>

            </div>

          )}

        </div>

      </main>
    </div>
  );
}

export default PatientRegistration;
