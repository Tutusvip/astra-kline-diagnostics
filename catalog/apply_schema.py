"""
Aplica o schema do catalogo de pecas/ferramentas num banco Postgres.
Idempotente (usa CREATE TABLE IF NOT EXISTS) -- pode rodar varias vezes
sem erro.
"""
from pathlib import Path

SCHEMA_PATH = Path(__file__).parent / "schema.sql"


def apply_schema(conn) -> None:
    schema_sql = SCHEMA_PATH.read_text(encoding="utf-8")
    with conn.cursor() as cur:
        cur.execute(schema_sql)
    conn.commit()
