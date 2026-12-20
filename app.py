
import streamlit as st

from config import get_supabase_client
from auth import (
    register_user,
    login_user,
    logout_user,
    get_current_user
)


# =====================================================
# PAGE CONFIGURATION
# =====================================================

st.set_page_config(
    page_title="EvidenceShield PK",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded"
)


# =====================================================
# STYLING
# =====================================================

st.markdown("""
<style>
    .stApp {
        background-color: #0b1220;
        color: #e5eaf2;
    }

    [data-testid="stSidebar"] {
        background-color: #111c2e;
        border-right: 1px solid #26354a;
    }

    .main-title {
        font-size: 2.5rem;
        font-weight: 750;
        color: #f1f5f9;
        margin-bottom: 0;
    }

    .subtitle {
        color: #a9b8ca;
        font-size: 1.05rem;
        margin-top: 5px;
    }

    .section-card {
        background: #142238;
        border: 1px solid #293b54;
        border-radius: 12px;
        padding: 20px;
        min-height: 145px;
    }

    .section-card h3 {
        color: #e8f0fa;
        margin-top: 0;
    }

    .section-card p {
        color: #a9b8ca;
        font-size: 0.93rem;
    }

    .status {
        color: #67d5c0;
        font-weight: 600;
    }

    footer {
        visibility: hidden;
    }
</style>
""", unsafe_allow_html=True)


# =====================================================
# AUTHENTICATION INTERFACE
# =====================================================

def show_authentication():

    st.markdown(
        '<div class="main-title">🛡️ EvidenceShield PK</div>',
        unsafe_allow_html=True
    )

    st.markdown(
        '<div class="subtitle">Digital Evidence Preservation & Cybercrime Documentation</div>',
        unsafe_allow_html=True
    )

    st.write("")

    st.info(
        "Please sign in to access your evidence documentation workspace."
    )

    login_tab, register_tab = st.tabs(
        ["Login", "Create Account"]
    )

    # -------------------------------------------------
    # LOGIN
    # -------------------------------------------------

    with login_tab:

        st.subheader("Welcome Back")

        with st.form("login_form"):

            email = st.text_input(
                "Email Address",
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
                    "Please enter your email and password."
                )

            else:

                try:

                    with st.spinner("Signing in..."):

                        login_user(email, password)

                    st.success("Login successful.")
                    st.rerun()

                except Exception:

                    st.error(
                        "Login failed. Check your credentials "
                        "and confirm your email address."
                    )

    # -------------------------------------------------
    # REGISTRATION
    # -------------------------------------------------

    with register_tab:

        st.subheader("Create Your Account")

        with st.form("registration_form"):

            full_name = st.text_input(
                "Full Name",
                placeholder="Enter your full name"
            )

            email = st.text_input(
                "Email Address",
                placeholder="Enter your email"
            )

            password = st.text_input(
                "Password",
                type="password",
                placeholder="Create a password"
            )

            confirm_password = st.text_input(
                "Confirm Password",
                type="password",
                placeholder="Re-enter your password"
            )

            register_button = st.form_submit_button(
                "Create Account",
                use_container_width=True
            )

        if register_button:

            if not full_name.strip() or not email.strip():

                st.warning(
                    "Please complete all required fields."
                )

            elif len(password) < 8:

                st.warning(
                    "Password must contain at least 8 characters."
                )

            elif password != confirm_password:

                st.error("Passwords do not match.")

            else:

                try:

                    with st.spinner("Creating your account..."):

                        response = register_user(
                            email,
                            password,
                            full_name
                        )

                    if response.user and response.session:

                        st.session_state["user"] = {
                            "id": str(response.user.id),
                            "email": response.user.email
                        }

                        st.success(
                            "Account created successfully."
                        )

                        st.rerun()

                    elif response.user:

                        st.success(
                            "Your account has been created. "
                            "Please check your email and click the "
                            "verification link before logging in."
                        )

                    else:

                        st.error(
                            "Account creation could not be completed."
                        )

                except Exception:

                    st.error(
                        "Registration failed. The email may already "
                        "be registered, or Supabase configuration "
                        "may need checking."
                    )

    st.divider()

    st.caption(
        "EvidenceShield PK | Preserve. Verify. Document."
    )


