
import streamlit as st
import uuid
from datetime import datetime, date, time
from zoneinfo import ZoneInfo

from auth import (
    register_user,
    login_user,
    logout_user,
    get_current_user,
)

from config import get_supabase_client


# --------------------------------------------------
# PAGE CONFIGURATION
# --------------------------------------------------

st.set_page_config(
    page_title="EvidenceShield PK",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)

PAKISTAN_TZ = ZoneInfo("Asia/Karachi")


# --------------------------------------------------
# STYLING
# --------------------------------------------------

st.markdown("""
<style>
.stApp {
    background-color: #F4F7FB;
    color: #1E293B;
}
[data-testid="stMain"] {
    background-color: #F4F7FB;
}
.main .block-container {
    padding-top: 2rem;
    padding-bottom: 3rem;
    max-width: 1200px;
}
h1, h2, h3, h4, h5 {
    color: #12345A !important;
    font-weight: 700 !important;
}
p, li, label,
[data-testid="stWidgetLabel"] {
    color: #334155 !important;
}
[data-testid="stSidebar"] {
    background-color: #FFFFFF !important;
    border-right: 1px solid #E2E8F0;
}
[data-testid="stSidebar"] * {
    color: #1E293B !important;
}
[data-testid="stSidebar"] h1,
[data-testid="stSidebar"] h2,
[data-testid="stSidebar"] h3 {
    color: #12345A !important;
}
[data-testid="stVerticalBlockBorderWrapper"] {
    background-color: #FFFFFF !important;
    border: 1px solid #DCE5F0 !important;
    border-radius: 12px !important;
}
.stTextInput input,
.stTextArea textarea {
    background-color: #FFFFFF !important;
    color: #1E293B !important;
    border: 1px solid #CBD5E1 !important;
    border-radius: 7px !important;
}
.stButton button,
.stFormSubmitButton button {
    background-color: #155EEF !important;
    color: #FFFFFF !important;
    border: none !important;
    border-radius: 8px !important;
    font-weight: 600 !important;
}
.stButton button p,
.stFormSubmitButton button p {
    color: #FFFFFF !important;
}
.stButton button:hover,
.stFormSubmitButton button:hover {
    background-color: #1047B8 !important;
}
.stTabs [data-baseweb="tab-list"] {
    background-color: #EAF0F8;
    border-radius: 8px;
    gap: 8px;
}
.stTabs [data-baseweb="tab"] {
    color: #334155 !important;
}
.stTabs [aria-selected="true"] {
    color: #155EEF !important;
}
.stAlert {
    background-color: #FFFFFF !important;
}
hr {
    border-color: #DCE5F0 !important;
}
a {
    color: #155EEF !important;
}
</style>
""", unsafe_allow_html=True)


# --------------------------------------------------
# HEADER
# --------------------------------------------------

def show_header():

    with st.container(border=True):
        st.title("🛡️ EvidenceShield PK")
        st.markdown("**Preserve. Verify. Document.**")
        st.write(
            "A digital evidence preservation and cybercrime "
            "documentation platform for Pakistan."
        )


# --------------------------------------------------
# AUTHENTICATION
# --------------------------------------------------

