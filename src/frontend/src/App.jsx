import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";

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
import AdminDoctorAvailability from "./pages/AdminDoctorAvailability";
import AdminAcademicDemoMappings from "./pages/AdminAcademicDemoMappings";
import AdminDiseaseManagement from "./pages/AdminDiseaseManagement";
import DoctorDiseaseManagement from "./pages/DoctorDiseaseManagement";
import DoctorPatients from "./pages/dashboards/DoctorPatients";
import RoleProtectedRoute from "./pages/RoleProtectedRoute";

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
        <Route path="/create-visit" element={<RoleProtectedRoute allowedRoles="nurse,doctor"><VisitCreation /></RoleProtectedRoute>} />
        <Route path="/patient-symptoms" element={<RoleProtectedRoute allowedRoles="nurse,doctor"><PatientSymptoms /></RoleProtectedRoute>} />
        <Route path="/symptom-assessment" element={<RoleProtectedRoute allowedRoles="nurse,doctor"><SymptomAssessment /></RoleProtectedRoute>} />
        <Route path="/vital-signs" element={<RoleProtectedRoute allowedRoles="nurse,doctor"><VitalSigns /></RoleProtectedRoute>} />
        <Route path="/visit-medical-history" element={<RoleProtectedRoute allowedRoles="nurse,doctor"><VisitMedicalHistory /></RoleProtectedRoute>} />
        <Route path="/medical-history" element={<RoleProtectedRoute allowedRoles="nurse,doctor"><MedicalHistory /></RoleProtectedRoute>} />
        <Route path="/assessment-history" element={<RoleProtectedRoute allowedRoles="nurse"><AssessmentHistory /></RoleProtectedRoute>} />
        <Route path="/ai-triage-results" element={<RoleProtectedRoute allowedRoles="nurse,doctor"><AITriageResults /></RoleProtectedRoute>} />
        <Route path="/doctor-review/:assessmentId" element={<DoctorReview />} />
        <Route path="/nurse/clinical-review" element={<RoleProtectedRoute allowedRoles="nurse"><NurseClinicalReview /></RoleProtectedRoute>} />
        <Route path="/doctor/availability" element={<DoctorAvailability />} />
        <Route path="/doctor/clinical-mappings" element={<Navigate to="/dashboard" replace />} />
        <Route path="/admin/doctor-availability" element={<AdminRoute><AdminDoctorAvailability /></AdminRoute>} />
        <Route path="/admin/academic-demo-mappings" element={<AdminRoute><AdminAcademicDemoMappings /></AdminRoute>} />
        <Route path="/admin/disease-management" element={<AdminRoute><AdminDiseaseManagement /></AdminRoute>} />
        <Route path="/doctor/disease-management" element={<DoctorDiseaseManagement />} />
        <Route path="/doctor-review/:assessmentId" element={<DoctorReview />} />
        <Route path="/doctor/assignments/:assignmentId/review" element={<DoctorReview />} />
        <Route path="/doctor/patients" element={<DoctorPatients />} />
      </Routes>
    </BrowserRouter>
  );
}
