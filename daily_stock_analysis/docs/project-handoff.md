# 项目交接：现状、策略测试计划与数值加固

> 定位：给接手者（人或 AI）的项目全貌交接——两个项目的边界与契约、正在推的策略测试计划、这一轮数值加固的结论与证据、以及需要独立判断的未决项。｜ 建立：2026-12-03
> 状态：参考（过程性交接说明，不是运维真源；系统如何运行以各专题文档为准）
> 关联：[文档索引](INDEX.md)、[更新日志](CHANGELOG.md)、[策略中枢重构计划](REFACTOR-PLAN-STRATEGY-CENTRIC.md)、[多策略对比盘](strategy-compare-deck.md)、[策略目录](strategy-catalog.md)、[quant 交接](../../quant_research/HANDOFF.md)、[AGENTS.md](../../AGENTS.md)

## 1. 这份文档要解决什么

本文写给两类读者：**接手继续做的人或 AI**，以及**独立审核这一轮改动的人**。它回答四个问题：

1. 这个仓库在做什么，边界在哪（第 2 节）
2. 正在推的策略测试计划有哪些、各自在哪一步（第 3 节）
3. 2026-11-28 至 12-03 这一轮数值加固做了什么、证据是什么（第 4 节）
4. 哪些事需要接手者自己判断而不是照抄（第 5 至 8 节）

一个前提必须写在最前面：**第 3 节描述的是计划与装置，不是业绩**。本文不评估任何策略的收益能力，也不替代 `strategy-compare-deck.md` 的已知局限清单。

## 2. 项目情况

### 2.1 一个仓库，两个独立项目

| 项目 | 定位 | 关键入口 |
| --- | --- | --- |
| `daily_stock_analysis/`（dsa） | 股票智能分析系统，覆盖 A 股 / 港股 / 美股。主流程：抓取数据 → 技术分析 / 新闻检索 → LLM 分析 → 生成报告 → 通知推送 | `main.py`、`server.py`；Web `apps/dsa-web/`；Desktop `apps/dsa-desktop/`；核心 `src/core/`、`src/services/`、`src/repositories/`、`data_provider/`、`api/`、`bot/` |
| `quant_research/` | 独立量化研究子项目，与 dsa 并行；负责回测、预注册实验、Walk-Forward、过拟合审计、转债 PIT 数据 | `scripts/`（33 个脚本，15 个回测 / 研究入口）、`core/`、`tests/` |

**边界是硬规则**：`docs/agents/domain.md` 禁止跨项目 import。两个项目只通过三份文件契约通信，不共享代码。本地任务目录必须分别用 `dsa-` / `quant-` 前缀。

### 2.2 三份文件契约

| 契约 | 路径 | 说明 |
| --- | --- | --- |
| quant → dsa 的目标计划 | `quant_research/output/paper_tracking/current_plan.json` | schema `cb_current_plan_v2`；`targets` 给权重与价格，`blocked` / `manual_review` / `no_action_reason` 表达「为什么不做」 |
| runner ↔ quant 的裁决通道 | stdout JSON / `quant_research/output/strategy_intake/` | schema `strategy_intake_verdict_v1`，含 `data_as_of` / `verdict` / `metrics` / `oos_window` |
| dsa 侧模拟账本 | `daily_stock_analysis/output/simulation_ledger/` | 执行与持仓落账 |

### 2.3 当前阶段（这一节决定第 3 节的优先级）

`REFACTOR-PLAN-STRATEGY-CENTRIC.md` v5.0 的核心判断，基于 2026-09-26 的磁盘核实：

> **建设已超前于使用。** 系统能产出结构良好、理由清晰、数量合理的建议，但唯一用户连续 19 天零执行。真实账本最新成交停在 **2026-09-07**（建仓买入），09-24 操作单 `fills={}`。

所以计划中心从「建议的正确性」整体移到三件事：**意图的确认**（每条规则要么被用户签署要么明标未确认）、**执行的发生**（漏斗可见，断在哪一步有数据）、**节奏的自律**（无回应的建议自动休眠）。

