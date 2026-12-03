# 非有限值加固交接（AI 审核与后续计划输入）

> 定位：把 2026-11-28 至 2026-12-03 这一轮「非有限值（nan / inf）加固」的现状、证据与未决项整理成可审核的输入，供其他 AI 制定后续计划与做独立审核。｜ 建立：2026-12-03
> 状态：参考（本文是过程性交接说明，不是运维真源；系统如何运行以各专题文档为准）
> 关联：[文档索引](INDEX.md)、[更新日志](CHANGELOG.md)、[AGENTS.md](../../AGENTS.md)、[策略中枢重构计划](REFACTOR-PLAN-STRATEGY-CENTRIC.md)

## 1. 这份文档要解决什么

这一轮工作由一个具体缺陷族驱动：**`nan` 与 `inf` 通过 `float()` / `int()` 静默进入业务逻辑，产生「不崩溃、不报错、数字看起来正常，但意思是错的」结果**。

累计修复 353 个缺陷、新增 1628 个测试、166 次提交。工作已收敛到可以交接的状态，但有几个问题需要独立判断：

1. 这一轮改动是否真的没有引入回归（全量套件最后一次完整通过是在部分改动之前）
2. 缺陷族的分类是否完整，有没有漏掉的形态
3. 后续应该继续扩大覆盖面，还是转向别的质量维度

本文只陈述事实与判断依据，不替代审核者的结论。

## 2. 当前状态（截至 2026-12-03）

### 2.1 验证状态

| 项目 | 结果 | 说明 |
| --- | --- | --- |
| 全量离线套件 | **8620 passed / 55 skipped / 0 failed** | 2026-12-03 01:34 完成，耗时 43 分 08 秒 |
| quant 套件 | **433 passed / 2 deselected** | 独立子项目 |
| 前端 dsa-web | **1242 passed**，`tsc` / `lint` / `build` 全 RC 0 | |
| `check_docs.py --check` | RC 0 | |
| `--strict-headers` | RC 0（checked=81 exempt=10 missing=0） | |
| `--strict-config-keys` | RC 0（stale=0 gap=0 undocumented=0） | |
| `check_ai_assets.py` | RC 0 | |
| `ci_gate.sh flake8` | RC 0 | |
| F821（未定义名字）全仓库 | 0 | |

**注意**：上表的全量套件结果早于最后 3 次提交（`869246a5` repositories 加固、`7add5d1a` ranker 加固、以及文档整理）。这三个提交各自做了定向回归（repositories 相关 310 passed、screening 相关 272 passed），但**尚未跑过一次完整全量**。这是第一个需要审核者确认的事项。

### 2.2 运行状态

| 检查 | 结果 |
| --- | --- |
| `import main` | OK |
| `import server` | OK |
| `get_config()` | OK，255 个字段 |
| `GET /api/v1/health` | 200，`status=ok` |

### 2.3 工作区状态

- Git 工作区干净（`git status --porcelain` 无输出）
- `.scratch/` 已清理 917 个临时文件（978 KB），保留 398 个 `_before` 快照作回滚参考
- Python 缓存目录已清理 48 个（32.6 MB）
- `.gitignore` 覆盖完整（`scratch` / `__pycache__` / `.pytest_cache` / `node_modules` / `dist` / `output` / `.env`）
- 当前 HEAD：`869246a5`

## 3. 覆盖面：已经查过什么

这一轮的目标是「把两个项目里所有 `float()` / `int()` 的调用点逐个定性」。覆盖面如下：

| 区域 | 规模 | 状态 |
| --- | --- | --- |
| `src/services/` | 50 个模块 | 已逐模块检查 |
| `src/services/screening/` | 含 ranker / snapshot / normalize | 已检查 |
| `data_provider/` | 20 个模块 | 已检查 |
| `src/core/pipeline.py` | 4079 行，17 处转换 | 数值路径已审计，业务逻辑未逐行读 |
| `src/agent/` | tools / agents / events / disagreement / codex / chat_context | 已检查 |
| `src/repositories/` | 12 个文件 | 已检查 |
| `src/` 根目录 | 30 个文件 | 已检查 |
| `api/` | 13 处转换 | 已检查 |
| `bot/commands/` | 全部命令 | 已检查 |
| `quant_research/` | 独立子项目 | 已检查 |
| `apps/dsa-web/` | 前端 | 已检查 |
| `apps/dsa-desktop/` | Electron 主进程 | 已检查（已用 `Number.isFinite`，无缺陷） |

**未覆盖**：`src/core/pipeline.py` 的业务逻辑分支（只审了数值路径）、`quant_research/vendor/`（不入库）、桌面端打包链路。

