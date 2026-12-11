from app.db import get_schema, run_query
from app.llm import ask_claude, build_system_prompt
from app.models import LLMSQLOutput, QueryResponse
from app.phi_check import check_question_for_phi
from app.sql_safety import check_sql_is_safe


def answer_question(question: str, client) -> QueryResponse:
    """Turn a plain-English question into SQL, run it, and return the results."""
    check_question_for_phi(question)
    system_prompt = build_system_prompt(get_schema())

    raw_output = ask_claude(client, system_prompt, question)
    llm_output = LLMSQLOutput.model_validate_json(raw_output)
    sql = check_sql_is_safe(llm_output.sql)
    columns, rows = run_query(sql)

    return QueryResponse(
        question=question,
        sql=sql,
        explanation=llm_output.explanation,
        tables_used=llm_output.tables_used,
        columns=columns,
        rows=rows,
        row_count=len(rows),
        attempts=1,
    )