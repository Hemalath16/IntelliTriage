
import {
  Users,
  ClipboardList,
  Settings,
  Activity,
  UserCog,
  ShieldCheck,
  ArrowRight,
  UserCheck,
  Clock,
  Building2,
  UserPlus,
  History,
  SlidersHorizontal
} from "lucide-react";

import { useNavigate } from "react-router-dom";
import DashboardLayout from "./DashboardLayout";

function AdminDashboard({
  staffName = "Administrator"
}) {
  const navigate = useNavigate();

  const menuItems = [
    {
      name: "Overview",
      icon: Activity,
      path: "/admin-dashboard"
    },
    {
      name: "Staff Management",
      icon: Users,
      path: "/staff-management"
    },
    {
      name: "Manage Roles",
      icon: Settings,
      path: "/manage-roles"
    },
    {
      name: "System Activity",
      icon: History,
      path: "/admin/system-activity"
    },
    {
      name: "System Settings",
      icon: SlidersHorizontal,
      path: "/admin/system-settings"
    }
  ];

  const adminCards = [
    {
      title: "Dashboard Overview",
      description:
        "Access the main administrative workspace.",
      icon: Activity,
      path: "/admin-dashboard",
      label: "View Overview",
      available: true
    },
    {
      title: "Staff Management",
      description:
        "View and manage staff information and accounts.",
      icon: Users,
      path: "/staff-management",
      label: "Manage Staff",
      available: true
    },
    {
      title: "Add Staff",
      description:
        "Access the available staff registration and management section.",
      icon: UserPlus,
      path: "/staff-management",
      label: "Add Staff",
      available: true
    },
    {
      title: "Pending Staff",
      description:
        "Review staff registrations awaiting approval, if supported.",
      icon: Clock,
      path: "/staff-management",
      label: "Review Staff",
      available: true
    },
    {
      title: "All Staff",
      description:
        "Access the staff directory and staff information.",
      icon: UserCheck,
      path: "/staff-management",
      label: "View Staff",
      available: true
    },
    {
      title: "Manage Roles",
      description:
        "View staff roles and manage role-related settings.",
      icon: UserCog,
      path: "/manage-roles",
      label: "Manage Roles",
      available: true
    },
    {
      title: "System Activity",
      description:
        "Open the system activity placeholder. Actual activity records are not yet integrated.",
      icon: History,
      path: "/admin/system-activity",
      label: "Open Placeholder",
      available: true,
      pending: true
    },
    {
      title: "System Settings",
      description:
        "Open the system settings placeholder. Actual configuration functionality is pending.",
      icon: SlidersHorizontal,
      path: "/admin/system-settings",
      label: "Open Placeholder",
      available: true,
      pending: true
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
            Welcome to the IntelliTriage administration
            workspace. Manage staff accounts, review
            registration requests and oversee
            administrative operations.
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
              disabled={!card.available}
              onClick={() => {
                if (card.available && card.path) {
                  navigate(card.path);
                }
              }}
              style={{
                fontFamily: "inherit",
                textAlign: "left",
                width: "100%",
                cursor: card.available
                  ? "pointer"
                  : "not-allowed",
                border: "none",
                opacity: card.available ? 1 : 0.65
              }}
            >
              <div className="stat-icon">
                <Icon size={23} />
              </div>

              <h3>{card.title}</h3>

              <p>{card.description}</p>

              <span className="card-link">
                {card.label}

                {card.available && (
                  <ArrowRight size={15} />
                )}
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
          The administrator workspace provides access
          to staff management, staff registration and
          role management. These sections help maintain
          administrative control within IntelliTriage.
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
          System activity information will be displayed
          when verified activity records and the
          corresponding backend integration become
          available. No dummy statistics are displayed.
        </p>
      </div>

      <div className="dashboard-information">
        <h2>
          <Building2
            size={21}
            style={{
              verticalAlign: "middle",
              marginRight: "8px"
            }}
          />
          IntelliTriage Administration
        </h2>

        <p>
          Maintain staff account information and
          administrative role settings. Clinical
          assessment and patient-care decisions remain
          within the responsibilities of authorized
          clinical staff.
        </p>
      </div>

      <div className="dashboard-information">
        <h2>
          <ClipboardList
            size={21}
            style={{
              verticalAlign: "middle",
              marginRight: "8px"
            }}
          />
          Administrative Access & Security
        </h2>

        <p>
          Administrative functions must follow
          role-based authorization and approved
          security policies. Only authorized
          administrators should access staff and
          system management functions.
        </p>
      </div>
    </DashboardLayout>
  );
}

export default AdminDashboard;
