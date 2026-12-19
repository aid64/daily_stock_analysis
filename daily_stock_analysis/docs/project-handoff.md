# 项目交接：现状、实测基线与 v6.0 策略验证工作台

> 定位：2026-12-05 项目交接与架构总览，记录双项目契约、已完成重构与验证基线、运行态及后续纪律
> 状态：参考（阶段交接快照，不替代运维真源）
> 关联：[文档索引](INDEX.md)、[更新日志](CHANGELOG.md)、[策略中心重构计划 v6.0](REFACTOR-PLAN-STRATEGY-CENTRIC.md)、[多策略对比盘](strategy-compare-deck.md)、[策略目录](strategy-catalog.md)、[quant 交接](../../quant_research/HANDOFF.md)、[AGENTS.md](../../AGENTS.md)
> 最近修订：2026-12-19

## 1. 一句话定位

这是一个面向**中国市场 ¥13,000（1–2 万级）本金、华泰不免五（最低 ¥5/笔）、仅主板权限**的个人量化策略验证与半自动交易辅助工作台。当前处于**零实仓、静默前向纸面验证阶段**，核心规划唯一真源为 [REFACTOR-PLAN-STRATEGY-CENTRIC.md](REFACTOR-PLAN-STRATEGY-CENTRIC.md)。

## 2. 双项目边界与文件契约

| 项目 | 定位 | 关键入口 |
| --- | --- | --- |
| `daily_stock_analysis/`（dsa） | 交易决策辅助、v6.0 前向纸面验证台账、Web/飞书验证实验室、策略准入消费与精简对比盘 | `main.py`、`server.py`、`scripts/run_v6_daily_1430.py`、`scripts/v6_paper_tracker.py`、`src/services/v6_lab_service.py`、`src/services/strategy_intake.py`；Web `/assistant/compare` |
| `quant_research/` | 独立量化研究子项目：跨资产官复权 ETF 引擎、主板真高股息 PIT 引擎、WF/Bootstrap/对抗压测与准入裁决生产端 | `backtest/cross_asset_etf.py`、`backtest/high_dividend_momentum.py`、`scripts/`、`core/`、`tests/`（**456 passed offline**） |

**硬边界**：[docs/agents/domain.md](../../docs/agents/domain.md) 禁止跨项目 Python `import`，两项目仅通过已登记文件与子进程契约通信：

| 契约 | 路径 | 说明 |
| --- | --- | --- |
| v6.0 B1 实时信号 | `quant_research/output/cross_asset_v6_latest_signal.json` | 含 `Score/Vol` 得分、实时 IOPV 拦截与 `QDII_SUBSTITUTE_CHAINS` 自动替补 |
| v6.0 C3 月度信号 | `quant_research/output/satellite_b_v6_latest_signal.json` | 由 `export_satellite_b_signal.py --live` 增量生成（含 `industry` 与 `max_per_industry=1`） |
| 统计与对抗审计 | `quant_research/output/direction_comparison_2019_2026.json` / `v6_walk_forward_bootstrap_audit.json` / `v6_stress_audit.json` | `v6_lab_service.py` 只读聚合，供 Web `/assistant/compare` 与飞书 `/v6验证` 展示 |
| 正式准入裁决 | `quant_research/output/strategy_intake/*.json` | schema `strategy_intake_verdict_v1`，`build_v6_intake_verdicts.py` 产出（`promotion_cap=shadow`），`strategy_intake.py` 幂等消费 |
| 纯个股实验观察轨 | `quant_research/output/experimental_stock_latest_signal.json` / `experimental_stock_audit_2019_2026.json` | schema `experimental_stock_signal_v1`，独立台账 `v6_experimental_ledger.json`（不触碰核心 60 日门禁） |
| 转债目标计划 | `quant_research/output/paper_tracking/current_plan.json` | schema `cb_current_plan_v2` |

## 3. 2026-12-05 运行态与已完成事项（Wave 1 / 2 / 3 全部闭环）

### 3.1 账户、服务与计划任务实况

