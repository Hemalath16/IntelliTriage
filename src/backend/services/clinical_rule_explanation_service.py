
"""
IntelliTriage Clinical Rule Explanation and Traceability Service.

DRAFT REVIEW ONLY.

Explains candidate matches returned by the draft clinical rule evaluator
and records their source references.

This service does not diagnose patients, assign a final triage category,
or assign an urgency level.

All candidate matches remain subject to clinician review.
"""

WHO_ADULT_POSTER_URL = (
    "https://cdn.who.int/media/docs/default-source/"
    "integrated-health-services-%28ihs%29/csy/iitt/iitt_adult.pdf"
)

WHO_REFERENCE_CARD_URL = (
    "https://cdn.who.int/media/docs/default-source/"
    "integrated-health-services-%28ihs%29/csy/iitt/"
    "iitt_reference-card09165e1c-0df5-472d-ab53-45506191a7bd.pdf"
)

TRACEABILITY_SCHEMA_VERSION = "1.0.0"


def _as_dict(value):
    """Return a dictionary or an empty dictionary."""
    return value if isinstance(value, dict) else {}


def _as_list(value):
    """Return a list or an empty list."""
    return value if isinstance(value, list) else []


def _first_text(*values):
    """Return the first non-empty string."""
    for value in values:
        if isinstance(value, str) and value.strip():
            return value.strip()

    return None


def _review_items(value):
    """Keep only readable review items."""
    return [
        item
        for item in _as_list(value)
        if isinstance(item, (str, dict))
    ]


def _make_trace_entry(candidate, entry_type, source_kind):
    """
    Convert a draft candidate into a traceability record.

    Rule identifiers are implementation identifiers. They must not
    be represented as official WHO rule identifiers.
    """

    if not isinstance(candidate, dict):
        return None

    rule_identifier = _first_text(
        candidate.get("rule_id"),
        candidate.get("criterion_id"),
        candidate.get("reference_id"),
        candidate.get("code"),
    )

    finding = _first_text(
        candidate.get("description"),
        candidate.get("finding"),
        candidate.get("criterion"),
        candidate.get("name"),
        candidate.get("label"),
    )

    evidence_reference = _first_text(
        candidate.get("observation_name"),
        candidate.get("vital_sign"),
        candidate.get("evidence_reference"),
    )

    if source_kind == "WHO_IITT_REFERENCE_CARD":
        default_source_url = WHO_REFERENCE_CARD_URL
    else:
        default_source_url = WHO_ADULT_POSTER_URL

    source_url = _first_text(
        candidate.get("source_url"),
        candidate.get("source"),
    ) or default_source_url

    if not finding:
        finding = evidence_reference

    if not finding:
        return None

    entry = {
        "entry_type": entry_type,
        "rule_identifier": rule_identifier,
        "rule_identifier_origin": (
            "software_assigned"
            if rule_identifier
            else "not_provided"
        ),
        "source_document": source_kind,
        "source_url": source_url,
        "draft_source_category": _first_text(
            candidate.get("source_category"),
            candidate.get("category"),
        ),
        "finding": finding,
        "evidence_reference": evidence_reference,
        "source_step": _first_text(
            candidate.get("source_step"),
            candidate.get("step"),
        ),
        "evidence_status": "DRAFT_CANDIDATE_RECORDED",
        "review_status": "REQUIRES_CLINICIAN_REVIEW",
        "approved_for_automated_use": False,
    }

    # Preserve values only when the candidate actually provides them.
    if "value" in candidate:
        entry["evidence_value"] = candidate["value"]

    if "threshold" in candidate:
        entry["threshold"] = candidate["threshold"]

    if "recommended_action" in candidate:
        entry["draft_action_reference"] = (
            candidate["recommended_action"]
        )

    return entry


