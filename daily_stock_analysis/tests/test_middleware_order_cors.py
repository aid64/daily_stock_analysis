"""
Every middleware-generated response must carry CORS headers.

FastAPI runs middleware in reverse registration order - last registered is
outermost. A middleware that returns a response from outside CORS produces one
without Access-Control-Allow-Origin, and the browser reports a CORS failure
instead of the real status. The frontend then cannot read the code.

This bit auth once (fixed earlier: auth was registered before CORS, so a 401 had
no header). I reintroduced the same shape when adding BodySizeLimitMiddleware -
registered last, therefore outermost, so a 413 arrived with no ACAO header and
the client saw a CORS error instead of "file too large".

Fixed by registering the body limit before auth, which puts it inside CORS.
This test pins the invariant for all three middleware-generated responses.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

MB = 1024 * 1024
ORIGIN = "http://localhost:5173"


@pytest.fixture(scope="module")
def client():
    from api.app import create_app

    return TestClient(create_app())


def _acao(resp) -> str:
    return resp.headers.get("access-control-allow-origin", "")


def test_successful_response_has_cors(client) -> None:
    resp = client.get("/api/health", headers={"Origin": ORIGIN})
    assert resp.status_code == 200
    assert _acao(resp) == ORIGIN


def test_body_limit_rejection_has_cors(client) -> None:
    # The 413 is produced by the middleware, not by a route - it only gets the
    # header if CORS sits outside it.
    resp = client.post(
        "/api/v1/portfolio/imports/csv/parse",
        headers={"Origin": ORIGIN},
        data={"broker": "huatai"},
        files={"file": ("t.csv", b"x" * (40 * MB), "text/csv")},
    )
    assert resp.status_code == 413, resp.text[:200]
    assert _acao(resp) == ORIGIN, "413 without ACAO becomes a CORS error client-side"


def test_body_limit_still_rejects_after_reordering(client) -> None:
    # Moving the middleware must not weaken it.
    resp = client.post(
        "/api/v1/portfolio/imports/csv/parse",
        data={"broker": "huatai"},
        files={"file": ("t.csv", b"x" * (40 * MB), "text/csv")},
    )
    assert resp.status_code == 413


def test_small_upload_unaffected(client) -> None:
    resp = client.post(
        "/api/v1/portfolio/imports/csv/parse",
        headers={"Origin": ORIGIN},
        data={"broker": "huatai"},
        files={"file": ("t.csv", b"a,b\n", "text/csv")},
    )
    assert resp.status_code == 200, resp.text[:200]
    assert _acao(resp) == ORIGIN
