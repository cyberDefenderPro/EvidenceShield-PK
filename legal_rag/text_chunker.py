
"""
EvidenceShield PK — Legal Text Chunker
Version: 3.2

Responsibilities:
- Split legal documents into bounded, meaningful chunks.
- Preserve section and amendment-clause context across PDF pages.
- Exclude known contents pages.
- Distinguish amendment clauses from affected legal sections.
- Classify PECA, PPC and QSO material conservatively.
- Preserve source metadata and page provenance.
- Record known OCR corrections as metadata only.
- Prevent accidental duplicate chunks within the same provision.
- Recover verified OCR section-heading boundaries.
- Exclude unrelated Banks (Nationalization) Act material
  from the historical PECA document.

This module does not approve sources for legal retrieval.
Use source_validator.py for source approval.

Version 3.2 changes:
- Accepts both full stops and commas in section headings
  to recover OCR errors such as "55, Saviogs of powen".
- Retains all verified v3.1 corrections.
"""

import re
import hashlib
from copy import deepcopy


DEFAULT_MAX_CHARS = 1200
DEFAULT_OVERLAP_CHARS = 150
UNSPECIFIED_SECTION = "Unspecified section"


# Accept both "." and "," after section numbers.
# This handles OCR errors such as "55, Saviogs of powen".
SECTION_HEADING_RE = re.compile(
    r"^\s*(\d{1,3}[A-Z]?)[.,]\s*(.*?)\s*$",
    re.IGNORECASE
)

AMENDMENT_CLAUSE_RE = re.compile(
    r"^\s*(\d{1,2})\.\s*(.+?)\s*$",
    re.IGNORECASE
)

AMENDMENT_START_RE = re.compile(
    r"^(amendment of|insertion of|substitution of|"
    r"replacement of|omission of|addition of|"
    r"short title|short title and commencement|"
    r"commencement|repeal of)",
    re.IGNORECASE
)


# ---------------------------------------------------------
# BASIC HELPERS
# ---------------------------------------------------------

def _normalise_newlines(text):
    text = str(text or "")
    return text.replace("\r\n", "\n").replace("\r", "\n")


def _get_document_id(pages):
    if not pages:
        return ""
    return str(pages[0].get("document_id", ""))


def _is_amendment_document(pages):
    doc_id = _get_document_id(pages).upper()

    return (
        "AMENDMENT-2025" in doc_id
        or "AMENDMENT-2023" in doc_id
        or "CRIMINAL-LAWS-AMENDMENT" in doc_id
    )


def _is_historical_peca(document_id):
    return (
        str(document_id).upper()
        == "PECA-2016-HISTORICAL"
    )


def _merge_split_heading_lines(lines):
    """Join PDF-extracted headings such as '2.' followed by 'Definitions'."""

    result = []
    i = 0

    while i < len(lines):
        current = lines[i].strip()

        match = re.match(
            r"^(\d{1,3}[A-Z]?)\.\s*$",
            current,
            re.IGNORECASE
        )

        if match and i + 1 < len(lines):
            following = lines[i + 1].strip()

            if following:
                result.append(
                    match.group(1) + ". " + following
                )
                i += 2
                continue

        result.append(current)
        i += 1

    return result


# ---------------------------------------------------------
# HISTORICAL DOCUMENT OCR AND BOUNDARY HELPERS
# ---------------------------------------------------------

def _truncate_historical_page(text, document_id, page_number):
    """
    Remove the unrelated Banks (Nationalization) Act portion
    from historical PECA PDF page 27.

    PECA Section 55 before the unrelated Act is retained.
    Other documents and pages are not modified.
    """

    if not (
        _is_historical_peca(document_id)
        and page_number == 27
    ):
        return text

    lines = _normalise_newlines(text).splitlines()

    for i, line in enumerate(lines):
        if "ACT NO" not in line.upper():
            continue

        remaining = "\n".join(lines[i:]).upper()

        if (
            "BANK" in remaining
            and "NATIONALIZATION" in remaining
        ):
            return "\n".join(lines[:i]).strip()

    return text


