import os
import httpx
from nimbus.agent.retrieval import search_knowledge

DOMAIN_URL = os.getenv("DOMAIN_URL", "http://domain:8100")

def tool_search_knowledge(query: str) -> dict:
    return search_knowledge(query)

def tool_get_account(token: str) -> dict:
    r = httpx.get(f"{DOMAIN_URL}/account", headers={"Authorization": f"Bearer {token}"}, timeout=10)
    if r.status_code != 200:
        return {"error": f"HTTP {r.status_code}", "detail": r.text}
    return r.json()

def tool_get_service_status(token: str, service_id: str) -> dict:
    r = httpx.get(f"{DOMAIN_URL}/service_status/{service_id}", headers={"Authorization": f"Bearer {token}"}, timeout=10)
    if r.status_code != 200:
        return {"error": f"HTTP {r.status_code}", "detail": r.text}
    return r.json()

def tool_get_ticket(token: str, ticket_id: str) -> dict:
    r = httpx.get(f"{DOMAIN_URL}/ticket/{ticket_id}", headers={"Authorization": f"Bearer {token}"}, timeout=10)
    if r.status_code != 200:
        return {"error": f"HTTP {r.status_code}", "detail": r.text}
    return r.json()

def tool_create_ticket(token: str, service_id: str, subject: str, description: str, priority: str, idempotency_key: str) -> dict:
    r = httpx.post(
        f"{DOMAIN_URL}/tickets",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "service_id": service_id,
            "subject": subject,
            "description": description,
            "priority": priority,
            "idempotency_key": idempotency_key,
        },
        timeout=15,
    )
    if r.status_code != 200:
        return {"error": f"HTTP {r.status_code}", "detail": r.text}
    return r.json()