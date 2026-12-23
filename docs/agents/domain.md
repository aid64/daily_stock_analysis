# Domain Docs

> 定位：定义仓库双项目边界、跨项目文件/子进程契约、已知耦合例外与本地任务命名约定
> 状态：真源
> 关联：[AGENTS.md](../../AGENTS.md)、[文档索引](../../daily_stock_analysis/docs/INDEX.md)、[quant 交接](../../quant_research/HANDOFF.md)、[文档编写规范](../../daily_stock_analysis/docs/DOCUMENTATION-STANDARD.md)
> 最近修订：2026-12-23

## 1. Repository Structure

此 Git 仓库包含两个独立运行项目：

- `daily_stock_analysis/`：半自动交易助手与股票分析产品（API、Web、Desktop、报告、飞书通知与 Bot、模拟账本、对比盘）。
- `quant_research/`：量化研究、历史数据、回测和策略验证（通过文件契约向 DSA 输出信号与裁决）。
- **硬边界**：禁止跨项目 Python `import`；所有跨项目交互必须在下节登记。

### 1.1 标准目录规范（Repository Directory Layout Standard）

为保持仓库根与双子项目目录整洁、可追溯且不混入临时文件，所有新增或本机产物必须落入对应分层：

| 位置 | 允许存放 | 禁止存放 |
| --- | --- | --- |
| 仓库根 `/` | 仅限仓库级元数据、治理与共享策略真源（`AGENTS.md`、`CLAUDE.md`、`README.md`、`LICENSE`、`SECURITY.md`、`CITATION.cff`、`.gitignore`、`.gitattributes`、`strategies.yaml`、`mandate.yaml`）与顶层目录（`daily_stock_analysis/`、`quant_research/`、`docs/`、`.github/`、`.claude/`） | 禁止散落一次性抓取 JSON、临时脚本、日志或环境备份文件（本机临时产物统一归入 `.scratch/`） |
| `daily_stock_analysis/` 顶层 | 仅限主入口脚本与项目配置文件（`main.py`、`server.py`、`webui.py`、`pyproject.toml`、`requirements.txt`、`setup.cfg`、`.env.example`、`.dockerignore`、`SKILL.md`、`THIRD_PARTY_NOTICES.md`；本机 `.env` / `litellm_config.yaml` 不入库） | 禁止在顶层堆积历史 `.env.bak.*`（历史配置备份统一收口至 `data/backups/`）或临时验证脚本 |
| `daily_stock_analysis/data/` & `output/` & `logs/` | 运行态数据库、热备（`data/backups/`、`data/backups_close/`）、前向纸面台账与滚动日志（均不入库） | 禁止提交至 Git |
| `quant_research/output/` & `data/pit/` | 研究快照（`.pkl`/`.parquet`）、实时信号契约、审计 JSON/MD、85 日滚动尾部缓存（`experimental_daily_tail_cache.parquet`）与独立 SSE 交易日历缓存（`data/pit/sse_trade_cal_cache.json`）（均不入库） | 禁止将大文件快照或 `vendor/` 纳入 Git 跟踪 |
| `.scratch/` | 本机一次性过程记录、临时排查归档（不入库） | 禁止长期当作代码或真源文档目录 |

## 2. Cross-Project Contracts

**新增任何跨项目输出文件或子进程调用，必须先在本节登记后再实现。**

