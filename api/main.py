import os
import time
import logging

from fastapi import FastAPI, Depends, HTTPException
from pydantic import BaseModel

import auth
import db
import cache

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("bio-intel-lite")

INSTANCE_NAME = os.environ.get("INSTANCE_NAME", "unknown")

app = FastAPI(title="BioIntel Lite")


class LoginRequest(BaseModel):
    username: str
    password: str


class DocumentIn(BaseModel):
    drug_name: str
    trial_phase: str
    company: str
    indication: str


@app.get("/health")
def health():
    return {"status": "ok", "instance": INSTANCE_NAME}


@app.post("/token")
def login(body: LoginRequest):
    if not auth.verify_credentials(body.username, body.password):
        raise HTTPException(status_code=401, detail="Invalid username or password")
    return {"access_token": auth.create_token(body.username), "token_type": "bearer"}


@app.post("/documents")
def create_document(doc: DocumentIn, user: str = Depends(auth.require_auth)):
    doc_id = db.insert_document(doc.drug_name, doc.trial_phase, doc.company, doc.indication)
    logger.info("[%s] user=%s WROTE document id=%s to PRIMARY", INSTANCE_NAME, user, doc_id)
    return {"id": doc_id, "status": "created"}


@app.get("/search")
def search(q: str, user: str = Depends(auth.require_auth)):
    start = time.perf_counter()

    cached_results = cache.get_cached(q)
    if cached_results is not None:
        took_ms = round((time.perf_counter() - start) * 1000, 2)
        logger.info("[%s] user=%s query=%r CACHE HIT (took %sms)", INSTANCE_NAME, user, q, took_ms)
        return {
            "served_by_instance": INSTANCE_NAME,
            "source": "cache",
            "took_ms": took_ms,
            "results": cached_results,
        }

    results = db.search_documents(q)
    cache.set_cached(q, results)
    took_ms = round((time.perf_counter() - start) * 1000, 2)
    logger.info(
        "[%s] user=%s query=%r CACHE MISS - served by REPLICA (host=%s) (took %sms)",
        INSTANCE_NAME, user, q, os.environ["POSTGRES_REPLICA_HOST"], took_ms,
    )
    return {
        "served_by_instance": INSTANCE_NAME,
        "source": "replica",
        "took_ms": took_ms,
        "results": results,
    }
