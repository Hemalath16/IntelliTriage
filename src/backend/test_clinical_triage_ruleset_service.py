from services.clinical_triage_ruleset_service import (
    evaluate_with_approved_ruleset,
    load_active_approved_ruleset,
    valid_approval,
    valid_ruleset_payload,
)


class Query:
    def __init__(self, rows): self.rows = rows
    def select(self, *_): return self
    def eq(self, *_): return self
    def limit(self, *_): return self
    def execute(self):
        class Result: pass
        result = Result(); result.data = self.rows
        return result


class Client:
    def __init__(self, rows): self.rows = rows
    def table(self, _): return Query(self.rows)


def good_row():
    return {
        "status": "APPROVED", "approval_reference": "CLINICAL-REF-1",
        "approved_by": "clinician-id", "approved_at": "2026-01-01T00:00:00Z",
        "protocol_name": "Protocol", "protocol_version": "1.0",
        "protocol_source": "source", "is_active": True,
        "ruleset_id": "ruleset-id",
        "ruleset_payload": {
            "contract_id": "intellitriage.triage-ruleset/v1",
            "adapter_id": "adult_iitt_v1", "criteria_reference": "source#section",
            "criteria_document_hash": "sha256:reviewed-document-digest",
        },
    }


def test_missing_draft_pending_and_invalid_approval_fail_closed():
    assert load_active_approved_ruleset(Client([])) is None
    for status in ("DRAFT", "PENDING_REVIEW", "REJECTED"):
        row = good_row(); row["status"] = status
        assert not valid_approval(row)
    row = good_row(); row["approved_by"] = None
    assert not valid_approval(row)


def test_supported_adapter_envelope_required():
    assert valid_ruleset_payload(good_row()["ruleset_payload"])
    assert not valid_ruleset_payload({"rules": [{"threshold": 42}]})
    assert not valid_ruleset_payload({})


def test_only_single_active_approved_ruleset_loads():
    row = good_row()
    assert load_active_approved_ruleset(Client([row])) == row
    assert load_active_approved_ruleset(Client([row, row])) is None
    row = good_row(); row["ruleset_payload"] = {"arbitrary": "json"}
    assert load_active_approved_ruleset(Client([row])) is None


def test_adapter_never_returns_final_classification_without_interpreter():
    result = evaluate_with_approved_ruleset(
        good_row(), {}, [], {}, []
    )
    assert result["evaluation_status"] == "approved_adapter_unavailable"
    assert result["classification_status"] == "PENDING_CLINICAL_APPROVAL"
    assert result["urgency_level"] is None


def test_empty_active_payload_is_rejected():
    row = good_row(); row["ruleset_payload"] = {}
    assert load_active_approved_ruleset(Client([row])) is None
