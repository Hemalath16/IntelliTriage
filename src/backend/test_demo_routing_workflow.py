import unittest
from types import SimpleNamespace
from unittest.mock import patch

from flask import Flask

from routes import demo_routing, doctor_routing, ml_demo_prediction, prediction_feedback


NURSE_ID = "10000000-0000-0000-0000-000000000001"
DOCTOR_ID = "10000000-0000-0000-0000-000000000002"
PATIENT_ID = "10000000-0000-0000-0000-000000000003"
VISIT_ID = "10000000-0000-0000-0000-000000000004"
SESSION_ID = "10000000-0000-0000-0000-000000000005"
PREDICTION_ID = "10000000-0000-0000-0000-000000000006"
ASSIGNMENT_ID = "10000000-0000-0000-0000-000000000007"


class FakeQuery:
    def __init__(self, database, table):
        self.database = database
        self.table_name = table
        self.filters = []
        self.action = "select"
        self.payload = None
        self.single = False

    def select(self, *_args, **_kwargs):
        return self

    def eq(self, key, value):
        self.filters.append((key, "eq", value))
        return self

    def in_(self, key, values):
        self.filters.append((key, "in", set(values)))
        return self

    def order(self, *_args, **_kwargs):
        return self

    def limit(self, *_args, **_kwargs):
        return self

    def maybe_single(self):
        self.single = True
        return self

    def insert(self, payload):
        self.action, self.payload = "insert", payload
        return self

    def update(self, payload):
        self.action, self.payload = "update", payload
        return self

    def delete(self):
        self.action = "delete"
        return self

    def _matches(self, row):
        for key, operation, value in self.filters:
            if operation == "eq" and row.get(key) != value:
                return False
            if operation == "in" and row.get(key) not in value:
                return False
        return True

    def execute(self):
        rows = self.database.tables.setdefault(self.table_name, [])
        if self.action == "insert":
            payloads = self.payload if isinstance(self.payload, list) else [self.payload]
            inserted_rows = []
            for payload in payloads:
                inserted = dict(payload)
                inserted.setdefault("id", ASSIGNMENT_ID)
                rows.append(inserted)
                inserted_rows.append(inserted)
            return SimpleNamespace(data=inserted_rows)
        if self.action == "update":
            changed = []
            for row in rows:
                if self._matches(row):
                    row.update(self.payload)
                    changed.append(row)
            return SimpleNamespace(data=changed)
        if self.action == "delete":
            removed = [row for row in rows if self._matches(row)]
            self.database.tables[self.table_name] = [row for row in rows if not self._matches(row)]
            return SimpleNamespace(data=removed)
        found = [row for row in rows if self._matches(row)]
        return SimpleNamespace(data=(found[0] if found else None) if self.single else found)


class FakeDatabase:
    def __init__(self, tables):
        self.tables = tables

    def table(self, name):
        return FakeQuery(self, name)


def demo_database():
    return FakeDatabase({
        "demo_specialty_routes": [{
            "id": "route-1", "presentation_key": "bronchial_asthma",
            "display_name": "Bronchial Asthma", "department": "Pulmonology (Demo)",
            "speciality": "Pulmonology", "is_active": True,
        }],
        "staff_profiles": [{
            "user_id": DOCTOR_ID, "full_name": "Test Pulmonologist",
            "specialization": "Pulmonology", "role": "doctor",
            "approval_status": "approved",
        }],
        "user_roles": [{"user_id": DOCTOR_ID, "role": "doctor"}],
        "doctor_availability": [{
            "doctor_user_id": DOCTOR_ID, "availability_status": "AVAILABLE",
        }],
        "doctor_schedules": [{
            "doctor_user_id": DOCTOR_ID, "day_of_week": 1,
            "start_time": "09:00:00", "end_time": "17:00:00",
            "timezone": "Asia/Kolkata", "is_active": True,
        }],
        "doctor_assignments": [],
        "patients": [{"id": PATIENT_ID, "patient_code": "DEMO-1", "first_name": "Test", "last_name": "Patient"}],
        "visits": [{"id": VISIT_ID, "patient_id": PATIENT_ID, "chief_complaint": "Cough", "visit_type": "demo", "created_at": "2026-12-19T00:00:00Z"}],
        "assessment_sessions": [{"id": SESSION_ID, "patient_id": PATIENT_ID, "visit_id": VISIT_ID, "session_status": "OPEN"}],
        "triage_assessments": [],
        "disease_prediction_demo_results": [{
            "id": PREDICTION_ID, "patient_id": PATIENT_ID, "visit_id": VISIT_ID,
            "assessment_session_id": SESSION_ID,
            "prediction_output": [{"condition": "Bronchial Asthma", "model_score": 0.4}],
            "model_version": "test-model", "input_snapshot_version": "v1",
            "created_at": "2026-12-19T00:00:00Z",
        }],
        "disease_prediction_feedback": [],
    })


