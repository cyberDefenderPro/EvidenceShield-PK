
import streamlit as st

from auth import (
    register_user,
    login_user,
    logout_user,
    get_current_user,
)

from config import get_supabase_client


# =========================================================
# PAGE CONFIGURATION
# =========================================================

st.set_page_config(
    page_title="EvidenceShield PK",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)


# =========================================================
# PROFESSIONAL LIGHT THEME
# =========================================================

st.markdown("""
<style>

/* Main background */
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

/* Headings */
h1, h2, h3, h4, h5 {
    color: #12345A !important;
    font-weight: 700 !important;
}

/* General text */
p, li, label,
.stMarkdown,
[data-testid="stWidgetLabel"] {
    color: #334155 !important;
}

/* Sidebar */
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

/* Cards */
[data-testid="stVerticalBlockBorderWrapper"] {
    background-color: #FFFFFF !important;
    border: 1px solid #DCE5F0 !important;
    border-radius: 12px !important;
}

/* Inputs */
.stTextInput input,
.stTextArea textarea {
    background-color: #FFFFFF !important;
    color: #1E293B !important;
    border: 1px solid #CBD5E1 !important;
    border-radius: 7px !important;
}

.stTextInput input::placeholder,
.stTextArea textarea::placeholder {
    color: #94A3B8 !important;
}

/* Select boxes */
.stSelectbox div[data-baseweb="select"] {
    background-color: #FFFFFF !important;
    color: #1E293B !important;
}

/* Buttons */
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

/* Tabs */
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

/* Alerts */
[data-testid="stAlert"] {
    background-color: #FFFFFF !important;
}

/* Dividers */
hr {
    border-color: #DCE5F0 !important;
}

/* Links */
a {
    color: #155EEF !important;
}

/* Hero section */
.hero {
    background: linear-gradient(120deg, #12345A, #155EEF);
    padding: 28px;
    border-radius: 14px;
    margin-bottom: 25px;
}

.hero h1 {
    color: #FFFFFF !important;
    margin-bottom: 8px;
    font-size: 32px !important;
}

.hero .tagline {
    color: #FFFFFF !important;
    font-size: 19px;
    font-weight: 700;
}

.hero .description {
    color: #EAF2FF !important;
    font-size: 15px;
}

/* Feature card descriptions */
.feature-description {
    color: #475569 !important;
    font-size: 14px;
}

/* Footer */
.footer {
    text-align: center;
    color: #64748B !important;
    font-size: 13px;
    padding: 20px 0;
}

/* Disclaimer */
.disclaimer-box {
    background-color: #FFF7E6;
    border: 1px solid #F3D49B;
    border-radius: 9px;
    padding: 18px;
    color: #754C00;
}

.disclaimer-box p {
    color: #754C00 !important;
    font-size: 13px;
}

/* Account name */
.account-name {
    color: #12345A !important;
    font-weight: 700;
    font-size: 16px;
}

</style>
""", unsafe_allow_html=True)


# =========================================================
# APPLICATION HEADER
# =========================================================

def show_header():

    st.markdown("""
    <div class="hero">

        <h1>🛡️ EvidenceShield PK</h1>

        <div class="tagline">
            Preserve. Verify. Document.
        </div>

        <div class="description">
            A digital evidence preservation and cybercrime
            documentation platform for Pakistan.
        </div>

    </div>
    """, unsafe_allow_html=True)


# =========================================================
# AUTHENTICATION SCREEN
# =========================================================

def show_authentication():

    show_header()

    st.markdown("## Welcome to EvidenceShield PK")

    st.write(
        "Create an account or log in to access your "
        "digital incident documentation dashboard."
    )

    login_tab, register_tab = st.tabs(
        ["Login", "Create Account"]
    )

    # -----------------------------------------------------
    # LOGIN
    # -----------------------------------------------------

    with login_tab:

        st.subheader("Login to your account")

        with st.form("login_form"):

            email = st.text_input(
                "Email address",
                placeholder="Enter your email"
            )

            password = st.text_input(
                "Password",
                type="password",
                placeholder="Enter your password"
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

                except Exception:

                    st.error(
                        "Login failed. Check your credentials "
                        "and account verification status."
                    )

    # -----------------------------------------------------
    # REGISTRATION
    # -----------------------------------------------------

    with register_tab:

        st.subheader("Create a new account")

        with st.form("registration_form"):

            full_name = st.text_input(
                "Full name",
                placeholder="Enter your full name"
            )

            email = st.text_input(
                "Email address",
                placeholder="Enter your email"
            )

            password = st.text_input(
                "Create password",
                type="password",
                placeholder="Minimum 8 characters"
            )

            confirm_password = st.text_input(
                "Confirm password",
                type="password",
                placeholder="Re-enter your password"
            )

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
                            "email": response.user.email
                        }

                        st.success(
                            "Account created successfully!"
                        )

                        st.rerun()

                    elif response.user:

                        st.success(
                            "Registration successful! "
                            "Please check your email and verify "
                            "your account before logging in."
                        )

                    else:

                        st.error(
                            "Registration could not be completed."
                        )

                except Exception:

                    st.error(
                        "Registration failed. The email may "
                        "already be registered, or the password "
                        "may not meet authentication requirements."
                    )