def _is_recovered_section_4(
    line,
    following_line,
    document_id,
    page_number
):
    """
    Detect the verified Section 4 OCR pattern on historical
    PECA page 6.

    The original OCR text is retained in the resulting chunk.
    """

    if not (
        _is_historical_peca(document_id)
        and page_number == 6
    ):
        return False

    marker = str(line or "").strip()
    following = str(following_line or "").strip().lower()

    return (
        marker in {"{.", "{"}
        and "copying" in following
        and "data" in following
    )


# ---------------------------------------------------------
# PAGE FILTERING
# ---------------------------------------------------------

def _should_skip_page(page):
    doc_id = str(page.get("document_id", "")).upper()
    page_number = page.get("page_number")

    if (
        "CONSOLIDATED-CANDIDATE" in doc_id
        and isinstance(page_number, int)
        and page_number <= 5
    ):
        return True

    text = _normalise_newlines(page.get("text", ""))

    lines = [
        line.strip().upper()
        for line in text.splitlines()
        if line.strip()
    ]

    return any(
        line == "CONTENTS" or line.startswith("CONTENTS ")
        for line in lines[:12]
    )


# ---------------------------------------------------------
# FINAL-BOUNDARY TEXT SPLITTER
# ---------------------------------------------------------

def _split_long_text(
    text,
    max_chars=DEFAULT_MAX_CHARS,
    overlap_chars=DEFAULT_OVERLAP_CHARS
):
    """
    Split text into bounded pieces.

    Prefers whitespace boundaries and enforces the maximum
    chunk length directly.
    """

    text = str(text or "").strip()

    if not text:
        return []

    if max_chars <= 0:
        raise ValueError("max_chars must be greater than zero.")

    if overlap_chars < 0 or overlap_chars >= max_chars:
        raise ValueError(
            "overlap_chars must be >= 0 and smaller than max_chars."
        )

    if len(text) <= max_chars:
        return [text]

    pieces = []
    start = 0
    text_length = len(text)

    while start < text_length:
        end = min(start + max_chars, text_length)

        if end < text_length:
            boundary = text.rfind(
                " ",
                start + int(max_chars * 0.65),
                end
            )

            newline_boundary = text.rfind(
                "\n",
                start + int(max_chars * 0.65),
                end
            )

            boundary = max(boundary, newline_boundary)

            if boundary > start:
                end = boundary

        piece = text[start:end].strip()

        if piece:
            if len(piece) > max_chars:
                piece = piece[:max_chars].rstrip()

            pieces.append(piece)

        if end >= text_length:
            break

        next_start = max(0, end - overlap_chars)

        if next_start > start:
            next_space = text.find(" ", next_start, end)

            if next_space != -1:
                next_start = next_space + 1

        if next_start <= start:
            next_start = end

        start = next_start

    if any(len(piece) > max_chars for piece in pieces):
        raise RuntimeError(
            "Chunk length limit enforcement failed."
        )

    return pieces


# ---------------------------------------------------------
# OCR ANNOTATION
# ---------------------------------------------------------

def _correct_known_ocr_reference(
    section_ref,
    document_id,
    page_number,
    heading
):
    if (
        _is_historical_peca(document_id)
        and str(section_ref).upper() == "1E"
        and page_number == 9
        and "TAMPERING" in str(heading).upper()
    ):
        return "18"

    if (
        _is_historical_peca(document_id)
        and str(section_ref).upper() == "216"
        and page_number == 24
        and "AMICUS CURIAE" in str(heading).upper()
    ):
        return "46"

    return section_ref


