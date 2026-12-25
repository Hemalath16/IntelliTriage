import { createContext, useCallback, useContext } from "react";
import { useNavigate } from "react-router-dom";

export const DashboardSectionContext = createContext(null);

export function useDashboardNavigate() {
  const routeNavigate = useNavigate();
  const context = useContext(DashboardSectionContext);
  return useCallback((path, options) => {
    if (context?.navigateToSection) context.navigateToSection(path, options);
    else routeNavigate(path, options);
  }, [context, routeNavigate]);
}

export function useDashboardWorkflowState() {
  return useContext(DashboardSectionContext)?.workflowState || null;
}
