# ResearchArtifact 结构化研究产物

> 定位：ResearchArtifact 是报告的结构化版本，用于后续 Dashboard、个股研究页、监控中心、自选股和 Copilot 复用同一份研究结论。 ｜ 最近修订：2026-09-03
> 状态：参考
> 关联：[文档索引](INDEX.md)、[文档编写规范](DOCUMENTATION-STANDARD.md)

`ResearchArtifact` 是报告的结构化版本，用于后续 Dashboard、个股研究页、监控中心、自选股和 Copilot 复用同一份研究结论。

## 目标

首版解决三个问题：

- 把报告结论沉淀为 `thesis`，而不是只依赖 Markdown。
- 每份结构化报告必须带 `invalidation_conditions`，明确什么时候需要推翻或重新评估。
- 证据项统一带 `freshness` 与 `quality_level`，让页面能展示数据新鲜度和可信度。

## 顶层字段契约（`research-artifact-v1`）

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| `schema_version` | string | 固定值 | 固定 `research-artifact-v1`，消费端据此判别 schema 代次 |
| `artifact_id` | string | 稳定唯一 | 优先 `report:<source_report_id>`；尚未持久化时用 `report:<stock_code>:<query_id>`，避免批量分析中多个股票共享 query id 造成碰撞；无 query id 时回退为 `report:<stock_code>` |
| `source_report_id` | string（可空） | — | 历史报告主键 |
| `source_query_id` | string（可空） | — | 分析任务 query id |
| `created_at` | datetime | — | 报告创建时间 |
| `subject` | object | — | 标的 |
| `thesis` | object | — | 结构化观点，字段见下方 Thesis 表 |
| `evidence` | array | — | 证据列表，字段见下方 Evidence 表 |
| `invalidation_conditions` | array | 至少一条 | 失效条件，来源见下方 Invalidation 表 |
| `next_actions` | array | — | 下一步动作 |
| `data_quality` | object | — | 输入质量摘要 |
| `metadata` | object | 低敏 | 低敏扩展字段，不放原始异常、密钥与完整原文 |

## Thesis

| 字段 | 取值 / 类型 | 说明 |
| --- | --- | --- |
| `direction` | `bullish` / `bearish` / `neutral` / `unknown` | 观点方向；无法判定时取 `unknown` |
| `summary` | string | 核心观点 |
| `confidence` | number | 由情绪分换算的置信度 |
| `score` | number | 原始情绪分 |
| `action` | string | 结构化建议动作 |
| `action_label` | string | 动作的可读标签 |
| `reasons` | string[] | 支持理由 |
| `risks` | string[] | 主要风险 |

## Evidence

| 字段 | 取值 / 类型 | 说明 |
| --- | --- | --- |
| `source_type` | `analysis_context` / `news` / `fundamental` / `market_structure` | 证据来源类别，首版适配器按这四类提取 |
| `freshness` | `fresh` / `stale` / `unknown` | 数据新鲜度，页面据此提示时效 |
| `quality_level` | `good` / `usable` / `limited` / `poor` / `unknown` | 可信度分级 |
| `source` | string | 来源标识 |
| `as_of` | datetime | 该证据对应数据的时点 |
| `url` | string（可空） | 可追溯链接 |
| `metadata` | object | 低敏扩展字段 |

首版适配器会从 `analysis_context_pack_overview.blocks`、新闻摘要、财报、分红和市场结构中提取证据。

## Invalidation

每份 `ResearchArtifact` 必须包含至少一条 `invalidation_conditions`。首版默认来源：

| 条件来源 | 触发输入 | 生成的失效条件 |
| --- | --- | --- |
| 价格失效 | `strategy.stop_loss` | 价格失效条件 |
| 止盈复核 | `strategy.take_profit` | 止盈复核条件 |
| 数据质量 | 数据质量限制 | `data_quality` 失效条件 |
| 证据缺失 | 新闻缺失披露 | `evidence` 失效条件 |
| 兜底 | 没有显式条件 | `manual:thesis_reassessment`，保证至少一条 |

## 兼容边界

`AnalysisReport` 新增可选字段：

```text
structured_report?: ResearchArtifact | null
```

旧报告可以继续不返回该字段；Web 类型和后端 schema 都按可选字段处理。

| 阶段 | 后端行为 | 旧报告 | 消费端可见性 |
| --- | --- | --- | --- |
| 当前（schema + 确定性 fallback helper） | 只定义 schema、类型与 fallback helper，尚未接入报告持久化与历史详情返回链路（该接线属 #2278 后续阶段） | 可继续不返回 `structured_report` | Web 类型按可选字段处理，页面降级到 Markdown 报告 |
| #2278 接线后 | 报告持久化时写入 `structured_report`，历史详情原样返回 | 同上 | 页面读取 `thesis` / `evidence` / `invalidation_conditions` |

## 边界与失败语义

| 场景 | 预期行为 |
| --- | --- |
| 输入报告没有可结构化的结论 | 不生成结构化产物，不抛异常，不阻断报告返回 |
| 情绪分 / 动作缺失 | `direction` 取 `unknown`，`score` 与 `confidence` 按缺失处理，消费端降级展示 |
| 无显式失效条件 | 兜底生成 `manual:thesis_reassessment`，保证 `invalidation_conditions` 至少一条 |
| 旧报告缺 `structured_report` | 视为可选字段缺失；Web 与后端 schema 都不做必填校验 |
| 输入含异常信息或密钥 | 只进 `data_quality` 的低敏摘要；原始异常与密钥不得写入 `metadata` |

## 实现入口

后端：

- Schema：`api/v1/schemas/research_artifact.py`
- Helper：`src/services/research_artifact_service.py`
- 测试：`tests/test_research_artifact_service.py`

Web：

- 类型：`apps/dsa-web/src/types/researchArtifact.ts`
- `AnalysisReport.structuredReport`：可选消费入口

## 后续接入

1. 报告生成链路在持久化时写入 `structured_report`。
2. 个股研究页直接读取 `thesis`、`evidence` 和 `invalidation_conditions`。
3. 监控中心把失效条件转成可编辑规则。
4. Dashboard 的 What Changed 可以比较两份 `ResearchArtifact` 的 thesis 与 evidence 差异。
