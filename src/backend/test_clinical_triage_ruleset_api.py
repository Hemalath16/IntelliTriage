from types import SimpleNamespace

from flask import Flask

from routes import triage


class Query:
    def __init__(self, rows=None): self.rows = rows or []; self.filters = []; self.single = False
    def select(self, *_): return self
    def eq(self, *args): self.filters.append(args); return self
    def limit(self, *_): return self
    def order(self, *_args, **_kwargs): return self
    def maybe_single(self): self.single = True; return self
    def update(self, *_): return self
    def insert(self, *_): return self
    def execute(self): return SimpleNamespace(data=(self.rows[0] if self.rows else None) if self.single else self.rows)


class FakeClient:
    def __init__(self, role="doctor", profile="approved", ruleset=None):
        self.role, self.profile, self.ruleset = role, profile, ruleset
        self.last_rpc = None
    def table(self, name):
        if name == "user_roles": return Query([{"role": self.role}])
        if name == "staff_profiles": return Query([{"role": "doctor", "approval_status": self.profile}])
        if name == "clinical_triage_rulesets": return Query([self.ruleset] if self.ruleset else [])
        return Query([])
    def rpc(self, name, args):
        self.last_rpc = (name, args)
        return SimpleNamespace(execute=lambda: SimpleNamespace(data={"ruleset_id": args.get("p_ruleset_id")}))


def client(monkeypatch, user=True, fake=None):
    app = Flask(__name__); app.register_blueprint(triage.triage_bp)
    monkeypatch.setattr(triage, "verify_user", lambda: (SimpleNamespace(id="doctor-1"), None) if user else (None, "Authentication token is missing"))
    monkeypatch.setattr(triage, "get_admin_client", lambda: fake or FakeClient())
    return app.test_client()


def pending():
    return {"ruleset_id":"rs-1", "status":"PENDING_REVIEW", "protocol_name":"Protocol", "protocol_version":"v1", "protocol_source":"source", "ruleset_payload":{"contract_id":"intellitriage.triage-ruleset/v1"}}


def approved():
    row = pending(); row.update(status="APPROVED", approval_reference="REF-1", approved_by="doctor-1", approved_at="2026-01-01T00:00:00Z")
    return row


def test_ruleset_listing_auth_and_authorization(monkeypatch):
    assert client(monkeypatch, user=False).get("/api/triage/rulesets").status_code == 401
    assert client(monkeypatch, fake=FakeClient(role="nurse")).get("/api/triage/rulesets").status_code == 403
    response = client(monkeypatch).get("/api/triage/rulesets")
    assert response.status_code == 200 and "rulesets" in response.json


def test_approval_missing_ref_and_authorized_rpc(monkeypatch):
    fake = FakeClient(ruleset=pending()); c = client(monkeypatch, fake=fake)
    path = "/api/triage/rulesets/rs-1/approve"
    assert c.post(path, json={"clinical_review_confirmed":True}).status_code == 400
    response = c.post(path, json={"approval_reference":"review-123", "clinical_review_confirmed":True})
    assert response.status_code == 200
    assert fake.last_rpc[0] == "approve_clinical_triage_ruleset"


def test_duplicate_approval_and_unapproved_activation_rejected(monkeypatch):
    c = client(monkeypatch, fake=FakeClient(ruleset=approved()))
    assert c.post("/api/triage/rulesets/rs-1/approve", json={"approval_reference":"ref","clinical_review_confirmed":True}).status_code == 409
    c = client(monkeypatch, fake=FakeClient(ruleset=pending()))
    assert c.post("/api/triage/rulesets/rs-1/activate").status_code == 409


def test_activation_approved_uses_rpc(monkeypatch):
    fake = FakeClient(ruleset=approved()); c = client(monkeypatch, fake=fake)
    response = c.post("/api/triage/rulesets/rs-1/activate")
    assert response.status_code == 200
    assert fake.last_rpc[0] == "activate_clinical_triage_ruleset"
