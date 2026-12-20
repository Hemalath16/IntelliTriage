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
