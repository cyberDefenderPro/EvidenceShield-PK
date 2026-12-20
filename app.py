
import streamlit as st
import uuid


from auth import (
    register_user,
    login_user,
    logout_user,
    get_current_user,
)
from config import get_supabase_client
from evidence_vault import show_evidence_vault
from incident_timeline import show_incident_timeline
from integrity_verification import show_integrity_verification


st.set_page_config(
    page_title="EvidenceShield PK",
    page_icon="🛡️",
    layout="wide",
)


# ---------------------------------------------------------
# MODULE NAVIGATION
# ---------------------------------------------------------

MODULES = [
    "Dashboard",
    "Case Management",
    "Evidence Vault",
    "Incident Timeline",
    "Integrity Verification",
    "Pakistani Legal Assistant",
    "Documentation Report",
]


def navigate_to(page):
    """Navigate to a module from a dashboard button."""
    st.session_state["navigation_page"] = page
    st.session_state["main_navigation"] = page


# ---------------------------------------------------------
# BRANDING
# ---------------------------------------------------------

def show_branding():
    st.title("🛡️ EvidenceShield PK")
    st.caption("PRESERVE. VERIFY. DOCUMENT.")


# ---------------------------------------------------------
# AUTHENTICATION
# ---------------------------------------------------------

def show_authentication():
    show_branding()

    st.markdown(
        "### Digital Evidence Preservation and Cybercrime Documentation"
    )

    st.info(
        "Create an account or sign in to organize incident information "
        "and digital evidence."
    )

    login_tab, register_tab = st.tabs(["Login", "Register"])

    with login_tab:
        st.subheader("Sign in")

        with st.form("login_form"):
            email = st.text_input("Email address")
            password = st.text_input(
                "Password",
                type="password",
            )

            submitted = st.form_submit_button(
                "Login",
                type="primary",
            )

        if submitted:
            if not email.strip() or not password:
                st.error("Please enter your email and password.")
            else:
                try:
                    login_user(email, password)
                    st.session_state["navigation_page"] = "Dashboard"
                    st.rerun()

                except Exception as error:
                    st.error(f"Login failed: {error}")

    with register_tab:
        st.subheader("Create an account")

        with st.form("registration_form"):
            full_name = st.text_input("Full name")

            register_email = st.text_input(
                "Email address",
                key="register_email",
            )

            register_password = st.text_input(
                "Password",
                type="password",
                key="register_password",
            )

            confirm_password = st.text_input(
                "Confirm password",
                type="password",
            )

            register_submitted = st.form_submit_button(
                "Create account",
                type="primary",
            )

        if register_submitted:
            if not full_name.strip():
                st.error("Please enter your full name.")

            elif not register_email.strip():
                st.error("Please enter your email address.")

            elif len(register_password) < 6:
                st.error("Password must contain at least 6 characters.")

            elif register_password != confirm_password:
                st.error("Passwords do not match.")

            else:
                try:
                    register_user(
                        register_email,
                        register_password,
                        full_name,
                    )

                    st.success(
                        "Registration completed. You can now log in."
                    )

                except Exception as error:
                    st.error(f"Registration failed: {error}")


# ---------------------------------------------------------
# USER PROFILE
# ---------------------------------------------------------

def get_user_profile(user):
    try:
        supabase = get_supabase_client()

        response = (
            supabase.table("profiles")
            .select("full_name, email")
            .eq("id", user["id"])
            .maybe_single()
            .execute()
        )

        return response.data or {}

    except Exception:
        return {}


# ---------------------------------------------------------
# CASE MANAGEMENT
# ---------------------------------------------------------

def create_case(
    user_id,
    title,
    incident_type,
    description,
    incident_datetime,
    platform,
):
    supabase = get_supabase_client()

    case_reference = "ESPK-" + uuid.uuid4().hex[:8].upper()

    case_data = {
        "user_id": user_id,
        "case_reference": case_reference,
        "title": title.strip(),
        "incident_type": incident_type,
        "description": description.strip(),
        "incident_datetime": incident_datetime,
        "platform": platform.strip(),
        "status": "open",
    }

    response = (
        supabase.table("cases")
        .insert(case_data)
        .execute()
    )

    return response.data


