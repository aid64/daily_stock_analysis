# 文档编写规范（Documentation Standard）

> 定位：本仓库所有 Markdown 文档的分类、状态、索引、语言、评审与检查的唯一标准。
> 建立：2026-09-28 ｜ 最近修订：2026-10-31
> 关联：[文档索引](INDEX.md)、[英文索引](INDEX_EN.md)、[quant 文档索引](../../quant_research/docs/INDEX.md)、[AGENTS.md](../../AGENTS.md)
> 适用范围：根目录、`daily_stock_analysis/docs/`、`quant_research/docs/` 及其他产品文档。`.scratch/`、`.claude/reviews/`、`vendor/`、构建产物和生成文件不适用，但其中的公开链接仍应可解析。
> 状态：真源

## 1. 文档方向（先定方向，再写内容）

本项目文档按“谁在什么时候查什么”分层，禁止把同一事实散落在多个文档：

| 层级 | 单一真源 | 回答的问题 | 不放在这里 |
|---|---|---|---|
| 规则层 | 根 `AGENTS.md` | 如何开发、验证、协作、发布 | 功能细节、操作步骤 |
| 导航层 | `daily_stock_analysis/docs/INDEX.md` / `INDEX_EN.md` | 某件事该看哪篇 | 具体参数、排障结论 |
| 事实层 | 各专题文档（运维/契约/矩阵/手册） | 系统当前如何运行、字段/任务/边界是什么 | 历史争论、临时过程 |
| 状态层 | `quant_research/HANDOFF.md`、`docs/CHANGELOG.md` | 项目当前状态、变更历史 | 教程、完整操作手册 |
| 研究层 | `.scratch/`（本地）、`quant_research/docs/` 预注册/路线图 | 调研、实验、时效性结论 | 生产操作真源 |
| 协作层 | `.claude/skills/`、`.github/instructions/` | Agent 工作流与仓库规则镜像 | 产品文档 |

方向原则：

1. **先改现有文档，再考虑新建**；同一主题优先扩展现有文件，避免平行教程。
2. **一处维护，多处引用**；参数、任务名、字段契约只在事实层维护，其他文档链接过去。
3. **用户文档面向外部，运维文档面向本机**；不要把本地路径、密钥、一次性排障过程写进用户文档。
4. **历史不删除**；过时文档保留并加状态头注，靠索引和状态区分，不制造“看起来仍有效”的假象。
5. **文档变更跟随代码变更**：CLI/API/配置/调度/报告结构变化必须同一 PR 更新对应文档与 CHANGELOG。

## 2. 文档分类与位置

| 类型 | 位置 | 特征 | 例子 |
|---|---|---|---|
| 用户入口 | 根 `README.md`、`docs/README_EN.md` | 项目定位、能力、快速开始 | 首页 |
| 运维真源 | `docs/` | 系统如何运行、调度、回滚、已知局限 | `strategy-compare-deck.md`、`disaster-recovery.md` |
| 操作手册 | `docs/` | 面向操作者的可执行步骤 | `real-money-playbook.md` |
| 矩阵/清单 | `docs/` | 结构化盘点，表格优先 | `data-source-matrix.md` |
| 开发/契约 | `docs/`、`docs/architecture/` | 模块边界、字段契约、实现语义 | `analysis-context-pack.md` |
| 研究/路线图 | `quant_research/docs/` | 预注册、路线图、完成记录 | `CB-RESEARCH-PLAN.md` |
| 索引 | `docs/INDEX.md`、`docs/INDEX_EN.md`、`quant_research/docs/INDEX.md` | 场景路由与全量注册 | 入口 |
| 变更日志 | `docs/CHANGELOG.md` | 扁平条目追加 | 发布记录 |
| 本地草稿 | `.scratch/` | 时效性调研、任务过程 | 不要求入库 |

入 `docs/` 的门槛：内容长期有效、有人会回来查、不含本地路径/密钥/一次性过程。否则放 `.scratch/` 或作为预注册放 `quant_research/docs/`。

## 3. 状态模型

所有文档必须能被读者判断“现在是否可信”。状态词固定为：

