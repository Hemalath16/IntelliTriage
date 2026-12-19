import unittest
from types import SimpleNamespace
from unittest.mock import patch

from flask import Flask

from routes import doctor_routing


class FakeQuery:
    def __init__(self, table_name, responses):
        self.table_name = table_name
        self.responses = responses

    def select(self, *_args, **_kwargs):
        return self

    def eq(self, *_args, **_kwargs):
        return self

    def in_(self, *_args, **_kwargs):
        return self

    def order(self, *_args, **_kwargs):
        return self

    def execute(self):
        return SimpleNamespace(data=self.responses.get(self.table_name, []))


class FakeClient:
    def __init__(self, responses):
        self.responses = responses

    def table(self, table_name):
        return FakeQuery(table_name, self.responses)


class TestDoctorMappingIntegration(unittest.TestCase):
    def setUp(self):
        app = Flask(__name__)
        app.register_blueprint(doctor_routing.doctor_routing_bp)
        self.client = app.test_client()

    def test_prediction_candidate_maps_to_approved_available_doctor(self):
        database = FakeClient({
            "clinical_specialty_routes": [{
                "id": "route-1",
                "presentation_key": "migraine",
                "department": "Neurology",
                "speciality": "Neurology",
                "source_reference": "Approved route registry",
            }],
            "clinical_specialty_route_priorities": [{
                "presentation_key": "migraine",
                "priority_rank": 1,
                "priority_reason": "Reviewed route priority",
                "source_reference": "Approved route registry",
                "approved_by": "reviewer-1",
                "approved_at": "2026-12-18T00:00:00+00:00",
            }],
            "staff_profiles": [{
                "user_id": "doctor-1",
                "staff_code": "DOC-1",
                "full_name": "Test Doctor",
                "qualification": "MD",
                "specialization": "Neurology",
            }],
            "doctor_availability": [{
                "doctor_user_id": "doctor-1",
                "availability_status": "AVAILABLE",
            }],
            "doctor_schedules": [{
                "doctor_user_id": "doctor-1",
                "is_active": True,
            }],
            "doctor_assignments": [],
        })
        staff_context = (SimpleNamespace(id="nurse-1"), "nurse", database, None)

        with (
            patch.object(doctor_routing, "_context", return_value=staff_context),
            patch.object(doctor_routing, "schedule_is_active", return_value=True),
        ):
            response = self.client.post(
                "/api/nurse/doctor-recommendations/batch",
                json={"candidates": [{
                    "presentation_key": "Migraine",
                    "display_name": "Migraine",
                }]},
            )

        self.assertEqual(response.status_code, 200)
        body = response.get_json()
        self.assertEqual(body["mapping_completeness"], "COMPLETE")
        self.assertEqual(body["recommendation_status"], "ROUTES_READY")
        self.assertEqual(body["primary_speciality"], "Neurology")
        doctor = body["recommendation_groups"][0]["available_doctors"][0]
        self.assertEqual(doctor["user_id"], "doctor-1")
        self.assertEqual(doctor["routing_status"], "AVAILABLE_NOW")


if __name__ == "__main__":
    unittest.main()
