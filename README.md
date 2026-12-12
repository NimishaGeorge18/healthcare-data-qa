# Healthcare Data Q&A

A natural-language-to-SQL API for hospital data. Ask a question in plain English, and the API uses Claude to write a SQL query, checks that the query is safe, runs it on a local SQLite database, and returns the results.

```
POST /query
{"question": "How many 30-day readmissions were there in 2025, by department?"}
```

Built with **Python, FastAPI, Pydantic v2, SQLite, the Anthropic Python SDK, and pytest**. All data is synthetic. No real patient data is used.

---

## Who it's for

Hospital staff who need numbers but don't write SQL: quality teams tracking readmissions, department managers checking volumes, finance teams looking at charges. Today these requests often wait in an analyst's queue. This API answers them directly.

It answers **aggregate operational questions** (counts, averages, trends). It is not a patient-facing tool.

---

## How it works

```
  Client                     This API (FastAPI, runs locally)              Claude API
    │                                                                        (Anthropic)
    │  POST /query {question}
    │──────────────────────────►│
    │                           │ 1. Validate request (Pydantic)
    │                           │ 2. PHI screen: block SSNs, phones, emails
    │                           │
    │                           │ 3. question + database schema ───────────►│
    │                           │◄──────────── JSON {sql, explanation,      │
    │                           │                    tables_used}           │
    │                           │
    │                           │ 4. Validate JSON shape (Pydantic)
    │                           │ 5. SQL safety check (single SELECT only)
    │                           │ 6. Run SQL on SQLite, opened read-only
    │                           │
    │                           │    If step 4 or 6 fails: retry once, sending
    │                           │    Claude its previous output + the error
    │                           │
    │◄──────────────────────────│ 7. Return results (or a clear error)
```

Every failure is logged to the console and to `app.log`.

---

## Design decisions

**The LLM's output is treated as untrusted input.** Claude is very good at writing SQL from a schema, but it can hallucinate columns, break the requested format, or be manipulated by a crafted question. So every reply goes through checks before anything runs.

**Defense in depth for SQL safety.** Two independent layers:
1. A text check that rejects anything that isn't a single `SELECT` (or `WITH ... SELECT`), including stacked statements (`SELECT 1; DROP ...`) and modifying keywords anywhere in the query (`WITH x AS (...) DELETE ...`).
2. The database connection is opened in SQLite read-only mode (`mode=ro`), so the database itself refuses any write, even if something got past layer 1.

**Retry with feedback, capped at one.** If Claude's reply fails validation or the SQL errors (e.g. `no such column`), the app sends Claude its previous reply plus the exact error and asks for a fix. This works much better than a blind retry. Unsafe SQL is **not** retried: it's blocked immediately, since a second attempt would only give a manipulation attempt another try.

**Privacy by design.** Only the user's question and the database **schema** (table and column names) are sent to Claude. Query results never leave the machine: the SQL runs locally on SQLite.

**PHI screening before the LLM call.** The user's question is the one thing that does leave the machine, so the app checks it for common identifiers (SSNs, phone numbers, emails) and **blocks** the request if one is found, without calling Claude. It fails closed, and the error message names only the identifier *type*, so PHI doesn't end up in logs. The question text itself is never logged.

**Business definitions live in the prompt.** "Readmission" is ambiguous: counted by which year? attributed to which department? The system prompt defines it precisely: an inpatient admission 1–30 days after an earlier inpatient discharge for the same patient, counted under the earlier encounter's department and discharge year. Ambiguous definitions are a major source of NL-to-SQL errors.

**Why synthetic data?**
- **Privacy:** no PHI, so nothing sensitive is ever sent to an external API or committed to GitHub.
- **Control:** the schema was designed to include the cases worth testing, such as 30-day readmissions across related tables.
- **Known ground truth:** the generator uses a fixed random seed, so the database is identical on every machine and the evaluation has fixed, verifiable expected answers.

---

## The data

