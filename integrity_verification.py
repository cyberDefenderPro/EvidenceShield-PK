
import hashlib
import hmac
from datetime import datetime, timezone

import streamlit as st

from config import get_supabase_client


BUCKET_NAME = "evidence-files"


# ---------------------------------------------------------
# RETRIEVE REGISTERED EVIDENCE
# ---------------------------------------------------------

def get_registered_evidence(user_id):
    """Retrieve evidence records belonging to the logged-in user."""

    supabase = get_supabase_client()

    response = (
        supabase.table("evidence")
        .select(
            "id, case_id, user_id, original_filename, "
            "evidence_type, file_size_bytes, storage_path, "
            "sha256_hash, baseline_recorded_at, created_at"
        )
        .eq("user_id", user_id)
        .order("created_at", desc=True)
        .execute()
    )

    return response.data or []


def get_case_details(user_id, case_ids):
    """Retrieve case references and titles for display."""

    if not case_ids:
        return {}

    supabase = get_supabase_client()

    response = (
        supabase.table("cases")
        .select("id, case_reference, title")
        .eq("user_id", user_id)
        .in_("id", list(set(case_ids)))
        .execute()
    )

    return {
        case["id"]: case
        for case in (response.data or [])
    }


# ---------------------------------------------------------
# HASH CALCULATION
# ---------------------------------------------------------

def calculate_sha256(file_bytes):
    """Calculate SHA-256 hash of file bytes."""

    return hashlib.sha256(file_bytes).hexdigest()


def validate_baseline_hash(baseline_hash):
    """Check whether the stored baseline is a valid SHA-256 hash."""

    return (
        isinstance(baseline_hash, str)
        and len(baseline_hash) == 64
        and all(
            character in "0123456789abcdefABCDEF"
            for character in baseline_hash
        )
    )


def compare_hashes(baseline_hash, calculated_hash):
    """Compare two SHA-256 hash values."""

    return hmac.compare_digest(
        baseline_hash.lower(),
        calculated_hash.lower()
    )


# ---------------------------------------------------------
# OPTION 1: VERIFY STORED ORIGINAL EVIDENCE
# ---------------------------------------------------------

def verify_evidence_file(evidence, user_id):
    """
    Retrieve the original registered file from private storage
    and compare its calculated hash with the stored baseline.
    """

    try:
        storage_path = evidence.get("storage_path")
        baseline_hash = evidence.get("sha256_hash")

        if not storage_path or not baseline_hash:
            return {
                "status": "VERIFICATION ERROR",
                "message": (
                    "The evidence record is missing its storage path "
                    "or baseline hash."
                ),
            }

        if not storage_path.startswith(f"{user_id}/"):
            return {
                "status": "VERIFICATION ERROR",
                "message": "The evidence storage path failed the ownership check.",
            }

        if not validate_baseline_hash(baseline_hash):
            return {
                "status": "VERIFICATION ERROR",
                "message": "The stored baseline is not a valid SHA-256 hash.",
            }

        supabase = get_supabase_client()

        file_bytes = (
            supabase.storage
            .from_(BUCKET_NAME)
            .download(storage_path)
        )

        if not isinstance(file_bytes, bytes):
            return {
                "status": "VERIFICATION ERROR",
                "message": "Storage did not return valid file bytes.",
            }

        calculated_hash = calculate_sha256(file_bytes)

        if compare_hashes(baseline_hash, calculated_hash):
            status = "MATCH"
            message = (
                "The retrieved file matches the SHA-256 hash "
                "recorded when the evidence was registered."
            )
        else:
            status = "MISMATCH"
            message = (
                "The retrieved file differs from the SHA-256 hash "
                "recorded when the evidence was registered."
            )

        return {
            "status": status,
            "message": message,
            "baseline_hash": baseline_hash,
            "calculated_hash": calculated_hash,
            "verified_at": datetime.now(timezone.utc).isoformat(),
            "retrieved_size": len(file_bytes),
        }

    except Exception:
        return {
            "status": "VERIFICATION ERROR",
            "message": (
                "The stored evidence could not be retrieved or verified. "
                "Check storage access and try again."
            ),
        }


# ---------------------------------------------------------
# OPTION 2: VERIFY AN UPLOADED COMPARISON COPY
# ---------------------------------------------------------

