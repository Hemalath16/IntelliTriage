import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";

const app = await readFile(new URL("../src/App.jsx", import.meta.url), "utf8");
const routeGuard = await readFile(new URL("../src/pages/RoleProtectedRoute.jsx", import.meta.url), "utf8");
const receptionist = await readFile(new URL("../src/pages/dashboards/ReceptionistDashboard.jsx", import.meta.url), "utf8");
const registration = await readFile(new URL("../src/pages/PatientRegistration.jsx", import.meta.url), "utf8");
const registeredPatients = await readFile(new URL("../src/pages/RegisteredPatients.jsx", import.meta.url), "utf8");
const registeredPatientsStyles = await readFile(new URL("../src/pages/RegisteredPatients.css", import.meta.url), "utf8");
const visit = await readFile(new URL("../src/pages/VisitCreation.jsx", import.meta.url), "utf8");
const backendNurse = await readFile(new URL("../../backend/routes/nurse.py", import.meta.url), "utf8");

test("receptionist overview keeps its working patient actions without the two explainer cards", () => {
  assert.match(receptionist, /Registered Patients/);
  assert.match(receptionist, /Register Patient/);
  assert.doesNotMatch(receptionist, /Reception Workspace|Patient Information & Privacy/);
});

test("registration removes its left sidebar while preserving form, validation, save and print paths", () => {
  assert.doesNotMatch(registration, /patient-id-notice|Patient Code Assignment|patient-sidebar-footer/);
  assert.doesNotMatch(registration, /<aside className="patient-sidebar"|patient-brand|registration-steps|sidebar-heading/);
  assert.match(registration, /A patient code is generated after successful registration/);
  assert.match(registration, /onSubmit=\{handleSubmit\}/);
  assert.match(registration, /validateForm/);
  assert.match(registration, /patient_code/);
  assert.match(registration, /handlePrint/);
  assert.match(registration, /first_name|date_of_birth|phone|address/);
  assert.match(registration, /staff-page-heading/);
  assert.match(registration, /navigate\("\/dashboard"\)/);
});

