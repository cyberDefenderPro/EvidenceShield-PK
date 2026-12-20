
"""
EvidenceShield PK - Pakistani Legal Assistant.

Connects Streamlit with approved legal document retrieval
and Groq-based plain-English explanations.
"""

import streamlit as st
from pathlib import Path

from legal_rag.retrieval import retrieve_legal_passages
from legal_rag.answer_generator import generate_legal_answer


BASE_DIR = Path(__file__).resolve().parent

MANIFEST_PATH = (
    BASE_DIR / "legal_data" / "source_manifest.json"
)


def get_groq_api_key():
    """Read the Groq API key from Streamlit secrets."""

    try:
        return st.secrets["GROQ_API_KEY"]
    except Exception:
        return None


def render_source_passages(passages, cited_ids):
    """Display original retrieved passages and references."""

    st.subheader("Retrieved Legal Source Passages")

    for index, passage in enumerate(passages, start=1):

        passage_id = f"P{index}"

        title = passage.get(
            "document_title",
            "Unknown document",
        )

        section = passage.get(
            "section_reference",
            "Not specified",
        )

        page = passage.get("page_number")

        status = passage.get(
            "legal_status",
            "unverified",
        )

        source_verification = passage.get(
            "source_verification",
            "unverified",
        )

        reference = (
            f"{title} | Section: {section} | "
            f"Page: {page if page else 'N/A'}"
        )

        with st.expander(reference):

            st.caption(
                f"Legal status: {status} | "
                f"Source identity: {source_verification}"
            )

            if passage_id in cited_ids:
                st.success("Referenced by AI explanation")
            else:
                st.caption("Retrieved but not cited by AI")

            st.markdown("**Original retrieved text:**")

            st.text(passage.get("text", ""))


def render_legal_assistant(
    current_user=None,
    is_authenticated=False,
):
    """Render the Pakistani Legal Assistant interface."""

    st.title("Pakistani Legal Assistant")

    st.write(
        "Ask questions about Pakistani cybercrime legislation. "
        "EvidenceShield PK retrieves approved legal passages "
        "and explains them in plain English."
    )

    st.info(
        "This tool provides general legal information only. "
        "It is not legal advice, an official legal finding, "
        "or a substitute for a qualified lawyer."
    )

    if not is_authenticated or not current_user:
        st.warning("Please log in to use this feature.")
        return

    st.divider()

    st.subheader("Ask a Legal Question")

    question = st.text_area(
        "Your question *",
        placeholder=(
            "Example: What information should I document "
            "when reporting an online harassment incident?"
        ),
        height=120,
        key="legal_question",
    )

    col1, col2 = st.columns(2)

    with col1:
        search_clicked = st.button(
            "Find Legal Information",
            type="primary",
            use_container_width=True,
        )

    with col2:
        reset_clicked = st.button(
            "Clear",
            use_container_width=True,
        )

    if reset_clicked:
        st.session_state.pop("legal_assistant_result", None)
        st.session_state.pop("legal_question", None)
        st.rerun()

    if search_clicked:

        if not question.strip():
            st.error("Please enter a legal question.")

        else:

            try:
                with st.spinner(
                    "Searching approved legal documents..."
                ):

                    passages = retrieve_legal_passages(
                        question=question.strip(),
                        manifest_path=str(MANIFEST_PATH),
                    )

                if not passages:

                    st.session_state.pop(
                        "legal_assistant_result",
                        None,
                    )

                    st.warning(
                        "No approved legal passages were found. "
                        "The current legal document registry does "
                        "not contain any approved sources. "
                        "The assistant will not invent a legal answer."
                    )

                else:

                    with st.spinner(
                        "Generating a plain-English explanation..."
                    ):

                        result = generate_legal_answer(
                            question=question.strip(),
                            passages=passages,
                            api_key=get_groq_api_key(),
                        )

                    st.session_state[
                        "legal_assistant_result"
                    ] = {
                        "question": question.strip(),
                        "passages": passages,
                        "result": result,
                    }

            except Exception:
                st.error(
                    "The Legal Assistant encountered an error. "
                    "Please check the vector index, document "
                    "manifest and application configuration."
                )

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
                    "A reliable source-grounded answer is unavailable.",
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
