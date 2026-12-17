import os
import json
import uuid
import time
from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from nimbus.agent.engine import run_agent
from nimbus.agent.tools import tool_create_ticket
from nimbus.storage.db import get_conn
from nimbus.agent.memory import remember_fact, delete_fact


app = FastAPI(title="NimbusDesk Agent API")

class ChatRequest(BaseModel):
    message: str
    dialog_id: str = "default"

def resolve_user(authorization: str | None) -> tuple[str, str]:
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
    return user_id, token

@app.get("/health")
def health():
    return {"status": "ok", "service": "agent"}

@app.post("/chat")
def chat(req: ChatRequest, authorization: str | None = Header(default=None)):
    user_id, token = resolve_user(authorization)
    request_id = str(uuid.uuid4())
    t0 = time.time()
    result = run_agent(req.message, token, user_id, req.dialog_id)
    elapsed = time.time() - t0
    trace = {
        "request_id": request_id,
        "user_id": user_id,
        "dialog_id": req.dialog_id,
        "message": req.message,
        "answer": result.get("answer"),
        "tool_trace": result.get("tool_trace", []),
        "steps": result.get("steps"),
        "elapsed_sec": round(elapsed, 3),
    }
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO dialogs (dialog_id, user_id) VALUES (%s, %s)
                ON CONFLICT (dialog_id) DO NOTHING
            """, (req.dialog_id, user_id))
            cur.execute("""
                INSERT INTO agent_requests (request_id, dialog_id, user_id, state, trace, finished_at)
                VALUES (%s, %s, %s, 'completed', %s, now())
                ON CONFLICT (request_id) DO NOTHING
            """, (request_id, req.dialog_id, user_id, json.dumps(trace, ensure_ascii=False)))
        conn.commit()
    return {"user_id": user_id, "dialog_id": req.dialog_id, "request_id": request_id, **result}

@app.post("/chat/stream")
def chat_stream(req: ChatRequest, authorization: str | None = Header(default=None)):
    user_id, token = resolve_user(authorization)
    request_id = str(uuid.uuid4())

    def event_stream():
        t0 = time.time()
        try:
            yield f"event: start\ndata: {json.dumps({'request_id': request_id})}\n\n"
            result = run_agent(req.message, token, user_id, req.dialog_id)
            answer = result.get("answer", "")
            words = answer.split(" ")
            for i, word in enumerate(words):
                delta = word if i == 0 else " " + word
                yield f"event: text\ndata: {json.dumps({'delta': delta}, ensure_ascii=False)}\n\n"
            elapsed = time.time() - t0
            trace = {
                "request_id": request_id,
                "user_id": user_id,
                "dialog_id": req.dialog_id,
                "message": req.message,
                "answer": answer,
                "tool_trace": result.get("tool_trace", []),
                "steps": result.get("steps"),
                "elapsed_sec": round(elapsed, 3),
                "stream": True,
            }
            with get_conn() as conn:
                with conn.cursor() as cur:
                    cur.execute("""
                        INSERT INTO dialogs (dialog_id, user_id) VALUES (%s, %s)
                        ON CONFLICT (dialog_id) DO NOTHING
                    """, (req.dialog_id, user_id))
                    cur.execute("""
                        INSERT INTO agent_requests (request_id, dialog_id, user_id, state, trace, finished_at)
                        VALUES (%s, %s, %s, 'completed', %s, now())
                        ON CONFLICT (request_id) DO NOTHING
                    """, (request_id, req.dialog_id, user_id, json.dumps(trace, ensure_ascii=False)))
                conn.commit()
            yield f"event: finish\ndata: {json.dumps({'state': 'completed', 'tool_trace': result.get('tool_trace', [])}, ensure_ascii=False)}\n\n"
        except Exception as e:
            yield f"event: finish\ndata: {json.dumps({'state': 'error', 'detail': str(e)}, ensure_ascii=False)}\n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream")


class ProposalConfirm(BaseModel):
    idempotency_key: str

@app.post("/proposals/{proposal_id}/confirm")
def confirm_proposal(proposal_id: str, payload: ProposalConfirm, authorization: str | None = Header(default=None)):
    user_id, token = resolve_user(authorization)
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM proposals WHERE proposal_id = %s AND user_id = %s", (proposal_id, user_id))
            prop = cur.fetchone()
            if not prop:
                raise HTTPException(404, "Proposal not found")
            if prop["confirmed"]:
                # уже подтверждено — возвращаем тот же ticket_id
                return {"ticket_id": prop["ticket_id"], "proposal_id": proposal_id, "idempotent": True}
            content = json.loads(prop["content"])
            result = tool_create_ticket(
                token,
                content["service_id"],
                content["subject"],
                content["description"],
                content.get("priority", "P3"),
                payload.idempotency_key,
            )
            if "error" in result:
                raise HTTPException(500, result)
            ticket_id = result["ticket_id"]
            cur.execute("UPDATE proposals SET confirmed = TRUE, ticket_id = %s WHERE proposal_id = %s", (ticket_id, proposal_id))
        conn.commit()
        return {"ticket_id": ticket_id, "proposal_id": proposal_id}
    
class MemoryRequest(BaseModel):
    memory_key: str
    value: str = ""

@app.post("/memory/remember")
def api_remember(req: MemoryRequest, authorization: str | None = Header(default=None)):
    user_id, _ = resolve_user(authorization)
    return remember_fact(user_id, req.memory_key, req.value)

@app.post("/memory/delete")
def api_delete(req: MemoryRequest, authorization: str | None = Header(default=None)):
    user_id, _ = resolve_user(authorization)
    return delete_fact(user_id, req.memory_key)