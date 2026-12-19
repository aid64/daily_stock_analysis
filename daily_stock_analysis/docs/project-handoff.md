# 项目交接：现状、实测基线与 v6.0 策略验证工作台

> 定位：2026-12-19 收尾交接与架构总览，记录双项目契约、全量无截断验证基线、标准目录边界、运行态及 60 日冻结纪律
> 状态：参考（阶段交接快照，不替代运维真源）
> 关联：[文档索引](INDEX.md)、[更新日志](CHANGELOG.md)、[策略中心重构计划 v6.0](REFACTOR-PLAN-STRATEGY-CENTRIC.md)、[多策略对比盘](strategy-compare-deck.md)、[策略目录](strategy-catalog.md)、[quant 交接](../../quant_research/HANDOFF.md)、[AGENTS.md](../../AGENTS.md)
> 最近修订：2026-12-19

## 1. 一句话定位

这是一个面向**中国市场 ¥13,000（1–2 万级）本金、华泰不免五（最低 ¥5/笔）、仅主板权限**的个人量化策略验证与半自动交易辅助工作台。当前处于**零实仓、静默前向纸面验证阶段**，核心规划唯一真源为 [REFACTOR-PLAN-STRATEGY-CENTRIC.md](REFACTOR-PLAN-STRATEGY-CENTRIC.md)。

## 2. 双项目边界与文件契约

| 项目 | 定位 | 关键入口 |
| --- | --- | --- |
| `daily_stock_analysis/`（dsa） | 交易决策辅助、v6.0 前向纸面验证台账、Web/飞书验证实验室、策略准入消费与精简对比盘 | `main.py`、`server.py`、`scripts/run_v6_daily_1430.py`、`scripts/v6_paper_tracker.py`、`src/services/v6_lab_service.py`、`src/services/strategy_intake.py`；Web `/assistant/compare` |
| `quant_research/` | 独立量化研究子项目：跨资产官复权 ETF 引擎、主板真高股息 PIT 引擎、统一 Tushare 防截断分页器、WF/Bootstrap/对抗压测与准入裁决生产端 | `core/tushare_pagination.py`、`backtest/cross_asset_etf.py`、`backtest/high_dividend_momentum.py`、`scripts/`、`tests/`（**479 passed offline**） |

**硬边界**：[docs/agents/domain.md](../../docs/agents/domain.md) 禁止跨项目 Python `import`，两项目仅通过已登记文件与子进程契约通信：

| 契约 | 路径 | 说明 |
| --- | --- | --- |
| v6.0 B1 实时信号 | `quant_research/output/cross_asset_v6_latest_signal.json` | 含 `Score/Vol` 得分、实时 IOPV 拦截与 `QDII_SUBSTITUTE_CHAINS` 自动替补（并附 `r4_aggressive_signal`） |
| v6.0 C3 月度信号 | `quant_research/output/satellite_b_v6_latest_signal.json` | 由 `export_satellite_b_signal.py --live` 全量分页增量生成（含 `industry` 与 `max_per_industry=1`） |
| 统计、风险谱系与对抗审计 | `quant_research/output/direction_comparison_2019_2026.json` / `v6_walk_forward_bootstrap_audit.json` / `v6_stress_audit.json` / `risk_spectrum_audit_2019_2026.json` / `chip_concentration_audit_2019_2026.json` | `v6_lab_service.py` 只读聚合，供 Web `/assistant/compare` 与飞书 `/v6验证` 展示 |
| 正式准入裁决 | `quant_research/output/strategy_intake/*.json` | schema `strategy_intake_verdict_v1`，`build_v6_intake_verdicts.py` 产出 B1/C3/R1/R5-E（`promotion_cap=shadow`）等 6 份裁决，`strategy_intake.py` 幂等消费 |
| 纯个股实验观察轨 | `quant_research/output/experimental_stock_latest_signal.json` / `experimental_stock_audit_2019_2026.json` | schema `experimental_stock_signal_v1`，独立台账 `v6_experimental_ledger.json`（配 85 日滚动尾部缓存 `experimental_daily_tail_cache.parquet`，不触碰核心 60 日门禁） |
| 转债目标计划 | `quant_research/output/paper_tracking/current_plan.json` | schema `cb_current_plan_v2` |

