
"""
EvidenceShield PK - Legal Text Chunker

Creates searchable legal passages while preserving:
- Source identity and SHA-256
- PDF page references
- Legal source tiers
- Statute namespaces
- Amendment references
- Verification and retrieval approval metadata

Important:
This module detects provision headings. It does NOT decide
whether a provision belongs to PECA, QSO or PPC.
"""

import re
from copy import deepcopy
from typing import Any, Dict, List, Optional


DEFAULT_MAX_CHARS = 1200
DEFAULT_OVERLAP_CHARS = 150


# Recognizes headings such as:
# 2. Definitions
# 2A. Establishment of Authority
# 24A. Unauthorised use of identity information
# 51. Power to manage information
#
# Also recognizes:
# Section 2 - Definitions
# SECTION 24A. ...
SECTION_HEADING_PATTERN = re.compile(
    r"""
    ^\s*
    (?:
        SECTION\s+
    )?
    (?P<section>\d+[A-Z]?)
    \s*
    [.)]
    \s*
    (?P<heading>\S.*)?
    $
    """,
    re.IGNORECASE | re.VERBOSE,
)

EXPLICIT_SECTION_PATTERN = re.compile(
    r"""
    ^\s*
    SECTION\s+
    (?P<section>\d+[A-Z]?)
    \s*
    (?:
        [.:)\-–—]\s*
    )?
    (?P<heading>.*)
    $
    """,
    re.IGNORECASE | re.VERBOSE,
)


def _normalise_text(text: str) -> str:
    """Normalize whitespace without removing legal wording."""

    if not isinstance(text, str):
        return ""

    text = text.replace("\x00", " ")
    text = text.replace("\ufeff", " ")

    # Normalize Windows and old Mac line endings.
    text = text.replace("\r\n", "\n").replace("\r", "\n")

    # Normalize spaces and tabs within lines.
    lines = [
        re.sub(r"[ \t]+", " ", line).strip()
        for line in text.split("\n")
    ]

    # Keep paragraph boundaries but remove excessive blank lines.
    normalized = "\n".join(lines)
    normalized = re.sub(r"\n{3,}", "\n\n", normalized)

    return normalized.strip()


def _detect_section_heading(line: str) -> Optional[Dict[str, str]]:
    """
    Identify a likely top-level statutory section heading.

    Subsections such as (1), (2), (a) are deliberately not
    treated as new top-level sections.
    """

    line = line.strip()

    if not line:
        return None

    # Ignore common page-number-only lines.
    if re.fullmatch(r"(?:page\s*)?\d+", line, re.IGNORECASE):
        return None

    explicit_match = EXPLICIT_SECTION_PATTERN.match(line)

    if explicit_match:
        return {
            "section_ref": explicit_match.group("section").upper(),
            "section_heading": (
                explicit_match.group("heading") or ""
            ).strip(),
        }

    match = SECTION_HEADING_PATTERN.match(line)

    if not match:
        return None

    heading = (match.group("heading") or "").strip()

    # Avoid treating a bare numbered line as a provision heading.
    if not heading:
        return None

    # A heading should normally begin with a word, not another
    # punctuation mark or a long numeric expression.
    if not re.search(r"[A-Za-z]", heading):
        return None

    return {
        "section_ref": match.group("section").upper(),
        "section_heading": heading,
    }


def _split_page_into_sections(
    page_text: str,
) -> List[Dict[str, Any]]:
    """
    Split one PDF page into provision-oriented text segments.

    If a section continues onto another page, the next page's
    continuation is retained as a separate segment with the
    section marked as unknown unless its heading appears again.
    """

    lines = page_text.splitlines()

    segments = []
    current_lines = []
    current_section = None
    current_heading = None

    for line in lines:

        heading = _detect_section_heading(line)

        if heading:

            # Save preceding content.
            preceding_text = "\n".join(current_lines).strip()

            if preceding_text:
                segments.append({
                    "text": preceding_text,
                    "section_ref": current_section,
                    "section_heading": current_heading,
                })

            # Start a new section.
            current_lines = [line]
            current_section = heading["section_ref"]
            current_heading = heading["section_heading"]

        else:
            current_lines.append(line)

    # Save final segment.
    final_text = "\n".join(current_lines).strip()

    if final_text:
        segments.append({
            "text": final_text,
            "section_ref": current_section,
            "section_heading": current_heading,
        })

    return segments


