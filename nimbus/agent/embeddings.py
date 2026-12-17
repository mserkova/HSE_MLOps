import os
import httpx

EMBEDDING_BASE_URL = os.getenv("EMBEDDING_BASE_URL", "http://host.docker.internal:8080/v1")
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "bge-m3")

def embed_texts(texts: list[str]) -> list[list[float]]:
    r = httpx.post(
        f"{EMBEDDING_BASE_URL}/embeddings",
        json={"model": EMBEDDING_MODEL, "input": texts},
        timeout=60,
    )
    r.raise_for_status()
    data = r.json()["data"]
    return [item["embedding"] for item in data]