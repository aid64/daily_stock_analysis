# 文档编写规范（Documentation Standard）

> 定位：本仓库所有 Markdown 文档的分层定位、元数据格式、状态流转、写作模板与自动化检查的唯一标准
> 状态：真源
> 关联：[文档索引](INDEX.md)、[英文索引](INDEX_EN.md)、[quant 文档索引](../../quant_research/docs/INDEX.md)、[AGENTS.md](../../AGENTS.md)
> 最近修订：2026-12-03

适用范围：仓库根目录、`daily_stock_analysis/docs/`、`quant_research/docs/` 及仓库内治理文档。`.scratch/`、`.claude/reviews/`、`vendor/`、构建产物与生成文件不强制适用，但对外公开的相对链接仍应可解析。

---

## 1. 文档三层定位（终结上游遗产与本地真源混淆）

本仓库由上游开源项目 `ZhuLinsen/daily_stock_analysis` 分叉而来，现已演进为**单人私用的半自动交易助手 + 量化研究工作站**。所有文档必须归入以下三层之一，禁止混为一谈：

| 轨道 | 定位 | 维护策略 | 示例 |
|---|---|---|---|
| **L1 本地真源层** | 当前真正依赖的规则、架构、交易助手、策略、对比盘、飞书配置、灾备与量化交接 | **强制跟随代码同步**；任何事实偏差发现即修，代码即事实 | `AGENTS.md`、`REFACTOR-PLAN-STRATEGY-CENTRIC.md`、`strategy-catalog.md`、`strategy-compare-deck.md`、`feishu-handoff.md`、`disaster-recovery.md`、`data-source-matrix.md`、`quant_research/HANDOFF.md`、`quant_research/docs/CB-RESEARCH-PLAN.md` |
| **L2 上游基础参考层** | 继承自原 GitHub 项目的通用配置、模型、部署与专题说明 | **差量维护**；以本地实际代码为准，只修正与本仓库冲突的事实错误，不再盲目补全上游社区内容 | `full-guide.md`、`LLM_CONFIG_GUIDE.md`、`llm-providers.md`、`DEPLOY.md`、`desktop-package.md`、`alerts.md`、`analysis-context-pack.md`、`data-source-stability.md` |
| **L3 冻结 / 归档 / 历史层** | 已冻结专题、已关闭/作废实验、已取代规划，以及不再维护双语同步的英文/繁中文档 | **首屏标明真实状态与替代指向**，停止功能扩写与双语同步税；除纠偏与去死链外不再改动 | `*_EN.md`、`README_CHT.md`、`EXECUTION-BLUEPRINT.md`、`screening-engine.md`、`multi-strategy-contract.md`、`quant_research/docs/ROADMAP-V2*.md`、已关闭预注册文档 |

按职责划分的单一真源边界：

| 职责层 | 单一真源 | 回答的问题 | 禁止放入 |
|---|---|---|---|
| 规则层 | 根 `AGENTS.md` | 如何开发、验证、协作、发布 | 功能细节、一次性排障步骤 |
| 导航层 | `daily_stock_analysis/docs/INDEX.md`、`quant_research/docs/INDEX.md` | 某件事该看哪篇 | 具体参数、冗长排障结论 |
| 事实层 | 各专题与运维文档 | 系统当前如何运行、字段/任务/边界是什么 | 过程性日记、AI 轮次流水账、PR 话术模板 |
| 状态层 | `quant_research/HANDOFF.md`、`docs/project-handoff.md`、`docs/CHANGELOG.md` | 当前状态、交接快照、变更历史 | 完整教程、替代运维手册 |
| 研究层 | `quant_research/docs/`、本地 `.scratch/` | 预注册假设、实验结论、调研草稿 | 未经验证的生产操作指令 |
| 协作层 | `.claude/skills/`、`.github/instructions/`、`docs/agents/` | Agent 工作流与规则镜像 | 产品用户文档 |

