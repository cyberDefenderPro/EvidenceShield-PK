
import re
from copy import deepcopy


# Recognizes numbered statutory headings, for example:
# 1. Short title...
# 2. Definitions...
# 22A. Cyberbullying...
NUMBERED_HEADING_RE = re.compile(
    r"^\s*(\d{1,3}[A-Z]?)\s*\.\s+(.{3,})$",
    re.IGNORECASE,
)

# Recognizes explicit references such as:
# Section 30
# section 2(1)
EXPLICIT_SECTION_RE = re.compile(
    r"\bsection\s+(\d{1,3}[A-Z]?)\b",
    re.IGNORECASE,
)

# Avoid treating Gazette page labels and ordinary years as sections.
YEAR_RE = re.compile(r"^(?:18|19|20)\d{2}$")


def _normalise_lines(text):
    """Normalize line endings while preserving provision boundaries."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = text.replace("\x0c", "\n")
    text = re.sub(r"[ \t]+", " ", text)

    lines = []
    for line in text.split("\n"):
        line = line.strip()
        if line:
            lines.append(line)

    return lines


def _should_skip_page(page, lines):
    """
    Exclude contents pages from the consolidated candidate.
    Other source documents are not excluded by this rule.
    """
    document_id = str(page.get("document_id", ""))
    page_number = page.get("page_number")

    if (
        document_id == "PECA-CONSOLIDATED-CANDIDATE"
        and isinstance(page_number, int)
        and page_number <= 5
    ):
        return True

    joined = " ".join(lines).upper()

    # Generic contents-page detection.
    if "CONTENTS" in joined:
        provision_text = bool(
            re.search(
                r"\bACT NO\.\s*(?:XL|[IVXLC]+)\b",
                joined,
            )
        )
        if not provision_text:
            return True

    return False


def _detect_numbered_heading(line):
    """Return a numbered provision heading, if present."""
    match = NUMBERED_HEADING_RE.match(line)

    if not match:
        return None

    number = match.group(1).upper()
    heading = match.group(2).strip()

    if YEAR_RE.match(number):
        return None

    # Avoid treating isolated numbers or short page labels as headings.
    if len(heading) < 3:
        return None

    return number, heading


def _correct_known_ocr_reference(
    document_id,
    section_number,
    heading,
):
    """
    Correct only the confidently identified historical OCR error.
    The original extracted text is never changed.
    """
    if (
        document_id == "PECA-2016-HISTORICAL"
        and section_number == "1E"
        and re.search(
            r"tampering.*communication equipment",
            heading,
            re.IGNORECASE,
        )
    ):
        return "18", "OCR reference 1E mapped to section 18"

    return section_number, None


def _get_affected_sections(heading):
    """Identify PECA provisions referred to by amendment clauses."""
    results = []

    for match in EXPLICIT_SECTION_RE.finditer(heading):
        number = match.group(1).upper()
        if number not in results:
            results.append(number)

    return results


def _split_text_safely(text, max_chars, overlap_chars):
    """
    Split long text near paragraph or sentence boundaries.
    Avoid arbitrary splitting where a reasonable boundary is available.
    """
    text = text.strip()

    if len(text) <= max_chars:
        return [text]

    chunks = []
    start = 0

    while start < len(text):
        end = min(start + max_chars, len(text))

        if end < len(text):
            search_start = start + int(max_chars * 0.65)

            boundary = max(
                text.rfind("\n", search_start, end),
                text.rfind(". ", search_start, end),
                text.rfind("; ", search_start, end),
            )

            if boundary > start:
                end = boundary + 1

        piece = text[start:end].strip()

        if piece:
            chunks.append(piece)

        if end >= len(text):
            break

        start = max(0, end - overlap_chars)

    return chunks


def split_into_chunks(
    pages,
    max_chars=1200,
    overlap_chars=150,
):
    """
    Create provision-aware legal chunks.

    Features:
    - Preserves source metadata.
    - Carries section references across PDF pages.
    - Excludes contents pages from the consolidated candidate.
    - Avoids interpreting years as section numbers.
    - Separates amendment clause references from affected sections.
    - Corrects one confirmed historical OCR reference in metadata only.
    """

    if not isinstance(max_chars, int) or max_chars < 200:
        raise ValueError(
            "max_chars must be an integer of at least 200."
        )

    if not isinstance(overlap_chars, int):
        raise ValueError(
            "overlap_chars must be an integer."
        )

    if overlap_chars < 0 or overlap_chars >= max_chars:
        raise ValueError(
            "overlap_chars must be non-negative "
            "and smaller than max_chars."
        )

    all_chunks = []

    # State is maintained across pages of the same document.
    current_section = "Unspecified section"
    current_heading = None
    current_amendment_clause = None
    current_affected_sections = []
    current_ocr_note = None

    current_document_id = None

    for page in pages:

        document_id = page.get("document_id", "unknown")

        # Reset section state when a new document begins.
        if document_id != current_document_id:
            current_document_id = document_id
            current_section = "Unspecified section"
            current_heading = None
            current_amendment_clause = None
            current_affected_sections = []
            current_ocr_note = None

        raw_text = page.get("text", "")

        if not raw_text or not raw_text.strip():
            continue

        lines = _normalise_lines(raw_text)

        if not lines:
            continue

        if _should_skip_page(page, lines):
            continue

        # Group lines by the active provision.
        groups = []
        active_lines = []

        def flush_active_lines():
            if active_lines:
                groups.append({
                    "lines": list(active_lines),
                    "section_ref": current_section,
                    "section_heading": current_heading,
                    "amendment_clause": current_amendment_clause,
                    "affected_sections": list(
                        current_affected_sections
                    ),
                    "ocr_note": current_ocr_note,
                })
                active_lines.clear()

        for line in lines:

            detected = _detect_numbered_heading(line)

            if detected:
                number, heading = detected

                # Amendment documents have numbered amendment clauses.
                tier = str(
                    page.get(
                        "source_tier",
                        page.get("document_tier", ""),
                    )
                ).lower()

                is_amendment_document = (
                    "amendment" in tier
                    or document_id in [
                        "PECA-AMENDMENT-2025",
                        "CRIMINAL-LAWS-AMENDMENT-2023",
                    ]
                )

                # A clause heading such as:
                # 2. Amendment of section 2, Act XL of 2016.
                is_amendment_clause = (
                    is_amendment_document
                    and re.search(
                        r"\bamendment of section\b",
                        heading,
                        re.IGNORECASE,
                    )
                )

                if is_amendment_clause:
                    flush_active_lines()

                    current_amendment_clause = number
                    current_section = (
                        f"Amendment clause {number}"
                    )
                    current_heading = heading
                    current_affected_sections = (
                        _get_affected_sections(heading)
                    )
                    current_ocr_note = None

                    active_lines.append(line)
                    continue

                # A genuine numbered provision or inserted provision.
                flush_active_lines()

                corrected_number, ocr_note = (
                    _correct_known_ocr_reference(
                        document_id,
                        number,
                        heading,
                    )
                )

                current_section = corrected_number
                current_heading = heading
                current_ocr_note = ocr_note

                # Retain amendment-clause context where applicable.
                current_affected_sections = (
                    [corrected_number]
                    if is_amendment_document
                    else []
                )

                active_lines.append(line)
                continue

            # Keep ordinary text with the currently active provision.
            active_lines.append(line)

        flush_active_lines()

        # If a page contains text but no detectable new heading,
        # it remains attached to the last known provision.
        for group in groups:

            group_text = "\n".join(group["lines"]).strip()

            if not group_text:
                continue

            pieces = _split_text_safely(
                group_text,
                max_chars,
                overlap_chars,
            )

            for piece in pieces:

                metadata = deepcopy(page)

                chunk_number = len(all_chunks) + 1

                chunk = {
                    "chunk_id": (
                        f"{document_id}_{chunk_number}"
                    ),
                    "text": piece,

                    # Source location
                    "document_id": page.get("document_id"),
                    "document_title": page.get(
                        "document_title"
                    ),
                    "filename": page.get("filename"),
                    "page_number": page.get("page_number"),
                    "paragraph_number": page.get(
                        "paragraph_number"
                    ),

                    # Provision metadata
                    "section_ref": group["section_ref"],
                    "section_reference": group["section_ref"],
                    "section_heading": group["section_heading"],

                    # Amendment metadata
                    "amendment_clause": group[
                        "amendment_clause"
                    ],
                    "affected_section_references": group[
                        "affected_sections"
                    ],

                    # Source and legal metadata
                    "legal_status": page.get(
                        "legal_status",
                        "unverified",
                    ),
                    "source_tier": page.get(
                        "source_tier",
                        page.get("document_tier", "unverified"),
                    ),
                    "document_tier": page.get(
                        "document_tier",
                        page.get("source_tier", "unverified"),
                    ),
                    "statute_namespace": page.get(
                        "statute_namespace",
                        "unclassified",
                    ),
                    "source_verification": page.get(
                        "source_verification",
                        "unverified",
                    ),
                    "source_identity_verified": page.get(
                        "source_identity_verified",
                        False,
                    ),
                    "official_provenance_verified": page.get(
                        "official_provenance_verified",
                        False,
                    ),
                    "legal_status_verified": page.get(
                        "legal_status_verified",
                        False,
                    ),
                    "approved_for_processing": page.get(
                        "approved_for_processing",
                        False,
                    ),
                    "approved_for_default_retrieval": page.get(
                        "approved_for_default_retrieval",
                        False,
                    ),
                    "approved_for_historical_retrieval": page.get(
                        "approved_for_historical_retrieval",
                        False,
                    ),
                    "historical_only": page.get(
                        "historical_only",
                        page.get("is_historical_only", False),
                    ),
                    "source_sha256": page.get("source_sha256"),
                    "source_url": page.get("source_url"),
                    "exclude_pages": page.get("exclude_pages", []),

                    # Audit information
                    "ocr_correction_note": group["ocr_note"],
                    "text_warning": page.get("text_warning"),
                }

                # Preserve any additional loader metadata.
                chunk["source_metadata"] = metadata

                all_chunks.append(chunk)

    return all_chunks
