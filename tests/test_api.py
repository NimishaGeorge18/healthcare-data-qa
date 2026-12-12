import json


def claude_reply(sql: str) -> str:
    """Build a JSON reply in the format Claude is supposed to use."""
    return json.dumps({"sql": sql, "explanation": "Test query.", "tables_used": ["patients"]})


def test_valid_question_returns_results(api):
    client, fake = api([claude_reply("SELECT COUNT(*) AS total FROM patients")])

    response = client.post("/query", json={"question": "How many patients are there?"})

    assert response.status_code == 200
    body = response.json()
    assert body["columns"] == ["total"]
    assert body["rows"] == [[600]]
    assert body["attempts"] == 1
    assert fake.calls == 1

def test_invalid_output_is_retried_then_succeeds(api):
    client, fake = api([
        "Sure! Here is your query.",                             # attempt 1: not JSON
        claude_reply("SELECT COUNT(*) AS total FROM patients"),  # attempt 2: good
    ])

    response = client.post("/query", json={"question": "How many patients are there?"})

    assert response.status_code == 200
    assert response.json()["attempts"] == 2
    assert fake.calls == 2


def test_invalid_output_twice_returns_clear_error(api):
    client, fake = api(["not json", "still not json"])

    response = client.post("/query", json={"question": "How many patients are there?"})

    assert response.status_code == 502
    assert response.json()["error"] == "query_failed"
    assert fake.calls == 2

def test_unsafe_sql_is_blocked_without_retry(api):
    client, fake = api([claude_reply("DROP TABLE patients")])

    response = client.post("/query", json={"question": "Remove all patients"})

    assert response.status_code == 400
    assert response.json()["error"] == "unsafe_sql"
    assert fake.calls == 1


def test_empty_results(api):
    client, fake = api([claude_reply("SELECT * FROM patients WHERE sex = 'X'")])

    response = client.post("/query", json={"question": "List patients with sex X"})

    assert response.status_code == 200
    body = response.json()
    assert body["rows"] == []
    assert body["row_count"] == 0


def test_phi_is_blocked_before_calling_claude(api):
    client, fake = api([])

    response = client.post("/query", json={"question": "Visits for SSN 123-45-6789?"})

    assert response.status_code == 400
    assert response.json()["error"] == "phi_detected"
    assert fake.calls == 0