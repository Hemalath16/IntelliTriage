from types import SimpleNamespace
from pathlib import Path
from unittest.mock import patch

from flask import Flask

from routes import nurse_dashboard
from services import triage_result_visibility_service


PATIENT_ID = "10000000-0000-0000-0000-000000000101"
VISIT_ID = "10000000-0000-0000-0000-000000000102"
SESSION_ID = "10000000-0000-0000-0000-000000000103"
OTHER_SESSION_ID = "10000000-0000-0000-0000-000000000104"
DOCTOR_ID = "10000000-0000-0000-0000-000000000105"


class Query:
    def __init__(self, database, table):
        self.database = database
        self.table_name = table
        self.filters = []
        self.row_limit = None
        self.count_only = False

    def select(self, *_args, **kwargs):
        self.count_only = bool(kwargs.get("head"))
        return self

    def eq(self, key, value):
        self.filters.append((key, "eq", value))
        return self

    def in_(self, key, values):
        self.filters.append((key, "in", set(values)))
        return self

    def gte(self, key, value):
        self.filters.append((key, "gte", value))
        return self

    def lte(self, key, value):
        self.filters.append((key, "lte", value))
        return self

    def order(self, *_args, **_kwargs):
        return self

    def limit(self, value):
        self.row_limit = value
        return self

    def execute(self):
        rows = list(self.database.tables.get(self.table_name, []))
        for key, operation, value in self.filters:
            if operation == "eq":
                rows = [row for row in rows if row.get(key) == value]
            elif operation == "in":
                rows = [row for row in rows if row.get(key) in value]
            elif operation == "gte":
                rows = [row for row in rows if str(row.get(key) or "") >= str(value)]
            elif operation == "lte":
                rows = [row for row in rows if str(row.get(key) or "") <= str(value)]
        if self.count_only:
            return SimpleNamespace(data=None, count=len(rows))
        if self.row_limit is not None:
            rows = rows[:self.row_limit]
        return SimpleNamespace(data=rows, count=len(rows))


class Database:
    def __init__(self, tables):
        self.tables = tables

    def table(self, name):
        return Query(self, name)


def provisional_trace(session_id=SESSION_ID, patient_id=PATIENT_ID, visit_id=VISIT_ID):
    return {
        "trace_id": f"trace-{session_id}",
        "patient_id": patient_id,
        "visit_id": visit_id,
        "assessment_session_id": session_id,
        "evaluator_status": "awaiting_clinical_approval",
        "evaluated_at": "2026-12-24T07:10:34+00:00",
        "evaluator_result": {
            "urgency_level": None,
            "provisional_triage": {
                "category": "RED",
                "urgency_description": "Emergency",
                "classification_status": "PROVISIONAL",
                "clinical_approval_status": "PENDING",
                "classification_enabled": False,
                "requires_clinician_review": True,
            },
        },
    }


def approved_triage(urgency="RED", session_id=SESSION_ID):
    return {
        "id": session_id,
        "patient_id": PATIENT_ID,
        "visit_id": VISIT_ID,
        "urgency_level": urgency,
        "classification_status": "APPROVED",
        "protocol_name": "Approved test protocol",
        "protocol_version": "1.0",
        "approval_reference": "SUPERVISOR-APPROVAL-TEST",
        "approved_by": "approved-reviewer-id",
        "approved_at": "2026-12-24T06:00:00+00:00",
        "created_at": "2026-12-24T06:00:00+00:00",
    }


def database(traces=None, triage=None, assignments=None, sessions=None, predictions=None):
    return Database({
        "patients": [{"id": PATIENT_ID, "patient_code": "TEST-101", "first_name": "Test", "last_name": "Patient"}],
        "visits": [{"id": VISIT_ID, "patient_id": PATIENT_ID, "chief_complaint": "Test visit", "visit_type": "test", "created_at": "2026-12-24T06:00:00+00:00"}],
        "assessment_sessions": sessions if sessions is not None else [
            {"id": SESSION_ID, "patient_id": PATIENT_ID, "visit_id": VISIT_ID},
        ],
        "clinical_triage_result_traces": traces if traces is not None else [provisional_trace()],
        "triage_assessments": triage or [],
        "doctor_assignments": assignments if assignments is not None else [{
            "id": "assignment-1", "patient_id": PATIENT_ID, "visit_id": VISIT_ID,
            "assessment_session_id": SESSION_ID, "doctor_user_id": DOCTOR_ID,
            "assignment_status": "ACCEPTED", "accepted_at": None,
            "created_at": "2026-12-24T06:30:00+00:00",
        }],
        "staff_profiles": [{"user_id": DOCTOR_ID, "full_name": "Dr. Radhi", "staff_code": "DOC-105"}],
        "disease_prediction_demo_results": predictions or [],
    })


def dashboard(client):
    app = Flask(__name__)
    app.register_blueprint(nurse_dashboard.nurse_dashboard_bp)
    with patch.object(
        nurse_dashboard,
        "get_nurse_client",
        return_value=(SimpleNamespace(id="test-nurse"), client, None),
    ):
        return app.test_client().get("/api/nurse/dashboard/overview")


