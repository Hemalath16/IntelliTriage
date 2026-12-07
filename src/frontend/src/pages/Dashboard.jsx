
import { useState } from "react";
import { useNavigate } from "react-router-dom";

import {
  LayoutDashboard,
  Users,
  UserPlus,
  ClipboardList,
  Activity,
  Settings,
  LogOut,
  Bell,
  Menu,
  X,
  ArrowRight,
  Stethoscope,
  BrainCircuit
} from "lucide-react";

import "./Dashboard.css";

function Dashboard({ role = "Receptionist", staffName = "Staff Member" }) {
  const [activePage, setActivePage] = useState("Overview");
  const [sidebarOpen, setSidebarOpen] = useState(false);

  const navigate = useNavigate();

  // Normalize backend role values.
  const normalizedRole = String(role).toLowerCase();

  const roleNames = {
    admin: "Admin",
    doctor: "Doctor",
    nurse: "Nurse",
    receptionist: "Receptionist"
  };

  const currentRole = roleNames[normalizedRole] || "Receptionist";

  // Role-specific sidebar menus.
  const roleMenus = {
    Admin: [
      { name: "Overview", icon: LayoutDashboard },
      { name: "Staff Management", icon: Users },
      { name: "Registered Patients", icon: ClipboardList },
      { name: "Manage Roles", icon: Settings },
      { name: "Activity", icon: Activity },
      { name: "Settings", icon: Settings }
    ],

    Receptionist: [
      { name: "Overview", icon: LayoutDashboard },
      { name: "Registered Patients", icon: Users },
      { name: "Register Patient", icon: UserPlus }
    ],

    Nurse: [
      { name: "Overview", icon: LayoutDashboard },
      { name: "Patients", icon: Users },
      { name: "Symptom Assessment", icon: Stethoscope },
      { name: "Assessment History", icon: ClipboardList },
      { name: "Vital Signs", icon: Activity },
      { name: "Medical History", icon: ClipboardList }
    ],

    Doctor: [
      { name: "Overview", icon: LayoutDashboard },
      { name: "Patients", icon: Users },
      { name: "Symptom Assessment", icon: Stethoscope },
      { name: "Assessment History", icon: ClipboardList },
      { name: "AI Triage Results", icon: BrainCircuit },
      { name: "Clinical Approval", icon: ClipboardList }
    ]
  };

  const menuItems = roleMenus[currentRole];

  // Role-specific dashboard cards.
  const dashboardCards = {
    Admin: [
      {
        title: "Staff Management",
        description: "Manage staff accounts and staff information",
        icon: Users,
        action: "/staff-management"
      },
      {
        title: "Registered Patients",
        description: "View registered patient records",
        icon: ClipboardList,
        action: "/registered-patients"
      },
      {
        title: "Manage Roles",
        description: "Manage staff roles and access permissions",
        icon: Settings,
        action: "/manage-roles"
      },
      {
        title: "System Activity",
        description: "Review system activities",
        icon: Activity,
        page: "Activity"
      }
    ],

    Receptionist: [
      {
        title: "Registered Patients",
        description: "View registered patient information",
        icon: Users,
        action: "/registered-patients"
      },
      {
        title: "Register Patient",
        description: "Open the patient registration page",
        icon: UserPlus,
        action: "/patient-registration"
      }
    ],

    Nurse: [
      {
        title: "Patient Records",
        description: "Access registered patient information",
        icon: Users,
        action: "/registered-patients"
      },
      {
        title: "Symptom Assessment",
        description: "Record patient symptoms and clinical information",
        icon: Stethoscope,
        action: "/symptom-assessment"
      },
      {
        title: "Assessment History",
        description: "View previously recorded assessments",
        icon: ClipboardList,
        action: "/assessment-history"
      },
      {
        title: "Vital Signs",
        description: "Access the patient vital signs workspace",
        icon: Activity,
        action: "/vital-signs"
      },
      {
        title: "Medical History",
        description: "Access patient medical history",
        icon: ClipboardList,
        action: "/medical-history"
      }
    ],

    Doctor: [
      {
        title: "Patient Records",
        description: "Access registered patient information",
        icon: Users,
        action: "/registered-patients"
      },
      {
        title: "Symptom Assessment",
        description: "Review patient symptoms and clinical information",
        icon: Stethoscope,
        action: "/symptom-assessment"
      },
      {
        title: "Assessment History",
        description: "View previously recorded assessments",
        icon: ClipboardList,
        action: "/assessment-history"
      },
      {
        title: "AI Triage Results",
        description: "Review saved assessments and triage results",
        icon: BrainCircuit,
        action: "/ai-triage-results"
      },
      {
        title: "Clinical Approval",
        description: "Access the clinical approval workspace",
        icon: ClipboardList,
        page: "Clinical Approval"
      }
    ]
  };

  const cards = dashboardCards[currentRole];

  // Sidebar navigation.
  const handleMenuClick = (pageName) => {
    setActivePage(pageName);
    setSidebarOpen(false);

    const routes = {
      "Staff Management": "/staff-management",
      "Registered Patients": "/registered-patients",
      "Patients": "/registered-patients",
      "Register Patient": "/patient-registration",
      "Symptom Assessment": "/symptom-assessment",
      "Assessment History": "/assessment-history",
      "AI Triage Results": "/ai-triage-results",
      "Vital Signs": "/vital-signs",
      "Medical History": "/medical-history",
      "Manage Roles": "/manage-roles"
    };

    if (routes[pageName]) {
      navigate(routes[pageName]);
    }
  };

  // Dashboard card navigation.
  const handleCardClick = (card) => {
    if (card.action) {
      navigate(card.action);
    } else if (card.page) {
      setActivePage(card.page);
    }
  };

  // Keyboard accessibility for dashboard cards.
  const handleCardKeyDown = (event, card) => {
    if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      handleCardClick(card);
    }
  };

  const welcomeMessages = {
    Admin:
      "Manage staff accounts, oversee system activities and maintain the IntelliTriage workspace administration.",

    Receptionist:
      "Manage patient registration and access registered patient information.",

    Nurse:
      "Manage patient information, record clinical details and access nursing activities.",

    Doctor:
      "Review patient information, assessments and AI triage results in your clinical workspace."
  };

  return (
    <div className="dashboard-container">

      {/* SIDEBAR */}
      <aside
        className={`dashboard-sidebar ${
          sidebarOpen ? "sidebar-open" : ""
        }`}
      >

        <div className="dashboard-brand">
          <h2>IntelliTriage</h2>
          <span>SMARTER TRIAGE. BETTER CARE.</span>
        </div>

        {/* STAFF PROFILE */}
        <div className="dashboard-profile">
          <div className="profile-avatar">
            {staffName.charAt(0).toUpperCase()}
          </div>

          <div>
            <h4>{staffName}</h4>
            <p>{currentRole}</p>
          </div>
        </div>

        {/* ROLE-SPECIFIC NAVIGATION */}
        <nav className="dashboard-menu">
          {menuItems.map((item) => {
            const Icon = item.icon;

            return (
              <button
                key={item.name}
                className={`dashboard-menu-item ${
                  activePage === item.name ? "active" : ""
                }`}
                onClick={() => handleMenuClick(item.name)}
              >
                <Icon size={19} />
                <span>{item.name}</span>
              </button>
            );
          })}
        </nav>

        {/* LOGOUT */}
        <button
          className="dashboard-logout"
          onClick={() => navigate("/login")}
        >
          <LogOut size={19} />
          <span>Logout</span>
        </button>

      </aside>

      {/* MAIN CONTENT */}
      <main className="dashboard-main">

        {/* HEADER */}
        <header className="dashboard-header">

          <button
            className="sidebar-toggle"
            onClick={() => setSidebarOpen(!sidebarOpen)}
            aria-label="Toggle sidebar"
          >
            {sidebarOpen ? <X /> : <Menu />}
          </button>

          <div>
            <h2>{activePage}</h2>
            <p>Welcome to your IntelliTriage workspace</p>
          </div>

          <button
            className="notification-button"
            aria-label="Notifications"
          >
            <Bell size={21} />
          </button>

        </header>

        {/* DASHBOARD CONTENT */}
        <section className="dashboard-content">

          {/* WELCOME SECTION */}
          <div className="dashboard-welcome">
            <div>
              <h1>
                {currentRole === "Admin"
                  ? `Welcome back, Administrator ${staffName}!`
                  : `Welcome back, ${staffName}!`}
              </h1>

              <p>{welcomeMessages[currentRole]}</p>
            </div>
          </div>

          {/* ROLE-SPECIFIC DASHBOARD CARDS */}
          <div className="dashboard-stats">

            {cards.map((card) => {
              const Icon = card.icon;
              const isClickable = Boolean(card.action || card.page);

              return (
                <div
                  className={`stat-card ${
                    isClickable ? "clickable-card" : ""
                  }`}
                  key={card.title}
                  onClick={
                    isClickable
                      ? () => handleCardClick(card)
                      : undefined
                  }
                  onKeyDown={
                    isClickable
                      ? (event) => handleCardKeyDown(event, card)
                      : undefined
                  }
                  role={isClickable ? "button" : undefined}
                  tabIndex={isClickable ? 0 : undefined}
                  aria-label={
                    isClickable
                      ? `Open ${card.title}`
                      : undefined
                  }
                >

                  <div className="stat-icon">
                    <Icon />
                  </div>

                  <h3>{card.title}</h3>

                  <p>{card.description}</p>

                  {isClickable && (
                    <span className="card-link">
                      {card.action ? "Open Section" : "View Section"}
                      <ArrowRight size={16} />
                    </span>
                  )}

                </div>
              );
            })}

          </div>

          {/* INFORMATION SECTION */}
          <div className="dashboard-information">
            <h2>{activePage}</h2>

            <p>
              {activePage === "Overview"
                ? `This is the ${currentRole} dashboard. Available options are displayed according to your assigned staff role.`
                : `${activePage} workspace. This section will be connected to the corresponding module during project integration.`}
            </p>
          </div>

        </section>
      </main>
    </div>
  );
}

export default Dashboard;
