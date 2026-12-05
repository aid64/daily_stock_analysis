---
applyTo: "daily_stock_analysis/apps/dsa-web/**,daily_stock_analysis/apps/dsa-desktop/**,daily_stock_analysis/scripts/run-desktop.ps1,daily_stock_analysis/scripts/build-desktop*.ps1,daily_stock_analysis/scripts/build-*.sh,daily_stock_analysis/docs/desktop-package.md"
---

# Client Instructions

> 定位：定义 Web（Vite + React）与 Electron 桌面端改动的兼容性边界与构建验证要求
> 状态：参考
> 关联：[AGENTS.md](../../AGENTS.md)、[桌面端打包说明](../../daily_stock_analysis/docs/desktop-package.md)、[文档编写规范](../../daily_stock_analysis/docs/DOCUMENTATION-STANDARD.md)
> 最近修订：2026-12-05

- Preserve the existing Vite + React web structure and Electron desktop runtime assumptions; reuse current API/state patterns instead of adding parallel client abstractions.
- If a change affects API fields, auth state, route behavior, Markdown/chart rendering, local backend startup, or report payloads, assess both Web and Desktop compatibility.
- Preserve Vite `base: './'` for Electron `file://` compatibility (coordinate nested Web route asset resolution in `api/app.py`), and pass `{ skipCamelCase: true }` in `apiClient` for endpoints returning dynamic symbol/strategy dictionary keys or snake_case contracts (e.g. `/api/v1/assistant/*`).
- Validate Web changes with `cd daily_stock_analysis/apps/dsa-web && npm ci && npm run lint && npm test -- --run && npm run build` when feasible.
- Validate Desktop changes by building Web first, then `daily_stock_analysis/apps/dsa-desktop`; if platform limits prevent full Electron validation, call out the exact risk in the final delivery.
