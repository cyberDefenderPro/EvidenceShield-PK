
"""
Source eligibility checks for EvidenceShield PK.

A document must have verified identity, legal status,
and explicit approval before it can be used for answers.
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
    Determine whether a document is eligible for retrieval.

    Current mode:
        Only approved, verified current legal documents.

    Historical mode:
        Only explicitly approved and verified historical
        documents marked historical_only=True.
    """

    if not isinstance(document, dict):
        return False

    if document.get("approved_for_default_retrieval") is not True:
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

    if document.get("is_historical_only") is True:
        return False

    return legal_status in APPROVED_CURRENT_STATUSES


def filter_eligible_sources(
    documents,
    include_historical=False,
):
    """
    Return only documents eligible for the requested mode.
    """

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


def get_source_status_message(document):
    """
    Return a human-readable explanation of source eligibility.
    """

    if not isinstance(document, dict):
        return "Invalid document metadata."

    if document.get("source_identity_verified") is not True:
        return "Source identity has not been verified."

    if document.get("legal_status_verified") is not True:
        return "Legal status has not been verified."

    if document.get("is_historical_only") is True:
        return "Historical document; not eligible as current law."

    if document.get("approved_for_default_retrieval") is not True:
        return "Document has not been approved for current retrieval."

    if document.get("legal_status", "").lower() not in APPROVED_CURRENT_STATUSES:
        return "Document is not marked as verified current legislation."

    return "Eligible for current retrieval."
