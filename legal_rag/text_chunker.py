
import re


def split_into_chunks(
    pages,
    max_chars=1200,
    overlap_chars=150,
):
    """
    Split extracted legal document text into manageable chunks.

    Each chunk retains its original document metadata
    and source page reference.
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

    for page in pages:

        text = page.get("text", "").strip()

        if not text:
            continue

        # Normalize excessive whitespace.
        text = re.sub(r"\s+", " ", text)

        # Preserve recognizable statutory section references.
        sections = re.split(
            r"(?i)(?=\b(?:section|article|rule|chapter)\s+\d+)",
            text,
        )

        for section_text in sections:

            section_text = section_text.strip()

            if not section_text:
                continue

            # Detect a section heading where available.
            section_match = re.match(
                r"(?i)^(section|article|rule|chapter)\s+"
                r"(\d+[A-Za-z]?(?:\([^)]+\))*)",
                section_text,
            )

            section_reference = (
                section_match.group(0)
                if section_match
                else "Unspecified section"
            )

            start = 0

            while start < len(section_text):

                end = min(
                    start + max_chars,
                    len(section_text)
                )

                chunk_text = section_text[start:end].strip()

                if chunk_text:

                    chunk = {
                        "chunk_id": (
                            f"{page.get('document_id', 'unknown')}_"
                            f"{len(all_chunks) + 1}"
                        ),
                        "text": chunk_text,
                        "document_id": page.get(
                            "document_id"
                        ),
                        "document_title": page.get(
                            "document_title"
                        ),
                        "filename": page.get(
                            "filename"
                        ),
                        "page_number": page.get(
                            "page_number"
                        ),
                        "paragraph_number": page.get(
                            "paragraph_number"
                        ),
                        "section_reference": section_reference,
                        "legal_status": page.get(
                            "legal_status",
                            "unverified"
                        ),
                        "source_verification": page.get(
                            "source_verification",
                            "unverified"
                        ),
                        "document_tier": page.get(
                            "document_tier",
                            "unverified"
                        ),
                        "historical_only": page.get(
                            "historical_only",
                            False
                        ),
                        "text_warning": page.get(
                            "text_warning"
                        ),
                    }

                    all_chunks.append(chunk)

                if end >= len(section_text):
                    break

                start = end - overlap_chars

    return all_chunks
