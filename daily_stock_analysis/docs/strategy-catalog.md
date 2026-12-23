# 策略目录：从调研到部署的唯一真源

> 定位：策略从调研到部署的状态机与登记真源，配合根 `strategies.yaml` 与 `strategy_intake` 消费端
> 状态：真源
> 关联：[文档索引](INDEX.md)、[策略中心重构计划 v6.0](REFACTOR-PLAN-STRATEGY-CENTRIC.md)、[quant 交接](../../quant_research/HANDOFF.md)、[文档编写规范](DOCUMENTATION-STANDARD.md)
> 最近修订：2026-12-23

来源：2025–2026 国内四大社区（知乎/聚宽/集思录/BigQuant/掘金）一手实盘调研及本项目 `quant_research` 真实费率与严苛滑点回测。运行时评估由 `src/services/strategy_engine.py`（消费 `strategies.yaml`）与 v6.0 14:25 独立管线（`run_v6_daily_1430.py`）承担。

---

## 一、状态机与接入管道

每个策略按状态推进，**未达 active 不产生实盘指令**：

```text
registered（登记：规则 + 适用资金与费率前提写清）
   → replicating（quant 侧换源复现：华泰不免五最低 5 元佣金 / 整手 / 零未来函数）
   → 对照实验（池子扰动 + 参数扰动 + 样本外 Walk-Forward 切分）
   → shadow（影子跟踪：14:30 信号只展示不落单，接 outcome 统计）
   → active（准入：进 14:30 行动卡 + 涨乐条件单参数输出）
任意阶段可 → rejected（否决并记录负结果）/ dormant（休眠）
```

**准入裁决自动化（`strategy_intake.py`）**：quant 侧把回测裁决报告 JSON（schema=`strategy_intake_verdict_v1`，含 `data_as_of/verdict/metrics/oos_window`）写入 `quant_research/output/strategy_intake/`，每日管线 `process_intake_dir` 按规则推进：

- `verdict=promote` → 先过**数据新鲜度门**与 **promotion_cap 上限门**，再推进一档（`registered → shadow → active`，不允许跳级）；
- `verdict=reject` → `rejected`；`verdict=hold` → 保持现状；
- schema 版本不匹配或缺失字段 → fail-closed 拒绝。

两类规则性正期望策略免回测直接 `active`（不属于预测市场）：
- **国债逆回购**：月末/节前无风险利率窗口；
- **转债打新**：信用申购零资金占用，下行由债底封住。

---

## 二、v6.0 风险谱系总表（按 1–2 万 + 华泰不免五口径）

| 层 | 预期年化 | 最大回撤 | 代表策略 | 当前状态 | 1–2 万不免五适配度 |
| --- | --- | --- | --- | --- | --- |
| 零风险（现金打底） | 1.5%–2% | ~0 | 国债逆回购（GC001/R-001）、场内货基/短债 ETF（`511880`/`511360`） | **active** | 高（替代买不起的 `511010`） |
| 近零风险（确定性增强） | +几百元/年 | 债底封住 | 可转债顶格打新 | **active** | 高（零资金占用） |
| **R1 保守防御（固收+全天候）** | **+8.4%** | **-9.0%** | **50%城投债 `511220`（~¥1,036/手）+ 25%红利低波 `512890` + 25%黄金 `518880`（偏离 `>8%` 且 `≥¥1,000` 再平衡，`conservative_all_weather_r1`）** | **shadow（已过预注册与 intake 裁决，`promotion_cap=shadow`）** | **极高**（8 年低换手，Sharpe `1.38` / `P(>0)=100%` / 3× 滑点 `+8.36%`） |
| **核心进取主力（v6.0 主引擎 B1）** | **+25.8%** | **-15.5%** | **跨资产 9 池 `Score/Vol` 动量 ETF 轮动（`lb=25, Top-1, buf=0.20` + QDII 低溢价替补链）** | **shadow（静默前向纸面验证中，`promotion_cap=shadow`）** | **极高**（单笔 ¥6.5k–¥13k，官复权 8 年 CAGR `+25.82%` / Sharpe `+1.09` / DSR `0.869`） |
| 机会型事件卫星（卫星 A） | 折价确定性 | 低–中 | 要约收购 / 吸收合并 / 现金选择权硬事件监控（`event_arbitrage_satellite_a`） | **shadow（后台公告流监控 + Web/飞书 v6 雷达 + 主板权限与期满噪声过滤）** | 高（单笔集中、持仓数周至数月、往返仅 ¥10） |
| **低频互补副引擎（卫星 B / C3）** | **+25.2%** | **-19.4%** | **主板真高股息（`OCF>=NI & 分红<=NI`）+ 成交额 `≥5000万` + 9M 动量 + 单行业 `≤1`（Top-2）** | **shadow（静默前向纸面验证中，`promotion_cap=shadow`）** | **高**（月频低换手；与 B1 相关性 `+0.15`，全量无截断 Leave-Top-3 `+27.16%`，真 ¥13k 分仓 CAGR `+26.50%` / MDD `-11.04%` / Sh `+1.35`） |
| **R5 激进个股对照（单票高息）** | **+21.7%** | **-35.2%** | **主板真高股息 9M 动量单票全仓 Top-1（`high_dividend_momentum_9m_top1`）** | **shadow（高风险对照影子赛道，`promotion_cap=shadow`）** | **中**（唯一过全部 R5 预注册门禁及 Leave-Top-3 `+7.80%`，但单票回撤仍显著高于双引擎，仅作激进对照） |
| 大资金/免五储备线 | 10%–18% | 15%–25% | 可转债真 YTM 因子（1–2 万防雷实测仅 `+3.02%` 已 `rejected`）、小市值+股息搅拌机 | **rejected / dormant（资金/免五达标后重估）** | 低（5 万+/免五门槛） |

