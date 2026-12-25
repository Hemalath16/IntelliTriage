from types import SimpleNamespace

from flask import Flask
from routes import clinical_records, nurse

P = "11111111-1111-4111-8111-111111111111"
V = "22222222-2222-4222-8222-222222222222"
A = "33333333-3333-4333-8333-333333333333"


class Query:
    def __init__(self, rows):
        self.rows = rows
        self.filters = []
        self.inserted = None
    def select(self, *_): return self
    def eq(self, key, value): self.filters.append((key, value)); return self
    def limit(self, *_): return self
    def order(self, *_args, **_kwargs): return self
    def insert(self, value): self.inserted = value; return self
    def execute(self):
        result = [row for row in self.rows if all(str(row.get(k)) == str(v) for k, v in self.filters)]
        if self.inserted is not None: result = [self.inserted]
        return SimpleNamespace(data=result)


class DB:
    def __init__(self):
        self.rows = {
            "visits": [{"id": V, "patient_id": P}],
            "assessment_sessions": [{"id": A, "patient_id": P, "visit_id": V}],
            "patient_symptoms": [],
            "vital_signs": [],
        }
        self.queries = {}
    def table(self, name):
        query = Query(self.rows.get(name, []))
        self.queries[name] = query
        return query


def client(monkeypatch):
    db = DB()
    monkeypatch.setattr(clinical_records, "get_clinical_client", lambda: (db, SimpleNamespace(id="staff"), None))
    monkeypatch.setattr(nurse, "get_user_client", lambda _roles: (SimpleNamespace(id="staff"), db, None))
    monkeypatch.setattr(nurse, "get_visit", lambda _db, _visit_id: {"id": V, "patient_id": P})
    app = Flask(__name__)
    app.register_blueprint(clinical_records.clinical_records_bp)
    app.register_blueprint(nurse.nurse_bp)
    return app.test_client(), db


def test_symptom_and_vital_writers_keep_session_association(monkeypatch):
    http, db = client(monkeypatch)
    symptom = http.post("/api/clinical/symptoms", json={
        "visit_id": V, "assessment_session_id": A, "symptom_name": "Cough",
    })
    vital = http.post(f"/api/nurse/visits/{V}/vitals", json={
        "assessment_session_id": A, "heart_rate": 92,
    })
    assert symptom.status_code == 201
    assert db.queries["patient_symptoms"].inserted["assessment_session_id"] == A
    assert vital.status_code == 201
    assert db.queries["vital_signs"].inserted["assessment_session_id"] == A


def test_vital_writer_rejects_invalid_or_mismatched_session_without_insert(monkeypatch):
    http, db = client(monkeypatch)
    invalid = http.post(f"/api/nurse/visits/{V}/vitals", json={
        "assessment_session_id": "not-a-uuid", "heart_rate": 92,
    })
    assert invalid.status_code == 400
    assert "vital_signs" not in db.queries

    for session in (
        {"id": A, "patient_id": P, "visit_id": "55555555-5555-4555-8555-555555555555"},
        {"id": A, "patient_id": "55555555-5555-4555-8555-555555555555", "visit_id": V},
    ):
        db.rows["assessment_sessions"] = [session]
        response = http.post(f"/api/nurse/visits/{V}/vitals", json={
            "assessment_session_id": A, "heart_rate": 92,
        })
        assert response.status_code == 400
        assert "vital_signs" not in db.queries

    db.rows["assessment_sessions"] = [{"id": A, "patient_id": P, "visit_id": V}]
    valid = http.post(f"/api/nurse/visits/{V}/vitals", json={
        "assessment_session_id": A, "heart_rate": 92,
    })
    assert valid.status_code == 201
    assert db.queries["vital_signs"].inserted["assessment_session_id"] == A


def test_symptom_and_vital_writes_reject_missing_session(monkeypatch):
    http, db = client(monkeypatch)
    symptom = http.post("/api/clinical/symptoms", json={
        "visit_id": V, "symptom_name": "Cough",
    })
    vital = http.post(f"/api/nurse/visits/{V}/vitals", json={
        "heart_rate": 92,
    })
    assert symptom.status_code == vital.status_code == 400
    assert "patient_symptoms" not in db.queries
    assert "vital_signs" not in db.queries


def test_session_scoped_reads_filter_and_reject_mismatched_session(monkeypatch):
    http, db = client(monkeypatch)
    symptom = http.get(f"/api/clinical/visits/{V}/symptoms?assessment_session_id={A}")
    vital = http.get(f"/api/nurse/visits/{V}/vitals?assessment_session_id={A}")
    assert symptom.status_code == vital.status_code == 200
    assert ("assessment_session_id", A) in db.queries["patient_symptoms"].filters
    assert ("assessment_session_id", A) in db.queries["vital_signs"].filters

    db.rows["assessment_sessions"] = []
    mismatch = http.post("/api/clinical/symptoms", json={
        "visit_id": V, "assessment_session_id": A, "symptom_name": "Cough",
    })
    assert mismatch.status_code == 400


def observation_payload(**overrides):
    return {
        "assessment_id": A,
        "observations": [{
            "observation_code": "respiratory_distress",
            "value_type": "BOOLEAN",
            "status": "YES",
            "boolean_value": True,
        }],
        **overrides,
    }


def test_clinical_observation_save_and_retrieval_validate_session(monkeypatch):
    http, db = client(monkeypatch)
    saved = http.post(
        f"/api/nurse/visits/{V}/observations",
        json=observation_payload(),
    )
    assert saved.status_code == 201
    assert db.queries["clinical_observations"].inserted[0]["assessment_id"] == A

    retrieved = http.get(
        f"/api/nurse/visits/{V}/observations?assessment_id={A}"
    )
    assert retrieved.status_code == 200
    assert ("assessment_id", A) in db.queries["clinical_observations"].filters


def test_clinical_observation_invalid_or_mismatched_sessions_do_not_query_or_insert(monkeypatch):
    http, db = client(monkeypatch)

    invalid_post = http.post(
        f"/api/nurse/visits/{V}/observations",
        json=observation_payload(assessment_id="invalid-uuid"),
    )
    invalid_get = http.get(
        f"/api/nurse/visits/{V}/observations?assessment_id=invalid-uuid"
    )
    assert invalid_post.status_code == invalid_get.status_code == 400
    assert "clinical_observations" not in db.queries

    for session in (
        {"id": A, "patient_id": P, "visit_id": "55555555-5555-4555-8555-555555555555"},
        {"id": A, "patient_id": "55555555-5555-4555-8555-555555555555", "visit_id": V},
    ):
        db.rows["assessment_sessions"] = [session]
        rejected_post = http.post(
            f"/api/nurse/visits/{V}/observations",
            json=observation_payload(),
        )
        rejected_get = http.get(
            f"/api/nurse/visits/{V}/observations?assessment_id={A}"
        )
        assert rejected_post.status_code == rejected_get.status_code == 400
        assert "clinical_observations" not in db.queries


def test_clinical_observation_visit_level_get_remains_available(monkeypatch):
    http, db = client(monkeypatch)
    response = http.get(f"/api/nurse/visits/{V}/observations")
    assert response.status_code == 200
    assert db.queries["clinical_observations"].filters == [("visit_id", V)]
