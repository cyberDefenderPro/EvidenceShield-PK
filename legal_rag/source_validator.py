
"""
Source validation and retrieval eligibility for EvidenceShield PK.

Processing eligibility is separate from legal retrieval eligibility.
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
    if not isinstance(document, dict):
        return ""

    return str(document.get("source_tier", "")).strip().lower()


def is_source_approved_for_processing(document):
    """Allow controlled ingestion without implying legal authority."""

    if not isinstance(document, dict):
        return False

    return (
        document.get("approved_for_processing") is True
        and get_source_tier(document) in VALID_SOURCE_TIERS
        and document.get("source_identity_verified") is True
    )


def is_eligible_source(document, include_historical=False):
    """
    Determine whether a source may be used for legal retrieval.

    Both official provenance and legal status must be verified.
    """

    if not is_source_approved_for_processing(document):
        return False

    if document.get("official_provenance_verified") is not True:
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


def filter_eligible_sources(documents, include_historical=False):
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


def get_source_status_message(document, include_historical=False):

    if not isinstance(document, dict):
        return "Invalid document metadata."

    if not is_source_approved_for_processing(document):
        return (
            "Not approved for processing, or source identity "
            "or source tier is invalid."
        )

    if document.get("official_provenance_verified") is not True:
        return "Official source provenance has not been verified."

    if document.get("legal_status_verified") is not True:
        return "Legal status has not been verified."

    tier = get_source_tier(document)

    if include_historical:
        if tier not in HISTORICAL_RETRIEVAL_TIERS:
            return "Not classified as a historical baseline."

        if document.get(
            "approved_for_historical_retrieval"
        ) is not True:
            return "Historical retrieval approval is missing."

        return "Eligible for historical retrieval."

    if tier == "historical_baseline":
        return "Historical baseline; excluded from current-law retrieval."

    if tier not in CURRENT_RETRIEVAL_TIERS:
        return "Unsupported source tier."

    if document.get("is_historical_only") is True:
        return "Historical-only source."

    if document.get(
        "approved_for_default_retrieval"
    ) is not True:
        return "Default retrieval approval is missing."

    return "Eligible for default retrieval."