---

## 三、现金管理层（active）

### 3.1 国债逆回购窗口（`reverse_repo_window`）

- **规则**：月末/季末/节假日前操作 1 天期 GC001（`204001`）/ R-001（`131810`），1,000 元起整数倍，券商 App“卖出”方向下单。
- **接入**：`strategy_engine.reverse_repo_window` 输出可用现金取整建议；空仓期结合华泰定时条件单/逆回购窗口减少闲置损耗。

### 3.2 转债打新（`cb_new_issue`）

- **规则**：信用申购零成本顶格申购；中签 T+2 16:00 前缴款；上市首日 14:50 前卖出落袋。
- **接入**：`BondNewIssueCalendarService` 负责申购/缴款/上市三段提醒，决策包汇总近 2 日待办。

---

## 四、核心进取主线（v6.0 Primary Track，已上线）

### 4.1 跨资产 9 池集中动量 ETF 轮动（`etf_cross_asset_r2_momentum`）

- **核心规则**：
  - **资产池（9 只低相关核心池，`feeds_snapshot_v6.pkl`）**：A 股核心（`510300`/`510500`/`159915`/`512480`/`512890`）+ 黄金（`518880`）+ 跨境纳指（`513100`）+ 恒生科技（`513180`）+ 豆粕商品（`159985`）；走弱全员转空仓/国债逆回购。
  - **打分与风控**：25 日加权对数回归斜率 × $R^2$ + 过热尖峰上限（`max_score=4.5`）+ 昨日单日暴跌 `-4%` 拒追 + **20% 换仓缓冲带 + 5 日冷却期（破零立刻止损）** + 跨境 QDII 实时溢价 `>5%` 拒追门控。
  - **盘中接管**：工作日 `14:25` 由 `DSA_V6_CrossAsset_1430` 驱动 `scripts/run_v6_daily_1430.py` 自动读取 `A股主账户-v6` 真实持仓，仅在发生真实操作时推飞书行动卡并附**华泰涨乐财富通硬止损 + 回落卖出条件单参数**。
- **8 年严苛实测（`2026-12-19` 全量分页无截断基线：2019-01–2026-12，¥13,000 起步，Tushare `qfq` 官复权 + 次日开盘成交 + 华泰最低 ¥5 + `0.2%` 往返滑点，DSR `N=28`）**：
  - 主引擎 B1（`Score/Vol, lb=25, Top-1, buf=0.20`）：月度口径 CAGR **`+25.82%`**、最大回撤 **`-15.45%`**、Calmar **`+1.67`**、Sharpe **`+1.09`**、DSR **`0.869`**；WF OOS **`+25.08%`**；`513100.SH` 触发 `>5%` 高溢价或缺失实时 IOPV 拦闸时自动启用低溢价替补链（`159941` → `513500` → `513520` 日经 225）；
  - 副引擎 C3（`high_dividend_momentum_9m`, `max_per_industry=1`, 09:30 零前视开盘闸）：全量无截断 CAGR **`+25.19%`**、最大回撤 **`-19.42%`**、Sharpe **`+0.95`**、DSR **`0.747`**，封禁前 3 / 前 5 大盈利股仍达 **`+27.16%`** / **`+25.69%`**；
  - 双引擎组合与真 ¥13k 分仓：全样本 `D_50_50` CAGR **`+27.27%`** / MDD **`-10.95%`** / DSR **`0.969`**，WF OOS **`+30.39%`** / Sharpe **`+1.42`** / `P(>512890)=98.9%`；真 ¥13k 单账户 `6.5k B1 + 6.5k C Top2(≤28元)` CAGR **`+26.50%`** / MDD **`-11.04%`** / Sharpe **`+1.35`**。两者均已产出正式 `strategy_intake_verdict_v1`（`promotion_cap=shadow`）进入静默前向纸面验证。