## 3. 2026-12-19 收尾运行态与已完成事项（Wave 1 / 2 / 3 全部闭环）

### 3.1 账户、服务与计划任务实况

1. **真实账本与零实仓纪律**：活跃主账户 `id=3`（`A股主账户-v6`，`华泰证券(不免五)`）保持 **¥13,000.00 全现金空仓**；根 `strategies.yaml` 已将 B1（`etf_cross_asset_r2_momentum`）、C3（`high_dividend_momentum_9m`）、R1（`conservative_all_weather_r1`）与 R5-E（`high_dividend_momentum_9m_top1`）机器锁死于 `shadow`（`promotion_cap=shadow`），旧 `etf_momentum` 与 `cb_ytm_floor` 落为 `rejected`。
2. **静默九曲线核心纸面验证 + 独立实验观察轨**：`DSA_V6_CrossAsset_1430`（工作日 `14:25`，`15:00` 后补跑自动降级 `--mark-only` 防前视）默认 `--paper-ledger` 静默运行，核心台账记录 `R1`/`E`/`B1`/`C`/`R4`/`R5` 与双基准共 8 条实测赛道并实时合成 `D_50_50_双引擎(合成)`（同步输出 `2026-12-10` 护栏后同起跑线净窗口 `clean_window`）；独立实验台账 `v6_experimental_ledger.json` 隔离追踪 `V1-E`/`V1-D`/`T1-A`（配 85 日滚动尾部缓存，日常 `--live` 稳定 ~15 秒）。
3. **Web 实验室、飞书命令与电源/调度加固**：常驻服务健康运行于 `http://127.0.0.1:8000`（已配飞书与国内行情 `NO_PROXY` 直连白名单）；`scripts/power_daytime.ps1` 已覆盖全部电源方案的 AC/DC 唤醒定时器（`RTCWAKE=1`）与日间防二次休眠（`UNATTENDSLEEP=0`）；`DSA_Deck_Intraday` 已收拢为周一至周五 `09:20–15:20` 且关闭 `WakeToRun`（消除周末每 20 分钟空转唤醒）；Web `/assistant/compare` 与飞书 `/v6验证` 共源展示核心九曲线、实验观察轨与已过滤期满噪声的卫星 A 硬事件雷达。
4. **对比盘减负、目录规范与灾备**：对比盘已由 18 槽精简至 6 个活槽（`M_筹码集中度` 已修复 `stk_holdernumber` 5,500 行分页截断并经 28.87 万行 8 年 PIT 审计证伪 `+2.88% CAGR / DSR 0.071`，仅留作数据管道对照，不晋级实盘），`compare_deck_audit.py` **34/34 项全绿（0 WARN / 0 FAIL）**；根目录与子项目顶层已收口至规范布局（详见 [docs/agents/domain.md](../../docs/agents/domain.md) §1.1）。
5. **全仓 2027 交易日历与 Tushare 零截断闭环**：`2026-12-19` 已实测核验上交所 2027 全年 243 个开市日与 122 个休市日（`daily_stock_analysis/output/sse_trade_cal_cache.json` 与 `quant_research/data/pit/sse_trade_cal_cache.json` 双侧就绪，跨年首交易日 `2027-01-04`）；`quant_research/core/tushare_pagination.py` 已根治 `cashflow_vip`(6,400) / `balancesheet_vip`(7,000) / `income_vip`(9,000) / `namechange`(10,000) / `fina_indicator_vip`(12,000) 静默截断，并完成 3 份财务 PIT 快照分页修复与 6 套审计全量重验。

