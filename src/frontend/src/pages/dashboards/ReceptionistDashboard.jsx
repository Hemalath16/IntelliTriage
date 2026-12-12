
import { useNavigate } from "react-router-dom";

import {
  UserPlus,
  Users,
  Activity,
  ArrowRight,
  ClipboardList,
  ShieldCheck,
  Search,
  UserRound,
  History,
  CalendarDays,
  Clock
} from "lucide-react";

import DashboardLayout from "./DashboardLayout";

function ReceptionistDashboard({
  staffName = "Receptionist"
}) {
  const navigate = useNavigate();

  const menuItems = [
    {
      name: "Overview",
      icon: Activity,
      path: "/receptionist-dashboard"
    },
    {
      name: "Register Patient",
      icon: UserPlus,
      path: "/patient-registration"
    },
    {
      name: "Registered Patients",
      icon: Users,
      path: "/registered-patients"
    },
    {
      name: "Patient Visit List",
      icon: History,
      path: "/registered-patients"
    },
    {
      name: "Appointment Management",
      icon: CalendarDays,
      path: "/appointments"
    },
    {
      name: "Queue Management",
      icon: Clock,
      path: "/queue-management"
    }
  ];

  const receptionistCards = [
    {
      title: "Patient Registration",
      description:
        "Enter patient information and register new patients.",
      icon: UserPlus,
      path: "/patient-registration",
      available: true
    },
    {
      title: "Registered Patient List",
      description:
        "View and search existing registered patient records.",
      icon: Users,
      path: "/registered-patients",
      available: true
    },
    {
      title: "Patient Search",
      description:
        "Find patients using the existing patient list and search functionality.",
      icon: Search,
      path: "/registered-patients",
      available: true
    },
    {
      title: "Patient Details",
      description:
        "Access available patient information and registration details.",
      icon: UserRound,
      path: "/registered-patients",
      available: true
    },
    {
      title: "Patient Visit List",
      description:
        "Access available patient visit history through registered patient records.",
      icon: History,
      path: "/registered-patients",
      available: true
    },
    {
      title: "Appointment Management",
      description:
        "Open the appointment management placeholder. Functional integration is pending.",
      icon: CalendarDays,
      path: "/appointments",
      available: true,
      pending: true
    },
    {
      title: "Queue Management",
      description:
        "Open the queue management placeholder. Functional integration is pending.",
      icon: Clock,
      path: "/queue-management",
      available: true,
      pending: true
    }
  ];

  return (
    <DashboardLayout
      role="Receptionist"
      staffName={staffName}
      menuItems={menuItems}
    >
      <div className="dashboard-welcome">
        <div>
          <h1>Welcome back, {staffName}!</h1>

          <p>
            Manage patient registration, search registered
            patients and access available patient
            information through the IntelliTriage
            reception workspace.
          </p>
        </div>
      </div>

      <div className="dashboard-stats">
        {receptionistCards.map((card) => {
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
                opacity: card.available ? 1 : 0.65
              }}
            >
              <div className="stat-icon">
                <Icon />
              </div>

              <h3>{card.title}</h3>

              <p>{card.description}</p>

              <span className="card-link">
                {card.pending
                  ? "Open Placeholder"
                  : "Open Section"}

                <ArrowRight size={15} />
              </span>
            </button>
          );
        })}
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
          Reception Workspace
        </h2>

        <p>
          Use patient registration to enter new patient
          details and the registered patients section
          to access existing patient information.
          Search and identify patients using their
          displayed patient code while retaining the
          patient UUID internally for backend requests.
        </p>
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
          Patient Information & Privacy
        </h2>

        <p>
          Handle patient information responsibly and
          follow the organization's approved privacy
          and data-handling procedures. Receptionist
          access is limited to authorized administrative
          patient operations.
        </p>
      </div>
    </DashboardLayout>
  );
}

export default ReceptionistDashboard;
