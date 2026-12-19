# AGENTS.md

> 定位：本仓库 AI 协作规则、双项目架构边界、v6.0 研究纪律与验证矩阵的唯一真源
> 状态：真源
> 关联：[文档索引](daily_stock_analysis/docs/INDEX.md)、[文档编写规范](daily_stock_analysis/docs/DOCUMENTATION-STANDARD.md)、[双项目边界](docs/agents/domain.md)、[v6.0 策略重构计划](daily_stock_analysis/docs/REFACTOR-PLAN-STRATEGY-CENTRIC.md)、[quant 交接](quant_research/HANDOFF.md)
> 最近修订：2026-12-19

如果本文件与仓库中的脚本、工作流、代码现状不一致，以实际可执行内容为准，并在相关改动中顺手修正文档，避免规则继续漂移。

## 1. 硬规则

- 遵循双项目与目录边界：
  - 后端与半自动交易助手：`daily_stock_analysis/src/`、`daily_stock_analysis/data_provider/`、`daily_stock_analysis/api/`、`daily_stock_analysis/bot/`
  - 独立量化研究子项目：`quant_research/quant_research/`、`quant_research/scripts/`、`quant_research/tests/`
  - Web 前端：`daily_stock_analysis/apps/dsa-web/`
  - 桌面端：`daily_stock_analysis/apps/dsa-desktop/`
  - 部署、任务脚本与流水线：`daily_stock_analysis/scripts/`、`.github/workflows/`、`daily_stock_analysis/docker/`
  - 策略身份与账户约束真源：仓库根 `strategies.yaml`、`mandate.yaml`
- **双项目硬隔离**：禁止 `daily_stock_analysis/` 与 `quant_research/` 跨项目 Python `import`；所有跨项目文件或子进程契约必须先在 [docs/agents/domain.md](docs/agents/domain.md) 登记后再实现。
- 未经明确确认，不执行 `git commit`、`git tag`、`git push`。
- commit message 使用英文，不添加 `Co-Authored-By`。
- 不写死密钥、账号、路径、模型名、端口或环境差异逻辑；Windows 任务封装脚本 `daily_stock_analysis/scripts/*.ps1` 必须使用动态 `$PSScriptRoot` 且**严格纯 ASCII**（通过 `check_ps1_encoding.py` 门禁，兼容中文 Windows PowerShell 5.1）。
- 优先复用现有模块、配置入口、脚本和测试，不新增平行实现；禁止提交零生产代码导入的“镜像自测”假测试。
- 默认稳定性优先于“顺手优化”；非当前任务直接需要的重构、抽象和基础设施迁移一律克制。
- **v6.0 研究与实盘纪律（¥13,000 + 华泰不免五最低 ¥5 约束）**：
  - 所有策略回测必须计入真实华泰不免五最低 ¥5 佣金、100 股/份整手、印花税、A 股差别化红利税、往返滑点与零前视撮合（例如 09:30 开盘涨跌停闸不得读取 15:00 收盘 `pct_chg`）；
  - ETF 日线快照必须优先使用官方复权因子（`tushare_qfq` + 动态 4 年分片防 2028+ 截断 + 原子落盘 + `cached_qfq` 防降级），严禁未复权拆分伪跳变污染动量信号；所有 Tushare Pro 全市场批量/财务接口（`cashflow_vip` / `balancesheet_vip` / `income_vip` / `fina_indicator_vip` / `namechange` / `stk_holdernumber` 等）必须使用 `quant_research/core/tushare_pagination.py`（`limit=5000 + offset`）全量分页防静默行数截断；
  - 策略从研究推进到运行态必须走 `quant_research/output/strategy_intake/`（`strategy_intake_verdict_v1`）→ `src/services/strategy_intake.py` → `strategies.yaml`；在未满 3–6 个月独立前向纸面验证前保持 `promotion_cap=shadow`、默认静默纸面记账（不发实盘催单轰炸）。
- **Web / Desktop 同源兼容硬约束**：
  - `apps/dsa-web/vite.config.ts` 为兼容 Electron `file://` 使用 `base: './'`，`api/app.py` 必须保障嵌套 SPA 路由（如 `/assistant/compare`）的 `./assets/*` 请求返回正确 JS/CSS MIME 与路径穿越防护；
  - `apps/dsa-web/src/api/index.ts` 默认执行 `camelcaseKeys`，凡返回动态字典键（股票代码、中文策略名、压测键）或保留 snake_case 契约的接口（如 `/api/v1/assistant/*`）必须显式传 `{ skipCamelCase: true }`。
