from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.db import DB_PATH
from app.llm import get_client
from app.main import app
from scripts.generate_data import build_database


class FakeClaude:
    """Stands in for the real Anthropic client. Returns prepared replies in order."""

    def __init__(self, replies):
        self.replies = list(replies)
        self.calls = 0
        self.messages = self  # so fake.messages.create(...) works like the real client

    def create(self, **kwargs):
        self.calls += 1
        text = self.replies.pop(0)
        return SimpleNamespace(content=[SimpleNamespace(text=text)])


@pytest.fixture(scope="session", autouse=True)
def database():
    """Make sure the synthetic database exists before any test runs."""
    if not DB_PATH.exists():
        build_database()


@pytest.fixture
def api():
    """Give a test an API client whose 'Claude' returns the replies the test chooses."""

    def make(replies):
        fake = FakeClaude(replies)
        app.dependency_overrides[get_client] = lambda: fake
        return TestClient(app), fake

    yield make
    app.dependency_overrides.clear()