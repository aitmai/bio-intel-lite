"""
Integration tests — run these AFTER `docker compose up -d` and once all
containers report healthy (see MANUAL_RUN.md). These hit the real stack
through Traefik on http://localhost, not mocks.

Run with:  pytest -v
"""
import requests

BASE_URL = "http://localhost"
DEMO_USER = {"username": "demo", "password": "demo123"}


def get_token():
    r = requests.post(f"{BASE_URL}/token", json=DEMO_USER, timeout=10)
    assert r.status_code == 200, f"login failed: {r.status_code} {r.text}"
    return r.json()["access_token"]


def test_health():
    r = requests.get(f"{BASE_URL}/health", timeout=10)
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_login_success():
    r = requests.post(f"{BASE_URL}/token", json=DEMO_USER, timeout=10)
    assert r.status_code == 200
    body = r.json()
    assert "access_token" in body
    assert body["token_type"] == "bearer"


def test_login_wrong_password_returns_401():
    r = requests.post(
        f"{BASE_URL}/token",
        json={"username": "demo", "password": "wrong-password"},
        timeout=10,
    )
    assert r.status_code == 401


def test_search_without_token_returns_401():
    r = requests.get(f"{BASE_URL}/search", params={"q": "lung"}, timeout=10)
    assert r.status_code == 401


def test_search_with_malformed_token_returns_401():
    r = requests.get(
        f"{BASE_URL}/search",
        params={"q": "lung"},
        headers={"Authorization": "Bearer not-a-real-token"},
        timeout=10,
    )
    assert r.status_code == 401


def test_search_empty_query_returns_empty_results_not_error():
    token = get_token()
    r = requests.get(
        f"{BASE_URL}/search",
        params={"q": "zzz_no_such_drug_zzz"},
        headers={"Authorization": f"Bearer {token}"},
        timeout=10,
    )
    assert r.status_code == 200
    assert r.json()["results"] == []


def test_search_first_call_served_by_replica_second_call_served_by_cache():
    token = get_token()
    headers = {"Authorization": f"Bearer {token}"}

    # First call: cache is empty (or already warm from a previous test run —
    # either way it must succeed and return real results for a seeded term)
    r1 = requests.get(f"{BASE_URL}/search", params={"q": "lung"}, headers=headers, timeout=10)
    assert r1.status_code == 200
    assert len(r1.json()["results"]) >= 1

    # Second call: must be a cache hit
    r2 = requests.get(f"{BASE_URL}/search", params={"q": "lung"}, headers=headers, timeout=10)
    assert r2.status_code == 200
    assert r2.json()["source"] == "cache"


def test_create_document_requires_auth():
    r = requests.post(
        f"{BASE_URL}/documents",
        json={
            "drug_name": "TestDrug",
            "trial_phase": "Phase 1",
            "company": "TestCo",
            "indication": "Test indication",
        },
        timeout=10,
    )
    assert r.status_code == 401


def test_create_document_then_find_it_via_search():
    token = get_token()
    headers = {"Authorization": f"Bearer {token}"}

    r = requests.post(
        f"{BASE_URL}/documents",
        json={
            "drug_name": "Zorvatide",
            "trial_phase": "Phase 1",
            "company": "PytestPharma",
            "indication": "Integration testing syndrome",
        },
        headers=headers,
        timeout=10,
    )
    assert r.status_code == 200
    assert "id" in r.json()

    # Search for it — this term won't be cached yet, so it must come from
    # the replica, proving replication actually caught up.
    r2 = requests.get(
        f"{BASE_URL}/search",
        params={"q": "Zorvatide"},
        headers=headers,
        timeout=10,
    )
    assert r2.status_code == 200
    assert r2.json()["source"] == "replica"
    assert len(r2.json()["results"]) == 1
