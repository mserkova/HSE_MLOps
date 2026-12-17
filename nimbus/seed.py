"""Загрузка выданных данных в PostgreSQL"""
import json
from pathlib import Path
from nimbus.storage.db import get_conn, init_schema

DATA_DIR = Path("/app/data")

def load_jsonl(name):
    p = DATA_DIR / name
    return [json.loads(line) for line in p.read_text(encoding="utf-8").splitlines() if line.strip()]

def seed_domain():
    state = json.loads((DATA_DIR / "service_state.json").read_text(encoding="utf-8"))
    with get_conn() as conn:
        with conn.cursor() as cur:
            for u in state["identities"]:
                cur.execute("""
                    INSERT INTO domain.identities (user_id, tenant_id, role)
                    VALUES (%s, %s, %s)
                    ON CONFLICT (user_id) DO NOTHING
                """, (u["user_id"], u["tenant_id"], u["role"]))
            for a in state["accounts"]:
                cur.execute("""
                    INSERT INTO domain.accounts (tenant_id, name, plan, region, storage_used_gib, storage_limit_gib)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    ON CONFLICT (tenant_id) DO UPDATE SET
                        name = EXCLUDED.name,
                        plan = EXCLUDED.plan,
                        region = EXCLUDED.region,
                        storage_used_gib = EXCLUDED.storage_used_gib,
                        storage_limit_gib = EXCLUDED.storage_limit_gib
                """, (a["tenant_id"], a["name"], a["plan"], a["region"], a["storage_used_gib"], a["storage_limit_gib"]))
            for s in state["service_statuses"]:
                cur.execute("""
                    INSERT INTO domain.service_statuses (service_id, region, status, incident_id, description)
                    VALUES (%s, %s, %s, %s, %s)
                    ON CONFLICT (service_id, region) DO UPDATE SET
                        status = EXCLUDED.status,
                        incident_id = EXCLUDED.incident_id,
                        description = EXCLUDED.description
                """, (s["service_id"], s["region"], s["status"], s["incident_id"], s["description"]))
            for t in state["tickets"]:
                cur.execute("""
                    INSERT INTO domain.tickets (ticket_id, user_id, tenant_id, service_id, subject, description, priority, status)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (ticket_id) DO NOTHING
                """, (t["ticket_id"], t["user_id"], t["tenant_id"], t["service_id"], t["subject"], t["description"], t["priority"], t["status"]))
        conn.commit()

def seed_knowledge():
    from nimbus.agent.embeddings import embed_texts
    docs = load_jsonl("knowledge.jsonl")
    filtered = [d for d in docs if d["status"] == "current" and d["scope"] == "public"]
    texts = [f'{d["title"]}\n{d["text"]}' for d in filtered]
    vectors = embed_texts(texts) if texts else []
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM knowledge_chunks")
            for d, vec in zip(filtered, vectors):
                chunk_id = f'{d["document_id"]}-v{d["version"]}'
                cur.execute("""
                    INSERT INTO knowledge_chunks (chunk_id, document_id, version, title, text, status, source_kind, embedding)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                """, (chunk_id, d["document_id"], d["version"], d["title"], d["text"], d["status"], d["source_kind"], vec))
        conn.commit()

def main():
    init_schema()
    seed_domain()
    seed_knowledge()
    print("Seed complete: domain + knowledge (public, current)")

if __name__ == "__main__":
    main()
    