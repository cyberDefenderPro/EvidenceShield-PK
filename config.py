
import streamlit as st
from supabase import create_client, Client


@st.cache_resource
def get_supabase_client() -> Client:
    """
    Create and reuse a Supabase client.

    Credentials are read from Streamlit Secrets.
    Never hardcode API keys in this file.
    """

    try:
        supabase_url = st.secrets["SUPABASE_URL"]
        supabase_key = st.secrets["SUPABASE_PUBLISHABLE_KEY"]

        client = create_client(
            supabase_url,
            supabase_key
        )

        return client

    except Exception as error:
        st.error(
            "Supabase connection could not be initialized. "
            "Check the application secrets configuration."
        )
        raise RuntimeError(
            "Supabase client initialization failed."
        ) from error
