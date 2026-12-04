# 项目交接：现状、实测基线与 v6.0 未来方向

> 定位：2026-12-04 项目交接与架构总览，记录双项目契约、已完成修复、实盘闭环现状与剩余待办
> 状态：参考（阶段交接快照，不替代运维真源）
> 关联：[文档索引](INDEX.md)、[更新日志](CHANGELOG.md)、[策略中心重构计划 v6.0](REFACTOR-PLAN-STRATEGY-CENTRIC.md)、[多策略对比盘](strategy-compare-deck.md)、[策略目录](strategy-catalog.md)、[quant 交接](../../quant_research/HANDOFF.md)、[AGENTS.md](../../AGENTS.md)
> 最近修订：2026-12-04

## 1. 一句话定位

这是一个面向**中国市场 ¥13,000（1–2 万级）实盘资金、华泰不免五（最低 ¥5/笔）、无 QMT/PTrade/掘金实盘权限**的个人量化辅助与半自动交易接管系统。核心规划唯一真源为 [REFACTOR-PLAN-STRATEGY-CENTRIC.md](REFACTOR-PLAN-STRATEGY-CENTRIC.md)（v6.0 集中接管路线）。

## 2. 双项目边界与文件契约

| 项目 | 定位 | 关键入口 |
| --- | --- | --- |
| `daily_stock_analysis/`（dsa） | 交易决策辅助、14:25 实时行动卡与飞书推送、真实账本管理、前向对比盘 | `main.py`、`server.py`、`scripts/run_v6_daily_1430.py`、`scripts/render_v6_action_card.py`；Web `apps/dsa-web/`；Desktop `apps/dsa-desktop/` |
| `quant_research/` | 独立量化研究子项目：跨资产 ETF 引擎与严苛滑点压测、可转债全量 PIT（64.5 万行）、Walk-Forward 与过拟合审计 | `backtest/cross_asset_etf.py`、`scripts/`（37 个脚本）、`core/`、`tests/`（**443 passed offline**） |

**硬边界**：`docs/agents/domain.md` 禁止跨项目 Python import，两项目仅通过已登记的文件与子进程契约通信：

| 契约 | 路径 | 说明 |
| --- | --- | --- |
| v6.0 跨资产 ETF 实时信号 | `quant_research/output/cross_asset_v6_latest_signal.json` | 由 `run_v6_daily_1430.py` 经子进程驱动 `build_cross_asset_snapshot.py` + `run_cross_asset_v6.py --signal-only` 生成，`render_v6_action_card.py` 只读消费 |
| quant → dsa 转债目标计划 | `quant_research/output/paper_tracking/current_plan.json` | schema `cb_current_plan_v2` |
| quant → dsa 准入裁决 | `quant_research/output/strategy_intake/` | schema `strategy_intake_verdict_v1`，含 `data_as_of` 新鲜度门与 `promotion_cap` |
| dsa 模拟账本 | `daily_stock_analysis/output/simulation_ledger/` | 纸面执行与持仓落账 |

## 3. 2026-12-04 真实运行态与已完成事项

### 3.1 账户与运维实况（Wave 1 已落地）

1. **真实账本已清零重建**：旧虚拟持仓账户 `id=1`（`000899`/`002475`）已热备归档并停用；当前活跃主账户为 **`id=3`（`A股主账户-v6`，`华泰证券(不免五)`）**，期初真实现金 **`¥13,000.00`**，空仓起步。
2. **U0 规则确认路径 Bug 已修复**：`src/services/rule_confirmation_service.py` 已修正为 `parents[2]` 指向 `data/rule_confirmations.jsonl` 并补真实路径回归单测；早期 AI 代签台账已归档为 `data/rule_confirmations.archived_20261204.jsonl`。
3. **飞书轰炸已治理**：已清空本机 `.env` 中 16 条针对已清仓旧股的 `AGENT_EVENT_ALERT_RULES_JSON` 死告警规则，并将 `NOTIFICATION_DAILY_DIGEST_ENABLED` 开启为 `true`（注：需重启旧常驻 `server` 进程刷新内存配置）。
4. **灾备与计划任务已加固**：`scripts/backup_ledger.py` 已纳入 `mandate.yaml`、`rule_confirmations.jsonl`、`feishu_dispatch.jsonl`、`output/simulation_ledger/`；`DSA_Ledger_Backup` 与 `DSA_ETF_Signal` 已切换至同步透传退出码的 `run_hidden_sync.vbs`；新增工作日 `14:25` 计划任务 **`DSA_V6_CrossAsset_1430`**。
5. **交易日历关注项**：`exchange-calendars` 已升级至最新 `4.13.4`，但官方 XSHG 日历目前仍覆至 `2026-12-31`，需于 2026 年 12 月下旬官方发布 2027 休市安排后再次刷新。

