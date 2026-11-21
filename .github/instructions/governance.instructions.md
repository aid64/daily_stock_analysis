---
applyTo: "README.md,daily_stock_analysis/docs/**,AGENTS.md,CLAUDE.md,.github/**,.claude/skills/**,daily_stock_analysis/scripts/**,daily_stock_analysis/docker/**"
---

# Governance Instructions

> 定位：- Keep commands, file paths, workflow names, config keys, release paths, and directo… ｜ 最近修订：2026-08-14
> 状态：参考
> 关联：[文档索引](../../daily_stock_analysis/docs/INDEX.md)、[文档编写规范](../../daily_stock_analysis/docs/DOCUMENTATION-STANDARD.md)

- Keep commands, file paths, workflow names, config keys, release paths, and directory references aligned with the executable repository state.
- `AGENTS.md` is the canonical AI collaboration document; if its meaning changes, sync `CLAUDE.md`, `.github/copilot-instructions.md`, `.github/instructions/*.instructions.md`, and repository skills as needed.
- Root `SKILL.md` and `docs/openclaw-skill-integration.md` describe product or external integration behavior, not repository governance.
- Explain which pipeline, release path, deployment path, review automation, or governance asset is affected and what the rollback path is.
- Before creating/updating PRs, PR review, or issue analysis, refresh the latest code baseline with `git fetch --all --prune`; only run `git pull --ff-only` when the worktree is clean and the current branch can fast-forward. If not, keep local state intact and record the fetched remote baseline or branch gap before proceeding.
- Keep `README.md` limited to homepage-level content such as positioning, high-level capabilities, quick start, main entrypoints, and sponsorship/cooperation; put detailed behavior, configuration, troubleshooting, field contracts, and edge cases in `docs/*.md`.
- Avoid widening permissions, secret exposure, or destructive automation without a clearly documented need.
- Preserve the repository's opt-in auto-tag behavior (`#patch`, `#minor`, `#major`) unless the change explicitly updates release policy.
- When creating, reviewing, or suggesting PRs, prefer PR titles in `<type>: <change summary>` form and omit tool/agent source prefixes such as `[codex]`, `codex`, `autocode`, or `copilot`; treat this as non-blocking guidance, not a review hard blocker.
- If only one language version of a document is updated, explain why the counterpart was not synchronized.

## 验证命令

以下三条与 `AGENTS.md` 验证矩阵一致，均为 CI `ai-governance` 的阻断项：

- `python daily_stock_analysis/scripts/check_docs.py --check`：文档索引注册、相对链接、H1、CHANGELOG 扁平格式
- `python daily_stock_analysis/scripts/check_docs.py --strict-headers`：头注三要素（定位 / 状态 / 关联），缺失即失败
- `python daily_stock_analysis/scripts/check_ai_assets.py`：`AGENTS.md` / `CLAUDE.md` / 指令镜像 / skills 关系