---

## 五、历史实验复验结论与卫星候选

| 策略 | 当前定性（2026-12-04 实测） | 事实依据 |
| --- | --- | --- |
| 原 17 池 ETF 慢动量（`etf_momentum`，`lookback=180/60`） | **已淘汰（由 4.1 替代）** | 原池 15 只高度重叠 A 股 ETF，`overfit_audit` 最优仅年化 `4.13%` / 回撤 `65.6%`，`grid_oos_validate` 样本外崩塌至 `-15.7%` |
| 可转债真 YTM 因子（`rebuild_true_ytm.py`） | **因子有效（留作 5 万+/免五储备）** | 2026-12-04 修复 100 倍票息与代理口径后重跑，**2021–2026 连续 6 年显著正 20 日 RankIC（`+0.069 ~ +0.165`）**；受 5 元底佣限制当前阶段不做多债摊大饼 |
| 转债下修博弈（E3，`e3_revision_events.py`） | **已修复重验 → FAIL（不做盲目全量下修）** | 2026-12-04 修复未来强赎截断后重跑，有效样本 328→**998 例**，平均收益 `+0.99%` / 平均超额 **`+0.18%`** / 胜率 `60.8%`，仍未过 `>2%` 预注册门 |
| 转债双低合成因子（E1） | **历史产物作废（暂不投入当前资金）** | `e1_composite_backtest.py` 绕开 `two_stage.py` 且零评级过滤，待未来大资金阶段重构 |
| 卫星 A：要约收购 / 吸收合并套利 (`event_arbitrage_satellite_a`) | **shadow（已接入 v6 实验室雷达）** | 东财全市场公告流实时监控 + 假套利排除 + 主板权限标注（688*/30*/北交所提示无权限）+ 14 日结构化事件入库，同步展示于 `/assistant/compare` 与 `/v6验证` |
| 卫星 B：主板真高股息 + 9M 动量 (`high_dividend_momentum_9m`) | **shadow（已通过实证与 intake 裁决）** | 全量无截断 PIT 实测 CAGR `+25.19%` / MDD `-19.42%` / DSR `0.747` / Leave-Top-3 `+27.16%` / Leave-Top-5 `+25.69%`，已接入全量分页月度 `--live` 纸面验证与 Web/飞书实验室 |
| R4 纯进攻高波 ETF 轮动（创/科/芯/券/恒科/纳，不降波 + MA20） | **预注册 FAIL（仅作纸面高波对照线，不晋级）** | 2019–2026 实测 CAGR `+21.62%` / Sharpe `0.91`，但最大回撤 `-41.02%` 触发 `-40%` 红线且收益低于跨资产 B1（`+26.23%`），不参与晋级熔断评估 |
| R5-A~D 无股息锚主板激进个股 Top-2（52周新高 / 业绩预告 PEAD / 困境反转 GARP / 中小盘错杀反转，含 MA120 对照） | **8 组全部 FAIL（诚实证伪淘汰）** | 2026-12-07 严格 PIT `ann_date` + ¥13k 实测：`R5-A` `-10.6%`（MDD `-89.3%`）、`R5-B` `-12.2%`（MDD `-75.7%`）、`R5-C` `+0.3%`（MDD `-58.5%`）、`R5-D` `+6.2%` 但 Leave-Top-3 跌至 `-3.8%`；印证 ¥1.3 万极端 2 股集中下无股息估值底的个股尾部方差无法收敛 |
| 纯个股隔离实验轨（`V1-E` 深度净现金+6M、`V1-D` 纯左侧、`SW-B1` 市场宽度 `<12%` 极恐慌抄底、`T1-A` 突破负期望对照） | **独立实验观察轨（零触碰核心 60 日冻结门禁）** | 2026-12-23 全量无截断 PIT 审计：`V1-E` `+24.39%` / MDD `-23.19%` / Leave-Top-3 `+21.20%`；`SW-B1` 全年 87.2% 空仓（CAGR `+10.17%` / MDD `-17.08%` / 胜率 `68.3%` / 2022 熊市 `+35.2%` / 与 B1·C3·V1-E 相关 `0.06/-0.12/0.02`，四引擎组合 MDD 压至 `-7.94%` / Sh `1.72`）；同期 `V2-A/A0` 股东回报、`V2-B` 单季业绩拐点、`SW-A` RSI-2 回踩与 `SW-C` 双周敏捷波段全部证伪淘汰 |

