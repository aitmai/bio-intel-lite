# BioIntel Lite — Biopharma Document Search & Insights API

A small API that mirrors how a company like Maven Bio actually runs at the infrastructure level: documents get **ingested rarely** (writes), but get **searched constantly** (reads) by consultants and investors. So writes go to a primary database, reads get served from a read replica and cached in Redis, traffic is load-balanced across two API containers, and nothing is reachable without a valid login. Think of it as: Postgres primary = the source of truth, Postgres replica = the "don't hammer the source of truth" copy, Redis = the sticky note you check before walking to the filing cabinet, Traefik = the receptionist routing you to whichever desk is free.

## How It Works

- **postgres-primary** — the only thing documents are ever written to.
- **postgres-replica** — streams changes from the primary via Postgres native replication; every search reads from here, never the primary.
- **redis** — caches search results for 60 seconds; a repeated query never touches the replica.
- **api1 / api2** — two identical FastAPI containers, both talking to the same primary/replica/redis.
- **traefik** — the load balancer in front of api1/api2; you never talk to api1 or api2 directly, only to Traefik on port 80.
- **JWT auth** — every `/search` and `/documents` call requires `Authorization: Bearer <token>`, obtained from `/token`.

# Clear Docker's "Interrupted" Download Stalls
# docker compose down
# docker builder prune -f
# docker compose up -d --build --pull always


## Setup

**Prerequisites:** Docker Desktop running, Git Bash (MINGW64).

```bash
cd /c/projects/python/bio-intel-lite
cp .env.example .env
```

Open `.env` and change `JWT_SECRET` to anything random if you want (not required for local testing).

## Run It

```bash
docker compose up -d --build
```

Wait for everything to report healthy:

```bash
docker compose ps
```

You want to see `postgres-primary`, `postgres-replica`, and `redis` all show `(healthy)` before continuing. First boot takes ~20-30 seconds for the replica to finish its initial sync.

**Confirm it's up:**

```bash
curl http://localhost/health
# {"status":"ok","instance":"api1"}   <- or api2, depending on which one Traefik routed you to
```

**Confirm auth is enforced:**

```bash
curl -i http://localhost/search?q=lung
# HTTP/1.1 401 Unauthorized
```

**Get a token and search:**

```bash
TOKEN=$(curl -s -X POST http://localhost/token \
  -H "Content-Type: application/json" \
  -d '{"username":"demo","password":"demo123"}' | python3 -c "import sys,json; print(json.load(sys.stdin)['access_token'])")

curl -s "http://localhost/search?q=lung" -H "Authorization: Bearer $TOKEN" | python3 -m json.tool
```

First call should show `"source": "replica"`. Run the exact same curl command again — it should now show `"source": "cache"` and a lower `took_ms`.

## Test It

```bash
pip install --break-system-packages pytest requests   # first time only
pytest -v
```

All 9 tests must pass before you consider this done. If any fail, see Troubleshooting below before assuming the code is broken — it's very often a "the stack isn't fully up yet" issue.

## Verify by hand (no test framework needed)

```bash
# 1. Confirm the replica really is a replica, not just a second primary
docker exec -it bio-postgres-replica psql -U biouser -d biointel -c "SELECT pg_is_in_recovery();"
# must return 't' (true)

# 2. Watch which container and DB source serves each request in real time
docker compose logs -f api1 api2

# 3. In another terminal, hit search twice and watch the logs above show
#    CACHE MISS -> served by REPLICA, then CACHE HIT
curl -s "http://localhost/search?q=diabetes" -H "Authorization: Bearer $TOKEN" > /dev/null
curl -s "http://localhost/search?q=diabetes" -H "Authorization: Bearer $TOKEN" > /dev/null

# 4. Confirm load balancing — run this several times, "instance" should alternate
for i in 1 2 3 4; do curl -s http://localhost/health; echo; done
```

## Troubleshooting (check these yourself before asking for help)

| Symptom | Likely cause | Fix |
|---|---|---|
| `docker compose ps` shows postgres-replica unhealthy/restarting | Replica started before primary finished init | `docker compose down -v && docker compose up -d --build` — the `-v` wipes stale volumes that can desync replication |
| `curl http://localhost/...` gets connection refused | Traefik or the APIs aren't up yet, or port 80 is taken by something else on your machine | `docker compose ps` to check status; `docker compose logs traefik` for port conflicts |
| `/token` returns 401 with demo/demo123 | `.env` wasn't copied from `.env.example`, or `DEMO_USERNAME`/`DEMO_PASSWORD` were changed | `cat .env` and confirm values, then `docker compose up -d --build` to pick up changes |
| `/search` always shows `"source": "replica"`, never `"cache"` | Redis container isn't reachable from the API containers | `docker compose logs redis`; `docker exec -it bio-redis redis-cli ping` should return `PONG` |
| pytest fails on `test_create_document_then_find_it_via_search` with empty results | Replication lag — the write hasn't reached the replica yet | Rerun the test; if it fails consistently, check `docker compose logs postgres-replica` for replication errors |
| Any container stuck restarting | Check its actual error, don't guess | `docker compose logs <service-name>` — read the last ~30 lines before doing anything else |

## Deliverable

Running `docker compose up -d --build` brings up the full stack; a `/search` request with no token returns 401; a request with a valid token returns real results and logs confirm it was served by the replica; the identical request run again is served from cache with a lower `took_ms`.

## Cost / Constraints

Runs entirely locally via Docker Desktop — **$0**, no cloud account required, no internet access needed once images are pulled.

If you ever want to deploy the real AWS-managed version of this stack (ECS, RDS w/ read replica, ElastiCache, ALB, WAF) instead of the local Docker equivalents used here:

| Path | Estimated monthly cost |
|---|---|
| New AWS account, Free Tier, ECS-on-EC2, no read replica | ~$10–15/mo (mostly WAF) |
| New AWS account, Free Tier, with read replica | ~$25/mo |
| Established account / ECS Fargate, running 24/7 | ~$80–110/mo |
