
import { useNavigate } from "react-router-dom";

import {
  Users,
  Activity,
  ClipboardList,
  HeartPulse,
  Stethoscope,
  FileText,
  ArrowRight,
  ShieldCheck
} from "lucide-react";

import DashboardLayout from "./DashboardLayout";

function NurseDashboard({
  staffName = "Nurse"
}) {
  const navigate = useNavigate();

  const menuItems = [
    { name: "Overview", icon: Activity },
    {
      name: "Patients",
      icon: Users,
      path: "/registered-patients"
    },
    {
      name: "Symptom Assessment",
      icon: Stethoscope,
      path: "/symptom-assessment"
    },
    {
      name: "Assessment History",
      icon: ClipboardList,
      path: "/assessment-history"
    },
    {
      name: "Vital Signs",
      icon: HeartPulse,
      path: "/vital-signs"
    },
    {
      name: "Medical History",
      icon: FileText,
      path: "/medical-history"
    }
  ];

  const nurseCards = [
    {
      title: "Patient Records",
      description: "Access registered patient information.",
      icon: Users,
      path: "/registered-patients"
    },
    {
      title: "Symptom Assessment",
      description: "Access the patient symptom assessment workspace.",
      icon: Stethoscope,
      path: "/symptom-assessment"
    },
    {
      title: "Assessment History",
      description: "Review previously recorded assessments.",
      icon: ClipboardList,
      path: "/assessment-history"
    },
    {
      title: "Vital Signs",
      description: "Record and review patient vital signs.",
      icon: HeartPulse,
      path: "/vital-signs"
    },
    {
      title: "Medical History",
      description: "Access available patient medical history.",
      icon: FileText,
      path: "/medical-history"
    }
  ];

  return (
    <DashboardLayout
      role="Nurse"
      staffName={staffName}
      menuItems={menuItems}
    >
      <div className="dashboard-welcome">
        <div>
          <h1>Welcome back, {staffName}!</h1>
          <p>
            Manage patient information, record vital signs
            and access the available nursing assessment workspace.
          </p>
        </div>
      </div>

      <div className="dashboard-stats">
        {nurseCards.map((card) => {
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
          <HeartPulse
            size={21}
            style={{
              verticalAlign: "middle",
              marginRight: "8px"
            }}
          />
          Nursing Workspace
        </h2>

        <p>
          Use the available modules to access patient
          records, record vital signs and review assessment
          information. Ensure that observations are
          accurately recorded and handled according to
          approved clinical protocols.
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
          Patient Care & Safety
        </h2>

        <p>
          IntelliTriage supports healthcare professionals
          by organizing patient information and assessment
          records. It does not replace professional
          clinical judgement or emergency procedures.
        </p>
      </div>
    </DashboardLayout>
  );
}

export default NurseDashboard;
