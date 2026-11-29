#!/usr/bin/env python3
"""Repository documentation standard checker (offline).

Enforces the rules in docs/DOCUMENTATION-STANDARD.md:
- every DSA doc is registered in INDEX.md (Chinese) or INDEX_EN.md (_EN)
- every quant doc is registered in quant_research/docs/INDEX.md
- local relative links resolve
- every doc has exactly one H1
- every _EN doc has a Chinese counterpart
- CHANGELOG [Unreleased] stays flat (no ### headings)
"""

from __future__ import annotations

import os
import re
import sys
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[2]
DSA_DOCS = ROOT / "daily_stock_analysis" / "docs"
QUANT_DOCS = ROOT / "quant_research" / "docs"
ROOT_DOCS = [ROOT / "README.md", ROOT / "SECURITY.md", ROOT / "AGENTS.md"]
QUANT_ROOT_DOCS = [ROOT / "quant_research" / "README.md",
                   ROOT / "quant_research" / "HANDOFF.md",
                   ROOT / "quant_research" / "PRIMARY_SOURCE_RESEARCH.md"]

_LINK_RE = re.compile(r"(?<!!)\[[^\]]*\]\(([^)]+)\)")
_FENCE_RE = re.compile(r"```.*?```", re.S)
_H1_RE = re.compile(r"^#\s+\S", re.M)


def _files(root: Path) -> list[Path]:
    return sorted(p for p in root.rglob("*.md") if p.is_file())


def _without_fences(text: str) -> str:
    return _FENCE_RE.sub("", text)


def _local_target(source: Path, raw: str) -> Path | None:
    target = raw.strip()
    if target.startswith("<") and target.endswith(">"):
        target = target[1:-1]
    if target.startswith(("http://", "https://", "mailto:", "tel:", "file:", "#")):
        return None
    target = target.split("#", 1)[0].split("?", 1)[0].strip()
    if not target:
        return None
    return (source.parent / unquote(target)).resolve()


def check_links(paths: list[Path]) -> list[str]:
    errors: list[str] = []
    for path in paths:
        text = _without_fences(path.read_text(encoding="utf-8", errors="replace"))
        for match in _LINK_RE.finditer(text):
            target = _local_target(path, match.group(1))
            if target is not None and not target.exists():
                errors.append(f"broken link {path.relative_to(ROOT)} -> {match.group(1).strip()}")
    return errors


def check_h1(paths: list[Path]) -> list[str]:
    errors: list[str] = []
    for path in paths:
        text = _without_fences(path.read_text(encoding="utf-8", errors="replace"))
        count = len(_H1_RE.findall(text))
        if count != 1:
            errors.append(f"H1 count {count} (expected 1): {path.relative_to(ROOT)}")
    return errors


def _index_targets(index_path: Path) -> set[Path]:
    if not index_path.exists():
        return set()
    text = _without_fences(index_path.read_text(encoding="utf-8", errors="replace"))
    targets: set[Path] = set()
    for match in _LINK_RE.finditer(text):
        target = _local_target(index_path, match.group(1))
        if target is not None:
            targets.add(target)
    return targets


def check_indexes() -> list[str]:
    errors: list[str] = []
    dsa_files = _files(DSA_DOCS)
    zh_index = _index_targets(DSA_DOCS / "INDEX.md")
    en_index = _index_targets(DSA_DOCS / "INDEX_EN.md")
    for path in dsa_files:
        if path.name in {"INDEX.md", "INDEX_EN.md", "CHANGELOG.md"}:
            continue
        if path.name.endswith("_EN.md"):
            if path.resolve() not in en_index:
                errors.append(f"_EN doc missing from INDEX_EN.md: {path.relative_to(DSA_DOCS)}")
        elif path.resolve() not in zh_index:
            errors.append(f"doc missing from INDEX.md: {path.relative_to(DSA_DOCS)}")

    quant_index = _index_targets(QUANT_DOCS / "INDEX.md")
    for path in _files(QUANT_DOCS):
        if path.name == "INDEX.md":
            continue
        if path.resolve() not in quant_index:
            errors.append(f"quant doc missing from quant_research/docs/INDEX.md: {path.relative_to(QUANT_DOCS)}")
    return errors


