import { BrowserRouter, Routes, Route } from "react-router-dom";

import Landing from "./pages/Landing";
import Registration from "./pages/Registration";
import AdminSetup from "./pages/AdminSetup";
import Login from "./pages/Login";
import Dashboard from "./pages/Dashboard";
import StaffManagement from "./pages/StaffManagement";
import ManageRoles from "./pages/ManageRoles";
import RegisteredPatients from "./pages/RegisteredPatients";
import PatientRegistration from "./pages/PatientRegistration";
import SymptomAssessment from "./pages/SymptomAssessment";
import PatientSymptoms from "./pages/PatientSymptoms";
import VitalSigns from "./pages/VitalSigns";
import MedicalHistory from "./pages/MedicalHistory";
import VisitMedicalHistory from "./pages/VisitMedicalHistory";
import AssessmentHistory from "./pages/AssessmentHistory";
import AITriageResults from "./pages/AITriageResults";
import VisitCreation from "./pages/VisitCreation";
import DoctorReview from "./pages/DoctorReview";
import AdminActivity from "./pages/AdminActivity";
import AdminRoute from "./pages/AdminRoute";
import NurseClinicalReview from "./pages/NurseClinicalReview";
import DoctorAvailability from "./pages/DoctorAvailability";
import DoctorClinicalMappingApproval from "./pages/DoctorClinicalMappingApproval";
import AdminDoctorAvailability from "./pages/AdminDoctorAvailability";
import AdminAcademicDemoMappings from "./pages/AdminAcademicDemoMappings";
import DoctorPatients from "./pages/dashboards/DoctorPatients";

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<Landing />} />
        <Route path="/register" element={<Registration />} />
        <Route path="/admin-setup" element={<AdminSetup />} />
        <Route path="/login" element={<Login />} />
        <Route path="/dashboard" element={<Dashboard />} />

        <Route path="/staff-management" element={<AdminRoute><StaffManagement /></AdminRoute>} />
        <Route path="/manage-roles" element={<AdminRoute><ManageRoles /></AdminRoute>} />
        <Route path="/admin/activity" element={<AdminRoute><AdminActivity /></AdminRoute>} />

        <Route path="/patient-registration" element={<PatientRegistration />} />
        <Route path="/registered-patients" element={<RegisteredPatients />} />
        <Route path="/create-visit" element={<VisitCreation />} />
        <Route path="/patient-symptoms" element={<PatientSymptoms />} />
        <Route path="/symptom-assessment" element={<SymptomAssessment />} />
        <Route path="/vital-signs" element={<VitalSigns />} />
        <Route path="/visit-medical-history" element={<VisitMedicalHistory />} />
        <Route path="/medical-history" element={<MedicalHistory />} />
        <Route path="/assessment-history" element={<AssessmentHistory />} />
        <Route path="/ai-triage-results" element={<AITriageResults />} />
        <Route path="/doctor-review/:assessmentId" element={<DoctorReview />} />
        <Route path="/nurse/clinical-review" element={<NurseClinicalReview />} />
        <Route path="/doctor/availability" element={<DoctorAvailability />} />
        <Route path="/doctor/clinical-mappings" element={<DoctorClinicalMappingApproval />} />
        <Route path="/admin/doctor-availability" element={<AdminRoute><AdminDoctorAvailability /></AdminRoute>} />
        <Route path="/admin/academic-demo-mappings" element={<AdminRoute><AdminAcademicDemoMappings /></AdminRoute>} />
        <Route path="/doctor-review/:assessmentId" element={<DoctorReview />} />
        <Route path="/doctor/assignments/:assignmentId/review" element={<DoctorReview />} />
        <Route path="/doctor/patients" element={<DoctorPatients />} />
      </Routes>
    </BrowserRouter>
  );
}
