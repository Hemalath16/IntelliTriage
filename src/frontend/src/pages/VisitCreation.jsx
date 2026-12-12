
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
} from "lucide-react";

import { apiRequest } from "../services/api";
import "./VisitCreation.css";

function extractCreatedVisit(response) {
  const visit =
    response?.visit ||
    response?.data?.visit ||
    response?.data ||
    response;

  const visitId =
  visit?.visit_id ||
  visit?.visit_uuid ||
  visit?.id ||
  response?.visit_id ||
  response?.visit_uuid ||
  response?.data?.visit_id ||
  response?.data?.visit_uuid;

  if (!visitId) {
    return null;
  }

  return {
    ...visit,
    visit_id: visitId,
  };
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

  const accessToken =
    localStorage.getItem("access_token") ||
    localStorage.getItem("accessToken");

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
        "A valid registered patient must be selected.";
    }

    if (!formData.chief_complaint.trim()) {
      newErrors.chief_complaint =
        "Chief complaint is required.";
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
    if (!reviewData || isSubmitting || createdVisit) {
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

      const response = await apiRequest(
        "/api/nurse/visits",
        {
          method: "POST",
          body: requestBody,
          accessToken,
        }
      );

      const savedVisit = extractCreatedVisit(response);

      if (!savedVisit) {
        setApiError(
          "The backend accepted the request, but its response did not contain a visit ID. Please check the backend response before attempting another submission."
        );
        return;
      }

      setCreatedVisit(savedVisit);
    } catch (error) {
      console.error("Visit creation error:", error);

      if (error.status === 400) {
        setApiError(
          error.message || "Please check the visit information."
        );
      } else if (error.status === 401) {
        setApiError(
          "Your session has expired. Please log in again."
        );
      } else if (error.status === 403) {
        setApiError(
          "You do not have permission to create patient visits."
        );
      } else if (error.status === 404) {
        setApiError(
          "The patient or visit API endpoint was not found. Please verify the backend."
        );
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
    if (createdVisit || isSubmitting) {
      return;
    }

    setFormData({
      chief_complaint: "",
      visit_type: "",
    });

    setErrors({});
    setReviewData(null);
    setApiError("");
  };

  const continueToVitalSigns = () => {
    if (!createdVisit?.visit_id) {
      return;
    }

    navigate("/vital-signs", {
      state: {
        patient,
        visit_id: createdVisit.visit_id,
        visit: createdVisit,
      },
    });
  };

  const continueToSymptoms = () => {
    if (!createdVisit?.visit_id) {
      return;
    }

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

            <h1>Create Patient Visit</h1>
          </header>

          <section className="visit-warning">
            <UserRound size={28} />
            <h2>No Patient Selected</h2>

            <p>
              Please return to Registered Patients and select
              a patient before creating a visit.
            </p>

            <button
              type="button"
              onClick={() => navigate("/registered-patients")}
            >
              View Registered Patients
            </button>
          </section>
        </div>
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
              <h1>Create Patient Visit</h1>
              <p>
                Record the reason for the patient's visit.
              </p>
            </div>
          </div>
        </header>

        <main className="visit-content">

          <section className="visit-info-card">
            <ClipboardList size={22} />

            <div>
              <strong>New Patient Visit</strong>
              <p>
                Confirm the patient details and enter the visit
                information before creating the visit.
              </p>
            </div>
          </section>

          <section className="visit-patient-card">
            <h2>Selected Patient</h2>

            <div className="visit-patient-details">
              <div>
                <span>Patient Name</span>
                <strong>
                  {patientName || "Name not available"}
                </strong>
              </div>

              <div>
                <span>Patient Code</span>
                <strong>
                  {patient.patient_code || "Not assigned"}
                </strong>
              </div>

              <div>
                <span>Patient ID</span>
                <strong className="visit-uuid">
                  {patient.id}
                </strong>
              </div>
            </div>
          </section>

          {!createdVisit && (
            <form
              className="visit-form"
              onSubmit={handleSubmit}
              noValidate
            >
              <div className="visit-section-heading">
                <h2>Visit Information</h2>
                <p>
                  Enter the patient's chief complaint and visit type.
                </p>
              </div>

              <div className="visit-field">
                <label htmlFor="chief_complaint">
                  Chief Complaint *
                </label>

                <textarea
                  id="chief_complaint"
                  name="chief_complaint"
                  rows="4"
                  value={formData.chief_complaint}
                  onChange={handleChange}
                  placeholder="Enter the patient's reported reason for visiting..."
                  aria-invalid={Boolean(errors.chief_complaint)}
                  required
                  disabled={isSubmitting}
                />

                {errors.chief_complaint && (
                  <small className="visit-field-error">
                    {errors.chief_complaint}
                  </small>
                )}
              </div>

              <div className="visit-field">
                <label htmlFor="visit_type">
                  Visit Type
                </label>

                <input
                  id="visit_type"
                  name="visit_type"
                  type="text"
                  value={formData.visit_type}
                  onChange={handleChange}
                  placeholder="Enter visit type (optional)"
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
                  <AlertCircle size={17} />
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
              <h2>Visit Review</h2>

              <div className="visit-review-item">
                <span>Patient Name</span>
                <strong>{reviewData.patient_name}</strong>
              </div>

              <div className="visit-review-item">
                <span>Patient Code</span>
                <strong>{reviewData.patient_code}</strong>
              </div>

              <div className="visit-review-item">
                <span>Patient UUID</span>
                <strong className="visit-uuid">
                  {reviewData.patient_id}
                </strong>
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

              <p className="visit-review-note">
                Review the details before creating the visit
                in the backend.
              </p>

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
                    <ClipboardCheck size={18} />
                    Create Visit
                  </>
                )}
              </button>
            </section>
          )}

          {createdVisit && (
            <section className="visit-review">
              <CheckCircle size={30} color="green" />

              <h2>Patient Visit Created Successfully</h2>

              <div className="visit-review-item">
                <span>Patient Name</span>
                <strong>{patientName}</strong>
              </div>

              <div className="visit-review-item">
                <span>Patient Code</span>
                <strong>
                  {patient.patient_code || "Not assigned"}
                </strong>
              </div>

              <div className="visit-review-item">
                <span>Visit ID (Backend UUID)</span>
                <strong className="visit-uuid">
                  {createdVisit.visit_id}
                </strong>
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

              <p className="visit-review-note">
                The visit has been submitted to the backend.
                Use this visit ID for the following clinical records.
              </p>

              <div className="visit-actions">
                <button
                  type="button"
                  className="visit-submit-button"
                  onClick={continueToVitalSigns}
                >
                  <Activity size={18} />
                  Continue to Vital Signs
                </button>

                <button
                  type="button"
                  className="visit-reset-button"
                  onClick={continueToSymptoms}
                >
                  Continue to Symptoms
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
