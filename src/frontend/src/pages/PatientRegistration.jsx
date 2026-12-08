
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

// Get today's date in local YYYY-MM-DD format.
function getTodayDate() {
  const today = new Date();
  const year = today.getFullYear();
  const month = String(today.getMonth() + 1).padStart(2, "0");
  const day = String(today.getDate()).padStart(2, "0");

  return `${year}-${month}-${day}`;
}

function calculateAge(dateOfBirth) {
  if (!dateOfBirth) return "";

  const birthDate = new Date(`${dateOfBirth}T00:00:00`);
  const today = new Date();

  if (
    Number.isNaN(birthDate.getTime()) ||
    birthDate > today
  ) {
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

  return age >= 0 ? age : "";
}

function PatientRegistration() {
  const navigate = useNavigate();

  const [form, setForm] = useState(initialForm);
  const [previewPatient, setPreviewPatient] = useState(null);
  const [errors, setErrors] = useState({});

  const age = calculateAge(form.date_of_birth);

  // Handle changes in form fields.
  const handleChange = (event) => {
    const { name, value } = event.target;

    // Allow digits only in the phone number field.
    const updatedValue =
      name === "phone" ? value.replace(/\D/g, "").slice(0, 10) : value;

    setForm((previousForm) => ({
      ...previousForm,
      [name]: updatedValue,
    }));

    // Clear the validation message for the edited field.
    setErrors((previousErrors) => ({
      ...previousErrors,
      [name]: "",
      form: "",
    }));

    setPreviewPatient(null);
  };

  // Validate all required fields.
  const validateForm = () => {
    const newErrors = {};

    if (!form.first_name.trim()) {
      newErrors.first_name = "Please enter the patient's first name.";
    }

    if (!form.last_name.trim()) {
      newErrors.last_name = "Please enter the patient's last name.";
    }

    if (!/^[0-9]{10}$/.test(form.phone)) {
      newErrors.phone = "Enter a valid 10-digit phone number.";
    }

    if (!form.gender) {
      newErrors.gender = "Please select the patient's gender.";
    }

    if (!form.date_of_birth) {
      newErrors.date_of_birth = "Please enter the date of birth.";
    } else if (form.date_of_birth > getTodayDate()) {
      newErrors.date_of_birth = "Date of birth cannot be in the future.";
    } else if (age === "") {
      newErrors.date_of_birth = "Please enter a valid date of birth.";
    }

    const email = form.email.trim();

    if (email && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
      newErrors.email = "Please enter a valid email address.";
    }

    if (!form.address.trim()) {
      newErrors.address = "Please enter the patient's residential address.";
    }

    return newErrors;
  };

  // Reset the form.
  const handleReset = () => {
    setForm(initialForm);
    setPreviewPatient(null);
    setErrors({});
  };

  // Validate and prepare the patient preview.
  const handleSubmit = (event) => {
    event.preventDefault();

    const validationErrors = validateForm();

    setErrors(validationErrors);

    if (Object.keys(validationErrors).length > 0) {
      setPreviewPatient(null);
      return;
    }

    // Frontend preview only.
    // Actual patient registration is handled during Member 3's integration.
    const patientPreview = {
      ...form,
      first_name: form.first_name.trim(),
      last_name: form.last_name.trim(),
      phone: form.phone,
      email: form.email.trim(),
      address: form.address.trim(),
      age,
      preview_date: new Date().toLocaleDateString(),
    };

    setPreviewPatient(patientPreview);
    setErrors({});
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
          <form
            className="patient-form"
            onSubmit={handleSubmit}
            noValidate
          >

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

              {/* FIRST NAME */}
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
                  aria-invalid={Boolean(errors.first_name)}
                  aria-describedby={
                    errors.first_name ? "first-name-error" : undefined
                  }
                  required
                />

                {errors.first_name && (
                  <small id="first-name-error" className="patient-field-error">
                    {errors.first_name}
                  </small>
                )}
              </div>

              {/* LAST NAME */}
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
                  aria-invalid={Boolean(errors.last_name)}
                  aria-describedby={
                    errors.last_name ? "last-name-error" : undefined
                  }
                  required
                />

                {errors.last_name && (
                  <small id="last-name-error" className="patient-field-error">
                    {errors.last_name}
                  </small>
                )}
              </div>

              {/* PHONE */}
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
                  aria-invalid={Boolean(errors.phone)}
                  aria-describedby={
                    errors.phone ? "phone-error" : undefined
                  }
                  required
                />

                {errors.phone && (
                  <small id="phone-error" className="patient-field-error">
                    {errors.phone}
                  </small>
                )}
              </div>

              {/* EMAIL */}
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
                  aria-invalid={Boolean(errors.email)}
                  aria-describedby={
                    errors.email ? "email-error" : undefined
                  }
                />

                {errors.email && (
                  <small id="email-error" className="patient-field-error">
                    {errors.email}
                  </small>
                )}
              </div>

              {/* GENDER */}
              <div className="patient-field">
                <label htmlFor="gender">
                  Gender <span>*</span>
                </label>

                <select
                  id="gender"
                  name="gender"
                  value={form.gender}
                  onChange={handleChange}
                  aria-invalid={Boolean(errors.gender)}
                  aria-describedby={
                    errors.gender ? "gender-error" : undefined
                  }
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

                {errors.gender && (
                  <small id="gender-error" className="patient-field-error">
                    {errors.gender}
                  </small>
                )}
              </div>

              {/* DATE OF BIRTH */}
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
                  max={getTodayDate()}
                  aria-invalid={Boolean(errors.date_of_birth)}
                  aria-describedby={
                    errors.date_of_birth ? "dob-error" : undefined
                  }
                  required
                />

                {errors.date_of_birth && (
                  <small id="dob-error" className="patient-field-error">
                    {errors.date_of_birth}
                  </small>
                )}
              </div>

              {/* AUTOMATIC AGE */}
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

              {/* ADDRESS */}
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
                  aria-invalid={Boolean(errors.address)}
                  aria-describedby={
                    errors.address ? "address-error" : undefined
                  }
                  required
                />

                {errors.address && (
                  <small id="address-error" className="patient-field-error">
                    {errors.address}
                  </small>
                )}
              </div>

            </div>

            {/* GENERAL ERROR */}
            {errors.form && (
              <div
                className="patient-error-message"
                role="alert"
              >
                {errors.form}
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

              <div className="patient-success-message" role="status">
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
