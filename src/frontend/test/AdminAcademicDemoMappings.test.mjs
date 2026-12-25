import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";

const page = await readFile(new URL("../src/pages/AdminAcademicDemoMappings.jsx", import.meta.url), "utf8");
const app = await readFile(new URL("../src/App.jsx", import.meta.url), "utf8");
const adminNavigation = await readFile(new URL("../src/pages/dashboards/adminNavigation.js", import.meta.url), "utf8");
const dashboardLayout = await readFile(new URL("../src/pages/dashboards/DashboardLayout.jsx", import.meta.url), "utf8");
const styles = await readFile(new URL("../src/pages/AdminAcademicDemoMappings.css", import.meta.url), "utf8");
const doctorPage = await readFile(new URL("../src/pages/DoctorDiseaseManagement.jsx", import.meta.url), "utf8");
const adminPage = await readFile(new URL("../src/pages/AdminDiseaseManagement.jsx", import.meta.url), "utf8");
const doctorDashboard = await readFile(new URL("../src/pages/dashboards/DoctorDashboard.jsx", import.meta.url), "utf8");
const adminDashboard = await readFile(new URL("../src/pages/dashboards/AdminDashboard.jsx", import.meta.url), "utf8");
const assessmentPage = await readFile(new URL("../src/pages/SymptomAssessment.jsx", import.meta.url), "utf8");
const availabilityPage = await readFile(new URL("../src/pages/DoctorAvailability.jsx", import.meta.url), "utf8");
const nurseDashboard = await readFile(new URL("../src/pages/dashboards/NurseDashboard.jsx", import.meta.url), "utf8");
const nurseClinicalReview = await readFile(new URL("../src/pages/NurseClinicalReview.jsx", import.meta.url), "utf8");

const adminPageSources = await Promise.all([
  "../src/pages/dashboards/AdminDashboard.jsx",
  "../src/pages/StaffManagement.jsx",
  "../src/pages/RegisteredPatients.jsx",
  "../src/pages/AdminDiseaseManagement.jsx",
  "../src/pages/AdminAcademicDemoMappings.jsx",
  "../src/pages/ManageRoles.jsx",
  "../src/pages/AdminActivity.jsx",
].map((path) => readFile(new URL(path, import.meta.url), "utf8")));
const rolesPage = adminPageSources[5];

test("back button navigates to the existing dashboard route", () => {
  assert.match(page, /staff-heading-actions[\s\S]*navigate\("\/dashboard"\)[\s\S]*Dashboard/);
  assert.match(page, /navigate\("\/dashboard"\)/);
  assert.match(app, /<Route path="\/dashboard"/);
  assert.doesNotMatch(page, /Back to Dashboard|academic-demo-navigation/);
  assert.match(adminPage, /staff-heading-actions[\s\S]*navigate\("\/dashboard"\)[\s\S]*Dashboard/);
  assert.doesNotMatch(adminPage, /className="disease-back"/);
});

