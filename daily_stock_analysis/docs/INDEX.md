# 文档中心

> 定位：本仓库主项目文档总入口，按 L1 本地真源 / L2 上游参考 / L3 冻结归档提供场景导航与全量注册
> 状态：真源（导航层）
> 关联：[README](../../README.md)、[英文索引](INDEX_EN.md)、[quant 文档索引](../../quant_research/docs/INDEX.md)、[文档编写规范](DOCUMENTATION-STANDARD.md)
> 最近修订：2026-12-03

> 文档分层与状态词见 [文档编写规范](DOCUMENTATION-STANDARD.md)（**真源 / 参考 / 上游继承 / 冻结 / 已交付 / 已关闭 / 已作废 / 已取代 / 历史**）。中文文档为本仓库唯一权威语言，英文与繁中文档已归入 L3 上游继承参考、停止强制双语同步。

## 按场景选择

| 我想要 | 先看 | 继续看 |
| --- | --- | --- |
| 快速了解项目能做什么 | [README](../../README.md) | [完整配置与部署指南](full-guide.md) |
| 第一次把项目跑起来 | [小白客户端安装与配置](beginner-client-setup.md) | [完整配置与部署指南](full-guide.md) |
| 配置大模型渠道 | [LLM 配置指南](LLM_CONFIG_GUIDE.md) | [LLM 服务商配置指南](llm-providers.md)（含 xAI Grok 直连） |
| 配置推送通知 | [飞书配置交接说明](feishu-handoff.md) | [通知能力基线](notifications.md)（飞书单渠道机制说明）、[完整配置与部署指南](full-guide.md) |
| 部署到服务器或云平台 | [部署指南](DEPLOY.md) | [云端 WebUI 部署](deploy-webui-cloud.md)、[Zeabur 部署](docker/zeabur-deployment.md) |
| 备份账本 / 崩溃恢复 | [单机灾难恢复（DR）](disaster-recovery.md) | 账本备份脚本、Windows 计划任务、三类崩溃场景还原步骤 |
| 决策层参数为何这么定 | [在线决策层变更留痕](decision-layer-changelog.md) | 结构锚价位/破位分档/组合器三层参数、回放基线（分档过度设计、价位锚才是开关）、变更留痕规范 |
| 使用 Bot / IM 接入 | [Bot 命令与接入](bot-command.md) | [Bot 平台配置](bot/)（飞书） |
| 排查运行问题 | [FAQ](FAQ.md) | [更新日志](CHANGELOG.md) |
| 处理数据源失败或降级 | [数据源稳定性与故障处理图示](data-source-stability.md) | [FAQ](FAQ.md) |
| 参与开发或提交 PR | [贡献指南](CONTRIBUTING.md) | [API 规格](architecture/api_spec.json) |
| 接手项目或审核当前进展 | [项目交接](project-handoff.md) | 项目边界与三份契约、策略测试计划现状、数值加固结论、待验证项、后续计划建议 |

## 快速开始

| 文档 | 内容 |
| --- | --- |
| [README](../../README.md) | 项目定位、核心能力、快速开始、推送效果 |
| [小白客户端安装与配置](beginner-client-setup.md) | 面向不会代码用户的客户端下载、Anspire Open / AIHubMix 模型配置、新闻源配置和常见问题 |
| [完整配置与部署指南](full-guide.md) | 环境准备、运行方式、配置说明、部署路径和常见问题 |
| [FAQ](FAQ.md) | 常见配置、模型、通知、部署和运行问题 |
| [数据源稳定性与故障处理图示](data-source-stability.md) | Tushare、TickFlow、AkShare、Efinance、YFinance、Longbridge 等已接入源的使用场景、fallback 链路和推荐配置 |
| [更新日志](CHANGELOG.md) | 版本变化、能力调整和迁移说明 |
| [文档编写规范](DOCUMENTATION-STANDARD.md) | 文档分类/结构/状态管理/引用/写作纪律/提交前检查清单 |

## 配置

| 文档 | 内容 |
| --- | --- |
| [LLM 配置指南](LLM_CONFIG_GUIDE.md) | 大模型渠道、三层配置、Web 设置页和常见模型配置 |
| [LLM 服务商配置指南](llm-providers.md) | Provider 预设、Actions 映射、错误分类和诊断建议 |
| [LiteLLM YAML 示例](examples/litellm_config.example.yaml) | LiteLLM 多渠道配置示例 |
| [Grok Bot Skill 示例](examples/grok_bot/README.md) | 给 Grok Bot 粘贴的最小 Skill，调用现有 REST |
| [通知能力基线](notifications.md) | 已重写（09-27 U5）：飞书单渠道基线 + 机制说明（路由/摘要总线/降噪/失败隔离/message_id 留存）；配置与排障以 [飞书配置交接说明](feishu-handoff.md) 为现行真源 |
| [飞书配置交接说明](feishu-handoff.md) | 飞书三种接入方式的区别、当前实际配置、发送/交互链路、渠道路由、每日摘要、`feishu_dispatch.jsonl` 出站台账与排障手册（**通知配置现行真源**） |
| [Tushare 股票列表指南](TUSHARE_STOCK_LIST_GUIDE.md) | Tushare 股票列表相关配置和使用说明 |

