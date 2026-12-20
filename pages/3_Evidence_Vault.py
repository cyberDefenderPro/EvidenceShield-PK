
import hashlib
import re
import uuid
from datetime import datetime, timezone

import streamlit as st

from auth import get_current_user
from config import get_supabase_client


# --------------------------------------------------
# PAGE SETTINGS
# --------------------------------------------------

BUCKET_NAME = "evidence-files"
MAX_FILE_SIZE = 20 * 1024 * 1024  # 20 MB

ALLOWED_MIME_TYPES = {
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "png": "image/png",
    "pdf": "application/pdf",
    "txt": "text/plain",
}

EVIDENCE_TYPES = {
    "jpg": "Image",
    "jpeg": "Image",
    "png": "Image",
    "pdf": "PDF Document",
    "txt": "Text File",
}


# --------------------------------------------------
# HELPER FUNCTIONS
# --------------------------------------------------

def get_user_cases(user_id):

    supabase = get_supabase_client()

    response = (
        supabase.table("cases")
        .select(
            "id, case_reference, title, created_at"
        )
        .eq("user_id", user_id)
        .order("created_at", desc=True)
        .execute()
    )

    return response.data or []


def get_user_evidence(user_id):

    supabase = get_supabase_client()

    response = (
        supabase.table("evidence")
        .select(
            "id, case_id, original_filename, evidence_type, "
            "mime_type, file_size_bytes, storage_path, "
            "sha256_hash, hash_algorithm, baseline_recorded_at, "
            "integrity_status, notes, created_at"
        )
        .eq("user_id", user_id)
        .order("created_at", desc=True)
        .execute()
    )

    return response.data or []


def calculate_sha256(file_bytes):

    return hashlib.sha256(file_bytes).hexdigest()


def make_safe_filename(original_filename):

    filename = original_filename.replace("\\", "/").split("/")[-1]

    safe_filename = re.sub(
        r"[^A-Za-z0-9._-]+",
        "_",
        filename
    ).strip("._")

    return safe_filename or "evidence_file"


def format_file_size(size_bytes):

    if size_bytes < 1024:
        return f"{size_bytes} bytes"

    if size_bytes < 1024 * 1024:
        return f"{size_bytes / 1024:.2f} KB"

    return f"{size_bytes / (1024 * 1024):.2f} MB"


# --------------------------------------------------
# EVIDENCE UPLOAD
# --------------------------------------------------

