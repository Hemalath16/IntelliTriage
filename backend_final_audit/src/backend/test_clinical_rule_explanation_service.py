
import unittest

from services.clinical_rule_explanation_service import (
    build_rule_traceability,
    generate_clinical_rule_explanation,
)


def sample_triage_result():
    return {
        "evaluation_status": "awaiting_clinical_approval",
        "urgency_level": None,
        "missing_information": [],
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


class TestClinicalRuleExplanationService(unittest.TestCase):

    def test_rejects_non_dictionary_input(self):
        result = build_rule_traceability(None)

        self.assertFalse(result["is_valid"])

    def test_handles_result_without_draft_review(self):
        result = build_rule_traceability({
            "evaluation_status": "awaiting_clinical_rules"
        })

        self.assertTrue(result["is_valid"])
        self.assertEqual(
            result["traceability_status"],
            "NO_DRAFT_RULE_REVIEW",
        )

    def test_no_matches_does_not_establish_green_eligibility(self):
        result = sample_triage_result()

        result["clinical_rule_review"]["candidate_matches"] = []

        explanation = generate_clinical_rule_explanation(result)

        self.assertIn(
            "does not establish low acuity",
            explanation["summary"].lower(),
        )

    def test_builds_trace_for_candidate_match(self):
        result = build_rule_traceability(sample_triage_result())

        self.assertEqual(len(result["entries"]), 1)
        self.assertEqual(
            result["entries"][0]["finding"],
            "Unresponsive",
        )

    def test_candidate_is_not_final_classification(self):
        explanation = generate_clinical_rule_explanation(
            sample_triage_result()
        )

        self.assertFalse(
            explanation["classification_enabled"]
        )
        self.assertIsNone(explanation["final_category"])
        self.assertIsNone(explanation["urgency_level"])

    def test_automated_approval_is_always_false(self):
        result = sample_triage_result()

        result["clinical_rule_review"]["candidate_matches"][0][
            "approved_for_automated_use"
        ] = True

        trace = build_rule_traceability(result)

        self.assertFalse(
            trace["approved_for_automated_use"]
        )
        self.assertFalse(
            trace["entries"][0]["approved_for_automated_use"]
        )

    def test_handles_multiple_candidate_matches(self):
        result = sample_triage_result()

        result["clinical_rule_review"]["candidate_matches"].append({
            "rule_id": "YELLOW-TEST-001",
            "source_category": "YELLOW",
            "observation_name": "severe_pain",
            "description": "Severe pain",
            "source_step": "Step 2",
        })

        trace = build_rule_traceability(result)

        self.assertEqual(
            trace["counts"]["candidate_matches"],
            2,
        )
        self.assertEqual(len(trace["entries"]), 2)

    def test_marks_rule_identifier_as_software_assigned(self):
        trace = build_rule_traceability(sample_triage_result())

        self.assertEqual(
            trace["entries"][0]["rule_identifier_origin"],
            "software_assigned",
        )

    def test_includes_high_risk_vital_sign_evidence(self):
        result = sample_triage_result()

        result["clinical_rule_review"]["high_risk_vital_signs"] = [
            {
                "rule_id": "HRV-TEST",
                "vital_sign": "heart_rate",
                "value": 140,
                "threshold": "HR <60 or >130",
                "source_step": "Step 3",
            }
        ]

        trace = build_rule_traceability(result)

        # Find the high-risk entry by its type.
        # A candidate rule match already exists in the sample fixture.
        vital_entry = next(
            (
                entry
                for entry in trace["entries"]
                if entry["entry_type"] == "high_risk_vital_finding"
            ),
            None,
        )

        self.assertIsNotNone(vital_entry)
        self.assertEqual(vital_entry["evidence_value"], 140)
        self.assertEqual(
            vital_entry["threshold"],
            "HR <60 or >130",
        )

    def test_includes_reference_card_candidate(self):
        result = sample_triage_result()

        result["clinical_rule_review"]["reference_card_review"] = {
            "candidate_matches": [
                {
                    "description": "Respiratory distress signs",
                    "observation_name": "respiratory_distress",
                }
            ]
        }

        trace = build_rule_traceability(result)

        reference_entry = next(
            (
                entry
                for entry in trace["entries"]
                if entry["entry_type"] == "reference_card_candidate"
            ),
            None,
        )

        self.assertIsNotNone(reference_entry)
        self.assertEqual(
            reference_entry["source_document"],
            "WHO_IITT_REFERENCE_CARD",
        )

    def test_uses_candidate_source_url_when_supplied(self):
        result = sample_triage_result()

        result["clinical_rule_review"]["candidate_matches"][0][
            "source_url"
        ] = "https://example.org/test-source"

        trace = build_rule_traceability(result)

        self.assertEqual(
            trace["entries"][0]["source_url"],
            "https://example.org/test-source",
        )

    def test_preserves_unresolved_review_items(self):
        result = sample_triage_result()

        result["clinical_rule_review"]["unresolved_criteria"] = [
            "capillary_refill_requires_review"
        ]
        result["clinical_rule_review"]["unresolved_context"] = [
            "pregnancy_status_unknown"
        ]

        trace = build_rule_traceability(result)

        self.assertIn(
            "capillary_refill_requires_review",
            trace["unresolved_criteria"],
        )
        self.assertIn(
            "pregnancy_status_unknown",
            trace["unresolved_context"],
        )

    def test_preserves_unassessed_observations(self):
        result = sample_triage_result()

        result["clinical_rule_review"]["unassessed_observations"] = [
            "stiff_neck",
            "headache",
        ]

        trace = build_rule_traceability(result)

        self.assertEqual(
            trace["unassessed_observations"],
            ["stiff_neck", "headache"],
        )

    def test_explanation_includes_missing_information(self):
        result = sample_triage_result()

        result["missing_information"] = [
            "respiratory_rate",
            "oxygen_saturation",
        ]

        explanation = generate_clinical_rule_explanation(result)

        self.assertEqual(
            len(explanation["missing_information"]),
            2,
        )
        self.assertIn(
            "missing information",
            " ".join(explanation["details"]).lower(),
        )

    def test_invalid_candidate_record_is_counted(self):
        result = sample_triage_result()

        result["clinical_rule_review"]["candidate_matches"].append(
            "invalid candidate"
        )

        trace = build_rule_traceability(result)

        self.assertEqual(
            trace["counts"]["invalid_entries"],
            1,
        )

    def test_explanation_mentions_clinician_review(self):
        explanation = generate_clinical_rule_explanation(
            sample_triage_result()
        )

        self.assertTrue(
            explanation["requires_clinician_review"]
        )
        self.assertIn(
            "draft candidate only",
            " ".join(explanation["details"]).lower(),
        )


if __name__ == "__main__":
    unittest.main()
