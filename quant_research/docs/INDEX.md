# quant_research 文档索引

> 定位：quant 子项目研究文档、预注册实验与交接真源的导航和真实状态入口
> 状态：真源（导航层）
> 关联：[DSA 文档中心](../../daily_stock_analysis/docs/INDEX.md)、[项目交接](../HANDOFF.md)、[一手信源调研](../PRIMARY_SOURCE_RESEARCH.md)、[文档编写规范](../../daily_stock_analysis/docs/DOCUMENTATION-STANDARD.md)
> 最近修订：2026-12-19

## 1. 先看哪篇

| 我想 | 先看 | 说明 |
|---|---|---|
| 了解 quant 当前状态、v6.0 无截断全量 PIT 实测与交接事项 | [HANDOFF.md](../HANDOFF.md) | 项目状态与交接真源（479 offline passed） |
| 看转债研究计划与 D1/E3 修复重验结论 | [CB-RESEARCH-PLAN.md](CB-RESEARCH-PLAN.md) | 转债历史研究计划（D1/E3 已于 2026-12-04 修 Bug 重跑） |
| 看历史路线与已交付范围 | [ROADMAP-V2.md](ROADMAP-V2.md) | 已交付执行记录，不指导新工作 |
| 看模块成熟度与外部调研 | [ROADMAP.md](ROADMAP.md) | 参考文档 |
| 看各预注册实验的真实状态 | 下方文档清单 | 区分“已关闭”与“已作废（代码口径缺陷）” |
| 了解理论边界与一手信源 | [PRIMARY_SOURCE_RESEARCH.md](../PRIMARY_SOURCE_RESEARCH.md) | MWU / 回测 / 费用等一手依据 |

## 2. 文档清单

| 文档 | 真实状态（2026-12-19 核实） | 内容 |
|---|---|---|
| [HANDOFF.md](../HANDOFF.md) | 真源 | 项目状态、v6.0 无截断全量 PIT 双引擎/多风险档位/实验轨/筹码集中度审计结论、YTM/E3 修复重验与交接真源 |
| [CB-RESEARCH-PLAN.md](CB-RESEARCH-PLAN.md) | 历史参考（已收口） | 转债策略诊断研究计划；8 周冻结已期满，D1（真 YTM 连续 6 年正 IC）与 E3（998 例 `fail`）已修 Bug 重跑，E1/H1 待大资金阶段重构 |
| [ROADMAP.md](ROADMAP.md) | 参考 | 模块成熟度、外部调研与缺口盘点 |
| [ROADMAP-V2.md](ROADMAP-V2.md) | 已交付 | F1–F8、R-B、G/E 系列历史执行记录 |
| [ROADMAP-V2.2.md](ROADMAP-V2.2.md) | 已取代 | F7/F8 定义与实际执行不符，仅作历史规格 |
| [FUTURE-PLAN-20260910.md](FUTURE-PLAN-20260910.md) | 已取代 | 09-12 评估器修正前口径，已被 HANDOFF / CB-RESEARCH-PLAN 取代 |
| [f8-stoploss-preregistration.md](f8-stoploss-preregistration.md) | 已关闭（FAIL） | F8 季频双低 -8% 固定止损带预注册；已运行并因 whipsaw 恶化回撤/收益关闭 |
| [h1-preregistration.md](h1-preregistration.md) | 已作废 | H1 成本感知换手控制预注册；已运行但 `two_stage.py` 存在跳过腿被反向清仓与量纲混除 bug，结果不可采信 |
| [h2-preregistration.md](h2-preregistration.md) | 已关闭 | H2 转债季频调仓结构预注册；已运行（真实费率换手下降但绝对年化 ~1.8%，2× 费率翻负） |
| [ytm-true-preregistration.md](ytm-true-preregistration.md) | 已作废 | `ytm_true` 接班预注册；复用了存在 100 倍票息 bug 与零过滤玩具引擎的 E1 产物，结论作废待重验 |
| [PRIMARY_SOURCE_RESEARCH.md](../PRIMARY_SOURCE_RESEARCH.md) | 参考 | 一手信源、理论边界与工程债 |

## 3. 维护规则

- 新增或移动 quant 文档必须在本索引注册，并按 [文档编写规范](../../daily_stock_analysis/docs/DOCUMENTATION-STANDARD.md) 填写标准头部四要素与真实状态。
- 预注册实验运行后必须及时将状态由“待运行”更新为“已关闭（PASS/FAIL）”或“已作废”，严禁保留虚假“未执行”标注。
- 已取代或已作废文档保留文件与链接，首屏挂勘误头注，不删除历史证据。
- 提交前执行仓库根目录下的 `python daily_stock_analysis/scripts/check_docs.py --check` 与 `--strict-headers`。
