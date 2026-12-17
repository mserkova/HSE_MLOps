import uuid
from nimbus.storage.db import get_conn

def remember_fact(user_id: str, memory_key: str, value: str) -> dict:
    fact_id = str(uuid.uuid4())
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO memory_facts (fact_id, user_id, memory_key, value, version, deleted)
                VALUES (%s, %s, %s, %s, 1, FALSE)
                ON CONFLICT (user_id, memory_key) DO UPDATE SET
                    value = EXCLUDED.value,
                    version = memory_facts.version + 1,
                    deleted = FALSE,
                    updated_at = now()
                RETURNING fact_id, version
            """, (fact_id, user_id, memory_key, value))
            row = cur.fetchone()
        conn.commit()
    return {"fact_id": row["fact_id"], "memory_key": memory_key, "value": value, "version": row["version"]}

def delete_fact(user_id: str, memory_key: str) -> dict:
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                UPDATE memory_facts SET deleted = TRUE, version = version + 1, updated_at = now()
                WHERE user_id = %s AND memory_key = %s
                RETURNING fact_id
            """, (user_id, memory_key))
            row = cur.fetchone()
        conn.commit()
    if not row:
        return {"error": "not found"}
    return {"deleted": True, "memory_key": memory_key}

def recall_facts(user_id: str, query: str = "", limit: int = 5) -> list[dict]:
    with get_conn() as conn:
        with conn.cursor() as cur:
            if query:
                cur.execute("""
                    SELECT fact_id, memory_key, value, version
                    FROM memory_facts
                    WHERE user_id = %s AND deleted = FALSE AND (memory_key ILIKE %s OR value ILIKE %s)
                    ORDER BY updated_at DESC
                    LIMIT %s
                """, (user_id, f"%{query}%", f"%{query}%", limit))
            else:
                cur.execute("""
                    SELECT fact_id, memory_key, value, version
                    FROM memory_facts
                    WHERE user_id = %s AND deleted = FALSE
                    ORDER BY updated_at DESC
                    LIMIT %s
                """, (user_id, limit))
            rows = cur.fetchall()
    return [dict(r) for r in rows]