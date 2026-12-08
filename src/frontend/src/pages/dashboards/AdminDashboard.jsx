
import {
  Users,
  ClipboardList,
  Settings,
  Activity,
  UserCog,
  ShieldCheck,
  ArrowRight
} from "lucide-react";

import DashboardLayout from "./DashboardLayout";

function AdminDashboard({
  staffName = "Administrator"
}) {
  const menuItems = [
    { name: "Overview", icon: Activity },
    {
      name: "Staff Management",
      icon: Users,
      path: "/staff-management"
    },
    {
      name: "Registered Patients",
      icon: ClipboardList,
      path: "/registered-patients"
    },
    {
      name: "Manage Roles",
      icon: Settings,
      path: "/manage-roles"
    }
  ];

  const adminCards = [
    {
      title: "Staff Management",
      description:
        "Manage staff accounts and review staff information.",
      icon: Users,
      path: "/staff-management"
    },
    {
      title: "Registered Patients",
      description:
        "View and manage registered patient records.",
      icon: ClipboardList,
      path: "/registered-patients"
    },
    {
      title: "Manage Roles",
      description:
        "Manage staff roles and access permissions.",
      icon: UserCog,
      path: "/manage-roles"
    }
  ];

  return (
    <DashboardLayout
      role="Admin"
      staffName={staffName}
      menuItems={menuItems}
    >
      <div className="dashboard-welcome">
        <div>
          <h1>Welcome back, {staffName}!</h1>
          <p>
            Manage IntelliTriage staff, oversee patient
            records and maintain administrative operations
            from one workspace.
          </p>
        </div>
      </div>

      <div className="dashboard-stats">
        {adminCards.map((card) => {
          const Icon = card.icon;

          return (
            <button
              type="button"
              className="stat-card clickable-card"
              key={card.title}
              onClick={() => {
                window.location.href = card.path;
              }}
              style={{
                fontFamily: "inherit",
                textAlign: "left",
                width: "100%",
                cursor: "pointer"
              }}
            >
              <div className="stat-icon">
                <Icon />
              </div>

              <h3>{card.title}</h3>
              <p>{card.description}</p>

              <span className="card-link">
                Open Section <ArrowRight size={15} />
              </span>
            </button>
          );
        })}
      </div>

      <div className="dashboard-information">
        <h2>
          <ShieldCheck
            size={21}
            style={{
              verticalAlign: "middle",
              marginRight: "8px"
            }}
          />
          Administration Overview
        </h2>

        <p>
          The administrator workspace provides access to
          staff management, patient records and role
          management. Use these sections to maintain
          administrative operations within IntelliTriage.
        </p>
      </div>

      <div className="dashboard-information">
        <h2>
          <Activity
            size={21}
            style={{
              verticalAlign: "middle",
              marginRight: "8px"
            }}
          />
          System Activity
        </h2>

        <p>
          System activity monitoring will be available
          when the activity records and backend integration
          are connected. No activity data is displayed
          until verified records are available.
        </p>
      </div>
    </DashboardLayout>
  );
}

export default AdminDashboard;
