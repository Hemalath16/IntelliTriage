
import unittest

from services.clinical_result_integration_service import (
    integrate_clinical_review_result,
)


def sample_triage_result():
    return {
        "evaluation_status": "awaiting_clinical_approval",
        "is_complete": True,
        "urgency_level": None,
        "possible_conditions": [],
        "red_flags": [],
        "missing_information": [],
        "requires_clinician_review": True,
        "explanation": {
            "summary": "Clinical classification is pending.",
            "clinical_rule_explanation": (
                "No approved classification was performed."
            ),
        },
        "clinical_rule_review": {
            "mode": "draft_shadow_only",
            "classification_enabled": False,
            "ruleset_version": "TEST-DRAFT-1",
            "clinical_approval_status": "PENDING",
            "candidate_matches": [
                {
                    "rule_id": "RED-TEST-001",
                    "source_category": "RED",
                    "observation_name": "unresponsive",
                    "description": "Unresponsive",
                    "source_step": "Step 1",
                    "approved_for_automated_use": False,
                }
            ],
            "high_risk_vital_signs": [],
            "unassessed_observations": [],
            "unresolved_criteria": [],
            "unresolved_context": [],
        },
    }


class TestClinicalResultIntegrationService(unittest.TestCase):

    def test_rejects_non_dictionary_input(self):
        result = integrate_clinical_review_result(None)

        self.assertFalse(result["is_valid"])
        self.assertIsNone(result["triage_result"])

    def test_integrates_explanation(self):
        result = integrate_clinical_review_result(
            sample_triage_result()
        )

        self.assertTrue(result["is_valid"])

        integrated = result["triage_result"]

        self.assertIn("clinical_explanation", integrated)

    def test_integrates_rule_traceability(self):
        result = integrate_clinical_review_result(
            sample_triage_result()
        )

        integrated = result["triage_result"]

        self.assertIn("rule_traceability", integrated)

        self.assertEqual(
            len(integrated["rule_traceability"]["entries"]),
            1,
        )

    def test_adds_draft_review_metadata(self):
        result = integrate_clinical_review_result(
            sample_triage_result()
        )

        metadata = result["triage_result"][
            "clinical_review_metadata"
        ]

        self.assertEqual(
            metadata["review_mode"],
            "draft_shadow_only",
        )
        self.assertEqual(
            metadata["clinical_approval_status"],
            "PENDING",
        )

    def test_does_not_enable_automated_classification(self):
        result = integrate_clinical_review_result(
            sample_triage_result()
        )

        metadata = result["triage_result"][
            "clinical_review_metadata"
        ]

        self.assertFalse(metadata["classification_enabled"])
        self.assertFalse(
            metadata["approved_for_automated_use"]
        )

    def test_preserves_pending_urgency(self):
        result = integrate_clinical_review_result(
            sample_triage_result()
        )

        self.assertIsNone(
            result["triage_result"]["urgency_level"]
        )

    def test_preserves_empty_final_red_flags(self):
        result = integrate_clinical_review_result(
            sample_triage_result()
        )

        self.assertEqual(
            result["triage_result"]["red_flags"],
            [],
        )

    def test_rejects_draft_result_with_urgency(self):
        assessment = sample_triage_result()
        assessment["urgency_level"] = "Emergency"

        result = integrate_clinical_review_result(assessment)

        self.assertFalse(result["is_valid"])
        self.assertIn(
            "urgency",
            result["error"].lower(),
        )

    def test_rejects_draft_result_with_final_category(self):
        assessment = sample_triage_result()
        assessment["category"] = "RED"

        result = integrate_clinical_review_result(assessment)

        self.assertFalse(result["is_valid"])
        self.assertIn(
            "category",
            result["error"].lower(),
        )

    def test_rejects_candidates_in_final_red_flags(self):
        assessment = sample_triage_result()
        assessment["red_flags"] = ["Unresponsive"]

        result = integrate_clinical_review_result(assessment)

        self.assertFalse(result["is_valid"])
        self.assertIn(
            "red_flags",
            result["error"],
        )

    def test_does_not_modify_original_result(self):
        assessment = sample_triage_result()

        original_keys = set(assessment.keys())

        integrate_clinical_review_result(assessment)

        self.assertEqual(
            set(assessment.keys()),
            original_keys,
        )

        self.assertNotIn(
            "clinical_explanation",
            assessment,
        )

    def test_preserves_existing_assessment_fields(self):
        assessment = sample_triage_result()

        result = integrate_clinical_review_result(assessment)

        integrated = result["triage_result"]

        self.assertEqual(
            integrated["evaluation_status"],
            "awaiting_clinical_approval",
        )

        self.assertTrue(integrated["is_complete"])
        self.assertTrue(
            integrated["requires_clinician_review"]
        )


if __name__ == "__main__":
    unittest.main()
