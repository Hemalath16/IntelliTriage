
import unittest

from services.triage_engine_service import run_triage_engine

from services.clinical_result_integration_service import (
    integrate_clinical_review_result,
)


def sample_patient():
    return {
        "age": 26,
        "gender": "Other",
        "pregnancy_status": "NOT_APPLICABLE",
    }


def sample_symptoms():
    return [
        {
            "symptom_name": "fever",
            "duration": "3 days",
        }
    ]


def sample_vitals():
    return {
        "temperature": 36.8,
        "heart_rate": 78,
        "respiratory_rate": 18,
        "systolic_bp": 120,
        "diastolic_bp": 80,
        "oxygen_saturation": 98,
        "avpu": "A",
    }


def run_complete_pipeline(
    observations,
    patient=None,
    symptoms=None,
    vital_signs=None,
):
    patient = patient if patient is not None else sample_patient()
    symptoms = symptoms if symptoms is not None else sample_symptoms()
    vital_signs = (
        vital_signs
        if vital_signs is not None
        else sample_vitals()
    )

    engine_result = run_triage_engine(
        patient,
        symptoms,
        vital_signs,
        observations,
    )

    integration_result = integrate_clinical_review_result(
        engine_result
    )

    return engine_result, integration_result


class TestClinicalPipelineIntegration(unittest.TestCase):

    def test_complete_pipeline_returns_pending_clinical_review(self):
        engine_result, integration = run_complete_pipeline([
            {
                "observation_name": "stridor",
                "status": "YES",
            }
        ])

        self.assertEqual(
            engine_result["evaluation_status"],
            "awaiting_clinical_approval",
        )

        self.assertTrue(integration["is_valid"])

        self.assertIn(
            "clinical_explanation",
            integration["triage_result"],
        )

        self.assertIn(
            "rule_traceability",
            integration["triage_result"],
        )

    def test_red_candidate_is_recorded_without_final_classification(self):
        engine_result, integration = run_complete_pipeline([
            {
                "observation_name": "stridor",
                "status": "YES",
            }
        ])

        review = engine_result["clinical_rule_review"]

        self.assertTrue(any(
            item["rule_id"] == "RED-AB-001"
            for item in review["candidate_matches"]
        ))

        integrated = integration["triage_result"]

        self.assertIsNone(integrated["urgency_level"])
        self.assertEqual(integrated["red_flags"], [])

    def test_final_category_and_urgency_remain_unassigned(self):
        _, integration = run_complete_pipeline([
            {
                "observation_name": "stridor",
                "status": "YES",
            }
        ])

        integrated = integration["triage_result"]

        self.assertIsNone(integrated["urgency_level"])
        self.assertFalse(
            integrated["clinical_explanation"][
                "classification_enabled"
            ]
        )
        self.assertFalse(
            integrated["clinical_review_metadata"][
                "classification_enabled"
            ]
        )

    def test_candidate_has_rule_traceability(self):
        _, integration = run_complete_pipeline([
            {
                "observation_name": "stridor",
                "status": "YES",
            }
        ])

        entries = integration["triage_result"][
            "rule_traceability"
        ]["entries"]

        self.assertTrue(any(
            entry["rule_identifier"] == "RED-AB-001"
            for entry in entries
        ))

    def test_traceability_contains_adult_poster_source(self):
        _, integration = run_complete_pipeline([
            {
                "observation_name": "stridor",
                "status": "YES",
            }
        ])

        entries = integration["triage_result"][
            "rule_traceability"
        ]["entries"]

        candidate = next(
            entry for entry in entries
            if entry["rule_identifier"] == "RED-AB-001"
        )

        self.assertEqual(
            candidate["source_document"],
            "WHO_ADULT_IITT_POSTER",
        )

        self.assertIn(
            "who.int",
            candidate["source_url"],
        )

    def test_high_risk_vital_finding_reaches_traceability(self):
        vitals = sample_vitals()
        vitals["heart_rate"] = 140

        engine_result, integration = run_complete_pipeline(
            [
                {
                    "observation_name": "stridor",
                    "status": "NO",
                }
            ],
            vital_signs=vitals,
        )

        review = engine_result["clinical_rule_review"]

        self.assertTrue(
            len(review["high_risk_vital_signs"]) > 0
        )

        entries = integration["triage_result"][
            "rule_traceability"
        ]["entries"]

        vital_entry = next(
            (
                entry for entry in entries
                if entry["entry_type"] == "high_risk_vital_finding"
            ),
            None,
        )

        self.assertIsNotNone(vital_entry)
        self.assertEqual(vital_entry["evidence_value"], 140)

    def test_yellow_candidate_remains_review_only(self):
        engine_result, integration = run_complete_pipeline([
            {
                "observation_name": "wheezing",
                "status": "YES",
            }
        ])

        review = engine_result["clinical_rule_review"]

        self.assertTrue(any(
            item["rule_id"] == "YELLOW-AB-002"
            for item in review["candidate_matches"]
        ))

        self.assertIsNone(
            integration["triage_result"]["urgency_level"]
        )

    def test_red_candidate_prevents_yellow_candidate_evaluation(self):
        engine_result, _ = run_complete_pipeline([
            {
                "observation_name": "stridor",
                "status": "YES",
            },
            {
                "observation_name": "wheezing",
                "status": "YES",
            },
        ])

        review = engine_result["clinical_rule_review"]

        rule_ids = [
            item["rule_id"]
            for item in review["candidate_matches"]
        ]

        self.assertIn("RED-AB-001", rule_ids)
        self.assertNotIn("YELLOW-AB-002", rule_ids)

    def test_unknown_observations_are_preserved(self):
        engine_result, integration = run_complete_pipeline([
            {
                "observation_name": "stridor",
                "status": "NO",
            },
            {
                "observation_name": "stiff_neck",
                "status": "UNKNOWN",
            },
        ])

        self.assertIn(
            "stiff_neck",
            engine_result["clinical_rule_review"][
                "unassessed_observations"
            ],
        )

        self.assertIn(
            "stiff_neck",
            integration["triage_result"][
                "rule_traceability"
            ]["unassessed_observations"],
        )

    def test_no_candidate_does_not_establish_low_acuity(self):
        engine_result, integration = run_complete_pipeline([
            {
                "observation_name": "stridor",
                "status": "NO",
            },
            {
                "observation_name": "wheezing",
                "status": "NO",
            },
        ])

        self.assertEqual(
            engine_result["clinical_rule_review"][
                "low_acuity_eligibility"
            ],
            "NOT_ESTABLISHED",
        )

        explanation = integration["triage_result"][
            "clinical_explanation"
        ]

        self.assertIn(
            "does not establish low acuity",
            explanation["summary"].lower(),
        )

    def test_incomplete_assessment_does_not_create_candidate_review(self):
        vitals = sample_vitals()
        vitals.pop("heart_rate")

        engine_result, integration = run_complete_pipeline(
            [],
            vital_signs=vitals,
        )

        self.assertEqual(
            engine_result["evaluation_status"],
            "incomplete",
        )

        self.assertIsNone(engine_result["urgency_level"])
        self.assertTrue(integration["is_valid"])

        integrated = integration["triage_result"]

        self.assertEqual(
            integrated["rule_traceability"][
                "traceability_status"
            ],
            "NO_CANDIDATE_MATCHES_RECORDED",
        )
        self.assertEqual(
            integrated["rule_traceability"]["counts"]["candidate_matches"],
            0,
        )
        self.assertEqual(
            integrated["rule_traceability"]["entries"],
            [],
        )

    def test_pipeline_does_not_modify_input_observations(self):
        observations = [
            {
                "observation_name": "stridor",
                "status": "YES",
            }
        ]

        original_observations = [
            dict(item) for item in observations
        ]

        run_complete_pipeline(observations)

        self.assertEqual(
            observations,
            original_observations,
        )


if __name__ == "__main__":
    unittest.main()
