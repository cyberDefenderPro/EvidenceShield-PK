
"""
Source eligibility checks for EvidenceShield PK.

Current and historical documents follow separate approval paths.
"""

APPROVED_CURRENT_STATUSES = {
    "in_force",
    "amended_and_in_force",
}

APPROVED_HISTORICAL_STATUSES = {
    "repealed",
    "expired",
    "superseded",
    "historical",
}


def is_eligible_source(document, include_historical=False):
    """
    Check whether a document is approved for retrieval.

    Current mode:
        Requires current retrieval approval.

    Historical mode:
        Requires separate historical retrieval approval.
    """

    if not isinstance(document, dict):
        return False

    if document.get("legal_status_verified") is not True:
        return False

    if document.get("source_identity_verified") is not True:
        return False

    legal_status = str(
        document.get("legal_status", "")
    ).strip().lower()

    if include_historical:

        if document.get("approved_for_historical_retrieval") is not True:
            return False

        if document.get("is_historical_only") is not True:
            return False

        return legal_status in APPROVED_HISTORICAL_STATUSES

    if document.get("approved_for_default_retrieval") is not True:
        return False

    if document.get("is_historical_only") is True:
        return False

    return legal_status in APPROVED_CURRENT_STATUSES


def filter_eligible_sources(
    documents,
    include_historical=False,
):
    """Return documents eligible for the requested retrieval mode."""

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
    """Explain why a document is or is not eligible."""

    if not isinstance(document, dict):
        return "Invalid document metadata."

    if document.get("source_identity_verified") is not True:
        return "Source identity has not been verified."

    if document.get("legal_status_verified") is not True:
        return "Legal status has not been verified."

    legal_status = str(
        document.get("legal_status", "")
    ).strip().lower()

    if include_historical:

        if document.get("approved_for_historical_retrieval") is not True:
            return "Document has not been approved for historical retrieval."

        if document.get("is_historical_only") is not True:
            return "Document is not classified as historical-only."

        if legal_status not in APPROVED_HISTORICAL_STATUSES:
            return "Document does not have an approved historical legal status."

        return "Eligible for historical retrieval only."

    if document.get("is_historical_only") is True:
        return "Historical document; excluded from current-law retrieval."

    if document.get("approved_for_default_retrieval") is not True:
        return "Document has not been approved for current retrieval."

    if legal_status not in APPROVED_CURRENT_STATUSES:
        return "Document is not marked as verified current legislation."

    return "Eligible for current retrieval."
