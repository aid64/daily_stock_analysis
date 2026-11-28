"""
Chat history endpoints must reject absurd limit values.

Both limit parameters were plain ints with no bound. Measured against a live app:

  ?limit=5       200, 5 rows
  ?limit=100000  200, 119 rows (everything)
  ?limit=-1      200, 119 rows (everything)

SQLite treats a negative LIMIT as unlimited, so -1 was the cheapest way to ask for
the whole table - every message row of a session serialized into one response.

Now Query(ge=1, le=N): 201 and 0 and -1 are rejected with 422.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient


@pytest.fixture(scope="module")
def client():
    from api.app import create_app

    return TestClient(create_app())


@pytest.mark.parametrize("value", [5, 50, 200])
def test_session_limit_accepts_valid_values(client, value) -> None:
    resp = client.get(f"/api/v1/agent/chat/sessions?limit={value}")
    assert resp.status_code == 200, resp.text[:200]


@pytest.mark.parametrize("value", [0, -1, 201, 100000])
def test_session_limit_rejects_out_of_range(client, value) -> None:
    resp = client.get(f"/api/v1/agent/chat/sessions?limit={value}")
    assert resp.status_code == 422, resp.text[:200]


@pytest.mark.parametrize("value", [0, -1, 501])
def test_message_limit_rejects_out_of_range(client, value) -> None:
    resp = client.get(f"/api/v1/agent/chat/sessions/any?limit={value}")
    assert resp.status_code == 422, resp.text[:200]


def test_huge_limit_no_longer_returns_everything(client) -> None:
    resp = client.get("/api/v1/agent/chat/sessions?limit=100000")
    assert resp.status_code == 422