def show_evidence_upload(user, cases):

    st.subheader("Register New Evidence")

    st.write(
        "Upload an original digital file and associate it "
        "with one of your registered incident cases."
    )

    generation = st.session_state.get(
        "evidence_form_generation",
        0
    )

    case_options = {
        f"{case['case_reference']} — {case['title']}": case["id"]
        for case in cases
    }

    with st.form(
        f"evidence_upload_form_{generation}"
    ):

        selected_case = st.selectbox(
            "Select Incident Case :red[*]",
            options=list(case_options.keys()),
            key=f"evidence_case_{generation}"
        )

        uploaded_file = st.file_uploader(
            "Select Evidence File :red[*]",
            type=["jpg", "jpeg", "png", "pdf", "txt"],
            help="Supported formats: JPG, JPEG, PNG, PDF and TXT. Maximum size: 20 MB.",
            key=f"evidence_file_{generation}"
        )

        notes = st.text_area(
            "Evidence Description / Notes (Optional)",
            placeholder="Describe what this file represents...",
            key=f"evidence_notes_{generation}"
        )

        st.caption(":red[*] Required field")

        submit_button = st.form_submit_button(
            "Register Evidence",
            use_container_width=True
        )

    if submit_button:

        if not selected_case:
            st.warning("Please select an incident case.")

        elif uploaded_file is None:
            st.warning("Please select an evidence file.")

        else:

            original_filename = uploaded_file.name

            extension = (
                original_filename.rsplit(".", 1)[-1].lower()
                if "." in original_filename
                else ""
            )

            if extension not in ALLOWED_MIME_TYPES:
                st.error("This file format is not supported.")

            else:

                file_bytes = uploaded_file.getvalue()

                if not file_bytes:
                    st.error("The selected file is empty.")

                elif len(file_bytes) > MAX_FILE_SIZE:
                    st.error(
                        "File size exceeds the 20 MB limit."
                    )

                else:

                    user_id = user["id"]
                    case_id = case_options[selected_case]

                    mime_type = ALLOWED_MIME_TYPES[extension]
                    evidence_type = EVIDENCE_TYPES[extension]

                    sha256_hash = calculate_sha256(file_bytes)

                    safe_filename = make_safe_filename(
                        original_filename
                    )

                    unique_filename = (
                        f"{uuid.uuid4().hex}_{safe_filename}"
                    )

                    storage_path = (
                        f"{user_id}/{case_id}/{unique_filename}"
                    )

                    supabase = get_supabase_client()

                    upload_completed = False

                    try:

                        # Step 1: Upload original file to private storage.

                        supabase.storage.from_(
                            BUCKET_NAME
                        ).upload(
                            storage_path,
                            file_bytes,
                            file_options={
                                "content-type": mime_type,
                                "upsert": "false"
                            }
                        )

                        upload_completed = True

                        # Step 2: Create the evidence database record.

                        evidence_record = {
                            "case_id": case_id,
                            "user_id": user_id,
                            "original_filename": original_filename,
                            "evidence_type": evidence_type,
                            "mime_type": mime_type,
                            "file_size_bytes": len(file_bytes),
                            "storage_path": storage_path,
                            "sha256_hash": sha256_hash,
                            "hash_algorithm": "SHA-256",
                            "baseline_recorded_at": datetime.now(
                                timezone.utc
                            ).isoformat(),
                            "integrity_status": "registered",
                            "notes": notes.strip() or None
                        }

                        supabase.table("evidence").insert(
                            evidence_record
                        ).execute()

                        # Step 3: Clear the form after success.

                        st.session_state[
                            "evidence_form_generation"
                        ] = generation + 1

                        st.session_state[
                            "evidence_success_message"
                        ] = (
                            f"Evidence '{original_filename}' "
                            "registered successfully."
                        )

                        st.session_state.pop(
                            "evidence_download_data",
                            None
                        )

                        st.rerun()

                    except Exception as error:

                        st.error(
                            f"Evidence registration failed: {str(error)}"
                        )

                        # If database registration failed after
                        # successful upload, remove the unregistered
                        # storage object to avoid an orphaned file.

                        if upload_completed:

                            try:

                                supabase.storage.from_(
                                    BUCKET_NAME
                                ).remove([storage_path])

                            except Exception as cleanup_error:

                                st.warning(
                                    "The database record was not saved "
                                    "and automatic storage cleanup failed. "
                                    f"Storage path: {storage_path}. "
                                    f"Cleanup error: {cleanup_error}"
                                )


# --------------------------------------------------
# DISPLAY REGISTERED EVIDENCE
# --------------------------------------------------

