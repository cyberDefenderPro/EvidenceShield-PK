
import streamlit as st
from supabase import create_client, Client


def get_supabase_client() -> Client:
    """
    Return a Supabase client dedicated to the current
    Streamlit user session.
    """

    if "supabase_client" not in st.session_state:

        try:
            supabase_url = st.secrets["SUPABASE_URL"]
            supabase_key = st.secrets["SUPABASE_PUBLISHABLE_KEY"]

            client = create_client(
                supabase_url,
                supabase_key
            )

            st.session_state["supabase_client"] = client

        except Exception as error:
            raise RuntimeError(
                "Supabase initialization failed. "
                "Check the application secrets."
            ) from error

    return st.session_state["supabase_client"]
