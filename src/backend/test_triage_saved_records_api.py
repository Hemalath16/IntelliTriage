from types import SimpleNamespace
from flask import Flask
from routes import triage

P="11111111-1111-4111-8111-111111111111"
V="22222222-2222-4222-8222-222222222222"
A="33333333-3333-4333-8333-333333333333"


class Query:
    def __init__(self, rows=None, fail=False): self.rows=rows or []; self.filters=[]; self.fail=fail; self.inserted=None
    def select(self,*_): return self
    def eq(self,*args): self.filters.append(args); return self
    def limit(self,*_): return self
    def insert(self,data): self.inserted=data; return self
    def execute(self):
        if self.fail: raise RuntimeError("trace insert failed")
        rows=self.rows
        for key,value in self.filters:
            rows=[row for row in rows if row.get(key)==value]
        return SimpleNamespace(data=rows)


class DB:
    def __init__(self, session=None, fail_trace=False): self.session=session; self.fail_trace=fail_trace; self.trace=None; self.tables=[]
    def table(self,name):
        self.tables.append(name)
        if name=="assessment_sessions": return Query([self.session] if self.session else [])
        q=Query(fail=self.fail_trace if name=="clinical_triage_result_traces" else False)
        if name=="clinical_triage_result_traces": self.trace=q
        return q


def build_client(monkeypatch, db, auth=True, role="nurse", result=None):
    app=Flask(__name__); app.register_blueprint(triage.triage_bp)
    monkeypatch.setattr(triage,"verify_user",lambda:(SimpleNamespace(id="staff"),None) if auth else (None,"Authentication token is missing"))
    monkeypatch.setattr(triage,"get_user_client",lambda _u:(db,role))
    monkeypatch.setattr(triage,"get_admin_client",lambda:db)
    monkeypatch.setattr(triage,"evaluate_saved_visit",lambda *_: result or {"evaluation_status":"awaiting_clinical_approval","urgency_level":None,"approved_ruleset_evaluation":{"evaluation_status":"unsupported_ruleset_payload","classification_status":"PENDING_CLINICAL_APPROVAL"}})
    return app.test_client()


def payload(**overrides): return {"patient_id":P,"visit_id":V,"assessment_id":A,**overrides}


def test_saved_eval_auth_roles_and_request_validation(monkeypatch):
    path="/api/triage/evaluate-from-records"
    assert build_client(monkeypatch,DB(),auth=False).post(path,json=payload()).status_code==401
    for role in ("nurse","doctor"):
        db=DB(session={"id":A,"patient_id":P,"visit_id":V,"created_at":"2026-01-01T00:00:00Z"})
        assert build_client(monkeypatch,db,role=role).post(path,json=payload()).status_code==200
    assert build_client(monkeypatch,DB()).post(path,json={"visit_id":V,"assessment_id":A}).status_code==400
    assert build_client(monkeypatch,DB()).post(path,json=payload(assessment_id="bad")).status_code==400


def test_saved_eval_writes_trace_and_keeps_nonfinal(monkeypatch):
    db=DB(session={"id":A,"patient_id":P,"visit_id":V,"created_at":"2026-01-01T00:00:00Z"})
    response=build_client(monkeypatch,db).post("/api/triage/evaluate-from-records",json=payload())
    assert response.status_code==200
    assert db.trace.inserted["patient_id"]==P and db.trace.inserted["visit_id"]==V
    assert db.trace.inserted["assessment_session_id"]==A
    assert db.trace.inserted["assessment_at"]=="2026-01-01T00:00:00Z"
    assert db.trace.inserted["classification_status"]=="PENDING_CLINICAL_APPROVAL"
    assert db.trace.inserted["ruleset_id"] is None
    assert "triage_assessments" not in db.tables


def test_patient_visit_session_mismatch_and_trace_insert_failure(monkeypatch, caplog):
    for session in ({"id":A,"patient_id":"other","visit_id":V,"created_at":"t"},
                    {"id":A,"patient_id":P,"visit_id":"other","created_at":"t"}, None):
        db=DB(session=session)
        assert build_client(monkeypatch,db).post("/api/triage/evaluate-from-records",json=payload()).status_code==400
    db=DB(session={"id":A,"patient_id":P,"visit_id":V,"created_at":"t"},fail_trace=True)
    response=build_client(monkeypatch,db).post("/api/triage/evaluate-from-records",json=payload())
    assert response.status_code==500
    assert response.json["stage"]=="trace_insert"
    assert response.json["trace_persisted"] is False
    assert response.json["request_id"]
    assert any("trace insert failed" in record.message and "exception_type=RuntimeError" in record.message for record in caplog.records)


def test_saved_records_api_returns_integrated_provisional_result(monkeypatch):
    observations=[]
    patient={"age":30,"gender":"Other","pregnancy_status":"NOT_PREGNANT"}
    symptoms=[{"symptom_name":"fever","duration":"1 day"}]
    vitals={"heart_rate":80,"respiratory_rate":16,"temperature":37,"oxygen_saturation":98,"avpu":"A"}
    monkeypatch.setattr(triage,"load_visit_assessment_records",lambda *_:(patient,symptoms,vitals,observations,{"id":V}, {"is_valid":True,"history_record_count":0,"current_observation_count":0,"conflicting_observations":[]}))
    monkeypatch.setattr(triage,"load_active_approved_ruleset",lambda:None)
    db=DB(session={"id":A,"patient_id":P,"visit_id":V,"created_at":"2026-01-01T00:00:00Z"})
    real_evaluate_saved_visit=triage.evaluate_saved_visit
    app_client=build_client(monkeypatch,db)
    monkeypatch.setattr(triage,"evaluate_saved_visit",real_evaluate_saved_visit)
    response=app_client.post("/api/triage/evaluate-from-records",json=payload())
    assert response.status_code==200
    result=response.json["triage_result"]
    assert "provisional_triage" in result
    assert result["provisional_triage"]["category"]=="REVIEW_REQUIRED"
    assert result["provisional_triage"]["classification_status"]=="PROVISIONAL"
    assert result["provisional_triage"]["urgency_description"] is None


def test_trace_insert_uses_service_role_client_after_session_validation(monkeypatch):
    auth_db=DB(session={"id":A,"patient_id":P,"visit_id":V,"created_at":"2026-01-01T00:00:00Z"})
    service_db=DB()
    app_client=build_client(monkeypatch,auth_db)
    monkeypatch.setattr(triage,"get_admin_client",lambda:service_db)
    response=app_client.post("/api/triage/evaluate-from-records",json=payload())
    assert response.status_code==200
    assert "clinical_triage_result_traces" not in auth_db.tables
    assert service_db.trace.inserted["assessment_session_id"]==A


def test_saved_eval_error_returns_correlation_id_and_logs_sanitized_exception(monkeypatch, caplog):
    db = DB(session={"id": A, "patient_id": P, "visit_id": V, "created_at": "2026-01-01T00:00:00Z"})
    client = build_client(monkeypatch, db)

    def fail_evaluation(*_args):
        raise RuntimeError(f"column assessment_session_id missing for patient {P}")

    monkeypatch.setattr(triage, "evaluate_saved_visit", fail_evaluation)
    response = client.post("/api/triage/evaluate-from-records", json=payload())

    assert response.status_code == 500
    assert response.json["request_id"]
    assert response.json["stage"] == "saved_record_evaluation"
    assert "assessment_session_id missing" in caplog.text
    assert P not in caplog.text
