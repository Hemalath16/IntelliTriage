
"""
IntelliTriage Clinical Release Readiness Service.

Checks whether required review and validation evidence is recorded.

This service does not:
- Authenticate reviewers.
- Approve WHO clinical rules.
- Enable automated classification.
- Authorize production deployment.
- Treat nurse feedback as clinical approval.
"""

from datetime import datetime


APPROVAL_GATES = {
    "who_source_version": "WHO governing source and version",
    "clinical_rule_set": "Clinical rule-set review",
    "observation_contract": "Clinical observation data contract",
    "department_mapping": "Department and speciality mapping review",
    "nurse_feedback_workflow": "Nurse feedback workflow review",
    "clinical_supervisor_signoff": "Clinical supervisor sign-off",
}

VALID_APPROVAL_STATUSES = {
    "PENDING",
    "APPROVED",
    "REJECTED",
}


def _valid_timestamp(value):
    if not isinstance(value, str) or not value.strip():
        return False

    try:
        parsed = datetime.fromisoformat(
            value.strip().replace("Z", "+00:00")
        )

        return (
            parsed.tzinfo is not None
            and parsed.utcoffset() is not None
        )

    except (ValueError, OverflowError):
        return False


def _audit_approval_gate(gate_name, evidence):
    result = {
        "gate": gate_name,
        "description": APPROVAL_GATES[gate_name],
        "status": "MISSING",
        "evidence_complete": False,
        "missing_fields": [],
    }

    if not isinstance(evidence, dict):
        result["missing_fields"] = [
            "status",
            "reviewer",
            "reviewer_role",
            "approved_at",
            "source_reference",
        ]
        return result

    status = evidence.get("status")

    if not isinstance(status, str):
        result["status"] = "INVALID"
        result["missing_fields"] = ["valid_status"]
        return result

    status = status.strip().upper()

    if status not in VALID_APPROVAL_STATUSES:
        result["status"] = "INVALID"
        result["missing_fields"] = ["valid_status"]
        return result

    result["status"] = status

    if status != "APPROVED":
        return result

    for field in (
        "reviewer",
        "reviewer_role",
        "source_reference",
    ):
        value = evidence.get(field)

        if not isinstance(value, str) or not value.strip():
            result["missing_fields"].append(field)

    if not _valid_timestamp(evidence.get("approved_at")):
        result["missing_fields"].append(
            "approved_at_timezone_aware"
        )

    result["evidence_complete"] = (
        len(result["missing_fields"]) == 0
    )

    return result


def _audit_test_evidence(evidence):
    result = {
        "gate": "clinical_validation",
        "status": "MISSING",
        "evidence_complete": False,
        "missing_fields": [],
        "test_count": None,
        "test_scope": None,
    }

    if not isinstance(evidence, dict):
        result["missing_fields"] = [
            "status",
            "test_count",
            "test_scope",
            "executed_at",
        ]
        return result

    status = evidence.get("status")

    if not isinstance(status, str):
        result["status"] = "INVALID"
        result["missing_fields"] = ["valid_status"]
        return result

    status = status.strip().upper()

    if status not in {"PENDING", "PASS", "FAIL"}:
        result["status"] = "INVALID"
        result["missing_fields"] = ["valid_status"]
        return result

    result["status"] = status

    test_count = evidence.get("test_count")

    if (
        isinstance(test_count, bool)
        or not isinstance(test_count, int)
        or test_count <= 0
    ):
        result["missing_fields"].append(
            "positive_integer_test_count"
        )
    else:
        result["test_count"] = test_count

    test_scope = evidence.get("test_scope")

    if not isinstance(test_scope, str) or not test_scope.strip():
        result["missing_fields"].append("test_scope")
    else:
        result["test_scope"] = test_scope.strip()

    if not _valid_timestamp(evidence.get("executed_at")):
        result["missing_fields"].append(
            "executed_at_timezone_aware"
        )

    result["evidence_complete"] = (
        status == "PASS"
        and not result["missing_fields"]
    )

    return result