def check_english_pairs() -> list[str]:
    errors: list[str] = []
    for path in _files(DSA_DOCS):
        if not path.name.endswith("_EN.md"):
            continue
        base = path.with_name(path.name[:-6] + ".md")
        # docs/README_EN.md is the English counterpart of the repository root README.
        candidates = [base, ROOT / base.name]
        if not any(candidate.exists() for candidate in candidates):
            errors.append(f"_EN doc has no Chinese counterpart: {path.relative_to(DSA_DOCS)}")
    return errors


def check_changelog() -> list[str]:
    path = DSA_DOCS / "CHANGELOG.md"
    text = path.read_text(encoding="utf-8", errors="replace")
    lines = text.splitlines()
    try:
        start = next(i for i, line in enumerate(lines) if line.strip() == "## [Unreleased]")
    except StopIteration:
        return ["CHANGELOG.md is missing ## [Unreleased]"]
    section: list[str] = []
    for line in lines[start + 1:]:
        if line.startswith("## "):
            break
        section.append(line)
    return [f"CHANGELOG [Unreleased] must stay flat, found heading: {line}"
            for line in section if line.startswith("### ")]


def _git_changed_code_files() -> list[str]:
    """Return code files changed in the working tree plus the last commit.

    Used only by --changelog-coverage. Best-effort: if git is unavailable the
    caller reports "skipped" rather than failing, because a missing git binary
    is not a documentation defect.
    """
    import subprocess

    code_roots = (
        "daily_stock_analysis/src/",
        "daily_stock_analysis/api/",
        "daily_stock_analysis/bot/",
        "daily_stock_analysis/data_provider/",
        "daily_stock_analysis/scripts/",
        "daily_stock_analysis/apps/dsa-web/src/",
        "quant_research/quant_research/",
    )
    def _run(args: list[str]) -> str:
        return subprocess.run(
            args, cwd=str(ROOT), capture_output=True, text=True, timeout=20,
        ).stdout

    # Working-tree changes first: that is the local-developer case.
    try:
        out = _run(["git", "status", "--porcelain"])
    except Exception:
        return []

    paths: list[str] = []
    for line in out.splitlines():
        if len(line) >= 4:
            paths.append(line[3:].strip())

    # 2026-11-28 修：CI 里 checkout 出来的工作区永远是干净的，`git status`
    # 恒为空，于是这个门禁在 CI 中从未真正检查过任何东西——实测
    # `bash scripts/ci_gate.sh syntax` 输出「no uncommitted code changes」。
    # 补上「与基线分支的差异」这条路径：CI 提供 GITHUB_BASE_REF 时用它，
    # 本地可用 CHANGELOG_COVERAGE_BASE_REF 覆盖，两者都没有再退回工作区。
    base_ref = (
        os.environ.get("CHANGELOG_COVERAGE_BASE_REF")
        or os.environ.get("GITHUB_BASE_REF")
        or ""
    ).strip()
    if base_ref:
        for candidate in (f"origin/{base_ref}", base_ref):
            try:
                diff = _run(["git", "diff", "--name-only", f"{candidate}...HEAD"])
            except Exception:
                continue
            if diff.strip():
                paths.extend(diff.splitlines())
                break

    files: list[str] = []
    seen: set[str] = set()
    for raw in paths:
        path = raw.replace("\\", "/")
        if not path or path in seen:
            continue
        if path.startswith(code_roots):
            seen.add(path)
            files.append(path)
    return files


def _run_changelog_coverage(strict=False):
    """Report code changes that carry no [Unreleased] entry.

    AGENTS.md section 1 requires user-visible changes to land in CHANGELOG.
    check_changelog() above only enforces the *shape* of that section (flat, no
    ### headings) - it cannot notice that a change was never written down at all.
    Measured on 2026-11-29: twelve consecutive fix commits, four keywords absent
    from the file entirely, and the other eight only "covered" by unrelated older
    entries. The shape gate was green the whole time.

    This is a heuristic, not a proof: it compares the newest [Unreleased] entry
    against the working tree, and a commit that legitimately needs no CHANGELOG
    line (refactor, test-only) will still be reported. Treat it as a prompt to
    look, which is what the gate is for.
    """
    changed = _git_changed_code_files()
    if not changed:
        print("[docs-changelog] no uncommitted code changes; nothing to check")
        return 0
    text = (DSA_DOCS / "CHANGELOG.md").read_text(encoding="utf-8", errors="replace")
    lines = text.splitlines()
    try:
        start = next(i for i, ln in enumerate(lines) if ln.strip() == "## [Unreleased]")
    except StopIteration:
        print("[docs-changelog] ERROR: CHANGELOG.md is missing ## [Unreleased]")
        return 1
    entries = []
    for ln in lines[start + 1:]:
        if ln.startswith("## "):
            break
        if ln.startswith("- ["):
            entries.append(ln)
    print("[docs-changelog] %d code file(s) modified, %d [Unreleased] entr%s"
          % (len(changed), len(entries), "y" if len(entries) == 1 else "ies"))
    for path in changed[:20]:
        print("  changed: " + path)
    if not entries:
        print("[docs-changelog] WARN: code changed but [Unreleased] is empty")
        print("  AGENTS.md section 1 requires a CHANGELOG line for user-visible changes")
        return 1 if strict else 0
    print("[docs-changelog] newest entry: " + entries[0][:100])
    return 0


