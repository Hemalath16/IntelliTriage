
import { BrowserRouter, Routes, Route } from "react-router-dom";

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

function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<Landing />} />

        <Route path="/register" element={<Registration />} />

        <Route path="/login" element={<Login />} />

        <Route path="/dashboard" element={<Dashboard />} />

        <Route
          path="/staff-management"
          element={<StaffManagement />}
        />

        <Route
          path="/manage-roles"
          element={<ManageRoles />}
        />

        <Route
          path="/patient-registration"
          element={<PatientRegistration />}
        />

        <Route
          path="/registered-patients"
          element={<RegisteredPatients />}
        />

        <Route
          path="/symptom-assessment"
          element={<SymptomAssessment />}
        />

        <Route
          path="/vital-signs"
          element={<VitalSigns />}
        />

        <Route
          path="/medical-history"
          element={<MedicalHistory />}
        />

        <Route
          path="/assessment-history"
          element={<AssessmentHistory />}
        />

        <Route
          path="/ai-triage-results"
          element={<AITriageResults />}
        />
      </Routes>
    </BrowserRouter>
  );
}

export default App;