- 新增配置项时，必须同步更新 `daily_stock_analysis/.env.example` 和相关文档。
- 涉及用户可见能力、CLI/API 行为、部署方式、通知方式、报告结构变化时，必须同步更新相关文档与 `daily_stock_analysis/docs/CHANGELOG.md`（受 CI `--changelog-coverage` 门禁检查）。
- 修改报告格式、报告渲染效果或 Web UI 界面时，PR 描述必须附受影响报告 / 页面截图；涉及前后差异时优先附前后对比，无法截图时说明原因与替代可视证据。
- Issue / PR 过程截图、审查截图、一次性验收截图和临时可视证据不得作为仓库文件合入；应放在 PR 描述、PR 评论、GitHub 附件、Actions artifact 或外部可访问证据链接中。产品长期文档确需保留的示意图除外，但文件名和文档语义必须脱离具体 issue / PR 编号。
- `daily_stock_analysis/docs/CHANGELOG.md` 的 `[Unreleased]` 段使用**扁平格式**：每条独立一行，格式为 `- [类型] 描述`，类型取值：`新功能`/`改进`/`修复`/`文档`/`测试`/`chore`；**禁止在 `[Unreleased]` 内新增 `### 类目标题`**，以减少并发 PR 的 merge 冲突。发版时由 maintainer 汇总整理成带标题的正式格式。
- `README.md` 只用于项目定位、核心能力总览、快速开始、主要入口、赞助/合作等首页级信息；非必要不更新 README，避免持续膨胀。
- 更细的模块行为、页面交互、专题配置、排障说明、字段契约、实现语义和边界条件，优先更新对应 `daily_stock_analysis/docs/*.md` 或专题文档，不写入 README。
- 按 [DOCUMENTATION-STANDARD.md](daily_stock_analysis/docs/DOCUMENTATION-STANDARD.md) 分层治理：L1 本地真源文档统一中文维护，不再承担私有分叉的假双语同步税；仅在改动对外双语文档时评估另一份是否同步。
- 注释、docstring、日志文案以清晰准确为准，不强制要求英文，但应与文件语境保持一致。

## 1.1 PR 标题规范（非阻断建议）

- 推荐使用 `<类型>: <修改内容>` 作为 PR 标题，例如 `fix: 修复大盘分析历史记录丢失`，优先类型为 `fix`/`feat`/`refactor`/`docs`/`chore`/`test`/`ci`。
- 标题应描述实际变更内容，建议不添加 `[codex]`、`codex`、`autocode`、`copilot` 或其他工具/agent 来源前缀。
- 该规范仅用于协作可读性与一致性提示，不应单独作为 review process blocker。

## 1.2 贡献质量底线

- 本仓库不接受以堆叠代码量、扩大 diff 面、补丁式响应 review 来替代真实设计收敛的 PR。
- 贡献质量以是否解决明确问题、是否最小化影响面、是否保持现有契约一致、是否覆盖真实风险路径为准；不以新增行数、文件数量、功能宣传或“看起来完整”为准。
- 请不要把本仓库当作低成本试验场、简历展示场或 contribution farming 场所。任何 PR 都必须证明作者理解当前系统契约，并完成基本自审、集成和验证。
- 使用 AI 辅助开发本身不是问题；问题是提交 AI 生成后未经人工语义审查、未验证、未收敛的代码。此类 PR 会按低质量提交处理。
- review 反馈后，不接受只在被指出的位置追加局部 patch。作者必须重新检查同一业务语义涉及的所有入口、配置、测试、文档、workflow 和用户可见路径。
- 如果一个 PR 在多轮 review 后仍持续出现同类契约漂移、重复 fallback、测试绕过真实风险层、PR body 与实际 diff 不一致等问题，维护者可以要求关闭重做，而不是继续逐点 review。

## 2. AI 协作资产治理