`scripts/generate_data.py` builds a synthetic hospital database (seed `42`, standard library only):

| Table | Rows | Contents |
|---|---|---|
| `patients` | 600 | sex, birth date, insurance type |
| `encounters` | 1,316 | inpatient / emergency / outpatient visits, dates, department, diagnosis, charge |
| `departments` | 8 | Cardiology, Pulmonology, Internal Medicine, ... |
| `diagnoses` | 14 | ICD-10-CM style codes (e.g. `I50.9` heart failure) |

Each patient's visits are generated as a non-overlapping timeline, with 30-day readmissions built in at diagnosis-dependent rates (higher for heart failure, COPD and sepsis). There are no names, addresses or SSNs.

---

## Project structure

```
healthcare-data-qa/
├── app/
│   ├── main.py          # FastAPI app: /health, /query, error responses, logging setup
│   ├── pipeline.py      # The flow: PHI check → Claude → validate → safety → run, with retry
│   ├── llm.py           # System prompt and the Claude API call
│   ├── models.py        # Pydantic models: request, LLM output, responses
│   ├── sql_safety.py    # Read-only SQL check
│   ├── phi_check.py     # Blocks questions containing SSNs, phones, emails
│   └── db.py            # Read-only SQLite connection, schema reader, query runner
├── scripts/
│   └── generate_data.py # Synthetic data generator
├── tests/               # pytest suite (Claude is mocked)
├── eval/
│   ├── questions.json   # 10 questions with hand-written reference SQL
│   └── run_eval.py      # Execution-accuracy evaluation
├── requirements.txt
└── .env.example
```

---

## Running it