核心方向原则：

1. **先改现有文档，再考虑新建**：同一主题优先修订现有真源，禁止新增平行文档。
2. **一处维护，多处引用**：参数、任务名、字段契约只在事实层维护一处，其余文档用相对链接引用。
3. **禁止过程日志污染真源**：临时调研、命令输出、单轮审计记录一律放 `.scratch/`，**严禁往运维/契约真源文档里堆砌时间流水账或 PR 自证段落**。
4. **代码即事实**：文档与可执行代码、配置文件或工作流冲突时，一律以真实可执行内容为准，并在同一改动中修正文档。
5. **诚实标注失效与边界**：实验因代码缺陷失效或方案被推翻时，必须在首屏醒目标注「已作废/已取代」，禁止静默保留误导后续决策。

---

## 2. 状态模型

每篇文档必须在头部声明唯一、真实的状态词（与运行/实验实况一致，禁止把已执行实验错标为“未运行”）：

| 状态词 | 精确含义 | 维护要求 |
|---|---|---|
| `真源` | 当前系统/流程以此文档为权威事实 | 随代码同步维护，索引置顶 |
| `参考` | 背景说明、外部调研或非权威指南 | 注明适用边界，不承载唯一契约 |
| `上游继承` | 源自原 GitHub 项目的通用文档 | 标注与本地差异，按需差量纠偏 |
| `冻结` | 代码仍在，但停止演进（不等于“未执行”） | 首屏写明冻结范围与仍在运行的边界 |
| `已交付` | 阶段规划已落地，保留为事实记录 | 不再追加新计划，新规划放现行真源 |
| `已关闭` | 预注册实验已执行完毕并得出明确结论 | 首屏写明结论（PASS / FAIL）与产物路径 |
| `已作废` | 因代码 Bug、口径错误或前视偏差，结论不可采信 | 首屏 `⚠ INVALIDATED` 写明缺陷根因，禁止引用其结论 |
| `已取代` | 已被新文档或新版本覆盖 | 首屏 `⚠ SUPERSEDED` 指向新真源 |
| `历史` | 仅作回溯留档，不指导当前任何工作 | 归入索引历史区 |

---

## 3. 强制头部格式（元数据四要素）

除豁免文档外，所有 Markdown 文档在唯一一级标题（`# 标题`）之后必须紧跟标准化元数据块：

```markdown
# 文档标题

> 定位：用一句完整中文（或英文）说明本文唯一职责
> 状态：真源 / 参考 / 上游继承 / 冻结 / 已交付 / 已关闭 / 已作废 / 已取代 / 历史
> 关联：[文档索引](INDEX.md)、[配套文档](xxx.md)
> 最近修订：YYYY-MM-DD
```

**头部编写硬红线**：

1. **严禁脚本截断敷衍**：`> 定位：` 必须是语义完整的句子，禁止从正文机械截取前 N 个字符、禁止以残词或省略号结尾。
2. **禁止双修订日期冲突**：每篇文档头部只允许出现**一个** `最近修订` 日期（可放在独立第 4 行，或兼容旧格式写在 `> 定位：... ｜ 最近修订：YYYY-MM-DD`，二者不可同时重复出现导致日期打架）。
3. **禁止空壳关联**：`> 关联：` 必须使用可解析的相对 Markdown 链接，至少链接到所属索引或直接上下游文档。
4. **豁免范围**（与 `check_docs.py --strict-headers` 一致）：`.github/ISSUE_TEMPLATE/*.md`、`.github/PULL_REQUEST_TEMPLATE.md`、`daily_stock_analysis/tests/fixtures/**/*.md`、`CLAUDE.md`、根 `README.md`、`daily_stock_analysis/docs/README_EN.md`、`daily_stock_analysis/docs/README_CHT.md`。

---

## 4. 命名、语言与双语策略

