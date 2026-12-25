
import streamlit as st
from pathlib import Path

from legal_rag.retrieval import retrieve_legal_passages
from legal_rag.answer_generator import generate_legal_answer


BASE_DIR = Path(__file__).resolve().parent
MANIFEST_PATH = BASE_DIR / "legal_data" / "source_manifest.json"


# Synthetic demonstration material.
# This is NOT a quotation from PECA or any other legislation.

DEMO_PASSAGE = {
    "document_id": "DEMO-SYNTHETIC-001",
    "document_title": "EvidenceShield PK - Synthetic Demo Scenario",
    "filename": "synthetic_demo_scenario.txt",
    "page_number": "Demo material",
    "section_reference": "Illustrative incident documentation scenario",
    "legal_status": "Not applicable - synthetic demonstration",
    "source_verification": (
        "Synthetic demonstration material - not verified law"
    ),
    "text": (
        "ILLUSTRATIVE TRAINING SCENARIO - NOT LEGISLATION.\n\n"
        "A person reports receiving repeated unwanted messages "
        "through an online platform. For incident documentation, "
        "the person records the dates and approximate times of the "
        "messages, the platform name, the visible account identifier, "
        "available message URLs, and descriptions of the incidents. "
        "Original digital files are retained separately where available. "
        "This scenario is a fictional training example. It does not "
        "describe or quote any provision of Pakistani law."
    ),
}


def get_groq_api_key():
    """Read the Groq API key from Streamlit secrets."""
    try:
        return st.secrets["GROQ_API_KEY"]
    except Exception:
        return None


def render_source_passages(
    passages,
    cited_passages=None,
    demo_mode=False,
):
    """Display source passages with their original reference IDs."""

    cited_passages = cited_passages or []

    if not passages:
        st.info("No source passages are available.")
        return

    st.subheader("Source Passages")

    for index, passage in enumerate(passages, start=1):

        passage_id = f"P{index}"

        title = passage.get(
            "document_title",
            "Unknown document",
        )

        is_cited = passage_id in cited_passages

        heading = f"{passage_id} — {title}"

        if is_cited:
            heading += " (Cited)"

        with st.expander(heading):

            if demo_mode:
                st.warning(
                    "Synthetic demonstration material. "
                    "This is not an official legal source."
                )

            st.write(
                "**Section:**",
                passage.get("section_reference") or "Not specified",
            )

            st.write(
                "**Page:**",
                passage.get("page_number") or "Not specified",
            )

            st.write(
                "**Legal status:**",
                passage.get("legal_status", "Unverified"),
            )

            st.write(
                "**Source verification:**",
                passage.get("source_verification", "Unverified"),
            )

            st.write("**Source text:**")
            st.text(passage.get("text", ""))


