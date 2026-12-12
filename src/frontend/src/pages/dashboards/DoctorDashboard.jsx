
import {
  Users,
  Stethoscope,
  ClipboardList,
  BrainCircuit,
  Activity,
  ShieldCheck,
  ArrowRight,
  ClipboardCheck,
  HeartPulse,
  History,
  CalendarPlus,
  Baby,
  MessageSquare,
  FileText
} from "lucide-react";

import { useNavigate } from "react-router-dom";
import DashboardLayout from "./DashboardLayout";

function DoctorDashboard({ staffName = "Doctor" }) {
  const navigate = useNavigate();

  const menuItems = [
    {
      name: "Overview",
      icon: Activity,
      path: "/doctor-dashboard"
    },
    {
      name: "Patient Records",
      icon: Users,
      path: "/registered-patients"
    },
    {
      name: "Create Patient Visit",
      icon: CalendarPlus,
      path: "/create-visit"
    },
    {
      name: "Vital Signs",
      icon: HeartPulse,
      path: "/vital-signs"
    },
    {
      name: "Symptom Assessment",
      icon: Stethoscope,
      path: "/symptom-assessment"
    },
    {
      name: "Clinical Observations",
      icon: ClipboardCheck,
      path: "/clinical-observations"
    },
    {
      name: "Pregnancy Assessment",
      icon: Baby,
      path: "/pregnancy-assessment"
    },
    {
      name: "Medical History",
      icon: History,
      path: "/medical-history"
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
    },
    {
      name: "Doctor Feedback",
      icon: MessageSquare,
      path: "/doctor-feedback"
    },
    {
      name: "Feedback History",
      icon: History,
      path: "/doctor-feedback-history"
    }
  ];

  const doctorCards = [
    {
      title: "Patient Records & Visit History",
      description:
        "Access registered patient information and available visit records.",
      icon: Users,
      path: "/registered-patients",
      available: true
    },
    {
      title: "Create Patient Visit",
      description:
        "Start a new patient visit and record the chief complaint.",
      icon: CalendarPlus,
      path: "/create-visit",
      available: true
    },
    {
      title: "Vital Signs",
      description:
        "Review temperature, pulse, respiration, blood pressure, oxygen saturation and AVPU.",
      icon: HeartPulse,
      path: "/vital-signs",
      available: true
    },
    {
      title: "Symptom Assessment",
      description:
        "Review patient symptoms and clinical information.",
      icon: Stethoscope,
      path: "/symptom-assessment",
      available: true
    },
    {
      title: "Clinical Observations",
      description:
        "Open the clinical observations placeholder. Functional integration is pending.",
      icon: ClipboardCheck,
      path: "/clinical-observations",
      available: true,
      pending: true
    },
    {
      title: "Pregnancy Assessment",
      description:
        "Open the pregnancy assessment placeholder. Functional integration is pending.",
      icon: Baby,
      path: "/pregnancy-assessment",
      available: true,
      pending: true
    },
    {
      title: "Medical History",
      description:
        "Review available patient medical history.",
      icon: History,
      path: "/medical-history",
      available: true
    },
    {
      title: "Assessment History",
      description:
        "View previously recorded patient assessments.",
      icon: ClipboardList,
      path: "/assessment-history",
      available: true
    },
    {
      title: "AI Triage Results",
      description:
        "Review available AI-generated triage results.",
      icon: BrainCircuit,
      path: "/ai-triage-results",
      available: true
    },
    {
      title: "Doctor Clinical Review",
      description:
        "Review individual triage assessments using an actual assessment ID.",
      icon: FileText,
      path: null,
      available: false
    },
    {
      title: "Doctor Feedback",
      description:
        "Open the doctor feedback placeholder. Functional integration is pending.",
      icon: MessageSquare,
      path: "/doctor-feedback",
      available: true,
      pending: true
    },
    {
      title: "Feedback History",
      description:
        "Open the feedback history placeholder. Functional integration is pending.",
      icon: History,
      path: "/doctor-feedback-history",
      available: true,
      pending: true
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
            Access patient records, review clinical
            information, examine available AI triage
            assessments and manage your clinical workspace.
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
                <Icon size={23} />
              </div>

              <h3>{card.title}</h3>

              <p>{card.description}</p>

              <span className="card-link">
                {card.available
                  ? card.pending
                    ? "Open Placeholder"
                    : "Open Section"
                  : "Integration Pending"}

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
          <BrainCircuit
            size={21}
            style={{
              verticalAlign: "middle",
              marginRight: "8px"
            }}
          />
          Triage Assessment Review
        </h2>

        <p>
          Automated triage classifications must remain
          Awaiting Clinical Approval until the authorized
          supervisor completes the approval process.
          AI-generated results must not be presented as
          approved clinical decisions.
        </p>

        <button
          type="button"
          className="card-link"
          onClick={() => navigate("/ai-triage-results")}
          style={{
            border: "none",
            background: "transparent",
            cursor: "pointer",
            fontFamily: "inherit",
            marginTop: "12px"
          }}
        >
          Open AI Triage Results
          <ArrowRight size={15} />
        </button>
      </div>

      <div className="dashboard-information">
        <h2>
          <ClipboardCheck
            size={21}
            style={{
              verticalAlign: "middle",
              marginRight: "8px"
            }}
          />
          Doctor Review & Feedback
        </h2>

        <p>
          Doctor review requires an actual assessment ID.
          Feedback and feedback history currently open
          placeholder pages until their functional
          integration is completed.
        </p>
      </div>
    </DashboardLayout>
  );
}

export default DoctorDashboard;
