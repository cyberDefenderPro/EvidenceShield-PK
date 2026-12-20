import streamlit as st
from config import get_supabase_client


def register_user(email: str, password: str, full_name: str):
    """Register a user and save their name in Auth metadata."""

    supabase = get_supabase_client()

    response = supabase.auth.sign_up({
        "email": email.strip(),
        "password": password,
        "options": {
            "data": {
                "full_name": full_name.strip()
            }
        }
    })

    return response


def login_user(email: str, password: str):
    """Authenticate an existing user."""

    supabase = get_supabase_client()

    response = supabase.auth.sign_in_with_password({
        "email": email.strip(),
        "password": password
    })

    if response.user and response.session:
        st.session_state["user"] = {
            "id": str(response.user.id),
            "email": response.user.email
        }

    return response


def logout_user():
    """Sign out the current user."""

    supabase = get_supabase_client()
    supabase.auth.sign_out()

    st.session_state.pop("user", None)


def get_current_user():
    """Return the current Streamlit session user."""

    return st.session_state.get("user")
