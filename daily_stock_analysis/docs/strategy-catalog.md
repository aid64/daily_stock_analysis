# 策略目录：从调研到部署的唯一真源

> 定位：策略从调研到部署的状态机与登记真源，配合根 `strategies.yaml` 与 `strategy_intake` 消费端
> 状态：真源
> 关联：[文档索引](INDEX.md)、[策略中心重构计划 v6.0](REFACTOR-PLAN-STRATEGY-CENTRIC.md)、[quant 交接](../../quant_research/HANDOFF.md)、[文档编写规范](DOCUMENTATION-STANDARD.md)
> 最近修订：2026-12-03

来源：2025–2026 知乎/集思录/量化社区实盘调研及本项目 `quant_research` 真实费率回测。运行时评估由 `src/services/strategy_engine.py` 消费仓库根 `strategies.yaml` 承担；未达 `active` 的策略不产生实盘可执行指令。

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
| **核心进取主力（v6.0 主线）** | **15%–25%+** | **20%–30%** | **跨资产集中动量 ETF 轮动（Top-1 主力 / Top-2 稳健，20–25 日 $R^2$ 斜率 + 涨乐条件单）** | **replicating（Wave 2 优先过闸）** | **极高**（单笔 ¥7.5k–¥15k，佣金压至万 6.7–千 1.3，免印花税，无单票暴雷） |
| 事件卫星（待修 Bug 重验） | 待重验 | 15%–25% | 可转债下修/强赎事件驱动、高 YTM 债底（大资金/免五储备） | **registered（历史结论作废待重验）** | 中（仅机会型集中参与，不做摊大饼） |
| 高波动个股卫星 | 20%+ | 30%+ | 筹码集中度 / 趋势主线强势股集中波段（1–2 只） | registered（观察） | 低–中（印花税 + T+1 + 一手门槛高） |

---

## 三、现金管理层（active）

### 3.1 国债逆回购窗口（`reverse_repo_window`）

- **规则**：月末/季末/节假日前操作 1 天期 GC001（`204001`）/ R-001（`131810`），1,000 元起整数倍，券商 App“卖出”方向下单。
- **接入**：`strategy_engine.reverse_repo_window` 输出可用现金取整建议；空仓期结合华泰定时条件单/逆回购窗口减少闲置损耗。

### 3.2 转债打新（`cb_new_issue`）

- **规则**：信用申购零成本顶格申购；中签 T+2 16:00 前缴款；上市首日 14:50 前卖出落袋。
- **接入**：`BondNewIssueCalendarService` 负责申购/缴款/上市三段提醒，决策包汇总近 2 日待办。

---

## 四、核心进取主线（v6.0 Primary Track）

### 4.1 跨资产集中动量 ETF 轮动（`etf_cross_asset_r2_momentum`）

- **核心规则**：
  - **资产池（7–9 只低相关核心池）**：A 股宽基/成长/行业/红利（`510300`/`159915`/`588000`/`512480`/`512880`/`512890`）+ 黄金（`518880`）+ Wave 2 补入的跨境低相关标的（纳指 `513100`/`159941`、标普 `513500`、恒生科技 `513180`、豆粕 `159985`）+ 场内货基防守（`511880`）。
  - **打分与过滤**：20–25 日加权对数回归斜率 × $R^2$；全池得分 ≤ 门槛则切防御现金/货基；**集中持有 Top-1（主力）或 Top-2（稳健）**；最小持仓 3–5 个交易日防震荡反复换手。
  - **盘中接管**：每日 14:30 触发检测，信号切换时推飞书行动卡并输出**华泰涨乐财富通回落卖出 + 硬止损条件单参数**。
- **本地初验数据（2019–2026，¥15,000 本金，华泰最低 ¥5 佣金 + 双边 10bp 滑点，核心 7 池未加纳指/恒科）**：
  - `lb=20, Top-1, minHold=5`：8 年年化 **`+18.7%`**、最大回撤 `-28.3%`、夏普 `+0.82`，8 年 467 笔交易（年均 58 笔 ≈ 每周 1–2 次），8 年总佣金仅 ¥2,335。
  - 参数邻域 `lb ∈ {20, 25, 30} × Top ∈ {1, 2} × minHold ∈ {3, 5}` 全部 9 组均实现 `+10.2% ~ +18.7%` 扣费后正年化。
- **下一步准入门槛（Wave 2）**：在 `quant_research` 中补齐跨境 ETF 数据后执行预注册 + Walk-Forward + 池子扰动 + DSR 审计，达标后经 `strategy_intake` 推进至 `shadow → active`。

---

## 五、历史实验状态修订与待重验候选

| 策略 | 当前定性 | 事实依据 |
| --- | --- | --- |
| 原 17 池 ETF 慢动量（`etf_momentum`，`lookback=180/60`） | **已淘汰（由 4.1 替代）** | 原池 15 只高度重叠 A 股 ETF，`overfit_audit` 最优仅年化 `4.13%` / 回撤 `65.6%`，`grid_oos_validate` 样本外崩塌至 `-15.7%` |
| 转债双低合成因子（E1）与 `ytm_true` 策略 | **历史结论作废（待 Wave 2 修 Bug 重验）** | `rebuild_true_ytm.py` 存在 100 倍票息错误，`e1_composite_backtest.py` 绕开 `two_stage.py` 且零评级过滤；重验后仅作大资金/免五储备 |
| 转债下修博弈（E3） | **历史结论作废（待 Wave 2 修 Bug 重验）** | `e3_revision_events.py` 排除了未来发生强赎的转债（867/880 前视截断偏差），需改用 `ann_date <= event_date` 重测 |
| 红利低波持有（不做择时） | **registered（作为跨资产池组件，不单独满仓）** | 单独满仓收益偏保守，更适合作为跨资产核心池中的防御进攻腿之一 |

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

**规则确认台账状态（2026-12-03 核实）**：`src/services/rule_confirmation_service.py` 存在 `parents[1]` 路径错位 bug，导致生产环境尚未读取 `data/rule_confirmations.jsonl`（且原 5 条记录均为早期 AI 代签）；将在 Wave 1 修复路径 bug 并重新由用户签署 v6.0 规则。

### 已建·未接线清单

| 组件 | 状态 | 风险 / 后果 |
| --- | --- | --- |
| `compose()` 归并 / `adapters` / `evaluate_strategy_outputs` | 已建+测试，**未接入运行时** | 两套归并器并存；Wave 3 接入新集中动量买侧时统一收口 |
| `apply_budget_gate`（mandate 预算帽） | 已建+测试；仅约束未接线的组合器买入腿 | 手工 `/买入` 与组合器口径未统一 |
| `strategy_autostop` | service/API/dormant 回写齐备；**无管线调用点、无运行数据源** | 策略劣化不会自动暂停（仅手动/API 触发） |
| `strategy_intake` 裁决报告 | 消费端+生产端齐备；`output/strategy_intake/` 当前无有效报告 | 待 Wave 2 跨资产 ETF 轮动回测过闸后生成首份正式报告 |

---

## 八、关联文档

| 文档 | 关系 |
| --- | --- |
| [REFACTOR-PLAN-STRATEGY-CENTRIC.md](REFACTOR-PLAN-STRATEGY-CENTRIC.md) | v6.0 集中接管路线唯一真源 |
| [account-decision-rules.md](account-decision-rules.md) | 持仓管理规则溯源 |
| [decision-layer-changelog.md](decision-layer-changelog.md) | 在线决策层参数变更与回放留痕 |
| `strategies.yaml`（仓库根） | 策略状态注册表 |
