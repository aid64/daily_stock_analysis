# 项目交接：现状、实测基线与 v6.0 未来方向

> 定位：2026-12-03 项目交接与架构总览，记录双项目契约、代码实测缺口与 v6.0 集中接管路线
> 状态：参考（阶段交接快照，不替代运维真源）
> 关联：[文档索引](INDEX.md)、[更新日志](CHANGELOG.md)、[策略中心重构计划 v6.0](REFACTOR-PLAN-STRATEGY-CENTRIC.md)、[多策略对比盘](strategy-compare-deck.md)、[策略目录](strategy-catalog.md)、[quant 交接](../../quant_research/HANDOFF.md)、[AGENTS.md](../../AGENTS.md)
> 最近修订：2026-12-03

## 1. 一句话定位

这是一个面向**中国市场 1–2 万元实盘资金、华泰不免五（最低 ¥5/笔）、无 QMT/PTrade 权限**的个人量化辅助与半自动交易接管系统。核心规划唯一真源已升级为 [REFACTOR-PLAN-STRATEGY-CENTRIC.md](REFACTOR-PLAN-STRATEGY-CENTRIC.md)（v6.0 集中接管路线）。

## 2. 双项目边界与文件契约

| 项目 | 定位 | 关键入口 |
| --- | --- | --- |
| `daily_stock_analysis/`（dsa） | 交易决策辅助、实时信号推送、账本管理与前向对比盘 | `main.py`、`server.py`；Web `apps/dsa-web/`；Desktop `apps/dsa-desktop/`；核心 `src/core/`、`src/services/`、`src/repositories/`、`data_provider/`、`api/`、`bot/` |
| `quant_research/` | 独立量化研究子项目：跨资产 ETF 回测、可转债全量 PIT（64.5 万行）、Walk-Forward 与过拟合审计 | `scripts/`（35 个脚本）、`core/`、`backtest/`、`tests/`（433 passed offline） |

**硬边界**：`docs/agents/domain.md` 禁止跨项目 Python import，两项目仅通过三份文件契约通信：

| 契约 | 路径 | 说明 |
| --- | --- | --- |
| quant → dsa 目标计划 | `quant_research/output/paper_tracking/current_plan.json` | schema `cb_current_plan_v2` |
| quant → dsa 准入裁决 | `quant_research/output/strategy_intake/` | schema `strategy_intake_verdict_v1`，含 `data_as_of` 新鲜度门与 `promotion_cap` |
| dsa 模拟账本 | `daily_stock_analysis/output/simulation_ledger/` | 纸面执行与持仓落账 |

## 3. 2026-12-03 独立复核结论（真实盘点）

### 3.1 账户与运行态实况

1. **真实持仓为空仓（全现金）**：`data/stock_analysis.db` 中残留的 `000899`（100 股）与 `002475`（200 股，09-07 相隔 25 分钟重复记账）均已脱离实盘，须在 Wave 1 归档清零后按真实可用现金重建。
2. **U0 规则确认在生产从未生效**：`src/services/rule_confirmation_service.py` 使用 `parents[1]` 指向不存在的 `src/data/rule_confirmations.jsonl`（真实文件在 `data/rule_confirmations.jsonl`），且现有 5 条记录均由早期 AI 代签（`user_delegated_20260926`）。
3. **飞书推送过噪**：本机 `.env` 当前 `NOTIFICATION_DAILY_DIGEST_ENABLED=false`，`data/feishu_dispatch.jsonl` 近 10 日单日推送 13–64 条（11-27 峰值 64 条）。
4. **交易日历与灾备缺口**：`exchange_calendars` XSHG 覆盖截至 `2026-12-31`（即将到期）；`DSA_Ledger_Backup` 仍挂载异步 `run_hidden.vbs` 且 `scripts/backup_ledger.py` 漏备 `mandate.yaml`、`rule_confirmations.jsonl`、`feishu_dispatch.jsonl`、`output/simulation_ledger/`。
5. **配置与策略引擎脱节**：`mandate.yaml` 仅 `filters.*` 被市场扫描读取，`position_sizer.py` 未消费；`strategies.yaml` 中仅 `reverse_repo_window` 与 `cb_new_issue` 接入 `strategy_engine.py`。

### 3.2 `quant_research/` 实测状态与作废清单