| 状态 | 含义 | 处理 |
|---|---|---|
| `真源` | 当前事实以本文为准 | 正常维护，索引置顶 |
| `参考` | 说明性/背景性内容，非决策依据 | 可保留，不承载唯一事实 |
| `冻结` | 代码/契约仍在，内容准确但不再演进 | 首屏加冻结说明，索引标注 |
| `已交付` | 规划已完成，保留为交付形态说明 | 不再追加新计划 |
| `已取代` | 已被新文档/新版本取代 | 首屏 `⚠ SUPERSEDED` + 指向新真源 |
| `历史` | 仅用于回溯，不指导当前工作 | 首屏标注，索引归入历史区 |
| `本地草稿` | `.scratch/` 过程产物 | 不入索引，不承诺准确 |

状态头注模板（放在 H1 后、正文前）：

```markdown
> **⚠ 状态更新 YYYY-MM-DD**：本文的 XX 部分已过时（原因），以 YY 为准。
> 保留价值：ZZ 部分（策略决策/调研结论）未变。
```

规则：

- 过时文档不删除文件，先加头注；删除仅用于重复/泄密/无保留价值内容，并在 CHANGELOG 留痕。
- “冻结”不等于“过时”：代码仍在时必须明确写“内容仍准确，但不再新增”。
- 平台/渠道退场时，相关文档同步加状态头注，不能只改代码。

## 4. 命名、语言与双语

- 文件名使用小写 kebab-case；历史大写文件保持不动，新增文档不得再使用大写（`README`/`INDEX`/`CHANGELOG`/`CONTRIBUTING` 等固定入口除外）。
- 中文是内部运维、研究、契约文档的默认语言；英文文档面向外部用户/贡献者。
- 英文文档使用 `_EN.md` 后缀，且必须有同主题中文底稿（`README_EN.md` ↔ `README.md`）。新增英文文档必须同步更新 `INDEX_EN.md`；中文底稿更新时评估英文是否同步，未同步要在 PR 说明原因。
- `INDEX_EN.md` 只收“面向英文用户”的文档，可链接中文-only 文档并标注；不要求所有中文文档都有英文版。
- 时间敏感文档（计划、预注册、路线图）可在文件名带日期；长期文档不要带日期。

## 5. 结构模板

### 5.1 头部三要素（所有新增/实质修改文档）

```markdown
# 标题
> 定位：一句话说明本文解决什么问题 ｜ 建立/最近修订：YYYY-MM-DD
> 状态：真源/参考/冻结/已交付/已取代/历史
> 关联：`docs/xxx.md`（互相指向，禁止孤岛）
```

### 5.1.1 三要素适用范围与豁免

- **必须**：`daily_stock_analysis/docs/` 下的专题/契约/矩阵/运维/部署/索引文档、`quant_research/docs/` 文档、根治理文档（`AGENTS.md`、`SECURITY.md`）。
- **豁免**：`.github/ISSUE_TEMPLATE/*.md`、`.github/PULL_REQUEST_TEMPLATE.md`（首行即渲染表单）；`daily_stock_analysis/tests/fixtures/**/*.md`（测试夹具，正文即被断言的报告文本）；`CLAUDE.md`（指向 `AGENTS.md` 的软链接）；根 `README.md` 与 `docs/README_EN.md` / `docs/README_CHT.md`（首屏由居中版式与徽章构成，导航改由文末相关文档承接）。
- **检查方式**：`check_docs.py --headers` 只报告、`--strict-headers` 严格阻断（默认不进 `--check` 链，避免历史文档批量阻断），头注完整性由季度巡检与 PR 评审保证；**新增文档缺三要素不得合入**。

### 5.2 章节与必备内容

- 用 `## 1.` `## 2.` 有序编号；追加新节顺延编号，一次性重排时单独提交。
- 运维类文档必须有：**调度细节**、**回滚方式**、**已知局限**（未验证项/假设/边界）。
- 契约/矩阵类文档必须有：字段/状态表、边界与失败语义、变更影响面。
- 研究/预注册类文档必须有：假设、参数、验收门槛、拒绝条件、数据边界。
- 报告类文档必须标注数据采集日期；无日期的结论不可信。

## 6. 索引与链接

1. `daily_stock_analysis/docs/` 下的每篇 Markdown（除 `INDEX.md`、`INDEX_EN.md`、`CHANGELOG.md`）必须注册到 `INDEX.md`（中文）或 `INDEX_EN.md`（`_EN` 文档）。
2. `quant_research/docs/` 下的每篇文档必须注册到 `quant_research/docs/INDEX.md`；根 `quant_research/HANDOFF.md` 由该索引指向。
3. 根 `README.md` 是用户入口，只放定位/能力/快速开始；细节放 `docs/` 并从 README 链接。
4. 文档互相引用使用相对路径；引用的文件路径必须真实存在；改名/移动必须 grep 全仓更新引用。
5. 禁止死链、孤岛文档、重复事实源；发现重复先合并/标注，再删旧入口。

