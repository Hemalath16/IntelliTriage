import unittest
from types import SimpleNamespace
from unittest.mock import patch

from flask import Flask

from routes import triage


PATIENT_ID = "11111111-1111-4111-8111-111111111111"
VISIT_ID = "22222222-2222-4222-8222-222222222222"
USER_ID = "33333333-3333-4333-8333-333333333333"
SYMPTOM_SESSION_ID = "44444444-4444-4444-8444-444444444444"
NEW_EMPTY_SESSION_ID = "55555555-5555-4555-8555-555555555555"
SECOND_SYMPTOM_SESSION_ID = "66666666-6666-4666-8666-666666666666"


class FakeQuery:
    def __init__(self, table, database):
        self.table = table
        self.database = database
        self.filters = {}
        self.order_by = None
        self.descending = False
        self.max_rows = None

    def select(self, *_args, **_kwargs):
        return self

    def eq(self, field, value):
        self.filters[field] = value
        return self

    def order(self, field, desc=False, **_kwargs):
        self.order_by = field
        self.descending = desc
        return self

    def limit(self, count):
        self.max_rows = count
        return self

    def execute(self):
        rows = {
            "visits": [{"id": VISIT_ID, "patient_id": self.database.patient_id}],
            "assessment_sessions": self.database.sessions,
            "patient_symptoms": self.database.symptoms,
            "clinical_observations": self.database.observations,
        }.get(self.table, [])
        rows = [
            row for row in rows
            if all(str(row.get(field)) == str(value) for field, value in self.filters.items())
        ]
        if self.order_by:
            rows = sorted(
                rows,
                key=lambda row: row.get(self.order_by) or "",
                reverse=self.descending,
            )
        if self.max_rows is not None:
            rows = rows[:self.max_rows]
        return SimpleNamespace(data=rows)


class FakeClient:
    def __init__(self, *, patient_id=PATIENT_ID, sessions=None, symptoms=None, observations=None):
        self.patient_id = patient_id
        self.sessions = sessions or []
        self.symptoms = symptoms or []
        self.observations = observations or []

    def table(self, table):
        return FakeQuery(table, self)


def make_session(session_id, created_by, created_at, status="OPEN"):
    return {
        "id": session_id,
        "patient_id": PATIENT_ID,
        "visit_id": VISIT_ID,
        "created_by": created_by,
        "session_status": status,
        "created_at": created_at,
        "updated_at": created_at,
    }


class TestAssessmentSessionResume(unittest.TestCase):
    def setUp(self):
        app = Flask(__name__)
        app.register_blueprint(triage.triage_bp)
        self.client = app.test_client()
        self.user = SimpleNamespace(id=USER_ID)

    def request_latest(self, database, patient_id=PATIENT_ID):
        with (
            patch.object(triage, "verify_user", return_value=(self.user, None)),
            patch.object(triage, "get_user_client", return_value=(database, "nurse")),
        ):
            return self.client.get(
                f"/api/triage/assessment-sessions/latest?patient_id={patient_id}&visit_id={VISIT_ID}"
            )

    def test_returns_latest_open_session_and_its_scoped_observations(self):
        database = FakeClient(
            sessions=[make_session(SYMPTOM_SESSION_ID, USER_ID, "2026-12-21T09:00:00Z")],
            observations=[{
                "visit_id": VISIT_ID,
                "assessment_id": SYMPTOM_SESSION_ID,
                "observation_code": "weak_fast_pulse",
                "observation_name": "Weak and fast pulse",
                "status": "YES",
                "boolean_value": True,
            }],
        )

        response = self.request_latest(database)

        self.assertEqual(response.status_code, 200)
        body = response.get_json()
        self.assertEqual(body["assessment_session"]["id"], SYMPTOM_SESSION_ID)
        self.assertEqual(body["observations"][0]["assessment_id"], SYMPTOM_SESSION_ID)

    def test_returns_empty_session_when_no_open_session_exists(self):
        response = self.request_latest(FakeClient())

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json(), {
            "assessment_session": None,
            "observations": [],
        })

    def test_rejects_a_visit_that_belongs_to_another_patient(self):
        database = FakeClient(patient_id="77777777-7777-4777-8777-777777777777")

        response = self.request_latest(database)

        self.assertEqual(response.status_code, 403)

    def test_prefers_open_saved_symptom_session_created_by_another_nurse(self):
        database = FakeClient(
            sessions=[
                make_session(SYMPTOM_SESSION_ID, "other-nurse", "2026-12-20T09:00:00Z"),
                make_session(NEW_EMPTY_SESSION_ID, USER_ID, "2026-12-21T09:00:00Z"),
            ],
            symptoms=[{
                "visit_id": VISIT_ID,
                "assessment_session_id": SYMPTOM_SESSION_ID,
                "symptom_name": "Breathlessness",
            }],
            observations=[{
                "visit_id": VISIT_ID,
                "assessment_id": SYMPTOM_SESSION_ID,
                "observation_code": "stiff_neck",
            }],
        )

        response = self.request_latest(database)

        self.assertEqual(response.status_code, 200)
        body = response.get_json()
        self.assertEqual(body["assessment_session"]["id"], SYMPTOM_SESSION_ID)
        self.assertEqual(body["observations"][0]["assessment_id"], SYMPTOM_SESSION_ID)

    def test_prefers_latest_of_multiple_open_symptom_sessions_and_excludes_closed(self):
        database = FakeClient(
            sessions=[
                make_session(SYMPTOM_SESSION_ID, "nurse-a", "2026-12-20T09:00:00Z"),
                make_session(SECOND_SYMPTOM_SESSION_ID, "nurse-b", "2026-12-21T09:00:00Z"),
                make_session(NEW_EMPTY_SESSION_ID, "nurse-c", "2026-12-22T09:00:00Z", status="CLOSED"),
            ],
            symptoms=[
                {"visit_id": VISIT_ID, "assessment_session_id": SYMPTOM_SESSION_ID},
                {"visit_id": VISIT_ID, "assessment_session_id": SECOND_SYMPTOM_SESSION_ID},
            ],
        )

        response = self.request_latest(database)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["assessment_session"]["id"], SECOND_SYMPTOM_SESSION_ID)

    def test_falls_back_to_latest_open_session_when_no_session_has_symptoms(self):
        database = FakeClient(
            sessions=[
                make_session(SYMPTOM_SESSION_ID, "nurse-a", "2026-12-20T09:00:00Z"),
                make_session(NEW_EMPTY_SESSION_ID, "nurse-b", "2026-12-21T09:00:00Z"),
            ],
        )

        response = self.request_latest(database)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["assessment_session"]["id"], NEW_EMPTY_SESSION_ID)
