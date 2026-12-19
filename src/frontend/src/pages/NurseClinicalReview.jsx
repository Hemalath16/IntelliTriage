import { Navigate, useLocation } from "react-router-dom";

/**
 * Compatibility route for existing nurse-dashboard links.
 * All nurse prediction requests pass through the unified assessment page.
 * Nurses save observations there, then generate a separate research-only
 * symptom prediction. This route does not run a draft clinical evaluator.
 */
export default function NurseClinicalReview() {
  const location = useLocation();
  return (
    <Navigate
      to="/symptom-assessment"
      replace
      state={location.state || {}}
    />
  );
}