- `AGENTS.md` 是仓库内 AI 协作规则的唯一真源。
- `CLAUDE.md` 必须是指向 `AGENTS.md` 的软链接，用于兼容 Claude 生态。
- `.github/copilot-instructions.md` 与 `.github/instructions/*.instructions.md` 是 GitHub Copilot / Coding Agent 的镜像或分层补充；若与本文件冲突，以 `AGENTS.md` 为准。
- 仓库协作 skill 存放在 `.claude/skills/`，分析产物存放在 `.claude/reviews/`；前者可以入库，后者默认视为本地产物。
- `daily_stock_analysis/SKILL.md` 与 `daily_stock_analysis/docs/openclaw-skill-integration.md` 属于产品或外部集成说明，不是仓库协作规则真源。
- `.agents/` 是本机 agent 镜像目录（已加入 `.gitignore`，不入库）；其中 skills 由 `.claude/skills/` 同步，不能作为第二真源。新增其他 agent 专用目录前必须先明确单一真源，再通过脚本或镜像同步；禁止手工长期维护多份同义内容。
- 修改 AI 协作治理资产时，执行：

```bash
python daily_stock_analysis/scripts/check_ai_assets.py
```

## 3. 仓库速览

- 项目定位：面向个人 A/港/美股智能分析与 1–2 万元华泰不免五约束下的双引擎量化验证与半自动交易工作台。
- 顶层架构（根仓库内两大独立子项目 + 共享策略/账户真源）：
  - `strategies.yaml` / `mandate.yaml`：策略生命周期状态机（`registered → shadow → active / rejected / dormant`）与账户约束真源。
  - `daily_stock_analysis/`（DSA 产品与运行端）：
    - `main.py` / `server.py`：主任务与 FastAPI 服务入口（Windows 守护脚本 `scripts/keepalive_server.ps1`）
    - `src/core/`、`src/services/`、`src/repositories/`、`src/schemas/`：主流程、业务服务与数据层
    - v6.0 策略验证与准入层：`src/services/v6_lab_service.py`（只读聚合 `/api/v1/assistant/v6-lab` 与飞书 `/v6验证`）、`src/services/strategy_intake.py`（`strategy_intake_verdict_v1` 幂等准入）、`scripts/run_v6_daily_1430.py` + `scripts/v6_paper_tracker.py` + `scripts/render_v6_action_card.py` + `scripts/run_v6_1430.ps1`（计划任务 `DSA_V6_CrossAsset_1430` 每日 14:25 静默前向纸面验证）
    - 报告生成：`src/report_language.py`、`src/schemas/report_schema.py`、`src/services/report_renderer.py`（历史目录 `src/reports` 已不存在，勿再引用）
    - `data_provider/`、`api/`、`bot/`、`scripts/`（含 `compare_deck_runner.py` 6 活槽与 `compare_deck_audit.py`）、`tests/`、`docs/`
    - `apps/dsa-web/`（React/Vite Web 前端，含 `/assistant/compare` v6.0 策略验证实验室）与 `apps/dsa-desktop/`（Electron 桌面端）
  - `quant_research/`（独立量化研究与审计子项目）：
    - `quant_research/backtest/cross_asset_etf.py`：B1 跨资产 9 池 `Score/Vol` 动量引擎 + 实时 IOPV 门控 + `QDII_SUBSTITUTE_CHAINS` 自动替补链
    - `quant_research/backtest/high_dividend_momentum.py`：C3 主板真高股息（`OCF>=NI & 分红<=NI` + 流动性 + 9M 动量 + `max_per_industry=1` + 09:30 零前视开盘闸 + 差别化红利税）PIT 引擎
    - `quant_research/core/tushare_pagination.py`：Tushare Pro 统一 `limit=5000 + offset` 自动分页与退避重试器，根治全市场财务/更名/行情接口静默行数截断
    - `quant_research/core/experiments.py` & `core/holdout.py`：实验注册表（`status="operational"` 解耦运营心跳，真实试验数 `N` 用于 DSR 校正）与 Holdout 闸
    - `scripts/`：快照构建（`build_cross_asset_snapshot.py`、`build_dividend_pit_snapshot.py`、`build_value_event_pit_snapshot.py`、`build_r5_pit_supplement.py`、`build_holder_pit_snapshot.py`）、实盘信号导出（`run_cross_asset_v6.py`、`export_satellite_b_signal.py --live`、`export_experimental_stock_signal.py --live`）、统计与对抗审计（`compare_all_directions.py`、`run_v6_walk_forward_audit.py`、`run_v6_stress_audit.py`、`run_risk_spectrum_audit.py`、`run_experimental_stock_audit.py`、`run_chip_concentration_audit.py`、`build_v6_intake_verdicts.py`）
    - `tests/`：离线量化单测集（`py -m pytest -q -m "not network"`）

