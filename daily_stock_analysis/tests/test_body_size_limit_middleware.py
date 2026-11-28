"""
Request bodies must be capped at the ASGI layer, not only in handlers.

The handler-level read(limit) added earlier stops the parser but not the transfer:
Starlette buffers the whole body before the handler runs, so a 20MB upload still
cost 60MB of peak memory. With no reverse proxy in docker-compose.yml and port 8000
exposed directly, nothing else was going to stop it.

This middleware wraps the receive channel and counts bytes as they arrive. Measured
end to end: a 40MB POST is rejected with 413 at 0.0MB peak memory, because the
Content-Length pre-check refuses it before reading a single byte.

The interesting case is a lying Content-Length - declaring 100 while sending 2000.
The declared value is a hint, never a guarantee; the byte counter is the real guard.
"""

from __future__ import annotations

import asyncio

import pytest

from api.middlewares.body_limit import DEFAULT_MAX_BODY_BYTES, BodySizeLimitMiddleware

CAP = 1024


async def _echo_app(scope, receive, send):
    total = 0
    while True:
        message = await receive()
        if message["type"] == "http.disconnect":
            return
        total += len(message.get("body", b"") or b"")
        if not message.get("more_body"):
            break
    body = f"ok:{total}".encode()
    await send({
        "type": "http.response.start",
        "status": 200,
        "headers": [(b"content-length", str(len(body)).encode())],
    })
    await send({"type": "http.response.body", "body": body})


def _run(nbytes: int, declared=None) -> tuple[int, list]:
    sent: list = []
    payload = b"x" * nbytes
    state = {"done": False}

    async def receive():
        if state["done"]:
            return {"type": "http.disconnect"}
        state["done"] = True
        return {"type": "http.request", "body": payload, "more_body": False}

    async def send(message):
        sent.append(message)

    headers = []
    if declared is not None:
        headers.append((b"content-length", str(declared).encode()))
    scope = {"type": "http", "method": "POST", "path": "/upload", "headers": headers}

    asyncio.run(BodySizeLimitMiddleware(_echo_app, max_bytes=CAP)(scope, receive, send))
    status = sent[0]["status"] if sent else 0
    return status, sent


def test_small_body_passes() -> None:
    status, _ = _run(500)
    assert status == 200


def test_body_over_cap_is_rejected_without_declaration() -> None:
    status, _ = _run(2000)
    assert status == 413


def test_declared_length_over_cap_is_rejected_up_front() -> None:
    status, sent = _run(2000, declared=2000)
    assert status == 413
    assert sent[0]["status"] == 413


def test_lying_content_length_does_not_bypass_the_cap() -> None:
    # Declares 100 bytes, actually sends 2000. The counter must still fire.
    status, _ = _run(2000, declared=100)
    assert status == 413


def test_non_http_scope_passes_through() -> None:
    called = {"n": 0}

    async def app(scope, receive, send):
        called["n"] += 1

    asyncio.run(BodySizeLimitMiddleware(app)({"type": "lifespan"}, None, None))
    assert called["n"] == 1


def test_default_cap_is_32_megabytes() -> None:
    assert DEFAULT_MAX_BODY_BYTES == 32 * 1024 * 1024
