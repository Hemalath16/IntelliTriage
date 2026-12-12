
import { useEffect, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";

import {
  Activity,
  ArrowLeft,
  ClipboardCheck,
  RotateCcw,
  LoaderCircle,
  CheckCircle,
  AlertCircle,
  History,
} from "lucide-react";

import { apiRequest } from "../services/api";
import "./VitalSigns.css";

const initialForm = {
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

function getVisitId(locationState) {
  return (
    locationState?.visit_id ||
    locationState?.visit?.visit_id ||
    locationState?.visit?.visit_uuid ||
    locationState?.visit?.id ||
    ""
  );
}

function extractVitalRecords(response) {
  if (Array.isArray(response?.vital_signs)) {
    return response.vital_signs;
  }

  if (Array.isArray(response?.data?.vital_signs)) {
    return response.data.vital_signs;
  }

  if (Array.isArray(response?.data)) {
    return response.data;
  }

  return [];
}

function getErrorMessage(error, fallback) {
  if (error?.status === 400) {
    return error.message || "Please check the entered vital-sign values.";
  }

  if (error?.status === 401) {
    return error.message || "Authentication required. Please log in again.";
  }

  if (error?.status === 403) {
    return error.message || "You do not have permission to record vital signs.";
  }

  if (error?.status === 404) {
    return error.message || "The selected patient visit was not found.";
  }

  if (error?.status >= 500) {
    return error.message || "A backend or database error occurred.";
  }

  return error?.message || fallback;
}

function VitalSigns() {
  const navigate = useNavigate();
  const location = useLocation();

  const patient = location.state?.patient || null;
  const visitId = getVisitId(location.state);

  const [formData, setFormData] = useState(initialForm);
  const [errors, setErrors] = useState({});
  const [reviewData, setReviewData] = useState(null);

  const [savedVitalSigns, setSavedVitalSigns] = useState([]);
  const [isLoading, setIsLoading] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const [apiError, setApiError] = useState("");
  const [successMessage, setSuccessMessage] = useState("");

  const accessToken =
    localStorage.getItem("access_token") ||
    localStorage.getItem("accessToken");

  const patientName = patient
    ? `${patient.first_name || ""} ${patient.last_name || ""}`.trim()
    : "";

  // Retrieve previously saved vital signs for this visit.
  useEffect(() => {
    if (!visitId || !accessToken) {
      return;
    }

    let isActive = true;

    const loadVitalSigns = async () => {
      setIsLoading(true);
      setApiError("");

      try {
        const response = await apiRequest(
          `/api/nurse/visits/${encodeURIComponent(visitId)}/vitals`,
          {
            method: "GET",
            accessToken,
          }
        );

        if (isActive) {
          setSavedVitalSigns(extractVitalRecords(response));
        }
      } catch (error) {
        console.error("Loading vital signs error:", error);

        if (isActive) {
          setApiError(
            getErrorMessage(
              error,
              "Unable to retrieve saved vital signs."
            )
          );
        }
      } finally {
        if (isActive) {
          setIsLoading(false);
        }
      }
    };

    loadVitalSigns();

    return () => {
      isActive = false;
    };
  }, [visitId, accessToken]);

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
    setApiError("");
    setSuccessMessage("");
  };

  const validateForm = () => {
    const newErrors = {};

    const hasAtLeastOneMeasurement =
      vitalFields.some((field) => formData[field].trim() !== "") ||
      formData.avpu !== "";

    if (!hasAtLeastOneMeasurement) {
      newErrors.form =
        "Enter at least one vital-sign measurement or AVPU finding.";
    }

    vitalFields.forEach((field) => {
      const rawValue = formData[field].trim();

      if (rawValue === "") {
        return;
      }

      const value = Number(rawValue);

      if (!Number.isFinite(value)) {
        newErrors[field] = "Enter a valid numeric measurement.";
        return;
      }

      if (field === "temperature") {
        if (value < -50 || value > 100) {
          newErrors[field] =
            "Temperature must be between -50 and 100 °C.";
        }
      } else if (field === "oxygen_saturation") {
        if (value < 0 || value > 100) {
          newErrors[field] =
            "Oxygen saturation must be between 0 and 100%.";
        }
      } else if (!Number.isInteger(value) || value <= 0) {
        newErrors[field] =
          "Enter a positive whole number.";
      }
    });

    if (
      formData.avpu !== "" &&
      !["A", "V", "P", "U"].includes(formData.avpu.toUpperCase())
    ) {
      newErrors.avpu = "Select A, V, P or U.";
    }

    setErrors(newErrors);

    return Object.keys(newErrors).length === 0;
  };

  const handleSubmit = (event) => {
    event.preventDefault();

    if (!visitId) {
      setApiError(
        "No visit UUID was received. Please create or select a patient visit first."
      );
      return;
    }

    if (!accessToken) {
      setApiError(
        "Authentication required. Please log in again."
      );
      return;
    }

    if (!validateForm()) {
      setReviewData(null);
      return;
    }

    const payload = {};

    vitalFields.forEach((field) => {
      const rawValue = formData[field].trim();

      if (rawValue !== "") {
        payload[field] = Number(rawValue);
      }
    });

    if (formData.avpu !== "") {
      payload.avpu = formData.avpu.toUpperCase();
    }

    setReviewData(payload);
    setApiError("");
    setSuccessMessage("");
  };

  // Save the reviewed measurements using the visit UUID in the URL.
  const handleSaveVitalSigns = async () => {
    if (!reviewData || !visitId || isSubmitting) {
      return;
    }

    setIsSubmitting(true);
    setApiError("");
    setSuccessMessage("");

    try {
      const response = await apiRequest(
        `/api/nurse/visits/${encodeURIComponent(visitId)}/vitals`,
        {
          method: "POST",
          body: reviewData,
          accessToken,
        }
      );

      const returnedRecords = extractVitalRecords(response);

      setSavedVitalSigns((previous) => [
        ...previous,
        ...returnedRecords,
      ]);

      setSuccessMessage(
        response?.message ||
        "Vital signs recorded successfully."
      );

      setFormData(initialForm);
      setReviewData(null);
    } catch (error) {
      console.error("Saving vital signs error:", error);

      setApiError(
        getErrorMessage(
          error,
          "Unable to save vital signs. Please try again."
        )
      );
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleReset = () => {
    setFormData(initialForm);
    setReviewData(null);
    setErrors({});
    setApiError("");
    setSuccessMessage("");
  };

  const getFieldProps = (field) => ({
    "aria-invalid": Boolean(errors[field]),
    "aria-describedby": errors[field]
      ? `${field}-error`
      : undefined,
  });

  if (!visitId) {
    return (
      <div className="vitals-page">
        <div className="vitals-container">
          <header className="vitals-header">
            <button
              type="button"
              className="vitals-back-button"
              onClick={() => navigate("/registered-patients")}
            >
              <ArrowLeft size={18} />
              Back to Patients
            </button>

            <h1>Vital Signs</h1>
          </header>

          <section className="vitals-info-card">
            <AlertCircle size={24} />

            <div>
              <strong>No Patient Visit Selected</strong>
              <p>
                A valid visit UUID is required before recording
                vital signs. Please select a patient and create
                a visit first.
              </p>

              <button
                type="button"
                onClick={() => navigate("/registered-patients")}
              >
                View Registered Patients
              </button>
            </div>
          </section>
        </div>
      </div>
    );
  }

  return (
    <div className="vitals-page">
      <div className="vitals-container">

        <header className="vitals-header">
          <button
            type="button"
            className="vitals-back-button"
            onClick={() => navigate(-1)}
          >
            <ArrowLeft size={18} />
            Back
          </button>

          <div className="vitals-heading">
            <div className="vitals-heading-icon">
              <Activity size={28} />
            </div>

            <div>
              <h1>Vital Signs</h1>
              <p>
                Record and review patient vital sign measurements.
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
                Records will be saved against the selected patient visit.
              </p>
            </div>
          </section>

          <section className="vitals-patient-card">
            <h2>Selected Patient Visit</h2>

            <div className="vitals-grid">
              <div className="vitals-field">
                <label>Patient Name</label>
                <strong>
                  {patientName || "Not provided"}
                </strong>
              </div>

              <div className="vitals-field">
                <label>Patient Code</label>
                <strong>
                  {patient?.patient_code || "Not provided"}
                </strong>
              </div>

              <div className="vitals-field">
                <label>Visit UUID</label>
                <strong className="vitals-uuid">
                  {visitId}
                </strong>
              </div>
            </div>
          </section>

          {apiError && (
            <div className="vitals-error" role="alert">
              <AlertCircle size={18} />
              {apiError}
            </div>
          )}

          {successMessage && (
            <div className="vitals-success" role="status">
              <CheckCircle size={18} />
              {successMessage}
            </div>
          )}

          <form
            onSubmit={handleSubmit}
            className="vitals-form"
            noValidate
          >
            <div className="vitals-section-heading">
              <h2>Vital Sign Measurements</h2>
              <p>
                Enter the available measurements. At least one
                measurement or AVPU finding is required.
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
                    disabled={isSubmitting}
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
              <p>Record the observed AVPU response.</p>
            </div>

            <div className="vitals-field">
              <label htmlFor="avpu">AVPU Status</label>

              <select
                id="avpu"
                name="avpu"
                value={formData.avpu}
                onChange={handleChange}
                disabled={isSubmitting}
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
                disabled={isSubmitting}
              >
                <RotateCcw size={17} />
                Clear Form
              </button>

              <button
                type="submit"
                className="vitals-submit"
                disabled={isSubmitting}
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
                Visit UUID: <strong>{visitId}</strong>
              </p>

              <div className="vitals-review-grid">
                {vitalFields.map((field) => (
                  <div
                    className="vitals-review-item"
                    key={field}
                  >
                    <span>{vitalLabels[field]}</span>
                    <strong>
                      {reviewData[field] === undefined
                        ? "Not entered"
                        : `${reviewData[field]} ${units[field]}`}
                    </strong>
                  </div>
                ))}

                <div className="vitals-review-item">
                  <span>AVPU Status</span>
                  <strong>
                    {reviewData.avpu || "Not entered"}
                  </strong>
                </div>
              </div>

              <p className="vitals-review-note">
                Confirm the measurements before saving them
                to the selected patient visit.
              </p>

              <button
                type="button"
                className="vitals-submit"
                onClick={handleSaveVitalSigns}
                disabled={isSubmitting}
              >
                {isSubmitting ? (
                  <>
                    <LoaderCircle size={18} />
                    Saving Vital Signs...
                  </>
                ) : (
                  <>
                    <ClipboardCheck size={18} />
                    Confirm and Save
                  </>
                )}
              </button>
            </section>
          )}

          <section className="vitals-review">
            <h2>
              <History
                size={21}
                style={{
                  verticalAlign: "middle",
                  marginRight: "8px"
                }}
              />
              Saved Vital Signs
            </h2>

            {isLoading ? (
              <p>Loading saved vital signs...</p>
            ) : savedVitalSigns.length === 0 ? (
              <p>No saved vital-sign records found for this visit.</p>
            ) : (
              savedVitalSigns.map((record, index) => (
                <div
                  className="vitals-review-grid"
                  key={
                    record.id ||
                    record.vital_sign_id ||
                    `${record.visit_id || visitId}-${index}`
                  }
                >
                  {vitalFields.map((field) => (
                    <div
                      className="vitals-review-item"
                      key={field}
                    >
                      <span>{vitalLabels[field]}</span>
                      <strong>
                        {record[field] === null ||
                        record[field] === undefined
                          ? "Not recorded"
                          : `${record[field]} ${units[field]}`}
                      </strong>
                    </div>
                  ))}

                  <div className="vitals-review-item">
                    <span>AVPU</span>
                    <strong>{record.avpu || "Not recorded"}</strong>
                  </div>
                </div>
              ))
            )}
          </section>

        </main>
      </div>
    </div>
  );
}

export default VitalSigns;
