"""Evaluate how often Claude's SQL returns the same results as our reference SQL."""

import argparse
import json
from pathlib import Path
from types import SimpleNamespace

from dotenv import load_dotenv

from app.db import run_query
from app.llm import get_client
from app.pipeline import answer_question

QUESTIONS_PATH = Path(__file__).parent / "questions.json"


def normalize(rows: list[list]) -> list[tuple]:
    """Make two result sets comparable: round numbers and ignore row order."""
    cleaned = []
    for row in rows:
        cleaned.append(tuple(
            round(float(value), 2) if isinstance(value, (int, float)) else value
            for value in row
        ))
    return sorted(cleaned, key=repr)


def results_match(expected: list[list], actual: list[list]) -> bool:
    """True if both result sets contain the same rows (in any order)."""
    return normalize(expected) == normalize(actual)



class ReferenceClaude:
    """A fake Claude that always answers with the reference SQL.

    Used for --self-check: it should score 10/10. If it doesn't,
    the eval itself has a bug.
    """

    def __init__(self, questions):
        self.answers = {q["question"]: q["reference_sql"] for q in questions}
        self.messages = self

    def create(self, messages, **kwargs):
        sql = self.answers[messages[0]["content"]]
        reply = json.dumps({"sql": sql, "explanation": "Reference query.", "tables_used": ["encounters"]})
        return SimpleNamespace(content=[SimpleNamespace(text=reply)])


def run_eval(client, questions) -> int:
    """Ask every question, compare with the reference results, and print a report."""
    correct = 0
    for i, item in enumerate(questions, 1):
        _, expected = run_query(item["reference_sql"])
        try:
            result = answer_question(item["question"], client)
            passed = results_match(expected, result.rows)
            detail = f"Claude's SQL: {result.sql}"
        except Exception as e:  # one failing question shouldn't stop the whole eval
            passed = False
            detail = f"Error: {type(e).__name__}: {e}"

        correct += passed
        print(f"{'PASS' if passed else 'FAIL'}  {i:>2}. {item['question']}")
        if not passed:
            print(f"          {detail}")

    print(f"\nScore: {correct}/{len(questions)}")
    return correct


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate Claude's SQL on the test questions.")
    parser.add_argument("--self-check", action="store_true",
                        help="Use the reference SQL instead of Claude (free, should score 10/10).")
    args = parser.parse_args()

    questions = json.loads(QUESTIONS_PATH.read_text())
    if args.self_check:
        client = ReferenceClaude(questions)
    else:
        load_dotenv()
        client = get_client()
    run_eval(client, questions)


if __name__ == "__main__":
    main()
