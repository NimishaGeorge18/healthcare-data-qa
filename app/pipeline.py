import sqlite3

from pydantic import ValidationError

from app.db import get_schema, run_query
from app.llm import ask_claude, build_system_prompt
from app.models import LLMSQLOutput, QueryResponse
from app.phi_check import check_question_for_phi
from app.sql_safety import check_sql_is_safe

MAX_ATTEMPTS = 2  # the first try + one retry


class QueryFailedError(Exception):
    """Raised when Claude could not produce a working query after all attempts."""


def answer_question(question: str, client) -> QueryResponse:
    """Turn a plain-English question into SQL, run it, and return the results."""
    check_question_for_phi(question)
    system_prompt = build_system_prompt(get_schema())

    previous_output = None
    last_error = None

    for attempt in range(1, MAX_ATTEMPTS + 1):
        raw_output = ask_claude(
            client, system_prompt, question,
            previous_output=previous_output, error=last_error,
        )
        try:
            llm_output = LLMSQLOutput.model_validate_json(raw_output)
            sql = check_sql_is_safe(llm_output.sql)
            columns, rows = run_query(sql)
        except (ValidationError, sqlite3.Error) as e:
            previous_output = raw_output
            last_error = str(e)
            continue

        return QueryResponse(
            question=question,
            sql=sql,
            explanation=llm_output.explanation,
            tables_used=llm_output.tables_used,
            columns=columns,
            rows=rows,
            row_count=len(rows),
            attempts=attempt,
        )

    raise QueryFailedError(
        f"Could not produce a working query after {MAX_ATTEMPTS} attempts. "
        f"Last error: {last_error}"
    )