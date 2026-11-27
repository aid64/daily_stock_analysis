#!/usr/bin/env python
"""Guard the .ps1 wrappers against the encoding trap that broke PIT refresh.

PowerShell 5.1 on zh-CN Windows decodes BOM-less UTF-8 as ANSI. When CJK text
lands inside a string literal the bytes become mojibake, the closing quote gets
swallowed, and the parser fails with "The string is missing the terminator".
That is not theoretical: on 2026-11-27 a CJK log message added to
refresh_pit.ps1 made the whole script unparseable, so DSA_PIT_Close exited 1
without writing a single log line and PIT data froze for a day.

CJK inside comments happens to survive, but it is one edit away from breaking,
and these files declare themselves ASCII-only in their own headers. So the rule
here is simple: .ps1 files in this directory must be pure ASCII.

A UTF-8 BOM would also make CJK safe, but the existing wrappers are BOM-less by
design (they are invoked through wscript/run_hidden_sync.vbs), so requiring ASCII
is the smaller constraint.

Usage: python scripts/check_ps1_encoding.py [--verbose]
Exit code 1 when any file has non-ASCII bytes.
"""

from __future__ import annotations

import sys
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent


def scan(path: Path) -> list[tuple[int, int, str]]:
    """Return (line_no, byte_value, line_text) for every non-ASCII byte."""
    raw = path.read_bytes()
    # A UTF-8 BOM is not a problem - PowerShell 5.1 honours it and then decodes
    # the rest correctly. Only non-ASCII content after the BOM is a risk.
    has_bom = raw.startswith(b"\xef\xbb\xbf")
    body = raw[3:] if has_bom else raw
    hits: list[tuple[int, int, str]] = []
    line_no = 1
    for idx, byte in enumerate(body):
        if byte == 0x0A:
            line_no += 1
        if byte > 0x7F:
            start = body.rfind(b"\n", 0, idx) + 1
            end = body.find(b"\n", idx)
            if end < 0:
                end = len(body)
            text = body[start:end].decode("utf-8", errors="replace").strip()
            hits.append((line_no, byte, text))
    return hits


def main(argv: list[str]) -> int:
    verbose = "--verbose" in argv or "-v" in argv
    files = sorted(SCRIPTS_DIR.glob("*.ps1"))
    if not files:
        print("no .ps1 files found; nothing to check")
        return 0

    bad = 0
    for path in files:
        hits = scan(path)
        if not hits:
            if verbose:
                print(f"OK   {path.name}")
            continue
        bad += 1
        print(f"FAIL {path.name}: {len(hits)} non-ASCII byte(s)")
        seen: set[int] = set()
        for line_no, _byte, text in hits:
            if line_no in seen:
                continue
            seen.add(line_no)
            print(f"       line {line_no}: {text[:100]}")
        print("       fix: rewrite as ASCII; PowerShell 5.1 reads BOM-less UTF-8")
        print("            as ANSI, and CJK inside a string literal breaks parsing.")

    if bad:
        print(f"\n{bad} of {len(files)} .ps1 file(s) contain non-ASCII bytes.")
        return 1
    print(f"all {len(files)} .ps1 files are ASCII-only")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
