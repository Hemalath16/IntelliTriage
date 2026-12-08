
import { useState } from "react";
import { useNavigate } from "react-router-dom";

import {
  Activity,
  ArrowLeft,
  ClipboardCheck,
  RotateCcw,
} from "lucide-react";

import "./VitalSigns.css";

const initialForm = {
  patient_code: "",
  patient_name: "",
  visit_id: "",
  temperature: "",
  heart_rate: "",
  respiratory_rate: "",
  systolic_bp: "",
  diastolic_bp: "",
  oxygen_saturation: "",
  avpu: "",
};

const vitalFields = [
  "temperature",
  "heart_rate",
  "respiratory_rate",
  "systolic_bp",
  "diastolic_bp",
  "oxygen_saturation",
];

const vitalLabels = {
  temperature: "Temperature",
  heart_rate: "Heart Rate",
  respiratory_rate: "Respiratory Rate",
  systolic_bp: "Systolic Blood Pressure",
  diastolic_bp: "Diastolic Blood Pressure",
  oxygen_saturation: "Oxygen Saturation",
};

const units = {
  temperature: "°C",
  heart_rate: "bpm",
  respiratory_rate: "breaths/min",
  systolic_bp: "mmHg",
  diastolic_bp: "mmHg",
  oxygen_saturation: "%",
};

const avpuOptions = [
  { value: "A", label: "A - Alert" },
  { value: "V", label: "V - Responds to Voice" },
  { value: "P", label: "P - Responds to Pain" },
  { value: "U", label: "U - Unresponsive" },
];

