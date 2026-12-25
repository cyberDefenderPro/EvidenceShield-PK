
"""
EvidenceShield PK - Legal Document Loader

Extracts PDF and DOCX content while preserving source metadata
required by the Legal RAG pipeline.

This module does not decide whether a source is legally approved.
That decision belongs to source_validator.py.
"""

from pathlib import Path

import fitz
from docx import Document


def _build_page_metadata(
    file_path,
    document_metadata,
    page_number=None,
    paragraph_number=None,
):
    """Create a consistent metadata record for every extracted unit."""

    metadata = document_metadata or {}

    return {
        "document_id": metadata.get(
            "document_id",
            file_path.stem,
        ),
        "document_title": metadata.get(
            "title",
            metadata.get(
                "official_title",
                metadata.get(
                    "document_title",
                    file_path.name,
                ),
            ),
        ),
        "filename": file_path.name,
        "page_number": page_number,
        "paragraph_number": paragraph_number,

        # Legal source classification
        "legal_status": metadata.get(
            "legal_status",
            "unverified",
        ),
        "source_tier": metadata.get(
            "source_tier",
            "unverified",
        ),
        "statute_namespace": metadata.get(
            "statute_namespace",
            "UNCLASSIFIED",
        ),
        "amendment_reference": metadata.get(
            "amendment_reference",
            [],
        ),

        # Verification and approval information
        "source_identity_verified": metadata.get(
            "source_identity_verified",
            False,
        ),
        "official_provenance_verified": metadata.get(
            "official_provenance_verified",
            False,
        ),
        "legal_status_verified": metadata.get(
            "legal_status_verified",
            False,
        ),
        "approved_for_processing": metadata.get(
            "approved_for_processing",
            False,
        ),
        "approved_for_default_retrieval": metadata.get(
            "approved_for_default_retrieval",
            False,
        ),
        "approved_for_historical_retrieval": metadata.get(
            "approved_for_historical_retrieval",
            False,
        ),

        # Historical and integrity information
        "historical_only": metadata.get(
            "is_historical_only",
            False,
        ),
        "source_sha256": metadata.get(
            "source_sha256",
            metadata.get(
                "sha256_hash",
                metadata.get(
                    "expected_sha256",
                    metadata.get("sha256"),
                ),
            ),
        ),

        # Additional document controls
        "exclude_pages": metadata.get(
            "exclude_pages",
            [],
        ),
        "source_url": metadata.get(
            "source_url",
        ),
    }


def load_pdf(file_path, document_metadata=None):
    """
    Extract PDF text page by page.

    Page numbers are one-based, matching the PDF viewer.

    Pages listed in document_metadata["exclude_pages"] are
    deliberately excluded from extraction.
    """

    file_path = Path(file_path)

    if not file_path.is_file():
        raise FileNotFoundError(
            f"PDF file not found: {file_path}"
        )

    metadata = document_metadata or {}

    excluded_pages = {
        int(page_number)
        for page_number in metadata.get("exclude_pages", [])
    }

    pages = []

    with fitz.open(file_path) as pdf:

        for page_number, page in enumerate(pdf, start=1):

            if page_number in excluded_pages:
                print(
                    f"Excluded page {page_number} "
                    f"from {file_path.name}"
                )
                continue

            text = page.get_text("text").strip()

            if not text:
                continue

            page_metadata = _build_page_metadata(
                file_path=file_path,
                document_metadata=metadata,
                page_number=page_number,
            )

            page_metadata.update({
                "text": text,
                "text_warning": (
                    "Low text density; manual inspection recommended."
                    if len(text) < 40
                    else None
                ),
                "text_length": len(text),
            })

            pages.append(page_metadata)

    return pages


def load_docx(file_path, document_metadata=None):
    """
    Extract non-empty DOCX paragraphs.

    DOCX pagination is not reliable without rendering the document.
    Therefore page_number is None.
    """

    file_path = Path(file_path)

    if not file_path.is_file():
        raise FileNotFoundError(
            f"DOCX file not found: {file_path}"
        )

    metadata = document_metadata or {}
    document = Document(file_path)

    paragraphs = []

    for paragraph_number, paragraph in enumerate(
        document.paragraphs,
        start=1,
    ):

        text = paragraph.text.strip()

        if not text:
            continue

        paragraph_metadata = _build_page_metadata(
            file_path=file_path,
            document_metadata=metadata,
            page_number=None,
            paragraph_number=paragraph_number,
        )

        paragraph_metadata.update({
            "text": text,
            "text_warning": None,
            "text_length": len(text),
        })

        paragraphs.append(paragraph_metadata)

    return paragraphs


def load_document(file_path, document_metadata=None):
    """
    Select the appropriate loader based on file extension.

    Supported formats: PDF and DOCX.
    """

    file_path = Path(file_path)

    extension = file_path.suffix.lower()

    if extension == ".pdf":
        return load_pdf(
            file_path,
            document_metadata=document_metadata,
        )

    if extension == ".docx":
        return load_docx(
            file_path,
            document_metadata=document_metadata,
        )

    raise ValueError(
        f"Unsupported document format: {extension}. "
        "Only PDF and DOCX are supported."
    )
