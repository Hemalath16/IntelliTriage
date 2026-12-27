import unittest
from types import SimpleNamespace
from unittest.mock import patch
from uuid import UUID

from flask import Flask

from routes import ml_demo_prediction
from app import app as application


PATIENT_ID = str(UUID("11111111-1111-4111-8111-111111111111"))
VISIT_ID = str(UUID("22222222-2222-4222-8222-222222222222"))
ASSESSMENT_ID = str(UUID("44444444-4444-4444-8444-444444444444"))


class FakeQuery:
    def __init__(self, table_name, database):
        self.table_name = table_name
        self.database = database
        self.inserted = None
        self.filters = {}

    def select(self, *_args, **_kwargs):
        return self

    def eq(self, column, value):
        self.filters[column] = value
        return self

    def is_(self, column, value):
        self.filters[column] = value
        return self

    def order(self, *_args, **_kwargs):
        return self

    def limit(self, *_args, **_kwargs):
        return self

    def insert(self, record):
        self.inserted = record
        self.database.saved_record = record
        return self

    def execute(self):
        if (
            self.table_name == "assessment_sessions"
            and self.database.fail_assessment_session_select
        ):
            raise FakeDatabaseError("permission denied for table assessment_sessions")
        records = {
            "patients": [{
                "id": PATIENT_ID,
                "patient_code": "TEST-1",
                "first_name": "Test",
                "last_name": "Patient",
            }],
            "visits": [{
                "id": VISIT_ID,
                "patient_id": PATIENT_ID,
                "chief_complaint": self.database.chief_complaint,
                "visit_type": "OUTPATIENT",
                "created_at": "2026-12-18T00:00:00+00:00",
            }],
            "patient_symptoms": [{
                "visit_id": VISIT_ID,
                "assessment_session_id": ASSESSMENT_ID,
                "symptom_name": self.database.symptom_name,
                "description": "Test symptom",
                "duration": "1 day",
                "severity": "mild",
                "onset_date": "2026-12-17",
                "created_at": "2026-12-18T00:00:00+00:00",
            }],
            "vital_signs": [],
            "assessment_sessions": self.database.assessment_sessions,
            "triage_assessments": self.database.triage_assessments,
        }
        if self.table_name == "disease_prediction_demo_results":
            if self.database.fail_prediction_insert:
                raise FakeDatabaseError(
                    "permission denied for table disease_prediction_demo_results"
                )
            if self.inserted is not None:
                return SimpleNamespace(data=[{"id": "saved-prediction-1", **self.inserted}])
            matching = [
                row for row in self.database.prediction_rows
                if all(str(row.get(key) or "") == str(value) for key, value in self.filters.items())
            ]
            return SimpleNamespace(data=matching)
        table_records = records.get(self.table_name, [])
        if self.table_name in {"assessment_sessions", "triage_assessments", "patient_symptoms", "vital_signs"}:
            table_records = [
                row for row in table_records
                if all(str(row.get(key) or "") == str(value) for key, value in self.filters.items())
            ]
        matching = table_records
        return SimpleNamespace(data=matching)


class FakeClient:
    def __init__(
        self,
        fail_prediction_insert=False,
        fail_assessment_session_select=False,
        symptom_name="Headache",
        chief_complaint="Headache",
        prediction_rows=None,
        assessment_sessions=None,
        triage_assessments=None,
    ):
        self.saved_record = None
        self.fail_prediction_insert = fail_prediction_insert
        self.fail_assessment_session_select = fail_assessment_session_select
        self.symptom_name = symptom_name
        self.chief_complaint = chief_complaint
        self.prediction_rows = prediction_rows or []
        self.assessment_sessions = assessment_sessions or [{
            "id": ASSESSMENT_ID,
            "patient_id": PATIENT_ID,
            "visit_id": VISIT_ID,
            "session_status": "OPEN",
        }]
        self.triage_assessments = triage_assessments or []

    def table(self, table_name):
        return FakeQuery(table_name, self)


class FakeDatabaseError(Exception):
    code = "42501"


