
"""
EvidenceShield PK — Legal Text Chunker

Version: 2.0

Responsibilities:
1. Split PECA legal documents into meaningful provision chunks.
2. Carry section context across PDF pages.
3. Exclude known contents pages.
4. Separate amendment clause numbers from affected PECA sections.
5. Classify PECA, PPC and QSO amendment clauses conservatively.
6. Preserve source text and original source metadata.
7. Record known OCR issues as metadata without rewriting source text.

This module does NOT approve documents for legal retrieval.
Source approval remains the responsibility of source_validator.py.
"""

import re
from copy import deepcopy


# ---------------------------------------------------------
# CONFIGURATION
# ---------------------------------------------------------

DEFAULT_MAX_CHARS = 1200
DEFAULT_OVERLAP_CHARS = 150

UNSPECIFIED_SECTION = "Unspecified section"


# Legal section headings:
# 1. Short title
# 2. Definitions
# 2A. Establishment of Authority
# 22B. Commercial sexual exploitation of children
#
# Restricting the numeric portion prevents years such as 1996
# from being interpreted as section headings.
SECTION_HEADING_RE = re.compile(
    r"^\s*(\d{1,3}[A-Z]?)\.\s*(.*?)\s*$",
    re.IGNORECASE
)


# Amendment Act clauses:
# 2. Amendment of section 2, Act XL of 2016
# 3. Amendment of section 22, Act XL of 2016
AMENDMENT_CLAUSE_RE = re.compile(
    r"^\s*(\d{1,2})\.\s*(.+?)\s*$",
    re.IGNORECASE
)


# ---------------------------------------------------------
# BASIC HELPERS
# ---------------------------------------------------------

def _normalise_newlines(text):
    """
    Normalize line endings.

    Legal wording is otherwise preserved.
    """
    text = str(text or "")
    text = text.replace("\r\n", "\n")
    text = text.replace("\r", "\n")
    return text


def _get_document_id(pages):
    if not pages:
        return ""

    return str(pages[0].get("document_id", ""))


def _is_amendment_document(pages):
    document_id = _get_document_id(pages).upper()

    return (
        "AMENDMENT-2025" in document_id
        or "AMENDMENT-2023" in document_id
        or "CRIMINAL-LAWS-AMENDMENT" in document_id
    )


def _merge_split_heading_lines(lines):
    """
    Merge headings split across two extracted PDF lines.

    Example:

        2.
        Definitions

    becomes:

        2. Definitions
    """
    merged = []
    index = 0

    while index < len(lines):
        current = lines[index].strip()

        number_only = re.match(
            r"^\s*(\d{1,3}[A-Z]?)\.\s*$",
            current,
            re.IGNORECASE
        )

        if number_only and index + 1 < len(lines):
            following = lines[index + 1].strip()

            if following:
                merged.append(
                    number_only.group(1) + ". " + following
                )
                index += 2
                continue

        merged.append(current)
        index += 1

    return merged


# ---------------------------------------------------------
# PAGE FILTERING
# ---------------------------------------------------------

def _should_skip_page(page):
    """
    Exclude pages that should not become legal provision chunks.

    The consolidated candidate has a known contents section
    on PDF pages 1–5.

    Other documents are checked for an unmistakable contents
    heading near the beginning of the page.
    """
    document_id = str(
        page.get("document_id", "")
    ).upper()

    page_number = page.get("page_number")

    if (
        "CONSOLIDATED-CANDIDATE" in document_id
        and isinstance(page_number, int)
        and page_number <= 5
    ):
        return True

    text = _normalise_newlines(
        page.get("text", "")
    )

    lines = [
        line.strip().upper()
        for line in text.splitlines()
        if line.strip()
    ]

    if any(
        line == "CONTENTS"
        or line.startswith("CONTENTS ")
        for line in lines[:12]
    ):
        return True

    return False


# ---------------------------------------------------------
# TEXT SPLITTING
# ---------------------------------------------------------

