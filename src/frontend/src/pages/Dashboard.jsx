
import AdminDashboard from "./dashboards/AdminDashboard";
import DoctorDashboard from "./dashboards/DoctorDashboard";
import NurseDashboard from "./dashboards/NurseDashboard";
import ReceptionistDashboard from "./dashboards/ReceptionistDashboard";

function Dashboard({
  role = "Receptionist",
  staffName = "Staff Member"
}) {
  const normalizedRole = String(role)
    .trim()
    .toLowerCase();

  const normalizedName = String(staffName || "Staff Member");

  switch (normalizedRole) {
    case "admin":
    case "administrator":
      return <AdminDashboard staffName={normalizedName} />;

    case "doctor":
      return <DoctorDashboard staffName={normalizedName} />;

    case "nurse":
      return <NurseDashboard staffName={normalizedName} />;

    case "receptionist":
      return <ReceptionistDashboard staffName={normalizedName} />;

    default:
      return <ReceptionistDashboard staffName={normalizedName} />;
  }
}

export default Dashboard;