## 4. 常用命令

> Windows 本机默认使用 `py` 启动器；Linux / CI 使用 `python`。

### 运行应用与 v6.0 验证链路

```bash
# 在 daily_stock_analysis/ 子目录下执行
python main.py --serve
python scripts/run_v6_daily_1430.py --paper-ledger --skip-fetch --force
python scripts/v6_paper_tracker.py --report-only
python scripts/compare_deck_audit.py

# 在 quant_research/ 子目录下执行
python scripts/export_satellite_b_signal.py --live
python scripts/compare_all_directions.py
python scripts/run_v6_walk_forward_audit.py
python scripts/run_v6_stress_audit.py
python scripts/build_v6_intake_verdicts.py
```

### 后端、量化与治理验证

```bash
# 在 daily_stock_analysis/ 子目录下执行
./scripts/ci_gate.sh
python scripts/check_ps1_encoding.py
python scripts/check_ai_assets.py
python scripts/check_docs.py --check
python scripts/check_docs.py --strict-headers
python scripts/check_docs.py --strict-config-keys
python scripts/check_docs.py --changelog-coverage
python -m flake8 . --count --select=E9,F63,F7,F82 --show-source --statistics
python -m pytest -m "not network"

# 在 quant_research/ 子目录下执行
python -m pytest -q -m "not network"
```

### Web / Desktop

```bash
# 在 daily_stock_analysis/apps/dsa-web/ 下执行
npm ci
npm run lint
npm test -- --run
npm run build

# 在 daily_stock_analysis/apps/dsa-desktop/ 下执行
npm install
npm run build
```

### PR / CI 证据

```bash
gh pr view <pr_number>
gh pr checks <pr_number>
gh run view <run_id> --log-failed
```

## 5. 默认工作流

1. 先判断任务类型：`fix / feat / refactor / docs / chore / test / review`
2. 先读现有实现、配置、测试、脚本、工作流和文档，再动手修改。
3. 识别改动边界：后端 / API / Web / Desktop / `quant_research` / Workflow / Docs / AI 协作资产。
4. 先判断是否命中高风险区域：配置语义、API / Schema / `apiClient` 拦截器、数据源复权与 fallback、零前视回测撮合、策略准入状态机、认证、调度、发布流程、桌面端启动链路。
5. 只做和当前任务直接相关的最小改动，不顺手夹带无关重构。
6. 如果发现文档、脚本、工作流描述不一致，优先信任实际代码与工作流，再顺手修正对应文档。
7. 改完后按下面的验证矩阵执行检查；涉及 Web 页面渲染改动时优先做真实浏览器端到端检查。
8. 最终交付默认要说明：
   - 改了什么
   - 为什么这么改
   - 验证情况
   - 未验证项
   - 风险点
   - 回滚方式

## 6. 验证矩阵

### CI 覆盖原则

当前仓库 CI 主要包含：

| 检查项 | 来源 | 说明 | 是否阻断 |
| --- | --- | --- | --- |
| `ai-governance` | `.github/workflows/ci.yml` | 校验 `AGENTS.md` / `CLAUDE.md` / `.github` 指令 / `.claude/skills` 关系；执行 `check_docs.py --check`、`--strict-headers` 与 `--strict-config-keys` | 是 |
| `backend-gate` | `.github/workflows/ci.yml` | 执行 `./scripts/ci_gate.sh`（含 `py_compile`、`check_ps1_encoding.py`、`check_docs.py --changelog-coverage`、`flake8` 与 3-shard pytest），并聚合 `quant-tests` 与 `security-scan` | 是 |
| `security-scan` | `.github/workflows/ci.yml` | Bandit 高危静态安全扫描（后端改动触发） | 是（经 `backend-gate`） |
| `quant-tests` | `.github/workflows/ci.yml` | `quant_research/` 改动时执行 `python -m pytest -q -m "not network"`；结果由 `backend-gate` 聚合阻断 | 是（经 `backend-gate`） |
| `docker-build` | `.github/workflows/ci.yml` | Docker 构建与关键模块导入 smoke | 是 |
| `web-gate` | `.github/workflows/ci.yml` | 前端改动时执行 `npm run lint` + `npm test` + `npm run build` | 是（触发时） |
| `codeql` / `dependency-audit` | `.github/workflows/codeql.yml`、`.github/workflows/dependency-audit.yml` | CodeQL 静态分析与每周依赖漏洞审计 | 独立安全工作流 |
| `network-smoke` | `.github/workflows/network-smoke.yml` | `pytest -m network` + `scripts/test.sh quick` | 否，观测项 |
| `pr-review` | `.github/workflows/pr-review.yml` | PR 静态检查 + AI 审查 + 自动标签 | 否，辅助项 |