def verify_uploaded_copy(uploaded_bytes, evidence):
    """
    Compare an uploaded copy against the original registered
    evidence baseline.

    The uploaded copy is NOT stored in Supabase.
    The original evidence record is NOT modified.
    """

    try:
        baseline_hash = evidence.get("sha256_hash")

        if not validate_baseline_hash(baseline_hash):
            return {
                "status": "VERIFICATION ERROR",
                "message": "The original evidence has an invalid baseline hash.",
            }

        if not isinstance(uploaded_bytes, bytes):
            return {
                "status": "VERIFICATION ERROR",
                "message": "The uploaded file could not be read.",
            }

        calculated_hash = calculate_sha256(uploaded_bytes)

        if compare_hashes(baseline_hash, calculated_hash):
            status = "MATCH"
            message = (
                "The uploaded comparison copy is byte-for-byte identical "
                "to the original evidence as registered."
            )
        else:
            status = "MISMATCH"
            message = (
                "The uploaded comparison copy differs from the original "
                "registered evidence."
            )

        return {
            "status": status,
            "message": message,
            "baseline_hash": baseline_hash,
            "calculated_hash": calculated_hash,
            "verified_at": datetime.now(timezone.utc).isoformat(),
            "uploaded_size": len(uploaded_bytes),
        }

    except Exception:
        return {
            "status": "VERIFICATION ERROR",
            "message": "The uploaded copy could not be compared.",
        }


# ---------------------------------------------------------
# DISPLAY VERIFICATION RESULT
# ---------------------------------------------------------

def show_verification_result(result, file_description, size_label):
    """Display a consistent verification result."""

    status = result.get("status")

    st.subheader("Verification Result")

    if status == "MATCH":
        st.success("MATCH — File integrity verified against the registered baseline.")

    elif status == "MISMATCH":
        st.error("MISMATCH — The file differs from the registered baseline.")

    else:
        st.warning("VERIFICATION ERROR — Integrity could not be verified.")

    st.write(result.get("message", ""))

    if status in ("MATCH", "MISMATCH"):

        st.markdown("**Original Registered SHA-256 Baseline**")
        st.code(result.get("baseline_hash", "N/A"))

        st.markdown("**Calculated SHA-256**")
        st.code(result.get("calculated_hash", "N/A"))

        st.markdown("**Verification Time (UTC)**")
        st.write(result.get("verified_at", "N/A"))

        st.markdown(f"**{size_label}**")
        st.write(f"{result.get('retrieved_size', result.get('uploaded_size', 0)):,} bytes")

    st.caption(
        f"Comparison performed using: {file_description}. "
        "A MATCH means the compared bytes match the registered baseline. "
        "It does not establish authenticity or integrity before registration."
    )


# ---------------------------------------------------------
# MAIN INTEGRITY VERIFICATION MODULE
# ---------------------------------------------------------

