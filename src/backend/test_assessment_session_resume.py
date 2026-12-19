import unittest
from types import SimpleNamespace
from unittest.mock import patch

from flask import Flask

from routes import triage


PATIENT_ID = "11111111-1111-4111-8111-111111111111"
VISIT_ID = "22222222-2222-4222-8222-222222222222"
USER_ID = "33333333-3333-4333-8333-333333333333"
SESSION_ID = "44444444-4444-4444-8444-444444444444"


class FakeQuery:
    def __init__(self, table, database):
        self.table = table
        self.database = database
        self.filters = {}

    def select(self, *_args, **_kwargs):
        return self

    def eq(self, field, value):
        self.filters[field] = value
        return self

    def order(self, *_args, **_kwargs):
        return self

    def limit(self, *_args, **_kwargs):
        return self

    def execute(self):
        rows = {
            "visits": [{"id": VISIT_ID, "patient_id": self.database.patient_id}],
            "assessment_sessions": self.database.sessions,
            "clinical_observations": self.database.observations,
        }.get(self.table, [])
        rows = [
            row for row in rows
            if all(str(row.get(field)) == str(value) for field, value in self.filters.items())
        ]
        return SimpleNamespace(data=rows)


class FakeClient:
    def __init__(self, *, patient_id=PATIENT_ID, sessions=None, observations=None):
        self.patient_id = patient_id
        self.sessions = sessions or []
        self.observations = observations or []

    def table(self, table):
        return FakeQuery(table, self)


class TestAssessmentSessionResume(unittest.TestCase):
    def setUp(self):
        app = Flask(__name__)
        app.register_blueprint(triage.triage_bp)
        self.client = app.test_client()
        self.user = SimpleNamespace(id=USER_ID)

    def test_returns_latest_open_session_and_its_scoped_observations(self):
        database = FakeClient(
            sessions=[{
                "id": SESSION_ID,
                "patient_id": PATIENT_ID,
                "visit_id": VISIT_ID,
                "created_by": USER_ID,
                "session_status": "OPEN",
            }],
            observations=[{
                "visit_id": VISIT_ID,
                "assessment_id": SESSION_ID,
                "observation_code": "weak_fast_pulse",
                "observation_name": "Weak and fast pulse",
                "status": "YES",
                "boolean_value": True,
            }],
        )

        with (
            patch.object(triage, "verify_user", return_value=(self.user, None)),
            patch.object(triage, "get_user_client", return_value=(database, "nurse")),
        ):
            response = self.client.get(
                f"/api/triage/assessment-sessions/latest?patient_id={PATIENT_ID}&visit_id={VISIT_ID}"
            )

        self.assertEqual(response.status_code, 200)
        body = response.get_json()
        self.assertEqual(body["assessment_session"]["id"], SESSION_ID)
        self.assertEqual(body["observations"][0]["assessment_id"], SESSION_ID)

    def test_returns_empty_session_when_no_open_session_exists(self):
        database = FakeClient()

        with (
            patch.object(triage, "verify_user", return_value=(self.user, None)),
            patch.object(triage, "get_user_client", return_value=(database, "nurse")),
        ):
            response = self.client.get(
                f"/api/triage/assessment-sessions/latest?patient_id={PATIENT_ID}&visit_id={VISIT_ID}"
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json(), {
            "assessment_session": None,
            "observations": [],
        })

    def test_rejects_a_visit_that_belongs_to_another_patient(self):
        database = FakeClient(patient_id="55555555-5555-4555-8555-555555555555")

        with (
            patch.object(triage, "verify_user", return_value=(self.user, None)),
            patch.object(triage, "get_user_client", return_value=(database, "nurse")),
        ):
            response = self.client.get(
                f"/api/triage/assessment-sessions/latest?patient_id={PATIENT_ID}&visit_id={VISIT_ID}"
            )

        self.assertEqual(response.status_code, 403)


if __name__ == "__main__":
    unittest.main()