| 契约 | 方向 | 形态 | 说明 |
| --- | --- | --- | --- |
| `quant_research/output/paper_tracking/current_plan.json` | quant → dsa | 文件 | schema `cb_current_plan_v2`；原子落盘，含 `e2_percentile` / `e2_as_of` / `cross_section_bonds` 同源指标，供 `cb_signal_bridge`、`e2_timing`、对比盘 E 槽及 `/健康` 消费。`targets={}` 时 `load_cb_plan` 返回 `None` |
| `quant_research/output/strategy_intake/` | quant → dsa | 文件 | schema `strategy_intake_verdict_v1`；由 `quant_research/scripts/build_v6_intake_verdicts.py` 产出 B1/C3/R1/R5-E（`promote`, `promotion_cap=shadow`）及 `etf_momentum`/`cb_ytm_floor`（`reject`）共 6 份含 SHA-256 哈希的正式裁决报告，`src/services/strategy_intake.py` 只读校验并幂等消费 |
| `quant_research/output/etf_momentum_tracking/signals.jsonl` | quant → dsa | 文件 | `bot/commands/rotation_signal.py` 读取（已修复默认快照读取最新 `feeds_snapshot_v*.pkl`） |
| `quant_research/output/cross_asset_v6_latest_signal.json` | quant → dsa | 文件 | v6.0 跨资产集中动量 ETF 轮动（波动率风险调整 `Score/Vol`）最新 14:30 信号、华泰涨乐智能条件单参数、QDII 溢价拦截明细（`blocked_high_premium` 与缺实时 IOPV 时的 fail-closed `blocked_missing_premium`）及增量附加 `r4_aggressive_signal`（R4 纯进攻 6 池高波 ETF 对照信号，含 `qdii_substitutions`、`blocked_missing_premium` 与 `selected_ref_prices` 兜底参考价）；由 `daily_stock_analysis/scripts/run_v6_daily_1430.py` 导出账户+腾讯盘中现价/IOPV 溢价率至 `daily_stock_analysis/output/v6_live_portfolio.json`，再子进程触发 `quant_research/scripts/build_cross_asset_snapshot.py` 与 `run_cross_asset_v6.py --signal-only --portfolio-json ...` 生成，`render_v6_action_card.py` 与 `v6_paper_tracker.py` 只读消费 |
| `quant_research/output/satellite_b_v6_latest_signal.json` | quant → dsa | 文件 | v6.0 Satellite B（A 股主板真高股息 `OCF>=NI & 分红<=NI` + 日成交额 `≥5000万` + 9M 正动量 Top-2，亦供 R5 激进单吊 Top-1 复用 `selected[0]`）最新月度前向信号；由 `quant_research/scripts/export_satellite_b_signal.py` 生成，`daily_stock_analysis/scripts/v6_paper_tracker.py` 与 `src/services/v6_lab_service.py` 只读消费 |
| `quant_research/output/experimental_stock_latest_signal.json`、`experimental_stock_audit_2019_2026.json` & `value_swing_audit_2019_2026.json` | quant → dsa | 文件 | schema `experimental_stock_signal_v1`；独立纯个股实验观察轨信号（`V1-E` 深度净现金+6M动量季频、`V1-D` 深度净现金纯左侧季频、`SW-B1` 主板市场宽度 `<12%` 极恐慌左侧抄底安全池波段，含实时主板宽度温度 `breadth_ma20_pct` 与持仓 `ma20_ref`、`T1-A` 20日放量突破+MA60+ATR2.5 负期望对照，含 `data_as_of` 与 ATR14 追踪止损参考）及 8 年归因审计 JSON；由 `quant_research/scripts/export_experimental_stock_signal.py`、`run_experimental_stock_audit.py` 与 `run_value_swing_audit.py` 生成，`daily_stock_analysis/scripts/v6_experimental_tracker.py`（独立台账 `output/v6_experimental_ledger.json`，绝不触碰核心 60 日台账/门禁）、`src/services/v6_lab_service.py` 与 `scripts/backup_quant_snapshot.py` 只读消费/归档 |
| `quant_research/output/direction_comparison_2019_2026.json`、`v6_walk_forward_bootstrap_audit.json`、`v6_stress_audit.json`、`risk_spectrum_audit_2019_2026.json` & `chip_concentration_audit_2019_2026.json` | quant → dsa | 文件 | 六大方向同口径 DSR 对比、Walk-Forward OOS / Block Bootstrap 95% CI、对抗式证伪压测、R0–R5 多风险档位预注册审计（含 `tier_deep_audit`）与 28.87 万行股东户数筹码集中度 8 年 PIT 证伪审计；由对应审计脚本生成，`src/services/v6_lab_service.py` 与 `scripts/backup_quant_snapshot.py` 只读消费/归档 |
| `quant_research/output/feeds_snapshot_v*.pkl` & `dividend_pit_snapshot.pkl` | 双向（见下） | 文件 | `scripts/compare_deck_runner.py` 读取并可触发 `quant_research/scripts/build_feeds_snapshot.py` 刷新；`scripts/backup_quant_snapshot.py` 打包备份全部 v6.0 量化快照、信号与审计 JSON（含 SHA-256 校验） |
| runner / pipeline → quant 子进程 | dsa → quant | 子进程 | `compare_deck_runner.py` / `precompute_deck_signals.py` 调 `extract_mwu_targets.py`（stdout JSON，容忍非 JSON 前置日志）及 `run_paper_tracking.py --export-plan`；`daily_pipeline_service.py` / `scripts/refresh_pit.ps1` 调 `update_pit_tail.py`、`build_pit_snapshot.py`、`run_paper_tracking.py` |
| `daily_stock_analysis/output/simulation_ledger/` | dsa 内部 | 文件 | 模拟账本（不跨项目） |

## 3. Known Boundary Drift（已登记例外，后续按第 2/3 阶段收口）

以下 DSA 侧代码直接读取 `quant_research` 数据文件或 `vendor/`，现如实登记，后续逐步收敛至单一契约发布：

| 位置（2026-12-08 核实） | 读取目标 | 收口方向 |
| --- | --- | --- |
| `daily_stock_analysis/src/services/decision_snapshot_service.py` | 优先经 `cb_signal_bridge.load_cb_plan_meta()` 读 `current_plan.json`（缺失时回落 `convertible_pit.parquet`） | 已基本收口（常规路径零直读 parquet） |
| `daily_stock_analysis/src/services/strategies/e2_timing.py` | 优先经 `cb_signal_bridge.load_cb_plan_meta()` 读 `current_plan.json`（空目标期亦有效，旧快照缺字段时回落 `convertible_pit.parquet`） | 已基本收口（`bot/commands/health.py` 已零直读 parquet） |
| `daily_stock_analysis/src/services/daily_pipeline_service.py:317` | `convertible_pit.parquet`（紧跟 `assemble`、早于 `export_plan` 执行新鲜度护栏） | 保留为 `assemble` 后置护栏 |
| `daily_stock_analysis/scripts/compare_deck_audit.py:33` & `scripts/morning_check.py:33` | `morning_check.py` 优先经 `cb_signal_bridge.load_cb_plan_meta()` 读取（08:45 早于 09:00 导出时回落 parquet）；`compare_deck_audit.py` 独立核验 `parquet` 新鲜度 | `morning_check` 已基本收口 |
| `daily_stock_analysis/scripts/compare_deck_runner.py:3150`（及 `:3179`） | `quant_research/vendor/Sequoia-X/`（不入库） | 仅退役 N 槽遗留，后续清理 |
| `quant_research/scripts/run_paper_tracking.py:622`（反向耦合） | 默认 `--capital 12411.0` 对齐对比盘 | 改为调用方显式传 `--capital` |

## 4. Collaboration Layout & Local Task Names

- 仓库级协作规则唯一真源为根 [AGENTS.md](../../AGENTS.md)。
- 本地过程性任务目录位于 `.scratch/`，主项目使用 `.scratch/dsa-<feature>/`，量化研究使用 `.scratch/quant-<feature>/`。
- 可能产生歧义时，必须明确使用 `daily_stock_analysis` 或 `quant_research` 的项目限定词。
