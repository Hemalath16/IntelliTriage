import { useNavigate } from "react-router-dom";
import { Activity, ArrowRight, BrainCircuit, CalendarClock, ClipboardCheck, ClipboardList, ShieldCheck, Stethoscope, Users } from "lucide-react";
import DashboardLayout from "./DashboardLayout";

export default function DoctorDashboard({ staffName = "Doctor" }) {
  const navigate = useNavigate();
  const menuItems = [
    { name: "Overview", icon: Activity },
    { name: "Patients", icon: Users, path: "/registered-patients" },
    { name: "Symptom Assessment", icon: Stethoscope, path: "/symptom-assessment" },
    { name: "Assessment History", icon: ClipboardList, path: "/assessment-history" },
    { name: "AI Triage Results", icon: BrainCircuit, path: "/ai-triage-results" },
    { name: "Doctor Clinical Review", icon: ClipboardCheck, path: "/assessment-history" },
    { name: "My Availability", icon: CalendarClock, path: "/doctor/availability" },
  ];
  const cards = [
    [Users, "Patient Records", "Access registered patient information.", "/registered-patients"],
    [Stethoscope, "Symptom Assessment", "Review symptoms and saved visit information.", "/symptom-assessment"],
    [ClipboardList, "Assessment History", "View recorded patient assessments.", "/assessment-history"],
    [BrainCircuit, "AI Triage Results", "Review available draft triage evaluation records.", "/ai-triage-results"],
    [ClipboardCheck, "Doctor Clinical Review", "Review and record clinical feedback.", "/assessment-history"],
    [CalendarClock, "My Availability & Schedule", "Update availability, breaks and weekly duty hours.", "/doctor/availability"],
  ];
  return <DashboardLayout role="Doctor" staffName={staffName} menuItems={menuItems}>
    <div className="dashboard-welcome"><div><h1>Welcome back, Dr. {staffName}!</h1><p>Review patient records, assess clinical information and manage your availability.</p></div></div>
    <div className="dashboard-stats">{cards.map(([Icon, title, description, path]) => <button type="button" className="stat-card clickable-card" key={title} onClick={() => navigate(path)} style={{ fontFamily: "inherit", textAlign: "left", width: "100%", cursor: "pointer" }}><div className="stat-icon"><Icon/></div><h3>{title}</h3><p>{description}</p><span className="card-link">Open Section <ArrowRight size={15}/></span></button>)}</div>
    <div className="dashboard-information"><h2><ShieldCheck size={21} style={{ verticalAlign: "middle", marginRight: 8 }}/>Clinical Review</h2><p>Clinical evaluator outputs remain in draft/shadow mode until the governing clinical protocol, validation evidence and supervisor approval are complete. Final urgency and disease prediction are not automatically enabled.</p></div>
    <div className="dashboard-information"><h2><CalendarClock size={21} style={{ verticalAlign: "middle", marginRight: 8 }}/>Doctor Availability</h2><p>Update your current status and weekly duty schedule so the nurse-facing directory can distinguish available, busy, on-break, late, unavailable and on-call doctors.</p><button type="button" className="card-link" onClick={() => navigate("/doctor/availability")} style={{ border: 0, background: "transparent", cursor: "pointer", marginTop: 10 }}>Manage availability <ArrowRight size={15}/></button></div>
  </DashboardLayout>;
}