def build_rule_traceability(triage_result):
    """
    Build traceability information from a triage engine result.

    Expected input:
        A dictionary returned by run_triage_engine().

    Reads:
        clinical_rule_review.candidate_matches
        clinical_rule_review.high_risk_vital_signs
        clinical_rule_review.reference_card_review

    This function does not perform clinical rule evaluation.
    """

    if not isinstance(triage_result, dict):
        return {
            "is_valid": False,
            "error": "Triage result must be a dictionary.",
            "entries": [],
            "approved_for_automated_use": False,
        }

    review = triage_result.get("clinical_rule_review")

    if not isinstance(review, dict):
        return {
            "is_valid": True,
            "traceability_status": "NO_DRAFT_RULE_REVIEW",
            "ruleset_version": None,
            "clinical_approval_status": "PENDING",
            "classification_enabled": False,
            "approved_for_automated_use": False,
            "entries": [],
            "counts": {
                "candidate_matches": 0,
                "high_risk_vital_findings": 0,
                "reference_card_candidates": 0,
                "invalid_entries": 0,
            },
            "unassessed_observations": [],
            "unresolved_criteria": [],
            "unresolved_context": [],
        }

    entries = []
    invalid_entries = 0
    source_documents = []

    adult_candidates = _as_list(
        review.get("candidate_matches")
    )

    high_risk_findings = _as_list(
        review.get("high_risk_vital_signs")
    )

    reference_review = _as_dict(
        review.get("reference_card_review")
    )

    reference_candidates = _as_list(
        reference_review.get(
            "candidate_matches",
            reference_review.get("matches", []),
        )
    )

    for candidate in adult_candidates:
        entry = _make_trace_entry(
            candidate,
            entry_type="candidate_rule_match",
            source_kind="WHO_ADULT_IITT_POSTER",
        )

        if entry is None:
            invalid_entries += 1
        else:
            entries.append(entry)

    for finding in high_risk_findings:
        entry = _make_trace_entry(
            finding,
            entry_type="high_risk_vital_finding",
            source_kind="WHO_ADULT_IITT_POSTER",
        )

        if entry is None:
            invalid_entries += 1
        else:
            entries.append(entry)

    for candidate in reference_candidates:
        entry = _make_trace_entry(
            candidate,
            entry_type="reference_card_candidate",
            source_kind="WHO_IITT_REFERENCE_CARD",
        )

        if entry is None:
            invalid_entries += 1
        else:
            entries.append(entry)

    if adult_candidates or high_risk_findings:
        source_documents.append({
            "document": "WHO_ADULT_IITT_POSTER",
            "url": WHO_ADULT_POSTER_URL,
        })

    if reference_candidates or reference_review:
        source_documents.append({
            "document": "WHO_IITT_REFERENCE_CARD",
            "url": WHO_REFERENCE_CARD_URL,
        })

    traceability_status = (
        "CANDIDATES_RECORDED"
        if entries
        else "NO_CANDIDATE_MATCHES_RECORDED"
    )

    return {
        "is_valid": True,
        "schema_version": TRACEABILITY_SCHEMA_VERSION,
        "traceability_status": traceability_status,
        "ruleset_version": review.get("ruleset_version"),
        "clinical_approval_status": review.get(
            "clinical_approval_status",
            "PENDING",
        ),
        "classification_enabled": False,
        "approved_for_automated_use": False,
        "requires_clinician_review": True,
        "source_documents": source_documents,
        "entries": entries,
        "counts": {
            "candidate_matches": len(adult_candidates),
            "high_risk_vital_findings": len(high_risk_findings),
            "reference_card_candidates": len(reference_candidates),
            "invalid_entries": invalid_entries,
        },
        "unassessed_observations": _review_items(
            review.get("unassessed_observations")
        ),
        "unresolved_criteria": _review_items(
            review.get("unresolved_criteria")
        ) + _review_items(
            reference_review.get("unresolved_criteria")
        ),
        "unresolved_context": _review_items(
            review.get("unresolved_context")
        ),
    }


