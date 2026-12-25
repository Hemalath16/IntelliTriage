import {
  Activity,
  ClipboardList,
  Clock3,
  ShieldCheck,
  Stethoscope,
  Users,
} from "lucide-react";

export const ADMIN_MENU = [
  { name: "Overview", icon: Activity, path: "/dashboard" },
  { name: "Staff Management", icon: Users, path: "/staff-management" },
  { name: "Registered Patients", icon: ClipboardList, path: "/registered-patients" },
  { name: "Disease Management", icon: Stethoscope, path: "/admin/disease-management" },
  { name: "Academic Demo Mapping", icon: Stethoscope, path: "/admin/academic-demo-mappings" },
  { name: "Manage Roles", icon: ShieldCheck, path: "/manage-roles" },
  { name: "System Activity", icon: Clock3, path: "/admin/activity" },
];
