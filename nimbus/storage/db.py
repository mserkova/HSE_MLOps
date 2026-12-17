import os
import psycopg
from psycopg.rows import dict_row
from pathlib import Path

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://nimbus:nimbus@db:5432/nimbusdesk")

def get_conn():
    return psycopg.connect(DATABASE_URL, row_factory=dict_row)

def init_schema():
    schema_path = Path(__file__).parent / "schema.sql"
    sql = schema_path.read_text(encoding="utf-8")
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(sql)
        conn.commit()