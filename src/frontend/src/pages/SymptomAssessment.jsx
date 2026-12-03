
import { useState } from "react";
import {
  Activity,
  ArrowLeft,
  UserRound,
  Search,
  ClipboardList,
  Stethoscope,
  CalendarDays,
  AlertCircle,
} from "lucide-react";

import "./SymptomAssessment.css";

function SymptomAssessment() {
  const [formData, setFormData] = useState({
    patientId: "",
    patientName: "",
    age: "",
    gender: "",
    chiefComplaint: "",
    symptoms: "",
    duration: "",
    painLevel: "",
    notes: "",
  });

  const handleChange = (event) => {
    const { name, value } = event.target;

    setFormData((previous) => ({
      ...previous,
      [name]: value,
    }));
  };

  const handleSubmit = (event) => {
    event.preventDefault();

    alert(
      "Symptom assessment details captured successfully. Clinical triage evaluation is not yet connected."
    );
  };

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
          className="symptom-back-button"
          onClick={() => window.history.back()}
        >
          <ArrowLeft size={18} />
          Back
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
              Record the patient's symptoms and relevant clinical
              information for review by qualified medical staff.
            </p>
          </div>

          <div className="symptom-heading-icon">
            <Stethoscope size={35} />
          </div>
        </div>

        <div className="symptom-notice">
          <AlertCircle size={20} />

          <p>
            This form only records assessment information. It does not
            independently diagnose patients or determine emergency
            severity.
          </p>
        </div>

        <form
          className="symptom-form"
          onSubmit={handleSubmit}
        >
          <section className="symptom-section">
            <div className="symptom-section-heading">
              <div className="symptom-section-icon">
                <UserRound size={21} />
              </div>

              <div>
                <h2>Patient Information</h2>
                <p>Enter the patient's identification details.</p>
              </div>
            </div>

            <div className="symptom-grid">
              <div className="symptom-field">
                <label>Patient ID *</label>

                <input
                  type="text"
                  name="patientId"
                  value={formData.patientId}
                  onChange={handleChange}
                  placeholder="Enter patient ID"
                  required
                />
              </div>

              <div className="symptom-field">
                <label>Patient Name *</label>

                <input
                  type="text"
                  name="patientName"
                  value={formData.patientName}
                  onChange={handleChange}
                  placeholder="Enter patient name"
                  required
                />
              </div>

              <div className="symptom-field">
                <label>Age *</label>

                <input
                  type="number"
                  name="age"
                  value={formData.age}
                  onChange={handleChange}
                  placeholder="Enter age"
                  min="0"
                  max="120"
                  required
                />
              </div>

              <div className="symptom-field">
                <label>Gender *</label>

                <select
                  name="gender"
                  value={formData.gender}
                  onChange={handleChange}
                  required
                >
                  <option value="">Select gender</option>
                  <option value="Male">Male</option>
                  <option value="Female">Female</option>
                  <option value="Other">Other</option>
                </select>
              </div>
            </div>
          </section>

          <section className="symptom-section">
            <div className="symptom-section-heading">
              <div className="symptom-section-icon">
                <Activity size={21} />
              </div>

              <div>
                <h2>Symptom Details</h2>
                <p>Record the patient's reported symptoms.</p>
              </div>
            </div>

            <div className="symptom-field">
              <label>Chief Complaint *</label>

              <input
                type="text"
                name="chiefComplaint"
                value={formData.chiefComplaint}
                onChange={handleChange}
                placeholder="Main reason for visiting the hospital"
                required
              />
            </div>

            <div className="symptom-field">
              <label>Symptoms Description *</label>

              <textarea
                name="symptoms"
                value={formData.symptoms}
                onChange={handleChange}
                placeholder="Describe the symptoms reported by the patient..."
                rows="4"
                required
              />
            </div>

            <div className="symptom-grid">
              <div className="symptom-field">
                <label>Symptom Duration</label>

                <input
                  type="text"
                  name="duration"
                  value={formData.duration}
                  onChange={handleChange}
                  placeholder="e.g. 2 days"
                />
              </div>

              <div className="symptom-field">
                <label>Pain Level (if applicable)</label>

                <select
                  name="painLevel"
                  value={formData.painLevel}
                  onChange={handleChange}
                >
                  <option value="">Select pain level</option>
                  <option value="No pain">No pain</option>
                  <option value="Mild">Mild</option>
                  <option value="Moderate">Moderate</option>
                  <option value="Severe">Severe</option>
                  <option value="Unable to assess">Unable to assess</option>
                </select>
              </div>
            </div>

            <div className="symptom-field">
              <label>Additional Clinical Notes</label>

              <textarea
                name="notes"
                value={formData.notes}
                onChange={handleChange}
                placeholder="Enter any additional observations..."
                rows="3"
              />
            </div>
          </section>

          <div className="symptom-form-footer">
            <p>* Required fields</p>

            <button type="submit" className="symptom-submit">
              <ClipboardList size={19} />
              Save Assessment
            </button>
          </div>
        </form>
      </main>
    </div>
  );
}

export default SymptomAssessment;
