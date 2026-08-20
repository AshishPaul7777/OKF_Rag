"""
LLM call for answer generation, using the Gemini API (google-generativeai).
"""
from functools import lru_cache

from app.config import GEMINI_API_KEY, GEMINI_MODEL

SYSTEM_PROMPT = (
    "You are a knowledge-base assistant. Answer the user's question using ONLY "
    "the provided context chunks, which come from OKF (Open Knowledge Format) "
    "documents. If the context does not contain enough information to answer, "
    "say so plainly instead of guessing. Be concise. Do not fabricate sources."
)


@lru_cache(maxsize=1)
def _get_client():
    if not GEMINI_API_KEY:
        raise RuntimeError("GEMINI_API_KEY env var is not set")
    import google.generativeai as genai
    # "rest" transport goes through Python's requests/ssl stack instead of raw
    # grpc — needed behind corporate TLS-inspecting proxies. See embeddings.py.
    genai.configure(api_key=GEMINI_API_KEY, transport="rest")
    return genai.GenerativeModel(GEMINI_MODEL, system_instruction=SYSTEM_PROMPT)


def generate_answer(question: str, context: str) -> str:
    model = _get_client()
    prompt = (
        f"Context:\n{context}\n\n"
        f"Question: {question}\n\n"
        "Answer using only the context above."
    )
    response = model.generate_content(prompt)
    return response.text.strip()
