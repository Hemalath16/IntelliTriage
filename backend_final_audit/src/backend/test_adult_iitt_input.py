
import unittest

from services.adult_iitt_input_service import (
    validate_adult_iitt_input,
)


class TestAdultIITTInput(unittest.TestCase):

    def setUp(self):
        self.patient = {
            "age": 25
        }

        self.symptoms = [
            {
                "symptom_name": "Fever"
            }
        ]

        self.vital_signs = {
            "heart_rate": 90,
            "respiratory_rate": 18,
            "temperature": 38,
            "oxygen_saturation": 98,
            "systolic_bp": 120,
            "diastolic_bp": 80,
            "avpu": "A",
        }

    def test_valid_input(self):
        result = validate_adult_iitt_input(
            self.patient,
            self.symptoms,
            self.vital_signs,
        )

        self.assertTrue(result["is_valid"])
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["missing_information"], [])

    def test_age_below_12(self):
        self.patient["age"] = 10

        result = validate_adult_iitt_input(
            self.patient,
            self.symptoms,
            self.vital_signs,
        )

        self.assertFalse(result["is_valid"])
        self.assertTrue(result["errors"])

    def test_missing_symptoms(self):
        result = validate_adult_iitt_input(
            self.patient,
            [],
            self.vital_signs,
        )

        self.assertFalse(result["is_valid"])
        self.assertIn(
            "Symptoms",
            result["missing_information"]
        )

    def test_missing_vital_sign(self):
        del self.vital_signs["heart_rate"]

        result = validate_adult_iitt_input(
            self.patient,
            self.symptoms,
            self.vital_signs,
        )

        self.assertFalse(result["is_valid"])
        self.assertIn(
            "heart_rate",
            result["missing_information"],
        )

    def test_non_numeric_vital_sign(self):
        self.vital_signs["heart_rate"] = "invalid"

        result = validate_adult_iitt_input(
            self.patient,
            self.symptoms,
            self.vital_signs,
        )

        self.assertFalse(result["is_valid"])
        self.assertTrue(result["errors"])

    def test_date_only_observation_timestamp_is_rejected(self):
        observations = [
            {
                "observation_name": "fever",
                "status": "YES",
                "recorded_at": "2026-12-07",
            }
        ]

        result = validate_adult_iitt_input(
            self.patient,
            self.symptoms,
            self.vital_signs,
            observations,
        )

        self.assertFalse(result["is_valid"])

    def test_timezone_aware_observation_timestamp_is_accepted(self):
        observations = [
            {
                "observation_name": "fever",
                "status": "YES",
                "recorded_at": "2026-12-07T15:30:00+05:30",
            }
        ]

        result = validate_adult_iitt_input(
            self.patient,
            self.symptoms,
            self.vital_signs,
            observations,
        )

        self.assertTrue(result["is_valid"])


if __name__ == "__main__":
    unittest.main()
