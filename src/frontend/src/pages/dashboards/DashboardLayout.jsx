
import { useState, useEffect } from "react";
import { useLocation, useNavigate } from "react-router-dom";

import {
  LogOut,
  Bell,
  Menu,
  X,
  LayoutDashboard
} from "lucide-react";

import "../Dashboard.css";

function DashboardLayout({
  role,
  staffName = "Staff Member",
  menuItems = [],
  children
}) {
  const [sidebarOpen, setSidebarOpen] = useState(false);

  const navigate = useNavigate();
  const location = useLocation();

  const currentMenuItem = menuItems.find(
    (item) =>
      item.path && item.path === location.pathname
  );

  const activePage = currentMenuItem
    ? currentMenuItem.name
    : "Overview";

  useEffect(() => {
    setSidebarOpen(false);
  }, [location.pathname]);

  const handleMenuClick = (item) => {
    if (item.path) {
      navigate(item.path);
    } else {
      setSidebarOpen(false);
    }
  };

  const handleLogout = () => {
    // Actual authentication logout will be handled
    // during backend/frontend integration.
    navigate("/login");
  };

  const displayName = String(
    staffName || "Staff Member"
  ).trim();

  const displayRole = String(
    role || "Staff"
  );

  return (
    <div className="dashboard-container">

      {/* SIDEBAR */}
      <aside
  id="dashboard-navigation"
  className={`dashboard-sidebar ${
    sidebarOpen ? "sidebar-open" : ""
  }`}
  aria-label={`${displayRole} navigation`}
>
        <div className="dashboard-brand">
          <h2>IntelliTriage</h2>
          <span>SMARTER TRIAGE. BETTER CARE.</span>
        </div>

        {/* STAFF PROFILE */}
        <div className="dashboard-profile">
          <div className="profile-avatar">
            {displayName.charAt(0).toUpperCase()}
          </div>

          <div>
            <h4>{displayName}</h4>
            <p>{displayRole}</p>
          </div>
        </div>

        {/* ROLE-SPECIFIC MENU */}
        <nav className="dashboard-menu">
          {menuItems.map((item) => {
            const Icon = item.icon || LayoutDashboard;

            const isActive =
              activePage === item.name;

            return (
              <button
                type="button"
                key={item.name}
                className={`dashboard-menu-item ${
                  isActive ? "active" : ""
                }`}
                onClick={() => handleMenuClick(item)}
                aria-current={
                  isActive ? "page" : undefined
                }
                disabled={!item.path && item.name !== "Overview"}
              >
                <Icon size={19} />
                <span>{item.name}</span>
              </button>
            );
          })}
        </nav>

        {/* LOGOUT */}
        <button
          type="button"
          className="dashboard-logout"
          onClick={handleLogout}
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
            type="button"
            className="sidebar-toggle"
            onClick={() =>
              setSidebarOpen((previous) => !previous)
            }
            aria-label={
              sidebarOpen
                ? "Close navigation menu"
                : "Open navigation menu"
            }
            aria-expanded={sidebarOpen}
            aria-controls="dashboard-navigation"
          >
            {sidebarOpen ? <X /> : <Menu />}
          </button>

          <div>
            <h2>{activePage}</h2>
            <p>
              Welcome to your IntelliTriage workspace
            </p>
          </div>

          <button
            type="button"
            className="notification-button"
            aria-label="Notifications"
            title="Notifications"
          >
            <Bell size={21} />
          </button>

        </header>

        {/* PAGE CONTENT */}
        <section className="dashboard-content">
          {children}
        </section>

      </main>

      {/* MOBILE SIDEBAR OVERLAY */}
      {sidebarOpen && (
        <button
          type="button"
          className="sidebar-overlay"
          aria-label="Close navigation menu"
          onClick={() => setSidebarOpen(false)}
        />
      )}

    </div>
  );
}

export default DashboardLayout;
