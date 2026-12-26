from types import SimpleNamespace
from unittest.mock import patch
from uuid import UUID

from flask import Flask

from routes import clinical_records


PATIENT_ID = "11111111-1111-4111-8111-111111111111"
VISIT_ID = "22222222-2222-4222-8222-222222222222"
SESSION_ID = "33333333-3333-4333-8333-333333333333"
OTHER_SESSION_ID = "44444444-4444-4444-8444-444444444444"


class FakeQuery:
    def __init__(self, rows):
        self.rows = rows

    def select(self, _columns):
        return self

    def eq(self, column, expected):
        self.rows = [row for row in self.rows if str(row.get(column)) == str(expected)]
        return self

    def limit(self, amount):
        self.rows = self.rows[:amount]
        return self

    def order(self, _column, desc=False):
        return self

    def execute(self):
        return SimpleNamespace(data=self.rows)


class FakeClient:
    def __init__(self, rows):
        self.rows = rows

    def table(self, table_name):
        if table_name == "visits":
            rows = [{"id": VISIT_ID, "patient_id": PATIENT_ID}]
        else:
            rows = self.rows
        return FakeQuery(rows)


def make_app():
    app = Flask(__name__)
    app.register_blueprint(clinical_records.clinical_records_bp)
    return app


def symptom(name, visit_id=VISIT_ID, session_id=SESSION_ID):
    return {
        "id": str(UUID(int=len(name))),
        "symptom_name": name,
        "patient_id": PATIENT_ID,
        "visit_id": visit_id,
        "assessment_session_id": session_id,
    }


def request_symptoms(rows, query="", session_exists=True):
    app = make_app()
    client = FakeClient(rows)

    def find_session(_client, session_id, visit_id, patient_id):
        return {
            "id": session_id,
            "visit_id": visit_id,
            "patient_id": patient_id,
        } if session_exists and session_id == SESSION_ID else None

    with patch.object(clinical_records, "get_clinical_client", return_value=(client, SimpleNamespace(id="staff"), None)), \
         patch.object(clinical_records, "find_assessment_session", side_effect=find_session):
        return app.test_client().get(
            f"/api/clinical/visits/{VISIT_ID}/symptoms{query}"
        )


def test_visit_scoped_retrieval_returns_saved_symptoms():
    response = request_symptoms([symptom("Breathlessness"), symptom("Cough")])

    assert response.status_code == 200
    assert [row["symptom_name"] for row in response.json["symptoms"]] == ["Breathlessness", "Cough"]


def test_assessment_session_filter_returns_only_matching_records():
    response = request_symptoms(
        [symptom("Breathlessness"), symptom("Other session", session_id=OTHER_SESSION_ID)],
        f"?assessment_session_id={SESSION_ID}",
    )

    assert response.status_code == 200
    assert [row["symptom_name"] for row in response.json["symptoms"]] == ["Breathlessness"]


def test_invalid_or_unowned_session_is_rejected():
    invalid = request_symptoms([symptom("Breathlessness")], "?assessment_session_id=invalid")
    unowned = request_symptoms(
        [symptom("Breathlessness")],
        f"?assessment_session_id={SESSION_ID}",
        session_exists=False,
    )

    assert invalid.status_code == 400
    assert unowned.status_code == 400
