# Repository Instructions

> 定位：GitHub Copilot / Coding Agent 规则镜像，与真源 `AGENTS.md` 冲突时以 `AGENTS.md` 为准
> 状态：参考
> 关联：[AGENTS.md](../AGENTS.md)、[文档索引](../daily_stock_analysis/docs/INDEX.md)、[文档编写规范](../daily_stock_analysis/docs/DOCUMENTATION-STANDARD.md)
> 最近修订：2026-12-05

Canonical source: [`AGENTS.md`](../AGENTS.md).

If any instruction in this file conflicts with `AGENTS.md`, follow `AGENTS.md`.

## Core Rules

- Respect directory and dual-project boundaries:
  - Backend: `daily_stock_analysis/src/`, `daily_stock_analysis/data_provider/`, `daily_stock_analysis/api/`, `daily_stock_analysis/bot/`
  - Quant research (isolated subproject — zero cross-project Python imports; register all file/subprocess contracts in `docs/agents/domain.md`): `quant_research/`
  - Web: `daily_stock_analysis/apps/dsa-web/` (keep Electron `file://` `base: './'` compatibility and pass `skipCamelCase: true` for dynamic-key `/api/v1/assistant/*` endpoints)
  - Desktop: `daily_stock_analysis/apps/dsa-desktop/`
  - Deployment/workflows: `daily_stock_analysis/scripts/` (all `.ps1` wrappers must be ASCII-only with `$PSScriptRoot`), `.github/workflows/`, `daily_stock_analysis/docker/`
- Do not run `git commit`, `git tag`, or `git push` without explicit user confirmation.
- Before creating/updating PRs, PR review, or issue analysis, refresh the latest code baseline with `git fetch --all --prune`; if the worktree is clean and the current branch can fast-forward, run `git pull --ff-only`. If local changes, conflicts, missing upstream, or non-fast-forward history make that unsafe, do not stash/reset/overwrite local state; analyze against fetched remote refs or record the baseline gap before proceeding.
- PR titles should use `<type>: <change summary>` such as `fix: 修复大盘分析历史记录丢失`; use `fix`/`feat`/`refactor`/`docs`/`chore`/`test`/`ci` where possible, and avoid `[codex]`, `codex`, `autocode`, `copilot`, or other tool/agent source prefixes. Treat this as process guidance and do not use title format mismatches as a hard review blocker.
- Do not hardcode secrets, accounts, ports, model names, absolute environment-specific paths, or environment-specific branches.
- Reuse existing modules, configuration entrypoints, scripts, and tests instead of adding parallel implementations.
- For user-visible behavior changes, CLI/API changes, deployment changes, notification changes, or report-structure changes, update the relevant docs and `docs/CHANGELOG.md`.
- In `docs/CHANGELOG.md`, the `[Unreleased]` section uses a **flat format**: one line per entry formatted as `- [type] description`, where type is one of `新功能`/`改进`/`修复`/`文档`/`测试`/`chore`. **Do not add `### category headers` inside `[Unreleased]`** to minimize merge conflicts in concurrent PRs. A maintainer will reorganize into the full categorized format at release time.
- Use `README.md` only for project positioning, high-level capabilities, quick start, main entrypoints, and sponsorship/cooperation information; avoid updating README unless the change is homepage-level.
- Put detailed module behavior, page interaction, topic configuration, troubleshooting, field contracts, implementation semantics, and edge cases in the appropriate `docs/*.md` file instead of README.
- When config semantics change, sync `.env.example` and assess impact on local runs, Docker, GitHub Actions, API, Web, and Desktop.

## Validation

- Backend changes: prefer `./scripts/ci_gate.sh` (run inside `daily_stock_analysis/`); at minimum run `python -m py_compile` on changed Python files and the closest deterministic tests.
- Web changes: run `cd apps/dsa-web && npm ci && npm run lint && npm run build` (inside `daily_stock_analysis/`).
- Desktop changes: build web first, then desktop if feasible.
- Review work should prioritize CI evidence (`gh pr checks`, workflow logs) before re-running local validation.
- AI governance changes: run `python daily_stock_analysis/scripts/check_ai_assets.py`.

## AI Asset Governance

- `AGENTS.md` is the single source of truth for repository AI collaboration rules.
- `CLAUDE.md` must remain a symlink to `AGENTS.md`.
- Use `.github/instructions/*.instructions.md` for path-specific guidance.
- Current repository collaboration skills live in `.claude/skills/`; keep them aligned with `AGENTS.md`.

## 验证命令

以下四条与 `AGENTS.md` 及 `.github/workflows/ci.yml` 一致，均为 CI `ai-governance` 的阻断项：

- `python daily_stock_analysis/scripts/check_ai_assets.py`：`AGENTS.md` / `CLAUDE.md` / 指令镜像 / skills 关系
- `python daily_stock_analysis/scripts/check_docs.py --check`：文档索引注册、相对链接、单 H1、CHANGELOG 扁平格式
- `python daily_stock_analysis/scripts/check_docs.py --strict-headers`：头部元数据三要素（定位 / 状态 / 关联），缺失即失败
- `python daily_stock_analysis/scripts/check_docs.py --strict-config-keys`：配置键与 `.env.example` / 文档 / 代码漂移校验
- `python daily_stock_analysis/scripts/check_ps1_encoding.py` & `python daily_stock_analysis/scripts/check_docs.py --changelog-coverage`：`backend-gate` 阻断项（PowerShell 5.1 纯 ASCII 与 CHANGELOG 覆盖校验）