def _split_long_text(
    text,
    max_chars=DEFAULT_MAX_CHARS,
    overlap_chars=DEFAULT_OVERLAP_CHARS
):
    """
    Split long text into smaller chunks.

    Paragraph boundaries are preferred.
    Overlap is retained for continuity.
    """
    text = str(text or "").strip()

    if not text:
        return []

    if len(text) <= max_chars:
        return [text]

    paragraphs = [
        paragraph.strip()
        for paragraph in re.split(r"\n\s*\n", text)
        if paragraph.strip()
    ]

    if not paragraphs:
        paragraphs = [text]

    chunks = []
    current = ""

    for paragraph in paragraphs:

        # Handle a paragraph that is itself too long.
        if len(paragraph) > max_chars:

            if current.strip():
                chunks.append(current.strip())
                current = ""

            start = 0

            while start < len(paragraph):

                end = min(
                    start + max_chars,
                    len(paragraph)
                )

                piece = paragraph[start:end].strip()

                if piece:
                    chunks.append(piece)

                if end >= len(paragraph):
                    break

                start = max(
                    0,
                    end - overlap_chars
                )

            continue

        candidate = (
            current + "\n\n" + paragraph
            if current
            else paragraph
        )

        if len(candidate) <= max_chars:
            current = candidate

        else:
            if current.strip():
                chunks.append(current.strip())

            overlap = ""

            if overlap_chars > 0 and chunks:
                overlap = chunks[-1][-overlap_chars:]

            current = (
                overlap + "\n\n" + paragraph
                if overlap
                else paragraph
            )

            # Do not allow overlap to make the chunk exceed
            # the intended maximum unnecessarily.
            if len(current) > max_chars:
                current = paragraph

    if current.strip():
        chunks.append(current.strip())

    return chunks


# ---------------------------------------------------------
# OCR ANNOTATION
# ---------------------------------------------------------

def _detect_ocr_note(
    section_ref,
    document_id,
    page_number
):
    """
    Record the known OCR issue in the historical PECA PDF.

    The original text is never rewritten.
    """
    if (
        str(document_id).upper() == "PECA-2016-HISTORICAL"
        and str(section_ref).upper() == "18"
        and page_number == 9
    ):
        return (
            "The source OCR appears to read '1E'. "
            "Targeted inspection indicates this heading "
            "corresponds to PECA section 18. The original "
            "extracted text is preserved."
        )

    return None


def _correct_known_ocr_reference(
    section_ref,
    document_id,
    page_number,
    heading
):
    """
    Correct only the metadata reference for the specifically
    inspected historical OCR issue.

    The original heading and text remain unchanged.
    """
    if (
        str(document_id).upper() == "PECA-2016-HISTORICAL"
        and str(section_ref).upper() == "1E"
        and page_number == 9
        and "TAMPERING" in str(heading).upper()
    ):
        return "18"

    return section_ref


# ---------------------------------------------------------
# AMENDMENT METADATA
# ---------------------------------------------------------

def _extract_affected_sections(text):
    """
    Extract explicit section references from amendment text.

    Example:
        Amendment of section 22, Act XL of 2016

    Returns:
        ["22"]

    These references describe affected PECA sections.
    They are not amendment clause numbers.
    """
    references = []

    pattern = re.compile(
        r"\bsections?\s+(\d{1,3}[A-Z]?)",
        re.IGNORECASE
    )

    for match in pattern.finditer(str(text or "")):
        reference = match.group(1).upper()

        if reference not in references:
            references.append(reference)

    return references


