
import hashlib
import re
import uuid
from datetime import datetime, timezone

import streamlit as st

from config import get_supabase_client


BUCKET_NAME = "evidence-files"
MAX_FILE_SIZE = 20 * 1024 * 1024

ALLOWED_EXTENSIONS = {
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "png": "image/png",
    "pdf": "application/pdf",
    "txt": "text/plain",
    "bin": "application/octet-stream",
}


def calculate_sha256(file_bytes):
    """Calculate the SHA-256 hash of the uploaded file."""
    return hashlib.sha256(file_bytes).hexdigest()


def sanitize_filename(filename):
    """Remove unsafe characters from a filename."""
    filename = filename.strip()
    filename = re.sub(r"[^A-Za-z0-9._-]", "_", filename)
    return filename[:150] or "evidence_file"


def get_user_cases(supabase, user_id):
    """Retrieve cases belonging to the logged-in user."""
    response = (
        supabase.table("cases")
        .select("id, case_reference, title")
        .eq("user_id", user_id)
        .order("created_at", desc=True)
        .execute()
    )
    return response.data or []


def get_evidence_records(supabase, user_id, case_id=None):
    """Retrieve evidence records belonging to the logged-in user."""
    query = (
        supabase.table("evidence")
        .select(
            "id, case_id, original_filename, evidence_type, "
            "mime_type, file_size_bytes, storage_path, sha256_hash, "
            "hash_algorithm, baseline_recorded_at, integrity_status, "
            "notes, created_at"
        )
        .eq("user_id", user_id)
    )

    if case_id:
        query = query.eq("case_id", case_id)

    response = query.order("created_at", desc=True).execute()
    return response.data or []


def upload_evidence(supabase, user, case_id, uploaded_file, notes):
    """Upload evidence to private storage and register its metadata."""

    file_bytes = uploaded_file.getvalue()
    original_filename = uploaded_file.name
    extension = original_filename.rsplit(".", 1)[-1].lower()

    if extension not in ALLOWED_EXTENSIONS:
        raise ValueError(
            "Unsupported file type. Allowed types: JPG, JPEG, PNG, PDF and TXT."
        )

    if not file_bytes:
        raise ValueError("The selected file is empty.")

    if len(file_bytes) > MAX_FILE_SIZE:
        raise ValueError("The maximum allowed file size is 20 MB.")

    user_id = user["id"]
    safe_filename = sanitize_filename(original_filename)

    mime_type = uploaded_file.type or ALLOWED_EXTENSIONS[extension]

    if mime_type != ALLOWED_EXTENSIONS[extension]:
        mime_type = ALLOWED_EXTENSIONS[extension]

    file_hash = calculate_sha256(file_bytes)
    evidence_id = str(uuid.uuid4())

    storage_path = (
        f"{user_id}/{case_id}/{evidence_id}_{safe_filename}"
    )

    baseline_time = datetime.now(timezone.utc).isoformat()

    storage_uploaded = False

    try:
        # Upload original bytes to the private Supabase bucket.
        supabase.storage.from_(BUCKET_NAME).upload(
            path=storage_path,
            file=file_bytes,
            file_options={
                "content-type": mime_type,
                "upsert": "false",
            },
        )

        storage_uploaded = True

        # Register evidence metadata and its initial SHA-256 baseline.
        record = {
            "id": evidence_id,
            "case_id": case_id,
            "user_id": user_id,
            "original_filename": original_filename,
            "evidence_type": extension.upper(),
            "mime_type": mime_type,
            "file_size_bytes": len(file_bytes),
            "storage_path": storage_path,
            "sha256_hash": file_hash,
            "hash_algorithm": "SHA-256",
            "baseline_recorded_at": baseline_time,
            "integrity_status": "registered",
            "notes": notes.strip(),
        }

        supabase.table("evidence").insert(record).execute()

        return {
            "id": evidence_id,
            "filename": original_filename,
            "sha256": file_hash,
        }

    except Exception:
        # If database registration fails, try to remove the uploaded object.
        if storage_uploaded:
            try:
                supabase.storage.from_(BUCKET_NAME).remove(
                    [storage_path]
                )
            except Exception:
                pass

        raise


