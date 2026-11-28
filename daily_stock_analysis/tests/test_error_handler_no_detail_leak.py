"""The 500 handler must not echo exception text to the client.

ErrorHandlerMiddleware used to gate detail on logger.isEnabledFor(DEBUG).
setup_logging sets the root logger to DEBUG, and this module inherits it, so
on a live server that check was always true - every 500 carried str(exc),
which routinely contains absolute paths, library names and SQL fragments.

Log verbosity is an operator switch and must not decide what leaves the
process. general_exception_handler in the same file already returned
detail=None; this pins both to the same contract.
"""

from __future__ import annotations

import logging

from fastapi import FastAPI
from fastapi.testclient import TestClient

from api.middlewares.error_handler import ErrorHandlerMiddleware, add_error_handlers


SECRET = "SECRET_PATH=/root/.env line 42"


def _client() -> TestClient:
    app = FastAPI()
    app.add_middleware(ErrorHandlerMiddleware)
    add_error_handlers(app)

    @app.get("/boom")
    def _boom():
        raise ValueError(SECRET)

    return TestClient(app, raise_server_exceptions=False)


def test_500_response_hides_exception_text_even_at_debug():
    logger = logging.getLogger("api.middlewares.error_handler")
    previous = logger.level
    logger.setLevel(logging.DEBUG)
    try:
        assert logger.isEnabledFor(logging.DEBUG), "precondition: DEBUG must be on"
        response = _client().get("/boom")
    finally:
        logger.setLevel(previous)

    assert response.status_code == 500
    assert response.json()["detail"] is None
    assert "SECRET_PATH" not in response.text


def test_500_response_shape_is_stable():
    response = _client().get("/boom")
    body = response.json()

    assert response.status_code == 500
    assert body["error"] == "internal_error"
    assert body["message"]
    assert set(body) == {"error", "message", "detail"}
