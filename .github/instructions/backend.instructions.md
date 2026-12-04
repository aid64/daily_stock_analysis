---
applyTo: "daily_stock_analysis/main.py,daily_stock_analysis/server.py,daily_stock_analysis/src/**/*.py,daily_stock_analysis/data_provider/**/*.py,daily_stock_analysis/api/**/*.py,daily_stock_analysis/bot/**/*.py,daily_stock_analysis/tests/**/*.py"
---

# Backend Instructions

> 定位：定义 `daily_stock_analysis/` 后端 Python 代码的目录边界、稳定性约束与默认验证要求
> 状态：参考
> 关联：[AGENTS.md](../../AGENTS.md)、[文档索引](../../daily_stock_analysis/docs/INDEX.md)、[文档编写规范](../../daily_stock_analysis/docs/DOCUMENTATION-STANDARD.md)
> 最近修订：2026-12-03

- Preserve current pipeline boundaries and reuse existing services, repositories, schemas, and fallback logic instead of creating parallel paths.
- Changes touching config, CLI flags, schedule semantics, API behavior, auth, or report payloads must sync `.env.example` and assess Web/Desktop compatibility.
- Changes in `data_provider/` must preserve provider priority, normalization behavior, timeout/retry expectations, and graceful degradation.
- Prefer `./scripts/ci_gate.sh` (run inside `daily_stock_analysis/`) when feasible; otherwise run `python -m py_compile` on changed files plus the closest deterministic tests.
- Do not let a single provider, notification channel, or optional integration failure break the main analysis flow unless the requirement explicitly demands fail-fast behavior.
