import os
import json
import redis

REDIS_HOST = os.environ.get("REDIS_HOST", "redis")
REDIS_PORT = int(os.environ.get("REDIS_PORT", 6379))
CACHE_TTL_SECONDS = 60

client = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, decode_responses=True)


def cache_key_for_query(query: str, trial_phase: str | None = None) -> str:
    normalized_query = query.strip().lower()
    normalized_phase = "*" if trial_phase is None else trial_phase.strip().lower()
    return f"search:{normalized_query}:phase:{normalized_phase}"


def get_cached(query: str, trial_phase: str | None = None):
    raw = client.get(cache_key_for_query(query, trial_phase))
    if raw is None:
        return None
    return json.loads(raw)


def set_cached(query: str, results: list[dict], trial_phase: str | None = None) -> None:
    client.setex(
        cache_key_for_query(query, trial_phase),
        CACHE_TTL_SECONDS,
        json.dumps(results, default=str),
    )