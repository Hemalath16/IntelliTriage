import unittest

from services.adult_iitt_input_service import validate_adult_iitt_input
from services.clinical_observation_contract_service import (
    build_current_observation_snapshot_from_database_rows,
)


VISIT_ID = "visit-1"
ASSESSMENT_ID = "assessment-1"


def db_row(code, status, recorded_at, value_type="BOOLEAN", value=None, assessment_id=ASSESSMENT_ID):
    row = {
        "visit_id": VISIT_ID,
        "assessment_id": assessment_id,
        "observation_code": code,
        "observation_name": code,
        "value_type": value_type,
        "status": status,
        "unit": None,
        "notes": None,
        "recorded_at": recorded_at,
        "recorded_by": "nurse-1",
        "boolean_value": None,
        "numeric_value": None,
        "text_value": None,
    }
    if value_type == "BOOLEAN":
        row["boolean_value"] = value
    elif value_type == "NUMERIC":
        row["numeric_value"] = value
    elif value_type == "TEXT":
        row["text_value"] = value
    return row


class TestStoredObservationAdapter(unittest.TestCase):
    def test_repeated_code_keeps_history_and_uses_latest_for_this_assessment(self):
        rows = [
            db_row("stridor", "NO", "2026-12-09T10:00:00+05:30", value=False),
            db_row("stridor", "YES", "2026-12-09T10:10:00+05:30", value=True),
            db_row("stridor", "NO", "2026-12-09T10:20:00+05:30", value=False, assessment_id="assessment-2"),
        ]
        result = build_current_observation_snapshot_from_database_rows(
            rows, VISIT_ID, ASSESSMENT_ID
        )
        self.assertTrue(result["is_valid"], result["errors"])
        self.assertEqual(result["history_record_count"], 2)
        self.assertEqual(result["current_observation_count"], 1)
        self.assertEqual(result["current_observations"][0]["status"], "YES")
        self.assertTrue(result["current_observations"][0]["value"])

    def test_conflicting_equal_latest_timestamp_is_not_selected(self):
        timestamp = "2026-12-09T10:10:00+05:30"
        rows = [
            db_row("stridor", "YES", timestamp, value=True),
            db_row("stridor", "NO", timestamp, value=False),
        ]
        result = build_current_observation_snapshot_from_database_rows(
            rows, VISIT_ID, ASSESSMENT_ID
        )
        self.assertTrue(result["is_valid"], result["errors"])
        self.assertEqual(result["current_observations"], [])
        self.assertEqual(len(result["conflicting_observations"]), 1)

    def test_timezone_naive_timestamp_is_rejected(self):
        rows = [
            db_row("stridor", "YES", "2026-12-09T10:10:00", value=True),
        ]
        result = build_current_observation_snapshot_from_database_rows(
            rows, VISIT_ID, ASSESSMENT_ID
        )
        self.assertFalse(result["is_valid"])

    def test_unknown_value_type_is_rejected(self):
        rows = [
            db_row("stridor", "YES", "2026-12-09T10:10:00+05:30", value_type="OBJECT"),
        ]
        result = build_current_observation_snapshot_from_database_rows(
            rows, VISIT_ID, ASSESSMENT_ID
        )
        self.assertFalse(result["is_valid"])

    def test_empty_observation_history_is_valid_and_empty(self):
        result = build_current_observation_snapshot_from_database_rows(
            [], VISIT_ID, ASSESSMENT_ID
        )
        self.assertTrue(result["is_valid"], result["errors"])
        self.assertEqual(result["current_observations"], [])


class TestPregnancyStatusContract(unittest.TestCase):
    def test_member2_not_assessed_status_is_accepted_by_member3_input_validator(self):
        result = validate_adult_iitt_input(
            {
                "age": 30,
                "pregnancy_status": "NOT_ASSESSED",
                "pregnancy_evidence_source": "UNKNOWN",
            },
            [{"symptom_name": "test complaint"}],
            {
                "heart_rate": 80,
                "respiratory_rate": 18,
                "temperature": 37.0,
                "oxygen_saturation": 98,
                "avpu": "A",
            },
            [],
        )
        self.assertTrue(result["is_valid"], result["errors"])


if __name__ == "__main__":
    unittest.main()
