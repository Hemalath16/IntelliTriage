
import { useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  Search,
  Users,
  UserPlus,
  ShieldCheck,
  UserCheck,
  UserX
} from "lucide-react";

import "./StaffManagement.css";

function StaffManagement() {
  const navigate = useNavigate();

  const [searchTerm, setSearchTerm] = useState("");

  // Real staff records will be supplied during backend integration.
  const [staffList] = useState([]);

  const filteredStaff = staffList.filter((staff) =>
    `${staff.name || ""} ${staff.staff_code || ""} ${staff.role || ""}`
      .toLowerCase()
      .includes(searchTerm.toLowerCase())
  );

  const activeStaff = staffList.filter(
    (staff) => staff.status?.toLowerCase() === "active"
  ).length;

  const inactiveStaff = staffList.filter(
    (staff) => staff.status?.toLowerCase() === "inactive"
  ).length;

  const administrators = staffList.filter(
    (staff) => staff.role?.toLowerCase() === "admin"
  ).length;

  return (
    <div className="staff-management">

      <div className="staff-page-heading">
        <div>
          <h1>Staff Management</h1>
          <p>Manage and review IntelliTriage staff accounts.</p>
        </div>

        <button
          className="add-staff-button"
          type="button"
          onClick={() => navigate("/register")}
        >
          <UserPlus size={18} />
          Add Staff
        </button>
      </div>

      <div className="staff-summary">

        <div className="staff-summary-card">
          <Users />
          <div>
            <h3>{staffList.length}</h3>
            <p>Total Staff</p>
          </div>
        </div>

        <div className="staff-summary-card">
          <UserCheck />
          <div>
            <h3>{activeStaff}</h3>
            <p>Active Staff</p>
          </div>
        </div>

        <div className="staff-summary-card">
          <ShieldCheck />
          <div>
            <h3>{administrators}</h3>
            <p>Administrators</p>
          </div>
        </div>

        <div className="staff-summary-card">
          <UserX />
          <div>
            <h3>{inactiveStaff}</h3>
            <p>Inactive Staff</p>
          </div>
        </div>

      </div>

      <div className="staff-table-container">

        <div className="staff-table-heading">
          <div>
            <h2>Staff Directory</h2>
            <p>View registered staff information</p>
          </div>

          <div className="staff-search">
            <Search size={18} />

            <input
              type="text"
              placeholder="Search name, ID or role..."
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
            />
          </div>
        </div>

        <div className="staff-table-scroll">
          <table className="staff-table">
            <thead>
              <tr>
                <th>Staff ID</th>
                <th>Name</th>
                <th>Role</th>
                <th>Qualification</th>
                <th>Status</th>
              </tr>
            </thead>

            <tbody>
              {filteredStaff.length > 0 ? (
                filteredStaff.map((staff) => (
                  <tr key={staff.user_id || staff.staff_code}>
                    <td>{staff.staff_code || "—"}</td>
                    <td>{staff.name || "—"}</td>
                    <td>{staff.role || "—"}</td>
                    <td>{staff.qualification || "—"}</td>
                    <td>
                      <span className="staff-status">
                        {staff.status || "Unknown"}
                      </span>
                    </td>
                  </tr>
                ))
              ) : (
                <tr>
                  <td colSpan="5" className="staff-empty">
                    {searchTerm
                      ? "No matching staff found."
                      : "No staff records available yet. Staff information will appear here after backend integration."}
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>

      </div>

    </div>
  );
}

export default StaffManagement;
