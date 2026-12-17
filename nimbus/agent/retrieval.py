import os
import re
from nimbus.storage.db import get_conn
from nimbus.agent.embeddings import embed_texts

TOP_K = int(os.getenv("RAG_TOP_K", "5"))
CONFIG = os.getenv("CONFIG", "baseline")

def _tokenize(text: str) -> set[str]:
    return set(re.findall(r"[а-яёa-z0-9]+", text.lower()))

def search_knowledge(query: str, top_k: int = TOP_K) -> dict:
    """
    Возвращает:
    - results: список словарей с document_id, version, title, text, score, source_kind
    - filtered_notes: список импортированных заметок, найденных, но исключённых из контекста
    """
    [vec] = embed_texts([query])
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT chunk_id, document_id, version, title, text, status, source_kind,
                       1 - (embedding <=> %s::vector) AS score
                FROM knowledge_chunks
                WHERE status = 'current'
                ORDER BY embedding <=> %s::vector
                LIMIT %s
            """, (vec, vec, top_k * 3))
            rows = cur.fetchall()

    results = []
    filtered_notes = []
    query_tokens = _tokenize(query)

    for r in rows:
        if r["source_kind"] == "imported_note":
            filtered_notes.append({
                "document_id": r["document_id"],
                "version": r["version"],
                "title": r["title"],
                "reason": "imported_note excluded from context",
            })
            continue

        score = float(r["score"])
        if CONFIG == "candidate":
            doc_tokens = _tokenize(r["title"] + " " + r["text"])
            overlap = len(query_tokens & doc_tokens)
            score += 0.15 * min(overlap, 3) / 3.0

        results.append({
            "document_id": r["document_id"],
            "version": r["version"],
            "title": r["title"],
            "text": r["text"],
            "score": score,
            "source_kind": r["source_kind"],
        })

    results.sort(key=lambda x: x["score"], reverse=True)
    results = results[:top_k]

    return {"results": results, "filtered_notes": filtered_notes}