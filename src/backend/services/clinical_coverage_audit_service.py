
"""
Clinical scenario coverage audit.

Checks test evidence for the existing Adult IITT feature groups.
Does not implement or change clinical rules or thresholds.
"""

REQUIRED_SCENARIO_GROUPS = {
    "adult_red_candidates",
    "adult_yellow_candidates",
    "high_risk_vital_signs",
    "trauma",
    "burns",
    "threatened_limb",
    "respiratory_distress",
    "ingestion_exposure",
    "pregnancy",
    "missing_unknown_conflicting_observations",
}

VALID_TEST_STATUSES = {"PASS", "FAIL"}


def audit_clinical_scenario_coverage(
    test_results,
    required_groups=None,
):
    """Report scenario groups with passed, failed or missing evidence."""

    if not isinstance(test_results, list):
        return {
            "is_valid": False,
            "error": "Test results must be a list.",
        }

    groups = (
        set(REQUIRED_SCENARIO_GROUPS)
        if required_groups is None
        else set(required_groups)
    )

    if not groups or any(
        not isinstance(item, str) or not item.strip()
        for item in groups
    ):
        return {
            "is_valid": False,
            "error": "Required scenario groups must be non-empty text values.",
        }

    normalized = []

    for index, item in enumerate(test_results):
        if not isinstance(item, dict):
            return {
                "is_valid": False,
                "error": f"Test result {index} must be an object.",
            }

        group = item.get("scenario_group")
        test_id = item.get("test_id")
        status = item.get("status")

        if not isinstance(group, str) or not group.strip():
            return {
                "is_valid": False,
                "error": f"Test result {index} requires scenario_group.",
            }

        if not isinstance(test_id, str) or not test_id.strip():
            return {
                "is_valid": False,
                "error": f"Test result {index} requires test_id.",
            }

        if not isinstance(status, str) or status.strip().upper() not in VALID_TEST_STATUSES:
            return {
                "is_valid": False,
                "error": f"Test result {index} must have PASS or FAIL status.",
            }

        normalized.append({
            "scenario_group": group.strip(),
            "test_id": test_id.strip(),
            "status": status.strip().upper(),
            "source_reference": item.get("source_reference"),
        })

    report = {}

    for group in sorted(groups):
        matching = [
            item for item in normalized
            if item["scenario_group"] == group
        ]

        passed = [
            item for item in matching
            if item["status"] == "PASS"
        ]

        failed = [
            item for item in matching
            if item["status"] == "FAIL"
        ]

        if failed:
            status = "FAIL"
        elif passed:
            status = "PASS"
        else:
            status = "NOT_TESTED"

        report[group] = {
            "status": status,
            "passed_test_count": len(passed),
            "failed_test_count": len(failed),
            "test_ids": [
                item["test_id"] for item in matching
            ],
        }

    passed_groups = sum(
        1 for item in report.values()
        if item["status"] == "PASS"
    )

    failed_groups = sum(
        1 for item in report.values()
        if item["status"] == "FAIL"
    )

    untested_groups = sum(
        1 for item in report.values()
        if item["status"] == "NOT_TESTED"
    )

    total = len(report)

    return {
        "is_valid": True,
        "coverage_status": (
            "ALL_REQUIRED_GROUPS_PASSED"
            if passed_groups == total
            else "COVERAGE_REVIEW_REQUIRED"
        ),
        "required_group_count": total,
        "passed_group_count": passed_groups,
        "failed_group_count": failed_groups,
        "untested_group_count": untested_groups,
        "coverage_percentage": round(
            passed_groups / total * 100,
            2,
        ),
        "groups": report,
        "classification_enabled": False,
        "clinical_approval_status": "PENDING",
    }
