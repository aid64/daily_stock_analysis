"""
CSV import must not read an unbounded upload into memory.

Both import endpoints did `content = file.file.read()` with no ceiling. Measured:

  0.01 MB -> 200, peak 45.9 MB
  1    MB -> 200, peak  4.1 MB
  5    MB -> 200, peak 15.1 MB
  20   MB -> 200, peak 60.1 MB

Twenty megabytes was accepted without comment and memory tracked the upload size.
The sibling image endpoint in stocks.py has had a 5MB cap all along, reading
read(MAX) then read(1) to detect overflow - the same file, the same pattern, just
missing here.

Now bounded at 5MB with the identical read-then-probe approach: 5MB passes, 5.5MB
and 20MB are rejected with 400 before parsing.

Note the ceiling stops the parse, not the transfer: Starlette still buffers the
whole body before the handler runs, which is why peak memory at 20MB is unchanged.
A request-size limit at the reverse proxy is the complement, not a duplicate.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

MB = 1024 * 1024
HEADER = b"date,code,side,price,qty\n2026-11-27,600519,BUY,100,100\n"


@pytest.fixture(scope="module")
def client():
    from api.app import create_app

    return TestClient(create_app())


def _body(size: int) -> bytes:
    return HEADER + b"#" * max(0, size - len(HEADER))


@pytest.mark.parametrize("size_mb", [0.01, 1])
def test_small_uploads_are_accepted(client, size_mb) -> None:
    resp = client.post(
        "/api/v1/portfolio/imports/csv/parse",
        data={"broker": "huatai"},
        files={"file": ("t.csv", _body(int(size_mb * MB)), "text/csv")},
    )
    assert resp.status_code == 200, resp.text[:300]


@pytest.mark.parametrize("size_mb", [5.5, 20])
def test_oversized_uploads_are_rejected(client, size_mb) -> None:
    resp = client.post(
        "/api/v1/portfolio/imports/csv/parse",
        data={"broker": "huatai"},
        files={"file": ("t.csv", _body(int(size_mb * MB)), "text/csv")},
    )
    assert resp.status_code == 400, resp.text[:300]
    assert "file_too_large" in resp.text or "MB" in resp.text


def test_limit_constant_is_five_megabytes() -> None:
    from api.v1.endpoints.portfolio import _MAX_CSV_IMPORT_BYTES

    assert _MAX_CSV_IMPORT_BYTES == 5 * MB