## 项目演进与重构（规划真源）

> 阅读顺序：先看当前生效的 v6.0 重构计划，再按需追溯策略目录与历史执行蓝图。带“已交付/已取代”标注的文档仅作历史记录，不指导当前开发。
> 从属链（v6.0）：重构计划 = 规划唯一真源；策略目录 = 策略面登记真源；`strategies.yaml` = 策略参数真源（U0 确认台账为旁路 JSONL，不改写本文件）；执行蓝图 = 历史已交付说明。

| 文档 | 状态 | 内容 |
| --- | --- | --- |
| [策略中心重构计划 v6.0](REFACTOR-PLAN-STRATEGY-CENTRIC.md) | **规划唯一真源（v6.0 集中接管路线）** | 面向 ¥13,000（1–2 万级）+ 华泰不免五（最低 ¥5）+ 无 QMT 的实盘方案：主引擎 **跨资产 9 池集中动量 ETF 轮动（`lb=25, Top-1, 缓冲带 20%`，0.2% 滑点 8 年年化 `+24.37%~+26.10%`）** + **14:25 飞书行动卡与华泰涨乐智能条件单** + **要约套利 / 低频真高股息动量卫星**。Wave 1 止血与 14:25 主闭环已上线，待补盘中实时溢价门控、卫星线回测与 18 槽对比盘精简 |
| [策略目录](strategy-catalog.md) | 生效（策略面真源） | 策略状态机、v6.0 风险谱系、已验证主引擎与社区卫星候选、已排除清单及运行时共存契约 |
| [账户决策规则溯源](account-decision-rules.md) | 历史参考（v5.0 前规则溯源） | 历史持仓决策包（结构锚价位/集中度/E2/破位分档）的来源与验证边界说明；当前规划归 v6.0 |
| [执行蓝图](EXECUTION-BLUEPRINT.md) | 已交付（历史） | 早期操作单/账本/治理产出的历史形态说明；规划权已归 [REFACTOR-PLAN-STRATEGY-CENTRIC.md](REFACTOR-PLAN-STRATEGY-CENTRIC.md)（v6.0） |
| **策略部署与信号契约链** | **跨项目契约** | ① v6.0 主线：`quant_research/scripts/run_cross_asset_v6.py` → `quant_research/output/cross_asset_v6_latest_signal.json` → `daily_stock_analysis/scripts/render_v6_action_card.py`（由 `run_v6_daily_1430.py` 与 `DSA_V6_CrossAsset_1430` 每日 14:25 驱动）；② 既有准入链：`strategy-catalog.md` → `strategies.yaml` → `src/services/strategy_intake.py`（消费 `quant_research/output/strategy_intake/`）。详见 [domain.md](../../docs/agents/domain.md) |

## 运维与可靠性

| 文档 | 内容 |
| --- | --- |
| [单机灾难恢复（DR）](disaster-recovery.md) | 账本备份对象（portfolio 8 表+.env+strategies.yaml+快照/操作单）、Windows 计划任务注册命令、三类崩溃场景（账本损坏/配置丢失/整机迁移）还原步骤 |
| [在线决策层变更留痕](decision-layer-changelog.md) | 结构锚价位/破位分档/组合器三层参数清单、基线回放结论（价位锚 window 才是卖出开关）、变更留痕规范——改这三层参数必附回放 diff |
| [多策略对比盘（Compare Deck）运维说明](strategy-compare-deck.md) | 18 槽前向纸面跟踪：槽位与资金、调度/撮合窗、三闸（E2 / PE 分位总闸 / 个股熔断）、控制键与审计三态、回归保护网、已知局限（诚实清单） |
| [对比盘已知问题与结论（一页）](strategy-compare-deck-known-issues.md) | 把台账第 2.49 到 2.73 节的实测结论压成一页，定方向前先读 |
| [数据源矩阵（Data Source Matrix）](data-source-matrix.md) | 实时链优先级、TickFlow 独有接口、tushare 15000 积分 15 接口实测、限频对策略的影响与纪律（当前单源+保守回落） |
| [真钱执行手册](real-money-playbook.md) | Y 逆回购券商操作、X 全面要约人工复核清单、主动策略晋升流程、风控红线——纸面→真钱通道 |

## 使用专题