若 PR 上已有对应 CI 结果，可直接引用 CI 结论；若 CI 未覆盖改动面，或本地与 CI 环境差异较大，需要补充说明本地验证与缺口。

### 按改动面执行

- Python 后端改动：
  - 适用范围：`daily_stock_analysis/main.py`、`daily_stock_analysis/src/`、`daily_stock_analysis/data_provider/`、`daily_stock_analysis/api/`、`daily_stock_analysis/bot/`、`daily_stock_analysis/scripts/`、`daily_stock_analysis/tests/`
  - 优先执行：在 `daily_stock_analysis/` 下执行 `./scripts/ci_gate.sh`（Windows 下至少覆盖 `check_ps1_encoding.py`、`check_docs.py --changelog-coverage`、`flake8` 与关联 `pytest`）
  - 最低要求：`python -m py_compile <changed_python_files>`
  - 若影响 API、任务编排、报告生成、通知发送、数据源 fallback、认证、调度、策略准入，交付说明中要写明是否覆盖了对应路径。

- Web 前端改动：
  - 适用范围：`daily_stock_analysis/apps/dsa-web/`
  - 默认执行：`cd daily_stock_analysis/apps/dsa-web && npm run lint && npm test -- --run && npm run build`
  - 若涉及 API 联调、嵌套路由、`apiClient` 字段转换、状态管理、Markdown/图表渲染或认证状态，交付说明中要明确说明联动面和未覆盖风险，必要时附浏览器实测验收结果。

- `quant_research` 改动：
  - 适用范围：`quant_research/**`（独立子项目，与 dsa 主项目并行；`quant_research/vendor/**` 不入库）
  - 默认执行：在 `quant_research/` 下执行 `python -m pytest -q -m "not network"`，并对改动文件运行 `flake8`
  - 若触及研究入口（`run_backtest` / `run_cb_backtest` / `run_grid` / `run_walk_forward` / `run_overfit_audit` 等），须确认 Holdout 闸（`quant_research/core/holdout.py`）仍在生效；若改动双引擎策略、快照或审计脚本，须确认零前视、官复权、真实费率与 `docs/agents/domain.md` 契约一致。

- 桌面端改动：
  - 适用范围：`daily_stock_analysis/apps/dsa-desktop/`、`daily_stock_analysis/scripts/run-desktop.ps1`、`daily_stock_analysis/scripts/build-desktop*.ps1`、`daily_stock_analysis/scripts/build-*.sh`、`daily_stock_analysis/docs/desktop-package.md`
  - 默认执行：先构建 Web，再构建桌面端，并执行 `python daily_stock_analysis/scripts/check_ps1_encoding.py`
  - 如受平台限制未能完整验证，需要明确说明是否验证了 Web 构建产物、Electron 构建以及 Release 工作流影响。

- API / Schema / 认证联动改动：
  - 适用范围：`daily_stock_analysis/api/**`、`daily_stock_analysis/src/schemas/**`、`daily_stock_analysis/src/services/**`、`daily_stock_analysis/apps/dsa-web/**`、`daily_stock_analysis/apps/dsa-desktop/**`
  - 至少覆盖对应后端验证 + 受影响客户端构建验证。
  - 若涉及登录、Cookie、会话、轮询状态、字段增删、大小写转换或枚举变化，必须明确写出兼容性影响。