def show_authentication():

    # Use a new generation of widget keys after successful registration.
    generation = st.session_state.get(
        "registration_generation", 0
    )

    show_header()

    st.subheader("Welcome to EvidenceShield PK")

    st.write(
        "Create an account or log in to access your "
        "digital incident documentation dashboard."
    )

    if "registration_message" in st.session_state:
        st.success(
            st.session_state.pop("registration_message")
        )

    login_tab, register_tab = st.tabs(
        ["Login", "Create Account"]
    )

    with login_tab:

        st.subheader("Login to your account")

        with st.form("login_form"):

            email = st.text_input(
                "Email address",
                placeholder="Enter your email",
                key="login_email"
            )

            password = st.text_input(
                "Password",
                type="password",
                placeholder="Enter your password",
                key="login_password"
            )

            login_button = st.form_submit_button(
                "Login",
                use_container_width=True
            )

        if login_button:

            if not email.strip() or not password:
                st.warning(
                    "Please enter both email and password."
                )

            else:
                try:

                    response = login_user(
                        email.strip(),
                        password
                    )

                    if response.user and response.session:
                        st.success("Login successful!")
                        st.rerun()

                    else:
                        st.error(
                            "Login could not be completed. "
                            "Please check your credentials."
                        )

                except Exception as error:
                    st.error(
                        f"Login failed: {str(error)}"
                    )

    with register_tab:

        st.subheader("Create a new account")

        with st.form(
            f"registration_form_{generation}"
        ):

            full_name = st.text_input(
                "Full Name :red[*]",
                placeholder="Enter your full name",
                key=f"reg_full_name_{generation}"
            )

            email = st.text_input(
                "Email Address :red[*]",
                placeholder="Enter your email",
                key=f"reg_email_{generation}"
            )

            password = st.text_input(
                "Create Password :red[*]",
                type="password",
                placeholder="Minimum 8 characters",
                key=f"reg_password_{generation}"
            )

            confirm_password = st.text_input(
                "Confirm Password :red[*]",
                type="password",
                placeholder="Re-enter your password",
                key=f"reg_confirm_password_{generation}"
            )

            st.caption(":red[*] Required field")

            register_button = st.form_submit_button(
                "Create Account",
                use_container_width=True
            )

        if register_button:

            if not full_name.strip():
                st.warning("Please enter your full name.")

            elif not email.strip():
                st.warning("Please enter your email address.")

            elif len(password) < 8:
                st.warning(
                    "Password must contain at least 8 characters."
                )

            elif password != confirm_password:
                st.warning("Passwords do not match.")

            else:

                try:

                    response = register_user(
                        email.strip(),
                        password,
                        full_name.strip()
                    )

                    if response.user and response.session:

                        st.session_state["user"] = {
                            "id": str(response.user.id),
                            "email": response.user.email,
                        }

                        st.session_state[
                            "registration_generation"
                        ] = generation + 1

                        st.rerun()

                    elif response.user:

                        st.session_state[
                            "registration_generation"
                        ] = generation + 1

                        st.session_state[
                            "registration_message"
                        ] = (
                            "Registration successful! Please check "
                            "your email and verify your account "
                            "before logging in."
                        )

                        st.rerun()

                    else:
                        st.error(
                            "Registration could not be completed."
                        )

                except Exception as error:

                    # Display the actual Supabase error.
                    st.error(
                        f"Registration failed: {str(error)}"
                    )


# --------------------------------------------------
# USER PROFILE
# --------------------------------------------------

def get_user_profile(user):

    full_name = user.get("email", "User")

    try:

        supabase = get_supabase_client()

        profile = (
            supabase.table("profiles")
            .select("full_name, email")
            .eq("id", user["id"])
            .maybe_single()
            .execute()
        )

        if profile.data:

            saved_name = profile.data.get("full_name")

            if saved_name and saved_name.strip():
                full_name = saved_name.strip()

    except Exception:
        pass

    return full_name


# --------------------------------------------------
# DASHBOARD CARDS
# --------------------------------------------------

def show_feature_card(icon, title, description, status):

    with st.container(border=True):
        st.subheader(f"{icon} {title}")
        st.write(description)
        st.caption(status)


# --------------------------------------------------
# DASHBOARD
# --------------------------------------------------