def _classify_amendment_clause(
    clause_text,
    clause_heading=None
):
    """
    Classify an amendment clause conservatively.

    The statute explicitly named in the amendment heading
    takes priority.

    A reference to another statute inside a PECA amendment
    does not automatically make the entire clause a PPC/QSO
    amendment.
    """
    heading = str(clause_heading or "").upper()
    text = str(clause_text or "").upper()

    # Explicit PECA amendment heading.
    if (
        "ACT XL OF 2016" in heading
        or "PREVENTION OF ELECTRONIC CRIMES" in heading
    ):
        return "PECA_2016", True

    # Explicit Pakistan Penal Code amendment heading.
    if (
        "PAKISTAN PENAL CODE" in heading
        or "ACT XLV OF 1860" in heading
    ):
        return "PPC", False

    # Explicit Qanun-e-Shahadat amendment heading.
    if (
        "QANUN-E-SHAHADAT" in heading
        or "QANUN-E-SHAHADAT ORDER" in heading
    ):
        return "QSO", False

    has_peca = (
        "ACT XL OF 2016" in text
        or "PREVENTION OF ELECTRONIC CRIMES ACT" in text
        or "PREVENTION OF ELECTRONIC CRIMES" in text
    )

    has_ppc = (
        "PAKISTAN PENAL CODE" in text
        or "ACT XLV OF 1860" in text
    )

    has_qso = (
        "QANUN-E-SHAHADAT" in text
        or "ARTICLE 164" in text
    )

    if has_peca and not has_ppc and not has_qso:
        return "PECA_2016", True

    if has_ppc and not has_peca and not has_qso:
        return "PPC", False

    if has_qso and not has_peca and not has_ppc:
        return "QSO", False

    if has_peca:
        return "MIXED_STATUTES_REQUIRES_REVIEW", False

    return "UNCLASSIFIED_AMENDMENT_REQUIRES_REVIEW", False


# ---------------------------------------------------------
# FRAGMENT AND METADATA HELPERS
# ---------------------------------------------------------

def _combine_fragments(fragments):
    """
    Combine text fragments and retain their source page numbers.
    """
    text_parts = []
    page_numbers = []
    first_metadata = {}

    for fragment in fragments:

        text = str(
            fragment.get("text", "")
        ).strip()

        if text:
            text_parts.append(text)

        page_number = fragment.get("page_number")

        if (
            page_number is not None
            and page_number not in page_numbers
        ):
            page_numbers.append(page_number)

        if not first_metadata:
            first_metadata = deepcopy(
                fragment.get("metadata", {})
            )

    combined_text = "\n\n".join(text_parts)

    return (
        combined_text,
        page_numbers,
        first_metadata
    )


def _make_chunk(
    text,
    metadata,
    section_ref,
    section_heading,
    chunk_number,
    page_numbers,
    amendment_clause=None,
    affected_sections=None,
    statute_namespace=None,
    review_required=False,
    ocr_correction_note=None
):
    """
    Create a chunk with metadata at both levels.

    This preserves compatibility with code that reads
    either chunk["section_ref"] or chunk["metadata"].
    """
    chunk_metadata = deepcopy(metadata)

    chunk_metadata.update({
        "section_ref": section_ref,
        "section_heading": section_heading,
        "chunk_number": chunk_number,
        "page_numbers": list(page_numbers),
        "amendment_clause": amendment_clause,
        "affected_section_references": (
            list(affected_sections)
            if affected_sections is not None
            else []
        ),
        "review_required": bool(review_required),
    })

    if statute_namespace:
        chunk_metadata["statute_namespace"] = (
            statute_namespace
        )

    if ocr_correction_note:
        chunk_metadata["ocr_correction_note"] = (
            ocr_correction_note
        )

    chunk = {
        "text": text,
        **deepcopy(metadata),
        "section_ref": section_ref,
        "section_heading": section_heading,
        "chunk_number": chunk_number,
        "page_numbers": list(page_numbers),
        "amendment_clause": amendment_clause,
        "affected_section_references": (
            list(affected_sections)
            if affected_sections is not None
            else []
        ),
        "review_required": bool(review_required),
        "metadata": chunk_metadata,
    }

    if statute_namespace:
        chunk["statute_namespace"] = statute_namespace

    if ocr_correction_note:
        chunk["ocr_correction_note"] = (
            ocr_correction_note
        )

    # Keep a primary page number for compatibility.
    if page_numbers:
        chunk["page_number"] = page_numbers[0]

    return chunk


# ---------------------------------------------------------
# NORMAL PECA / HISTORICAL PECA PROCESSING
# ---------------------------------------------------------

