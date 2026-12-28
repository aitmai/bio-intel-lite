import os
import psycopg2
import psycopg2.extras

POSTGRES_USER = os.environ["POSTGRES_USER"]
POSTGRES_PASSWORD = os.environ["POSTGRES_PASSWORD"]
POSTGRES_DB = os.environ["POSTGRES_DB"]

PRIMARY_HOST = os.environ["POSTGRES_PRIMARY_HOST"]
REPLICA_HOST = os.environ["POSTGRES_REPLICA_HOST"]


def _connect(host: str):
    return psycopg2.connect(
        host=host,
        port=5432,
        user=POSTGRES_USER,
        password=POSTGRES_PASSWORD,
        dbname=POSTGRES_DB,
    )


def insert_document(drug_name: str, trial_phase: str, company: str, indication: str) -> int:
    """Writes always go to the primary."""
    conn = _connect(PRIMARY_HOST)
    try:
        with conn, conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO biodocs (drug_name, trial_phase, company, indication)
                VALUES (%s, %s, %s, %s)
                RETURNING id
                """,
                (drug_name, trial_phase, company, indication),
            )
            return cur.fetchone()[0]
    finally:
        conn.close()


def search_documents(query: str, trial_phase: str | None = None) -> list[dict]:
    """Reads always go to the replica; trial_phase is an optional exact match."""
    conn = _connect(REPLICA_HOST)
    try:
        with conn, conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(
                """
                SELECT id, drug_name, trial_phase, company, indication, created_at
                FROM biodocs
                WHERE (
                    drug_name ILIKE %(q)s
                    OR company ILIKE %(q)s
                    OR indication ILIKE %(q)s
                )
                  AND (
                    %(trial_phase)s IS NULL
                    OR LOWER(BTRIM(trial_phase)) = LOWER(BTRIM(%(trial_phase)s))
                  )
                ORDER BY id
                """,
                {"q": f"%{query}%", "trial_phase": trial_phase},
            )
            rows = cur.fetchall()
            return [dict(r) for r in rows]
    finally:
        conn.close()