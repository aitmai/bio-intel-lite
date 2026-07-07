import os
import json
import redis

REDIS_HOST = os.environ.get("REDIS_HOST", "redis")
REDIS_PORT = int(os.environ.get("REDIS_PORT", 6379))
CACHE_TTL_SECONDS = 60

client = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, decode_responses=True)


def cache_key_for_query(query: str) -> str:
    return f"search:{query.strip().lower()}"


def get_cached(query: str):
    raw = client.get(cache_key_for_query(query))
    if raw is None:
        return None
    return json.loads(raw)


def set_cached(query: str, results: list[dict]) -> None:
    client.setex(cache_key_for_query(query), CACHE_TTL_SECONDS, json.dumps(results, default=str))
