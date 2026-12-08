
import { useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  ShieldCheck,
  UserRound,
  Stethoscope,
  ClipboardList,
  Search,
  ArrowLeft,
  Info
} from "lucide-react";

import "./ManageRoles.css";

function ManageRoles() {
  const navigate = useNavigate();
  const [searchTerm, setSearchTerm] = useState("");

  const roles = [
    {
      name: "Administrator",
      key: "admin",
      description: "Manages staff accounts, roles and system administration.",
      icon: ShieldCheck,
      access: ["Staff Management", "Manage Roles", "Registered Patients", "System Activity"]
    },
    {
      name: "Doctor",
      key: "doctor",
      description: "Reviews patient assessments and clinical triage results.",
      icon: Stethoscope,
      access: ["Patients", "Symptom Assessment", "Assessment History", "AI Triage Results", "Clinical Approval"]
    },
    {
      name: "Nurse",
      key: "nurse",
      description: "Records patient symptoms, vital signs and medical history.",
      icon: ClipboardList,
      access: ["Patients", "Symptom Assessment", "Assessment History", "Vital Signs", "Medical History"]
    },
    {
      name: "Receptionist",
      key: "receptionist",
      description: "Registers patients and views registered patient records.",
      icon: UserRound,
      access: ["Register Patient", "Registered Patients"]
    }
  ];

  const filteredRoles = roles.filter((role) =>
    `${role.name} ${role.key} ${role.description}`
      .toLowerCase()
      .includes(searchTerm.toLowerCase())
  );

  return (
    <div className="manage-roles-page">
      <div className="manage-roles-header">
        <button
          type="button"
          className="manage-roles-back"
          onClick={() => navigate("/dashboard")}
        >
          <ArrowLeft size={18} />
          Back to Dashboard
        </button>

        <div className="manage-roles-heading">
          <div>
            <h1>Manage Roles</h1>
            <p>Review IntelliTriage staff roles and their dashboard access.</p>
          </div>
          <div className="manage-roles-heading-icon">
            <ShieldCheck size={30} />
          </div>
        </div>
      </div>

      <div className="manage-roles-notice">
        <Info size={20} />
        <p>
          This page displays the current role and access overview.
          Actual role changes and permission enforcement require
          authenticated backend support.
        </p>
      </div>

      <div className="manage-roles-toolbar">
        <div>
          <h2>System Roles</h2>
          <p>{roles.length} configured role categories</p>
        </div>

        <div className="manage-roles-search">
          <Search size={18} />
          <input
            type="text"
            placeholder="Search roles..."
            value={searchTerm}
            onChange={(event) => setSearchTerm(event.target.value)}
          />
        </div>
      </div>

      <div className="manage-roles-grid">
        {filteredRoles.length > 0 ? (
          filteredRoles.map((role) => {
            const RoleIcon = role.icon;

            return (
              <div className="manage-role-card" key={role.key}>
                <div className="manage-role-card-header">
                  <div className="manage-role-icon">
                    <RoleIcon size={23} />
                  </div>
                  <span className="manage-role-key">{role.key}</span>
                </div>

                <h3>{role.name}</h3>
                <p className="manage-role-description">
                  {role.description}
                </p>

                <div className="manage-role-access">
                  <h4>Dashboard Access Overview</h4>
                  <ul>
                    {role.access.map((item) => (
                      <li key={item}>{item}</li>
                    ))}
                  </ul>
                </div>
              </div>
            );
          })
        ) : (
          <div className="manage-roles-empty">
            No matching roles found.
          </div>
        )}
      </div>
    </div>
  );
}

export default ManageRoles;
