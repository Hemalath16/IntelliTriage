import DashboardLayout from "./DashboardLayout";
import { ADMIN_MENU } from "./adminNavigation";

export default function AdminPageLayout({ children, staffName, active = true }) {
  if (!active) return children;

  return (
    <DashboardLayout role="Administrator" staffName={staffName} menuItems={ADMIN_MENU}>
      {children}
    </DashboardLayout>
  );
}