**这个判断仍是当前规划的地基。** 如果它已不成立（例如用户已开始执行），则第 3 节与第 7 节的优先级需要整体重排——这是接手者首先要核对的一件事。

## 3. 策略测试计划现状

### 3.1 四份计划真源

| 真源 | 规模 | 状态 | 回答什么 |
| --- | --- | --- | --- |
| [REFACTOR-PLAN-STRATEGY-CENTRIC.md](REFACTOR-PLAN-STRATEGY-CENTRIC.md) | 147 行 | 真源（v5.0） | **规划唯一真源**：P0~P5 执行现状、U0~U6 阶段、顺序与依赖、明确不做 |
| [strategy-compare-deck.md](strategy-compare-deck.md) | 3728 行 | 真源 | 对比盘运维：槽位与资金、调度、三闸、审计、真钱草案、影子对照、账本契约、已知局限 |
| [strategy-catalog.md](strategy-catalog.md) | 196 行 | 真源 | **策略面登记**：状态机、风险谱系、已否决清单、用户部署偏好、运行时共存契约 |
| [quant_research/HANDOFF.md](../../quant_research/HANDOFF.md) | 362 行 | 真源 | quant 侧状态、冻结纪律、实验登记、五步快速恢复 |

另有 `quant_research/docs/` 10 篇，其中 4 份**冻结未运行**的预注册：`f8-stoploss-preregistration.md`、`h1-preregistration.md`、`h2-preregistration.md`、`ytm-true-preregistration.md`。当前研究周期的唯一真源是 `CB-RESEARCH-PLAN.md`。

### 3.2 对比盘：18 槽前向纸面跟踪

每槽起始本金 **¥12,411**（Y 槽为逆回购名义 ¥12,000 + 现金 ¥411）。真实价格 / 整手 / 佣金，**非券商下单**。

| 槽 | 策略 | 调仓节奏 |
| --- | --- | --- |
| A_动量 | 17 池 ETF 60 日动量 + MA250，top3 | 周一收盘轮 |
| B_轮动 | 3 资产 25 日动量 + 绝对过滤 | 周一收盘轮 |
| C_沪深300 / D_红利低波 | 被动基准 | 无 |
| E_可转债双低 | quant 引擎导出目标；**选债本体季频（rebalance=Q）** | 月度窗仅为重导出检查点 |
| F_小市值20 / F2_神帖对照 | tushare 流通市值升序；F 剔次新、单票 ≤¥2500 | 月度窗 |
| G_MWU融合 / H_MWU_CB融合 | MWU 融合动量 / 均值回归 / 防御 / 转债 PIT 双低 | 周一收盘轮 / 月度窗 |
| I_PEAD业绩预告 | tushare forecast 近 40 天预增等权 5 只 | 月度窗 |
| J_短期反转 | 21 交易日跌幅最深 5 只 | 月度窗 |
| K_项目选股 | 项目观察池（`build_buy_watchlist`） | 月度窗 |
| L_北向择时 | 北向净买入 250 日分位 | **观察态，不交易** |
| M_筹码集中度 | 股东户数降幅 ≥10% | 月度窗 |
| N_技术形态对照 | Sequoia-X 七形态扫描 | 月度窗（本机已激活，干净克隆下条件式跳过） |
| O_行业轮动 | 申万 L1 行业 20 日动量 → 前 3 行业 → 市值龙头 2 只 | 月度窗 |
| X_事件套利 | 要约收购 / 现金选择权 / 吸收合并 | 事件驱动 |
| Y_确定性收益 | 国债逆回购（节前 / 月末 GC001） | 节前最后交易日 14:30 后 |

调度：`DSA_Deck_Intraday` 每 20 分钟；`DSA_Deck_Close` 按 15:00:30 / 15:30:30 / 16:00:30 三次唤醒 + 16:45:30 / 19:00:30 盘后补缺。收盘轮不挂绝对时刻，靠「交易所时间 ≥15:00 且当日未跑过」的幂等键触发。