def _split_long_text(
    text: str,
    max_chars: int,
    overlap_chars: int,
) -> List[str]:
    """
    Split long text into bounded chunks.

    Attempts to split at paragraph or sentence boundaries.
    Overlap is kept within the same section segment.
    """

    text = text.strip()

    if not text:
        return []

    if len(text) <= max_chars:
        return [text]

    chunks = []
    start = 0
    text_length = len(text)

    while start < text_length:

        end = min(start + max_chars, text_length)

        if end < text_length:
            # Prefer paragraph boundary.
            boundary = text.rfind("\n\n", start, end)

            # Otherwise prefer line boundary.
            if boundary <= start:
                boundary = text.rfind("\n", start, end)

            # Otherwise prefer sentence boundary.
            if boundary <= start:
                boundary = text.rfind(". ", start, end)

                if boundary > start:
                    boundary += 1

            # Do not create extremely short chunks.
            if boundary > start + int(max_chars * 0.5):
                end = boundary

        chunk_text = text[start:end].strip()

        if chunk_text:
            chunks.append(chunk_text)

        if end >= text_length:
            break

        next_start = max(0, end - overlap_chars)

        # Ensure forward progress.
        if next_start <= start:
            next_start = end

        start = next_start

    return chunks


def _build_chunk_metadata(
    page: Dict[str, Any],
    section_ref: Optional[str],
    section_heading: Optional[str],
    chunk_number: int,
) -> Dict[str, Any]:
    """Preserve the source metadata required by downstream modules."""

    metadata = deepcopy(page)

    # Remove full page text from metadata; it is stored separately.
    metadata.pop("text", None)

    metadata.update({
        "section_ref": section_ref or "Unspecified section",
        "section_heading": section_heading,
        "chunk_number": chunk_number,

        # Keep the source namespace unchanged.
        # Mixed-statute sources require later provision-level review.
        "statute_namespace": page.get(
            "statute_namespace",
            "UNCLASSIFIED",
        ),

        "source_tier": page.get(
            "source_tier",
            "unverified",
        ),

        "source_sha256": page.get(
            "source_sha256",
            page.get("sha256_hash"),
        ),

        "historical_only": page.get(
            "historical_only",
            False,
        ),
    })

    return metadata


def split_into_chunks(
    pages: List[Dict[str, Any]],
    max_chars: int = DEFAULT_MAX_CHARS,
    overlap_chars: int = DEFAULT_OVERLAP_CHARS,
) -> List[Dict[str, Any]]:
    """
    Convert extracted document pages into searchable chunks.

    Parameters
    ----------
    pages:
        Output from document_loader.load_document().

    max_chars:
        Maximum approximate characters per chunk.

    overlap_chars:
        Character overlap between chunks belonging to the
        same provision segment.

    Returns
    -------
    List of dictionaries. Each dictionary contains:
        text
        metadata
        document_id
        filename
        page_number
        section_ref
        source_tier
        statute_namespace
        source_sha256
        and other preserved metadata.

    Both nested metadata and top-level metadata are supplied
    to maintain compatibility with existing consumers.
    """

    if not isinstance(pages, list):
        raise TypeError("pages must be a list of dictionaries.")

    if max_chars < 200:
        raise ValueError("max_chars must be at least 200.")

    if overlap_chars < 0:
        raise ValueError("overlap_chars cannot be negative.")

    if overlap_chars >= max_chars:
        raise ValueError(
            "overlap_chars must be smaller than max_chars."
        )

    all_chunks = []
    global_chunk_number = 0

    for page in pages:

        if not isinstance(page, dict):
            continue

        page_text = _normalise_text(page.get("text", ""))

        if not page_text:
            continue

        section_segments = _split_page_into_sections(page_text)

        for segment in section_segments:

            segment_text = segment["text"].strip()

            if not segment_text:
                continue

            text_parts = _split_long_text(
                text=segment_text,
                max_chars=max_chars,
                overlap_chars=overlap_chars,
            )

            for part_number, chunk_text in enumerate(
                text_parts,
                start=1,
            ):

                global_chunk_number += 1

                metadata = _build_chunk_metadata(
                    page=page,
                    section_ref=segment.get("section_ref"),
                    section_heading=segment.get("section_heading"),
                    chunk_number=global_chunk_number,
                )

                metadata["part_number"] = part_number
                metadata["parts_in_segment"] = len(text_parts)

                chunk = {
                    "text": chunk_text,
                    "metadata": metadata,
                }

                # Also expose metadata at top level for compatibility
                # with existing index-building code.
                chunk.update(metadata)

                all_chunks.append(chunk)

    return all_chunks
