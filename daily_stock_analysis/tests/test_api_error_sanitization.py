"""Server-side API errors must not echo absolute paths or secrets.

error_body is the single funnel for every api_error / error_json_response,
and 52 of the error codes in api/ are internal_error - whose message is
routinely f"…失败: {str(exc)}". str(exc) carries absolute paths, library
internals and connection strings, none of which belong in a response.

src/services/run_diagnostics.sanitize_diagnostic_text already redacts them
and alert_service has used it for a while; the API layer never did.
"""

from __future__ import annotations

from api.v1.errors import error_body

WIN_PATH = "Failed at C:" + chr(92) + "Users" + chr(92) + "me" + chr(92) + "proj" + chr(92) + "data.db line 42"
UNIX_PATH = "open failed /home/deploy/app/data.db"


def test_internal_error_redacts_windows_absolute_path():
    body = error_body("internal_error", WIN_PATH)
    assert "Users" not in body["message"]
    assert "<redacted-path>" in body["message"]
    assert "line 42" in body["message"], "the actionable part must survive"


def test_internal_error_redacts_unix_absolute_path():
    body = error_body("internal_error", UNIX_PATH)
    assert "/home/deploy" not in body["message"]
    assert "<redacted-path>" in body["message"]


def test_internal_error_redacts_secret_assignment():
    body = error_body("internal_error", "token=abc123secret invalid")
    assert "abc123secret" not in body["message"]
    assert "token=<redacted>" in body["message"]


def test_user_facing_errors_are_not_touched():
    for code, message in [
        ("invalid_params", "symbol must be 6 digits"),
        ("not_found", "strategy 999 not found"),
        ("validation_error", "field date is required"),
    ]:
        body = error_body(code, message)
        assert body["message"] == message, f"{code} must reach the user verbatim"


def test_error_body_shape_is_unchanged():
    body = error_body("internal_error", "boom")
    assert set(body) == {"error", "message"}
    assert error_body("internal_error", "boom", detail={"a": 1})["detail"] == {"a": 1}
