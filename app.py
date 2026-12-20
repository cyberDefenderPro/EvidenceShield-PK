
import streamlit as st

from auth import (
    register_user,
    login_user,
    logout_user,
    get_current_user,
)
from config import get_supabase_client
from evidence_vault import show_evidence_vault


st.set_page_config(
    page_title="EvidenceShield PK",
    page_icon="🛡️",
    layout="wide",
)


# ---------------------------------------------------------
# NAVIGATION
# ---------------------------------------------------------

def navigate_to(page):
    st.session_state["navigation_page"] = page


def show_branding():
    st.title("🛡️ EvidenceShield PK")
    st.caption("Preserve. Verify. Document.")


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
                    st.success("Login successful.")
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
                        "Registration request completed. "
                        "You can now log in."
                    )

                except Exception as error:
                    st.error(f"Registration failed: {error}")


# ---------------------------------------------------------
# USER PROFILE
# ---------------------------------------------------------

def get_user_profile(user):
    """Retrieve the logged-in user's profile."""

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
    """Create a case for the logged-in user."""

    supabase = get_supabase_client()

    import uuid

    case_reference = (
        "ESPK-" + uuid.uuid4().hex[:8].upper()
    )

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
    """Get all cases belonging to the logged-in user."""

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
    """Update a case owned by the logged-in user."""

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
    """Display case creation, listing and updating."""

    st.title("Case Management")
    st.caption("Create and manage your cyber incident records.")

    tab_create, tab_view = st.tabs(
        ["Create New Case", "View and Manage Cases"]
    )

    with tab_create:
        st.subheader("Create a new incident case")

        with st.form("create_case_form"):
            title = st.text_input(
                "Case title",
                placeholder="Example: Suspicious social media account",
            )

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

            description = st.text_area(
                "Incident description",
                placeholder="Describe what happened.",
            )

            incident_date = st.date_input(
                "Incident date",
            )

            incident_time = st.time_input(
                "Approximate incident time",
            )

            platform = st.text_input(
                "Platform or website",
                placeholder="Example: Facebook, WhatsApp, Instagram",
            )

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
                        user_id=user["id"],
                        title=title,
                        incident_type=incident_type,
                        description=description,
                        incident_datetime=incident_datetime,
                        platform=platform,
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
                st.info(
                    "No cases found. Create your first case "
                    "using the Create New Case tab."
                )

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

                        st.write(
                            f"**Created:** "
                            f"{case.get('created_at', 'Not available')}"
                        )

                        st.write("**Current description**")
                        st.write(case.get("description", ""))

                        st.write(
                            f"**Current status:** "
                            f"{case.get('status', 'open')}"
                        )

                        with st.form(
                            f"update_case_{case['id']}"
                        ):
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
                                        case_id=case["id"],
                                        user_id=user["id"],
                                        title=updated_title,
                                        description=updated_description,
                                        status=updated_status,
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
# DASHBOARD
# ---------------------------------------------------------

def show_dashboard(user):
    """Display the main application dashboard."""

    profile = get_user_profile(user)

    full_name = (
        profile.get("full_name")
        or user.get("email")
        or "User"
    )

    st.title("Dashboard")
    st.subheader(f"Welcome, {full_name}")

    st.write(
        "EvidenceShield PK helps organize digital incident information "
        "and preserve uploaded evidence records."
    )

    try:
        cases = get_user_cases(user["id"])
        total_cases = len(cases)

        supabase = get_supabase_client()

        evidence_response = (
            supabase.table("evidence")
            .select("id", count="exact")
            .eq("user_id", user["id"])
            .execute()
        )

        total_evidence = evidence_response.count or 0

    except Exception:
        total_cases = 0
        total_evidence = 0

    col1, col2 = st.columns(2)

    with col1:
        st.metric("Total Cases", total_cases)

    with col2:
        st.metric("Registered Evidence Files", total_evidence)

    st.divider()

    st.subheader("Application Modules")

    col1, col2 = st.columns(2)

    with col1:
        st.markdown("### 📁 Case Management")
        st.write(
            "Create cyber incident cases, review case information "
            "and update case status."
        )

        if st.button(
            "Open Case Management",
            use_container_width=True,
        ):
            navigate_to("Case Management")
            st.rerun()

    with col2:
        st.markdown("### 🔐 Evidence Vault")
        st.write(
            "Register digital evidence, record SHA-256 baselines "
            "and retrieve stored evidence files."
        )

        if st.button(
            "Open Evidence Vault",
            use_container_width=True,
        ):
            navigate_to("Evidence Vault")
            st.rerun()

    st.divider()

    st.subheader("Additional Modules")

    col3, col4, col5 = st.columns(3)

    with col3:
        st.markdown("**Integrity Verification**")
        st.caption("Planned module")

    with col4:
        st.markdown("**Incident Timeline**")
        st.caption("Planned module")

    with col5:
        st.markdown("**Legal Assistant**")
        st.caption("Planned module")


# ---------------------------------------------------------
# APPLICATION NAVIGATION
# ---------------------------------------------------------

def show_application(user):

    profile = get_user_profile(user)

    with st.sidebar:
        st.title("🛡️ EvidenceShield PK")

        st.caption(
            profile.get("full_name")
            or user.get("email", "")
        )

        st.divider()

        pages = [
            "Dashboard",
            "Case Management",
            "Evidence Vault",
        ]

        current_page = st.session_state.get(
            "navigation_page",
            "Dashboard",
        )

        if current_page not in pages:
            current_page = "Dashboard"

        selected_page = st.radio(
            "Navigation",
            pages,
            index=pages.index(current_page),
            key="main_navigation",
        )

        st.session_state["navigation_page"] = selected_page

        st.divider()

        if st.button(
            "Logout",
            use_container_width=True,
        ):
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
