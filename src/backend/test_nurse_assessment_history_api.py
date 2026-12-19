from types import SimpleNamespace

from flask import Flask

from routes import triage


class FakeQuery:
    def __init__(self, table_name):
        self.table_name = table_name
        self.patient_ids = None

    def select(self, _columns):
        return self

    def order(self, *_args, **_kwargs):
        return self

    def in_(self, _column, values):
        self.patient_ids = values
        return self

    def execute(self):
        if self.table_name == "triage_assessments":
            return SimpleNamespace(data=[{
                "id": "assessment-1",
                "patient_id": "patient-1",
                "visit_id": "visit-1",
                "urgency_level": None,
                "possible_conditions": [],
                "red_flags": [],
                "explanation": {},
                "missing_information": [],
                "created_at": "2026-12-19T00:00:00Z",
            }])

        return SimpleNamespace(data=[{
            "id": "patient-1",
            "first_name": "Test",
            "last_name": "Patient",
            "patient_code": "P-001",
        }])


class FakeClient:
    def table(self, table_name):
        return FakeQuery(table_name)


def make_app():
    app = Flask(__name__)
    app.register_blueprint(triage.triage_bp)
    return app


def test_nurse_assessment_history_returns_saved_records_with_patient(
    monkeypatch,
):
    monkeypatch.setattr(
        triage,
        "verify_user",
        lambda: (SimpleNamespace(id="nurse-1"), None),
    )
    monkeypatch.setattr(
        triage,
        "get_user_client",
        lambda _user: (FakeClient(), "nurse"),
    )

    response = make_app().test_client().get(
        "/api/nurse/assessment-history"
    )

    assert response.status_code == 200
    record = response.get_json()["assessment_history"][0]
    assert record["id"] == "assessment-1"
    assert record["urgency_level"] is None
    assert record["patient"]["patient_code"] == "P-001"


def test_nurse_assessment_history_denies_other_roles(monkeypatch):
    monkeypatch.setattr(
        triage,
        "verify_user",
        lambda: (SimpleNamespace(id="doctor-1"), None),
    )
    monkeypatch.setattr(
        triage,
        "get_user_client",
        lambda _user: (FakeClient(), "doctor"),
    )

    response = make_app().test_client().get(
        "/api/nurse/assessment-history"
    )

    assert response.status_code == 403
    assert response.get_json()["error"] == "Nurse access required"