- **核心可用资产**：无幸存者偏差可转债 PIT 表 `quant_research/data/pit/convertible_pit.parquet`（截至 `2026-12-03`，645,908 行 / 853 只，未来行 = 0）、`core/rules.py`、`backtest/two_stage.py`、`core/mwu_core.py`，离线单测 **433 passed**。
- **8 周冻结已于 `2026-11-08` 期满**，正式解除名义冻结。
- **6 项历史实验因代码口径 Bug 正式作废（禁止作为决策依据）**：
  - **D1 / D2**：`scripts/rebuild_true_ytm.py` 漏将百分数 `coupon_rate` 除以 100（100 倍票息错误，中位 YTM 算成 +60.6%）、末期票息重复计入、`ytm_proxy` 自我调用、`shift(-20)` 错配 5 日抽样成 100 日；
  - **E1 / `ytm_true` 预注册**：直接消费上述损坏 YTM 数据，且 `e1_composite_backtest.py` 零评级过滤、缺失溢价率填 0、绕开 `two_stage.py`；
  - **E3 下修事件窗**：`scripts/e3_revision_events.py` 剔除历史任意时点曾强赎的券（867/880 发生在事件后，严重前视截断偏差）；
  - **H1 换手控制**：`backtest/two_stage.py` 将跳过腿误做清仓且人民币金额除以权重和。
- **离线管道待修缺陷**：`output/runs/index.jsonl` 中 94/110 条被 `run_paper_tracking.py` 运营心跳污染；`output/etf_momentum_tracking/signals.jsonl` 连续 51 天重复输出 `2026-09-24`（读冻结 `v4.pkl` 而非动态 `v5.pkl`）；`2026Q3` 季度三表缺失。

### 3.3 对比盘实况（截至 `2026-12-03`，32 个交易日）

- 现有 18 槽中 6 槽零成交（`B`/`L`/`N`/`X`/`Y` 等），`N` 槽因 `vendor/Sequoia-X/data/sequoia_v2.db` 停更在 `2026-09-30` 与 10 日新鲜度门死锁，债券 ETF `511010`（约 ¥14,100/手）超出 ¥12,411 槽位本金。
- 32 日模拟盘无法在统计上区分策略优劣，对比盘定位收口为**执行管道与滑点演练场**，并将在 Wave 3 精简为 **5–6 个活槽**。

## 4. 确立的未来方向（v6.0 摘要）

基于知乎/集思录 2025–2026 小资金实盘调研与本地 8 年真实华泰费率回测，项目正式转向**集中接管路线**（详见 [REFACTOR-PLAN-STRATEGY-CENTRIC.md](REFACTOR-PLAN-STRATEGY-CENTRIC.md)）：

1. **主引擎**：**跨资产集中动量 ETF 轮动（Top-1 主力 / Top-2 稳健）**——20–25 日加权对数斜率 × $R^2$ + 绝对正动量过滤 + 3–5 日最小持仓冷却 + 每日 14:30 检测。单笔 ¥7,500–¥15,000 将华泰 ¥5 底佣压缩至万 6.7–千 1.3；本地核心 7 池 8 年扣费初验年化 **`+13.6% ~ +18.7%`**（年均 45–60 笔，每周 1–2 次节奏），Wave 2 补入纳指/标普/恒生科技等低相关跨境 ETF 进一步压降回撤。
2. **盘中执行接管**：**14:30 飞书极简行动卡（只在信号切换时触发）+ 华泰涨乐财富通智能条件单参数**（回落卖出止盈 + 硬止损 + 拐点买入），在不具备 QMT 资金门槛时实现最高效的半自动接管。
3. **现金打底与卫星储备**：保留国债逆回购与可转债打新；可转债修完 100 倍票息与 E3 未来函数 bug 后仅作事件驱动或大资金储备，彻底放弃 1–2 万下的多标的分仓摊大饼与 LOF 溢价套利。

## 5. 上游关系与仓库治理

- 本仓库相对上游 `origin/main`（`ZhuLinsen/daily_stock_analysis`）已完成目录重构硬分叉（移入 `daily_stock_analysis/` 并新增 `quant_research/`），不再做常规 `git merge origin/main`，仅按需手工 cherry-pick 上游有价值的修复与能力。
- 2026-11-29 之后曾引入 13 个未导入生产代码的“镜像自测”测试文件，后续随 Wave 1–3 逐步替换为真实路径与行为回归测试。
- 文档治理遵循 [DOCUMENTATION-STANDARD.md](DOCUMENTATION-STANDARD.md)，修改文档或 AI 协作资产后须运行 `py daily_stock_analysis/scripts/check_docs.py --check --strict-headers --strict-config-keys --strict-refs` 与 `py daily_stock_analysis/scripts/check_ai_assets.py`。
