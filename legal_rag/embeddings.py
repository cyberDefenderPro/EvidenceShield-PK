
"""
Embedding generation for EvidenceShield PK Legal Assistant.

The model is loaded lazily so that other application
modules do not load the AI model unnecessarily.
"""

import streamlit as st


MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"


@st.cache_resource(show_spinner="Loading legal search model...")
def load_embedding_model():
    """
    Load the embedding model once and reuse it.
    """

    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(MODEL_NAME)


def generate_embeddings(texts):
    """
    Convert a list of text passages into normalized vectors.
    """

    if not isinstance(texts, list):
        raise ValueError("Input must be a list of text passages.")

    if not texts:
        return []

    if any(
        not isinstance(text, str) or not text.strip()
        for text in texts
    ):
        raise ValueError(
            "Every passage must contain non-empty text."
        )

    model = load_embedding_model()

    embeddings = model.encode(
        texts,
        convert_to_numpy=True,
        normalize_embeddings=True,
        show_progress_bar=False,
    )

    return embeddings


def generate_query_embedding(question):
    """
    Generate an embedding for a user's legal question.
    """

    if not isinstance(question, str) or not question.strip():
        raise ValueError("Please enter a valid question.")

    model = load_embedding_model()

    embedding = model.encode(
        [question.strip()],
        convert_to_numpy=True,
        normalize_embeddings=True,
        show_progress_bar=False,
    )

    return embedding[0]


def get_embedding_dimension():
    """
    Return the expected embedding dimension for the model.
    """

    return 384