def get_user_cases(user_id):
    supabase = get_supabase_client()

    response = (
        supabase.table("cases")
        .select("*")
        .eq("user_id", user_id)
        .order("created_at", desc=True)
        .execute()
    )

    return response.data or []


def update_case(case_id, user_id, title, description, status):
    supabase = get_supabase_client()

    response = (
        supabase.table("cases")
        .update({
            "title": title.strip(),
            "description": description.strip(),
            "status": status,
        })
        .eq("id", case_id)
        .eq("user_id", user_id)
        .execute()
    )

    return response.data


def show_case_management(user):
    st.title("📁 Case Management")
    st.caption("Create and manage your cyber incident records.")

    tab_create, tab_view = st.tabs(
        ["Create New Case", "View and Manage Cases"]
    )

    with tab_create:
        st.subheader("Create a new incident case")

        with st.form("create_case_form"):
            title = st.text_input("Case title")

            incident_type = st.selectbox(
                "Incident type",
                [
                    "Online Harassment",
                    "Cyberstalking",
                    "Online Fraud",
                    "Identity Theft",
                    "Phishing",
                    "Blackmail / Extortion",
                    "Unauthorized Account Access",
                    "Data Breach",
                    "Other",
                ],
            )

            description = st.text_area("Incident description")
            incident_date = st.date_input("Incident date")
            incident_time = st.time_input("Approximate incident time")
            platform = st.text_input("Platform or website")

            submitted = st.form_submit_button(
                "Create Case",
                type="primary",
            )

        if submitted:
            if not title.strip():
                st.error("Please enter a case title.")

            elif not description.strip():
                st.error("Please enter an incident description.")

            else:
                try:
                    incident_datetime = (
                        f"{incident_date.isoformat()} "
                        f"{incident_time.isoformat()}"
                    )

                    create_case(
                        user["id"],
                        title,
                        incident_type,
                        description,
                        incident_datetime,
                        platform,
                    )

                    st.success("Case created successfully.")
                    st.rerun()

                except Exception as error:
                    st.error(f"Unable to create case: {error}")

    with tab_view:
        st.subheader("Your incident cases")

        try:
            cases = get_user_cases(user["id"])

            if not cases:
                st.info("No cases found. Create your first case.")

            else:
                st.write(f"**Total cases: {len(cases)}**")

                for case in cases:
                    with st.expander(
                        f"{case['case_reference']} — {case['title']}"
                    ):
                        st.write(
                            f"**Incident type:** "
                            f"{case.get('incident_type', 'Not specified')}"
                        )

                        st.write(
                            f"**Incident date:** "
                            f"{case.get('incident_datetime', 'Not specified')}"
                        )

                        st.write(
                            f"**Platform:** "
                            f"{case.get('platform') or 'Not specified'}"
                        )

                        st.write("**Description**")
                        st.write(case.get("description", ""))

                        st.write(
                            f"**Current status:** {case.get('status', 'open')}"
                        )

                        with st.form(f"update_case_{case['id']}"):
                            updated_title = st.text_input(
                                "Case title",
                                value=case.get("title", ""),
                                key=f"title_{case['id']}",
                            )

                            updated_description = st.text_area(
                                "Description",
                                value=case.get("description", ""),
                                key=f"description_{case['id']}",
                            )

                            status_options = [
                                "open",
                                "in_progress",
                                "closed",
                            ]

                            current_status = case.get("status", "open")

                            status_index = (
                                status_options.index(current_status)
                                if current_status in status_options
                                else 0
                            )

                            updated_status = st.selectbox(
                                "Case status",
                                status_options,
                                index=status_index,
                                key=f"status_{case['id']}",
                            )

                            update_submitted = st.form_submit_button(
                                "Update Case"
                            )

                        if update_submitted:
                            if not updated_title.strip():
                                st.error("Case title cannot be empty.")

                            elif not updated_description.strip():
                                st.error("Description cannot be empty.")

                            else:
                                try:
                                    update_case(
                                        case["id"],
                                        user["id"],
                                        updated_title,
                                        updated_description,
                                        updated_status,
                                    )

                                    st.success("Case updated successfully.")
                                    st.rerun()

                                except Exception as error:
                                    st.error(
                                        f"Unable to update case: {error}"
                                    )

        except Exception as error:
            st.error(f"Unable to retrieve cases: {error}")


