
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


BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_INDEX_DIR = BASE_DIR / "legal_data" / "vector_index"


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


def load_vector_index(index_dir=None):
    """Load the saved FAISS index and its metadata."""

    index_dir = Path(index_dir or DEFAULT_INDEX_DIR)

    index_file = index_dir / "index.faiss"
    metadata_file = index_dir / "metadata.jsonl"

    if not index_file.is_file() or not metadata_file.is_file():
        return None, []

    index = faiss.read_index(str(index_file))

    metadata = []

    with open(metadata_file, "r", encoding="utf-8") as file:
        for line in file:
            if line.strip():
                metadata.append(json.loads(line))

    if len(metadata) != index.ntotal:
        raise ValueError(
            "FAISS index and metadata record counts do not match."
        )

    return index, metadata


def retrieve_legal_passages(
    question,
    manifest_path,
    index_dir=None,
    top_k=5,
    include_historical=False,
):
    """
    Retrieve relevant passages from the FAISS index.

    Only explicitly approved legal documents are eligible.
    """

    if not isinstance(question, str) or not question.strip():
        raise ValueError("Please enter a legal question.")

    if not isinstance(top_k, int) or top_k < 1 or top_k > 20:
        raise ValueError("top_k must be between 1 and 20.")

    index, metadata = load_vector_index(index_dir)

    if index is None or index.ntotal == 0:
        return []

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

    eligible_positions = []

    for position, chunk in enumerate(metadata):

        if not isinstance(chunk, dict):
            continue

        document_id = str(chunk.get("document_id", ""))

        if document_id in eligible_documents:
            eligible_positions.append(position)

    if not eligible_positions:
        return []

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

    if query_embedding.shape[1] != index.d:
        raise ValueError(
            "Question embedding dimension does not match "
            "the legal document index."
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

        results.append({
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
            "source_verification": (
                "verified"
                if document.get("source_identity_verified") is True
                else "unverified"
            ),
        })

    return results