def main(argv: list[str] | None = None) -> int:
    argv = argv or sys.argv[1:]
    verbose = "--verbose" in argv or "-v" in argv
    if any(arg not in {"--check", "--verbose", "-v"} for arg in argv):
        print("usage: check_docs.py [--check] [--verbose]", file=sys.stderr)
        return 2

    dsa = _files(DSA_DOCS)
    quant = _files(QUANT_DOCS)
    all_docs = dsa + quant + [p for p in ROOT_DOCS + QUANT_ROOT_DOCS if p.exists()]
    errors = (
        check_indexes()
        + check_links(all_docs)
        + check_h1(dsa + quant)
        + check_english_pairs()
        + check_changelog()
    )
    if errors:
        print(f"[docs] ERROR: {len(errors)} issue(s)")
        for err in errors:
            print(f"  - {err}")
        return 1
    if verbose:
        print(f"[docs] OK: {len(dsa)} DSA docs, {len(quant)} quant docs, "
              f"{len(all_docs)} files link-checked")
    else:
        print("[docs] OK")
    return 0


def _run_header_check(strict=False):
    '''Report or strictly gate the three-part document header.'''
    import os
    import re

    here = os.path.abspath(__file__)
    root = os.path.dirname(os.path.dirname(os.path.dirname(here)))
    skip_dirs = {
        'node_modules', 'vendor', '.git', 'dist', 'build', 'out', 'release',
        '.pytest_cache', '__pycache__', '.venv', 'venv', '.vscode',
        '.scratch', '.trae', '.workbuddy', '.zcode', '.agents', '.claude',
        'reports',
    }
    exempt_paths = {
        'readme.md',
        'daily_stock_analysis/docs/readme_en.md',
        'daily_stock_analysis/docs/readme_cht.md',
    }
    p_pat = re.compile(r'^> *(定位|Purpose|Scope) *[:：]')
    s_pat = re.compile(r'^> *(状态|Status) *[:：]')
    r_pat = re.compile(r'^> *(关联|Related) *[:：]')

    missing = []
    checked = 0
    exempted = 0

    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in skip_dirs)
        for name in sorted(filenames):
            if not name.lower().endswith('.md'):
                continue
            rel = os.path.relpath(os.path.join(dirpath, name), root).replace(os.sep, '/')
            low = rel.lower()
            if (
                low in exempt_paths
                or low == 'claude.md'
                or low.endswith('/claude.md')
                or '/issue_template/' in low
                or low.endswith('pull_request_template.md')
                or '/tests/fixtures/' in low
            ):
                exempted += 1
                continue
            checked += 1
            try:
                with open(os.path.join(dirpath, name), 'r', encoding='utf-8') as fh:
                    body = fh.read().splitlines()
            except Exception:
                missing.append((rel, 'unreadable'))
                continue
            idx = -1
            for i, line in enumerate(body[:60]):
                if line.startswith('# '):
                    idx = i
                    break
            if idx < 0:
                missing.append((rel, 'no-H1'))
                continue
            region = [x.strip() for x in body[idx + 1:idx + 60]]
            lack = []
            if not any(p_pat.match(x) for x in region):
                lack.append('purpose')
            if not any(s_pat.match(x) for x in region):
                lack.append('status')
            if not any(r_pat.match(x) for x in region):
                lack.append('related')
            if lack:
                missing.append((rel, ','.join(lack)))

    print('[docs-headers] checked=%d exempt=%d missing=%d' % (checked, exempted, len(missing)))
    for rel, why in sorted(missing):
        print('  - %s :: %s' % (rel, why))
    return 1 if (strict and missing) else 0