### 3.2 `quant_research/` 实证定论（`2026-12-19` 全量无截断 PIT 重验基线，统一 ¥13,000 + 华泰 ¥5 + 印花税 + 差别化红利税 + 0.2% 滑点，DSR `N=28`）

- **主引擎 B1（跨资产 9 池 `Score/Vol` + QDII 低溢价自动替补）**：Tushare `qfq` 官复权（动态 4 年分片防 2028+ 截断 + 原子落盘 + `cached_qfq` 防降级），全样本 CAGR **`+25.82%`** / MDD **`-15.45%`** / Sharpe **`+1.09`** / DSR **`0.869`**；WF OOS **`+25.08%`** / `P(>512890)=92.6%`；`513100.SH` 高溢价被拦时自动替补低溢价 `513520.SH`（日经 225）。
- **副引擎 C3（主板真高股息 + 流动性 `≥5000万` + 9M 动量 + `max_per_industry=1` + 09:30 零前视开盘闸）**：全量无截断 CAGR **`+25.19%`** / MDD **`-19.42%`** / Sharpe **`+0.95`** / DSR **`0.747`**；永久封禁前 3 / 前 5 大盈利股后反而达 **`+27.16%`** / **`+25.69%`**；2023–2026 下半场 **`+30.92%`**（Sh `1.45`）；与 B1 相关性仅 **`+0.15`**。
- **双引擎、真 ¥13,000 分仓与多风险档位**：无截断 `D_50_50` CAGR **`+27.27%`** / MDD **`-10.95%`** / Sharpe **`+1.34`** / DSR **`0.969`**，WF OOS **`+30.39%`** / `P(>512890)=98.9%`；真实 ¥13,000 单账户 `¥6.5k B1 + ¥6.5k C9M Top2(≤28元)` CAGR **`+26.50%`** / MDD **`-11.04%`** / Sharpe **`+1.35`**；保守档 `R1` **`+8.44%`** / MDD `-8.99%`（`PASS`）；激进单票对照 `R5-E` 跃升至 **`+21.73%`** / MDD `-35.15%`（`PASS`）；实验价值储备 `V1-E` 逐位稳定 **`+24.39%`** / MDD `-23.19%`（与 B1/C3 相关性 `0.09/0.02`）。
- **明确淘汰**：纯 A 股 7 池 ETF（`+2.40%` / MDD `-59.7%`）、防雷后转债高 YTM（`+2.90%` / DSR `0.137`）、E3 全量下修（`+0.18%`）、2025–2026 转债双低、无股息锚 `R5-A~D`（8 组全 `FAIL`）、`T1` 趋势突破 / `S1` 事件短波段、股东户数 `M_筹码集中度`（4 组全 `FAIL`）。

## 4. 后续保留事项与治理命令

1. **当前阶段核心纪律（2026-12-10 → 2027-03 下旬，60 交易日代码冻结期）**：保持零实仓静默积累真实前向纸面验证样本，**不再调整核心策略参数或新增平行策略**；重点在 `2027-01-04`（跨年/跨季首日）核对月度/季度自动换仓与 2027 日历切换，并在 Day 45–60 完成 1 次 ¥1,000–¥1,500 华泰涨乐全链路实操演练。
2. **可选收口与物理异盘备份**：按月手工将 `daily_stock_analysis/data/backups_close/` 同步至外置盘（不含 `.env` 明文）；待 60 日冻结期满再统一评审 `shadow → active` 及 `C1`（6M）/ `V1-E` 价值引擎增量研究。
3. **上游关系与治理校验**：相对上游 `ZhuLinsen/daily_stock_analysis`（已核对至 `v3.35.0`）保持硬分叉，仅按需手工 cherry-pick；每次改文档或 AI 协作资产后须运行 `check_ai_assets.py`、`check_ps1_encoding.py` 与 `check_docs.py --check / --strict-headers / --strict-config-keys / --changelog-coverage`。