## 7. 评审、更新与生命周期

```
草稿(.scratch/ 或 PR) → 活跃(docs/ + 索引) → 冻结/已交付 → 已取代/历史
```

- **评审节奏**：每季度随发布巡检一次核心运维/契约文档；发生事故、调度调整、API/配置变更时即时更新相关文档。
- **责任人**：DSA 产品/运维文档由主维护者负责；quant 研究文档由 quant 维护者负责；根治理文档由仓库维护者负责。PR 作者负责自己改动涉及的文档同步。
- **发布前**：`CHANGELOG.md` 的 `[Unreleased]` 保持扁平条目，发版时由 maintainer 汇总。
- **事故后**：系统/策略停跑或重大误判，在运行目录写 `{名称}_postmortem.md`，包含发现→迭代→失效全过程与代码版本。

## 8. 自动化检查

提交前执行：

```bash
python daily_stock_analysis/scripts/check_docs.py --check
```

检查内容：

- `docs/INDEX.md` / `INDEX_EN.md` / `quant_research/docs/INDEX.md` 的注册完整性；
- 本地相对链接是否存在（忽略 http/https/锚点/图片外链）；
- 每篇文档是否有且仅有一个 H1；
- `_EN` 文档是否有中文底稿；
- `CHANGELOG.md` 的 `[Unreleased]` 是否保持扁平（禁止 `###` 类目标题）。

CI 的 `ai-governance` 任务执行同一命令；失败即阻断 PR。

### 8.1 头注三要素检查（可选）

```bash
python daily_stock_analysis/scripts/check_docs.py --headers         # 体检：只报告，不阻断
python daily_stock_analysis/scripts/check_docs.py --strict-headers  # 严格：缺失即退出 1
```