### 3.3 三道闸（并列独立判定）

| 闸 | 作用域 | 当前参数 |
| --- | --- | --- |
| E2 转债估值择时 | E 槽 | 2026-10-06 由水平门改为**回撤响应**：中位数自峰值回撤 ≥5% 进防御（E 减半），收窄至 ≥-2% 恢复满仓 |
| PE 分位总闸 | 11 槽（`etf_cycle` + `stock_cycle`） | 沪深 300 PE 10 年分位 >80% 减半 / <60% 解除（滞回）；**实测 60.3%，中性**；决策与执行分离 |
| 个股熔断 | F / F2 | 国证 2000（sz399303）单日 -3% → 减 1/3 进观察期，30 日历日内再触即清仓 |

熔断已有实测执行记录（2026-11-16 14:00 触发「国证2000 -3.02% → F/F2 减1/3」，持仓与现金变化、`_control` 状态持久化均已核对）。

### 3.4 策略状态机与风险分层

```
registered（登记）
→ replicating（quant 侧换源复现：真实费率 / 剔涨跌停 ST / 只用昨日数据）
→ 对照实验（池子扰动 + 参数扰动 + 样本外切分）
→ shadow（决策包只展示不落单，接 outcome 统计）
→ active（进决策包信号层）
任意阶段 → rejected（否决并记录负结果）/ dormant（休眠）
```

准入自动化由 `strategy_intake.py` 执行：`verdict=promote` 先过**数据新鲜度门**（`data_as_of` 滞后超阈值即拒绝并告警，不静默用过期数据裁决），再推进一档，**不允许跳级**；schema 缺字段或版本不符 → fail-closed。

| 层 | 预期年化 | 代表策略 | 状态 |
| --- | --- | --- | --- |
| 零风险（现金管理） | 1.5-2% | 国债逆回购、货币 ETF | **active** |
| 近零风险 | +几百元/年 | 转债打新 | **active** |
| 低风险（安全垫） | 3-6% | 转债高 YTM 底仓、封基折价套利、红利低波持有 | registered |
| 中风险（卫星仓） | 10-30% | ETF 四资产轮动、行业动量、多因子 ETF 轮动、小市值、红利网格 | registered |
| 高风险 | 30%+ | 小市值满仓、超短、杠杆 | 不推荐，仅记录 |

**已否决且留证**：转债双低合成因子（E1 四臂全负，修正后年化 -30.45%）、下修博弈（E3 328 事件，超额 -0.56%）。免回测直接 active 的只有逆回购与转债打新两类——理由是不属于「预测市场」。

**用户部署偏好（2026-09-27 登记）**：中风险候选是首选轨道，复现队列为 多因子（回撤最浅）→ 行业动量；小市值线维持 dormant；卫星仓位纪律 20-30% **不变**，调整属 U0 级决策需显式签署。

### 3.5 实时计划文件（2026-12-03 实测）

```
schema            = cb_current_plan_v2
generated_at      = 2026-12-03T11:18:52
pit_end           = 2026-12-02
capital_base      = 12411
latest_rebalance  = 2026-10-08
blocked           = {}
manual_review     = {}
targets           = 5 只转债，各 weight 0.2，price_source=pit_close
                    (113056.SH / 113058.SH / 113062.SH / 113631.SH / 113681.SH)
```

一个容易被误判的点：`latest_rebalance` 停在 10-08 **不是停滞**——E 槽本体是季频（`rebalance=Q`），月度窗只是重导出检查点，10-08 恰好是 Q4 窗口。核对时不要把它当成「两个月没调仓」的缺陷。

### 3.6 这一节的诚实判断