def test_approved_red_classification_is_returned_with_exact_session_and_assignment():
    db = database(traces=[], triage=[approved_triage("RED")])
    with (
        patch.object(nurse_dashboard, "CLASSIFICATION_ENABLED", True),
        patch.object(triage_result_visibility_service, "CLASSIFICATION_ENABLED", True),
    ):
        response = dashboard(db)
    assert response.status_code == 200
    body = response.get_json()
    assert len(body["emergency_cases"]) == 1
    case = body["emergency_cases"][0]
    assert case["urgency_level"] == "RED"
    assert case["assessment_session_id"] == SESSION_ID
    assert case["patient"]["id"] == PATIENT_ID
    assert case["visit"]["id"] == VISIT_ID
    assert case["assignments"][0]["assignment_status"] == "ACCEPTED"
    assert case["assignments"][0]["doctor"]["full_name"] == "Dr. Radhi"


def test_provisional_red_is_separate_and_not_an_approved_emergency():
    body = dashboard(database()).get_json()
    assert body["clinical_classification_status"] == "PENDING_CLINICAL_APPROVAL"
    assert body["emergency_cases"] == []
    assert len(body["provisional_emergency_cases"]) == 1
    case = body["provisional_emergency_cases"][0]
    assert case["provisional_category"] == "RED"
    assert case["provisional_urgency"] == "Emergency"
    assert case["classification_status"] == "PROVISIONAL"
    assert case["clinical_approval_status"] == "PENDING"


def test_prediction_or_accepted_assignment_alone_does_not_create_emergency():
    db = database(traces=[], triage=[], predictions=[{
        "id": "prediction-1", "patient_id": PATIENT_ID,
        "visit_id": VISIT_ID, "assessment_session_id": SESSION_ID,
        "prediction_output": [{"condition": "Test condition"}],
        "created_at": "2026-12-24T06:00:00+00:00",
    }])
    body = dashboard(db).get_json()
    assert body["emergency_cases"] == []
    assert body["provisional_emergency_cases"] == []
    assert body["overview"]["total_predictions"] == 1


def test_trace_session_mismatch_is_excluded_and_other_session_does_not_inherit_assignment():
    other = provisional_trace(session_id=OTHER_SESSION_ID)
    mismatched = provisional_trace(session_id="10000000-0000-0000-0000-000000000199", patient_id=PATIENT_ID)
    db = database(
        traces=[provisional_trace(), other, mismatched],
        sessions=[
            {"id": SESSION_ID, "patient_id": PATIENT_ID, "visit_id": VISIT_ID},
            {"id": OTHER_SESSION_ID, "patient_id": PATIENT_ID, "visit_id": VISIT_ID},
        ],
    )
    cases = dashboard(db).get_json()["provisional_emergency_cases"]
    by_session = {item["assessment_session_id"]: item for item in cases}
    assert set(by_session) == {SESSION_ID, OTHER_SESSION_ID}
    assert by_session[SESSION_ID]["assignments"][0]["assignment_status"] == "ACCEPTED"
    assert by_session[OTHER_SESSION_ID]["assignments"] == []


def test_empty_state_payload_when_no_approved_or_provisional_emergency_exists():
    body = dashboard(database(traces=[], triage=[], assignments=[])).get_json()
    assert body["emergency_cases"] == []
    assert body["provisional_emergency_cases"] == []
    assert body["assessments_available"] is True


def test_trace_read_migration_is_role_and_session_scoped_without_write_grants():
    migration_path = (
        Path(__file__).parent
        / "migrations"
        / "20261221_allow_staff_read_provisional_triage_traces.sql"
    )
    sql = migration_path.read_text(encoding="utf-8").lower()

    assert "grant select on table public.clinical_triage_result_traces to authenticated" in sql
    assert "for select\nto authenticated" in sql
    assert "ur.role in ('nurse', 'admin')" in sql
    assert "s.id = clinical_triage_result_traces.assessment_session_id" in sql
    assert "s.patient_id = clinical_triage_result_traces.patient_id" in sql
    assert "s.visit_id = clinical_triage_result_traces.visit_id" in sql
    assert "to anon" not in sql
    assert "grant insert" not in sql
    assert "grant update" not in sql
    assert "grant delete" not in sql


def test_assignment_read_migration_preserves_nurse_doctor_and_admin_scope():
    migration_path = (
        Path(__file__).parent
        / "migrations"
        / "20261222_allow_scoped_staff_read_doctor_assignments.sql"
    )
    sql = migration_path.read_text(encoding="utf-8").lower()

    assert "grant select on table public.doctor_assignments to authenticated" in sql
    assert "ur.role = 'nurse' and doctor_assignments.assigned_by = auth.uid()" in sql
    assert "ur.role = 'doctor' and doctor_assignments.doctor_user_id = auth.uid()" in sql
    assert "ur.role = 'admin'" in sql
    assert "for select\n        to authenticated" in sql
    assert "to anon" not in sql
    assert "grant insert" not in sql
    assert "grant update" not in sql
    assert "grant delete" not in sql

