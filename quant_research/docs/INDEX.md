# quant_research 文档索引

> 定位：quant 子项目研究文档的导航与状态入口 ｜ 建立/最近修订：2026-10-31
> 状态：真源（导航层）
> 关联：[DSA 文档中心](../../daily_stock_analysis/docs/INDEX.md)、[项目交接](../HANDOFF.md)、[一手信源调研](../PRIMARY_SOURCE_RESEARCH.md)

## 1. 先看哪篇

| 我想 | 先看 | 说明 |
|---|---|---|
| 了解 quant 当前状态、冻结纪律、实验登记 | [HANDOFF.md](../HANDOFF.md) | 项目状态与交接真源 |
| 看下一个研究周期的计划与门槛 | [CB-RESEARCH-PLAN.md](CB-RESEARCH-PLAN.md) | 当前研究周期唯一真源 |
| 看历史路线与已交付范围 | [ROADMAP-V2.md](ROADMAP-V2.md)（完成记录） | 执行记录，不指导新工作 |
| 看模块成熟度与外部调研 | [ROADMAP.md](ROADMAP.md) | 参考文档 |
| 看某个实验的预注册 | 下方预注册表 | 运行前写死门槛，禁止调参续命 |
| 了解理论边界与信源 | [PRIMARY_SOURCE_RESEARCH.md](../PRIMARY_SOURCE_RESEARCH.md) | MWU/回测/费用等一手依据 |

## 2. 文档清单

| 文档 | 状态 | 内容 |
|---|---|---|
| [HANDOFF.md](../HANDOFF.md) | 真源 | 项目状态、冻结纪律、实验登记、交接事项 |
| [CB-RESEARCH-PLAN.md](CB-RESEARCH-PLAN.md) | 真源 | 转债策略诊断与接班研究计划（下一周期） |
| [ROADMAP.md](ROADMAP.md) | 参考 | 模块成熟度、外部调研与缺口盘点 |
| [ROADMAP-V2.md](ROADMAP-V2.md) | 已交付 | F1-F8、R-B、G/E 系列完成记录 |
| [ROADMAP-V2.2.md](ROADMAP-V2.2.md) | 已取代 | F7/F8 定义与执行不符，仅作历史规格 |
| [FUTURE-PLAN-20260910.md](FUTURE-PLAN-20260910.md) | 已取代 | 09-12 评估器修正前口径，已被 HANDOFF/CB-RESEARCH-PLAN 取代 |
| [f8-stoploss-preregistration.md](f8-stoploss-preregistration.md) | 冻结 | F8 季频双低止损带预注册（未运行） |
| [h1-preregistration.md](h1-preregistration.md) | 冻结 | H1 成本感知换手控制预注册（未执行） |
| [h2-preregistration.md](h2-preregistration.md) | 冻结 | H2 转债季频调仓结构预注册（未执行） |
| [ytm-true-preregistration.md](ytm-true-preregistration.md) | 冻结 | ytm_true 接班实验预注册（holdout 边界） |
| [PRIMARY_SOURCE_RESEARCH.md](../PRIMARY_SOURCE_RESEARCH.md) | 参考 | 一手信源、理论边界与工程债 |

## 3. 维护规则

- 新增/移动 quant 文档必须在本索引注册，并写明状态（真源/参考/冻结/已交付/已取代/历史）。
- 研究计划、预注册、路线图的状态变更以首屏状态头注为准；索引状态必须同步。
- 已取代文档保留文件与链接，不删除；不得把历史结论当作当前依据。
- 跨项目引用使用相对路径；DSA 侧入口统一为 [docs/INDEX.md](../../daily_stock_analysis/docs/INDEX.md)。
- 提交前执行仓库根目录的 `python daily_stock_analysis/scripts/check_docs.py --check`。