# =====================================================
# AUTHENTICATION CHECK
# =====================================================

current_user = get_current_user()

if not current_user:

    show_authentication()
    st.stop()


# =====================================================
# SIDEBAR
# =====================================================

with st.sidebar:

    st.markdown("# 🛡️ EvidenceShield PK")

    st.caption("Preserve. Verify. Document.")

    st.divider()

    st.markdown("### Application")

    st.markdown("**Dashboard**")

    st.caption(
        "Additional workspaces will be introduced "
        "as their functionality is implemented."
    )

    st.divider()

    st.markdown("### Account")

    st.caption(
        current_user.get("email", "Authenticated user")
    )

    if st.button(
        "Logout",
        use_container_width=True
    ):

        try:

            logout_user()
            st.success("You have been logged out.")
            st.rerun()

        except Exception:

            st.error(
                "Logout failed. Please try again."
            )

    st.divider()

    st.markdown("**Environment**")

    st.success("Development version")

    st.caption("Synthetic demonstration environment")


# =====================================================
# DASHBOARD
# =====================================================

st.markdown(
    '<div class="main-title">EvidenceShield PK</div>',
    unsafe_allow_html=True
)

st.markdown(
    '<div class="subtitle">Digital Evidence Preservation & Cybercrime Documentation</div>',
    unsafe_allow_html=True
)

st.write("")

st.info(
    "DEVELOPMENT BUILD — Authentication interface and database "
    "foundation have been prepared. Evidence processing, AI services "
    "and report generation are still under development."
)

st.markdown(
    "## Welcome to your evidence documentation workspace"
)

st.write(
    "EvidenceShield PK is designed to help users organize cybercrime "
    "incident information, register digital evidence, verify file "
    "integrity and prepare structured incident documentation."
)


# =====================================================
# PLANNED CAPABILITIES
# =====================================================

st.markdown("## Planned capabilities")

col1, col2 = st.columns(2, gap="large")

with col1:

    st.markdown("""
    <div class="section-card">
        <h3>📁 Case Management</h3>
        <p>Organize incident records, case details and relevant information.</p>
    </div>
    """, unsafe_allow_html=True)

    st.write("")

    st.markdown("""
    <div class="section-card">
        <h3>🔐 Evidence Vault</h3>
        <p>Register digital evidence and store files using controlled storage.</p>
    </div>
    """, unsafe_allow_html=True)

    st.write("")

    st.markdown("""
    <div class="section-card">
        <h3>🕒 Incident Timeline</h3>
        <p>Arrange incident events in a structured chronological record.</p>
    </div>
    """, unsafe_allow_html=True)


with col2:

    st.markdown("""
    <div class="section-card">
        <h3>🧮 Integrity Verification</h3>
        <p>Compare SHA-256 hashes against registered evidence baselines.</p>
    </div>
    """, unsafe_allow_html=True)

    st.write("")

    st.markdown("""
    <div class="section-card">
        <h3>⚖️ Pakistani Legal Assistant</h3>
        <p>Retrieve relevant passages from a verified Pakistani legal knowledge base.</p>
    </div>
    """, unsafe_allow_html=True)

    st.write("")

    st.markdown("""
    <div class="section-card">
        <h3>📄 Documentation Reports</h3>
        <p>Generate structured digital incident and evidence documentation reports.</p>
    </div>
    """, unsafe_allow_html=True)


# =====================================================
# DEVELOPMENT STATUS
# =====================================================

st.divider()

st.markdown("## Development status")

st.markdown(
    '<span class="status">●</span> Authentication interface prepared',
    unsafe_allow_html=True
)

st.caption(
    "Live authentication and other integrations must be tested "
    "after application configuration."
)

st.divider()


# =====================================================
# LEGAL DISCLAIMER
# =====================================================

st.markdown("### Important notice")

st.caption(
    "EvidenceShield PK is an evidence organization and documentation aid. "
    "It is not an official forensic examination, law-enforcement finding "
    "or legal opinion, and it does not guarantee evidentiary admissibility."
)

st.caption(
    "© EvidenceShield PK | Hackathon Development Build"
)