| 文档 | 内容 |
| --- | --- |
| [Bot 命令与接入](bot-command.md) | 飞书 Stream 接入、Bot 命令、配置与扩展说明 |
| [Bot 平台配置](bot/) | 飞书 Bot 配置说明与历史截图（生产仅支持飞书 Stream） |
| [飞书通知图形化配置](bot/feishu-bot-config.md) | 只在讲图形化配置步骤与常见坑；实际生效配置以 [飞书配置交接说明](feishu-handoff.md) 为准 |
| [实时告警中心](alerts.md) | EventMonitor 基线、Web 规则管理、通知结果、冷却状态和 Phase 边界 |
| [个股研究聚合 API](stock-profile-api.md) | 单一 stock-profile 契约、分块质量状态、代码归一与后续 Web 边界 |
| [DecisionSignal 决策信号专题](decision-signals.md) | AI 建议池字段语义、API、Web 展示、告警/通知/组合风险联动、后验评估、脱敏、迁移与回滚 |
| [ResearchArtifact 结构化研究产物](research-artifact.md) | structured_report 字段、Thesis / Evidence / Invalidation / Next Action / Data Quality 契约和旧报告兼容边界 |
| [资讯 / 情报源](intelligence-sources.md) | RSS/Atom 合规资讯源配置、测试、拉取、去重、存储、查询与安全边界 |
| [分析上下文包契约、运行态消费与可见性](analysis-context-pack.md) | AnalysisContextPack 首版范围、字段质量状态、P1/P2 内部契约、P3 Prompt 摘要消费、P4 历史/API/Web 低敏可见性、P5 数据质量评分、P6 迁移回滚与源码锚点；完整指南补充 #1386 阶段感知分析、迁移与回滚入口 |
| [图片识别 Prompt](image-extract-prompt.md) | 图片识别股票信息的 Prompt 与使用边界 |
| [分享图片模板与数据填充](share-images.md) | 个股/大盘 1080px 分享图的信息结构、数据填充与品牌边界 |
| [市场支持与边界](market-support.md) | A/H/美/日/韩/台市场支持范围、suffix-only MVP 与限制 |
| [OpenClaw Skill 集成](openclaw-skill-integration.md) | OpenClaw / Skill 外部集成说明；Grok Bot 示例见 [examples/grok_bot](examples/grok_bot/README.md) |

## 部署与打包

| 文档 | 内容 |
| --- | --- |
| [部署指南](DEPLOY.md) | 服务器部署、Docker、systemd、Supervisor 等部署方式 |
| [云端 WebUI 部署](deploy-webui-cloud.md) | 云服务器访问 WebUI 的部署说明 |
| [Zeabur 部署](docker/zeabur-deployment.md) | Zeabur 平台部署说明 |
| [桌面端打包说明](desktop-package.md) | Electron 桌面端和 Web 构建产物打包说明 |

## 参考与开发

| 文档 | 内容 |
| --- | --- |
| [API 规格](architecture/api_spec.json) | FastAPI OpenAPI 规格产物 |
| [贡献指南](CONTRIBUTING.md) | Issue、PR、测试、文档同步和协作要求 |
| [依赖治理与漏洞审计](dependency-policy.md) | 直接依赖、Dependabot 升级策略、每周 pip-audit 报告与 lockfile 待办 |
| [半自动交易助手执行蓝图](EXECUTION-BLUEPRINT.md) | 终局形态、五阶段执行顺序（布线/数据地基/账本/砍除/慢线）、验收标准与执行注意事项 |
| [代码规范](coding-standards.md) | 工具链、目录结构、Python 代码规范、配置项流程、测试与文档规范、AI 协作资产与验证矩阵 |
| [Agent Stream 进度事件](agent-stream-events.md) | **冻结（内容仍准确）**：stream_events/runner/orchestrator 事件契约 |
| [Agent Trajectory 评估](agent-trajectory-eval.md) | 最小版轨迹评估口径、样本与局限 |
| [多策略投资建议契约](multi-strategy-contract.md) | **冻结（内容仍准确）**：Baseline 语义与 Phase 边界 |
| [选股引擎](screening-engine.md) | **冻结（内容仍准确）**：screening 服务与配置边界；买入侧现由轻量 market_scan 承担 |
| [设置页帮助维护](settings-help.md) | 配置项 help 文案的维护入口与 WebUI 呈现边界 |
| [Grok Bot Skill 示例](examples/grok_bot/SKILL.md) | 最小 REST Skill；接入说明见 [README](examples/grok_bot/README.md) |
| [quant 子项目文档索引](../../quant_research/docs/INDEX.md) | quant 路线图、预注册、交接与一手信源调研导航 |

## 多语言

| 文档 | 内容 |
| --- | --- |
| [英文文档索引](INDEX_EN.md) | English documentation index |
| [英文 README](README_EN.md) | English project overview and quick start |
| [Full Guide (EN)](full-guide_EN.md) | Complete configuration and deployment guide |
| [FAQ (EN)](FAQ_EN.md) | Frequently asked questions |
| [Deployment Guide (EN)](DEPLOY_EN.md) | Server, Docker, systemd, Supervisor deployment |
| [LLM Configuration Guide (EN)](LLM_CONFIG_GUIDE_EN.md) | Model providers and configuration |
| [Contributing Guide (EN)](CONTRIBUTING_EN.md) | Issues, PRs, tests, documentation sync |
| [Bot Integration Guide (EN)](bot-command_EN.md) | Historical bot guide; Feishu Stream is the supported path |
| [繁中 README](README_CHT.md) | 繁體中文項目概覽與快速開始 |
