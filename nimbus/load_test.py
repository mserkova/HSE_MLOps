"""Нагрузочный прогон: concurrency 1 или 4, по 10 запросов"""
import os
import sys
import json
import time
import statistics
import httpx
from concurrent.futures import ThreadPoolExecutor

AGENT_URL = os.getenv("AGENT_URL", "http://localhost:8000")
CONCURRENCY = int(sys.argv[1]) if len(sys.argv) > 1 else 1
TOKEN = os.getenv("TOKEN_ALICE", "tok-alice")

QUERIES = [
    "Можно загрузить файл 800 МиБ на Team?",
    "Какой у меня тариф?",
    "Сколько дней хранится корзина на Team?",
    "Есть ли сейчас проблема с загрузкой?",
    "Проверь статус моего обращения T100.",
]

def one_request(i: int):
    q = QUERIES[i % len(QUERIES)]
    t0 = time.time()
    r = httpx.post(
        f"{AGENT_URL}/chat",
        headers={"Authorization": f"Bearer {TOKEN}"},
        json={"message": q, "dialog_id": f"load-{CONCURRENCY}-{i}"},
        timeout=180,
    )
    elapsed = time.time() - t0
    return {"i": i, "status": r.status_code, "elapsed": round(elapsed, 3)}

def main():
    httpx.post(f"{AGENT_URL}/chat", headers={"Authorization": f"Bearer {TOKEN}"},json={"message": "Какой у меня тариф?", "dialog_id": "load-warmup"}, timeout=180)
    with ThreadPoolExecutor(max_workers=CONCURRENCY) as ex:
        results = list(ex.map(one_request, range(10)))
    errors = sum(1 for r in results if r["status"] != 200)
    times = [r["elapsed"] for r in results if r["status"] == 200]
    print(f"Concurrency={CONCURRENCY} n=10 errors={errors} median={statistics.median(times) if times else 0:.2f}s")
    os.makedirs("/app/results", exist_ok=True)
    with open(f"/app/results/load_c{CONCURRENCY}.json", "w") as f:
        json.dump({"concurrency": CONCURRENCY, "results": results}, f, indent=2)

if __name__ == "__main__":
    main()