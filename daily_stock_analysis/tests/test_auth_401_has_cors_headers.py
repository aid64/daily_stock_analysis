"""A rejected request must still carry CORS headers.

FastAPI runs middleware in reverse registration order. app.py registered
CORSMiddleware first and AuthMiddleware second, so Auth sat outermost and its
401 short-circuit never passed through CORS - the response had no
Access-Control-Allow-Origin. Browsers then surface a CORS failure instead of
the 401, so the web client cannot tell "not logged in" from "network broken"
and never redirects to the login page.

Registration order is now Auth then CORS, putting CORS outermost.
"""

from __future__ import annotations

from unittest.mock import patch

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.testclient import TestClient

from api.middlewares.auth import AuthMiddleware

ORIGIN = "http://localhost:5173"


def _client() -> TestClient:
    app = FastAPI()
    # Same order as api/app.py: auth first, cors second.
    app.add_middleware(AuthMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[ORIGIN],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/api/v1/config")
    def _config():
        return {"ok": True}

    return TestClient(app)


def test_unauthorized_response_carries_cors_origin():
    with patch("api.middlewares.auth.is_auth_enabled", return_value=True):
        response = _client().get("/api/v1/config", headers={"Origin": ORIGIN})

    assert response.status_code == 401
    assert response.headers.get("access-control-allow-origin") == ORIGIN


def test_authorized_response_still_carries_cors_origin():
    with patch("api.middlewares.auth.is_auth_enabled", return_value=False):
        response = _client().get("/api/v1/config", headers={"Origin": ORIGIN})

    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == ORIGIN


def test_auth_disabled_does_not_block():
    with patch("api.middlewares.auth.is_auth_enabled", return_value=False):
        response = _client().get("/api/v1/config")
    assert response.status_code == 200
