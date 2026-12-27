"""Application registration and CORS checks for patient clinical information."""

import unittest

from app import app


PATIENT_PATH = (
    "/api/clinical/patients/46c98120-51ba-49a5-86fd-09ae83eb052/"
    "clinical-information"
)


class PatientClinicalInformationAppIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    def test_route_is_registered_with_expected_methods(self):
        route = next(
            rule for rule in app.url_map.iter_rules()
            if rule.rule == "/api/clinical/patients/<patient_id>/clinical-information"
        )
        self.assertTrue({"GET", "PATCH", "OPTIONS"}.issubset(route.methods))

    def test_patch_preflight_allows_both_local_frontend_origins(self):
        for origin in ("http://localhost:5173", "http://127.0.0.1:5173"):
            with self.subTest(origin=origin):
                response = self.client.options(
                    PATIENT_PATH,
                    headers={
                        "Origin": origin,
                        "Access-Control-Request-Method": "PATCH",
                        "Access-Control-Request-Headers": "authorization,content-type",
                    },
                )
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.headers.get("Access-Control-Allow-Origin"), origin)
                allowed_headers = response.headers.get("Access-Control-Allow-Headers", "").lower()
                self.assertIn("authorization", allowed_headers)
                self.assertIn("content-type", allowed_headers)
                allowed_methods = response.headers.get("Access-Control-Allow-Methods", "").upper()
                self.assertIn("PATCH", allowed_methods)

    def test_unauthorized_get_keeps_cors_headers(self):
        response = self.client.get(
            PATIENT_PATH,
            headers={"Origin": "http://localhost:5173"},
        )
        self.assertEqual(response.status_code, 401)
        self.assertEqual(
            response.headers.get("Access-Control-Allow-Origin"),
            "http://localhost:5173",
        )


if __name__ == "__main__":
    unittest.main()
