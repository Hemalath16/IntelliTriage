
import unittest
from unittest.mock import patch

from services.clinical_department_integration_service import (
    integrate_department_recommendation,
)


def sample_clinical_result():
    return {
        "evaluation_status": "awaiting_clinical_approval",
        "urgency_level": None,
        "red_flags": [],
        "possible_conditions": [],
        "requires_clinician_review": True,
        "clinical_rule_review": {
            "mode": "draft_shadow_only",
            "candidate_matches": [
                {
                    "rule_id": "RED-TEST-001",
                    "description": "Test candidate only",
                }
            ],
        },
    }


def sample_registry_result():
    return {
        "recommendation_status": "recommended",
        "department": "Test Department",
        "speciality": "Test Speciality",
        "reason": "Test-only approved registry mapping.",
        "approved_mapping_count": 1,
        "registry_review_status": "RECORDED_NOT_AUTHENTICATED",
    }


class TestClinicalDepartmentIntegrationService(unittest.TestCase):

    @patch(
        "services.clinical_department_integration_service."
        "recommend_department_from_registry"
    )
    def test_integrates_registry_recommendation(self, mock_registry):
        mock_registry.return_value = sample_registry_result()

        result = integrate_department_recommendation(
            sample_clinical_result(),
            "test clinical presentation",
            [],
        )

        self.assertTrue(result["is_valid"])

        recommendation = result["triage_result"][
            "department_recommendation"
        ]

        self.assertEqual(
            recommendation["recommendation_status"],
            "recommended",
        )
        self.assertEqual(
            recommendation["department"],
            "Test Department",
        )
        self.assertEqual(
            recommendation["speciality"],
            "Test Speciality",
        )

    def test_rejects_non_dictionary_clinical_result(self):
        result = integrate_department_recommendation(
            None,
            "test presentation",
            [],
        )

        self.assertFalse(result["is_valid"])
        self.assertIsNone(result["triage_result"])

    def test_rejects_non_list_registry_entries(self):
        result = integrate_department_recommendation(
            sample_clinical_result(),
            "test presentation",
            {},
        )

        self.assertFalse(result["is_valid"])

    @patch(
        "services.clinical_department_integration_service."
        "recommend_department_from_registry"
    )
    def test_missing_presentation_does_not_call_registry(
        self,
        mock_registry,
    ):
        result = integrate_department_recommendation(
            sample_clinical_result(),
            None,
            [],
        )

        mock_registry.assert_not_called()

        recommendation = result["triage_result"][
            "department_recommendation"
        ]

        self.assertEqual(
            recommendation["recommendation_status"],
            "incomplete",
        )
        self.assertIsNone(recommendation["department"])

    @patch(
        "services.clinical_department_integration_service."
        "recommend_department_from_registry"
    )
    def test_blank_presentation_does_not_call_registry(
        self,
        mock_registry,
    ):
        result = integrate_department_recommendation(
            sample_clinical_result(),
            "   ",
            [],
        )

        mock_registry.assert_not_called()

        self.assertEqual(
            result["triage_result"]["department_recommendation"][
                "recommendation_status"
            ],
            "incomplete",
        )

    @patch(
        "services.clinical_department_integration_service."
        "recommend_department_from_registry"
    )
    def test_passes_explicit_presentation_and_registry(
        self,
        mock_registry,
    ):
        mock_registry.return_value = sample_registry_result()

        entries = [
            {
                "clinical_presentation": "test presentation",
                "approval_status": "APPROVED",
            }
        ]

        integrate_department_recommendation(
            sample_clinical_result(),
            "test presentation",
            entries,
        )

        mock_registry.assert_called_once_with(
            clinical_presentation="test presentation",
            registry_entries=entries,
        )

    @patch(
        "services.clinical_department_integration_service."
        "recommend_department_from_registry"
    )
    def test_pending_mapping_returns_no_department(
        self,
        mock_registry,
    ):
        mock_registry.return_value = {
            "recommendation_status": "awaiting_clinical_approval",
            "department": None,
            "speciality": None,
            "reason": "No approved mapping exists.",
        }

        result = integrate_department_recommendation(
            sample_clinical_result(),
            "test presentation",
            [],
        )

        recommendation = result["triage_result"][
            "department_recommendation"
        ]

        self.assertIsNone(recommendation["department"])
        self.assertIsNone(recommendation["speciality"])
        self.assertTrue(
            recommendation["requires_clinician_review"]
        )

    @patch(
        "services.clinical_department_integration_service."
        "recommend_department_from_registry"
    )
    def test_registry_invalid_response_is_rejected(
        self,
        mock_registry,
    ):
        mock_registry.return_value = None

        result = integrate_department_recommendation(
            sample_clinical_result(),
            "test presentation",
            [],
        )

        self.assertFalse(result["is_valid"])

    @patch(
        "services.clinical_department_integration_service."
        "recommend_department_from_registry"
    )
    def test_recommended_result_requires_department_and_speciality(
        self,
        mock_registry,
    ):
        mock_registry.return_value = {
            "recommendation_status": "recommended",
            "department": "Test Department",
            "speciality": None,
        }

        result = integrate_department_recommendation(
            sample_clinical_result(),
            "test presentation",
            [],
        )

        self.assertFalse(result["is_valid"])

    @patch(
        "services.clinical_department_integration_service."
        "recommend_department_from_registry"
    )
    def test_preserves_pending_urgency(
        self,
        mock_registry,
    ):
        mock_registry.return_value = sample_registry_result()

        result = integrate_department_recommendation(
            sample_clinical_result(),
            "test presentation",
            [],
        )

        self.assertIsNone(
            result["triage_result"]["urgency_level"]
        )

    @patch(
        "services.clinical_department_integration_service."
        "recommend_department_from_registry"
    )
    def test_does_not_change_existing_category(
        self,
        mock_registry,
    ):
        mock_registry.return_value = sample_registry_result()

        clinical_result = sample_clinical_result()
        clinical_result["category"] = None

        result = integrate_department_recommendation(
            clinical_result,
            "test presentation",
            [],
        )

        self.assertIsNone(
            result["triage_result"]["category"]
        )

    @patch(
        "services.clinical_department_integration_service."
        "recommend_department_from_registry"
    )
    def test_keeps_clinician_review_required(
        self,
        mock_registry,
    ):
        mock_registry.return_value = sample_registry_result()

        result = integrate_department_recommendation(
            sample_clinical_result(),
            "test presentation",
            [],
        )

        self.assertTrue(
            result["triage_result"]["requires_clinician_review"]
        )

    @patch(
        "services.clinical_department_integration_service."
        "recommend_department_from_registry"
    )
    def test_does_not_modify_original_result(
        self,
        mock_registry,
    ):
        mock_registry.return_value = sample_registry_result()

        clinical_result = sample_clinical_result()
        original_keys = set(clinical_result.keys())

        integrate_department_recommendation(
            clinical_result,
            "test presentation",
            [],
        )

        self.assertEqual(
            set(clinical_result.keys()),
            original_keys,
        )

        self.assertNotIn(
            "department_recommendation",
            clinical_result,
        )

    @patch(
        "services.clinical_department_integration_service."
        "recommend_department_from_registry"
    )
    def test_does_not_treat_registry_evidence_as_authenticated(
        self,
        mock_registry,
    ):
        mock_registry.return_value = sample_registry_result()

        result = integrate_department_recommendation(
            sample_clinical_result(),
            "test presentation",
            [],
        )

        recommendation = result["triage_result"][
            "department_recommendation"
        ]

        self.assertEqual(
            recommendation["approval_evidence_status"],
            "RECORDED_NOT_AUTHENTICATED",
        )


if __name__ == "__main__":
    unittest.main()
