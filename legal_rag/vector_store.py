
"""
FAISS vector storage for EvidenceShield PK.

Stores embeddings separately from their source metadata.
"""

import json
import hashlib
from pathlib import Path

import faiss
import numpy as np


def calculate_file_hash(file_path):
    """Calculate SHA-256 of a file."""

    digest = hashlib.sha256()

    with open(file_path, "rb") as file:
        for block in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(block)

    return digest.hexdigest()


def build_vector_store(chunks, embeddings, output_dir):
    """
    Build and save a FAISS index with its metadata.

    Each embedding must correspond to one chunk.
    """

    if not chunks:
        raise ValueError("Cannot build an empty legal index.")

    embeddings = np.asarray(embeddings, dtype="float32")

    if embeddings.ndim != 2:
        raise ValueError("Embeddings must be a two-dimensional array.")

    if len(chunks) != len(embeddings):
        raise ValueError(
            "Number of chunks and embeddings must match."
        )

    if embeddings.shape[1] != 384:
        raise ValueError(
            "Unexpected embedding dimension. Expected 384."
        )

    if not np.isfinite(embeddings).all():
        raise ValueError("Embeddings contain invalid numeric values.")

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    index = faiss.IndexFlatIP(embeddings.shape[1])
    index.add(embeddings)

    index_path = output_dir / "index.faiss"
    metadata_path = output_dir / "metadata.jsonl"
    version_path = output_dir / "index_version.json"

    faiss.write_index(index, str(index_path))

    with open(metadata_path, "w", encoding="utf-8") as file:
        for chunk in chunks:
            file.write(
                json.dumps(chunk, ensure_ascii=False) + "\n"
            )

    version = {
        "index_type": "IndexFlatIP",
        "embedding_model": "sentence-transformers/all-MiniLM-L6-v2",
        "embedding_dimension": embeddings.shape[1],
        "chunk_count": len(chunks),
        "index_sha256": calculate_file_hash(index_path),
        "metadata_sha256": calculate_file_hash(metadata_path),
    }

    with open(version_path, "w", encoding="utf-8") as file:
        json.dump(version, file, indent=4)

    return version


def load_vector_store(index_dir):
    """
    Load and validate the saved FAISS index and metadata.
    """

    index_dir = Path(index_dir)

    index_path = index_dir / "index.faiss"
    metadata_path = index_dir / "metadata.jsonl"
    version_path = index_dir / "index_version.json"

    required_files = [
        index_path,
        metadata_path,
        version_path,
    ]

    for file_path in required_files:
        if not file_path.is_file():
            raise FileNotFoundError(
                f"Required index file is missing: {file_path.name}"
            )

    with open(version_path, "r", encoding="utf-8") as file:
        version = json.load(file)

    if version.get("index_type") != "IndexFlatIP":
        raise ValueError("Unsupported FAISS index type.")

    if calculate_file_hash(index_path) != version.get("index_sha256"):
        raise ValueError("FAISS index integrity check failed.")

    if calculate_file_hash(metadata_path) != version.get("metadata_sha256"):
        raise ValueError("Metadata integrity check failed.")

    index = faiss.read_index(str(index_path))

    if index.d != 384:
        raise ValueError("Unexpected FAISS embedding dimension.")

    if index.ntotal == 0:
        raise ValueError("The legal index is empty.")

    if index.ntotal != version.get("chunk_count"):
        raise ValueError("Index chunk count does not match its manifest.")

    metadata = []

    with open(metadata_path, "r", encoding="utf-8") as file:
        for line in file:
            if not line.strip():
                continue

            record = json.loads(line)

            if not isinstance(record, dict):
                raise ValueError("Invalid metadata record.")

            if not isinstance(record.get("text"), str):
                raise ValueError("Metadata record has no valid text.")

            metadata.append(record)

    if len(metadata) != index.ntotal:
        raise ValueError(
            "Metadata record count does not match FAISS index."
        )

    return index, metadata, version