1. **装置完整度高于使用完整度**。18 槽、三闸、审计、影子对照、双备份都已建成，但「用户是否执行」这条链路仍是 P1.5 的缺口（`REFACTOR-PLAN` 标为 ◐：「首笔真实执行未发生」）。
2. **部分槽的结论受数据边界限制**。N 槽依赖 vendored Sequoia-X（约 299MB，不入库），干净克隆下条件式跳过；L 槽因 2024 年披露规则变更而冻结在观察态。这不是实现缺陷，是数据可得性边界。
3. **佣金假设未与真实券商核对**。万 0.845 + 最低 5 元是 quant 研究假设，`strategy-compare-deck.md` §13 明写「晋升真钱前必须核对」。
4. **账面强度不等于可复现**。E 槽的 `current_plan.json` 每日重生成，但真正的判定要看 runner 侧的成交与净值，二者不是同一个东西。

## 4. 数值加固这一轮（2026-11-28 至 12-03）

### 4.1 这一轮在做什么

由一个具体缺陷族驱动：**`nan` 与 `inf` 通过 `float()` / `int()` 静默进入业务逻辑，产生「不崩溃、不报错、数字看起来正常，但意思是错的」结果**。

### 4.2 验证状态

| 项目 | 结果 | 说明 |
| --- | --- | --- |
| 全量离线套件 | **8620 passed / 55 skipped / 0 failed** | 2026-12-03 01:34 完成，43 分 08 秒 |
| quant 套件 | **433 passed / 2 deselected** | 独立子项目 |
| 前端 dsa-web | **1242 passed**，`tsc` / `lint` / `build` 全 RC 0 | |
| `check_docs.py --check` | RC 0 | |
| `--strict-headers` | RC 0（checked=82 exempt=10 missing=0） | |
| `--strict-config-keys` | RC 0（stale=0 gap=0 undocumented=0） | |
| `check_ai_assets.py` | RC 0 | |
| `ci_gate.sh flake8` | RC 0 | |
| F821（未定义名字）全仓库 | 0 | |

**唯一的硬性缺口**：上表的全量结果早于最后 3 次提交（`869246a5` repositories 加固、`7add5d1a` ranker 加固、本文档整理）。这三者各自做了定向回归（repositories 相关 310 passed、screening 相关 272 passed），但**尚未跑过一次完整全量**。这是接手者第一件该做的事。

### 4.3 覆盖面：查过什么、没查什么

| 区域 | 规模 | 状态 |
| --- | --- | --- |
| `src/services/` | 50 个模块 | 已逐模块检查 |
| `src/services/screening/` | ranker / snapshot / normalize | 已检查 |
| `data_provider/` | 20 个模块 | 已检查 |
| `src/core/pipeline.py` | 4079 行，17 处转换 | **数值路径已审计，业务逻辑未逐行读** |
| `src/agent/` | tools / agents / events / disagreement / codex / chat_context | 已检查 |
| `src/repositories/` | 12 个文件 | 已检查 |
| `src/` 根目录 | 30 个文件 | 已检查 |
| `api/` | 13 处转换 | 已检查 |
| `bot/commands/` | 全部命令 | 已检查 |
| `quant_research/` | 独立子项目 | 已检查 |
| `apps/dsa-web/` | 前端 | 已检查 |
| `apps/dsa-desktop/` | Electron 主进程 | 已检查（已用 `Number.isFinite`，无缺陷） |

**未覆盖**：`src/core/pipeline.py` 的业务分支（尤其 `analyze_stock` 主体）、`quant_research/vendor/`（不入库）、桌面端打包链路。

### 4.4 13 种缺陷形态（按失败形态而非位置分类）