class TestMlDemoPredictionIntegration(unittest.TestCase):
    def setUp(self):
        app = Flask(__name__)
        app.register_blueprint(ml_demo_prediction.ml_demo_prediction_bp)
        self.client = app.test_client()

    def test_prediction_route_is_registered_and_cors_allows_local_frontend_origins(self):
        rules = [
            rule for rule in application.url_map.iter_rules()
            if rule.rule == "/api/ml-demo/predict"
        ]
        self.assertEqual(len(rules), 1)
        self.assertIn("POST", rules[0].methods)

        client = application.test_client()
        for origin in ("http://localhost:5173", "http://127.0.0.1:5173"):
            response = client.options(
                "/api/ml-demo/predict",
                headers={
                    "Origin": origin,
                    "Access-Control-Request-Method": "POST",
                    "Access-Control-Request-Headers": "authorization,content-type",
                },
            )
            self.assertIn(response.status_code, (200, 204))
            self.assertEqual(response.headers.get("Access-Control-Allow-Origin"), origin)

    def test_supported_symptom_endpoint_cors_preflight_and_auth_error_headers(self):
        rules = [
            rule for rule in application.url_map.iter_rules()
            if rule.rule == "/api/ml-demo/supported-symptoms"
        ]
        self.assertEqual(len(rules), 1)
        self.assertIn("GET", rules[0].methods)

        client = application.test_client()
        for origin in ("http://localhost:5173", "http://127.0.0.1:5173"):
            preflight = client.options(
                "/api/ml-demo/supported-symptoms",
                headers={
                    "Origin": origin,
                    "Access-Control-Request-Method": "GET",
                    "Access-Control-Request-Headers": "authorization,content-type",
                },
            )
            self.assertIn(preflight.status_code, (200, 204))
            self.assertEqual(preflight.headers.get("Access-Control-Allow-Origin"), origin)
            self.assertIn("GET", preflight.headers.get("Access-Control-Allow-Methods", ""))
            allowed_headers = preflight.headers.get("Access-Control-Allow-Headers", "").lower()
            self.assertIn("authorization", allowed_headers)
            self.assertIn("content-type", allowed_headers)

            unauthorized = client.get(
                "/api/ml-demo/supported-symptoms",
                headers={"Origin": origin},
            )
            self.assertEqual(unauthorized.status_code, 401)
            self.assertEqual(unauthorized.headers.get("Access-Control-Allow-Origin"), origin)
            self.assertEqual(unauthorized.get_json()["error"], "Authentication token is missing")

    def test_pending_referral_summary_cors_preflight_and_auth_error_headers(self):
        route = "/api/doctor/assignments/<assignment_id>/referral-summary"
        path = "/api/doctor/assignments/20000000-0000-0000-0000-000000000001/referral-summary"
        rules = [rule for rule in application.url_map.iter_rules() if rule.rule == route]
        self.assertEqual(len(rules), 1)
        self.assertIn("GET", rules[0].methods)

        client = application.test_client()
        health = client.get("/api/health")
        self.assertEqual(health.status_code, 200)

        for origin in ("http://localhost:5173", "http://127.0.0.1:5173"):
            preflight = client.options(
                path,
                headers={
                    "Origin": origin,
                    "Access-Control-Request-Method": "GET",
                    "Access-Control-Request-Headers": "authorization,content-type",
                },
            )
            self.assertIn(preflight.status_code, (200, 204))
            self.assertEqual(preflight.headers.get("Access-Control-Allow-Origin"), origin)
            self.assertIn("GET", preflight.headers.get("Access-Control-Allow-Methods", ""))
            allowed_headers = preflight.headers.get("Access-Control-Allow-Headers", "").lower()
            self.assertIn("authorization", allowed_headers)
            self.assertIn("content-type", allowed_headers)

            unauthorized = client.get(path, headers={"Origin": origin})
            self.assertEqual(unauthorized.status_code, 401)
            self.assertEqual(unauthorized.headers.get("Access-Control-Allow-Origin"), origin)

    def test_prediction_uses_symptoms_from_selected_visit_and_assessment(self):
        database = FakeClient(symptom_name="Skin Rash", chief_complaint="Unmapped complaint")
        user = SimpleNamespace(id="33333333-3333-4333-8333-333333333333")
        staff_context = (user, "nurse", (database, None), None)
        prediction = {
            "model_version": "test-model-v1",
            "feature_schema_version": "test-features-v1",
            "score_type": "research_score",
            "prediction_output": [{"condition": "Candidate A", "model_score": 0.7}],
            "recognized_symptoms": ["skin rash"],
            "unmapped_symptoms": [],
            "notice": "Research candidates only.",
            "limitations": [],
        }

        with (
            patch.object(ml_demo_prediction, "_staff_context", return_value=staff_context),
            patch.object(ml_demo_prediction, "predict_from_symptoms", return_value=prediction) as predict,
            patch.object(ml_demo_prediction, "get_sparse_model_metadata", return_value={
                "model_version": "test-model-v1",
                "feature_schema_version": "test-features-v1",
            }),
        ):
            response = self.client.post(
                "/api/ml-demo/predict",
                json={"patient_id": PATIENT_ID, "visit_id": VISIT_ID, "assessment_id": ASSESSMENT_ID},
            )

        self.assertEqual(response.status_code, 201)
        predict.assert_called_once_with("Unmapped complaint", ["Skin Rash"])
        self.assertEqual(database.saved_record["assessment_session_id"], ASSESSMENT_ID)
        self.assertEqual(database.saved_record["input_features"]["reported_symptom_names"], ["Skin Rash"])

    def test_supported_symptom_vocabulary_endpoint_returns_active_terms(self):
        staff_context = (SimpleNamespace(id="33333333-3333-4333-8333-333333333333"), "nurse", (None, None), None)
        with (
            patch.object(ml_demo_prediction, "_staff_context", return_value=staff_context),
            patch.object(ml_demo_prediction, "get_supported_symptom_names", return_value=["Headache", "SkinRash"]),
        ):
            response = self.client.get("/api/ml-demo/supported-symptoms")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["symptoms"], ["Headache", "SkinRash"])

    def test_prediction_is_generated_and_persisted_with_research_metadata(self):
        database = FakeClient()
        user = SimpleNamespace(id="33333333-3333-4333-8333-333333333333")
        staff_context = (user, "nurse", (database, None), None)
        prediction = {
            "model_version": "test-model-v1",
            "feature_schema_version": "test-features-v1",
            "score_type": "research_score",
            "prediction_output": [{
                "condition": "Headache disorder",
                "model_score": 0.5,
            }],
            "recognized_symptoms": ["headache"],
            "unmapped_symptoms": [],
            "notice": "Research candidates only.",
            "limitations": ["Test fixture."],
        }

        with (
            patch.object(ml_demo_prediction, "_staff_context", return_value=staff_context),
            patch.object(ml_demo_prediction, "predict_from_symptoms", return_value=prediction),
            patch.object(ml_demo_prediction, "get_sparse_model_metadata", return_value={
                "model_version": "test-model-v1",
                "feature_schema_version": "test-features-v1",
            }),
        ):
            response = self.client.post(
                "/api/ml-demo/predict",
                json={"patient_id": PATIENT_ID, "visit_id": VISIT_ID, "assessment_session_id": ASSESSMENT_ID},
            )

        self.assertEqual(response.status_code, 201)
        body = response.get_json()
        self.assertEqual(body["saved_record"]["id"], "saved-prediction-1")
        self.assertEqual(body["mode"], "RESEARCH_ONLY")
        self.assertEqual(body["prediction_output"], prediction["prediction_output"])
        self.assertEqual(database.saved_record["patient_id"], PATIENT_ID)
        self.assertEqual(database.saved_record["visit_id"], VISIT_ID)
        self.assertEqual(database.saved_record["created_by"], user.id)
        self.assertEqual(
            database.saved_record["input_snapshot_version"],
            "intellitriage-prediction-input-snapshot-v1",
        )

    def test_permission_error_identifies_restart_and_includes_database_code(self):
        database = FakeClient(fail_prediction_insert=True)
        user = SimpleNamespace(id="33333333-3333-4333-8333-333333333333")
        staff_context = (user, "nurse", (database, None), None)
        prediction = {
            "model_version": "test-model-v1",
            "feature_schema_version": "test-features-v1",
            "score_type": "research_score",
            "prediction_output": [{"condition": "Headache disorder", "model_score": 0.5}],
            "recognized_symptoms": ["headache"],
            "unmapped_symptoms": [],
            "notice": "Research candidates only.",
            "limitations": ["Test fixture."],
        }

        with (
            patch.object(ml_demo_prediction, "_staff_context", return_value=staff_context),
            patch.object(ml_demo_prediction, "predict_from_symptoms", return_value=prediction),
            patch.object(ml_demo_prediction, "get_sparse_model_metadata", return_value={
                "model_version": "test-model-v1",
                "feature_schema_version": "test-features-v1",
            }),
        ):
            response = self.client.post(
                "/api/ml-demo/predict",
                json={"patient_id": PATIENT_ID, "visit_id": VISIT_ID, "assessment_session_id": ASSESSMENT_ID},
            )

        self.assertEqual(response.status_code, 403)
        body = response.get_json()
        self.assertEqual(body["error_code"], "42501")
        self.assertIn("Restart Flask", body["error"])

    def test_assessment_session_permission_error_identifies_missing_service_grant(self):
        database = FakeClient(fail_assessment_session_select=True)
        user = SimpleNamespace(id="33333333-3333-4333-8333-333333333333")
        staff_context = (user, "nurse", (database, None), None)

        with patch.object(ml_demo_prediction, "_staff_context", return_value=staff_context):
            response = self.client.post(
                "/api/ml-demo/predict",
                json={
                    "patient_id": PATIENT_ID,
                    "visit_id": VISIT_ID,
                    "assessment_id": ASSESSMENT_ID,
                },
            )

        self.assertEqual(response.status_code, 403)
        body = response.get_json()
        self.assertEqual(body["error_code"], "42501")
        self.assertIn("assessment_sessions", body["error"])
        self.assertIn("SELECT grant", body["error"])

    def test_real_sparse_model_prediction_is_saved_through_the_api_route(self):
        """Exercise the trained model and prediction insert without live patient data."""
        database = FakeClient()
        user = SimpleNamespace(id="33333333-3333-4333-8333-333333333333")
        staff_context = (user, "nurse", (database, None), None)

        with patch.object(
            ml_demo_prediction, "_staff_context", return_value=staff_context
        ):
            response = self.client.post(
                "/api/ml-demo/predict",
                json={"patient_id": PATIENT_ID, "visit_id": VISIT_ID, "assessment_session_id": ASSESSMENT_ID},
            )

        self.assertEqual(response.status_code, 201)
        body = response.get_json()
        self.assertEqual(body["mode"], "RESEARCH_ONLY")
        self.assertEqual(
            body["score_type"],
            "logistic_regression_score_not_clinically_calibrated_probability",
        )
        self.assertEqual(len(body["prediction_output"]), 3)
        self.assertEqual(body["recognized_symptoms"], ["headache"])
        self.assertEqual(
            database.saved_record["input_features"]["model_input_type"],
            "symptom_names_only",
        )
        self.assertEqual(
            database.saved_record["input_snapshot"]["context_only_not_model_input"]["vital_signs"],
            None,
        )

    def test_latest_saved_prediction_can_be_restored_for_selected_session(self):
        saved = {
            "id": "saved-prediction-1",
            "patient_id": PATIENT_ID,
            "visit_id": VISIT_ID,
            "assessment_session_id": ASSESSMENT_ID,
            "prediction_output": [{"condition": "Headache disorder", "model_score": 0.5}],
            "model_version": "test-model-v1",
            "feature_schema_version": "test-features-v1",
            "mode": "RESEARCH_ONLY",
            "score_type": "research_score",
            "created_at": "2026-12-18T00:00:00+00:00",
            "input_snapshot": {"assessment_id": ASSESSMENT_ID, "reported_symptoms": ["headache"]},
        }
        database = FakeClient(prediction_rows=[saved])
        staff_context = (
            SimpleNamespace(id="33333333-3333-4333-8333-333333333333"),
            "nurse",
            (database, None),
            None,
        )

        with patch.object(ml_demo_prediction, "_staff_context", return_value=staff_context):
            response = self.client.get(
                "/api/ml-demo/predictions/latest",
                query_string={
                    "patient_id": PATIENT_ID,
                    "visit_id": VISIT_ID,
                    "assessment_session_id": ASSESSMENT_ID,
                },
            )

        self.assertEqual(response.status_code, 200)
        restored = response.get_json()["prediction"]
        self.assertEqual(restored["saved_record"]["id"], saved["id"])
        self.assertEqual(restored["prediction_output"], saved["prediction_output"])
        self.assertNotIn("input_snapshot", restored)

    def test_latest_saved_prediction_returns_null_when_visit_has_no_record(self):
        database = FakeClient()
        staff_context = (
            SimpleNamespace(id="33333333-3333-4333-8333-333333333333"),
            "nurse",
            (database, None),
            None,
        )

        with patch.object(ml_demo_prediction, "_staff_context", return_value=staff_context):
            response = self.client.get(
                "/api/ml-demo/predictions/latest",
                query_string={"patient_id": PATIENT_ID, "visit_id": VISIT_ID},
            )

        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.get_json()["prediction"])

    def test_latest_prediction_is_scoped_to_selected_assessment_session(self):
        current_session_id = ASSESSMENT_ID
        other_session_id = "55555555-5555-4555-8555-555555555555"
        common = {
            "patient_id": PATIENT_ID,
            "visit_id": VISIT_ID,
            "model_version": "test-model-v1",
            "feature_schema_version": "test-features-v1",
            "mode": "RESEARCH_ONLY",
            "score_type": "research_score",
            "created_at": "2026-12-18T00:00:00+00:00",
        }
        database = FakeClient(
            prediction_rows=[
                {
                    **common,
                    "id": "other-session-prediction",
                    "assessment_session_id": other_session_id,
                    "prediction_output": [{"condition": "Old result"}],
                    "input_snapshot": {"assessment_id": other_session_id},
                },
                {
                    **common,
                    "id": "current-session-prediction",
                    "assessment_session_id": current_session_id,
                    "prediction_output": [{"condition": "Current result"}],
                    "input_snapshot": {"assessment_id": current_session_id},
                },
            ],
            assessment_sessions=[{
                "id": current_session_id,
                "patient_id": PATIENT_ID,
                "visit_id": VISIT_ID,
            }],
        )
        staff_context = (
            SimpleNamespace(id="33333333-3333-4333-8333-333333333333"),
            "nurse",
            (database, None),
            None,
        )

        with patch.object(ml_demo_prediction, "_staff_context", return_value=staff_context):
            response = self.client.get(
                "/api/ml-demo/predictions/latest",
                query_string={
                    "patient_id": PATIENT_ID,
                    "visit_id": VISIT_ID,
                    "assessment_id": current_session_id,
                },
            )

        self.assertEqual(response.status_code, 200)
        restored = response.get_json()["prediction"]
        self.assertEqual(restored["saved_record"]["id"], "current-session-prediction")
        self.assertEqual(
            restored["prediction_output"][0]["condition"],
            "Current result",
        )

    def test_unmapped_symptoms_return_actionable_validation_error_without_insert(self):
        database = FakeClient(
            symptom_name="Unsupported test symptom",
            chief_complaint="Unmapped test complaint",
        )
        user = SimpleNamespace(id="33333333-3333-4333-8333-333333333333")
        staff_context = (user, "nurse", (database, None), None)

        with patch.object(
            ml_demo_prediction, "_staff_context", return_value=staff_context
        ):
            response = self.client.post(
                "/api/ml-demo/predict",
                json={"patient_id": PATIENT_ID, "visit_id": VISIT_ID, "assessment_session_id": ASSESSMENT_ID},
            )

        self.assertEqual(response.status_code, 422)
        self.assertEqual(
            response.get_json()["prediction_status"],
            "INSUFFICIENT_OR_UNMAPPED_SYMPTOMS",
        )
        self.assertIsNone(database.saved_record)


if __name__ == "__main__":
    unittest.main()
