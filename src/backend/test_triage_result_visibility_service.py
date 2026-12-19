from services import triage_result_visibility_service as visibility


def test_legacy_triage_urgency_is_withheld_and_record_is_not_mutated():
    stored = {
        "id": "legacy-1",
        "urgency_level": "Routine",
        "possible_conditions": ["legacy candidate"],
        "red_flags": ["legacy flag"],
    }

    displayed = visibility.prepare_triage_result_for_display(stored)

    assert displayed["classification_status"] == "PENDING_CLINICAL_APPROVAL"
    assert displayed["urgency_level"] is None
    assert displayed["possible_conditions"] == []
    assert displayed["red_flags"] == []
    assert displayed["requires_clinician_review"] is True
    assert stored["urgency_level"] == "Routine"


def test_approval_metadata_is_not_enough_while_global_gate_is_disabled():
    approved = {
        "classification_status": "APPROVED",
        "protocol_name": "Reviewed protocol",
        "protocol_version": "v1",
        "approval_reference": "review-123",
        "approved_by": "doctor-1",
        "approved_at": "2026-12-19T00:00:00Z",
        "urgency_level": "Urgent",
    }

    result = visibility.prepare_triage_result_for_display(approved)

    assert visibility.CLASSIFICATION_ENABLED is False
    assert result["classification_status"] == "PENDING_CLINICAL_APPROVAL"
    assert result["urgency_level"] is None


def test_approved_display_requires_complete_protocol_and_reviewer_evidence(monkeypatch):
    monkeypatch.setattr(visibility, "CLASSIFICATION_ENABLED", True)
    complete = {
        "classification_status": "APPROVED",
        "protocol_name": "Reviewed protocol",
        "protocol_version": "v1",
        "approval_reference": "review-123",
        "approved_by": "doctor-1",
        "approved_at": "2026-12-19T00:00:00Z",
        "urgency_level": "Urgent",
    }

    assert visibility.is_approved_final_classification(complete)
    assert visibility.prepare_triage_result_for_display(complete)["urgency_level"] == "Urgent"

    incomplete = {**complete, "approval_reference": ""}
    hidden = visibility.prepare_triage_result_for_display(incomplete)
    assert hidden["classification_status"] == "PENDING_CLINICAL_APPROVAL"
    assert hidden["urgency_level"] is None