- 文档与治理文件改动：
  - 适用范围：`README.md`、`daily_stock_analysis/docs/**`、`quant_research/HANDOFF.md`、`strategies.yaml`、`AGENTS.md`、`.github/copilot-instructions.md`、`.github/instructions/**`、`.claude/skills/**`、`docs/agents/**`
  - 不强制代码测试（改动 `strategies.yaml` 时须跑 `test_strategy_engine.py` 与 `test_strategy_intake.py`）。
  - 需确认命令、配置项、文件名、工作流名称与实际仓库一致。
  - 文档规范以 `daily_stock_analysis/docs/DOCUMENTATION-STANDARD.md` 为准；提交前执行：
    - `python daily_stock_analysis/scripts/check_docs.py --check`
    - `python daily_stock_analysis/scripts/check_docs.py --strict-headers`
    - `python daily_stock_analysis/scripts/check_docs.py --strict-config-keys`
    - `python daily_stock_analysis/scripts/check_ai_assets.py`（改动 AI 协作治理资产时必跑）
  - 正文反引号路径引用可加跑 `python daily_stock_analysis/scripts/check_docs.py --refs`（只报告未解析项，不进 CI 阻断链）。

- 工作流 / 脚本 / Docker 改动：
  - 适用范围：`.github/**`、`daily_stock_analysis/scripts/**`、`daily_stock_analysis/docker/**`
  - 运行最接近改动面的本地验证（含 `check_ps1_encoding.py`）。
  - 交付时说明影响了哪条流水线、计划任务、发布路径或部署路径。
  - 若未执行 Docker / GitHub Actions 相关验证，明确说明原因与潜在风险。

- 网络或三方依赖相关改动：
  - 先跑离线或确定性检查。
  - 优先确认 timeout、retry、fallback、异常文案、原子落盘与降级路径是否仍然成立。
  - 若未执行在线验证，必须明确写出原因。

## 7. 稳定性护栏

- 配置与运行入口：
  - 修改 `daily_stock_analysis/.env` 语义、默认值、CLI 参数、服务启动方式、调度语义时，要同时评估本地运行、Docker、GitHub Actions、API、Web、Desktop 的影响。
  - 新配置优先做到“不配置也可运行，配置后增强能力”，避免叠加开关和互斥模式。

- 数据源与 fallback：
  - 修改 `daily_stock_analysis/data_provider/` 或 `quant_research/scripts/build_*_snapshot.py` 时，要关注数据源优先级、复权一致性、原子写入、失败降级、缓存与超时策略。
  - 单一数据源失败不应拖垮整个分析流程，也不得静默用未复权脏数据覆盖已验证的复权缓存。

- API / Web / Desktop 兼容：
  - 改 API / Schema / 认证 / 报告载荷 / 静态资源托管时，要同时检查后端、Web、Desktop 的兼容性。
  - 默认优先追加字段、保留旧字段或提供兼容层，避免无提示破坏现有客户端。

- 报告 / Prompt / 通知：
  - 修改报告结构、Prompt、提取器、通知模板、机器人链路时，要检查上游输入与下游消费方是否仍兼容。
  - 单一通知渠道失败不应拖垮整个分析主流程，除非需求明确要求 fail-fast。
  - 修改 `daily_stock_analysis/src/services/image_stock_extractor.py` 中 `EXTRACT_PROMPT` 时，要在 PR 描述中附完整最新 prompt。

- 工作流 / 发布 / 打包：
  - 修改自动 tag、Release、Docker 发布、日常分析或桌面端打包流程时，要评估触发条件、产物路径、权限边界和回滚方式。
  - 自动 tag 默认保持 opt-in：只有 commit title 含 `#patch`、`#minor`、`#major` 才触发版本号更新，除非需求明确要求改变发布策略。

## 8. Issue / PR / Skill 工作流

- 仓库内已有以下 skill，可优先复用：
  - `.claude/skills/analyze-issue/SKILL.md`
  - `.claude/skills/analyze-pr/SKILL.md`
  - `.claude/skills/fix-issue/SKILL.md`
