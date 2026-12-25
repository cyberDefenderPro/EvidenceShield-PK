
"""
Legal passage retrieval for EvidenceShield PK.

Features:
- Approved-source-only retrieval
- Separate current and historical indexes
- Strict chunk-level approval validation
- Namespace and review-status validation
- Semantic retrieval using FAISS
- Exact section-number matching
- Correct manifest document-title mapping
"""

import json
import re
from pathlib import Path

import faiss
import numpy as np

from legal_rag.embeddings import generate_query_embedding
from legal_rag.source_validator import is_eligible_source
from legal_rag.vector_store import load_vector_store


BASE_DIR = Path(__file__).resolve().parent.parent

DEFAULT_INDEX_DIR = (
    BASE_DIR / "legal_data" / "vector_index"
)

HISTORICAL_INDEX_DIR = (
    BASE_DIR / "legal_data" / "historical_vector_index"
)

HISTORICAL_NAMESPACE = "PECA_2016"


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
        raise ValueError(
            "Invalid legal document manifest format."
        )

    if not isinstance(documents, list):
        raise ValueError(
            "The manifest documents field must be a list."
        )

    return documents


def get_chunk_metadata(chunk):
    """Return nested chunk metadata safely."""

    metadata = chunk.get("metadata", {})

    if isinstance(metadata, dict):
        return metadata

    return {}


def get_section_reference(chunk):
    """Support current and legacy section metadata names."""

    nested = get_chunk_metadata(chunk)

    return (
        chunk.get("section_ref")
        or chunk.get("section_reference")
        or nested.get("section_ref")
        or nested.get("section_reference")
        or chunk.get("section_heading")
        or nested.get("section_heading")
        or "Unspecified section"
    )


def extract_requested_section(question):
    """
    Extract an explicit statutory section reference.

    Examples:
        Section 4 of PECA
        Explain section 46
        Sec. 55
        S. 4
    """

    match = re.search(
        r"\b(?:section|sec\.?|s\.)\s*(\d{1,3}[a-z]?)\b",
        question,
        re.IGNORECASE,
    )

    if not match:
        return None

    return match.group(1).upper()


def is_eligible_chunk(chunk, include_historical=False):
    """
    Apply strict chunk-level safety checks.

    Document approval is independently checked against
    the source manifest.
    """

    if not isinstance(chunk, dict):
        return False

    nested = get_chunk_metadata(chunk)

    # Reject chunks requiring manual review.
    if (
        chunk.get("review_required") is True
        or nested.get("review_required") is True
    ):
        return False

    # Both metadata levels must identify the correct namespace.
    if chunk.get("statute_namespace") != HISTORICAL_NAMESPACE:
        return False

    if nested.get("statute_namespace") != HISTORICAL_NAMESPACE:
        return False

    if include_historical:

        # Historical retrieval requires explicit approval.
        if chunk.get("approved_for_historical_retrieval") is not True:
            return False

        if nested.get("approved_for_historical_retrieval") is not True:
            return False

        # Both metadata levels must explicitly identify
        # the chunk as historical-only.
        if chunk.get("historical_only") is not True:
            return False

        if nested.get("historical_only") is not True:
            return False

    else:

        # Default retrieval requires explicit approval.
        if chunk.get("approved_for_default_retrieval") is not True:
            return False

        if nested.get("approved_for_default_retrieval") is not True:
            return False

        # Historical material must never enter default retrieval.
        if chunk.get("historical_only") is True:
            return False

        if nested.get("historical_only") is True:
            return False

    text = chunk.get("text", "")

    if not isinstance(text, str) or not text.strip():
        return False

    return True