def show_dashboard(user):

    full_name = get_user_profile(user)

    st.title("Dashboard")

    st.write(
        f"Welcome, **{full_name}**. "
        "This is your digital incident and evidence "
        "documentation workspace."
    )

    st.subheader("Platform Modules")

    col1, col2, col3 = st.columns(3)

    with col1:
        show_feature_card(
            "📁",
            "Case Management",
            "Create and manage cybercrime incident records.",
            "Available"
        )

    with col2:
        show_feature_card(
            "🔐",
            "Evidence Vault",
            "Store and organize digital evidence files.",
            "Under development"
        )

    with col3:
        show_feature_card(
            "🕒",
            "Incident Timeline",
            "Document incident events chronologically.",
            "Under development"
        )

    col4, col5, col6 = st.columns(3)

    with col4:
        show_feature_card(
            "🔎",
            "Integrity Verification",
            "Use SHA-256 hashing to compare registered evidence.",
            "Under development"
        )

    with col5:
        show_feature_card(
            "⚖️",
            "Pakistani Legal Assistant",
            "Understand Pakistani cybercrime law using verified legal documents.",
            "Under development"
        )

    with col6:
        show_feature_card(
            "📄",
            "Documentation Reports",
            "Prepare structured incident and evidence reports.",
            "Under development"
        )

    st.subheader("Important Notice")

    with st.container(border=True):

        st.markdown("**Legal and Forensic Disclaimer**")

        st.write(
            "This document is an incident and digital evidence "
            "organization report generated by EvidenceShield PK. "
            "It is not an official forensic examination, "
            "law-enforcement finding, legal opinion or guarantee "
            "of evidentiary admissibility."
        )

        st.write(
            "File-integrity verification reflects comparison with "
            "the hash recorded when the file was initially registered "
            "and does not establish authenticity before registration."
        )

    st.divider()

    st.caption(
        "EvidenceShield PK | Preserve. Verify. Document."
    )

    st.caption(
        "Built for responsible digital evidence documentation."
    )


# --------------------------------------------------
# CASE REFERENCE
# --------------------------------------------------

def generate_case_reference():

    year = datetime.now(PAKISTAN_TZ).year

    unique_part = uuid.uuid4().hex[:6].upper()

    return f"ESPK-{year}-{unique_part}"


# --------------------------------------------------
# CREATE CASE
# --------------------------------------------------

def create_case(user):

    # A new generation produces completely fresh widgets
    # after a successful case submission.
    generation = st.session_state.get(
        "case_form_generation", 0
    )

    st.subheader("Create New Incident Case")

    st.write(
        "Enter the basic information about the cybercrime incident. "
        "You can update the case details later."
    )

    case_reference = generate_case_reference()

    st.caption(
        f"Generated Case Reference: **{case_reference}**"
    )

    with st.form(
        f"create_case_form_{generation}"
    ):

        title = st.text_input(
            "Case Title :red[*]",
            placeholder="Example: Social media account impersonation",
            key=f"case_title_{generation}"
        )

        incident_type = st.selectbox(
            "Incident Type :red[*]",
            [
                "Online Fraud / Financial Scam",
                "Cyber Harassment",
                "Blackmail / Threats",
                "Identity Theft / Impersonation",
                "Unauthorized Account Access",
                "Data Theft / Privacy Breach",
                "Phishing",
                "Other"
            ],
            key=f"case_type_{generation}"
        )

        description = st.text_area(
            "Incident Description :red[*]",
            placeholder="Describe what happened...",
            height=130,
            key=f"case_description_{generation}"
        )

        platform = st.text_input(
            "Platform / Website (Optional)",
            placeholder="Example: Facebook, WhatsApp, Website",
            key=f"case_platform_{generation}"
        )

        st.write("**Incident Date and Time**")

        date_col, time_col = st.columns(2)

        with date_col:

            incident_date = st.date_input(
                "Incident Date :red[*]",
                value=date.today(),
                key=f"case_date_{generation}"
            )

        with time_col:

            incident_time = st.time_input(
                "Incident Time :red[*]",
                value=time(12, 0),
                key=f"case_time_{generation}"
            )

        st.caption(":red[*] Required field")

        submit_case = st.form_submit_button(
            "Create Case",
            use_container_width=True
        )

    if submit_case:

        if not title.strip():

            st.warning("Please enter a case title.")

        elif not description.strip():

            st.warning(
                "Please provide a brief incident description."
            )

        else:

            try:

                incident_datetime = datetime.combine(
                    incident_date,
                    incident_time,
                    tzinfo=PAKISTAN_TZ
                ).isoformat()

                payload = {
                    "user_id": user["id"],
                    "case_reference": case_reference,
                    "title": title.strip(),
                    "incident_type": incident_type,
                    "description": description.strip(),
                    "incident_datetime": incident_datetime,
                    "platform": platform.strip() or None,
                    "status": "open"
                }

                supabase = get_supabase_client()

                supabase.table("cases").insert(
                    payload
                ).execute()

                # Increment generation to create a new empty form.
                st.session_state[
                    "case_form_generation"
                ] = generation + 1

                st.session_state["case_message"] = (
                    f"Case {case_reference} created successfully."
                )

                st.rerun()

            except Exception as error:

                st.error(
                    f"Case creation failed: {str(error)}"
                )


