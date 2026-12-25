
"""
FAISS vector storage for EvidenceShield PK.

Stores embeddings separately from their source metadata.

Features:
- SHA-256 integrity verification
- Embedding-model compatibility validation
- Embedding-dimension validation
- FAISS index-type validation
- Vector and metadata count consistency
- Metadata record validation
"""

import json
import hashlib
from pathlib import Path

import faiss
import numpy as np


# --------------------------------------------------
# INDEX CONFIGURATION
# --------------------------------------------------

EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"

EMBEDDING_DIMENSION = 384

INDEX_TYPE = "IndexFlatIP"


# --------------------------------------------------
# FILE INTEGRITY
# --------------------------------------------------

def calculate_file_hash(file_path):
    """Calculate SHA-256 of a file."""

    digest = hashlib.sha256()

    with open(file_path, "rb") as file:
        for block in iter(
            lambda: file.read(1024 * 1024),
            b""
        ):
            digest.update(block)

    return digest.hexdigest()


# --------------------------------------------------
# BUILD VECTOR STORE
# --------------------------------------------------

def build_vector_store(chunks, embeddings, output_dir):
    """
    Build and save a FAISS index with its metadata.

    Each embedding must correspond to one chunk.
    """

    if not chunks:
        raise ValueError(
            "Cannot build an empty legal index."
        )

    embeddings = np.asarray(
        embeddings,
        dtype="float32"
    )

    if embeddings.ndim != 2:
        raise ValueError(
            "Embeddings must be a two-dimensional array."
        )

    if len(chunks) != len(embeddings):
        raise ValueError(
            "Number of chunks and embeddings must match."
        )

    if embeddings.shape[1] != EMBEDDING_DIMENSION:
        raise ValueError(
            f"Unexpected embedding dimension. "
            f"Expected {EMBEDDING_DIMENSION}, "
            f"received {embeddings.shape[1]}."
        )

    if not np.isfinite(embeddings).all():
        raise ValueError(
            "Embeddings contain invalid numeric values."
        )

    for position, chunk in enumerate(chunks):

        if not isinstance(chunk, dict):
            raise ValueError(
                f"Invalid chunk metadata at position {position}."
            )

        text = chunk.get("text")

        if not isinstance(text, str) or not text.strip():
            raise ValueError(
                f"Empty or invalid chunk text at position {position}."
            )

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    # Build FAISS index.
    index = faiss.IndexFlatIP(EMBEDDING_DIMENSION)
    index.add(embeddings)

    index_path = output_dir / "index.faiss"
    metadata_path = output_dir / "metadata.jsonl"
    version_path = output_dir / "index_version.json"

    # Save FAISS index.
    faiss.write_index(
        index,
        str(index_path)
    )

    # Save corresponding metadata.
    with open(
        metadata_path,
        "w",
        encoding="utf-8"
    ) as file:

        for chunk in chunks:

            file.write(
                json.dumps(
                    chunk,
                    ensure_ascii=False
                ) + "\n"
            )

    # Generate index version information.
    version = {
        "index_type": INDEX_TYPE,
        "embedding_model": EMBEDDING_MODEL,
        "embedding_dimension": EMBEDDING_DIMENSION,
        "chunk_count": len(chunks),
        "index_sha256": calculate_file_hash(index_path),
        "metadata_sha256": calculate_file_hash(metadata_path),
    }

    with open(
        version_path,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            version,
            file,
            indent=4
        )

    return version


# --------------------------------------------------
# LOAD AND VALIDATE VECTOR STORE
# --------------------------------------------------

