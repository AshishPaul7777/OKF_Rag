"""
RAG pipeline: embed question -> similarity search -> optional 1-hop link
expansion -> assemble context -> call LLM -> return answer + traceable
source `resource` links.
"""
from app import db
from app.config import EXPAND_LINKED_HOPS, TOP_K
from app.embeddings import embed_texts
from app.indexer import get_chunks_for_file_name, query_similar
from app.llm import generate_answer


def _format_chunk_for_context(document: str, metadata: dict) -> str:
    title = metadata.get("title") or metadata.get("file_name", "")
    return f"[Source: {title}]\n{document}"


def answer_question(question: str, top_k: int = TOP_K) -> dict:
    question_embedding = embed_texts([question])[0]
    results = query_similar(question_embedding, top_k=top_k)

    documents = results.get("documents", [[]])[0]
    metadatas = results.get("metadatas", [[]])[0]

    seen_file_names = {m.get("file_name") for m in metadatas if m.get("file_name")}
    context_blocks = [
        _format_chunk_for_context(doc, meta) for doc, meta in zip(documents, metadatas)
    ]

    if EXPAND_LINKED_HOPS:
        with db.get_conn() as conn:
            linked_names = set()
            for file_name in list(seen_file_names):
                linked_names.update(db.get_linked_targets(conn, file_name))
            linked_names -= seen_file_names

        for linked_name in linked_names:
            linked = get_chunks_for_file_name(linked_name, limit=2)
            for doc, meta in zip(linked.get("documents", []), linked.get("metadatas", [])):
                context_blocks.append(_format_chunk_for_context(doc, meta))
                metadatas.append(meta)

    context = "\n\n---\n\n".join(context_blocks) if context_blocks else "(no relevant context found)"
    answer = generate_answer(question, context)

    sources = []
    seen_resources = set()
    for meta in metadatas:
        resource = meta.get("resource")
        title = meta.get("title") or meta.get("file_name", "")
        key = resource or title
        if not key or key in seen_resources:
            continue
        seen_resources.add(key)
        sources.append({
            "title": title,
            "resource": resource or None,
            "file_name": meta.get("file_name"),
            "type": meta.get("type"),
        })

    return {"answer": answer, "sources": sources}