## 4. 缺陷族分类（供审核者检查是否漏项）

按「失败形态」而非「出现位置」分类，共 13 种。这一分类是这一轮最有复用价值的部分。

| # | 形态 | 特征 | 代表实例 |
| --- | --- | --- | --- |
| 1 | **无守卫** | 裸 `float()` / `int()` | `notification._format_percent` 连 `nan` 都不挡 |
| 2 | **半守卫**（5 种拼写） | `math.isnan` / `x == x` / `"nan"` 字符串比较 / `np.isnan` / `pd.isna` —— 五种写法都只识别 `nan`，`inf` 全部漏过 | `realtime_types.safe_float`、`akshare_fetcher._safe_float` |
| 3 | **守卫测错属性** | `x < -100`、`deepest > 0`、`isinstance(v, (int, float))`、`typeof v === "number"` —— 测的是量级或类型，不是有限性 | `list_positions_text` 的「现价不可信」标记 |
| 4 | **夹紧不是守卫** | `max(5.0, inf)` 仍是 `inf`；`min(1.0, nan)` 返回 `1.0`（因为 `nan < 1.0` 为 `False`，`min` 返回第一个参数）—— **夹紧把坏输入转换成最有说服力的值** | `system_config` 超时、`decision_agent` 分数、`disagreement._safe_confidence` |
| 5 | **优雅降级掩盖** | broad `except` 返回 `{}` / `[]`，一个坏行让整个输出为空，无崩溃无错误数字 | `build_target_position_caps`、`_run_daily_pipeline_locked` |
| 6 | **静默挂死** | `time.sleep(inf)` —— 无异常、无日志、无退出 | `screening._float_env` |
| 7 | **部分加固** | 修了兄弟成员中的 2 个，漏第 3 个 | 市场评分修了 breadth + limit，漏 index |
| 8 | **排序键污染** | `sorted(key=float(...))` 中 `inf` 排第一，脏数据占据下游第一个槽位 | `data_tools` 的「最大持仓」、`search_service` 的「首选实例」 |
| 9 | **研究结论污染** | PBO 用脏数据计算，输出的是一个看起来正常的研究结论 | `quant_research/overfit_audit` |
| 10 | **上游修了下游没修** | 共享函数必须自守，不能假设调用方正确 | `_do_fill` 修了但 `mark_order_filled` 没修 |
| 11 | **代码拷贝导致漂移** | 同一逻辑写 2-3 遍，修复时漏掉一份 | 三个 `purge_expired_*` |
| 12 | **成对函数不一致** | 文档上是一对、回落语义相同，实际行为不同 | `parse_env_int` 回落默认 vs `parse_env_float` 放行 `nan` |
| 13 | **fail-open 静默关闭** | 异常被外层捕获后变成「放行」，失败形态与「本来就没问题」无法区分 | `notification_noise` 噪音过滤自我关闭 |

### 4.1 一个反复出现的结构性判断

「共享函数必须自守」这条出现了至少 4 次（`alert_service`、`data_purge`、`_normalize_history_days`、`mark_order_filled`）。审核时值得检查：**还有哪些共享函数依赖调用方做校验**。

## 5. 需要审核者判断的事项

### 5.1 待验证

1. **全量套件需要重跑一次**。最后 3 次提交只做了定向回归。这是唯一的硬性待验证项。
2. **`pipeline.py` 业务逻辑未逐行读**。4079 行只审了 17 处数值转换，函数分支逻辑（尤其 `analyze_stock` 的 440-3310 行）未通读。

### 5.2 需要决策

| 事项 | 现状 | 需要决定 |
| --- | --- | --- |
| **`CHANGELOG.md` 积压** | `[Unreleased]` 有 972 行（占全文 29%），最近发布是 `3.31.0`（2026-08-23）。原因是 `auto-tag.yml` 按 AGENTS.md §9 设计为 opt-in，本轮 166 个提交都没带 `#patch`/`#minor`/`#major` | 是否触发一次发版（B），或只做归档整理不发版（C），或保持现状等 maintainer 择机（A） |
| **`MARKDOWN_TO_IMAGE_*` 配置** | 配置键存在，但功能按设计为 inert（不生效） | 复活还是移除 |
| **`paper_trading_service.py`** | docstring 明写「未采纳，勿接线」，其 `float(info.get("price") or 0.0)` 的 `inf` 缺口是记录在案的陷阱，非当前缺陷 | 是否正式移除该模块 |
| **单标的实时行情 24 秒** | 观测到单次取数耗时 24.05 秒 | 是否需要一个「基础价格足够」的快速模式 |