- 口径：H1 之后 60 行内必须出现 `定位/Purpose/Scope`、`状态/Status`、`关联/Related` 三类行；
- 豁免：`.github` Issue/PR 模板、`tests/fixtures/`、`CLAUDE.md`、根 `README.md` 与 `docs/README_EN.md` / `docs/README_CHT.md`（按路径判定，嵌套 README 不豁免），以及 `.scratch`、`.trae`、`.workbuddy`、`.zcode`、`.agents`、`.claude`、`reports` 等本地产物目录；
- 落地：`ai-governance` CI 任务在 `--check` 之后执行 `--strict-headers`（当前基线 80/80 通过，缺头注即阻断 PR）；`--headers` 保留给本地体检与专项清理，不阻断。
- 引用体检：`python daily_stock_analysis/scripts/check_docs.py --refs` 报告正文反引号里的路径引用能否在磁盘解析（基准：文档目录、仓库根、`daily_stock_analysis/`、`quant_research/` 及其包根；自动剥离 `::符号` 与 `:行号`，目录引用按尾斜杠识别，`data/` `output/` 等运行时路径单列）。`--strict-refs` 有未解析即退出 1，当前只作体检、不接入 CI 阻断链（历史文档仍引用已删模块）。
- 跳过规则：运行时产物（路径含 `data` / `output` / `logs` 段）、构建产物（`build` / `dist` / `lib` 等）、第三方包内部路径（`akshare` / `tushare` / `futu` 等）、股票代码「多选一」写法（如 `600519/SH600519/600519.SH`，任一段为纯数字即视为符号而非路径）、`x.py::symbol` 符号引用，以及约定但尚未建立的路径（`docs/adr`、`CONTEXT.md`），均不计入未解析。
- 历史陈述行：同一行含「已删除 / 已移除 / 已废除 / 已废弃 / 已下线 / 已取代 / 已不存在 / 已停用 / deprecated / removed / deleted / obsolete」等标注时，该行的路径引用视为历史陈述，不计入未解析。历史文档不回写，但新增语句不得再引用已删模块。
- 已知缺口：quant 子项目历史执行记录与 EXECUTION-BLUEPRINT.md 中仍有指向已删或未落地模块的历史引用（例如 convertible/snapshot.py、core/promotion_gate.py、backtest/convertible.py、trade/pipeline.py、scripts/build_adj_logs.py）。这些是当时执行记录的既成事实，按缺口登记、不回写；具体条数以 `check_docs.py --refs` 的实测输出为准，不把条数写进本节。新增文档与新增语句不得再引用已删模块；**列举已删路径时一律不加反引号**，否则这些路径本身会立刻变成新的未解析项。
- 配置键口径：`check_docs.py --config-keys` 比对 `.env.example`、11 篇配置类文档与代码语料（后端 `src` / `api` / `bot` / `data_provider` / `scripts` 的 `.py`，加 `.github/workflows/*.yml` 与 `.github/scripts/*.py`），输出 stale（文档有、代码不读）/ gap（文档与代码都有、样例缺列）/ undocumented（样例有、11 篇文档全文未提）三类。**阻断口径只有两类**：`--strict-config-keys` 在 stale 或 gap 非空时退出 1，已接入 CI 的 `ai-governance`；undocumented 只报告、不阻断（新增配置键只补样例不补文档不会变红，需人工 review 兜底）。第 79 轮用变异测试验证过：临时删掉一条已文档化且在用的键 → `gap=1`、退出 1；临时追加一条未文档化键 → `undocumented=1`、仍退出 0。排除项：以 `_` 结尾的前缀写法、外部工具与 CI 任务前缀、东财接口 `type=` 参数名，以及含历史标注的行。**本节不写具体条数**——数值一律以 `--config-keys` 的实测输出为准。
- 三个名称的精确定义：stale = 文档提及但代码语料零命中；gap = 文档与代码语料都有、但 .env.example 未列出；undocumented = .env.example 列出、而 11 篇配置类文档全文（不要求反引号、不看历史标注）都未出现该键名。undocumented 的定义是全文匹配而非反引号匹配——反引号口径统计的是「以代码标记提及」，会漏掉表格与正文里的普通写法，两个数字不可混用；检查器同时输出 backtick_only 保留旧口径，便于对照。
- 表格里的通道、厂商与分组标签不加行内代码：配置键体检会把行内代码内、形状像键名的 UPPER_SNAKE token 当作配置键，标签一旦带下划线（例如自定义代理通道名）就会被判成 stale。只有真实配置键与真实路径才加行内代码标记。
- 配置键口径：`check_docs.py --config-keys` 比对 `.env.example`、11 篇配置类文档与代码语料（后端 `src` / `api` / `bot` / `data_provider` / `scripts` 的 `.py`，加 `.github/workflows/*.yml` 与 `.github/scripts/*.py`），输出 stale（文档有、代码不读）/ gap（文档与代码都有、样例缺列）/ undocumented（样例有、11 篇文档全文未提）三类。**阻断口径只有两类**：`--strict-config-keys` 在 stale 或 gap 非空时退出 1，已接入 CI 的 `ai-governance`；undocumented 只报告、不阻断（新增配置键只补样例不补文档不会变红，需人工 review 兜底）。第 79 轮用变异测试验证过：临时删掉一条已文档化且在用的键 → `gap=1`、退出 1；临时追加一条未文档化键 → `undocumented=1`、仍退出 0。排除项：以 `_` 结尾的前缀写法、外部工具与 CI 任务前缀、东财接口 `type=` 参数名，以及含历史标注的行。**本节不写具体条数**——数值一律以 `--config-keys` 的实测输出为准。

## 9. 写作纪律

1. **表格优先**：槽位、接口、参数、状态、任务用表格，不用段落堆叠。
2. **诚实清单**：未验证项、假设、未校准阈值、已知缺口必须写明。
3. **时间线**：结论标注日期与数据口径（“2026-10-30 收盘价口径”）。
4. **一文档一真源**：同一事实只维护一处，其余引用。
5. **上下文节约**：过程性讨论、命令输出、临时日志不写入长期文档；检查员对审计脚本的解读限 5 行内，正式报告不受此限。
6. **代码即事实**：文档与代码冲突时以可执行代码/工作流为准，并在同一改动中修正文档。

## 10. 提交前检查清单

- [ ] 类型/位置选对（`docs/` vs `quant_research/docs/` vs `.scratch/`）？
- [ ] 头部定位/日期/状态/关联齐全？
- [ ] 章节编号顺延、无重复/乱序？
- [ ] 引用的文件/路径真实存在？
- [ ] 已注册到对应 INDEX（`_EN` → `INDEX_EN.md`）？
- [ ] 运维文档有调度、回滚、已知局限？
- [ ] 过时内容已加状态头注，未静默保留？
- [ ] 中英文档是否需要同步？未同步是否在 PR 说明原因？
- [ ] `CHANGELOG.md` 是否需要条目且保持扁平？
- [ ] `python daily_stock_analysis/scripts/check_docs.py --check` 通过？