# ---------------------------------------------------------
# DASHBOARD STATISTICS
# ---------------------------------------------------------

def get_dashboard_statistics(user_id):
    supabase = get_supabase_client()

    cases_response = (
        supabase.table("cases")
        .select("id", count="exact")
        .eq("user_id", user_id)
        .execute()
    )

    evidence_response = (
        supabase.table("evidence")
        .select("id", count="exact")
        .eq("user_id", user_id)
        .execute()
    )

    timeline_response = (
        supabase.table("timeline_events")
        .select("id", count="exact")
        .eq("user_id", user_id)
        .execute()
    )

    return {
        "cases": cases_response.count or 0,
        "evidence": evidence_response.count or 0,
        "events": timeline_response.count or 0,
    }


# ---------------------------------------------------------
# DASHBOARD
# ---------------------------------------------------------

def show_dashboard(user):
    profile = get_user_profile(user)

    full_name = (
        profile.get("full_name")
        or user.get("email")
        or "User"
    )

    st.title("Dashboard")
    st.subheader(f"Welcome, {full_name}")

    st.write(
        "Manage cyber incident records, preserve digital evidence "
        "and prepare structured documentation."
    )

    try:
        stats = get_dashboard_statistics(user["id"])

        col1, col2, col3 = st.columns(3)

        with col1:
            st.metric("Incident Cases", stats["cases"])

        with col2:
            st.metric("Evidence Files", stats["evidence"])

        with col3:
            st.metric("Timeline Events", stats["events"])

    except Exception as error:
        st.warning(f"Dashboard statistics unavailable: {error}")

    st.divider()

    st.subheader("Application Modules")
    st.caption("Select a module to open its workspace.")

    col1, col2 = st.columns(2, gap="large")

    with col1:
        with st.container(border=True):
            st.markdown("### 📁 Case Management")
            st.write(
                "Create cyber incident cases, review incident details "
                "and manage case status."
            )
            st.button(
                "Open Case Management",
                key="dashboard_case_button",
                type="primary",
                use_container_width=True,
                on_click=navigate_to,
                args=("Case Management",),
            )

    with col2:
        with st.container(border=True):
            st.markdown("### 🔐 Evidence Vault")
            st.write(
                "Register digital evidence, record SHA-256 baselines "
                "and retrieve stored evidence files."
            )
            st.button(
                "Open Evidence Vault",
                key="dashboard_evidence_button",
                type="primary",
                use_container_width=True,
                on_click=navigate_to,
                args=("Evidence Vault",),
            )

    col3, col4 = st.columns(2, gap="large")

    with col3:
        with st.container(border=True):
            st.markdown("### 🕒 Incident Timeline")
            st.write(
                "Record incident events and organize them "
                "chronologically for each case."
            )
            st.button(
                "Open Incident Timeline",
                key="dashboard_timeline_button",
                type="primary",
                use_container_width=True,
                on_click=navigate_to,
                args=("Incident Timeline",),
            )

    with col4:
        with st.container(border=True):
            st.markdown("### 🛡️ Integrity Verification")
            st.write(
                "Compare stored evidence files with their registered "
                "SHA-256 integrity baselines."
            )
            st.button(
                "Open Integrity Verification",
                key="dashboard_integrity_button",
                type="primary",
                use_container_width=True,
                on_click=navigate_to,
                args=("Integrity Verification",),
            )

    col5, col6 = st.columns(2, gap="large")

    with col5:
        with st.container(border=True):
            st.markdown("### ⚖️ Pakistani Legal Assistant")
            st.write(
                "Explore Pakistani cyber laws and receive "
                "source-grounded legal information."
            )
            st.button(
                "Open Pakistani Legal Assistant",
                key="dashboard_legal_button",
                use_container_width=True,
                on_click=navigate_to,
                args=("Pakistani Legal Assistant",),
            )

    with col6:
        with st.container(border=True):
            st.markdown("### 📄 Documentation Report")
            st.write(
                "Prepare structured incident and digital evidence "
                "documentation reports."
            )
            st.button(
                "Open Documentation Report",
                key="dashboard_report_button",
                use_container_width=True,
                on_click=navigate_to,
                args=("Documentation Report",),
            )


