"""
ChromaDB indexing.

Core invariant: reprocessing a file must delete ALL existing chunks for that
file_id BEFORE inserting the new ones, so a changed file never leaves stale
or duplicate chunks behind.
"""
from functools import lru_cache

import chromadb
from chromadb.config import Settings

from app.config import CHROMA_COLLECTION_NAME, CHROMA_PERSIST_DIR
from app.embeddings import embed_texts


@lru_cache(maxsize=1)
def get_chroma_client():
    return chromadb.PersistentClient(
        path=CHROMA_PERSIST_DIR,
        settings=Settings(anonymized_telemetry=False),
    )


@lru_cache(maxsize=1)
def get_collection():
    client = get_chroma_client()
    return client.get_or_create_collection(
        name=CHROMA_COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"},
    )


def delete_chunks_for_file(file_id: str):
    """Remove every existing chunk belonging to file_id. Safe to call even if
    none exist yet (Chroma's delete-by-where is a no-op in that case).
    """
    collection = get_collection()
    collection.delete(where={"file_id": file_id})


def index_file_chunks(
    file_id: str,
    file_name: str,
    chunks: list[str],
    frontmatter: dict,
):
    """Delete stale chunks for this file, embed the new chunks, and upsert them.

    Metadata attached to every chunk: file_id, file_name, title, tags, resource, type.
    """
    delete_chunks_for_file(file_id)

    if not chunks:
        return

    collection = get_collection()
    embeddings = embed_texts(chunks)

    tags = frontmatter.get("tags") or []
    if isinstance(tags, list):
        tags_str = ",".join(str(t) for t in tags)
    else:
        tags_str = str(tags)

    ids = [f"{file_id}::chunk::{i}" for i in range(len(chunks))]
    metadatas = [
        {
            "file_id": file_id,
            "file_name": file_name,
            "title": frontmatter.get("title") or "",
            "description": frontmatter.get("description") or "",
            "tags": tags_str,
            "resource": frontmatter.get("resource") or "",
            "type": frontmatter.get("type") or "",
            "chunk_index": i,
        }
        for i in range(len(chunks))
    ]

    collection.upsert(
        ids=ids,
        embeddings=embeddings,
        documents=chunks,
        metadatas=metadatas,
    )


def query_similar(question_embedding: list[float], top_k: int = 5) -> dict:
    collection = get_collection()
    return collection.query(
        query_embeddings=[question_embedding],
        n_results=top_k,
    )


def get_chunks_for_file_name(file_name: str, limit: int = 5) -> dict:
    """Fetch chunks belonging to a file by its name (used for 1-hop link expansion)."""
    collection = get_collection()
    return collection.get(where={"file_name": file_name}, limit=limit)