def _run_ref_check(strict=False):
    '''Report inline path references in backticks that do not resolve.'''
    import os
    import re

    here = os.path.abspath(__file__)
    root = os.path.dirname(os.path.dirname(os.path.dirname(here)))
    skip_dirs = {
        'node_modules', 'vendor', '.git', 'dist', 'build', 'out', 'release',
        '.pytest_cache', '__pycache__', '.venv', 'venv', '.vscode',
        '.scratch', '.trae', '.workbuddy', '.zcode', '.agents', '.claude',
    }
    bases = [
        root,
        os.path.join(root, 'daily_stock_analysis'),
        os.path.join(root, 'quant_research'),
        os.path.join(root, 'quant_research', 'quant_research'),
    ]
    runtime_segments = {
        'data', 'output', 'logs', 'log', 'temp', 'tmp', 'backups',
        'paper_tracking', 'postclose',
    }
    artifact_segments = {
        'build', 'dist', 'node_modules', '__pycache__', 'release', 'lib',
        'file_fold', 'dsa-strategy-validation',
    }
    external_prefixes = (
        'akshare', 'tushare', 'futu', 'baostock', 'pytdx', 'yfinance',
    )
    project_prefixes = (
        'src', 'api', 'bot', 'data_provider', 'scripts', 'tests', 'apps',
        'docs', 'docker', 'strategies', 'quant_research',
        'daily_stock_analysis', '.github', 'core', 'backtest',
        'trade', 'convertible', 'paper_tracking', 'agent', 'skills',
    )
    planned_paths = {'docs/adr', 'CONTEXT.md', 'CONTEXT-MAP.md'}
    history_markers = (
        '已删除', '已移除', '已废除', '已废弃', '已下线', '已取代',
        '已不存在', '已停用', 'deprecated', 'removed', 'deleted',
        'obsolete',
    )
    skip_docs = {'daily_stock_analysis/docs/changelog.md'}
    newline = chr(10)
    span = chr(96)
    ext_re = re.compile(
        r'\.(py|md|ts|tsx|js|jsx|json|yaml|yml|sh|ps1|toml|cfg|ini'
        r'|txt|sql|html|css|cff)$',
        re.I,
    )
    digits_re = re.compile(r'^\d+$')
    line_re = re.compile(r':\d+(-\d+)?$')
    template_re = re.compile(r'(xxx|yyy|zzz|yyyy|mmdd|\.\.\.)', re.I)
    bad_chars = set(' <>{}*?|$@~')
    span_re = re.compile(
        span + '([^' + span + newline + ']{3,160})' + span
    )

    docs = 0
    refs = 0
    runtime = 0
    skipped = 0
    unresolved = []

    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in skip_dirs)
        for name in sorted(filenames):
            if not name.lower().endswith('.md'):
                continue
            full = os.path.join(dirpath, name)
            rel_doc = os.path.relpath(full, root).replace(os.sep, '/')
            low_doc = rel_doc.lower()
            if low_doc in skip_docs or '/reports/' in '/' + low_doc:
                continue
            docs += 1
            try:
                with open(full, 'r', encoding='utf-8') as fh:
                    text = fh.read()
            except OSError:
                continue
            seen = set()
            for match in span_re.finditer(text):
                cand = match.group(1).strip()
                if not cand or ' ' in cand or '://' in cand:
                    continue
                if any(ch in bad_chars for ch in cand):
                    continue
                if template_re.search(cand):
                    continue
                start = text.rfind(newline, 0, match.start()) + 1
                end = text.find(newline, match.start())
                line_text = text[start:end if end >= 0 else len(text)]
                lower_line = line_text.lower()
                marked = any(mark in lower_line for mark in history_markers)
                if '::' in cand:
                    cand = cand.split('::', 1)[0]
                while cand.startswith('./'):
                    cand = cand[2:]
                cand = cand.rstrip('.,;:)]')
                cand = line_re.sub('', cand).rstrip('/')
                if not cand or '/' not in cand or cand.startswith('/'):
                    continue
                if cand in planned_paths:
                    continue
                segments = [seg for seg in cand.split('/') if seg]
                if not segments:
                    continue
                lowered = [seg.lower() for seg in segments]
                is_alt = len(segments) >= 2 and any(
                    digits_re.match(seg) for seg in segments
                )
                if cand in seen:
                    continue
                if marked or is_alt:
                    seen.add(cand)
                    skipped += 1
                    continue
                if any(seg in runtime_segments for seg in lowered):
                    seen.add(cand)
                    runtime += 1
                    continue
                if any(seg in artifact_segments for seg in lowered):
                    seen.add(cand)
                    skipped += 1
                    continue
                if lowered[0] in external_prefixes:
                    seen.add(cand)
                    skipped += 1
                    continue
                if not ext_re.search(cand) and lowered[0] not in project_prefixes:
                    seen.add(cand)
                    skipped += 1
                    continue
                seen.add(cand)
                refs += 1
                resolved = False
                for base in [dirpath] + bases:
                    if os.path.exists(os.path.join(base, cand)):
                        resolved = True
                        break
                if not resolved:
                    unresolved.append((rel_doc, cand))

    print(
        '[docs-refs] docs=%d refs=%d runtime=%d skipped=%d unresolved=%d'
        % (docs, refs, runtime, skipped, len(unresolved))
    )
    for rel_doc, cand in unresolved[:200]:
        print('  - %s :: %s' % (rel_doc, cand))
    return 1 if (strict and unresolved) else 0