# ---------------------------------------------------------
# PAKISTANI LEGAL ASSISTANT
# ---------------------------------------------------------

def show_legal_assistant(user):
    st.title("⚖️ Pakistani Legal Assistant")

    st.caption(
        "AI-assisted legal information retrieval for Pakistani cybercrime legislation."
    )

    st.info(
        "This assistant is designed to retrieve relevant legal passages "
        "and explain them in plain language. Its answers must be based "
        "on the available legal knowledge base."
    )

    try:
        from legal_assistant import render_legal_assistant

        render_legal_assistant(
            current_user=user,
            is_authenticated=True,
        )

    except ModuleNotFoundError as error:
        st.error(
            "The Legal Assistant module or one of its required dependencies "
            "could not be loaded."
        )

        st.caption(f"Missing module: {error.name}")

        st.warning(
            "The other EvidenceShield PK modules remain available. "
            "The Legal Assistant will become available after its required "
            "files and dependencies are added."
        )

    except Exception as error:
        st.error(
            "The Legal Assistant could not be initialized."
        )

        st.caption(
            "Please check the Legal Assistant configuration and application logs."
        )

        with st.expander("Technical error details"):
            st.code(str(error))


# ---------------------------------------------------------
# DOCUMENTATION REPORT PLACEHOLDER
# ---------------------------------------------------------

def show_documentation_report():
    st.title("📄 Documentation Report")

    st.info(
        "This module is part of the EvidenceShield PK application "
        "and its functionality is under development."
    )

    st.write(
        "Prepare an organized report using incident, evidence "
        "and timeline information."
    )

    st.subheader("Planned functionality")

    planned_features = [
        "Select an incident case.",
        "Include incident details and timeline events.",
        "Include registered evidence metadata and hash values.",
        "Generate a structured PDF report.",
        "Include the EvidenceShield PK limitations disclaimer.",
    ]

    for feature in planned_features:
        st.markdown(f"- {feature}")

    st.warning(
        "This workspace is a navigation placeholder. "
        "The functions listed above are not yet available."
    )

    st.button(
        "Return to Dashboard",
        type="primary",
        on_click=navigate_to,
        args=("Dashboard",),
    )


# ---------------------------------------------------------
# APPLICATION NAVIGATION
# ---------------------------------------------------------

def show_application(user):
    profile = get_user_profile(user)

    if st.session_state.get("navigation_page") not in MODULES:
        st.session_state["navigation_page"] = "Dashboard"

    if st.session_state.get("main_navigation") not in MODULES:
        st.session_state["main_navigation"] = (
            st.session_state["navigation_page"]
        )

    with st.sidebar:
        st.title("🛡️ EvidenceShield PK")

        st.caption(
            profile.get("full_name")
            or user.get("email", "")
        )

        st.divider()

        selected_page = st.radio(
            "Navigation",
            MODULES,
            key="main_navigation",
        )

        st.session_state["navigation_page"] = selected_page

        st.divider()

        if st.button("Logout", use_container_width=True):
            try:
                logout_user()
            finally:
                st.session_state.pop("navigation_page", None)
                st.session_state.pop("main_navigation", None)
                st.rerun()

    if selected_page == "Dashboard":
        show_dashboard(user)

    elif selected_page == "Case Management":
        show_case_management(user)

    elif selected_page == "Evidence Vault":
        show_evidence_vault(user)

    elif selected_page == "Incident Timeline":
        show_incident_timeline(user)

    elif selected_page == "Integrity Verification":
        show_integrity_verification(user)

    elif selected_page == "Pakistani Legal Assistant":
        show_legal_assistant(user)

    elif selected_page == "Documentation Report":
        show_documentation_report()


# ---------------------------------------------------------
# MAIN
# ---------------------------------------------------------

def main():
    user = get_current_user()

    if user:
        show_application(user)
    else:
        show_authentication()


if __name__ == "__main__":
    main()