function VitalSigns() {
  const navigate = useNavigate();

  const [formData, setFormData] = useState(initialForm);
  const [reviewData, setReviewData] = useState(null);
  const [errors, setErrors] = useState({});

  const handleChange = (event) => {
    const { name, value } = event.target;

    setFormData((previous) => ({
      ...previous,
      [name]: value,
    }));

    setErrors((previous) => ({
      ...previous,
      [name]: "",
      form: "",
    }));

    setReviewData(null);
  };

  const validateForm = () => {
    const newErrors = {};

    if (!formData.patient_code.trim()) {
      newErrors.patient_code = "Patient Code is required.";
    }

    const hasAtLeastOneMeasurement =
      vitalFields.some(
        (field) => formData[field].trim() !== ""
      ) || formData.avpu !== "";

    if (!hasAtLeastOneMeasurement) {
      newErrors.form =
        "Please enter at least one vital sign measurement or AVPU finding.";
    }

    vitalFields.forEach((field) => {
      const value = formData[field].trim();

      if (value !== "" && !Number.isFinite(Number(value))) {
        newErrors[field] = "Enter a valid numeric measurement.";
      }
    });

    if (
      formData.avpu !== "" &&
      !["A", "V", "P", "U"].includes(formData.avpu)
    ) {
      newErrors.avpu = "Select a valid AVPU value.";
    }

    setErrors(newErrors);

    return Object.keys(newErrors).length === 0;
  };

  const handleSubmit = (event) => {
    event.preventDefault();

    if (!validateForm()) {
      setReviewData(null);
      return;
    }

    const preview = {};

    vitalFields.forEach((field) => {
      preview[field] =
        formData[field].trim() === ""
          ? ""
          : Number(formData[field]);
    });

    setReviewData({
      patient_code: formData.patient_code.trim(),
      patient_name: formData.patient_name.trim(),
      visit_id: formData.visit_id.trim(),
      avpu: formData.avpu,
      ...preview,
    });
  };

  const handleReset = () => {
    setFormData(initialForm);
    setReviewData(null);
    setErrors({});
  };

  const getFieldProps = (field) => ({
    "aria-invalid": Boolean(errors[field]),
    "aria-describedby": errors[field]
      ? `${field}-error`
      : undefined,
  });

  return (
    <div className="vitals-page">
      <div className="vitals-container">

        <header className="vitals-header">
          <button
            type="button"
            className="vitals-back-button"
            onClick={() => navigate("/dashboard")}
          >
            <ArrowLeft size={18} />
            Back to Dashboard
          </button>

          <div className="vitals-heading">
            <div className="vitals-heading-icon">
              <Activity size={28} />
            </div>

            <div>
              <h1>Vital Signs</h1>
              <p>
                Record and review patient vital sign measurements
              </p>
            </div>
          </div>
        </header>

        <main className="vitals-content">

          <section className="vitals-info-card">
            <Activity size={21} />

            <div>
              <strong>Patient Vital Signs Record</strong>

              <p>
                Enter the available measurements accurately.
                Clinical interpretation and backend integration
                will be handled separately.
              </p>
            </div>
          </section>

          <form
            onSubmit={handleSubmit}
            className="vitals-form"
            noValidate
          >

            <div className="vitals-section-heading">
              <h2>Patient Information</h2>

              <p>
                Identify the patient and the visit associated
                with these measurements.
              </p>
            </div>

            <div className="vitals-grid">

              <div className="vitals-field">
                <label htmlFor="patient_code">
                  Patient Code *
                </label>

                <input
                  id="patient_code"
                  name="patient_code"
                  type="text"
                  value={formData.patient_code}
                  onChange={handleChange}
                  placeholder="Enter Patient Code"
                  autoComplete="off"
                  required
                  {...getFieldProps("patient_code")}
                />

                {errors.patient_code && (
                  <small
                    id="patient_code-error"
                    className="vitals-field-error"
                  >
                    {errors.patient_code}
                  </small>
                )}
              </div>

              <div className="vitals-field">
                <label htmlFor="patient_name">
                  Patient Name
                </label>

                <input
                  id="patient_name"
                  name="patient_name"
                  type="text"
                  value={formData.patient_name}
                  onChange={handleChange}
                  placeholder="Enter Patient Name"
                />
              </div>

              <div className="vitals-field">
                <label htmlFor="visit_id">
                  Visit ID
                </label>

                <input
                  id="visit_id"
                  name="visit_id"
                  type="text"
                  value={formData.visit_id}
                  onChange={handleChange}
                  placeholder="Enter Visit UUID when available"
                  autoComplete="off"
                />

                <small>
                  This is the visit identifier, not the patient code.
                  Visit selection will be connected to the visit
                  workflow later.
                </small>
              </div>

            </div>

            <div className="vitals-divider" />

            <div className="vitals-section-heading">
              <h2>Vital Sign Measurements</h2>

              <p>
                Enter the measurements available for this patient.
                At least one measurement or AVPU finding is required.
              </p>
            </div>

            <div className="vitals-grid">

              {vitalFields.map((field) => (
                <div className="vitals-field" key={field}>
                  <label htmlFor={field}>
                    {vitalLabels[field]} ({units[field]})
                  </label>

                  <input
                    id={field}
                    name={field}
                    type="number"
                    step="any"
                    value={formData[field]}
                    onChange={handleChange}
                    placeholder={`Enter ${vitalLabels[field].toLowerCase()}`}
                    {...getFieldProps(field)}
                  />

                  {errors[field] && (
                    <small
                      id={`${field}-error`}
                      className="vitals-field-error"
                    >
                      {errors[field]}
                    </small>
                  )}
                </div>
              ))}

            </div>

            <div className="vitals-divider" />

            <div className="vitals-section-heading">
              <h2>Consciousness Assessment (AVPU)</h2>

              <p>
                Record the observed AVPU response.
              </p>
            </div>

            <div className="vitals-field">
              <label htmlFor="avpu">
                AVPU Status
              </label>

              <select
                id="avpu"
                name="avpu"
                value={formData.avpu}
                onChange={handleChange}
                {...getFieldProps("avpu")}
              >
                <option value="">Select AVPU status</option>

                {avpuOptions.map((option) => (
                  <option
                    key={option.value}
                    value={option.value}
                  >
                    {option.label}
                  </option>
                ))}
              </select>

              {errors.avpu && (
                <small
                  id="avpu-error"
                  className="vitals-field-error"
                >
                  {errors.avpu}
                </small>
              )}
            </div>

            {errors.form && (
              <div className="vitals-error" role="alert">
                {errors.form}
              </div>
            )}

            <div className="vitals-actions">
              <button
                type="button"
                onClick={handleReset}
                className="vitals-reset"
              >
                <RotateCcw size={17} />
                Clear Form
              </button>

              <button
                type="submit"
                className="vitals-submit"
              >
                <ClipboardCheck size={18} />
                Review Vital Signs
              </button>
            </div>

          </form>

          {reviewData && (
            <section className="vitals-review">

              <h2>Vital Signs Review</h2>

              <p className="vitals-review-patient">
                Patient Code:{" "}
                <strong>{reviewData.patient_code}</strong>
              </p>

              {reviewData.patient_name && (
                <p className="vitals-review-patient">
                  Patient Name:{" "}
                  <strong>{reviewData.patient_name}</strong>
                </p>
              )}

              {reviewData.visit_id && (
                <p className="vitals-review-patient">
                  Visit ID:{" "}
                  <strong>{reviewData.visit_id}</strong>
                </p>
              )}

              <div className="vitals-review-grid">

                {vitalFields.map((field) => (
                  <div
                    className="vitals-review-item"
                    key={field}
                  >
                    <span>{vitalLabels[field]}</span>

                    <strong>
                      {reviewData[field] === ""
                        ? "Not entered"
                        : `${reviewData[field]} ${units[field]}`}
                    </strong>
                  </div>
                ))}

                <div className="vitals-review-item">
                  <span>AVPU Status</span>

                  <strong>
                    {reviewData.avpu
                      ? avpuOptions.find(
                          (option) =>
                            option.value === reviewData.avpu
                        )?.label
                      : "Not entered"}
                  </strong>
                </div>

              </div>

              <p className="vitals-review-note">
                This is a frontend review preview only. The
                measurements have not been saved to the database.
                No clinical interpretation or triage classification
                has been generated.
              </p>

            </section>
          )}

        </main>
      </div>
    </div>
  );
}

export default VitalSigns;
