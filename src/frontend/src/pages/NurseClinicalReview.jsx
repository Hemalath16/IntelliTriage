import { Navigate, useLocation } from "react-router-dom";

/**
 * Compatibility route for existing nurse-dashboard links.
 * All nurse prediction requests must pass through the unified assessment page
 * so the draft clinical evaluator runs before the symptom ML prediction.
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
