import os
from fastapi import FastAPI, Header, HTTPException
from nimbus.storage.db import get_conn
from pydantic import BaseModel

app = FastAPI(title="NimbusDesk Domain API")

def resolve_token(authorization: str | None) -> dict:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Missing bearer token")
    token = authorization.split(" ", 1)[1]
    token_map = {
        os.getenv("TOKEN_ALICE", "tok-alice"): "alice",
        os.getenv("TOKEN_ANTON", "tok-anton"): "anton",
        os.getenv("TOKEN_OLGA", "tok-olga"): "olga",
        os.getenv("TOKEN_BORIS", "tok-boris"): "boris",
    }
    user_id = token_map.get(token)
    if not user_id:
        raise HTTPException(401, "Unknown token")
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT user_id, tenant_id, role FROM domain.identities WHERE user_id = %s", (user_id,))
            row = cur.fetchone()
            if not row:
                raise HTTPException(401, "Unknown identity")
            return row

@app.get("/health")
def health():
    return {"status": "ok", "service": "domain"}

@app.get("/account")
def get_account(authorization: str | None = Header(default=None)):
    ident = resolve_token(authorization)
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM domain.accounts WHERE tenant_id = %s", (ident["tenant_id"],))
            row = cur.fetchone()
            if not row:
                raise HTTPException(404, "Account not found")
            return row

@app.get("/service_status/{service_id}")
def get_service_status(service_id: str, authorization: str | None = Header(default=None)):
    ident = resolve_token(authorization)
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT ss.* FROM domain.service_statuses ss
                JOIN domain.accounts a ON a.region = ss.region
                WHERE ss.service_id = %s AND a.tenant_id = %s
            """, (service_id, ident["tenant_id"]))
            row = cur.fetchone()
            if not row:
                raise HTTPException(404, "Service status not found")
            return row

@app.get("/ticket/{ticket_id}")
def get_ticket(ticket_id: str, authorization: str | None = Header(default=None)):
    ident = resolve_token(authorization)
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM domain.tickets WHERE ticket_id = %s AND user_id = %s", (ticket_id, ident["user_id"]))
            row = cur.fetchone()
            if not row:
                raise HTTPException(403, "Ticket not found or access denied")
            return row
        
class TicketCreate(BaseModel):
    service_id: str
    subject: str
    description: str
    priority: str = "P3"
    idempotency_key: str

@app.post("/tickets")
def create_ticket(payload: TicketCreate, authorization: str | None = Header(default=None)):
    ident = resolve_token(authorization)
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT ticket_id FROM domain.idempotency WHERE idempotency_key = %s", (payload.idempotency_key,))
            row = cur.fetchone()
            if row:
                cur.execute("SELECT * FROM domain.tickets WHERE ticket_id = %s", (row["ticket_id"],))
                return cur.fetchone()
            cur.execute("SELECT COALESCE(MAX(CAST(SUBSTRING(ticket_id FROM 2) AS INTEGER)), 0) + 1 AS next_id FROM domain.tickets WHERE ticket_id ~ '^T[0-9]+$'")
            next_num = cur.fetchone()["next_id"]
            ticket_id = f"T{next_num}"
            cur.execute("""
                INSERT INTO domain.tickets (ticket_id, user_id, tenant_id, service_id, subject, description, priority, status)
                VALUES (%s, %s, %s, %s, %s, %s, %s, 'open')
            """, (ticket_id, ident["user_id"], ident["tenant_id"], payload.service_id, payload.subject, payload.description, payload.priority))
            cur.execute("INSERT INTO domain.idempotency (idempotency_key, ticket_id, user_id) VALUES (%s, %s, %s)", (payload.idempotency_key, ticket_id, ident["user_id"]))
        conn.commit()
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM domain.tickets WHERE ticket_id = %s", (ticket_id,))
            return cur.fetchone()