def _split_provision_document(
    pages,
    max_chars,
    overlap_chars
):
    """
    Process consolidated or historical PECA documents.

    Active section context is carried across page boundaries.

    When another section begins on the same page, the previous
    section's text is saved before switching to the new section.
    """
    document_id = _get_document_id(pages)

    provisions = []

    active_ref = None
    active_heading = None
    active_fragments = []

    def append_current_page_fragment(page, lines):
        if not lines or active_ref is None:
            return

        fragment_text = "\n".join(lines).strip()

        if fragment_text:
            active_fragments.append({
                "page_number": page.get("page_number"),
                "text": fragment_text,
                "metadata": deepcopy(page)
            })

    def flush_active():
        nonlocal active_ref
        nonlocal active_heading
        nonlocal active_fragments

        if active_ref is not None and active_fragments:
            provisions.append({
                "section_ref": active_ref,
                "section_heading": active_heading,
                "fragments": active_fragments
            })

        active_ref = None
        active_heading = None
        active_fragments = []

    for page in pages:

        if _should_skip_page(page):
            continue

        page_number = page.get("page_number")

        text = _normalise_newlines(
            page.get("text", "")
        )

        if not text.strip():
            continue

        lines = _merge_split_heading_lines(
            text.splitlines()
        )

        current_lines = []

        for line in lines:

            match = SECTION_HEADING_RE.match(line)

            if match:

                candidate_ref = match.group(1).upper()
                candidate_heading = match.group(2).strip()

                # Reject four-digit years and similar references.
                if (
                    candidate_ref.isdigit()
                    and len(candidate_ref) > 3
                ):
                    if active_ref is not None:
                        current_lines.append(line)
                    continue

                # Save the preceding section's text from this page.
                append_current_page_fragment(
                    page,
                    current_lines
                )

                current_lines = []

                # Complete the preceding section.
                flush_active()

                active_ref = candidate_ref
                active_heading = candidate_heading or None

                # Preserve the original heading line.
                current_lines = [line]

                continue

            # If a section has already started, subsequent lines
            # belong to it until the next recognized heading.
            if active_ref is not None:
                current_lines.append(line)

        # Save this page's portion of the active section.
        append_current_page_fragment(
            page,
            current_lines
        )

    # Save the final active section.
    flush_active()

    output = []
    chunk_number = 0

    for provision in provisions:

        combined_text, page_numbers, metadata = (
            _combine_fragments(
                provision["fragments"]
            )
        )

        if not combined_text:
            continue

        pieces = _split_long_text(
            combined_text,
            max_chars,
            overlap_chars
        )

        for piece in pieces:

            chunk_number += 1

            first_page = (
                page_numbers[0]
                if page_numbers
                else None
            )

            original_section_ref = (
                provision["section_ref"]
            )

            final_section_ref = (
                _correct_known_ocr_reference(
                    original_section_ref,
                    document_id,
                    first_page,
                    provision["section_heading"]
                )
            )

            ocr_note = _detect_ocr_note(
                original_section_ref,
                document_id,
                first_page
            )

            chunk = _make_chunk(
                text=piece,
                metadata=metadata,
                section_ref=final_section_ref,
                section_heading=provision["section_heading"],
                chunk_number=chunk_number,
                page_numbers=page_numbers,
                statute_namespace=metadata.get(
                    "statute_namespace",
                    "PECA_2016"
                ),
                ocr_correction_note=ocr_note
            )

            if ocr_note:
                chunk["metadata"]["ocr_original_section_ref"] = (
                    original_section_ref
                )
                chunk["ocr_original_section_ref"] = (
                    original_section_ref
                )

            output.append(chunk)

    return output


# ---------------------------------------------------------
# AMENDMENT DOCUMENT PROCESSING
# ---------------------------------------------------------

