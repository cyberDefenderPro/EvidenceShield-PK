
"""
Legal passage retrieval for EvidenceShield PK.

Only passages belonging to explicitly approved documents
can be returned for legal answers.
"""

import json
from pathlib import Path

import faiss
import numpy as np

from legal_rag.embeddings import generate_query_embedding
from legal_rag.source_validator import is_eligible_source


def load_document_manifest(manifest_path):
    """Load legal document metadata from the JSON manifest."""

    manifest_path = Path(manifest_path)

    if not manifest_path.is_file():
        raise FileNotFoundError(
            "Legal document manifest was not found."
        )

    with open(manifest_path, "r", encoding="utf-8") as file:
        manifest = json.load(file)

    if isinstance(manifest, list):
        documents = manifest

    elif isinstance(manifest, dict):
        documents = manifest.get("documents", [])

    else:
        raise ValueError("Invalid legal document manifest format.")

    if not isinstance(documents, list):
        raise ValueError(
            "The manifest documents field must be a list."
        )

    return documents


def retrieve_legal_passages(
    question,
    index,
    metadata,
    manifest_path,
    top_k=5,
    include_historical=False,
):
    """
    Retrieve relevant passages from the FAISS index.

    Results are filtered using the legal source manifest
    before they are returned to the answer generator.
    """

    if not isinstance(question, str) or not question.strip():
        raise ValueError("Please enter a legal question.")

    if not isinstance(top_k, int) or top_k < 1 or top_k > 20:
        raise ValueError("top_k must be between 1 and 20.")

    if index is None or index.ntotal == 0:
        return []

    if len(metadata) != index.ntotal:
        raise ValueError(
            "Index and metadata record counts do not match."
        )

    documents = load_document_manifest(manifest_path)

    eligible_documents = {}

    for document in documents:

        if not isinstance(document, dict):
            continue

        if is_eligible_source(
            document,
            include_historical=include_historical,
        ):
            document_id = document.get("document_id")

            if document_id:
                eligible_documents[str(document_id)] = document

    if not eligible_documents:
        return []

    # Identify only chunks belonging to eligible documents.
    eligible_positions = []

    for position, chunk in enumerate(metadata):

        document_id = str(chunk.get("document_id", ""))

        if document_id in eligible_documents:
            eligible_positions.append(position)

    if not eligible_positions:
        return []

    # Reconstruct only eligible vectors for a restricted search.
    vectors = np.vstack([
        index.reconstruct(position)
        for position in eligible_positions
    ]).astype("float32")

    restricted_index = faiss.IndexFlatIP(index.d)
    restricted_index.add(vectors)

    query_embedding = generate_query_embedding(question)
    query_embedding = np.asarray(
        [query_embedding],
        dtype="float32",
    )

    scores, positions = restricted_index.search(
        query_embedding,
        min(top_k, len(eligible_positions)),
    )

    results = []

    for score, restricted_position in zip(
        scores[0],
        positions[0],
    ):

        if restricted_position < 0:
            continue

        original_position = eligible_positions[
            int(restricted_position)
        ]

        chunk = metadata[original_position]

        document_id = str(chunk.get("document_id", ""))
        document = eligible_documents[document_id]

        result = {
            "text": chunk.get("text", ""),
            "score": float(score),
            "chunk_id": chunk.get("chunk_id"),
            "document_id": document_id,
            "document_title": document.get(
                "official_title",
                chunk.get("document_title", "Unknown document"),
            ),
            "filename": chunk.get("filename"),
            "page_number": chunk.get("page_number"),
            "section_reference": chunk.get(
                "section_reference",
                "Unspecified section",
            ),
            "legal_status": document.get("legal_status"),
            "historical_only": document.get(
                "is_historical_only",
                False,
            ),
            "source_verification": document.get(
                "source_verification",
                "unverified",
            ),
        }

        results.append(result)

    return results
