import { useEffect, useState } from "react";
import { Save } from "lucide-react";
import { apiRequest } from "../services/api";
import {
  BLOOD_GROUP_OPTIONS,
  calculateBmi,
  clinicalInformationValues,
  isCanonicalUuid,
  isPositiveMeasurement,
  patientMatchesVisit,
} from "../services/patientClinicalInformation";
import "./PatientClinicalInformation.css";

function display(value, suffix = "") {
  if (value === null || value === undefined || value === "") return "Not recorded";
  return `${value}${suffix}`;
}

function ClinicalInformationValues({ data }) {
  const bmi = calculateBmi(data.height_cm, data.weight_kg);
  return (
    <div className="patient-clinical-info-values">
      <p><span>Blood Group</span><strong>{display(data.blood_group)}</strong></p>
      <p><span>Height</span><strong>{display(data.height_cm, " cm")}</strong></p>
      <p><span>Weight</span><strong>{display(data.weight_kg, " kg")}</strong></p>
      {bmi !== null && <p><span>BMI <small>(derived)</small></span><strong>{bmi}</strong></p>}
    </div>
  );
}

function PatientClinicalInformationLoader({
  patientId,
  accessToken,
  editable,
  showTitle,
}) {
  const validPatientId = isCanonicalUuid(patientId);
  const [information, setInformation] = useState({
    patient_id: patientId,
    blood_group: null,
    height_cm: null,
    weight_kg: null,
  });
  const [form, setForm] = useState(() => clinicalInformationValues({}));
  const [loading, setLoading] = useState(Boolean(validPatientId && accessToken));
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState(() => !validPatientId
    ? "The selected patient record ID is missing or invalid. Reopen the patient from Registered Patients."
    : !accessToken
      ? "Sign in again before loading patient clinical information."
      : "");
  const [message, setMessage] = useState("");
  const [retryKey, setRetryKey] = useState(0);

  useEffect(() => {
    if (!validPatientId || !accessToken) return undefined;
    let current = true;
    apiRequest(
      `/api/clinical/patients/${encodeURIComponent(patientId)}/clinical-information`,
      { accessToken },
    ).then((response) => {
      if (!current) return;
      const next = response?.patient_clinical_information || {};
      setInformation(next);
      setForm(clinicalInformationValues(next));
      setError("");
    }).catch((requestError) => {
      if (current) setError(requestError.message || "Patient clinical information could not be loaded.");
    }).finally(() => {
      if (current) setLoading(false);
    });
    return () => { current = false; };
  }, [patientId, accessToken, retryKey, validPatientId]);

  const update = (event) => {
    const { name, value } = event.target;
    setForm((current) => ({ ...current, [name]: value }));
    setError("");
    setMessage("");
  };

  const save = async (event) => {
    event.preventDefault();
    if (!validPatientId) {
      setError("The selected patient record ID is missing or invalid. Reopen the patient from Registered Patients.");
      return;
    }
    for (const field of ["height_cm", "weight_kg"]) {
      if (form[field] !== "" && !isPositiveMeasurement(form[field])) {
        setError(`${field === "height_cm" ? "Height" : "Weight"} must be a number greater than zero.`);
        return;
      }
    }
    setSaving(true);
    setError("");
    setMessage("");
    const body = Object.fromEntries(
      Object.entries(form).filter(([, value]) => value !== "" && value !== null && value !== undefined),
    );
    try {
      const response = await apiRequest(
        `/api/clinical/patients/${encodeURIComponent(patientId)}/clinical-information`,
        { method: "PATCH", accessToken, body },
      );
      const next = response?.patient_clinical_information || information;
      setInformation(next);
      setForm(clinicalInformationValues(next));
      setMessage("Patient clinical information saved.");
    } catch (requestError) {
      setError(requestError.message || "Patient clinical information could not be saved.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <section className="patient-clinical-info-card" aria-label="Patient Clinical Information">
      {showTitle && <h2>Patient Clinical Information</h2>}
      {loading ? <p className="patient-clinical-info-state" role="status">Loading patient clinical information…</p> : (
        editable ? (
          <form className="patient-clinical-info-form" onSubmit={save}>
            <label>Blood Group
              <select name="blood_group" value={form.blood_group} onChange={update}>
                <option value="">Not recorded</option>
                {BLOOD_GROUP_OPTIONS.map((group) => (
                  <option key={group} value={group}>{group.replaceAll("-", "−")}</option>
                ))}
              </select>
            </label>
            <label>Height (cm)
              <input name="height_cm" type="number" inputMode="decimal" min="0.01" step="any" value={form.height_cm} onChange={update} placeholder="Not recorded" />
            </label>
            <label>Weight (kg)
              <input name="weight_kg" type="number" inputMode="decimal" min="0.01" step="any" value={form.weight_kg} onChange={update} placeholder="Not recorded" />
            </label>
            {error && <p className="patient-clinical-info-error" role="alert">{error}</p>}
            {message && <p className="patient-clinical-info-success" role="status">{message}</p>}
            <button type="submit" disabled={saving || !validPatientId || !accessToken}>
              <Save size={15} /> {saving ? "Saving…" : "Save / Update"}
            </button>
          </form>
        ) : error ? (
          <div className="patient-clinical-info-error" role="alert">
            <span>{error}</span>
            <button type="button" onClick={() => setRetryKey((value) => value + 1)}>Retry</button>
          </div>
        ) : (
          <ClinicalInformationValues data={information} />
        )
      )}
    </section>
  );
}

export default function PatientClinicalInformation({
  patientId,
  accessToken = typeof sessionStorage === "undefined"
    ? ""
    : sessionStorage.getItem("intellitriage_access_token") || "",
  value,
  editable = false,
  showTitle = true,
}) {
  const hasPatientClinicalFields = value && typeof value === "object"
    && ["blood_group", "height_cm", "weight_kg"]
      .some((field) => Object.prototype.hasOwnProperty.call(value, field));
  const valuePatientId = value?.patient_id || value?.id;
  if (!editable && hasPatientClinicalFields && patientMatchesVisit(patientId, valuePatientId)) {
    return (
      <section className="patient-clinical-info-card" aria-label="Patient Clinical Information">
        {showTitle && <h2>Patient Clinical Information</h2>}
        <ClinicalInformationValues data={value} />
      </section>
    );
  }
  return <PatientClinicalInformationLoader
    key={patientId || "no-patient"}
    patientId={patientId}
    accessToken={accessToken}
    editable={editable}
    showTitle={showTitle}
  />;
}
