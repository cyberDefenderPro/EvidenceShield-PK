
import hashlib
import hmac
import json
import re
from pathlib import Path

from legal_rag.document_loader import load_document
from legal_rag.text_chunker import split_into_chunks
from legal_rag.embeddings import generate_embeddings
from legal_rag.vector_store import build_vector_store
from legal_rag.source_validator import is_eligible_source


BASE_DIR = Path(__file__).resolve().parent.parent

DEFAULT_DOCUMENT_DIR = BASE_DIR / "legal_data"
DEFAULT_MANIFEST_PATH = DEFAULT_DOCUMENT_DIR / "source_manifest.json"
DEFAULT_OUTPUT_DIR = DEFAULT_DOCUMENT_DIR / "vector_index"

HISTORICAL_OUTPUT_DIR = (
    DEFAULT_DOCUMENT_DIR / "historical_vector_index"
)


REQUIRED_VERIFICATION_FIELDS = (
    "source_identity_verified",
    "official_provenance_verified",
    "legal_status_verified",
    "approved_for_processing",
)


def load_manifest(manifest_path):
    """Load the v2.0 legal source manifest."""

    manifest_path = Path(manifest_path)

    if not manifest_path.is_file():
        raise FileNotFoundError(
            f"Source manifest not found: {manifest_path}"
        )

    with manifest_path.open("r", encoding="utf-8") as file:
        manifest = json.load(file)

    if not isinstance(manifest, dict):
        raise ValueError("Manifest must be a JSON object.")

    if manifest.get("manifest_version") != "2.0":
        raise ValueError("Expected source manifest version 2.0.")

    documents = manifest.get("documents")

    if not isinstance(documents, list):
        raise ValueError("Manifest documents must be a list.")

    return documents


def calculate_sha256(file_path):
    """Calculate the SHA-256 fingerprint of a source document."""

    sha256 = hashlib.sha256()

    with Path(file_path).open("rb") as file:
        for block in iter(lambda: file.read(1024 * 1024), b""):
            sha256.update(block)

    return sha256.hexdigest()


def verify_document_hash(file_path, expected_hash):
    """Verify source document integrity against the manifest."""

    if not isinstance(expected_hash, str):
        raise ValueError(
            f"Missing expected SHA-256 hash: {file_path.name}"
        )

    expected_hash = expected_hash.strip().lower()

    if not re.fullmatch(r"[0-9a-f]{64}", expected_hash):
        raise ValueError(
            f"Invalid SHA-256 format: {file_path.name}"
        )

    actual_hash = calculate_sha256(file_path)

    if not hmac.compare_digest(actual_hash, expected_hash):
        raise ValueError(
            f"SHA-256 mismatch: {file_path.name}. "
            "Indexing stopped."
        )

    return actual_hash


def validate_chunk_for_index(chunk, include_historical=False):
    """
    Independently validate every chunk before vector indexing.
    """

    if not isinstance(chunk, dict):
        return False

    metadata = chunk.get("metadata")

    if not isinstance(metadata, dict):
        return False

    # Only verified PECA material belongs in this index.
    if chunk.get("statute_namespace") != "PECA_2016":
        return False

    if metadata.get("statute_namespace") != "PECA_2016":
        return False

    # Every source must have passed these checks.
    for field in REQUIRED_VERIFICATION_FIELDS:
        if metadata.get(field) is not True:
            return False

    if metadata.get("official_provenance_verified") is not True:
        return False

    # Validate default and historical retrieval separately.
    if not include_historical:

        if metadata.get("approved_for_default_retrieval") is not True:
            return False

        if metadata.get("historical_only") is True:
            return False

        if chunk.get("historical_only") is True:
            return False

    else:

        if metadata.get("approved_for_historical_retrieval") is not True:
            return False

        if metadata.get("historical_only") is not True:
            return False

        if chunk.get("historical_only") is not True:
            return False

    # Reject chunks requiring manual review.
    if chunk.get("review_required") is True:
        return False

    if metadata.get("review_required") is True:
        return False

    text = chunk.get("text")

    if not isinstance(text, str) or not text.strip():
        return False

    if len(text) > 1200:
        return False

    return True


