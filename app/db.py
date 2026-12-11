import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "healthcare.db"


def get_connection() -> sqlite3.Connection:
    """Open the database in read-only mode."""
    return sqlite3.connect(DB_PATH.as_uri() + "?mode=ro", uri=True)


def get_schema() -> str:
    """Return the CREATE TABLE statements for every table in the database."""
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT sql FROM sqlite_master WHERE type = 'table' ORDER BY name"
        ).fetchall()
    finally:
        conn.close()
    return "\n\n".join(row[0] for row in rows)

MAX_ROWS = 1000


def run_query(sql: str) -> tuple[list[str], list[list]]:
    """Run a SQL query (read-only) and return (column names, rows)."""
    conn = get_connection()
    try:
        cursor = conn.execute(sql)
        columns = [col[0] for col in cursor.description]
        rows = [list(row) for row in cursor.fetchmany(MAX_ROWS)]
    finally:
        conn.close()
    return columns, rows