def load_vector_store(index_dir):
    """
    Load and validate the saved FAISS index and metadata.

    Checks:
    - Required files
    - Index version information
    - Embedding model compatibility
    - Embedding dimension
    - FAISS index type and metric
    - SHA-256 integrity
    - Vector and metadata record counts
    - Metadata record structure
    """

    index_dir = Path(index_dir)

    index_path = index_dir / "index.faiss"
    metadata_path = index_dir / "metadata.jsonl"
    version_path = index_dir / "index_version.json"

    # 1. Verify required files.

    required_files = [
        index_path,
        metadata_path,
        version_path,
    ]

    for file_path in required_files:

        if not file_path.is_file():
            raise FileNotFoundError(
                f"Required index file is missing: "
                f"{file_path.name}"
            )

    # 2. Load version information.

    try:

        with open(
            version_path,
            "r",
            encoding="utf-8"
        ) as file:

            version = json.load(file)

    except json.JSONDecodeError as error:

        raise ValueError(
            "Invalid index version JSON file."
        ) from error

    if not isinstance(version, dict):
        raise ValueError(
            "Index version information must be a JSON object."
        )

    # 3. Validate index type.

    if version.get("index_type") != INDEX_TYPE:
        raise ValueError(
            "Unsupported FAISS index type."
        )

    # 4. Validate embedding model.

    if version.get("embedding_model") != EMBEDDING_MODEL:
        raise ValueError(
            "Embedding model mismatch. "
            f"Expected: {EMBEDDING_MODEL}. "
            f"Found: {version.get('embedding_model')}."
        )

    # 5. Validate embedding dimension in version file.

    if version.get("embedding_dimension") != EMBEDDING_DIMENSION:
        raise ValueError(
            "Embedding dimension in index version "
            "does not match the configured model."
        )

    # 6. Validate file integrity.

    if calculate_file_hash(index_path) != version.get(
        "index_sha256"
    ):
        raise ValueError(
            "FAISS index integrity check failed."
        )

    if calculate_file_hash(metadata_path) != version.get(
        "metadata_sha256"
    ):
        raise ValueError(
            "Metadata integrity check failed."
        )

    # 7. Load FAISS index.

    try:

        index = faiss.read_index(
            str(index_path)
        )

    except Exception as error:

        raise ValueError(
            "Unable to load the FAISS index."
        ) from error

    # 8. Validate actual FAISS index structure.

    if index.d != EMBEDDING_DIMENSION:
        raise ValueError(
            "Unexpected FAISS embedding dimension."
        )

    if index.metric_type != faiss.METRIC_INNER_PRODUCT:
        raise ValueError(
            "FAISS index does not use inner-product similarity."
        )

    if index.ntotal == 0:
        raise ValueError(
            "The legal index is empty."
        )

    # 9. Validate indexed vector count.

    expected_count = version.get("chunk_count")

    if (
        not isinstance(expected_count, int)
        or isinstance(expected_count, bool)
        or expected_count <= 0
    ):
        raise ValueError(
            "Invalid chunk count in index version."
        )

    if index.ntotal != expected_count:
        raise ValueError(
            "Index chunk count does not match its version file."
        )

    # 10. Load and validate metadata records.

    metadata = []

    try:

        with open(
            metadata_path,
            "r",
            encoding="utf-8"
        ) as file:

            for line_number, line in enumerate(
                file,
                start=1
            ):

                if not line.strip():
                    continue

                try:

                    record = json.loads(line)

                except json.JSONDecodeError as error:

                    raise ValueError(
                        f"Invalid JSON metadata at line "
                        f"{line_number}."
                    ) from error

                if not isinstance(record, dict):
                    raise ValueError(
                        f"Invalid metadata record at line "
                        f"{line_number}."
                    )

                text = record.get("text")

                if (
                    not isinstance(text, str)
                    or not text.strip()
                ):
                    raise ValueError(
                        f"Metadata record at line "
                        f"{line_number} has no valid text."
                    )

                metadata.append(record)

    except UnicodeDecodeError as error:

        raise ValueError(
            "Metadata file contains invalid text encoding."
        ) from error

    # 11. Verify metadata and vector consistency.

    if len(metadata) != index.ntotal:
        raise ValueError(
            "Metadata record count does not match "
            "the FAISS index."
        )

    return index, metadata, version
