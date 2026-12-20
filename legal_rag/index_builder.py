
"""
Legal document indexing pipeline for EvidenceShield PK.

Loads approved documents, extracts text, creates chunks,
generates embeddings and builds a FAISS vector index.
"""

import json
from pathlib import Path

from legal_rag.document_loader import load_document
from legal_rag.text_chunker import split_into_chunks
from legal_rag.embeddings import generate_embeddings
from legal_rag.vector_store import build_vector_store
from legal_rag.source_validator import is_eligible_source


BASE_DIR = Path(__file__).resolve().parent.parent

DEFAULT_DOCUMENT_DIR = BASE_DIR / "legal_data" / "documents"

DEFAULT_MANIFEST_PATH = (
    BASE_DIR / "legal_data" / "source_manifest.json"
)

DEFAULT_INDEX_DIR = (
    BASE_DIR / "legal_data" / "vector_index"
)


def load_manifest(manifest_path):
    """Read the legal source manifest."""

    manifest_path = Path(manifest_path)

    if not manifest_path.is_file():
        raise FileNotFoundError(
            "Legal source manifest was not found."
        )

    with open(manifest_path, "r", encoding="utf-8") as file:
        data = json.load(file)

    if isinstance(data, list):
        return data

    if isinstance(data, dict):
        documents = data.get("documents", [])

        if isinstance(documents, list):
            return documents

    raise ValueError("Invalid legal source manifest.")


def build_legal_index(
    manifest_path=None,
    document_dir=None,
    output_dir=None,
    include_historical=False,
):
    """
    Build a FAISS index using approved legal documents.

    Documents must have:
    - Verified source identity.
    - Verified legal status.
    - Explicit retrieval approval.
    """

    manifest_path = Path(
        manifest_path or DEFAULT_MANIFEST_PATH
    )

    document_dir = Path(
        document_dir or DEFAULT_DOCUMENT_DIR
    )

    output_dir = Path(
        output_dir or DEFAULT_INDEX_DIR
    )

    documents = load_manifest(manifest_path)

    eligible_documents = [
        document
        for document in documents
        if isinstance(document, dict)
        and is_eligible_source(
            document,
            include_historical=include_historical,
        )
    ]

    if not eligible_documents:
        raise ValueError(
            "No approved legal documents are available "
            "for indexing."
        )

    if not document_dir.is_dir():
        raise FileNotFoundError(
            "Legal document directory does not exist."
        )

    all_chunks = []
    skipped_documents = []
    processed_documents = []

    for document in eligible_documents:

        filename = document.get("local_filename")

        if not filename:
            skipped_documents.append({
                "document_id": document.get("document_id"),
                "reason": "No local filename specified.",
            })
            continue

        file_path = document_dir / filename

        if not file_path.is_file():
            skipped_documents.append({
                "document_id": document.get("document_id"),
                "reason": "Document file not found.",
            })
            continue

        try:
            pages = load_document(
                file_path,
                document_metadata=document,
            )

            if not pages:
                skipped_documents.append({
                    "document_id": document.get("document_id"),
                    "reason": (
                        "No extractable text. OCR or manual "
                        "inspection may be required."
                    ),
                })
                continue

            chunks = split_into_chunks(pages)

            if not chunks:
                skipped_documents.append({
                    "document_id": document.get("document_id"),
                    "reason": "No searchable text chunks produced.",
                })
                continue

            for chunk in chunks:
                chunk["filename"] = filename

            all_chunks.extend(chunks)

            processed_documents.append(
                document.get("document_id")
            )

        except Exception as error:
            skipped_documents.append({
                "document_id": document.get("document_id"),
                "reason": str(error),
            })

    if not all_chunks:
        raise ValueError(
            "No searchable passages could be extracted "
            "from the approved documents."
        )

    texts = [
        chunk["text"]
        for chunk in all_chunks
    ]

    embeddings = generate_embeddings(texts)

    index_information = build_vector_store(
        chunks=all_chunks,
        embeddings=embeddings,
        output_dir=output_dir,
    )

    return {
        "success": True,
        "processed_documents": processed_documents,
        "skipped_documents": skipped_documents,
        "total_chunks": len(all_chunks),
        "index_information": index_information,
    }
