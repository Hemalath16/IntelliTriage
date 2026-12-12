
import unittest

from services.explanation_service import (
    generate_assessment_explanation
)


class TestExplanationService(unittest.TestCase):

    def test_explanation_includes_avpu(self):
        result = generate_assessment_explanation(
            patient={"age": 25, "gender": "Female"},
            symptoms=[
                {"symptom_name": "Headache"}
            ],
            vital_signs={
                "heart_rate": 90,
                "oxygen_saturation": 98,
                "avpu": "A"
            },
            missing_information=[],
            evaluation_status="awaiting_clinical_rules"
        )

        self.assertEqual(
            result["recorded_vital_signs"]["avpu"], "A"
        )

    def test_pending_classification_is_explained(self):
        result = generate_assessment_explanation(
            patient={},
            symptoms=[],
            vital_signs={},
            missing_information=[],
            evaluation_status="awaiting_clinical_rules"
        )

        self.assertIn(
            "pending",
            result["summary"].lower()
        )

    def test_incomplete_assessment_is_explained(self):
        result = generate_assessment_explanation(
            patient={},
            symptoms=[],
            vital_signs={},
            missing_information=["avpu"],
            evaluation_status="incomplete"
        )

        self.assertEqual(
            result["assessment_status"], "incomplete"
        )
        self.assertEqual(
            result["information_summary"]["missing_information_count"],
            1
        )


if __name__ == "__main__":
    unittest.main()