def _detect_ocr_note(section_ref, document_id, page_number):
    if (
        _is_historical_peca(document_id)
        and str(section_ref).upper() == "18"
        and page_number == 9
    ):
        return (
            "The source OCR appears to read '1E'. "
            "Targeted inspection indicates this heading "
            "corresponds to PECA section 18. Original source "
            "text has not been rewritten."
        )

    if (
        _is_historical_peca(document_id)
        and str(section_ref).upper() == "46"
        and page_number == 24
    ):
        return (
            "The source OCR appears to read '216'. "
            "Targeted inspection identifies this provision "
            "as section 46, Appointment of amicus curiae "
            "and seeking expert opinion. Original source "
            "text has not been rewritten."
        )

    if (
        _is_historical_peca(document_id)
        and str(section_ref).upper() == "4"
        and page_number == 6
    ):
        return (
            "The section 4 heading was recovered from a "
            "verified OCR pattern. The original OCR heading "
            "and provision text have not been rewritten."
        )

    return None


# ---------------------------------------------------------
# AMENDMENT CLASSIFICATION
# ---------------------------------------------------------

def _extract_affected_sections(text):
    references = []

    pattern = re.compile(
        r"\bsections?\s+(\d{1,3}[A-Z]?)",
        re.IGNORECASE
    )

    for match in pattern.finditer(str(text or "")):
        ref = match.group(1).upper()

        if ref not in references:
            references.append(ref)

    return references


def _classify_amendment_clause(clause_text, clause_heading=None):
    heading = str(clause_heading or "").upper()
    text = str(clause_text or "").upper()

    if (
        "ACT XL OF 2016" in heading
        or "PREVENTION OF ELECTRONIC CRIMES" in heading
    ):
        return "PECA_2016", True

    if (
        "PAKISTAN PENAL CODE" in heading
        or "ACT XLV OF 1860" in heading
    ):
        return "PPC", False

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

    if has_peca or (has_ppc and has_qso):
        return "MIXED_STATUTES_REQUIRES_REVIEW", False

    return "UNCLASSIFIED_AMENDMENT_REQUIRES_REVIEW", False


# ---------------------------------------------------------
# METADATA AND CHUNK CREATION
# ---------------------------------------------------------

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
    text = str(text or "")

    if len(text) > DEFAULT_MAX_CHARS:
        raise ValueError(
            f"Chunk exceeds configured limit: {len(text)} characters."
        )

    chunk_metadata = deepcopy(metadata)
    chunk_metadata.pop("text", None)

    chunk_metadata.update({
        "section_ref": section_ref,
        "section_heading": section_heading,
        "chunk_number": chunk_number,
        "page_numbers": list(page_numbers),
        "amendment_clause": amendment_clause,
        "affected_section_references": list(affected_sections or []),
        "review_required": bool(review_required),
        "text_length": len(text),
    })

    if statute_namespace:
        chunk_metadata["statute_namespace"] = statute_namespace

    if ocr_correction_note:
        chunk_metadata["ocr_correction_note"] = ocr_correction_note

    chunk = {
        **deepcopy(metadata),
        "text": text,
        "section_ref": section_ref,
        "section_heading": section_heading,
        "chunk_number": chunk_number,
        "page_numbers": list(page_numbers),
        "amendment_clause": amendment_clause,
        "affected_section_references": list(affected_sections or []),
        "review_required": bool(review_required),
        "text_length": len(text),
        "metadata": chunk_metadata,
    }

    if page_numbers:
        chunk["page_number"] = page_numbers[0]

    if statute_namespace:
        chunk["statute_namespace"] = statute_namespace

    if ocr_correction_note:
        chunk["ocr_correction_note"] = ocr_correction_note

    return chunk


def _combine_fragments(fragments):
    text_parts = []
    page_numbers = []
    first_metadata = {}

    for fragment in fragments:
        text = str(fragment.get("text", "")).strip()

        if text:
            text_parts.append(text)

        page_number = fragment.get("page_number")

        if page_number is not None and page_number not in page_numbers:
            page_numbers.append(page_number)

        if not first_metadata:
            first_metadata = deepcopy(
                fragment.get("metadata", {})
            )

    return "\n\n".join(text_parts), page_numbers, first_metadata


