"""Academic provisional category adapter for the documented Adult IITT draft.

This output is not an approved clinical classification and must not be used
for standalone decision-making. It never enables the final classification gate.
"""
from datetime import datetime, timezone
import math

from services.adult_iitt_rules_service import (
    RED_OBSERVATION_RULES, YELLOW_OBSERVATION_RULES,
    COMBINED_DISABILITY_OBSERVATIONS, PREGNANCY_RED_RULES,
    RULESET_VERSION, WHO_ADULT_POSTER_URL,
)


DISCLAIMER = (
    "Academic demonstration – provisional WHO IITT rule-based result. "
    "Clinical supervisor approval pending. Not authorised for standalone clinical decision-making."
)


def build_provisional_result(draft_review, patient, vital_signs):
    """Derive a provisional category from existing documented draft matches."""
    now = datetime.now(timezone.utc).isoformat()
    review = draft_review if isinstance(draft_review, dict) else {}
    candidate_rows = review.get("candidate_matches") or []
    red = [row for row in candidate_rows if row.get("source_category") == "RED"]
    yellow = [row for row in candidate_rows if row.get("source_category") == "YELLOW"]
    high_risk = review.get("high_risk_vital_signs") or []
    unresolved = list(review.get("unresolved_criteria") or []) + list(review.get("unresolved_context") or [])
    observation_rows = review.get("observations") or []
    observed = {row.get("observation_name"): row.get("status") for row in observation_rows}
    if "capillary_refill" in observed and "capillary_refill_time" not in observed:
        observed["capillary_refill_time"] = observed["capillary_refill"]
    required_red = (
        set(RED_OBSERVATION_RULES)
        | set(COMBINED_DISABILITY_OBSERVATIONS)
        | {"capillary_refill_time"}
    )
    required_yellow = set(YELLOW_OBSERVATION_RULES)
    patient = patient if isinstance(patient, dict) else {}
    age_value = patient.get("age")
    try:
        age = float(age_value) if age_value is not None else None
    except (TypeError, ValueError, OverflowError):
        age = None
    pregnancy_status = str(patient.get("pregnancy_status") or "").strip().upper()
    pregnant = pregnancy_status == "PREGNANT"
    if pregnant:
        required_red |= set(PREGNANCY_RED_RULES)
    else:
        # This YELLOW criterion applies only to a pregnant patient.
        required_yellow.discard("pregnancy_referred_for_complications")
    if age is not None and age > 50:
        required_red |= {"acute_chest_pain", "acute_abdominal_pain"}
    missing_red = sorted(name for name in required_red if observed.get(name) not in {"YES", "NO"})
    missing_yellow = sorted(name for name in required_yellow if observed.get(name) not in {"YES", "NO"})
    missing_context = [
        str(item) for item in (review.get("missing_information") or [])
        if isinstance(item, str) and item.strip()
    ]
    missing_context.extend(
        str(item) for item in (review.get("validation_errors") or [])
        if isinstance(item, str) and item.strip()
    )
    age_is_adult_iitt_eligible = (
        age is not None
        and math.isfinite(age)
        and age.is_integer()
        and age >= 12
    )
    if not age_is_adult_iitt_eligible:
        missing_context.append("age")
    if pregnancy_status not in {"PREGNANT", "NOT_PREGNANT", "NOT_APPLICABLE"}:
        missing_context.append("pregnancy_status")
    vital_signs = vital_signs if isinstance(vital_signs, dict) else {}
    for field in ("heart_rate", "respiratory_rate", "temperature", "oxygen_saturation"):
        value = vital_signs.get(field)
        try:
            is_valid_number = value is not None and not isinstance(value, bool) and math.isfinite(float(value))
        except (TypeError, ValueError, OverflowError):
            is_valid_number = False
        if not is_valid_number:
            missing_context.append(field)
    avpu = str(vital_signs.get("avpu") or "").strip().upper()
    if avpu not in {"A", "V", "P", "U"}:
        missing_context.append("avpu")
    if pregnant:
        for field in ("systolic_bp", "diastolic_bp"):
            value = vital_signs.get(field)
            try:
                is_valid_number = value is not None and not isinstance(value, bool) and math.isfinite(float(value))
            except (TypeError, ValueError, OverflowError):
                is_valid_number = False
            if not is_valid_number:
                missing_context.append(field)
    status = review.get("evaluation_status")
    category = "REVIEW_REQUIRED"
    reason = "Required criteria or assessment context are incomplete or require clinician review."

    # A valid recorded RED criterion has precedence over unrelated missing
    # assessment fields. Preserve the RED as provisional while retaining the
    # completeness issues for review.
    if red and age_is_adult_iitt_eligible:
        category = "RED"
        reason = "One or more documented RED candidate criteria matched; other assessment information may remain incomplete."
    elif red:
        reason = "A RED candidate matched, but the patient's eligibility for the adult protocol cannot be established from the recorded age."
    elif status == "incomplete" or review.get("validation_errors"):
        reason = "Assessment inputs are incomplete or invalid; no category can be determined."
    elif unresolved or high_risk:
        reason = "High-risk findings or unresolved criteria require supervising clinician review."
    elif missing_red or missing_context:
        reason = "RED criteria have not all been assessed; escalation cannot be excluded."
    elif yellow:
        category = "YELLOW"
        reason = "A documented YELLOW criterion matched and no RED candidate was identified."
    elif missing_yellow:
        reason = "YELLOW criteria have not all been assessed; routine status cannot be established."
    elif pregnancy_status not in {"PREGNANT", "NOT_PREGNANT", "NOT_APPLICABLE"}:
        reason = "Pregnancy status is unresolved; GREEN eligibility cannot be established."
    else:
        category = "GREEN"
        reason = "Documented RED and YELLOW criteria were assessed absent and no high-risk findings were identified."

    urgency = {"RED": "Emergency", "YELLOW": "Urgent", "GREEN": "Routine"}.get(category)
    return {
        "category": category,
        "urgency_description": urgency,
        "matched_rule_ids": [row.get("rule_id") for row in red + yellow],
        "matched_criteria": red + yellow,
        "supporting_observations": [row for row in observation_rows if row.get("status") == "YES"],
        "missing_observations": sorted(set(missing_red + missing_yellow)),
        "missing_required_context": sorted(set(missing_context)),
        "unresolved_required_criteria": sorted(set(missing_red + missing_yellow)),
        "high_risk_findings": high_risk,
        "protocol_name": "WHO Interagency Integrated Triage Tool – Adult",
        "protocol_version": review.get("ruleset_version") or RULESET_VERSION,
        "protocol_source": review.get("source") or WHO_ADULT_POSTER_URL,
        "evaluation_status": "provisional" if category != "REVIEW_REQUIRED" else "review_required",
        "classification_status": "PROVISIONAL",
        "clinical_approval_status": "PENDING",
        "classification_enabled": False,
        "requires_clinician_review": True,
        "evaluated_at": now,
        "reason": reason,
        "disclaimer": DISCLAIMER,
    }