def _audit_coverage_evidence(evidence):
    result = {
        "gate": "clinical_scenario_coverage",
        "evidence_complete": False,
        "missing_fields": [],
    }

    if not isinstance(evidence, dict):
        result["missing_fields"] = [
            "coverage_status",
            "required_group_count",
            "passed_group_count",
            "failed_group_count",
            "untested_group_count",
        ]
        return result

    required = evidence.get("required_group_count")
    passed = evidence.get("passed_group_count")
    failed = evidence.get("failed_group_count")
    untested = evidence.get("untested_group_count")

    counts = {
        "required_group_count": required,
        "passed_group_count": passed,
        "failed_group_count": failed,
        "untested_group_count": untested,
    }

    for field, value in counts.items():
        if (
            isinstance(value, bool)
            or not isinstance(value, int)
            or value < 0
        ):
            result["missing_fields"].append(field)

    if result["missing_fields"]:
        return result

    result["evidence_complete"] = (
        evidence.get("coverage_status")
        == "ALL_REQUIRED_GROUPS_PASSED"
        and required > 0
        and passed == required
        and failed == 0
        and untested == 0
    )

    if not result["evidence_complete"]:
        result["missing_fields"].append(
            "all_required_scenarios_must_pass"
        )

    return result


def evaluate_clinical_release_readiness(evidence):
    """
    Audit the completeness of recorded clinical release evidence.

    A complete report is not authenticated clinical approval
    and does not authorize production deployment.
    """

    if not isinstance(evidence, dict):
        return {
            "is_valid": False,
            "error": "Readiness evidence must be a dictionary.",
            "readiness_status": "INVALID_INPUT",
            "classification_enabled": False,
            "deployment_authorized": False,
        }

    gates = {}
    blockers = []

    for gate_name in APPROVAL_GATES:
        gate = _audit_approval_gate(
            gate_name,
            evidence.get(gate_name),
        )

        gates[gate_name] = gate

        if gate["status"] != "APPROVED":
            blockers.append({
                "gate": gate_name,
                "reason": "Approval is pending, missing or rejected.",
                "status": gate["status"],
            })

        elif not gate["evidence_complete"]:
            blockers.append({
                "gate": gate_name,
                "reason": "Approval evidence is incomplete.",
                "missing_fields": gate["missing_fields"],
            })

    test_gate = _audit_test_evidence(
        evidence.get("clinical_validation")
    )
    gates["clinical_validation"] = test_gate

    if not test_gate["evidence_complete"]:
        blockers.append({
            "gate": "clinical_validation",
            "reason": "Clinical test evidence is incomplete or not passing.",
            "status": test_gate["status"],
            "missing_fields": test_gate["missing_fields"],
        })

    coverage_gate = _audit_coverage_evidence(
        evidence.get("clinical_scenario_coverage")
    )
    gates["clinical_scenario_coverage"] = coverage_gate

    if not coverage_gate["evidence_complete"]:
        blockers.append({
            "gate": "clinical_scenario_coverage",
            "reason": "Required scenario coverage is incomplete.",
            "missing_fields": coverage_gate["missing_fields"],
        })

    status = (
        "EVIDENCE_COMPLETE_PENDING_AUTHENTICATED_RELEASE_AUTHORIZATION"
        if not blockers
        else "BLOCKED_PENDING_REVIEW_EVIDENCE"
    )

    return {
        "is_valid": True,
        "readiness_status": status,
        "gates": gates,
        "blockers": blockers,
        "approval_evidence_status": "RECORDED_NOT_AUTHENTICATED",
        "requires_authenticated_supervisor_authorization": True,
        "classification_enabled": False,
        "deployment_authorized": False,
        "nurse_feedback_used_as_clinical_approval": False,
        "notice": (
            "Evidence completeness does not authenticate reviewers, "
            "approve clinical rules, enable automated classification, "
            "or authorize deployment."
        ),
    }