def retrieve_legal_passages(
    question,
    manifest_path,
    index_dir=None,
    top_k=5,
    include_historical=False,
):
    """
    Retrieve approved legal passages.

    Explicit section references receive priority.
    Semantic FAISS retrieval supplements exact section matching.
    """

    # 1. Validate question.

    if not isinstance(question, str) or not question.strip():
        raise ValueError("Please enter a legal question.")

    if not isinstance(top_k, int) or top_k < 1 or top_k > 20:
        raise ValueError("top_k must be between 1 and 20.")

    # 2. Select the correct index.

    if index_dir is None:

        index_dir = (
            HISTORICAL_INDEX_DIR
            if include_historical
            else DEFAULT_INDEX_DIR
        )

    index_dir = Path(index_dir)

    if not (index_dir / "index.faiss").is_file():
        return []

    # 3. Load and validate index.

    index, metadata, version = load_vector_store(index_dir)

    if index is None or index.ntotal == 0:
        return []

    if len(metadata) != index.ntotal:
        raise ValueError(
            "FAISS index and metadata record counts do not match."
        )

    # 4. Load approved legal documents.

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

    # 5. Identify eligible chunks.

    eligible_positions = []

    for position, chunk in enumerate(metadata):

        if not isinstance(chunk, dict):
            continue

        document_id = str(chunk.get("document_id", ""))

        if document_id not in eligible_documents:
            continue

        if not is_eligible_chunk(
            chunk,
            include_historical=include_historical,
        ):
            continue

        eligible_positions.append(position)

    if not eligible_positions:
        return []

    # 6. Generate normalized question embedding.

    query_embedding = generate_query_embedding(question)

    query_embedding = np.asarray(
        [query_embedding],
        dtype="float32",
    )

    if query_embedding.shape[1] != index.d:
        raise ValueError(
            "Question embedding dimension does not match "
            "the legal document index."
        )

    # 7. Build restricted FAISS index.

    vectors = np.vstack([
        index.reconstruct(position)
        for position in eligible_positions
    ]).astype("float32")

    restricted_index = faiss.IndexFlatIP(index.d)
    restricted_index.add(vectors)

    # 8. Semantic retrieval.

    search_count = min(
        top_k,
        len(eligible_positions),
    )

    scores, positions = restricted_index.search(
        query_embedding,
        search_count,
    )

    semantic_results = {}

    for score, restricted_position in zip(
        scores[0],
        positions[0],
    ):

        if restricted_position < 0:
            continue

        original_position = eligible_positions[
            int(restricted_position)
        ]

        semantic_results[original_position] = float(score)

    # 9. Detect an explicit section request.

    requested_section = extract_requested_section(question)

    exact_section_results = {}

    if requested_section:

        for position in eligible_positions:

            chunk = metadata[position]

            section_reference = str(
                get_section_reference(chunk)
            ).strip().upper()

            # Exact metadata match, not a loose text search.
            if section_reference == requested_section:

                vector = index.reconstruct(position)

                similarity = float(
                    np.dot(vector, query_embedding[0])
                )

                exact_section_results[position] = similarity

    # 10. Combine results.
    # Explicitly requested section passages come first.
    # Semantic results fill the remaining positions.

    ordered_positions = []

    for position in sorted(
        exact_section_results,
        key=lambda p: exact_section_results[p],
        reverse=True,
    ):
        ordered_positions.append(position)

    for position in sorted(
        semantic_results,
        key=semantic_results.get,
        reverse=True,
    ):

        if position not in ordered_positions:
            ordered_positions.append(position)

    ordered_positions = ordered_positions[:top_k]

    # 11. Format output for answer_generator.py.

    results = []

    for original_position in ordered_positions:

        chunk = metadata[original_position]

        document_id = str(chunk.get("document_id", ""))
        document = eligible_documents[document_id]

        score = (
            exact_section_results.get(original_position)
            if original_position in exact_section_results
            else semantic_results.get(original_position, 0.0)
        )

        results.append({
            "text": chunk.get("text", ""),
            "score": float(score),
            "chunk_id": chunk.get("chunk_id"),
            "document_id": document_id,

            "document_title": document.get(
                "title",
                document.get(
                    "official_title",
                    chunk.get("document_title", "Unknown document"),
                ),
            ),

            "filename": chunk.get("filename"),
            "page_number": chunk.get("page_number"),
            "section_reference": get_section_reference(chunk),
            "legal_status": document.get("legal_status"),

            "historical_only": document.get(
                "is_historical_only",
                False,
            ),

            "source_verification": (
                "verified"
                if (
                    document.get("source_identity_verified") is True
                    and document.get("official_provenance_verified") is True
                    and document.get("legal_status_verified") is True
                )
                else "unverified"
            ),
        })

    return results