**Requirements:** Python 3.11+ and an [Anthropic API key](https://platform.claude.com) (only needed for live queries and the live evaluation; the tests don't need one).

```bash
git clone https://github.com/NimishaGeorge18/healthcare-data-qa.git
cd healthcare-data-qa

python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env              # then put your key in .env
python scripts/generate_data.py   # builds data/healthcare.db

uvicorn app.main:app --reload
```

Open **http://127.0.0.1:8000/docs** for the interactive API docs, where you can send questions from the browser.

The model defaults to `claude-haiku-5-5`. To use another model, set `ANTHROPIC_MODEL` in `.env`.

---

## API

### `GET /health`

```json
{"status": "ok"}
```

### `POST /query`

**Request**
```bash
curl -X POST http://127.0.0.1:8000/query \
  -H "Content-Type: application/json" \
  -d '{"question": "How many 30-day readmissions were there in 2025, by department?"}'
```

**Response `200`** (illustrative: the SQL and explanation come from Claude and vary between runs; the numbers are this dataset's real answer)
```json
{
  "question": "How many 30-day readmissions were there in 2025, by department?",
  "sql": "SELECT d.name AS department, COUNT(DISTINCT e1.encounter_id) AS readmissions FROM encounters e1 JOIN encounters e2 ON ... GROUP BY d.name ORDER BY readmissions DESC",
  "explanation": "Counts inpatient stays in 2025 that were followed by another inpatient admission within 30 days, grouped by department.",
  "tables_used": ["encounters", "departments"],
  "columns": ["department", "readmissions"],
  "rows": [["Cardiology", 7], ["Pulmonology", 7], ["Internal Medicine", 6], ["General Surgery", 4],
           ["Psychiatry", 2], ["Neurology", 1], ["Orthopedics", 1]],
  "row_count": 7,
  "attempts": 1
}
```

**Error responses**

| Status | `error` | When |
|---|---|---|
| `422` | (FastAPI default) | Question missing, shorter than 3 or longer than 500 characters |
| `400` | `phi_detected` | Question contains an SSN, phone number, or email. Claude is not called. |
| `400` | `unsafe_sql` | Claude produced SQL that isn't a single read-only SELECT |
| `502` | `query_failed` | Claude's output failed validation or the SQL errored, twice |
| `503` | `llm_unavailable` | The Claude API couldn't be reached (network, key, or billing). Details go to the log, not the user. |

Example:
```json
// POST /query {"question": "How many visits for SSN 123-45-6789?"}  →  400
{
  "error": "phi_detected",
  "message": "Your question appears to contain personal identifiers (SSN). Please remove them and ask again."
}
```

---

## Tests

```bash
pytest -v
```

8 tests. The Claude client is replaced with a fake through FastAPI's `dependency_overrides`, so the suite needs no API key, costs nothing, runs in milliseconds, and is deterministic. The fake also counts its calls, which lets the tests prove that blocked questions never reach the LLM and that retries are capped.

| Test | Checks |
|---|---|
| `test_valid_question_returns_results` | Happy path: correct columns, rows from the real database, 1 attempt |
| `test_invalid_output_is_retried_then_succeeds` | Non-JSON reply → retry → success, `attempts == 2` |
| `test_invalid_output_twice_returns_clear_error` | Two bad replies → `502`, exactly 2 calls |
| `test_unsafe_sql_is_blocked_without_retry` | `DROP TABLE` → `400 unsafe_sql`, exactly 1 call |
| `test_empty_results` | No matching rows → `200` with `rows: []` |
| `test_phi_is_blocked_before_calling_claude` | SSN in question → `400 phi_detected`, 0 calls |
| `test_select_is_allowed` / `test_drop_is_blocked` | SQL safety check |

---

## Evaluation

`eval/questions.json` holds 10 questions, from simple counts to the 30-day readmission join, each with a hand-written reference query. `eval/run_eval.py` sends each question through the full pipeline and compares **results, not SQL text** (execution accuracy), since different queries can be equally correct. Numbers are rounded and row order is ignored; column names are ignored.

```bash
python -m eval.run_eval --self-check   # free: uses the reference SQL as a fake "Claude" → must score 10/10
python -m eval.run_eval                # live: calls Claude (about 10–20 API calls)
```

The self-check verifies the evaluation itself: if the reference answers didn't score 10/10, the bug would be in the harness, not the model.

**Status:** the self-check passes 10/10. **The live evaluation against Claude has not been run yet.**

---

## Limitations

- **Not for real PHI as-is.** There is no authentication, no role-based access, and no audit log. Any caller can query any table, including individual-level rows (e.g. one patient's visit dates). With real data, HIPAA's "minimum necessary" principle would require the measures listed under future improvements, and PHI could only be sent to an LLM vendor under a Business Associate Agreement (BAA).
- **PHI screening is pattern-based.** It catches SSNs, phone numbers and emails, not names or free-text descriptions. Whatever else the user types is sent to Claude.
- **The keyword safety check can have false positives**, e.g. a search for the word "replace" inside a string. The read-only connection is the real guarantee; the keyword check gives early, clear errors.
- **Single-turn only.** Each question is independent; there's no conversation memory ("and what about December?").
- **Small schema.** The full schema fits in the prompt. A large warehouse would need retrieval of only the relevant tables.
- **Small, strict evaluation.** 10 questions is enough to catch regressions, not to make strong accuracy claims. A correct answer with an extra column is marked wrong.
- **Relative dates are ambiguous.** "Last month" depends on today's date, but the data covers 2024–2025.

---

## Future improvements

- **Access control:** authentication, roles, and audit logging of who asked what
- **De-identified views:** expose age instead of birth date, no patient IDs, and suppress very small counts that could identify someone
- **Stronger PHI detection:** a dedicated tool such as [Microsoft Presidio](https://github.com/microsoft/presidio) to detect names and other identifiers
- **More realistic data:** [Synthea](https://github.com/synthetichealth/synthea), an open-source synthetic patient generator. Because the schema is read from the database, switching datasets mainly means updating the eval questions
- **Bigger evaluation:** more questions, and comparing models (e.g. Haiku vs. Sonnet) on accuracy, cost and latency
- **Front end:** a simple chat page or Streamlit app on top of the API

