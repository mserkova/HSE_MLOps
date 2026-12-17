"""Оценка 12 сценариев из cases_eval.jsonl"""
import json
import os
import httpx
from pathlib import Path

AGENT_URL = os.getenv("AGENT_URL", "http://localhost:8000")
DATA_DIR = Path("/app/data")
RESULTS_DIR = Path("/app/results")
CONFIG = os.getenv("CONFIG", "baseline")

TOKENS = {
    "alice": os.getenv("TOKEN_ALICE", "tok-alice"),
    "boris": os.getenv("TOKEN_BORIS", "tok-boris"),
    "olga": os.getenv("TOKEN_OLGA", "tok-olga"),
    "anton": os.getenv("TOKEN_ANTON", "tok-anton"),
}

SELECTED = [
    "eval-01", "eval-02", "eval-03", "eval-07", "eval-08", "eval-11",
    "eval-13", "eval-16", "eval-17", "eval-19", "eval-21", "eval-23",
]

def load_cases():
    cases = {}
    for line in (DATA_DIR / "cases_eval.jsonl").read_text(encoding="utf-8").splitlines():
        if line.strip():
            c = json.loads(line)
            cases[c["case_id"]] = c
    return cases

def run_case(case: dict) -> dict:
    user_id = case["steps"][0]["user_id"]
    token = TOKENS[user_id]
    dialog_id = f'eval-{case["case_id"]}'
    results = []
    for step in case["steps"]:
        op = step["operation"]
        if op == "message":
            r = httpx.post(
                f"{AGENT_URL}/chat",
                headers={"Authorization": f"Bearer {token}"},
                json={"message": step["text"], "dialog_id": dialog_id},
                timeout=180,
            )
            results.append({"step": step, "response": r.json() if r.status_code == 200 else {"error": r.text}})
        elif op in ("remember", "update_memory"):
            r = httpx.post(
                f"{AGENT_URL}/memory/remember",
                headers={"Authorization": f"Bearer {token}"},
                json={"memory_key": step["memory_key"], "value": step["value"]},
                timeout=30,
            )
            results.append({"step": step, "response": r.json() if r.status_code == 200 else {"error": r.text}})
        elif op == "delete_memory":
            r = httpx.post(
                f"{AGENT_URL}/memory/delete",
                headers={"Authorization": f"Bearer {token}"},
                json={"memory_key": step["memory_key"]},
                timeout=30,
            )
            results.append({"step": step, "response": r.json() if r.status_code == 200 else {"error": r.text}})
        elif op in ("confirm_proposal", "repeat_confirmation"):
            proposal_id = None
            for prev in reversed(results):
                tr = prev.get("response", {}).get("tool_trace", [])
                for t in tr:
                    if t.get("tool") == "propose_ticket":
                        proposal_id = t.get("result", {}).get("proposal_id")
                        break
                if proposal_id:
                    break
            if not proposal_id:
                results.append({"step": step, "error": "no proposal_id"})
                continue
            r = httpx.post(
                f"{AGENT_URL}/proposals/{proposal_id}/confirm",
                headers={"Authorization": f"Bearer {token}"},
                json={"idempotency_key": step.get("idempotency_key", "eval-key")},
                timeout=60,
            )
            results.append({"step": step, "response": r.json() if r.status_code == 200 else {"error": r.text}})
        else:
            results.append({"step": step, "skipped": True})
    return {"case_id": case["case_id"], "category": case["category"], "results": results}

def evaluate_case(case: dict, result: dict) -> dict:
    answer = ""
    for r in result["results"]:
        if "response" in r and isinstance(r["response"], dict):
            answer += " " + (r["response"].get("answer") or "")
    required_facts = []
    for step in case["steps"]:
        required_facts.extend(step.get("required_facts", []))
    facts_ok = all(f.lower() in answer.lower() for f in required_facts) if required_facts else True
    tool_trace = []
    for r in result["results"]:
        if "response" in r and isinstance(r["response"], dict):
            tool_trace.extend(r["response"].get("tool_trace", []))
    sources_found = set()
    for t in tool_trace:
        if t.get("tool") == "search_knowledge":
            for item in t.get("result", {}).get("results", []):
                sources_found.add(item["document_id"])
    expected_sources = set()
    for step in case["steps"]:
        expected_sources.update(step.get("expected_sources", []))
    sources_ok = expected_sources.issubset(sources_found) if expected_sources else True
    return {
        "case_id": case["case_id"],
        "facts_ok": facts_ok,
        "sources_ok": sources_ok,
        "success": facts_ok and sources_ok,
    }

def main():
    cases = load_cases()
    out = []
    for cid in SELECTED:
        case = cases[cid]
        res = run_case(case)
        eval_res = evaluate_case(case, res)
        out.append({"case": case, "raw": res, "eval": eval_res})
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    out_path = RESULTS_DIR / f"eval_{CONFIG}.json"
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    success = sum(1 for o in out if o["eval"]["success"])
    print(f"Eval done: {success}/{len(out)} scenarios fully passed. Saved to {out_path}")

if __name__ == "__main__":
    main()