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