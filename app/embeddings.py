"""
Pluggable embedding interface.
Providers: "gemini" (free-tier API, default), "sentence_transformers"
(local model, no API key), or "openai_compatible" (any OpenAI-compatible
embeddings endpoint).
"""
from functools import lru_cache

from app.config import (
    EMBEDDING_PROVIDER,
    GEMINI_API_KEY,
    GEMINI_EMBEDDING_MODEL,
    OPENAI_COMPATIBLE_API_KEY,
    OPENAI_COMPATIBLE_BASE_URL,
    OPENAI_COMPATIBLE_EMBEDDING_MODEL,
    SENTENCE_TRANSFORMERS_MODEL,
)


class EmbeddingProvider:
    def embed(self, texts: list[str]) -> list[list[float]]:
        raise NotImplementedError


class SentenceTransformersProvider(EmbeddingProvider):
    def __init__(self, model_name: str):
        from sentence_transformers import SentenceTransformer
        self._model = SentenceTransformer(model_name)

    def embed(self, texts: list[str]) -> list[list[float]]:
        embeddings = self._model.encode(texts, convert_to_numpy=True)
        return embeddings.tolist()


class OpenAICompatibleProvider(EmbeddingProvider):
    def __init__(self, api_key: str, base_url: str, model: str):
        from openai import OpenAI
        self._client = OpenAI(api_key=api_key, base_url=base_url)
        self._model = model

    def embed(self, texts: list[str]) -> list[list[float]]:
        response = self._client.embeddings.create(model=self._model, input=texts)
        return [item.embedding for item in response.data]


class GeminiEmbeddingProvider(EmbeddingProvider):
    """Uses Gemini's free-tier embeddings API (models/text-embedding-004 by
    default). Embeds one text at a time since the API does not batch.
    """

    def __init__(self, api_key: str, model: str):
        if not api_key:
            raise RuntimeError("EMBEDDING_PROVIDER=gemini requires GEMINI_API_KEY to be set")
        import google.generativeai as genai
        # "rest" transport goes through Python's requests/ssl stack (which respects
        # the OS certificate store via pip-system-certs) instead of raw grpc, which
        # is needed behind corporate TLS-inspecting proxies.
        genai.configure(api_key=api_key, transport="rest")
        self._genai = genai
        self._model = model

    def embed(self, texts: list[str]) -> list[list[float]]:
        embeddings = []
        for text in texts:
            response = self._genai.embed_content(model=self._model, content=text)
            embeddings.append(response["embedding"])
        return embeddings


@lru_cache(maxsize=1)
def get_embedding_provider() -> EmbeddingProvider:
    if EMBEDDING_PROVIDER == "openai_compatible":
        if not OPENAI_COMPATIBLE_API_KEY:
            raise RuntimeError(
                "EMBEDDING_PROVIDER=openai_compatible requires OPENAI_COMPATIBLE_API_KEY to be set"
            )
        return OpenAICompatibleProvider(
            OPENAI_COMPATIBLE_API_KEY, OPENAI_COMPATIBLE_BASE_URL, OPENAI_COMPATIBLE_EMBEDDING_MODEL
        )
    if EMBEDDING_PROVIDER == "sentence_transformers":
        return SentenceTransformersProvider(SENTENCE_TRANSFORMERS_MODEL)
    return GeminiEmbeddingProvider(GEMINI_API_KEY, GEMINI_EMBEDDING_MODEL)


def embed_texts(texts: list[str]) -> list[list[float]]:
    if not texts:
        return []
    return get_embedding_provider().embed(texts)