1. **命名规范**：新增文档一律使用小写 `kebab-case.md`；历史全大写文件保持原名以免破坏外部引用。时间敏感文档（预注册、阶段交接）可带日期，长期真源文档不带日期。
2. **语言定位**：中文是本仓库所有 L1 本地真源、运维、策略与研究文档的**唯一工作语言**。
3. **双语文档正式降级（停止假双语税）**：
   - 本仓库现为私有半自动交易助手，现有 `daily_stock_analysis/docs/*_EN.md` 与 `README_CHT.md` 均归入 **L3 上游继承参考**，**不再强制与中文底稿保持同步**；
   - 这些文件在首屏必须明确声明“停止双语同步，最新行为以对应中文文档为准”；
   - 新增中文文档**无需**配套编写 `_EN.md`；仅当历史 `_EN.md` 存在会引发检查失败的死链或严重误导时才做最小修复。

---

## 5. 标准写作模板

### 5.1 模板 A：运维 / 契约 / 矩阵真源文档（L1）

```markdown
# <模块或系统名称>

> 定位：<一句话说明职责与覆盖范围>
> 状态：真源
> 关联：[文档索引](INDEX.md)、[<上游/下游文档>](xxx.md)
> 最近修订：YYYY-MM-DD

## 1. 适用范围与单一真源边界
- 覆盖内容 / 明确不覆盖内容（链接到对应真源）

## 2. 核心契约 / 参数与状态（表格优先）
| 字段/参数/任务 | 真实代码入口 | 语义/默认值 | 失败/降级行为 |
|---|---|---|---|

## 3. 运行与调度（运维类必填）
- 入口命令、定时任务、依赖数据与健康检查口径

## 4. 已知局限与未验证项（必填）
- 诚实列出当前假设、未校准项、数据边界与已知缺陷

## 5. 变更与回滚方式（必填）
- 修改前须同步哪些配置/测试，以及最小回滚步骤
```

### 5.2 模板 B：量化研究 / 策略预注册文档（`quant_research/docs/`）

```markdown
# <实验编号>：<实验名称>预注册

> 定位：<一句话说明要验证的单一假设>
> 状态：真源（待运行）/ 已关闭（PASS 或 FAIL）/ 已作废（代码口径缺陷）
> 关联：[quant 文档索引](INDEX.md)、[项目交接](../HANDOFF.md)
> 最近修订：YYYY-MM-DD

## 1. 研究假设与动机
## 2. 数据范围、快照哈希与 Holdout 边界
## 3. 固定参数与执行引擎（运行前锁死，禁止事后网格调参）
## 4. 验收门槛与拒绝条件（可量化指标）
## 5. 执行结果与裁决（运行后填写，附脚本名、commit、产出 JSON 与登记的 run_id）
```

### 5.3 模板 C：状态过时 / 勘误 / 作废头注（放在 H1 与元数据块之后、正文之前）

```markdown
> **⚠ 状态更新（YYYY-MM-DD）**：本文的 <具体范围> 已<过时/作废/被取代>（原因：<代码缺陷或新决策>）。
> **当前真源**：以 [<新文档>](xxx.md) 与真实代码 `<path>` 为准。
> **仍有效部分**：<若有保留价值，明确列出；否则写“无，仅作历史留档”>
```

### 5.4 模板 D：阶段交接 / 现状快照文档

- 必须标注**数据采集日期与 git commit SHA**；
- 所有“已完成/已闭环”宣称必须附真实可执行命令、磁盘产物或测试输出证据，禁止把单测 mock 当作生产验证；
- 明确区分“已验证事实”与“待确认假设”。

---

## 6. 索引、链接与排版纪律

1. **全量注册**：
   - `daily_stock_analysis/docs/` 下所有中文 `.md`（除 `INDEX.md`、`INDEX_EN.md`、`CHANGELOG.md`）必须注册到 [INDEX.md](INDEX.md)，并标注所属层级（L1 / L2 / L3）与真实状态；
   - `_EN.md` 文档必须注册到 [INDEX_EN.md](INDEX_EN.md)；
   - `quant_research/docs/` 下所有 `.md` 必须注册到 [quant_research/docs/INDEX.md](../../quant_research/docs/INDEX.md)。
