
import { useNavigate } from "react-router-dom";

import {
  Users,
  Activity,
  ClipboardList,
  HeartPulse,
  Stethoscope,
  FileText,
  ArrowRight,
  ShieldCheck,
  CalendarPlus,
  Search,
  ClipboardCheck,
  Baby,
  History
} from "lucide-react";

import DashboardLayout from "./DashboardLayout";

function NurseDashboard({ staffName = "Nurse" }) {
  const navigate = useNavigate();

  const menuItems = [
    { name: "Overview", icon: Activity },
    {
      name: "Patient List & Search",
      icon: Users,
      path: "/registered-patients"
    },
    {
      name: "Create Patient Visit",
      icon: CalendarPlus,
      path: "/create-visit"
    },
    {
      name: "Vital Signs & AVPU",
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
      icon: FileText,
      path: "/medical-history"
    },
    {
      name: "Assessment History",
      icon: ClipboardList,
      path: "/assessment-history"
    }
  ];

  const nurseCards = [
    {
      title: "Patient List & Search",
      description:
        "Find registered patients and access their available details.",
      icon: Users,
      path: "/registered-patients",
      available: true
    },
    {
      title: "Create Patient Visit",
      description:
        "Create a new visit for an existing registered patient.",
      icon: CalendarPlus,
      path: "/create-visit",
      available: true
    },
    {
      title: "Patient Visit Records",
      description:
        "Access patient records and available visit information.",
      icon: History,
      path: "/registered-patients",
      available: true
    },
    {
      title: "Vital Signs & AVPU",
      description:
        "Record and review temperature, pulse, respiration, blood pressure, oxygen saturation and AVPU.",
      icon: HeartPulse,
      path: "/vital-signs",
      available: true
    },
    {
      title: "Symptom Assessment",
      description:
        "Access the patient symptom assessment workspace.",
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
      icon: FileText,
      path: "/medical-history",
      available: true
    },
    {
      title: "Assessment History",
      description:
        "Review previously recorded assessment information.",
      icon: ClipboardList,
      path: "/assessment-history",
      available: true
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
            Manage patient records, create visits, record
            vital signs and access nursing assessment
            information.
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
          records, create visits, record vital signs and
          review assessment information. Patient UUIDs
          and visit UUIDs must be retained for clinical
          backend requests.
        </p>
      </div>

      <div className="dashboard-information">
        <h2>
          <Search
            size={21}
            style={{
              verticalAlign: "middle",
              marginRight: "8px"
            }}
          />
          Patient Records
        </h2>

        <p>
          Use the patient list to search for registered
          patients. Display the patient code in the
          interface while retaining the actual patient
          UUID internally for API requests.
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