---

## 六、已明确排除（1–2 万不免五阶段）

| 策略 | 判决 | 实测 / 调研依据 |
| --- | --- | --- |
| 转债多标的摊大饼（5–10 只月频/周频双低） | **排除（当前资金与费率下）** | `real_fee_sensitivity.json` 实测 ¥10,000 月频双低 6 年年化仅 `1.90%`，¥5 底佣吃掉 ¥2,125；强改集中 1–2 只转债实测最大回撤达 `-44.7% ~ -58.9%` |
| 小市值分散轮动（5–20 只） | **排除（当前资金与费率下）** | 不免五下月换 20 只 = ¥200/月 = 本金 `1.61%/月`（年化 19% 纯佣金磨损），且 100 股一手限制下买不全 |
| 微型高频网格（单格 1,000–2,000 元） | **排除（不免五下）** | 单笔 ¥1,500 往返佣金 ¥10 = `0.67%`，网格利润几乎全被底佣吞噬 |
| LOF 高溢价申购套利 | **排除（不作主力）** | 2026 年 8 月沪深交易所拟完善 LOF 退出机制（商品期货与 QDII LOF 最晚 2027 年底退市）；T+2 衰减与跌停杀溢价下小资金全量实测亏损 |
| 两融杠杆 / 非合规外挂下单 | **排除** | 资金与合规红线 |
| LLM 直接输出买卖价位指令 | **排除（架构级）** | LLM 仅负责公告/新闻排雷与复盘解释，买卖与仓位严格由可回测规则产生 |

---

## 七、运行时策略共存契约与未接线清单

部署中的策略分布在三套命名空间：

| 命名空间 | 角色 | 真源 / 消费方 |
| --- | --- | --- |
| 仓库根 `strategies.yaml` | 策略身份与状态注册表 | `strategy_intake` + `strategy_autostop` |
| `src/services/strategies/` | 运行时持仓/风控决策模块 | `portfolio_compositor.compose_account_decision` |
| `daily_stock_analysis/strategies/*.yaml` | Agent 分析技能提示词 | `src/agent/skills/`（不直接下交易指令） |

**唯一裁决顺序**（`src/services/strategies/types.py` `TIER_PRIORITY`）：
`exit_rule(10) > risk_control(20) > cash_management(30) > low_risk(35) > satellite(40)`

**规则确认台账状态（2026-12-04 已修复）**：`src/services/rule_confirmation_service.py` 路径已修正为 `data/rule_confirmations.jsonl` 并补真实路径回归单测，早期 AI 代签台账已归档为 `data/rule_confirmations.archived_20261204.jsonl`。

### 已建·未接线清单

| 组件 | 状态 | 风险 / 后果 |
| --- | --- | --- |
| `compose()` 归并 / `adapters` / `evaluate_strategy_outputs` | 已建+测试，**未接入运行时** | 两套归并器并存；Wave 3 接入新集中动量买侧时统一收口 |
| `apply_budget_gate`（mandate 预算帽） | 已建+测试；仅约束未接线的组合器买入腿 | 手工 `/买入` 与组合器口径未统一 |
| `strategy_autostop` / `v6_forward_gate` | `strategy_autostop` 保持 API/手动触发、**无管线调用点**；v6.0 前向验证由独立 `evaluate_v6_forward_gate()` 接线（`run_v6_daily_1430.py --paper-ledger`、`v6_lab_service.py`、`/assistant/compare` 与 `/v6验证`） | `strategy_autostop.evaluate()` 仍无调度调用；v6.0 影子期观察日静默追踪，触及 `-20%` 回撤红线或满 `60` 日可评审里程碑时经 `strategy_autostop` 路由去重提醒 |
| `strategy_intake` 裁决报告 | **已打通**（`build_v6_intake_verdicts.py` → `output/strategy_intake/` → `strategy_intake.py`） | B1/C3 已签发 `promote(cap=shadow)`、旧 `etf_momentum`/`cb_ytm_floor` 已签发 `reject`；满 3–6 个月前向证据后再评估 `shadow → active` |

---

## 八、关联文档

| 文档 | 关系 |
| --- | --- |
| [REFACTOR-PLAN-STRATEGY-CENTRIC.md](REFACTOR-PLAN-STRATEGY-CENTRIC.md) | v6.0 集中接管路线唯一真源 |
| [account-decision-rules.md](account-decision-rules.md) | 持仓管理规则溯源 |
| [decision-layer-changelog.md](decision-layer-changelog.md) | 在线决策层参数变更与回放留痕 |
| `strategies.yaml`（仓库根） | 策略状态注册表 |
