import { useMemo } from "react";
import { DashboardSectionContext } from "./DashboardSectionContext";

export default function DashboardSectionProvider({ navigateToSection, workflowState = null, children }) {
  const value = useMemo(() => ({ navigateToSection, workflowState }), [navigateToSection, workflowState]);
  return <DashboardSectionContext.Provider value={value}>{children}</DashboardSectionContext.Provider>;
}
