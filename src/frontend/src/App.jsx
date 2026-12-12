
import { BrowserRouter, Routes, Route } from "react-router-dom";

// Existing pages
import Landing from "./pages/Landing";
import Registration from "./pages/Registration";
import Login from "./pages/Login";
import Dashboard from "./pages/Dashboard";
import StaffManagement from "./pages/StaffManagement";
import ManageRoles from "./pages/ManageRoles";
import PatientRegistration from "./pages/PatientRegistration";
import RegisteredPatients from "./pages/RegisteredPatients";
import SymptomAssessment from "./pages/SymptomAssessment";
import VitalSigns from "./pages/VitalSigns";
import MedicalHistory from "./pages/MedicalHistory";
import AssessmentHistory from "./pages/AssessmentHistory";
import AITriageResults from "./pages/AITriageResults";
import VisitCreation from "./pages/VisitCreation";
import DoctorReview from "./pages/DoctorReview";

// New clinical observations page
import ClinicalObservations from "./pages/ClinicalObservations";

// Role dashboards
import AdminDashboard from "./pages/dashboards/AdminDashboard";
import DoctorDashboard from "./pages/dashboards/DoctorDashboard";
import NurseDashboard from "./pages/dashboards/NurseDashboard";
import ReceptionistDashboard from "./pages/dashboards/ReceptionistDashboard";

// Pending feature page
import PendingFeature from "./pages/PendingFeature";

function App() {
  return (
    <BrowserRouter>
      <Routes>

        {/* Main pages */}
        <Route path="/" element={<Landing />} />
        <Route path="/register" element={<Registration />} />
        <Route path="/login" element={<Login />} />

        {/* General dashboard */}
        <Route path="/dashboard" element={<Dashboard />} />

        {/* Role dashboards */}
        <Route path="/admin-dashboard" element={<AdminDashboard />} />
        <Route path="/doctor-dashboard" element={<DoctorDashboard />} />
        <Route path="/nurse-dashboard" element={<NurseDashboard />} />
        <Route
          path="/receptionist-dashboard"
          element={<ReceptionistDashboard />}
        />

        {/* Administration */}
        <Route path="/staff-management" element={<StaffManagement />} />
        <Route path="/manage-roles" element={<ManageRoles />} />

        {/* Patient management */}
        <Route
          path="/patient-registration"
          element={<PatientRegistration />}
        />
        <Route
          path="/registered-patients"
          element={<RegisteredPatients />}
        />

        {/* Patient visits */}
        <Route path="/create-visit" element={<VisitCreation />} />

        {/* Clinical assessment */}
        <Route
          path="/symptom-assessment"
          element={<SymptomAssessment />}
        />
        <Route path="/vital-signs" element={<VitalSigns />} />
        <Route path="/medical-history" element={<MedicalHistory />} />
        <Route
          path="/assessment-history"
          element={<AssessmentHistory />}
        />
        <Route
          path="/ai-triage-results"
          element={<AITriageResults />}
        />

        {/* Clinical observations */}
        <Route
          path="/clinical-observations"
          element={<ClinicalObservations />}
        />

        {/* Doctor review */}
        <Route
          path="/doctor-review/:assessmentId"
          element={<DoctorReview />}
        />

        {/* Pregnancy assessment */}
        <Route
          path="/pregnancy-assessment"
          element={
            <PendingFeature title="Pregnancy Assessment" />
          }
        />

        {/* Doctor feedback */}
        <Route
          path="/doctor-feedback"
          element={
            <PendingFeature title="Doctor Feedback" />
          }
        />

        <Route
          path="/doctor-feedback-history"
          element={
            <PendingFeature title="Doctor Feedback History" />
          }
        />

        {/* Receptionist modules */}
        <Route
          path="/appointments"
          element={
            <PendingFeature title="Appointment Management" />
          }
        />

        <Route
          path="/queue-management"
          element={
            <PendingFeature title="Queue Management" />
          }
        />

        {/* Admin modules */}
        <Route
          path="/admin/system-activity"
          element={
            <PendingFeature title="System Activity" />
          }
        />

        <Route
          path="/admin/system-settings"
          element={
            <PendingFeature title="System Settings" />
          }
        />

        {/* Fallback */}
        <Route
          path="*"
          element={<PendingFeature title="Page Not Found" />}
        />

      </Routes>
    </BrowserRouter>
  );
}

export default App;
