import re

FORBIDDEN_KEYWORDS = [
    "INSERT", "UPDATE", "DELETE", "DROP", "ALTER", "CREATE",
    "REPLACE", "ATTACH", "DETACH", "PRAGMA", "VACUUM", "REINDEX",
]

FORBIDDEN_PATTERN = re.compile(
    r"\b(" + "|".join(FORBIDDEN_KEYWORDS) + r")\b", re.IGNORECASE
)


class UnsafeSQLError(ValueError):
    """Raised when SQL is not a safe, read-only query."""


def check_sql_is_safe(sql: str) -> str:
    """Return the cleaned SQL if it is safe, otherwise raise UnsafeSQLError."""
    cleaned = sql.strip().rstrip(";").strip()

    if not cleaned:
        raise UnsafeSQLError("SQL is empty.")

    if ";" in cleaned:
        raise UnsafeSQLError("Only a single SQL statement is allowed.")

    first_word = cleaned.split()[0].upper()
    if first_word not in ("SELECT", "WITH"):
        raise UnsafeSQLError(f"Only SELECT queries are allowed, got '{first_word}'.")

    match = FORBIDDEN_PATTERN.search(cleaned)
    if match:
        raise UnsafeSQLError(f"Forbidden keyword '{match.group(1).upper()}' found.")

    return cleaned