### 3.2 `quant_research/` 实测状态与已完成修复

- **核心可用资产**：可转债 PIT `quant_research/data/pit/convertible_pit.parquet`（截至 `2026-12-03`，645,908 行 / 853 只，未来行 = 0）；跨资产 18 只 ETF 快照 `quant_research/output/feeds_snapshot_v6.pkl`（截至 `2026-12-03`）；离线单测 **`443 passed`**。
- **8 周冻结已于 `2026-11-08` 期满结束**。
- **已修复并重跑的口径 Bug**：
  - `scripts/rebuild_true_ytm.py`（100 倍票息、末期票息重算、零息 `ytm_proxy` 与完整日频 20 日前瞻收益对齐）→ 重跑证实 **2021–2026 连续 6 年显著正 RankIC（`+0.069 ~ +0.165`）**；
  - `scripts/e3_revision_events.py`（改为 `ann_date <= event_date` 消除未来强赎截断）→ 重跑样本增至 **998 例**，平均超额 `+0.18%` / 胜率 `60.8%`，仍未过 `>2%` 预注册门（诚实 `fail`）；
  - `scripts/track_etf_momentum_signals.py`（默认读取最新 `feeds_snapshot_v*.pkl`）。
- **剩余待修缺陷**：`output/runs/index.jsonl` 中 94 条运营心跳需迁出实验台账；`e1_composite_backtest.py` 与 `two_stage.py` H1 口径待后续重构。

## 4. 已上线的 v6.0 主线与下一步待办

1. **已上线主引擎**：跨资产 9 池集中动量 ETF 轮动（`lb=25, Top-1, minHold=5, 缓冲带 20%`），在 ¥15,000 + 华泰最低 ¥5 + 次日开盘 + 严苛 `0.2%` 往返滑点下 8 年实测年化 **`+24.37% ~ +26.10%`**、最大回撤 **`-25.5%`**、夏普 **`+0.97 ~ +1.03`**（24/24 参数邻域全正，极限 `0.3%` 滑点仍 `+11.99%`）。每日 `14:25` 自动读取 `A股主账户-v6` 真实持仓与资金，仅在有实际操作时推飞书行动卡并附华泰涨乐智能条件单参数。
2. **近期剩余待办**：
   - 给 `run_v6_daily_1430.py` 补接 14:25 盘中实时现价与跨境 QDII 实时溢价率自动抓取；
   - 落地并回测两条社区一手调研挖出的卫星线：**要约收购/吸收合并事件扫描（激活 `X_事件套利`）** + **低频真高股息 + 现金流质量 + 中期动量 + 财报月空仓**；
   - 将 18 槽对比盘精简至 5–6 个活槽并拆分 `strategy-compare-deck.md` 过程日志；
   - 渐进清理 13 个未导入生产代码的“镜像自测”测试与死配置/孤儿资产。

## 5. 上游关系与仓库治理

- 本仓库相对上游 `origin/main`（`ZhuLinsen/daily_stock_analysis`）已目录重构硬分叉，按需手工 cherry-pick 上游修复。
- 文档治理遵循 [DOCUMENTATION-STANDARD.md](DOCUMENTATION-STANDARD.md)，修改文档或 AI 协作资产后须运行 `py daily_stock_analysis/scripts/check_docs.py --check --strict-headers --strict-config-keys --strict-refs` 与 `py daily_stock_analysis/scripts/check_ai_assets.py`。
