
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
DEFAULT_MANIFEST_PATH = BASE_DIR / "legal_data" / "source_manifest.json"
DEFAULT_OUTPUT_DIR = BASE_DIR / "legal_data" / "vector_index"


def load_manifest(manifest_path):
    """Load and validate the legal source manifest."""

    manifest_path = Path(manifest_path)

    if not manifest_path.exists():
        raise FileNotFoundError(
            f"Source manifest not found: {manifest_path}"
        )

    with manifest_path.open("r", encoding="utf-8") as file:
        manifest = json.load(file)

    if isinstance(manifest, list):
        documents = manifest
    elif isinstance(manifest, dict):
        documents = manifest.get("documents", [])
    else:
        raise ValueError("Invalid source manifest format.")

    if not isinstance(documents, list):
        raise ValueError("Manifest documents must be a list.")

    return documents


def calculate_sha256(file_path):
    """Calculate the SHA-256 fingerprint of a PDF."""

    sha256 = hashlib.sha256()

    with Path(file_path).open("rb") as file:
        for block in iter(lambda: file.read(1024 * 1024), b""):
            sha256.update(block)

    return sha256.hexdigest()


def verify_document_hash(file_path, expected_hash):
    """Compare the PDF fingerprint with its manifest fingerprint."""

    if not isinstance(expected_hash, str):
        raise ValueError(
            f"Missing expected SHA-256 hash for: {file_path.name}"
        )

    expected_hash = expected_hash.strip().lower()

    if not re.fullmatch(r"[0-9a-f]{64}", expected_hash):
        raise ValueError(
            f"Invalid SHA-256 format for: {file_path.name}"
        )

    actual_hash = calculate_sha256(file_path)

    if not hmac.compare_digest(actual_hash, expected_hash):
        raise ValueError(
            f"SHA-256 MISMATCH for {file_path.name}. "
            "The document will not be indexed."
        )

    return actual_hash


def build_legal_index(
    manifest_path=None,
    document_dir=None,
    output_dir=None,
    include_historical=False
):
    """
    Build a FAISS index using only approved and verified legal sources.

    Every eligible PDF must match its SHA-256 fingerprint in the manifest.
    """

    manifest_path = Path(manifest_path or DEFAULT_MANIFEST_PATH)
    document_dir = Path(document_dir or DEFAULT_DOCUMENT_DIR)
    output_dir = Path(output_dir or DEFAULT_OUTPUT_DIR)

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
            "No approved legal documents are available for indexing. "
            "Verify the source identity and legal status, then grant "
            "the appropriate retrieval approval in the manifest. "
            "Documents must not be approved merely to enable indexing."
        )

    if not document_dir.is_dir():
        raise FileNotFoundError(
            f"Legal document folder not found: {document_dir}"
        )

    all_chunks = []
    verified_files = []

    for document in eligible_documents:

        filename = document.get("local_filename")

        if not isinstance(filename, str) or not filename.strip():
            raise ValueError(
                "An approved manifest entry has no valid local_filename."
            )

        # Prevent filenames from accessing files outside legal_data.
        if Path(filename).name != filename:
            raise ValueError(
                f"Invalid document filename in manifest: {filename}"
            )

        file_path = document_dir / filename

        if not file_path.is_file():
            raise FileNotFoundError(
                f"Approved legal document not found: {file_path}"
            )

        # Verify the document before extracting any text.
        actual_hash = verify_document_hash(
            file_path,
            document.get("expected_sha256")
        )

        print(f"Verified SHA-256: {filename}")

        metadata = {
            "document_id": document.get("document_id"),
            "document_title": document.get("official_title", filename),
            "filename": filename,
            "legal_status": document.get("legal_status"),
            "source_verification": "verified",
            "document_tier": (
                "historical" if include_historical else "current"
            ),
            "historical_only": document.get("is_historical_only", False),
            "sha256_hash": actual_hash
        }

        pages = load_document(
            file_path,
            document_metadata=metadata
        )

        if not pages:
            raise ValueError(
                f"No extractable text found in {filename}. "
                "The document may require OCR or manual inspection."
            )

        chunks = split_into_chunks(pages)

        if not chunks:
            raise ValueError(
                f"No searchable text chunks were produced for {filename}."
            )

        all_chunks.extend(chunks)
        verified_files.append(filename)

        print(
            f"Loaded {filename}: "
            f"{len(pages)} pages, {len(chunks)} chunks"
        )

    if not all_chunks:
        raise ValueError("No legal text chunks were generated.")

    texts = [chunk["text"] for chunk in all_chunks]

    embeddings = generate_embeddings(texts)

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
        "historical_mode": include_historical
    }


if __name__ == "__main__":
    result = build_legal_index()
    print(json.dumps(result, indent=4))