test("registered patient directory uses the shared header with dashboard and refresh actions", () => {
  assert.match(registeredPatients, /import "\.\/StaffManagement\.css"/);
  assert.match(registeredPatients, /registered-heading staff-page-heading/);
  assert.match(registeredPatients, /onClick=\{fetchPatients\} disabled=\{loading\}/);
  assert.match(registeredPatients, /navigate\("\/dashboard"\)/);
  assert.match(registeredPatients, /Register Patient/);
  assert.match(registeredPatientsStyles, /\.registered-patients-page \.registered-heading\.staff-page-heading h1\s*\{\s*color:\s*#ffffff/);
  assert.match(registeredPatientsStyles, /\.registered-patients-page \.registered-heading\.staff-page-heading p\s*\{\s*color:\s*#d8f8f3/);
});

test("receptionist and doctor dashboard navigation switches embedded sections locally", async () => {
  const receptionistDashboard = await readFile(new URL("../src/pages/dashboards/ReceptionistDashboard.jsx", import.meta.url), "utf8");
  const doctorDashboard = await readFile(new URL("../src/pages/dashboards/DoctorDashboard.jsx", import.meta.url), "utf8");
  const nurseDashboard = await readFile(new URL("../src/pages/dashboards/NurseDashboard.jsx", import.meta.url), "utf8");
  const sharedLayout = await readFile(new URL("../src/pages/dashboards/DashboardLayout.jsx", import.meta.url), "utf8");
  assert.match(sharedLayout, /onSelectSection\(item\.name\)/);
  assert.match(receptionistDashboard, /activeSection=\{activeSection\}/);
  assert.match(receptionistDashboard, /<PatientRegistration embedded/);
  assert.match(receptionistDashboard, /<RegisteredPatients embedded/);
  assert.match(doctorDashboard, /onSelectSection=\{selectSection\}/);
  assert.match(doctorDashboard, /<DoctorPatients embedded/);
  assert.match(doctorDashboard, /<DoctorAvailability embedded/);
  assert.match(doctorDashboard, /<DoctorDiseaseManagement embedded/);
  assert.doesNotMatch(doctorDashboard, /onClick=\{\(\) => navigate\("\/doctor\/(patients|availability|disease-management)"\)/);
  assert.match(doctorDashboard, /path\.match\(\/\^\\\/doctor\\\/assignments/);
  assert.match(nurseDashboard, /activeSection === item\.label/);
  assert.match(nurseDashboard, /<VisitCreation key=/);
  assert.match(nurseDashboard, /<PatientSymptoms key=/);
  assert.match(nurseDashboard, /<VitalSigns key=/);
  assert.match(nurseDashboard, /<SymptomAssessment embedded key=/);
  assert.match(nurseDashboard, /DashboardSectionProvider navigateToSection/);
});

test("nurse sidebar keeps core workflow items and removes redundant overview shortcuts", async () => {
  const nurseDashboard = await readFile(new URL("../src/pages/dashboards/NurseDashboard.jsx", import.meta.url), "utf8");
  const menu = nurseDashboard.match(/const MENU = \[([\s\S]*?)\n\];/)?.[1] || "";
  for (const label of ["Overview", "Registered Patients", "Register Patient", "Create Visit", "Symptom Assessment", "Vital Signs", "Clinical Assessment"]) {
    assert.ok(menu.includes(`label: "${label}"`), `missing nurse sidebar item: ${label}`);
  }
  for (const label of ["Medical History", "Prediction History", "Emergency Cases", "Mapped Doctors"]) {
    assert.ok(!menu.includes(`label: "${label}"`), `redundant nurse sidebar item remains: ${label}`);
  }
  for (const section of ["nurse-prediction-history", "nurse-emergency-cases", "nurse-mapped-doctors"]) {
    assert.ok(nurseDashboard.includes(`id="${section}"`), `Overview section missing: ${section}`);
  }
  assert.match(nurseDashboard, /apiRequest\("\/api\/nurse\/dashboard\/ml-predictions"/);
  assert.match(nurseDashboard, /apiRequest\("\/api\/nurse\/demo-routing\/mapped-doctors"/);
});

test("receptionist navigation and patient pages do not expose nurse clinical information", async () => {
  const receptionistDashboard = await readFile(new URL("../src/pages/dashboards/ReceptionistDashboard.jsx", import.meta.url), "utf8");
  const registeredPatients = await readFile(new URL("../src/pages/RegisteredPatients.jsx", import.meta.url), "utf8");
  const registration = await readFile(new URL("../src/pages/PatientRegistration.jsx", import.meta.url), "utf8");
  const appSource = await readFile(new URL("../src/App.jsx", import.meta.url), "utf8");
  const receptionistMenu = receptionistDashboard.slice(receptionistDashboard.indexOf("const menuItems = ["), receptionistDashboard.indexOf("// Load patient count"));
  assert.match(receptionistMenu, /Overview/);
  assert.match(receptionistMenu, /Registered Patients/);
  assert.match(receptionistMenu, /Register Patient/);
  assert.doesNotMatch(receptionistMenu, /Symptom Assessment|Vital Signs/);
  for (const source of [registeredPatients, registration]) {
    assert.doesNotMatch(source, /Patient Clinical Information|Symptoms could not be loaded|Medical History/);
  }
  assert.match(appSource, /path="\/symptom-assessment" element=\{<RoleProtectedRoute allowedRoles="nurse,doctor"/);
  assert.match(appSource, /path="\/vital-signs" element=\{<RoleProtectedRoute allowedRoles="nurse,doctor"/);
});

test("clinical routes verify the authenticated role and redirect rejected users to dashboard with a message", () => {
  assert.match(routeGuard, /apiRequest\("\/api\/auth\/me"/);
  assert.match(routeGuard, /accessDeniedMessage/);
  for (const path of ["/patient-symptoms", "/symptom-assessment", "/vital-signs", "/ai-triage-results"]) {
    assert.ok(app.includes(`path="${path}" element={<RoleProtectedRoute allowedRoles="nurse,doctor"`), `missing clinical route guard for ${path}`);
  }
  assert.ok(app.includes('path="/assessment-history" element={<RoleProtectedRoute allowedRoles="nurse"'), "missing nurse-only history route guard");
  assert.match(app, /path="\/create-visit" element={<RoleProtectedRoute allowedRoles="nurse,doctor"/);
});

test("visit page keeps duplicate messaging in its header and preserves the backend-driven workflow", () => {
  assert.match(visit, /staff-page-heading/);
  assert.match(visit, /same patient and purpose cannot be duplicated/);
  assert.match(visit, /className="outline" onClick=\{\(\) => navigate\("\/dashboard"\)\}>Dashboard/);
  assert.doesNotMatch(visit, /visit-day-rule|Daily duplicate protection/);
  assert.match(visit, /apiRequest\("\/api\/nurse\/visits"/);
  assert.doesNotMatch(visit, /visit-day-stepper/);
});

test("nurse assessment pages offer patient selection and retry failed session opening", async () => {
  const symptoms = await readFile(new URL("../src/pages/PatientSymptoms.jsx", import.meta.url), "utf8");
  const vitals = await readFile(new URL("../src/pages/VitalSigns.jsx", import.meta.url), "utf8");
  const picker = await readFile(new URL("../src/components/PatientVisitPicker.jsx", import.meta.url), "utf8");
  assert.match(symptoms, /PatientVisitPicker/);
  assert.match(vitals, /PatientVisitPicker/);
  assert.match(picker, /apiRequest\("\/api\/nurse\/patients"/);
  assert.match(symptoms, /onClick=\{openAssessmentSession\}/);
  assert.match(vitals, /onClick=\{openAssessmentSession\}/);
  assert.match(symptoms, /sessionError/);
  assert.match(vitals, /sessionError/);
  assert.match(symptoms, /response\?\.assessment_session\?\.id/);
  assert.match(vitals, /response\?\.assessment_session\?\.id/);
  assert.doesNotMatch(vitals, /Patient Vital Signs Record/);
  assert.doesNotMatch(symptoms, /Patient context missing/);
});

test("nurse clinical assessment hides internal IDs and resumed-session banners", async () => {
  const assessment = await readFile(new URL("../src/pages/SymptomAssessment.jsx", import.meta.url), "utf8");
  const nurseDashboard = await readFile(new URL("../src/pages/dashboards/NurseDashboard.jsx", import.meta.url), "utf8");
  assert.doesNotMatch(assessment, /Resumed the open assessment session/);
  assert.doesNotMatch(assessment, /<code>\{patientId\}|<code>\{visitId\}|<code>\{assessmentId\}/);
  assert.match(assessment, /Patient status/);
  assert.match(assessment, /Pregnancy status/);
  assert.doesNotMatch(nurseDashboard, /nurse-complete-footer/);
});

test("visit list and creation APIs allow nurses and doctors while excluding receptionists", () => {
  const createVisit = backendNurse.slice(backendNurse.indexOf("def create_visit():"), backendNurse.indexOf("def get_visits():"));
  const getVisits = backendNurse.slice(backendNurse.indexOf("def get_visits():"), backendNurse.indexOf("def claim_legacy_visit"));
  assert.match(createVisit, /\["nurse", "doctor"\]/);
  assert.match(getVisits, /\["nurse", "doctor"\]/);
  assert.doesNotMatch(createVisit, /receptionist/);
  assert.doesNotMatch(getVisits, /receptionist/);
});
