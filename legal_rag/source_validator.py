
"""
EvidenceShield PK - Legal RAG Source Validator

Separates:
1. Backend processing eligibility
2. Current/default legal retrieval eligibility
3. Historical retrieval eligibility

A document being processable does NOT automatically make it
approved for legal answers.
"""

from typing import Any, Dict, List, Optional


VALID_SOURCE_TIERS = {
    "primary_consolidated",
    "amendment_2025",
    "amendment_2023",
    "historical_baseline",
}

CURRENT_SOURCE_TIERS = {
    "primary_consolidated",
    "amendment_2025",
    "amendment_2023",
}

HISTORICAL_SOURCE_TIERS = {
    "historical_baseline",
}


def _is_true(value: Any) -> bool:
    """Accept only an actual Boolean True."""
    return value is True


def validate_source_record(
    source: Dict[str, Any],
    include_historical: bool = False,
    for_indexing: bool = False,
    retrieval_mode: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Validate one manifest source.

    Parameters
    ----------
    source:
        One document record from source_manifest.json.

    include_historical:
        Backward-compatible option for callers that request
        historical sources.

    for_indexing:
        Retained for compatibility with existing callers.
        Eligibility still depends on explicit approval flags.

    retrieval_mode:
        "default", "historical", or "processing".

    Returns
    -------
    Dictionary containing eligibility flags and diagnostic reasons.
    """

    if not isinstance(source, dict):
        return {
            "document_id": None,
            "processing_eligible": False,
            "default_retrieval_eligible": False,
            "historical_retrieval_eligible": False,
            "eligible": False,
            "reasons": ["Source record is not a valid dictionary."],
        }

    document_id = source.get("document_id")
    source_tier = source.get("source_tier")

    reasons: List[str] = []

    valid_tier = source_tier in VALID_SOURCE_TIERS

    # Processing approval is intentionally separate from legal approval.
    processing_eligible = (
        _is_true(source.get("approved_for_processing"))
        and valid_tier
    )

    if not _is_true(source.get("approved_for_processing")):
        reasons.append("Source has not been approved for backend processing.")

    if not valid_tier:
        reasons.append(
            f"Invalid or missing source tier: {source_tier!r}."
        )

    identity_verified = _is_true(
        source.get("source_identity_verified")
    )
    provenance_verified = _is_true(
        source.get("official_provenance_verified")
    )
    legal_status_verified = _is_true(
        source.get("legal_status_verified")
    )

    common_retrieval_requirements = (
        processing_eligible
        and identity_verified
        and provenance_verified
        and legal_status_verified
    )

    if not identity_verified:
        reasons.append("Source identity has not been verified.")

    if not provenance_verified:
        reasons.append("Official source provenance has not been verified.")

    if not legal_status_verified:
        reasons.append("Legal status has not been verified.")

    is_historical_only = _is_true(
        source.get("is_historical_only")
    )

    default_retrieval_eligible = (
        common_retrieval_requirements
        and source_tier in CURRENT_SOURCE_TIERS
        and not is_historical_only
        and _is_true(
            source.get("approved_for_default_retrieval")
        )
        and _is_true(source.get("include_in_default_index"))
    )

    historical_retrieval_eligible = (
        common_retrieval_requirements
        and source_tier in HISTORICAL_SOURCE_TIERS
        and is_historical_only
        and _is_true(
            source.get("approved_for_historical_retrieval")
        )
    )

    if (
        source_tier in CURRENT_SOURCE_TIERS
        and not _is_true(source.get("approved_for_default_retrieval"))
    ):
        reasons.append(
            "Source has not been approved for default legal retrieval."
        )

    if (
        source_tier in HISTORICAL_SOURCE_TIERS
        and not _is_true(source.get("approved_for_historical_retrieval"))
    ):
        reasons.append(
            "Source has not been approved for historical retrieval."
        )

    if retrieval_mode is None:
        retrieval_mode = (
            "historical" if include_historical else "default"
        )

    if retrieval_mode == "processing":
        eligible = processing_eligible
    elif retrieval_mode == "historical":
        eligible = historical_retrieval_eligible
    else:
        eligible = default_retrieval_eligible

    return {
        "document_id": document_id,
        "source_tier": source_tier,
        "processing_eligible": processing_eligible,
        "default_retrieval_eligible": default_retrieval_eligible,
        "historical_retrieval_eligible": historical_retrieval_eligible,
        "eligible": eligible,
        "reasons": reasons,
    }


def is_eligible_source(
    source: Dict[str, Any],
    include_historical: bool = False,
    for_indexing: bool = False,
    retrieval_mode: Optional[str] = None,
) -> bool:
    """
    Backward-compatible Boolean eligibility function.

    Existing calls such as is_eligible_source(source) continue to
    check default legal retrieval.

    Use include_historical=True or retrieval_mode="historical"
    to check historical retrieval eligibility.

    Use retrieval_mode="processing" to check processing eligibility.
    """

    result = validate_source_record(
        source=source,
        include_historical=include_historical,
        for_indexing=for_indexing,
        retrieval_mode=retrieval_mode,
    )

    return bool(result["eligible"])


def get_source_validation_report(
    sources: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """Return validation results for every manifest source."""

    if not isinstance(sources, list):
        return []

    return [
        validate_source_record(source, retrieval_mode="default")
        for source in sources
    ]
