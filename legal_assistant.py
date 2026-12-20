
import streamlit as st

from legal_rag.retrieval import retrieve_legal_passages
from legal_rag.answer_generator import generate_legal_answer


BASE_DIR = __import__("pathlib").Path(__file__).resolve().parent
MANIFEST_PATH = BASE_DIR / "legal_data" / "source_manifest.json"


def get_groq_api_key():
    """Read the Groq API key from Streamlit secrets."""
    try:
        return st.secrets["GROQ_API_KEY"]
    except Exception:
        return None


def render_source_passages(passages, cited_passages=None):
    """
    Display retrieved passages with stable IDs.

    IDs are based on the original passage order, matching
    the IDs assigned by answer_generator.py before filtering.
    """

    cited_passages = cited_passages or []

    if not passages:
        st.info("No source passages are available.")
        return

    st.subheader("Retrieved Source Passages")

    for index, passage in enumerate(passages, start=1):
        passage_id = f"P{index}"

        title = passage.get(
            "document_title",
            "Unknown document"
        )

        is_cited = passage_id in cited_passages

        heading = f"{passage_id} — {title}"

        if is_cited:
            heading += " (Cited)"

        with st.expander(heading):

            st.write(
                "**Section:**",
                passage.get("section_reference") or "Not specified"
            )

            st.write(
                "**Page:**",
                passage.get("page_number") or "Not specified"
            )

            st.write(
                "**Legal status:**",
                passage.get("legal_status", "Unverified")
            )

            st.write(
                "**Source verification:**",
                passage.get("source_verification", "Unverified")
            )

            st.write(
                "**Source text:**"
            )

            st.text(passage.get("text", ""))


def render_legal_assistant(current_user=None, is_authenticated=False):

    st.title("Pakistani Legal Assistant")

    st.caption(
        "EvidenceShield PK | Document-based legal information"
    )

    st.warning(
        "This assistant provides informational explanations "
        "based on available source documents. It is not legal advice, "
        "an official legal opinion, or a substitute for consulting "
        "a qualified lawyer."
    )

    if not is_authenticated or not current_user:
        st.info(
            "Please log in to access the Pakistani Legal Assistant."
        )
        return

    st.markdown(
        "Ask a question about Pakistani cybercrime legislation. "
        "The assistant will search the available approved legal "
        "documents and explain relevant passages in plain English."
    )

    question = st.text_area(
        "Enter your legal question",
        placeholder=(
            "Example: What information should be documented "
            "when reporting an online harassment incident?"
        ),
        height=120,
        key="legal_assistant_question"
    )

    col1, col2 = st.columns(2)

    with col1:
        find_button = st.button(
            "Find Legal Information",
            type="primary",
            use_container_width=True
        )

    with col2:
        clear_button = st.button(
            "Clear",
            use_container_width=True
        )

    if clear_button:
        st.session_state.pop("legal_assistant_result", None)
        st.session_state["legal_assistant_question"] = ""
        st.rerun()

    if find_button:

        if not question.strip():
            st.warning("Please enter a question first.")

        else:
            with st.spinner(
                "Searching available legal documents..."
            ):
                try:
                    passages = retrieve_legal_passages(
                        question=question.strip(),
                        manifest_path=MANIFEST_PATH
                    )

                    if not passages:
                        result = {
                            "answer": (
                                "No relevant approved and verified "
                                "legal passages are currently available. "
                                "The legal source collection has not yet "
                                "been approved for retrieval."
                            ),
                            "cited_passages": [],
                            "insufficient_information": True
                        }

                    else:
                        result = generate_legal_answer(
                            question=question.strip(),
                            passages=passages,
                            api_key=get_groq_api_key()
                        )

                    st.session_state["legal_assistant_result"] = {
                        "question": question.strip(),
                        "result": result,
                        "passages": passages
                    }

                except Exception as error:
                    st.error(
                        "The Legal Assistant encountered an error "
                        "while processing your question."
                    )

                    st.caption(
                        "Technical details: " + str(error)
                    )

    saved_result = st.session_state.get(
        "legal_assistant_result"
    )

    if saved_result:

        st.divider()

        st.subheader("Your Question")
        st.write(saved_result["question"])

        result = saved_result["result"]

        st.subheader("Explanation")
        st.write(
            result.get(
                "answer",
                "No explanation is available."
            )
        )

        if result.get("insufficient_information", True):
            st.warning(
                "The available material is insufficient "
                "to provide a reliable answer."
            )
        else:
            st.success(
                "Explanation generated using retrieved source material."
            )

        cited_passages = result.get(
            "cited_passages",
            []
        )

        if cited_passages:
            st.markdown("**Referenced passages:**")
            st.write(", ".join(cited_passages))

        render_source_passages(
            saved_result.get("passages", []),
            cited_passages
        )
