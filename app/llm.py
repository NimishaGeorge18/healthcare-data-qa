import os

import anthropic

MODEL = os.getenv("ANTHROPIC_MODEL", "claude-haiku-5-5")

SYSTEM_PROMPT_TEMPLATE = """You are an expert SQLite analyst for a hospital.
Convert the user's question into ONE SQLite query.

Database schema:
{schema}

Rules:
1. Write a single read-only SELECT query (WITH ... SELECT is allowed). Never modify data.
2. Use only the tables and columns in the schema above.
3. Use SQLite syntax. Dates are TEXT in 'YYYY-MM-DD' format: use strftime(), date() and julianday().
4. "Admissions" means inpatient encounters, unless the question says otherwise.
5. A 30-day readmission is an inpatient encounter whose admit_date is 1 to 30 days after
   the discharge_date of an earlier inpatient encounter for the same patient. Count it under
   the earlier encounter's department and the year of the earlier encounter's discharge_date.
6. If the question does not ask for a count or total, return at most 100 rows (LIMIT 100).
7. Give result columns clear names with AS.

Respond with ONLY a JSON object. No markdown, no code fences, no other text:
{"sql": "...", "explanation": "one or two plain-English sentences", "tables_used": ["..."]}"""


def build_system_prompt(schema: str) -> str:
    """Insert the database schema into the prompt template."""
    return SYSTEM_PROMPT_TEMPLATE.replace("{schema}", schema)

def get_client() -> anthropic.Anthropic:
    """Create the real Claude client. It reads ANTHROPIC_API_KEY from the environment."""
    return anthropic.Anthropic()


def ask_claude(client, system_prompt: str, question: str,
               previous_output: str | None = None, error: str | None = None) -> str:
    """Send the question to Claude and return its raw text reply.

    On a retry, also send Claude's previous reply and the error it caused,
    so Claude can correct its own mistake.
    """
    messages = [{"role": "user", "content": question}]

    if previous_output is not None and error is not None:
        messages.append({"role": "assistant", "content": previous_output})
        messages.append({
            "role": "user",
            "content": f"Your previous reply failed with this error:\n{error}\n"
                       "Return a corrected JSON object only.",
        })

    response = client.messages.create(
        model=MODEL,
        max_tokens=1024,
        system=system_prompt,
        messages=messages,
    )
    return response.content[0].text