def _split_amendment_document(
    pages,
    max_chars,
    overlap_chars
):
    """
    Process amendment Acts as numbered amendment clauses.

    Example:

        Amendment clause: 2
        Affected PECA section: 2

    These are stored separately.

    Clauses not confidently identified as PECA are marked
    for review and are not silently classified as PECA.
    """
    clauses = []

    active_clause = None
    active_fragments = []

    def append_current_page_fragment(page, lines):
        if not lines or active_clause is None:
            return

        fragment_text = "\n".join(lines).strip()

        if fragment_text:
            active_fragments.append({
                "page_number": page.get("page_number"),
                "text": fragment_text,
                "metadata": deepcopy(page)
            })

    def flush_clause():
        nonlocal active_clause
        nonlocal active_fragments

        if active_clause is not None and active_fragments:
            clauses.append({
                "amendment_clause": active_clause,
                "fragments": active_fragments
            })

        active_clause = None
        active_fragments = []

    for page in pages:

        if _should_skip_page(page):
            continue

        text = _normalise_newlines(
            page.get("text", "")
        )

        if not text.strip():
            continue

        lines = _merge_split_heading_lines(
            text.splitlines()
        )

        current_lines = []

        for line in lines:

            match = AMENDMENT_CLAUSE_RE.match(line)

            if match:

                clause_number = match.group(1)
                clause_heading = match.group(2).strip()

                is_clause_heading = bool(
                    re.match(
                        r"^(amendment of|insertion of|"
                        r"substitution of|short title|"
                        r"commencement|repeal of)",
                        clause_heading,
                        re.IGNORECASE
                    )
                )

                if is_clause_heading:

                    # Save previous clause text before switching.
                    append_current_page_fragment(
                        page,
                        current_lines
                    )

                    current_lines = []

                    flush_clause()

                    active_clause = {
                        "number": clause_number,
                        "heading": clause_heading
                    }

                    current_lines = [line]

                    continue

            if active_clause is not None:
                current_lines.append(line)

        append_current_page_fragment(
            page,
            current_lines
        )

    flush_clause()

    output = []
    chunk_number = 0

    for clause in clauses:

        combined_text, page_numbers, metadata = (
            _combine_fragments(
                clause["fragments"]
            )
        )

        if not combined_text:
            continue

        clause_heading = clause["amendment_clause"]["heading"]

        namespace, is_confident_peca = (
            _classify_amendment_clause(
                combined_text,
                clause_heading
            )
        )

        affected_sections = _extract_affected_sections(
            clause_heading + "\n" + combined_text
        )

        review_required = not is_confident_peca

        pieces = _split_long_text(
            combined_text,
            max_chars,
            overlap_chars
        )

        for piece in pieces:

            chunk_number += 1

            chunk = _make_chunk(
                text=piece,
                metadata=metadata,
                section_ref=(
                    "Amendment clause "
                    + str(clause["amendment_clause"]["number"])
                ),
                section_heading=clause_heading,
                chunk_number=chunk_number,
                page_numbers=page_numbers,
                amendment_clause=str(
                    clause["amendment_clause"]["number"]
                ),
                affected_sections=affected_sections,
                statute_namespace=namespace,
                review_required=review_required
            )

            output.append(chunk)

    return output


# ---------------------------------------------------------
# PUBLIC API
# ---------------------------------------------------------

def split_into_chunks(
    pages,
    max_chars=DEFAULT_MAX_CHARS,
    overlap_chars=DEFAULT_OVERLAP_CHARS
):
    """
    Main public function.

    Args:
        pages:
            List of page dictionaries returned by document_loader.py.

        max_chars:
            Preferred maximum chunk size.

        overlap_chars:
            Character overlap between split portions of long text.

    Returns:
        List of chunk dictionaries containing:
            text
            document metadata
            section_ref
            section_heading
            page_number
            page_numbers
            chunk_number
            amendment_clause
            affected_section_references
            statute_namespace
            review_required
            metadata

    Note:
        Source approval is not performed here.
        Use source_validator.py for retrieval eligibility.
    """
    if not pages:
        return []

    if max_chars <= 0:
        raise ValueError(
            "max_chars must be greater than zero."
        )

    if overlap_chars < 0:
        raise ValueError(
            "overlap_chars cannot be negative."
        )

    if overlap_chars >= max_chars:
        raise ValueError(
            "overlap_chars must be smaller than max_chars."
        )

    if _is_amendment_document(pages):

        return _split_amendment_document(
            pages,
            max_chars,
            overlap_chars
        )

    return _split_provision_document(
        pages,
        max_chars,
        overlap_chars
    )