def _append_unique_chunks(
    output,
    seen,
    pieces,
    metadata,
    section_ref,
    section_heading,
    page_numbers,
    amendment_clause=None,
    affected_sections=None,
    statute_namespace=None,
    review_required=False,
    ocr_correction_note=None
):
    """
    Append distinct chunks.

    Duplicate detection is scoped to the same provision/clause.
    Exact duplicates differing only in whitespace or case
    are treated as duplicates.

    Legitimate overlapping chunks are retained.
    """

    for piece in pieces:
        piece = str(piece or "").strip()

        if not piece:
            continue

        if len(piece) > DEFAULT_MAX_CHARS:
            raise ValueError(
                "Final chunk exceeds 1200 characters."
            )

        normalised_piece = " ".join(
            piece.split()
        ).casefold()

        digest_input = (
            str(metadata.get("document_id", ""))
            + "|"
            + str(section_ref)
            + "|"
            + str(amendment_clause)
            + "|"
            + normalised_piece
        )

        digest = hashlib.sha256(
            digest_input.encode("utf-8")
        ).hexdigest()

        if digest in seen:
            continue

        seen.add(digest)

        output.append(
            _make_chunk(
                text=piece,
                metadata=metadata,
                section_ref=section_ref,
                section_heading=section_heading,
                chunk_number=len(output) + 1,
                page_numbers=page_numbers,
                amendment_clause=amendment_clause,
                affected_sections=affected_sections,
                statute_namespace=statute_namespace,
                review_required=review_required,
                ocr_correction_note=ocr_correction_note
            )
        )


# ---------------------------------------------------------
# PROVISION DOCUMENT PROCESSING
# ---------------------------------------------------------

