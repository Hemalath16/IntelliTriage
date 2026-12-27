import unittest
from contextlib import redirect_stdout
from io import StringIO
from types import SimpleNamespace
from unittest.mock import patch

from flask import Flask
from werkzeug.wrappers import Response

from routes import clinical_records


PATIENT_ID = "30000000-0000-4000-8000-000000000001"
OTHER_PATIENT_ID = "30000000-0000-4000-8000-000000000002"
NURSE_ID = "30000000-0000-4000-8000-000000000003"


class PatientQuery:
    def __init__(self, database, table):
        self.database = database
        self.table_name = table
        self.filters = []
        self.updates = None

    def select(self, *_args, **_kwargs):
        return self

    def update(self, values):
        self.updates = values
        return self

    def eq(self, field, value):
        self.filters.append((field, value))
        return self

    def limit(self, *_args, **_kwargs):
        return self

    def execute(self):
        rows = self.database.get(self.table_name, [])
        selected = [
            row for row in rows
            if all(str(row.get(field)) == str(value) for field, value in self.filters)
        ]
        if self.updates is not None:
            for row in selected:
                row.update(self.updates)
        return SimpleNamespace(data=selected)


class PatientDatabase:
    def __init__(self):
        self.rows = {"patients": [{
            "id": PATIENT_ID,
            "blood_group": None,
            "height_cm": None,
            "weight_kg": None,
        }]}

    def table(self, name):
        return PatientQuery(self.rows, name)


class PermissionFailure(Exception):
    def __init__(self, message, code):
        super().__init__(message)
        self.message = message
        self.code = code


class FailingPatientQuery:
    def select(self, *_args, **_kwargs):
        return self

    def eq(self, *_args, **_kwargs):
        return self

    def limit(self, *_args, **_kwargs):
        return self

    def execute(self):
        raise PermissionFailure(
            "permission denied for patient 30000000-0000-4000-8000-000000000001",
            "42501",
        )


class FailingPatientDatabase:
    def table(self, _name):
        return FailingPatientQuery()


class PatientClinicalInformationApiTests(unittest.TestCase):
    def setUp(self):
        app = Flask(__name__)
        app.register_blueprint(clinical_records.clinical_records_bp)
        self.client = app.test_client()
        self.database = PatientDatabase()
        self.nurse = SimpleNamespace(id=NURSE_ID)

    def request_as_nurse(self, method, path, **kwargs):
        with patch.object(
            clinical_records,
            "get_clinical_client",
            return_value=(self.database, self.nurse, None),
        ):
            return self.client.open(path, method=method, **kwargs)

    def test_get_and_save_blood_group_height_and_weight_at_patient_level(self):
        response = self.request_as_nurse(
            "PATCH",
            f"/api/clinical/patients/{PATIENT_ID}/clinical-information",
            json={"blood_group": "AB+", "height_cm": 170.5, "weight_kg": 62.25},
        )
        self.assertEqual(response.status_code, 200)
        saved = response.get_json()["patient_clinical_information"]
        self.assertEqual(saved["patient_id"], PATIENT_ID)
        self.assertEqual(saved["blood_group"], "AB+")
        self.assertEqual(saved["height_cm"], 170.5)
        self.assertEqual(saved["weight_kg"], 62.25)
        self.assertEqual(len(self.database.rows["patients"]), 1)

        reopened = self.request_as_nurse(
            "GET", f"/api/clinical/patients/{PATIENT_ID}/clinical-information"
        )
        self.assertEqual(reopened.status_code, 200)
        self.assertEqual(reopened.get_json()["patient_clinical_information"], saved)

    def test_unknown_blood_group_is_explicit_and_valid(self):
        response = self.request_as_nurse(
            "PATCH",
            f"/api/clinical/patients/{PATIENT_ID}/clinical-information",
            json={"blood_group": "Unknown"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["patient_clinical_information"]["blood_group"], "Unknown")

    def test_blank_or_omitted_fields_preserve_existing_values(self):
        self.database.rows["patients"][0].update({
            "blood_group": "O-", "height_cm": 168.0, "weight_kg": 59.5,
        })
        response = self.request_as_nurse(
            "PATCH",
            f"/api/clinical/patients/{PATIENT_ID}/clinical-information",
            json={"blood_group": "", "height_cm": None, "weight_kg": ""},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["patient_clinical_information"], {
            "patient_id": PATIENT_ID,
            "blood_group": "O-",
            "height_cm": 168.0,
            "weight_kg": 59.5,
        })

    def test_invalid_blood_group_and_measurements_are_rejected(self):
        invalid_bodies = [
            {"blood_group": "X+"},
            {"height_cm": 0},
            {"height_cm": -1},
            {"height_cm": "bad"},
            {"height_cm": "NaN"},
            {"height_cm": 0.001},
            {"height_cm": 1000000},
            {"weight_kg": 0},
            {"weight_kg": -2.5},
            {"weight_kg": True},
        ]
        for body in invalid_bodies:
            with self.subTest(body=body):
                response = self.request_as_nurse(
                    "PATCH",
                    f"/api/clinical/patients/{PATIENT_ID}/clinical-information",
                    json=body,
                )
                self.assertEqual(response.status_code, 400)
        self.assertEqual(self.database.rows["patients"][0]["height_cm"], None)
        self.assertEqual(self.database.rows["patients"][0]["weight_kg"], None)

    def test_other_patient_is_not_found_for_read_or_update(self):
        response = self.request_as_nurse(
            "GET", f"/api/clinical/patients/{OTHER_PATIENT_ID}/clinical-information"
        )
        self.assertEqual(response.status_code, 404)
        response = self.request_as_nurse(
            "PATCH",
            f"/api/clinical/patients/{OTHER_PATIENT_ID}/clinical-information",
            json={"height_cm": 160},
        )
        self.assertEqual(response.status_code, 404)
        self.assertEqual(self.database.rows["patients"][0]["height_cm"], None)

    def test_malformed_patient_uuid_is_rejected_before_database_lookup(self):
        with patch.object(
            clinical_records,
            "get_clinical_client",
            return_value=(self.database, self.nurse, None),
        ):
            response = self.client.get(
                "/api/clinical/patients/46c98120-51ba-49a5-86fd-09ae83eb052/clinical-information"
            )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.get_json()["error"], "Invalid patient ID")

    def test_unauthorized_role_response_is_returned_unchanged(self):
        failure = (Response('{"error":"Only nurses and doctors can access clinical records"}', status=403, mimetype="application/json"), 403)
        with patch.object(clinical_records, "get_clinical_client", return_value=(None, None, failure)):
            response = self.client.get(
                f"/api/clinical/patients/{PATIENT_ID}/clinical-information"
            )
        self.assertEqual(response.status_code, 403)

    def test_database_permission_response_exposes_sqlstate_and_redacts_patient_id(self):
        output = StringIO()
        with patch.object(
            clinical_records,
            "get_clinical_client",
            return_value=(FailingPatientDatabase(), self.nurse, None),
        ), redirect_stdout(output):
            response = self.client.get(
                f"/api/clinical/patients/{PATIENT_ID}/clinical-information"
            )

        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.get_json()["database_sqlstate"], "42501")
        self.assertIn("permission denied for patient [redacted-id]", output.getvalue())
        self.assertNotIn(PATIENT_ID, output.getvalue())


if __name__ == "__main__":
    unittest.main()
