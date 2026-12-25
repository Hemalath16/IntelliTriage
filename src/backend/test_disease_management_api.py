import unittest
from types import SimpleNamespace
from unittest.mock import patch

from flask import Flask

from routes import disease_management, demo_routing
from test_demo_routing_workflow import (
    ASSIGNMENT_ID, DOCTOR_ID, NURSE_ID, FakeDatabase, demo_database,
)


ADMIN_ID = "10000000-0000-0000-0000-000000000020"
SUBMISSION_ID = "10000000-0000-0000-0000-000000000021"


class DiseaseManagementApiTests(unittest.TestCase):
    def setUp(self):
        app = Flask(__name__)
        app.register_blueprint(disease_management.disease_management_bp)
        app.register_blueprint(demo_routing.demo_routing_bp)
        self.client = app.test_client()
        self.database = demo_database()
        self.doctor = SimpleNamespace(id=DOCTOR_ID)
        self.admin_user = SimpleNamespace(id=ADMIN_ID)
        self.doctor_context = (self.doctor, "doctor", {"role": "doctor"}, self.database, None)
        self.admin_context = (self.admin_user, self.database, None)

    def test_approved_doctor_submits_disease_and_symptoms_as_pending(self):
        with (
            patch.object(disease_management, "_staff_context", return_value=self.doctor_context),
            patch.object(disease_management, "get_supported_disease_labels", return_value=["Bronchial Asthma"]),
        ):
            response = self.client.post("/api/doctor/disease-submissions", json={
                "disease_name": "Demo Condition Z",
                "description": "A short academic description",
                "department_requested": "General Medicine Demo",
                "symptoms": ["Symptom One", "Symptom Two"],
            })
        self.assertEqual(response.status_code, 201)
        row = self.database.tables["doctor_submitted_diseases"][0]
        self.assertEqual(row["review_status"], "PENDING_REVIEW")
        self.assertEqual(row["source_type"], "DOCTOR_SUBMITTED")
        self.assertEqual(row["created_by"], DOCTOR_ID)
        self.assertEqual(len(self.database.tables["doctor_submitted_disease_symptoms"]), 2)
        with (
            patch.object(disease_management, "_staff_context", return_value=self.doctor_context),
            patch.object(disease_management, "get_supported_disease_labels", return_value=["Bronchial Asthma"]),
        ):
            duplicate = self.client.post("/api/doctor/disease-submissions", json={
                "disease_name": "demo-condition z", "department_requested": "General Medicine Demo", "symptoms": ["Other"],
            })
            own_list = self.client.get("/api/doctor/disease-submissions")
        self.assertEqual(duplicate.status_code, 409)
        self.assertEqual(len(own_list.get_json()["submissions"]), 1)
        self.assertEqual(own_list.get_json()["submissions"][0]["symptoms"][0]["symptom_name"], "Symptom One")

    def test_doctor_submission_rejects_model_duplicate_and_duplicate_symptom(self):
        context = patch.object(disease_management, "_staff_context", return_value=self.doctor_context)
        with context, patch.object(disease_management, "get_supported_disease_labels", return_value=["Bronchial Asthma"]):
            model_duplicate = self.client.post("/api/doctor/disease-submissions", json={
                "disease_name": "bronchial-asthma", "department_requested": "Demo", "symptoms": ["Cough"],
            })
            symptom_duplicate = self.client.post("/api/doctor/disease-submissions", json={
                "disease_name": "Demo Condition Z", "department_requested": "Demo", "symptoms": ["High Fever", "high-fever"],
            })
        self.assertEqual(model_duplicate.status_code, 409)
        self.assertEqual(symptom_duplicate.status_code, 400)
        self.assertEqual(self.database.tables.get("doctor_submitted_diseases", []), [])

    def test_unapproved_or_non_doctor_is_blocked_by_role_context(self):
        failure = (None, None, None, None, ({"error": "An approved doctor profile is required"}, 403))
        with patch.object(disease_management, "_staff_context", return_value=failure):
            response = self.client.post("/api/doctor/disease-submissions", json={
                "disease_name": "Blocked", "department_requested": "Demo", "symptoms": ["Symptom"],
            })
        self.assertEqual(response.status_code, 403)
        self.assertEqual(self.database.tables.get("doctor_submitted_diseases", []), [])

    def test_admin_can_approve_and_reject_but_not_self_review(self):
        self.database.tables["staff_profiles"].append({"user_id": ADMIN_ID, "full_name": "Review Admin", "staff_code": "ADM-1"})
        self.database.tables["doctor_submitted_diseases"] = [
            {"id": SUBMISSION_ID, "disease_name": "One", "created_by": DOCTOR_ID, "review_status": "PENDING_REVIEW"},
            {"id": ASSIGNMENT_ID, "disease_name": "Two", "created_by": DOCTOR_ID, "review_status": "PENDING_REVIEW"},
            {"id": "10000000-0000-0000-0000-000000000022", "disease_name": "Self", "created_by": ADMIN_ID, "review_status": "PENDING_REVIEW"},
        ]
        with patch.object(disease_management, "_admin_context", return_value=self.admin_context):
            approved = self.client.patch(f"/api/admin/doctor-disease-submissions/{SUBMISSION_ID}/review", json={"decision": "APPROVED"})
            rejected = self.client.patch(f"/api/admin/doctor-disease-submissions/{ASSIGNMENT_ID}/review", json={"decision": "REJECTED"})
            self_review = self.client.patch("/api/admin/doctor-disease-submissions/10000000-0000-0000-0000-000000000022/review", json={"decision": "APPROVED"})
            reviewed_list = self.client.get("/api/admin/doctor-disease-submissions?status=APPROVED")
        self.assertEqual(approved.status_code, 200)
        self.assertEqual(rejected.status_code, 200)
        self.assertEqual(self_review.status_code, 403)
        self.assertIsNotNone(self.database.tables["doctor_submitted_diseases"][0]["reviewed_at"])
        self.assertEqual(reviewed_list.get_json()["submissions"][0]["reviewed_by_profile"]["full_name"], "Review Admin")

    def test_mapping_catalogue_keeps_model_labels_and_only_approved_submissions(self):
        self.database.tables["doctor_submitted_diseases"] = [
            {"id": SUBMISSION_ID, "disease_name": "Approved Demo", "review_status": "APPROVED", "department_requested": "General Medicine"},
            {"id": ASSIGNMENT_ID, "disease_name": "Pending Demo", "review_status": "PENDING_REVIEW", "department_requested": "General Medicine"},
            {"id": "10000000-0000-0000-0000-000000000024", "disease_name": "Rejected Demo", "review_status": "REJECTED", "department_requested": "General Medicine"},
        ]
        with (
            patch.object(disease_management, "_admin_context", return_value=self.admin_context),
            patch.object(disease_management, "get_supported_disease_labels", return_value=["Bronchial Asthma", "Diabetes"]),
            patch.object(disease_management, "_active_doctors_by_speciality", return_value={"pulmonology": [{"user_id": DOCTOR_ID, "full_name": "Test Pulmonologist", "specialization": "Pulmonology", "availability_status": "AVAILABLE", "demo_routing_status": "AVAILABLE_NOW"}]}),
        ):
            response = self.client.get("/api/admin/academic-disease-management")
        self.assertEqual(response.status_code, 200)
        body = response.get_json()
        self.assertEqual([item["disease_name"] for item in body["model_diseases"]], ["Bronchial Asthma", "Diabetes"])
        self.assertEqual([item["disease_name"] for item in body["approved_submitted_diseases"]], ["Approved Demo"])
        self.assertEqual(body["mappings"][0]["doctor"]["full_name"], "Test Pulmonologist")

    def test_catalogue_includes_unmapped_approved_specialties_and_all_schedules(self):
        gynecology_id = "10000000-0000-0000-0000-000000000030"
        cardiology_id = "10000000-0000-0000-0000-000000000031"
        missing_specialty_id = "10000000-0000-0000-0000-000000000032"
        missing_role_id = "10000000-0000-0000-0000-000000000033"
        unapproved_id = "10000000-0000-0000-0000-000000000034"
        general_medicine_id = "10000000-0000-0000-0000-000000000035"
        neurology_id = "10000000-0000-0000-0000-000000000036"
        self.database.tables["staff_profiles"].extend([
            {"user_id": gynecology_id, "full_name": "Dr. Gyna", "staff_code": "GYN-1", "specialization": "Gynecology", "role": "doctor", "approval_status": "approved"},
            {"user_id": cardiology_id, "full_name": "Dr. Cardio", "staff_code": "CARD-1", "specialization": "Cardiology", "role": "doctor", "approval_status": "approved"},
            {"user_id": missing_specialty_id, "full_name": "Dr. Unassigned", "staff_code": "DOC-3", "specialization": None, "role": "doctor", "approval_status": "approved"},
            {"user_id": missing_role_id, "full_name": "No Role", "staff_code": "DOC-4", "specialization": "Endocrinology", "role": "doctor", "approval_status": "approved"},
            {"user_id": unapproved_id, "full_name": "Pending Cardio", "staff_code": "DOC-5", "specialization": "Cardiology", "role": "doctor", "approval_status": "pending"},
            {"user_id": general_medicine_id, "full_name": "vijay", "staff_code": "GEN-1", "specialization": "General Medicine", "role": "doctor", "approval_status": "approved"},
            {"user_id": neurology_id, "full_name": "Reena", "staff_code": "NEU-1", "specialization": "Neurology", "role": "doctor", "approval_status": "approved"},
        ])
        self.database.tables["user_roles"].extend([
            {"user_id": gynecology_id, "role": "doctor"},
            {"user_id": cardiology_id, "role": "doctor"},
            {"user_id": missing_specialty_id, "role": "doctor"},
            {"user_id": unapproved_id, "role": "doctor"},
            {"user_id": general_medicine_id, "role": "doctor"},
            {"user_id": neurology_id, "role": "doctor"},
        ])
        self.database.tables["doctor_availability"].append({
            "doctor_user_id": gynecology_id, "availability_status": "AVAILABLE",
        })
        with (
            patch.object(disease_management, "_admin_context", return_value=self.admin_context),
            patch.object(disease_management, "get_supported_disease_labels", return_value=["Bronchial Asthma"]),
        ):
            response = self.client.get("/api/admin/academic-disease-management")
        self.assertEqual(response.status_code, 200)
        body = response.get_json()
        self.assertEqual(set(body["departments"]), {"Pulmonology", "Pulmonology (Demo)", "Gynecology", "Cardiology", "General Medicine", "Neurology"})
        self.assertEqual(
            {item["value"] for item in body["department_options"] if item["source"] == "REGISTERED_SPECIALTY"},
            {"Pulmonology", "Gynecology", "Cardiology", "General Medicine", "Neurology"},
        )
        doctors = {row["user_id"]: row for row in body["doctors"]}
        self.assertIn(gynecology_id, doctors)
        self.assertEqual(doctors[gynecology_id]["availability_status"], "AVAILABLE")
        self.assertFalse(doctors[gynecology_id]["schedule_active_now"])
        self.assertEqual(doctors[gynecology_id]["active_schedule_count"], 0)
        self.assertIsNone(doctors[missing_specialty_id]["department_label"])
        self.assertNotIn(missing_role_id, doctors)
        self.assertNotIn(unapproved_id, doctors)

    def test_mapping_catalogue_remains_available_when_optional_custom_label_table_is_missing(self):
        database = self.database
        original_table = database.table

        class MissingCustomLabelTable:
            def table(self, name):
                if name == "custom_demo_disease_labels":
                    raise RuntimeError("PGRST205: Could not find the table in the schema cache")
                return original_table(name)

        context = (self.admin_user, MissingCustomLabelTable(), None)
        with (
            patch.object(disease_management, "_admin_context", return_value=context),
            patch.object(disease_management, "get_supported_disease_labels", return_value=["Bronchial Asthma"]),
            patch.object(disease_management, "_active_doctors_by_speciality", return_value={}),
        ):
            response = self.client.get("/api/admin/academic-disease-management")
        self.assertEqual(response.status_code, 200)
        body = response.get_json()
        self.assertEqual(body["model_diseases"][0]["disease_name"], "Bronchial Asthma")
        self.assertFalse(body["custom_demo_labels_available"])
        self.assertEqual(body["custom_demo_labels"], [])

    def test_admin_maps_multiple_model_diseases_to_approved_named_doctor_and_blocks_duplicate(self):
        with (
            patch.object(disease_management, "_admin_context", return_value=self.admin_context),
            patch.object(disease_management, "get_supported_disease_labels", return_value=["Bronchial Asthma", "Diabetes", "Pneumonia"]),
        ):
            body = {"doctor_user_id": DOCTOR_ID, "department": "Pulmonology (Demo)", "diseases": [
                {"source_type": "MODEL", "presentation_key": "diabetes"},
                {"source_type": "MODEL", "presentation_key": "pneumonia"},
            ]}
            created = self.client.post("/api/admin/academic-doctor-mappings", json=body)
            refreshed = self.client.get("/api/admin/academic-disease-management")
            duplicate = self.client.post("/api/admin/academic-doctor-mappings", json=body)
        self.assertEqual(created.status_code, 201)
        self.assertEqual(len(created.get_json()["mappings"]), 2)
        self.assertEqual(len(refreshed.get_json()["mappings"]), 3)
        self.assertEqual(sum(1 for item in refreshed.get_json()["mappings"] if item.get("doctor_user_id") == DOCTOR_ID), 2)
        self.assertEqual(duplicate.status_code, 409)
        self.assertEqual(self.database.tables.get("clinical_specialty_routes", []), [])

    def test_named_mapping_does_not_duplicate_existing_legacy_specialty_route(self):
        with (
            patch.object(disease_management, "_admin_context", return_value=self.admin_context),
            patch.object(disease_management, "get_supported_disease_labels", return_value=["Bronchial Asthma"]),
        ):
            response = self.client.post("/api/admin/academic-doctor-mappings", json={
                "doctor_user_id": DOCTOR_ID, "department": "Pulmonology (Demo)",
                "diseases": [{"source_type": "MODEL", "presentation_key": "bronchial_asthma"}],
            })
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.get_json()["error"], "An active legacy specialty mapping already covers this disease and specialty. Edit that mapping to select a specific doctor.")

    def test_legacy_mapping_blocks_duplicate_under_registered_specialty_label(self):
        with (
            patch.object(disease_management, "_admin_context", return_value=self.admin_context),
            patch.object(disease_management, "get_supported_disease_labels", return_value=["Bronchial Asthma"]),
        ):
            response = self.client.post("/api/admin/academic-doctor-mappings", json={
                "doctor_user_id": DOCTOR_ID,
                "department": "Pulmonology",
                "diseases": [{"source_type": "MODEL", "presentation_key": "bronchial_asthma"}],
            })
        self.assertEqual(response.status_code, 409)
        self.assertEqual(len(self.database.tables["demo_specialty_routes"]), 1)

    def test_editing_existing_legacy_mapping_can_bind_it_to_the_selected_doctor(self):
        mapping_id = "10000000-0000-0000-0000-000000000035"
        self.database.tables["demo_specialty_routes"][0]["id"] = mapping_id
        with patch.object(disease_management, "_admin_context", return_value=self.admin_context):
            response = self.client.patch(f"/api/admin/academic-doctor-mappings/{mapping_id}", json={
                "department": "Pulmonology",
                "doctor_user_id": DOCTOR_ID,
                "diseases": [{"source_type": "MODEL", "presentation_key": "bronchial_asthma"}],
            })
        self.assertEqual(response.status_code, 200, response.get_json())
        self.assertEqual(response.get_json()["mapping"]["doctor_user_id"], DOCTOR_ID)
        self.assertEqual(response.get_json()["mapping"]["department"], "Pulmonology")

    def test_admin_can_map_only_approved_doctor_submitted_disease(self):
        self.database.tables["doctor_submitted_diseases"] = [
            {"id": SUBMISSION_ID, "disease_name": "Approved Demo", "review_status": "APPROVED"},
            {"id": ASSIGNMENT_ID, "disease_name": "Pending Demo", "review_status": "PENDING_REVIEW"},
        ]
        with (
            patch.object(disease_management, "_admin_context", return_value=self.admin_context),
            patch.object(disease_management, "get_supported_disease_labels", return_value=["Bronchial Asthma"]),
        ):
            approved = self.client.post("/api/admin/academic-doctor-mappings", json={
                "doctor_user_id": DOCTOR_ID, "department": "Pulmonology (Demo)",
                "diseases": [{"source_type": "DOCTOR_SUBMITTED", "disease_id": SUBMISSION_ID}],
            })
            pending = self.client.post("/api/admin/academic-doctor-mappings", json={
                "doctor_user_id": DOCTOR_ID, "department": "Pulmonology (Demo)",
                "diseases": [{"source_type": "DOCTOR_SUBMITTED", "disease_id": ASSIGNMENT_ID}],
            })
        self.assertEqual(approved.status_code, 201)
        self.assertIsNone(approved.get_json()["mappings"][0]["presentation_key"])
        self.assertEqual(approved.get_json()["mappings"][0]["submitted_disease_id"], SUBMISSION_ID)
        self.assertEqual(pending.status_code, 400)

    def test_admin_can_edit_and_deactivate_named_mapping_without_clinical_approval(self):
        mapping_id = "10000000-0000-0000-0000-000000000025"
        self.database.tables["demo_specialty_routes"].append({
            "id": mapping_id, "presentation_key": "pneumonia", "submitted_disease_id": None,
            "doctor_user_id": DOCTOR_ID, "department": "Old Demo Department",
            "speciality": "Pulmonology", "display_name": "Diabetes", "is_active": True,
        })
        with patch.object(disease_management, "_admin_context", return_value=self.admin_context):
            edited = self.client.patch(f"/api/admin/academic-doctor-mappings/{mapping_id}", json={
                "department": "Pulmonology (Demo)", "doctor_user_id": DOCTOR_ID,
                "diseases": [{"source_type": "MODEL", "presentation_key": "diabetes"}],
            })
            deactivated = self.client.patch(f"/api/admin/academic-doctor-mappings/{mapping_id}", json={"is_active": False})
        self.assertEqual(edited.status_code, 200, edited.get_json())
        self.assertEqual(edited.get_json()["mapping"]["presentation_key"], "diabetes")
        self.assertEqual(edited.get_json()["mapping"]["department"], "Pulmonology (Demo)")
        self.assertEqual(deactivated.status_code, 200)
        self.assertFalse(deactivated.get_json()["mapping"]["is_active"])
        self.assertEqual(self.database.tables.get("clinical_specialty_routes", []), [])


if __name__ == "__main__":
    unittest.main()
