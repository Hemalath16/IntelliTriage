
import { useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";

import {
  ArrowLeft,
  ClipboardList,
  UserRound,
  RotateCcw,
  ClipboardCheck,
  LoaderCircle,
  CheckCircle,
  AlertCircle,
  Activity,
  HeartPulse,
  IdCard,
  ArrowRight,
} from "lucide-react";

import { apiRequest } from "../services/api";
import "./VisitCreation.css";

function extractCreatedVisit(response) {
  const visit =
    response?.visit?.[0] ||
    response?.visit ||
    response?.data?.visit?.[0] ||
    response?.data?.visit ||
    response?.data ||
    response;

  const visitId =
    visit?.visit_id ||
    visit?.id ||
    response?.visit_id ||
    response?.data?.visit_id;

  return visitId ? { ...visit, visit_id: visitId } : null;
}

function VisitCreation() {
  const navigate = useNavigate();
  const location = useLocation();

  const patient = location.state?.patient || null;

  const [formData, setFormData] = useState({
    chief_complaint: "",
    visit_type: "",
  });

  const [errors, setErrors] = useState({});
  const [reviewData, setReviewData] = useState(null);
  const [createdVisit, setCreatedVisit] = useState(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [apiError, setApiError] = useState("");

  const patientName = patient
    ? `${patient.first_name || ""} ${patient.last_name || ""}`.trim()
    : "";

<<<<<<< HEAD
  const accessToken = sessionStorage.getItem("intellitriage_access_token");
=======
  // Use the same token key as Login.jsx.
  const getAccessToken = () =>
    sessionStorage.getItem("intellitriage_access_token") || "";
>>>>>>> 058494242a7a4b8e2c71235c2c1f802403c507cf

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
    setApiError("");
  };

  const handleSubmit = (event) => {
    event.preventDefault();

    const newErrors = {};

    if (!patient?.id) {
      newErrors.patient =
        "Please select a valid registered patient.";
    }

    if (!formData.chief_complaint.trim()) {
      newErrors.chief_complaint =
        "Chief complaint is required.";
    }

    if (formData.chief_complaint.trim().length > 1000) {
      newErrors.chief_complaint =
        "Chief complaint must not exceed 1000 characters.";
    }

    setErrors(newErrors);

    if (Object.keys(newErrors).length > 0) {
      setReviewData(null);
      return;
    }

    setApiError("");

    setReviewData({
      patient_id: patient.id,
      patient_code: patient.patient_code || "Not assigned",
      patient_name: patientName || "Name not available",
      chief_complaint: formData.chief_complaint.trim(),
      visit_type: formData.visit_type.trim(),
    });
  };

  const handleCreateVisit = async () => {
    if (!reviewData || isSubmitting || createdVisit) return;

    const accessToken = getAccessToken();

    if (!accessToken) {
      setApiError("Your login session is missing. Please log in again.");
      return;
    }

    setIsSubmitting(true);
    setApiError("");

    try {
      const requestBody = {
        patient_id: patient.id,
        chief_complaint: reviewData.chief_complaint,
      };

      if (reviewData.visit_type) {
        requestBody.visit_type = reviewData.visit_type;
      }

      const response = await apiRequest("/api/nurse/visits", {
        method: "POST",
        body: requestBody,
        accessToken,
      });

      const savedVisit = extractCreatedVisit(response);

      if (!savedVisit) {
        throw new Error(
          "The backend did not return a Visit ID. Check the visit record before trying again."
        );
      }

      setCreatedVisit(savedVisit);
    } catch (error) {
      console.error("Visit creation error:", error);

      if (error.status === 401) {
        sessionStorage.removeItem("intellitriage_access_token");
        sessionStorage.removeItem("intellitriage_refresh_token");
        sessionStorage.removeItem("intellitriage_staff");

        setApiError("Your session has expired. Please log in again.");
        navigate("/login", { replace: true });
      } else if (error.status === 403) {
        setApiError("Your account does not have permission to create visits.");
      } else {
        setApiError(
          error.message || "Unable to create the patient visit."
        );
      }
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleReset = () => {
    if (createdVisit || isSubmitting) return;

    setFormData({
      chief_complaint: "",
      visit_type: "",
    });

    setErrors({});
    setReviewData(null);
    setApiError("");
  };

  const continueToVitalSigns = () => {
    if (!createdVisit?.visit_id) return;

    navigate("/vital-signs", {
      state: {
        patient,
        visit_id: createdVisit.visit_id,
        visit: createdVisit,
      },
    });
  };

  const continueToSymptoms = () => {
    if (!createdVisit?.visit_id) return;

    navigate("/symptom-assessment", {
      state: {
        patient,
        visit_id: createdVisit.visit_id,
        visit: createdVisit,
      },
    });
  };

  if (!patient) {
    return (
      <div className="visit-page">
        <main className="visit-container">
          <button
            type="button"
            className="visit-back-button"
            onClick={() => navigate("/registered-patients")}
          >
            <ArrowLeft size={18} />
            Back to Patients
          </button>

          <section className="visit-warning">
            <UserRound size={34} />
            <h2>No Patient Selected</h2>
            <p>
              Select a registered patient before creating a new visit.
            </p>
            <button
              type="button"
              onClick={() => navigate("/registered-patients")}
            >
              View Registered Patients
              <ArrowRight size={17} />
            </button>
          </section>
        </main>
      </div>
    );
  }

  return (
    <div className="visit-page">
      <div className="visit-container">

        <header className="visit-header">
          <button
            type="button"
            className="visit-back-button"
            onClick={() => navigate("/registered-patients")}
          >
            <ArrowLeft size={18} />
            Back to Patients
          </button>

          <div className="visit-title">
            <div className="visit-title-icon">
              <ClipboardList size={27} />
            </div>

            <div>
              <span className="visit-eyebrow">PATIENT MANAGEMENT</span>
              <h1>Create Patient Visit</h1>
              <p>
                Record a new hospital visit for the selected patient.
              </p>
            </div>
          </div>
        </header>

        <main className="visit-content">

          <section className="visit-info-card">
            <div className="visit-info-icon">
              <Activity size={22} />
            </div>

            <div>
              <strong>New Clinical Visit</strong>
              <p>
                Each visit has its own record and Visit ID. This ID
                connects the patient's complaints, vital signs and
                subsequent clinical assessment.
              </p>
            </div>
          </section>

          <section className="visit-patient-card">
            <div className="visit-card-heading">
              <div className="visit-section-icon">
                <UserRound size={19} />
              </div>
              <div>
                <h2>Selected Patient</h2>
                <p>Confirm the patient before creating the visit.</p>
              </div>
            </div>

            <div className="visit-patient-details">
              <div>
                <span>Patient Name</span>
                <strong>{patientName || "Name not available"}</strong>
              </div>

              <div>
                <span>Patient Code</span>
                <strong className="visit-code">
                  {patient.patient_code || "Not assigned"}
                </strong>
              </div>

              <div className="visit-patient-id">
                <span>Patient UUID</span>
                <strong>{patient.id}</strong>
              </div>
            </div>
          </section>

          {!createdVisit && (
            <form
              className="visit-form"
              onSubmit={handleSubmit}
              noValidate
            >
              <div className="visit-card-heading">
                <div className="visit-section-icon">
                  <ClipboardList size={19} />
                </div>

                <div>
                  <h2>Visit Information</h2>
                  <p>Enter the reason for the patient's visit.</p>
                </div>
              </div>

              <div className="visit-field">
                <label htmlFor="chief_complaint">
                  Chief Complaint <span>*</span>
                </label>

                <textarea
                  id="chief_complaint"
                  name="chief_complaint"
                  rows={4}
                  value={formData.chief_complaint}
                  onChange={handleChange}
                  placeholder="Enter the patient's reported reason for visiting..."
                  maxLength={1000}
                  required
                  disabled={isSubmitting}
                />

                <div className="visit-field-footer">
                  {errors.chief_complaint && (
                    <small className="visit-field-error">
                      {errors.chief_complaint}
                    </small>
                  )}
                  <small>
                    {formData.chief_complaint.length}/1000
                  </small>
                </div>
              </div>

              <div className="visit-field">
                <label htmlFor="visit_type">
                  Visit Type <span className="optional-label">Optional</span>
                </label>

                <input
                  id="visit_type"
                  name="visit_type"
                  type="text"
                  value={formData.visit_type}
                  onChange={handleChange}
                  placeholder="Enter visit type if known"
                  disabled={isSubmitting}
                />
              </div>

              {errors.patient && (
                <div className="visit-error" role="alert">
                  {errors.patient}
                </div>
              )}

              {apiError && (
                <div className="visit-error" role="alert">
                  <AlertCircle size={18} />
                  {apiError}
                </div>
              )}

              <div className="visit-actions">
                <button
                  type="button"
                  className="visit-reset-button"
                  onClick={handleReset}
                  disabled={isSubmitting}
                >
                  <RotateCcw size={17} />
                  Clear Form
                </button>

                <button
                  type="submit"
                  className="visit-submit-button"
                  disabled={isSubmitting}
                >
                  <ClipboardCheck size={18} />
                  Review Visit
                </button>
              </div>
            </form>
          )}

          {reviewData && !createdVisit && (
            <section className="visit-review">
              <div className="visit-card-heading">
                <div className="visit-section-icon">
                  <ClipboardCheck size={19} />
                </div>
                <div>
                  <h2>Review Visit Details</h2>
                  <p>Confirm the information before saving.</p>
                </div>
              </div>

              <div className="visit-review-item">
                <span>Patient Name</span>
                <strong>{reviewData.patient_name}</strong>
              </div>

              <div className="visit-review-item">
                <span>Patient Code</span>
                <strong>{reviewData.patient_code}</strong>
              </div>

              <div className="visit-review-item">
                <span>Chief Complaint</span>
                <strong>{reviewData.chief_complaint}</strong>
              </div>

              <div className="visit-review-item">
                <span>Visit Type</span>
                <strong>
                  {reviewData.visit_type || "Not specified"}
                </strong>
              </div>

              {apiError && (
                <div className="visit-error" role="alert">
                  {apiError}
                </div>
              )}

              <div className="visit-actions">
                <button
                  type="button"
                  className="visit-reset-button"
                  onClick={() => setReviewData(null)}
                  disabled={isSubmitting}
                >
                  Edit Details
                </button>

                <button
                  type="button"
                  className="visit-submit-button"
                  onClick={handleCreateVisit}
                  disabled={isSubmitting}
                >
                  {isSubmitting ? (
                    <>
                      <LoaderCircle size={18} />
                      Creating Visit...
                    </>
                  ) : (
                    <>
                      <CheckCircle size={18} />
                      Create Visit
                    </>
                  )}
                </button>
              </div>
            </section>
          )}

          {createdVisit && (
            <section className="visit-success">
              <div className="visit-success-icon">
                <CheckCircle size={30} />
              </div>

              <h2>Visit Created Successfully</h2>

              <p>
                The visit record has been saved. Continue with the
                clinical assessment using this Visit ID.
              </p>

              <div className="visit-id-panel">
                <span>GENERATED VISIT ID</span>
                <strong>{createdVisit.visit_id}</strong>
              </div>

              <div className="visit-next-heading">
                <h3>Continue Clinical Workflow</h3>
                <p>
                  The following records will be linked to this visit.
                </p>
              </div>

              <div className="visit-next-actions">
                <button
                  type="button"
                  className="visit-submit-button"
                  onClick={continueToVitalSigns}
                >
                  <Activity size={18} />
                  Record Vital Signs
                  <ArrowRight size={17} />
                </button>

                <button
                  type="button"
                  className="visit-secondary-button"
                  onClick={continueToSymptoms}
                >
                  <HeartPulse size={18} />
                  Symptom Assessment
                  <ArrowRight size={17} />
                </button>
              </div>
            </section>
          )}

        </main>
      </div>
    </div>
  );
}

export default VisitCreation;
