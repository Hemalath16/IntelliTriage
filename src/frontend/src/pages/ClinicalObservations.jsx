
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
  Plus,
  Trash2,
} from "lucide-react";

import { apiRequest } from "../services/api";
import "./ClinicalObservations.css";

// Add only observation codes and names approved by Member 3.
const OBSERVATION_CATALOGUE = [
  // Example structure (not an approved clinical observation):
  // {
  //   observation_code: "APPROVED_CODE",
  //   observation_name: "Approved observation name",
  //   value_type: "BOOLEAN",
  //   unit: "",
  // },
];

const STATUS_OPTIONS = [
  { value: "YES", label: "Yes" },
  { value: "NO", label: "No" },
  { value: "NOT_ASSESSED", label: "Not Assessed" },
  { value: "UNKNOWN", label: "Unknown" },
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

function extractObservations(response) {
  if (Array.isArray(response?.observations)) {
    return response.observations;
  }

  if (Array.isArray(response?.data?.observations)) {
    return response.data.observations;
  }

  return [];
}

function getErrorMessage(error, fallback) {
  if (error?.status === 400) {
    return error.message || "Please check the observation details.";
  }

  if (error?.status === 401) {
    return error.message || "Authentication required. Please log in again.";
  }

  if (error?.status === 403) {
    return error.message || "You do not have permission to record observations.";
  }

  if (error?.status === 404) {
    return error.message || "The selected patient visit was not found.";
  }

  if (error?.status >= 500) {
    return error.message || "A backend or database error occurred.";
  }

  return error?.message || fallback;
}

function createObservation(catalogueItem) {
  return {
    key: `${Date.now()}-${Math.random()}`,
    observation_code: catalogueItem.observation_code,
    observation_name: catalogueItem.observation_name,
    value_type: catalogueItem.value_type,
    status: "NOT_ASSESSED",
    boolean_value: null,
    numeric_value: "",
    text_value: "",
    unit: catalogueItem.unit || "",
    notes: "",
  };
}

function ClinicalObservations() {
  const navigate = useNavigate();
  const location = useLocation();

  const patient = location.state?.patient || null;
  const visitId = getVisitId(location.state);

  const accessToken =
    localStorage.getItem("access_token") ||
    localStorage.getItem("accessToken");

  const [selectedCode, setSelectedCode] = useState("");
  const [formData, setFormData] = useState([]);
  const [errors, setErrors] = useState({});
  const [reviewData, setReviewData] = useState(null);

  const [savedObservations, setSavedObservations] = useState([]);
  const [isLoading, setIsLoading] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const [apiError, setApiError] = useState("");
  const [successMessage, setSuccessMessage] = useState("");

  const patientName = patient
    ? `${patient.first_name || ""} ${patient.last_name || ""}`.trim()
    : "";

  // Retrieve previously saved observations for this visit.
  useEffect(() => {
    if (!visitId || !accessToken) {
      return;
    }

    let isActive = true;

    const loadObservations = async () => {
      setIsLoading(true);
      setApiError("");

      try {
        const response = await apiRequest(
          `/api/nurse/visits/${encodeURIComponent(visitId)}/observations`,
          {
            method: "GET",
            accessToken,
          }
        );

        if (isActive) {
          setSavedObservations(extractObservations(response));
        }
      } catch (error) {
        console.error("Loading clinical observations error:", error);

        if (isActive) {
          setApiError(
            getErrorMessage(
              error,
              "Unable to retrieve saved clinical observations."
            )
          );
        }
      } finally {
        if (isActive) {
          setIsLoading(false);
        }
      }
    };

    loadObservations();

    return () => {
      isActive = false;
    };
  }, [visitId, accessToken]);

  const handleAddObservation = () => {
    if (!selectedCode) {
      setApiError("Please select an approved observation first.");
      return;
    }

    const catalogueItem = OBSERVATION_CATALOGUE.find(
      (item) => item.observation_code === selectedCode
    );

    if (!catalogueItem) {
      setApiError("The selected observation is not in the approved catalogue.");
      return;
    }

    if (
      formData.some(
        (item) => item.observation_code === selectedCode
      )
    ) {
      setApiError("This observation has already been added.");
      return;
    }

    if (formData.length >= 200) {
      setApiError("A maximum of 200 observations can be saved per request.");
      return;
    }

    setFormData((previous) => [
      ...previous,
      createObservation(catalogueItem),
    ]);

    setSelectedCode("");
    setApiError("");
    setSuccessMessage("");
    setReviewData(null);
  };

  const handleChange = (key, field, value) => {
    setFormData((previous) =>
      previous.map((item) =>
        item.key === key
          ? { ...item, [field]: value }
          : item
      )
    );

    setErrors((previous) => ({
      ...previous,
      [key]: "",
    }));

    setReviewData(null);
    setApiError("");
    setSuccessMessage("");
  };

  const handleRemoveObservation = (key) => {
    setFormData((previous) =>
      previous.filter((item) => item.key !== key)
    );

    setReviewData(null);
    setApiError("");
    setSuccessMessage("");
  };

  const validateForm = () => {
    const newErrors = {};

    if (formData.length === 0) {
      newErrors.form = "Add at least one approved observation.";
    }

    formData.forEach((item) => {
      if (
        !item.observation_code ||
        !["BOOLEAN", "NUMERIC", "TEXT"].includes(item.value_type) ||
        !["YES", "NO", "NOT_ASSESSED", "UNKNOWN"].includes(item.status)
      ) {
        newErrors[item.key] = "Invalid observation information.";
        return;
      }

      if (item.status === "YES") {
        if (item.value_type === "NUMERIC") {
          const value = Number(item.numeric_value);

          if (
            item.numeric_value === "" ||
            !Number.isFinite(value)
          ) {
            newErrors[item.key] = "Enter a valid numeric value.";
          }
        }

        if (
          item.value_type === "TEXT" &&
          !item.text_value.trim()
        ) {
          newErrors[item.key] = "Enter the observation text value.";
        }
      }

      if (
        item.notes !== "" &&
        typeof item.notes !== "string"
      ) {
        newErrors[item.key] = "Notes must be text.";
      }
    });

    setErrors(newErrors);

    return Object.keys(newErrors).length === 0;
  };

  const buildPayload = () => ({
    observations: formData.map((item) => {
      const observation = {
        observation_code: item.observation_code,
        observation_name: item.observation_name,
        value_type: item.value_type,
        status: item.status,
        boolean_value: null,
        numeric_value: null,
        text_value: null,
        unit: item.unit.trim() || null,
        notes: item.notes.trim() || null,
      };

      if (item.status === "YES") {
        if (item.value_type === "BOOLEAN") {
          observation.boolean_value = true;
        }

        if (item.value_type === "NUMERIC") {
          observation.numeric_value = Number(item.numeric_value);
        }

        if (item.value_type === "TEXT") {
          observation.text_value = item.text_value.trim();
        }
      }

      if (
        item.status === "NO" &&
        item.value_type === "BOOLEAN"
      ) {
        observation.boolean_value = false;
      }

      return observation;
    }),
  });

  const handleSubmit = (event) => {
    event.preventDefault();

    if (!visitId) {
      setApiError(
        "No visit UUID was received. Please select a patient visit first."
      );
      return;
    }

    if (!accessToken) {
      setApiError("Authentication required. Please log in again.");
      return;
    }

    if (!validateForm()) {
      setReviewData(null);
      return;
    }

    setReviewData(buildPayload());
    setApiError("");
    setSuccessMessage("");
  };

  const handleSaveObservations = async () => {
    if (!reviewData || !visitId || isSubmitting) {
      return;
    }

    setIsSubmitting(true);
    setApiError("");
    setSuccessMessage("");

    try {
      const response = await apiRequest(
        `/api/nurse/visits/${encodeURIComponent(visitId)}/observations`,
        {
          method: "POST",
          body: reviewData,
          accessToken,
        }
      );

      const returnedRecords = extractObservations(response);

      // Refresh history from the backend after saving.
      const historyResponse = await apiRequest(
        `/api/nurse/visits/${encodeURIComponent(visitId)}/observations`,
        {
          method: "GET",
          accessToken,
        }
      );

      setSavedObservations(extractObservations(historyResponse));

      setSuccessMessage(
        response?.message || "Clinical observations saved successfully."
      );

      setFormData([]);
      setReviewData(null);
      setErrors({});
    } catch (error) {
      console.error("Saving clinical observations error:", error);

      setApiError(
        getErrorMessage(
          error,
          "Unable to save clinical observations. Please try again."
        )
      );
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleReset = () => {
    setFormData([]);
    setSelectedCode("");
    setReviewData(null);
    setErrors({});
    setApiError("");
    setSuccessMessage("");
  };

  const formatValue = (record) => {
    if (record.status !== "YES" && record.status !== "NO") {
      return record.status?.replaceAll("_", " ") || "Not recorded";
    }

    if (record.value_type === "BOOLEAN") {
      return record.boolean_value === true
        ? "Yes"
        : record.boolean_value === false
          ? "No"
          : "Not recorded";
    }

    if (record.value_type === "NUMERIC") {
      return record.numeric_value === null ||
        record.numeric_value === undefined
        ? "Not recorded"
        : `${record.numeric_value}${record.unit ? ` ${record.unit}` : ""}`;
    }

    return record.text_value || "Not recorded";
  };

  if (!visitId) {
    return (
      <div className="observations-page">
        <div className="observations-container">
          <header className="observations-header">
            <button
              type="button"
              className="observations-back-button"
              onClick={() => navigate("/registered-patients")}
            >
              <ArrowLeft size={18} />
              Back to Patients
            </button>

            <h1>Clinical Observations</h1>
          </header>

          <section className="observations-message">
            <AlertCircle size={24} />

            <div>
              <strong>No Patient Visit Selected</strong>
              <p>
                A valid visit UUID is required before recording
                clinical observations. Please select a patient
                and create a visit first.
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
    <div className="observations-page">
      <div className="observations-container">
        <header className="observations-header">
          <button
            type="button"
            className="observations-back-button"
            onClick={() => navigate(-1)}
          >
            <ArrowLeft size={18} />
            Back
          </button>

          <div className="observations-heading">
            <div className="observations-heading-icon">
              <Activity size={28} />
            </div>

            <div>
              <h1>Clinical Observations</h1>
              <p>
                Record and review observations for the selected patient visit.
              </p>
            </div>
          </div>
        </header>

        <main className="observations-content">
          <section className="observations-message">
            <Activity size={21} />

            <div>
              <strong>Clinical Observation Record</strong>
              <p>
                Select observations from the approved clinical catalogue.
                Previously saved records are displayed below.
              </p>
            </div>
          </section>

          <section className="observations-patient-card">
            <h2>Selected Patient Visit</h2>

            <div className="observations-patient-grid">
              <div>
                <label>Patient Name</label>
                <strong>{patientName || "Not provided"}</strong>
              </div>

              <div>
                <label>Patient Code</label>
                <strong>{patient?.patient_code || "Not provided"}</strong>
              </div>

              <div>
                <label>Visit UUID</label>
                <strong className="observations-uuid">{visitId}</strong>
              </div>
            </div>
          </section>

          {apiError && (
            <div className="observations-error" role="alert">
              <AlertCircle size={18} />
              {apiError}
            </div>
          )}

          {successMessage && (
            <div className="observations-success" role="status">
              <CheckCircle size={18} />
              {successMessage}
            </div>
          )}

          <form onSubmit={handleSubmit} noValidate>
            <section className="observations-form-card">
              <div className="observations-section-heading">
                <h2>Add Clinical Observations</h2>
                <p>
                  Only observations approved by the clinical team
                  should be recorded.
                </p>
              </div>

              {OBSERVATION_CATALOGUE.length === 0 ? (
                <div className="observations-pending">
                  <AlertCircle size={22} />
                  <div>
                    <strong>Clinical Catalogue Pending</strong>
                    <p>
                      The observation catalogue has not yet been finalized
                      by Member 3. The form will become available after
                      the approved codes, names and value types are added.
                    </p>
                  </div>
                </div>
              ) : (
                <>
                  <div className="observations-add-row">
                    <select
                      value={selectedCode}
                      onChange={(event) =>
                        setSelectedCode(event.target.value)
                      }
                      disabled={isSubmitting}
                    >
                      <option value="">Select an approved observation</option>

                      {OBSERVATION_CATALOGUE.map((item) => (
                        <option
                          key={item.observation_code}
                          value={item.observation_code}
                        >
                          {item.observation_name}
                        </option>
                      ))}
                    </select>

                    <button
                      type="button"
                      className="observations-add-button"
                      onClick={handleAddObservation}
                      disabled={isSubmitting}
                    >
                      <Plus size={17} />
                      Add
                    </button>
                  </div>

                  {formData.map((item) => (
                    <div
                      className="observation-entry"
                      key={item.key}
                    >
                      <div className="observation-entry-heading">
                        <div>
                          <h3>{item.observation_name}</h3>
                          <small>
                            Code: {item.observation_code} | Type: {item.value_type}
                          </small>
                        </div>

                        <button
                          type="button"
                          className="observation-remove-button"
                          onClick={() => handleRemoveObservation(item.key)}
                          disabled={isSubmitting}
                          aria-label={`Remove ${item.observation_name}`}
                        >
                          <Trash2 size={17} />
                        </button>
                      </div>

                      <div className="observations-field">
                        <label>Status</label>

                        <select
                          value={item.status}
                          onChange={(event) =>
                            handleChange(item.key, "status", event.target.value)
                          }
                          disabled={isSubmitting}
                        >
                          {STATUS_OPTIONS.map((option) => (
                            <option
                              key={option.value}
                              value={option.value}
                            >
                              {option.label}
                            </option>
                          ))}
                        </select>
                      </div>

                      {item.status === "YES" &&
                        item.value_type === "BOOLEAN" && (
                          <p className="observations-value-note">
                            Boolean value: true
                          </p>
                        )}

                      {item.status === "NO" &&
                        item.value_type === "BOOLEAN" && (
                          <p className="observations-value-note">
                            Boolean value: false
                          </p>
                        )}

                      {item.status === "YES" &&
                        item.value_type === "NUMERIC" && (
                          <div className="observations-field">
                            <label>Numeric Value</label>
                            <input
                              type="number"
                              step="any"
                              value={item.numeric_value}
                              onChange={(event) =>
                                handleChange(
                                  item.key,
                                  "numeric_value",
                                  event.target.value
                                )
                              }
                              placeholder="Enter numeric value"
                              disabled={isSubmitting}
                            />
                          </div>
                        )}

                      {item.status === "YES" &&
                        item.value_type === "TEXT" && (
                          <div className="observations-field">
                            <label>Text Value</label>
                            <textarea
                              value={item.text_value}
                              onChange={(event) =>
                                handleChange(
                                  item.key,
                                  "text_value",
                                  event.target.value
                                )
                              }
                              placeholder="Enter observation value"
                              disabled={isSubmitting}
                            />
                          </div>
                        )}

                      <div className="observations-field">
                        <label>Unit (Optional)</label>
                        <input
                          type="text"
                          value={item.unit}
                          onChange={(event) =>
                            handleChange(item.key, "unit", event.target.value)
                          }
                          placeholder="Enter unit if applicable"
                          disabled={isSubmitting}
                        />
                      </div>

                      <div className="observations-field">
                        <label>Notes (Optional)</label>
                        <textarea
                          value={item.notes}
                          onChange={(event) =>
                            handleChange(item.key, "notes", event.target.value)
                          }
                          placeholder="Additional notes"
                          disabled={isSubmitting}
                        />
                      </div>

                      {errors[item.key] && (
                        <p className="observations-field-error">
                          {errors[item.key]}
                        </p>
                      )}
                    </div>
                  ))}
                </>
              )}

              {errors.form && (
                <div className="observations-error" role="alert">
                  {errors.form}
                </div>
              )}

              {formData.length > 0 && (
                <div className="observations-actions">
                  <button
                    type="button"
                    className="observations-reset-button"
                    onClick={handleReset}
                    disabled={isSubmitting}
                  >
                    <RotateCcw size={17} />
                    Clear Form
                  </button>

                  <button
                    type="submit"
                    className="observations-submit-button"
                    disabled={isSubmitting}
                  >
                    <ClipboardCheck size={18} />
                    Review Observations
                  </button>
                </div>
              )}
            </section>
          </form>

          {reviewData && (
            <section className="observations-review-card">
              <h2>Review Clinical Observations</h2>

              {reviewData.observations.map((item, index) => (
                <div
                  className="observations-review-item"
                  key={`${item.observation_code}-${index}`}
                >
                  <strong>{item.observation_name}</strong>
                  <p>Code: {item.observation_code}</p>
                  <p>Type: {item.value_type}</p>
                  <p>Status: {item.status.replaceAll("_", " ")}</p>

                  {item.value_type === "BOOLEAN" && (
                    <p>
                      Value:{" "}
                      {item.boolean_value === null
                        ? "Not applicable"
                        : String(item.boolean_value)}
                    </p>
                  )}

                  {item.value_type === "NUMERIC" && (
                    <p>
                      Value:{" "}
                      {item.numeric_value === null
                        ? "Not applicable"
                        : `${item.numeric_value} ${item.unit || ""}`}
                    </p>
                  )}

                  {item.value_type === "TEXT" && (
                    <p>Value: {item.text_value || "Not applicable"}</p>
                  )}

                  <p>Notes: {item.notes || "None"}</p>
                </div>
              ))}

              <button
                type="button"
                className="observations-submit-button"
                onClick={handleSaveObservations}
                disabled={isSubmitting}
              >
                {isSubmitting ? (
                  <>
                    <LoaderCircle size={18} />
                    Saving Observations...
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

          <section className="observations-history-card">
            <h2>
              <History size={21} />
              Saved Clinical Observations
            </h2>

            {isLoading ? (
              <p>Loading saved observations...</p>
            ) : savedObservations.length === 0 ? (
              <p>No saved clinical observations found for this visit.</p>
            ) : (
              savedObservations.map((record, index) => (
                <div
                  className="observations-history-item"
                  key={
                    record.observation_id ||
                    `${record.observation_code}-${index}`
                  }
                >
                  <div>
                    <strong>
                      {record.observation_name ||
                        record.observation_code}
                    </strong>
                    <p>Code: {record.observation_code}</p>
                    <p>Type: {record.value_type}</p>
                    <p>Status: {record.status?.replaceAll("_", " ")}</p>
                    <p>Value: {formatValue(record)}</p>
                    <p>Notes: {record.notes || "None"}</p>
                    <p>
                      Recorded at:{" "}
                      {record.recorded_at
                        ? new Date(record.recorded_at).toLocaleString()
                        : "Not provided"}
                    </p>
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

export default ClinicalObservations;
