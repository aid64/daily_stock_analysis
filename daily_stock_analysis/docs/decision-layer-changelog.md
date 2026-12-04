# 在线决策层变更留痕（decision-layer-changelog）

> 定位：在线决策层（结构锚价位 / 破位分档 / 组合器）参数变更留痕与回放基线纪律
> 状态：真源
> 关联：[文档索引](INDEX.md)、[账户决策规则溯源](account-decision-rules.md)、[文档编写规范](DOCUMENTATION-STANDARD.md)
> 最近修订：2026-12-03

目的：对每天输出买卖指令的三层启发式（结构锚价位、破位分档、组合器参数）施加变更留痕纪律——任何参数或算法变更前须先跑 `scripts/replay_decision_layer.py` 回放对照，记录判决变化，不得静默调参。

---

## 2026-12-03 实测核正

- 下文 2026-09-27 记录的“U0 未确认披露行不再出现、R2 停用生效”经源码核实尚未在生产生效：`src/services/rule_confirmation_service.py` 存在 `parents[1]` 路径错位 bug，68 天未读取 `data/rule_confirmations.jsonl`；且真实持仓已为空仓，将于 v6.0 Wave 1 修复路径并重建规则确认台账。

---

## 三层参数清单（截至 2026-09-23）

| 层 | 参数 | 当前值 | 位置 | 验证状态 |
|---|---|---|---|---|
| 结构锚价位 | window / buffer_atr / min_spacing | 20 / 1.5 / 0.02 | `scripts/regen_price_rules.py` | 未回测 |
| 破位分档 | deep_pct / shallow_pct / persist_days / volume_spike / volume_shrink / fresh_days / wait_max_consecutive | 5.0 / 2.0 / 5 / 1.3 / 0.7 / 1 / 2 | `account_decision_service.BreachThresholds` | 未回测 |
| 组合器·集中度/择时 | concentration_threshold_pct / E2_DEFENSIVE_THRESHOLD | 35.0 / 0.80 | `account_decision_service` | 未回测 |
| 组合器·归并（P2） | 优先级链 TIER_PRIORITY / 容忍带（默认=不足一手）/ position_sizer 单票 max_position_pct / 总敞口 max_total_exposure_pct | exit 10<risk 20<cash 30<low 35<sat 40 / 一手 / 25% / 95% | `src/services/strategies/types.py` TIER_PRIORITY、`portfolio_compositor.compose`+`apply_budget_gate`、`mandate.yaml` risk | 结构值（社区共识），未回测 |

---

## 2026-09-27 治理与披露变更（无判决变更）

- strategy_intake 新增 **promotion_cap 上限门**（fail-closed）：报告声明 cap=shadow 时
  shadow→active 被拒。属**准入治理**，不改三层参数、不改任何当日判决；
  etf_momentum 当前仍 registered（`output/strategy_intake/` 无报告在途）。
- U0 未确认披露行（决策包依据区）：纯展示；当前 5 条规则已全部签署（R2 停用），
  该行不出现。**无判决变更**。
- 对照说明：两者都不涉及结构锚价位/破位分档/组合器参数 → 无需回放对照；
  记录于此以满足"变更留痕"纪律。

---

## 基线回放（2026-09-21，000899 + 002475，最近 60 / 32 评估日）

命令：`py scripts/replay_decision_layer.py --symbols 000899,002475 --days 60`

### 关键发现（P0.9 的核心价值）

1. **破位分档阈值在真实数据上几乎不改变判决。** 对 deep_pct(3/4/6/7)、shallow_pct(1/1.5/2.5/3)、persist_days(3/4/7/10)、volume_spike(1.2/1.5/2.0)、fresh_days(0/2/3) 逐个扰动，000899 判决分布恒为 `{hold:59, half:1}`、002475 恒为 `{hold:32}` —— **纹丝不动**。原因：结构锚价位下历史破位事件本就极稀（60 天仅 1 天破位），破位分档那套"深度/持续/量能/首日降档"的精心设计在实盘里基本没有触发机会。

2. **真正决定"卖不卖"的是价位锚的 window 参数，不是破位分档。**
   ```
   window=10  → 破位 3/60 日   （half×2~3, 偶尔 wait）
   window=20  → 破位 1/60 日   （half×1）      ← 当前值
   window=30  → 破位 0/51 日   （全 hold）
   ```
   同一套破位逻辑，只因止损位取 10 日还是 30 日低点，判决从"3 次减半"变成"零动作"。**这一层才是决策的实际开关。**

3. **buffer_atr 影响较小**：window 固定时，buffer 1.0→2.0 只改变个位数破位日，且多在 half/wait 间移动，不产生"立即全卖"。

### 结论与行动

- 破位分档（深度/持续/量能/首日降档）目前是**过度设计**：它的分档精度在真实破位频率下用不上。保留（作为破位真发生时的分级依据）但**不应再投入调参精力**，直到破位样本积累到有统计意义。
- **价位锚 window 是真正该验证的参数**：它单点决定卖出触发频率。当前 window=20 属中间值（10 太灵敏、30 从不触发），但"20 是否最优"未回测——列为后续验证优先项。
- 这印证了外部审视的判断："破位分档 × 结构锚复合无回放"的风险点，回放后发现风险不在分档、在价位锚。

---

## 变更留痕规范

今后改动这三层任一参数/算法，**必须**在此追加一条，含：

```
### YYYY-MM-DD 变更：<层> <参数> <旧值> → <新值>
- 动机：为什么改
- 回放 diff：改前 vs 改后，哪些标的/哪些评估日判决改变（跑 replay_decision_layer 前后对比）
- 人工确认：变更是否符合预期（不符合则回滚）
```

