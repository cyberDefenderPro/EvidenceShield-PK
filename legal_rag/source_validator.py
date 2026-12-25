
"""
Source validation and retrieval eligibility for EvidenceShield PK.

Supported source tiers:
- primary_consolidated
- amendment_2025
- amendment_2023
- historical_baseline

Processing approval does not automatically make a document
eligible for current-law retrieval.
"""

CURRENT_RETRIEVAL_TIERS = {
    "primary_consolidated",
    "amendment_2025",
    "amendment_2023",
}

HISTORICAL_RETRIEVAL_TIERS = {
    "historical_baseline",
}

VALID_SOURCE_TIERS = (
    CURRENT_RETRIEVAL_TIERS | HISTORICAL_RETRIEVAL_TIERS
)


def get_source_tier(document):
    """Return the normalized source tier."""
    if not isinstance(document, dict):
        return ""

    return str(document.get("source_tier", "")).strip().lower()


def is_source_approved_for_processing(document):
    """
    Check whether a source is approved for backend ingestion.

    This is separate from approval for legal retrieval.
    """
    if not isinstance(document, dict):
        return False

    return (
        document.get("approved_for_processing") is True
        and get_source_tier(document) in VALID_SOURCE_TIERS
    )


def is_eligible_source(
    document,
    include_historical=False,
):
    """
    Determine whether a document can enter a retrieval collection.

    Default mode:
        Primary consolidated and amendment sources only.

    Historical mode:
        Historical baseline only.

    All sources must pass identity, legal-status and
    retrieval-approval checks.
    """

    if not isinstance(document, dict):
        return False

    if not is_source_approved_for_processing(document):
        return False

    if document.get("source_identity_verified") is not True:
        return False

    if document.get("legal_status_verified") is not True:
        return False

    tier = get_source_tier(document)

    if include_historical:
        return (
            tier in HISTORICAL_RETRIEVAL_TIERS
            and document.get(
                "approved_for_historical_retrieval"
            ) is True
        )

    return (
        tier in CURRENT_RETRIEVAL_TIERS
        and document.get(
            "approved_for_default_retrieval"
        ) is True
        and document.get("is_historical_only") is not True
    )


def filter_eligible_sources(
    documents,
    include_historical=False,
):
    """Return only sources eligible for the selected retrieval mode."""

    if not isinstance(documents, list):
        return []

    return [
        document
        for document in documents
        if is_eligible_source(
            document,
            include_historical=include_historical,
        )
    ]


def get_source_status_message(
    document,
    include_historical=False,
):
    """Explain why a source is or is not eligible."""

    if not isinstance(document, dict):
        return "Invalid document metadata."

    if not is_source_approved_for_processing(document):
        return "Source has not been approved for backend processing or has an invalid source tier."

    if document.get("source_identity_verified") is not True:
        return "Source identity has not been verified."

    if document.get("legal_status_verified") is not True:
        return "Legal status has not been verified."

    tier = get_source_tier(document)

    if include_historical:
        if tier not in HISTORICAL_RETRIEVAL_TIERS:
            return "This source is not classified as historical baseline."

        if document.get("approved_for_historical_retrieval") is not True:
            return "Historical retrieval approval is missing."

        return "Eligible for historical retrieval."

    if tier in HISTORICAL_RETRIEVAL_TIERS:
        return "Historical baseline; excluded from default retrieval."

    if tier not in CURRENT_RETRIEVAL_TIERS:
        return "Unsupported source tier."

    if document.get("is_historical_only") is True:
        return "Historical-only source; excluded from default retrieval."

    if document.get("approved_for_default_retrieval") is not True:
        return "Default retrieval approval is missing."

    return "Eligible for default retrieval."
