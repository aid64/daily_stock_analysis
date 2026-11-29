"""
"Feishu stream is alive" must mean the thread is alive, not that an object exists.

Two separate lies were stacked:

1. api/v1/endpoints/assistant.py::runtime_status reported
   `feishu_alive = get_feishu_stream_client() is not None`. But that getter creates
   the client lazily when the module global is None, so in a fresh process the
   first call returns an instance and the check is True forever - even if
   start_background() was never called. Measured: _running=False,
   _background_thread=None, feishu_alive=True.

2. FeishuStreamClient.is_running returned self._running, the intent flag. stop()
   clears it, but the background thread is blocked inside
   self._ws_client.start() and lark ws.Client exposes only start() - no stop,
   close or disconnect. So the flag going False never meant the connection had
   stopped.

is_running now requires both the flag and a live background thread. The endpoint
asks the client instead of testing for None.
"""

from __future__ import annotations

import threading
import time
from pathlib import Path

import pytest

import bot.platforms.feishu_stream as fs_mod

ASSISTANT = (
    Path(__file__).resolve().parents[1]
    / "api" / "v1" / "endpoints" / "assistant.py"
)


@pytest.fixture
def client():
    """A client with a clean state, without touching the module global."""
    if not fs_mod.FEISHU_SDK_AVAILABLE:
        pytest.skip("lark_oapi not installed")
    try:
        return fs_mod.FeishuStreamClient.__new__(fs_mod.FeishuStreamClient)
    except Exception as exc:  # pragma: no cover
        pytest.skip(f"cannot build client: {exc}")


def _prime(client) -> None:
    client._running = False
    client._background_thread = None


def test_not_started_is_not_running(client) -> None:
    _prime(client)
    assert client.is_running is False


def test_flag_without_thread_is_not_running(client) -> None:
    # The old implementation returned True here.
    _prime(client)
    client._running = True
    assert client.is_running is False


def test_flag_with_finished_thread_is_not_running(client) -> None:
    _prime(client)
    done = threading.Thread(target=lambda: None)
    done.start()
    done.join()
    client._running = True
    client._background_thread = done
    assert client.is_running is False


def test_flag_with_live_thread_is_running(client) -> None:
    _prime(client)
    live = threading.Thread(target=lambda: time.sleep(2))
    live.start()
    try:
        client._running = True
        client._background_thread = live
        assert client.is_running is True
    finally:
        live.join()


def test_endpoint_does_not_test_for_none() -> None:
    # The exact defect: `is not None` is always True because the getter creates.
    text = ASSISTANT.read_text(encoding="utf-8")
    assert "get_feishu_stream_client() is not None" not in text, (
        "the liveness check went back to testing for None, which the lazy getter"
        " makes meaningless"
    )


def test_endpoint_asks_is_running() -> None:
    text = ASSISTANT.read_text(encoding="utf-8")
    assert ".is_running" in text


def test_getter_still_creates_lazily() -> None:
    # Pinning the behaviour that made the old check wrong, so the next reader
    # sees why `is not None` cannot be used here.
    if not fs_mod.FEISHU_SDK_AVAILABLE:
        pytest.skip("lark_oapi not installed")
    assert callable(fs_mod.get_feishu_stream_client)
    source = Path(fs_mod.__file__).read_text(encoding="utf-8")
    assert "if _stream_client is None and FEISHU_SDK_AVAILABLE:" in source