1. **真实账本与零实仓纪律**：活跃主账户 `id=3`（`A股主账户-v6`，`华泰证券(不免五)`）保持 **¥13,000.00 全现金空仓**；根 `strategies.yaml` 已将 B1（`etf_cross_asset_r2_momentum`）与 C3（`high_dividend_momentum_9m`）机器锁死于 `shadow`（`promotion_cap=shadow`），将旧 `etf_momentum` 与 `cb_ytm_floor` 落为 `rejected`。
2. **静默九曲线核心纸面验证 + 独立实验观察轨**：`DSA_V6_CrossAsset_1430`（工作日 `14:25`，`15:00` 后补跑自动降级 `--mark-only` 防前视）默认 `--paper-ledger` 静默运行，核心台账记录 `R1`/`E`/`B1`/`C`/`R4`/`R5` 与双基准共 8 条实测赛道并实时合成 `D_50_50_双引擎(合成)`（同步输出 `2026-12-10` 护栏后同起跑线净窗口 `clean_window`）；独立实验台账 `v6_experimental_ledger.json` 隔离追踪 `V1-E`/`V1-D`/`T1-A`。
3. **Web 实验室、飞书命令与电源加固**：常驻服务健康运行于 `http://127.0.0.1:8000`（已配飞书与国内行情 `NO_PROXY` 直连白名单）；`scripts/power_daytime.ps1` 已覆盖全部电源方案的 AC/DC 唤醒定时器（`RTCWAKE=1`）与日间防二次休眠（`UNATTENDSLEEP=0`）；Web `/assistant/compare` 与飞书 `/v6验证` 共源展示核心九曲线、实验观察轨与已过滤期满噪声的卫星 A 硬事件雷达。
4. **对比盘减负与灾备**：对比盘已由 18 槽精简至 6 个活槽（`M_筹码集中度` 已修复 `stk_holdernumber` 5,500 行分页截断并经 28.87 万行 8 年 PIT 审计证伪 `+2.88% CAGR / DSR 0.071`，仅留作数据管道对照，不晋级实盘），`compare_deck_audit.py` 34 项全绿（`正常`）。
5. **2027 交易日历已核验**：`2026-12-19` 实测比对 Tushare 上交所 2027 全年 243 个开市日，`output/sse_trade_cal_cache.json` 100% 逐日吻合（跨年首交易日 `2027-01-04`）。

### 3.2 `quant_research/` 实证定论（统一 ¥13,000 + 华泰 ¥5 + 印花税 + 差别化红利税 + 0.2% 滑点，DSR `N=17`）

- **主引擎 B1（跨资产 9 池 `Score/Vol` + QDII 低溢价自动替补）**：Tushare `qfq` 官复权（原子落盘 + `cached_qfq` 防降级），全样本 CAGR **`+26.23%`** / MDD **`-15.45%`** / Sharpe **`+1.11`** / DSR **`0.922`** / 8/8 正年；WF OOS **`+25.53%`**；`513100.SH` 高溢价被拦时自动替补低溢价 `513520.SH`（日经 225）。
- **副引擎 C3（主板真高股息 + 流动性 `≥5000万` + 9M 动量 + `max_per_industry=1` + 09:30 零前视开盘闸）**：全样本 CAGR **`+28.65%`** / MDD **`-15.44%`** / Sharpe **`+1.08`** / DSR **`0.906`**；永久封禁前 5 大盈利股后仍达 **`+24.86%`**；与 B1 相关性仅 **`+0.16`**。
- **双引擎与真 ¥13,000 单账户分仓**：严格样本外 WF OOS `D_50_50` CAGR **`+32.28%`** / Sharpe **`+1.49`** / 2,000 次分块自助法 `P(>512890)=99.0%`；真实 ¥13,000 单账户 `¥6.5k B1 + ¥6.5k C9M Top2(≤28元)` 无假想免佣再平衡仍达 CAGR **`+28.08%`** / MDD **`-11.81%`** / Sharpe **`+1.40`** / **8/8 正年**。
- **明确淘汰**：纯 A 股 7 池 ETF（`+2.64%` / MDD `-59.7%`）、防雷后转债高 YTM（`+3.02%` / DSR `0.197`）、E3 全量下修（`+0.18%` 未过门槛）、2025–2026 双低失效（已由 `double_low_verdict.py` 证伪）。

## 4. 后续保留事项与治理命令

1. **当前阶段核心纪律（2026-12 → 2027-Q2）**：保持零实仓静默积累 3–6 个月真实前向纸面验证样本；12 月下旬刷新 2027 交易日历。
2. **可选增量扩展**：按需开发「卫星 A：要约收购 / 吸收合并硬事件自动扫描器」、按需收口 `docs/agents/domain.md §3` 登记的 5 处历史转债直读耦合。
3. **上游关系与治理校验**：相对上游 `ZhuLinsen/daily_stock_analysis`（已核对至 `v3.35.0`）保持硬分叉，仅按需手工 cherry-pick；每次改文档或 AI 协作资产后须运行 `check_ai_assets.py`、`check_ps1_encoding.py` 与 `check_docs.py --check / --strict-headers / --strict-config-keys / --changelog-coverage`。
