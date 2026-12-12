
import unittest

from services.missing_info_service import (
    check_missing_information
)


class TestMissingInfoService(unittest.TestCase):

    def setUp(self):
        self.patient = {
            "age": 25,
            "gender": "Female"
        }

        self.symptoms = [
            {
                "symptom_name": "Headache",
                "duration": "2 hours"
            }
        ]

        self.vital_signs = {
            "temperature": 37,
            "heart_rate": 90,
            "respiratory_rate": 18,
            "systolic_bp": 120,
            "diastolic_bp": 80,
            "oxygen_saturation": 98,
            "avpu": "A"
        }

    def test_complete_information(self):
        result = check_missing_information(
            self.patient,
            self.symptoms,
            self.vital_signs
        )

        self.assertTrue(result["is_complete"])
        self.assertEqual(result["missing_information"], [])

    def test_missing_avpu(self):
        vitals = self.vital_signs.copy()
        vitals.pop("avpu")

        result = check_missing_information(
            self.patient,
            self.symptoms,
            vitals
        )

        self.assertIn("AVPU", result["missing_information"])

    def test_missing_respiratory_rate(self):
        vitals = self.vital_signs.copy()
        vitals.pop("respiratory_rate")

        result = check_missing_information(
            self.patient,
            self.symptoms,
            vitals
        )

        self.assertIn(
            "Respiratory rate",
            result["missing_information"]
        )

    def test_patient_below_adult_tool_age(self):
        patient = self.patient.copy()
        patient["age"] = 10

        result = check_missing_information(
            patient,
            self.symptoms,
            self.vital_signs
        )

        self.assertIn("Age", result["missing_information"])

    def test_missing_symptoms(self):
        result = check_missing_information(
            self.patient,
            [],
            self.vital_signs
        )

        self.assertIn(
            "Main symptoms",
            result["missing_information"]
        )


if __name__ == "__main__":
    unittest.main()