def _split_provision_document(pages, max_chars, overlap_chars):
    document_id = _get_document_id(pages)

    provisions = []
    active_ref = None
    active_heading = None
    active_fragments = []

    def save_page_fragment(page, lines):
        if active_ref is None or not lines:
            return

        text = "\n".join(lines).strip()

        if text:
            active_fragments.append({
                "page_number": page.get("page_number"),
                "text": text,
                "metadata": deepcopy(page),
            })

    def flush_provision():
        nonlocal active_ref, active_heading, active_fragments

        if active_ref is not None and active_fragments:
            provisions.append({
                "section_ref": active_ref,
                "section_heading": active_heading,
                "fragments": list(active_fragments),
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

        # Exclude unrelated Banks Act material on historical page 27.
        text = _truncate_historical_page(
            text,
            document_id,
            page_number
        )

        if not text.strip():
            continue

        lines = _merge_split_heading_lines(
            text.splitlines()
        )

        current_lines = []
        i = 0

        while i < len(lines):
            line = lines[i]

            # Recover the verified Section 4 OCR boundary.
            if (
                i + 1 < len(lines)
                and _is_recovered_section_4(
                    line,
                    lines[i + 1],
                    document_id,
                    page_number
                )
            ):
                following_line = lines[i + 1]

                save_page_fragment(page, current_lines)
                current_lines = []

                flush_provision()

                active_ref = "4"
                active_heading = following_line.strip()

                # Keep original OCR text unchanged.
                current_lines = [
                    line,
                    following_line
                ]

                i += 2
                continue

            match = SECTION_HEADING_RE.match(line)

            if match:
                candidate_ref = match.group(1).upper()
                candidate_heading = match.group(2).strip()

                if (
                    candidate_ref.isdigit()
                    and len(candidate_ref) > 3
                ):
                    if active_ref is not None:
                        current_lines.append(line)

                    i += 1
                    continue

                save_page_fragment(page, current_lines)
                current_lines = []

                flush_provision()

                active_ref = candidate_ref
                active_heading = candidate_heading or None
                current_lines = [line]

                i += 1
                continue

            if active_ref is not None:
                current_lines.append(line)

            i += 1

        save_page_fragment(page, current_lines)

    flush_provision()

    output = []
    seen = set()

    for provision in provisions:
        combined_text, page_numbers, metadata = _combine_fragments(
            provision["fragments"]
        )

        if not combined_text:
            continue

        original_ref = provision["section_ref"]
        first_page = (
            page_numbers[0] if page_numbers else None
        )

        final_ref = _correct_known_ocr_reference(
            original_ref,
            document_id,
            first_page,
            provision["section_heading"]
        )

        ocr_note = _detect_ocr_note(
            final_ref,
            document_id,
            first_page
        )

        pieces = _split_long_text(
            combined_text,
            max_chars=max_chars,
            overlap_chars=overlap_chars
        )

        _append_unique_chunks(
            output=output,
            seen=seen,
            pieces=pieces,
            metadata=metadata,
            section_ref=final_ref,
            section_heading=provision["section_heading"],
            page_numbers=page_numbers,
            statute_namespace=metadata.get(
                "statute_namespace",
                "PECA_2016"
            ),
            ocr_correction_note=ocr_note
        )

    return output


# ---------------------------------------------------------
# AMENDMENT DOCUMENT PROCESSING
# ---------------------------------------------------------

def _split_amendment_document(pages, max_chars, overlap_chars):
    clauses = []

    active_clause = None
    active_fragments = []

    def save_page_fragment(page, lines):
        if active_clause is None or not lines:
            return

        text = "\n".join(lines).strip()

        if text:
            active_fragments.append({
                "page_number": page.get("page_number"),
                "text": text,
                "metadata": deepcopy(page),
            })

    def flush_clause():
        nonlocal active_clause, active_fragments

        if active_clause is not None and active_fragments:
            clauses.append({
                "amendment_clause": deepcopy(active_clause),
                "fragments": list(active_fragments),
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
                number = match.group(1)
                heading = match.group(2).strip()

                if AMENDMENT_START_RE.match(heading):
                    save_page_fragment(page, current_lines)
                    current_lines = []

                    flush_clause()

                    active_clause = {
                        "number": number,
                        "heading": heading,
                    }

                    current_lines = [line]
                    continue

            if active_clause is not None:
                current_lines.append(line)

        save_page_fragment(page, current_lines)

    flush_clause()

    output = []
    seen = set()

    for clause in clauses:
        combined_text, page_numbers, metadata = _combine_fragments(
            clause["fragments"]
        )

        if not combined_text:
            continue

        clause_number = str(
            clause["amendment_clause"]["number"]
        )

        clause_heading = (
            clause["amendment_clause"]["heading"]
        )

        namespace, confident_peca = _classify_amendment_clause(
            combined_text,
            clause_heading
        )

        affected_sections = _extract_affected_sections(
            clause_heading + "\n" + combined_text
        )

        pieces = _split_long_text(
            combined_text,
            max_chars=max_chars,
            overlap_chars=overlap_chars
        )

        _append_unique_chunks(
            output=output,
            seen=seen,
            pieces=pieces,
            metadata=metadata,
            section_ref="Amendment clause " + clause_number,
            section_heading=clause_heading,
            page_numbers=page_numbers,
            amendment_clause=clause_number,
            affected_sections=affected_sections,
            statute_namespace=namespace,
            review_required=not confident_peca
        )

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
    Convert loaded PDF pages into legal provision/amendment chunks.

    The returned chunk dictionaries preserve the existing
    top-level and nested metadata interface.
    """

    if not pages:
        return []

    if max_chars <= 0:
        raise ValueError(
            "max_chars must be greater than zero."
        )

    if overlap_chars < 0 or overlap_chars >= max_chars:
        raise ValueError(
            "overlap_chars must be >= 0 and smaller than max_chars."
        )

    if _is_amendment_document(pages):
        chunks = _split_amendment_document(
            pages,
            max_chars,
            overlap_chars
        )
    else:
        chunks = _split_provision_document(
            pages,
            max_chars,
            overlap_chars
        )

    # Final independent validation of every emitted chunk.
    for index, chunk in enumerate(chunks):
        actual_length = len(
            chunk.get("text", "")
        )

        if actual_length > max_chars:
            raise RuntimeError(
                f"Chunk {index + 1} has {actual_length} characters; "
                f"maximum allowed is {max_chars}."
            )

        chunk["text_length"] = actual_length
        chunk["metadata"]["text_length"] = actual_length

    return chunks