未附回放 diff 的参数变更视为"静默调参"，违反 P0.9 纪律。

### 2026-09-21 基线建立
- 破位阈值从硬编码提为 `BreachThresholds`（默认值=原硬编码值，`diagnose_breach(thresholds=None)` 行为逐字节不变，19 项单测通过）。
- 建立回放工具与上述基线，无判决变更（纯提取参数 + 建纪律）。

### 2026-09-23 变更：集中度目标算法（组合器层，P1.5 / v4.2 发现#5）
- **变更**：`src/services/strategies/concentration.py` `apply_concentration_targets` 增加账户规模感知路径——阈值内预算不足一手时，旧逻辑"减仓到阈值内"数学上等于清仓（target=0），新逻辑改为：多手持仓 → 保底一手分批降低（target=1 手）并披露"卖出后仍超阈值"；仅持一手 → 持有 + "账户过小需加仓/入金稀释"提示。
- **动机**：实测 2026-09-23 真实账户，002475 总值 ¥13,461、35% 预算 ¥4,711 < 一手 ¥5,495 → 旧算法连续输出"卖出全部 200 股"（09-15~09-23 操作单连续 9 天 pending/fills=0，不可执行建议很可能是零执行成因，不是用户惰性）。
- **回放 diff**（真实账户快照，变更前后对照）：
  | 标的 | 场景 | 变更前 | 变更后 |
  | --- | --- | --- | --- |
  | 002475 | REDUCE，预算<一手，200 股 | target=0（清仓指令：卖出 200 股） | target=100（保底一手：卖出 100 股，披露"卖出后仍将超阈值"） |
  | 002475 | REDUCE，预算<一手，仅 100 股 | target=0（清仓指令） | HOLD + "已是最小持仓单位…需稀释"（无指令） |
  | 002475 | REDUCE，预算≥一手（如 total=20000） | 正常减仓 | **不变**（原路径保留） |
  | 000899 | 任意（预算 ¥4,711 > 一手 ¥923） | 正常/退化持有 | **不变** |
- 回归钉死：`test_real_account_002475_regression` + `test_reduce_floor_one_lot_when_budget_under_one_lot` + `test_reduce_holds_when_only_one_lot_and_budget_under_one_lot`。
- **影响面**：仅 REDUCE 且预算不足一手的场景（当前账户仅 002475）；止损/止盈（SELL）路径逐字节不变——黄金基线 3 项（钉死止损路径）零改动通过。
- **人工确认**：✅ 已确认（2026-09-23 用户裁决采纳）——真实账户只读渲染效果经用户过目：002475 动作卡从"卖出全部 200 股"变为"保底一手卖 100 留 100"，依据行完整讲清"预算不足一手、卖出后仍超阈值、需稀释"。若后续需回滚，revert 本条对应 commit（黄金基线守门不受影响）。

### 2026-09-23 变更：决策包渲染——动作卡驱动规则标签（P1.5 / v4.2 发现#6）
- **变更**：`render_decision_package` 动作卡片依据行加 `[止损规则]/[止盈规则]/[集中度规则]` 前缀（纯展示，不改 verdict/target）。
- **动机**：实测 002475 卖出量 200→100→200 跳变实为"止损减半"与"集中度清仓"两机制在不同交易日交替主导，文案未讲清，用户看到形似指令、背后理由已换。
- **回放 diff**：无判决变更（纯渲染）；黄金基线渲染承载行新增 `[止损规则]` 断言。
- **人工确认**：⏳ 待用户在下次决策包中查看标签是否符合预期。

### 2026-09-23 新增：组合器归并层参数（P2）——建立回放纪律，暂无判决变更
- **变更**：新增组合器归并层（`portfolio_compositor.compose` + `apply_budget_gate`），引入三组结构参数——优先级链 `TIER_PRIORITY`（exit 10 < risk 20 < cash 30 < low 35 < sat 40）、容忍带（默认=不足一手，与 order_sheet 既有口径一致）、position_sizer 预算闸门（单票 25% / 总敞口 95%，取自 mandate.yaml）。
- **动机**：v4.2 发现#2/#5——组合器参数是"所有信号必经的合并层"，风险不亚于单策略，必须纳入 P0.9 回放纪律（此前 P0.9 只覆盖破位/价位锚两层，组合器层因未落地而缺席，本次补齐）。
- **回放 diff**：**当前无判决变更**。理由：① compose() 是新增函数，现有决策链（compose_account_decision → decision_to_sheet）尚未切换到它，黄金等价性测试证明 adapters→compose 归并目标与现有路径订单一致；② apply_budget_gate 只约束**买入**腿，而买侧当前只读（观察池不落单，P2-7），真实账户无买入腿 → 闸门空转。因此本层参数上线不改变任何当日判决。
- **敏感性**：优先级链为定性偏序（离场>风控>现金>配置，社区共识），非数值拟合；容忍带=一手为申报单位硬约束；单票/总敞口取 mandate 结构值。三者均无"邻近值扫描择优"空间——符合"结构值不网格调参"纪律。
- **未来触发条件**：一旦买侧授权（strategies.yaml buy_intent）或现有决策链切换到 compose()，本层任一参数变更必须附回放 diff（届时买入腿出现，闸门开始改变判决）。
- **回归钉死**：`TestCompose`（优先级归并/容忍带/cadence/黄金等价性）+ `TestBudgetGate`（卖出不裁剪/单票上限/总敞口/无买入腿空转）共 9 项。
- **人工确认**：✅ 无需（无判决变更，纯新增能力 + 纪律登记）。
