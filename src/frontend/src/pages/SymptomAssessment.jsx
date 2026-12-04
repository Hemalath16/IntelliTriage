
import { useState } from "react";
import {
  Activity,
  ArrowLeft,
  UserRound,
  ClipboardList,
  Stethoscope,
  AlertCircle,
  Search,
} from "lucide-react";

import "./SymptomAssessment.css";

const PATIENT_STORAGE_KEY = "intellitriage_patients";
const ASSESSMENT_STORAGE_KEY = "intellitriage_assessments";

function generateAssessmentId(existingAssessments) {
  const year = new Date().getFullYear();
  let assessmentId;

  do {
    const randomNumber = Math.floor(100000 + Math.random() * 900000);
    assessmentId = `ITA-${year}-${randomNumber}`;
  } while (
    existingAssessments.some(
      (item) => item.assessment_id === assessmentId
    )
  );

  return assessmentId;
}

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

  const [lookupMessage, setLookupMessage] = useState("");
  const [saveMessage, setSaveMessage] = useState("");
  const [savedAssessment, setSavedAssessment] = useState(null);

  const handleChange = (event) => {
    const { name, value } = event.target;

    setFormData((previous) => ({
      ...previous,
      [name]: value,
    }));

    setSaveMessage("");
    setSavedAssessment(null);
  };

  // Find a registered patient using Patient ID
  const handlePatientLookup = () => {
    const enteredId = formData.patientId.trim();

    if (!enteredId) {
      setLookupMessage("Please enter a Patient ID.");
      return;
    }

    try {
      const savedPatients = JSON.parse(
        localStorage.getItem(PATIENT_STORAGE_KEY) || "[]"
      );

      if (!Array.isArray(savedPatients)) {
        setLookupMessage("Patient records are not in a valid format.");
        return;
      }

      const patient = savedPatients.find(
        (item) =>
          String(item.patient_id || "").trim().toLowerCase() ===
          enteredId.toLowerCase()
      );

      if (!patient) {
        setFormData((previous) => ({
          ...previous,
          patientName: "",
          age: "",
          gender: "",
        }));

        setLookupMessage(
          "Patient not found. Please check the Patient ID."
        );
        return;
      }

      setFormData((previous) => ({
        ...previous,
        patientName: patient.patient_name || "",
        age: String(patient.age ?? ""),
        gender: patient.gender || "",
      }));

      setLookupMessage(
        "Patient details found and filled successfully."
      );
    } catch (error) {
      console.error("Patient lookup error:", error);
      setLookupMessage("Unable to read patient records.");
    }
  };

  // Save assessment details
  const handleSubmit = (event) => {
    event.preventDefault();

    try {
      const savedData = localStorage.getItem(
        ASSESSMENT_STORAGE_KEY
      );

      const existingAssessments = savedData
        ? JSON.parse(savedData)
        : [];

      if (!Array.isArray(existingAssessments)) {
        throw new Error("Invalid assessment storage data.");
      }

      const assessment = {
        assessment_id: generateAssessmentId(existingAssessments),
        patient_id: formData.patientId.trim(),
        patient_name: formData.patientName.trim(),
        age: formData.age,
        gender: formData.gender,
        chief_complaint: formData.chiefComplaint.trim(),
        symptoms: formData.symptoms.trim(),
        duration: formData.duration.trim(),
        pain_level: formData.painLevel,
        notes: formData.notes.trim(),
        assessment_date: new Date().toISOString(),
        status: "Pending Clinical Review",
      };

      const updatedAssessments = [
        ...existingAssessments,
        assessment,
      ];

      localStorage.setItem(
        ASSESSMENT_STORAGE_KEY,
        JSON.stringify(updatedAssessments)
      );

      setSavedAssessment(assessment);
      setSaveMessage("Assessment saved successfully!");
    } catch (error) {
      console.error("Assessment saving error:", error);

      setSaveMessage(
        "Unable to save assessment. Please try again."
      );

      setSavedAssessment(null);
    }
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
          type="button"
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
            This form records assessment information only. It does not
            independently diagnose patients or determine emergency
            severity.
          </p>
        </div>

        {saveMessage && (
          <div
            role="status"
            style={{
              background: savedAssessment ? "#e8f7f1" : "#fff0ed",
              border: `1px solid ${
                savedAssessment ? "#8bd3b5" : "#f0b5a9"
              }`,
              borderRadius: "12px",
              padding: "16px",
              marginBottom: "20px",
              color: savedAssessment ? "#087653" : "#b42318",
            }}
          >
            <strong>{saveMessage}</strong>

            {savedAssessment && (
              <p style={{ marginTop: "8px" }}>
                Assessment ID:{" "}
                <strong>{savedAssessment.assessment_id}</strong>
                <br />
                Patient: {savedAssessment.patient_name}
                <br />
                Status: {savedAssessment.status}
              </p>
            )}
          </div>
        )}

        <form className="symptom-form" onSubmit={handleSubmit}>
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

            <div className="symptom-field">
              <label>Patient ID *</label>

              <div className="symptom-patient-search">
                <input
                  type="text"
                  name="patientId"
                  value={formData.patientId}
                  onChange={handleChange}
                  placeholder="Enter registered Patient ID"
                  required
                />

                <button
                  type="button"
                  onClick={handlePatientLookup}
                  title="Find patient"
                >
                  <Search size={19} />
                  Find Patient
                </button>
              </div>

              {lookupMessage && (
                <p
                  style={{
                    marginTop: "8px",
                    fontSize: "13px",
                    color: lookupMessage.includes("successfully")
                      ? "#047D78"
                      : "#c0392b",
                  }}
                >
                  {lookupMessage}
                </p>
              )}
            </div>

            <div className="symptom-grid">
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
                  <option value="Prefer not to say">
                    Prefer not to say
                  </option>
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
                  <option value="Unable to assess">
                    Unable to assess
                  </option>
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
