
"""
EvidenceShield PK - Pakistani Legal Assistant

Connects the Streamlit interface to the legal RAG pipeline.
"""

import json
from pathlib import Path

import streamlit as st

from config import get_supabase_client
from legal_rag.retrieval import retrieve_legal_passages
from legal_rag.answer_generator import generate_legal_answer


BASE_DIR = Path(__file__).resolve().parent
MANIFEST_PATH = BASE_DIR / "legal_data" / "source_manifest.json"


def load_manifest():
    """Load the legal document manifest."""

    if not MANIFEST_PATH.exists():
        return []

    try:
        with open(MANIFEST_PATH, "r", encoding="utf-8") as file:
            data = json.load(file)

        if isinstance(data, list):
            return data

        if isinstance(data, dict):
            return data.get("documents", [])

        return []

    except (json.JSONDecodeError, OSError):
        return []


def get_groq_api_key():
    """Read the Groq API key from Streamlit secrets."""

    try:
        return st.secrets["GROQ_API_KEY"]
    except Exception:
        return None


def render_source_passages(passages, cited_ids):
    """Display original retrieved passages and their references."""

    st.subheader("Retrieved Legal Source Passages")

    if not passages:
        st.info("No source passages are available.")
        return

    for index, passage in enumerate(passages, start=1):

        passage_id = f"P{index}"

        document_title = passage.get(
            "document_title",
            "Unknown document",
        )

        page_number = passage.get("page_number")

        section = passage.get(
            "section_reference",
            "Not specified",
        )

        status = passage.get(
            "legal_status",
            "unverified",
        )

        source_verification = passage.get(
            "source_verification",
            "Not verified",
        )

        reference_label = (
            f"{document_title} | Section: {section} | "
            f"Page: {page_number if page_number else 'N/A'}"
        )

        with st.expander(reference_label):

            st.caption(
                f"Legal status: {status} | "
                f"Source verification: {source_verification}"
            )

            if passage_id in cited_ids:
                st.success("Referenced by AI explanation")
            else:
                st.caption("Retrieved passage — not cited by AI")

            st.markdown("**Original retrieved text:**")

            st.text(passage.get("text", ""))


def render_legal_assistant(
    current_user=None,
    is_authenticated=False,
):
    """Render the Pakistani Legal Assistant."""

    st.title("Pakistani Legal Assistant")

    st.write(
        "Ask questions about Pakistani cybercrime legislation. "
        "The assistant retrieves approved legal source passages "
        "and uses AI to explain them in plain English."
    )

    st.info(
        "This assistant provides general legal information only. "
        "It is not a substitute for a qualified lawyer or official "
        "legal advice."
    )

    st.divider()

    if not is_authenticated or not current_user:
        st.warning("Please log in to use the Legal Assistant.")
        return

    st.subheader("Ask a Legal Question")

    question = st.text_area(
        "Enter your question",
        placeholder=(
            "Example: What information should I document "
            "when reporting an online harassment incident?"
        ),
        height=120,
        key="legal_question",
    )

    if st.button(
        "Find Legal Information",
        type="primary",
        use_container_width=True,
    ):

        if not question.strip():
            st.error("Please enter a question.")
            return

        try:
            with st.spinner(
                "Searching approved legal documents..."
            ):

                passages = retrieve_legal_passages(
                    question=question.strip(),
                    manifest_path=str(MANIFEST_PATH),
                )

            if not passages:
                st.warning(
                    "No approved legal passages were found. "
                    "The assistant will not invent a legal answer."
                )
                return

            with st.spinner(
                "Generating a source-grounded explanation..."
            ):

                result = generate_legal_answer(
                    question=question.strip(),
                    passages=passages,
                    api_key=get_groq_api_key(),
                )

            st.session_state["legal_assistant_result"] = {
                "question": question.strip(),
                "passages": passages,
                "result": result,
            }

        except Exception as error:
            st.error(
                "The Legal Assistant could not complete the request."
            )

            st.caption(str(error))

    saved_result = st.session_state.get(
        "legal_assistant_result"
    )

    if saved_result:

        st.divider()

        st.subheader("Your Question")

        st.write(saved_result["question"])

        result = saved_result["result"]

        st.subheader("Plain-English Explanation")

        st.write(result.get("answer", ""))

        if result.get("available"):
            st.success("Source-referenced explanation generated.")
        else:
            st.warning(
                result.get(
                    "warning",
                    "The explanation could not be fully verified.",
                )
            )

        render_source_passages(
            saved_result["passages"],
            result.get("cited_passage_ids", []),
        )

    st.divider()

    st.caption(
        "EvidenceShield PK | Preserve. Verify. Document."
    )
