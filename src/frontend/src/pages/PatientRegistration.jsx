
import { useState } from "react";
import { useDashboardNavigate } from "./dashboards/DashboardSectionContext";

import {
  CheckCircle2,
  Printer,
  RotateCcw,
  UserRound,
  Users,
  LoaderCircle,
  CalendarDays,
} from "lucide-react";

import { apiRequest } from "../services/api";
import BrandLogo from "../components/BrandLogo";
import "./PatientRegistration.css";
import "./StaffManagement.css";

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

  return [
    today.getFullYear(),
    String(today.getMonth() + 1).padStart(2, "0"),
    String(today.getDate()).padStart(2, "0"),
  ].join("-");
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

// IMPORTANT: This matches the storage key used by Login.jsx.
function getAccessToken() {
  return sessionStorage.getItem("intellitriage_access_token") || "";
}

function getStaffRole() {
  try {
    return String(JSON.parse(sessionStorage.getItem("intellitriage_staff") || "{}").role || "").toLowerCase();
  } catch {
    return "";
  }
}

function extractPatient(response) {
  if (response?.patient && !Array.isArray(response.patient)) {
    return response.patient;
  }

  if (Array.isArray(response?.patient)) {
    return response.patient[0] || null;
  }

  if (response?.data?.patient) {
    return Array.isArray(response.data.patient)
      ? response.data.patient[0] || null
      : response.data.patient;
  }

  if (response?.data?.id) return response.data;
  if (response?.id) return response;

  return null;
}

function clearLoginSession() {
  sessionStorage.removeItem("intellitriage_access_token");
  sessionStorage.removeItem("intellitriage_refresh_token");
  sessionStorage.removeItem("intellitriage_staff");
}

function PatientRegistration({ embedded = false, onSelectSection }) {
  const navigate = useDashboardNavigate();
  const staffRole = getStaffRole();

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

  const handleSubmit = async (event) => {
    event.preventDefault();

    if (loading) return;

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
          "Patient registration response was not in the expected format. Check Registered Patients before trying again."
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

      if (error.status === 401) {
        clearLoginSession();

        setErrors({
          form: "Your login session has expired. Please log in again.",
        });

        navigate("/login", { replace: true });
        return;
      }

      let message = error.message || "Patient registration failed.";

      if (error.status === 403) {
        message = "You do not have permission to register patients.";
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

    if (embedded && onSelectSection) {
      onSelectSection("Create Visit", { patient: registeredPatient });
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
      <main className="patient-main">
        {!embedded && <header className="patient-topbar">
          <BrandLogo className="patient-topbar-logo" compactOnMobile />
          <div className="patient-topbar-status">
            <span className="status-dot"></span>
            Registration Portal
          </div>
        </header>}

        <div className="patient-content">
          <header className="patient-page-heading staff-page-heading">
            <div>
              <span className="staff-eyebrow">RECEPTION / PATIENT MANAGEMENT</span>
              <h1>Register New Patient</h1>

              <p>
                Enter the patient's details. A patient code is generated after successful registration.
              </p>
            </div>

            <div className="staff-heading-actions">
              {!embedded &&
              <button type="button" className="outline" onClick={() => navigate("/dashboard")}>Dashboard</button>
              }
            </div>
          </header>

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
                <label htmlFor="email">Email Address</label>

                <input
                  id="email"
                  type="email"
                  name="email"
                  placeholder="Enter email address"
                  value={form.email}
                  onChange={handleChange}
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

          {registeredPatient && (
            <div className="patient-success-area">
              <div
                className="patient-success-message"
                role="status"
              >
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
                  <div className="print-brand-copy">
                    <BrandLogo className="print-brand-logo" />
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
                    <strong>{registeredPatient.registered_date}</strong>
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

                {staffRole !== "receptionist" && <button
                  type="button"
                  className="patient-submit-button"
                  onClick={handleCreateVisit}
                  disabled={!registeredPatient.id}
                >
                  <CalendarDays size={18} />
                  Create Patient Visit
                </button>}

                <button
                  type="button"
                  className="patient-reset-button"
                  onClick={() => embedded && onSelectSection ? onSelectSection("Registered Patients") : navigate("/registered-patients")}
                >
                  <Users size={18} />
                  View Patients
                </button>
              </div>
            </div>
          )}
        </div>
      </main>
    </div>
  );
}

export default PatientRegistration;
