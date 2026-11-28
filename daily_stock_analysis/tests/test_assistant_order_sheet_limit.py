"""
The order-sheet list endpoint must bound its limit.

limit had a lower clamp only: max(1, limit). Measured against a live app:

  ?limit=1       200, 1 sheet
  ?limit=1000    200, 57 sheets (all of them)
  ?limit=100000  200, 57 sheets

57 directories today is harmless. Order sheets accumulate one directory per
trading day, so this is 250+ a year and grows without bound - and the whole list
is built by walking every matching directory and parsing each JSON file inside it.

Now Query(ge=1, le=100). Note this endpoint already refused to go negative on its
own (max(1, ...) turned -1 into 1 and the slice returned nothing), so the actual
defect was only the missing ceiling.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient


@pytest.fixture(scope="module")
def client():
    from api.app import create_app

    return TestClient(create_app())


@pytest.mark.parametrize("value", [1, 10, 100])
def test_accepts_valid_limits(client, value) -> None:
    resp = client.get(f"/api/v1/assistant/order-sheets?limit={value}")
    assert resp.status_code == 200, resp.text[:200]
    assert len(resp.json().get("sheets", [])) <= value


@pytest.mark.parametrize("value", [0, -1, 101, 1000, 100000])
def test_rejects_out_of_range(client, value) -> None:
    resp = client.get(f"/api/v1/assistant/order-sheets?limit={value}")
    assert resp.status_code == 422, resp.text[:200]
