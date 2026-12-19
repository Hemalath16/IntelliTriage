from types import SimpleNamespace

from flask import Flask

from routes import triage


def test_save_route_rejects_completed_engine_output_while_release_is_disabled(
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
        lambda _user: (object(), "nurse"),
    )
    monkeypatch.setattr(
        triage,
        "evaluate_saved_visit",
        lambda *_args: {
            "evaluation_status": "completed",
            "urgency_level": "Routine",
            "possible_conditions": [],
            "red_flags": [],
            "missing_information": [],
            "explanation": {
                "summary": "test",
                "clinical_rule_explanation": "test",
            },
        },
    )
    monkeypatch.setattr(triage, "CLASSIFICATION_ENABLED", False)

    app = Flask(__name__)
    app.register_blueprint(triage.triage_bp)
    response = app.test_client().post(
        "/api/triage/assessments",
        json={
            "patient_id": "cfe9ae2f-5b0c-4f41-a53d-7ac2a4bd7986",
            "visit_id": "5e111098-c2b1-44a5-93ba-707a6a41a4bf",
            "assessment_id": "5e797d9a-83b6-494d-94ad-225653bc23dc",
        },
    )

    assert response.status_code == 409
    payload = response.get_json()
    assert payload["classification_status"] == "PENDING_CLINICAL_APPROVAL"
    assert payload["urgency_level"] is None
    assert payload["triage_result"]["urgency_level"] is None
