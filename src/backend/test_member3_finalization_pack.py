
import unittest

from services.adult_iitt_observation_history_service import (
    validate_observation_history,
    build_current_observation_snapshot,
)

from services.adult_iitt_observation_review_service import (
    review_observation_snapshot,
)

from services.clinical_coverage_audit_service import (
    audit_clinical_scenario_coverage,
    REQUIRED_SCENARIO_GROUPS,
)

from services.nurse_feedback_review_service import (
    validate_nurse_feedback,
    review_nurse_feedback,
)

from services.department_mapping_evidence_audit_service import (
    audit_department_registry_evidence,
)

from services.clinical_release_readiness_service import (
    evaluate_clinical_release_readiness,
)


def observation(
    code,
    status,
    recorded_at,
    assessment_id="assessment-1",
    value=None,
):
    return {
        "visit_id": "visit-1",
        "assessment_id": assessment_id,
        "observation_code": code,
        "status": status,
        "value": value,
        "recorded_at": recorded_at,
        "recorded_by": "nurse-1",
    }


def valid_feedback():
    return {
        "visit_id": "visit-1",
        "assessment_id": "assessment-1",
        "nurse_id": "nurse-1",
        "feedback_type": "MISSING_OBSERVATION",
        "feedback_text": "An observation may need reassessment.",
        "submitted_at": "2026-12-08T10:00:00+05:30",
        "observation_code": "respiratory_distress",
    }


def valid_department_record():
    return {
        "clinical_presentation": "test presentation",
        "department": "Test Department",
        "speciality": "Test Speciality",
        "protocol_version": "test-version-1",
        "source_reference": "test-source",
        "approval_status": "APPROVED",
        "clinical_reviewer": "Test Reviewer",
        "clinical_reviewer_role": "Clinical Supervisor",
        "approval_date": "2026-12-08T10:00:00+05:30",
    }


def valid_approval():
    return {
        "status": "APPROVED",
        "reviewer": "Test Reviewer",
        "reviewer_role": "Clinical Supervisor",
        "approved_at": "2026-12-08T10:00:00+05:30",
        "source_reference": "test-approval-record",
    }


