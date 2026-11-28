# -*- coding: utf-8 -*-
"""Shared helpers for API error responses."""

from __future__ import annotations

from typing import Any

from fastapi import HTTPException
from fastapi.responses import JSONResponse

from src.services.run_diagnostics import sanitize_diagnostic_text

# 2026-11-27 修：这些错误码的 message 里常带服务端异常原文（str(exc)），
# 而 str(exc) 会包含绝对路径、库内部结构、SQL 片段、连接串等不该外发的内容。
# 项目里有两份同名实现：src/utils/sanitize.py 只挡 http(s) URL，挡不住本地绝对路径；
# 这里用 src/services/run_diagnostics.py 那份，它额外带 _LOCAL_ABSOLUTE_PATH_RE，
# 能匹配 C:\... 与 /home/... ；alert_service 一直在用它，但 API 层从未调用过。
# 这里按错误类型区分：服务端类净化后仍保留可读信息（便于排障），
# 用户输入类（invalid_params / not_found / validation_*）原样返回，
# 因为那正是用户需要看到的。
_SERVER_SIDE_ERROR_CODES = frozenset({
    "internal_error",
    "analysis_failed",
    "comparison_failed",
    "fill_failed",
    "generation_failed",
    "parse_failed",
    "read_failed",
    "extract_failed",
    "http_error",
})


def _sanitize_message(error: str, message: Any) -> Any:
    """Redact secrets and absolute paths from server-side error messages."""
    if not isinstance(message, str):
        return message
    if error not in _SERVER_SIDE_ERROR_CODES:
        return message
    return sanitize_diagnostic_text(message, max_length=300)


def error_body(error: str, message: str, *, detail: Any = None) -> dict[str, Any]:
    body: dict[str, Any] = {
        "error": error,
        "message": _sanitize_message(error, message),
    }
    if detail is not None:
        body["detail"] = detail
    return body


def api_error(status_code: int, error: str, message: str, *, detail: Any = None) -> HTTPException:
    return HTTPException(
        status_code=status_code,
        detail=error_body(error, message, detail=detail),
    )


def error_json_response(status_code: int, error: str, message: str, *, detail: Any = None) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content=error_body(error, message, detail=detail),
    )