- 如果任务明确是 issue 分析、PR 审查、issue 修复，优先按对应 skill 执行，并将产物保存到 `.claude/reviews/`。
- skill 中的命令、模板、验证顺序和交付结构必须与 `AGENTS.md` 保持一致。
- 每次进行 PR 创建 / 更新、PR 审查或 issue 分析前，必须先同步最新代码基线：先检查工作区状态并执行 `git fetch --all --prune`；若工作区干净且当前分支可 fast-forward，则执行 `git pull --ff-only`。如存在本地改动、冲突状态、未跟踪风险文件或无法 fast-forward，不得强行切分支、stash、reset 或覆盖本地状态；PR 审查 / issue 分析可改用已 fetch 的远端 refs/PR head 做分析，并在分析文档中明确记录未更新本地工作树的原因、当前本地 HEAD 与使用的远端基线；PR 创建 / 更新应先说明当前分支与目标基线差异，必要时请求用户确认 rebase、merge 或继续基于当前分支推进。
- skill 默认优先读取 CI / 工作流证据，再决定是否补本地验证。
- 除上述 PR 创建 / 更新、PR 审查 / issue 分析的安全 fast-forward 同步外，skill 不得默认执行 `git pull`、`git push`、`git tag`、`gh pr create` 等会改变远端或当前分支状态的操作；这些操作必须要求用户确认。
- PR 审查默认顺序：
  1. 必要性
  2. 关联性
  3. 标题建议（`<类型>: <修改内容>`，且不含工具/agent 前缀；不作为硬性阻断项）
  4. 描述完整性（对照 `.github/PULL_REQUEST_TEMPLATE.md`）
  5. 验证证据
  6. 实现正确性
  7. 合入判定
- 对 `fix` 类 PR，必须说明：原问题、根因、修复点、回归风险。
- 合入阻断条件：
  - 正确性或安全性问题
  - 阻断型 CI 未通过
  - PR 描述与实际改动内容实质性矛盾
  - 缺少回滚方案
  - 反复出现未收敛的契约漂移、补丁堆叠或验证证据失真

## 8.1 Review 反馈处理与补丁堆叠禁止

当你处理 review 反馈时，禁止只在 reviewer 点名的位置追加局部 patch 后声称“已全部修复”。你必须先重新理解 reviewer 指出的业务契约，再检查同一语义涉及的所有入口、配置、测试、文档、workflow 和用户可见路径。

收到 review 反馈后，必须按以下顺序处理：

1. 逐条列出 reviewer 指出的原问题。
2. 说明根因，不能只描述“改了哪几行”。
3. 找出同一语义影响的所有相关路径，例如 runtime、API/Web、CLI、diagnostics、workflow、docs、tests。
4. 修复完整契约，而不是只修复当前失败测试或当前评论行。
5. 补充能覆盖 reviewer 反例的回归测试、最终入口验证，或明确说明无法验证的原因。
6. 同步更新 PR body，保证 scope、验证结果、兼容性、风险和回滚方案与当前 head 一致。

如果你无法完成上述收敛，不要继续堆叠补丁，不要声称 ready for merge。应主动说明当前 PR 需要拆分、关闭重做，或请求维护者确认新的最小范围。

以下行为会被视为低质量 PR：

- 用 broad fallback、静默降级、`return False/None/[]` 掩盖不清晰的契约。
- 测试 mock 掉真实风险层，只证明局部实现通过。
- CI 通过后声称问题已关闭，但没有覆盖 reviewer 指出的反例。
- PR body 与实际 diff、验证结果或兼容风险不一致。
- review 后继续追加零散 patch，而不是重新收敛完整语义。
- 同一业务语义在 runtime、Web/API、docs、workflow、tests 中表现不一致。

CI 通过只能说明自动检查通过，不能替代人工语义收敛，也不能单独证明 reviewer 指出的反例已经关闭。

## 9. 交付与发布

- 默认交付结构：
  - `改了什么`
  - `为什么这么改`
  - `验证情况`
  - `未验证项`
  - `风险点`
  - `回滚方式`
- 如果是 `docs` 任务，可直接写：`Docs only, tests not run`，但仍需说明是否核对了命令和文件名。
- 自动 tag 默认不触发，只有 commit title 包含 `#patch`、`#minor`、`#major` 才会触发版本号更新。
- 手动打 tag 必须使用 annotated tag。
- 用户可见变更优先通过 PR 合入，并补齐 label 与验证说明。

## 10. Agent Skills

### Issue Tracker

Issue、spec 和本地任务使用 `.scratch/` 下的 Markdown 文件管理。详见 `docs/agents/issue-tracker.md`。

### Triage Labels

使用默认本地分诊词汇。详见 `docs/agents/triage-labels.md`。

### Domain Docs

仓库协作采用单一上下文文档布局。根 Git 仓库内有两个独立运行项目：`daily_stock_analysis/` 与 `quant_research/`；本地任务目录必须分别使用 `dsa-` 或 `quant-` 前缀。详见 `docs/agents/domain.md`。