def show_evidence_details(supabase, record):
    """Display evidence metadata and provide a private download."""

    st.subheader(record.get("original_filename", "Evidence record"))

    col1, col2 = st.columns(2)

    with col1:
        st.write("**Evidence ID**")
        st.code(str(record.get("id", "")))

        st.write("**Evidence type**")
        st.write(record.get("evidence_type", "Not available"))

        st.write("**File size**")
        size = record.get("file_size_bytes", 0)
        st.write(f"{size:,} bytes")

        st.write("**Registration status**")
        st.write(record.get("integrity_status", "Not available"))

    with col2:
        st.write("**Hash algorithm**")
        st.write(record.get("hash_algorithm", "SHA-256"))

        st.write("**Baseline recorded**")
        st.write(record.get("baseline_recorded_at", "Not available"))

        st.write("**Registered on**")
        st.write(record.get("created_at", "Not available"))

    st.write("**SHA-256 baseline hash**")
    st.code(record.get("sha256_hash", "Not available"))

    st.write("**Notes**")
    st.write(record.get("notes") or "No notes provided.")

    if st.button(
        "Download original evidence",
        key=f"download_{record['id']}",
    ):
        try:
            file_bytes = supabase.storage.from_(BUCKET_NAME).download(
                record["storage_path"]
            )

            st.download_button(
                label="Save evidence file",
                data=file_bytes,
                file_name=record["original_filename"],
                mime=record.get("mime_type", "application/octet-stream"),
                key=f"save_{record['id']}",
            )

        except Exception as error:
            st.error(f"Unable to retrieve the evidence file: {error}")


def show_evidence_vault(user):
    """Main Evidence Vault interface for an authenticated user."""

    st.title("Evidence Vault")
    st.caption("Register, organize and retrieve digital evidence.")

    st.info(
        "Evidence files are stored in a private Supabase Storage bucket. "
        "The SHA-256 hash is recorded at registration as an initial "
        "integrity baseline."
    )

    try:
        supabase = get_supabase_client()
        cases = get_user_cases(supabase, user["id"])

    except Exception as error:
        st.error(f"Unable to load your cases: {error}")
        return

    if not cases:
        st.warning(
            "You have not created a case yet. Create a case in "
            "Case Management before registering evidence."
        )
        return

    case_options = {
        f"{case['case_reference']} — {case['title']}": case["id"]
        for case in cases
    }

    tab_upload, tab_records = st.tabs(
        ["Register Evidence", "Evidence Records"]
    )

    with tab_upload:
        st.subheader("Register a new evidence file")

        selected_case_label = st.selectbox(
            "Select the associated case",
            options=list(case_options.keys()),
            key="evidence_case_select",
        )

        uploaded_file = st.file_uploader(
            "Choose an evidence file",
            type=["jpg", "jpeg", "png", "pdf", "txt"],
            help="Maximum file size: 20 MB.",
            key="evidence_file_upload",
        )

        notes = st.text_area(
            "Evidence notes (optional)",
            placeholder="Describe the source or context of this file.",
            key="evidence_notes",
        )

        if st.button(
            "Register Evidence",
            type="primary",
            disabled=uploaded_file is None,
            key="register_evidence_button",
        ):
            try:
                with st.spinner("Uploading and registering evidence..."):
                    result = upload_evidence(
                        supabase=supabase,
                        user=user,
                        case_id=case_options[selected_case_label],
                        uploaded_file=uploaded_file,
                        notes=notes,
                    )

                st.success("Evidence registered successfully.")

                st.write("**Evidence ID**")
                st.code(result["id"])

                st.write("**Initial SHA-256 baseline**")
                st.code(result["sha256"])

                st.caption(
                    "This hash identifies the bytes registered at this "
                    "time. It does not prove the file's authenticity "
                    "before upload."
                )

            except Exception as error:
                st.error(f"Evidence registration failed: {error}")

    with tab_records:
        st.subheader("Registered evidence")

        filter_case = st.selectbox(
            "Filter by case",
            options=["All cases"] + list(case_options.keys()),
            key="evidence_filter_case",
        )

        selected_case_id = (
            case_options[filter_case]
            if filter_case != "All cases"
            else None
        )

        try:
            records = get_evidence_records(
                supabase,
                user["id"],
                selected_case_id,
            )

            if not records:
                st.info("No evidence records found.")
            else:
                st.write(f"**Total records: {len(records)}**")

                for record in records:
                    case_name = next(
                        (
                            label
                            for label, case_id in case_options.items()
                            if case_id == record["case_id"]
                        ),
                        "Unknown case",
                    )

                    with st.expander(
                        f"{record['original_filename']} — {case_name}"
                    ):
                        show_evidence_details(supabase, record)

        except Exception as error:
            st.error(f"Unable to load evidence records: {error}")
