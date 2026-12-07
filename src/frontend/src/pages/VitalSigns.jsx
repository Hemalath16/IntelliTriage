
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
  temperature: "",
  heart_rate: "",
  respiratory_rate: "",
  systolic_bp: "",
  diastolic_bp: "",
  oxygen_saturation: "",
};

function VitalSigns() {
  const navigate = useNavigate();

  const [formData, setFormData] = useState(initialForm);
  const [reviewData, setReviewData] = useState(null);
  const [error, setError] = useState("");

  const handleChange = (event) => {
    const { name, value } = event.target;

    setFormData((previous) => ({
      ...previous,
      [name]: value,
    }));

    setReviewData(null);
    setError("");
  };

  const handleSubmit = (event) => {
    event.preventDefault();

    if (!formData.patient_code.trim()) {
      setError("Please enter the Patient Code.");
      return;
    }

    const vitalFields = [
      "temperature",
      "heart_rate",
      "respiratory_rate",
      "systolic_bp",
      "diastolic_bp",
      "oxygen_saturation",
    ];

    const hasAtLeastOneVital = vitalFields.some(
      (field) => formData[field].trim() !== ""
    );

    if (!hasAtLeastOneVital) {
      setError("Please enter at least one vital sign.");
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
      ...preview,
    });

    setError("");
  };

  const handleReset = () => {
    setFormData(initialForm);
    setReviewData(null);
    setError("");
  };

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

          <form onSubmit={handleSubmit} className="vitals-form">
            <div className="vitals-section-heading">
              <h2>Patient Information</h2>
              <p>Identify the patient before recording measurements.</p>
            </div>

            <div className="vitals-field">
              <label htmlFor="patient_code">Patient Code *</label>
              <input
                id="patient_code"
                name="patient_code"
                type="text"
                value={formData.patient_code}
                onChange={handleChange}
                placeholder="Enter Patient Code"
                required
              />
              <small>
                The active visit will be identified during backend
                integration.
              </small>
            </div>

            <div className="vitals-divider" />

            <div className="vitals-section-heading">
              <h2>Vital Sign Measurements</h2>
              <p>
                Enter the measurements available for this patient.
                At least one measurement is required.
              </p>
            </div>

            <div className="vitals-grid">
              <div className="vitals-field">
                <label htmlFor="temperature">
                  Temperature ({units.temperature})
                </label>
                <input
                  id="temperature"
                  name="temperature"
                  type="number"
                  step="any"
                  value={formData.temperature}
                  onChange={handleChange}
                  placeholder="Enter temperature"
                />
              </div>

              <div className="vitals-field">
                <label htmlFor="heart_rate">
                  Heart Rate ({units.heart_rate})
                </label>
                <input
                  id="heart_rate"
                  name="heart_rate"
                  type="number"
                  step="any"
                  value={formData.heart_rate}
                  onChange={handleChange}
                  placeholder="Enter heart rate"
                />
              </div>

              <div className="vitals-field">
                <label htmlFor="respiratory_rate">
                  Respiratory Rate ({units.respiratory_rate})
                </label>
                <input
                  id="respiratory_rate"
                  name="respiratory_rate"
                  type="number"
                  step="any"
                  value={formData.respiratory_rate}
                  onChange={handleChange}
                  placeholder="Enter respiratory rate"
                />
              </div>

              <div className="vitals-field">
                <label htmlFor="systolic_bp">
                  Systolic Blood Pressure ({units.systolic_bp})
                </label>
                <input
                  id="systolic_bp"
                  name="systolic_bp"
                  type="number"
                  step="any"
                  value={formData.systolic_bp}
                  onChange={handleChange}
                  placeholder="Enter systolic BP"
                />
              </div>

              <div className="vitals-field">
                <label htmlFor="diastolic_bp">
                  Diastolic Blood Pressure ({units.diastolic_bp})
                </label>
                <input
                  id="diastolic_bp"
                  name="diastolic_bp"
                  type="number"
                  step="any"
                  value={formData.diastolic_bp}
                  onChange={handleChange}
                  placeholder="Enter diastolic BP"
                />
              </div>

              <div className="vitals-field">
                <label htmlFor="oxygen_saturation">
                  Oxygen Saturation ({units.oxygen_saturation})
                </label>
                <input
                  id="oxygen_saturation"
                  name="oxygen_saturation"
                  type="number"
                  step="any"
                  value={formData.oxygen_saturation}
                  onChange={handleChange}
                  placeholder="Enter oxygen saturation"
                />
              </div>
            </div>

            {error && (
              <div className="vitals-error" role="alert">
                {error}
              </div>
            )}

            <div className="vitals-actions">
              <button type="button" onClick={handleReset} className="vitals-reset">
                <RotateCcw size={17} />
                Clear Form
              </button>

              <button type="submit" className="vitals-submit">
                <ClipboardCheck size={18} />
                Review Vital Signs
              </button>
            </div>
          </form>

          {reviewData && (
            <section className="vitals-review">
              <h2>Vital Signs Review</h2>

              <p className="vitals-review-patient">
                Patient Code: <strong>{reviewData.patient_code}</strong>
              </p>

              <div className="vitals-review-grid">
                {Object.keys(vitalLabels).map((field) => (
                  <div className="vitals-review-item" key={field}>
                    <span>{vitalLabels[field]}</span>
                    <strong>
                      {reviewData[field] === ""
                        ? "Not entered"
                        : `${reviewData[field]} ${units[field]}`}
                    </strong>
                  </div>
                ))}
              </div>

              <p className="vitals-review-note">
                This is a frontend review preview only. The
                measurements have not been saved to the database.
              </p>
            </section>
          )}
        </main>
      </div>
    </div>
  );
}

export default VitalSigns;