def show_registered_evidence(user, cases):

    st.subheader("Registered Evidence Records")

    try:

        evidence_records = get_user_evidence(user["id"])

    except Exception as error:

        st.error(
            f"Unable to retrieve evidence records: {str(error)}"
        )

        return

    if not evidence_records:

        st.info(
            "No evidence has been registered yet."
        )

        return

    case_lookup = {
        case["id"]: case["case_reference"]
        for case in cases
    }

    display_records = []

    for record in evidence_records:

        display_records.append({
            "File Name": record["original_filename"],
            "Case Reference": case_lookup.get(
                record["case_id"],
                "Unavailable"
            ),
            "Evidence Type": record["evidence_type"],
            "File Size": format_file_size(
                record["file_size_bytes"]
            ),
            "Integrity Status": record["integrity_status"].replace(
                "_", " "
            ).title(),
            "Registered At": record["created_at"]
        })

    st.dataframe(
        display_records,
        use_container_width=True,
        hide_index=True
    )

    st.divider()

    st.subheader("Evidence Record Details")

    evidence_options = {
        (
            f"{record['original_filename']} — "
            f"{case_lookup.get(record['case_id'], 'Unknown Case')}"
        ): record
        for record in evidence_records
    }

    selected_label = st.selectbox(
        "Select an evidence record",
        options=list(evidence_options.keys()),
        key="selected_evidence_record"
    )

    selected_record = evidence_options[selected_label]

    st.write(
        f"**Original Filename:** "
        f"{selected_record['original_filename']}"
    )

    st.write(
        f"**Evidence Type:** "
        f"{selected_record['evidence_type']}"
    )

    st.write(
        f"**MIME Type:** {selected_record['mime_type']}"
    )

    st.write(
        f"**File Size:** "
        f"{format_file_size(selected_record['file_size_bytes'])}"
    )

    st.write(
        f"**Hash Algorithm:** "
        f"{selected_record['hash_algorithm']}"
    )

    st.write("**Original SHA-256 Hash:**")

    st.code(
        selected_record["sha256_hash"],
        language="text"
    )

    st.write(
        f"**Baseline Recorded At:** "
        f"{selected_record['baseline_recorded_at']}"
    )

    st.write(
        f"**Registration Status:** "
        f"{selected_record['integrity_status'].replace('_', ' ').title()}"
    )

    if selected_record.get("notes"):

        st.write(
            f"**Notes:** {selected_record['notes']}"
        )

    st.divider()

    st.subheader("Download Original Evidence")

    st.caption(
        "Files are retrieved from private Supabase Storage. "
        "No public download URL is created."
    )

    selected_id = selected_record["id"]

    cached_data = st.session_state.get(
        "evidence_download_data"
    )

    cached_id = st.session_state.get(
        "evidence_download_id"
    )

    if cached_id != selected_id:

        st.session_state.pop(
            "evidence_download_data",
            None
        )

        st.session_state.pop(
            "evidence_download_id",
            None
        )

        cached_data = None

    if st.button(
        "Prepare Original File Download",
        use_container_width=True,
        key=f"prepare_download_{selected_id}"
    ):

        try:

            supabase = get_supabase_client()

            file_data = (
                supabase.storage.from_(BUCKET_NAME)
                .download(selected_record["storage_path"])
            )

            st.session_state[
                "evidence_download_data"
            ] = file_data

            st.session_state[
                "evidence_download_id"
            ] = selected_id

            st.rerun()

        except Exception as error:

            st.error(
                f"Unable to retrieve original file: {str(error)}"
            )

    cached_data = st.session_state.get(
        "evidence_download_data"
    )

    cached_id = st.session_state.get(
        "evidence_download_id"
    )

    if cached_data is not None and cached_id == selected_id:

        st.download_button(
            label="Download Evidence File",
            data=cached_data,
            file_name=selected_record["original_filename"],
            mime=selected_record["mime_type"],
            use_container_width=True,
            key=f"download_evidence_{selected_id}"
        )


# --------------------------------------------------
# MAIN EVIDENCE VAULT PAGE
# --------------------------------------------------

def main():

    st.title("🔐 Evidence Vault")

    st.write(
        "Securely register, organize and retrieve digital "
        "evidence associated with your incident cases."
    )

    user = get_current_user()

    if not user:

        st.error(
            "Please log in to access the Evidence Vault."
        )

        st.stop()

    if "evidence_success_message" in st.session_state:

        st.success(
            st.session_state.pop(
                "evidence_success_message"
            )
        )

    try:

        cases = get_user_cases(user["id"])

    except Exception as error:

        st.error(
            f"Unable to retrieve your incident cases: {str(error)}"
        )

        st.stop()

    if not cases:

        st.warning(
            "You need to create an incident case before "
            "registering evidence."
        )

        st.info(
            "Open Case Management and create your first incident case."
        )

        st.stop()

    upload_tab, records_tab = st.tabs(
        [
            "Upload Evidence",
            "View Registered Evidence"
        ]
    )

    with upload_tab:

        show_evidence_upload(user, cases)

    with records_tab:

        show_registered_evidence(user, cases)

    st.divider()

    st.caption(
        "EvidenceShield PK | Preserve. Verify. Document."
    )

    st.caption(
        "SHA-256 records changes relative to the hash calculated "
        "at initial registration. It does not establish the "
        "authenticity of a file before upload."
    )


if __name__ == "__main__":
    main()
