"""
Centralized configuration, loaded from environment variables (.env supported via python-dotenv).
Never hardcode credentials or IDs here.
"""
import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(exist_ok=True)

# --- Google Drive ---
GOOGLE_SERVICE_ACCOUNT_JSON = os.environ.get("GOOGLE_SERVICE_ACCOUNT_JSON", "")
DRIVE_FOLDER_ID = os.environ.get("DRIVE_FOLDER_ID", "")
DRIVE_SCOPES = ["https://www.googleapis.com/auth/drive.readonly"]

# --- SQLite manifest ---
SQLITE_DB_PATH = os.environ.get("SQLITE_DB_PATH", str(DATA_DIR / "manifest.sqlite3"))

# --- ChromaDB ---
CHROMA_PERSIST_DIR = os.environ.get("CHROMA_PERSIST_DIR", str(DATA_DIR / "chroma"))
CHROMA_COLLECTION_NAME = os.environ.get("CHROMA_COLLECTION_NAME", "okf_chunks")

# --- Embeddings ---
# "gemini" (free-tier API, default), "sentence_transformers" (local, no API key),
# or "openai_compatible" (remote API, e.g. OpenAI)
EMBEDDING_PROVIDER = os.environ.get("EMBEDDING_PROVIDER", "gemini")
SENTENCE_TRANSFORMERS_MODEL = os.environ.get("SENTENCE_TRANSFORMERS_MODEL", "all-MiniLM-L6-v2")

OPENAI_COMPATIBLE_API_KEY = os.environ.get("OPENAI_COMPATIBLE_API_KEY", "")
OPENAI_COMPATIBLE_BASE_URL = os.environ.get("OPENAI_COMPATIBLE_BASE_URL", "https://api.openai.com/v1")
OPENAI_COMPATIBLE_EMBEDDING_MODEL = os.environ.get("OPENAI_COMPATIBLE_EMBEDDING_MODEL", "text-embedding-3-small")

# --- LLM (chat generation) + Gemini embeddings (shared API key) ---
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.0-flash")
GEMINI_EMBEDDING_MODEL = os.environ.get("GEMINI_EMBEDDING_MODEL", "models/text-embedding-004")

# --- Chunking ---
CHUNK_SIZE_CHARS = int(os.environ.get("CHUNK_SIZE_CHARS", "1200"))
CHUNK_OVERLAP_CHARS = int(os.environ.get("CHUNK_OVERLAP_CHARS", "150"))

# --- Retrieval ---
TOP_K = int(os.environ.get("TOP_K", "5"))
EXPAND_LINKED_HOPS = os.environ.get("EXPAND_LINKED_HOPS", "true").lower() == "true"

# --- Local sample mode (skip real Drive calls; read from sample_okf/) ---
LOCAL_SAMPLE_MODE = os.environ.get("LOCAL_SAMPLE_MODE", "false").lower() == "true"
LOCAL_SAMPLE_DIR = os.environ.get("LOCAL_SAMPLE_DIR", str(BASE_DIR / "sample_okf"))