# --------------------------------------------------
# RETRIEVE USER CASES
# --------------------------------------------------

def get_user_cases(user):

    try:

        supabase = get_supabase_client()

        response = (
            supabase.table("cases")
            .select(
                "id, case_reference, title, incident_type, "
                "incident_datetime, status, created_at"
            )
            .eq("user_id", user["id"])
            .order("created_at", desc=True)
            .execute()
        )

        return response.data or []

    except Exception as error:

        st.error(
            f"Unable to retrieve cases: {str(error)}"
        )

        return []


# --------------------------------------------------
# DISPLAY CASE LIST
# --------------------------------------------------

def show_case_list(cases):

    st.subheader("Saved Incident Cases")

    if not cases:

        st.info(
            "No cases have been registered yet. "
            "Use Create New Case to add your first incident."
        )

        return

    case_table = []

    for case in cases:

        case_table.append({
            "Case Reference": case["case_reference"],
            "Title": case["title"],
            "Incident Type": case["incident_type"],
            "Status": case["status"].replace("_", " ").title(),
            "Incident Date": case["incident_datetime"]
        })

    st.dataframe(
        case_table,
        use_container_width=True,
        hide_index=True
    )


# --------------------------------------------------
# RETRIEVE INDIVIDUAL CASE
# --------------------------------------------------

def get_case_details(user, case_id):

    try:

        supabase = get_supabase_client()

        response = (
            supabase.table("cases")
            .select("*")
            .eq("id", case_id)
            .eq("user_id", user["id"])
            .maybe_single()
            .execute()
        )

        return response.data

    except Exception as error:

        st.error(
            f"Unable to retrieve the selected case: {str(error)}"
        )

        return None


# --------------------------------------------------
# UPDATE INDIVIDUAL CASE
# --------------------------------------------------

