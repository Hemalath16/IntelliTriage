
import { useNavigate } from "react-router-dom";

import {
  UserPlus,
  Users,
  Activity,
  ArrowRight,
  ClipboardList,
  ShieldCheck
} from "lucide-react";

import DashboardLayout from "./DashboardLayout";

function ReceptionistDashboard({
  staffName = "Receptionist"
}) {
  const navigate = useNavigate();

  const menuItems = [
    { name: "Overview", icon: Activity },
    {
      name: "Registered Patients",
      icon: Users,
      path: "/registered-patients"
    },
    {
      name: "Register Patient",
      icon: UserPlus,
      path: "/patient-registration"
    }
  ];

  const receptionistCards = [
    {
      title: "Registered Patients",
      description: "View and search existing patient records.",
      icon: Users,
      path: "/registered-patients"
    },
    {
      title: "Register Patient",
      description: "Enter information to register a new patient.",
      icon: UserPlus,
      path: "/patient-registration"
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
            Manage patient registration and access
            registered patient information through
            the IntelliTriage reception workspace.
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
              onClick={() => navigate(card.path)}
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
          Ensure that patient details are entered
          accurately.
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
          and data-handling procedures.
        </p>
      </div>
    </DashboardLayout>
  );
}

export default ReceptionistDashboard;