def build_legal_index(
    manifest_path=None,
    document_dir=None,
    output_dir=None,
    include_historical=False
):
    """
    Build the legal FAISS index from approved, verified PECA sources.

    Source hashes, manifest approval, namespace and chunk metadata
    are checked before embeddings are generated.
    """

    manifest_path = Path(manifest_path or DEFAULT_MANIFEST_PATH)
    document_dir = Path(document_dir or DEFAULT_DOCUMENT_DIR)

    # Select the correct output directory.
    if output_dir is None:
        output_dir = (
            HISTORICAL_OUTPUT_DIR
            if include_historical
            else DEFAULT_OUTPUT_DIR
        )
    else:
        output_dir = Path(output_dir)

    # Prevent accidental mixing of default and historical indexes.
    output_dir = output_dir.resolve()

    default_path = DEFAULT_OUTPUT_DIR.resolve()
    historical_path = HISTORICAL_OUTPUT_DIR.resolve()

    if include_historical and output_dir == default_path:
        raise ValueError(
            "Historical index cannot overwrite the default index."
        )

    if not include_historical and output_dir == historical_path:
        raise ValueError(
            "Default index cannot overwrite the historical index."
        )

    documents = load_manifest(manifest_path)

    eligible_documents = [
        document
        for document in documents
        if is_eligible_source(
            document,
            include_historical=include_historical
        )
    ]

    if not eligible_documents:
        raise ValueError(
            "No approved legal documents are eligible for indexing. "
            "Do not change source approvals merely to enable indexing."
        )

    if not document_dir.is_dir():
        raise FileNotFoundError(
            f"Legal document folder not found: {document_dir}"
        )

    all_chunks = []
    verified_files = []

    for document in eligible_documents:

        filename = document.get("local_filename")

        if not isinstance(filename, str) or Path(filename).name != filename:
            raise ValueError(
                f"Invalid local_filename in manifest: {filename}"
            )

        file_path = document_dir / filename

        if not file_path.is_file():
            raise FileNotFoundError(
                f"Approved document not found: {file_path}"
            )

        actual_hash = verify_document_hash(
            file_path,
            document.get("expected_sha256")
        )

        print(f"SHA-256 verified: {filename}")

        # Preserve the complete manifest record.
        source_metadata = dict(document)

        # Add verified runtime values without replacing
        # the manifest's approval and verification fields.
        source_metadata.update({
            "document_title": document.get("title", filename),
            "filename": filename,
            "source_sha256": actual_hash,
        })

        pages = load_document(
            file_path,
            document_metadata=source_metadata
        )

        if not pages:
            raise ValueError(
                f"No extractable pages found: {filename}"
            )

        chunks = split_into_chunks(pages)

        if not chunks:
            raise ValueError(
                f"No chunks generated: {filename}"
            )

        rejected_chunks = [
            chunk for chunk in chunks
            if not validate_chunk_for_index(
                chunk,
                include_historical=include_historical
            )
        ]

        if rejected_chunks:
            raise ValueError(
                f"Indexing stopped for {filename}: "
                f"{len(rejected_chunks)} chunks failed "
                "the independent eligibility checks. "
                "Do not silently discard or index these chunks."
            )

        all_chunks.extend(chunks)
        verified_files.append(filename)

        print(
            f"Validated {filename}: "
            f"{len(pages)} pages, {len(chunks)} chunks"
        )

    if not all_chunks:
        raise ValueError("No eligible legal chunks were generated.")

    texts = [chunk["text"] for chunk in all_chunks]

    embeddings = generate_embeddings(texts)

    if len(embeddings) != len(all_chunks):
        raise ValueError(
            "Embedding count does not match chunk count."
        )

    build_vector_store(
        chunks=all_chunks,
        embeddings=embeddings,
        output_dir=output_dir
    )

    return {
        "status": "success",
        "documents_indexed": len(verified_files),
        "verified_documents": verified_files,
        "total_chunks": len(all_chunks),
        "index_directory": str(output_dir),
        "historical_mode": include_historical,
    }


if __name__ == "__main__":
    result = build_legal_index()
    print(json.dumps(result, indent=4))