def render_legal_assistant(
    current_user=None,
    is_authenticated=False,
):

    st.title("⚖️ Pakistani Legal Assistant")

    st.caption(
        "EvidenceShield PK | Document-based legal information"
    )

    st.warning(
        "This assistant provides informational explanations based on "
        "available source material. It is not legal advice, an official "
        "legal opinion, or a substitute for consulting a qualified lawyer."
    )

    if not is_authenticated or not current_user:
        st.info(
            "Please log in to access the Pakistani Legal Assistant."
        )
        return

    st.markdown(
        "Ask a question about Pakistani cybercrime legislation. "
        "The assistant searches approved legal documents and explains "
        "relevant passages in plain English."
    )

    demo_mode = st.checkbox(
        "Enable Presentation Demo Mode",
        value=False,
        help=(
            "Uses synthetic training material to demonstrate Groq AI "
            "explanations. It does not provide verified legal information."
        ),
    )

    include_historical = False

    if not demo_mode:

        include_historical = st.checkbox(
            "Search Historical PECA 2016 Text",
            value=False,
            help=(
                "Searches the original PECA 2016 enacted text as a "
                "historical baseline. It must not be treated as the "
                "current consolidated law."
            ),
        )

        if include_historical:
            st.warning(
                "Historical search is enabled. Results refer to the "
                "original PECA 2016 text and may have been amended. "
                "They must not be interpreted as current law."
            )
        else:
            st.info(
                "Current retrieval scope: approved PECA Amendment Act 2025 "
                "source. This is an amendment document, not a complete "
                "consolidated version of PECA."
            )

    if demo_mode:
        st.info(
            "Presentation mode is ON. The AI will explain a synthetic "
            "incident-documentation scenario. This material is not "
            "Pakistani legislation and must not be treated as legal guidance."
        )

    question = st.text_area(
        "Enter your question",
        placeholder=(
            "Demo suggestion: Explain what information is recorded "
            "in the illustrative incident documentation scenario."
            if demo_mode else
            "Example: What information should be documented "
            "when reporting an online harassment incident?"
        ),
        height=120,
        key="legal_assistant_question",
    )

    col1, col2 = st.columns(2)

    with col1:
        find_button = st.button(
            "Generate Explanation"
            if demo_mode else
            "Find Legal Information",
            type="primary",
            use_container_width=True,
        )

    with col2:
        clear_button = st.button(
            "Clear",
            use_container_width=True,
        )

    if clear_button:
        st.session_state.pop(
            "legal_assistant_result",
            None,
        )
        st.session_state["legal_assistant_question"] = ""
        st.rerun()

    if find_button:

        if not question.strip():
            st.warning("Please enter a question first.")

        else:

            with st.spinner(
                "Generating demonstration explanation with Groq..."
                if demo_mode else
                "Searching approved legal documents..."
            ):

                try:

                    if demo_mode:

                        passages = [DEMO_PASSAGE.copy()]

                    else:

                        passages = retrieve_legal_passages(
                            question=question.strip(),
                            manifest_path=MANIFEST_PATH,
                            include_historical=include_historical,
                        )

                    if not passages:

                        result = {
                            "answer": (
                                "No relevant approved and verified legal "
                                "passages are currently available for the "
                                "selected collection. The available "
                                "documents may not contain sufficient "
                                "information to answer this question."
                            ),
                            "cited_passages": [],
                            "insufficient_information": True,
                        }

                    else:

                        result = generate_legal_answer(
                            question=question.strip(),
                            passages=passages,
                            api_key=get_groq_api_key(),
                            demo_mode=demo_mode,
                        )

                    st.session_state["legal_assistant_result"] = {
                        "question": question.strip(),
                        "result": result,
                        "passages": passages,
                        "demo_mode": demo_mode,
                        "include_historical": include_historical,
                    }

                except Exception as exc:

                    st.error(
                        "The Legal Assistant encountered an error "
                        "while processing your question."
                    )

                    st.session_state.pop(
                        "legal_assistant_result",
                        None,
                    )

                    print(
                        "Legal Assistant processing error:",
                        repr(exc),
                    )

    saved_result = st.session_state.get(
        "legal_assistant_result"
    )

    if saved_result:

        st.divider()

        result_is_demo = saved_result.get(
            "demo_mode",
            False,
        )

        result_is_historical = saved_result.get(
            "include_historical",
            False,
        )

        if result_is_demo:

            st.warning(
                "PRESENTATION DEMONSTRATION — The following explanation "
                "uses synthetic training material, not verified Pakistani law."
            )

        elif result_is_historical:

            st.warning(
                "HISTORICAL SOURCE — This explanation uses the original "
                "PECA 2016 text, not a consolidated statement of current law."
            )

        else:

            st.info(
                "SOURCE SCOPE — Approved PECA Amendment Act 2025 document. "
                "This is not a complete consolidated PECA text."
            )

        st.subheader("Your Question")
        st.write(saved_result["question"])

        result = saved_result["result"]

        st.subheader("AI-Generated Explanation")

        st.write(
            result.get(
                "answer",
                "No explanation is available.",
            )
        )

        if result.get("insufficient_information", True):

            st.warning(
                "The available material is insufficient "
                "to provide a reliable answer."
            )

        else:

            st.success(
                "Explanation generated successfully using the Groq AI service."
            )

        cited_passages = result.get(
            "cited_passages",
            [],
        )

        if cited_passages:

            st.markdown("**Referenced passages:**")
            st.write(", ".join(cited_passages))

        render_source_passages(
            saved_result.get("passages", []),
            cited_passages,
            demo_mode=result_is_demo,
        )