| # | 形态 | 特征 | 代表实例 |
| --- | --- | --- | --- |
| 1 | 无守卫 | 裸 `float()` / `int()` | `notification._format_percent` 连 `nan` 都不挡 |
| 2 | 半守卫（5 种拼写） | `math.isnan` / `x == x` / 字符串比 `nan` / `np.isnan` / `pd.isna` —— 都只识别 `nan`，`inf` 全漏 | `realtime_types.safe_float`、`akshare_fetcher._safe_float` |
| 3 | 守卫测错属性 | `x < -100`、`deepest > 0`、`isinstance(v, (int, float))`、`typeof v === number` —— 测量级或类型，不测有限性 | `list_positions_text` 的「现价不可信」标记 |
| 4 | 夹紧不是守卫 | `max(5.0, inf)` 仍是 `inf`；`min(1.0, nan)` 返回 `1.0`（`nan < 1.0` 为 `False`，`min` 返回第一个参数）—— **夹紧把坏输入转换成最有说服力的值** | `system_config` 超时、`decision_agent` 分数、`disagreement._safe_confidence`、`market_analyzer` index 维度 |
| 5 | 优雅降级掩盖 | broad `except` 返回 `{}` / `[]`，一个坏行让整个输出为空 | `build_target_position_caps`、`_run_daily_pipeline_locked` |
| 6 | 静默挂死 | `time.sleep(inf)` —— 无异常、无日志、无退出 | `screening._float_env` |
| 7 | 部分加固 | 修了兄弟成员中的 2 个，漏第 3 个 | 市场评分修了 breadth + limit，漏 index |
| 8 | 排序键污染 | `sorted(key=float(...))` 中 `inf` 排第一，脏数据占据下游第一个槽位 | `data_tools` 的「最大持仓」送进 LLM、`search_service` 的「首选实例」 |
| 9 | 研究结论污染 | 用脏数据算出看起来正常的研究结论 | `quant_research/overfit_audit` 的 PBO |
| 10 | 上游修了下游没修 | 共享函数必须自守，不能假设调用方正确 | `_do_fill` 修了但 `mark_order_filled` 没修 |
| 11 | 代码拷贝漂移 | 同一逻辑写 2-3 遍，修复时漏一份 | 三个 `purge_expired_*` |
| 12 | 成对函数不一致 | 文档上是一对、回落语义相同，实际行为不同 | `parse_env_int` 回落默认 vs `parse_env_float` 放行 `nan` |
| 13 | fail-open 静默关闭 | 异常被外层捕获后变成「放行」，失败形态与「本来没问题」无法区分 | `notification_noise` 噪音过滤自我关闭 |

### 4.5 改动原则与回滚

1. **只加守卫，不改契约**。`ttl <= 0` 表示强制刷新、`retention` 全零表示不注册任务、`weight = 0.0` 是真实清仓信号——既有语义一律保留，并各有测试钉住。
2. **回落值是文档化的默认值**，不是任意数。例如 ranker 的预算参数回落 `0`，因为周边 `max(..., 0)` 夹紧已把 `0` 读作「没有空间、裁掉这段」。
3. **非有限值的语义是「未知」而非「零」**。`nan` 现金不是「钱很多」也不是「没钱」，是「不知道有多少」。因此有些位置回落 `None`（显式缺失），有些回落默认值，取决于下游怎么消费。

回滚：每个提交独立为 `fix(scope): ...`，可 `git revert <sha>` 单独回滚。

### 4.6 自伤记录（供审核者评估风险）

共 15 次自己引入的缺陷。两类值得单列：

| 类型 | 次数 | 说明 |
| --- | --- | --- |
| 猜错函数名 / 签名 | 5 | 改为「先 grep 真实定义再写测试」后不再复现 |
| **helper 插入位置错误** | **2** | 一次插在 `@dataclass` 与 `class` 之间（抢占装饰器，81 个 collection 错误）；一次报告成功但实际未写入 |

**第二类是本轮最大操作风险**：批量插入 helper 时，锚点 `^def ` / `^class ` 会命中 `@dataclass` 下方的 `class`，把装饰器抢走。后续任何批量改写都应「改完立即 import 验证」而非只看 `py_compile`。

## 5. 需要接手者判断的事项

### 5.1 待验证

