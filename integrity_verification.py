
import hashlib
import hmac
from datetime import datetime, timezone

import streamlit as st

from config import get_supabase_client


BUCKET_NAME = "evidence-files"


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


def calculate_sha256(file_bytes):
    """Calculate the SHA-256 hash of file bytes."""

    return hashlib.sha256(file_bytes).hexdigest()


def verify_evidence_file(evidence, user_id):
    """
    Retrieve the original registered file and compare its
    calculated SHA-256 hash with the stored baseline.

    This function does not modify the evidence record.
    """

    try:
        storage_path = evidence.get("storage_path")
        baseline_hash = evidence.get("sha256_hash")

        if not storage_path or not baseline_hash:
            return {
                "status": "VERIFICATION ERROR",
                "message": "The evidence record is missing its storage path or baseline hash.",
            }

        # Confirm that the storage path belongs to this user.
        if not storage_path.startswith(f"{user_id}/"):
            return {
                "status": "VERIFICATION ERROR",
                "message": "The evidence storage path failed the ownership check.",
            }

        # Validate the stored SHA-256 format.
        if (
            len(baseline_hash) != 64
            or any(char not in "0123456789abcdefABCDEF"
                   for char in baseline_hash)
        ):
            return {
                "status": "VERIFICATION ERROR",
                "message": "The stored baseline hash is not a valid SHA-256 value.",
            }

        supabase = get_supabase_client()

        # Retrieve the original file from private storage.
        file_bytes = (
            supabase.storage
            .from_(BUCKET_NAME)
            .download(storage_path)
        )

        if not isinstance(file_bytes, bytes):
            return {
                "status": "VERIFICATION ERROR",
                "message": "The storage service did not return valid file bytes.",
            }

        calculated_hash = calculate_sha256(file_bytes)

        # Compare the recalculated hash with the registered baseline.
        if hmac.compare_digest(
            calculated_hash.lower(),
            baseline_hash.lower()
        ):
            status = "MATCH"
            message = (
                "The retrieved file matches the SHA-256 hash "
                "recorded when the evidence was registered."
            )
        else:
            status = "MISMATCH"
            message = (
                "The retrieved file differs from the SHA-256 "
                "hash recorded when the evidence was registered."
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
                "The file could not be retrieved or verified. "
                "Check storage access and try again."
            ),
        }


def show_integrity_verification(user):
    """Display the EvidenceShield PK integrity verification module."""

    st.title("Integrity Verification")
    st.write(
        "Verify whether a registered evidence file still matches "
        "its original SHA-256 baseline."
    )

    user_id = user.get("id")

    if not user_id:
        st.error("User authentication information is unavailable.")
        return

    try:
        evidence_records = get_registered_evidence(user_id)

    except Exception:
        st.error("Unable to retrieve your registered evidence records.")
        return

    if not evidence_records:
        st.info(
            "No registered evidence files were found. "
            "Upload and register evidence in the Evidence Vault first."
        )
        return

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

    st.subheader("Select Registered Evidence")

    def evidence_label(evidence_id):
        record = evidence_lookup[evidence_id]
        case = case_details.get(record.get("case_id"), {})

        filename = record.get("original_filename", "Unnamed file")
        case_reference = case.get("case_reference", "Unknown case")

        return f"{filename} | {case_reference}"

    selected_id = st.selectbox(
        "Registered Evidence *",
        options=list(evidence_lookup.keys()),
        format_func=evidence_label,
        help="Select the original evidence record you want to verify.",
        key="integrity_selected_evidence",
    )

    selected_evidence = evidence_lookup[selected_id]
    selected_case = case_details.get(
        selected_evidence.get("case_id"), {}
    )

    st.divider()
    st.subheader("Evidence Details")

    col1, col2 = st.columns(2)

    with col1:
        st.write("**Filename**")
        st.write(selected_evidence.get("original_filename", "N/A"))

        st.write("**Case Reference**")
        st.write(selected_case.get("case_reference", "N/A"))

        st.write("**Evidence Type**")
        st.write(selected_evidence.get("evidence_type", "N/A"))

    with col2:
        st.write("**File Size**")
        size_bytes = selected_evidence.get("file_size_bytes")
        st.write(f"{size_bytes:,} bytes" if size_bytes is not None else "N/A")

        st.write("**Registered At**")
        st.write(
            selected_evidence.get("baseline_recorded_at", "N/A")
        )

    st.divider()

    st.subheader("SHA-256 Verification")

    st.write(
        "The system will retrieve the original registered file "
        "from private storage and compare its current hash "
        "with the stored baseline."
    )

    if st.button(
        "Verify Evidence Integrity",
        type="primary",
        use_container_width=True,
    ):
        with st.spinner("Retrieving and verifying evidence..."):
            result = verify_evidence_file(
                selected_evidence,
                user_id
            )

        st.session_state["integrity_last_result"] = {
            "evidence_id": selected_id,
            "result": result,
        }

    last_result = st.session_state.get("integrity_last_result")

    if last_result and last_result.get("evidence_id") == selected_id:
        result = last_result["result"]
        status = result.get("status")

        st.divider()
        st.subheader("Verification Result")

        if status == "MATCH":
            st.success("MATCH — File integrity verified against the registered baseline.")

        elif status == "MISMATCH":
            st.error("MISMATCH — The retrieved file differs from the registered baseline.")

        else:
            st.warning("VERIFICATION ERROR — Integrity could not be verified.")

        st.write(result.get("message", ""))

        if status in ("MATCH", "MISMATCH"):
            st.write("**Registered SHA-256 Baseline**")
            st.code(result.get("baseline_hash", "N/A"))

            st.write("**Recalculated SHA-256**")
            st.code(result.get("calculated_hash", "N/A"))

            st.write("**Verification Time (UTC)**")
            st.write(result.get("verified_at", "N/A"))

            st.write("**Retrieved File Size**")
            st.write(f"{result.get('retrieved_size', 0):,} bytes")

        st.caption(
            "This verification compares the retrieved file with the "
            "hash recorded at registration. A MATCH does not establish "
            "that the file was authentic or unmodified before registration."
        )

    st.divider()

    st.info(
        "EvidenceShield PK does not overwrite the original evidence "
        "or its registered hash during verification. A verification "
        "result is displayed for the current session and is not saved "
        "as a permanent verification history."
    )