def complete_readiness_evidence():
    approval = valid_approval()

    return {
        "who_source_version": dict(approval),
        "clinical_rule_set": dict(approval),
        "observation_contract": dict(approval),
        "department_mapping": dict(approval),
        "nurse_feedback_workflow": dict(approval),
        "clinical_supervisor_signoff": dict(approval),
        "clinical_validation": {
            "status": "PASS",
            "test_count": 10,
            "test_scope": "Member 3 focused tests",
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


class TestObservationHistory(unittest.TestCase):

    def test_repeated_observation_codes_are_allowed(self):
        records = [
            observation(
                "stridor", "NO",
                "2026-12-08T10:00:00+05:30"
            ),
            observation(
                "stridor", "YES",
                "2026-12-08T10:10:00+05:30"
            ),
        ]

        result = validate_observation_history(records)

        self.assertTrue(result["is_valid"])
        self.assertEqual(len(result["records"]), 2)

    def test_latest_observation_is_selected(self):
        records = [
            observation(
                "stridor", "NO",
                "2026-12-08T10:00:00+05:30"
            ),
            observation(
                "stridor", "YES",
                "2026-12-08T10:10:00+05:30"
            ),
        ]

        result = build_current_observation_snapshot(
            records, "visit-1", "assessment-1"
        )

        self.assertTrue(result["is_valid"])
        self.assertEqual(
            result["current_observations"][0]["status"],
            "YES",
        )
        self.assertEqual(result["history_record_count"], 2)

    def test_previous_assessments_are_not_mixed(self):
        records = [
            observation(
                "stridor", "YES",
                "2026-12-08T10:10:00+05:30",
                assessment_id="assessment-1",
            ),
            observation(
                "stridor", "NO",
                "2026-12-08T10:20:00+05:30",
                assessment_id="assessment-2",
            ),
        ]

        result = build_current_observation_snapshot(
            records, "visit-1", "assessment-1"
        )

        self.assertEqual(result["history_record_count"], 1)
        self.assertEqual(
            result["current_observations"][0]["status"],
            "YES",
        )

    def test_same_latest_timestamp_with_conflicting_findings_is_flagged(self):
        records = [
            observation(
                "stridor", "YES",
                "2026-12-08T10:10:00+05:30"
            ),
            observation(
                "stridor", "NO",
                "2026-12-08T10:10:00+05:30"
            ),
        ]

        result = build_current_observation_snapshot(
            records, "visit-1", "assessment-1"
        )

        self.assertEqual(result["current_observations"], [])
        self.assertEqual(
            len(result["conflicting_observations"]),
            1,
        )

    def test_record_without_recorder_is_rejected(self):
        record = observation(
            "stridor", "YES",
            "2026-12-08T10:10:00+05:30"
        )
        record.pop("recorded_by")

        result = validate_observation_history([record])

        self.assertFalse(result["is_valid"])

    def test_naive_timestamp_is_rejected(self):
        record = observation(
            "stridor", "YES",
            "2026-12-08T10:10:00"
        )

        result = validate_observation_history([record])

        self.assertFalse(result["is_valid"])


class TestObservationReview(unittest.TestCase):

    def test_unknown_observation_is_reported(self):
        snapshot = {
            "is_valid": True,
            "visit_id": "visit-1",
            "assessment_id": "assessment-1",
            "current_observations": [
                {
                    "observation_code": "stridor",
                    "status": "UNKNOWN",
                }
            ],
            "conflicting_observations": [],
        }

        result = review_observation_snapshot(
            snapshot, ["stridor"]
        )

        self.assertEqual(
            result["unknown_observations"],
            ["stridor"],
        )
        self.assertTrue(result["review_required"])

    def test_not_assessed_is_reported_separately(self):
        snapshot = {
            "is_valid": True,
            "current_observations": [
                {
                    "observation_code": "stridor",
                    "status": "NOT_ASSESSED",
                }
            ],
            "conflicting_observations": [],
        }

        result = review_observation_snapshot(
            snapshot, ["stridor"]
        )

        self.assertEqual(
            result["not_assessed_observations"],
            ["stridor"],
        )

    def test_missing_observation_is_reported(self):
        snapshot = {
            "is_valid": True,
            "current_observations": [],
            "conflicting_observations": [],
        }

        result = review_observation_snapshot(
            snapshot, ["stridor"]
        )

        self.assertEqual(
            result["missing_observations"],
            ["stridor"],
        )

    def test_conflicting_observation_is_reported(self):
        snapshot = {
            "is_valid": True,
            "current_observations": [],
            "conflicting_observations": [
                {"observation_code": "stridor"}
            ],
        }

        result = review_observation_snapshot(
            snapshot, ["stridor"]
        )

        self.assertEqual(
            result["conflicting_observations"],
            ["stridor"],
        )
        self.assertTrue(result["review_required"])


class TestClinicalCoverageAudit(unittest.TestCase):

    def test_all_required_groups_can_pass(self):
        groups = sorted(REQUIRED_SCENARIO_GROUPS)

        results = [
            {
                "scenario_group": group,
                "test_id": f"test-{index}",
                "status": "PASS",
            }
            for index, group in enumerate(groups)
        ]

        report = audit_clinical_scenario_coverage(results)

        self.assertEqual(
            report["coverage_status"],
            "ALL_REQUIRED_GROUPS_PASSED",
        )

    def test_failed_group_is_reported(self):
        report = audit_clinical_scenario_coverage([
            {
                "scenario_group": "trauma",
                "test_id": "test-trauma",
                "status": "FAIL",
            }
        ], required_groups=["trauma"])

        self.assertEqual(
            report["failed_group_count"],
            1,
        )
        self.assertEqual(
            report["coverage_status"],
            "COVERAGE_REVIEW_REQUIRED",
        )

    def test_untested_group_is_reported(self):
        report = audit_clinical_scenario_coverage(
            [],
            required_groups=["burns"],
        )

        self.assertEqual(
            report["untested_group_count"],
            1,
        )


class TestNurseFeedbackReview(unittest.TestCase):

    def test_valid_nurse_feedback_is_accepted(self):
        result = validate_nurse_feedback(valid_feedback())

        self.assertTrue(result["is_valid"])

    def test_invalid_feedback_type_is_rejected(self):
        feedback = valid_feedback()
        feedback["feedback_type"] = "UNKNOWN_TYPE"

        result = validate_nurse_feedback(feedback)

        self.assertFalse(result["is_valid"])

    def test_feedback_requires_assessment_id(self):
        feedback = valid_feedback()
        feedback.pop("assessment_id")

        result = validate_nurse_feedback(feedback)

        self.assertFalse(result["is_valid"])

    def test_feedback_review_requires_resolution_note_when_actioned(self):
        result = review_nurse_feedback(
            valid_feedback(),
            {
                "status": "ACTIONED",
                "reviewer_id": "reviewer-1",
                "reviewer_role": "Clinical Reviewer",
                "reviewed_at": "2026-12-08T11:00:00+05:30",
                "resolution_note": "",
            },
        )

        self.assertFalse(result["is_valid"])

    def test_feedback_never_changes_triage_classification(self):
        result = review_nurse_feedback(
            valid_feedback(),
            {
                "status": "ACTIONED",
                "reviewer_id": "reviewer-1",
                "reviewer_role": "Clinical Reviewer",
                "reviewed_at": "2026-12-08T11:00:00+05:30",
                "resolution_note": "Sent for clinical rule review.",
            },
        )

        self.assertTrue(result["is_valid"])
        self.assertFalse(
            result["feedback_review"]["clinical_effect"][
                "classification_changed"
            ]
        )


class TestDepartmentEvidenceAudit(unittest.TestCase):

    def test_complete_approval_evidence_is_counted(self):
        result = audit_department_registry_evidence([
            valid_department_record()
        ])

        self.assertEqual(
            result["registry_summary"][
                "eligible_approved_evidence_count"
            ],
            1,
        )

    def test_approved_record_without_reviewer_is_incomplete(self):
        record = valid_department_record()
        record.pop("clinical_reviewer")

        result = audit_department_registry_evidence([record])

        self.assertEqual(
            result["registry_summary"]["eligible_approved_evidence_count"],
            0,
        )

    def test_duplicate_presentations_are_flagged(self):
        first = valid_department_record()
        second = valid_department_record()

        result = audit_department_registry_evidence([
            first,
            second,
        ])

        self.assertEqual(
            result["registry_summary"][
                "duplicate_presentation_count"
            ],
            1,
        )
        self.assertEqual(
            result["registry_summary"][
                "eligible_approved_evidence_count"
            ],
            0,
        )


class TestReleaseReadiness(unittest.TestCase):

    def test_release_evidence_does_not_enable_classification(self):
        result = evaluate_clinical_release_readiness(
            complete_readiness_evidence()
        )

        self.assertTrue(result["is_valid"])
        self.assertFalse(result["classification_enabled"])

    def test_release_evidence_does_not_authorize_deployment(self):
        result = evaluate_clinical_release_readiness(
            complete_readiness_evidence()
        )

        self.assertFalse(result["deployment_authorized"])

    def test_missing_supervisor_signoff_blocks_readiness(self):
        evidence = complete_readiness_evidence()
        evidence["clinical_supervisor_signoff"]["status"] = "PENDING"

        result = evaluate_clinical_release_readiness(evidence)

        self.assertEqual(
            result["readiness_status"],
            "BLOCKED_PENDING_REVIEW_EVIDENCE",
        )


if __name__ == "__main__":
    unittest.main()
