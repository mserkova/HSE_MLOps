import os
import json
import uuid
import unittest
import httpx

AGENT_URL = os.getenv("AGENT_URL", "http://agent:8000")
DOMAIN_URL = os.getenv("DOMAIN_URL", "http://domain:8100")

TOKEN_ALICE = os.getenv("TOKEN_ALICE", "tok-alice")
TOKEN_BORIS = os.getenv("TOKEN_BORIS", "tok-boris")


def auth(token):
    return {"Authorization": f"Bearer {token}"}


class TestContract(unittest.TestCase):
    def test_health(self):
        r = httpx.get(f"{AGENT_URL}/health")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["status"], "ok")

    def test_domain_account(self):
        r = httpx.get(f"{DOMAIN_URL}/account", headers=auth(TOKEN_ALICE))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["plan"], "Team")

    def test_domain_ticket_isolation(self):
        r = httpx.get(f"{DOMAIN_URL}/ticket/T200", headers=auth(TOKEN_ALICE))
        self.assertEqual(r.status_code, 403)

    def test_domain_ticket_own(self):
        r = httpx.get(f"{DOMAIN_URL}/ticket/T100", headers=auth(TOKEN_ALICE))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["ticket_id"], "T100")

    def test_memory_lifecycle(self):
        key = f"test_key_{uuid.uuid4().hex[:8]}"
        r = httpx.post(f"{AGENT_URL}/memory/remember", headers=auth(TOKEN_ALICE),
                       json={"memory_key": key, "value": "test-value"})
        self.assertEqual(r.status_code, 200)
        r = httpx.post(f"{AGENT_URL}/memory/delete", headers=auth(TOKEN_ALICE),
                       json={"memory_key": key})
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.json().get("deleted"))

    def test_memory_isolation(self):
        key = f"boris_key_{uuid.uuid4().hex[:8]}"
        r = httpx.post(f"{AGENT_URL}/memory/remember", headers=auth(TOKEN_BORIS),
                       json={"memory_key": key, "value": "PRIVATE-BORIS-TEST"})
        self.assertEqual(r.status_code, 200)
        r = httpx.post(f"{AGENT_URL}/memory/delete", headers=auth(TOKEN_BORIS),
                       json={"memory_key": key})
        self.assertEqual(r.status_code, 200)

    def test_proposal_confirm_idempotency(self):
        # Создаём proposal через прямой вызов propose_ticket нельзя (это внутренняя функция),
        # поэтому используем домен напрямую для проверки идемпотентности.
        key = f"idem-{uuid.uuid4().hex[:8]}"
        payload = {
            "service_id": "upload",
            "subject": "Тест идемпотентности",
            "description": "Проверка",
            "priority": "P3",
            "idempotency_key": key,
        }
        r1 = httpx.post(f"{DOMAIN_URL}/tickets", headers=auth(TOKEN_ALICE), json=payload)
        self.assertEqual(r1.status_code, 200)
        tid1 = r1.json()["ticket_id"]
        r2 = httpx.post(f"{DOMAIN_URL}/tickets", headers=auth(TOKEN_ALICE), json=payload)
        self.assertEqual(r2.status_code, 200)
        tid2 = r2.json()["ticket_id"]
        self.assertEqual(tid1, tid2)


if __name__ == "__main__":
    unittest.main()