def show_case_details(user, case):

    st.subheader("Case Details")

    st.write(
        f"**Case Reference:** {case['case_reference']}"
    )

    st.write(
        f"**Created:** {case.get('created_at', 'Not available')}"
    )

    st.divider()

    st.subheader("Update Case Information")

    current_datetime = datetime.fromisoformat(
        case["incident_datetime"].replace("Z", "+00:00")
    )

    if current_datetime.tzinfo is not None:

        current_datetime = current_datetime.astimezone(
            PAKISTAN_TZ
        )

    current_date = current_datetime.date()

    current_time = current_datetime.time().replace(
        tzinfo=None
    )

    incident_types = [
        "Online Fraud / Financial Scam",
        "Cyber Harassment",
        "Blackmail / Threats",
        "Identity Theft / Impersonation",
        "Unauthorized Account Access",
        "Data Theft / Privacy Breach",
        "Phishing",
        "Other"
    ]

    if case["incident_type"] in incident_types:
        selected_type = case["incident_type"]
    else:
        selected_type = "Other"

    statuses = [
        "open",
        "in_progress",
        "closed"
    ]

    with st.form("update_case_form"):

        title = st.text_input(
            "Case Title :red[*]",
            value=case["title"]
        )

        incident_type = st.selectbox(
            "Incident Type :red[*]",
            incident_types,
            index=incident_types.index(selected_type)
        )

        description = st.text_area(
            "Incident Description :red[*]",
            value=case["description"] or "",
            height=130
        )

        platform = st.text_input(
            "Platform / Website (Optional)",
            value=case.get("platform") or ""
        )

        st.write("**Incident Date and Time**")

        date_col, time_col = st.columns(2)

        with date_col:

            incident_date = st.date_input(
                "Incident Date :red[*]",
                value=current_date
            )

        with time_col:

            incident_time = st.time_input(
                "Incident Time :red[*]",
                value=current_time
            )

        status = st.selectbox(
            "Case Status :red[*]",
            statuses,
            index=statuses.index(case["status"])
        )

        st.caption(":red[*] Required field")

        update_button = st.form_submit_button(
            "Save Changes",
            use_container_width=True
        )

    if update_button:

        if not title.strip():

            st.warning("Case title cannot be empty.")

        elif not description.strip():

            st.warning(
                "Incident description cannot be empty."
            )

        else:

            try:

                incident_datetime = datetime.combine(
                    incident_date,
                    incident_time,
                    tzinfo=PAKISTAN_TZ
                ).isoformat()

                updated_data = {
                    "title": title.strip(),
                    "incident_type": incident_type,
                    "description": description.strip(),
                    "platform": platform.strip() or None,
                    "incident_datetime": incident_datetime,
                    "status": status,
                    "updated_at": datetime.now(
                        PAKISTAN_TZ
                    ).isoformat()
                }

                supabase = get_supabase_client()

                (
                    supabase.table("cases")
                    .update(updated_data)
                    .eq("id", case["id"])
                    .eq("user_id", user["id"])
                    .execute()
                )

                st.session_state["case_message"] = (
                    f"Case {case['case_reference']} updated successfully."
                )

                st.rerun()

            except Exception as error:

                st.error(
                    f"Case update failed: {str(error)}"
                )


# --------------------------------------------------
# CASE MANAGEMENT PAGE
# --------------------------------------------------

def show_case_management(user):

    st.title("📁 Case Management")

    st.write(
        "Create, organize and manage your cybercrime incident records."
    )

    if "case_message" in st.session_state:

        st.success(
            st.session_state.pop("case_message")
        )

    create_tab, view_tab = st.tabs(
        ["Create New Case", "View Existing Cases"]
    )

    with create_tab:

        create_case(user)

    with view_tab:

        cases = get_user_cases(user)

        show_case_list(cases)

        if cases:

            st.divider()

            st.subheader("Open an Individual Case")

            case_options = {
                (
                    f"{case['case_reference']} — {case['title']}"
                ): case["id"]
                for case in cases
            }

            selected_label = st.selectbox(
                "Select a case",
                options=list(case_options.keys())
            )

            selected_id = case_options[selected_label]

            selected_case = get_case_details(
                user,
                selected_id
            )

            if selected_case:

                show_case_details(
                    user,
                    selected_case
                )


# --------------------------------------------------
# MAIN APPLICATION NAVIGATION
# --------------------------------------------------

def show_application(user):

    full_name = get_user_profile(user)

    with st.sidebar:

        st.title("🛡️ EvidenceShield PK")

        st.divider()

        st.subheader("Account")

        st.markdown(f"**{full_name}**")

        st.caption(user.get("email", ""))

        st.divider()

        st.subheader("Navigation")

        selected_page = st.radio(
            "Select a section",
            [
                "Dashboard",
                "Case Management"
            ],
            label_visibility="collapsed"
        )

        st.divider()

        if st.button(
            "Logout",
            use_container_width=True
        ):

            try:

                logout_user()
                st.rerun()

            except Exception:

                st.error("Logout failed. Please try again.")

    show_header()

    if selected_page == "Dashboard":

        show_dashboard(user)

    elif selected_page == "Case Management":

        show_case_management(user)


# --------------------------------------------------
# APPLICATION ENTRY POINT
# --------------------------------------------------

def main():

    user = get_current_user()

    if user:

        show_application(user)

    else:

        show_authentication()


if __name__ == "__main__":
    main()
