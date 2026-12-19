import unittest
from types import SimpleNamespace
from unittest.mock import patch

from flask import Flask

from routes import triage


ASSESSMENT_ID = "30000000-0000-0000-0000-000000000001"
DOCTOR_ID = "30000000-0000-0000-0000-000000000002"
OTHER_DOCTOR_ID = "30000000-0000-0000-0000-000000000003"


class Query:
    def __init__(self, rows):
        self.rows = rows
        self.filters = []

    def select(self, *_args, **_kwargs):
        return self

    def eq(self, key, value):
        self.filters.append((key, "eq", value))
        return self

    def in_(self, key, values):
        self.filters.append((key, "in", set(values)))
        return self

    def order(self, *_args, **_kwargs):
        return self

    def limit(self, *_args, **_kwargs):
        return self

    def execute(self):
        rows = self.rows
        for key, operation, value in self.filters:
            if operation == "eq":
                rows = [row for row in rows if row.get(key) == value]
            else:
                rows = [row for row in rows if row.get(key) in value]
        return SimpleNamespace(data=rows)


class Database:
    def __init__(self, tables):
        self.tables = tables

    def table(self, name):
        return Query(self.tables.get(name, []))


class DoctorFeedbackHistoryApiTests(unittest.TestCase):
    def setUp(self):
        app = Flask(__name__)
        app.register_blueprint(triage.triage_bp)
        self.client = app.test_client()
        self.user = SimpleNamespace(id=DOCTOR_ID)
        self.user_database = Database({
            "doctor_feedback_history": [
                {"id": "own", "assessment_id": ASSESSMENT_ID, "doctor_id": DOCTOR_ID},
                {"id": "other", "assessment_id": ASSESSMENT_ID, "doctor_id": OTHER_DOCTOR_ID},
            ],
        })
        self.admin_database = Database({
            "doctor_assignments": [{
                "id": "assignment",
                "assessment_id": ASSESSMENT_ID,
                "doctor_user_id": DOCTOR_ID,
                "assignment_status": "ACCEPTED",
            }],
        })

    def test_history_requires_assignment_and_returns_only_logged_in_doctors_rows(self):
        with (
            patch.object(triage, "verify_user", return_value=(self.user, None)),
            patch.object(triage, "get_user_client", return_value=(self.user_database, "doctor")),
            patch.object(triage, "get_admin_client", return_value=self.admin_database),
        ):
            response = self.client.get(
                f"/api/triage/assessments/{ASSESSMENT_ID}/feedback-history"
            )

        self.assertEqual(response.status_code, 200)
        history = response.get_json()["feedback_history"]
        self.assertEqual([item["id"] for item in history], ["own"])

    def test_unassigned_doctor_cannot_read_assessment_feedback_history(self):
        other_user = SimpleNamespace(id=OTHER_DOCTOR_ID)
        with (
            patch.object(triage, "verify_user", return_value=(other_user, None)),
            patch.object(triage, "get_user_client", return_value=(self.user_database, "doctor")),
            patch.object(triage, "get_admin_client", return_value=self.admin_database),
        ):
            response = self.client.get(
                f"/api/triage/assessments/{ASSESSMENT_ID}/feedback-history"
            )

        self.assertEqual(response.status_code, 404)


if __name__ == "__main__":
    unittest.main()
