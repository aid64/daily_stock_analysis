# -*- coding: utf-8 -*-
"""
Request body size ceiling at the ASGI layer.

2026-11-27 added. There was no limit anywhere in the stack: the handlers had no
cap (fixed separately for the CSV import), the FastAPI app registers only auth and
CORS, and docker/docker-compose.yml exposes port 8000 directly with no reverse
proxy. So an arbitrary upload was buffered into memory before any handler ran.

A handler-level read(limit) cannot fix that - by the time the handler sees the
file, Starlette has already consumed the body. The only place to stop it is the
receive channel, which is what this middleware wraps: it counts bytes as they
arrive and aborts with 413 as soon as the running total crosses the ceiling.

Design notes:
  - Pure ASGI, not BaseHTTPMiddleware. BaseHTTPMiddleware buffers the whole body
    to give you a Request object, which is exactly the memory cost being avoided.
  - Content-Length is checked first as a cheap reject, but is not trusted: a
    chunked upload has no length header, so the byte counter is the real guard.
  - Only http requests with a body are touched. GET/HEAD pass through untouched.
  - Exceeding the limit stops reading immediately; the client sees 413 and the
    connection is closed rather than draining the rest of the payload.
"""

from __future__ import annotations

import logging
from typing import Any, Callable

logger = logging.getLogger(__name__)

# 32MB: generous enough for a multi-year broker CSV export or a large image batch,
# small enough that a handful of concurrent uploads cannot exhaust the 1G container
# limit declared in docker/docker-compose.yml.
DEFAULT_MAX_BODY_BYTES = 32 * 1024 * 1024


class BodySizeLimitMiddleware:
    """Reject request bodies larger than max_bytes with 413."""

    def __init__(self, app: Callable, max_bytes: int = DEFAULT_MAX_BODY_BYTES) -> None:
        self.app = app
        self.max_bytes = int(max_bytes)

    async def __call__(self, scope: dict, receive: Callable, send: Callable) -> None:
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return

        declared = self._content_length(scope)
        if declared is not None and declared > self.max_bytes:
            logger.warning(
                "[body-limit] rejected %s %s: Content-Length %d > %d",
                scope.get("method"), scope.get("path"), declared, self.max_bytes,
            )
            await self._reject(send)
            return

        received = 0
        exceeded = False

        async def limited_receive() -> dict:
            nonlocal received, exceeded
            message = await receive()
            if message.get("type") == "http.request":
                received += len(message.get("body", b"") or b"")
                if received > self.max_bytes:
                    exceeded = True
                    # Stop feeding the app; it will unwind on the disconnect.
                    return {"type": "http.disconnect"}
            return message

        response_started = False

        async def tracking_send(message: dict) -> None:
            nonlocal response_started
            if message.get("type") == "http.response.start":
                response_started = True
            await send(message)

        await self.app(scope, limited_receive, tracking_send)

        if exceeded and not response_started:
            logger.warning(
                "[body-limit] aborted %s %s after %d bytes (cap %d)",
                scope.get("method"), scope.get("path"), received, self.max_bytes,
            )
            await self._reject(send)

    @staticmethod
    def _content_length(scope: dict) -> int | None:
        for name, value in scope.get("headers") or []:
            if name == b"content-length":
                try:
                    return int(value)
                except (TypeError, ValueError, OverflowError):
                    return None
        return None

    @staticmethod
    async def _reject(send: Callable) -> None:
        body = b'{"detail":{"error":"payload_too_large","message":"request body too large"}}'
        await send({
            "type": "http.response.start",
            "status": 413,
            "headers": [
                (b"content-type", b"application/json"),
                (b"content-length", str(len(body)).encode()),
                (b"connection", b"close"),
            ],
        })
        await send({"type": "http.response.body", "body": body})