# =========================================================
# RETRIEVE USER PROFILE FROM SUPABASE
# =========================================================

def get_user_profile(user):

    full_name = user.get("email", "User")

    try:

        supabase = get_supabase_client()

        profile = (
            supabase.table("profiles")
            .select("full_name")
            .eq("id", user["id"])
            .maybe_single()
            .execute()
        )

        if profile.data:

            saved_name = profile.data.get("full_name")

            if saved_name and saved_name.strip():

                full_name = saved_name.strip()

    except Exception:

        # Keep the dashboard accessible if profile retrieval fails.
        pass

    return full_name


# =========================================================
# FEATURE CARDS
# =========================================================

def show_feature_card(icon, title, description, status):

    with st.container(border=True):

        st.markdown(f"### {icon} {title}")

        st.write(description)

        st.caption(status)


# =========================================================
# DASHBOARD
# =========================================================

def show_dashboard(user):

    full_name = get_user_profile(user)

    # -----------------------------------------------------
    # SIDEBAR
    # -----------------------------------------------------

    with st.sidebar:

        st.markdown("## 🛡️ EvidenceShield PK")

        st.divider()

        st.markdown("### Account")

        st.markdown(
            f'<div class="account-name">{full_name}</div>',
            unsafe_allow_html=True
        )

        st.caption(user.get("email", ""))

        st.divider()

        st.markdown("### Navigation")

        st.write("🏠 Dashboard")
        st.write("📁 Case Management")
        st.write("🔐 Evidence Vault")
        st.write("🕒 Incident Timeline")
        st.write("🔎 Integrity Verification")
        st.write("⚖️ Pakistani Legal Assistant")
        st.write("📄 Documentation Reports")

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

    # -----------------------------------------------------
    # MAIN DASHBOARD
    # -----------------------------------------------------

    show_header()

    st.markdown("## Dashboard")

    st.write(
        f"Welcome, **{full_name}**. "
        "This is your digital incident and evidence "
        "documentation workspace."
    )

    st.info(
        "Your account is connected. The dashboard currently "
        "provides the application interface and authentication. "
        "Evidence management, case records, AI assistance and "
        "report generation are still under development."
    )

    # -----------------------------------------------------
    # PLATFORM MODULES
    # -----------------------------------------------------

    st.markdown("### Platform Modules")

    col1, col2, col3 = st.columns(3)

    with col1:

        show_feature_card(
            "📁",
            "Case Management",
            "Organize cybercrime incidents and maintain "
            "case-related information.",
            "Planned module"
        )

    with col2:

        show_feature_card(
            "🔐",
            "Evidence Vault",
            "Store and organize digital evidence files "
            "using private storage.",
            "Planned module"
        )

    with col3:

        show_feature_card(
            "🕒",
            "Incident Timeline",
            "Document incident events and organize "
            "them chronologically.",
            "Planned module"
        )

    col4, col5, col6 = st.columns(3)

    with col4:

        show_feature_card(
            "🔎",
            "Integrity Verification",
            "Use SHA-256 hashing to compare registered "
            "evidence against its recorded baseline.",
            "Planned module"
        )

    with col5:

        show_feature_card(
            "⚖️",
            "Pakistani Legal Assistant",
            "Understand relevant Pakistani cybercrime "
            "law through a verified legal-document knowledge base.",
            "Planned module"
        )

    with col6:

        show_feature_card(
            "📄",
            "Documentation Reports",
            "Prepare structured digital incident and "
            "evidence documentation reports.",
            "Planned module"
        )

    # -----------------------------------------------------
    # LEGAL AND FORENSIC DISCLAIMER
    # -----------------------------------------------------

    st.markdown("### Important Notice")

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
            "File-integrity verification reflects comparison "
            "with the hash recorded when the file was initially "
            "registered and does not establish authenticity "
            "before registration."
        )

    # -----------------------------------------------------
    # FOOTER
    # -----------------------------------------------------

    st.divider()

    st.markdown(
        "<div class='footer'>"
        "EvidenceShield PK | Preserve. Verify. Document."
        "<br>"
        "Built for responsible digital evidence documentation."
        "</div>",
        unsafe_allow_html=True
    )


# =========================================================
# APPLICATION ENTRY POINT
# =========================================================

def main():

    user = get_current_user()

    if user:

        show_dashboard(user)

    else:

        show_authentication()


if __name__ == "__main__":

    main()
