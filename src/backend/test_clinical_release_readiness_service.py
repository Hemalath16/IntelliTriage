
import unittest

from services.clinical_release_readiness_service import (
    evaluate_clinical_release_readiness,
)


def approval_record():
    return {
        "status": "APPROVED",
        "reviewer": "Test Reviewer",
        "reviewer_role": "Clinical Supervisor",
        "approved_at": "2026-12-08T10:00:00+05:30",
        "source_reference": "test-approval-reference",
    }


def complete_evidence():
    approval = approval_record()

    return {
        "who_source_version": dict(approval),
        "clinical_rule_set": dict(approval),
        "observation_contract": dict(approval),
        "department_mapping": dict(approval),
        "clinical_supervisor_signoff": dict(approval),
        "clinical_validation": {
            "status": "PASS",
            "test_count": 10,
            "test_scope": "Member 3 focused validation tests",
            "executed_at": "2026-12-08T11:00:00+05:30",
        },
        "clinical_scenario_coverage": {
            "coverage_status": "ALL_REQUIRED_GROUPS_PASSED",
            "required_group_count": 2,
            "passed_group_count": 2,
            "failed_group_count": 0,
            "untested_group_count": 0,
        },
    }


class TestClinicalReleaseReadinessService(unittest.TestCase):

    def test_rejects_invalid_input(self):
        result = evaluate_clinical_release_readiness(None)

        self.assertFalse(result["is_valid"])

    def test_empty_evidence_is_blocked(self):
        result = evaluate_clinical_release_readiness({})

        self.assertEqual(
            result["readiness_status"],
            "BLOCKED_PENDING_REVIEW_EVIDENCE",
        )

    def test_all_gates_are_checked(self):
        result = evaluate_clinical_release_readiness({})

        expected = {
            "who_source_version",
            "clinical_rule_set",
            "observation_contract",
            "department_mapping",
            "clinical_supervisor_signoff",
            "clinical_validation",
            "clinical_scenario_coverage",
        }

        self.assertEqual(set(result["gates"]), expected)

    def test_complete_evidence_is_recorded_as_complete(self):
        result = evaluate_clinical_release_readiness(
            complete_evidence()
        )

        self.assertEqual(
            result["readiness_status"],
            "EVIDENCE_COMPLETE_PENDING_AUTHENTICATED_RELEASE_AUTHORIZATION",
        )

        self.assertEqual(result["blockers"], [])

    def test_pending_supervisor_approval_blocks_readiness(self):
        evidence = complete_evidence()
        evidence["clinical_supervisor_signoff"]["status"] = "PENDING"

        result = evaluate_clinical_release_readiness(evidence)

        self.assertEqual(
            result["readiness_status"],
            "BLOCKED_PENDING_REVIEW_EVIDENCE",
        )

    def test_missing_reviewer_blocks_approval_gate(self):
        evidence = complete_evidence()
        evidence["clinical_rule_set"]["reviewer"] = ""

        result = evaluate_clinical_release_readiness(evidence)

        self.assertFalse(
            result["gates"]["clinical_rule_set"]["evidence_complete"]
        )

    def test_timezone_missing_from_approval_is_rejected(self):
        evidence = complete_evidence()

        evidence["who_source_version"]["approved_at"] = (
            "2026-12-08T10:00:00"
        )

        result = evaluate_clinical_release_readiness(evidence)

        self.assertFalse(
            result["gates"]["who_source_version"]["evidence_complete"]
        )

    def test_failed_validation_blocks_readiness(self):
        evidence = complete_evidence()
        evidence["clinical_validation"]["status"] = "FAIL"

        result = evaluate_clinical_release_readiness(evidence)

        self.assertEqual(
            result["readiness_status"],
            "BLOCKED_PENDING_REVIEW_EVIDENCE",
        )

    def test_boolean_test_count_is_rejected(self):
        evidence = complete_evidence()
        evidence["clinical_validation"]["test_count"] = True

        result = evaluate_clinical_release_readiness(evidence)

        self.assertFalse(
            result["gates"]["clinical_validation"]["evidence_complete"]
        )

    def test_incomplete_scenario_coverage_blocks_readiness(self):
        evidence = complete_evidence()

        evidence["clinical_scenario_coverage"][
            "untested_group_count"
        ] = 1

        result = evaluate_clinical_release_readiness(evidence)

        self.assertFalse(
            result["gates"]["clinical_scenario_coverage"][
                "evidence_complete"
            ]
        )

    def test_classification_remains_disabled(self):
        result = evaluate_clinical_release_readiness(
            complete_evidence()
        )

        self.assertFalse(result["classification_enabled"])

    def test_deployment_is_never_authorized_by_this_service(self):
        result = evaluate_clinical_release_readiness(
            complete_evidence()
        )

        self.assertFalse(result["deployment_authorized"])

    def test_nurse_feedback_is_future_scope_not_a_release_gate(self):
        evidence = complete_evidence()
        evidence["nurse_feedback_workflow"] = {"status": "PENDING"}

        result = evaluate_clinical_release_readiness(evidence)

        self.assertNotIn("nurse_feedback_workflow", result["gates"])
        self.assertNotIn(
            "nurse_feedback_workflow",
            {blocker["gate"] for blocker in result["blockers"]},
        )
        self.assertFalse(
            result["nurse_feedback_used_as_clinical_approval"]
        )


if __name__ == "__main__":
    unittest.main()
