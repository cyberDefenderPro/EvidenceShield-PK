
import streamlit as st
from config import get_supabase_client


def register_user(email: str, password: str):
    """Register a new user through Supabase Auth."""

    supabase = get_supabase_client()

    response = supabase.auth.sign_up({
        "email": email.strip(),
        "password": password
    })

    return response


def login_user(email: str, password: str):
    """Authenticate an existing user."""

    supabase = get_supabase_client()

    response = supabase.auth.sign_in_with_password({
        "email": email.strip(),
        "password": password
    })

    if response.user:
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
    """Return the currently authenticated user."""

    return st.session_state.get("user")
