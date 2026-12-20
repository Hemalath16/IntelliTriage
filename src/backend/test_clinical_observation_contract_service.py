from services.adult_iitt_rules_service import evaluate_adult_iitt_rules
from services.clinical_observation_contract_service import (
    build_current_observation_snapshot_from_database_rows,
)


PATIENT_ID = "11111111-1111-4111-8111-111111111111"
VISIT_ID = "22222222-2222-4222-8222-222222222222"
ASSESSMENT_ID = "33333333-3333-4333-8333-333333333333"
OTHER_ASSESSMENT_ID = "44444444-4444-4444-8444-444444444444"
RECORDED_AT = "2026-12-20T10:00:00+00:00"


def database_row(code, status, *, value_type="BOOLEAN", value=None, assessment_id=ASSESSMENT_ID):
    return {
        "patient_id": PATIENT_ID,
        "visit_id": VISIT_ID,
        "assessment_id": assessment_id,
        "observation_code": code,
        "observation_name": code.replace("_", " ").title(),
        "value_type": value_type,
        "status": status,
        "boolean_value": value if value_type == "BOOLEAN" else None,
        "numeric_value": value if value_type == "NUMERIC" else None,
        "text_value": value if value_type == "TEXT" else None,
        "unit": "seconds" if code == "capillary_refill_time" else None,
        "recorded_at": RECORDED_AT,
        "recorded_by": "staff-user",
    }


def test_saved_observation_status_and_values_are_mapped_for_exact_session():
    rows = [
        database_row("weak_fast_pulse", "YES", value=True),
        database_row("stridor", "NO", value=False),
        database_row("wheezing", "UNKNOWN"),
        database_row("respiratory_distress", "NOT_ASSESSED"),
        database_row("capillary_refill_time", "YES", value_type="NUMERIC", value=4),
        database_row("unresponsive", "YES", value=True, assessment_id=OTHER_ASSESSMENT_ID),
    ]

    snapshot = build_current_observation_snapshot_from_database_rows(
        rows, VISIT_ID, ASSESSMENT_ID
    )

    assert snapshot["is_valid"] is True
    current = {row["observation_name"]: row for row in snapshot["current_observations"]}
    assert current["weak_fast_pulse"]["status"] == "YES"
    assert current["stridor"]["status"] == "NO"
    assert current["stridor"]["value"] is False
    assert current["wheezing"]["status"] == "UNKNOWN"
    assert current["respiratory_distress"]["status"] == "NOT_ASSESSED"
    assert current["capillary_refill_time"]["value"] == 4
    assert "unresponsive" not in current

    result = evaluate_adult_iitt_rules(
        snapshot["current_observations"],
        patient={"age": 30, "pregnancy_status": "NOT_PREGNANT"},
        symptoms=[{"symptom_name": "Fever"}],
        vital_signs={
            "heart_rate": 100,
            "respiratory_rate": 20,
            "temperature": 38.5,
            "oxygen_saturation": 98,
            "systolic_bp": 120,
            "diastolic_bp": 85,
            "avpu": "A",
        },
    )
    matched_ids = {item["rule_id"] for item in result["candidate_matches"]}
    assert "RED-CIR-001" in matched_ids
    assert "RED-CIR-003" in matched_ids
    assert result["unassessed_observations"] == ["respiratory_distress", "wheezing"]

