
from pathlib import Path

import fitz
from docx import Document


def load_pdf(file_path, document_metadata=None):
    """
    Extract text from a PDF while retaining page numbers.

    Returns a list of page-level records.
    """

    file_path = Path(file_path)

    if not file_path.exists():
        raise FileNotFoundError(
            f"PDF file not found: {file_path}"
        )

    metadata = document_metadata or {}
    pages = []

    with fitz.open(file_path) as pdf:

        for page_number, page in enumerate(pdf, start=1):

            text = page.get_text("text").strip()

            if not text:
                continue

            pages.append({
                "text": text,
                "page_number": page_number,
                "document_id": metadata.get(
                    "document_id",
                    file_path.stem
                ),
                "document_title": metadata.get(
                    "official_title",
                    file_path.name
                ),
                "filename": file_path.name,
                "legal_status": metadata.get(
                    "legal_status",
                    "unverified"
                ),
                "source_verification": metadata.get(
                    "source_verification",
                    "unverified"
                ),
                "document_tier": metadata.get(
                    "document_tier",
                    "unverified"
                ),
                "historical_only": metadata.get(
                    "is_historical_only",
                    False
                ),
                "text_warning": (
                    "Low text density; manual inspection recommended."
                    if len(text) < 40
                    else None
                ),
            })

    return pages


def load_docx(file_path, document_metadata=None):
    """
    Extract paragraphs from a DOCX document.

    DOCX documents do not have reliable fixed page numbers,
    so page_number is recorded as None.
    """

    file_path = Path(file_path)

    if not file_path.exists():
        raise FileNotFoundError(
            f"DOCX file not found: {file_path}"
        )

    metadata = document_metadata or {}
    document = Document(file_path)

    paragraphs = []

    for paragraph_number, paragraph in enumerate(
        document.paragraphs,
        start=1
    ):

        text = paragraph.text.strip()

        if not text:
            continue

        paragraphs.append({
            "text": text,
            "page_number": None,
            "paragraph_number": paragraph_number,
            "document_id": metadata.get(
                "document_id",
                file_path.stem
            ),
            "document_title": metadata.get(
                "official_title",
                file_path.name
            ),
            "filename": file_path.name,
            "legal_status": metadata.get(
                "legal_status",
                "unverified"
            ),
            "source_verification": metadata.get(
                "source_verification",
                "unverified"
            ),
            "document_tier": metadata.get(
                "document_tier",
                "unverified"
            ),
            "historical_only": metadata.get(
                "is_historical_only",
                False
            ),
            "text_warning": None,
        })

    return paragraphs


def load_document(file_path, document_metadata=None):
    """
    Automatically select the supported document loader.
    """

    file_path = Path(file_path)

    extension = file_path.suffix.lower()

    if extension == ".pdf":
        return load_pdf(
            file_path,
            document_metadata
        )

    if extension == ".docx":
        return load_docx(
            file_path,
            document_metadata
        )

    raise ValueError(
        f"Unsupported document format: {extension}. "
        "Only PDF and DOCX are supported."
    )