def show_integrity_verification(user):

    st.title("🛡️ Integrity Verification")

    st.write(
        "Verify registered digital evidence and compare downloaded "
        "or potentially modified copies against their original "
        "SHA-256 baselines."
    )

    user_id = user.get("id")

    if not user_id:
        st.error("User authentication information is unavailable.")
        return

    # Retrieve registered evidence.
    try:
        evidence_records = get_registered_evidence(user_id)

    except Exception:
        st.error("Unable to retrieve your registered evidence records.")
        return

    if not evidence_records:
        st.info(
            "No registered evidence files were found. "
            "Register evidence in the Evidence Vault first."
        )
        return

    # Retrieve associated case details.
    case_ids = [
        record["case_id"]
        for record in evidence_records
        if record.get("case_id")
    ]

    try:
        case_details = get_case_details(user_id, case_ids)
    except Exception:
        case_details = {}

    evidence_lookup = {
        record["id"]: record
        for record in evidence_records
    }

    def evidence_label(evidence_id):
        record = evidence_lookup[evidence_id]

        case = case_details.get(
            record.get("case_id"), {}
        )

        filename = record.get(
            "original_filename", "Unnamed file"
        )

        case_reference = case.get(
            "case_reference", "Unknown case"
        )

        return f"{filename} | {case_reference}"

    # Select original registered evidence.
    st.subheader("Select Original Registered Evidence")

    selected_id = st.selectbox(
        "Registered Evidence *",
        options=list(evidence_lookup.keys()),
        format_func=evidence_label,
        help="Select the original evidence record to use as the comparison baseline.",
        key="integrity_selected_evidence",
    )

    selected_evidence = evidence_lookup[selected_id]

    selected_case = case_details.get(
        selected_evidence.get("case_id"), {}
    )

    # Display original evidence details.
    st.subheader("Original Evidence Details")

    col1, col2 = st.columns(2)

    with col1:
        st.write("**Filename**")
        st.write(
            selected_evidence.get("original_filename", "N/A")
        )

        st.write("**Case Reference**")
        st.write(
            selected_case.get("case_reference", "N/A")
        )

        st.write("**Evidence Type**")
        st.write(
            selected_evidence.get("evidence_type", "N/A")
        )

    with col2:
        st.write("**File Size**")

        size_bytes = selected_evidence.get("file_size_bytes")

        st.write(
            f"{size_bytes:,} bytes"
            if size_bytes is not None
            else "N/A"
        )

        st.write("**Registered At**")
        st.write(
            selected_evidence.get("baseline_recorded_at", "N/A")
        )

    st.divider()

    # Two verification methods.
    stored_tab, uploaded_tab = st.tabs(
        [
            "Option 1: Verify Stored Evidence",
            "Option 2: Compare Uploaded Copy",
        ]
    )

    # -----------------------------------------------------
    # OPTION 1
    # -----------------------------------------------------

    with stored_tab:

        st.subheader("Verify Stored Original File")

        st.write(
            "Retrieve the original evidence from private Supabase "
            "Storage and compare its current SHA-256 hash with "
            "the registered baseline."
        )

        if st.button(
            "Verify Stored Evidence",
            type="primary",
            use_container_width=True,
            key="verify_stored_button",
        ):

            with st.spinner(
                "Retrieving and verifying the stored evidence..."
            ):

                result = verify_evidence_file(
                    selected_evidence,
                    user_id,
                )

            st.session_state["integrity_stored_result"] = {
                "evidence_id": selected_id,
                "result": result,
            }

        stored_result = st.session_state.get(
            "integrity_stored_result"
        )

        if (
            stored_result
            and stored_result.get("evidence_id") == selected_id
        ):

            st.divider()

            show_verification_result(
                stored_result["result"],
                "Original file retrieved from private storage",
                "Retrieved File Size",
            )

    # -----------------------------------------------------
    # OPTION 2
    # -----------------------------------------------------

    with uploaded_tab:

        st.subheader("Compare a Downloaded or Modified Copy")

        st.write(
            "Upload a copy of the selected original evidence. "
            "EvidenceShield PK will calculate its SHA-256 hash "
            "and compare it directly with the original registered baseline."
        )

        st.info(
            "The uploaded comparison copy is processed for verification "
            "only. It is not registered as new evidence and is not "
            "uploaded to Supabase Storage."
        )

        uploaded_file = st.file_uploader(
            "Upload comparison copy *",
            type=None,
            help=(
                "Select a downloaded, transferred or potentially "
                "modified copy of the original evidence."
            ),
            key=f"integrity_comparison_upload_{selected_id}",
        )

        if uploaded_file is not None:

            st.write("**Selected comparison file:**")
            st.write(uploaded_file.name)

            st.write(
                f"**File size:** {len(uploaded_file.getvalue()):,} bytes"
            )

            if st.button(
                "Compare with Original Evidence",
                type="primary",
                use_container_width=True,
                key=f"compare_copy_button_{selected_id}",
            ):

                uploaded_bytes = uploaded_file.getvalue()

                with st.spinner(
                    "Calculating SHA-256 and comparing hashes..."
                ):

                    result = verify_uploaded_copy(
                        uploaded_bytes,
                        selected_evidence,
                    )

                st.session_state["integrity_uploaded_result"] = {
                    "evidence_id": selected_id,
                    "filename": uploaded_file.name,
                    "result": result,
                }

        uploaded_result = st.session_state.get(
            "integrity_uploaded_result"
        )

        if (
            uploaded_result
            and uploaded_result.get("evidence_id") == selected_id
        ):

            st.divider()

            st.write(
                f"**Compared file:** {uploaded_result.get('filename', 'N/A')}"
            )

            show_verification_result(
                uploaded_result["result"],
                "Uploaded comparison copy",
                "Uploaded File Size",
            )

    # -----------------------------------------------------
    # IMPORTANT LIMITATIONS
    # -----------------------------------------------------

    st.divider()

    st.subheader("Verification Limitations")

    st.markdown(
        """
        - SHA-256 comparison checks whether file bytes match the
          original registered baseline.
        - MATCH does not prove that the file was authentic before
          its initial registration.
        - MISMATCH indicates different bytes, not necessarily
          intentional tampering.
        - Image resizing, recompression, editing or metadata changes
          can produce a different hash.
        - Verification results are displayed in the current session;
          they are not saved as permanent verification history.
        - The original evidence record and baseline hash are not
          modified by either verification option.
        """
    )
