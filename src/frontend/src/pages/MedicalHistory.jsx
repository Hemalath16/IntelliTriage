
import { useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";

import {
  ArrowLeft,
  ClipboardList,
  RotateCcw,
  ClipboardCheck,
} from "lucide-react";

import "./MedicalHistory.css";

const initialForm = {
  condition_name: "",
  description: "",
  diagnosed_date: "",
  status: "",
};

const requiredFields = ["condition_name"];

const fieldLabels = {
  condition_name: "Condition Name",
};

function MedicalHistory() {
  const navigate = useNavigate();
  const location = useLocation();

  // Receive the selected patient from the previous page.
  const selectedPatient = location.state?.patient || null;

  // Backend patient UUID is stored internally.
  const patientId = selectedPatient?.id || "";

  // Patient Code is used for display.
  const patientCode = selectedPatient?.patient_code || "";

  const patientName = selectedPatient
    ? `${selectedPatient.first_name || ""} ${
        selectedPatient.last_name || ""
      }`.trim()
    : "";

  const [formData, setFormData] = useState(initialForm);
  const [reviewData, setReviewData] = useState(null);
  const [errors, setErrors] = useState({});

  const validateForm = () => {
    const newErrors = {};

    if (!patientId) {
      newErrors.patient_id =
        "Please select a registered patient before recording medical history.";
    }

    if (!patientCode) {
      newErrors.patient_code =
        "Patient Code is unavailable for the selected patient.";
    }

    requiredFields.forEach((field) => {
      if (!formData[field].trim()) {
        newErrors[field] = `${fieldLabels[field]} is required.`;
      }
    });

    if (formData.diagnosed_date) {
      const selectedDate = new Date(
        `${formData.diagnosed_date}T00:00:00`
      );

      const today = new Date();
      today.setHours(0, 0, 0, 0);

      if (Number.isNaN(selectedDate.getTime())) {
        newErrors.diagnosed_date =
          "Enter a valid diagnosis date.";
      } else if (selectedDate > today) {
        newErrors.diagnosed_date =
          "Diagnosis date cannot be in the future.";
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

    // Keep UUID and Patient Code together in the review.
    setReviewData({
      patient_id: patientId,
      patient_code: patientCode,
      patient_name: patientName,
      ...cleanedData,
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
    <div className="medical-history-page">
      <div className="medical-history-container">

        <header className="medical-history-header">
          <button
            type="button"
            className="medical-history-back"
            onClick={() => navigate("/dashboard")}
          >
            <ArrowLeft size={18} />
            Back to Dashboard
          </button>

          <div className="medical-history-heading">
            <div className="medical-history-icon">
              <ClipboardList size={28} />
            </div>

            <div>
              <h1>Medical History</h1>
              <p>
                Record and review a patient's medical history
              </p>
            </div>
          </div>
        </header>

        <main className="medical-history-content">

          <section className="medical-history-info">
            <ClipboardList size={22} />

            <div>
              <strong>Patient Medical History Record</strong>

              <p>
                Record documented medical conditions and their
                associated information. Ensure that the information
                is based on available patient records.
              </p>
            </div>
          </section>

          {!selectedPatient && (
            <section className="medical-history-warning">
              <strong>No patient selected</strong>

              <p>
                Please open Medical History from a registered
                patient's record. A patient UUID is required
                to associate medical history with the correct patient.
              </p>

              <button
                type="button"
                onClick={() => navigate("/registered-patients")}
              >
                Go to Registered Patients
              </button>
            </section>
          )}

          <form
            className="medical-history-form"
            onSubmit={handleSubmit}
            noValidate
          >

            <div className="medical-history-section-title">
              <h2>Patient Information</h2>

              <p>
                Confirm the selected patient before recording history.
              </p>
            </div>

            <div className="medical-history-field">
              <label>Patient Code</label>

              <input
                type="text"
                value={patientCode}
                placeholder="No patient selected"
                readOnly
              />

              {errors.patient_code && (
                <small
                  className="medical-history-field-error"
                >
                  {errors.patient_code}
                </small>
              )}
            </div>

            <div className="medical-history-field">
              <label>Patient Name</label>

              <input
                type="text"
                value={patientName}
                placeholder="No patient selected"
                readOnly
              />
            </div>

            {errors.patient_id && (
              <small className="medical-history-field-error">
                {errors.patient_id}
              </small>
            )}

            <div className="medical-history-divider" />

            <div className="medical-history-section-title">
              <h2>Medical Condition Details</h2>

              <p>
                Enter the available medical history information.
              </p>
            </div>

            <div className="medical-history-field">
              <label htmlFor="condition_name">
                Condition Name *
              </label>

              <input
                id="condition_name"
                name="condition_name"
                type="text"
                value={formData.condition_name}
                onChange={handleChange}
                placeholder="Enter documented condition"
                required
                {...getFieldProps("condition_name")}
              />

              {errors.condition_name && (
                <small
                  id="condition_name-error"
                  className="medical-history-field-error"
                >
                  {errors.condition_name}
                </small>
              )}
            </div>

            <div className="medical-history-field medical-history-description">
              <label htmlFor="description">
                Description
              </label>

              <textarea
                id="description"
                name="description"
                rows="4"
                value={formData.description}
                onChange={handleChange}
                placeholder="Enter additional documented details"
              />
            </div>

            <div className="medical-history-grid">

              <div className="medical-history-field">
                <label htmlFor="diagnosed_date">
                  Diagnosed Date
                </label>

                <input
                  id="diagnosed_date"
                  name="diagnosed_date"
                  type="date"
                  value={formData.diagnosed_date}
                  onChange={handleChange}
                  {...getFieldProps("diagnosed_date")}
                />

                {errors.diagnosed_date && (
                  <small
                    id="diagnosed_date-error"
                    className="medical-history-field-error"
                  >
                    {errors.diagnosed_date}
                  </small>
                )}
              </div>

              <div className="medical-history-field">
                <label htmlFor="status">
                  Status
                </label>

                <input
                  id="status"
                  name="status"
                  type="text"
                  value={formData.status}
                  onChange={handleChange}
                  placeholder="Enter documented status"
                />
              </div>

            </div>

            <div className="medical-history-actions">
              <button
                type="button"
                className="medical-history-reset"
                onClick={handleReset}
              >
                <RotateCcw size={17} />
                Clear Form
              </button>

              <button
                type="submit"
                className="medical-history-submit"
              >
                <ClipboardCheck size={18} />
                Review Medical History
              </button>
            </div>

          </form>

          {reviewData && (
            <section className="medical-history-review">

              <h2>Medical History Review</h2>

              <p className="medical-history-patient">
                Patient Code:{" "}
                <strong>{reviewData.patient_code}</strong>
              </p>

              <p className="medical-history-patient">
                Patient Name:{" "}
                <strong>
                  {reviewData.patient_name || "Not available"}
                </strong>
              </p>

              <div className="medical-history-review-grid">

                <div>
                  <span>Condition Name</span>
                  <strong>{reviewData.condition_name}</strong>
                </div>

                <div>
                  <span>Diagnosed Date</span>
                  <strong>
                    {reviewData.diagnosed_date || "Not entered"}
                  </strong>
                </div>

                <div>
                  <span>Status</span>
                  <strong>
                    {reviewData.status || "Not entered"}
                  </strong>
                </div>

                <div>
                  <span>Description</span>
                  <strong>
                    {reviewData.description || "Not entered"}
                  </strong>
                </div>

              </div>

              <p className="medical-history-warning">
                Frontend review only. This information has not been
                saved to the database.
              </p>

            </section>
          )}

        </main>
      </div>
    </div>
  );
}

export default MedicalHistory;
