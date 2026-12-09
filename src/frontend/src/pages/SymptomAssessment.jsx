
import { useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";

import {
  Activity,
  ArrowLeft,
  UserRound,
  ClipboardList,
  Stethoscope,
  AlertCircle,
  CalendarDays,
  FileText,
  Search,
} from "lucide-react";

import "./SymptomAssessment.css";

const initialFormData = {
  patient_code: "",
  patient_name: "",
  patient_id: "",
  visit_id: "",
  symptom_name: "",
  description: "",
  duration: "",
  severity: "",
  onset_date: "",
};

const requiredFields = [
  "patient_code",
  "visit_id",
  "symptom_name",
  "description",
];

const fieldLabels = {
  patient_code: "Patient Code",
  visit_id: "Visit ID",
  symptom_name: "Symptom Name",
  description: "Symptom Description",
};

function SymptomAssessment() {
  const navigate = useNavigate();
  const location = useLocation();

  const visitContext = location.state || {};

  const [formData, setFormData] = useState({
    ...initialFormData,
    patient_code: visitContext.patient?.patient_code || "",
    patient_name: visitContext.patient
      ? `${visitContext.patient.first_name || ""} ${
          visitContext.patient.last_name || ""
        }`.trim()
      : "",
    patient_id: visitContext.patient?.id || "",
    visit_id: visitContext.visit_id || "",
  });

  const [errors, setErrors] = useState({});
  const [reviewData, setReviewData] = useState(null);

  const validateForm = () => {
    const newErrors = {};

    requiredFields.forEach((field) => {
      if (!formData[field].trim()) {
        newErrors[field] = `${fieldLabels[field]} is required.`;
      }
    });

    if (formData.onset_date) {
      const selectedDate = new Date(
        `${formData.onset_date}T00:00:00`
      );

      const today = new Date();
      today.setHours(23, 59, 59, 999);

      if (selectedDate > today) {
        newErrors.onset_date = "Onset date cannot be in the future.";
      }
    }

    setErrors(newErrors);

    return Object.keys(newErrors).length === 0;
  };

  const handleChange = (event) => {
    const { name, value } = event.target;

    setFormData((previous) => ({
      ...previous,
      [name]: value,
    }));

    setErrors((previous) => ({
      ...previous,
      [name]: "",
    }));

    setReviewData(null);
  };

  const handleSubmit = (event) => {
    event.preventDefault();

    if (!validateForm()) {
      setReviewData(null);
      return;
    }

    const cleanedData = Object.fromEntries(
      Object.entries(formData).map(([key, value]) => [
        key,
        value.trim(),
      ])
    );

    setReviewData(cleanedData);
  };

  const handleReset = () => {
    setFormData(initialFormData);
    setErrors({});
    setReviewData(null);
  };

  const getFieldProps = (field) => ({
    "aria-invalid": Boolean(errors[field]),
    "aria-describedby": errors[field]
      ? `${field}-error`
      : undefined,
  });

  return (
    <div className="symptom-page">
      <header className="symptom-topbar">
        <div className="symptom-brand">
          <div className="symptom-brand-icon">
            <Activity size={25} />
          </div>

          <div>
            <h2>IntelliTriage</h2>
            <p>Clinical Triage Assistant</p>
          </div>
        </div>

        <button
          type="button"
          className="symptom-back-button"
          onClick={() => navigate("/dashboard")}
        >
          <ArrowLeft size={18} />
          Dashboard
        </button>
      </header>

      <main className="symptom-container">

        <div className="symptom-heading">
          <div>
            <span className="symptom-eyebrow">
              PATIENT CARE / ASSESSMENT
            </span>

            <h1>Patient Symptom Assessment</h1>

            <p>
              Record individual symptoms associated with a
              patient's visit.
            </p>
          </div>

          <div className="symptom-heading-icon">
            <Stethoscope size={35} />
          </div>
        </div>

        <div className="symptom-notice">
          <AlertCircle size={20} />

          <p>
            This form records symptom information. It does not
            independently diagnose patients, calculate emergency
            severity, or replace clinical judgement.
          </p>
        </div>

        {reviewData && (
          <div
            role="status"
            className="symptom-notice symptom-success-notice"
          >
            <ClipboardList size={20} />

            <p>
              <strong>Symptom details ready for review.</strong>
              <br />
              This is a frontend preview only. No information
              has been saved to the database.
            </p>
          </div>
        )}

        <form
          className="symptom-form"
          onSubmit={handleSubmit}
          noValidate
        >

          {/* PATIENT AND VISIT INFORMATION */}

          <section className="symptom-section">

            <div className="symptom-section-heading">
              <div className="symptom-section-icon">
                <UserRound size={21} />
              </div>

              <div>
                <h2>Patient and Visit Information</h2>
                <p>
                  Identify the patient and associated visit.
                </p>
              </div>
            </div>

            <div className="symptom-field">
              <label htmlFor="patient_code">
                Patient Code *
              </label>

              <input
                id="patient_code"
                type="text"
                name="patient_code"
                value={formData.patient_code}
                onChange={handleChange}
                placeholder="Enter registered Patient Code"
                autoComplete="off"
                required
                {...getFieldProps("patient_code")}
              />

              {errors.patient_code && (
                <small
                  id="patient_code-error"
                  className="symptom-field-error"
                >
                  {errors.patient_code}
                </small>
              )}
            </div>

            <div className="symptom-grid">

              <div className="symptom-field">
                <label htmlFor="patient_name">
                  Patient Name
                </label>

                <input
                  id="patient_name"
                  type="text"
                  name="patient_name"
                  value={formData.patient_name}
                  onChange={handleChange}
                  placeholder="Enter patient name"
                />
              </div>

              <div className="symptom-field">
                <label htmlFor="visit_id">
                  Visit ID *
                </label>

                <input
                  id="visit_id"
                  type="text"
                  name="visit_id"
                  value={formData.visit_id}
                  onChange={handleChange}
                  placeholder="Enter Visit UUID"
                  autoComplete="off"
                  required
                  {...getFieldProps("visit_id")}
                />

                {errors.visit_id && (
                  <small
                    id="visit_id-error"
                    className="symptom-field-error"
                  >
                    {errors.visit_id}
                  </small>
                )}
              </div>

            </div>

            <div className="symptom-notice">
              <Search size={19} />

              <p>
                Patient UUID and Visit UUID are separate identifiers.
                The visit UUID is required to associate the symptom
                record with the correct visit.
              </p>
            </div>

          </section>

          {/* SYMPTOM DETAILS */}

          <section className="symptom-section">

            <div className="symptom-section-heading">
              <div className="symptom-section-icon">
                <Activity size={21} />
              </div>

              <div>
                <h2>Symptom Details</h2>
                <p>
                  Record the patient's reported symptom.
                </p>
              </div>
            </div>

            <div className="symptom-field">
              <label htmlFor="symptom_name">
                Symptom Name *
              </label>

              <input
                id="symptom_name"
                type="text"
                name="symptom_name"
                value={formData.symptom_name}
                onChange={handleChange}
                placeholder="Enter the reported symptom name"
                required
                {...getFieldProps("symptom_name")}
              />

              {errors.symptom_name && (
                <small
                  id="symptom_name-error"
                  className="symptom-field-error"
                >
                  {errors.symptom_name}
                </small>
              )}
            </div>

            <div className="symptom-field">
              <label htmlFor="description">
                Symptom Description *
              </label>

              <textarea
                id="description"
                name="description"
                value={formData.description}
                onChange={handleChange}
                placeholder="Describe the symptoms reported by the patient..."
                rows="4"
                required
                {...getFieldProps("description")}
              />

              {errors.description && (
                <small
                  id="description-error"
                  className="symptom-field-error"
                >
                  {errors.description}
                </small>
              )}
            </div>

          </section>

          {/* ADDITIONAL SYMPTOM INFORMATION */}

          <section className="symptom-section">

            <div className="symptom-section-heading">
              <div className="symptom-section-icon">
                <CalendarDays size={21} />
              </div>

              <div>
                <h2>Additional Symptom Information</h2>
                <p>
                  Record additional reported symptom details.
                </p>
              </div>
            </div>

            <div className="symptom-grid">

              <div className="symptom-field">
                <label htmlFor="duration">
                  Symptom Duration
                </label>

                <input
                  id="duration"
                  type="text"
                  name="duration"
                  value={formData.duration}
                  onChange={handleChange}
                  placeholder="Enter reported duration"
                />
              </div>

              <div className="symptom-field">
                <label htmlFor="onset_date">
                  Symptom Onset Date
                </label>

                <input
                  id="onset_date"
                  type="date"
                  name="onset_date"
                  value={formData.onset_date}
                  onChange={handleChange}
                  aria-invalid={Boolean(errors.onset_date)}
                />

                {errors.onset_date && (
                  <small className="symptom-field-error">
                    {errors.onset_date}
                  </small>
                )}
              </div>

            </div>

            <div className="symptom-field">
              <label htmlFor="severity">
                Recorded Symptom Severity
              </label>

              <input
                id="severity"
                type="text"
                name="severity"
                value={formData.severity}
                onChange={handleChange}
                placeholder="Enter recorded severity"
              />

              <small>
                Record the value according to the approved clinical
                assessment protocol. This field does not calculate severity.
              </small>
            </div>

          </section>

          {/* FORM ACTIONS */}

          <div className="symptom-form-footer">

            <p>
              * Required fields. Frontend review only.
            </p>

            <div className="symptom-footer-actions">

              <button
                type="button"
                className="symptom-reset"
                onClick={handleReset}
              >
                Clear Form
              </button>

              <button
                type="submit"
                className="symptom-submit"
              >
                <ClipboardList size={19} />
                Review Symptom
              </button>

            </div>

          </div>

        </form>

        {/* REVIEW PREVIEW */}

        {reviewData && (
          <section className="symptom-section symptom-review-section">

            <div className="symptom-section-heading">
              <div className="symptom-section-icon">
                <FileText size={21} />
              </div>

              <div>
                <h2>Symptom Review</h2>
                <p>
                  Check the entered information.
                </p>
              </div>
            </div>

            <div className="symptom-review-grid">

              <div>
                <span>Patient Code</span>
                <strong>{reviewData.patient_code}</strong>
              </div>

              <div>
                <span>Patient Name</span>
                <strong>
                  {reviewData.patient_name || "Not provided"}
                </strong>
              </div>

              <div>
                <span>Patient UUID</span>
                <strong>{reviewData.patient_id || "Not provided"}</strong>
              </div>

              <div>
                <span>Visit UUID</span>
                <strong>{reviewData.visit_id}</strong>
              </div>

              <div>
                <span>Symptom Name</span>
                <strong>{reviewData.symptom_name}</strong>
              </div>

              <div>
                <span>Symptom Description</span>
                <strong>{reviewData.description}</strong>
              </div>

              <div>
                <span>Duration</span>
                <strong>{reviewData.duration || "Not provided"}</strong>
              </div>

              <div>
                <span>Onset Date</span>
                <strong>{reviewData.onset_date || "Not provided"}</strong>
              </div>

              <div>
                <span>Recorded Severity</span>
                <strong>{reviewData.severity || "Not provided"}</strong>
              </div>

            </div>

            <p className="symptom-review-warning">
              Frontend preview only. No symptom record has been
              saved. No clinical interpretation or triage result
              has been generated.
            </p>

          </section>
        )}

      </main>
    </div>
  );
}

export default SymptomAssessment;