1. **跑一次完整全量**（约 45 分钟）：`cd daily_stock_analysis && python -m pytest -q -m "not network"`
2. **`pipeline.py` 业务逻辑未逐行读**：只审了 17 处数值转换，函数分支未通读
3. **§2.3 的核心判断是否仍成立**：若用户已开始执行建议，第 3 节与第 7 节的优先级需重排

### 5.2 需要决策

| 事项 | 现状 | 需要决定 |
| --- | --- | --- |
| **CHANGELOG 积压** | `[Unreleased]` 有 972 行（占全文 29%），最近发布 `3.31.0`（2026-08-23）。原因是 `auto-tag.yml` 按 AGENTS.md §9 为 opt-in，本轮 166 个提交都未带 `#patch` / `#minor` / `#major` | 触发一次发版 / 只做归档整理 / 保持现状等 maintainer 择机 |
| **`MARKDOWN_TO_IMAGE_*`** | 配置键存在，功能按设计 inert | 复活还是移除 |
| **`paper_trading_service.py`** | docstring 明写「未采纳、勿接线」，其 `float(info.get("price") or 0.0)` 缺口是记录在案的陷阱 | 是否正式移除 |
| **单标的实时行情 24 秒** | 观测到单次取数耗时 24.05 秒 | 是否需要「基础价格足够」的快速模式 |

### 5.3 建议但不强求

- `flake8 --select=F821` 加入 `ci_gate.sh` 的 `syntax_check()`（本轮已清零，可考虑阻断）
- 为 56 处既有 `F401` 建门禁
- 配置注册表 ↔ `Config` 字段 parity 门禁
- 密钥扫描门禁

## 6. 建议的独立复核路径

1. **跑全量**（见 5.1）
2. **抽查 3 个提交的 diff**，确认真的「只加守卫」：`5b645317`（市场评分 index）、`869246a5`（repositories 分页 + 持仓字段）、`7449cb46`（disagreement 置信度夹紧）
3. **验证既有契约没被改**：`test_realtime_cache_ttl_bounds.py` 中 `ttl <= 0` 应仍表示「强制刷新」
4. **区分测试类型**：本轮有几个测试是「镜像实现」——把逻辑复刻到测试里再断言，能证明守卫逻辑正确，**但证明不了产品代码调用了它**。这是真实技术债，第 7 节列为高优先级

## 7. 后续计划建议（供参考，非定论）

按投入产出比排序：

### 7.1 优先级高

1. **跑全量确认 0 failed**（阻塞项）
2. **核对 §2.3 的核心判断**（决定后面所有优先级）
3. **把「镜像实现」测试改为真实调用**——本轮最大的技术债
4. **决定 CHANGELOG 积压的处理方式**（影响发布节奏，不影响代码）

### 7.2 优先级中

5. **通读 `pipeline.py` 的业务逻辑分支**
6. **排查「共享函数依赖调用方校验」的剩余案例**（本轮发现 4 例，可能还有）
7. **把 13 种形态固化成 review 检查清单**，用于新代码评审
8. **推进 U0 / U1**：规则确认覆盖率与执行漏斗仍是主线缺口

### 7.3 优先级低

9. 门禁增强（F821 阻断、F401 清理、配置 parity、密钥扫描）
10. `MARKDOWN_TO_IMAGE_*` 与 `paper_trading_service.py` 的去留

## 8. 已知局限

1. **本文数字来自作者自己的统计**，未经独立核对。`353 个缺陷`、`1628 个测试`等计数基于 CHANGELOG 条目与 `git log`，可能存在重复计数。
2. **「已检查」不等于「无缺陷」**。标记为已检查的区域，结论是「按本轮 13 种形态的检查方法未发现新缺陷」，不排除其他类型问题。
3. **第 3 节描述的是计划与装置，不是业绩**。本文不评价任何策略的收益能力，也不替代 `strategy-compare-deck.md` §13 的已知局限清单。
4. **全量通过不代表业务正确**。测试覆盖的是断言过的行为，未断言的分支仍可能有错。
5. **本文写在 2026-12-03**，若后续有新提交，第 4.2 节的验证状态即失效。