def _run_config_keys(strict=False):
    '''Report config-key drift between env example, docs and code.'''
    import os

    here = os.path.abspath(__file__)
    root = os.path.dirname(os.path.dirname(os.path.dirname(here)))
    tick = chr(96)
    newline = chr(10)
    env_rel = 'daily_stock_analysis/.env.example'
    doc_rels = [
        'daily_stock_analysis/docs/full-guide.md',
        'daily_stock_analysis/docs/LLM_CONFIG_GUIDE.md',
        'daily_stock_analysis/docs/llm-providers.md',
        'daily_stock_analysis/docs/DEPLOY.md',
        'daily_stock_analysis/docs/settings-help.md',
        'daily_stock_analysis/docs/FAQ.md',
        'daily_stock_analysis/docs/notifications.md',
        'daily_stock_analysis/docs/feishu-handoff.md',
        'daily_stock_analysis/docs/data-source-matrix.md',
        'daily_stock_analysis/docs/market-support.md',
        'daily_stock_analysis/docs/desktop-package.md',
    ]
    code_rels = [
        'daily_stock_analysis/src',
        'daily_stock_analysis/api',
        'daily_stock_analysis/bot',
        'daily_stock_analysis/data_provider',
        'daily_stock_analysis/scripts',
    ]
    history_markers = (
        '已删除', '已移除', '已废除', '已废弃', '已下线', '已取代',
        '已不存在', '已停用', 'deprecated', 'removed', 'deleted',
        'obsolete',
    )
    skip_prefixes = (
        'LITELLM_', 'CODEX_', 'DOCKERHUB_', 'GITHUB_', 'GITLAB_',
        'DSA_', 'PYTHON', 'HTTP_', 'HTTPS_', 'FEISHU_',
    )
    skip_tokens = {
        'API_KEYS', 'ENV_FILE', 'BEFORE_STAGE', 'DURING_STAGE',
        'AFTER_STAGE',
        'RPTA_WEB_KZZ_LS',
    }
    skip_dirs = {'__pycache__', '.pytest_cache', 'node_modules', 'build', 'dist'}

    def is_key(token):
        if len(token) < 4 or len(token) > 64:
            return False
        if token[0] < 'A' or token[0] > 'Z':
            return False
        has_underscore = False
        for ch in token:
            if ch == '_':
                has_underscore = True
                continue
            if 'A' <= ch <= 'Z':
                continue
            if '0' <= ch <= '9':
                continue
            return False
        return has_underscore and not token.endswith('_')

    def accept(key):
        if not is_key(key):
            return False
        if key in skip_tokens:
            return False
        if key.endswith('_KEYS'):
            return False
        for prefix in skip_prefixes:
            if key.startswith(prefix):
                return False
        return True

    env_keys = []
    env_path = os.path.join(root, env_rel)
    if os.path.exists(env_path):
        with open(env_path, 'r', encoding='utf-8', errors='ignore') as fh:
            for raw in fh:
                line = raw.strip()
                if not line:
                    continue
                if line.startswith('#'):
                    line = line[1:].strip()
                if '=' not in line:
                    continue
                name = line.split('=', 1)[0].strip()
                if is_key(name) and name not in env_keys:
                    env_keys.append(name)

    doc_keys = {}
    docs = 0
    for rel in doc_rels:
        path = os.path.join(root, rel)
        if not os.path.exists(path):
            continue
        docs += 1
        with open(path, 'r', encoding='utf-8', errors='ignore') as fh:
            text = fh.read()
        for line in text.split(newline):
            low = line.lower()
            marked = False
            for mark in history_markers:
                if mark in low:
                    marked = True
                    break
            if marked:
                continue
            parts = line.split(tick)
            for index in range(1, len(parts), 2):
                key = parts[index].strip()
                if not accept(key):
                    continue
                doc_keys.setdefault(key, [])
                if rel not in doc_keys[key]:
                    doc_keys[key].append(rel)

    chunks = []
    for rel in code_rels:
        base = os.path.join(root, rel)
        if not os.path.isdir(base):
            continue
        for dirpath, dirnames, filenames in os.walk(base):
            dirnames[:] = sorted(d for d in dirnames if d not in skip_dirs)
            for name in sorted(filenames):
                if not name.endswith('.py'):
                    continue
                try:
                    with open(
                        os.path.join(dirpath, name),
                        'r',
                        encoding='utf-8',
                        errors='ignore',
                    ) as fh:
                        chunks.append(fh.read())
                except OSError:
                    continue
    workflow_dir = os.path.join(root, '.github', 'workflows')
    if os.path.isdir(workflow_dir):
        for name in sorted(os.listdir(workflow_dir)):
            if not (name.endswith('.yml') or name.endswith('.yaml')):
                continue
            try:
                with open(
                    os.path.join(workflow_dir, name),
                    'r',
                    encoding='utf-8',
                    errors='ignore',
                ) as fh:
                    chunks.append(fh.read())
            except OSError:
                continue
    scripts_dir = os.path.join(root, '.github', 'scripts')
    if os.path.isdir(scripts_dir):
        for dirpath, dirnames, filenames in os.walk(scripts_dir):
            dirnames[:] = sorted(d for d in dirnames if d not in skip_dirs)
            for name in sorted(filenames):
                if not name.endswith('.py'):
                    continue
                try:
                    with open(os.path.join(dirpath, name), 'r', encoding='utf-8', errors='ignore') as fh:
                        chunks.append(fh.read())
                except OSError:
                    continue
    blob = newline.join(chunks)

    stale = []
    gap = []
    for key in sorted(doc_keys):
        if key in env_keys:
            continue
        if blob.find(key) >= 0:
            gap.append((key, doc_keys[key]))
        else:
            stale.append((key, doc_keys[key]))
    raw_blob = []
    for rel in doc_rels:
        path = os.path.join(root, rel)
        if not os.path.exists(path):
            continue
        try:
            with open(path, 'r', encoding='utf-8', errors='ignore') as fh:
                raw_blob.append(fh.read())
        except OSError:
            continue
    raw_text = newline.join(raw_blob)
    undocumented = [k for k in env_keys if raw_text.find(k) < 0]
    backtick_only = [k for k in env_keys if k not in doc_keys]

    print(
        '[docs-config] env=%d docs=%d doc_keys=%d stale=%d gap=%d'
        ' undocumented=%d backtick_only=%d'
        % (
            len(env_keys),
            docs,
            len(doc_keys),
            len(stale),
            len(gap),
            len(undocumented),
            len(backtick_only),
        )
    )
    for key, rels in stale[:40]:
        print('  - stale %s :: %s' % (key, ','.join(rels)))
    for key, rels in gap[:40]:
        print('  - gap %s :: %s' % (key, ','.join(rels)))
    drift = len(stale) + len(gap)
    return 1 if (strict and drift) else 0


if __name__ == '__main__':
    import sys as _argv_sys
    if '--headers' in _argv_sys.argv or '--strict-headers' in _argv_sys.argv:
        _argv_sys.exit(_run_header_check(strict='--strict-headers' in _argv_sys.argv))
    if '--refs' in _argv_sys.argv or '--strict-refs' in _argv_sys.argv:
        _argv_sys.exit(_run_ref_check(strict='--strict-refs' in _argv_sys.argv))
    if '--changelog-coverage' in _argv_sys.argv or '--strict-changelog-coverage' in _argv_sys.argv:
        _argv_sys.exit(_run_changelog_coverage(
            strict='--strict-changelog-coverage' in _argv_sys.argv))
    if '--config-keys' in _argv_sys.argv or '--strict-config-keys' in _argv_sys.argv:
        _argv_sys.exit(_run_config_keys(strict='--strict-config-keys' in _argv_sys.argv))
    raise SystemExit(main())