test("all admin pages share the same seven-item navigation and route-based active state", () => {
  const labels = [...adminNavigation.matchAll(/\{ name: "([^"]+)"/g)].map((match) => match[1]);
  assert.deepEqual(labels, [
    "Overview",
    "Staff Management",
    "Registered Patients",
    "Disease Management",
    "Academic Demo Mapping",
    "Manage Roles",
    "System Activity",
  ]);
  for (const source of adminPageSources) assert.match(source, /AdminPageLayout/);
  assert.match(dashboardLayout, /item=>item\.path===location\.pathname/);
  assert.match(dashboardLayout, /navigate\(item\.path\)/);
  for (const route of [
    "/dashboard",
    "/staff-management",
    "/registered-patients",
    "/admin/disease-management",
    "/admin/academic-demo-mappings",
    "/manage-roles",
    "/admin/activity",
  ]) assert.ok(app.includes(`path="${route}"`), `missing route ${route}`);
});

test("mapping workflow is grouped as department, doctor and searchable diseases", () => {
  assert.match(page, /Manage academic disease associations by department and doctor/);
  assert.match(page, /<label>Department \/ registered specialty<select/);
  assert.match(page, /Approved doctor/);
  assert.match(page, /academic-demo-disease-checklist/);
  assert.match(page, /Search diseases/);
  assert.match(page, /Save mapping/);
  assert.match(page, /model_diseases/);
  assert.match(page, /approved_submitted_diseases/);
});

test("four admin headers keep their specified styling, content and controls", () => {
  for (const source of [adminPage, page, rolesPage]) {
    assert.match(source, /import "\.\/StaffManagement\.css"/);
    assert.match(source, /className="staff-page-heading"/);
    assert.match(source, /className="staff-eyebrow"/);
    assert.match(source, /className="staff-heading-actions"/);
    assert.match(source, /<RefreshCw size=\{1[56]\}/);
  }
  assert.match(adminDashboard, /className="admin-home-heading"/);
  assert.match(adminDashboard, /className="admin-home-refresh"/);
  assert.doesNotMatch(adminDashboard, /admin-home-note|Administrative access is verified by the backend/);
  assert.match(adminDashboard, /className="admin-home-metrics"/);
  assert.match(adminDashboard, /className="admin-home-actions"/);
  assert.match(adminPage, /ADMINISTRATION \/ DISEASE REVIEW/);
  assert.match(adminPage, /<h1>Disease Management<\/h1>/);
  assert.match(adminPage, /Review doctor-submitted academic disease suggestions\./);
  assert.match(adminPage, /navigate\("\/dashboard"\)[\s\S]*?Dashboard/);
  assert.match(page, /ADMINISTRATION \/ ACADEMIC DEMO ONLY/);
  assert.match(page, /<h1>Academic Demo Mapping<\/h1>/);
  assert.match(page, /Manage academic disease associations by department and doctor\./);
  assert.match(page, /Academic demo only; mappings are not clinically validated\./);
  assert.doesNotMatch(page, /academic-demo-admin-notice/);
  assert.match(rolesPage, /className="staff-page-heading"/);
  assert.match(rolesPage, /<h1>Manage Roles<\/h1>/);
  assert.match(rolesPage, /Refresh/);
  assert.doesNotMatch(rolesPage, /className="manage-roles-notice"/);
});

test("academic warning remains without an icon", () => {
  assert.match(page, /not clinically validated/);
  assert.doesNotMatch(page, /AlertTriangle|academic-demo-admin-notice\s*>\s*<\w+\s+size=/);
});

test("doctor additional-case section and its frontend controls are removed", () => {
  assert.doesNotMatch(page, /Additional doctor-handled demo cases|Additional cases this doctor can handle|caseDrafts|caseConfirmations|removeDoctorCase|addDoctorCases|additional_demo_cases/);
  assert.doesNotMatch(styles, /academic-demo-extra-doctor|academic-demo-tags|academic-demo-tag/);
});

test("custom demo labels remain separately managed", () => {
  assert.match(page, /Custom academic demo disease label/);
  assert.match(page, /custom-demo-disease-labels/);
  assert.match(page, /not an ML prediction/);
});

test("doctor and admin disease management pages are routed", () => {
  assert.match(app, /path="\/doctor\/disease-management"/);
  assert.match(app, /path="\/admin\/disease-management"/);
  assert.match(doctorPage, /Submit a disease/);
  assert.match(doctorPage, /department_requested/);
  assert.match(doctorPage, /symptoms/);
  assert.match(adminPage, /Approve/);
  assert.match(adminPage, /Reject/);
});

test("request errors remain visible and offer retry", () => {
  assert.match(page, /setError\(err\.message/);
  assert.match(page, /role="alert"[\s\S]*?>Retry<\/button>/);
  assert.match(page, /onClick=\{load\} disabled=\{loading\}/);
});

test("missing optional custom-label migration is explained without hiding mappings", () => {
  assert.match(page, /custom_demo_labels_available === false/);
  assert.match(page, /custom_demo_disease_labels has not been applied/);
  assert.match(page, /Existing mappings remain available/);
});

test("doctor navigation hides clinical routing while retaining availability", () => {
  assert.match(doctorDashboard, /My Availability/);
  assert.doesNotMatch(doctorDashboard, /name: "Clinical Routing"/);
  assert.doesNotMatch(availabilityPage, /name: "Clinical Routing"/);
  assert.doesNotMatch(doctorPage, /name: "Clinical Routing"/);
  assert.match(app, /path="\/doctor\/clinical-mappings" element=\{<Navigate to="\/dashboard" replace \/>\}/);
});

test("admin navigation stays shared and excludes page-specific menu items", () => {
  assert.match(adminNavigation, /Academic Demo Mapping/);
  assert.match(adminNavigation, /Staff Management/);
  assert.match(adminNavigation, /Registered Patients/);
  assert.match(adminNavigation, /System Activity/);
  assert.doesNotMatch(adminDashboard, /name: "Doctor Availability"/);
});

test("mapping picker supports doctor search and shows availability separately from schedule", () => {
  assert.match(page, /Search approved doctors/);
  assert.match(page, /Registered specialty:/);
  assert.match(page, /Availability:/);
  assert.match(page, /Schedule:/);
  assert.match(page, /academic-demo-selected-diseases/);
  assert.match(page, /aria-label=\{`Remove \$\{item\.disease_name\}`\}/);
});

test("department choices come from registered specialties and retain legacy mapping labels", () => {
  assert.match(page, /data\.department_options/);
  assert.match(page, /registered specialty/);
  assert.match(page, /existing mapping/);
  assert.match(page, /doctor\.department_label \|\| doctor\.specialization/);
  assert.match(page, /Doctor profiles do not store a separate department field/);
});

test("doctors without an active schedule stay visible with separate availability and schedule status", () => {
  assert.match(page, /Availability: \{availabilityLabel\(doctor\)\}/);
  assert.match(page, /Schedule: \{scheduleLabel\(doctor\)\}/);
  assert.match(page, /No active schedule configured/);
  assert.match(page, /Outside scheduled hours/);
});

test("admin disease labels are searchable and grouped alphabetically", () => {
  assert.match(page, /const groupedDiseases = useMemo/);
  assert.match(page, /localeCompare\(b\.disease_name\)/);
  assert.match(page, /className="academic-demo-disease-group"/);
  assert.match(page, /Search diseases/);
  assert.match(page, /setSelectedDiseases\(\(current\) => current\.includes\(id\)/);
});

test("nurse mapped doctor directory uses academic mappings and distinguishes eligibility", () => {
  assert.match(nurseDashboard, /\/api\/nurse\/demo-routing\/mapped-doctors/);
  assert.doesNotMatch(nurseDashboard, /\/api\/nurse\/clinical-routes/);
  assert.match(nurseDashboard, /doctor\.eligibility_status === "MAPPED_AND_ELIGIBLE"/);
  assert.match(nurseDashboard, /Not eligible now/);
  assert.match(nurseDashboard, /No active academic demo mappings/);
  assert.match(nurseDashboard, /no matching approved doctor/);
  assert.match(nurseDashboard, /Availability:/);
  assert.match(nurseDashboard, /Schedule:/);
});

test("nurse dashboard separates provisional RED findings from approved emergencies", () => {
  assert.match(nurseDashboard, /provisional_emergency_cases/);
  assert.match(nurseDashboard, /title="Emergency Cases"|<h2>Emergency Cases<\/h2>/);
  assert.match(nurseDashboard, /Provisional RED findings — Not clinically approved\./);
  assert.match(nurseDashboard, /uniqueProvisionalEmergencyCases\.length} pending/);
  assert.match(nurseDashboard, /Approved emergency/);
  assert.match(nurseDashboard, /Provisional RED/);
  assert.match(nurseDashboard, /assignment\?\.assignment_status \|\| "Not assigned"/);
  assert.match(nurseDashboard, /assessment_session_id: assessmentSessionId/);
  assert.match(nurseDashboard, /seenSessions\.has\(key\)/);
  assert.doesNotMatch(nurseDashboard, /No approved Emergency classifications/);
  assert.doesNotMatch(nurseDashboard, /nurse-complete-provisional-emergencies/);
  assert.match(nurseClinicalReview, /state=\{location\.state \|\| \{\}\}/);
  assert.match(assessmentPage, /workflowState\.assessment_session_id \|\| workflowState\.assessment_id/);
});

test("admin disease review displays reviewer and timestamp for resolved submissions", () => {
  assert.match(adminPage, /reviewed_by_profile\?\.full_name/);
  assert.match(adminPage, /item\.reviewed_at/);
});

test("assessment status fields use the schema-backed pregnancy status and honest missing state", () => {
  assert.match(assessmentPage, /selectedVisit\?\.pregnancy_status/);
  assert.match(assessmentPage, /: "Not recorded"/);
});
