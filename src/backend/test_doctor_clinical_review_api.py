import unittest
from types import SimpleNamespace
from unittest.mock import patch

from flask import Flask

from routes import doctor_clinical_review


ASSIGNMENT_ID = "20000000-0000-0000-0000-000000000001"
PATIENT_ID = "20000000-0000-0000-0000-000000000002"
VISIT_ID = "20000000-0000-0000-0000-000000000003"
SESSION_ID = "20000000-0000-0000-0000-000000000004"
DOCTOR_ID = "20000000-0000-0000-0000-000000000005"


class PermissionDeniedQuery:
    def __init__(self, database, table):
        self.database = database
        self.table = table
        self.filters = []
        self.single = False

    def select(self, *_args, **_kwargs):
        return self

    def eq(self, field, value):
        self.filters.append((field, value))
        return self

    def order(self, *_args, **_kwargs):
        return self

    def limit(self, *_args, **_kwargs):
        return self

    def maybe_single(self):
        self.single = True
        return self

    def execute(self):
        if self.table == "doctor_feedback_history" and not self.database.get("_allow_feedback_history"):
            raise PermissionError("permission denied for table doctor_feedback_history")
        rows = self.database.get(self.table, [])
        for field, value in self.filters:
            rows = [row for row in rows if row.get(field) == value]
        if self.table == "triage_assessments" and self.single and not rows:
            # Reproduce the installed Supabase client's maybe_single() behavior
            # observed against the live database: no row yields None, so a
            # subsequent `.data` access raises the reported AttributeError.
            return None
        return SimpleNamespace(data=(rows[0] if rows else None) if self.single else rows)


class FakeDatabase:
    def __init__(self):
        self.rows = {
            "doctor_assignments": [{
                "id": ASSIGNMENT_ID,
                "patient_id": PATIENT_ID,
                "visit_id": VISIT_ID,
                "assessment_id": SESSION_ID,
                "assessment_session_id": SESSION_ID,
                "prediction_result_id": "20000000-0000-0000-0000-000000000006",
                "doctor_user_id": DOCTOR_ID,
                "assignment_status": "ACCEPTED",
            }],
            "patients": [{"id": PATIENT_ID, "patient_code": "TEST-1", "first_name": "Test", "last_name": "Patient"}],
            "visits": [{"id": VISIT_ID, "patient_id": PATIENT_ID, "chief_complaint": "Cough"}],
            "disease_prediction_demo_results": [{
                "id": "20000000-0000-0000-0000-000000000006",
                "patient_id": PATIENT_ID,
                "visit_id": VISIT_ID,
                "prediction_output": {"label": "Bronchial Asthma"},
            }],
            "patient_symptoms": [{"symptom_name": "cough", "visit_id": VISIT_ID}],
            "vital_signs": [{"id": "vital-1", "visit_id": VISIT_ID, "recorded_at": "2026-12-19T00:00:00Z"}],
            "clinical_observations": [{"observation_id": "obs-1", "visit_id": VISIT_ID, "assessment_id": SESSION_ID, "status": "PRESENT"}],
            "triage_assessments": [],
            "medical_history": [],
            "staff_profiles": [{"user_id": DOCTOR_ID, "role": "doctor", "full_name": "Test Doctor"}],
        }

    def table(self, name):
        return PermissionDeniedQuery(self.rows, name)


class DoctorClinicalReviewApiTests(unittest.TestCase):
    def setUp(self):
        app = Flask(__name__)
        app.register_blueprint(doctor_clinical_review.doctor_clinical_review_bp)
        self.client = app.test_client()
        self.database = FakeDatabase()
        self.doctor = SimpleNamespace(id=DOCTOR_ID)

    def test_optional_feedback_history_permission_failure_does_not_hide_assigned_record(self):
        # Pin the regression to the precise former failure mode: when no
        # optional triage row exists, maybe_single().execute() returns None.
        empty_triage_result = (
            self.database.table("triage_assessments")
            .select("*")
            .maybe_single()
            .execute()
        )
        self.assertIsNone(empty_triage_result)

        with patch.object(
            doctor_clinical_review,
            "_doctor_context",
            return_value=(self.doctor, self.database, None),
        ):
            response = self.client.get(
                f"/api/doctor/assignments/{ASSIGNMENT_ID}/clinical-record"
            )

        self.assertEqual(response.status_code, 200)
        body = response.get_json()
        self.assertEqual(body["assignment"]["id"], ASSIGNMENT_ID)
        self.assertEqual(body["patient"]["id"], PATIENT_ID)
        self.assertEqual(body["visit"]["id"], VISIT_ID)
        self.assertEqual(body["prediction"]["id"], "20000000-0000-0000-0000-000000000006")
        self.assertEqual(body["prediction_status"], "AVAILABLE")
        self.assertEqual(body["symptoms"][0]["symptom_name"], "cough")
        self.assertEqual(body["vital_signs"]["id"], "vital-1")
        self.assertEqual(body["clinical_observations"][0]["assessment_id"], SESSION_ID)
        self.assertIsNone(body["triage_assessment"])
        self.assertEqual(body["feedback_history_status"], "UNAVAILABLE")
        self.assertEqual(len(body["optional_warnings"]), 1)

    def test_doctor_cannot_read_assignment_owned_by_another_doctor(self):
        with patch.object(
            doctor_clinical_review,
            "_doctor_context",
            return_value=(SimpleNamespace(id="20000000-0000-0000-0000-000000000007"), self.database, None),
        ):
            response = self.client.get(
                f"/api/doctor/assignments/{ASSIGNMENT_ID}/clinical-record"
            )

        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.get_json()["error"], "Assignment not found or not assigned to this doctor")

    def test_clinical_feedback_history_is_scoped_to_the_assigned_doctor(self):
        self.database.rows["_allow_feedback_history"] = True
        self.database.rows["doctor_feedback_history"] = [
            {"id": "own", "assessment_id": SESSION_ID, "doctor_id": DOCTOR_ID, "doctor_feedback": "agree"},
            {"id": "other", "assessment_id": SESSION_ID, "doctor_id": "20000000-0000-0000-0000-000000000007", "doctor_feedback": "disagree"},
        ]
        with patch.object(
            doctor_clinical_review,
            "_doctor_context",
            return_value=(self.doctor, self.database, None),
        ):
            response = self.client.get(
                f"/api/doctor/assignments/{ASSIGNMENT_ID}/clinical-record"
            )

        self.assertEqual(response.status_code, 200)
        history = response.get_json()["feedback_history"]
        self.assertEqual([item["id"] for item in history], ["own"])
        self.assertEqual(history[0]["doctor_name"], "Test Doctor")


if __name__ == "__main__":
    unittest.main()