### 5.3 建议但不强求

- `flake8 --select=F821` 加入 `ci_gate.sh` 的 `syntax_check()`（本轮 F821 已清零，可考虑设为阻断）
- 为 56 处既有 `F401`（未使用导入）建立一道门禁
- 配置注册表 ↔ `Config` 字段的 parity 门禁
- 密钥扫描门禁

## 6. 这一轮做了什么（便于审核 diff）

### 6.1 改动原则

1. **只加守卫，不改契约**。`ttl <= 0` 表示强制刷新、`retention` 全零表示不注册任务、`weight = 0.0` 是真实清仓信号——这些既有语义都保留，并各有测试钉住。
2. **回落值是文档化的默认值**，不是任意数。例如 ranker 的预算参数回落 `0`，因为周边 `max(..., 0)` 夹紧已经把 `0` 读作「没有空间、裁掉这段」。
3. **非有限值的语义是「未知」而非「零」**。`nan` 现金不是「钱很多」也不是「没钱」，是「不知道有多少钱」；因此有些地方回落 `None`（显式缺失），有些地方回落默认值，取决于周边代码如何消费。

### 6.2 回滚

每个提交独立为 `fix(scope): ...`，可 `git revert <sha>` 单独回滚。提交列表见 `git log --oneline`。

### 6.3 本轮自伤记录（供审核者评估风险）

共 15 次自己引入的缺陷，其中值得注意的两类：

| 类型 | 次数 | 说明 |
| --- | --- | --- |
| 猜错函数名/签名 | 5 | 从第 169 轮起改为「先 grep 真实定义再写测试」 |
| **helper 插入位置错误** | **2** | 一次插在 `@dataclass` 与 `class` 之间（抢占装饰器，导致 81 个 collection 错误）；一次报告成功但没写入 |

**第二类是本轮最大的操作风险**：批量插入 helper 时，锚点 `^def |^class ` 会命中 `@dataclass` 下方的 `class`，把装饰器抢走。建议后续任何批量改写都用「改完立即 import 验证」而非只看 `py_compile`。

## 7. 给审核者的建议检查路径

如果要独立复核这一轮的结论，建议按以下顺序：

1. **跑一次全量**：`cd daily_stock_analysis && python -m pytest -q -m "not network"`（约 45 分钟）
2. **抽查 3 个提交的 diff**，看是否真的「只加守卫」：
   - `5b645317`（市场评分 index 维度）
   - `869246a5`（repositories 分页 + 持仓字段）
   - `7449cb46`（disagreement 置信度夹紧）
3. **验证一条既有契约没被改**：`test_realtime_cache_ttl_bounds.py` 里 `ttl <= 0` 应仍表示「强制刷新」
4. **检查测试是否真的测了产品行为**：本轮有几个测试是「镜像实现」（把逻辑复刻到测试里再断言），这类测试抓不到产品代码被改坏。审核时值得区分哪些是真实调用、哪些是镜像。

## 8. 后续计划建议（供其他 AI 参考，非定论）

按「投入产出比」排序：

### 8.1 优先级高

1. **跑全量套件确认 0 failed**（阻塞项，约 45 分钟）
2. **决定 CHANGELOG 积压的处理方式**（影响发布节奏，不影响代码）
3. **把「镜像实现」测试改为真实调用**。这是本轮遗留的技术债：镜像测试能证明「守卫逻辑正确」，但证明不了「产品代码用了这个守卫」。

### 8.2 优先级中

4. **通读 `pipeline.py` 的业务逻辑分支**（4079 行，本轮只审了数值路径）
5. **检查「共享函数依赖调用方校验」的剩余案例** —— 本轮发现 4 例，可能还有
6. **把本轮的分类（13 种形态）固化成一份检查清单**，用于未来新代码 review

### 8.3 优先级低

7. 门禁增强（F821 阻断、F401 清理、配置 parity、密钥扫描）
8. `MARKDOWN_TO_IMAGE_*` 与 `paper_trading_service.py` 的去留

## 9. 已知局限

1. **本文的数字来自我自己的统计**，未经独立核对。`353 个缺陷`、`1628 个测试`这些计数基于 `CHANGELOG` 条目与 `git log`，可能存在重复计数。
2. **「已检查」不等于「无缺陷」**。标记为已检查的区域，结论是「按本轮 13 种形态的检查方法未发现新缺陷」，不排除其他类型的问题。
3. **全量套件的通过不代表业务正确**。测试覆盖的是断言过的行为，未断言的分支仍可能有错。
4. **本文写在 2026-12-03**，若后续有新的提交，第 2 节的验证状态即失效。