def generate_clinical_rule_explanation(triage_result):
    """
    Generate a human-readable explanation of draft rule review.

    The explanation is based only on the supplied engine result.
    It does not independently interpret symptoms or invent rules.
    """

    if not isinstance(triage_result, dict):
        return {
            "is_valid": False,
            "error": "Triage result must be a dictionary.",
            "summary": "Clinical review information is unavailable.",
            "details": [],
            "requires_clinician_review": True,
            "classification_enabled": False,
            "approved_for_automated_use": False,
        }

    traceability = build_rule_traceability(triage_result)

    if not traceability["is_valid"]:
        return {
            "is_valid": False,
            "error": traceability.get("error"),
            "summary": "Clinical review information is unavailable.",
            "details": [],
            "requires_clinician_review": True,
            "classification_enabled": False,
            "approved_for_automated_use": False,
        }

    review = _as_dict(
        triage_result.get("clinical_rule_review")
    )

    missing_information = _review_items(
        triage_result.get("missing_information")
    )

    entries = traceability.get("entries", [])

    # When there is no draft review, retain the existing explanation
    # rather than inventing a rule explanation.
    if not review:
        existing_explanation = _as_dict(
            triage_result.get("explanation")
        )

        summary = _first_text(
            existing_explanation.get("summary")
        ) or "Clinical classification remains pending."

        clinical_detail = _first_text(
            existing_explanation.get(
                "clinical_rule_explanation"
            )
        )

        details = []

        if clinical_detail:
            details.append(clinical_detail)

        return {
            "is_valid": True,
            "explanation_status": "NO_DRAFT_RULE_REVIEW",
            "summary": summary,
            "details": details,
            "traceability": traceability,
            "missing_information": missing_information,
            "requires_clinician_review": True,
            "classification_enabled": False,
            "approved_for_automated_use": False,
        }

    counts = traceability["counts"]

    candidate_count = (
        counts["candidate_matches"]
        + counts["reference_card_candidates"]
    )

    vital_count = counts["high_risk_vital_findings"]

    if candidate_count == 0 and vital_count == 0:
        summary = (
            "The draft evaluator recorded no candidate rule matches "
            "or high-risk vital-sign findings. This does not establish "
            "low acuity or GREEN eligibility."
        )
    else:
        summary = (
            "The draft clinical review recorded "
            f"{candidate_count} candidate rule match(es) and "
            f"{vital_count} high-risk vital-sign finding(s). "
            "These findings require clinician review and are not "
            "a final triage classification."
        )

    details = []

    for entry in entries:
        finding = entry.get("finding", "Unspecified finding")

        identifier = entry.get("rule_identifier")

        detail = f"Draft review recorded: {finding}."

        if identifier:
            detail += (
                f" Implementation rule identifier: {identifier}."
            )

        evidence_reference = entry.get("evidence_reference")

        if evidence_reference:
            detail += (
                f" Recorded evidence reference: {evidence_reference}."
            )

        evidence_value = entry.get("evidence_value")

        if evidence_value is not None:
            detail += f" Recorded value: {evidence_value}."

        threshold = entry.get("threshold")

        if threshold is not None:
            detail += f" Reference threshold: {threshold}."

        detail += (
            " This is a draft candidate only and must not be treated "
            "as a confirmed clinical decision."
        )

        details.append(detail)

    unassessed = traceability.get(
        "unassessed_observations", []
    )

    unresolved = traceability.get(
        "unresolved_criteria", []
    )

    unresolved_context = traceability.get(
        "unresolved_context", []
    )

    if unassessed:
        details.append(
            "Observations recorded as unknown or not assessed: "
            + ", ".join(str(item) for item in unassessed)
            + "."
        )

    if unresolved:
        details.append(
            f"{len(unresolved)} unresolved clinical review item(s) "
            "remain."
        )

    if unresolved_context:
        details.append(
            f"{len(unresolved_context)} unresolved assessment "
            "context item(s) remain."
        )

    if missing_information:
        details.append(
            f"{len(missing_information)} missing information item(s) "
            "remain in the assessment."
        )

    return {
        "is_valid": True,
        "explanation_status": "DRAFT_CLINICAL_REVIEW",
        "summary": summary,
        "details": details,
        "traceability": traceability,
        "missing_information": missing_information,
        "unassessed_observations": unassessed,
        "unresolved_criteria": unresolved,
        "unresolved_context": unresolved_context,
        "requires_clinician_review": True,
        "classification_enabled": False,
        "approved_for_automated_use": False,
        "final_category": None,
        "urgency_level": None,
    }