2. **结构与链接**：
   - 每篇文档**有且仅有一个** `# ` 一级标题；章节使用有序编号 `## 1.`、`## 2.`；
   - 仓内互链一律使用相对路径并确保目标存在，严禁死链与孤岛文档；
   - 表格优先于长段落堆叠；关键参数、任务名、文件路径用反引号标记，**但表格中的非配置键厂商/分组标签不加行内代码**（避免被配置键检查误判为 stale）。
3. **历史已删路径写法**：在说明历史变更时，若列举已不存在的旧文件路径，**不加反引号**或在同行明确带“已删除/已移除/已取代”标注，避免触发路径引用体检误报。
4. **`CHANGELOG.md` 规范**：`[Unreleased]` 段保持扁平格式，每行 `- [类型] 描述`（类型仅限：`新功能` / `改进` / `修复` / `文档` / `测试` / `chore`），严禁在 `[Unreleased]` 内插入 `###` 子标题。

---

## 7. 自动化检查与 CI 门禁

以下四条命令由 CI 的 `ai-governance` 任务自动执行，**任意一条失败均阻断合并**：

```bash
python daily_stock_analysis/scripts/check_ai_assets.py
python daily_stock_analysis/scripts/check_docs.py --check
python daily_stock_analysis/scripts/check_docs.py --strict-headers
python daily_stock_analysis/scripts/check_docs.py --strict-config-keys
```

各检查项精确口径：

| 命令 | 检查内容 | 是否 CI 阻断 |
|---|---|---|
| `check_ai_assets.py` | `AGENTS.md` / `CLAUDE.md` 软链 / `.github` 指令 / `.claude/skills` 完整性与防 `.agents/` 入库 | 是 |
| `check_docs.py --check` | 索引注册完整性、相对链接有效性、单 H1、`_EN` 中文配对、`CHANGELOG.md` `[Unreleased]` 扁平格式 | 是 |
| `check_docs.py --strict-headers` | H1 后 60 行内必须具备 `定位`、`状态`、`关联` 三类头部行（豁免路径除外） | 是 |
| `check_docs.py --strict-config-keys` | 比对 `.env.example`、11 篇配置文档与代码/工作流语料；`stale`（文档有、代码不读）或 `gap`（文档与代码有、`.env.example` 缺列）非零即阻断；`undocumented` 只报告不阻断 | 是 |
| `check_docs.py --refs` | 本地体检：检查正文反引号路径引用能否在磁盘解析（运行时路径 `data/`、`output/`、`logs/` 及历史陈述行自动跳过） | 否（本地体检） |
| `check_docs.py --changelog-coverage` | 本地/PR 提醒：代码变更时提示是否需要补充 `CHANGELOG.md` 条目 | 否（辅助提示） |

> 注意：具体检查数量（如文档数、配置键数、未解析引用数）一律以脚本实时输出为准，不在本规范中写死数字。

---

## 8. 提交前自检清单

- [ ] 归属层级清晰（L1 本地真源 / L2 上游参考 / L3 冻结归档，还是应放 `.scratch/`）？
- [ ] 头部四要素完整（完整语义定位、真实状态、可解析关联、单一最近修订日期）？
- [ ] 无过程性日记、无机械截断文本、无与其他真源文档冲突的参数/路径/命令？
- [ ] 运维文档包含调度、已知局限与回滚方式；研究文档包含数据边界、验收门槛与真实结果？
- [ ] 新增/移动文档已注册到对应 `INDEX.md`，且未破坏任何被后端测试断言的契约文档？
- [ ] 已本地运行 `check_ai_assets.py` 与 `check_docs.py`（`--check` / `--strict-headers` / `--strict-config-keys` / `--refs`）并全部通过？