class AcademicDemoRoutingWorkflowTests(unittest.TestCase):
    def setUp(self):
        app = Flask(__name__)
        app.register_blueprint(demo_routing.demo_routing_bp)
        app.register_blueprint(doctor_routing.doctor_routing_bp)
        app.register_blueprint(ml_demo_prediction.ml_demo_prediction_bp)
        app.register_blueprint(prediction_feedback.prediction_feedback_bp)
        self.client = app.test_client()
        self.database = demo_database()
        self.nurse = SimpleNamespace(id=NURSE_ID)
        self.doctor = SimpleNamespace(id=DOCTOR_ID)
        self.nurse_context = (self.nurse, "nurse", {}, self.database, None)
        self.doctor_context = (self.doctor, "doctor", self.database, None)

    def test_demo_mapping_recommends_matching_available_doctor_even_if_other_candidates_unmapped(self):
        with (
            patch.object(demo_routing, "_staff_context", return_value=self.nurse_context),
            patch.object(demo_routing, "schedule_is_active", return_value=True),
        ):
            response = self.client.post(
                "/api/nurse/demo-routing/recommendations/batch",
                json={"candidates": [
                    {"presentation_key": "Bronchial Asthma", "display_name": "Bronchial Asthma"},
                    {"presentation_key": "Heart Attack", "display_name": "Heart Attack"},
                ]},
            )

        self.assertEqual(response.status_code, 200)
        body = response.get_json()
        self.assertEqual(body["routing_mode"], "ACADEMIC_DEMO_ONLY")
        self.assertEqual(body["mapping_completeness"], "PARTIAL")
        self.assertEqual(body["candidate_results"][0]["mapping_status"], "DEMO_CONFIGURED")
        group = body["recommendation_groups"][0]
        self.assertEqual(group["speciality"], "Pulmonology")
        self.assertEqual(group["available_doctors"][0]["user_id"], DOCTOR_ID)
        self.assertTrue(group["demo_only"])
        self.assertEqual(body["candidate_results"][1]["status_message"], "No academic demo doctor mapping is configured for this disease.")

    def test_nurse_directory_lists_active_academic_mapping_and_currently_eligible_doctor(self):
        self.database.tables["demo_specialty_routes"][0]["doctor_user_id"] = DOCTOR_ID
        with (
            patch.object(demo_routing, "_staff_context", return_value=self.nurse_context),
            patch.object(demo_routing, "schedule_is_active", return_value=True),
        ):
            response = self.client.get("/api/nurse/demo-routing/mapped-doctors")
        self.assertEqual(response.status_code, 200)
        body = response.get_json()
        self.assertEqual(body["directory_status"], "ACTIVE_MAPPINGS")
        self.assertEqual(body["active_mapping_count"], 1)
        self.assertEqual(body["doctors"][0]["user_id"], DOCTOR_ID)
        self.assertEqual(body["doctors"][0]["mapped_diseases"], ["Bronchial Asthma"])
        self.assertEqual(body["doctors"][0]["mapped_departments"], ["Pulmonology (Demo)"])
        self.assertEqual(body["doctors"][0]["approval_status"], "approved")
        self.assertEqual(body["doctors"][0]["eligibility_status"], "MAPPED_AND_ELIGIBLE")

    def test_nurse_directory_uses_saved_doctor_user_id_for_named_mapping(self):
        self.database.tables["demo_specialty_routes"][0]["doctor_user_id"] = DOCTOR_ID
        other_id = "10000000-0000-0000-0000-000000000026"
        self.database.tables["staff_profiles"].append({
            "user_id": other_id, "full_name": "Other Pulmonologist", "specialization": "Pulmonology",
            "role": "doctor", "approval_status": "approved",
        })
        self.database.tables["user_roles"].append({"user_id": other_id, "role": "doctor"})
        self.database.tables["doctor_availability"].append({"doctor_user_id": other_id, "availability_status": "AVAILABLE"})
        self.database.tables["doctor_schedules"].append({
            "doctor_user_id": other_id, "day_of_week": 1, "start_time": "09:00:00",
            "end_time": "17:00:00", "timezone": "Asia/Kolkata", "is_active": True,
        })
        with (
            patch.object(demo_routing, "_staff_context", return_value=self.nurse_context),
            patch.object(demo_routing, "schedule_is_active", return_value=True),
        ):
            response = self.client.get("/api/nurse/demo-routing/mapped-doctors")
        self.assertEqual(response.status_code, 200)
        body = response.get_json()
        self.assertEqual([doctor["user_id"] for doctor in body["doctors"]], [DOCTOR_ID])
        self.assertFalse(body["doctors"][0]["mappings"][0]["legacy_specialty_mapping"])

    def test_nurse_directory_keeps_mapping_visible_when_doctor_is_unavailable(self):
        self.database.tables["demo_specialty_routes"][0]["doctor_user_id"] = DOCTOR_ID
        self.database.tables["doctor_availability"][0]["availability_status"] = "BUSY"
        with (
            patch.object(demo_routing, "_staff_context", return_value=self.nurse_context),
            patch.object(demo_routing, "schedule_is_active", return_value=True),
        ):
            response = self.client.get("/api/nurse/demo-routing/mapped-doctors")
        self.assertEqual(response.status_code, 200)
        doctor = response.get_json()["doctors"][0]
        self.assertEqual(doctor["user_id"], DOCTOR_ID)
        self.assertEqual(doctor["availability_status"], "BUSY")
        self.assertEqual(doctor["eligibility_status"], "MAPPED_BUT_UNAVAILABLE")

    def test_nurse_directory_excludes_unapproved_and_role_mismatched_profiles(self):
        self.database.tables["demo_specialty_routes"][0]["doctor_user_id"] = DOCTOR_ID
        unapproved_id = "10000000-0000-0000-0000-000000000024"
        no_role_id = "10000000-0000-0000-0000-000000000025"
        for doctor_id, name, status in ((unapproved_id, "Pending", "pending"), (no_role_id, "Wrong role", "approved")):
            self.database.tables["staff_profiles"].append({
                "user_id": doctor_id, "full_name": name, "specialization": "Pulmonology",
                "role": "doctor", "approval_status": status,
            })
        with patch.object(demo_routing, "_staff_context", return_value=self.nurse_context):
            response = self.client.get("/api/nurse/demo-routing/mapped-doctors")
        self.assertEqual(response.status_code, 200)
        body = response.get_json()
        self.assertEqual([doctor["user_id"] for doctor in body["doctors"]], [DOCTOR_ID])

    def test_nurse_directory_empty_only_when_no_active_academic_mapping_exists(self):
        with patch.object(demo_routing, "_staff_context", return_value=self.nurse_context):
            active = self.client.get("/api/nurse/demo-routing/mapped-doctors")
            self.database.tables["demo_specialty_routes"][0]["is_active"] = False
            empty = self.client.get("/api/nurse/demo-routing/mapped-doctors")
        self.assertEqual(active.get_json()["directory_status"], "ACTIVE_MAPPINGS")
        self.assertEqual(empty.get_json()["directory_status"], "NO_ACTIVE_MAPPINGS")
        self.assertEqual(empty.get_json()["doctors"], [])

    def test_named_doctor_mapping_limits_nurse_recommendations_to_that_doctor(self):
        other_id = "10000000-0000-0000-0000-000000000023"
        self.database.tables["demo_specialty_routes"] = [{
            "id": "route-named", "presentation_key": "bronchial_asthma",
            "display_name": "Bronchial Asthma", "department": "Pulmonology (Demo)",
            "speciality": "Pulmonology", "doctor_user_id": DOCTOR_ID, "is_active": True,
        }]
        self.database.tables["staff_profiles"].append({
            "user_id": other_id, "full_name": "Other Pulmonologist", "specialization": "Pulmonology",
            "role": "doctor", "approval_status": "approved",
        })
        self.database.tables["doctor_availability"].append({"doctor_user_id": other_id, "availability_status": "AVAILABLE"})
        self.database.tables["doctor_schedules"].append({
            "doctor_user_id": other_id, "day_of_week": 1, "start_time": "09:00:00",
            "end_time": "17:00:00", "timezone": "Asia/Kolkata", "is_active": True,
        })
        with (
            patch.object(demo_routing, "_staff_context", return_value=self.nurse_context),
            patch.object(demo_routing, "schedule_is_active", return_value=True),
        ):
            response = self.client.post("/api/nurse/demo-routing/recommendations/batch", json={"candidates": ["Bronchial Asthma"]})
        self.assertEqual(response.status_code, 200)
        available = response.get_json()["recommendation_groups"][0]["available_doctors"]
        self.assertEqual([doctor["user_id"] for doctor in available], [DOCTOR_ID])

    def test_mapping_exists_but_no_matching_specialty_doctor_returns_exact_status(self):
        self.database.tables["demo_specialty_routes"] = [{
            "id": "route-cardiology", "presentation_key": "diabetes",
            "display_name": "Diabetes", "department": "Existing demo department",
            "speciality": "Cardiology", "is_active": True,
        }]
        with patch.object(demo_routing, "_staff_context", return_value=self.nurse_context):
            response = self.client.post(
                "/api/nurse/demo-routing/recommendations/batch",
                json={"candidates": ["Diabetes"]},
            )
        self.assertEqual(response.status_code, 200)
        body = response.get_json()
        self.assertEqual(body["candidate_results"][0]["recommendation_status"], "NO_ELIGIBLE_DOCTOR")
        self.assertEqual(body["candidate_results"][0]["status_message"], "No matching doctor is currently available.")
        self.assertEqual(body["recommendation_groups"][0]["available_doctors"], [])

    def test_inactive_demo_mapping_is_not_used_for_recommendations(self):
        self.database.tables["demo_specialty_routes"][0]["is_active"] = False
        with patch.object(demo_routing, "_staff_context", return_value=self.nurse_context):
            response = self.client.post(
                "/api/nurse/demo-routing/recommendations/batch",
                json={"candidates": ["Bronchial Asthma"]},
            )
        self.assertEqual(response.status_code, 200)
        body = response.get_json()
        self.assertEqual(body["candidate_results"][0]["mapping_status"], "AWAITING_DEMO_MAPPING")
        self.assertEqual(body["recommendation_groups"], [])

    def test_busy_doctor_with_active_schedule_is_not_recommended(self):
        self.database.tables["doctor_availability"][0]["availability_status"] = "BUSY"
        with (
            patch.object(demo_routing, "_staff_context", return_value=self.nurse_context),
            patch.object(demo_routing, "schedule_is_active", return_value=True),
        ):
            response = self.client.post(
                "/api/nurse/demo-routing/recommendations/batch",
                json={"candidates": ["Bronchial Asthma"]},
            )
        self.assertEqual(response.status_code, 200)
        body = response.get_json()
        self.assertEqual(body["candidate_results"][0]["recommendation_status"], "NO_ELIGIBLE_DOCTOR")
        self.assertEqual(body["recommendation_groups"][0]["available_doctors"], [])

    def test_demo_mapping_still_lists_matching_doctor_when_schedule_is_inactive(self):
        with (
            patch.object(demo_routing, "_staff_context", return_value=self.nurse_context),
            patch.object(demo_routing, "schedule_is_active", return_value=False),
        ):
            response = self.client.post(
                "/api/nurse/demo-routing/recommendations/batch",
                json={"candidates": ["bronchial_asthma"]},
            )

        self.assertEqual(response.status_code, 200)
        group = response.get_json()["recommendation_groups"][0]
        self.assertEqual(group["available_doctors"], [])
        self.assertEqual(group["other_doctors"][0]["user_id"], DOCTOR_ID)
        self.assertEqual(group["other_doctors"][0]["availability_status"], "AVAILABLE")
        self.assertFalse(group["other_doctors"][0]["schedule_active_now"])

    def test_demo_assignment_links_exact_session_prediction_and_nurse_sees_same_row(self):
        with (
            patch.object(demo_routing, "_staff_context", return_value=self.nurse_context),
            patch.object(demo_routing, "schedule_is_active", return_value=True),
        ):
            response = self.client.post(
                "/api/nurse/demo-routing/assignments",
                json={
                    "patient_id": PATIENT_ID, "visit_id": VISIT_ID,
                    "assessment_id": SESSION_ID, "assessment_session_id": SESSION_ID,
                    "doctor_user_id": DOCTOR_ID, "presentation_keys": ["bronchial_asthma"],
                    "speciality": "Pulmonology", "department": "Pulmonology (Demo)",
                },
            )

        self.assertEqual(response.status_code, 201)
        created = response.get_json()["assignment"]
        self.assertEqual(created["assessment_session_id"], SESSION_ID)
        self.assertEqual(created["prediction_result_id"], PREDICTION_ID)
        self.assertEqual(created["assignment_status"], "REQUESTED")
        self.assertEqual(len(self.database.tables["doctor_assignments"]), 1)

        with patch.object(demo_routing, "_staff_context", return_value=self.nurse_context):
            nurse_view = self.client.get(
                f"/api/nurse/demo-routing/assignments?patient_id={PATIENT_ID}&visit_id={VISIT_ID}&assessment_session_id={SESSION_ID}"
            ).get_json()["assignments"]
        self.assertEqual(nurse_view[0]["id"], created["id"])

        with (
            patch.object(doctor_routing, "_context", return_value=self.doctor_context),
            patch.object(doctor_routing, "schedule_is_active", return_value=True),
        ):
            accepted = self.client.patch(
                f"/api/doctor/assignments/{created['id']}/respond",
                json={"decision": "ACCEPTED"},
            )
        self.assertEqual(accepted.status_code, 200)
        self.assertEqual(accepted.get_json()["assignment"][0]["id"], created["id"])
        self.assertEqual(accepted.get_json()["assignment"][0]["assignment_status"], "ACCEPTED")

        with patch.object(doctor_routing, "_context", return_value=self.doctor_context):
            inbox = self.client.get("/api/doctor/assignments/me").get_json()["assignments"]
        self.assertEqual(inbox[0]["id"], created["id"])
        self.assertEqual(inbox[0]["assignment_status"], "ACCEPTED")

        prediction_context = (self.doctor, "doctor", (self.database, None), None)
        with patch.object(ml_demo_prediction, "_staff_context", return_value=prediction_context):
            feedback = self.client.post(
                f"/api/ml-demo/predictions/{PREDICTION_ID}/feedback",
                json={
                    "assignment_id": created["id"],
                    "feedback_status": "CORRECT",
                    "confirmed_diagnosis": "Bronchial Asthma (academic demo label)",
                },
            )
        self.assertEqual(feedback.status_code, 201)
        saved_feedback = self.database.tables["disease_prediction_feedback"][0]
        self.assertEqual(saved_feedback["assignment_id"], created["id"])
        self.assertEqual(saved_feedback["prediction_result_id"], PREDICTION_ID)
        self.assertEqual(saved_feedback["patient_id"], PATIENT_ID)

        prediction_context = (self.doctor, "doctor", (self.database, None), None)
        with patch.object(ml_demo_prediction, "_staff_context", return_value=prediction_context):
            refreshed = self.client.get(
                f"/api/ml-demo/assignments/{created['id']}/prediction"
            )
        self.assertEqual(refreshed.status_code, 200)
        refreshed_body = refreshed.get_json()
        self.assertEqual(len(refreshed_body["feedback_history"]), 1)
        self.assertEqual(refreshed_body["feedback_history"][0]["feedback_status"], "CORRECT")

    def test_new_demo_assignment_requires_an_assessment_session(self):
        payload = {
            "patient_id": PATIENT_ID, "visit_id": VISIT_ID,
            "doctor_user_id": DOCTOR_ID,
            "presentation_keys": ["bronchial_asthma"],
            "speciality": "Pulmonology", "department": "Pulmonology (Demo)",
        }
        with patch.object(demo_routing, "_staff_context", return_value=self.nurse_context):
            for body in (payload, {**payload, "assessment_id": SESSION_ID}):
                response = self.client.post(
                    "/api/nurse/demo-routing/assignments", json=body,
                )
                self.assertEqual(response.status_code, 400)
        self.assertEqual(self.database.tables["doctor_assignments"], [])

    def test_feedback_rejects_prediction_from_another_session_of_same_visit(self):
        other_session_id = "10000000-0000-0000-0000-000000000008"
        self.database.tables["doctor_assignments"] = [{
            "id": ASSIGNMENT_ID,
            "patient_id": PATIENT_ID,
            "visit_id": VISIT_ID,
            "assessment_session_id": SESSION_ID,
            "prediction_result_id": PREDICTION_ID,
            "doctor_user_id": DOCTOR_ID,
            "assignment_status": "ACCEPTED",
        }]
        self.database.tables["disease_prediction_demo_results"][0]["assessment_session_id"] = other_session_id
        prediction_context = (self.doctor, "doctor", (self.database, None), None)
        with patch.object(ml_demo_prediction, "_staff_context", return_value=prediction_context):
            response = self.client.post(
                f"/api/ml-demo/predictions/{PREDICTION_ID}/feedback",
                json={
                    "assignment_id": ASSIGNMENT_ID,
                    "feedback_status": "CORRECT",
                    "confirmed_diagnosis": "Verified demo diagnosis",
                },
            )
        self.assertEqual(response.status_code, 409)
        self.assertEqual(self.database.tables["disease_prediction_feedback"], [])

    def test_reviewed_feedback_route_requires_exact_assignment_prediction(self):
        other_session_id = "10000000-0000-0000-0000-000000000008"
        self.database.tables["doctor_assignments"] = [{
            "id": ASSIGNMENT_ID,
            "patient_id": PATIENT_ID,
            "visit_id": VISIT_ID,
            "assessment_session_id": SESSION_ID,
            "prediction_result_id": PREDICTION_ID,
            "doctor_user_id": DOCTOR_ID,
            "assignment_status": "ACCEPTED",
        }]
        self.database.tables["disease_prediction_demo_results"][0]["assessment_session_id"] = other_session_id
        with patch.object(
            prediction_feedback, "_approved_doctor_context",
            return_value=(self.doctor, self.database, None),
        ):
            response = self.client.post(
                f"/api/ml-demo/predictions/{PREDICTION_ID}/feedback-reviewed",
                json={
                    "assignment_id": ASSIGNMENT_ID,
                    "feedback_status": "CORRECT",
                    "confirmed_diagnosis": "Verified demo diagnosis",
                },
            )
        self.assertEqual(response.status_code, 409)
        self.assertEqual(self.database.tables["disease_prediction_feedback"], [])

    def test_demo_assignment_selects_prediction_from_the_exact_assessment_session(self):
        self.database.tables["disease_prediction_demo_results"].append({
            "id": "10000000-0000-0000-0000-000000000008",
            "patient_id": PATIENT_ID, "visit_id": VISIT_ID,
            "assessment_session_id": "10000000-0000-0000-0000-000000000009",
            "prediction_output": [{"condition": "Bronchial Asthma"}],
            "created_at": "2026-12-20T00:00:00Z",
        })
        with (
            patch.object(demo_routing, "_staff_context", return_value=self.nurse_context),
            patch.object(demo_routing, "schedule_is_active", return_value=True),
        ):
            response = self.client.post(
                "/api/nurse/demo-routing/assignments",
                json={
                    "patient_id": PATIENT_ID, "visit_id": VISIT_ID,
                    "assessment_id": SESSION_ID, "assessment_session_id": SESSION_ID,
                    "doctor_user_id": DOCTOR_ID, "presentation_keys": ["bronchial_asthma"],
                    "speciality": "Pulmonology", "department": "Pulmonology (Demo)",
                },
            )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.get_json()["assignment"]["prediction_result_id"], PREDICTION_ID)
        self.assertEqual(len(self.database.tables["doctor_assignments"]), 1)

    def test_prediction_feedback_history_is_scoped_to_the_assigned_doctor(self):
        self.database.tables["doctor_assignments"] = [{
            "id": ASSIGNMENT_ID,
            "patient_id": PATIENT_ID,
            "visit_id": VISIT_ID,
            "doctor_user_id": DOCTOR_ID,
            "assignment_status": "ACCEPTED",
            "prediction_result_id": PREDICTION_ID,
        }]
        self.database.tables["disease_prediction_feedback"] = [
            {
                "id": "feedback-own",
                "prediction_result_id": PREDICTION_ID,
                "assignment_id": ASSIGNMENT_ID,
                "doctor_user_id": DOCTOR_ID,
                "feedback_status": "CORRECT",
                "confirmed_diagnosis": "Demo label",
                "feedback_notes": None,
                "created_at": "2026-12-19T12:00:00Z",
            },
            {
                "id": "feedback-other",
                "prediction_result_id": PREDICTION_ID,
                "assignment_id": ASSIGNMENT_ID,
                "doctor_user_id": NURSE_ID,
                "feedback_status": "INCORRECT",
                "confirmed_diagnosis": "Private label",
                "feedback_notes": "Private comment",
                "created_at": "2026-12-19T12:01:00Z",
            },
        ]
        prediction_context = (self.doctor, "doctor", (self.database, None), None)
        with patch.object(ml_demo_prediction, "_staff_context", return_value=prediction_context):
            response = self.client.get(
                f"/api/ml-demo/assignments/{ASSIGNMENT_ID}/prediction"
            )

        self.assertEqual(response.status_code, 200)
        body = response.get_json()
        self.assertEqual(len(body["feedback_history"]), 1)
        self.assertEqual(body["feedback_history"][0]["id"], "feedback-own")
        self.assertEqual(body["feedback_history"][0]["doctor_name"], "Test Pulmonologist")

    def test_assigned_prediction_is_not_visible_to_another_doctor(self):
        self.database.tables["doctor_assignments"] = [{
            "id": ASSIGNMENT_ID,
            "patient_id": PATIENT_ID,
            "visit_id": VISIT_ID,
            "doctor_user_id": DOCTOR_ID,
            "assignment_status": "ACCEPTED",
            "prediction_result_id": PREDICTION_ID,
        }]
        other_doctor_context = (
            SimpleNamespace(id=NURSE_ID), "doctor", (self.database, None), None
        )
        with patch.object(ml_demo_prediction, "_staff_context", return_value=other_doctor_context):
            response = self.client.get(
                f"/api/ml-demo/assignments/{ASSIGNMENT_ID}/prediction"
            )

        self.assertEqual(response.status_code, 404)

    def test_admin_mapping_register_covers_all_model_labels_and_preserves_asthma_route(self):
        with (
            patch.object(demo_routing, "_admin_context", return_value=(SimpleNamespace(id=NURSE_ID), self.database, None)),
            patch.object(demo_routing, "schedule_is_active", return_value=True),
        ):
            response = self.client.get("/api/admin/demo-specialty-routes")

        self.assertEqual(response.status_code, 200)
        body = response.get_json()
        labels = demo_routing.get_supported_disease_labels()
        self.assertEqual(body["total_model_conditions"], len(labels))
        self.assertEqual(len(body["conditions"]), len(labels))
        asthma = next(row for row in body["conditions"] if row["presentation_key"] == "bronchial_asthma")
        self.assertEqual(asthma["mapping_status"], "ACTIVE")
        self.assertEqual(asthma["mappings"][0]["speciality"], "Pulmonology")
        self.assertEqual(body["conditions_with_active_mappings"], 1)

        routed = []
        with (
            patch.object(demo_routing, "_staff_context", return_value=self.nurse_context),
            patch.object(demo_routing, "schedule_is_active", return_value=True),
        ):
            for start in range(0, len(labels), 20):
                batch = labels[start:start + 20]
                response = self.client.post(
                    "/api/nurse/demo-routing/recommendations/batch",
                    json={"candidates": batch},
                )
                self.assertEqual(response.status_code, 200)
                routed.extend(response.get_json()["candidate_results"])
        self.assertEqual(len(routed), len(labels))
        self.assertEqual(sum(1 for row in routed if row["mapping_status"] == "DEMO_CONFIGURED"), 1)
        self.assertEqual(sum(1 for row in routed if row["mapping_status"] == "AWAITING_DEMO_MAPPING"), len(labels) - 1)

    def test_admin_mapping_endpoint_returns_all_41_active_model_labels_and_existing_mapping(self):
        self.database.tables["demo_doctor_additional_cases"] = [{
            "id": ASSIGNMENT_ID, "doctor_user_id": DOCTOR_ID,
            "case_label": "Academic Case A", "normalized_case_key": "academic_case_a",
        }]
        self.database.tables["custom_demo_disease_labels"] = [{
            "id": SESSION_ID, "label": "Manual Demo Label", "normalized_label": "manual_demo_label",
        }]
        with (
            patch.object(demo_routing, "_admin_context", return_value=(self.nurse, self.database, None)),
            patch.object(demo_routing, "schedule_is_active", return_value=True),
        ):
            response = self.client.get("/api/admin/demo-specialty-routes")

        self.assertEqual(response.status_code, 200)
        body = response.get_json()
        self.assertEqual(body["total_model_conditions"], 41)
        self.assertEqual(len({row["presentation_key"] for row in body["conditions"]}), 41)
        asthma = next(row for row in body["conditions"] if row["presentation_key"] == "bronchial_asthma")
        self.assertEqual(asthma["mapping_status"], "ACTIVE")
        self.assertEqual(asthma["mappings"][0]["id"], "route-1")
        self.assertEqual(asthma["mappings"][0]["matching_doctors"][0]["additional_demo_cases"][0]["case_label"], "Academic Case A")
        self.assertEqual(body["custom_demo_labels"][0]["label"], "Manual Demo Label")
        self.assertNotIn("ml_disease_candidate_catalogue", self.database.tables)

    def test_admin_mapping_endpoint_reports_empty_model_catalogue_as_error(self):
        with (
            patch.object(demo_routing, "_admin_context", return_value=(self.nurse, self.database, None)),
            patch.object(demo_routing, "get_supported_disease_labels", return_value=[]),
        ):
            response = self.client.get("/api/admin/demo-specialty-routes")

        self.assertEqual(response.status_code, 500)
        self.assertIn("returned no disease labels", response.get_json()["details"])

    def test_admin_mapping_endpoint_returns_useful_error_for_mapping_api_failure(self):
        with (
            patch.object(demo_routing, "_admin_context", return_value=(self.nurse, self.database, None)),
            patch.object(demo_routing, "_admin_demo_mapping_payload", side_effect=RuntimeError("demo_specialty_routes unavailable")),
        ):
            response = self.client.get("/api/admin/demo-specialty-routes")

        self.assertEqual(response.status_code, 500)
        self.assertEqual(response.get_json()["details"], "demo_specialty_routes unavailable")

    def test_admin_mapping_endpoint_preserves_authentication_failure(self):
        failure = ({"error": "Authentication required"}, 401)
        with patch.object(demo_routing, "_admin_context", return_value=(None, None, failure)):
            response = self.client.get("/api/admin/demo-specialty-routes")

        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.get_json()["error"], "Authentication required")

    def test_admin_can_add_edit_and_remove_doctor_additional_demo_cases(self):
        admin_context = (self.nurse, self.database, None)
        with patch.object(demo_routing, "_admin_context", return_value=admin_context):
            created = self.client.post(
                f"/api/admin/demo-doctors/{DOCTOR_ID}/additional-cases",
                json={"case_label": "Academic Case Alpha", "academic_demo_confirmation": True},
            )
            duplicate = self.client.post(
                f"/api/admin/demo-doctors/{DOCTOR_ID}/additional-cases",
                json={"case_label": " academic-case   alpha ", "academic_demo_confirmation": True},
            )
            self.assertEqual(created.status_code, 201)
            self.assertEqual(duplicate.status_code, 409)
            saved_case_id = created.get_json()["case"]["id"]
            deleted = self.client.delete(f"/api/admin/demo-doctor-additional-cases/{saved_case_id}")
            edited = self.client.post(
                f"/api/admin/demo-doctors/{DOCTOR_ID}/additional-cases",
                json={"case_label": "Academic Case Beta", "academic_demo_confirmation": True},
            )

        self.assertEqual(deleted.status_code, 200)
        self.assertEqual(edited.status_code, 201)
        self.assertEqual([row["case_label"] for row in self.database.tables["demo_doctor_additional_cases"]], ["Academic Case Beta"])
        self.assertEqual(self.database.tables.get("clinical_specialty_routes", []), [])

    def test_custom_demo_labels_are_separate_and_normalized_duplicates_are_blocked(self):
        with (
            patch.object(demo_routing, "_admin_context", return_value=(self.nurse, self.database, None)),
            patch.object(demo_routing, "get_supported_disease_labels", return_value=["Bronchial Asthma", "Diabetes"]),
        ):
            created = self.client.post(
                "/api/admin/custom-demo-disease-labels",
                json={"label": "Manual Demo Condition", "academic_demo_confirmation": True},
            )
            duplicate = self.client.post(
                "/api/admin/custom-demo-disease-labels",
                json={"label": " manual-demo   condition ", "academic_demo_confirmation": True},
            )
            model_class_duplicate = self.client.post(
                "/api/admin/custom-demo-disease-labels",
                json={"label": "bronchial-asthma", "academic_demo_confirmation": True},
            )

        self.assertEqual(created.status_code, 201)
        self.assertEqual(duplicate.status_code, 409)
        self.assertEqual(model_class_duplicate.status_code, 409)
        self.assertEqual(len(self.database.tables["custom_demo_disease_labels"]), 1)
        self.assertNotIn("Manual Demo Condition", demo_routing.get_supported_disease_labels())
        self.assertEqual(self.database.tables.get("clinical_specialty_routes", []), [])

    def test_custom_demo_label_can_be_removed(self):
        self.database.tables["custom_demo_disease_labels"] = [{
            "id": ASSIGNMENT_ID, "label": "Manual Case", "normalized_label": "manual_case",
        }]
        with patch.object(demo_routing, "_admin_context", return_value=(self.nurse, self.database, None)):
            response = self.client.delete(f"/api/admin/custom-demo-disease-labels/{ASSIGNMENT_ID}")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.database.tables["custom_demo_disease_labels"], [])

    def test_admin_can_add_explicit_demo_mapping_without_creating_clinical_approval(self):
        labels = ["Bronchial Asthma", "Diabetes"]
        with (
            patch.object(demo_routing, "_admin_context", return_value=(SimpleNamespace(id=NURSE_ID), self.database, None)),
            patch.object(demo_routing, "get_supported_disease_labels", return_value=labels),
        ):
            response = self.client.post(
                "/api/admin/demo-specialty-routes",
                json={
                    "presentation_key": "diabetes",
                    "department": "Supervisor Confirmed Demo Department",
                    "speciality": "Pulmonology",
                    "academic_demo_confirmation": True,
                },
            )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(len(self.database.tables["demo_specialty_routes"]), 2)
        self.assertEqual(self.database.tables["demo_specialty_routes"][0]["presentation_key"], "bronchial_asthma")
        self.assertTrue(response.get_json()["mode"] == "ACADEMIC_DEMO_ONLY")
        self.assertFalse(response.get_json().get("clinical_approval_created", False))
        self.assertEqual(self.database.tables.get("clinical_specialty_routes", []), [])

    def test_admin_duplicate_demo_mapping_is_prevented(self):
        with (
            patch.object(demo_routing, "_admin_context", return_value=(SimpleNamespace(id=NURSE_ID), self.database, None)),
            patch.object(demo_routing, "get_supported_disease_labels", return_value=["Bronchial Asthma"]),
        ):
            response = self.client.post(
                "/api/admin/demo-specialty-routes",
                json={
                    "presentation_key": "bronchial_asthma",
                    "department": "Pulmonology (Demo)",
                    "speciality": "Pulmonology",
                    "academic_demo_confirmation": True,
                },
            )

        self.assertEqual(response.status_code, 409)
        self.assertEqual(len(self.database.tables["demo_specialty_routes"]), 1)

    def test_admin_can_edit_and_deactivate_existing_demo_mapping(self):
        mapping_id = "10000000-0000-0000-0000-000000000008"
        self.database.tables["demo_specialty_routes"][0]["id"] = mapping_id
        with patch.object(demo_routing, "_admin_context", return_value=(SimpleNamespace(id=NURSE_ID), self.database, None)):
            response = self.client.patch(
                f"/api/admin/demo-specialty-routes/{mapping_id}",
                json={
                    "department": "Pulmonology Academic Demo",
                    "speciality": "Pulmonology",
                    "is_active": False,
                    "academic_demo_confirmation": True,
                },
            )
        self.assertEqual(response.status_code, 200)
        saved = self.database.tables["demo_specialty_routes"][0]
        self.assertEqual(saved["department"], "Pulmonology Academic Demo")
        self.assertFalse(saved["is_active"])


if __name__ == "__main__":
    unittest.main()
