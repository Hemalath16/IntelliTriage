
import AdminDashboard from "./dashboards/AdminDashboard";
import DoctorDashboard from "./dashboards/DoctorDashboard";
import NurseDashboard from "./dashboards/NurseDashboard";
import ReceptionistDashboard from "./dashboards/ReceptionistDashboard";

function Dashboard() {
  let staff = null;

  try {
    const savedStaff = sessionStorage.getItem(
      "intellitriage_staff"
    );

    staff = savedStaff ? JSON.parse(savedStaff) : null;
  } catch (error) {
    console.error("Staff session error:", error);
  }

  const role = String(staff?.role || "")
    .trim()
    .toLowerCase();

  const staffName = staff?.full_name || "Staff Member";

  switch (role) {
    case "admin":
    case "administrator":
      return <AdminDashboard staffName={staffName} />;

    case "doctor":
      return <DoctorDashboard staffName={staffName} />;

    case "nurse":
      return <NurseDashboard staffName={staffName} />;

    case "receptionist":
      return <ReceptionistDashboard staffName={staffName} />;

    default:
      return (
        <div>
          <h2>Unable to load dashboard</h2>
          <p>
            Your staff role is missing or not recognised.
            Please contact the administrator.
          </p>
        </div>
      );
  }
}

export default Dashboard;
