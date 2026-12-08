
import {
  Users,
  Stethoscope,
  ClipboardList,
  BrainCircuit,
  Activity,
  ShieldCheck,
  ArrowRight
} from "lucide-react";

import { useNavigate } from "react-router-dom";
import DashboardLayout from "./DashboardLayout";

function DoctorDashboard({
  staffName = "Doctor"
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
      name: "AI Triage Results",
      icon: BrainCircuit,
      path: "/ai-triage-results"
    }
  ];

  const doctorCards = [
    {
      title: "Patient Records",
      description: "Access registered patient information.",
      icon: Users,
      path: "/registered-patients"
    },
    {
      title: "Symptom Assessment",
      description: "Review patient symptoms and clinical information.",
      icon: Stethoscope,
      path: "/symptom-assessment"
    },
    {
      title: "Assessment History",
      description: "View previously recorded assessments.",
      icon: ClipboardList,
      path: "/assessment-history"
    },
    {
      title: "AI Triage Results",
      description: "Review available AI-generated triage results.",
      icon: BrainCircuit,
      path: "/ai-triage-results"
    }
  ];

  return (
    <DashboardLayout
      role="Doctor"
      staffName={staffName}
      menuItems={menuItems}
    >
      <div className="dashboard-welcome">
        <div>
          <h1>Welcome back, Dr. {staffName}!</h1>
          <p>
            Review patient information, examine available
            assessments and access your clinical workspace.
          </p>
        </div>
      </div>

      <div className="dashboard-stats">
        {doctorCards.map((card) => {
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
          <ShieldCheck
            size={21}
            style={{
              verticalAlign: "middle",
              marginRight: "8px"
            }}
          />
          Clinical Workspace
        </h2>

        <p>
          Access patient records, review assessment
          information and examine available AI triage
          results. All clinical decisions must be made
          by qualified healthcare professionals.
          IntelliTriage supports clinical decision-making
          and does not replace professional judgement.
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
          Clinical Approval
        </h2>

        <p>
          Clinical approval functionality will be
          available when its dedicated workflow is
          implemented and reviewed. AI triage results
          should not be treated as automatic clinical
          approval.
        </p>
      </div>
    </DashboardLayout>
  );
}

export default DoctorDashboard;
