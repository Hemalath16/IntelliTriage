
import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";

import {
  UserPlus,
  Users,
  Activity,
  ArrowRight,
  ClipboardList,
  ShieldCheck,
  RefreshCw,
  AlertCircle
} from "lucide-react";

import DashboardLayout from "./DashboardLayout";
import { apiRequest } from "../../services/api";

function ReceptionistDashboard({
  staffName = "Receptionist"
}) {
  const navigate = useNavigate();

  const [patientCount, setPatientCount] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const menuItems = [
    {
      name: "Overview",
      icon: Activity
    },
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

  // Load patient count from the existing backend endpoint.
  const loadDashboardData = useCallback(async () => {
    const accessToken = sessionStorage.getItem(
      "intellitriage_access_token"
    );

    if (!accessToken) {
      navigate("/login", { replace: true });
      return;
    }

    setLoading(true);
    setError("");

    try {
      const response = await apiRequest(
        "/api/nurse/patients",
        {
          method: "GET",
          accessToken
        }
      );

      if (!Array.isArray(response?.patients)) {
        throw new Error(
          "The backend did not return the expected patient list."
        );
      }

      setPatientCount(response.patients.length);

    } catch (err) {
      console.error(
        "RECEPTIONIST DASHBOARD ERROR:",
        err
      );

      setError(
        err.message || "Unable to load patient statistics."
      );

      if (err.status === 401) {
        sessionStorage.removeItem(
          "intellitriage_access_token"
        );

        sessionStorage.removeItem(
          "intellitriage_refresh_token"
        );

        sessionStorage.removeItem(
          "intellitriage_staff"
        );

        navigate("/login", { replace: true });
      }

    } finally {
      setLoading(false);
    }
  }, [navigate]);

  useEffect(() => {
    const loadTimer = window.setTimeout(() => {
      loadDashboardData();
    }, 0);

    return () => window.clearTimeout(loadTimer);
  }, [loadDashboardData]);

  // Only two main actions. No duplicate registration card.
  const actionCards = [
    {
      title: "Register New Patient",
      description:
        "Register a new patient and generate a unique patient code.",
      icon: UserPlus,
      path: "/patient-registration"
    },
    {
      title: "Registered Patients",
      description:
        "Search and view existing patient registration records.",
      icon: Users,
      path: "/registered-patients"
    }
  ];

  const cardButtonStyle = {
    fontFamily: "inherit",
    textAlign: "left",
    width: "100%",
    cursor: "pointer",
    border: "none",
    color: "inherit",
    background: "white",
    appearance: "none"
  };

  return (
    <DashboardLayout
      role="Receptionist"
      staffName={staffName}
      menuItems={menuItems}
    >

      {/* WELCOME */}
      <div className="dashboard-welcome">
        <div>
          <h1>Welcome back, {staffName}!</h1>

          <p>
            Manage patient registrations and access
            patient information through the
            IntelliTriage reception workspace.
          </p>
        </div>
      </div>

      {/* TOTAL PATIENTS - CLICKABLE */}
      <div className="dashboard-stats">

        <button
          type="button"
          className="stat-card clickable-card"
          style={cardButtonStyle}
          onClick={() =>
            navigate("/registered-patients")
          }
          aria-label="View all registered patients"
        >
          <div className="stat-icon">
            <Users />
          </div>

          <h3>Total Registered Patients</h3>

          <p>
            {loading
              ? "Loading..."
              : error
                ? "--"
                : patientCount}
          </p>

          <span className="card-link">
            View Patient Records
            <ArrowRight size={15} />
          </span>
        </button>

      </div>

      {/* ERROR AND RETRY */}
      {error && (
        <div
          className="dashboard-information"
          role="alert"
        >
          <h2>
            <AlertCircle size={20} />
            Unable to load patient count
          </h2>

          <p>{error}</p>

          <button
            type="button"
            onClick={loadDashboardData}
            disabled={loading}
          >
            <RefreshCw size={16} />
            Retry
          </button>
        </div>
      )}

      {/* TWO MAIN ACTION CARDS */}
      <div className="dashboard-stats">

        {actionCards.map((card) => {
          const Icon = card.icon;

          return (
            <button
              type="button"
              className="stat-card clickable-card"
              style={cardButtonStyle}
              key={card.title}
              onClick={() => navigate(card.path)}
            >
              <div className="stat-icon">
                <Icon />
              </div>

              <h3>{card.title}</h3>

              <p>{card.description}</p>

              <span className="card-link">
                Open Section
                <ArrowRight size={15} />
              </span>
            </button>
          );
        })}

      </div>

      {/* RECEPTION WORKSPACE */}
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
          Register new patients, verify their basic
          information and retrieve existing patient
          records. Patient codes are generated by
          the backend after successful registration.
        </p>
      </div>

      {/* PRIVACY */}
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
          Handle patient information responsibly.
          Follow your organisation's approved privacy
          and data-handling procedures.
        </p>
      </div>

    </DashboardLayout>
  );
}

export default ReceptionistDashboard;
