
import { useState } from "react";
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
  const [searchTerm, setSearchTerm] = useState("");

  // Temporary sample data for frontend preview
  const [staffList] = useState([
    {
      id: "ITR-2026-0001",
      name: "Dr. Sample Doctor",
      role: "Doctor",
      qualification: "MBBS",
      status: "Active"
    },
    {
      id: "ITR-2026-0002",
      name: "Sample Nurse",
      role: "Nurse",
      qualification: "B.Sc Nursing",
      status: "Active"
    },
    {
      id: "ITR-2026-0003",
      name: "Sample Receptionist",
      role: "Receptionist",
      qualification: "General",
      status: "Active"
    },
    {
      id: "ITR-2026-0004",
      name: "Sample Admin",
      role: "Admin",
      qualification: "Administration",
      status: "Active"
    }
  ]);

  const filteredStaff = staffList.filter((staff) =>
    `${staff.name} ${staff.id} ${staff.role}`
      .toLowerCase()
      .includes(searchTerm.toLowerCase())
  );

  return (
    <div className="staff-management">

      <div className="staff-page-heading">
        <div>
          <h1>Staff Management</h1>
          <p>Manage and review IntelliTriage staff accounts.</p>
        </div>

        <button className="add-staff-button" type="button">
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
            <h3>{staffList.filter(s => s.status === "Active").length}</h3>
            <p>Active Staff</p>
          </div>
        </div>

        <div className="staff-summary-card">
          <ShieldCheck />
          <div>
            <h3>{staffList.filter(s => s.role === "Admin").length}</h3>
            <p>Administrators</p>
          </div>
        </div>

        <div className="staff-summary-card">
          <UserX />
          <div>
            <h3>0</h3>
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
                  <tr key={staff.id}>
                    <td>{staff.id}</td>
                    <td>{staff.name}</td>
                    <td>{staff.role}</td>
                    <td>{staff.qualification}</td>
                    <td>
                      <span className="staff-status">
                        {staff.status}
                      </span>
                    </td>
                  </tr>
                ))
              ) : (
                <tr>
                  <td colSpan="5" className="staff-empty">
                    No matching staff found.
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

