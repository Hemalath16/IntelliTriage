export const BLOOD_GROUP_OPTIONS = [
  "A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-", "Unknown",
];

const UUID_PATTERN = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

export function isCanonicalUuid(value) {
  return typeof value === "string" && UUID_PATTERN.test(value);
}

export function patientMatchesVisit(patientId, visitPatientId) {
  if (!isCanonicalUuid(patientId)) return false;
  if (visitPatientId === null || visitPatientId === undefined || visitPatientId === "") return true;
  return isCanonicalUuid(visitPatientId)
    && patientId.toLowerCase() === visitPatientId.toLowerCase();
}

export function isPositiveMeasurement(value) {
  if (value === "" || value === null || value === undefined) return false;
  const parsed = Number(value);
  return Number.isFinite(parsed) && parsed > 0;
}

export function calculateBmi(heightCm, weightKg) {
  if (!isPositiveMeasurement(heightCm) || !isPositiveMeasurement(weightKg)) return null;
  const heightM = Number(heightCm) / 100;
  return Number((Number(weightKg) / (heightM * heightM)).toFixed(1));
}

export function clinicalInformationValues(source = {}) {
  return {
    blood_group: source.blood_group || "",
    height_cm: source.height_cm ?? "",
    weight_kg: source.weight_kg ?? "",
  };
}
