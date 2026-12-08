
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
  LoaderCircle,
  CalendarDays,
} from "lucide-react";

import { apiRequest } from "../services/api";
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

function getAccessToken() {
  return (
    localStorage.getItem("access_token") ||
    localStorage.getItem("accessToken") ||
    ""
  );
}

function extractPatient(response) {
  if (response?.patient) return response.patient;
  if (response?.data?.patient) return response.data.patient;
  if (response?.data && response.data.id) return response.data;
  if (response?.id) return response;

  return null;
}

function PatientRegistration() {
  const navigate = useNavigate();

  const [form, setForm] = useState(initialForm);
  const [registeredPatient, setRegisteredPatient] = useState(null);
  const [errors, setErrors] = useState({});
  const [loading, setLoading] = useState(false);

  const age = calculateAge(form.date_of_birth);

  const handleChange = (event) => {
    const { name, value } = event.target;

    const updatedValue =
      name === "phone"
        ? value.replace(/\D/g, "").slice(0, 10)
        : value;

    setForm((previousForm) => ({
      ...previousForm,
      [name]: updatedValue,
    }));

    setErrors((previousErrors) => ({
      ...previousErrors,
      [name]: "",
      form: "",
    }));
  };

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

  const handleReset = () => {
    setForm(initialForm);
    setRegisteredPatient(null);
    setErrors({});
  };

  // Submit patient details to the backend.
  const handleSubmit = async (event) => {
    event.preventDefault();

    const validationErrors = validateForm();

    setErrors(validationErrors);
    setRegisteredPatient(null);

    if (Object.keys(validationErrors).length > 0) {
      return;
    }

    const accessToken = getAccessToken();

    if (!accessToken) {
      setErrors({
        form: "Your login session is missing. Please log in again.",
      });
      return;
    }

    try {
      setLoading(true);

      const patientData = {
        first_name: form.first_name.trim(),
        last_name: form.last_name.trim(),
        date_of_birth: form.date_of_birth,
        gender: form.gender,
        phone: form.phone,
        email: form.email.trim(),
        address: form.address.trim(),
      };

      const response = await apiRequest("/api/patients", {
        method: "POST",
        body: patientData,
        accessToken,
      });

      const savedPatient = extractPatient(response);

      if (!savedPatient) {
        throw new Error(
          "The server responded, but the registered patient details were not returned in the expected format. Please check the patient list before submitting again."
        );
      }

      setRegisteredPatient({
        ...patientData,
        ...savedPatient,
        age,
        registered_date: new Date().toLocaleDateString(),
      });

      setErrors({});
    } catch (error) {
      console.error("Patient registration failed:", error);

      let message = error.message || "Patient registration failed.";

      if (error.status === 400) {
        message =
          error.message || "Please check the patient information and try again.";
      } else if (error.status === 401) {
        message = "Your login session has expired. Please log in again.";
      } else if (error.status === 403) {
        message = "You do not have permission to register patients.";
      } else if (error.status === 409) {
        message =
          error.message || "A patient with these details may already exist.";
      }

      setErrors({ form: message });
    } finally {
      setLoading(false);
    }
  };

  const handlePrint = () => {
    window.print();
  };

  const handleCreateVisit = () => {
    if (!registeredPatient?.id) {
      setErrors({
        form: "Patient UUID was not returned. Please check the patient record.",
      });
      return;
    }

    navigate("/create-visit", {
      state: {
        patient: registeredPatient,
      },
    });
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
              Enter patient details to register a new patient.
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
                The backend automatically assigns the Patient Code
                after successful registration.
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
                  required
                  disabled={loading || Boolean(registeredPatient)}
                />

                {errors.first_name && (
                  <small className="patient-field-error">
                    {errors.first_name}
                  </small>
                )}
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
                  aria-invalid={Boolean(errors.last_name)}
                  required
                  disabled={loading || Boolean(registeredPatient)}
                />

                {errors.last_name && (
                  <small className="patient-field-error">
                    {errors.last_name}
                  </small>
                )}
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
                  aria-invalid={Boolean(errors.phone)}
                  required
                  disabled={loading || Boolean(registeredPatient)}
                />

                {errors.phone && (
                  <small className="patient-field-error">
                    {errors.phone}
                  </small>
                )}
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
                  aria-invalid={Boolean(errors.email)}
                  disabled={loading || Boolean(registeredPatient)}
                />

                {errors.email && (
                  <small className="patient-field-error">
                    {errors.email}
                  </small>
                )}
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
                  aria-invalid={Boolean(errors.gender)}
                  required
                  disabled={loading || Boolean(registeredPatient)}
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
                  <small className="patient-field-error">
                    {errors.gender}
                  </small>
                )}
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
                  max={getTodayDate()}
                  aria-invalid={Boolean(errors.date_of_birth)}
                  required
                  disabled={loading || Boolean(registeredPatient)}
                />

                {errors.date_of_birth && (
                  <small className="patient-field-error">
                    {errors.date_of_birth}
                  </small>
                )}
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
                  aria-invalid={Boolean(errors.address)}
                  required
                  disabled={loading || Boolean(registeredPatient)}
                />

                {errors.address && (
                  <small className="patient-field-error">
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

                {!registeredPatient && (
                  <>
                    <button
                      type="button"
                      className="patient-reset-button"
                      onClick={handleReset}
                      disabled={loading}
                    >
                      <RotateCcw size={17} />
                      Reset
                    </button>

                    <button
                      type="submit"
                      className="patient-submit-button"
                      disabled={loading}
                    >
                      {loading ? (
                        <>
                          <LoaderCircle size={18} />
                          Registering...
                        </>
                      ) : (
                        <>
                          <CheckCircle2 size={18} />
                          Register Patient
                        </>
                      )}
                    </button>
                  </>
                )}

              </div>

            </div>

          </form>

          {/* SUCCESSFUL REGISTRATION */}
          {registeredPatient && (

            <div className="patient-success-area">

              <div className="patient-success-message" role="status">
                <CheckCircle2 size={23} />

                <div>
                  <strong>Patient Registered Successfully!</strong>
                  <p>
                    The patient record has been submitted to the backend.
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
                    <p>Patient Registration Record</p>
                  </div>

                  <span className="print-slip-label">
                    REGISTERED
                  </span>

                </div>

                <div className="print-patient-id">
                  <span>PATIENT CODE</span>
                  <strong>
                    {registeredPatient.patient_code || "Not returned"}
                  </strong>
                </div>

                <div className="print-details-grid">

                  <div>
                    <span>First Name</span>
                    <strong>{registeredPatient.first_name}</strong>
                  </div>

                  <div>
                    <span>Last Name</span>
                    <strong>{registeredPatient.last_name}</strong>
                  </div>

                  <div>
                    <span>Phone Number</span>
                    <strong>{registeredPatient.phone}</strong>
                  </div>

                  <div>
                    <span>Email Address</span>
                    <strong>
                      {registeredPatient.email || "Not provided"}
                    </strong>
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

                  <div className="print-full-width">
                    <span>Address</span>
                    <strong>{registeredPatient.address}</strong>
                  </div>

                  <div>
                    <span>Registration Date</span>
                    <strong>
                      {registeredPatient.registered_date}
                    </strong>
                  </div>

                </div>

                <div className="print-card-footer">
                  <span>IntelliTriage Clinical Care System</span>
                  <span>Patient Registration Record</span>
                </div>

              </div>

              <div className="patient-form-actions">

                <button
                  type="button"
                  className="patient-reset-button"
                  onClick={handlePrint}
                >
                  <Printer size={18} />
                  Print Details
                </button>

                <button
                  type="button"
                  className="patient-submit-button"
                  onClick={handleCreateVisit}
                  disabled={!registeredPatient.id}
                >
                  <CalendarDays size={18} />
                  Create Patient Visit
                </button>

                <button
                  type="button"
                  className="patient-reset-button"
                  onClick={() => navigate("/registered-patients")}
                >
                  <Users size={18} />
                  View Patients
                </button>

              </div>

              {!registeredPatient.id && (
                <p>
                  The server did not return a patient UUID. Open Registered
                  Patients to retrieve the saved record before creating a visit.
                </p>
              )}

            </div>

          )}

        </div>

      </main>
    </div>
  );
}

export default PatientRegistration;
