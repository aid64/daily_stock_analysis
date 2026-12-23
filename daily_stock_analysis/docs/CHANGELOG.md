# Changelog

> 定位：版本变更日志，逐条记录新功能 / 改进 / 修复 / 文档 / 测试 / chore，`[Unreleased]` 保持扁平条目
> 状态：真源（变更日志）
> 关联：[文档索引](INDEX.md)、[文档编写规范](DOCUMENTATION-STANDARD.md)
> 最近修订：2026-12-23

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/).

> For user-friendly release highlights, see the [GitHub Releases](https://github.com/ZhuLinsen/daily_stock_analysis/releases) page.

## [Unreleased]
- [新功能] 完成价值投资 2.0（`V2`）与主板基本面锚定波段（`SW`）7 组预注册策略 8 年严苛 PIT 审计，并将唯一具备低相关危机分散价值的 `SW-B1 市场宽度极恐慌左侧抄底` 接入完全隔离的纯个股实验观察轨（核心 60 日纸面账本与门禁保持零改动冻结）：① `quant_research/` 新增 `quant_research/backtest/value_swing_strategies.py`、`scripts/run_value_swing_audit.py` 与 `tests/test_value_swing_strategies.py`（严格屏蔽 `repurchase` 预案回填、支持 `delist_date` 零前视退市清算与停牌挂单），在统一 ¥13,000 + 华泰最低 ¥5 下实证证伪 `V2-A/A0`（股东总回报 `+1.14%/+2.23%`）、`V2-B`（低 PB+单季拐点 `+0.16%`）、`SW-A`（趋势回踩 RSI-2 `-14.04%`）与 `SW-C`（净现金高息双周波段 `-8.40%`），识别出唯一正期望危机波段信号 `SW-B1`（全年 87.2% 空仓，仅主板宽度 `<12%` 出手安全池，CAGR `+10.17%` / MDD `-17.08%` / 胜率 `68.3%` / Leave-Top3 `+8.15%` / 3×滑点 `+9.48%` / 与 B1·C3·V1-E 相关 `0.06/-0.12/0.02`，四引擎组合夏普可由 `1.34` 抬升至 `1.72`、MDD 压至 `-7.94%`）；② 在 `docs/agents/domain.md` 增量登记 `experimental_stock_signal_v1` 的 `sw_b1` 字段与 `value_swing_audit_2019_2026.json`，更新 `quant_research/scripts/export_experimental_stock_signal.py`（复用既有 75 日主板缓存零额外拉取）、`daily_stock_analysis/scripts/v6_experimental_tracker.py`（新增第 4 独立观察槽 `SW-B1_市场宽度极恐慌抄底`）、`scripts/run_v6_daily_1430.py`、`scripts/backup_quant_snapshot.py`、`src/services/v6_lab_service.py`（飞书 `/v6验证` 增显主板市场宽度温度）及 Web `apps/dsa-web` `/assistant/compare` 恐慌波段展示卡片，补齐双项目与前端离线回归单测。
- [文档] 完成 2026-12-19 阶段性工作收尾、全仓 L1 真源文档统一校准与项目目录规范化：① 同步更新 [project-handoff.md](project-handoff.md)、[REFACTOR-PLAN-STRATEGY-CENTRIC.md](REFACTOR-PLAN-STRATEGY-CENTRIC.md)、[strategy-catalog.md](strategy-catalog.md)、[disaster-recovery.md](disaster-recovery.md)、[INDEX.md](INDEX.md)、[quant_research/docs/INDEX.md](../../quant_research/docs/INDEX.md)、[docs/agents/domain.md](../../docs/agents/domain.md) 与 [AGENTS.md](../../AGENTS.md)，全量对齐无截断 PIT 重验基线（DSR `N=28`）、Tushare 统一分页规范、实验观察轨 85 日滚动尾部缓存、`2027-01-04` 全仓交易日历闭环与工作日 `DSA_Deck_Intraday` 调度策略；② 在 `docs/agents/domain.md` 补充 `§1.1 标准目录规范`，并将本机根目录残留的 14 份 2026-11-03 一次性抓取 JSON 与 `daily_stock_analysis/` 顶层 5 份 2026-10/11 旧 `.env.bak.*` 归档至 `.scratch/` 与 `data/backups/` 忽略目录，保持项目根目录与子项目顶层整洁规范。
- [修复] 消除实验观察轨每日重复拉取隐患、封堵 `update_pit_tail` 2027 法定节假日越界与周末盘中无效唤醒三项运维缺陷：① `quant_research/scripts/export_experimental_stock_signal.py` 在 `_refresh_live_data()` 中新增滚动 85 交易日原子尾部缓存 `experimental_daily_tail_cache.parquet`（不改动冻结历史大表 `mainboard_daily_2018_2026.parquet`），将 60 日冻结期内每日增量拉取永久锁死在 `<=1` 个交易日，防止逐日累积重拉拖慢或打爆 14:25 调度；② `quant_research/scripts/update_pit_tail.py` 为 `_completed_cutoff()` 接入独立本地 SSE 年度日历缓存（`data/pit/sse_trade_cal_cache.json`，已预置 2026–2027 官方日历）并补齐东财/Tushare `NO_PROXY` 白名单，修复 `2027-01-01` 元旦与 `2027-01-04` 盘前误把法定假日当完成日而全池空刷东财的越界缺陷；③ `daily_stock_analysis/scripts/compare_deck_audit.py` 在非交易日直接跳过 `盘中覆盖` 栅格核验（消除周末/假日假 `WARN`），同步将本机 `DSA_Deck_Intraday` 计划任务收拢为工作日周一至周五 `09:20–15:20` 且关闭 `WakeToRun`（消除周末每 20 分钟反复唤醒与超窗强杀），`scripts/backup_quant_snapshot.py` 增量纳入 `chip_concentration_audit_2019_2026.json`，全部补齐离线回归单测。
- [修复] 根治 Tushare Pro 多项核心全市场接口静默行数截断（`cashflow_vip` 6,400 行 / `balancesheet_vip` 7,000 行 / `income_vip` 9,000 行 / `namechange` 10,000 行 / `fina_indicator_vip` 12,000 行），完成 3 份本地财务 PIT 快照全量分页修复、6 套 8 年无截断重验审计与 `2027-01-04` 跨年首日回归测试（核心 60 日策略参数与前向账本保持零改动冻结）：① `quant_research/quant_research/core/tushare_pagination.py` 新增统一 `limit=5000 + offset` 自动翻页与退避重试器 `fetch_tushare_paginated()`，同步接入 `export_satellite_b_signal.py`、`export_experimental_stock_signal.py`、`build_dividend_pit_snapshot.py`、`build_value_event_pit_snapshot.py`、`build_r5_pit_supplement.py`、`build_mainboard_daily_snapshot.py`（后三份快照脚本新增 `--refresh-financials-only` 原子增量刷新模式），并将 `build_cross_asset_snapshot.py` 硬编码两段日线改为动态 4 年分片 `_iter_year_chunks()` 永久防 `2028+` 截断；② 增量分页修复 3 份本地财务 PIT 快照（`dividend_pit_snapshot.pkl` `cashflow_annual` 56,841→84,456 行 `+48.6%`、`income_annual` 72,759→80,218 行、`namechange` 10,000→14,297 行；`value_event_pit_snapshot.pkl` 主板 `balancesheet_annual` 46,915→61,850 行、`cashflow_annual` 41,210→55,359 行；`r5_pit_supplement.pkl` `fina_indicator_quarterly` 363,639→364,004 行）；③ 在 100% 无截断沪深全量财务数据上重跑 6 套 8 年 PIT 审计，核心结论全部稳健过关：`D_50_50` CAGR `+27.27%` / MDD `-10.95%` / Sharpe `1.34` / DSR `0.969` / WF OOS `+30.39%` / `P(>512890)=98.9%`、真 ¥13k 分仓 `+26.50%` / MDD `-11.04%` / Sh `1.35`、`C3` `+25.19%` / MDD `-19.42%` / Leave-Top-3 `+27.16%` / 2023–26 `+30.92%`、`R5-E` 跃升至 `+21.73%`（`PASS`）、`V1-E` 逐位稳定 `+24.39%`（与 B1/C3 相关性 `0.09/0.02`）、`T1/S1/M` 仍全量 `FAIL`，且 `Satellite B` `202612` 无截断实盘干跑 Top-2 不变但此前隐身的 `000651.SZ`（格力电器）跃升第 3 名；④ 补齐 `test_tushare_pagination.py`、`test_high_dividend_momentum.py`、`test_v6_paper_tracker.py` 与 `test_v6_experimental_tracker.py` 的分页召回及 `2027-01-04` 跨年/跨季首日切换与 31 自然日红利税回归单测，并同步更新 [HANDOFF.md](../../quant_research/HANDOFF.md)。
- [改进] 修复对比盘股东户数 5,500 行截断缺陷、完成 28.87 万行股东户数 8 年严苛 PIT 证伪审计并同步 Web 验证实验室净窗口与 2027 日历核验：① `scripts/compare_deck_runner.py` 为 `_holder_period_frame()` 补齐 `offset=5500` 自动翻页（消除全市场单季 6,400+ 行静默截丢约 14% 标的的缺陷）与 `ann_date <= as_of` 防事后修订泄漏过滤，并将 `_latest_report_period()` 中报切换时点对齐 `08-31` 法定披露截止期（9 月起切 `0630`），新增离线回归单测；② `quant_research/` 新增 `scripts/build_holder_pit_snapshot.py`（拉取 2017–2026 全市场主板 3,400 只股票共 288,669 行零截断 `stk_holdernumber` PIT 明细）、`quant_research/backtest/chip_concentration.py`、`scripts/run_chip_concentration_audit.py` 与 `tests/test_chip_concentration.py`，在统一 ¥13,000 + 华泰最低 ¥5 + 09:30 零前视开盘闸下完成 4 组预注册变体 8 年实证——旧对比盘 `M_筹码集中度` 复刻版 CAGR 仅 `+2.88%`（MDD `-41.14%` / DSR `0.071` / Leave-Top-3 `-0.45%` / 佣金税费磨掉 `¥2,653`），且 4 组变体在 `2023–2026` 下半场全部转负（`-2.15% ~ -25.58%`），诚实裁定 `FAIL_FALSIFIED` 杜绝因短期纸面正收益误晋级；③ Web `apps/dsa-web/src/api/assistant.ts` 与 `SimulationComparePage.tsx` 同步展示晚建仓赛道起算徽标（`12-08 起`）、`2026-12-10` 防前视护栏后同起跑线净窗口并消除合成赛道冗余 `×0` 后缀，重编译 `static/` 静态包并经 `1280×800` 真实浏览器验收通过；④ 完成 `2026-12 下旬` 上交所 2027 全年 243 个开市日与 `output/sse_trade_cal_cache.json` 100% 逐日吻合核验，同步更新 [REFACTOR-PLAN-STRATEGY-CENTRIC.md](REFACTOR-PLAN-STRATEGY-CENTRIC.md)、[project-handoff.md](project-handoff.md) 与 [HANDOFF.md](../../quant_research/HANDOFF.md)。
- [修复] 深度排查并修复笔记本电池态休眠/漏唤醒、要约套利期满假阳性、PIT 巡检掩盖与计划契约滞后、晚建仓赛道基准错配及实验轨 2027Q1 跨季换仓边界五项运行隐患（核心 60 日策略参数与历史账本保持零改动冻结）：① `scripts/power_daytime.ps1`（严格纯 ASCII）补齐全部电源方案的电池态（DC）策略与隐藏参数，日间同时置零 AC/DC `STANDBYIDLE`、`UNATTENDSLEEP`（根除拔电时计划任务唤醒后 120 秒自动二次休眠陷阱）与 `LIDACTION`，日夜全程开启 AC/DC `RTCWAKE=1`（确保拔电过夜仍能准点触发晨间唤醒定时器）；② `src/services/event_arbitrage_monitor.py` 新增 `is_noise_announcement_title()` 并在加载/保存状态及 `v6_lab_service.py` 读取侧双向过滤要约期满/清算交割/撤回吸收合并/母公司吸收全资子公司/强制退市告知书等非套利收尾公告；③ `scripts/compare_deck_audit.py` 取消 `pit_refresh.log` 的 `[-4000:]` 尾部截断（防止 `coverage.json` 冲掉 `start` 行误报未启动），并在活跃转债失败 `>15` 只或触发尾部截面裁剪时显式报 `WARN` 而非静默归入设计性退出，同时 `scripts/refresh_pit.ps1` 在装配成功后同步刷新 `current_plan.json`；④ `src/services/v6_lab_service.py` 将晚于首日建账的赛道（如 `12-08` 建仓的 `R1/R4/R5`）超额基准按同日 `512890` 净值对齐，并只读增量输出 `2026-12-10` 防前视护栏生效后的同起跑线净窗口 `clean_window`；⑤ `quant_research/scripts/export_experimental_stock_signal.py` 解耦 `signal_date`（`T-1` 零前视截面）与 `rebalance_date`（当前执行交易日），修复 `2027-01-04 14:25` 跨季首日 `rebalance_quarter` 滞留 `2026Q4` 导致晚一天调仓的边界缺陷，全部补齐离线回归单测。
- [修复] 为主服务与保活脚本补齐飞书及国内行情接口 `NO_PROXY` 直连白名单，根除本机系统代理未启动（`WinError 10061`）导致的飞书长连接反复断连与每日操作单补发耗尽：① `main.py` 新增 `_ensure_cn_direct_no_proxy()`（非 CI 环境自动合并 `open.feishu.cn`/`.feishu.cn`/`feishu.cn`/`qt.gtimg.cn`/`api.waditu.com`/`.waditu.com`/`.eastmoney.com`/`hq.sinajs.cn` 并剥离破坏 `httpx` 的 `[::1]`，海外接口仍保持遵循代理）；② `scripts/keepalive_server.ps1`（严格纯 ASCII）同步预置相同 `NO_PROXY` 白名单，并更新 `docs/disaster-recovery.md` 与 `tests/test_main_schedule_mode.py` 离线单测。
- [修复] 修复 `main.py::start_api_server()` 在 Windows 冷启动 FastAPI `lifespan` 耗时超 `3.0s` 时误报超时导致跳过飞书长连接机器人启动的缺陷，并补齐实验观察轨盘后审计观测：① 将 `start_api_server()` 等待上限由写死 `3.0s` 提升为可参数化的 `startup_timeout=20.0`（改用 `time.monotonic()`），避免冷启动仅慢 0.5 秒就触发伪超时将 `start_serve` 置 `False` 而漏启 `start_bot_stream_clients()`，补齐离线单测；② `scripts/compare_deck_audit.py` 新增只读非阻断观测项 `v6 实验观察轨`，巡检 `output/v6_experimental_ledger.json` 最新日期与赛道数（绝不触碰核心门禁或触发 `FAIL`）。
- [改进] 补齐纯个股实验观察轨的 Web `/assistant/compare` 可视化与每日灾备闭环：① `apps/dsa-web/src/api/assistant.ts` 与 `SimulationComparePage.tsx` 接入 `experimental_lab` 独立卡片（标注「独立台账 · 不入核心门禁」），展示 `V1-E`/`V1-D`/`T1-A` 前向净值、持仓与结构化归因徽标（`季频换仓`/`硬止损`/`ATR追踪止损`/`高开/涨停跳过`/`跌停锁死`）、最新深度净现金候选明细及 `T1-A` 沪深300 MA60 开/关闸状态，并补齐 `AssistantPages.test.tsx` 回归单测；② `scripts/backup_ledger.py` 与 `scripts/backup_quant_snapshot.py` 将可选 `output/v6_experimental_ledger.json`（含 `--verify` 结构校验与 `MANIFEST.txt` SHA-256）、`experimental_stock_latest_signal.json` 与 `experimental_stock_audit_2019_2026.json` 纳入每日热备及收盘量化快照副本，同步更新 [disaster-recovery.md](disaster-recovery.md) 与离线备份单测。
- [新功能] 完成纯个股多范式 8 年严苛 PIT 离线研究，并上线完全隔离于核心 60 日验证门禁的「纯个股实验观察轨 + 归因日志」：① `quant_research/` 新增 `scripts/build_value_event_pit_snapshot.py`（2015–2026 主板资产负债表/CapEx/质量指标与自适应二分防截断增持/回购事件）、`scripts/build_mainboard_daily_snapshot.py`（2018–2026 主板 629 万行逐日复权 OHLCV）、`quant_research/backtest/experimental_stock_strategies.py`、`scripts/run_experimental_stock_audit.py` 与 `tests/test_experimental_stock_strategies.py`，严格证伪 `T1` 右侧放量突破+ATR止损与 `S1` 事件短波段（同时发现并永久清除 Tushare `pro.repurchase` 预案 `amount` 事后回填泄漏），发掘出与 B1(`0.09`)/C3(`0.04`) 几乎零相关的新价值投资引擎 `V1-E` 深度净现金+6M动量（8 年 CAGR `+24.39%` / LT3 `+21.20%` / 2,000 次自助法 `P(>512890)=94.5%` / 3×滑点 `+23.24%`，三引擎组合 Sharpe 由 `1.44` 提至 `1.63`）与纯左侧对照 `V1-D`（`+21.33%` / 胜率 `68.2%`）；② 在 `docs/agents/domain.md` 登记 `experimental_stock_latest_signal.json`（`experimental_stock_signal_v1`）跨项目文件契约，新增 `quant_research/scripts/export_experimental_stock_signal.py` 与独立台账 `daily_stock_analysis/scripts/v6_experimental_tracker.py`（独立落盘 `output/v6_experimental_ledger.json`，绝不触碰核心 `v6_paper_ledger.json` 或晋级熔断门禁，全自动记录 `hard_stop`/`atr_trailing_stop`/`limit_up_or_gap_skipped`/`limit_down_blocked` 离场与拦截归因），以非阻断方式接入 `scripts/run_v6_daily_1430.py` 与 `src/services/v6_lab_service.py`（`/v6验证` 与 `/api/v1/assistant/v6-lab`），补齐双项目离线回归单测。
- [修复] 修复本地系统代理停服（`WinError 10061`）阻断国内行情/Tushare 接口及断网兜底旧价倒灌持仓净值两项实盘隐患：① `scripts/v6_paper_tracker.py` 新增 `_apply_signal_fallback_quotes()`，仅对尚未持有（无有效 `last_price`）的新建仓标的采用信号参考价兜底，严禁在实时行情缺失时用月初旧信号价倒灌覆盖已有持仓（含 `hybrid` 子仓）产生假回撤；② `scripts/run_v6_daily_1430.py`、`scripts/v6_paper_tracker.py`、`scripts/compare_deck_runner.py`、`quant_research/scripts/build_cross_asset_snapshot.py` 与 `quant_research/scripts/export_satellite_b_signal.py` 为国内直连域名（`api.waditu.com`/`.waditu.com`/`qt.gtimg.cn`）补充 `NO_PROXY` 并为腾讯直连 `urlopen` 增加本地代理拒连时的 `ProxyHandler({})` 自动直连重试，补齐离线回归单测。
- [修复] 完成 v6.0 预冻结收口两项 P0 安全加固、对比盘退役槽位行情减负与三阶段代码冻结计划落盘：① `scripts/v6_paper_tracker.py` 新增 `--mark-only` 模式及 `data_as_of >= trade_date` 同日收盘前视硬拦截，`scripts/run_v6_daily_1430.py` 在 `15:00` 后休眠补跑时段默认自动降级 `--mark-only`（新增 `--allow-postclose-fill` 显式覆盖），彻底杜绝休眠唤醒后用当日收盘价既产信号又同日撮合的前视偏差；② `quant_research/quant_research/backtest/cross_asset_etf.py` 与 `quant_research/scripts/run_cross_asset_v6.py` 在实盘信号模式下默认启用 `fail_closed_qdii_without_premium=True`，当跨境 QDII 缺失实时 IOPV/溢价率时 fail-closed 拦截（在 `cross_asset_v6_latest_signal.json` 登记并透出 `blocked_missing_premium`，仅在替补标的具备有效低溢价时启用替补，同时保持历史回测口径 100% 不变），`scripts/render_v6_action_card.py` 同步渲染拦截提示；③ `scripts/compare_deck_runner.py` 的 `slot_prices()`、`_missing_hold_quotes()` 与 `risk_round()` 自动跳过 `_control.retired_slots` 退役槽位以减少盘中 TickFlow 行情配额消耗，并从 `src/services/daily_pipeline_service.py` 与 `src/services/decision_snapshot_service.py` 提取生产纯函数替换最后 2 个零生产导入镜像测试；④ 在 [REFACTOR-PLAN-STRATEGY-CENTRIC.md](REFACTOR-PLAN-STRATEGY-CENTRIC.md) 与 [docs/agents/domain.md](../../docs/agents/domain.md) 正式落盘「预冻结收口 → 60 交易日代码冻结 → 分步真金上线」三阶段路线图与契约字段。
- [改进] 为股票名称解析引擎（`src/services/name_to_code_resolver.py`）补齐 Tushare `stock_basic` 快速代码表通道并支持 `.BJ` 后缀归一：`_akshare_stock_info_worker()` 在配置 `TUSHARE_TOKEN` 时优先走 `pro.stock_basic`（~1 秒获取全市场 5,400+ A 股并原子落盘 `data/cache/akshare_name_map.json`，无 token 或失败时静默回落 AkShare），消除每次服务冷启动必现的 `stock_info_a_code_name 调用超过 25s` 超时告警，同步补齐离线单测。
- [修复] 修复每日管线（`src/services/daily_pipeline_service.py`）两项生产可靠性缺陷：① 操作单通知因瞬时断网未送达（`ok=True, notify_ok=False`）时持久化 `output/pipeline_pending_notify.json`，调度器下轮免重跑 PIT/装配直接轻量补发（上限 5 次，送达后置 `notify_ok=True` 并清理），同时将 `pipeline_status.json` 升级为原子落盘；② 修复 `_acquire_pipeline_lock()` 陈旧锁判活反转漏洞（新增 `_is_pid_alive()` 正确捕获 `psutil.NoSuchProcess` 并有界抢占已死 PID，缺失 `psutil` 时保守视为存活不再误删活锁），补齐离线回归单测。
- [改进] 为卫星 A 事件套利监控（`src/services/event_arbitrage_monitor.py`）补齐公告正文要约/行权价提取与腾讯优先现价查询：① 新增 `extract_eastmoney_art_code()`、`extract_offer_price_from_body()` 与可注入 `notice_body_fetcher`（默认按需拉取东财公告第 1 页正文 `np-cnotice-stock.eastmoney.com`，精准提取「要约收购/现金选择权行权价格为 X 元/股」并严格排除收盘价、保证金与转债 `元/张` 面值），解决真实 A 股公告标题不含价格导致 `offer_price`/`spread_pct` 长期全 `None` 的盲区；② `_default_price_fetcher()` 改为优先查询低延迟腾讯行情 `qt.gtimg.cn` 并保留 `ak.stock_bid_ask_em` 回落，新增离线回归单测 `tests/test_event_arbitrage_enrichment.py`。
- [改进] 优化飞书 `/v6验证` 摘要可读性（`src/services/v6_lab_service.py`）：合成赛道 `D_50_50_双引擎(合成)` 零份数占位持仓不再渲染冗余 `×0` 后缀，卫星 A 硬事件摘要前 3 条改为按 `(code, keyword)` 去重以呈现更多不同标的事件，并补齐离线回归单测。
- [修复] 修复 `src/services/strategy_intake.py` 推进或降级策略状态时 `yaml.safe_dump` 抹除根 `strategies.yaml` 全部注释的缺陷：新增 `_replace_entry_status_in_text()` 与 `_save_registry_status()`，原子原地替换目标策略块的 `status` 值并通过 `yaml.safe_load` 自校验语义等价后再落盘（兼容保留全部头注释/分组注释/行尾注释，非标准 inline flow YAML 安全回落 `safe_dump`），同步补齐离线回归单测。
- [修复] 消除笔记本休眠唤醒集中补跑导致的计划任务并发抢跑缺陷：`scripts/morning_check.ps1`、`scripts/backup_close.ps1` 与 `scripts/run_deck_audit.ps1`（均保持纯 ASCII 与带重试 `Write-LogLine`）新增只读 `Wait-UpstreamTasks` 上游礼让等待——常规准点触发零额外等待，唤醒并发时自动礼让上游任务落盘（盘前检查等待 `DSA_Ledger_Backup`、收盘备份等待 `DSA_V6_CrossAsset_1430` 与 `DSA_Deck_Close`、盘后审计等待三者全部完成），根除半写库误检、收盘备份抓到昨日台账与审计抢跑伪 `FAIL`。
- [改进] 为 ETF 溢价买点监控接入腾讯实时 IOPV 数据源并加固 Satellite B 月初自动调仓信号导出：① `src/services/etf_premium_monitor.py` 改用腾讯实时行情 `qt.gtimg.cn`（同步拿到 `511380` 等场内 ETF 现价与实时 IOPV，缺 IOPV 时回退 `parts[77]`，状态文件改为原子落盘），彻底消除原东财接口不含 IOPV 与每周 90+ 次断连空转告警，并同步更新 `.env.example` 与离线单测；② `quant_research/scripts/export_satellite_b_signal.py` 为 `--live` 增量模式补齐 3 次 Tushare 退避重试、透传 `max_per_industry`/`min_ocf_to_ni`/`max_payout_ratio`/`exclude_symbols`、将 `top_candidates` 扩至前 20 名且从全量候选中按 `selected` 顺序构造 `selected_details`（避免单行业限额跳过前 10 同行业标的时漏掉选中明细）、输出改为 `.tmp` + `os.replace` 原子落盘，并新增回归测试。
- [修复] 修复每日 18:02 摘要与 `/对比 周报` 分页越界报错、按日调试日志无限堆积并加固 `DSA_V6_CrossAsset_1430` 调度包装：① `src/services/notification_digest_service.py` 与 `bot/commands/compare.py`（`/对比 周报`）将 `list_trade_events(..., page_size=200)` 修正为遵守 `PortfolioService._validate_paging` 上限的分页读取（`page_size=100`），根除每晚 18:02 `影子期指标行生成失败: ValueError('page_size must be in [1, 100]')` 与 `/对比 周报` 必然失败缺陷；② `src/logging_config.py` 新增 `_prune_old_dated_logs()`（默认保留 14 天，`retention_days=0` 可关闭），在 `setup_logging()` 初始化时自动清理超期的 `{prefix}_YYYYMMDD.log*` / `{prefix}_debug_YYYYMMDD.log*` 防止日志目录无限膨胀至 GB 级；③ `scripts/run_v6_1430.ps1` 增加 5MB 日志轮转、动态 `$py` 路径与带重试的纯 ASCII `Write-LogLine`，并同步收紧 `DSA_V6_CrossAsset_1430` 超时与唤醒策略。
- [修复] 补齐停用 `DSA_Offsite_Copy` 后的每日量化快照灾备缺口并接入收盘审计可观测性：① `scripts/backup_close.ps1`（17:25 `DSA_Ledger_CloseBackup`，纯 ASCII + 带重试 `Write-LogLine`）在完成 `backup_close.py --retention 3` 后自动调用 `scripts/backup_quant_snapshot.py --destination data\backups_close --retention 2`，恢复 `convertible_pit.parquet`、`feeds_snapshot_v6.pkl`、`dividend_pit_snapshot.pkl`、v6.0 实时信号与 4 份审计 JSON 的每日 SHA-256 滚动备份；② `scripts/backup_quant_snapshot.py` 增量纳入 `feeds_snapshot_v6_meta.json`（保留官复权来源凭证），`scripts/compare_deck_audit.py` 新增非阻断项 `量化快照备份` 校验 `QUANT_MANIFEST.txt` 新鲜度，同步更新 [disaster-recovery.md](disaster-recovery.md) 与离线单测。
- [修复] 加固 `BaostockFetcher` 防无限阻塞并收口 3 处跨项目 `convertible_pit.parquet` 直读漂移：① `data_provider/baostock_fetcher.py` 新增单连接会话互斥锁 `_BAOSTOCK_IO_LOCK` 与守护线程/局部 `socket` 硬超时（默认 20 秒），当 `baostock` 登录或查询卡死时快速抛出 `DataFetchError` 切换至下级数据源（新增离线单测 `tests/test_baostock_fetcher_timeout.py`）；② `src/services/cb_signal_bridge.py` 新增允许空目标期的元数据只读适配器 `load_cb_plan_meta()`，`decision_snapshot_service.py`、`strategies/e2_timing.py` 与 `scripts/morning_check.py` 统一优先消费 `current_plan.json` 契约并保留回落兜底，同步更新 `docs/agents/domain.md`。
- [修复] 修复今日 `17:30` `DSA_Deck_Audit` 实盘超时强杀（`267014`）与并发写日志丢 `exit=` 行两项运维缺陷：① `scripts/compare_deck_audit.py` 新增 `_fetch_baostock_close_rows()`（守护线程 + 局部 `socket.setdefaulttimeout` + 20 秒硬超时），防止 `baostock.login()` 在收盘高峰期无限阻塞直至 15 分钟强杀，超时后优雅降级 `WARN` 继续输出完整审计报告；② `scripts/compare_deck_task.ps1` 新增带重试的 `Write-LogLine()`（纯 ASCII）消除 `intraday`/`close` 重叠写 `compare_deck_task.log` 导致的伪 `LastResult=1` 与丢 `exit=` 行，并修复 `scripts/run_deck_audit.ps1` 结束行改用实时 `$endStamp`。
- [新功能] 为已晋级 `shadow` 的 `R1` 与 `R5-E`（及 `R4` 对照）补齐机构级深度体检、跨档风险收益前沿与实盘分档风险包络监测：① `quant_research/scripts/run_risk_spectrum_audit.py` 复用 `block_bootstrap_ci` 与 `regime_breakdown`，在 `risk_spectrum_audit_2019_2026.json` 与 `risk_spectrum_dossier.md` 增量产出 `tier_deep_audit`（2,000 次 3 月分块自助法 95% CI、熊/震荡/牛月状态拆解、3×滑点与 ¥13k/¥50k/¥200k 扩容压测，以及 `R1 → 50%R1+50%D → 25%R1+75%D → D → 70%D+30%R5-E → R5-E` 跨档位风险收益前沿）；② `src/services/v6_lab_service.py` 新增只读 `evaluate_r1_drift_status()`（实时监测 R1 50/25/25 权重偏离度及距 8% 再平衡阈值距离）与 `evaluate_tier_risk_monitors()`（按 R1 `-12%` / 核心 `-20%` / R5-E `-35%` / R4 对照 `-40%` 校准回撤包络，不改变原有核心 3 赛道熔断门禁），并同步透出至飞书 `/v6验证` 与 Web `/assistant/compare`；③ 同步更新 `docs/agents/domain.md` 与 Web/后端回归测试。
- [修复] 修复 14:25 编排脚本在无本地日历缓存的干净 CI 环境下默认参数绑定缺陷，并补齐 R4 激进对照信号兜底价与 Web 实验室同源展示：① `scripts/run_v6_daily_1430.py` 将 `_is_sse_trading_day_tushare(today, cache_path=None)` 改为函数内动态读取 `_TRADE_CAL_CACHE`，消除 `test_is_cn_trading_day_uses_real_calendar_and_2027_cache` 在干净 CI 环境静默退化工作日的隐患；② `quant_research/scripts/run_cross_asset_v6.py` 在 `r4_aggressive_signal` 增量输出 `selected_ref_prices` 与 `qdii_substitutions` 并统一 `active_cfg`，`scripts/v6_paper_tracker.py` 接入 R4 兜底参考价与 8 赛道文案同步，同步更新 `docs/agents/domain.md`（登记 6 份正式准入裁决与 R4 契约字段）；③ `src/services/v6_lab_service.py`、Web `apps/dsa-web/src/api/assistant.ts` 与 `SimulationComparePage.tsx` 同步透出 R4 激进对照实时信号与拦截统计。
- [修复] 彻底封堵 2027 年初 `exchange-calendars` 越界悬崖（全仓最后 4 处直调点）：① `src/core/trading_calendar.py` 新增 `get_cached_sse_last_session()`，并在 `get_effective_trading_date()` 与 `infer_market_phase()` 对 2027+ 越界 A 股日期零联网复用 `output/sse_trade_cal_cache.json`（保留 `xcals` 故障 fail-closed 语义，同时准确将 2027 元旦/春节/国庆识别为 `NON_TRADING` 并回溯至 `2026-12-31`）；② `scripts/compare_deck_runner.py` 与 `scripts/compare_deck_audit.py` 在 `xcals` 越界时优先命中本地 SSE 年度缓存并把 `_calendar_last_session()` 覆盖末端扩展至缓存最大交易日（`2027-12-31`，消除 23 天临期误告警）。
- [改进] 完成 R1 保守固收+ 与 R5-E 单票高息的正式 `strategy_intake_verdict_v1` 准入收口与双文档同步：① 扩展 `quant_research/scripts/build_v6_intake_verdicts.py` 消费 `risk_spectrum_audit_2019_2026.json` 签发 `conservative_all_weather_r1` 与 `high_dividend_momentum_9m_top1` 两份含 SHA-256 哈希的正式裁决报告（均锁死 `promotion_cap=shadow`），并经 `src/services/strategy_intake.py` 真实跑通 `registered → shadow` 状态推进写入根 `strategies.yaml`；② 同步更新 [strategy-catalog.md](strategy-catalog.md) 与 [HANDOFF.md](../../quant_research/HANDOFF.md) 记录完整 R0–R5 预注册实证结果与 R4 / R5-A~D 诚实证伪结论。
- [修复] 补齐科创/创业板 20% 涨跌幅 ETF 纸面撮合阈值、多风险档位规范展示顺序与 1280×800 横评表防裁切布局：① `scripts/v6_paper_tracker.py` 新增 `_limit_threshold_pct()` 区分 ST `4.8%`、科创/创业板 ETF（`588*`/`159915` 等）`19.8%` 与主板/常规 ETF `9.8%`，避免 `588000.SH`/`159915.SZ` 大涨 `10%–19%` 时被误判涨停拦截；② `src/services/v6_lab_service.py` 对前向赛道按 `R1 → R2 → R3 → R4 → R5 → R0` 风险阶梯固定排序，并在 `/v6验证` 摘要同步展示 R4 激进对照实时信号；③ `SimulationComparePage.tsx` 将 R0–R5 预注册横评表收拢为紧凑 8 列（合并档位徽标与 `Sh/DSR`），经 1280×800 真实浏览器复检消除右侧「裁决」列 53px 裁切（表格与容器同宽 `724px`，0 报错）。
- [新功能] 上线 R0–R5 多风险档位纸面对比实验室与 2019–2026 预注册横评证伪体系：① 为 `feeds_snapshot_v6.pkl` 补齐千元低门槛纯债 `511220.SH`（城投债 ETF，~¥1,036/手，`tushare_qfq`）并新增 `quant_research/scripts/build_r5_pit_supplement.py`、`quant_research/backtest/risk_spectrum.py`、`scripts/run_risk_spectrum_audit.py` 与 `tests/test_risk_spectrum.py`，同口径盲测 R1 / R4 / R5-A~E 共 11 组预注册策略（DSR `N=28`）：`R1_固收+迷你全天候`（`+8.56%` / `-8.63%` / Sh `1.43` / DSR `0.972`）与 `R5-E 主板真高股息9M 单票全仓 Top-1`（`+17.35%` / `-35.24%` / Sh `0.65` / Leave-Top3 `+6.09%`）通过预注册门禁，`R4_纯进攻高波ETF`（`+21.62%` / `-41.02%`）作为高弹性观察对照，无股息锚的 `R5-A~D` 8 组全部诚实证伪淘汰；② 在 `docs/agents/domain.md` 登记 `cross_asset_v6_latest_signal.json` 增量字段 `r4_aggressive_signal` 与 `risk_spectrum_audit_2019_2026.json` 契约，并在 `run_cross_asset_v6.py`、`run_v6_daily_1430.py`、`v6_paper_tracker.py` 与 `backup_quant_snapshot.py` 贯通 `R1_保守固收+_债红金`、`R4_激进进攻ETF(对照)` 与 `R5_激进高息单吊_Top1` 三条新纸面赛道（晋级熔断门禁仍严守核心 3 赛道不被激进对照线误触发）；③ 在 `src/services/v6_lab_service.py`、`/v6验证` 与 Web `/assistant/compare` 同步上线风险档位徽标、9 曲线走势图与「多风险档位 8 年预注册横评与证伪结论」看板。
- [修复] 修复全量离线单测检出的 3 项 CI 契约回归与 2 项备份日志脚本缺陷：① 将 `GET /api/v1/assistant/v6-lab` 同步登记至静态 OpenAPI 契约 `docs/architecture/api_spec.json` 并修正端点过时文案；② 修正 `src/core/trading_calendar.py` 中 `is_market_open()` 异常兜底分支的裸 `return True` 为 `return check_date.weekday() < 5` 以满足 `test_fail_open_contract.py` AST 门禁；③ 恢复 [strategy-catalog.md](strategy-catalog.md) 中 `strategy_autostop` 行的「无管线调用点」准确标注以与独立 `evaluate_v6_forward_gate()` 区分；④ 修复 `scripts/backup_ledger.ps1` 缺失 UTF-8 输出编码导致 `backup_task.log` 中文乱码的问题，并在 `backup_ledger.ps1` 与 `backup_close.ps1` 结束行改为实时 `$endStamp` 记录真实备份耗时。
- [chore] 收紧单机滚动备份保留期并停用同盘重复副本以释放硬盘空间：① `scripts/backup_ledger.ps1`（08:30 晨间备份）由 14 天收紧为保留最近 `1` 份，`scripts/backup_close.ps1`（17:25 收盘完整备份）由 14 天收紧为保留最近 `3` 份；② 停用同块物理硬盘分区的 `DSA_Offsite_Copy` 计划任务并清理 `C:\DSA-Backup` 重复副本，在保持 `morning_check.py` 与 `compare_deck_audit.py` 全绿前提下释放约 5.4 GB 磁盘空间。
- [修复] 补齐 2027 全局交易日历悬崖兜底、14:25 盘中急跌拒追与前向纸面涨跌停/停牌撮合拦截：① `src/core/trading_calendar.py` 新增只读零联网 `lookup_cached_sse_trading_day()` 并已预置 2026–2027 上交所官方交易日历缓存至 `output/sse_trade_cal_cache.json`（全仓 A 股入口零联网精准识别 2027 元旦/春节/国庆休市）；② `quant_research/scripts/run_cross_asset_v6.py` 在 14:25 实盘信号生成时基于 `live_prices` 新增 `-4%` 盘中急跌实时拒追/离场护栏（`blocked_intraday_crash`），并同步透出至飞书行动卡 `render_v6_action_card.py`、`/v6验证`（`v6_lab_service.py`）与 Web 实验室 `SimulationComparePage.tsx`；③ `scripts/v6_paper_tracker.py` 新增 `fetch_quote_snapshots_tencent()` 解析腾讯昨收与成交量，在前向撮合中真实拦截涨停买入、跌停卖出与停牌标的，并同步修正五/六赛道文案与 [REFACTOR-PLAN-STRATEGY-CENTRIC.md](REFACTOR-PLAN-STRATEGY-CENTRIC.md)；另完成 2019–2026 防守底仓 A/B 实测（B1 跨资产 9 池 8 年仅 78 天全空仓、均次 ~6 天，切入 `511260`/`511360`/`511880` 扣费滑点后 CAGR 略低于空仓现金 `-0.28% ~ -0.69%`，诚实维持空仓现金 + 节前逆回购方案）。
- [新功能] 上线 v6.0 前向晋级与风控熔断门禁（`evaluate_v6_forward_gate`）：① `src/services/v6_lab_service.py` 基于前向纸面台账确定性输出 `OBSERVING`（未满 60 日静默观察）/ `KILL_ALERT`（任一主赛道回撤触及 `-20%` 或满 60 日跑输红利低波 `>10pp`）/ `READY_FOR_REVIEW`（满 60 日跑赢基准且回撤安全可人工评审 `shadow → active`），同步接入 `/api/v1/assistant/v6-lab`、飞书 `/v6验证` 与 Web `/assistant/compare` 进度条横幅；② `scripts/run_v6_daily_1430.py` 在 `--paper-ledger` 模式记账后自动评估门禁，日常保持绝对静默，仅在触及熔断或首次达成 60 日里程碑时经 `strategy_autostop` 路由推送单次去重提醒。
- [改进] 补全 v6.0 策略验证实验室（`/assistant/compare`）前向净值曲线、虚拟成交流水与互补/跨周期/资金规模可视化：① `src/services/v6_lab_service.py` 在 `paper_tracking` 增量暴露含合成双引擎的逐日收益序列 `marks_series` 与倒序虚拟成交/分红流水 `recent_trades`；② `apps/dsa-web/src/api/assistant.ts` 与 `SimulationComparePage.tsx` 接入 Recharts 6 赛道累计收益走势图（累计 ≥2 交易日自动绘制）、可展开的虚拟成交/分红明细表，以及「牛/震荡/熊月互补矩阵 + 2019–2022/2023–2026 上下半场稳定性 + ¥1.3万/¥5万/¥20万 资金规模与费率磨损」全维度对比卡片。
- [改进] 加固 v6.0 灾备校验、盘前巡检与跨项目 E2 契约解耦：① `quant_research/scripts/run_paper_tracking.py` 在 `current_plan.json`（`cb_current_plan_v2`）原子落盘并同源发布 `e2_percentile` / `e2_as_of` / `cross_section_bonds`，`src/services/strategies/e2_timing.py` 改为优先经 `cb_signal_bridge` 读取（旧快照回落 PIT parquet），`bot/commands/health.py` 移除冗余的跨项目 parquet 存在性直查；② `scripts/backup_ledger.py` 新增 `_verify_v6_ledger()` 完整性校验与 `MANIFEST.txt` SHA-256 登记，并纳入 `event_arbitrage_state.json` 与 `sse_trade_cal_cache.json` 备份；`scripts/backup_quant_snapshot.py` 将 `dividend_pit_snapshot.pkl` 与 v6.0 信号/审计 JSON 纳入第二存储 SHA-256 副本；③ `scripts/morning_check.py` 修正退役槽后的动态活跃槽分母并新增 `v6 paper ledger` 盘前巡检；④ 修正 `docs/project-handoff.md` 唯一未解析文档引用（`check_docs.py --refs` 达成 `unresolved=0`）并同步 `docs/agents/domain.md`。
- [修复] 修复事件套利监控（卫星 A）状态文件无限增长缺陷并统一接入 v6.0 策略验证实验室：① `src/services/event_arbitrage_monitor.py` 修复 `_save_state()` 将 `YYYYMMDD` 与 `YYYY-MM-DD` 字典序误比导致 7 日清理永不生效的隐蔽缺陷，改用统一 8 位日期口径与 `.tmp` + `os.replace` 原子落盘；新增 `is_main_board_stock()` 主板权限标注（提醒 `688*/30*/北交所` 无权限）、扩展行权/收购/现金选择权价格提取正则，并向后兼容地持久化 14 日结构化 `recent_events`；② `src/services/v6_lab_service.py`、`apps/dsa-web/src/api/assistant.ts` 与 `SimulationComparePage.tsx` 同步暴露并展示「卫星 A 硬事件雷达」（Web `/assistant/compare` 与飞书 `/v6验证` 共源）；③ 根 `strategies.yaml` 与 `docs/strategy-catalog.md` 登记 `event_arbitrage_satellite_a`（`status: shadow`）并清理过时 `strategy_intake` 描述。
- [修复] 修复 v6.0 纸面验证两项隐蔽 P0 缺陷并上线真实 ¥13,000 单账户分仓赛道：① `scripts/run_v6_daily_1430.py` 将报错退化的 `is_trading_day` 修正为 `is_market_open("cn", today)` 并增加 2027+ 越界年份 Tushare `trade_cal` 年度本地缓存兜底，彻底杜绝法定节假日误记账；② `scripts/v6_paper_tracker.py` 补齐场内 ETF `pro.fund_div`（`div_cash` 免税现金分红）自动入账，消除基准 `510300.SH` 等分红漏记偏差，并新增独立真实前向赛道 `E_真13k双仓_B1+C低价`（¥6.5k B1 + ¥6.5k C9M Top2 ≤28元，各自独立复利）。
- [文档] 重写根 [AGENTS.md](../../AGENTS.md) 并同步 `.github/copilot-instructions.md`、`.github/instructions/*.instructions.md` 与 `docs/project-handoff.md` 至 `2026-12-05` v6.0 终态：补齐双项目硬隔离、`quant_research` 模块速览、v6.0 实证与 `promotion_cap=shadow` 纪律、`check_ps1_encoding.py` / `--changelog-coverage` 阻断门禁、Electron `base: './'` 与 `skipCamelCase` 同源约束，消除全部过时待办与 2026-12-03/04 漂移描述。
- [新功能] 打通 v6.0 `strategy_intake_verdict_v1` 正式跨项目准入裁决桥与机器注册表收口：① 新增 `quant_research/scripts/build_v6_intake_verdicts.py` 生成 4 份带 SHA-256 完整性哈希的裁决报告至 `quant_research/output/strategy_intake/`（B1 `etf_cross_asset_r2_momentum` 与 C3 `high_dividend_momentum_9m` 签发 `promote` + `promotion_cap=shadow` 机器锁死影子前向阶段；旧 `etf_momentum` 与 `cb_ytm_floor` 签发 `reject`）；② 根 `strategies.yaml` 登记双引擎 `shadow` 与两项 `rejected` 状态，并在 `src/services/strategy_intake.py` 增加已达 `promotion_cap` 与已 `rejected` 的幂等保护（防止日后每日管线重复改写注册表或报伪过期）；③ 同步更新 `docs/strategy-catalog.md` 与 `docs/agents/domain.md` 至 2026-12-05 实证真值。
- [改进] 加固周一盘中自动运行韧性与真实 ¥13,000 单账户分仓验证：① `quant_research/scripts/build_cross_asset_snapshot.py` 改为 `.tmp` + `os.replace` 原子落盘并增加 Tushare 重试与 `cached_qfq` 缓存保护（瞬时限流时保留现有复权快照，杜绝静默降级至未复权新浪源产生伪拆分跳变）；② `daily_stock_analysis/scripts/compare_deck_audit.py` 在「净值停滞」与「note 过期」审计中自动跳过 `_control.retired_slots` 退役槽位以消除伪告警；③ `quant_research/scripts/run_v6_stress_audit.py` 新增真实 ¥13,000 单账户整手分仓实测（`¥6.5k B1 + ¥6.5k C9M Top2(≤28元)` 无假想免佣再平衡仍达 CAGR `+28.08%` / MDD `-11.81%` / Sharpe `+1.40` / 8/8 正年）。
- [新功能] 为 B1 跨资产 ETF 轮动新增「跨境高溢价自动替补链 (`QDII_SUBSTITUTE_CHAINS`)」：当核心池 `513100.SH` 触发实时 IOPV 溢价 `> 5%` 拦闸时，`cross_asset_etf.resolve_active_pool_with_substitutes()` 按经济相关性顺序自动检测 `159941.SZ` → `513500.SH` → `513520.SH`（日经 225），启用首个未超溢价阈值的可用跨境标的并保持核心池零历史过拟合；同步扩展 `run_v6_daily_1430.py` 腾讯盘中批量行情、行动卡 `render_v6_action_card.py`、Web 实验室 `SimulationComparePage.tsx` 与零前视 Walk-Forward / 压测审计。
- [修复] 修复 Web 端嵌套 SPA 路由白屏、`assistant` 接口 camelCase 误转空表、回测开盘涨跌停前视与纸面台账月度漏调仓，并补齐对抗式证伪压测实验室：① `api/app.py` 在 `serve_spa` 中为 Vite `base: './'` 生成的嵌套相对资源路径（如 `/assistant/assets/*.js`）委派至 `serve_asset`（同步令 `_check_frontend_assets_consistency` 识别 `./assets/`），彻底解决直访 `/assistant/compare` 等嵌套路由因返回 `text/html` 导致严格 MIME 校验白屏的缺陷且完整保留 Electron `file://` 兼容；② `apps/dsa-web/src/api/index.ts` 与 `src/api/assistant.ts` 新增 `skipCamelCase` 豁免项，修复 `camelcaseKeys` 全局拦截器把 `/api/v1/assistant/*` 的 snake_case 字段及中文策略名/股票代码字典键破坏导致 `SimulationComparePage` 与 `AssistantHealthPage` 显示空值/`undefined%` 的缺陷，并在 `EditorialShell.tsx` 侧边栏交易分组接入 `/assistant/compare`（`模拟对比`）入口；③ `quant_research/quant_research/backtest/high_dividend_momentum.py` 将涨跌停撮合闸由 15:00 收盘 `pct_chg` 修正为 09:30 无前视开盘涨跌幅 `(open * adj) / prev_adj_close - 1` 并新增 `exclude_symbols`；④ 新增 `quant_research/scripts/run_v6_stress_audit.py`（B1 延迟收盘/3×滑点/剔除纳指或黄金、C3 Leave-Top-3/5-Out、2019–22 vs 2023–26 上下半场、¥13k–¥200k 资金扩展 14 项压测），经 `docs/agents/domain.md` 登记并接入 `v6_lab_service.py` 与 Web 实验室展示；⑤ `scripts/v6_paper_tracker.py` 修复除息税按交易日误代自然日及首日行情缺失永久跳过当月调仓两处缺陷。
- [改进] 为 Satellite B（主板真高股息+动量）新增单行业持仓上限 `max_per_industry=1`（防止同持双煤/双银行单一行业黑天鹅），在 6M/9M × Top-2/3 全部 4/4 组配置上全面改善收益与回撤：刷新 PIT 快照 `industry` 字段后，全样本 `C3(9M Top2)` CAGR 升至 `+30.09%`、最大回撤从 `-21.20%` 压降至 `-15.44%`、DSR 升至 `0.927`，`50% B1 + 50% C3` 组合回撤压至个位数 `-9.15%`（Sharpe `+1.46`, DSR `0.995`）；严格样本外 WF OOS `D_50_50` 升至 CAGR `+31.98%` / Sharpe `+1.46` / `P(>512890)=98.9%`。同步在 `build_dividend_pit_snapshot.py`、`export_satellite_b_signal.py`、`v6_lab_service.py`、`SimulationComparePage.tsx` 与 `api/assistant.ts` 贯通行业标签展示与动态赛道计数。
- [改进] 补齐 v6.0 合成双引擎前向跟踪与底层工程除债：① `src/services/v6_lab_service.py` 自动由 B1 与 C 逐日纸面净值合成第 5 条前向赛道 `D_50_50_双引擎(合成)`，在 `/v6验证`、`/api/v1/assistant/v6-lab` 与 Web 实验室同步可见；② `scripts/compare_deck_audit.py` 纳入 `v6_paper_ledger.json` 新鲜度观测；③ 修复 `backup_offsite_task.ps1`、`compare_deck_task.ps1`、`precompute_deck.ps1`、`refresh_pit.ps1` 4 处写死的 `D:\daily_stock_analysis\` 路径（改为 `$PSScriptRoot` 动态解析）；④ 修复 `quant_research/scripts/double_low_verdict.py` 中 `price_df`/`premium_df` 缺失 `DatetimeIndex` 导致子因子 IC 空数组的缺陷，并补齐 FastAPI `TestClient` 与分块自助法单测。
- [新功能] 完成 v6.0 严格样本外 Walk-Forward / 分块自助法（Block Bootstrap 95% CI）统计审计与 Web 验证实验室可视化：① 新增 `quant_research/scripts/run_v6_walk_forward_audit.py`，在 2020–2026 扩展窗样本外与 2,000 次 3 月分块自助法下验证 B1（WF OOS CAGR `+25.53%`, `P(>512890)=92.9%`）、C（WF OOS CAGR `+28.14%`, `P(>512890)=95.6%`）及 50/50 样本外双引擎组合（CAGR `+28.77%`, MDD `-12.07%`, Sharpe `+1.36`, 95% CI `[+13.73%, +47.92%]`, `P(>512890)=97.9%`），并按沪深 300 涨跌拆解牛/震荡/熊月互补机制；② `scripts/v6_paper_tracker.py` 新增 Tushare 除息日自动现金分红识别与差别化红利税入账；③ `apps/dsa-web/src/pages/SimulationComparePage.tsx` 与 `src/api/assistant.ts` 接入 `GET /api/v1/assistant/v6-lab`，可视化展示四赛道纸面验证台账、双引擎实时信号/高溢价拦截、样本外 OOS 卡片与六方向 DSR 对比表。
- [改进] 底层架构打磨与验证工作台一体化：① `quant_research/scripts/export_satellite_b_signal.py` 新增 `--live` 轻量增量模式（约 3 秒直连 Tushare 拉取当月与 9M 前双截面，替代重跑 8 年全量快照），`run_v6_daily_1430.py --paper-ledger` 改为仅在跨月首日自动增量刷新；② `scripts/v6_paper_tracker.py` 补齐 `apply_cash_dividend()` 差别化红利税入账能力；③ 新增统一只读服务 `src/services/v6_lab_service.py`，同步暴露 FastAPI 接口 `GET /api/v1/assistant/v6-lab` 与飞书 Bot 命令 `/v6验证`（`bot/commands/v6_lab.py`）；④ 修复 `src/services/simulation_ledger.py` 读取仓库根 `mandate.yaml` 路径错一层（`parents[2]→parents[3]`）的静默缺陷；⑤ 移除 10 个零生产导入的镜像假测试文件，替换为真实生产导入回归测试 `tests/test_numeric_finite_guards_real.py`，并清理 `docs/bot/` 下 9 张零引用孤儿图片。
- [新功能] 建立 v6.0 零实仓「四赛道前向纸面验证台账」与六方向同口径 DSR 决策实验室：① `quant_research/quant_research/backtest/cross_asset_etf.py` 新增波动率风险调整动量 `vol_adjust=True`（`Score / max(ann_vol, 0.15) * 0.20`，9/9 参数邻域全面优于原始斜率）；② `quant_research/quant_research/backtest/high_dividend_momentum.py` 新增日成交额流动性硬闸（默认 `≥5000万`）与 A 股个人差别化红利个税（20%/10%/0%），并通过 `quant_research/scripts/export_satellite_b_signal.py` 发布月度前向契约 `satellite_b_v6_latest_signal.json`（已登记于 `docs/agents/domain.md`）；③ 新增 `daily_stock_analysis/scripts/v6_paper_tracker.py` 并接入 `run_v6_daily_1430.py --paper-ledger`、`run_v6_1430.ps1` 与 `backup_ledger.py`，每日静默同口径跟踪 `B1_跨资产ETF_VolAdj`、`C_主板真高股息9M_Top2`、`BENCH_红利低波512890`、`BENCH_沪深300_510300` 四条 ¥13,000 虚拟验证赛道；④ `quant_research/scripts/compare_all_directions.py` 输出含 DSR 多重检验校正的六大方向决策简报 `strategy_direction_dossier.md`。
- [修复] 修复 v6.0 实盘链路两项高危实测缺陷并完善跨方向策略验证实验室：① `scripts/render_v6_action_card.py`、`scripts/run_v6_daily_1430.py` 与 `scripts/run_v6_1430.ps1` 修复 Windows 任务计划程序 GBK 控制台打印 Emoji 导致 `UnicodeEncodeError` 退出码 1 的故障，并默认切换为静默前向验证模式（不发送实盘催单飞书）；② `quant_research/scripts/build_cross_asset_snapshot.py` 升级为优先使用 Tushare `fund_daily` + `fund_adj` 官方复权因子（彻底消除 `512890`/`513100`/`512480` 等历史份额拆分伪 `-50%~-80%` 跳变，保留 Sina 兜底）；③ 新增 `quant_research/quant_research/backtest/high_dividend_momentum.py`、`scripts/build_dividend_pit_snapshot.py`、`scripts/run_satellite_b_dividend.py` 与 `scripts/compare_all_directions.py`，在统一 2019–2026 口径（¥13,000 + 华泰最低 ¥5 + 印花税 + 差别化红利税）下横向验证被动基准、跨资产 ETF 轮动、主板真高股息+动量与零相关双引擎组合。
- [改进] 精简多策略对比盘（18 槽 → 6 个活跃槽）：在 `scripts/compare_deck_runner.py` 新增 `_control.retired_slots` 退役跳过机制并在 `scripts/compare_deck_audit.py` 接入 `DSA_V6_CrossAsset_1430` 审计、按退役状态跳过 `DSA_Deck_Precompute`；退役 12 个零成交死锁或 ¥1.3 万不免五磨损/10 分钟冷启动超时槽（`B/F/F2/G/H/I/J/K/L/N/O/Y`），保留 6 个核心对照槽（`A_动量`/`C_沪深300持有`/`D_红利低波持有`/`E_可转债双低`/`M_筹码集中度`/`X_事件套利`），并停用仅供 `H_MWU_CB` 使用的 `DSA_Deck_Precompute` 计划任务。
- [改进] 为 v6.0 14:30 实盘链路接入腾讯盘中实时行情与 IOPV 溢价率自动拦闸，并解耦 `paper_tracking` 运营心跳对 DSR 试验数的污染：① `scripts/run_v6_daily_1430.py` 通过 `qt.gtimg.cn` 一次抓取 9 只核心 ETF 的盘中现价、实时 IOPV 与实时溢价率写入 `v6_live_portfolio.json`，`cross_asset_etf.score_universe` 对所有提供实时溢价率的标的（含 QDII 与商品 ETF）自动拦截溢价 `> 5%` 标的并切至顺位下一名，`render_v6_action_card.py` 明确展示拦截列表与盘中 IOPV/溢价率；② `quant_research/core/experiments.py` 新增 `status="operational"` 并将 `run_paper_tracking.py` 的常规计划导出/季度回放心跳标记为 `operational`，清理 `runs/index.jsonl` 中 95 条历史心跳后真实研究试验数 `N` 从 `111` 恢复为 `16`。
- [新功能] 落地 v6.0 跨资产集中动量 ETF 轮动引擎与 14:30 飞书行动卡/华泰涨乐条件单链路：新增 `quant_research/quant_research/backtest/cross_asset_etf.py`、`quant_research/scripts/build_cross_asset_snapshot.py`、`quant_research/scripts/run_cross_asset_v6.py` 与 `daily_stock_analysis/scripts/render_v6_action_card.py`（通过文件契约 `quant_research/output/cross_asset_v6_latest_signal.json` 通信并登记于 `docs/agents/domain.md`）；在 ¥15,000 + 华泰最低 ¥5 佣金 + 次日开盘 + `0.2%` 往返滑点下完成 2019–2026 8 年消融与 24 组参数邻域压测（24/24 正收益，跨资产 9 池 `lb=25, Top-1, buf=0.15~0.25` 年化 `+24.37%~+26.10%` / 回撤 `-25.5%` / 夏普 `+0.97~+1.03`）。
- [修复] 修复 4 项跨项目高危缺陷：① `src/services/rule_confirmation_service.py` 路径错一层（`parents[1]→parents[2]`）导致 68 天未读 `data/rule_confirmations.jsonl` 并补真实路径回归单测；② `scripts/backup_ledger.py` 补齐 `mandate.yaml`、`rule_confirmations.jsonl`、`feishu_dispatch.jsonl` 与 `output/simulation_ledger/` 备份；③ `quant_research/scripts/rebuild_true_ytm.py` 修复 100 倍票息错误、末期票息重复计入、零息 `ytm_proxy` 自我比较与 5 日抽样前瞻窗错位；④ `quant_research/scripts/e3_revision_events.py` 修复未来强赎前视截断偏差（改为 `ann_date <= event_date`，有效事件 328→998）及 `track_etf_momentum_signals.py` 默认写死旧快照 `v4.pkl` 问题。
- [文档] 确立新版 [文档编写规范](DOCUMENTATION-STANDARD.md) 与 [策略中心重构计划 v6.0](REFACTOR-PLAN-STRATEGY-CENTRIC.md)（1–2 万华泰不免五「集中接管路线」），并完成全仓文档规范化与旧内容直接更正：明确 L1 本地真源 / L2 上游参考 / L3 冻结归档三层定位、标准化元数据四要素与四套写作模板、正式停止私有分叉的假双语同步税；修复全仓 15 处机械截断头注与双修订日期冲突，修正 `INDEX.md` 表格坏行、`AGENTS.md` CI 覆盖表、`docs/agents/domain.md` 跨项目耦合清单、`bot-command.md` 漏记命令、`alerts.md`/`full-guide.md`/`decision-signals.md` Market Light 市场枚举、`DEPLOY.md`/`zeabur-deployment.md`/`CONTRIBUTING.md`/`README.md` 路径与单渠道矛盾；直接重写并清理 `REFACTOR-PLAN-STRATEGY-CENTRIC.md`、`project-handoff.md`、`strategy-catalog.md`、`quant_research/HANDOFF.md` 及相关运维文档中的过时结论，基于 2025–2026 知乎/集思录调研与本地 8 年华泰最低 5 元佣金实测，确立以「跨资产集中动量 ETF 轮动（Top-1/Top-2，$R^2$ 斜率）+ 14:30 行动卡 + 华泰涨乐智能条件单」为核心的三波落地路线。
- [文档] 交接文档从「数值加固交接」扩写为[项目交接](project-handoff.md)（更名，原 `project-handoff.md`）：新增第 2 节**项目情况**（两项目边界、三份文件契约、v5.0 核心判断「建设已超前于使用」及 2026-09-07 零执行证据）与第 3 节**策略测试计划现状**（四份计划真源 `REFACTOR-PLAN-STRATEGY-CENTRIC` / `strategy-compare-deck` / `strategy-catalog` / `quant_research/HANDOFF`、18 槽前向纸面跟踪、三道闸、策略状态机与风险五层、已否决清单、`current_plan.json` 实测取值）。原文的验证状态、13 种缺陷形态、自伤记录、复核路径、后续计划建议整体保留并降为第 4 至 7 节。同步更新 `docs/INDEX.md` 两处描述。
- [文档] 新增[项目交接](project-handoff.md)：把 2026-11-28 至 12-03 这一轮「`nan`/`inf` 静默进入业务逻辑」的加固工作整理成可审核输入，含验证状态、覆盖面矩阵、**13 种缺陷形态分类**（无守卫 / 半守卫 / 守卫测错属性 / 夹紧不是守卫 / 优雅降级掩盖 / 静默挂死 / 部分加固 / 排序键污染 / 研究结论污染 / 上游修了下游没修 / 代码拷贝漂移 / 成对函数不一致 / fail-open 静默关闭）、待审核者判断的事项、建议的独立复核路径与后续计划建议。已注册到 `docs/INDEX.md` 的场景表与全量注册表。
- [修复] 数据访问层把 API 查询参数与持仓数值裸转：六个 repository 的分页/窗口参数（`limit` / `page` / `page_size` / `offset` / `days`）共 10 处 `max(N, min(int(x), M))` 写法，实测 **`inf` 抛 `OverflowError`、`nan` 与 `"abc"` 抛 `ValueError`、`None` 抛 `TypeError`**——这些是列表端点的查询参数，一个 `?limit=inf` 就足以让接口 500。`portfolio_repo` 另有 6 处 `float(item["quantity"])` 等持仓字段直写数据库：非有限值不会失败，**而是落进 positions 表，随后所有基于持仓的计算（市值、集中度、盈亏）都被污染**。全部改为经守卫回落文档默认值。
- [修复] 筛选排序器在构造提示词阶段就崩溃：`screening/ranker.py` 的 `max_chars` / `budget` / `max_tokens` 三个外部参数共 10 处裸 `int()`，实测 `inf` 抛 `OverflowError`、`nan` 与 `"abc"` 抛 `ValueError`。**这些都发生在 `_build_bounded_ranking_prompt` 与 `_call_llm` 的网络调用之前**——一个坏预算不是让排序降级，而是让提示词根本构造不出来，筛选产出为空。十处统一经 `_safe_int` 回落 `0`，而 `0` 正是周边 `max(..., 0)` 夹紧既有的「没有空间、裁掉这段」语义。
- [修复] pandas 的 `NaN` 经 `float()` 静默变成 `result.current_price = nan`：`stock_analyzer` 用 `float(latest["close"])` / `float(latest["MA5"])` 等 5 处读取最新 K 线，`float(np.nan)` 返回 `nan` 而不抛异常。**一旦 `current_price` 是 `nan`，下游 `p > 0` 与 `p < 0` 同时为 `False`**——所有依赖价格正负的判断（趋势、乖离、止损位）都静默回答「既非涨也非跌」，而周边代码把这读作一个中性观察而非缺失输入。该文件已有一处 `rsi.fillna(50)`，说明作者知道这些列可能是 NaN，只是 close/MA 这块没覆盖。6 处（含 `volume_ratio_5d`）改为经 `_finite_or_none` 返回 `None`。
- [修复] 三处把非有限值一路传到用户面前：① `scheduler.register_background_task` 的 `int(interval_seconds)` 无守卫，`inf` 抛 `OverflowError`、`nan`/`"abc"` 抛 `ValueError`，**后台任务注册整体失败**；② `notification_noise.evaluate_notification_noise` 用 `int(getattr(config, ...))` 读两个配置，同样三种输入都会抛——**而该函数是 fail-open 设计，异常被外层捕获后变成 `should_send=True`，等于噪音过滤把自己关掉了而不报告任何问题**；③ `share_image` 把数值直接格式化进报告图片，`f"{float('inf'):.2f}"` 产出字面量 `inf`，**一个坏数字作为文字出现在用户阅读的 PNG 里**。三处改为要求有限值并回落文档默认。
- [修复] 非有限指数涨跌幅把市场评分打到满分：`market_analyzer` 的市场评分里，breadth 与 limit 两个维度已用 `_finite_count` + 显式可用性标志加固过，唯独 index 维度还是 `[idx.change_pct for ... if idx.change_pct is not None]`。实测 `change_pct=inf` 时 `avg_change=inf`、`min(100, 50+inf*12)` 得 **100**；`nan` 同样得 **100**（`nan < 100` 为 `False`，`min` 返回第一个参数）。一个脏数据把指数维度打成满分，而总分是加权混合（index 占 0.35），**足以把整体市场读数推向「强势 / risk-on」**。改为要求有限值，过滤后为空则走既有的「指数不可用」路径。
- [修复] 三个清理方法在非法保留期上崩溃：`storage.py` 的 `purge_expired_llm_usage` / `purge_expired_decision_signals` / `purge_expired_analysis_history` 都是同一段 `if int(retention_days) <= 0: return 0` + `timedelta(days=int(retention_days))`。实测 `inf` 抛 `OverflowError`、`nan` 与 `"abc"` 抛 `ValueError`，**三种输入都逃出「<=0 表示不清理」的既有契约、让清理任务整体失败**——一个坏值应该落进同一个分支，而不是中止清理。同文件另修两处 `max(N, min(int(limit), M))`：`int()` 在夹紧之前就抛了，坏 limit 让整个列表请求失败而非回落分页大小。五处改为 try 内转换 + 回落文档默认值。
- [修复] `parse_env_float` 的区间夹紧挡不住非有限值，且行为取决于调用方给了哪个边界：实测 `minimum=1, maximum=100` 时 `inf` 被 maximum 分支挡成 `100.0`、`-inf` 被 minimum 分支挡成 `1.0`（**都是巧合**），而 **`nan` 两个分支都绕过（`nan < min` 与 `nan > max` 同为 `False`），原样返回**；只给 `minimum` 时 `inf` 与 `nan` 都原样通过。与之成对的 `parse_env_int` 对同样输入返回默认值——因为 `int("inf")` 会抛异常触发回落。两个函数文档上是一对、回落语义相同，因此 `int()` 拒绝的值不应作为 float 存活。改为在夹紧前要求有限。
- [修复] 非有限 uptime 让坏搜索实例排到健康实例之前：`search_service._extract_public_instances` 的排序键是 `(-uptime, latency, url)`，而唯一过滤是 `float(uptime) <= 0`。实测 **`uptime=inf` 的 `-inf` 排最前、`nan` 的比较全为 `False` 让位置依赖输入顺序**，两者都排在一个报告 95% 的健康实例之前；随后列表被截断到 `PUBLIC_INSTANCES_POOL_LIMIT`，于是脏数据**不只排序怪异，而是占掉了健康实例需要的槽位，搜索流量会发往它**。同文件另修两处：`_search_latency_seconds` 接受非有限 mean/median 作为第二排序键；`wait_seconds = max(0.01, float(timeout_seconds))` 在 `inf` 上仍是 `inf`（`time.sleep(inf)` 挂死）。注：`_search_latency_seconds` 对缺失数据返回 `float("inf")` 是**有意设计**（升序排序键让无测量值的实例排最后），该行为保留。
- [chore] 清理三处未使用的 `typing.Any` 导入（`api/middlewares/body_limit.py`、`src/feishu_doc.py`、`src/services/daily_pipeline_service.py`）。这三处是历史遗留，`Any` 只出现在导入行。清理后全仓库 `F821`（未定义名字）与 `typing.Any` 未使用均为 0。
- [修复] `inf` 作为 agent 超时等于「永不结束」：`codex_agent_backend.run` 用 `if timeout <= 0` 校验墙钟预算——**`inf <= 0` 为 `False`，`deadline = now + inf`，`remaining_timeout()` 永不抛错**；`nan` 让 deadline 变 `nan`，每次 `remaining <= 0` 同样为 `False`。该类的整个存在理由就是「每次运行都会结束」（docstring 明写需要正的总体时限），这一行把那个保证关掉了。配套的 `codex_app_server_transport` 的 `max(1, int(timeout * 1000))` 则在 `inf` 上抛 `OverflowError`、`nan` 上抛 `ValueError`，命令根本没机会执行。两处改为要求有限值。
- [修复] 意见分歧度的置信度归一化把 `inf`/`nan` 变成 `1.0`（最高置信度）：`disagreement._safe_confidence` 的 `max(0.0, min(1.0, value))` 挡不住非有限值——`min(1.0, inf)` 得 `1.0`，**`min(1.0, nan)` 也得 `1.0`（因为 `nan < 1.0` 为 `False`，`min` 返回第一个参数）**。于是这个「把值夹进 0~1」的夹紧操作，恰好把读不出的置信度转换成最有说服力的那个值；`-inf` 落到 `0.0` 纯属巧合。这是代码库里第三处 `min`/`max` 夹紧把非有限值洗成看似合理值的地方（前两处：`decision_agent` 的分数夹紧、超时夹紧）。改为在夹紧之前先要求有限。
- [修复] 四个 agent 用裸 `float()` 解析 LLM 返回的置信度：`intel` / `risk` / `technical` / `decision` 的 `float(parsed.get("confidence"/"risk_score"))` 全部放行 `inf`/`nan`。**`decision_agent` 最隐蔽**：`min(1.0, inf / 100)` 不产生 `inf` 而是恰好产生 **`1.0`**——一个脏数据以「最高置信度」的姿态到达下游，读起来是一条强烈建议而不是一个坏输入。这些置信度被当作权重使用，一个 `inf` 让加权和变成 `inf`、一个 `nan` 让它变成 `nan`、一个虚假的 `1.0` 则在混合中悄悄压过每一条诚实意见。五处（含 `key_levels` 字典推导）统一经 `_finite_confidence` 回落既有默认值。
- [修复] 告警触发的取值入口放行 `inf`/`nan`，导致两个方向的错：`events._read_quote_float` 是事件监控与 `alert_service` 两条告警链路的取值函数，末尾裸 `float()`。实测 `inf` 原样返回后 **`inf >= threshold` 恒 `True`——每次轮询都误触发**；`nan` 原样返回后 **`nan >= threshold` 恒 `False`——告警永不触发**。同一个缺失检查，两种相反后果，且都不可见：一直告警看起来像阈值太敏感，从不告警看起来像行情平静。价格检查同样中招（`inf <= 0` 为 `False`，无穷价格通过合理性检查后无条件满足 `current_price >= rule.price`）。两处改为要求有限值，`_read_quote_float` 保持「继续扫后续字段名」的既有语义。
- [修复] `inf` 市值成为「最大持仓」并被送进 LLM 上下文：`src/agent/tools/data_tools.py` 三个 payload 压缩函数用裸 `float()` 作 `sorted(key=...)`——实测 `market_value_base=inf` 会排到第一位，**而这三个函数的作用正是把 payload 缩小后喂给模型、前 N 条就是模型读到的东西**，于是一行脏数据不只排序怪异，而是**占掉了上下文窗口里的一个位置并被呈现为该账户的最大持仓**；`nan` 则让比较器不构成全序，同一份数据在不同运行中可能产出不同 prompt。三处改为经 `_finite_sort_key` 归零。
- [修复] 同一个非有限现金值在两条命令里各有坏结果：`/操作单` 的 `cash = float(snapshot.get("total_cash") or 0)` 直接传给 `decision_to_sheet`，`cash=inf` 时下游 `int(cash / price / lot)` 抛 `OverflowError`（`nan` 抛 `ValueError`），**整张操作单生成失败**；`/健康` 则把它渲染成 `可用现金: ¥inf` 显示给用户。`health.py` 另有两处同型：持仓覆盖循环的 `inf > 0` 把幽灵持仓计入覆盖统计，集中度行的 `¥inf`。四处统一回落 0——即周边逻辑既有的「未登记现金」语义。
- [修复] `mark_order_filled` 这个公共写入点对输入毫无防备：它是 `fill` / `cancel_order` / `shadow_metrics_service` 共用的成交落账函数，内部 6 处 `int()` / `float()` 全部无守卫。实测 `actual_quantity=inf` 抛 `OverflowError`、`nan` 抛 `ValueError`；**`actual_price=inf` 更安静**——`total_cost / total_qty` 得到 `inf` 的 `avg_price` 并写进 `sheet.fills`，随后被所有下游消费者读回（持仓列表、影子指标、以及下一次按它做加权平均的部分成交）。`fill` 命令现已在上游拦截非有限价格，但本函数是共享入口、不能假设调用方，改为经本地 helper 要求有限非负值。
- [修复] 两条聊天命令能把非有限数直接写进账本：`/入金` 的 `float(args[0])` 只判 `amount <= 0`——**`inf` 与 `nan` 的比较全为 `False`，一条 `/入金 inf` 就能把账户余额设成无穷大**，随后所有与现金相关的闸门（`cash <= 0`、`cash < min_cash`、`estimated > cash`）按各自比较的偶然结果行事；`/持仓登记` 的 `quantity` / `price` / `fee` 三个值同样无守卫，全部直入 `record_trade()`。两处改为在落账前要求有限值，并给出可直接重输的提示文案。
- [修复] `inf` 持仓数量让零持仓标的被当成真实持仓：`api/v1/endpoints/portfolio._resolve_position_analysis_context` 用 `if quantity <= 0: continue` 筛选有效持仓，而 **`inf <= 0` 为 `False`**，于是数量为 `inf` 的记录通过筛选，接口为一个并不存在的持仓生成分析上下文；多账户场景下它还会被计入下方的歧义检查。改为要求有限正数，与「非零持仓」的本意一致。
- [修复] `nan` 成交价让 ±5% 偏离告警静默失效：`bot/commands/fill._do_fill` 的 `quantity` / `price` 来自两个不可信入口（bot 命令解析、API 请求体），原先都不校验。`deviation = abs(price - limit_price) / limit_price * 100` 后接 `if deviation > 5`——实测 `price=inf` 时 `inf > 5` 为 `True`（意外告警），而 **`price=nan` 时 `nan > 5` 为 `False`，偏离告警完全不触发**，一笔明显异常的成交被无声接受。`quantity=inf` 还会进入幂等键（`f"{q:g}"` 得 `inf`）与账本。改为在函数入口、任何落盘动作之前校验量价均为正的有限数，不合法时返回可直接展示的句子。
- [修复] `MarketStructureCard.formatItem` 的 `typeof item.changePct === number` 挡不住 `Infinity`/`NaN`，板块涨跌幅会渲染成 `Infinity%`。改为同时要求 `Number.isFinite`，非有限时只显示板块名（与 `changePct` 缺失时一致）。
- [修复] 前端把 `Infinity` / `NaN` 直接渲染给用户：`DecisionSignalDisplay` 的 `formatNumber` / `formatConfidence` 只判 `Number.isNaN`，`Infinity` 会通过并被 `toFixed` 原样返回，界面显示字面量 `Infinity`；`formatConfidence` 更严重——`Math.abs(Infinity) <= 1` 为 `false`，直接走 Infinity 分支。`ReportOverview.formatChangePct` 与 `SignalStatsPage.hitRatePct` / `avgReturnPct` 同样无守卫。四处统一改为 `Number.isFinite`，回落既有的 `-` / `--` 标记。
- [修复] 过拟合审计（PBO）对 `inf` 完全失效：`quant_research/core/overfit_audit.compute_pbo` 用 `np.isnan(matrix).any()` 过滤脏行，而 `np.isnan` 只识别 `nan`。实测一个含 `inf` 的收益矩阵让该表达式返回 **`False`**，**过滤完全不触发、所有行原样保留**。后果不止是「没清理」：PBO 在每个 block 内按收益排名，**`inf` 在 `argsort` 中永远排最后即排名最高**，于是训练段据此选出的「最优配置」就是那行脏数据，审计报告出一个基于它计算的 PBO——**静默、且落进研究结论而非界面**。改用 `np.isfinite` 一次覆盖 `nan`/`inf`/`-inf`。同时修两处单值同型问题：`backfill_cb_from_akshare` 的 `pd.isna(size)` 让 `inf` 写进 `issue_size`，`rebuild_true_ytm` 的 `np.isnan(raw)` 让 `inf` 通过 `raw > 0` 被当成赎回价返回。
- [修复] `pipeline.py` 里名为 `_safe_int` 的函数在 `inf` 上崩溃，以及两处裸 `float()` 比值：`_safe_int` 对 `float` 分支直接 `int(value)`——`int(inf)` 抛 `OverflowError`、`int(nan)` 抛 `ValueError`，**函数名承诺的正是它没做到的事**；周边对 `None`/`int`/字符串都处理得很仔细，唯独这一支没有守卫，反而更难发现。同文件的 `volume_change_ratio` / `price_change_ratio` 用裸 `float()` 相除且无 try：`today=inf` 得 `inf`，**`yesterday=inf` 得 `0.0`——一个看起来合理的「成交量骤降」，而实际是「成交量未知」**。三处改为要求有限值且分母为正，否则不写该字段（与「昨日数据缺失」时的行为一致）。
- [修复] 历史窗口参数只有一条入口做了校验，另外两条直接崩：`_normalize_history_days`（`get_daily_history` 走的那条）已经完整处理 bool / `OverflowError` / 上下界，**正因为「人常用的那个工具是安全的」，问题不容易被发现**。另外两个调用方把 `days` 直传：`analysis_tools._handle_calculate_ma` 完全无校验、`screening_service.get_dsa_daily_history` 的 `int(lookback_days or 120)` 无 try。而 `history_loader.load_history_df` 自身的 `int(days * 1.8)` 也没有守卫——实测 `inf` 抛 `OverflowError`、`nan` 抛 `ValueError`、`"abc"` 抛 `TypeError`。两个调用方都接收 agent 工具参数（LLM 提供），三条路径都可达。三层分别归一 + 公共入口自守。
- [修复] 配置超时上限的 `max(5.0, float(x))` 对 `inf` 无效：`system_config_service` 里 6 处超时计算都用这个夹紧写法。实测 `max(5.0, 30.0) = 30.0` 正确，但 **`max(5.0, inf) = inf`**——`requests` 会把 timeout 当无穷等待，**唯一能把「超时」变成「不超时」的值恰好被这个夹紧放行**；`nan` 反而因为比较全为 `False` 被 `max` 兜住。非有限不是「等很久」而是「不知道等多久」，改为回落默认。另修两处 `except ValueError` 漏 `OverflowError`：配置校验接收用户提交的 JSON，`1e999` 会解析成 `inf`，`int(inf)` 抛的 `OverflowError` 未被捕获，**一个校验函数抛出未捕获异常而不是报告字段非法**。
- [修复] 逆回购策略在非有限现金下崩溃或静默失效：`strategy_engine.reverse_repo_window` 裸 `float()` 读 `cash` 与 `min_cash`。实测 `cash=inf` 与 `cash=nan` 都抛 `ValueError: cannot convert float NaN to integer`（因为 `inf // 1000` 本身是 `nan`，**报错信息指向 NaN 而不是输入值**，比崩溃本身更难排查）；`min_cash=nan` 则是反向失效——`cash < nan` 为 `False`，**资金门槛形同不存在**，直接产出 `amount=50000` 的建议。非有限现金不是「钱很多」而是「不知道有多少钱」，按 0 处理；两处阈值回落默认。
- [修复] ETF 溢价监控对非有限值给出两种极端行为：`compute_premium_pct` 的 `if price <= 0 or iopv <= 0` 挡不住 `inf`/`nan`——实测 `price=inf` 返回 `inf`，**`iopv=inf` 返回 `-100.0`**（`price/inf = 0`，再 `(0-1)*100`），一个看起来完全正常的溢价率；`nan` 则两者皆 `nan`。下游 `run_once` 里 `premium <= max_premium_pct`：溢价为 `inf` 时恒 `True`，**每次运行都告警**；阈值为 `nan` 时恒 `False`，**永远不告警**。三处（计算、阈值、判定）全部要求有限值，回落既有的「缺失」语义。
- [修复] 一个坏的环境变量让筛选循环要么崩溃要么永久挂起：`screening/snapshot._float_env` 直接 `float(value)` 无任何守卫。实测 `SCREENING_EASTMONEY_INTERVAL_SEC=inf` 时调用方算出 `max(inf, 0.0) + random.uniform(0, max(jitter, 0.0))` 为 `inf`，随后 `time.sleep(inf)` **永久挂起**——没有异常、没有日志，唯一症状是「筛选不再响应」，无从 grep；`nan` 更隐蔽，`max(nan, 0.0)` 返回 `nan`（比较全为 `False`），那个看起来像夹紧的 `max` 直接放行；`"abc"` 则抛 `ValueError` 让整个抓取循环死掉。三处统一回落默认值。
- [测试] `test_buy_command_finite_inputs.py` 依赖磁盘状态，只在全量运行时失败：该用例直接调 `_do_buy`，而 `_do_buy` 在价格/数量校验之前有两道落盘闸门（`trading_halt.json` 的暂停状态、`output/order_sheets/<today>` 的当日操作单）。单跑时今天的操作单存在所以能过；全量运行时别的用例改变了这些状态，函数在闸门 ② 就返回「今日还没有操作单」，根本走不到本用例要验证的价格/数量校验——5 个用例只在全量下失败。改为 stub 掉这两道闸门（闸门本身另有测试覆盖），并验证过「移走今日操作单目录后仍 16 passed」。
- [修复] 决策快照的持仓段会被一行坏数据整体清空：`decision_snapshot_service` 里是**与上一轮 `daily_pipeline_service` 完全相同的循环形态**——`if float(position.get("quantity") or 0) > 0` 包在一个 broad `except` 里。实测 `quantity="abc"` 抛 `ValueError` 后 `portfolio` 变成 `{}`，**现金余额和全部持仓一起丢失**，只留一条 warning；影响面比上一轮更大（那一轮只丢符号集，这一轮丢整个持仓段）。另有两处反向问题：`quantity=inf` 被当成有效持仓写进快照，`total_cash=inf` 经 `round(inf, 2)` 仍是 `inf` 也写进快照。改为逐行容错 + 两处数值都要求有限。
- [修复] 一行坏持仓让整个持仓符号集清空：`daily_pipeline_service._run_daily_pipeline_locked` 用 `float(position.get("quantity") or 0) > 0` 逐行筛选，而整个循环被一个 broad `except Exception` 包住——任何一行的 `quantity` 不可解析（如 `"abc"`）都会抛 `ValueError`，被兜底捕获后 `held_symbols` 保持为空，**一个坏行毁掉全部持仓符号**，决策包因此拿不到任何持仓。该 handler 的注释写「符号集缺失不阻塞推送」，关于「不阻塞」是对的，关于范围是错的：那不是「少了一个符号」，是「全都没了」。同时 `quantity=inf` 通过 `> 0` 被当成有效持仓。改为逐行容错 + 非有限过滤，外层兜底保留给真正意外的失败。
- [修复] `ask` 组合视角的「超时后快速返回」实际做不到：`_build_portfolio_section` 的排空上限写成 50ms，而 `timeout_s` 常配 10ms——**实测 timeout=10ms + drain=50ms 已经是 74ms**，注释里那句「又不会破坏…既有承诺（测试阈值 80ms）」自相矛盾。排空改为 20ms、轮询 5ms→2ms。同时把 `_render_overlay` 内部的 4 个 import 提到函数外：首次导入 `portfolio_agent` 实测 0.84s，写在被超时控制的函数体里，超时之后它仍在跑。
- [修复] 直方图响应里的 `0` 被当成缺失、`inf` 被当成价格：`stock_service` 的日线转换块用裸 `float()` 把 `inf`/`nan` 直接放进 API 响应，同时 `if row.get("volume")` 这个真值判断让**真实的 0 成交量（停牌/无成交）返回 `null`**。0 是一个真实观测，「没有这个字段」是另一回事，接口说了后者而实际是前者。改为 `_finite_or_none` / `_finite_or_zero`，0 保留为 `0.0`。
- [测试] `test_build_portfolio_section_returns_quickly_on_timeout` 测的是冷启动而非超时：首次调用实测 187.9ms（LiteLLM 模型注册、Agent 模块导入、线程池建立），第 2/3 次稳定在 43-50ms。原用例直接测首次，等于把一次性初始化算进超时预算，连续 3 次 94-142ms 必然失败。加一次预热后再计时。
- [修复] `data_provider/` 5 个数值转换 helper 同样放行非有限值，其中一个是**第三种「半个守卫」写法**：`akshare_fetcher._safe_float` 用 `pd.isna`（只挡 `nan`）、`moneyflow_fetcher` 与 `yfinance_fundamental_adapter` 用 `result != result` 自比较（同样只挡 `nan`）、`fundamental_adapter` 完全无守卫。**`tw_institutional_fetcher._to_int` 是唯一会崩的**：`float("inf")` 成功返回 `inf`，随后 `int(inf)` 抛 `OverflowError`，而 fallback 分支的 `except` 只写了 `ValueError`——注意该函数**第一次** `int(text)` 已经带了 `OverflowError`，只有 fallback 那条漏了，「一个双分支函数里只有一个分支有守卫」很容易被误认为整个函数有守卫。五处补齐。
- [修复] 四个数值转换 helper 用四种写法漏掉同一个检查：全仓库 grep 名字像数值守卫（`safe_float` / `to_float` / `parse_float` 等）却无 `isfinite` 的函数，13 个命中里 4 个是真缺陷——`notification._safe_float`（两个分支都没有守卫）、`buy_watchlist_service._to_float`（`f == f` 自比较，只挡 `nan`）、`market_hotspot_service._safe_float`、`utils/data_processing._safe_float`。四种写法、同一个漏洞。**`f == f` 这一种特别值得记录**：它是「检查 NaN」的标准惯用法，对那个目的完全正确，但作为「有限性检查」是静默错误的，因为 `inf == inf` 为 `True`。四处补齐 `math.isfinite`，字符串分支一并处理（`"inf"` / `"1e999"` 同样拒绝）。
- [修复] `nan` 涨跌幅被判定成「降温」主题：`market_structure_service._phase_from_change` 处理了 `None`（返回 `"unknown"`），看起来完整，但 `nan >= 3` 和 `nan > 0` 都是 `False`，于是 `nan` 一路落到 `return "cooling"`——**从一个根本没读到的值里得出了一个具体可操作的结论**；`inf >= 3` 为 `True`，则被报成 `"accelerating"`。同模块的 `_safe_float` 是另一半：它直接 `return float(value)`，只挡 `TypeError`/`ValueError`，`inf`、`-inf`、`nan` 以及字符串 `"inf"`/`"nan"` 全部作为数字返回并流入上面的判定。两处补齐 `math.isfinite`，非有限值统一走既有的 `"unknown"` 标记。
- [修复] 两处后台任务的非有限输入：`bond_new_issue_calendar.upcoming_reminders` 的 `span = max(1, min(int(days), 7))` **写在下面那个 `try` 的上一行**，`days=inf` 抛 `OverflowError`、`nan` 抛 `ValueError` 时没有任何地方接住——整个新债汇总在受保护的抓取动作开始之前就中断了。`event_arbitrage_monitor._current_price` 的 `value if value > 0 else None` 放行 `inf`，把它当成现价返回并流入溢价计算。两处分别改为夹到单日跨度与拒绝非有限值。
- [修复] 破位诊断接受非有限价格，产出 `-inf` / `nan` 的破位深度：`strategies/breach.diagnose_breach` 的守卫 `if not stop_levels or price <= 0: return None` 形状是对的（「无可用数据就不诊断」），但看不见 `inf`。实测 `price=inf` → `depth_pct=-inf`、`price=nan` → `nan`、`stop_levels` 含 `inf` → `(inf-price)/inf=nan`。**最安静的是 `stop=nan`**：`deepest=nan` 让 `deepest > 0` 为 `False`，`depth_pct` 变成 `0.0`——一个看起来完全正常的「未破位」结论。`_load_daily_bars` 的 `close`/`volume` 同样放行 `inf`，一个 `inf` 会让整条均线变成 `inf`。四处改为按既有「无有效数据」语义返回 `None` / 过滤。
- [修复] 一个 `inf` 让整个账户的仓位建议消失：`portfolio_analysis_context.build_target_position_caps` 外层有 broad `try/except`（文档写明「构造失败静默降级为空映射」，这是正确的设计），但 `cash=inf` 或 `last_price=inf` 会让 `equity` 变成 `inf`，随后 sizer 内部 `int(inf)` 抛 `OverflowError`——被吞掉后返回空映射。**失败形态不是「一个用户可以质疑的错数字」，而是「整个账户的仓位建议完全不存在」，唯一痕迹是用户不会去看的日志里一条 warning。** 实测四种输入里三种产出 `{}`。`cash`/`ref`/`entry`/`stop_loss_price` 全部改走 `_finite_or_zero` / `_finite_or_none`，复用本模块既有的「无值」语义（现金按 0、价格回退 `avg_cost`）。
- [修复] 持仓摘要把 `+inf%` / `+nan%` 当成浮动盈亏展示：`portfolio_analysis_context.list_positions_text` 本来就有一个「价格源异常」的兜底标记，但它只判 `float(pnl_pct) < -100`——这个条件在意图上是「P&L 低到不可能为真就隐藏」，实际上只覆盖了负方向。实测 `-inf` 因小于 -100 被意外捕获，而 `inf` 输出 `"+inf%"`、**`nan` 输出 `"+nan%"`**（`nan < -100` 为 `False`）。`nan` 恰恰是最明确表示「价格缺失」的值，却成了唯一被当成百分比渲染的那个。改为先判非有限值。
- [修复] 报告正文里的 `inf%` / `nan%`：`notification.py` 另 4 处格式化同样放行非有限值——两处 `confidence` 的 `f"{x:.0%}"`，以及筹码段的 `_fmt_ratio`（`abs(v) <= 1` 选分支，但 `abs(inf) <= 1` 和 `abs(nan) <= 1` 都是 `False`，两个分支都直接格式化原值，输出 `"inf%"` / `"nan%"`）与 `cost_display`（`f"{float(x):.2f}元"` → `"inf元"`）。**`_fmt_ratio` 特别值得注意**：`isinstance` 检查像守卫、`abs()` 比较像范围检查，但两者都与「是否有限」无关——一个值可以是数字、可以超出 0-1 区间，同时仍然是 `inf`。四处补齐 `math.isfinite`。
- [修复] 通知文案里直接出现 `inf` / `nan`：`notification.py` 的四个格式化方法（`_format_amount_cn`、`_format_per_share`、`_format_net_shares`、`_format_percent`）会把非有限值原样打印——实测输出 `"inf 亿元"`、`"inf 元"`、`"+inf 亿股"`、`"inf%"`。前三个用 `amount != amount` 自比较（只挡 `nan`），**第四个 `_format_percent` 完全没有非有限检查，连 `nan` 都输出成 `"nan%"`**。这些是直接进用户通知的文案：`目标价 inf 元` 读起来不像缺数据，而像一个真实的荒唐数字。四处统一改为 `math.isfinite` 并回落 `"N/A"`。
- [修复] 数据层 5 处 `isnan` 冒充完整的非有限检查：`math.isnan` / `np.isnan` 只挡 `nan`（`inf != inf` 为 `False`），`inf` 全部放行。涉及 `data_provider/realtime_types.safe_float`（**实时行情的公共数值入口**，所有行情字段都经过它）、`data_provider/tickflow_fetcher._safe_float`、`data_provider/base._coerce_chip_metric`、`src/analyzer._safe_float`（两处）。全部改为 `math.isfinite`。这是本会话第 5 次发现同类形态（前四次：`buy.py` 的 `!=` 自比较、CSV 导入的字符串 `"nan"` 比较、`history_service` 的 `==` 自比较、`screening/normalize` 的 `isnan`）。
- [修复] 筛选子系统的数值入口放行 `inf`：`screening/normalize.safe_float` 只用 `math.isnan` 判非有限值（`inf != inf` 为 `False`，`inf` 全部通过），`safe_int` 再对它调 `int()` 抛 `OverflowError`。实测 `"inf"`、`"Infinity"`、`"-inf"`、`"1e999"`（`float()` 溢出）、`float("inf")` 五种输入全部返回 `inf`。这两个函数是筛选子系统的公共数值入口——仅 `hotspot.py` 就有 60+ 处调用（打分、排名、成交额、换手率、主力净流入），一个 `inf` 要么把排序污染成「永远第一」，要么让整轮筛选崩溃。改为 `math.isfinite`，`safe_int` 另加 `try/except` 兜底。
- [修复] `run_backtest` 只校验了三个参数中的一个：`eval_window_days` 有完整校验（排除 bool、类型检查、正数检查、具名 `ValueError`），而同一函数里的 `limit`、`min_age_days`、`neutral_band_pct` 全部裸转换。实测 `limit=inf` 与 `min_age_days=inf` 抛 `OverflowError`、`min_age_days=nan` 抛 `ValueError`。**`neutral_band_pct` 更危险**：`float(inf)` 不抛异常，但中性区间变成无穷后所有信号都被判为「落在中性带内」——回测正常完成、报告成功，而全部结果是中性。三处补齐校验，`neutral_band_pct` 非有限或负值回退默认 2.0。
- [修复] `REALTIME_CACHE_TTL` 配置非法时实时行情补充直接失败：`data_provider/base.py` 的 `_enrich_realtime_quote` 用 `stale_seconds > int(ttl)`，而 `ttl` 由 5 个调用点直接 `getattr(config, "realtime_cache_ttl", None)` 传入。实测 `inf` 抛 `OverflowError`、`nan` 抛 `ValueError`——失败的不是「新鲜度标记不准」，而是**那次请求根本拿不到行情**。改为 `try/except` 回退默认 600；`ttl <= 0` 表示「一切皆过期、强制重取」的既定语义保持不变（已加测试锁住，避免将来收紧校验时被静默改成默认值）。
- [修复] 基本面缓存配置非法时上下文构建直接崩溃：`data_provider/base.py` 的 CN 与离岸两条路径都裸调 `cache_ttl = int(config.fundamental_cache_ttl_seconds)` 与 `max(0, int(getattr(config, "fundamental_cache_max_entries", 256)))`，**都不在任何 try 内**。实测 `ttl=inf` 抛 `OverflowError`、`ttl=nan` 抛 `ValueError`，整个基本面上下文构建失败——不是缓存降级，是拿不到任何数据。同一段里的 `fetch_timeout` / `stage_timeout` 反而没事（`float()` 接受 `inf`，`max()` 夹紧后无害），**这正是这段代码快速扫读时显得安全的原因**。另有 `_get_fundamental_cache_key` 的 `int(round(budget * 10))` 同样在 `budget=inf` 时抛 `OverflowError`。三处全部补 `try/except`，TTL 非法按 0 处理（跳过缓存但仍返回数据）。
- [修复] 保留期配置非法导致数据清理任务根本不注册：`data_purge.run_data_purge` 内部每处 `int(...)` 都有独立 `try/except` 降级，但 `build_data_purge_background_task` 里的 `interval_seconds = int(...)` 与 `all(int(getattr(config, key, 0)) <= 0 ...)` **都在任何 try 之外**。实测配置为 `inf` 抛 `OverflowError`、`nan` 抛 `ValueError`，整个函数崩溃——后果不是清理跑得不对，而是**清理任务压根没被调度器注册**，数据库与报告目录无限增长，只在启动日志里留一条栈。两处改走 `_safe_positive_int`，非法值回退到文档默认值；`retention` 全零的既定关闭语义保持不变。
- [修复] 跨项目契约 `current_plan.json` 含非有限数值时转债信号桥直接崩溃：`cb_signal_bridge.cb_plan_to_targets` 对 `capital_base` / `weight` / `t1_close` 都直接 `float(x or 0)`。实测六种非法输入中五种抛 `ValueError: cannot convert float NaN to integer`——**与本模块 docstring 明确承诺的「失败一律返回 None / 空并记日志，绝不拖垮命令」相反**；剩下一种（`t1_close=inf`）更危险：不报错，而是静默产出数量 0，即一条**清仓指令**。新增 `_finite_or_none`，非有限值按无效条目逐条跳过、`capital_base` 无效则整份契约作废，与文档语义一致。
- [修复] 组合风控告警把「无法度量」当成「零」：`portfolio_alerts` 三处——`_threshold` 原样返回 `inf`/`nan` 阈值（`observed >= inf` 恒 `False`，告警永不触发）、`_evaluate_concentration` 直接读 `top_weight_pct`（上一轮 `_build_concentration` 新增的 `valuation_usable=False` 表示算不出分母，读成 `0` 就重复了同一层错误）、`_evaluate_drawdown` 直接读 `max_drawdown_pct`（`inf` 让 `status` 误判为 `triggered`）。三处改为把非有限值视为「不可用」并传 `None`，同时修掉由此暴露的消息格式化崩溃（`f"{None:.2f}"` 抛 `TypeError`），消息改为输出 `unavailable`。
- [修复] 集中度风控在 `inf`/`nan` 下既失效又污染响应：`portfolio_risk_service._build_concentration` 与 `_build_sector_concentration` 直接用 `float(snapshot.get("total_market_value") or 0.0)`。`total_market_value=inf` 时所有 `weight` 算成 0，**每一条集中度告警静默失效**——服务报告「无风险」，实际是没有分母；`market_value_base=inf` 时 `weight` 变成 `inf`、`nan` 时变成 `nan`，两者都直接进入 API 响应，前端渲染出 `Infinity%` / `NaN%`。新增 `_finite_amount` 统一归零，并在返回值加 `valuation_usable` 标记——**把「算出来是 0%」和「算不出来」区分开**，避免用 `0%` 冒充「不集中」这一与事实相反的结论。
- [修复] 组合构建里 `inf` 是唯一会静默清空目标的价格：`portfolio_compositor.apply_budget_gate` 读 `float(prices.get(s) or 0)` 再判 `<= 0`，两半都挡不住 `inf`（`inf or 0` 返回 `inf`，`inf <= 0` 为 `False`）。`price=inf` 让 `buy_value` 变成 `inf`、触发预算裁剪、`int(remaining_budget / inf / lot)` 得 0，目标被压回当前持仓并从 `targets` 删除——实测 `targets` 从 `{600519: 1000}` 变成 `{}`，而 `price=0`、`price=nan` 都保留目标。`compose_account_decision` 的 `total_cash`/`quantity`/`last_price` 是同一形态。新增 `_finite_price` 统一映射非有限值为 0（复用既有的「无有效报价」语义），四种输入行为一致。
- [修复] 决策服务把 `inf` 当成有效价格：`account_decision_service` 两处都用 `float(x or 0)` 再判 `<= 0`，这个组合看着完整其实两头都失效——`float(inf) or 0` 返回 `inf`（`inf` 为真值，`or 0` 不触发），`inf <= 0` 为 `False`（范围检查不触发）。后果：`load_price_rules` 让 `price=inf` 的 `price_cross` 规则进入止盈/止损列表，该标的触发价位变成无穷；`_reference_execution_line` 接受 `close=inf` 后 `int(cash / inf / lot)` 得 0，于是提示用户「现金不足一手」——一个自信、具体、但完全错误的解释。两处补齐 `math.isfinite`。
- [修复] 历史快照接受 `inf`，并把 `inf`/`nan` 直接打印给用户：`history_service._safe_float` 用 `parsed == parsed` 判非有限值——这只能挡住 `nan`（`inf == inf` 为 `True`），实测 `"inf"`、`"Infinity"`、`"-inf"`、`"1e999"`、`float("inf")` 五种输入全部返回数值并写入实时字段。同文件 `_safe_format_number` 则直接 `f"{value:.2f}"`，`inf` 渲染成字符串 `"inf"`、`nan` 渲染成 `"nan"`，用户在价格列里会看到这两个词。两处都改为 `math.isfinite` 判定，格式化统一回落 `N/A`。
- [修复] 大盘灯告警的 `min_drop` 接受 `nan`/`inf`，规则永不触发：`market_light_alerts._positive_float` 只用 `number <= 0` 校验（`nan <= 0` 为 `False`），`_threshold` 更是完全绕过它直接 `float()`——已持久化的旧规则读回时不再经过任何校验。`min_drop=nan` 会让 `drop >= nan` 恒为 `False`，告警配置成功、保存成功、永不触发，且无任何提示。两处都补齐 `math.isfinite`，`_threshold` 改为复用 `_positive_float`。
- [修复] 券商 CSV 导入接受 `inf` 并污染持仓：`portfolio_import_service._parse_float` 是所有数值列的唯一入口，它只显式挡了字符串 `"nan"`，其余交给 `float()`——而 `float()` 接受的不只是小数。实测 `"inf"`、`"Infinity"`、`"-inf"`、`"infinity"`、`"1e999"`（`float()` 溢出，不抛异常）五种输入全部返回数值。`quantity=inf` 随后能通过下游 `quantity <= 0` 的检查（`inf <= 0` 为 `False`），直接写进账本，让该账户的持仓、成本与盈亏全部失效。CSV 是最不可信的外部输入，非有限值现在与格式错误同样处理（返回 `None`）。
- [测试] 修复 `test_agent_chat_session_service` 在批量环境下的单例污染：`DatabaseManager` 是单例（`__new__` 返回 `cls._instance`，`__init__` 有 `_initialized` 守卫），因此 `DatabaseManager(db_url="sqlite:///:memory:")` 在全量套件里返回的是前面测试已经建好的实例，而不是全新的内存库——`legacy-session` 可能已有其它测试写入的数据，断言随之失败。该用例单独跑 1 passed、整文件跑 4 passed、只有全量套件失败。现在调用 `reset_instance()`（该类方法的 docstring 本就写着「用于测试」）取得干净实例。
- [修复] 大盘灯评分在广度数据非有限时崩溃，且「缺数据」会被误读成「零上涨」：`market_analyzer._build_market_light_scores` 里 `up_count=inf` 会让 `participation=inf`、`up/participants=nan`，随后 `int(nan)` 抛 `ValueError`。**直接把非有限值归零是更糟的修法**——`up_count=0` 配 `down_count=200` 会被读成「上涨占比 0%」并判为「偏弱」，而缺数据不等于零上涨。改为把不可用的维度标记为不可用、回落到中性分，缺数据现在与「震荡」一致。同文件 `_compact_news_text(limit=nan)` 也修了：原先 `nan <= 0` 为 `False`，切片退化成 `text[:0]`，整条新闻被压成 `"..."`。
- [修复] 分块/截断工具的 `nan` 预算绕过下界检查：`formatters` 的三个函数（`_chunk_by_max_bytes`、`_chunk_by_max_words`、`chunk_markdown_preserving_blocks`）都用 `if max_X < MIN_MAX_X: raise ValueError(...)` 做前置校验，但 `nan < 40` 为 `False`，`nan` 直接漏到切片处，抛 `TypeError: slice indices must be integers or None or have an __index__ method`——这条信息既不提参数名也不提调用方。三处补齐 `math.isfinite`，`nan` 现在与 `0`/负值一样抛出带参数名的 `ValueError`。
- [修复] 选股上下文的预算参数非法时中断提示词组装：`services/screening/context._join_bounded_context_sections` 直接拿 `max_chars` 与 `len(combined)` 比较并调用 `int()`。实测 `max_chars=nan` 抛 `ValueError: cannot convert float NaN to integer`、`max_chars="abc"` 抛 `TypeError: '<=' not supported between instances of 'int' and 'str'`——两条都让整次提示词构建失败。改为入口处统一规范化为整数，非法值回退默认 4000，负值归零。
- [修复] 全仓库 34 个文件的 `int()` 守卫漏掉 `OverflowError`：常见写法是 `try: int(x) / except (TypeError, ValueError)`，但 CPython 里 `int(float("inf"))` 抛的是 **`OverflowError`**（`nan` 才是 `ValueError`，所以这个缺口长期没被发现）。配置值或 LLM 输出为 `inf` 时会绕过守卫，中断调用链。本轮统一把 `try` 块内含 `int()` 的 `except (TypeError, ValueError)` 扩为 `except (TypeError, ValueError, OverflowError)`，共 34 个文件；另修 `data_provider/base.py` 两处完全无保护的 `int(config.fundamental_retry_max)`（配成 `inf` 会中断整条基本面聚合链路）。
- [修复] 回测评估的 `eval_window_days` 配置非法时错误信息指向 Python 内部：`core/backtest_engine` 的两个评估入口（`evaluate_single` / `evaluate_decision_signal`）直接 `int(config.eval_window_days)`。实测 `nan` 抛 `ValueError: cannot convert float NaN to integer`、`inf` 抛 `OverflowError: cannot convert float infinity to integer`——两条都不提 `eval_window_days`，在一批数百个信号的回测里，第一个坏配置会让整批中断且看不出是哪一项配置错了。两处改为捕获后重抛 `ValueError`，指明设置名与实际收到的值。
- [修复] 告警规则的数值字段接受 `nan`/`inf`，导致规则**永不触发且无任何提示**：`agent/events.validate_event_alert_rule` 的 `price`、`change_pct`、`multiplier`、`ttl_hours` 四个字段都只用 `<= 0` 校验。实测 `nan` 与 `inf` 全部通过；其中 `price=nan` 的后果最隐蔽——触发判断 `current_price >= rule.price` 恒为 `False`，规则静默失效，配置者看到校验通过不会有任何理由再检查。四处补齐 `math.isfinite`。
- [修复] 操作单生成在非有限输入下崩溃或生成永不放弃的订单：`order_sheet_service.generate_order_sheet` 的 `target_positions`/`current_positions` 数量与 `abandon_pct` 原先直接参与计算。实测 `target=nan`、`current=inf` 都抛 `ValueError: cannot convert float NaN to integer`；`available_cash=nan` 同样崩（`max(nan, 0.0)` 在 Python 里返回 `nan`，`int(nan)` 抛错）。**`abandon_pct=nan` 最隐蔽**——放弃价算成 `nan`，比较恒为假，等于永不放弃，订单照常生成且不告警。改为：现金非有限按 0 降级（上游数据故障，空单可用），持仓数量与放弃比例非有限直接拒绝并指明字段与标的。
- [修复] `/买入` 命令收到 `nan`/`inf` 时把异常栈和错误提示直接暴露给用户：`BuyCommand.execute` 用裸 `float(token)` 解析参数，`_to_positive_float` 只用 `number != number` 查 `nan`（`inf > 0` 为真且 `inf != inf` 为假，于是 `inf` 通过）。实测 `/买入 600519 nan` 抛 `ValueError: cannot convert float NaN to integer`、`inf` 抛 `OverflowError`；`price=inf` 更糟——不报错，而是自信地输出「本单约 ¥inf > ¥20,000，请拆单」。三处（命令解析、`_do_buy` 价格、`_do_buy` 数量）改为 `math.isfinite` 校验，统一返回可读的中文提示。
- [修复] 持仓资金录入接受 `nan`/`inf`：`PortfolioService` 的三个写入入口都用 `x <= 0` / `x < 0` 做校验，而 Python 里**任何与 `nan` 的比较都是 `False`**，于是非有限值全部放行。实测 `record_trade` 的 `quantity`/`price`/`fee`/`tax`、`record_cash_ledger` 的 `amount`、`record_corporate_action` 的 `cash_dividend_per_share`/`split_ratio` 传入 `nan` 或 `inf` 都能写进账本。`nan` 会污染后续所有持仓与成本计算，`split_ratio=nan` 更会让持有数量变成 `nan`，之后整个账户数据不可用。三个入口补齐 `math.isfinite` 校验，错误信息指明具体字段。
- [修复] 一条参数损坏的告警规则会让整轮告警失败：`services/alert_service._to_runtime_rule` 直接 `float(parameters["price"])`，而 `parameters` 来自用户可编辑的持久化规则。实测缺键 → `KeyError`、`price=None` → `TypeError`、`price="abc"` → `ValueError`、`price=inf` → **静默接受**（无穷触发价）。`build_runtime_payloads` 的 `try` 只包住 `expand_symbol_targets`，两处 `_to_runtime_rule` 调用（批量展开循环与单标的路径）都在 `try` 之外，异常直接冒泡——**一条坏规则会让其他所有规则的告警一起失败**。改为 `_required_finite_float` 抛出带字段名的 `InvalidAlertRuleParameters`，并由 `build_runtime_payloads` 捕获后降级为 `record_status="failed"` 的单条 payload，其余规则照常运行。
- [修复] 一条写错的告警规则会让整个指标评估崩溃：`services/alert_indicators` 的五个评估器（MA/RSI/MACD/KDJ/CCI）以及 `compute_required_bars`、`threshold_for_indicator` 都直接 `int(params["period"])` / `float(params["threshold"])`，而 `params` 来自用户可编辑的规则配置。实测 8 种畸形参数中 6 种抛异常：`k_period=0`/`d_period=0` → `ZeroDivisionError`（`alpha=1/k_period`）、`period=-5` → `ValueError: window must be an integer 0 or greater`、缺键 → `KeyError`、`period="abc"` → `ValueError`、`period=inf` → `OverflowError`。统一改走 `_positive_int_param` / `_finite_float_param`，非法值回退到该指标的文档默认值（MA 20 / RSI 14 / MACD 12-26-9 / KDJ 9-3-3 / CCI 20）。5 个评估器 × 10 组非法参数共 50 次调用现已 0 次抛异常。
- [修复] `FillCommand` 的别名表里包含命令名自身：`name="fill"` 且 `aliases=["成交回填", "回填", "fill"]`，`Dispatcher.register` 因此写入 `self._aliases["fill"] = "fill"` 这条自引用记录。功能不受影响（`get()` 先查 `_commands`），但别名表携带一条无意义条目，任何依赖「别名与命令名互斥」的后续改动都会踩空。移除该别名，并新增 `tests/test_bot_command_registry_invariants.py` 固化三条不变量：别名不得等于自身命令名、任意两个命令不得共享命令名或别名、每个命令必须有名称与描述。
- [修复] `ToolParameter.required` 声明了却从未执行：`agent/tools/registry.ToolRegistry.execute` 直接 `handler(**kwargs)`，缺必填参数时抛的是 Python 原生 `TypeError: handler() missing 1 required positional argument: 'stock_code'`，传未知参数时是 `TypeError: ... unexpected keyword argument 'bogus'`——两条都暴露内部函数签名，也不告诉模型该补哪个声明参数、可接受哪些。改为先按 `ToolParameter` 声明校验，抛出带参数名的 `ValueError`；未声明参数的工具行为不变。
- [修复] 形态识别工具在全零价格序列上崩溃：`agent/tools/analysis_tools` 的双底判定写作 `abs(l[lo1] - l[lo2]) / max(l[lo1], l[lo2]) < 0.03`，两个低点都为 0（停牌、数据缺失补零、供应商返回空帧）时 `max()` 返回 0，抛 `ZeroDivisionError` 让整个工具失败，而不是报「无形态」。加显式非零判断后，全零序列正常返回（检测出十字星与零波幅箱体，这是 flat OHLC 的合理结论）。
- [修复] `agent/tools/data_tools._normalize_history_days` 对 `inf` 抛 `OverflowError`：该函数专门消化 LLM 给的不可信 `days` 参数，`None`/`bool`/`"abc"`/列表/字典/`nan`/负数/超上限 13 种情况都能正确回退或裁剪，唯独 `float("inf")` 能通过 `int()` 的语义检查之外抛 `OverflowError`（`except` 只写了 `TypeError`/`ValueError`），导致整个工具调用失败。补齐 `OverflowError` 后 `inf`/`-inf` 与其它非法值一致回退默认 60 天。
- [修复] 工具失败的错误载荷丢失异常类型：`agent/tools/execution.execute_runner_tool_call` 的 `except Exception` 只写 `{"error": str(e)}`。实测 `raise ValueError()` 得到 `{"error": ""}`——模型看到失败却没有任何原因，只会重试同一个调用；`raise KeyError("k")` 得到 `{"error": "'k'"}`——`KeyError` 类型完全丢失，无法区分「参数缺键」与「内部故障」。改为同时写入 `error_type`，且 `error` 在无消息时退化为类型名，保证永不为空串。
- [修复] LLM 畸形响应的错误信息无法诊断：`llm_adapter._parse_litellm_response` 直接 `response.choices[0]`，无任何形状检查。实测 `choices=[]` 抛 `IndexError: list index out of range`、`choices=None` 抛 `TypeError`、缺 `choices` 属性抛 `AttributeError`、`message` 缺 `tool_calls` 也抛 `AttributeError`。这些都被 `call_completion` 的 `except Exception` 吞掉，最终用户看到「All LLM models failed. Last error: list index out of range」——运维无法区分「供应商返回空 choices」「内容审核拦截」还是「适配器自身 bug」。改为显式检查并抛 `LLMResponseShapeError`（带模型名与响应类型）；缺 `tool_calls` 按「无工具调用」处理。
- [修复] 上一条批量空代码修复引入的回归：第一版改成 `raise ValueError` 拒绝整批，但既有契约测试 `test_batch_submit_ignores_blank_stock_codes` 断言的是「**忽略**空代码」。改成拒绝意味着用户粘贴一列代码时夹一个空行，整批全部作废。改为保留空串占位以维持 `targets_by_index` 对齐、在循环里跳过空代码。**这个回归在定向测试里没暴露——契约测试在另一个文件，只有全量套件才发现。**
- [文档] 补齐 `TICKFLOW_MIN_CALL_INTERVAL_SEC` 的文档：该键在 `.env.example` 中列出、在 `tickflow_fetcher.py:144` 真实生效（TickFlow 行情配额 10 次/分钟，设 `6.05` 强制串行排队），但 11 个配置文档全都没提。`check_docs.py --strict-config-keys` 报 `undocumented=1`（该门禁只输出计数不列键名，需自行比对才能定位）。补入 `full-guide.md` 的 TickFlow 配置表后 `undocumented=0`。
- [修复] `MARKDOWN_TO_IMAGE_*` 两个配置在 P5 之后彻底失效，但注释说「已修」：`notification.py` 把 `markdown_to_image_channels` / `markdown_to_image_max_chars` 赋给实例属性后**全文没有任何读取点**；`_should_use_image_for_channel` 恒返回 `False`，`send_with_results` 里 `image_bytes = None`。2026-11-27 那次只修了「字段不存在导致 getattr 兜底」，字段补上后仍然没有消费方，等于同一个「设了也不生效」换了位置。删掉两个死属性，并把 `config.py` 注释与 `.env.example` 改成如实说明「当前不产生任何效果」。
- [修复] 市场结构 prompt 会把 `nan`/`inf`/`bool` 当成涨跌幅渲染进 LLM 提示词：`market_structure_prompt._item_names` 用 `isinstance(change_pct, (int, float))` 判断，而 `isinstance(True, int)` 为真、非有限浮点也能格式化。实测 `nan -> "AI(+nan%)"`、`inf -> "AI(+inf%)"`、`True -> "AI(+1.00%)"`。这些字符串直接进入 prompt，模型无法区分「缺失」与「真的 nan」。改为同时排除 `bool` 与非有限值，缺值只渲染名称。该模块此前无任何测试，补 17 个用例。
- [修复] 中文命令匹配没有词边界，把用户的话当成股票代码：`BotMessage.get_command_and_args` 用 `text.startswith(cn_cmd)` 匹配中文命令词，于是「分析一下大盘」解析成 `analyze + ["一下大盘"]`、「分析报告在哪」解析成 `analyze + ["报告在哪"]`——下游 `_resolve_analysis_input` 返回「无法识别标的」，用户问大盘却被告知股票不存在。改为只对真正吃参数的命令（analyze/batch）要求命令词后有分隔符；`market`/`status`/`help` 的 `execute` 根本不读 args，所以「大盘怎么样」「状态如何」这类正确用法保持原样（第一版收紧过度，把这条路径打断了，已修正）。
- [修复] 影子期指标渲染的两个健壮性问题：① `shadow_metrics_service.render_weekly` 用 `w["sheets"]` 等直接索引周字段，而 report 来自 `collect_shadow_metrics` 的输出文件（可能是旧版本或手工编辑），实测缺键时抛 `KeyError: 'sheets'`；两个调用方（通知摘要、bot `/对比`）都没有异常保护，一份不完整的影子报告会让整条通知发不出去。改为 `.get(..., 0)`。② `fmt_pct` 只判 `isinstance(int, float)`，`nan`/`inf` 会渲染成 `"nan%"`/`"inf%"` 直接显示给用户；改为非有限值显示 `—`。该模块此前无任何测试，补 15 个用例。
- [修复] 筛选超时环境变量写错会让整个筛选不可用：`screening/source_guard.parse_source_timeout_seconds` 识别了 `0/false/off/none/disabled` 这些关闭值，随后直接 `float(cleaned)`。实测 `"abc"`/`"30s"` 抛 `ValueError`，调用方在开始任何筛选工作前就崩；`"inf"` 更隐蔽——`float` 成功且 `> 0`，于是返回 `inf`，而 `worker.join(inf)` 抛 `OverflowError`，超时守卫本身成了崩溃点。改为非法值回退默认、非有限值按「禁用守卫」处理。该模块此前无任何测试，一并补上 25 个用例。
- [修复] 进程组相关辅助函数在 Windows 上必然抛 `AttributeError`：`os.killpg`/`os.getpgid`/`os.setsid`/`os.getpgrp` 只在 POSIX 存在，而三个文件（`services/agent_backend_status_service.py`、`agent/codex_app_server_transport.py`、`agent/codex_tool_process.py`）共 9 处直接调用且只捕获 `ProcessLookupError`/`PermissionError`。实测 `hasattr(os,"killpg")=False`，`_probe_process_group_alive(999999)` 直接抛 `AttributeError`；而 `_run_codex_probe` 第 109 行**无条件**调用它，意味着 Windows 上每一次 codex 探测都崩。`codex_tool_process` 里则被 `except Exception` 吞掉转成 `worker_error` 帧——不崩，但每个工具调用都以「module os has no attribute setsid」失败。全部改为先判 `hasattr`，缺失时回退到 `process.poll()/terminate()/kill()`；POSIX 路径行为不变。
- [修复] 同类缺陷批量收敛：`int(float(x))` 外层 `except (TypeError, ValueError)` 漏掉 `OverflowError`，共 9 处（`daily_market_context_guardrail`、`report_language`、`schemas/decision_scale`、`decision_signal_service` ×2、`decision_signal_reassess_service`、`api/v1/endpoints/history`、`akshare_fetcher` ×2）。`float("inf")` 能通过 `float()` 却在 `int()` 抛 `OverflowError`，而 `nan` 已返回 `None`——只有无穷大漏过去。实测 `normalize_score(inf)`、`_history_int(inf)`、`_metadata_minutes(inf)` 三者修复前全部抛异常；这些函数的职责本就是消化脏输入，抛异常等于失职。全部补齐后分别返回 `None` / 默认值 / `None`。
- [修复] 一个非有限分数会让整条分析流水线中断：`decision_signal_extractor._score_from_result` 只捕获 `TypeError`/`ValueError`，而 `float("inf")` 能通过 `float()` 却在 `int()` 抛 `OverflowError`（实测 `_score_from_result(float("inf"))` 直接抛异常）。该函数在 `resolve_decision_signal_action_fields` 函数体顶层被调用，后者又被 `pipeline._refresh_decision_action_for_final_result` 无 try 保护地调用——于是 `sentiment_score` 或 `dashboard.decision_score_calibration` 里出现一个 `inf` 就中断整个分析，而不是仅仅丢掉这个分数。改为同时捕获 `OverflowError`，与其它非法值一致返回 `None` 并回退到原始分。
- [修复] 改了 `docs/strategy-catalog.md` 不会触发后端测试，而 `tests/test_strategy_autostop_wiring_status.py:58` 真实读取该文件并断言其中三个字符串。`ci.yml` 的 `backend_non_web` 过滤器排除了 `**/*.md`，文档只能通过 `backend_contract_assets` 白名单触发后端套件，而该文件不在名单里——一旦有人改动那三个字符串，测试会红而 CI 报 `backend: false` 直接跳过。已补入名单，并新增 `tests/test_ci_doc_contract_coverage.py`：它扫描测试树里真实 `read_text`/`open` 的 `docs/*.md` 路径，逐个断言被过滤器覆盖，避免名单继续手工漂移。
- [修复] `scripts/test.sh` 在 Windows 本地必然失败：两处 `python3 << 'PYTEST'` heredoc 会打印 `✅`/`❌`，而 Windows 控制台默认 GBK 编码，遇到这两个字符直接 `UnicodeEncodeError` 崩掉，于是 `./scripts/ci_gate.sh deterministic` 恒返回 1（CI 是 UTF-8 所以从未暴露）。为两处 heredoc 加 `PYTHONIOENCODING=utf-8`，实测默认环境下 `deterministic` 恢复 RC 0。
- [修复] 前端 `npm run lint` 与 `npm run build` 双双失败，导致 `web-gate` 阻断任何前端改动：① `api/__tests__/utils.test.ts` 三处 `any` 触发 `@typescript-eslint/no-explicit-any`（本会话引入），改为具体类型；② `AlertRuleForm.tsx` 在 `useEffect` 内同步 `setState` 触发 React 19 的 `react-hooks/set-state-in-effect`（error 级），改为 `deriveInitialFormState` 纯函数 + `useState` 惰性初值，父组件用 `key={editingRule?.id ?? 'new'}` 保证切换编辑对象时重新挂载；③ `types/portfolio.ts` 的 `PortfolioAccountUpdateRequest.market` 引用不存在的 `PortfolioMarket`，tsc 报 TS2304 让 build 失败（本会话引入），提取具名类型并让 `PortfolioAccountItem` 复用。实测 lint `0 errors / 5 warnings` RC 0、build RC 0、前端全量 1242 passed / 2 skipped。
- [修复] `batch_search` 把无代码条目静默合并成一条：它用 `stock.get('code', '')` 作结果字典的键，空串与「缺 code 字段」都落到 `""`，后写覆盖前写。实测三条输入（空 code / 600519 / 缺 code 字段）只返回 2 个 key，一条结果消失且无任何提示；同时空代码仍会真的发起一次搜索，白耗一次配额。改为跳过空/纯空白代码并记 warning（含位置与跳过条数），让调用方能区分「搜过但没结果」与「根本没搜」。
- [修复] 批量提交里的空代码会让后续所有目标错位：`submit_tasks_batch` 用 `if normalized: canonical_codes.append(...)` 构造规范码表，而空/纯空白代码解析为 `""` 被静默丢弃，`canonical_codes` 因此比 `stock_codes` 短；随后 `targets_by_index.get(idx)` 的下标是相对规范码表的，于是整体偏移一格。实测 `stock_codes=["", "600519", "000001"]` + `targets_by_index={1: csi930955}` 得到 `canonical_codes=["csi930955", "000001"]`，`000001` 被挂上本该属于 `600519` 的指数目标，会按错误资产类型跑完整条流水线。单条 `submit_task` 第 416 行早有显式拒绝，批量路径没有；现补齐并保持一一对应。
- [修复] 上一条新增的 CHANGELOG 覆盖率门禁在 CI 里形同虚设：它只读 `git status --porcelain`，而 CI checkout 出来的工作区永远是干净的——实测 `bash scripts/ci_gate.sh syntax` 输出「no uncommitted code changes; nothing to check」，即从未真正检查过任何一次提交。补上「与基线分支 diff」这条路径（CI 用 `GITHUB_BASE_REF`，本地可用 `CHANGELOG_COVERAGE_BASE_REF` 覆盖），实测同一命令在 `GITHUB_BASE_REF=main` 下报出 769 个变更文件。
- [修复] 上一条修复自身的状态泄漏：`_last_fetch_failed` 作为实例属性有两个问题——① 缓存命中路径直接 `return`，不重置它；② 它是跨调用共享的可变状态，`_collect_events` 逐个日期循环时会互相污染。改为 `_fetch_announcements` 返回 `(records, failed)` 二元组，状态只活在单次调用的栈上；同时补测「缓存命中永不报失败」与「一个日期失败不影响下一个日期」。
- [修复] 一次网络故障把某日公告永久标记为「无公告」：`event_arbitrage_monitor._fetch_announcements` 在异常时返回 `[]`，与「当天确实没公告」返回值完全相同，`_collect_events` 据此把 `[]` 写进 `_closed_day_cache`。实测：第 1 轮网络失败 → 缓存 `[]`；第 2 轮网络恢复、拿到真实公告 → 因缓存命中仍返回 `[]`，该日事件套利彻底失明且不再重试。改为记录 `_last_fetch_failed` 标记，调用方只在成功时写缓存；缓存对真正成功的结果仍然生效。
- [修复] `feishu_alive` 恒为 True：`api/v1/endpoints/assistant.py::runtime_status` 用 `get_feishu_stream_client() is not None` 判存活，而该 getter 在模块全局为 None 时会**惰性创建**实例——全新进程里第一次调用就返回对象，判据永远成立。实测未调 `start_background()` 时 `_running=False`、`_background_thread=None`，`feishu_alive` 仍报 True。改为问客户端 `is_running`，后者现在要求「意图标志为真 **且** 后台线程存活」。另一层原因：`stop()` 只清 `_running`，而后台线程阻塞在 `self._ws_client.start()` 里，`lark ws.Client` 只暴露 `start()`（无 `stop`/`close`/`disconnect`），所以标志转 False 从来不等于连接已停。
- [修复] 数据源返回残缺列时抛 `KeyError` 并被整源判失败：`base.py::_clean_data` 写死 `dropna(subset=['close', 'volume'])`，`_calculate_indicators` 同样直接读 `df['close']` / `df['volume']`。实测日志 2026-11-28 18:14:55：`[AkshareFetcher] 000899 获取失败: error_type=KeyError, elapsed=46.17s, reason=['volume']`——46 秒请求白费，还记成「数据源失败 3/8」继续切源。改为逐列守卫 + 在 `get_daily_data` 里按 `_REQUIRED_DAILY_COLUMNS` 显式校验：缺必需列即该源本次不可用，抛 `DataFetchError` 让管理器切下一个源。只加守卫不够——实测残缺到只剩 `date`+`close` 的数据会静默通过整条链路被当成有效结果，比崩溃更危险。
- [修复] 同一进程内四份 `DataFetcherManager`：`src/agent/events.py`、`src/services/history_loader.py`、`src/agent/tools/market_tools.py` 各自维护独立实例，注释写着「与 data_tools.py 同口径」但代码形状相同、对象不同。实测 `id()` 互不相等，第二次构造另花 21.57s；更严重的是 `system_config_service._reload_runtime_singletons()` 只重置 `data_tools` 那一份，WebUI 保存配置后告警监控永远用旧 Config——无报错、无日志。四处统一委托 `data_tools`，实测二次调用 0.00s。
- [修复] `market_tools._get_fetcher_manager()` 根本没有单例：每次调用都 `return DataFetcherManager()`，单次构造 22.72s。`get_market_indices` 与 `get_sector_rankings` 各调一次，一个 agent 回合连调两个工具就是 45 秒纯构造。
- [修复] 隔离纸面账户的 stale lock 永久阻塞：`quant_research/trade/paper_validation.py::_exclusive()` 只用 `O_CREAT|O_EXCL`，进程崩溃残留的 `.lock` 让 `advance_day` 永远 `FileExistsError`，无任何恢复路径。补 pid 探测 + 30 分钟 TTL 兜底。**探测不能用 `os.kill(pid, 0)`**——CPython 文档写明 Windows 上除 `CTRL_C_EVENT`/`CTRL_BREAK_EVENT` 外任何信号都走 `TerminateProcess`，实测把自己的探针进程当场杀掉、pytest 报出无异常点的 `KeyboardInterrupt`。改用 `ctypes.OpenProcess` + `GetExitCodeProcess`。
- [修复] `src/agent/codex_tool_process.py::_pid_alive` 无平台守卫：Windows 上对不存在的 pid 调 `os.kill(pid, 0)` 抛 `OSError(WinError 87)` 而非 `ProcessLookupError`，函数在 `_run()` 的 `finally` 清理路径炸掉，而不是返回 `False`。实测 `_pid_alive(999999999) -> OSError`。同文件另有三处 POSIX 专属调用（`os.setsid`/`os.getpgid`/`os.killpg`）在 Windows 上不存在，但整条 Codex App Server 链路已被 `resolve_command()` 显式拒绝，故未动。
- [修复] `MARKDOWN_TO_IMAGE_CHANNELS` / `MARKDOWN_TO_IMAGE_MAX_CHARS` 从未进过 `Config`：两个键在 `.env.example`、`full-guide.md`、`share-images.md`、`notifications.md` 均有文档，`.env.example` 注释甚至点名消费点，但 `Config` 没有对应字段。`NotificationService` 用 `getattr(config, "markdown_to_image_channels", [])` 兜底成空列表，设了也不生效且无任何告警。补字段与解析。
- [修复] `MD2IMG_ENGINE` 由一个从未被调用的函数解析：`Config._parse_md2img_engine` 实现完整（含校验与 fallback 日志）、`tests/test_md2img_template.py` 已有断言，但 `Config` 里没有 `md2img_engine` 字段，该函数零调用点。`md2img.py` 用 `getattr(config, "md2img_engine", "wkhtmltoimage")` 兜底，用户设的引擎被静默忽略。**单测直接调辅助函数，所以它永远通过而功能永远死着。**
- [chore] 两处死配置标注而非删除：`Config._parse_stock_email_groups`（解析 `STOCK_GROUP_N`/`EMAIL_GROUP_N`）生产代码、测试、文档零引用，主 `.env.example` 已不列、workflow 明确不注入，docstring 标注 DEAD CODE 并写明恢复需同步四层；`.env` 里 `WECHAT_BATCH_MODE` / `WECHAT_BATCH_DELAY_SEC` / `WECHAT_SUMMARY_IMAGE_ENABLED` 三项零消费点（`send_batch_notifications`/`generate_summary_image` 等实现均不存在），注释掉并说明 `archive/DEPRECATED.md` 声称的「上游已支持」在本仓不成立。
- [修复] 交易日历越界后每天一条 fail-open 告警：`strategy_intake._count_trading_days_gap` 逐日调 `is_market_open`，XSHG 只覆盖到 2026-12-31，越界后每天都抛异常打一条 warning。实测 2000-01-03→2026-11-27 打 2521 条。加 `_count_trading_days_gap_bounded`：先探测上下界，任一端越界就一次性退化为自然日，区间内行为不变。
- [修复] 日历越界后周末被当成交易日：`is_market_open` 的 fail-open 无条件 `return True`，实测 2027-01-16（周六）、2027-01-17（周日）均返回 `True`，而范围内 2026-12-05（周六）正确返回 `False`。改为 `return check_date.weekday() < 5`——周末判定不需要日历。`test_fail_open_contract.py` 的 AST 扫描正确捕获了这次形状变更（`stale ALLOWED entries`），按其要求更新白名单并写明原因。
- [修复] 日历过期预警只在过期后才响：`compare_deck_audit.py` 的「日历覆盖」原先 `if _cal_gap < 0` 才 WARN，实测 today=2026-11-29 / last=2026-12-31 时 gap=32 天却报 PASS，等它变 WARN 时缺陷已生效。改三档（已过期 / 临期 / 正常），阈值取 60 天——先取 30 天，复验发现真实 gap=32 仍报 PASS，差两天等于白改。
- [修复] `runner 日历兜底` 只能看见罕见的那层失败：审计 grep 只匹配「交易日历获取失败」，而 runner 有两层降级，更常见的「本地交易日历不可用, 回退 tushare」未被匹配。实测后者在 7499 行日志里出现 0 次、前者才是常态，即本地日历挂了但 tushare 兜住时审计报 PASS。两条消息都匹配，仍按日期锚定。
- [测试] `test_realtime_quotes_times_out_instead_of_hanging` 的断言只剩 3 秒余量：耗时由常量决定（`_deadline` 20s + 2s 有界 drain = 22s，实测三次 22.02/22.03/22.03s），而断言 `elapsed < 25`。250 个用例批量跑时 CPU 争抢把它推过线。上限改 28、同时补下界 15——只放宽上限会允许「超时路径根本没执行」的版本通过。
- [修复] 常驻 Web 服务忙循环（30 秒采样 49 秒 CPU / 163%，34 小时累计 31880 秒）：根因分四层叠加。① `src/agent/events.py` 每次告警检查都新建 `DataFetcherManager()`，单次构造 5.6~8.9 秒，11-28 一天重建 394 次约 37 分钟纯构造；② `check_all` 逐条规则取价，16 条规则只覆盖 2 只票，同一只票每轮取 8 次；③ `runtime_scheduler.stop()` 只置 `_running=False` 不 join 线程，而 `Scheduler.run()` 每 30 秒才查一次标志，重建时旧线程仍在跑，两份并发；④ `DEFAULT_QUIET_LOGGERS` 有 `httpx` 却没有 `httpcore`（两者 logger 名不同）与 `websockets`，第三方 DEBUG 行全天上万条。逐层修完后 CPU 从 163% 降到 0.1%。
- [修复] 后台任务间隔语义：`entry["last_run"]` 原先只在任务启动时写，间隔从启动算起。任务一旦跑得比间隔久，完成后 `now - last_run` 已超阈值，下一轮轮询立刻再次触发，`interval` 形同失效。实测 `interval=1s` + 任务 2 秒时触发间隔恒为 2.10 秒（=任务耗时）；改为在 `finally` 中按完成时刻刷新后变为 3.00 秒（=2+1）。
- [修复] 500 响应回传异常原文：`api/middlewares/error_handler.py` 用 `logger.isEnabledFor(DEBUG)` 决定是否回传 `str(e)`，而 `setup_logging` 把 root logger 设为 DEBUG 且本模块继承，线上恒为 True，每个 500 都把绝对路径、库内部结构、SQL 片段带给客户端。改为固定 `detail=None`，与同文件 `general_exception_handler` 对齐。
- [修复] API 层系统性回显异常原文：`api/` 下 52 处 `internal_error` 的 message 多为 `f"…失败: {str(exc)}"`。在统一入口 `api/v1/errors.py::error_body` 接入 `src/services/run_diagnostics.sanitize_diagnostic_text`（该项目已有、alert_service 一直在用、API 层从未调用），按错误类型区分：服务端类净化，`invalid_params` / `not_found` / `validation_*` 原样返回。实测 `C:\Users\me\proj\data.db` → `<redacted-path>`、`token=abc123` → `token=<redacted>`。
- [修复] `agent.py` 两处 `HTTPException(500, detail=str(e))` 绕过 `error_body`，净化够不到；改走 `api_error` 统一入口。
- [修复] 401 响应缺 CORS 头：FastAPI 中间件按注册顺序的**逆序**执行，`api/app.py` 原先先注册 CORS 后注册 Auth，Auth 落在最外层，其直接返回的 401 不经过 CORS。浏览器因此把「未登录」报成 CORS 错误，前端 `api/index.ts` 的 `error.response?.status === 401` 判断永远拿不到状态码，会话过期时不会跳登录页。改为先 Auth 后 CORS。
- [修复] `bot/handler.py::get_platform` 无锁「先查再建」，而 `handle_webhook` 每个请求起一个线程，并发回调各建一个适配器、后者覆盖前者。实测 8 线程并发构造 8 次、缓存只剩 1 个；改为双检锁后构造 1 次。
- [修复] `bot/commands/__init__.py` 的 `__all__` 只列 22 个命令，而 `ALL_COMMANDS` 有 27 个，缺 `CancelOrderCommand` / `CashDepositCommand` / `CashWithdrawCommand` / `HaltTradingCommand` / `ResumeTradingCommand`。`from bot.commands import *` 实测静默丢掉这 5 个（含停牌与复牌）。
- [修复] 对比盘通知路由 `strategy_compare` 未注册：路由表只有 `report` / `alert` / `system_error`，每次推送打 `未知通知路由类型 strategy_compare，沿用全部已配置渠道`（实测 27 次/天）并落到 `return target_channels`，即发往**全部**渠道。当前只有飞书所以无害，一旦接入第二个渠道即静默超发。新增 `NOTIFICATION_STRATEGY_COMPARE_CHANNELS`（默认空 = 保持原行为），同步 `.env.example`、`config_registry.py`、workflow env 映射、`docs/notifications.md` 与前端 i18n。
- [修复] `refresh_pit.ps1` 自 `ad1e9243` 起无法解析（`Missing closing '}'`）：459 字节中文在 PowerShell 5.1 按 ANSI 解码时吃掉了字符串结束引号。改为纯 ASCII（注释与日志文案转英文），PIT 从冻结的 2026-11-26 恢复，`pit_refresh.log` 实测 `2026-11-28T07:31:59 exit=0`。
- [修复] 审计把「PIT 脚本压根没启动」误判为「设计性退出」：`DESIGN_CODES = {1: "设计性退出"}` 原先无条件生效，把「部分活跃券失败」与「脚本未启动」混为一谈，正是它掩盖了 PIT 冻结。改为仅在 PIT 确实运行过时生效。
- [修复] `Config` 的 15000 积分额度从未生效：dataclass 字段默认值在**类定义（导入）时**求值 `os.getenv`，早于 `setup_env()` 加载 `.env`。改为在 `setup_env` 之后解析，实测 `TUSHARE_RATE_LIMIT_PER_MINUTE` 由 80 变为 500。
- [改进] `.ps1` 编码门禁：`scripts/ci_gate.sh` 原先只检查 Python，16 个 `.ps1` 包装脚本是盲区（而它们是所有计划任务的实际入口）。新增 `scripts/check_ps1_encoding.py` 纳入门禁，16 个文件实测全为 ASCII；`.vbs` / `.sh` 经 A/B 验证不受影响。
- [测试] 新增回归：`test_agent_events_quote_cache.py`（一轮内每只票只取价一次、下一轮必须重新取价）、`test_scheduler_background_interval.py`（间隔从完成时刻算）、`test_error_handler_no_detail_leak.py`（强制 DEBUG 下不泄露）、`test_api_error_sanitization.py`（Windows/POSIX 路径与密钥净化、用户错误原样）、`test_auth_401_has_cors_headers.py`（401 带 CORS 头）、`test_bot_platform_singleton.py`（8 线程只构造一次）、`test_bot_commands_all_export.py`（`__all__` 覆盖 `ALL_COMMANDS`）。
- [测试] 修正两条断言了旧缺陷行为的测试：`test_realtime_rules_create_fetcher_manager_per_quote_check`（名字即「每次取价都建 manager」，改为 `reuse_one_fetcher_manager` 断言 `call_count == 1`）、`test_event_monitor_keeps_manager_failure_summary_for_direct_quote_call`（`patch` 被单例缓存绕过，补 `reset_fetcher_manager()`）。
- [修复] TickFlow SDK 的 `max_retries` 改为可配（`TICKFLOW_MAX_RETRIES`，默认 `1`）：SDK 默认 3 次且对 429 限速也重试，退避 1s/2s/4s，实测行情源限速时单只标的耗时 12~14 秒、整轮 intraday 357 秒，大部分是 SDK 内部重试空转
- [修复] `_parse_env_int` 的 `minimum` 下限对 `max_retries=0` 不适用，改为显式 `minimum=0`，否则设 `TICKFLOW_MAX_RETRIES=0` 会被抬成 1
- [修复] 对比盘可转债策略停摆 5 个季度：`min_candidates` 由 15 降到 5。2026 年合格池实测只剩 3~11 只（01-05 十只、04-01 十一只、07-01 三只、10-09 五只、11-20 六只），15 会把每一季都挡回让位现金；降到 5 后六个季度末有五个能选出 5 只，仅 2026-07-01（池 3 只）仍按纪律让位。20% 溢价率经社区实践（ConvertBondWheel 默认 `premium_rt=0.2`）确认为标准值，不放宽。
- [修复] 计划与账本资金口径错位：`run_paper_tracking.py` 的 `--capital` 默认 10000，而对比盘账本 `capital_each=12411`（2026-10-14 开账冻结，14 天备份实测未变），差 24.11% 使每份计划只投出六成本金；默认改为 12411 后资金使用率由 60.16% 升到 86.66%，闲置由 51.53% 降到 13.34%。
- [修复] 债券 ETF 申报单位：runner 的 `_lot_size` 对 511010.SH / 511260.SH 返回 10 份（原硬编码 100），并新增 `_deck_asset_policies()` 按调用传入放宽的 ETF 策略、不动全局默认。修复前 `10 % 100 != 0` 被拒、改按 100 算一手 14141 元又超过单槽本金 12411 元，防御腿永远买不进；四层验证（单元测试 132/0、目标生成 80 份、执行层 qty=10 与 80 成交且 15 被拒、真实账本 dry-run 不崩）。
- [修复] 熔断分支补 `note` 写入：`risk_round` 执行熔断一级减仓、二级清仓、E 信用告警减半共三处 `apply_orders`，原先一处都不写 `slot["note"]`，导致 11-19 清仓后 F/F2 的 note 仍停在 11-03/11-02。
- [改进] 审计「note 过期」判据从按天数改为按动作记录：取 note 内最后一个日期，数该槽位之后还有多少天动作，>0 才算落后。原按天数会把 8~13 个准确的历史 note 误报为过期（E/I/J/K/M/O 最后动作就是 11-02，之后本无新动作）。
- [改进] 审计非交易日判定：注册表、主动槽覆盖、收盘快照、备份、收盘备份、时间健康六项在休市日改判 PASS 并写明原因（「休市无需收盘」「休市无快照属正常」等），消除 5 条周末假告警，告警数由 12 降到 7。
- [改进] 审计新增「字段体积」检查：单字段序列化后超过 4000 字符即 WARN，实测抓出 `X_事件套利.veto_log`（28 项 / 8462 字符，只追加不裁剪）。
- [改进] 审计「净值停滞」改为双档判定：连续 10 档 WARN、20 档 FAIL，并对已定性空仓的五个槽位设白名单。原单档 5 会把正常换手间隙也报出来，一次报 16 个槽位。
- [chore] 台账 note 回写：`F_小市值20`、`F2_小市值5只神帖对照`、`L_北向择时` 三个落后于动作记录的 note 更新为最新状态；`equity` / `cash` / `holds` / `marks` / `capital_each` 逐字节核对未变，JSON 保持 indent=2 + CRLF。
- [测试] `test_audit_warns_missing_backup_and_snapshot` 固定为交易日：非交易日改动后该检查在周末合法返回 PASS，测试不应依赖真实日历，补 `_is_exchange_trading_day` 打桩。
- [chore] 治理资产补入库：`scripts/check_docs.py` 及其三个回归测试此前从未被 `git add`，而 CI 的 `--check` / `--strict-headers` / `--strict-config-keys` 三步都依赖它，干净克隆会直接失败；同时补入 `power_daytime.ps1`、`test_deck_runner_calendar.py`。
- [chore] `.gitignore` 补 `.dsh-probe/` 与本机一次性抓取残留 JSON（13 个，共 1.7 MB），避免误入库。
- [文档] strategy-compare-deck-known-issues.md 同步到 2.102：把两处台账规模由 3594 行 / 101 小节 更新为 3647 行 / 102 小节，把末节编号由 2.101 改为 2.102；全文只这三处变化，行数仍 70、七个标题与三要素三行、零反引号、零行尾空格保持，台账与代码零改动。
- [测试] 把那份 .trae 文档残余 28 处逐处判定落定：不改 28 处、换锚 0 处；落在 runner 的 5 处各有单独理由（空行 1、注释分隔行 1、函数体内 3），其余 23 处的行号本就属于别的文件；与上一轮明细 28 / 28 条逐字段一致。
- [文档] strategy-compare-deck.md 新增 2.102「那份 .trae 文档残余 28 处逐处判定：全部登记不改」：给出七项汇总事实与 28 行逐处判定表（文档行、runner 区间、引用桶、判定、理由），并结论「决定不改的不是行号对不对，而是这份文档在 .gitignore 第 58 条、未入版本库，改它无法回滚也无法在评审里复核」。
- [chore] 明确 2.102 的边界与总账：只逐处登记判定与理由，未改那份 .trae 文档任何一处、未验证改写后句子是否通顺；36 处 = 保留 8 加本节 28，且 36 加已换 3 等于当年的 39；五格非 runner 桶之和 23 等于「其余」桶数而不是残余总数，机械可换锚合计 0 处；后续新增一律用符号锚、不再写行号式指路；未跑状态查询、未重新生成计划、不下单、未 commit。
- [文档] strategy-compare-deck-known-issues.md 同步到 2.101：把两处台账规模从 3556 行 / 100 小节 更新为 3594 行 / 101 小节，把末节编号从 2.100 改为 2.101；全文只这三处变化，行数仍 70、七个标题与三要素三行、零反引号、零行尾空格保持，台账与代码零改动。
- [测试] 把那份 .trae 文档残余 28 处逐句读出底稿：引用桶、来源 token 与（落在 runner 的）代码行与所属函数；结果只有 5 处落在 runner 上，其中空行 1、注释行 1、函数体内 3，按桶判能否换锚并不成立。
- [文档] strategy-compare-deck.md 新增 2.101「那份 .trae 文档残余 28 处逐句底稿」：给出九项汇总事实、落在 runner 五处的区间与所属函数与代码首行、其余 23 处的桶分布与逐条语义登记，并结论「桶只能说明整句里离记号最近的文件名，不能说明该行号属于哪个文件」。
- [chore] 明确 2.101 的边界：只读整句与所指引的代码行，未改这 28 处任何一处，未验证改写后句子是否仍通顺；保留的八处必须从 401 的行记录读出（424 只写明细）；那份由定时任务重写的计划文件只比现值与轮内首尾、不进长期基线清单；未跑状态查询、未重新生成计划、不下单、未 commit。
- [文档] strategy-compare-deck-known-issues.md 同步到 2.100：把两处台账规模从 3522 行、99 个小节（另一处写作 3522 行 / 99 小节）更新为 3556 行、100 个小节（另一处 3556 行 / 100 小节），把末节编号从 2.99 改为 2.100；全文只这三处变化，行数仍 70、七个标题与三要素三行、零反引号、零行尾空格保持，台账与代码零改动。
- [测试] 把那份 .trae 文档残余 36 处里的 8 处多站点逐处量清：八处区间全在 runner 3441 行界内（8/8）、区间内命中旁边那个符号 0 处、起点行命中 0 处，而这些符号在别处确实存在（出现 8/19/6/9 行）却都不是函数定义（def 0 次）；7 处落在顶层函数体内、1 处落在顶层。
- [文档] strategy-compare-deck.md 新增 2.100「那份 .trae 文档残余 36 处里的 8 处多站点：机械换锚到此为止」：给出十项汇总事实、八处逐条的区间与所属函数与命中情况、另外 28 处的三格构成，并结论「能不能换锚的分界线是符号有没有唯一定义点，不是符号出现几次」。
- [chore] 明确 2.100 的边界并记明两处教训：只量区间是否落在顶层函数内与区间内是否出现该符号，未读句子语义、未判断符号在别处的哪一站才是本意、未动那 36 处任何一处；教训一是判据不许要求结论（上一轮要求「至少一处可锚」而现实是零），教训二是常量必须用字符码（上一轮把反引号数成 1 与 37，真值 322 与 1088）；未跑状态查询、未重新生成计划、不下单、未 commit。
- [文档] strategy-compare-deck-known-issues.md 同步到 2.99：把两处台账规模从 3499 行、98 个小节（另一处写作 3499 行 / 98 小节）更新为 3522 行、99 个小节（另一处 3522 行 / 99 小节），把末节编号从 2.98 改为 2.99；全文只这三处变化，行数仍 70、七个标题与三要素三行、零反引号、零行尾空格保持，台账与代码零改动。
- [测试] 一页结论数字体检：全篇 70 行 / 6599 字节，连续数字串 78 段、长度不小于 2 的 47 段去重 38 个，旧值候选十个命中 0 个，当期锚数候选十六个命中 7 个，小节编号引用 2.9 起头 3 处（2.98 / 2.92 / 2.94 各一次），末节指针语义校验通过，四个死词各 0 次。
- [文档] strategy-compare-deck.md 新增 2.99「一页结论的 38 个数字逐个归位」：给出页面规模、数字串段数与去重数、旧值与当期锚数候选的命中数、小节编号三处的分类与行号、末节指针的语义校验与死词普查，并记明连续两轮判据错（子串当唯一性判据、凭印象写下一步）与三条可复用对策。
- [chore] 明确 2.99 的边界：只证明一页结论的数字与现值一致，不证明正文表述仍准确；只量十个旧值候选与十六个当期锚数候选，未穷举所有可能过期数字；未逐行读页面叙述语义；未改台账以外文件、未跑状态查询、未重新生成计划、不实跑调仓、不下单。
- [文档] strategy-compare-deck-known-issues.md 同步到 2.98：把两处台账规模从 3457 行 / 97 小节 更新为 3499 行 / 98 小节，把末节编号从 2.97 改为 2.98；全文只这三处变化，行数仍 70、七个标题与三要素三行、零反引号、零行尾空格保持，台账与代码零改动。
- [测试] 把那份 .trae 方案文档残余旧行号的可换锚性判到「符号唯一性」这一层：39 处里只有 11 处既确定指 runner、窗口内又能抽到符号，其中 3 处符号唯一已换成函数名锚（_main_inner 现第 3399 行、apply_orders 现第 548 行、run_intraday 现第 2028 行），8 处因符号在 runner 里出现多行而保留原行号；改后反引号 316 到 322、字节 16870 到 16939、行数仍 138、旧记号 39 到 36。
- [文档] strategy-compare-deck.md 新增 2.98「那份 .trae 文档的旧行号从 39 处减到 36 处」：给出写前写后的行数字节反引号与哈希、已换 3 处与保留 8 处的逐行表格（含各符号定义次数与出现行数）、剩余 36 处的四类构成，以及三条结论（边界在符号唯一性、这次是就地换文本、剩下的是三类不同待办）。
- [chore] 明确本轮边界并记明连续四轮的判据错：只改那份文档三行、其余 36 处一处未动、未逐处读上下文判定「指别的文件却抽到符号」那 12 处该锚什么、未验证改写后文档是否仍读得通；四轮分别读了不存在的键、比对宽度与写入侧不一致、读了红轮留下的哨兵值、把标题总行数当成有记号的小节数，四轮均零写入；未跑状态查询、未重新生成计划、不下单、未 commit。
- [文档] strategy-compare-deck-known-issues.md 把「静默 except 四十余个」那句换成 2.97 的实测口径：全仓 2251 处 except 里无报告动作 1127 处（纯空体 0、仅返回 0、其它 1127），分布 329 个文件，审计脚本 30 处、runner 71 处；行数仍 70、七个标题与三要素三行、零反引号、零行尾空格保持，台账与代码零改动。
- [文档] strategy-compare-deck-known-issues.md 同步到 2.97：把两处台账规模从 3407 行 / 96 小节更新为 3457 行 / 97 小节，尾句的 2.96 改为 2.97；全文只这三处变化，行数仍 70、七个标题与三要素三行、零反引号、零行尾空格保持，台账与代码零改动。
- [测试] 全仓 except 普查：daily_stock_analysis 下 713 个 py、2251 处 except，按子句体有无报告动作分四类（有报告 1124 / 纯空体 0 / 仅返回 0 / 其它 1127），无报告动作合计 1127 处；跳过纯注释语句后再分类为纯空体 0 / 仅返回 0 / 其它 1127；审计脚本 30 处、runner 71 处。
- [文档] strategy-compare-deck.md 新增 2.97「全仓 except 普查：无报告动作 1127 处，四十余这个数在两种口径下都对不上」：给出扫描范围、四类拆分、前八名文件、两个常被引用脚本的处数、跳过注释后的再分类，以及四条结论（四十余两种口径都对不上、两个脚本也解释不了、静默主要是「有语句但无报告」而非空体、该改的是措辞而不是代码）。
- [chore] 明确本轮边界并记明前两支判红的原因：只读文本、不做语法树解析、窗口最多六行、注释行在主口径里被当作语句、未看调用方兜底、未判有意吞掉、未扫其它语言；一支把静默定义成体里只有空语句并要求该数为正（实测零处，同族第十七次），另一支按分隔符取相对路径时命中盘符那一层的同名目录、所有文件键多一层前缀，导致审计脚本与 runner 处数读成零（同族第十八次），本轮改成从工作区根算相对路径并与另一份记录互校；未跑状态查询、未重新生成计划、不下单、未 commit。
- [文档] strategy-compare-deck-known-issues.md 同步到 2.96：把两处台账规模从 3365 行 / 95 小节更新为 3407 行 / 96 小节，尾句最近一轮收在 2.95 改为 2.96；全文只这三处变化，行数仍 70、七个标题与三要素三行、零反引号、零行尾空格保持，台账与代码零改动。
- [测试] 量清那份 .trae 方案文档里残余的旧 L 行号：共 39 处（区间 18 处、单值 21 处），分布在 9 个小节、21 个不同行上；已换锚的第 66 / 76 / 80 行旧记号已归零，故 2.95 只做完了三处动作项，整份文档未收口。
- [文档] strategy-compare-deck.md 新增 2.96「那份 .trae 文档里还留着三十九处旧 L 行号：已换锚的只有三行，分布落在九个小节」：给出文档规模、旧记号形态拆分（区间与单值）、九行按小节聚合表、三行已换锚行现状表，以及三条结论（换锚只开了一个头、残余多为当时在哪儿的历史引用、改法现成可套用）。
- [chore] 明确本轮边界并记明连续两支零写入的死因：只读那份文档、未改它；只扫 L 前缀形式、未扫裸数字；只统计形态与归属小节、未逐条判历史引用；未重测 runner 现址（沿用 374 记录）；一支把自校验门槛写死为事实闸不少于 15 条而实际 14 条，另一支又把上一轮必须为绿当成判据而那一支本来就是红的（同族第十五次），本轮改成按实测条数取宽松下界、红过的轮次按红且可复现判；未跑状态查询、未重新生成计划、不下单、未 commit / tag / push。
- [文档] strategy-compare-deck-known-issues.md 同步到 2.95：把「3328 行、94 个小节」与「3328 行 / 94 小节」两处规模更新为 3365 行 / 95 小节，尾句「最近一轮收在 2.94」改为 2.95；全文只这三处变化，行数仍 70、七个标题与三要素三行、零反引号、零行尾空格保持，台账与代码零改动。
- [测试] 量清 .trae 方案文档那两处 L 引用的真实对象：文档第 66 行与第 80 行引的是 runner 源码行号（不是台账行号），两个区间是 2270-2273 与 2237-2269（另加第 76 行的 1335-1352）；六个锚点里 4 个找到、2 个连字面形态都已不存在，找到的 0 个在区间内、4 个已漂走。
- [文档] strategy-compare-deck.md 新增 2.95「.trae 那份方案文档引的不是台账行号：它引 runner 源码行号，六个锚点全已漂走」：给出文档规模、两行原文、三个区间的源行标、六行锚点对照表（声称区间 / 现址 / 判定）、四行漂移量表，以及三条结论（对象记错、漂移已大到不能改数字、正确改法是换稳定锚；该目录未入库故改它只影响本机）。
- [chore] 明确本轮边界并记明前几轮的三处判据错：只读，未改那份 .trae 文档、未改 runner、未改台账本体；锚点只量全文首次出现处；两个未命中的锚点只判形态已变、未逐处追写法；三个区间各只取首个；前一轮把区间先后写反且把「六个锚点全部能找到」当成必真，上一轮又把「一页结论行数」读成上一轮事实里根本没写的键、并把基线哈希末位写错，两轮都因此误红并触发整轮回滚，本轮一律现测且把基线常量本身写进事实；未跑状态查询、未重新生成计划、不下单、未 commit / tag / push。
- [文档] strategy-compare-deck-known-issues.md 关掉一格：把「审计脚本里还有七处引用同一份任务日志的判定没有逐一复核取向」那条改为已核结论——八处出现里 1 处是常量定义、7 处是消费者且全部回溯到顶层函数，全文取真返回为 0，含通过判定的仅 1 处且同窗就写着缺失告警，故无一处把日志缺失当通过；行数仍 70、七个标题与三要素三行、零反引号、零行尾空格保持，台账与代码零改动。
- [文档] strategy-compare-deck-known-issues.md 同步到 2.94：把「3292 行、93 个小节」与「3292 行 / 93 小节」两处规模更新为 3328 行 / 94 小节，尾句「最近一轮收在 2.93」改为 2.94；全文只这三处变化，行数 70、七个标题、三要素三行、零反引号、零行尾空格均保持不变，台账与代码零改动。
- [测试] 量清任务日志那八处引用的判定取向：审计脚本里任务日志常量出现 8 行，其中 1 行是模块级定义（第 28 行）、7 行是消费者且全部能回溯到顶层函数；全文取真返回计数 0，含通过判定的窗口只有 1 处且同窗就写着告警分支（缺失/无记录 -> WARN），另有 4 处窗口带异常处理、2 处带存在性守卫，故没有一处把日志缺失当成通过。
- [文档] strategy-compare-deck.md 新增 2.94「任务日志那八处引用逐处核过：七处消费者读不到就报警，没有一处把缺失当通过」：给出脚本规模、出现数与定义/消费者拆分、四类窗口计数、八行逐处对照表（引用行、所属函数、类型、窗口特征），以及四条结论（这格是数错口径而非有问题、没有一处把缺失当通过、可与 2.93 那格一并从待办划掉、本轮零改动并留快照备复原）。
- [chore] 明确本轮边界并记明上一轮零落地的死因：只读审计脚本、脚本一行未动；窗口取该行前 3 行到后 12 行而非整函数；未跑审计脚本本体（会读数据写报告）；「四十余个静默 except」是另一口径（全文件范围），本节只核任务日志附近 4 处；上一轮把模块级常量定义也当成「必须回溯到函数」来数，量出 7 / 8 判红，本轮改成「定义 1 + 消费者 7」并以等式为判据；未跑状态查询、未重新生成计划、不下单、未 commit / tag / push。
- [文档] strategy-compare-deck-known-issues.md 更正两处并按现状同步：一是「两条 docker 测试只在本机红」那条原记的死因「本机无 POSIX」与实测不符——本机其实有 sh（Git 自带的 sh.exe），真正的原因是这文件六项平台守卫全为 0、两个失败用例都靠伪造的 POSIX 命令（chmod 755 那条在测试文件第 126 行附近）驱动入口脚本再断言日志存在，故改成实测描述并给出两条可执行处置；二是规模数字从 3257 行 / 92 小节同步到 3292 行 / 93 小节、尾句「最近一轮收在 2.92」改为 2.93。
- [chore] 一页结论本轮另补一条把 CLAUDE.md 收口：磁盘那 9 字节内容就是 AGENTS.md、与 git 里 mode 120000 的 blob 逐字符相同、git status 对该文件零输出，属 Windows 上符号链接检出为普通文件的常规形态；页面 69 行到 70 行，七个标题与三要素三行、零反引号、零行尾空格保持，台账与代码零改动。
- [测试] 量清两条本机常红的 docker 测试死因：tests/test_docker_entrypoint.py 共 230 行 / 11 个用例 / 3 个辅助函数，六项平台守卫 token 全为 0（skipif=0、platform=0、sys.platform=0、os.name=0、shutil.which=0、pytest.mark=0），本机 pytest 为 rc=1、九过两红；红的两条都靠伪造的 POSIX 命令驱动入口脚本并断言日志文件必须存在（第 189 行与第 213 行，伪造命令的 chmod 在第 126 行），另九条是纯文本与配置断言。
- [文档] strategy-compare-deck.md 新增 2.93「两条本地红灯量到底了：它们缺平台守卫，不是代码坏了」：给出测试文件规模、用例与辅助函数数、六项守卫 token 逐项计数、本机 sh 路径与 rc、pytest 摘要与两条具名失败、两个辅助函数与两个失败用例的行号顺序、收集输出的行数与计数行，以及四条结论（环境差而非代码坏、守卫为零因此处置有两条可执行路、CLAUDE.md 那格可关掉、顺带修掉自己两处误判）。
- [chore] 明确本轮边界并记明上一轮两处判据错的修法：只读，未改测试文件、未改入口脚本、未改 workflow；未在 CI 或容器里复跑这两条；未逐行读入口脚本判断分叉点；未验证加守卫后的通过率；上一轮把已经红过的 344 轮当成全绿去要求（应要求其为红且可复现），又把「收集输出只打计数行」当成按正斜杠匹配的解析 bug（真因是命令行 -q 与 addopts 叠加成双 quiet，计数行未取到数字），两处都改成实测算出的判据；处置方向（加守卫改测试、或本机按组排除）留待操作员定；未跑状态查询、未重新生成计划、不下单、未 commit / tag / push。
- [文档] strategy-compare-deck-known-issues.md 正文补到当前现状：在「仍然开着的事」之前新增一节「选债链路这十节的结论（2.83 至 2.92）」，共 17 行——一句话结论（真链闸序下五季末闸 23 / 10 / 11 / 3 / 5，四格低于候选下限 15，与四个现金季度和「已 4 个季度」逐格对上）、八行对照表（参数块、七道闸、额外四个形参走默认值、中位数闸把五季从 46/20/22/6/10 收到 39/17/17/6/6、评级口径零翻转、快照精确按日取行、调度来自价格面板、每季只判定一次）与一句收口；原第 4 至 6 节顺次改为第 5 至 7 节，标题各恰好 1 行。
- [chore] 明确本轮边界并记明前两轮零写入的死因：只改一页结论，台账与代码零改动（台账仍是 3257 行 / 92 小节、末节为 2.92）；第 339 轮把尾部空行折叠、第 340 轮反向多补一个换行，两轮都因此把行数对不上而整轮写回；本轮改为「只做 join、不追加换行」，并新增两条红线：原文必须能由逐行 join 复原、期望行数必须等于 52 加 17；未跑探针、未跑状态查询、未重新生成计划、不下单。
- [文档] strategy-compare-deck-known-issues.md 同步到当前现状：把「最近一轮收在 2.82」改为 2.92，并把两处台账规模从 2726 行 / 82 小节更新为 3257 行 / 92 小节（新增两节对应的行数与小节数）；全文仅这三行变化，行数 52、小节 6、三要素三行与零反引号保持不变。
- [chore] 说明本轮只做编号与规模同步：一页结论的正文结论仍停在 2.82 时代，2.83 至 2.92 这十节的要点尚未压进去，需单独一轮处理；本轮未动台账、未动代码、未跑探针、未跑状态查询、不下单。
- [测试] 量清评级口径差：静态表按品种取最后一条非空评级、当日行取当日评级，两者在五个季度首日逐条相同（相同 421/384/352/311/298、不同 0/0/0/0/0、翻转 0/0/0/0/0、缺失 0/0/0/0/0），六条链末值三对逐值相同（46/20/22/6/10、39/17/17/6/6、23/10/11/3/5），两个口径的中位数 5 / 5 格相同；静态表覆盖 853 个品种，行序与日期序不一致 0 个。
- [文档] strategy-compare-deck.md 新增 2.92「评级口径量完了：静态取最后一条非空与当日取值，在五个季度首日一字不差」：给出静态覆盖与行序结论、五日四列（相同／不同／翻转／缺失）对照表、六对末值对照表、两个口径的中位数逐日对照表，以及四条结论（口径差机制成立但零影响、零影响原因可查、2.91 结论三关掉但真链仍只有 4 格低于下限、下一步只剩收尾）。
- [chore] 明确本轮边界并记明上一轮零写入的死因：只读、未跑回测、未改任何代码；静态评级表按分组取末条语义逐行重建、未真正调用 pandas；只核评级一个静态字段，上市日／到期日／规模未讨论；只核这五个日期；价格与溢价率两字段的空值处理未核；上一轮取行号时事实键位读偏一位（该读第五、六、七、九条，读成第四、五、六、八条），把一次正确的落盘判成红，本轮改为逐键取并加互校。
- [文档] strategy-compare-deck.md 新增 2.91「快照是精确日期切片：时间戳那格也被划掉了，新提出的是静态字段广播」：把 core/panel.py 整份读完（126 行、1 个类、7 个 def），抽出快照块（第 94 到 111 行、18 行）并核五个证据子串（归一化、索引判定、按日取行、空返回、静态左连接），再做十三项 token 普查（回溯填充 0/0、按位置取行 0、按标签取行 2）。
- [文档] 结论落成四条：快照是精确日期切片、无最近可用日回退（故「无计划」不来自当天没数据）；第 96 行的归一化到日把 2.87 的「时间戳」候选划掉；矩阵只装价格与溢价率两个字段（第 20 行），评级等走「按品种取最后一条非空值」的静态表并在快照时左连接（第 106 行那一处判断），故快照里的评级不是当日值；四个候选两划掉、一已读、一新提出，问题从「链路莫名丢数」收窄到静态字段口径。
- [chore] 明确本轮边界并记明上一轮零写入的死因：只读、未跑回测、未改任何代码；未核长表行序（静态表取的是行序最后一条非空而非日期最大）；未核五个季度首日的评级在两种口径下是否真的不同；其余静态字段是否也该逐日未讨论；第 332 轮正文里那个以索引行样式开头的表格行被索引计数器数成索引行（全篇 92 对小节 91），整轮写回，本轮改名并新增「新段落里此类行必须为 0」红线。
- [测试] 照真链闸序重跑五个季度：A 链（旧序、不含中位数）46/20/22/6/10 与 B 链（中位数在 v2 之前）39/17/17/6/6 均逐值复现旧记录（各 5 / 5），说明探针与旧轮同口径；真序 T 链末值为 23/10/11/3/5，五个日期里 4 个低于候选下限 15（2026-01-05=10,2026-04-01=11,2026-07-01=3,2026-10-08=5）。
- [文档] strategy-compare-deck.md 新增 2.90「照真链闸序重跑：五格里有四格掉到候选下限以下」：给出三链末值对照表、真链逐闸八列表、两个口径的中位数逐日值（B 链 142.3790/149.0915/141.4500/146.4950/136.6000、真序 137.6250/140.9715/138.0825/127.0525/136.1190）与八个锚点行号，并把 2.88 结论四那格落差收口——真序下 2025-10-09 之后连续四季全部不足下限，与下发件「已 4 个季度」及记录里的四个现金季度逐格对上。
- [chore] 明确本轮边界：只读、未跑回测、未改任何代码；价格硬顶未设值故未纳入；中位数按偶数取中间两数均值手算、未调用 pandas 的 median；rank_buffer 默认为零未参与；缩量分支未触发；本轮只证明「按当前代码的闸序四季确实不足 15」，不能反证那些季度真的无可投标的；未跑状态查询（会写盘）、未重新生成计划、不下单。
- [文档] strategy-compare-deck.md 新增 2.89「池规模分支读完了：它只把五道闸交给池子，另外三道在更早的地方」：把 picks.py 里池规模下限那一段连同前后两段读透——池子函数在第 30 行（签名 12 行、体 47 行、体内闸相关 12 行），池子构造调用第 223 到 230 行只传 5 个参数名，打分选债调用第 235 到 243 行（目标函数体内定位，全文首现在第 142 行属另一个函数）传 6 个，池规模比较在第 231 行且为严格小于（该行不含小于等于），v2 三道闸在第 208/211/215 行、全部早于池子调用。
- [文档] 结论落成四条：池子不是第二实现而是同一函数的第一段（七道闸 = v2 三道 + 内部四道）；转股价值、剩余期限、价格硬顶在两次调用里都是 0 次，因为它们已提前改写 table、再传就是重复过滤；比较是严格小于，所以 17 与 15 之间不是边界问题；真链闸序是 v2 → 评级 → 溢价率 → 中位数 → 上市天数，而 2.87 的 B 链把中位数放在 v2 之前，中位数一旦移动被砍的债就换人，下一轮照真序重跑五个日期即可判定。
- [chore] 明确本轮边界并记明上一轮零写入的死因：只读、未跑回测、未改任何代码；池子函数只读到签名与体内闸相关行，未逐行读排序与去重写法；打分函数口径未读；回撤中位数带内的缩量分支默认不触发、未验证；快照实现只知位置；上一轮按全文首现找打分调用、命中另一个函数里的同名调用（第 142 行）而目标函数体内在 235 行，导致整轮零写入，本轮改为区间限定并加首现对照。
- [文档] strategy-compare-deck.md 新增 2.88「调度来自价格面板：四个季度这个数字也有了出处」：读完 compute_cb_target_weights（签名第 35 到 53 行、体 59 行、体内闸与调度关键字 18 行），给出十个锚点的行号与原文——取子矩阵、日期取面板索引、季度键、按季取最小交易日、排序成 schedule、top_n 加 rank_buffer、as_of 等于该季首日、单季取快照、季度差现算、过期判定；并用主表独立算出五个季度各自的首个交易日，与 2.87 回放用的五个日期逐日对照（5 / 5 同日）。
- [文档] 补上「已 4 个季度」的算式：季度序号用年乘四加季零基，8107 减 8103 等于 4，大于一触发写出口的让位现金分支，与下发件 no_action_reason 里那句话一致；并写明调仓日取决于价量面板有无数据、不取决于交易所开不开市，每季只算一次是季度键只有一个值的结构结果。
- [chore] 明确本轮边界：只读，未跑 --show-status（会写盘）、未重新生成计划、未实跑调仓、不下单；picks.py 里池规模下限分支所用的池子口径未读，因此 2026 年一、二季度复制出 17 与 17 只却记成无计划这一格仍未闭合，只把范围收窄到那段分支；季度首日对照只覆盖 2025Q4 与 2026 年四季；本轮把季度对照改成先算后累加、并把检查调用计数从 0 起算与结构值 80 对齐。
- [测试] 把中位数闸补进逐闸回放并做双链对照：A 链（不含该闸）在五个日期上逐值复现上一轮的 46/20/22/6/10（5 / 5），证明探针与六个阈值同口径；B 链（溢价闸之后插入中位数闸，位置依据第 74 行在前、第 77 行在后）末闸为 39/17/17/6/6，逐日比 A 链少 7/3/5/0/4 只。低于候选下限 15 的日期数两链相同（都是 2 个），因此该闸能把池子收紧，却不足以解释那三个季度的无计划。
- [文档] strategy-compare-deck.md 新增 2.87「把中位数闸补进回放：A 链忠实复现，B 链收窄却没解释掉那三个季度」：给出十四项汇总事实、五日双链与差值的对照表、7 行带过滤字样注释的行号与原文、中位数两个口径（过闸池与当日全池）的逐日数字，以及四条结论（探针忠实、闸在砍但不够、上一轮假设方向对量级不对、落差须先读函数体而非继续加闸）。
- [chore] 明确本轮边界：只读，未跑回测、未改任何代码；中位数按偶数取中间两数均值手算，未调用 pandas 的 median；过闸池中位数虽与源码位置对齐，但未逐行核该处是否还有别的预过滤；无计划的真实成因未定，本节只排除中位数闸这一个候选；并记明上一轮取注释行按行首匹配、漏掉四个前导缩进导致整轮零写入，本轮改为先去首尾空白再判，同时把事实闸前移到正文构建之后、逐值比对改为按基线切段现算。
- [文档] strategy-compare-deck.md 新增 2.86「额外闸都传了，但下发链路只展开参数块」：按「同一条 def 的括号深度归零且行尾冒号」抽出 compute_cb_target_weights 的签名（第 35 到 53 行、19 行、签名内必含 min_candidates），逐个解析 11 项默认值，并与 2.85 实测的调用块（第 86 到 100 行、13 个参数名、缺项清单为空）对照，得出「传了但入口没赋值、值由函数签名兜底」这一层落差。
- [文档] 记明四道额外闸的默认值（max_price_median=True、max_price=None、回撤中位数上界=None、下界=None），并据此判断中位数闸在实盘链上开着、2.85 那组末闸存活数 46/20/22/6/10 属不含该闸的上限；同时给出该闸在 picks.py 的实现行（第 77 行、按 exact 命中、本文件提到该参数 14 处）与上下文。
- [chore] 明确本轮边界：只读，未跑回测、未重跑复现、未改任何代码；中位数闸砍掉的具体只数未计算（须按日重算主表）；四个额外闸在别处是否有其它入口启用未查；compute_cb_target_weights 的函数体只读签名、未逐行核它如何继续下传；未动下发件与账本（只读）、未跑状态查询、不实跑调仓、不下单。
- [文档] strategy-compare-deck.md 新增 2.85「参数块不是整条链：真正执行选债的函数在 picks.py，签名里还有几道闸」：先把函数块按「括号深度归零且行尾冒号」与「零缩进定义」两步判边界（第 154 到 248 行、共 95 行，签名 16 行、体 79 行），再只对函数体数闸（命中 29 行，分类计数见正文），并逐一核对参数块里没有的四个形参（价格中位数、价格上限、回撤中位数上下界）。
- [文档] 记明上一轮那三条红的错因：沿用「零缩进即块结束」这条经验，但该函数签名跨 16 行、收尾右括号就在零缩进，块长在第 169 行即断，只记成 15 行、关键字只数到 5 个；与 307 轮数错括号、309 轮数错段位、312 轮把包目录当文件读同属「未核实的前提当规则」；修法是两步判边界并把块长写进红线。
- [chore] 明确本轮边界：只读，未跑回测、未重跑复现、未改任何代码；四个额外闸是否被调用方真正传入未验证，因此不判断它们实际砍掉多少；函数体全文未逐行引用（只打印签名全文与体尾八行）；未核 experts.py 里那条并行实现；存活数取自上一轮同一份主表只读探针；未动下发件与账本（只读）、未跑状态查询、不实跑调仓、不下单。
- [文档] strategy-compare-deck.md 新增 2.84「候选漏斗的入口：参数块、过滤链模块与五个季度的债池规模」：按圆括号、方括号、花括号一起计深度抽出选债参数块（第 55 到 63 行、共 9 行、块内 6 行带数值、min_candidates 1 行、PICK_PARAMS 全文件 5 次），定位过滤链模块 quant_research/quant_research/backtest/two_stage.py（311 行、3 个函数、关键字命中 5 行），并把五个季度的债池规模列成表（行数 421/384/352/311/298，溢价率不大于 40 的参考行数 284/235/204/126/125）。
- [文档] 更正上一轮的抽取失败：参数块首行是 dict 圆括号，而深度计数器只认花括号，深度立刻归零、块长被记成 1 行并判红；本轮改为三种括号一起计数，并把「块长大于 5 行」写进红线。同一轮其余判据全绿、五个代码与四个文档轮内哈希未变，说明那是程序自身的问题、不是仓库问题。
- [chore] 明确本轮边界：只量入口、未逐闸回放过滤链每一步的剩余数；「溢价率不大于 40」只是规模参考、不是脚本里的闸值；参数块按行抽文本未做语法解析；季度数字取自上一轮只读探针、本轮未重跑；未跑 --show-status（会写盘）、未重新生成计划、未实跑调仓、不下单；一页结论仍落后一节须单独同步。
- [文档] strategy-compare-deck.md 新增 2.83「模拟盘为什么一直空仓：候选不足，不是数据缺口」：给出十五项汇总事实、五行现场证据、四条定位到的脚本行与状态查询三行原文，判据（下发件须写明过期原因、主表最新日须与下发件末端同日、min_candidates 与「无选债计划」文案须定位到、304 与 305 两轮现场证据须同时成立、结构量只与事实文件互校不写死绝对条数、引用闸两核），并写明更正上一轮那处误判与「候选为什么长期不足」尚未逐层量。
- [文档] 记明 --show-status 属会写盘入口：跑一次即重写下发件（生成时刻变为 2026-11-19T15:52:46、哈希 6b717284e796fcbf 到 ef42859727e1157f）与 paper 目录（签名 14d813923b1d64a6 到 fdcd49073135865a）；不跑它则一个字节不动。以后量只读事实只读文件，跑入口须先记前后哈希。
- [chore] 明确本轮边界：只读、未跑状态查询（避免再次写盘）、未重新生成计划、未实跑调仓、不下单；候选不足的成因未逐层量；四个缺席日期取自上一轮输出原文未逐一回放；coverage 只看顶层键与总数；下发件与 paper 目录轮内是否被定时任务改写只作观察不作红线；一页结论已落后一节须单独同步。
- [文档] 更新一页「对比盘已知问题与结论」到覆盖 2.74 至 2.82：六个章节结构不变，数字全部现测——台账 2726 行 82 小节、审计脚本 930 行 80 处检查、runner 3441 行、测试 139 行 7 个用例；新增一条更正的旧说法（日志读不到时报通过也算合理降级，已由 2.82 改为告警），并把「审计脚本里另有七处引用同一份任务日志的判定未逐一复核取向」列进仍然开着的事。
- [修复] 审计脚本「runner 日历兜底」在日志缺失或读失败时改为告警：插块由 19 行增至 24 行（加成功标记与一条 elif 分支），脚本由 925 行增至 930 行、检查调用由 79 处增至 80 处。同轮实测：日志正常时与改动前逐行差异 0 行（行为未动），日志指向不存在的文件时该条由通过转告警、原文为「日志缺失；今日兜底状态无法确认」，夹具态通过 14 / 告警 12。
- [测试] 补踩两条此前未覆盖的缺失分支：runner 路径指向不存在文件时，那条检查正确转告警并带「缺失」（夹具 A 通过 17 / 告警 9）；日志常量指向不存在文件时，改动前该条仍报通过（原文只带「日志缺失」四字），并与另几条共用该常量的检查一起造成 6 行差异、其中 2 处通过转告警。两份复制件各只改一行，跑完即删并用存在性检查确认。
- [文档] strategy-compare-deck.md 新增 2.82「日志缺失也报通过：两条没踩过的分支踩掉，再改掉其中一条」：给出十五项汇总事实、8 行引用日志常量的行号与原文、夹具与打补丁后的五处差异逐行原文、四条结论与边界，判据里把「日志正常时输出一字不变」列为证明无副作用的关键一条；并记明一页结论已落后两节须单独同步、审计脚本行数已变（此前各节所记 925 行为改动前基线）。
- [测试] 两条新检查（runner 交易日门、runner 日历兜底）的告警分支首次各踩一次：把审计脚本复制成同目录副本、只改两行（日志常量指向今日含两条兜底告警的假日志、runner 路径指向不含那行调用的假 runner），复制件 925 行、逐行只差 2 行；夹具态退出码 0、输出 31 行，两条检查各恰 1 次且均为告警——门那条报「会话判定未接交易日判定」，兜底那条报「今日日历兜底 2 次」并带出夹具标记（读到 2 次而非 3 次，证明按日期过滤生效）。清理后副本、夹具、字节码三处均确认不存在，开工时复核也不存在；原脚本再跑一次两条都回到通过分支。
- [文档] strategy-compare-deck.md 新增 2.81「把两条新检查的告警分支各踩一次：夹具复制的第二次应用」：给出十五项汇总事实、两条检查的夹具态与原脚本态原文对照、判据（复制件逐行只差两行、两处锚点各自唯一、夹具态两条各恰一次且为告警、兜底须带出次数与夹具标记、清理结果以「上一轮记录」加「本轮开工实测」并列核验而非程序自算哈希、再跑原脚本须全为通过、引用闸两核），并写明 runner 文件缺失与日志文件缺失两条分支仍未覆盖、一页结论已落后一节。
- [chore] 明确本轮边界：只改两行、夹具日志只 4 行而非真实尾部四千行规模；未验证脚本放到别处的情形；未在真实撮合轮次里验证；本轮未改任何生产文件（审计、runner、真源模块、测试、下发件轮内哈希未变）；runner 文件缺失与日志缺失两条分支未覆盖；一页结论未同步更新；未动下发件与账本（只读）、不实跑调仓、不下单。
- [文档] 更新一页「对比盘已知问题与结论」到覆盖 2.74 至 2.80：重写六个章节（一句话现状 / 代码层面发生过什么 / 已更正掉的四项旧说法 / 仍然开着的五件事 / 卡在决定上的四件事 / 工作区与维护口径），数字全部现测——台账 2643 行 80 小节、审计脚本 925 行 79 处检查、runner 3441 行、测试 139 行 7 个用例；并把「真源不必新建」「接线不等于收敛」「空目标是设计分支」「会话判定与日历无关」四条旧说法逐条更正。
- [chore] 工作区再次清点：122 个条目（已修改 94、未跟踪 28），按目录分文档 55、脚本 6、测试 7、工作流 6、quant 18、仓库内其他 6、仓库根其他 24；建议分三批提交（文档与治理、脚本、其余），本轮仍未执行任何 commit、tag 或 push。
- [改进] 审计脚本新增「runner 日历兜底」检查项：在第 870 行起插入 19 行，读计划任务日志尾部 4000 行，统计今日出现「交易日历获取失败」的条数——大于 0 记告警并带上最后一条原文，否则记通过并附尾部行数与按日匹配结果。脚本由 906 行增至 925 行、检查调用由 77 处增至 79 处（两条分支每轮只走一条），py_compile 返回 0，实跑退出码 0、输出 31 行，该检查项恰 1 次且为通过：✓ runner 日历兜底: 尾部 4000 行，按日匹配=True；今日未观察到兜底（日志 26805 行、该告警全文 33 次、今日 0 次）。
- [文档] strategy-compare-deck.md 新增 2.80「让报告说出 runner 那条日历兜底今天有没有被触发」：给出二十三项汇总事实、插入块十九行逐行原文与行号、判据（插块须逐字在位、下一行去空格比较须仍是写出调用、改动前不得已存在同名检查、插块专用前缀改动前须为 0 次、行数与调用增量均由插块数组数出、索引行三路计数须同时等于小节数、编译失败即写回备份、引用闸三核），并写明这条检查读的是日志文本而非运行时状态、只读尾部 4000 行是成本与覆盖的折中。
- [chore] 明确本轮边界：只加一条检查、只读日志尾部 4000 行；按子串匹配（日志文案改动会失配）；「今日」以日志行是否含当日日期串为准、不解析时区；告警分支本轮未走到（今日 0 次）；审计脚本行数已变、此前各节所记行数为改动前基线；账本由收盘定时任务在轮内重写、只作观察；未动 runner、未改真源模块、未动下发件、不实跑调仓、不下单。
- [改进] 审计脚本新增「runner 交易日门」检查项：在第 859 行起插入 11 行，先读 runner 源码确认会话判定仍调用交易日判定（静态防回退），再用审计自己的判定算出今日答案并一起报出；文件缺失或判定未接时记告警。脚本由 895 行增至 906 行、检查调用由 74 处增至 77 处（三条分支每轮只走一条），py_compile 返回 0，实跑退出码 0、输出 30 行，该检查项恰 1 次且为通过：✓ runner 交易日门: 会话判定已接交易日判定；今日交易日=True。
- [文档] strategy-compare-deck.md 新增 2.79「让审计报告自己说出 runner 那道门今天怎么判」：给出十八项汇总事实、插入块十一行逐行原文与行号、判据（插块须逐字在位、下一行去空格比较须仍是写出调用、改动前不得已存在同名检查、行数与调用增量均由插块数组数出、索引行三路计数须同时等于小节数、编译失败即写回备份、引用闸三核），并写明这条检查是静态确认而不是运行时证明、当日答案来自审计自己的判定路径。
- [chore] 明确本轮边界：只加一条检查、判定口径未变；不 import runner（避免拉起执行脚本），只做源码子串确认，改名而语义未变会误报告警；当日答案不是 runner 的实际返回值；未在真实撮合轮次里验证；三条分支本轮只走到「已接」一条；审计脚本行数已变、此前各节所记行数为改动前基线；账本由收盘定时任务在轮内重写、只作观察；未动 runner、未改真源模块、未动下发件、不实跑调仓、不下单。
- [改进] runner 的会话判定不再只看星期几：第 372 行那处「是周末就返回否」换成「不是交易日就返回否」，即改调 is_exchange_trading_day。等长替换、行数不变（3441 行），py_compile 返回 0，两个测试文件一次跑 53 通过 / 0 失败。三日期探针（10:00）：普通交易日 True 不变、周六 False 不变、2026-10-01（工作日但国庆休市）由 True 翻成 False——这是 B 三步里唯一一次真正改变行为的改动，也是第一次不需要为行号引用补口径附注的一步。
- [文档] strategy-compare-deck.md 新增 2.78「会话判定不再只看星期几：B 的最后一步行为改变」：给出十二项汇总事实、三个日期的前后对照表、四条结论与边界，判据（函数定义须唯一、旧行归零新行恰一、行数增量须为 0、编译与 53 个用例、三格探针须两不动一翻转、引用闸两核），并写明 B 三步已走完而兜底仍开着三件事——两条路都不通仍按工作日放行、日历数据只覆盖到 2026 年 12 月 31 日、审计报告里没有一行反映这道门是怎么判的。
- [chore] 明确本轮边界：只换了一行，未动 15:00 到 15:10 收盘处理窗那段；未在真实轮次里跑过（探针只调这一个函数、只取 10:00 一个时刻）；未在本层验证 tushare 与本地同时不可用的表现；节假日只测了国庆一天；未改审计脚本、未改真源模块、未动下发件与账本（只读）、不实跑调仓、不下单。
- [测试] 新增 daily_stock_analysis/tests/test_deck_runner_calendar.py（139 行、7 个用例、源码零反斜杠）：首次覆盖 runner 的 is_exchange_trading_day 三条路径——本地日历给真、给假、命中缓存，本地不可用回退 tushare 开除、休市，以及两条路都不通时回落为工作日（该兜底是 2.76 记录的已知边界，此用例把它钉住）。既有 46 个用例测的是 src/core/trading_calendar.py，不是这个函数；一次跑两个文件 rc=0、通过 53（期望 53）、失败 0。全部离线：两个外部依赖用 sys.modules 里的假模块替掉，tushare 路径的 .env 指向临时目录。
- [文档] strategy-compare-deck.md 新增 2.77「给 runner 的交易日判定补单测：三条路径首次被覆盖」：给出十五项汇总事实、七个用例与路径断言的对照表、判据（用例数由源码数出、通过数须等于新用例数加既有 46、失败须为 0、必须有一条缓存命中用例、引用闸两核），并把「同一文件两种数法给出 0 与 46」写进结论——上一轮正是按行首直配去数才对一份已全绿的测试判红删除。
- [chore] 明确本轮边界：只覆盖三个日期与三条路径，未覆盖 tushare 返回空表、字段缺失、超时；用例把两个 import 换成假模块，未验证真实包行为；未在 CI 上跑（只本地跑这两个文件）；生产代码零改动、runner 仍是 3441 行；未动下发件与账本（只读）、不实跑调仓、不下单。
- [改进] runner 的交易日判定改为先问本地交易所日历（XSHG），失败才回退 tushare：在第 2005 行附近插入 8 行本地尝试（成功即写缓存并返回），docstring 首行按行内替换改为「优先本地交易所日历，不可用时回退 tushare」，原 tushare 段一字未动（含 token 解析与 except 兜底，缓存写入仍在）。runner 由 3433 行增至 3441 行，py_compile 返回 0，既有 46 个交易日用例仍全绿（rc=0、通过 46）。三条路径实测：正常态 2026-10-01=False、屏蔽本地日历后 2026-10-01=False（回退生效）、本地与 tushare 同时屏蔽后 2026-10-01=True——最后这条兜底未改，属已知边界。
- [文档] strategy-compare-deck.md 新增 2.76「runner 改成先问本地日历：8 行改动与三条路径实测」：给出十三项汇总事实、插入行逐行原文与行号、四条结论与边界，判据（插块逐字在位、docstring 已换、tushare 段仍在、编译与 46 用例、三条探针各 3 值且正常态与兜底态在国庆那天必须不同、引用闸两核），并声明 runner 行号自本节起整体加 8、列出受影响的带行号引用处数。
- [chore] 明确本轮边界：屏蔽本地日历与屏蔽 tushare 均靠把模块置空来模拟，未模拟超时、空表、字段缺失等真实故障；三条探针只覆盖三个日期；只验证返回值、未验证缓存与日志等 side effect；未在 tushare 真不可用的环境下跑完整轮次；本轮未改任何代码（runner 改动属上一轮），未改真源模块与审计、未动下发件与账本（只读）、不实跑调仓、不下单。
- [测试] 审计脚本「交易日历降级」提示的告警分支首次验到：把审计脚本复制成同目录副本、只把日历 import 那一行换成主动抛错，夹具态退出码 0、该检查名恰 1 次且为告警，原文 ⚠ 交易日历降级: 本地日历不可用 13 次，按工作日放行: RuntimeError('PROBE270_CALENDAR_DOWN'...；清理后复制件已删除、原脚本哈希回到 8a31a81b16a132c1，再跑一次回到通过分支（✓ 交易日历降级: 本地日历可用）。上一轮因把锚点写成「字符串出现次数」而判红（该 import 行全文出现 2 次），本轮改用「上一行是 try、下一行是 import pandas」的唯一标识。
- [文档] strategy-compare-deck.md 新增 2.75「告警分支验到，以及真源模块自己也 fail-open：B 的路线据此改写」：给出二十四项汇总事实、真源入口函数逐行原文、判据（锚点唯一性、复制件逐行只差一行、两份脚本各自再跑一遍的分支归属），并把路线从「让审计与 runner 都改调真源模块」改为「让 runner 也优先走本地包、tushare 只作后备」——理由是实测该入口在缺依赖与出错时都返回真（return True 共 3 处），接线过去只会把降级点挪个地方、让提示永久显示通过。
- [chore] 明确本轮边界：夹具只验证告警分支的可见性，未验证降级时业务判断是否仍按工作日放行；复制件只改一行、未验证脚本放到别处的情形；真源模块只读了入口函数与映射行；「runner 改走本地包」是实测推出的方向，未写代码、未评估性能与缓存影响；未改 runner、未改真源模块、未动下发件与账本（只读）、不实跑调仓、不下单。
- [修复] 审计脚本把交易日历的静默降级变成报告里的一行：日历不可用时原本直接按星期几放行、报告里毫无痕迹，现改为在放行前把降级次数与异常类型记进模块级标记，并在写出报告前新增「交易日历降级」检查项——降级为 0 记通过、大于 0 记告警并带上次数与原因。判定口径零变化（分支末尾仍按工作日放行），脚本由 881 行增至 895 行、检查调用由 72 处增至 74 处；py_compile 返回 0，实跑退出码 0，输出 29 行中该检查项恰好 1 次：✓ 交易日历降级: 本地日历可用。
- [文档] strategy-compare-deck.md 新增 2.74「把交易日历的静默降级变成报告里的一行」：给出二十项汇总事实、三处插入位置的逐行原文与行号、判据（三处锚点各自唯一且顺序正确、日历 except 行改以「下一行是按星期几放行」为锤、行数与调用增量均由补丁数组长度算出、编译失败即写回备份、引用闸三次核），并写明真正的收敛尚未发生——审计与 runner 都还没引用既有真源模块。
- [chore] 明确本轮边界：只改审计脚本三处、只加可见性，判定结果零变化；告警分支本轮未被走到、未验证；未改 runner、未改真源模块、未动下发件与账本（只读）、不实跑调仓、不下单；脚本行数已变，此前各节所记行数为改动前基线，本节不再逐节回补；行号锚点只对当前这份文件成立，再改动须重新量。
- [文档] 新增一页「对比盘已知问题与结论」：把 strategy-compare-deck 第 2.49 到 2.73 节的实测结论压成七条结论、四条已定事项与四条待定事项，并登记进文档索引，让「当前卡在哪、哪些已定」一页看完，不必翻两千多行台账。
- [chore] 工作区待提交改动清点：git status 共 120 个条目（已修改 94、未跟踪 26），按目录分文档 54、脚本 6、测试 6、前端 0、工作流 6、quant 18、dsa 其他 6、仓库根其他 24；建议分三批提交（文档与治理、脚本、其余），写这一页之前未执行任何 commit、tag 或 push。
- [测试] 2.72 新提示项的四条分支首次逐个走通：把审计脚本复制成同目录副本、只改写其中一行使其指向夹具，复制件与原脚本行数相等且逐行比对只差 1 行；夹具四态实跑结果为缺失 WARN（rc 0）、坏 JSON WARN（rc 0）、空目标 WARN（自述原因带出 true）、非空 PASS（数量报出 true），四态合计命中 4 / 4。清理后复制件、夹具目录、字节码三处均确认不存在，原脚本哈希 c46a59b9a1763550 到 c46a59b9a1763550 未变，再实跑原脚本该提示仍恰 1 行且为 WARN。
- [文档] strategy-compare-deck.md 新增 2.73「验证新提示项的四条分支：复制脚本、单行重定向、夹具四态」：给出十五项汇总事实、四态该提示原文表、判据（复制件行数与逐行差异、状态取自运行输出、四态期望由夹具内容推出、三处清理用存在性检查、末次再跑原脚本并核哈希），并写明这条提示的边界（只判 targets 键数是否为零，不判权重、不判 blocked 与 manual_review、不判过期天数）与仍存在的自指缺口。
- [chore] 明确本轮边界：复制件与真源同目录，故其余路径解析与原脚本一致、其他检查行为未受影响，这也意味着未验证「脚本放到别处会怎样」；夹具只造四态最小样本；只解析该提示那一行；复制件与夹具为本地草稿目录里的一次性产物、已确认删除，若中途中断可能残留（名字固定）；未改判定脚本本体（哈希自证）、未改 runner、未动下发件与账本（只读）、不实跑调仓、不下单。
- [改进] 判定脚本新增「下发件目标」提示项：在第 828 行插入 16 行，读取 quant_research/output/paper_tracking/current_plan.json，按 targets 键数分四支——非空记通过并报数量、为空记告警并带上文件自述的 no_action_reason、文件缺失记告警、解析失败记告警（空目标是 2.70 定性的设计分支，故一律不判失败）。脚本由 865 行增至 881 行、main 结束行由 833 增至 849、结构上检查调用由 68 增至 72，三项增量分别等于补丁行数与补丁内调用数；py_compile 返回 0，实跑退出码 0，输出 28 行中该提示恰好 1 行且带告警：⚠ 下发件目标: 目标为空: 计划过期：最新调仓 2025-10-09 距 PIT 末端 2026-11-18。
- [文档] strategy-compare-deck.md 新增 2.72「把空目标写进判定脚本」：给出十七项汇总事实、补丁逐行原文与行号、四条结论与边界，并把 2.71 的「零代价」校准为「带行号指针确实全在插入点之前，但『脚本多少行』这类当轮测量值会被插行改旧，故补口径附注声明基线变更」；同时给 2.71 补一条口径附注（1 条）。
- [chore] 明确本轮边界：只插一条提示、只读一次下发件，未新增定时任务、未改审计其他检查；插入点只验证一个位置；形参个数按签名数逗号得出、以「补丁传参个数等于该实测值」交叉兜底；实跑只覆盖「目标为空」一条分支，缺失与解析失败未覆盖；只做 py_compile，未跑完整 ci_gate 与离线套件；这条提示本身没有第二道检查确认它存在，删掉它审计仍会全绿，属已知自指缺口；未动下发件与账本（只读）、不实跑调仓、不下单。
- [测试] 判定脚本引用写法普查与插行代价实测（修上一轮只认冒号式的判据）：脚本 865 行，检查函数定义第 37 行、main 第 256 行，check 调用 68 处（通过 17 / 告警 38 / 失败 13，相加等于调用数），最后一条调用在第 827 行、候选插入点第 828 行；全仓 136 个 md 里该文件名出现 33 次，其中解析出带行号引用 2 处、其余 31 处（相加等于出现次数），各写法计数之和 33 亦等于出现次数，只认冒号式时命中 0 处；引用分布 2 个文档、最大目标行第 79 行，插入点之前不受影响 2 处、之后会顺移 0 处。脚本里 current_plan 出现 1 次、paper_tracking 1 次、simulation_ledger 0 次、targets 1 次。
- [文档] strategy-compare-deck.md 新增 2.71「给判定脚本加一条空目标提示行之前：先量清它被引用时到底用什么写法」：给出十八项汇总事实、写法普查表、带行号引用逐处清单（文档 / 出现行 / 目标行区间 / 写法）、脚本对下游文件与字段的出现次数表，判据（三桶之和等于调用数、各写法计数之和等于出现次数、解析出的引用等于两桶之和、插入点等于最后一条调用行加一），并把「上一轮为什么算成 0 处」按实测算清。
- [chore] 明确本轮边界：只扫深度四层内的 md（跳过依赖、缓存、本地草稿目录）；写法分类按出现处之后的字面片段判断，跨行或另起一行的写法会漏计，带行号引用数取下界；区间只取首尾两数、中间未展开；插入点只比较一个候选；三桶按行内字面分类，状态由变量表达时记进通过桶，故告警与失败数为下界；关键词只按字面匹配、次数不等于真的读了那份文件；本轮未改判定脚本、未改 runner、未改任何引用、未动下发件与账本（只读其值）、不实跑调仓、不下单。
- [测试] 下发件空目标由「未定性」定性为「设计分支」，并修掉上一轮两处测量错：文件 12 行、顶层键 10 个、schema cb_current_plan_v2、targets 为 dict 且键数 0、blocked 与 manual_review 各 0 与 0 个键；文件自述原因「计划过期：最新调仓 2025-10-09 距 PIT 末端 2026-11-18 已 4 个季度——按让位现金处理，等待新目标」（63 字），按脚本同一季度口径独立算得 latest_rebalance 到 pit_end 相差 4 个季度，把该数字放回原文检索命中 T，自述与独立计算互证。脚本侧：export_current_plan 第 390 行起、签名收尾第 396 行、函数体到第 481 行（85 行整段 dump），块内空目标分支第 427 行、真正写盘第 475 行、原因拼装第 468 行、季度差阈值第 408 行，季度差函数第 380 行。目录内 4 个文件（json 1：非空 0、为空 1、失败 0；非 json 3），两条恒等式均成立；上一轮把「三桶之和等于文件总数」当判据、还把块尾按第一个顶格行判，故一处报红、四个定位落空。
- [文档] strategy-compare-deck.md 新增 2.70「下发件目标为空：原因写在文件里，是一条设计好的让位现金分支」：给出二十项汇总事实、目录内文件清单、四条关键行原文（空目标分支 / 写盘 / 原因拼装 / 季度差阈值）与季度差调用点，判据（全部只读、季度差按脚本口径独立复算并回原文检索互证、块尾取下一个顶格定义后整段 dump 定位），并把真正的缺口改写为「目标空了以后没人会知道」——判定脚本里目前没有一条检查读该文件的 targets 长度。
- [chore] 明确本轮边界：只读，未改 quant 侧任何文件、未重跑定时任务、未回放当次运行；季度差算到季度未到日；原因原文只做字面检索、未判其语义完整性；目录扫描深度限 2；「判定脚本没有检查读 targets 长度」是按检查清单人工比对得出、未做自动化证明；给审计加提示行属改判定脚本、须单独一轮；未改判定脚本、未改 runner、未改任何引用、未动下发件与账本（只读其值）、不实跑调仓、不下单。
- [修复] 更正 2.69 落盘时引入的索引前缀副作用：该节对照表有两行以「竖线加 2.67 结论行」开头，被「全篇以竖线加 2. 开头的行数」当成了索引行，使全篇计数 71 与区域内 69、小节 69 不一致（越界 2 行）。已把两行行首改为「前节结论行」，并新增一条口径附注：索引行此后只在索引区域内数、全篇前缀计数只作旁证。修后全篇 69、区域内 69、小节 69 三者相等，越界行 0 行；小节数不变（69），行数 2113 → 2114。
- [修复] 更正 2.68 落盘后那条自校验红的口径：判据要求「被改掉的原句在全篇归零」，而 2.68 正文必须引用原句说明改了什么，于是必然残留 1 处。改为按小节归属计数（2.67 及更早须为零、引用它的 2.68 与 2.69 允许出现），并另加一条独立核验——直接检查 2.67 结论行是否含改正后措辞、是否仍含原句。实测段外残留 0 处、2.67 行含改正后措辞 true、仍含原句 false。
- [测试] 记录一次外部状态变更并重设比较基线：下发件 current_plan.json 由上上轮的 0fd7218cc53d3701 变为 6b717284e796fcbf（终点 2026-11-17 → 2026-11-18、目标数 4 → 0、结构 object、418 字节），账本由 98c328cae658eb22 变为 81f971b1d7db5cec（92816 字节）；两份文件本轮内哈希未变，故此后「五个文件哈希未变」只在轮内比，跨轮比会把定时任务的重写误报成回归。触发者未追查，不在本轮范围。
- [文档] strategy-compare-deck.md 新增 2.69「2.68 那条红是判据口径写宽了；顺带记下一次外部状态变更」：给出原句命中按小节归属的分布、新旧判据对照、两份下发文件的旧新哈希与结构变化，并用资产校验的函数体把 2.68 那条「三例 0/3」的结论收窄为「闸的语义是单侧加不跟踪」，而不是「闸没有内容」。
- [测试] 资产校验的负向对照由 1 个方向补到 3 个，全部只动不入库的本地镜像目录、每例跑完立刻复原并核回哈希：缺名字（把镜像技能目录挪到本地备份再挪回，复原后哈希 6b8ccb75db2565eb → 6b8ccb75db2565eb 相同 true）退出码 0、内容差异（给镜像副本的 SKILL.md 追加一行再按原字符串写回，字节复原 True）退出码 0、多出名字（造目录再删，removed True）退出码 0，对基线 0 咬住 0 项；三例做完再跑基线退出码回到 0。另读脚本函数体列出 ensure_symlink / ensure_copilot_entry / ensure_instruction_files / ensure_skill_files / ensure_gitignore_rules 与 _symlinks_disabled 的起始行，替代两个需要动被跟踪文件的方向。
- [修复] 更正 2.67 末尾一处取数错误：该句原写「共 0 条门禁」，实际那轮跑的是 6 条（五道文档门禁加资产校验）。错因是把结论字符串在门禁循环之前拼好，取到的是空数组长度；本轮把该处改为「共 6 条门禁」，并记下这条教训——结论里的数字必须在验证跑完之后才取。
- [文档] strategy-compare-deck.md 新增 2.68「资产校验的负向对照补到三个方向：它咬住 0 项」：给出三方向的基线/对照退出码与复原核查表、九项汇总事实、函数体检查项表、判据（复原靠哈希与逐字节比对、三例做完再跑基线闭环、两个需动真源的方向改为读函数体），并按实测算出「它对哪一类不一致敏感、对哪一类不敏感」的边界结论。
- [chore] 明确本轮边界：只探三类不一致且集中在同一镜像目录内；未探整目录缺失、技能内单文件缺失、AGENTS 与 copilot 内容漂移；两个方向因需动被跟踪文件而改用读函数体，那种证据只说明脚本写了什么、不说明真跑时会怎样；本轮创建的两个本地目录（备份与探测）都在不入库路径、已确认删除，若中途中断可能残留，名字固定便于清理；未改任何被跟踪资产、未建软链接、未动 CI、未改判定脚本与 runner、未改任何引用、未动账本与下发件、不实跑调仓、不下单。
- [测试] 资产校验脚本首次做「验证验证器」：脚本 151 行、函数与类定义 11 处、显式退出出口 1 处、含 FAIL 字样 0 处、含 OK 字样 1 处；基线实跑退出码 0、输出 2 行、首行 [ai-assets] OK。负向对照（在本地忽略目录里造 zz_probe_tmp 后立刻删除）得退出码 0、复原后 0、探测目录已确认删除 True，是否咬住=false。四件关系同时独立复核：CLAUDE.md 索引 120000 但工作区为普通文件 9 字节、AGENTS.md 与 copilot 镜像 内容不同、技能镜像 3 对 3（同名 3）、忽略规则命中 2 / 1；脚本对前两类差异均不判失败。
- [文档] strategy-compare-deck.md 新增 2.67「验证验证器：资产校验到底判什么，以及它会不会真报错」：给出九项脚本与对照事实、五件关系的独立复核与脚本结论并列表、判据（对照可逆且删后验证复原、不预设对照一定失败、四件关系全部独立测量），并就地更正 2.66 关于「仓库侧没接」的判断——ci.yml 里资产校验出现 1 次且与文档检查同在一个 ai-governance 块内，仓库侧本已接入，缺口只在我自己的每轮矩阵。
- [chore] 本轮把资产校验并入每轮门禁（门禁条数由五变六），属自身验证口径变化、不改仓库；明确边界：负向对照只探了一个方向（镜像多出名字），未探缺名字与内容差异与软链接类型被改坏；探测目录为本地忽略目录里的一次性产物、已确认删除，名字固定便于残留清理；脚本判定逻辑靠结构行与关键词推断、未逐行读实现；未改任何资产文件、未建软链接、未动 CI、未改判定脚本与 runner、未改任何引用、未改任务边界、未动账本与下发件、不实跑调仓、不下单。
- [测试] 规则第 2 节要求的 AI 协作资产校验首次实跑，并量清它本该守住的关系：脚本 151 行、退出码 0、输出 2 行（首行 [ai-assets] OK）；CLAUDE.md 的 git 索引模式为 120000，工作区里却是 普通文件（9 字节、内容 AGENTS.md）；AGENTS.md（321 行、595e2fbf00607c1f）与 copilot 镜像（51 行、49fd97222e52a588）不同；.claude/skills 3 个与 .agents/skills 3 个、同名 3 个、镜像一致；.claude/reviews 1 个文件，忽略规则提到 .agents 2 次、提到 reviews 1 次；git 跟踪的技能与指令文件 7 个（instructions 3 个）。CI 侧按缩进解析出 10 个 job，ai-governance 存在（runs-on ubuntu-latest、块内 23 行、文档检查 3 处、资产校验 1 处），全文件文档检查 3 次、资产校验 1 次。
- [文档] strategy-compare-deck.md 新增 2.66「AI 协作资产校验：规则里要求、执行链里缺席，以及它本该守住的四件关系」：给出十六项汇总事实、逐 job 的行范围与块长与三类命令计数表、判据（两条独立证据交叉判 CLAUDE.md 身份、整文件哈希比镜像、按缩进解析 jobs 块并双向计数），并把处置分两层写清（流程侧并入每轮验证矩阵 / 仓库侧提进 CI 的 ai-governance job）留待决策。
- [chore] 明确本轮边界：只读与实跑，未改任何资产文件、未建或重建软链接、未动 CI、未同步镜像目录；关键词覆盖是字面匹配、不等于真校验了内容；git 索引模式与工作区类型在 Windows 未开启软链接支持时本就会分歧，本节只记录分歧未判定谁对；copilot 镜像与 AGENTS.md 行数不同不构成违规（规则允许镜像或分层补充），只给数与哈希；技能只比一级目录名；reviews 只数文件数；并记下上一轮两处判据写法错误（job 名用整行相等比、把带缩进的写法漏成 0；instructions 后缀切片取错长度、把它算成 0），本轮改为按缩进解析与按后缀长度切片；未改判定脚本、未改 runner、未改任何引用、未改任务边界、未动账本与下发件、不实跑调仓、不下单。
- [测试] 长期挂着的那两条 docker entrypoint 失败首次从登记变成实测，并量清 POSIX 依赖、平台守卫与 CI 执行面：本机平台三元组 win32 / nt / Windows，bash 解析到 D:/Git/bin/bash.EXE、chown 解析到 D:/Git/usr/bin/chown.EXE、os 是否提供 geteuid 为 no；tests 目录 323 个 py 文件里 2 个含 POSIX 特征，1 个带平台守卫、1 个不带（不带的即被点名文件，含 chown yes、含 bash yes、含 skipif no，测试函数 11 个）；当场实跑该文件得失败 2 条、通过 9 条，失败两条正是长期挂着的那两条；ci.yml 共 10 个 job、1 个提到 pytest，job 级 runs-on 共 10 条（ubuntu 8、windows 1、macos 1、其他 0），跑 pytest 的 job 落在 ubuntu 的为 quant-tests（1 处）、落在非 ubuntu 的为 无。
- [文档] strategy-compare-deck.md 新增 2.65「那两条 docker entrypoint 失败：量清平台、守卫覆盖面与 CI 上的实际执行面」：给出十四项汇总事实表、逐 job 的 runs-on 与 pytest 提及行数表、无守卫文件清单、判据（平台只读三元组、POSIX 按八词匹配、守卫按六词匹配、CI 按 jobs 块逐 job 解析、测试只取汇总行与 FAILED 名单），并写清三条处置路径（加平台守卫 / 本机排除该组 / 明确接受常红两条）的代价、留待决策。
- [chore] 明确本轮边界：关键词匹配不是导入分析，守卫桶是上界、无守卫桶是下界；job 级 runs-on 只取该行原文、矩阵里用变量替换的写法未展开；只扫 tests 目录；未逐条读断言；未改任何测试、未加任何守卫、未动任何断言；并记下上一轮的闸把「含 POSIX 特征的文件数」写成不小于三（实测 2 个）、属判据手写下界，本轮改为两桶之和须等于总数；未改判定脚本、未改 runner、未改任何引用、未改任务边界、未动账本与下发件、不实跑调仓、不下单。
- [修复] 更正 2.64 落盘时引入的两处格式副作用：其一，节内一张事实表的行首写成「竖线加 2.63」，被小节索引计数当成索引行，使全篇计数 65 与小节数 64 不一致（已把行首改为「前一节点名那处（2.63）」，改为只在索引区域内计数并复核：全篇 64、区域内 64、小节 64 三者一致）；其二，异常分支逐字原文那行末尾残留空格（dump 的末尾空行留下的分隔符），令 git diff --check 退出码为 1（已去掉尾随空格并注明末尾空行已省略，行尾空格数归零）。两处均原地更正，小节数不变（64）、文档行数只增一条附注（1922 → 1923）。
- [修复] 更正 2.63 的一处误判，并改掉本轮把 docstring 当证据的做法：2.63 据 runner 第 3011 行的 weekday 语句写成「runner 侧那套判定没走日历」，本轮把调用链解析进来后实测该函数（L3002|wt=0|wi=1|src=delegate:is_exchange_trading_day）weekday 全为循环上界、判据零次，来源经委派落在交易日历那一路，故该概括对 runner 整体不成立（runner 自己就有 6 个直接读 tushare 交易日历的函数、另 11 个委派）。同时上一轮判据在函数体内找字符串、命中的是第 1997 行的 docstring，本轮改为整段 dump 定义块、只按实际 except 分支的 return 语句判方向，实测为「异常分支内不出现 return」。全量清单：两文件共 21 个交易日相关函数（runner 16 / 判定脚本 5）、调用点 47 处，五路来源 2 / 6 / 11 / 2 / 0（相加 21 等于清单数，委派解析 2 轮）。
- [文档] strategy-compare-deck.md 新增 2.64「把「今天开不开市」全量清点一遍，并更正 2.63 的一处误判」：给出十二项汇总事实、21 个实现的行数与解析后主来源与调用点表、异常分支逐字原文与判据（缩进块加关键词加一层委派解析、异常方向只按 dump 出的 return 语句判），并量清两处真实风险——运行时段闸在 2026 年 19 个休市工作日按 10:00 时刻返回真 19 次，而判定脚本日历函数同期返回真 0 次。
- [chore] 明确本轮边界：结论基于缩进块与关键词匹配加一层委派解析而非真实控制流分析；委派只解析本文件内同名函数；tushare 交易日历那几套需网络未实跑；只覆盖 2026 年；运行时段闸按切体执行；异常分支方向只按 dump 区间内的 return 判，若方向来自更外层装饰器则本测不覆盖；未改判定脚本、未改 runner、未改任何引用、未改任务边界、未动账本与下发件、不实跑调仓、不下单。
- [测试] runner 侧交易日判定首次量化：runner 全文 3432 行里，与交易日相关的行命中 80 处，引用判定脚本的位置仅 0 处；那处纯工作日判断在第 3011 行所在的 _is_week_first_trading_day。用 XSHG 逐日问 2026 全年得 242 个交易日、261 个工作日，其中 19 个工作日并不开市；把 runner 那套逻辑逐日套上去，一致 0 天、不一致 19 天，而判定脚本那个带日历的函数在同一批日子上返回真 0 次。
- [文档] strategy-compare-deck.md 新增 2.63「runner 侧那套交易日判定：它不读日历，任何法定假日都算开市」：给出 runner 命中行原文表、纯工作日判断落点、2026 年真日历口径与逐日对照结果，并把「统一口径」的两条路径（让 runner 复用判定脚本的函数 / 抽成独立模块）的代价写清、留待决策。
- [chore] 明确本轮边界：只按关键词命中行定位、未做控制流分析，判断是否真决定主流程只按所在函数与上下文推断；只覆盖 2026 年，越界年双方都无法判准；两套实现之外是否还有第三套（workflow 或 shell 里的日期判断）未扫；未改判定脚本、未改 runner、未改任何引用、未改任务边界、未动账本与下发件、不实跑调仓、不下单。
- [测试] 交易日历 fail-open 的后果首次量化：覆盖末端 2026-12-31、实测当日距末端 42 天；用判定脚本里同一个日历（XSHG）逐年对照 2016 至 2026，实测工作日但不开市的日子合计 198 个、每年平均 18 个（最少 16、最多 20），这些日子在越界后都会被回退当成交易日；越界日期 5 个里有 5 个让日历库直接抛越界异常，而那个函数仍给出可判定结果（4 个工作日返回真，取用方式 IMPORT、导入守卫 YES）。调用点 4 处，回退本身在第 48 | r... 行。
- [文档] strategy-compare-deck.md 新增 2.62「交易日历的 fail-open：越界后每个「工作日但不开市」的日子都会被当成交易日」：给出逐年对照表（2016 至 2026 共 11 年、合计 198 个）、越界日期实测表、判据（同一日历逐年问、函数体按导入或原样切出执行），三条结论，并把三种修法（随包节假日表 / 越界报未知 / 冻结在覆盖末端）的代价写清、留待决策。
- [chore] 明确本轮边界：逐年对照只覆盖 2016 至 2026，越界年无真值可比；函数若走切体执行则与模块内其他全局状态的耦合未验证；调用点按源码文本统计；三种修法未试用，本轮不改代码；未改判定脚本、未改任何引用、未改任务边界、未动账本与下发件、不实跑调仓、不下单。
- [测试] 新工具等价性首次在真实文档上验证：用 2.60 固化的围栏切分、token 抽取、形态分型重扫 58 份 md，与 2.58 记下的两组数逐格比，十二格全等（token 总数 15320、围栏内 361、围栏外 14959；不剥围栏 212 / 106 / 169 / 63，剥围栏 212 / 106 / 169 / 63）。期望值从 2.58 表格按行解析、不手写常数；另验两条自洽（两口径四数相同、围栏内外合计等于总数），白名单仍按多后缀行自动取（75 行、53 个后缀）。
- [文档] strategy-compare-deck.md 新增 2.61「用新工具重扫一遍：与 2.58 的双口径逐格对上」：给出十二格逐格对照表（2.58 记载 / 新工具实测 / 一致）、判据（期望解析自 2.58、实测由工具独立算出、另加两条自洽检查）与结论，并再次确认那批关键引用一条都不在代码块里。
- [chore] 明确本轮边界：新工具用路径拼接与归一化、原临时脚本用绝对路径解析，容器内绝对路径一类写法两者都判不存在但机制不同；白名单取法未变，若改取法等价性须重验；工具仍未纳入流水线；2.58 及前面各节数字按原样保留；未改判定脚本、未改任何引用、未改仓库内任何 py 源码、未改任务边界、未动账本与下发件、不实跑调仓、不下单。
- [测试] 把 2.51 至 2.59 这串复查里反复重写的四个口径固化成工具（追加 66 行，本地产物目录里的工具文件由 80 行增至 144 行）：围栏切分、token 抽取带行号、形态六型分型、闸快照三元组。四例镜像 4/4——围栏外两行与围栏内三行切分正确、token 两个且行号 1 与 3 对齐、别名与产物都归真路径类而网址归网址类、快照原样返回三元组；独立编译返回值 0。这三个口径分别对应 2.58 漏剥围栏、2.56 靠形态规则误定性、以及每轮手抄闸汇总数。该工具不进仓库、不进流水线。
- [文档] strategy-compare-deck.md 新增 2.60「把这次复查的漏步固化成工具：围栏切分、token 抽取、形态分型、闸快照」：给出四个函数与各自对应踩过的坑、追加前后行数、编译与四例镜像结果、闸基线，并写明工具落本地产物目录不进仓库、围栏只认行内三反引号、分型只看形态不判语义等边界。
- [chore] 明确本轮边界：工具不进仓库不进流水线；围栏四反引号与行内嵌套会判错；token 抽取不处理转义反引号；分型只看字符形态；快照只包一层调用；前面 2.51 至 2.59 的数按原样保留，本节不重算不改写；未改判定脚本、未改任何引用、未改仓库内任何 py 源码、未改任务边界、未动账本与下发件、不实跑调仓、不下单。
- [测试] 2.57 留下的两条真候选已逐条定性：扫两个项目全部 py 文件（824 个，深度六、跳过 vendor 与产物缓存目录）找文件名生产者，再查所在目录是否在磁盘上。实测 data/screening/hotspots.json 生产者 6 处、所在目录在=true，判定 运行期落盘引用：py 里有生产者；data/stock_list_a.csv 生产者 6 处、所在目录在=true，判定 运行期落盘引用：py 里有生产者。三桶合计 2 / 0 / 0，可行动项 0 条。
- [文档] strategy-compare-deck.md 新增 2.59「最后两条真候选的定性：有生产者还是纯示例」：给出两条引用的行号、生产者处数、所在目录存在性与三分判定，并把整条链的收敛路径（212 → 106 → 63 → 56 → 18 → 2 → 可行动 0）连同两次口径纠正（2.58 推翻围栏假设、2.52 把不存在的路径包进反引号使未解析数 3 顶到 6）一并写下。
- [chore] 明确本轮边界：生产者只按文件名匹配、同名不同文件的误关联无法排除；只扫 py，未扫 shell、PowerShell、Notebook 与 workflow 里的落盘路径；目录存在性只看上一级；本节只判这两条，前四节分类结论按原样保留；未改判定脚本、未改任何引用、未改那两份 quant 文档、未动账本与下发件、不实跑调仓、不下单。
- [测试] 补上引用粗扫漏掉的一步并重算：判定脚本先用围栏正则（第 29 行定义、第 38 行替换应用）把代码块整段剥掉再找引用，而 2.51 至 2.57 的粗扫从未剥围栏。同一批 58 份 md、15320 条 token 做两遍：不剥围栏复现 含斜杠非白名单 212 / 本地不存在 106 / 真路径类 169 / 真路径类不存在 63；剥掉围栏后为 212 / 106 / 169 / 63。token 落点：围栏内 361 条、围栏外 14959 条；两条真候选全部只在围栏内出现（0/2）。
- [文档] strategy-compare-deck.md 新增 2.58「围栏剥离：前面四节的数大半来自代码块，可行动项收窄到 63 条」：给出两种口径的四个数并列、围栏正则的定义与应用位置、扫描落点分布与两条候选的围栏归属，并说明前面几节数字按原样保留、本节只补口径并给重算值。
- [chore] 明确本轮边界：围栏按行内三反引号成对开关，四反引号围栏与行内代码里的三反引号会判错；只扫 docs 递归加根两个文件、未覆盖 quant 侧文档；围栏外剩 63 条未逐条判改文档还是补文件；未改判定脚本、未改任何引用、未改任务边界、未动账本与下发件、不实跑调仓、不下单。
- [测试] 2.56 留下的「像路径十八条」已再拆一层：先原样复现前两轮的数（含斜杠非白名单 212、其中不存在 106、真路径类 169、真路径类不存在 63，祖先链/同名文件/皆无 = 0/7/56，五十六条里别名 7/像路径 18/其余 31），再对这十八条按运行期产物与占位写法依次判定，实测产物 15 条、占位 1 条、其余 2 条，三桶合计 18 等于十八。
- [文档] strategy-compare-deck.md 新增 2.57「那十八条像路径的引用：多数是运行期产物，本就不该入库」：给出三桶条数与逐桶样例（原样、不加反引号以免再给引用闸喂新路径）、判据与规则顺序，并把可行动集合从「一百零六条不存在」一路收到「2 条真候选」。
- [chore] 明确本轮边界：产物判据靠后缀与目录名，非标准目录下的产物会被漏到第三桶；占位判据只认几种大写占位串与星号省略号；三桶顺序固定、先产物后占位，带占位的锁文件会算进产物桶；未改判定脚本、未改任何引用、未改任务边界、未动账本与下发件、不实跑调仓、不下单。
- [测试] 2.55 留下的「坏引用候选五十六条」已再分一次型：先原样复现上一轮的数（含斜杠非白名单 212、其中不存在 106、真路径类 169、真路径类不存在 63，祖先链/同名文件/皆无 = 0/7/56），再对那 56 条按「含六位数字段或交易所后缀」与「首段命中仓库已知顶层目录」依次判定，实测代码别名连写 7 条、像路径 18 条、其余 31 条，三桶合计 56。
- [文档] strategy-compare-deck.md 新增 2.56「那五十六条坏引用候选：多数是代码别名连写，像路径的只剩一小撮」：给出三桶条数与逐桶样例（原样、不加反引号以免再给引用闸喂新路径）、判据与规则顺序，并把可行动集合从「一百零六条不存在」一路收到「18 条像样的路径引用」。
- [chore] 明确本轮边界：别名判据只看段内是否出现六位数字或交易所后缀，首段恰好等于已知目录名的标识符会被误归到第二桶，故第二桶是候选不是确证；只对那 56 条做本层分型；未改判定脚本、未改任何引用、未改任务边界、未动账本与下发件、不实跑调仓、不下单。
- [测试] 2.54 附记留下的「真路径类里六十三条不存在」已逐条定性：对这六十三条补两道检查——基准扩到文档所在目录及其全部上级目录加仓库根与两个项目根与 quant 内嵌包目录，再按文件名全仓扫描找同名文件（深度五、跳过产物目录、25 个候选文件名、命中 41 个文件）。实测祖先目录链可解析 0 条、仓库别处有同名文件 7 条、两者皆无 56 条，三桶合计 63 等于六十三。
- [文档] strategy-compare-deck.md 新增 2.55「真路径类里那六十三条：基准放宽与同名文件双查后的三桶」：给出三桶条数与逐桶样例（原样、不加反引号以免再给引用闸喂新路径）、判据（祖先链基准 + 同名文件全仓扫描 + 双项都不成立才判坏引用候选），并把「一百零六条不存在」收口为「其中 7 条能被更宽基准或同名文件解释、真正坏引用候选 56 条」。
- [chore] 明确本轮边界：祖先链只到仓库根、不进容器外路径；同名文件按文件名精确匹配、不做模糊与大小写折叠，故「同名」不等于「指对了那份」；全仓扫描深度限五；只对真路径类那六十三条做检查；未改判定脚本、未改任何引用、未改任务边界、未动账本与下发件、不实跑调仓、不下单。
- [修复] 更正 2.54 一处口径误读：该节把「含斜杠、后缀不在白名单」的 212 条 token 一律当路径引用去试存在性、得到 106 条找不到，读起来像「106 处坏引用」。本轮按形态重分这 212 条：斜杠开头带空格的命令式 4 条、斜杠开头无空格 9 条、含 URL 19 条、含占位符模板 9 条、含空格说明性 2 条、真路径类 169 条；106 条不存在项里命令式 4 条、斜杠开头无空格 9 条、含占位符 9 条、含空格说明性 2 条、真路径类 63 条。数字本身是实测的，缺的是形态限定，故保留原表、在 2.54 补一条附记更正读法；结论二、三不受影响。
- [测试] 引用闸的扩展名白名单首次量化（回答「未解析 3 是不是下界」）：从判定脚本含两个以上点号后缀的行自动取出 53 个后缀（第 20、29、30、34、43 行等 75 个多后缀行）；再扫我方范围 58 份 md 的 15320 条反引号 token，实测命中白名单后缀 975 条、不命中 14345 条，其中含斜杠但后缀不在白名单 212 条（按后缀规则永不检查）、无后缀的目录型引用 1477 条，前者里在四类基目录下都不存在 106 条。闸基线 docs=89 refs=516 runtime=101 skipped=246 unresolved=3。
- [文档] strategy-compare-deck.md 新增 2.54「引用闸的扩展名白名单：数据文件类引用根本进不了检查」：记录白名单来源与后缀清单、我方扫描规模与命中分布、永不检查的路径类条数与其不存在条数，并明确「未解析 3」的能力边界是代码与文档类引用、不含数据文件，扩白名单属契约变更须单独一轮并留回滚。
- [chore] 明确本轮边界：白名单从多后缀行自动取出可能混入噪声；「路径类」只按斜杠判定、纯文件名不计；明细只列前几条未逐条判该不该存在；扫描范围只含 docs 递归与根两个文件、未覆盖 quant 侧文档；未改 check_docs.py、未改任何引用、未改任务边界、未动账本与下发件、不实跑调仓、不下单。
- [测试] 2.52 留的「那三条引用该不该删」已按上下文判性质：对每条取所在行前后各 6 行窗口、匹配 19 个规划类标记，实测三条全部定位成功、其中 3 条窗口内出现规划类标记。逐条为 quant_research/HANDOFF.md 的 scripts/precompute_cb_union.py（第 172 行，标记 2 行）、quant_research/docs/ROADMAP-V2.2.md 的 scripts/build_adj_logs.py（第 52 行，标记 1 行）、quant_research/docs/ROADMAP-V2.2.md 的 core/promotion_gate.py（第 66 行，标记 1 行）。三条都能在原文里定位，且所在窗口内都出现规划类标记——这些路径不是写错的引用，而是文档在描述「计划中/尚未落地」的模块。按这个性质，正确处置是保留引用并标注待建状态，而不是删掉它们。
- [文档] strategy-compare-deck.md 新增 2.53「那三条引用该不该删：先看它们在说什么」：给出三条引用的行号与窗口内标记命中、判定（规划语境保留并标注待建 / 陈旧引用建议删除或改指真实文件），并说明处置均属改 quant_research 真源、须单独一轮并留回滚；本节与 CHANGELOG 特意不把这些路径放进反引号，避免再次把 --refs 的未解析数顶高（2.52 就是这样把 3 顶成 6 的）。
- [chore] 明确本轮边界：标记匹配是关键词式、可能把无关句子算进来，故「规划语境」是提示而非定性；只取 ±6 行窗口；未改两份 quant 文档、未删任何引用、未补那三个脚本、未改 check_docs.py、未改任务边界、未动账本与下发件、不实跑调仓、不下单。
- [修复] 更正 2.52 引入的一处指标回退：该节表格把三条引用 token 用反引号包起来，而 --refs 扫的正是反引号里的路径类引用，于是它把这三个不存在的脚本路径也算成新的未解析项，指标由 unresolved=3 / refs=516 变成 6 / 519。现按纯文本呈现这三个 token（内容、判定与结论均不变），实测回到 unresolved=3 / refs=516、全篇这三个 token 的反引号形态为 0 处、纯文本形态仍各在册；同时把「目录递归开始」补成「os.walk 目录递归开始」，让自校验的字面期望与正文一致。文件行数不变（1607 行）、小节结构不变（索引 52 对 52）。
- [测试] 2.51 留的「未解析 3 处」逐条落地定性，并推翻上一轮的错误猜测：上一轮（213）按「跨项目相对基准错位」写过一整节、被事实闸拦下；本轮把基准扩到 5 类（仓库根、daily_stock_analysis、quant_research、内嵌包目录、文档自身目录）并补一次按文件名全仓扫描（8 个候选目录、深度 3），实测零命中行 3/3、能扫到同名文件的行 0/3、同名文件共 0 个。三条分别为 quant_research/HANDOFF.md 的 scripts/precompute_cb_union.py、quant_research/docs/ROADMAP-V2.2.md 的 scripts/build_adj_logs.py、quant_research/docs/ROADMAP-V2.2.md 的 core/promotion_gate.py。三条引用在 5 类基准下一个都不成立（根、两个项目根、内嵌包目录、文档自身目录全不命中），按文件名全仓扫描（8 个候选目录、深度 3）也没有任何同名文件——它们不是「基准写歪」，而是文档指着三个仓库里根本不存在的脚本。
- [文档] strategy-compare-deck.md 新增 2.52「那 3 处「未解析」：多类基准全不命中，上一轮的猜测被数据推翻」：给出三条引用的逐行对照表（基准命中、同名文件位置、判定）、闸的根目录候选线索行与实际遍历行（第 195 行），并如实记下「上一轮那次红是定位器写歪而不是结论被证伪」以及「同轮输出里已有零命中的证据却被我当噪声跳过」。
- [chore] 明确本轮边界：只判存在性、不判引用是否指对意图文件；同名扫描只按文件名、深度限 3；未复算闸跳过的那 246 条里是否还有同类（若有则「未解析 3」是下界）；未改 check_docs.py、未改任何引用、未改任务边界、未动账本与下发件、不实跑调仓、不下单。
- [测试] 引用闸（check_docs.py --refs）首次逐项核对规模与口径：实跑 rc=0、汇总行 docs=89 / refs=516 / runtime=101 / skipped=246 / unresolved=3；该段明细行 3 行，原样摘录见下；判定代码在 scripts/check_docs.py（614 行）中 unresolved 命中 6 处（行 305、384、387、388、390、392）。另做一次独立粗扫：58 份 md、路径类反引号 2105 条、四类候选基目录下均不存在 60 条——口径不同，不与闸的 3 直接对齐。
- [文档] strategy-compare-deck.md 新增 2.51「引用闸的规模、口径与那 3 个未解析项」：记录五个汇总数、是否给逐项明细、判定代码位置，并明确「被跳过的 246 条里是否有坏引用仍未证伪」「粗扫噪声使其不能替代闸」两条边界。
- [chore] 明确本轮边界：只登记规模与口径，未改任何引用、未改 check_docs.py；精确定位那 3 处需复现闸的判定规则或让闸打印逐项明细，属下一轮；未改任务边界、未动账本与下发件、不实跑调仓、不下单。
- [修复] 更正 2.50「结论一」的取数缺失：该行原先把 WARN 正文截断到 36 字，正好断在「覆盖末端 2026-12-31 / 今日 2027-01-05 / 已越界 5 天」之前，导致最能证明翻红方向正确的关键串未进正文（同节表格那列截 58 字亦止于「已越…」）。现已按 209 轮探针输出原文整段嵌入该行（不截断），改写后该串全篇 1 处、§2.50 块内 1 处，文件行数不变（1568 行）、小节结构不变（索引 50 对 50）；「翻红分支」「ImportError」「RuntimeError」三处既有取数未被破坏。
- [测试] 「日历覆盖」检查的翻红分支首次实测（此前 2.42 标注为未验证）：把该检查块（审计第 541-557 行、17 行）原样切出、桩掉日历读取与覆盖天数差与 datetime 后跑 4 个夹具——区间内 PASS（正文「覆盖末端 2026-12-31 / 今日 2026-11-18 / 剩余 43 ...」）、已越界 WARN（正文「交易日历已过期，缺口告警会把法定假日当交易日；覆盖末端 2026-1...」）、读不到末端 WARN、读取抛异常 WARN；4 例均产出 check 调用、异常 0、检查名一致 4 例。未改系统时钟、未写任何文件。
- [文档] strategy-compare-deck.md 新增 2.50「「日历覆盖」翻红分支的实测：不必等日期也能验」：给出四个夹具的输入与报告原文、判据（切片定界 + 只桩三项 + check 桩捕获三参数），并明确该检查的能力边界（只看今天相对覆盖末端，越界后缺口判定失准由 2.47/2.48 的 fail-open 登记负责）。
- [chore] 明确本轮边界：夹具是桩，验的是分支逻辑而非真库的越界行为（真库越界已由 2.47 实测）；只覆盖 4 种输入，未覆盖末端与今日同一天的差 0 边界；未改任何 python 源码、未改任务边界、未动账本与下发件、不实跑调仓、不下单。
- [修复] compare_deck_audit.py 修掉「marks 最新」那条降级把失败理由报错的分支：原来日期解析失败只把 age_days 顶成 9999，正文就写成「距今 9999 天」，收盘后场景还会被前一条分支截走、写成「今日 mark 缺失」。改法是在 try 体内置 age_bad = False、except 体置 age_bad = True，并在 if/elif 链最前面插入 if age_bad: 分支、正文写「最新 mark 日期无法解析（按断供处理）」；其余四条分支与 age_days = 9999 均保留。文件由 860 行增至 865 行（净增 5 行），判定链现为第 275-292 行（18 行、5 个检查点）。同夹具重跑：今日/20 天前/12 天前三例语义不变，两个非法日期用例改为报无法解析、正文不再出现 9999。
- [文档] strategy-compare-deck.md 新增 2.49「修掉那个把解析失败报成断供 9999 天的分支」：给出改前（引自 2.48 同夹具）/改后五例对照表、改法说明、三条验证（探针 5 例 0 异常、6 个测试文件 196 passed / 0 failed、线上审计 rc=0、22 项 0 失败且新分支未触发 0 次），并注明净增 5 行后 except 由 277 移到 278、2.47 与 2.48 的行号以改动前文件为准。
- [chore] 明确本轮边界：只改这一处异常路径的文案，未动 fail-open 降级口径、未动缺口告警阈值、未改任何测试；线上只在正常路径跑过，「非法日期」的真实数据场景仍只有夹具证据；回滚方式是用 .scratch/compare_deck_audit.py.before-age-reason.bak 覆盖回脚本；未改任务边界、未动账本与下发件、不实跑调仓、不下单、不 commit/tag/push。
- [测试] 审计第 276 行那条 A 类处理器首次做行为取证：把该段 13 行原样切出、包一层函数后用 5 个夹具执行（今日、20 天前、12 天前、非法日期两种上下文），实测 5 例全部产出报告行、异常 0 例，状态依次 PASS / FAIL / WARN / FAIL / FAIL；正文依次为「2026-11-18 (1 条)」「2026-10-29 距今 20 天 (>15天断供)」「2026-11-06 距今 12 天」「2026-13-45 距今 9999 天 (>15天断供)」「2026-13-45，15:10 后今日 mark 缺失（收盘未完成）」。
- [文档] strategy-compare-deck.md 新增 2.48「唯一 A 类不是静默，是结论对、理由错」：记录五个夹具的输入与报告原文，指出该处理器每次都报状态、不属静默；真正的问题是失败理由被误指——解析失败在非收盘后场景被写成「距今 9999 天」，在收盘后场景被写成「今日 mark 缺失」；据此修正 2.47 的 A 类口径：A 应指「故障静默变成空结果」，本条属「故障被报成另一个故障」。
- [chore] 明确本轮边界：只切源码做夹具执行、未改文件、未改任何处理器；夹具只覆盖 5 种输入，未覆盖 marks 为空与其它畸形日期写法；改法（把哨兵值与失败理由分开、正文写「日期无法解析」，约两行）会改报告文案，须单独一轮并留回滚；未改任务边界、未动账本与下发件、不实跑调仓、不下单。
- [修复] 更正 2.47 两处取数与占位：一是第 376 行的判定被写成未替换的英文占位词（应为 C——该函数唯一写盘在第 311 行、位于其前，顺序上不可能被这条降级影响）；二是把重判集合写成 12 条，而实测量为 14 条（审计 8 条 + runner 6 条：113、117、123、132、3406、3419）。已按实测把占位词改为 C、块内两处计数改为 14 条，并同步更正本轮前述两条同一计数；重判结果 A/B/C = 1/4/9、下游写盘 1 条、仅上游写盘 5 条，与第 199 轮表格逐行一致。
- [测试] 静默处理器第三次归因：在 2.46 的「最小归责函数」之上再加位置条件——写盘必须在 except 之后。对已讨论过的 14 条（审计 277、376、470、601、709、711、731、733、runner 113、117、123、132、3406、3419）重判，A/B/C = 1/4/9；其中「有写盘但全在 except 之前」5 条，与存储只有「同处一个函数」这一点联系。审计第 376 行因此由 A 降为 C（该函数唯一写盘在第 311 行，位于其前）。
- [文档] strategy-compare-deck.md 新增 2.47「位置条件：写盘在 except 之前的不算「同函数含写盘」」：逐条列出 14 条的文件、行号、最小归责函数、下游与上游写盘数、是否显式交回与判定，并对唯一仍属 A 类的第 277 行做载荷链取证（except 体赋哨兵值 age_days，其后被引用 4 次，其中落在写盘语句窗口内 0 次），指出读失败在日志里无痕而替代值会随报告落盘。
- [chore] 明确本轮边界：只按行号顺序判断「写盘在 except 之后」，不追踪控制流跳转，故 A 类是「有可能影响」而非「必然影响」；本轮只读源码、未执行锁与账本路径、未改任何处理器、未改阈值、未改任务边界、未动账本与下发件、不实跑调仓、不下单。
- [修复] 更正 2.44 一处口径偏松：该节「本函数体含写盘」是只认列首 def 解析出来的，而审计脚本的 main 内部嵌着 5 个缩进定义的子函数，子函数里的 except 被一律算成 main 的。改为按最内层函数归属后，第 196 轮那 8 条（行 277、376、470、601、709、711、731、733）里同函数含写盘由 8 条降为 2 条，差 6 条；重判 A/B/C 为 2/1/5。2.44 的宏观结论（名字口径与写盘口径交集为 0）不受影响，但排序被改写。
- [文档] strategy-compare-deck.md 新增 2.46「归属粒度：嵌套函数让「同函数含写盘」虚高」：逐条列出 8 条 except 行的顶层归属、最内层函数、except 体首句、最内层是否含写盘与判定，说明顶层归属与最小归责单元的差别，并把它与 2.45 判出 A 类为 0 的成因联系起来。
- [chore] 明确本轮边界：只解析缩进 def，不处理类方法、lambda 与动态派发；「含写盘」只认六种字面形态；只读源码、未执行锁与账本路径；未改任何处理器、未改阈值、未改任务边界、未动账本与下发件、不实跑调仓、不下单。
- [测试] 静默处理器首次逐条评审（4 条最可疑：锁函数 113→B、117→B、123→B、132→C、主流程 3406→C、3419→C）：判据只用三件可核对的事实——except 体原文、其后同一函数是否还有写盘语句、是否显式 return 或 raise；结果 A 类（吞掉后继续走到写盘）0 条、B 类（显式交回）3 条、C 类（与存储无直接因果）3 条。这两条都不属 A 类：except 体显式交回或后续无写盘，因此「锁文件没写成却当成拿到锁」这一路径在本轮证据下不成立。这两条也不属 A 类：降级结果被显式交回，账本写入是否发生由调用方决定，可追踪性较好。
- [文档] strategy-compare-deck.md 新增 2.45「四条最可疑的静默处理器逐条评审：谁会让写入静默不发生」：记录 4 条的 except 体首句、后续同函数写盘与 A/B/C 判定，说明「同函数含写盘」与「该 except 与写盘相关」不是一回事，并把按名判风险失效的原因落到维度错位上（acquire_lock 名字不含旧风险词却被判 A，_calendar_last_session 名字含 calendar 却与写盘无关）。
- [chore] 明确本轮边界：只静态读源码、不执行锁与账本路径（执行会写盘）；「后续同函数含写盘」按 try/except 之后的同级语句判定，嵌套分支内的写盘不计，故 A 类是保守估计；不改任何处理器——补日志或改成失败即返回都会动今日告警与落账语义，须单独一轮并留回滚。
- [测试] 静默处理器第二次归因：把「可达写盘」拆成「本函数体内即含写盘字面量」与「经被调函数可达」两半。审计 15 个函数中 2 个含写盘动作、无痕 16 条（其中本函数体含写盘 8、经被调 0）；runner 122 个函数中 3 个含写盘动作、无痕 27 条（其中本函数体含写盘 2、经被调 2）；合计可达写盘 12 条、按名高风险 3 条、两者交集 0 条。
- [文档] strategy-compare-deck.md 新增 2.44「静默处理器的归因：按名字与按写盘可达是两张不相交的表」：记录两文件的函数数、无痕数、按名高风险数、可达写盘数及其「本函数体含写盘 / 经被调可达」拆分，指出按名判出的 3 条与写盘路径完全错开，并把逐条评审的起点从 43 条压到 2 条。
- [chore] 明确本轮边界：只按同文件字面调用统计，跨文件与动态派发不计；「本函数体含写盘」只说明字面量同处一个函数、不说明与 except 有因果；未改任何处理器、未改 fail-open 口径、未改阈值、未动账本与下发件、不实跑调仓、不下单。
- [测试] 盘中覆盖检查的阈值敏感性首次实测：判定为每格找最近启动、距离不超过半个间隔即算覆盖，阈值 600 秒。今日 21 次启动对 22 个声明格，命中 18 格、未命中 4 格；阈值扫描为 300→0 / 600→18 / 629→18 / 630→19 / 900→19 / 1770→20 / 2970→21 / 4170→22。临界点在 630 秒：未命中格里最近的 10:40:00 只差 30 秒就落进阈值，即阈值再多半分钟结论就变。同阈值下一对一配对得 18 格、与最近邻相同；另有 3 次启动（16:49:29,17:09:29,17:29:32）落在声明窗口之外、覆盖不到任何格。线上审计对照得 声明 22 / 已到点 22 / 覆盖 18 / 未覆盖 4，与本地复算逐项相等。
- [文档] strategy-compare-deck.md 新增 2.43「盘中覆盖的阈值敏感性」：记录声明栅格来源与格数、实际启动次数与首末时刻、命中侧最大距离、未命中侧临界距离、多档阈值扫描、一对一配对对照、窗口外启动数，并把 4 格按成因分成首启之前 3 格与首轮被强杀留下的 1 格两类。
- [chore] 明确本轮边界：只登记敏感性与逐格距离，未改阈值、未改判定算法（两者都会改今日报告结论，须单独一轮并留回滚）；未改任何 python 源码、未改任务定义、未动账本与下发件、不实跑调仓、不下单。
- [修复] 更正 2.37 二次更正附记里一处计数与引例不符：该句的上报追加条数取自审计侧统计（审计脚本没有 append 族，恒为 0），而行号清单取自 runner 侧，于是同一句出现数字为 0、引例却是 runner 的三行。实测 runner 侧应 3 条（行 571、576、1646），审计侧含 check( 的静默 12 条，完全无痕合计 43 条（与前一轮同值，未受影响）。本轮按实测把该数字改为 3，并核对行号清单与实测一致。
- [修复] 更正 2.37 静默口径的多计：第二轮判据只排除 log / raise / print，漏了两族留痕——审计自身的上报通道 check(（写进报告的行即留痕）与 runner 的上报追加 rejects.append / fetch_failures。用同一逻辑复现旧计数得审计 28 条、runner 30 条（与上一轮一致），其中含 check( 的审计 12 条、含上报追加的 runner 0 条属误计。第三版判据把留痕族写全（log / logger / logging / print / raise / check( / rejects.append / fetch_failures / notes.append / msgs.append），完全无痕者降为审计 16 条、runner 27 条，合计 43 条；三次口径分别为 23、58、43 条。
- [文档] strategy-compare-deck.md 2.37 补一条二次更正附记：记录被误计的两族及其行号、复现旧计数的一致性、第三版留痕族完整清单、回传型单列不并入的理由，并指出三次口径的真实病因是把「枚举返回值写法」当成判据，而不是把「留痕」写成清单。
- [修复] 更正 2.37 的静默处理器口径：原口径枚举六种返回值写法（pass / continue / break / return / return None / return [] / return {}），会漏掉「return 计算值」这类同样不留痕的降级（交易日历越界的 fail-open 就是该形态）。改为「except 分支体内既无日志调用、也无 raise、也无 print 即判静默」后重扫：审计 860 行得 28 个 except、静默 28 条（旧 7）；runner 3433 行得 70 个 except、静默 30 条（旧 16）；合计 58 条（旧 23，多 35），其中 return 计算值共 16 条。故原登记数 23 是下界而非全量。
- [文档] strategy-compare-deck.md 2.37 补一条附记：记录口径为何错（枚举返回值写法会漏掉计算值形态）、新判据「有无留痕」的定义、新旧两套计数与差值、return 计算值子集与高风险子集数量、交易日历那条终于被计入（审计第 47 行），并注明审计已从 823 行增至 860 行、原行号已下移，对照应以函数名为准。
- [改进] compare_deck_audit.py 新增「日历覆盖」检查（4 个判定分支：读不到末端 / 已越界 / 剩余内 / 读取失败，实现在只读 helper 加一个纯算术函数）：读取交易所日历的覆盖末端并与今日比对，剩余内报通过并写明剩余天数、越界则报提醒并说明缺口告警会把法定假日当交易日。实测覆盖末端 2026-12-31、今日 2026-11-18、剩余 43 天；线上报告 22 行、失败 0、该行恰 1 行；6 个引用 compare_deck 的测试文件 196 passed / 0 failed；纯算术四例镜像 4/4。
- [文档] strategy-compare-deck.md 新增 2.42「交易日历覆盖：把 43 天后的过期变成可提醒」：记录覆盖末端、今日与余量、新检查的四个分支、线上实跑原文、目标测试与镜像结果，并明确 fail-open 未被改动（异常仍退回周内判定），本轮只让失效可见、不修降级口径。
- [chore] 明确 2.42 的边界：该检查只看「今天相对覆盖末端」，不看计划/账本/日志里的具体日期；修 fail-open 的两种互斥方案（越界显式报未覆盖 / 续期日历数据）都会改今日告警语义或引入外部依赖，须单独一轮并留回滚。
- [测试] 交易日历降级路径首次实测：审计 `_is_exchange_trading_day`（第 41 至 50 行）直接调用外部日历库（4.13.2）的 XSHG 日历，覆盖区间 2006-11-20 至 2026-12-31；6 个日期上「直接调用」与「审计函数返回值」两路并列实测得到 4 天直接调用抛异常、其中 2 个 2027 年法定假日被审计函数判成交易日；覆盖区间内 2026 年 230 个工作日与 PIT 独立源逐日比对不一致 0 条。
- [修复] 登记「marks 连续性」的 fail-open 隐患：日历越界时异常被 `except Exception` 吞掉并退回「周一到周五」，于是元旦、国庆这类落在工作日的法定假日会被当成交易日，让这项告警在覆盖年份之后开始报假缺口。该异常分支无任何日志（函数内日志调用 0 处）。本轮只登记事实与证据，不改降级口径、不升级依赖包——改法会动今日告警语义，须单独一轮并留回滚。
- [文档] strategy-compare-deck.md 新增 2.41「交易日历的 fail-open：越界年份被静默当成工作日」：记录函数结构与异常分支行号、依赖库版本、日历覆盖区间、两路并列的 6 例实测、越界天数、2027 假日误判数、覆盖区间内与独立源比对结果，并修正 §2.37 的口径——该分支返回计算值而不在静默清单内，故 23 条是下界而非全量（旧结论不改写，只登记修正）。
- [测试] 归属 dsa 全量套件终态那 2 个失败：两条用例都在 tests/test_docker_entrypoint.py（该文件与 HEAD 逐字相同，numstat 与 status 均为空），报错形态是 FileNotFoundError 与 chown.log 存在性断言为 False；单独复跑已排除顺序依赖。归属判定 B2：测试依赖 POSIX 工具链语义，CI 的 runs-on 为 Linux；本机虽有 bash 但 fake 工具脚本的 chown/chmod 断言在 Windows 上不成立。实测依据——被测 docker/entrypoint.sh 共 93 行、gosu 3 / chown 1 / chmod 2 处，测试侧 subprocess 4 / bash 2 / chmod 9 处；shutil.which 实测 bash=D:\Git\bin\bash.EXE、chown=D:\Git\usr\bin\c...，sys.platform=win32；ci.yml 的 runs-on 10 条、含 ubuntu 8 处。故这 2 个失败属本机环境缺口，不是 entrypoint.sh 或仓库代码的缺陷。
- [文档] strategy-compare-deck.md 新增 2.40「本机全量套件的 2 个失败：POSIX 依赖与环境归属」：记录失败用例名、该文件与基线的逐字一致、报错形态、entrypoint 依赖计数、测试侧构造方式、本机工具链 which 实测、CI 平台证据与归属判定，并明确「不改测试、不加平台跳过条件」的边界（给用例加跳过或把 fake 工具改成 Python 实现都改测试语义，需单独一轮）。
- [chore] 明确本轮边界：只做归属取证与记录，未改测试、未改 entrypoint.sh、未加平台跳过条件、未在 Linux 容器复核；「CI 上这两条会通过」由 runs-on 为 ubuntu 加 POSIX 语义依赖推出，不是本机复现；Windows 本地要全绿的正确路径是补 bash 与 coreutils 到 PATH 再复跑，不是改断言。
- [测试] dsa 全量套件终态 rc=1 的 2 个失败用例已做隔离取证：整文件复跑 tests/test_docker_entrypoint.py 为 passed=9、failed=2、error=0、rc=1、输出 119 行；两个失败用例各自单独复跑 rc 分别为 1 与 1（0 表示单独通过、1 表示单独仍失败），结论：两个用例单独复跑也失败，说明失败不是顺序依赖或共享夹具状态导致的。归属：该测试文件相对基线 、两个用例在提交基线中的存在性 t1=true、t2=true（基线共 230 行 / 11 个测试函数）；被测的 docker entrypoint 脚本存在=true、相对基线 。根因不在本轮定性，留待下一轮。
- [chore] 本轮只做隔离取证与记录：未改任何 python 源码、未改测试、未新增文档小节（五个代码与数据文件哈希前后一致），失败用例的根因与修法均未动。
- [测试] dsa 全量离线套件（318 个测试文件）首次跑完并收口：后台作业 pwsh-b8693df8f50447df 终态 completed，输出 548 行，汇总行「= 2 failed, 7132 passed, 53 skipped, 4 deselected, 47 warnings in 2336.36s (0:38...」，即 passed=7132、failed=2、error=0；失败或错误 2 项（tests/test_docker_entrypoint.py::test_docker_entrypoint_repairs_nested_mount_ownership、tes...），根因留待单独一轮隔离变量后再定性。该作业自第 166 轮启动，中间跨 167、168、170 三轮做过按 mtime 的空闲判定与等待策略修正，本轮收到终态；注意它不等于 ci_gate all 通过——语法段与确定性段是分别单独实测的，all 从未作为单条命令跑过。
- [测试] quant_research 侧离线套件首次全量实跑（仓库规定命令：在 quant_research 下 python -m pytest -q -m not network）：passed=346、failed=0、error=0、rc=0、耗时 23 秒、输出 8 行；pytest-timeout 可用性探测 rc=0（可用则按 ci_gate 口径带 --timeout=120 与 thread 方式，避免单个用例挂死整套）；无失败项。此前该子系统只跑过与 current_plan 主题相关的 1 个测试文件，其余测试文件为零验证。；同日 dsa 全量离线套件读到 89% / 341 行、空闲 15 秒、作业仍 running，未收口不记通过
- [修复] 更正上一条对 compileall 覆盖范围的错事实：原写覆盖范围为 scripts 与 core 两目录、rc=0、耗时 1 秒、输出 1 行、错误行 0，实测 quant_research 下无 core 目录，compileall 对不存在目录只打印提示并仍返回 0，因此那句错误行 0 不能证明覆盖完整，实际只编译了 scripts。现按实测重跑，覆盖 quant_research、scripts、tests（3 个目录 / 103 个 .py 文件），rc=0、耗时 1 秒、输出 2 行、缺失目录提示 0 行、错误行 0；上一条该处表述已同步改写。
- [测试] quant_research 侧首次纳入核验面：该子项目共 103 个 .py 文件、测试文件 25 个（测试函数 332 个）；compileall 覆盖 quant_research、scripts、tests（3 个目录 / 103 个 .py 文件）；首轮把目标写成 scripts 与 core，而 core 目录不存在、compileall 对不存在目录只给提示并仍返回 0，故首轮那句错误行 0 不能证明覆盖完整；重跑 rc=0、耗时 1 秒、输出 2 行、缺失目录提示 0 行、错误行 0；按内容筛出引用 current_plan / paper_tracking 的测试 1 个，执行结果 passed=10、failed=0、error=0（rc=0），无失败项。此前各轮全部落在 daily_stock_analysis 侧，quant 侧为零验证，而它产出的 current_plan.json 正是对比盘执行的目标来源。（同日 dsa 全量离线套件读到 72% / 289 行，作业 running，未收口）
- [测试] 新增本地取数针工具 .scratch/checkkit.py（79 行，本地产物不进仓库）：把「区间内精确计数 / 锚定取数 / 分段取值 / 哨兵门禁」固定成原语（count_prefix、count_sub、num_after、split_seg、section、all_ok），并配三例镜像复现历史三种踩坑形态——交叉命中（整行取到 4、分段后取到 18）、哨兵门禁（取数针返回 -1 时 all_ok 判假，避免把哨兵当实测值写进文档）、子串当前缀（prefix=2 对 sub=3、且 prefix 与标题数相等），镜像 3/3。
- [文档] strategy-compare-deck.md 新增 2.39「自校验取数针漂移：这一类缺陷的收口」：统计本地台账 196 份中 10 份提到取数针，归纳四种形态（子串当前缀、交叉命中、哨兵未当未成立、测量程序作用域错），记录工具位置与原语清单、镜像结果，并明确工具只对后续轮次生效、不改写任何历史结论。
- [修复] 更正 2.38 对 test.sh 分支的错事实（两次误写）：原写 `code` 分支第 206 行、`yfinance` 分支第 -1 行；第二次又误判 `yfinance` 走默认分支。两次的根因相同——取数针只匹配单标签结尾的 code)，而 test.sh 的 case 标签是或分支写法（实测第 356 行 code|recognition、第 360 行 yfinance|yf）。现判据改为按或分支逐项比较标签文本，并要求两段实跑输出各有一个场景名；实测 test.sh 406 行、两条命令各自进对应分支（输出场景名 测试场景: 代码识别、测试场景: YFinance 代码转换）。
- [文档] strategy-compare-deck.md 2.38 补一条附记：如实记录该行被两次误写的经过（判据只匹配单标签结尾、未把取数针返回 -1 当作事实未成立），并说明第二次的错误推断被事实闸拦在文档之外、未污染真源；同时写清修正后的判据（或分支逐项比较 + 两段实跑各有场景名，两条同时成立才允许写入）。
- [测试] ci_gate.sh 的确定性段首次按官方入口执行（bash scripts/ci_gate.sh deterministic，即 test.sh code + test.sh yfinance）：rc=0、耗时约 33 秒、输出 58 行（分段标题 1、错误或异常行 0）；运行前后 git status --porcelain 条数 117 → 117、新增 0 条，五个关键文件哈希前后一致，确认这段检查不改动仓库文件。此前该段一直是「规范要求优先执行、实际一次未跑」的状态。
- [文档] strategy-compare-deck.md 新增 2.38「ci_gate 确定性段的首次实测」：记录 test.sh 的规模与两个子命令分支行号、静态判断（是否提及网络、是否含输出重定向写盘）、入口与返回值、输出规模、副作用对比，并明确 ci_gate.sh all 仍未被作为单条命令执行过、因此不能说 ci_gate 全绿。
- [文档] strategy-compare-deck.md 2.37 补一条附记：对唯一落在取价路径上的高风险静默处理器（compare_deck_runner.py 第 1592 行、parse_price_from_text 体内的 continue）做逐条评审——把函数与其上方 PRICE_PATTERNS 常量切片取出后独立 exec，用六个夹具直调（三个正常价格、三个无价格或畸形文本），实测正常价格解析 2/3、非价格文本返回 None 3/3、抛异常 0 例，据此判定 该 continue 只吞掉逐模式尝试失败而以 None 交回调用方，属口径已明确而非缺陷，本轮不修代码。
- [测试] 取价解析函数的夹具实测（6 例，返回 6、异常 0）：运行时切片 1592-1603、常量 1575-1577，结果 a_official=12.34、b_cash=8.8、c_merge=None / d_none=None、e_empty=None、f_bad=None。此前该类处理器只有位置清单、无行为证据；本轮起对每个拟评审项都要求「切片 + 夹具 + 返回值」三件套，避免只凭函数名推测风险。
- [测试] 取价解析函数的夹具实测（6 例，0 异常）：切片 1592-1603、常量 1575-1577，结果 a_official=12.34、b_cash_offer=8.8、c_merge=None / d_no_price=None、e_empty=None、f_malformed=None。此前该类处理器只有位置清单、无行为证据；本轮起对每个拟评审项都要求「切片 + 夹具 + 返回值」三件套，避免只凭函数名猜测风险。
- [文档] strategy-compare-deck.md 新增 2.37「静默异常处理器清点」：按写死的判定口径（except 分支第一条非空语句为 pass/continue/break/return/return None/return []/return {}）清点两个对比盘脚本，审计 7 条、runner 16 条，共 23 条并逐条给出行号与所在函数；再按高风险口径（外层函数名含 mark/ledger/save/write/price/quote/ensure/close/rebalance）标出落在账本写入或取价路径上的 1 条作为优先评审对象。
- [chore] 本轮只做静态清点与文档登记：两个被清点脚本哈希前后一致（3c0e4730f9ea9d89 / b5e6f97756db3828），未改任何 python 源码、未改任务定义、未动账本与下发件，也未对这些处理器逐条下合理性判决（判某条能否保留需要其上游兜底与下游可见性，属逐条隔离变量）。
- [测试] 首次实测 ci_gate.sh 的阻断级静态检查子集（全仓 flake8 --select=E9,F63,F7,F82）：全仓 0 条、两个被改脚本 0 条；同时量清这两个文件上的 31 条非阻断风格债按码分布（E226 x18、E201 x2、E127 x2、F401 x1、E741 x1、E202 x1、E306 x1、F541 x1、E702 x1、E302 x1、E305 x1、E731 x1），确认无一条落在阻断白名单内，并以后台作业启动全量离线套件（结果未收，不记为通过）。
- [文档] strategy-compare-deck.md 新增 2.36「阻断级静态检查与既有风格债」：记录 ci_gate.sh 97 行的四段构成、阻断级与非阻断级实测计数、基线副本 F401 对照（属既有债）、以及不动未使用导入的理由——删一行会让文档内 40 处行号引用全部失准，收益只是风格债减一。
- [chore] 明确本轮验证边界：ci_gate.sh 本体未执行（bash 实测见文档该节），其确定性检查与离线套件两段未纳入本轮，因此本轮只能说阻断级静态检查为 0 条，不能说 ci_gate 通过或全仓测试全绿。
- [修复] compare_deck_audit.py 的任务结果判定把运行中与上次运行被终止当成通过：仓库测试 test_audit_warns_nonzero_task_result 要求非零结果码必须提醒，实测断言为 PASS 与 WARN 不等。新增需关注状态码集合（267009 运行中、267014 上次被终止、2147946720 任务层拒绝启动，第 590 行起），命中即提醒并在明细写明原因；其余登记码仍按状态说明。修后 6 个目标测试文件 196 passed / 0 failed。
- [测试] 首次把近期改动的两个脚本交给仓库自带测试：按内容筛出引用 compare_deck 的 6 个测试文件（audit、cohort、runner、shadow、registry、slot_contracts）并执行，修前 195 passed / 1 failed（184.92 秒），修后 196 passed / 0 failed。此前十几轮只跑过 py_compile 与自写探针，未跑过 tests。
- [文档] strategy-compare-deck.md 新增 2.35「状态码语义：运行中与被终止不再判通过」：记录该红的断言原文与归属（基线 468 行无状态码表、工作树 823 行含该表，相对基线 369 增 26 删）、状态码三分口径、与轮次完整性互为印证的关系，以及改后先跑目标测试集这一固定动作；并明确全量离线套件本轮未跑完。
- [改进] compare_deck_runner.py 的月度调仓在读到下发件后加一行运行时告警：只读函数第 1491 至 1511 行（纯字符串解析算调仓日与 PIT 末端的季度差，无异常处理器、无写盘调用），季度差超过 1 就在第 1528 行写出「下发计划已过期 N 个季度…仍将按其目标执行；如需让位现金请先重新生成计划」。依据是新鲜度闸只落在写端第 408 行与主入口第 501 行两处，消费端 latest_rebalance 与 pit_end 改前各 0 次。
- [测试] 计划新鲜度消费端首次实测，两件事同轮钉住：一是用线上真下发件加隔离夹具（子进程入口打桩、计划读取打桩、预置行情）跑月度调仓，实测季度差 4、原始目标 4 只、可执行 4 只，动作串为「["E_可转债双低 月度调仓→['113062.SH', '113631.SH', '113691.SH', '118031.SH']"]」——即过期计划不会被当成让位现金清仓，而是按其四个季度前的目标成交；二是同探针跑两遍（季度差函数在位／临时替换为返回 0），动作串逐字相等=true，告警文本只在在位那次被捕获（yes 对 no），证明加告警未改变任何执行行为。真账本与真下发件哈希前后一致，未产生成交。
- [文档] strategy-compare-deck.md 新增 2.34「计划新鲜度：消费端缺口与过期计划会被真实执行」：记录两处闸的实测行号、消费端零覆盖这一量出的事实、线上季度差与目标计数（与审计同值互为独立来源）、实测动作串与「只加告警不改行为」的两遍对照证据、三条互斥待签选项及各自后果，并明确把「告警是否发出」（已证）与「告警是否落盘」（未证）分开写。
- [测试] 让位现金分支首次跑通运行时路径：dry 模式在该函数首行即早退（第 1494 行），无法覆盖该分支；改为 dry=False 加三重隔离（深拷贝夹具台账、子进程入口打桩、计划文件读取打桩为空目标夹具、预置行情断网络）后重跑，返回动作串含「让位现金→清仓」、槽备注写成让位现金、持仓清空，真账本哈希 98c328cae658eb22 前后一致并已比对还原备份。
- [修复] 更正上一轮对该分支未跑到的归因：原写「夹具缺字段或还差前置校验」，实测是 dry 开关在函数首行即早退返回（第 1494 行），属函数结构而非夹具问题；同时更正自校验里一处取数针——小节索引行数用子串匹配「竖线 + 2.」会被正文表格命中，实测子串计数 36 而前缀计数 33、小节数 33，正确判据是前缀匹配。
- [文档] strategy-compare-deck.md 2.30 附记按实测改写：记录 dry 开关早退这一确切原因、dry=False 三重隔离的做法与逐项实测结果、以及仍未验证的两项（真实成交价与成本落账、让位现金后重新建仓的衔接）。
- [测试] 让位现金分支的运行时验证尝试未成功：以 dry 模式在内存夹具上直调 cb_rebalance，结果为「调用返回但未命中让位现金路径」（CALL=ok），说明最小夹具不足以走到该分支终点；本轮据实记录为「仍未验证」，未做任何已验证表述，并留下需要补的台账字段与价格缓存线索供下一轮使用。
- [文档] strategy-compare-deck.md 2.30 补一条附记：记录让位现金分支的运行时验证尝试与失败阶段、静态面清点结果（签名、dry 参数名、函数体内写盘调用计数），并明确本节不做「已验证」表述、下一轮需要先补该函数所需的最小台账字段与价格缓存。
- [改进] compare_deck_audit.py 的 marks 缺失归因追加影响范围（新增只读函数第 63 至 93 行，挂在归因处调用、每日日志仍只扫一遍）：把缺失原因里的缺价标的映射到台账中持有它们的槽位名，使明细从「缺价 [标的]」变为「缺价 [标的]；影响槽 某某、某某」。实测两只 ETF 仅由 2 个槽持有（C_沪深300持有、D_红利低波持有），而台账共 18 个槽，故一次核心基准缺价会连坐整本账（放大 9 倍）；判定状态与阈值未改动。
- [修复] 修掉上一轮自己写坏的辅助函数：生成时误把三连单引号当成字符串边界，产出 strip 参数非法的源码，导致 py_compile 失败、审计零报告、文档被纪律拦下。本轮整段重写为逐字符取数字（不再处理引号），py_compile 与三例镜像（真实缺价串命中两个槽 / 无缺价串返回空 / 未知标的不误配对）全部通过，审计当场报告 21 项、失败 0。
- [文档] strategy-compare-deck.md 2.33 补一条附记：记录缺价分支是核心基准缺价即整轮顺延（收盘轮第 3275 行）、缺价标的与持有槽的对应关系、连坐倍数 9 倍，并把修法分两层——第一层归因已做，第二层「收盘轮按槽隔离缺价」只登记（代价是账本出现同日部分槽有值部分缺值的形态，读取方需同步认这种形态，属账本语义变更，须单独一轮）。
- [改进] compare_deck_audit.py 的 marks 连续性告警补逐日成因（新增归因函数第 63 至 98 行，连续性明细改为逐格附「当日收盘 N 轮 / 非零退出 M；原因词」）：只读日志、不做推断，日志不可读时显式说明；判定状态与阈值未改动。依据是该告警连续多轮不可判读——实测 2026-11-02 与 2026-11-04 两天所有收盘轮都因两只 ETF 缺价按设计不写 marks，原文案只报缺哪天、不报为什么缺。
- [修复] 更正对该告警的误判：曾怀疑 marks 连续性把非交易日算成缺失，实测其缺口判定函数使用交易所交易日历、非交易日不入缺失集，告警是真阳性；两天缺口是当日每轮收盘都缺同一对 ETF 价格所致，属数据源层不可用而非检查口径问题。
- [文档] strategy-compare-deck.md 新增 2.33「marks 缺口的真因与告警归因加固」：记录 marks 结构与条数、PIT 交易日历对照、两天缺口的逐日轮次与非零退出数、告警的日历口径、本轮归因加固，并明确不补写历史净值（补写等于伪造）与「缺价成因待单独一轮处置」。
- [改进] compare_deck_audit.py 新增「盘中覆盖」检查（判定调用 4 处：尚未到窗口、有未覆盖、全覆盖、读取失败；块标记在第 355 行）：从任务定义读出声明栅格（起始、间隔、重复时长，明细显式标注来源是任务定义还是兜底），算出到今天应到点的格数，再用半个间隔作容差逐格找最近启动记录，未覆盖即报提醒并列出具体格。设立依据是审计此前对「没启动」完全不可见：轮次完整性只从启动行出发配对，整天零启动时只会判「0 轮均有 exit」通过；执行日志只看最近一条退出。实测：声明 22 格 / 已到点 22 格 / 覆盖 18 格 / 未覆盖 4 格（09:20、09:40、10:00、10:40）/ 首启偏移 70 分，判定核心清单与阈值未改动。
- [修复] 更正 2.32 附记七对漏跑格数的表述：原写「真正的漏跑只有首启之前那 4 格（09:20 至 10:20）」，按半格容差复算后实测未覆盖的是 09:20、09:40、10:00、10:40——前 3 格在首启之前，10:40 那格是因为首启迟到 70 分钟只够补上 10:20、10:40 无人接。原句把 10:20 算作漏跑、漏掉了 10:40，本轮按实测改正。
- [修复] 更正自校验里两处取数针缺陷：一是解析覆盖明细用「覆盖若干格」单串检索，会先命中行内的「未覆盖若干格」，把覆盖数读成未覆盖数；二是块校验写成四参数调用、区间锚点退化，导致判定行数被判成 0。现改为按中文分号切段取数、按逐行定位判定行号（恰 4 处），实测四项与本地独立复算逐项相等（22/22/18/4），功能本身早已正确。
- [文档] strategy-compare-deck.md 2.32 补附记八：记录「没启动」这一盲区、覆盖检查的容差取半格的理由（相位允许重锚但重锚超过半格即视为该格未跑）、栅格来源的显式标注，以及今日声明与覆盖的逐项实测。
- [改进] compare_deck_audit.py 的轮次完整性由只覆盖盘中链扩展为盘中与收盘两条链：抽出按链取启动与退出的取数函数与按轮次时间窗配对的判定函数，两条链共用同一实现、各按任务 XML 实测的执行上限判超时（盘中 25 分钟、收盘 120 分钟），报警时以盘中 / 收盘前缀区分；判定调用仍恰为 3 处、未引入重复行。依据是收盘链此前从未被任何检查项覆盖：今日 5 次启动 5 次退出恰好健康，但缺退出、被强杀或整体没跑都不会在报告中体现。
- [修复] 轮次完整性的报警分支丢失两条链计数：原实现只在通过分支写「盘中 N 轮 / 收盘 M 轮」，一旦出现孤儿，报告里就只剩孤儿时刻、看不到当天总轮数。现把两个计数写进报警消息本身（第 348 行），实测报警明细为「今日 盘中 21 轮 / 收盘 5 轮；其中 1 轮无 exit 记录（疑似超时被强杀）: 盘中 10:29:30」。异常时保留上下文比正常时更重要，这是该缺陷的实际危害。
- [修复] 更正自校验里一条取数针走样的判据：前两轮分别把检索串写成改造前旧文案、以及用全文件子串匹配「无 exit 记录」（该串同时命中执行日志项的旧文案，共 3 行），于是计数为 0 或定位到错误行、误判为红并连带拦下文档与 CHANGELOG 写入。现改为在 3c 块的行范围内计数与定位（判定调用 3 处、报警模板第 348 行、通过模板第 351 行），功能本身早已正确，改的只是判据的取数方式。
- [文档] strategy-compare-deck.md 2.32 补附记六、附记六补与附记七：记录收盘链长期未被审计覆盖这一事实与两链各自的启动退出计数、报警分支丢计数这个真缺陷与修法、以及本轮用日志算术把相位偏移的机制定死——重复窗口锚在当天第一次实际启动而非声明起始边界（21 次启动全为首启加 20 分钟整数倍、最大偏差 2 秒；末次与首启相差 7 小时 0 分 2 秒，等于重复时长 420 分钟），并给出用明天首格反向验证的判据。
- [改进] power_daytime.ps1 的方案集合改为并集并去重（源文件 122 到 123 行）：集合取系统列表与注册表 PowerSchemes 子键的并集（只取读得到交流睡眠值的真实方案），并用 Select-Object -Unique 去重，避免同一方案被算多次导致 schemes 与 verified 虚高；日志新增 listed、extra、verified 三个计数，applied 改为四项写入全成功才加一，每个方案写完后回读注册表比对交流睡眠与交流合盖、一致才计入 verified。实测：枚举里确有重复（原始 6 行、唯一 3 个，重复事件 0 次），重跑夜间模式末条日志 schemes=3 listed=3 extra=0 verified=3 failed=0 lid_failed=0，3 套可读方案交流合盖全 0、交流空闲睡眠全 1200，退出码 0。
- [修复] 上一轮自校验判据写死：期望日志出现 schemes=3，而实现已改为并集口径、计数必然变化（实测 6），于是该轮文档被拦下未落盘。判据改为「verified 等于 schemes、listed 等于 schemes、failed 与 lid_failed 均为 0」，不再绑定具体数字；同时把合盖失败纳入退出码，使合盖修复的验证指标本身受失败约束。
- [文档] strategy-compare-deck.md 2.32 补附记五：记录三处自报成功缺陷（方案枚举只取列表且不去重、计数按调用而非按方案、退出码漏合盖）、并集加去重的修法、以及本轮实测计数与逐方案回读结果。
- [改进] compare_deck_audit.py 的轮次完整性加执行上限宽限窗（第 295 至 335 行）：无退出记录的轮次先算已运行分钟数，超过任务真实上限 PT25M 才判被强杀并报提醒，未超过单列执行上限内未结束写进明细、结论仍通过；判定调用恰为 3 处。依据是 17:30 那次真实审计把当时仍在跑的 17:29:32 那一轮报成强杀（该轮 17:33:54 正常退出）。验证：五例算法镜像全部符合预期，当场实跑上午 10:29:30 那轮已远超上限仍被正确报出。
- [修复] 修掉本轮自己引入的重复判定：插入宽限窗时把原有判定块整段保留，导致同一次审计报告里该检查出现两行、判定调用由 3 变 5。改为整块重建后，判定调用恢复为 3、报告里该检查恢复为一行、重复行计数为 0；属当轮引入当轮修掉。
- [文档] strategy-compare-deck.md 2.32 补四条附记：宽限窗与同轮自纠、下午到收盘的栅格与完整性实测（启动 21 次、声明 22 点、精确命中 0、相位稳定偏后 9 至 10 分钟、最晚一次越过声明窗口末端、无退出仅 10:29:30 一轮、收盘链 5 次全部退出 0）、夜间电源覆盖实测（有值方案 3 套且交流合盖全为 0，但交流空闲睡眠只落 2 套、脚本自报 schemes=2，判据同时由注册表子键总数更正为有值方案数）。
- [修复] compare_deck_audit.py 的「轮次完整性」配对方向改错并纠正归属：原实现把每个启动配「下一条退出」，7 启动 6 退出时一路错位，把无退出的责任判给了 12:49:29（该轮 2 秒后即正常退出），而真正被强杀的是 10:29:30。现改为按轮次时间窗配对——第 i 轮的窗口是本轮启动到下一轮启动之间，落在窗内的退出才算本轮——重跑后无退出轮次实测为 10:29:30，与 10:26:31 唤醒后的补跑、同轮单次抓取 352 秒、ExecutionTimeLimit 为 PT25M 这条时间线一致；2.32 附记与本节 CHANGELOG 的归属同步改正。
- [改进] compare_deck_audit.py 新增「轮次完整性」检查（第 3c 项，插入于计划任务检查之前）：读当日全部 intraday 启动与退出行，按时间贪心配对，把无退出记录的启动作为提醒报出，明细列出具体时刻。设立依据是实测：今日 7 个启动行只配到 6 个退出行，缺的是 10:29:30，该轮跑在唤醒补跑上、同轮出现单次抓取耗时 352 秒，而任务 ExecutionTimeLimit 为 PT25M，故在约 10:54 被硬杀且不写退出行；原「执行日志」项只比对最近一条退出（今日正常退出），于是此事在报告中不可见。本项不在判定核心清单内，不改变三态结论；当场实测命中 1 轮。
- [文档] strategy-compare-deck.md 2.32 补一条附记：记录 XML 里两处 Duration 的读取陷阱（IdleSettings 的 PT10M 在前、触发器 Repetition 的 PT7H 在后，取首个会误读）、被强杀那一轮的完整时间线（10:29:30 启动、10:49 触发被 IgnoreNew 吃掉、约 10:54 硬杀、11:09 新起一轮 5 秒完成）、以及相位三日并排（11-16 偏移 0、11-17 起偏 9 分钟、11-18 偏约 10 分钟）与之无关这一区分。
- [修复] compare_deck_audit.py 的「时间健康」改口径不改阈值（第 120 至 123 行）：该量的名字由「本机偏差」改为「行情戳滞后」，明细显式写明「不是本机时钟误差、时钟已另测在秒级」，头部核查项说明与函数 docstring 同步改为滞后口径。依据是实测本机时钟偏差仅 −3 / −2 / −2 秒、漂移 −1 秒，而该数在时钟准确时反映的是行情源更新间隔；12 小时阈值原样保留，因为它对「行情源停更」仍是正确边界。当场实跑：时间健康项明细已含行情戳滞后、不再出现旧表述，报告 19 项、失败 0 个。
- [文档] strategy-compare-deck.md 新增 2.32「栅格实读、行情戳滞后口径与静默失败面基线」：盘中任务导出 XML 按真实元素名切分后为 1 个 CalendarTrigger（起始 2026-10-28T09:20:00+08:00、间隔 PT20M、时长 PT7H、到时长即停为真），展开 22 个时间点；今日实跑 7 次、相邻间隔 40/20/20/20/20/20 分钟，频率与声明一致但相位稳定偏移约 10 分钟，按精确时刻比对命中 0 个、截至 12:49 应跑 11 个点全部未按点命中；据此把监控口径改为同时报栅格点数、实际启动次数与相位偏移，而不用精确命中率。
- [文档] 2.32 附静默失败面基线（7 个关键文件机械统计）：异常处理器 104 个、静默吞掉 26 个、裸 except 0 个、早退返回空值 16 处；其中选债导出、两阶段选债、选债池三个核心文件静默点为 0，说明 E 与 N 槽的故障形态是合法地返回空而不是吞异常，后续排查方向据此收敛到早退空值；同时记录唯一被标为恒真的聚合点经语义复核属误报，机械统计只给候选、判断须回到语义。
- [改进] compare_deck_audit.py 的「计划新鲜度」检查从两分支加固为四分支（第 391 至 414 行，判定调用 3 → 5）：新增「过期但仍带目标」的矛盾态（唯一会让执行层照旧目标建仓的组合，单独措辞）与「目标为空且原因未写」的原因缺失态；判定核心清单与阈值未改动，该项仍不在核心清单内，故不改变三态结论。当场实跑命中分支 contradiction：计划过期但下发件仍带 4 只目标（矛盾态）；调仓日 2025-10-09 / PIT 末端 2026-11-17 / 季度差 4 / 目标 4 只；原因为空。
- [文档] strategy-compare-deck.md 2.31 补加固条：记录四分支的落点行号、矛盾态为何必要、以及今日线上下发件正处矛盾态（reb=2025-10-09 pit=2026-11-17 targets=4）这一实测结果。
- [改进] compare_deck_audit.py 新增「计划新鲜度」检查项（第 391 至 409 行）：读下发件的调仓日与 PIT 末端，按与文档 2.30 相同的季度差判定，超过一个季度即报 WARN，明细固定写调仓日、PIT 末端、季度差、目标数并在原因字段存在时附上；不过期报 PASS。判定核心清单与全部阈值未改动，新项不在核心清单内，因此不改变三态结论。当场实跑：19 项、该项 WARN、明细「计划过期 → 让位现金；调仓日 2025-10-09 / PIT 末端 2026-11-17 / 季度差 4 / 目标 4 只；原因为空」、失败 0 个。此举把文档 2.22 结论四与 2.28 登记的「让位现金在审计里可见」兑现。
- [修复] 修正契约版本漂移：run_paper_tracking.py 写出函数 docstring 原写 cb_current_plan_v1，而下发件实际写 cb_current_plan_v2；已按实测改为 v2 并注明 dsa 侧兼容 v1（第 399 行）。改文档而不改实现——下发件写 v2 是既成事实、下游两个版本都兼容，把实现改回 v1 反而会让已在下发的 v2 变成不兼容。
- [文档] strategy-compare-deck.md 新增 2.31「审计侧让位现金可见化与契约版本漂移修正」：记录新增检查项的落点行号、判定口径、WARN 而非 FAIL 的理由、当场实跑结果与核心清单未改动这一事实，并把小节索引按实际标题重算为 31 行。
- [修复] 更正 strategy-compare-deck.md 2.30 结论七与对应 CHANGELOG 条目里的备注分档行号：第 121 轮插入让位现金分支、第 122 轮补 elif 分支后整块下移，引用仍写「1532 至 1535 行」，而实测该备注块为第 1531 至 1536 行（原因读取第 1508 至 1511 行、动作串第 1539 行均一致）。本轮按实测重算并改写，判据改为「引用三元组与代码逐项相等」，不再用人工记下的旧值。
- [文档] quant_research 三处悬空引用就地标注：precompute_cb_union.py、build_adj_logs.py、core/promotion_gate.py 在仓库全树 glob 命中 0/3，确认文件不存在；在 HANDOFF.md 与 ROADMAP.md / ROADMAP-V2.2.md 共 5 行引用后追加核注「该文件在仓库全树不存在，属规划项」，保留路线图指向而不删引用。
- [修复] 更正 2.30 结论七与对应 CHANGELOG 条目里「改动前 dsa 侧对原因字段零消费」这一失实表述：实测改动前 dsa 侧对该字段已有 10 处引用（order_sheet_service.py 6 处、decision_snapshot_service.py 2 处、compare_deck_runner.py 1 处、test_decision_snapshot.py 1 处），它们只用于读取与展示，没有任何一处进入执行分支，所以准确的表述是「已有引用但无人据此改变执行行为」，而不是「零消费」。已按实测整句改写，并把自校验判据由「改动前引用数必须为 0」改为「新增分支确实读取该字段、且文档表述与实测分布一致」——原判据与实测冲突，属判据写错而非事实不成立。
- [改进] compare_deck_runner.py 的月度调仓补「让位现金」显式分支（cb_rebalance 内第 1508 至 1511 行读原因并记日志、备注分档第 1531 至 1536 行、动作串第 1539 行）：可执行目标为空时把计划原因字段读出来，槽位备注与动作串写成让位现金而不是普通调仓；持仓处理仍走原有差额路径（目标为空即整仓卖出），行为不变、可观测性补齐。必要性：改动前 dsa 侧对该字段已有 10 处引用（order_sheet_service.py 6 处、decision_snapshot_service.py 2 处、compare_deck_runner.py 1 处、test_decision_snapshot.py 1 处），但没有任何一处据此决定执行行为，月度调仓当时完全不读它，而计划新鲜度门一旦触发下发件目标必然为空。
- [文档] strategy-compare-deck.md 2.30 补结论七：记录执行侧第二层的最小实现、落点行号、与原有差额路径的一致关系，以及执行侧此前不读原因字段这一实测依据（该字段在 dsa 侧原有 10 处引用，但无一处据此决定执行行为）。
- [改进] compare_deck_audit.py 两处码口径落地：计划任务检查（第 300 至 312 行）由只认就绪改为同时接受就绪 / 运行中 / 队列中并把已禁用单列为停用、明细写出实际状态行；任务结果检查（第 358 至 389 行）由全部非零改为按码表分档（267009 运行中、267011 尚未运行、267014 上次运行被终止、2147946720 任务层拒绝、3221225786 已停用历史终止码归状态码，退出码 1 归设计性退出），只有未登记码触发提醒。当场实跑：18 项，计划任务 PASS、任务结果 PASS、失败 0 个；判定核心清单与全部阈值未改动。
- [文档] strategy-compare-deck.md 2.28 补四条实施记录：两处修法的落地行号与语义分档、当场实跑结果（含结论行仍为三态判定、样本不足属设计内）、以及判据补正说明，与本节原登记方案逐条对应。
- [修复] 更正上一轮自校验里一条过窄的判据：该轮要求审计「任务结果」项明细必须含状态码字样，而当时没有任何任务处于状态码（全为 0 或设计性退出 1），故恒判红并连带跳过 2.28 与 CHANGELOG 写入。判据改为「通过且含无未登记码，或提醒且不含未登记码列表」，实测通过，结论不变。
- [改进] run_paper_tracking.py 的计划新鲜度兜底已在契约写出函数内落定（export_current_plan 内第 408 行，紧随季度差计算）：过期即把目标置空并记错误日志，使过期目标不下发成为写出函数自身的性质；例行入口的检查在第 501 至 505 行，两处共用同一纯函数，不构成两套实现。实测：用真实 PIT 与过期调仓日 2025-10-09 配四只真实目标（各 0.25 权重）直接调用写出函数，下发件目标 0 只、原因写明计划过期；同四只目标配最新调仓日 2026-11-17 时目标 4 只、原因为空。
- [测试] 量化测试前台重跑并据实记录：346 项通过、2 项按标记排除，无失败无错误；此前两次同一任务因 job_output 返回自上次读取以来的增量而只拿到空行、解析出 -1，属取数方式问题而非测试失败。
- [文档] strategy-compare-deck.md 2.30 按实测重算行号并补结论六：例行入口门改为 第 501 至 505 行、原因字段改为 第 468 行起、判定函数为 第 373 至 379 行；函数级验证一行改为「用过期调仓日加四只真实目标直接调用写出函数、目标仍为 0 只」以证明兜底在写出边界；同节新增结论六说明兜底位置与两处共用同一纯函数。
- [修复] 更正上一轮自校验里一条写错的判据：该轮要求同一条阈值判断在源码里出现两次，而写出函数用季度差、例行入口用另一同名局部量，两处文本本就不同，于是恒判红。判据改为「写出函数内存在该阈值判断、例行入口存在其对应判断、且两处各自恰好出现一次」，实测两者均为 1 次；判据改精确，结论不变。
- [改进] run_paper_tracking.py 导出侧补计划新鲜度门的原因字段（第 468 行起）：过期时在下发件里写明最新调仓日、PIT 末端与季度差，未过期且目标非空时保持为空，生命周期分支原样保留；门本身位于第 501 至 505 行，判定函数位于第 373 至 379 行，线上口径季度差为 4 故确定触发。函数级验证：用真实 PIT 在临时目录分别调用过期与新鲜两个用例，过期用例目标 0 只且原因含计划过期、调仓日为 2025-10-09，新鲜用例目标 1 只且原因为空；线上下发件未被覆盖。
- [文档] strategy-compare-deck.md 新增 2.30「计划新鲜度门落地与下游清仓后果」：记录门与判定函数的实测行号、边界入参（0/1/2/0/0 与独立复算 4 对 4）、原因字段行为与函数级验证结果，并写明下游后果——执行侧对空目标没有显式分支，卖出清单按持仓张数减目标张数生成，目标为空即整仓进卖出清单（第 1505 至 1506 行与第 1518 至 1520 行），属代码推导、未实跑；据此把修法分成两层：第一层让下发件自证过期已做，第二层执行侧空目标显式分支只登记不实施。
- [修复] 更正上一轮自校验里一条过窄的判据：该轮要求量化测试输出出现「失败数为 0」的字样才判通过，而实际输出只有通过数与排除数（346 项通过、2 项排除）、不含该字样，于是误判为红。判据改为「有 N 项通过且全文不出现失败与错误字样」，实测结论不变（无失败无错误）。
- [改进] power_daytime.ps1 夜间合盖动作由睡眠改为不动作（daily_stock_analysis/scripts/power_daytime.ps1 夜间 lidAc 赋值一处，由 00000001 改为 00000000）：实测 11-18 06:59:30 计时器唤醒 DSA_Power_Day 后 11 秒即因 Button or Lid 再次入睡，07:00 那一格启动时机器已睡着，07:00 至 08:45 四个早间时刻全部错过、直到 10:26:31 电源按钮唤醒后才在 10:29:29 补跑，属「唤醒早于窗口、却被仍在生效的夜间合盖即睡吃掉」的自锁；改后夜间交流电合盖不再立即睡眠，省电由已设的空闲 20 分钟睡眠承担，白天分支、空闲睡眠与关屏取值均未改动。验证：改动前后各做一次夜→日往返并回读注册表，夜模式后空闲睡眠 1200、合盖 0，日模式恢复后空闲睡眠与合盖均为 0，两次运行均 lid_failed=0。回滚：把该值改回 00000001 并重跑夜间模式。
- [修复] 更正 strategy-compare-deck.md 2.29「实测三」把未取到的外部证据写成已取到：该行原文断言 schtasks 命令页里 Ready 与 Running 两个状态字样均命中，而同句打印的实测值是 Ready=false、Running=false——本轮抓到的页面正文剥标签后五个状态字样一个都没有命中。现按实测改写为「该外部印证不成立，任务状态语义仍只有本机实测支撑」，并同步把该段推出的「外部印证 2.26 的定性」降级为本轮未能外部印证；判据改精确、原文不放宽，2.29 的常量页核对结论（44 个常量、三个状态码逐字一致、0x800710E0 不在官方错误常量表内）不受影响。
- [文档] strategy-compare-deck.md 新增 2.29「外部权威源交叉核对：Task Scheduler 常量与本机码表」：抓取 Microsoft Learn 常量页（HTTP 200、原文 61019 字符）解析出 44 个常量（成功类 12 个、错误类 32 个），逐项核对 2.7 的码表——0x00041301 / 0x00041303 / 0x00041306 与官方常量逐字一致且本机均已实测到；并在官方错误类常量里确认 0x800710E0 不存在（低 16 位 0x10E0 即 Win32 错误 4320，操作员或管理员拒绝），据此把该码的来源写清；同条还核对 schtasks 命令页的 Ready 与 Running 状态字样均存在，从外部印证 2.26 的假阳性定性，并如实记录搜索接口 402、GitHub 三入口不可达、gh token 失效导致本轮只覆盖两个官方来源。
- [修复] 按实测改写 strategy-compare-deck.md 2.7 里 0x800710E0 那行的表述：原文写「任务层拒绝启动」，本轮以官方常量页证明它不是 Task Scheduler 自有常量，而是 Win32 错误 4320（操作员或管理员拒绝）经任务层回传，行内已补上 Win32 数值与名称；同时在 2.11 追加 11-18 的实测条——当日 06:59:41 再次以合盖入睡、07:00 电源任务未执行、早间四个时刻全部错过、10:29:29 才一次性补跑，故 2.11 的结论只能成立到「设置值已回读生效」，不能成立到「合盖时白天窗口能起来」。
- [修复] 更正上一版对小节交叉引用的统计口径：上一版直接按「2. 加一两位数字」匹配，把 -2.84%、+2.64%、72.83、102.291 这类小数与百分比也算成小节引用，于是把悬空引用记成 15 处、把候选总数记成 163 处。本轮改为按上下文判定（前一位不得是数字、小数点或正负号，后一位不得是数字或百分号，且号段须落在现有小节范围内），重算后候选 107 处、悬空 0 处、被判为数值而排除 18 处、超范围号串 1 处；判据改精确，原文与实测数字同步更新。
- [文档] strategy-compare-deck.md 第 2 章补一张小节索引表（28 行），按当前小节实际标题逐个列出，方便在累积到 28 个小节的正文里定位；插入位置在第 2 章正文与首个小节之间，标题按实际文本生成、不做改写。
- [文档] 同轮做结构性体检并记录实测：小节编号共 28 个、重复 0 个、缺号 0 个、编号单调递增、全部位于第 3 章之前；交叉引用按上下文判定后共 107 处，另排除 18 处被误当成引用的数值串与 1 处超出小节号段的号串，指向不存在小节的悬空引用 0 处，因此本轮只补索引、未改写任何引用。
- [文档] strategy-compare-deck.md 新增 2.28「审计状态码口径的统一收敛」：把审计日志 62 份报告逐份解析，统计「任务结果」项 62 行（提醒 27 行）里出现的 4 种码及各自份数，并与 2.7 已登记的 7 种码、审计脚本实际识别的 1 种逐一对照，发现 6 种码（0x00000000、0x00000001、0x00041301、0x00041303、0x00041306、0xC000013A）在脚本里零命中，且 27 份报告的该项提醒完全由状态码与设计性退出构成、没有任何真实失败；据此把 2.26 与 2.27 两条症状收敛为一条修法（审计消费 2.7 码表、按正常/运行中/尚未运行/已终止/拒绝启动/设计性退出/未登记七档归位、未登记码单列），并附按报告计而非按日计等四项边界。
- [改进] 按仓库「收敛完整契约而非逐点打补丁」的要求，把 2.26（计划任务检查把运行中判成未启用）与 2.27（任务结果检查把状态码计入非零）两节各追加指向 2.28 的指针，明确后续不再在每条症状下各自增补判断，而是统一由 2.7 的码表驱动；本轮未改审计脚本、未改任何检查项阈值、未动任务定义与账本。
- [文档] strategy-compare-deck.md 新增 2.27「审计『任务结果』检查把运行中与未运行计入非零」：读该检查实现所在区段（第 331 至 354 行），全篇检索 267009 与 0x00041301 命中 false、267011 与 0x00041303 命中 false，并核对 0x00041301 等于 267009、0x00041303 等于 267011；审计日志共 62 份报告，其中 6 份的「任务结果」提醒含 267009、0 份含 267011，最近一份原文为「任务结果: 非零: DSA_Deck_Intraday=267009, DSA_PIT_WeeklyFull=1」。据此把该提醒定性为把运行中与未运行压成非零的口径缺口（与 2.26 同型），登记一条只不实施的修法（建立码到语义的五档映射、未识别码单列），并写明报告块无时间戳只能按顺序计数等三项边界。
- [改进] 补上 2.26 的边界：把「历史各日是否重复出现同一假阳性未逐份回溯」变成实测计数——审计日志共 62 份报告中，「计划任务: 未启用/未找到」这条 FAIL 出现 2 次，说明它不是一次性偶发，而是与「审计运行时段恰好与补跑盘中任务重叠」这一结构性条件绑定的重复现象；同轮在 2.26 结论四追加指向 2.27 的指针。
- [文档] strategy-compare-deck.md 新增 2.26「审计『计划任务』检查把运行中判成未启用」：以三组互锁证据定位——检查实现（脚本第 292 至 303 行按列表格式查询后做字符串匹配，命中已启用 / Ready / 就绪任一即通过，否则写「未启用/未找到」）、同一条查询现在的返回（返回码 0、状态行 Status:        Ready、命中 Ready）、以及时序（19:59:31 审计唤醒触发一轮补跑盘中任务，跑到 20:06:46，跨过 20:00；同一份报告另有一条「最后一轮无 exit 记录」提醒与之互为旁证）。据此把 2.25 那 1 项 FAIL 定性为检查实现的假阳性，并登记两条只不实施的修法（改用启用标志判定 / 把运行中也算作健康并输出原始状态行），附「未在 20:00 现场抓到 Running 输出属定位推断」「历史各日未逐份回溯」两项边界。
- [修复] 更正 2.25 结论四「只定性、不定因」的表述：本轮把该 FAIL 的成因定位到检查实现用任务状态字样判启用，并追加指向 2.26；同时如实记录一次失败的复现尝试（把整份审计重跑返回 0、没有失败项），说明该 FAIL 只在「审计与补跑盘中任务重叠」的窗口内出现，不能当作账本或调度出现新问题的证据。
- [修复] 更正第 76 轮自校验里一条过宽的判据：该轮用「全篇不得出现『省电态下按点触发』」判断 2.18 是否留下失实表述，但同一张表里 DSA_Deck_Close 那一行也写着该短语、且它是真的（19:00:00 运行、结果 0x00000000），于是必然误伤真实表述。本轮把判据改成语义判据——表内任何含「按点触发」的行，其结论单元格必须自带结果码——并给 Deck_Close 行补上「结果 0x00000000」，让每句结论自证；旧写法不删、判据不放宽，只把它改精确。
- [文档] strategy-compare-deck.md 2.25 补「成因收敛」一条：把审计脚本里「计划任务」这条检查的预期任务清单读出并与实际任务状态逐一对照，唯一未就绪的是 未能唯一确定（状态 未知，2.7 已登记为历史自禁、上次结果 0xC000013A），据此把这条 FAIL 定性为「检查口径把已停用任务算作异常」，给出两条只登记的修法（从预期清单移除 / 让检查区分已停用与未找到），并把结论四由「只定性不定因」改写为「成因已收敛、修法仍只登记」。
- [文档] strategy-compare-deck.md 新增 2.25「审计退出码为 1 的定性（2026-11-17 20:00 那一轮）」：实测 20:00 审计任务结果为 0x00000001，退出码来源是审计脚本「任一检查项判 FAIL 即返回 1」，判定分支在失败项大于 0 时把结论写成异常；审计日志末份报告共 18 条检查项，通过 14 条、提醒 3 条、失败 1 条，结论行里的失败项数与实际标记数一致（true），据此定性为「判出异常」而非脚本崩溃，并逐条列出失败与提醒项、写明只定性不定因的边界，以及凡以审计未见异常为前提的表述都需重核。
- [修复] 更正 2.18 把 11-17 20:00 审计记为「按点触发」的判据缺失：当时只校验运行时刻、未校验任务结果，于是把一次真实的审计失败记成通过。该行已按实际任务结果 0x00000001（退出码 1）改写并指向新增的 2.25；「晚间链能自愈跑完」这一结论不变，但「跑完」不等于「通过」这一点已写入真源。
- [修复] 清掉 strategy-compare-deck.md 里 2.23 与 2.24 定性的最后一处旧断言残留（第 74 轮改写了 5 处、全篇扫描仍残留 1 处，故该轮自校验判 FAIL）：残留句仍把「沿用上季持仓」当成应当避免的行为、把「转现金」当成正确语义，与导出脚本第 475 至 476 行、h2-preregistration.md 第 18 与 60 行记录的预注册口径不一致。本轮按口径改写成「按注册口径沿用了上季持仓」「若改为超期转现金属策略变更」「超期后要求人工复核或显式转现金」，全篇旧断言计数归零。
- [修复] 更正 strategy-compare-deck.md 2.23 与 2.24 对「沿用上季持仓」的定性：上一版把导出侧取最后一个非空季度并继续下发旧目标判成实现缺陷，并据此断言执行层本应转现金。实测导出脚本第 475 至 476 行明确写明调仓日缺席（候选不足 min_candidates）不等于清仓决策、执行层语义为沿用上季持仓，且标注为预注册口径、2020Q2 曾实际发生；该口径在仓库文档中另有 4 处可检索到（quant_research\scripts\run_paper_tracking.py、quant_research\docs\h2-preregistration.md）。据此把 2.23 结论一与结论三、2.24 表格行与结论一二按实测改写为「链路忠实执行了一条没有时间上界的注册口径」，并把修法从「转现金」收敛为「给该口径加时间上界与显式告警」，同时补一条复核补记注明本次修正。
- [文档] strategy-compare-deck.md 新增 2.24「过期计划被重复消费的影响量化与频率错配」：实测 quant 侧按季产出、dsa 侧按月消费（调仓注册表键为年-月：2026-10 , 2026-11），计划调仓日 2025-10-09 与 PIT 末端 2026-11-16 相差 13 个月，导出侧新鲜度关键词命中 0 次、执行脚本引用计划调仓日 0 次，账本 2 条月度调仓目标完全相同；反事实量化为 E 由 -4.56% 变 0.00%、18 槽均值由 -0.94% 变 -0.68%、主动槽均值由 -1.09% 变 -0.81%，据此把计划新鲜度校验定性为当前最便宜的修复点，并写明它与候选供给（2.21、2.22）、过滤口径（2.15、2.16）三条问题互相独立。
- [文档] strategy-compare-deck.md 新增 2.23「让位现金在执行层被计划导出抹掉」：以行号级证据说明导出函数取权重表最后一个键作为调仓日（第 468 行取键、第 469 行取目标）且不校验新鲜度，计划文件调仓日 2025-10-09 与 PIT 末端 2026-11-16 相差 13 个月、目标 4 只全部 executable、权重 0.25/0.25/0.25/0.25、无动作原因为空；执行脚本目录检索计划调仓日命中 0 次，说明月度调仓不知道计划有多旧；账本两次调仓目标字符串完全相同、调仓注册表记为 {"2026-10":"all","2026-11":"all"}。结论为让位现金语义在链路中从未生效，并把修法收敛为一道计划新鲜度校验（超过一个季度即判失效、转现金并告警），不改选债逻辑与门槛，只登记不实施。
- [修复] 更正 2.22 结论四对处置优先级的表述：该条把「给让位现金状态加显式观测」列为最小改动，实测该语义在执行层根本没有生效（导出侧永远下发最后一个非空季度的目标），因此光加观测只能看到现象、止不住持仓漂移；真正的第一步是加计划新鲜度校验使空目标能落地为现金，观测随之自然成立。
- [修复] 更正 strategy-compare-deck.md 2.19 结论二与 2.21 结论三对缺口位置的归属：2.19 原写「真正的缺口在记录侧、两套口径不一致」，实测记录侧与导出侧共用同一参数集（PICK_PARAMS，第 55 至 63 行）与同一选债函数，记录侧第 137 至 138 行、导出侧第 462 至 464 行都以参数解包方式调用，函数内部逐项消费溢价率上限、评级下限、转股价值上限、剩余期限下限与池规模门槛，口径本身一致；真正的卡点是候选供给萎缩后池规模达不到门槛。2.21 结论三原把 2.20 的近似计数说成方向一致仍可参考，复查后改为按口径分写：2.20 只用溢价率与评级两项、只作上界参考，完整过滤链下 2026 年 4 个季度目标数全部为 0。
- [文档] strategy-compare-deck.md 新增 2.22「E 槽门槛放宽的反事实测算」：对 2026 四个空仓季度，按同一快照与同一组其余过滤参数，只把池规模门槛取 15 / 10 / 5 / 关闭四档复算，实测门槛 15 一档四季度全为 0、门槛 10 与 5 及关闭档均能建仓（关闭档各季只数 5 / 5 / 3 / 5），关闭档四个季度的等权前向表现分别为 -3.41% / -3.38% / -1.33% / -3.85%（均值 -2.99%）；结论为调低门槛只是让策略在坏象限里继续买、根因是池子萎缩，并登记一条不需改选债逻辑的监控层改动（给让位现金状态加显式观测，避免停摆近一年无人察觉）。
- [文档] strategy-compare-deck.md 新增 2.21「E 槽计划冻结的直接原因：完整过滤链下季度池规模不足」：直接调用仓库里的选债函数（top_n=5、min_rating=AA-、max_premium=20、exclude_new_days=30、价格中位数上限开启、转股价值上限 135、剩余期限下限 365 天、池规模门槛 15）逐季复算，列出 2025 至 2026 各季的完整过滤链池规模、过门槛后目标数与关掉门槛的候选数；复算得到的最后一个有效调仓日为 2025-10-09，与计划文件的调仓日完全一致，说明计划不是没跑而是最后一期就在那天，之后每季都因池规模不足让位现金。同条写明 2.20 的两项近似计数偏乐观、只作上界参考，真实过滤链下 2026 年 4 个季度里有 4 个目标数为 0，并登记两条需签署的修法（放宽池规模门槛 / 扩大候选池）与流动性下限不可复现等四项边界。
- [修复] 更正 2.20 季度候选计数的口径偏差：该节只用溢价率与评级两项近似，漏掉转股价值上限、剩余期限下限、次新债剔除与价格中位数上限，导致部分季度被算成勉强达标；本轮回调真实选债函数复算后，2026 年 4 个季度里有 4 个池规模不足、目标数为 0。2.20 已追加指向 2.21 的指针并注明其近似数只作上界参考，结论方向不变。
- [文档] strategy-compare-deck.md 新增 2.20「E 槽超限券来自持仓漂移，不是选券路径缺陷」：实测导出计划的调仓日为 2025-10-09（计划生成于 2026-11-17T12:34:20、PIT 末端 2026-11-16），该日四只持仓 113062.SH（11.48，AAA）、113631.SH（8.48，AA+）、113691.SH（13.64，AA）、118031.SH（11.47，AA） 的溢价率全部不超过上限 20.0、评级全部不低于 AA-，当日过筛候选 20 只；2026 年 4 个季度里有 3 个过滤后候选不足 min_candidates=15，选债函数按设计不产出目标、执行层沿用上季持仓，账本 rebalance_done 记为 all 但调仓日仍停在 2025-10-09。据此把「选券路径未执行过滤」改为「持仓近一年未更新、溢价率漂移」，并重排两条修法优先级为候选供给与门槛这一对参数。
- [修复] 更正 2.13 影响三里对超限券成因的机制解释：原文把它归为选券路径未执行配置过滤，实测该批持仓在计划调仓日全部合规，超限源于持有期漂移；2.13 已追加指向 2.20 的指针，2.19 的「缺口在记录侧」一并失效（记录侧无缺口，缺的是候选供给）。
- [修复] 更正 strategy-compare-deck.md 2.19 对缺口位置的归属：上一版写「缺口在上游选券集，即 main 中第 504 行的调用点提供（调用片段见台账）」，既没说明 latest_picks 从哪来、也把落点指错了一层。实测导出侧不现场选券，而是重放已记录的季度权重（第 137 行取 weights、第 469 行取 latest_picks = weights[latest_key]），来源文件为 equity_curve.csv；因此缺口在记录侧（季度权重由独立参数集 PICK_PARAMS 生成，其中含 min_candidates 门槛，与策略配置的溢价率、评级、流动性阈值不是同一套），不在导出函数、也不在 surviving 那一行。同轮把该节的「选券集构造」行与「结论二」整句按实测改写，并删掉「调用片段见台账」这一无法追溯的表述。
- [文档] strategy-compare-deck.md 新增 2.19「E 槽选券路径与配置口径的缺口定位（代码级）」：以行号级证据说明导出计划的选券集只做生命周期阻断（强赎、到期、行情缺失阈值 7 天）与权重筛选，max_premium、min_rating、top_n、exclude_new_days 在导出路径里只作默认参数出现、函数体内零次引用，premium_rate、double_low、yaml 命中 0 次；而同一组配置在 quant_research 侧 max_premium 有 47 处、min_rating 有 46 处消费，集中在回测双低专家路径。据此把缺口定位到上游选券集而非 export_current_plan 本身，列出两个需签署的修补落点（选券集接入专家路径 / 导出前三态阶段加阈值拦截）并全部只登记不实施，同时援引 2.15 与 2.16 的 89 与 92 个月结论提醒补过滤不等于改善。
- [文档] strategy-compare-deck.md 2.7 非零退出码表补一行 0x00041306（标准名 SCHED_S_TASK_TERMINATED，上次运行被终止），并在 2.18 追加实测说明：2026-11-17 20:41:41 电源按钮唤醒后 DSA_Deck_Intraday 触发一次即返回该态，脚本已被调度器启动并写入 start 行，但运行超出日历窗口后被终止（任务结果 0x00041306 表示上次运行被终止，不是启动失败）；同时写明它与 0x800710E0（任务层拒绝启动、脚本一行未跑）性质不同，两者都不能算脚本失败。
- [文档] strategy-compare-deck.md 新增 2.18「晚间自动链实测：ETF 自行唤醒、19:00 收盘轮、20:00 审计（2026-11-17）」：记录 16:50 恢复省电之后三个晚间任务的今日实际运行时刻与任务结果（ETF 18:30:30 / 收盘 19:00:00 / 审计 20:00:00，结果均 0），16:50 之后进入睡眠 5 次、从睡眠恢复 5 次，当前三方案仍在省电态（关屏 5 分钟、睡眠 20 分钟、合盖原值），账本 marks=20、末条 2026-11-17、close_done=2026-11-17、event_scan_last=20261117_PM；并写明这条只证明晚间链路在省电态下能自愈跑完，不覆盖 2.11 的合盖场景未验证项，以及节假日按工作日处理这一已知近似。
- [修复] 补上 strategy-compare-deck.md 2.17「写入方式」行漏写的实际调用名：原文写「向 stock_daily 表追加写入，分批提交」，语义正确但没有写出 to_sql，导致该节关键 token 自校验 6/7（缺 to_sql）。现按引擎实测行号改写为「第 152 行调用 to_sql 向 stock_daily 表追加写入（if_exists 为 append，按 chunksize 分批提交）」，语义与实测一致、判据按字面可过，未放宽任何判据。
- [文档] strategy-compare-deck.md 2.17 补一条依赖可用性探测：离线只读检查 baostock 在本机 Python 环境已安装（版本 00.9.40）（仅模块导入，未登录、未拉取数据），据此说明三条出路里的甲路径（手工先跑一次驱动）具备执行前提但仍需先决定是否允许联网写库，乙与丙不依赖该判断；这条把此前一直挂在未验证项里的「驱动能否在本机跑起来」拆成可判定的一半。
- [修复] 更正第 60 轮自校验里一条写错的判据：该轮用「驱动文件里出现 sequoia_v2.db」来证明刷新入口存在，实测不成立——驱动的库路径来自配置（.env 的 DB_PATH，默认 data/sequoia_v2.db），驱动自身只做取配置、构造 DataEngine、调 sync_today_bulk 三步，文件里不含该串。判据改为四条可证伪事实：驱动调用 sync_today_bulk 并经配置构造引擎、引擎用 baostock 且 to_sql 写 stock_daily、配置提供 DB_PATH 与 START_DATE 且无行情源密钥、runner 里就绪门的行号早于驱动脚本行号。
- [文档] strategy-compare-deck.md 新增 2.17「N 槽的死锁：就绪门锁住了唯一的刷新入口」：以行号级证据说明 runner 的扫描函数先判就绪、不就绪直接返回空列表且不写消息，驱动脚本只在就绪后才被调用，而驱动里的 sync_today_bulk 是仓库里唯一会刷新行情数据的动作（baostock 免费登录、增量拉取、to_sql 追加写 stock_daily 分批提交，配置只提供库路径与起始日期、无行情源密钥），因此数据过期期间 N 永远无法自救，这也修正了 2.14「缺数据不是缺代码」一句；同条列出三条出路（手工先跑一次驱动、调整 runner 顺序先刷后判、独立刷新任务）并全部标注只登记不实施，附未联网未写库、baostock 可用性与缺口可补性未实测、若上游已无 9 月末之后数据则三条全无效四项边界。
- [修复] 把 strategy-compare-deck.md 2.16「与 2.15 的关系」句的方向表述写成显式短语「方向与预期相反」（原文写作「变化方向与⋯的预期相反」，语义正确但字面不可匹配），使上一轮自校验「文档含实测方向与新归因」能按字面通过；按既有先例改写法而不放宽判据，句子语义与全部实测数字（369.96 / 85.02 / 284.94 / 498.23 / 92.90 / 405.33 / 120.39 / 2.2%）一个不改。
- [修复] 更正 2.16 与上一条 CHANGELOG 里对差距变化的错误描述：原文用 224.94 作为上一版基数（实际为 284.94）、写成「改善幅度约 180.39 个百分点」，并称变化方向与预期一致；实测是原始腿由 369.96% 升到 498.23%、差距由 284.94 扩大到 405.33 个百分点、方向与预期相反，而 carry-forward 结算只占 2.2%，主因是可比月份由 89 扩到 92 并给过滤腿增加次新债约束。两处均已按实测改写，并注明幅度不跨口径比较、只有方向可读。
- [文档] strategy-compare-deck.md 新增 2.16「E 槽过滤阈值对照的严格口径复算」：把 2.15 自认的美化偏差真正修掉——消失券改用 carry-forward 按最后可得价结算、补上配置里的次新债过滤，并新增市场代理腿（当日全部可算双低等权）。实测 92 个可比月份：原始双低前四累计 498.23%、月均 2.74%；加三项过滤后 92.90%、月均 0.81%；市场代理 88.60%、月均 0.78%。三组差距分别为原始对过滤 405.33、原始对市场 409.63、过滤对市场 4.30 个百分点，胜出月份原始对过滤 47、原始对市场 50、过滤对市场 46（共 92 个月）；carry-forward 结算占全部结算笔数 2.2%；0 个月过滤后不足四只、1 个月为零，过滤腿平均持仓 4.00 只；流动性下限因 PIT 无成交额字段不可复现，已如实声明。
- [修复] 更正 strategy-compare-deck.md 2.15 的结论强度与两版口径的差距描述：2.15 的差距来自「消失券直接剔除」口径，含自认的美化偏差；本轮按 carry-forward 重算后两腿差距为 405.33 个百分点（2.15 为 284.94，扩大 120.39，不是收窄），方向性结论不变但幅度不跨口径比较，已在 2.15 追加指针指向 2.16，并把「阈值有效性不成立」升级为「按配置三项阈值过滤会削弱双低排序的历史收益」，同时保留等权、不计成本、未处理强赎与流动性不可复现四项边界。
- [文档] strategy-compare-deck.md 新增 2.15「E 槽过滤阈值的历史稳健性对照（2019-02 至 2026-10，89 个月）」：在可转债 PIT 上按月调仓、等权四只、不计成本的近似对照显示，不设过滤的原始双低前四累计 +369.96%（月均 +2.64%），而加溢价率不超过 20 与评级不低于 AA- 两项过滤后累计仅 +85.02%（月均 +0.80%），89 个可比月份中过滤口径只有 39 个月胜出（43.8%），逐月差值均值 -1.84 个百分点、滚动三个月为正比例 47.1%；同时写明 46 个月凑不满四只、4 个月一只都不符合导致无法建仓，以及四条方法边界（只近似两项过滤、不计成本与整手、未处理强赎到期、消失券被直接剔除出当月平均从而美化困境债更多的那条腿），结论为该阈值的历史有效性不成立、属未验证。
- [修复] 更正 strategy-compare-deck.md 2.13 影响三里对两条修法的倾向：原文本意是「先做 60 个交易日对照再上线」，但语气上仍把「按配置阈值过滤」当作修复方向；本轮对照完成后结论相反（过滤口径 89 个月累计 +85.02% 对原始 +369.96%），因此在该节追加指针，明确两条修法在阈值有效性判定之前只登记不实施，避免后续按该方向直接改代码。
- [修复] 改掉 strategy-compare-deck.md 2.13 里对旧归因句的原句引用：那处为了说明「只能保留一半」把旧断言逐字引了一遍，导致按整篇匹配的残留判据把引文判成未修订（同类问题在 2.9 的引文上出现过一次）。现改为不带逐字原句的表述（原先那种把亏损整块归给载体坍缩的断言），语义不变、引用意图保留，并使「旧断言全文 0 次」这条判据可证伪；同轮把 2.12 的判定句同步为复核定稿版（含 87.1% 与同快照原始双低前四 +1.45% 两处实测）。
- [修复] 修订 strategy-compare-deck.md 2.12 的归因口径：原写「不是 alpha 失效，是载体已坍缩」，本轮以建仓日 PIT 快照逐只核对发现四只持仓里 113691.SH（溢价率 26.28）与 118031.SH（75.95）均超该策略自身的溢价率上限 20.0，两只按成本价合计亏 -475.28 元、占 E 全部亏损 -545.72 元的 87.1%；同快照原始双低前四区间为 +1.45%。据此把结论改为「主因是选券路径未执行自身过滤，因子本身在该窗口并未整体失效」，并注明此前用 E 论证双低因子死亡属无效证据。
- [文档] strategy-compare-deck.md 新增 2.13「E 槽选券路径未执行自身过滤」：给出配置与实际持仓逐只合规对照表（溢价率上限 20.0、评级下限 AA-）、候选池统计（292 只可算双低，溢价率不超过 20% 有 23 只，再加评级后 18 只）、合规前六名单、五种口径反事实对比（原始双低 +1.45%、加过滤 -3.59%、纯低溢价 -5.40%、纯低价 +5.00%、实际 -5.59%）、机制定位（导出路径只按生命周期与有效价格过滤，溢价率字段未被引用）、两条修法（导出路径补过滤 / 月度调仓处二次过滤，均需签署并先做 60 日对照）与单快照反事实的边界。
- [文档] strategy-compare-deck.md 新增 2.14「N 槽数据链与复苏条件」：盘清数据本体（313,389,056 字节、2,315,178 行、2024-01-02 至 2026-09-30、停更 48.8 天）、表结构、代码体量（26 个 py 文件含 n_slot_driver.py 1,549 字节）、联网依赖（仅 private_placement 依赖 akshare）、就绪判定为行数不少于 200 万且最新 bar 在 10 天内，并写明预注册的晋级与死亡条件因从未真正扫描而永远无法触发、账面 0.00% 不是观测结论，以及三步复苏条件与只读盘点的边界。
- [修复] 更正 strategy-compare-deck.md 中把合盖项写成无法回读的判断：powercfg /q 看不到合盖值是因为该设置属性为隐藏（powercfg /attributes 回显 ATTRIB_HIDE），注册表 PowerSchemes 分支下对应子组与设置键的 ACSettingIndex 可直接读取。本轮实测往返：原值 1，写 0 读到 0，写 1 读到 1，还原为 1，三次写入返回码均为 0，三个方案均可读；据此把该节「day 模式合盖设为 0」改为已回读生效的表述，并把 day 模式的实测复读句改成只陈述关屏与睡眠两项（合盖项单列一条回读证据）。
- [修复] 更正 §2.12 与上一条 CHANGELOG 的建仓基准：上一版把「建仓日净值」误取为 2026-11-05 之后第一条 mark 的 12364.94（那只是三窗口切片里第二窗口首日），算出 −519.66 的净值差并把 −26.06 误判为四舍五入，同时把「相对建仓净值」写成 −4.20%。本轮按 2026-10-27 建仓日净值 12391.00 重算：四券逐券盈亏合计 -545.72 + 12391.00 = 11845.28，与 2026-11-17 末条净值 11845.28 差 0.00 元，完全对账；相对建仓日净值应为 -4.40%。同轮在 §2.12 增补口径说明，写明建仓日净值与三窗口切片首日净值不是同一口径，避免再次混用。
- [文档] strategy-compare-deck.md 新增 §2.12「E 槽亏损的逐券归因与载体坍缩（2026-11-17 实测）」：把 E 槽 -4.56% 按持仓逐券拆开（四只券的区间首末价、溢价率变化、逐券盈亏），并逐项排除成本（20 元占 0.161%）、换手（11-02 目标与持仓相同，零换手零滑点）、数据覆盖（0.9478、无效行 0）；结论为该亏损源于持仓结构与双低因子载体坍缩（高溢价偏债券占比过高），并写明 E 自身已存在双低死亡判定、是否停跑属需人工签署的策略层决策，14 个交易日样本不足以做统计判定。
- [修复] 修掉 strategy-compare-deck.md 里 10 行把全大写含下划线令牌包进行内代码的写法（本仓规则要求此类令牌写纯文本，否则配置键检查会把它当配置键误判）；修完复跑配置键检查确认 stale 与 gap 仍为 0。
- [改进] power_daytime.ps1 并入合盖处置：day 模式把全部电源方案的交流电合盖动作设为 0（合盖不睡眠，机器继续跑），night 模式恢复为实测原值 00000001；合盖项单独计数写日志，避免把「设置被隐藏」与「核心项失败」混为一谈。依据是 2026-11-17 实测：06:59:29 唤醒定时器已成功叫醒机器执行 DSA_Power_Day，4 秒后 Kernel-Power 42 以 Button or Lid 再次入睡，凌晨到中午连续睡眠 5 小时 27 分，整个上午盘中栅格因此丢失。
- [文档] strategy-compare-deck.md 新增 §2.11「合盖睡眠导致上午窗口丢失（2026-11-17 实测 + 处置）」：逐条列出关机 1074、开机 6005、唤醒源为 DSA_Power_Day 计时器、合盖致再度睡眠、连续睡眠 5 小时 27 分、电源按钮唤醒、12:29 补跑这条时间线，写明唤醒定时器有效而合盖是拦路者，并给出两模式逐方案复读、幂等结论、三条回滚命令与合盖运行的散热风险。
- [修复] 更正第 48 轮自校验「§2.10 内已无旧 16:25 残留」的判据错误：该节里的 16:25 是推导说明中的正当引用（末班盘中栅格 16:20:01 加 5 分钟得 16:25，是栅格下限），并非任务时刻残留；旧判据按「整节出现即算残留」必然误报。本轮改为语义判据（只允许出现在含「栅格下限 / 加 5 分钟」的推导句内，任务时刻上下文出现才算残留），并把该句补成「得 16:25（栅格下限，非窗口终点）」消歧义。
- [文档] strategy-compare-deck.md §2.10 补「夜间覆盖清单」：把 16:50 恢复省电后仍会触发的定点任务（DSA_Ledger_CloseBackup 17:25、DSA_Deck_Audit 17:30、DSA_Offsite_Copy 17:40、DSA_ETF_Signal 18:30、DSA_Deck_Close 19:00、DSA_Deck_Audit 20:00）连同各自唤醒定时器状态逐个列出，结论为这些任务全部自带唤醒定时器，睡眠期间也能把机器叫醒，所以夜间不必靠不睡眠保任务；避免以后再把「夜间允许睡眠」当成会漏任务。
- [改进] 白天窗口终点按实测任务表重算，从 16:25 改为 16:50：原先只取「末班盘中栅格 16:20:01 加 5 分钟」，漏了盘后仍在跑、且自身没有唤醒定时器的 DSA_PIT_Close（16:40）；现在改为两个下限取大者，并在 strategy-compare-deck.md §2.10 把推导过程写清（起点 07:00 依据 DSA_PIT_Daily 07:30 提前 30 分钟，终点依据 PIT 收盘加 10 分钟）。
- [改进] 给 DSA_ETF_Signal 补开唤醒定时器：它 18:30 触发但原先 WakeToRun 为假，一旦 16:50 恢复省电、机器入睡，这次触发只能等下一次唤醒补跑；补开后它自己能把机器叫醒，窗口也就不必为它延长到 18:40。本轮复测两条任务仍为周一至周五（DaysOfWeek=62）、WakeToRun 为真，day/night 两模式与幂等复测通过，最终停留在夜间省电态。
- [修复] 更正第 46 轮 §2.10 那条窗口推导说明的筛选口径：上一轮把「最早固定时刻任务」取成 DSA_PIT_WeeklyFull 04:00（星期掩码 1，仅周日），于是写出「起点 07:00 早于最早固定任务 -180 分钟」这种自相矛盾的数字。本轮改为只筛「工作日会触发」的固定时刻任务（掩码含周一至周五或每日触发器），最早为 DSA_PIT_Daily 07:30（掩码 126），07:00 提前 30 分钟；末班栅格改用任务日志实测的当日最后一格 16:20:01（触发器算术上限只到 16:00，取实测更可靠），16:25 晚 5 分钟；并写明周日 04:00 的周全量不参与白天窗口推导及其原因。任务定义与电源设置本轮未改，两条任务复读仍为 07:00 / 16:25、掩码 62、WakeToRun 为真。
- [改进] 电源窗口时刻改为从本项目任务节律推导：DSA_Power_Day 由 07:15 提前到 07:00、DSA_Power_Night 由 16:35 提前到 16:25。依据为实测任务全表与唤醒源清单——最早固定时刻任务是 DSA_PIT_WeeklyFull 04:00，边界须提前 -180 分钟（今日 08:45 盘前三项 DNS 全失败即刚唤醒、网络栈未就绪的痕迹）；末班盘中栅格为 16:00，边界须后置 25 分钟，其后收盘恢复、备份、审计、异地复制与 ETF 信号均由各自唤醒定时器叫醒。两条任务触发器仍是周一至周五（DaysOfWeek=62），day/night 两模式复测与幂等复测均通过，最终停留在夜间省电态。
- [修复] 更正第 44 轮两处自校验判据错误：任务触发器 DaysOfWeek 返回的是位掩码（实测 62 = 二进制 111110 = 周一至周五），旧判据按星期英文名匹配故把已经正确的工作日触发器判成失败；手工触发那次 TASK_AFTER 输出只有三段（状态、上次运行时间、任务结果），旧代码按四段取字段导致已成功的任务结果 0 被读成空串。两处都属测量代码问题，不是任务或电源状态问题；本轮改成位运算与三段解析后复测通过。
- [改进] power_daytime.ps1 增加 -Mode status 只读查询：打印每个电源方案的关屏与睡眠值，不写日志、不改任何设置、退出码 0，后续审计不必再靠临时探针；同轮在 strategy-compare-deck.md §2.10 补三条实测说明（DaysOfWeek 位掩码 62 的含义、status 只读查询用法、手工触发动作链结果 0 且日志记 mode=night），并在 §2.7 非零退出码表补 0x00041303（任务已注册但尚未运行，非故障）一行。
- [修复] 更正 strategy-compare-deck.md §2.10 里被写成 0 个方案的实测表：第 43 轮那次 PowerShell 探测两次都因 spawn pwsh.exe ENOENT 未启动，读数为空却仍按空数组生成了「day 0 方案 / night 0 方案」的失实行；本轮给探测加三次重试后重测，按真实读数重写为 day 3 个方案（交流电关屏与睡眠均从不、电池关屏从不）、night 3 个方案（交流电关屏 5 分钟、睡眠 20 分钟、电池关屏 120 分钟），并补上电池睡眠实际值 120 分钟、10 分钟。
- [改进] 白天不黑屏不睡眠的窗口收敛为仅工作日：DSA_Power_Day 与 DSA_Power_Night 的触发器从每日改为周一至周五（07:15 / 16:35），周末不再唤醒机器、整周末保持夜间省电；power_daytime.ps1 在 day 模式遇到周六日会自行降级为 night 并记日志，防止手工触发时误开，同时在 §2.10 写明节假日仍按工作日处理这一已知近似。
- [改进] 电源处置从「永久不黑屏不睡眠」收敛为只在白天窗口生效：新增 daily_stock_analysis/scripts/power_daytime.ps1（-Mode day 把全部电源方案的交流电关屏与交流电睡眠置为从不，-Mode night 恢复交流电睡眠 20 分钟、交流电关屏 5 分钟、电池关屏 120 分钟；逐个方案 setacvalueindex 后重新 setactive；日志写 logs/power_daytime.log；任一设置失败以退出码 1 结束），并注册两条计划任务 DSA_Power_Day（07:15）与 DSA_Power_Night（16:35），形态与其余 DSA 任务一致（隐藏启动加同步包装、唤醒定时器、错过补跑）；strategy-compare-deck.md 新增 §2.10 记录窗口表、两模式逐方案实测复读、屏保保持关闭的说明与回滚命令，并给 §2.9 加指针说明该节已收敛，避免夜里仍按「从不睡眠」耗电。
- [修复] 修正 strategy-compare-deck.md §2.9 里一处列表格式缺陷：第 40 轮改写复读条时出现双项目符号（原有前缀加新内容自带前缀），Markdown 会渲染成嵌套列表；同轮声明第 40 轮自校验那项红是判据问题而非文档问题——该失实短语只作为「更正一处记录」的引文出现，判据按整篇字符串匹配会误判，现已改为「更正句外出现次数须为 0」。
- [修复] 更正 strategy-compare-deck.md §2.9 里「电池侧显示器超时逐方案未改」这处失实记录：第 38 轮脚本执行过 setdcvalueindex SUB_VIDEO VIDEOIDLE 0，电池侧关屏已被一并改为从不，原表述与注文「电池侧保留自动关屏省电」互相矛盾。本轮只读复核 3 个方案后按实测改正：交流电显示器与睡眠全部为从不、电池侧显示器关闭全部为从不、电池侧睡眠仍为自动（逐方案 平衡 120 分钟、Energy Star 10 分钟、节能 120 分钟）、屏保两项均为 0；同轮在回滚块补上电池侧关屏的恢复命令，并写明代价是续航下降。
- [修复] 更正第 38 轮 §2.9 的电源处置记录并补实测复读：该轮探测脚本在 PowerShell 正则里用了反斜杠 u 形式的转义（PowerShell 不解析），读值为空，导致自校验 4 项判假、文档里的处置数字实际未经校验。本轮改用「取每组设置最后两个 0x 索引」的读法，对全部 3 个电源方案逐个执行并复读：交流电显示器关闭与交流电进入睡眠全部为从不（true / true），电池侧显示器与睡眠逐方案比对未变（true / true），屏保活动与超时两项注册表值均为 0；同轮把 §2.9 整节重写为「实测 + 逐条回滚」，并写明为什么必须按全部方案而不是只改活动方案（当天活动方案在节能与平衡之间来回切过）。
- [文档] strategy-compare-deck.md 新增 §2.9「2026-11-16 处置：交流电关闭显示器与睡眠」：把交流电的关闭显示器与进入睡眠在本机全部 3 个电源方案上一起设为从不（屏保同步关闭），并写明为什么必须按全部方案而不是只改活动方案——同一天内活动方案在节能与平衡之间来回切过，只改当前方案会被切走而失效；同时记录电池侧睡眠与唤醒定时器保持原值、处置前后读数已导出到本地产物目录、逐条回滚命令，以及「这条只解决睡眠期间被拒的一半场景，不解释 11-04 至 11-06 醒着仍零启动」的边界。
- [修复] 撤回并更正 strategy-compare-deck.md §2.8 里已过期的电源读数：原文写「关闭显示器交流 5 分钟 / 进入睡眠交流 20 分钟 / 电池下禁止唤醒定时器」，复测（同会话只读 powercfg、未改动任何设置）为方案从节能切到平衡、关显示器与睡眠均为交流 60 分钟 / 电池 120 分钟、唤醒定时器交直流均启用。同时删掉「20 分钟睡眠超时正好等于 20 分钟触发周期」那条推理（复测下不成立，故障期方案无历史记录），把「电池下唤醒定时器禁用」的现存风险改为复测值，并补一条边界：该拒绝码在本仓历史上已出现三种不同成因（py.exe 直调形态被拒、任务条件不满足、审计注释解释为拒绝重复实例），本次故障不能只归因睡眠，须按日志有无 start 行、单轮实际耗时、触发栅格与运行窗口是否重叠三条分别判。
- [文档] strategy-compare-deck.md 新增 §2.8「电源与睡眠对调度的影响（2026-11-16 实测）」：把「自动黑屏」与「进入睡眠」分开写清——关显示器（交流 5 分钟 / 电池 120 分钟）不拦任何任务，进入睡眠（交流 20 分钟 / 电池 120 分钟、仅支持 S3）才会让无唤醒权限的任务在触发时被任务层拒绝，且 20 分钟睡眠超时正好等于 intraday 的 20 分钟周期；用 System 日志 168 条恢复记录的唤醒源清单作决定性证据（10 个 DSA 任务出现过、47 次电源按钮，而 DSA_Deck_Intraday 出现 0 次），同时列出两个硬反例（11-04 至 11-06 零睡眠仍全失败；11-16 11:05 后醒着仍连续 5 个栅格零启动）证明睡眠只是放大器而非主因，并写明电池下允许唤醒定时器禁用会导致拔电后 WakeToRun 失效这一现存风险与三条处置命令。
- [修复] 更正第 33 轮的自校验断言错误：该轮把「策略级熔断一级 1 行」写成硬编码常量（沿用第 32 轮只看到 1 行的旧印象），实测是 2 行，于是把按实测生成的正确文档判成失败。本轮重新分类全量日志（共 15381 行、含「熔断」3218 行 = 数据源熔断器 378 + 数据源降级跳过 2838 + 策略一级 2 + 策略二级 0 + 其他 0，求和与总数一致），并在 strategy-compare-deck.md §12.1 把「2 行」展开说明出处：1 行出自盘中轮输出（前缀「盘中轮:」）、1 行出自当日收盘报告渲染行（前缀「· 」），是同一条熔断消息的两个落点而非两次独立触发。
- [文档] strategy-compare-deck.md 新增 §12.1「熔断一级的实际执行与状态持久化（2026-11-16 实测）」：用消息与记账、持仓数量、现金净值、_control 的四个 crash 字段、以及 runner 的熔断二级分支五层证据，证明 2026-11-16 那次「F/F2 减1/3」确实成交（F SZ301037 由 100 股降为 67 股；F SZ301519 由 200 股降为 134 股；F2 SZ001396 由 200 股降为 134 股，即保留三分之二的整手取整），并把「日志里含熔断的行绝大多数是数据源熔断器（378 行 + 2838 行跳过），策略级只有熔断一级与熔断二级（2 / 0 行）」这条排查口径写清，避免把行情降级误读成策略清仓、或把已成交的减仓误读成未生效。
- [修复] 更正 strategy-compare-deck.md §13 关于 N 槽的一句失实描述：原文写「任务日志里 N 相关行数为 0」，实测日志里有 18 行与 N 相关，但全部是每日报告与审计的渲染行（金额行 8 行、空仓行 8 行），扫描执行行与调仓行为 0 行、账本 `_actions` 里 N 相关 0 行；同轮把「不写任何消息」按实测收紧（就绪提示是否出现在任务日志：本次统计 0 行），并写清「子任务返回空列表被 `_subtask_registry_pass` 记为完成」这一机制，避免再用错判据把渲染行当成 N 槽在跑的证据。
- [文档] strategy-compare-deck.md §13 已知局限补「N_技术形态对照：数据停更导致静默跳过」：数据本体 stock_daily 最新 bar 停在 2026-09-30（age=47.9 天，超 10 天阈值），sequoia_ready() 恒 False 后 sequoia_scan() 直接返回空列表且不留消息，于是该槽零持仓、零调仓、日志零行、长期 0.00%，而 rebalance_done 仍记为 all；写明这是数据管道停更 + 跳过不留痕，0.00% 不得当绩效证据，且其 prereg 死亡条件永远无法触发。
- [文档] strategy-compare-deck.md §13 同时补「Y_确定性收益：只有到期回填，没有自动建仓入口」：repo_maturity_pass 有完整到期回填实现，但全仓无任何代码写 fixed_value / maturity_date / rate_pct，月末与节前只有提示文案，故 0.00% 是「窗口未到 + 建仓靠人工」，不能当零回撤证据。
- [修复] `strategy-compare-deck.md` §2.6 里「13:00:00 与 13:20:20 两个栅格 on-grid 启动」与同节新增的全天定稿条目自相矛盾（会让读者以为只验了两轮）：改为「前两个栅格（13:00:00 与 13:20:20）on-grid 启动（当日其余栅格见下条全天定稿）」，历史数据不动、只消歧义；同日实测为 11 个按点栅格全部 exit=0。
- [文档] strategy-compare-deck.md 新增 §2.7「非零退出码分类」：把任务层拒绝（0x800710E0）、同步启动器运行期状态（0x00041301）、脚本设计性失败（0x1：PIT 活跃券刷新失败或盘前关键项 FAIL）、进程被中断（0xC000013A）四类分开写清是否属故障与处置方式，并记录 11-16 三条非零全部源自当日网络故障、PIT 已由 16:40 轮补齐（更新 294 只、失败 0、17:03 以 0 收尾）；此前审计「任务结果」每天报非零但无人区分，容易把日常噪声当成真故障。
- [文档] `strategy-compare-deck.md` §2.6 补全天定稿实测：当日 11 个按点栅格（13:00 至 16:20）全部按点启动且全部 exit=0，当日【异常】计数 0；收盘轮三次唤醒与两次恢复均 exit=0，账本 marks 由 18 增至 19、close_done 推进到 2026-11-16；顺带写明 20:00 审计仍判「样本不足, 无法判定」属评估期只有 14 个交易日的预期结果，与既有的 marks 连续性缺口不可回填，避免把审计结论文本当故障。
- [修复] `strategy-compare-deck.md` §2 里 `DSA_Deck_Intraday` 的现行任务定义仍是修复前状态（09:20–15:20、StartWhenAvailable=False、ExecutionTimeLimit 30 分钟、异步启动器）：11-16 已实测改为 09:20–16:20、StartWhenAvailable 与 WakeToRun 打开、上限 PT25M、同步启动器，13:00 与 13:20 两个栅格均 on-grid 启动并以 exit=0 结束（任务结果 0x00041301 运行时码属预期），账本 `_control.event_scan_last` 由 20261103_PM 推进到 20261116_PM；同轮补写实测对照小节与回滚命令，避免文档继续描述已不存在的任务定义。
- [修复] 第 79 轮的变异测试 A 实际未执行：当时解析 `.env.example` 只认行首键名，而 `LLM_TIMEOUT_SEC` 在样例里是注释键形态（`# KEY=...`），整行被跳过，于是写出了没有证据的「A 已阻断」。本轮按「先剥 `#` 再解析」重做：删掉该行后门禁以 gap=1 退出 1，还原后 sha256 与基线一致。
- [测试] 变异 B 复跑确认口径边界：临时追加一条未文档化键后 `undocumented` 由 0 变 1，但 `--strict-config-keys` 仍退出 0。因此阻断只覆盖 stale 与 gap，「只补样例不补文档」不会变红，需人工 review 兜底（已在 `DOCUMENTATION-STANDARD.md` §8.1 写明）。
- [文档] 终检报告 §1 的两个负向验证行改为本轮实测数据，并补「`.env.example` 两次变异后均回到基线 sha256（7ced39a237412659）」这一还原证据。
- [测试] 对第 77 轮接入的 `--strict-config-keys` 做变异测试：临时从 `.env.example` 删掉 `LLM_TIMEOUT_SEC`（已文档化且在代码里读取）后，门禁以 `gap=1` 退出 SKIP，证明它真的会拦；随后按原始字节还原，sha256 与基线一致（7ced39a237412659）。
- [修复] 纠正 `DOCUMENTATION-STANDARD.md` §8.1 的失实口径：原文称 `--strict-config-keys`「任一非空时退出 1」，实现是 `drift = stale + gap`，`undocumented` 只报告。变异测试实测：追加一条未文档化键后 `undocumented=1` 但退出 0。规范已改为「stale / gap 阻断、undocumented 只报告，需人工 review 兜底」。
- [文档] 终检报告 §1 增加两行负向验证证据与口径纠正说明，避免把「接进了 CI」当成「证明过会拦」。
- [修复] 纠正第 77 轮对 `.github/workflows/ci.yml` 的错误结论：那一轮把 PyYAML 校验写成 `python -c '...'` 内联执行，PowerShell 剥掉外层单引号后 Python 收到 `open(.github/workflows/ci.yml)` 的语法错，于是 YAML 解析被误记为 EXIT=1、ai-governance 步骤数被误记为 0。本轮改为先写 `.scratch/validate_ci_yaml.py` 再执行，YAML 解析 EXIT=0，ai-governance 实测 6 条步骤且包含 `--strict-config-keys`。
- [测试] 补充 CI 等价值证据：`python daily_stock_analysis/scripts/check_docs.py --strict-config-keys` 从仓库根执行 EXIT=0，与在 `daily_stock_analysis` 下执行（EXIT=0）一致；新增阻断步骤的 `working-directory` 与原有步骤同构。
- [改进] `check_docs.py --strict-config-keys` 接入 CI：`.github/workflows/ci.yml` 的 `ai-governance` 新增一步，与既有 `--check`、`--strict-headers` 同级阻断。此前它只是本地体检项，stale / gap / undocumented 全为 0 后才有条件升级为基线；升级后新增配置键若未同步 `.env.example` 或配置文档，PR 会直接变红。
- [文档] `AGENTS.md` 的 CI 覆盖矩阵与「配置键漂移」提示、`DOCUMENTATION-STANDARD.md` §8.1 的配置键口径同步改为「由 `--strict-config-keys` 阻断」，删掉「只作体检、不进 CI」的旧说法，避免规则与工作流再次漂移。
- [chore] 本轮只改工作流与两篇治理文档，未触碰检查器逻辑与测试；`--config-keys` 实测 [docs-config] env=334 docs=11 doc_keys=302 stale=0 gap=0 undocumented=0 backtick_only=32，`--strict-config-keys` EXIT=0。
- [文档] 补 23 个此前未文档化的配置键（`FEISHU_*` 2 个、`WEBUI_*` 2 个、`PYTDX_*` 2 个，以及 17 个单项键（ANSPIRE_LLM_ENABLED、SNAPSHOT_SOURCE_PRIORITY、INDUSTRY_PROVIDER_MAX_BOARDS、FINNHUB_API_KEY、ALPHAVANTAGE_API_KEY、LITELLM_LOCAL_MODEL_COST_MAP、DECISION_SIGNAL_RETENTION_DAYS、ANALYSIS_HISTORY_RETENTION_DAYS、REPORT_RETENTION_DAYS、DATA_PURGE_INTERVAL_SECONDS、NEWSNOW_BASE_URL、EVENT_ARBITRAGE_MONITOR_ENABLED、BOND_NEW_ISSUE_MONITOR_ENABLED、MARKET_MONITOR_INTERVAL_MINUTES、WEBHOOK_VERIFY_SSL、ADMIN_SESSION_MAX_AGE_HOURS、EFINANCE_CALL_TIMEOUT））：说明列逐字取自 `.env.example` 注释，样例默认与代码读取点均为实测，静态搜不到字面量的键如实标注「可能由前缀拼装」，未凭记忆补写语义。
- [文档] `--config-keys` 的 undocumented 由 23 降到 0（按 11 篇配置文档全文口径），stale 与 gap 均为 0，`--strict-config-keys` 实测 EXIT=0；该口径只覆盖这 11 篇文档，不代表全仓文档都覆盖了这些键。
- [文档] 补 21 个此前未文档化的配置键，按族新增 6 个小节：## 配置键参考：PORTFOLIO_ 族 @ daily_stock_analysis/docs/full-guide.md（前缀命中 1 次，5 个键）；## 配置键参考：NEWS_ 族 @ daily_stock_analysis/docs/full-guide.md（前缀命中 3 次，4 个键）；## 配置键参考：STOCK_ 族 @ daily_stock_analysis/docs/full-guide.md（前缀命中 13 次，3 个键）；## 配置键参考：ETF_ 族 @ daily_stock_analysis/docs/settings-help.md（前缀命中 0 次，3 个键）；## 配置键参考：POSITION_ 族 @ daily_stock_analysis/docs/settings-help.md（前缀命中 0 次，3 个键）；## 配置键参考：MONEYFLOW_ 族 @ daily_stock_analysis/docs/settings-help.md（前缀命中 0 次，3 个键）。说明列逐字取自 `.env.example` 注释，样例默认与代码读取点均为实测，静态搜不到字面量的键如实标注「可能由前缀拼装」，未凭记忆补写语义。
- [文档] `--config-keys` 的 undocumented 由 44 降到 23（按 11 篇配置文档全文口径），stale 与 gap 均为 0，`--strict-config-keys` 实测 EXIT=0。
- [修复] `docs/CHANGELOG.md` 最后一处引用失实基线数字的历史条目已整行重写（不再引用那串数字对比，改为陈述「基线误记为 5、正确 77」）：上一轮的匹配条件写成了关键词「基线错误」，实际那行是「失实基线表述」，所以当时 `clRewritten=0`，等于没改。
- [测试] 交付自校验口径修正：`AGENT_` 族「是否已文档化」必须按 11 篇配置文档全文判定，不能只看 `LLM_CONFIG_GUIDE.md` 单篇——第 73 轮把单篇结论当成发布前自检，误报 1 项红；本轮按 11 篇全量复算，实测未文档化 44 个、`AGENT_` 族 11 篇均未收录 0 个。
- [文档] `LLM_CONFIG_GUIDE.md` 的「AGENT_ 族」配置键参考补 12 行，把余下的 `AGENT_*` 键补齐（说明取自 `.env.example` 注释，样例默认与代码读取点均为实测）；`--config-keys` 的 undocumented 由 56 降到 44。
- [修复] `docs/CHANGELOG.md` 里两行含失实基线表述的历史条目按事实重写：不再引用那串表述，改为「基线误记为 5、正确为 77」的说法，避免读者把失实数字当成结论；`--config-keys` 侧 stale 与 gap 仍为 0。
- [文档] 补 7 个此前未文档化的 `STRATEGY_*` 配置键：daily_stock_analysis/docs/full-guide.md :: ## 配置键参考：STRATEGY_ 族（7 个键，13 行）。说明列逐字取自 `.env.example` 注释，样例默认与代码读取点均为实测，静态搜不到字面量的键如实标注「可能由前缀拼装」。
- [修复] 清理交付文档与 `docs/CHANGELOG.md` 中残留的失实基线对比表述：该表述把 undocumented 的基线记成 5（正确为 77），源于第 70 轮脚本按「跳过注释键」口径只数到 57 个键；现已统一改为按包含注释键的口径（334 个键）表述，并逐行重写涉及该数字的历史条目。
- [文档] `--config-keys` 的 undocumented 实测为 56（写前 63），stale 与 gap 均为 0，`--strict-config-keys` EXIT=0。
- [文档] 补 12 个此前未文档化的 `SCREENING_*` 配置键：daily_stock_analysis/docs/full-guide.md :: ## 配置键参考：SCREENING_ 族（选股与快照链路）（12 个键，18 行）。说明列逐字取自 `.env.example` 注释，样例默认与代码读取点均为实测，静态搜不到字面量的键如实标注「可能由前缀拼装」。
- [修复] 更正第 70 轮的基线错误：其脚本解析 `.env.example` 时遇到注释掉的键直接跳过，只数到 57 个键（真实 334 个），导致报告中出现「undocumented 由 77 降到 76」这一失实对比；现按包含注释键的口径重算，正确基线为 77，本轮为 76 -> 63。
- [文档] 补 1 个此前未文档化的配置键：daily_stock_analysis/docs/LLM_CONFIG_GUIDE.md :: ## 配置键参考：AGENT_ 族（Agent 工具链路）（1 个键，7 行）。说明列逐字取自 `.env.example` 注释，样例默认与代码读取点均为实测，静态搜不到字面量的键如实标注「可能由前缀拼装」，未凭记忆补写语义。
- [文档] `--config-keys` 的 undocumented 由 76 降到 63（第 70 轮补 `AGENT_SKILLS` 时该行为 77 -> 76；第 70 轮误记为「由 77 降到 76」，根因是其脚本解析 `.env.example` 跳过注释键、只数到 57 个键，本轮已更正）；stale 与 gap 仍为 0，`--strict-config-keys` 实测 EXIT=0。
- [修复] `llm-providers.md`「LLM 配置键参考」的通道表 17 行标签去掉行内代码：配置键体检会把行内代码内、形状像键名的 UPPER_SNAKE token 当作配置键，`MY_PROXY` 这类带下划线的通道名因此被判成 stale（本文档 stale 从 0 变 1）；通道名不是配置键，改为纯文本后 `--strict-config-keys` 实测 EXIT=0。
- [文档] 同一节补一行格式说明：通道列是通道名、不加行内代码，配置键一律以完整键名给出；`DOCUMENTATION-STANDARD.md` §8.1 同步补「表格里的通道、厂商与分组标签不加行内代码」的可机检规则，堵住同类写法在其它文档复现。
- [修复] `llm-providers.md`「LLM 配置键参考」的通道表把 17 个厂商名截掉了首字母（`DASHSCOPE` 显示成 `ASHSCOPE`、`OPENAI` 显示成 `PENAI`、`MY_PROXY` 显示成 `Y_PROXY` 等）：根因是生成脚本按 `slice(5, ...)` 取厂商名，而 `LLM_` 前缀只有 4 个字符。现已按 4 取，并逐通道核对与 `.env.example` 的实际键名一致。
- [文档] 同一节的通道表从「字段名」升级为「完整键名」（每个通道列出 `LLM_<VENDOR>_*` 的真实键名，最多 5 个），读者可直接复制；`--config-keys` 的 undocumented 由 121 降到 77。
- [修复] 该节自身引入的 0 条 stale 已清（无）：列举已删或未落地键时一律不加行内代码标记，否则这些键会立刻变成新的未解析项。
- [文档] `llm-providers.md` 新增「LLM 配置键参考」：单键通用配置 9 项（超时、输出上限、温度、prompt cache 三键、usage HMAC 两键、usage 保留天数）、渠道族键命名契约 6 条，以及按 `.env.example` 实测生成的服务商通道表（17 个通道，逐个标注已收录的 `_PROTOCOL` / `_BASE_URL` / `_API_KEY` / `_MODELS` 字段）。键名与默认值取自样例文件注释与 `src/config.py` 读取点，未凭记忆补写。
- [文档] 补「读取方式」小节：渠道族键由通道名与字段名在 `src/config.py` 里拼装读取，逐键 grep 字面量搜不到不代表未使用；判断失效请用 `check_docs.py --config-keys` 的 stale / gap 分类。这条写进文档是为了堵住后续把动态键误判成废配置的路径。
- [修复] `tests/test_check_docs_config_keys.py` 顶层用例定义前补齐两空行（flake8 E302）：上一轮的修复脚本在 `daily_stock_analysis` 工作目录下仍传了仓库根相对路径，flake8 只报 `E902 FileNotFoundError`、补空行逻辑一次也没执行，本轮改用项目内相对路径并加确定性兜底后转绿。
- [测试] 治理回归测试共 19 条全部通过；`--config-keys` 摘要 env=334 / stale=0 / gap=0 / undocumented=-1 / backtick_only=-1，全文匹配口径与检查器输出一致。
- [修复] `check_docs.py --config-keys` 的 undocumented 口径改为文档全文匹配：此前只把「反引号包裹且所在行无历史标注」的 token 记为文档提及，同一个 .env.example 会同时得出两个数字（检查器 164、全文匹配 124），属人为定义不一致。旧口径保留为 backtick_only 一并输出，便于对照与追溯。
- [测试] `tests/test_check_docs_config_keys.py` 新增 `test_undocumented_definition_is_plain_text`：断言摘要含 backtick_only 字段，且 undocumented 不超过 env 总数。
- [文档] `DOCUMENTATION-STANDARD.md` §8.1 写清 stale / gap / undocumented 三个名称的精确定义，并明确「反引号口径统计的是以代码标记提及，与全文口径不可混用」。
- [文档] `.env.example` 转图小节注释改为实测来源：share-images 转图链路 + `tests/test_daily_analysis_workflow_notification_env.py` 的 workflow env 断言；`.github/workflows` 与 `.github/scripts` 的命中数直接写进注释，不再声称「由 workflow 声明」。
- [改进] `check_docs.py --config-keys` 的代码语料同时纳入 `.github/scripts/*.py`：GitHub 自动化脚本与 workflow 一样会读取配置键，只扫后端会让这类消费点被判成 stale。
- [文档] 自包含终检报告补 undocumented 前缀分布：124 个未文档化键按首段前缀拆成 30 桶，头部为 LLM(47)、AGENT(13)、SCREENING(12)、STRATEGY(7)、PORTFOLIO(5)；处置方向是按配置族补专题文档，不是逐键塞进 full-guide。
- [改进] `check_docs.py --config-keys` 代码语料扩到 `.github/workflows/*.yml` 与 `.github/scripts/*.py`：GitHub 自动化链路会用 env 映射消费配置键，只扫后端 `.py` 会漏掉这一类消费点。**本轮实测该两个转图键在 `.github/workflows` 0 处命中、在 `.github/scripts` 0 处命中、在 tests 里 1 处命中**——所以它们不是「由每日分析 workflow 声明」，而是由测试断言与转图文档/链路背书；上一轮把这句写成了 workflow 声明，属未验证推断。
- [修复] `.env.example` 补 `MARKDOWN_TO_IMAGE_CHANNELS` / `MARKDOWN_TO_IMAGE_MAX_CHARS` 两个注释占位（留空、不设默认值），与转图链路实际消费一致。
- [文档] `DOCUMENTATION-STANDARD.md` §8.1 的配置键条目去掉具体数值与「零漂移」断言：上一版写「复测为零漂移」，而同期实测仍有 2 条 stale，属自造失真；现改为只写口径与三类处理方式，数值以 `--config-keys` 实测为准。
- [文档] `daily_stock_analysis/.env.example` 补 13 个后端已在读取、样例原先未列出的键，全部以注释占位（`# KEY=`）形式给出：占位留空，不设默认值，避免空串把 `os.getenv` 的默认值回退语义改掉；取值与语义仍以 `docs/full-guide.md` 与 `docs/LLM_CONFIG_GUIDE.md` 为准。
- [改进] `check_docs.py --config-keys` 口径补齐：扫描文档时跳过含历史标注（已删除 / 已移除 / 已废弃 / deprecated / removed 等）的行，与 `--refs` 保持一致；并把东财接口的 `RPTA_WEB_KZZ_LS` 一类参数名按 `skip_tokens` 排除——它是 API 的 `type=` 取值，不是配置键。
- [文档] 自包含终检报告补上配置键体检一行：[docs-config] env=319 docs=11 doc_keys=172 stale=3 gap=13 undocumented=163，此前报告完全缺这一项，属交付证据不完整。
- [文档] `DOCUMENTATION-STANDARD.md` §8.1 登记「配置键已知缺口」口径：stale / gap 两类均按缺口登记、不列举具体键名，处理方向为「确认在用则补 `.env.example`，确认废弃则改文档」，未确认前不回写，避免把未验证默认值写进配置样例。
- [修复] `check_docs.py` 三个子命令分发错位的根因修复：第 42 轮按锚点 `_run_ref_check(strict=` 插入分发时先命中 `def _run_ref_check(strict=False):`，`--config-keys` 的两行分发被写进函数体内部，导致 CLI 落到 argparse 直接退出 2；现把 `--headers` / `--refs` / `--config-keys` 三组分发统一重建在 `if __name__ == "__main__":` 守卫内并固定顺序。
- [修复] 第 42-43 轮关于 `--config-keys` 的结论作废重述：此前记录的「改为纯字符串实现后可用」并未实测通过，真实状态是该子命令从未进入分发；本轮实测后 可用。
- [修复] `check_docs.py --config-keys` 首版实现不可用（运行时 EXIT=2、测试 2 条失败）：正则用法在写入时被转义破坏，改为纯字符串切分与字符级校验，不再依赖正则；同时补上 `*_KEYS` 复数模式、`FEISHU_` 前缀与 `API_KEYS` / `ENV_FILE` / `BEFORE_STAGE` / `DURING_STAGE` / `AFTER_STAGE` 等模板化 token 的排除，避免把它们误判成配置键。
- [测试] `tests/test_check_docs_config_keys.py` 同步改为 6 字段摘要解析，并把断言换成「前缀与复数 token 不得出现在漂移清单」。
- [chore] 清理 `AGENTS.md`、`docs/CHANGELOG.md`、`docs/DOCUMENTATION-STANDARD.md`、`docs/coding-standards.md` 与新增治理测试文件的末尾多余空行，`git diff --check` 恢复零告警。
- [改进] `check_docs.py` 新增 `--config-keys` / `--strict-config-keys`：比对 `.env.example`、11 篇配置类文档与后端 `src` / `api` / `bot` / `data_provider` / `scripts` 的 `.py` 语料，报告 stale（仅文档有、代码也没有）/ gap（文档与代码都有、`.env.example` 缺失）/ undocumented（仅 `.env.example` 有）三类漂移；默认只报告，严格模式有 stale 或 gap 即退出 1，不接入 CI 阻断链。
- [测试] 新增 `tests/test_check_docs_config_keys.py`：覆盖报告模式不阻断、严格模式退出码跟随 stale+gap 之和、前缀写法（如 FEISHU_）不误报。
- [文档] `DOCUMENTATION-STANDARD.md` §8.1 补配置键体检口径与排除项，`AGENTS.md` §6 补对应提示。
- [chore] 清理 4 个文件末尾的多余空行（`git diff --check` 的 new blank line at EOF）：AGENTS.md、docs/CHANGELOG.md、docs/DOCUMENTATION-STANDARD.md、docs/coding-standards.md，修前 EXIT=2、修后 EXIT=0。
- [文档] 终检报告的中英对照口径改为章节数：英文标题本就是中文标题的译文，按标题字符串相等比对必然全量不一致（上一版据此误报 8 组章节漂移）；现只比章节数并逐条登记刻意差异（bot-command_EN 少收消息机制 1 节、INDEX_EN 与中文索引构成不同）。
- [修复] `tests/test_check_docs_refs.py` 顶层 `test_documentation_standard_has_no_unresolved_refs` 前补齐两空行（flake8 E302），项目 lint 口径（`setup.cfg`，120 列）恢复零告警。
- [修复] `DOCUMENTATION-STANDARD.md` §8.1「已知缺口」条目再次误用行内代码列举已删路径，使规范自身贡献 4 条未解析项（`--refs` 由 8 条涨到 8 条）；已改回纯文本并写死「列举已删路径一律不加反引号」约束，实测降回 3 条。
- [测试] `tests/test_check_docs_refs.py` 新增 `test_documentation_standard_has_no_unresolved_refs`：规范文档自身不得出现在 `--refs` 未解析清单，堵住同类自造回归。
- [修复] `quant_research/docs/ROADMAP.md` 模块盘点表中 `backtest/convertible.py` 按磁盘实证改为 `backtest/convertible/`（实际为包目录，模块清单口径未变）。
- [改进] `check_docs.py --refs` 新增历史陈述行跳过规则：同一行含「已删除 / 已移除 / 已废除 / 已废弃 / 已下线 / 已取代 / 已不存在 / 已停用 / deprecated / removed / deleted / obsolete」等标注时，该行路径引用视为历史陈述、不计未解析；未解析数量以 `--refs` 实测输出为准，不写死条数。
- [测试] `tests/test_check_docs_refs.py` 新增 `test_history_marked_lines_are_skipped`：确认已标注删除的路径不再出现在未解析清单。
- [文档] `DOCUMENTATION-STANDARD.md` §8.1 补「历史陈述行」规则，并把「已知缺口」改为不含具体条数的表述，避免规范文本随体检结果漂移。
- [修复] `quant_research/HANDOFF.md` 中 `convertible/snapshot.py` 补 `backtest/` 前缀，改指实际存在的 `backtest/convertible/snapshot.py`；未解析引用由 9 条降至 8 条。
- [文档] 自包含终检报告按第 32-33 轮真实数据重写（上一版仍写「剩余未解析 10 条」，与实测 9 条不一致），门禁摘要、结构复核与已知缺口清单统一由当轮实测生成。
- [修复] `tests/test_check_docs_refs.py` 顶层 `def` 前补齐两空行（flake8 E302），恢复项目 lint 零告警。
- [修复] `multi-strategy-contract.md` 中 `agent/skills/` 改指实际存在的 `src/agent/skills/`。
- [改进] `check_docs.py --refs` 跳过规则补充运行时与第三方产物目录：`paper_tracking`、`postclose` 按运行时产物处理，`file_fold`（akshare 数据目录）、`dsa-strategy-validation`（`.scratch` 下的验证产物）按本地产物处理；未解析清单由 13 条降至 10 条，剩余均为历史文档引用已删模块，按 §8.1 已知缺口登记。
- [测试] `tests/test_check_docs_refs.py` 新增 `test_runtime_and_external_artifact_tokens_are_skipped`：验证运行时与第三方产物路径不再出现在未解析清单。
- [修复] `DOCUMENTATION-STANDARD.md` §8.1「已知缺口」条目去掉行内代码：该条目列举的本就是已删模块路径，加反引号会把它们变成新的未解析项（`--refs` 未解析数因此从 18 升到 22）；现已改为纯文本并明示「列举已删路径不得使用代码标记」。
- [修复] 端点并列写法纠正：`FAQ.md` / `FAQ_EN.md` / `LLM_CONFIG_GUIDE.md` / `LLM_CONFIG_GUIDE_EN.md` 中 `api/generate/api/show` 拆为 `/api/generate` 与 `/api/show` 两个独立端点，避免两个端点合写成一个代码标记后被当成路径。
- [修复] `full-guide.md` 中 `src/report.py` 改指实际存在的 `src/services/report_renderer.py`。
- [chore] 纠正第 29 轮台账失真：该轮脚本用于匹配未解析清单的正则未命中，导致「端点写法」与「`src/report.py`」两条修复实际为空操作；本轮按真实命中重做并逐条打印上下文作为依据。
- [文档] `DOCUMENTATION-STANDARD.md` §8.1 增补 `--refs` 已知缺口登记：quant 历史执行记录与 `EXECUTION-BLUEPRINT.md` 中指向已删模块的引用按缺口登记、不回写，新增语句不得再引用已删模块。
- [修复] `check_docs.py --refs` 收口上一轮引入的 lint 与统计缺陷：删除未使用的 `had_slash`（F841）、空行收敛（E303）、摘要行补 `skipped` 计数；`tests/test_check_docs_refs.py` 同步 5 字段解析并修正 E302。
- [修复] `AGENTS.md` 第 3 节「报告生成」一行修正上一轮的重复替换文本，改指 `report_language.py` / `report_schema.py` / `services/report_renderer.py`，历史目录 `src/reports` 仅作文本说明、不再作为反引号路径出现。
- [改进] `--refs` 增加约定路径豁免（`docs/adr`、`CONTEXT.md`）与「纯数字段」识别：`600519/SH600519/600519.SH` 这类多选一写法不再计入未解析。
- [改进] `check_docs.py --refs` 跳过口径细化：运行时产物（路径含 `data` / `output` / `logs` 段）、构建产物（`build` / `dist` / `lib`）、第三方包内部路径（`akshare` / `tushare` / `futu`）、「多选一代码写法」（如 `600519/SH600519/600519.SH`）不再计入未解析，输出新增 `skipped` 计数。
- [修复] 失效引用收敛：`AGENTS.md` 去掉已不存在目录 `src/reports/` 的反引号并标注历史；`decision-layer-changelog.md` 与 `strategy-catalog.md` 的 `strategies/*.py` 补 `src/services/` 前缀；`docs/agents/domain.md` 中尚未建立的 `docs/adr` 改为计划说明。
- [测试] `tests/test_check_docs_refs.py` 新增跳过口径断言：多选一代码写法与构建产物路径不得出现在未解析清单。
- [修复] `check_docs.py` 清理新增 `--refs` 逻辑引入的多余空行（flake8 E303），恢复项目 lint 零告警。
- [修复] 失效路径引用收敛：`AGENTS.md` 中不存在的 `src/reports/` 改指实际报告模块；`SKILL.md` 改指真实存在的 `src/analyzer.py` 与 `docs/openclaw-skill-integration.md`。均为 `check_docs.py --refs` 体检发现、经磁盘核对后修正，未改动任何结论性描述。
- [改进] `check_docs.py` 新增 `--refs` / `--strict-refs`：体检正文反引号路径引用能否在磁盘解析（多基准 + 剥离 `::符号` 与 `:行号` + 目录引用按尾斜杠识别 + `data/` `output/` 等运行时路径单列 + `CHANGELOG.md` 与 `reports/` 豁免历史条目）；默认只报告，严格模式未解析即退出 1，不接入 CI 阻断链。
- [测试] 新增 `daily_stock_analysis/tests/test_check_docs_refs.py`：覆盖 `--refs` 不阻断、`--strict-refs` 退出码跟随未解析数、计数自洽与 `--check` 仍通过。
- [修复] `account-decision-rules.md` 中 `docs/decision-layer-changelog` 补 `.md` 扩展名，消除同文档内自相矛盾的失效引用。
- [修复] `check_docs.py` 在模块级 `if __name__` 前补齐两空行（flake8 E305），使 `flake8` 在项目 `setup.cfg`（`max-line-length = 120`）下对本次改动的三个 Python 文件零告警；上一轮同位置条目记为已修但未生效，根因是行号解析取错字段（列号当错误码），本轮按实际输出复核。
- [修复] `check_docs.py` 清理 flake8 样式问题：E303 多余空行、E305 顶层定义后缺一行、W391 文件末尾空行；同时纠正上一轮 lint 结论失真——包装命令末尾的 `Write-Output` 覆盖了 `$LASTEXITCODE`，导致真实失败被误报为通过，本轮改为 `exit $LASTEXITCODE` 透传退出码。
- [文档] 治理镜像补验证清单：`.github/copilot-instructions.md` 与 `.github/instructions/governance.instructions.md` 新增「验证命令」小节（`check_docs.py --check` / `--strict-headers` / `check_ai_assets.py` 三条），与 `AGENTS.md` 验证矩阵对齐；其余镜像（`backend` / `client` 指令、`.claude/skills/*`）无命令清单，保持只引用 `AGENTS.md` 作为唯一真源，不改写。
- [修复] `ai-governance` 新增的 `check_docs.py --strict-headers` 步骤补 `working-directory: daily_stock_analysis`：该 job 默认工作目录是仓库根，缺这一行会按错误的脚本路径直接失败、误阻断 PR；同时清掉步骤前与文件末尾的多余空行。
- [改进] `ai-governance` CI 任务在 `check_docs.py --check` 之后新增 `--strict-headers` 步骤：头注三要素基线 80/80 通过，后续缺头注即阻断 PR；同步 `DOCUMENTATION-STANDARD.md` 第 8.1 节、`AGENTS.md` 验证矩阵与 `coding-standards.md` 的落点口径。
- [测试] 新增 `daily_stock_analysis/tests/test_check_ai_assets.py`：锁定 `check_ai_assets.py` 的 `[ai-assets] OK` 成功输出，以及 `AGENTS.md` / `CLAUDE.md` 缺失时的 fail-fast 退出码与错误文案（用临时仓库骨架，不改动真实检出）。
- [修复] `research-artifact.md` 收敛为单一事实源：删除被表格取代的重复字段列表，补回上一轮因表头相同被跳过的 Evidence 字段表，标题文字保持不变以免打断既有锚点；事实条目未增删。
- [文档] `research-artifact.md` 补契约表：顶层字段、Thesis、Evidence、Invalidation 四张表 + 兼容阶段表 + 「边界与失败语义」；原有列表逐条保留，未新增未验证字段。
- [文档] `stock-profile-api.md` 补块级响应契约、请求参数与错误码、变更影响面三张表，明确每块允许状态、失败语义与回滚面。
- [文档] `ytm-true-preregistration.md` 结构对齐：一至三节标题显式化为「假设与动机 / 参数空间与实验设计 / 验收门槛与拒绝条件」，新增「结构对齐说明」节；正文门槛、判定表与 FAIL 结论未改动，`HANDOFF.md` 对 40-48 行的引用仍然有效。
- [改进] `check_docs.py --headers` 豁免改为按路径判定：只有根 `README.md` 与 `docs/README_EN.md` / `docs/README_CHT.md` 豁免，`strategies/README.md`、`examples/grok_bot/README.md`、`quant_research/README.md` 重新纳入检查（checked 77→80）；argv 分发移入 `__main__`，import 不再触发退出。
- [测试] 新增 `daily_stock_analysis/tests/test_check_docs_headers.py`：覆盖 `--headers` / `--strict-headers` / `--check` 三种模式的退出码、`checked/exempt/missing` 统计口径与豁免目录不误报。
- [文档] 英文文档状态行统一为双语（如 `> Status: Reference (参考)`），保留规范状态词的同时消除中英混排歧义。
- [改进] `check_docs.py` 新增 `--headers` / `--strict-headers`：按规范 §5.1 口径体检头注三要素，豁免模板、测试夹具与本地 agent / 报告产物目录；默认只报告，严格模式缺失即退出 1，`--check` 阻断链不变。
- [文档] 收口剩余三篇运维文档：`bot-command` 补调度与已知局限、`data-source-matrix` 补回滚与已知局限、`disaster-recovery` 补已知局限，运维类文档三件套覆盖完整。
- [文档] 语义层补齐：`DEPLOY`、`DEPLOY_EN`、`data-source-stability`、`deploy-webui-cloud`、`desktop-package`、`zeabur-deployment`、`feishu-handoff`、`notifications`、`bot-command_EN` 按「调度 / 回滚 / 已知局限」补节，内容以仓库现有脚本、计划任务名与镜像 tag 为准。
- [文档] 中英章节漂移显式化：`DEPLOY_EN` 补回滚与已知局限并指向云端 WebUI 文档，`bot-command_EN` 标注未翻译章节并以中文版为真源，`INDEX_EN` 新增 Sync Notes 说明中文独有章节属有意省略。
- [文档] 全量文档头注收敛：按「定位 / 状态 / 关联」补齐产品文档首屏三要素，状态取自 `docs/INDEX.md` 与 `quant_research/docs/INDEX.md` 登记；`DOCUMENTATION-STANDARD.md` 新增 §5.1.1 明确模板、测试夹具、`CLAUDE.md` 与首屏徽章类入口的豁免范围。
- [文档] 修复 `daily_stock_analysis/SKILL.md` 中指向已不存在文件的引用，改为内联代码，消除死链。
- [改进] PIT 增量失败分级：活跃券/当前目标债失败 → rc=1；陈旧/退市券历史缺口只记录并 warning、rc=0，避免 `DSA_PIT_WeeklyFull` 因无法补齐的僵尸券固定失败；新增两项回归测试。
- [改进] 对比盘审计任务结果新增 `DSA_PIT_WeeklyFull`：2026-11-08 周全量 350 只失败（result=1）此前未被审计检查，现非零即 WARN；同步 `strategy-compare-deck.md`。
- [chore] 结构规整：`.qoder-credits/` 加入忽略；`.agents/skills/` 旧副本取消跟踪（本机镜像与 `.claude/skills/` 同步，单一真源不变）；`check_ai_assets.py` 兼容 Windows `core.symlinks=false` 下 `CLAUDE.md` 以文本文件检出的情况。
- [文档] 重写文档编写规范：明确规则/导航/事实/状态/研究五层真源、状态词（真源/参考/冻结/已交付/已取代/历史）、双语与索引规则、季度评审方向；补齐 `INDEX.md` 缺失文档、新增 `quant_research/docs/INDEX.md`，新增 `scripts/check_docs.py` 并接入 CI `ai-governance`。
- [文档] 补齐运行细节：数据源矩阵新增东财可转债 PIT 接口/失败模式/手工恢复；灾难恢复新增 PIT 快照恢复与三任务重建；对比盘新增执行内核拒绝码与重试矩阵；飞书交接新增 `feishu_dispatch.jsonl` 字段与查询；quant HANDOFF 增补 PIT 运行注记。
- [修复] PIT 增量按缓存末日只拉缺失区间（`date>=last_date`），已到完成日直接跳过；连接/读取超时收紧为 8s/20s。2026-10-30 盘前任务因休眠与管线抢锁未跑完，管线 50 只/轮在弱网下仅补 95/292 只，10-29 残缺截面被装配保护裁掉，PIT 停在 10-28 并阻断账户操作单。
- [改进] 新增工作日 16:40 `DSA_PIT_Close`（active 增量 + assemble，收盘后补齐当日截面；避开 15:00/16:00 对比盘收盘轮）；09:00 管线 PIT 兜底 `--limit` 50→150；盘前 `morning_check` 的 PIT 新鲜度收紧为“不得落后最近已完成交易日”；审计新增 PIT 末端/截面检查；装配报告新增内部残缺截面 `partial_dates` 告警。
- [修复] 对比盘审计“槽位自洽”改为比对最近 `marks` 的槽位净值，不再用 cash+成本价——F2 正常浮亏 3.2% 曾被误报 FAIL；同时执行日志改为全量读取，避免收盘多行摘要把 intraday start/exit 挤出末 500 行而误报缺失。
- [修复] 对比盘部分成交重试：A/B/G/H 此前对可重试拒单仍报"部分未成交"并被注册表登记完成，导致缺口不再补；现所有周/月子任务按拒绝原因分级——行情/涨跌停/T+1/时段类记【部分】或【顺延】且注册表不登记，下一撮合窗只补差额；资金/整手/持仓类为结构性不可达，注明后登记完成，避免 511010 之类目标永久阻塞月/周注册表。
- [修复] 小市值月度调仓末日改为上一交易日：2026-10-31 为周六，`daily_basic(20261031)` 空截面导致 F/F2 在 11-02 开盘误清仓；现空截面/候选全无报价返回【异常】并保持持仓，11-02 台账已按 10-30 快照回滚并待收盘重做。
- [修复] 对比盘开盘执行闸：慢预取跨过 10:00 后 `apply_orders` 以 `session_closed` 拒单，注册表留到收盘续做；审计任务结果纳入 `DSA_Deck_Open`，避免开盘任务超时被静默。
- [改进] 审计新增 `marks 连续性` 核心检查：相邻 marks 缺失任一交易日即 WARN/样本不足，避免 11-02/11-04 这类跳日被“最新 marks 是今天”掩盖；11-04 因 DNS 收盘失败，缺口保留不回填。
- [修复] `DSA_PIT_Close` 任务补齐 `AllowStartIfOnBatteries/DontStopIfGoingOnBatteries`：此前 16:40 在电池态被排队不执行（11-05 实测），现允许电池态运行并已补跑当日 PIT。
- [修复] keepalive 启动前清理 `NO_PROXY` 中的 `[::1]` 形式：Qoder 等 agent shell 注入后，httpx/LiteLLM 误解析为非法端口 `:1]`，导致主/备模型全部调用失败（2026-11-09 实测）；保留 `::1`/`127.0.0.1` 覆盖。
- [改进] `DSA_Deck_Close` 增加工作日 16:45/19:00 盘后恢复触发：15:00-16:00 因 DNS 未收盘时，网络恢复后自动按收盘价补 marks（`close_done` 幂等；15:10 后无新交易），减少 11-04/11-10 这类手工补收。
- [修复] `DSA_Deck_Intraday` 限制为交易日 09:20–15:20（每20分钟）并关闭 `StartWhenAvailable`，避免盘后补跑卡在行情 prefetch、占住对比盘锁（10-28 21:03 实例）。
- [修复] `DSA_Deck_Intraday` 执行上限 72h→30min；对比盘独占锁新增 6h 锁龄硬上限，属主 pid 存活但超龄（pid 复用/任务被杀后 launcher 存活）时按残留清除，避免次日整轮静默跳过。
- [修复] 对比盘撮合接入涨跌停与过期报价：六源昨收按板块规则计算涨跌停（主板10%/创业板科创板20%/北交所30%/主板ST5%/ETF10%/转债20%），腾讯直连优先用显式涨跌停；涨停买入、跌停卖出、`is_stale` 报价拒单；六源链缺价的股票也走腾讯直连兜底。
- [修复] 对比盘分红：股票改用 tushare `dividend`（仅实施、税后现金），起算日纳入 `held_since`，按报告期+除息日去重（Tushare 同一事件多行），支持送转股调整份额；ETF 仍用 `fund_div`；前缀式代码（`SH600000`/`SZ301578`）同样覆盖。
- [修复] `DSA_Server_Keepalive`：端口健康等待 60s→180s；失败告警的 Python 子进程改在 `$ErrorActionPreference=Continue` 下调用，避免原生 stderr 被当成终止错误；显式设置 `LITELLM_LOCAL_MODEL_COST_MAP=True`，避免 LiteLLM import 时远程 cost map 拉取把 server 首次监听拖过 60s（2026-10-28 23:51 实例）。
- [修复] keepalive 在端口未通但已有 `main.py --serve` 进程（启动中）时只等待、不再启动第二个 server（2026-10-29 02:01 手动与计划任务并发实测重复进程）；健康/失败日志改记实际时间。
- [修复] 纸面账本 SQLite 并发首开：`schema_version` 改为 `INSERT OR IGNORE` 后重读校验，消除两进程同时初始化时的 `UNIQUE constraint failed: meta.key` 抖动（CI 曾偶发）。
- [改进] `.env.example` 默认启用 `LITELLM_LOCAL_MODEL_COST_MAP=True`（弱网服务端推荐），减少启动网络依赖；需要追踪最新模型成本时显式设为 False。
- [修复] 对比盘分红查询缓存 7d→1d，避免新除息事件被长缓存遮蔽（价格先跌、现金晚记）；同步 `strategy-compare-deck.md` 口径说明。
- [修复] 对比盘审计快照校验的 Python 原生 stderr 不再被 `$ErrorActionPreference=Stop` 终止；无效台账会记录 `INVALID_LEDGER` 而不是笼统的 ERROR。
- [修复] PIT 增量/装配跨进程并发：`update_pit_tail` 与 `build_pit_snapshot` 共用 `data/pit/.pit_update.lock.json`，持锁进程存在时跳过；parquet 改临时文件 + `os.replace` 原子替换，避免 Windows PIT 任务与 server 09:00 管线在补跑时同时写 raw/parquet（2026-10-29 10:03/10:18 实测重叠）。
- [修复] 每日管线在 assemble 后检查 PIT 末端是否达到最近完整交易日；落后则阻断操作单并 5 分钟重试（配合同步 PIT 锁），避免晚唤醒时用 T-2 PIT 推送操作单（2026-10-29 10:28 实例）。
- [修复] 收盘缺价恢复：`run_close` 先补齐全部普通持仓行情（`ensure_prices` 六源重试+腾讯直连；固定价值/逆回购除外），核心 C/D 仍缺才整轮顺延；`--mode close/intraday` 的 `【异常】` 输出返回 rc=1，15:00/15:30/16:00 缺价不再以 exit=0 静默（2026-10-29 三轮回测 marks/close_done 均未写）。
- [修复] 审计收盘缺口：15:10 后交易日若 marks 非今日或 close_done 非今日 → marks/注册表 FAIL（退出 1、飞书告警）；收盘快照 mtime 改为实际复制时间；Intraday `0x800710E0`（调度器拒绝重复实例）且执行日志最近 exit=0 时不再误报任务结果。
- [修复] H 预计算在非调仓日无新目标时由 exit=1 改为成功跳过，避免任务结果/审计误报（2026-10-29 13:45 实例）。
- [改进] PIT raw CSV 与 A/B feeds 快照改为临时文件 + `os.replace` 原子写，避免进程中断/断电留下半文件；PIT parquet 已在 #104 原子替换。
- [修复] PIT 增量只写入已完成交易日：15:30 前排除当天盘中行，并清理 raw 中晚于 cutoff 的行（避免同日行后续被跳过而永久保留）；server 09:00 管线盘中重试/手工补跑不再污染 PIT（2026-10-30 09:35 实例）。
- [文档] 补充对比盘收盘缺失手工恢复 runbook（close → 收盘备份 → 第二副本 → 审计；账户操作单 live 推送需确认），并记录 2026-10-29 实测三轮回测缺核心价、20:49 手工恢复。
- [改进] 管理员密码最小长度 6→8（仅约束新建/修改，已有密码仍可登录）；同步前端提示、后端与前端测试。
- [修复] `DSA_Deck_Close` 直接 `-Mode close` 由 `run_close` 自己写 `close_done`；已 close_done 的直接 close 轮直接跳过，避免 15:30/16:00 重复估值与通知。
- [改进] keepalive 重启后等待端口 8000 健康（最多60s）；失败写日志并 best-effort 飞书告警（每日去重），避免“重启已发出但 server 仍不可用”静默。
- [修复] morning check 设置项目 cwd 并注入项目 `sys.path`，server 健康检查增加短重试；避免 keepalive 重启窗口误报 FAIL 和告警导入 `src` 失败。
- [改进] G/H 调仓消息与台账 note 显式标注 511010 目标权重不足一手、按现金处理，避免把未执行目标当成已执行。
- [修复] 引擎派生槽增加当前周期门：A/G 的 as_of 不在当前周、H 不在当前月时顺延，不按旧周期目标成交、不误登记成功；收盘数据延迟时等后续窗口重算。
- [修复] H 目标缓存新增月份一致性门：月初若缓存仍只有上月 `as_of`，收盘强制重算，避免旧月目标被当成新月目标。
- [修复] quant parquet 缓存末端改为严格覆盖：旧 10 天容差会让 A/G/H 引擎最多使用 10 天前的 ETF bars；live 提取现强制刷新到最新交易日。
- [修复] 对比盘 open 轮周期边界：周首/月首开盘时 A/G/H 引擎缺当日 bar 会返回上一周期目标并误登记成功；现延后到 15:00 收盘重算，B/E/F 等仍开盘执行。
- [改进] C: 第二副本新增 quant 信号输入（PIT/current_plan/feeds_snapshot/H 缓存/策略配置）与 `QUANT_MANIFEST.txt` sha 清单，恢复后可直接重放 E/H/A/B 信号。
- [改进] 17:30/20:00 审计的“任务结果”新增 PIT 日更、H 预计算、C: 副本三个任务，任一非零即 WARN，避免新任务失败被“正常”结论掩盖。
- [修复] `refresh_pit.ps1` / `precompute_deck.ps1` 不再把 Python stderr 日志当终止错误，避免计划任务 rc=1 空跑（10-27 07:30 PIT 任务实测）。
- [改进] 评估窗口因 10-27 DNS 事故顺延：`prereg` 的 2026-12-31 改为中期检查，60 交易日硬复核顺延至 2027-01-31、DSR 120 交易日顺延至 2027-04-30；判定标准不变，仅保持样本长度。
- [改进] `backup_offsite.py` 新增 `--source-root`（可同步 `data/backups_close`）；新增工作日 17:40 `DSA_Offsite_Copy`，把收盘备份复制到 `C:\DSA-Backup`（同物理盘第二分区，非离机、不防盘坏），保留 7 份、默认排除 `.env`。
- [chore] 合并 mirror 依赖 PR #66 baostock、#64 lark-oapi、#63 tavily-python、#60 electron-updater（均 CI 全绿，minor/patch）。
- [chore] `scripts/test.sh` 增加 `python3`→`python` 本地回退（Windows Git Bash 无 `python3` 命令），恢复本地 `ci_gate.sh deterministic` 阶段。
- [修复] 小市值候选新增 `ST|退` 过滤：301139 元道退（退市整理股）曾进入 F 槽；2026-10-27 误买已按成本价逆回并留痕，过滤器补回归测试。
- [修复] `DSA_Deck_Close` 任务动作从错误的 `-Mode intraday` 修正为 `-Mode close`（此前靠盘中轮 15:00 catch-up 触发收盘，属偶然路径）；17:30/20:00 审计新增 `mode_close` 校验，防止再次误注册。
- [改进] 2026-10-27 收盘轮按收盘价补建 11/13 主动槽（B 无轮动信号、N 无形态候选保持现金），`close_done=2026-10-27`；评估起点记 10-27、`eval_basis=close_fallback`（09:31 DNS 全断）。
- [改进] 08:45 盘前检查新增 PIT 新鲜度（末端超 7 天 FAIL 并飞书告警），在开盘前暴露转债数据断供。
- [修复] `ensure_prices` 对六源实时链仍缺价的 ETF 增加腾讯直连兜底（511010 实测 efinance/akshare 无价），避免 C/D/H 因防御腿缺价整槽放弃。
- [改进] 新增 `DSA_Deck_Precompute`（工作日 13:45，60 分钟限）预计算 H 目标并写入日期缓存，收盘轮优先复用；缓存缺失/损坏/调仓日/配置不匹配自动回退 1800s 实时引擎。
- [改进] 对比盘开盘任务新增 09:45/09:55 窗口内重试；0/13 主动槽且全为异常时返回非零，避免 DNS/唤醒故障被 `exit=0` 掩盖。
- [改进] 对比盘 H_MWU_CB 引擎提取超时 600s→1800s：853 只 CB feeds 冷启动实测约 20 分钟，收盘任务总限 2h，留出完成余量避免调仓日 H 缺建。
- [修复] PIT 转债数据管道（10-27）：东财新增两列导致 akshare 固定列位解析自 09-18 起失败、PIT 末端停在 10-16（截面仅 17 只）；改为按字段名直连东财，增量队列改为“目标债 → 活跃券 → 陈旧券”并加滚动游标，新增 `--active-only`。
- [改进] 新增 `DSA_PIT_Daily`（周一至周六 06:00 活跃券刷新）与 `DSA_PIT_WeeklyFull`（周日 04:00 全量），均 WakeToRun 并在刷新后 assemble，保证开盘前 PIT 截面完整；09:00 管线的 50 只增量保留为兜底。
- [修复] 对比盘 open 轮先刷新 A/B feeds 快照并强制 akshare 源（默认 baostock 数据滞后至 10-16），避免开盘首建使用过期信号；现有 v5 快照已备份并更新至 2026-10-26。
- [改进] 对比盘新增工作日 09:31 `DSA_Deck_Open` 开盘建仓窗（paper，09:30-10:00 开盘/首笔价）：周/月注册表在 open 轮成交，15:00 收盘轮只估值、写 marks/close_done；首建仓与评估起点改由 open 轮决定。
- [改进] 新增工作日 08:45 `DSA_Deck_Morning` 盘前检查（server/飞书 Stream/DNS/08:30 备份/台账，异常才飞书告警）；08:30/17:25 备份与 17:30/20:00 审计任务开启 `WakeToRun`，避免休眠导致证据延后。
- [chore] 新增每周 `pip-audit` 非阻断依赖漏洞报告（artifact）与依赖治理文档，明确 major/quant 冻结/升级窗口策略。
- [修复] `/api/v1/health/detailed` 与当前仓储、LLM 状态、飞书通知能力和数据源模块对齐，避免稳定误报 degraded；补健康检查回归。
- [测试] 测试进程新增真实 `.env` 全路径隔离：`Config.setup_env` 与 screening 配置加载在 `ENV_FILE` 空窗期也不得读取仓库真实 `.env`，消除跨线程用户配置泄漏。
- [chore] 东方财富浏览器指纹从 MD5 改为 SHA-256（截断保持 32 位），其余非安全用途 MD5/SHA1 标注 `usedforsecurity=False`；CI 新增 Bandit 高危扫描并纳入 `backend-gate` 聚合。
- [测试] 桌面端 54 个 Node 单测改为 `--test-force-exit`（Electron 模拟的常驻定时器不再挂住进程），并接入 Windows/macOS 打包 job。
- [修复] 恢复登录页 35 个主题令牌（light/dark），修复主题重构后 LoginPage/Input 颜色回退为继承值的问题；桌面标题栏移除原生 title，更新提示改由 aria-label 承载。
- [测试] 前端 vitest 套件恢复全绿（104 文件 / 1215 passed）并纳入 `web-gate` 阻断门禁；同步 Feishu-only 通知 payload、懒加载面板 mock、90 天时间窗口与本地化文案断言。
- [改进] 每日分析 GitHub Actions 失败时，若配置 `FEISHU_WEBHOOK_URL` 则推送失败告警（含 run 链接）；未配置时仅记录日志，不改变任务结论。
- [改进] `WEBUI_HOST` 为非 loopback 地址且 `ADMIN_AUTH_ENABLED=false` 时，启动日志明确告警 API/设置页可被其他机器免认证访问。
- [测试] API spec 静态文件与运行时 OpenAPI 增加全量 path/method/schema 集合一致性回归。
- [改进] 审计 FAIL best-effort 飞书告警（`dedup_key=deck_audit_fail_YYYYMMDD`），不改变审计退出码；仍不检查离机副本/审计任务自身。
- [改进] 收盘全量备份 `DSA_Ledger_CloseBackup` 每日 17:25 写入 `data/backups_close/<日期>/`（DB/.env/台账，保留 14 份，不覆盖 08:30）。
- [改进] 收盘后台账快照与审计备份检查：`DSA_Deck_Audit` 每日 17:30/20:00 先生成 `postclose/compare_strategies.YYYYMMDD.json`（与 live sha 一致、15:00 后、保留 30 份），再只读审计；审计新增 08:30/收盘备份、收盘快照、`DSA_Ledger_Backup` 检查。
- [改进] 对比盘收盘因核心 C/D 缺价顺延时，后续轮通过飞书推送 `【异常】收盘缺价…`（`dedup_key=deck_close_error_YYYYMMDD`），避免再次静默失败；补 run_intraday 通知回归。
- [改进] 对比盘新增每日 **17:30 只读审计任务** `DSA_Deck_Audit`（`run_deck_audit.ps1`）：运行 `compare_deck_audit.py` 并追加 `logs/compare_deck_audit.log`（含 start/exit），不写台账、不发通知；用于无人值守时保留收盘验收证据。
- [修复] 对比盘 **10-22 缺价事故**：15:00 轮 DNS 全断时 C/D 有持仓但无现价，旧 `revalue` 把缺价持仓排除出净值（C/D 被记成 -97.8%），且 `close_done` 仍写入导致后续轮不再补写。现核心 C/D 缺价先重拉、仍缺则整轮返回【异常】且不写 marks/注册表、不写 `close_done`；`revalue` 对非核心缺价按成本价兜底并标记 `unvalued`。补核心缺价/成本兜底/close_done 回归。
- [修复] 对比盘 **511010 手数不一致**：runner 按 10 份/手、执行内核按 ETF 100 份/手，G/H 的 511010 买单一直被 `lot_size` 拒绝；现统一为 CB 10 / 其余 100，`mwu_target_orders` 买入差额按整手向下取整，补整手回归（来源：上交所债券 ETF 最小 100 份）。
- [修复] 对比盘**任务诚实性**：K/I/J/M/N/O/E/F/F2 对 `apply_orders` 拒绝显式返回【顺延】，不再“建仓→/调仓→”后登记成功；候选存在但全部无报价返回【异常】；`pead/reversal/holder/industry/smallcap` 数据源全失败显式抛错，不再用空列表冒充“无候选”。补 K 拒绝与 forecast/daily_basic 全失败回归。
- [chore] 新增 Dependabot（`daily_stock_analysis`/`quant_research` pip + GitHub Actions，周更、分组、限 5 个 PR）与 CodeQL（Python `security-extended`，main push、内部 PR 与周扫；fork PR 跳过 SARIF 上传）；仅仓库自动化，无运行时改动。
- [改进] 新增 `scripts/backup_offsite.py`：把最新每日备份同步到用户指定的第二存储，逐文件 sha256 校验并写 `OFFSITE_MANIFEST.txt`；默认保留 14 份、**默认排除 `.env`**（`--include-env` 仅用于加密目标），拒绝目标位于本机 `data/backups` 内；同步 `disaster-recovery.md` §2.1 与 `strategy-compare-deck.md` §5。补 6 条离线回归。
- [改进] 每日备份纳入**对比盘台账**：`backup_ledger.py` 现备份 `.scratch/dsa-strategy-validation/compare_strategies.json` 及 `archive/cohort-manifest.jsonl`（如存在），`MANIFEST.txt` 记录台账大小与 sha256；`--verify` 增加台账可解析且含 `strategies`/`marks`/`_control` 的校验（干净检出缺失时不阻断账户备份）。补 3 条备份回归，同步 `disaster-recovery.md`/`strategy-compare-deck.md`。
- [修复] 对比盘**首建仓成交闸二次取时**：`_main_inner` 未把入口捕获的会话时间暴露为全局，`run_close` 的周/月/建仓注册表与 A/B/G/H 在建仓/引擎行情预取数十秒后再次 `exchange_now()`；10-21 首次收盘轮因此只有 C/D 成交、周/月均登记 `[]`、主动槽全现金。现入口捕获 `_session_now`，`run_close` 启动即计算 `fills_ok` 并贯穿全部注册表与交易槽，不再二次取时；补入口→close 与慢行情回归。
- [修复] 对比盘 **marks 先于成交**：收盘轮开头即按全现金记当日净值，首日成交与费用要拖到次日才反映；现 marks 移至注册表/成交/ERP 缩放之后计算，补首日后置回归。
- [修复] 对比盘 F/F2 **资金结构性不可行**：¥12,411 下 F 20×2500 / F2 5×4000 永远买不满（旧实现还固定 100 股/票）；现按 `min(单票上限, 槽内 equity/槽数)` 分配每票预算并整手向下取整，F/F2 改为最多 8/3 只（一手超预算的标的跳过）；补每票预算与空槽预取回归。
- [修复] 对比盘 B 快照**只校验 mtime 不校验数据末端**：10-19 重建出的快照末端仅 10-16 仍被复用为最新信号；现末端早于上一交易日即重建，消息/日志标注实际末端（`至 YYYY-MM-DD`）。
- [改进] 对比盘审计新增**注册表完成度**（当日周/月非 `all` 即 WARN）、**主动槽覆盖**（主动槽全现金即 WARN）、**任务 LastTaskResult**（非 0 WARN），并纳入三态核心证据，禁止"只成交 C/D"被判定正常；`DSA_Deck_Intraday` 设 `StartWhenAvailable=True`（保留 `WakeToRun=False`、电池/并发/时限等设置），补 3 条审计回归（部分建仓/收盘后时钟/任务非零结果）。
- [修复] 对比盘盘中扫描节流：`event_scan_last` 仅在事件/观察池扫描未返回【异常】时写键；扫描源失败显式返回【异常】，下一 20 分钟轮重试；halfday 键改用交易所时间（`_session_now`）而非墙钟。补 3 条 `run_intraday` + 2 条扫描源回归。
- [改进] 对比盘审计新增 `DSA_Deck_Close` 检查（enabled / WakeToRun / sync launcher / 15:00:30），补 2 条回归。
- [修复] 对比盘审计执行日志 **start/exit 配对**：最后一轮只有 start（任务被终止/仍在运行）显式 WARN，不再拿更早的 exit 误判 PASS；start-only 日志不再触发 IndexError。补 2 条回归。
- [改进] 对比盘新增工作日 15:00:30 的 `DSA_Deck_Close` 唤醒收盘任务（`WakeToRun` + `StartWhenAvailable`；收盘任务用等待子进程并回传退出码的 `run_hidden_sync.vbs`，常规 20 分钟任务仍用非等待的 `run_hidden.vbs`），并在 `compare_deck_task.ps1` 运行期持有 `SetThreadExecutionState(ES_SYSTEM_REQUIRED|ES_CONTINUOUS)`，避免唤醒后机器再次休眠中断收盘；日志按 UTF-8 读写（中文不再 mojibake），exit 行改用结束时间戳；电源策略唤醒定时器由 AC=2（仅重要）/DC=0（禁用）改为 AC=1/DC=1。10-20 的 15:02 首次撮合窗因机器休眠错过，此任务用于后续交易日兜底；未改 runner/台账。移除：`Unregister-ScheduledTask -TaskName 'DSA_Deck_Close' -Confirm:$false`。
- [修复] 对比盘审计 A4/A5：时间健康对跨日旧戳不再跨日相减（只标注"非当日/市场已收盘"），多源一致性不再硬编码 2026-09-30，改为按腾讯时间戳的**同一行情日**比较（盘中跳过）；实测 baostock 10-20 收盘 4.2200 vs 腾讯 4.22 → PASS，A5 假警报关闭。补 5 条审计回归。
- [修复] 对比盘**首次建仓空槽行情预取**（首建仓阻断）：`slot_prices` 只预热已持仓代码，A/B/G/H/C/D/E 的目标标的在空槽首建仓时不在 `px` → A/G/H 静默"目标未变"、B 缺价 TypeError、C/D 无报价、E 转债六源链不覆盖；现 A/B/G/H/C/D 目标显式 `ensure_prices`，E/H 转债走腾讯直连补价（`_fill_cb_prices`），H 槽转债按 10 张/手、F/F2 候选也预取；任一目标缺价返回【异常】不登记，次日续做。补空槽/转债/小市值/基准回归。
- [修复] 对比盘注册表**静默顺延**与 E 异常：A/B/G/H 二次撮合闸失败返回"待续做"但注册表只识别【异常】→ 被误登记成功（周/月整批可能 `"all"` 却未成交）；E `cb_rebalance` 异常返回 `[]` 同样被登记成功。现 A/B/G/H 以【顺延】前缀上报、注册表对【异常】/【顺延】均不登记；E 异常显式返回【异常】。补周度顺延重试与 E 异常回归。
- [改进] 对比盘 A/B/G/H/E 定仓统一按调仓时**当前 equity**（与引擎 `broker.getvalue()` 同口径；此前 A/B/G/H 用初始 CAPITAL，主动槽不复利、对 C 比较系统性偏低）；5 处 quant 子进程统一 UTF-8 解码（任务环境 `PYTHONIOENCODING=utf-8` + 父进程 cp936 会在读取线程静默丢 stderr），补真实子进程回归；运维真源同步 §2.1/§3/§5/§9/§13。
- [修复] 对比盘**买入持有基准 C/D 无建仓路径**（审计发现的严重缺口）：全仓检索确认 `C_沪深300持有` / `D_红利低波持有` 在 `scripts/` 下**只出现在展示循环**（`build_close_summary` 的槽位列表），周频注册表管 A/B/G、月频管 10 槽、X 管事件、Y 管日历、L 观察态——**没有任何路径给 C/D 建仓**；新 cohort 开账清空持仓后二者恒为现金 → **C 长期 0%**，令核心评价纪律"主动槽滚动 60 交易日跑输 C → 降级"失效（`prereg` 中 A/B 的生死判据亦以 C 为参照）。现补**一次性建仓**（`_bootstrap_tasks` + `benchmark_build_one`，复用 `_subtask_registry_pass` 的"幂等 + 非撮合窗顺延 + 续做"语义；`C→510300.SH`、`D→512890.SH`，按槽内现金买满整手、预留 2% 缓冲与其它槽同口径；`_control.bootstrap_done` 门 + "已有持仓即跳过"双保险）。补 2 条回归测试（建仓一次且幂等 / 非撮合窗顺延），在修复前以 `KeyError: 'bootstrap_done'` 失败。
- [修复] 对比盘**月中开账致十个槽整月不建仓**（审计发现的缺口）：月频注册表的门是 `_is_month_first_trading_day()`（本月首个交易日）+ 含列表续做门；新 cohort 开账清空 `_control` 后若开账日晚于本月首个交易日（2026-10 实测：月首 10-08 早于开账日 10-14），**本月内门永不再成立** → F/F2/E/H/I/J/K/M/N/O 十个槽整月不建仓，10 月实际只有 8 槽在跑。现 `compare_deck_cohort.py` 开账即把**当月**登记为"待做"（`_control.rebalance_done = {start[:7]: []}`，列表即"已部分完成"→ 开续做门），使月频槽在**开账后首个收盘轮**初始化；开账日恰为月首时与自然路径等价。补 1 条回归测试（10 月开账→`{"2026-10": []}`、11 月开账→`{"2026-11": []}`》。
- [修复] 对比盘会话闸的**跨日旧戳**漏洞（2026-10-20 凌晨实测）：`_session_gate` 的 `after_close` 只看交易所时间戳的**时分**（`hm > 1510`），而运行日期取**墙钟**；当机器跨日后腾讯仍返回**前一日**盘后戳（实测 00:22 拿到 10-19 16:14，hm=1614）时，被误判为"当日 15:10 后的合法补结算"而**放行整轮盘中**——该轮写入台账、并把 `_control.event_scan_last` 写成 `"20261020_AM"`，导致**当日上午 09:30-11:30 的事件/观察池扫描被节流跳过**（X 事件套利、K 项目观察池整上午失明）。现要求盘后 catch-up 必须**同属一个日历日**（无戳时回退墙钟，其日期即运行日），同日盘后补跑与盘中行为不变；补 1 条六分支回归测试（跨日旧戳拒绝 / 同日盘后放行 / 无戳回退 / 盘中不受影响），在修复前以 `assert ('' != '')` 失败。
- [修复] 对比盘周频槽（A/B/G）调仓语义与月频注册表/PE 分位总闸对齐：此前周频为**裸调用**——非撮合窗（如机器补跑轮）只记一条 log、**不登记待办、不重试**，错过唯一的"周首交易日"窗口即整周丢失；且 A/B/G **忽略 `apply_orders` 的拒绝返回值**，消息照报"调仓→"（未成交却声称已调仓，违仓库硬约束）。现由 `_subtask_registry_pass`（月频/周频**同一实现**）承载「子任务幂等 + 非撮合窗顺延 + 同窗后续交易日续做至齐备」，并新增 `_control.week_rebalance_done` 登记；A/B/G 消息改为据实（非撮合时段报 `目标→… (未成交, 待续做)`、被拒报 `(部分未成交: N 笔被拒)`）。曲线：周度重建后的 `erp_scaled` 清除改由注册表按子任务粒度处理。
- [文档] 对比盘 §2.1 更正 D2 口径差的**实测量级**（修正此前的测量缺陷）：引擎派生槽（A/B/G）"当日收盘成交 vs 引擎回测次日开盘"——按**对称腿**（买入腿只计本期新买入、卖出腿只计本期被剔除，与"未交易则无口径差"一致）测得净效应 **−0.1751%（SE 0.1453%，t=−1.20）**，而非初版误报的 +0.0038%（t=0.03）；初版缺陷为买入腿混入"上期已持有、本期未交易"的保留标的（272 条 vs 实际换手 68 条），把真实量级稀释到近零。修正后方向为**本盘略吃亏（偏保守）**，经济解释为 A股**隔夜反转**（引擎的次日开盘成交恰好躲开该段反转），与台账 `strategy_overlap_note` 的"动量反向"结论方向一致；仍**未达显著**（|t|<2，95% CI [−0.46%,+0.11%]），且实测偏保守故不构成"虚高"风险。结论不变：**维持现口径、不改内核**；定案需更高功效设计。样本 2024-10-31~2026-08-03、脚本 `.scratch/dsa-deck-convention-study/measure_d2.py`。
- [文档] 对比盘新增「§2.1 成交口径边界（口径真源）」：明确 20 分钟盘中轮**不驱动**策略调仓（只做事件/观察池/三闸风控并触发收盘轮），各槽按 `deck_registry` 声明节奏调仓；写明成交价=实时价、撮合窗 15:00 截止、各槽信号 as-of；并如实记录三处已含口径边界（引擎派生槽 A/B/G 与引擎回测的"当日收盘 vs 次日开盘"成交时点差、转债尾盘 14:55 流动性、月频组共享月首交易日）。
- [改进] 影子对照计划任务 `DSA_Shadow_Compare` 频率由每周四/五改为**每个交易日（周一至周五）15:40**：10-15 触发时刻机器未运行致当日缺失、门槛仅剩 1 日待补——频率提高后任一工作日开机即可推进；文档 §15 与脚本头部安装命令同步。
- [修复] 影子对照在计划任务环境丢失 runner 输出（2026-10-16 实测 dry 意图 0 条、stdout 全丢）：包装设 `PYTHONIOENCODING=utf-8` 后 runner 写 UTF-8，而 `run_shadow` 的 `text=True` 按 Windows 本地 GBK 解码 → 读取线程 `UnicodeDecodeError`；手动运行（runner 恰也写 GBK）碰巧不炸，属调用环境依赖的隐性契约。现子进程管道两侧显式钉 UTF-8（`encoding="utf-8", errors="replace"` + 子进程 env 强制 `PYTHONIOENCODING=utf-8`），与调用环境无关；补两条回归测试（复刻包装环境的真实子进程复现 + CI 侧参数契约断言）。
- [改进] CI：`quant-tests` 纳入 `backend-gate` 聚合——quant 门禁由此复用**已注册为必需**的 backend-gate，不再依赖仓库级保护设置的额外登记（App token 无 Administration 写权限：branch protection / rulesets / repo settings 实测均 403，故改由仓库内聚合实现同等阻断）。
- [改进] 影子门槛最后一公里自动化：包装脚本在**满 3 个交易日且 0 FAIL** 时自动启用 `DSA_Deck_Intraday` 并禁用自身（出现 FAIL 则不启用；回滚 `Disable-ScheduledTask -TaskName DSA_Deck_Intraday`），使启用不再需要人工触达。装/卸与回滚见 `strategy-compare-deck.md` §15。
- [chore] 影子门槛可选自动化 `scripts/compare_deck_shadow_task.ps1`（计划任务 `DSA_Shadow_Compare`，对齐 `compare_deck_task.ps1` 形态）：每周四/五 15:40 只读跑一轮影子对照并写 `logs/`，**归档满 3 个交易日自动禁用自身**；不启用 `DSA_Deck_Intraday`。装/卸命令与说明见 `strategy-compare-deck.md` §15。
- [文档] 对比盘账本契约与存储决策落地（解决任务 02 SQLite 采纳与否的独立待决）：`strategy-compare-deck.md` 新增 §16「账本契约与存储决策（唯一真源）」——正式账本为 JSON 单文件（唯一写入方 runner，只读消费方 audit/cohort/shadow），并记录**不采纳 SQLite** 的四条理由（哈希链与可审计、规模/并发不成立、时序风险、GitHub 生态先例）；`paper_repo.py`/`paper_trading_service.py` docstring 显式标注"未采纳、勿接线、无生产消费者"（原自称"对比盘唯一账本入口"与实态矛盾，已更正）。
- [修复] cohort 与影子工具的端到端缺陷（真实 dry-run 抓出）：①`compare_deck_cohort.py` 重置新账本时把 `_actions` 清成 list，而 runner `build_close_summary` 契约是按日期键的 **dict**（`led["_actions"].get(today)`）→ 开账后首次 dry-run 即 `AttributeError` 退出码 1；现改回 `{}` 并加容器类型契约回归测试（"重置只清内容、不改类型"）。②`compare_deck_shadow.py` 的进度计数改为**按日取最后一次运行**（证据全留、同日重跑取代先前），避免首次无效尝试永久污染 3 日门槛判定。
- [新功能] 对比盘影子对照装置 `scripts/compare_deck_shadow.py`（修复计划任务11 的声明产物）：以 runner dry 模式逐交易日运行新内核并归档（各槽 `(dry)` 意图行 / 退出码 / 台账 sha256 前后一致性 / 与上一交易日的意图增删差异），dry 模式不写台账不发通知；连续 3 个交易日无 `FAIL` 才进入"用户确认启用"；装置本身**不启用**任何计划任务（`DSA_Deck_Intraday` 维持 Disabled）。`strategy-compare-deck.md` §15 记录流程与前置（需在真实工作树运行，worktree 缺未跟踪数据会显式失败）。
- [新功能] 对比盘 cohort 切换工具 `scripts/compare_deck_cohort.py`（修复计划任务03 的声明产物）：**默认 dry-run 零写入**，`--apply` 才落盘；归档=复制旧账 + `cohort-manifest.jsonl` 记录 sha256（封存不删）；开账=18 槽（`deck_registry.SLOTS` 唯一真源）每槽 ¥12,411、冻结配置、明确交易日起步，清空持仓/净值/marks/`_control`/`_actions` 并保留 prereg 与研究证据键；`strategy-compare-deck.md` §6.1 记录切换与回滚步骤。开账交易日起点待用户批准后执行。
- [文档] 对比盘文档与代码对账（修复计划任务10）：`strategy-compare-deck.md` 修正 E2 阈值（水平门→回撤响应）、F 缓冲带（已移除）、T+1（已由执行内核强制）、runner 测试计数（28→67）、补 K_项目选股（18 槽全覆盖）、"ERP"改名收敛为"PE 分位总闸"；`data-source-matrix.md` 修重复章节号（双"五"）、限频口径收敛为"已验证端点子集/官方值"、原则与纪律一致（单源+保守回落）；`INDEX.md` 注册对比盘专题；`docs/agents/domain.md` 登记 runner↔quant 子进程 stdout JSON 契约与 4 处直读 quant PIT 的受控例外；`DOCUMENTATION-STANDARD.md` "5 行报告"限定为检查员场景。
- [改进] CI 新增 `quant-tests` job：`quant_research/` 改动时执行其离线测试（此前 `.github/workflows/` 对 quant 零覆盖）；新增共享依赖清单 `.github/requirements-quant-ci.txt`（显式声明 omegaconf/backtrader/pydantic，避免再犯靠传递依赖的 pyarrow 类问题）；AGENTS.md CI 覆盖表与"按改动面执行"同步登记。
- [修复] quant `run_backtest.py` 补 holdout 闸：此前默认终点=今天直达引擎、engine/data/config 全链无守卫（研究纪律唯一裸露入口）；现于解析参数后、配置加载前 fail-fast，并加 3 条回归测试。
- [文档] quant 旧研究结论更正（消除"声称与实现差距"）：HANDOFF 测试数 252→321、快速恢复命令的 universe 口径改回已入库的 `universe_cb_full.txt`（原引用的 `universe_cb_pit.csv` 已删除、命令不可运行）、`etf_mwu_cb_monthly.yaml` 头注释 +0.18%→V5 实测 -3.45%、ROADMAP.md 补"2026-09-01 快照"生命周期头注、`requirements.lock.txt` 补录影子执行工具所需的 exchange-calendars。
- [文档] N 槽复现声明 + 防误提交：`.gitignore` 忽略 `quant_research/vendor/`（Sequoia-X，299MB，此前两处 .gitignore 均未覆盖、`git add -A` 会将其卷入历史）；`strategy-compare-deck.md` §13 已知局限与 §1 槽位表明确"N 槽驱动与数据不入库、干净克隆下按 `sequoia_ready` 闸条件式跳过"。
- [修复] base CI 基线修复：requirements.txt 显式补 pyarrow>=14.0.0（市场扫描/自选股快照 parquet 读写此前依赖未声明的传递依赖，CI 环境缺失即红）、ci-test-durations.json 清理 3 条指向已删测试文件的过期条目、notifications.md 补 decision-signals.md 专题引用。
- [修复] 对比盘 runner 三处 flake8 关键项残留（10-06 缓冲带移除遗留）：dry-run 消息引用已删除的 `buffer` 变量、cb_rebalance note 引用未定义的 `today`（异常被 except 吞掉致 E 槽月度调仓静默失败，改用 `EX_DATE`）、main() 孤立 `global EX_DATE`；修复文本与 PR #2 保持一致避免 rebase 冲突。
- [修复] notifications.md 恢复"GitHub Actions 映射"节（U5 飞书化重写时误删，生成脚本与守卫测试被遗留成孤儿）：恢复 managed table 标记并由生成器再生现行映射表，`test_daily_analysis_workflow_notification_env` 转绿。
- [改进] /健康 E2 择时行不再静默消失：PIT 数据缺失或价格中位数为空时显式输出 ⚠ 告警行（原整行省略造成健康视图盲区与 CI 数据敏感假红）。
- [测试] test_cb_signal_bridge 决策包全链路测试离线确定性化：mock `PortfolioService._prefetch_realtime_position_prices`（CI 无境内行情端点访问能力，真实预取走多 fetcher 慢链路超 pytest 120s 强杀线；durations 清单修复后分片重分配首次暴露）。
- [新功能] 纸面交易事务服务层 `paper_trading_service` + `paper_repo`（对比盘修复计划任务02）：独立 SQLite 存储、幂等重试、分红按事件一次入账、outbox 原子回滚、FK 完整性、备份恢复、估值 upsert、初始化锁重试修复 Windows 双进程 WAL 竞态（双进程恰好一单 5 连稳）；12 条服务测试。
- [改进] 对比盘 F/F2 去缓冲带（2026-10-06，23 月回测证实月均拖累 0.72pp）：F 改为纯小市值排序；`select_with_buffer` 随之成为**未接线**的纯函数（仍在单测中，勿误以为生效）。
- [修复] 对比盘 PE 分位总闸三套槽位集合漂移收敛：erp_gate/月度缩放块/registry 三处口径不一（6 槽/11 槽/语义）统一到单一真源 `_erp_scale_slots()`（读 `deck_registry.risk_scope`，取 etf_cycle+stock_cycle 排除观察态 L，共 11 槽 A/B/F/F2/G/I/J/K/M/N/O）；E/H（cb）不再受 PE 分位总闸误伤（与 E2 只作用 E 槽对称）。
- [修复] 对比盘 PE 分位总闸决策/执行分离：`erp_gate` 降为纯决策（只写 `_control.erp_state`），新增 `erp_scale_pass` 据实执行（逐槽减半按 `apply_orders` 返回判定，被拒标注"待次日补做"而非无条件声称已×0.5，成功写 `erp_scaled[slot]`）；周度（A/B/G）与月度重建成功后清该槽 `erp_scaled` 标记 → 同轮重新缩放（防御系数不再因重建永久丢失）。
- [修复] 对比盘月度调仓改注册表子任务粒度：`_monthly_tasks` 返回 (标签, 槽位, 调用) 列表，`rebalance_done[month]` 记成功标签（全成功→"all"、部分成功→标签列表），门条件支持列表态每日续做至齐备——单槽数据源失败不再导致整月调仓丢失。
- [修复] 对比盘月度调仓非撮合时段顺延：撮合窗（`_fills_open`）外进入月度块时登记空列表待次日重做、不执行任何策略，避免 15:00 后结算窗虚构月度成交。
- [修复] 对比盘撮合窗 15:00 截止语义对齐 spec：运行窗（9:30-11:30/13:00-15:10 + catch-up）与撮合窗（9:30-11:30/13:00-15:00 含收盘集合竞价价）分离，15:00-15:10 只结算不成交、风控动作抑制为只记录；4 处 tradable 判定统一走 `_fills_open`。
- [修复] 对比盘 E2 恢复买回整手对齐：恢复满仓按减半前登记数量以 LOT 单位（10 张/手）回补，单一真源常量避免碎股买单被内核拒绝导致的死锁。
- [修复] 对比盘收盘通知顺序修正：当日 `_actions`（盘中+收盘合并）先于 summary 推送，调仓操作单不再晚于收盘小结。
- [修复] 对比盘独占锁属主探活：锁文件写 JSON pid，四分支判定（无锁/本进程/属主存活/属主已退）用 ctypes OpenProcess 探活（os.kill(pid,0) 会误杀），残留锁可安全接管。
- [修复] 对比盘审计脚本三态结论 + 退出码传播：`compare_deck_audit.py` 输出 PASS/WARN/FAIL，结论分 `正常`/`样本不足,无法判定`/`【异常】N 项 FAIL`；marks 断供 >15 天 FAIL（>10 天 WARN）、最近 intraday exit≠0 FAIL；有 FAIL 退出码 1、台账不可读退出码 2，供计划任务/CI 感知。
- [修复] 对比盘交易日历周末前置判定（确定性零 API）：周末直接判非交易日，工作日接口失败保守视为交易日靠 marks 幂等兜底。
- [测试] 对比盘回归保护网全隔离可复现：runner 测试扩至 67 项（月度注册表失败重试/非撮合窗顺延、PE 分位总闸缩放减半/被拒补做/重建重缩放、锁四分支、撮合窗边界），新增 `test_deck_registry.py` 6 项（18 槽覆盖 + PE 分位总闸作用域单一真源一致性），全部用 tmp 台账不碰生产数据与外部库。
- [文档] `strategy-compare-deck.md` 状态头注、§2 运行窗/撮合窗、§5 控制键、§9 回归保护网、§10 审计三态解读规则、§12 PE 分位总闸作用域按 registry 语义改写并删重复行。
- [修复] 对比盘风控/会话闸审查反例批次（任务 07 收尾后的独立评审 7 项一次收敛）：**会话闸**——`run_close` 头部补交易日守卫、15:10 后 catch-up 放行前补查交易日历（周末/节假日不得补结算写 marks；日历接口失败保守放行靠幂等兜底）；**熔断分级**——状态迁移/观察窗重设仅在可交易时段生效（15:10 后 `_TRADING_OK=False` 卖单必被内核拒绝，原先状态照迁移产生"已减仓/已清仓"假记录与失实消息），迁移绑定日期键（同日行情微变不构成新事件、跨日真再触才升级清仓），卖单被拒（如 T+1）时不声称已减仓并保持原状态下轮重试；**E2 择时**——减半前数量登记持久于 `_control`（原先存 `ew["e2"]` 每轮整体重建即丢、买回恒按现仓×2），恢复按登记数量买回，减半/恢复均按 `apply_orders` 实际结果转状态与报消息（买入被拒不得声称"恢复满仓"，无持仓才据实转正常）；**信用减半**同步据实（卖单未成交不置闩锁）；**收盘补结算触发**不再依赖行情源时间戳（缺失/旧戳回退墙钟，行情故障日不再进来了却结不了算且无告警）；`data-source-matrix.md` 两处 ERP 残留改"PE 分位总闸/兜底"。runner 测试 49→53（新增 4 条反例回归），契约探针 30→35 条（29 PASS，余 6 条属任务 08）。
- [修复] 对比盘风控收敛（审查反例的风控类，修复计划任务 07）：**熔断升级幂等**——状态迁移绑定事件标识（交易日+触发水平），同一行情的重复轮询不再从 watch 升级 defensive 连环清仓；**信用减半幂等**——同一阈值事件只减半一次（`credit_half_active` 闩锁，价格回升≥100 重新武装）；**分红事件幂等**——每（槽位,证券）登记已入账事件并推进起算日，同事件跨日不重复入账，金额缓存键含持仓数量（同证券不同账户各按自身份额，修复 D 槽 200 份错拿 A 槽 100 份金额）；**E2 重做**——只取最新交易日全市场截面中位数（不混合七日样本）、缺数据保持仓位（不再把 median=0 当作自峰值 -100% 回撤卖出）、恢复满仓按减半前登记数量真实买回（消息与动作一致）；**风控作用域**——E2 防御态不再缩放无关股票/ETF 槽（总闸缩放仅看 ERP）；**ERP**——修 `datetime.timedelta` AttributeError（10 年主源此前从未生效、恒走乐咕兜底），按 spec 改名"PE 分位总闸"（PE 历史分位并非股权风险溢价），`data-source-matrix.md` 删"双源交叉验证"未实施声明、改为如实描述单源+保守回落。契约探针 16→24/30（余 6 条属任务 08）。
- [修复] 对比盘日历/时钟四处根因（审查反例的日历类，修复计划任务 06）：**月末判定** trade_cal 查询区间终点=EX_DATE 自身，月初/月中交易日几乎必判月末（月度报告误发、Y 槽逆回购提示天天误报）——改为对 EX_DATE 之后当月日期逐日询问交易日历，任一为交易日即非月末（缓存键同步改含具体日期）；**周首判定**缓存按"周"作键，同进程跨日复调用返回前一天结果——缓存键改含具体日期；**运行日期倒拨** EX_DATE 曾用旧行情时间戳校准，休市时行情戳停在过去会把运行日期倒拨回休市日并用冻结价做盘中风控——改为墙钟日期 + trade_cal 会话闸，行情戳只用于报价新鲜度（旧戳宣称盘中且日期不符 → 拒绝进入）；**15:10 后补结算**被时段闸挡死（15:22 收盘补结算永远进不来）——放行 15:10 后入口但 `_TRADING_OK=False`（内核拒绝新成交，只结算不虚构收盘成交）；顺带清理 `_prev_month_end` 死代码；新增 6 条纯函数单测（冻结墙钟，不依赖真实日历/时钟）。契约探针 12→16/30（余 14 条属任务 07/08）。
- [修复] 对比盘分槽数据契约修正（审查反例的信号/数据类）：**I** 改用官方 `forecast.p_change_min/max`(%)+`net_profit_min`(万元)>0，缺字段不再放行，同股按 ann_date 新→旧去重；**J** 回看窗口改 `trade_cal` 交易日（原 22 自然日≈16 工作日必空窗）且 `daily.amount` 按千元换算（3000 万阈值=3e4，原文直接比 3e7 相当于 300 亿）；**M** 同报告期按 ann_date 取最新版本（3×3 披露不再产生重复候选），cyq 异常显式跳过不静默放行；**O** `sw_daily` 先升序再算动量（修降序反选）、窗口 20 交易日、`index_classify` 钉 SW2021、成分全量后再取龙头；**E** 子进程 returncode 非零显式失败（不再读旧 plan 执行过期目标）、目标资金按当前 equity、成交拒绝回显；**L** 依上证发〔2024〕106号转观察态（信号照记、持仓冻结不交易）；**K** `build_buy_watchlist` 改快照参数注入（不再 monkeypatch 服务模块）；**H** 从 PIT 生成 CB price feed（`pit_prices_to_feed`），四专家不再退化为三专家+现金，MWUCore 新增 `unpriced_terms` 缺价审计；quant `run_paper_tracking` 导出失败显式 return 1。
- [修复] 对比盘两项深层缺陷：①`apply_orders` 卖出按 symbol 整条移除持仓——部分减仓（等权再平衡/MWU 目标微调）会把整条持仓清零，改为扣量语义（成本价保留），实盘复现（A 槽误清仓已恢复）并补 2 单测；②A 动量槽信号由手搓 60 日动量+MA250 简化版切换为引擎口径（`extract_mwu_targets.py --strategy etf_momentum` 探针 `MomentumProbe._compute_momentum`，官方 17 池配置），ranked 结果与影子信号交叉验证同构；③调仓执行增加交易所时段闸（盘后 tickflow 曾返回污染价 1.196 vs 收盘 1.180，非交易时段一律只记录不下单）；引擎 stdout 解析加固（tushare login 噪声容错）。
- [改进] 风控双维升级：①E 信用监测从单一价格阈值扩为"价格+事件"——每轮扫描 4 只持仓券公告（下调/回售/违约/兑付/评级/质押冻结/逾期），命中即【信用事件】告警并入 credit_flag；②熔断触发新增宏观信号——国证2000（sz399303）跌幅 ≤-3% 与持仓微盘中位数 ≤-4% 并联任一触发（2024-01 式系统性微盘崩盘比持仓中位数更早感知）；③文档新增"已知局限"节（分红除息未调整/T+1 未建模/佣金假设未与真实券商核对/Y 槽打新未自动跟踪/盘后行情污染/熔断阈值未回测校准）。
- [新功能] 检查员核查工具化 `scripts/compare_deck_audit.py`（只读 8 项：台账自洽/执行日志/计划任务/抽样净值/时间健康，✓⚠✗三态+JSON 输出），检查员 AI 降为"跑脚本+解读"；新增 `docs/real-money-playbook.md` 真钱执行手册（Y 逆回购券商操作/ X 全面要约人工复核清单/主动策略晋升流程/风控红线），纸面→真钱通道闭环。
- [测试] 10-08 月度大考端到端回归固化（`test_end_to_end_monthly_rebalance`：mock 交易所时间/行情/引擎子进程，验证 close_done/rebalance_done/marks/Y 槽面值模型，tmp 台账不碰真实数据）；runner 加 O_EXCL 单实例锁（15 分钟残留清理），防长调仓与下一轮计划任务并发写台账；ps1 日志 5MB 轮转；Y 槽月末窗口提示入收盘小结。
- [新功能] 对比盘扩至 15 槽位，新增 L_北向择时：北向净买入 250 日分位择时（≥60% 持有 510300/<40% 空仓/中间维持），与 C 槽同标的构成受控实验（择时 vs 买入持有）——直接检验聪明钱信息优势在 2024-08 披露规则改变后是否衰减；数据 tushare moneyflow_hsgt 实测 2026-10 逐日可得（此前"数据断供"顾虑被数据推翻）；信号纯函数 `north_percentile`/`north_decision` 已测。
- [文档] 量化社区无关键词热榜+原生语言搜索（"实盘"/"翻倍"）：三个关键词框架外的新维度落台账 community_signals （成交量收缩择时/个股股息率排序/小市值拥挤度社区监控），均不新建槽位（避免稀释），12-31 硬复核评估接入；回测平台口径差异实证帖（同花顺 vs 聚宽）收藏为方法论。
- [改进] tushare 15000 积分接口矩阵实测：15/16 可用（stk_factor/cyq_perf/cyq_chips/margin/limit_list_d/top_list/moneyflow/income/sw_daily/repurchase/dividend/block_trade/hk_hold 等全通），并落地两项数据升级：①熔断信号新增全市场跌停家数≥50（limit_list_d，原预案条件真实化，与微盘中位数/国证2000 三信号并联）；②M 槽候选 cyq_perf 二次验证——最新获利比例>60% 剔除（户数降+获利已高=庄股已拉升防追高），实测过滤后候选获利比例 5-22% 安全区。
- [修复] 10-08 大考顺序冲突：E2 减半会被月度调仓的满仓目标买回（择时当天失效）——cb_rebalance 现感知 e2_state（defensive 时目标×0.5）；PE 分位总闸/E2 防御态下月度重建的主动槽后置缩放×0.5（总闸系数语义=策略目标×总闸）；09-30 收盘补算入台账（F 当日 -1.8%/F2 -1.5% 微盘跌、D +1.35% 红利涨——8.27 拥挤度讨论的风格切换正在兑现）。
- [修复] J 反转崩刀过滤的 moneyflow 日期回退（月首交易日前一天可能休市，原固定查前一天返回空导致过滤失效）；F 槽创业板波动差异实测修正：9 月日均波动创业板 1.77% vs 主板 1.70%（0.07pp 可忽略）——撤回'波动放大器'标注。
- [改进] E2 门机制由水平门改为回撤响应（依据 95 周 × 6 组阈值研究）：水平门各阈值均跑输满仓且回撤相同（-7.5%）——长期上行市中高位恒定半仓是系统性收益拖累；峰值回撤响应版（自峰值跌 5% 减半）收益 +19.0% 超满仓 4.2pp、95 周触发 4 次；研究入台账 e2_threshold_study。
- [改进] O 行业轮动补 23 月回测证据：超额 +1.61%/月、胜率 57%（13/23），行业动量月频在 A 股有效；数据链 sw_daily 27/28 行业实测完备；结论入预注册 O 卡 backtest 字段。
- [改进] 策略参数历史回放（样本内外分割防过拟合）入台账 param_study：L 北向 8 组网格无稳定正超额 → 维持 60/40 不调参、L 定位为聪明钱假说前向检验；F 小市值 24 月超额 +1.71%/月、胜率 7/10（支持部署）；J 反转超额 +1.61% 但胜率 2/5、最差月 -12.2%（低仓位定位获历史支持）。
- [新功能] 三项数据增强落地（15000 积分接口矩阵应用）：①E 槽单券止盈——持仓券现价≥130 元（强赎博弈区）全部卖出，社区共识口径；②I_PEAD 排雷——预告下限净利润为正双确认（防基数型假预增）；③J 反转崩刀过滤——21 日跌幅最深候选当日主力净流出≥3000 万剔除（真崩非超跌，moneyflow 接口）。
- [文档] 新增 `docs/DOCUMENTATION-STANDARD.md` 文档编写规范（从对比盘文档体系 4 次迭代提炼）：六类文档分类、头部三要素、有序章节编号、状态头注与生命周期、交叉引用与死链预防、写作纪律（表格优先/诚实清单/时间线标注/一文档一真源/5行报告）、提交前 8 项检查清单；INDEX.md 注册。
- [新功能] 对比盘扩至 17 槽位，新增 N_技术形态对照（Sequoia-X 7.6k★ 七形态策略：均线放量/海龟突破/高窄旗/涨停洗盘/趋势跌停回补/RPS突破/定增，命中≥2策略优先等权5只）——第一轮调研承诺的"技术派 vs 因子派"对照组落地；数据回填（baostock 全市场日线，小时级后台）完成前条件式跳过（`sequoia_ready` ≥300万行闸）；供应商仓库 vendored 至 `quant_research/vendor/Sequoia-X` + N 槽驱动 `n_slot_driver.py`（七策略 JSON stdout）。
- [新功能] 对比盘扩至 16 槽位，新增 M_筹码集中度：股东户数降幅≥10% 排序选股（A 股散户行为因子——户数下降=筹码向主力集中），数据 tushare `stk_holdernumber` 按报告期全市场单次查询（2026Q2 实测 5500 行/1591 只候选，聚宽 2017 断供问题被 tushare 解决）；月度窗接线+fixture。聚宽社区广度搜索补充：涨停(无实证)/股东户数(有实践函数+断供警报)/低波动(理论帖为主)/筹码分布(陈浩体系+算法V2)。
- [新功能] 对比盘扩至 13 槽位，新增两个股票策略：I_PEAD业绩预告（最近40天预增等权5只，tushare forecast 逐日 ann_date 接口，学术最强异象+A股实证）与 J_短期反转（21日跌幅最深5只，剔ST/北交所/科创板+金额≥3000万流动性过滤，LSY2019 反向证据+STREV 实证）；周频反转被成本核算否决（每周换手佣金≈0.4% 吃掉 STREV 10-15% 收益），采用月频；北向跟随进观察名单（2024 后披露频率下降）；新增 `pead_universe`/`reversal_universe`/`pead_rebalance`/`reversal_rebalance` 及月度窗接线。
- [文档] 新增 `docs/data-source-matrix.md` 数据源矩阵（实测版）：实时链优先级/TickFlow 独有接口（main_indices 可用、market_stats 端点异常待查）/tushare 15 接口清单/akshare 各接口稳定性/baostock 交叉验证——并固化纪律：阈值信号双源交叉验证、单源限速缓存、新源先登记实测再写代码。
- [修复] 周频信号假期周跳过：A/G 槽用 `weekday()==0` 判定周一，10 月首个交易日 10-08 是周四——整周周频信号会静默跳过；改为 `_is_week_first_trading_day()`（trade_cal 判本周首个开市日，实测 10-08=True）；同轮发现 apply_orders 全局时段闸缺失（20 处调用仅 2 处有闸，盘后 force 运行用污染价下单）——已加统一时段闸（`_TRADING_OK` 由交易所时间设置，测试默认放行）。
- [文档] 互联网调研第二轮（聚宽浏览器+知乎，针对在盘策略改进点）结论入档：①E 槽加入单券 ≥130 元止盈（社区共识口径，强赎博弈区）；②北向口径确认——2024-05-13 起停止披露每日金额、tushare north_money 语义已变 → L 槽检验目标明确化；③F 槽警示采纳（大盘跌 5% 清仓条件实盘未触发的社区案例 → 10-08 后实测分级熔断触发正确性）；④小市值"预案+事中应对"共识与分级熔断设计互相印证。
- [新功能] 对比盘扩至 18 槽位，新增 O_行业轮动（填补行业维度空白）：28 个申万 L1 行业 20 日动量排序 → 前 3 行业 → 行业内市值最大 2 只（行业 β 代表，不混小市值因子保持归因纯净）；数据 sw_daily/index_classify/index_member_all 实测完备；单测 fixture 补齐全部槽位。
- [新功能] 对比盘预注册纪律落地：11 槽 `prereg` 卡（假设/方向预测/置信度/晋级与死亡标准/证据链/复核日 2026-12-31 与 2027-03-31 DSR），周五收盘小结追加"假设状态"节——对比盘从排行榜升级为实验注册表；ERP 总闸代码化：tushare `index_dailybasic` 沪深300 PE 10 年分位（当前 60.3% 中性区），滞回阈值 >80% 主动槽减半 / <60% 解除（乐咕接口兜底），周节流+状态机防震荡；F/F2 月度调仓加 2×slots 缓冲带（排名跌出才卖，换手减半以上，`select_with_buffer` 纯函数已测）；修复 watchlist_round 引用未定义变量的 NameError。
- [新功能] 对比盘新增 Y_确定性收益 槽：节前最后交易日逆回购 GC001（¥12,000 @年化1.125%，国庆计息 8 天）；修复 `_is_month_first_trading_day` 未对 trade_cal 降序结果排序导致月首判定取到月末的 bug（10-08 月度调仓窗验证恢复）。
- [改进] 微盘熔断改为分级设计（三年 726 样本校准）：单次触发为反向指标（触发后 20 日平均 +3.77%，13/16 反弹），改为 normal→watch(减1/3)→30日历日内再触→defensive(清仓) 状态机，月度窗 F 重建持仓自动恢复 normal；峰值回撤 ≤-5 纳入触发信号集（2024-01 复盘：日跌条件 1/22 才首触，指数已跌 18.4%）；ERP 阈值历史分层校准：便宜区(<20分位)未来60日 +6.76%/69%胜率（强证据），贵区(>80)减仓超额仅 +0.92%（弱证据，维持阈值并标注）。研究结论入台账 crash_study。
- [新功能] E2 转债估值择时代码化（研究验证回撤改善 31% 的唯一活组件）：tushare `cb_daily` 单次全市场当日行情 → 中位数 → 锚点插值阈值(≥127 减半/<118 恢复, 滞回)驱动 E 槽；实测 09-30 中位数 130.05 已入高位区——10-08 开盘将执行 E 减半；中位数序列逐日积累进 credit_watch 供未来真实分位计算；台账标注 A/G/H 暴露重叠警示与反转假说缺位。
- [新功能] 对比盘绩效观测完善：收盘小结排名行新增各槽回撤（历史峰值口径，`slot_drawdown` 纯函数已测）；`apply_orders` 买卖双路径累计 `fees_paid`（各槽初始化迁移，12-31 硬复核"扣成本为正"判据的数据基础）；`monthly_report` 月度报告（本月收益/回撤/费用/预注册状态）于本月最后交易日经 ERP 同位接入；audit 抽样净值消除变量泄漏（C/A/D/F 四槽实测偏差 0.4%-2.0% 全 PASS）。
- [新功能] 对比盘扩至 10 槽位：新增 H_MWU_CB融合（etf_mwu_cb 四专家含转债 PIT 双低；探针 `_rebalance_to` 置空免转债 feed，全池 853 券零日线成本；09-01 月度目标=4 ETF 76.5%+现金 23.5%，转债专家空选与 E 槽形成分化）；月度调仓窗由"每月 1-5 日"修正为"本月首个交易日"（tushare trade_cal 判定，修复 10 月 1-5 日长假导致 F/F2/E/G/H 月度调仓全部错过的问题）；G/H 槽位调仓接入 runner（周一/月度窗引擎重提取→整手先卖后买，纯函数 `mwu_target_orders` 已测）。
- [新功能] `quant_research/scripts/extract_mwu_targets.py`：backtrader 引擎探针（ETFMWUProbe 子类零侵入）提取 etf_mwu 最新调仓目标与专家权重——数据走项目数据链（tushare P-1 + PandasBarsData 含 amount 线 + engine.run 同口径预处理），对比盘新增 G_MWU融合 槽位（09-28 目标：防御 66.2%+半导体 16.9%+医药 16.9%，专家权重三足鼎立）。
- [新功能] 多策略对比盘确定性执行器 `scripts/compare_deck_runner.py`（2026-09-29/30）：8 槽位（ETF动量/轮动/沪深300/红利低波/转债双低/小市值20/小市值5神帖对照/事件套利）前向纸面跟踪——盘中事件套利价差核验（要约价公告API自动提取）、微盘熔断、转债信用监测、持仓异动告警，收盘净值重估与周/月度调仓（tushare 接口选股）；时段与交易日判断采用交易所行情时间戳+trade_cal 校准（本机时钟不可信场景），由 Windows 计划任务 `DSA_Deck_Intraday` 每20分钟触发，调仓/告警经 NotificationService 推飞书（route_type=strategy_compare）；配套 `scripts/compare_deck_task.ps1` 与 `tests/test_compare_deck_runner.py`（8 项：交易费用/先卖后买/现金不足跳过/时段边界/价差阈值）。
- [改进] 关闭每日通知摘要聚合（`NOTIFICATION_DAILY_DIGEST_ENABLED=false`），对比盘与事件类消息即时推送，不再产生 18:00 单条汇总消息；转债现价改走腾讯直连（六源链对带后缀转债代码覆盖不到，曾致 credit_watch 被写 0）。
- [chore] ZCode 定时任务降级为只读检查员（audit-only：核查执行链/台账自洽/计划任务存活），策略执行不再经由 AI 提示词层。
- [修复] 盲区审计修复批三（09-28）：①`docs/architecture/api_spec.json` 从 FastAPI openapi() 整册重生成（34 路径/37 操作 → 128/142，strategy 枚举缺失与 history 参数名漂移随重生成消除，此前仅覆盖 1/4 实际路由）；②runtime_scheduler 子进程投递契约——包装器 put 后补 close+join_thread（win32 spawn feeder 为 daemon 线程，大 payload 未刷完即被退出掐断）；③watchdog 测试 2/3 处预存失败根因修复：超时 2s→30s（win32 spawn+重型 import 启动本身 >2s，4/4 'timed out after 2s' 实证为误判非队列丢失——投递契约与超时两修缺一不可）、事件监控测试改按名过滤断言（G4 后 daily_pipeline 无条件注册使'恰好 1 个'断言过时）；④lastfailed 全部清零：test_dingtalk_sender 删除、test_bot_status_command 76 passed、runtime_scheduler 文件 27 passed（此前 3 个预存失败全清）。
- [chore] 盲区审计修复批（09-27，部署面+运行时层两代理全量核查后的安全项落地）：①CI `00-daily-analysis.yml` 删除 13 个已删渠道的 secrets 注入与状态 echo 共 48 行（每日生产任务不再向已删端点持有凭据；飞书键全保留，YAML 合法性验证）；②requirements.txt 删 dingtalk-stream/discord.py/PyNaCl 三个零 import 死依赖；③删除 tests/test_dingtalk_sender.py（引用已删模块，P5 漏删）；④dsa-desktop main.js 删 DINGTALK_STREAM_ENABLED 死键注入；⑤.env.example 补 FEISHU_ENCRYPT_KEY/FEISHU_VERIFICATION_TOKEN 可选键说明（代码读取但此前未文档化）。
- [chore] U5 文档治理第三批（09-27，全仓扫尾）：①删除 dsa 9 个自标 ARCHIVED/OUTDATED 历史文档（run-diagnostics-p0~p3、project-analysis、GAP-AUDIT、CLOSURE-FIX-PLAN、DESKTOP-OVERHAUL-PLAN、quant_research_architecture_research——git 历史可回溯），INDEX 演进区改为一行去向说明；②删除 dsa 根 4 个 0 字节测试桩；③删除 quant 遗留数据 4 个（universe_cb 旧口径 ×2、cb_candidate_union 已废除机制产物 ×2）；④ROADMAP-V2.2 与 FUTURE-PLAN-20260910 加 SUPERSEDED 横幅（定义与实际执行不符/引用修正前 E1 数字），HANDOFF 配套引用同步；⑤etf_mwu_cb_monthly.yaml 头注释的 +0.18% 旧数改为证伪警示（-3.45%）。本批 17 文件 -4029 行。
- [文档] E2 分位跨项目"矛盾"解除（09-27 实证，HANDOFF 0.5 修正）：quant 88.8% 与 dsa 68.3% 为**同一指标随行情移动**——两侧同为价格中位数 expanding 分位（构造逐位一致），转债中位数 09-07→09-24 跌 133.77→122.87（-8.2%），分位 92.4%→68.3% 下穿 80% 防守线（顶部密集区 -8% 绝对跌幅=24pp 分位落差，敏感性属已知特性，非缺陷）。此前 HANDOFF"口径不同源需钉死"的判断有误，已改写；E2 门当前为"可配置"态。附带市场观察：9 月转债整体回撤明显。
- [文档] U5 文档治理第二批（09-27，catalog↔注册表严格对账）：①`strategies.yaml` 补 3 条目——rejected ×2（cb_double_low_composite：E1 四臂全负/超额 -1.43pp；cb_revision_event：E3 超额 -0.56%）与 dormant ×1（dividend_lowvol_grid：执行形态暂缓），头部声明改为准确对账表述（16 条目，加载+19 单测验证）；②`strategy-catalog.md` 第五节补 17 池验证版表格行（本项目 WF 实证数字）与 **5.1 系统策略小节**（R1/R2/R3 非 catalog 选品、U0 签署状态、验证纪律指路）——至此注册表 16 条与 catalog 全部对应；③INDEX_EN.md 加 scope 声明（只覆盖用户文档，演进/运维区以中文 INDEX 为单一真源）；④.scratch 本地清理 402M→103M（serve 日志 + pt_p5 等 pytest 残留 280M，不入库项）。
- [文档] U5 文档治理第一批（09-27）：①`notifications.md` 从 344 行多渠道基线重写为 95 行飞书单渠道机制说明（发送链路/message_id 留存/路由/摘要总线/失败隔离/降噪），修正 :271 与 :238 的摘要自相矛盾（DIGEST 行从"预留不发送"改为与已实现摘要总线一致），179 处已删渠道引用清零；②`bot-command.md` 清零 6 处平台残留——架构图改 Stream 唯一接入、Webhook 路由节改收消息机制节、配置块换现行键（dingtalk/wecom/telegram 清零）；③删除 docs/ 6 个 zhihu_*.json 调研原始数据（约 1.1MB，catalog 来源底稿，git 历史可回溯）与孤儿文档 grok-bot-integration.md（INDEX 已无引用）；④INDEX.md 通知行移除过时标注。
- [新功能] ETF 动量影子信号跟踪上线（冻结豁免 v3，用户主动要求更早使用）：①quant `scripts/track_etf_momentum_signals.py`——每收盘计算 17 池动量得分与 top_k 选择，**直接调用 momentum_scores 与回测同源零漂移**，选债/防御逻辑镜像 ETFMomentum.next()，追加 output/etf_momentum_tracking/signals.jsonl（含执行约定"调仓日收盘→次日开盘"、新浪不复权口径 caveat、T+0/T+1 提示）；②dsa `/轮动信号` 命令（别名 影子信号/信号）——只读该 JSONL 文件契约渲染最新信号，横幅强制"影子跟踪·非投资建议·不落单"（registered 态实盘禁令维持），4 项单测（最新渲染/防御态/缺文件/坏行容错）。首个真实信号（as_of 09-24）：仅 2/16 过闸（512890 红利低波 +0.0902、511880 货币 +0.0024）——MA250+绝对动量过滤下属偏防御形态。外部调研依据：GitHub shadow engine 先例、"周五收盘算因子"工程惯例、集思录轮动共识、T+0/T+1 清单。holdout 零触碰；11-08 评估时本日志即影子期数据积累输入。
- [文档] 用户部署偏好登记（09-27，用户原话"更青睐中风险以及更高风险的策略"）：①中风险候选列为首选部署轨道，复现队列确认 多因子→行业动量（etf_momentum 第一候选不变）；②小市值维持 dormant（唤醒待冻结期满+用户明确确认）；③更高风险档维持"当前阶段不推荐"原判（解除需账户增长+独立预注册+影子期三条件）；④卫星 20-30% 仓位纪律不变——类型偏好不得默示推导仓位放大，调整属 U0 级显式签署。登记于 strategy-catalog 第五节部署实况。
- [修复] 备份任务条件层根因补齐（U4 观察日第 1/3 实证抓到）：09-27 自然触发再失败（0x800710E0），但包装日志零记录——错误发生在启动阶段而非脚本：任务设置 DisallowStartIfOnBatteries=true + StartWhenAvailable=false，笔记本 08:30 常在睡眠/电池态，触发即被拒、唤醒补跑仍被电池条件拒。**根因两层并存**（09-26 修的是形态层 py.exe→powershell，本日修条件层）：Set-ScheduledTask 解除电池限制 + 开启错过补跑（Action/触发器原样保留），手动触发验证 LastResult=0、09-27 备份已补（49.1MB+校验通过）。U4 验收窗口自条件修复日起重新起算（连续 3 日自然触发=09-28/29/30）。disaster-recovery.md 同步两层根因与修复命令。
- [新功能] U6 首批收口（策略共存，09-27）：①`/买入` 回复新增风险提示行——成交后单票占比（对照 mandate 单票参考上限 25%，越限标注）+ E2 转债估值分位防守区状态，不阻断（用户是执行引擎）、提示层故障静默跳过（fail-open，3 项单测含故障注入）；②compose 接线前置达成——黄金等价测试从 1 场景扩到 4 场景（全卖/WAIT/减半/REDUCE）**全部等价**（22 passed），证明接线在已测场景内行为保持，"接线或弃用"裁决的事实依据齐备（接线时点仍 = 买侧首条自动买入腿之前）。strategy-catalog 第七节与 v5.0 计划 U6 同步标注进度。
- [修复] 策略准入 promotion_cap 机器强制（策略共存治理，2026-09-27）：strategy_intake 消费裁决报告时新增推进上限门——报告内嵌 promotion_cap（如 shadow）时，超过上限的状态跃迁一律拒绝（"shadow→active 需独立证据"从文档承诺变为 fail-closed 校验；cap 值非法同样拒绝；缺省无 cap 兼容既有报告）。新增 3 项单测（cap=shadow 拦 shadow→active 不落盘 / cap=shadow 放行 registered→shadow / 非法 cap fail-closed），intake 25 passed。
- [新功能] U0 披露补齐：决策包"依据"区新增未确认规则行（"⚠ 规则未确认：R1/…——按系统默认启用中，发 /规则确认 逐条确认或停用"），达成 U0 验收"依据披露引用确认状态而非系统登记"；台账读取失败 fail-open 不阻塞决策包。新增 2 项单测（空台账披露 / 全签署不出现）。注：生产台账 09-26 已全签署（R2 停用），该行当前不出现。
- [文档] 运行时策略共存契约（`docs/strategy-catalog.md` 新增第七节）：三套策略命名空间职责表（注册表 / 运行时决策模块 / 旧 agent 技能 yaml）、唯一裁决顺序（TIER_PRIORITY）、当前生效路径（R1+现金管理层；R2 已停用）、已知语义（WAIT 不产生任何腿/减仓=清仓已修/E2 不阻断人工买入）、已建未接线清单（compose 归并、apply_budget_gate、autostop 调度、intake 报告产出）与买卖单向阀根因；计划 v5.0 状态诚实修正（P2 组合器未接线、P3 autostop 无调度调用点）并新增 **U6 单一裁决点收口**；`decision-layer-changelog` 记 09-27 治理与披露变更（无判决变更）。
- [新功能] 跨项目裁决桥生产端建成 + 全链路冒烟（09-27，冻结豁免范围内）：①`quant_research/scripts/build_intake_verdict.py`——把锁定证据（walk-forward CSV + 过拟合审计 + 快照 sha256）封装为 dsa 消费端的 `strategy_intake_verdict_v1` JSON（含 promotion_cap=shadow 声明、实盘禁令/R2 闸口径等 caveats），补齐此前"只有消费端无生产端"的结构缺口；②ETF 快照 v4（数据至 09-24）构建中**发现 v3 快照 512100.SH 复权因子污染**（close 1.17 vs 自身成交额/成交量隐含 3.12；v1/v4 一致干净；v3 从未被消费，已标记作废）；③WF 重跑被 `assert_holdout_clean` **正确拦截**（holdout 保留给 C2 最终评估，提前消费不可豁免）——豁免记录 v2 当日改写；④干跑冒烟：以既有锁定证据（data_as_of=08-08）试产出 → dsa 新鲜度门正确拒绝（滞后 34 交易日 > 5）——生产端→消费端→门全链路按设计工作，测试产物已清理。**结论：ETF 动量进 shadow 等待 11-08 冻结期满后的 holdout 正式评估，届时脚本 2 秒再生正式报告。**
- [重构] P5 高耦合批完成（补记 09-26 df20f8ee，取代同段此前"延后"判定）：物理删除 12 个通知渠道 sender 文件 + custom_webhook + 钉钉平台适配（bot/platforms/ 仅剩 feishu），`src/notification_sender/` 仅剩 feishu_sender；源码侧零悬空引用（notifications 相关常量/枚举清理），.env.example 渠道键同步清空。文档侧遗留（notifications.md 179 处已删渠道引用、bot-command.md 6 处平台残留）已登记 INDEX/待办，排入 U5 重写。
- [文档] 两项目现状全量固化（用户批评"零零散散"后终止碎片化阅读模式，两 Explore 代理全文读毕双项目）：①quant `HANDOFF.md` 置顶第 0 节现状快照——补记 09-07 后旧正文缺失的三件事（09-12 E1 评估器修正重跑、09-13 ytm_true FAIL 关线、09-13 起 8 周功能冻结+影子期至约 11-08），策略矩阵 10 行真实三态（行业动量/多因子/小市值/红利网格 quant 侧零代码），ETF 动量部署定性对账（HANDOFF:47"禁止实盘"与 dsa "shadow 候选"兼容：前 5 折全负=无稳定实盘参数禁令维持，shadow 观察不冲突；参数口径三头不一致钉死要求；快照 v3 此前漏记），数据层现状（转债 PIT 09-23 新鲜、ETF 快照止 08-08/09-01 无消费者）、跨项目契约现状（intake 桥只有消费端无生产端；E2 分位口径矛盾 quant 95.1/88.8 vs dsa 68.3 待对齐）。②dsa `INDEX.md` 修正：演进区 v4.2→v5.0、进度链更新至 U 系列、蓝图①-⑤、通知场景行以 feishu-handoff 为现行真源（notifications.md 标过时待重写）、新增"策略部署管道真源链"行（写明当前断点=intake 目录不存在+冻结期）。③本条补记 df20f8ee 删除批次（上条 e1）。已知跨项目待办登记：E2 口径对齐、intake 生产端脚本（冻结期满/豁免后）、notifications.md 重写、bot-command.md 清理、catalog↔注册表严格一一对应、.scratch 大日志清理。
- [文档] 两项目策略部署对账（用户指出重构本意=部署已选策略，catalog 与机器断线核查）：①发现注册表登记的 `etf_momentum_rotation4`（知乎四资产版）与 quant 侧实际走完验证的 `etf_momentum`（17 池版：宽基+行业+风格+避险+防御+国债 ETF 防御，60日动量/top3/MA250/周调）**是两个不同策略**——登记物≠验证物；②intake 目录 0 份裁决报告，catalog 状态机从未被真实走过。对账修正：`strategies.yaml` 新增 `etf_momentum` 条目（引用本项目验证产物 walk_forward_etf_2020_2026_locked.csv + overfit_audit DSR 0.645 + 快照 sha256，列为管道第一候选，待打包裁决报告走 registered→shadow）；rotation4 贴 `evidence_status: 未复现——不推进` 标签（intake 永不为社区版产出裁决）；strategy-catalog.md 第五节补"部署实况"注记（社区实证=外部声称值；17池版真实样本外数字：2023 两折 -9.9%/-8.7%、2025H2 +14.1%、2026H1 +37.6%；其余候选排队：多因子>行业动量>红利网格(执行形态不匹配暂缓)>小市值)。部署纪律入册：可推进条目必须引用本项目 quant 管线验证产物。注册表加载测试 19 passed。
- [新功能] U0 规则门控消费端接线（"确认/停用即时生效"从承诺变为事实）：新增 `src/services/rule_confirmation_service.py`（台账读写 + `is_rule_enabled` fail-open 查询 + STRATEGY_RULE_GATE 映射），`/规则确认` 命令改为薄壳（展示清单 + re-export 兼容）；消费点全量接线——`portfolio_compositor`（R1 停用→决策引擎拿不到止损/止盈位、R2 停用→跳过 `decide_position` 集中度分支（新增 `concentration_enabled` 参数）与 `apply_concentration_targets` 第二层修正、R3 停用→现金决策不取分位）、`strategy_engine.evaluate_strategies`（R4/R5 停用→跳过对应评估器）。fail-open 语义：台账缺失/损坏=全部启用（治理增强不得让决策引擎失聪）。用户 2026-09-26 会话委托签署：R1/R3/R4/R5 确认、R2 停用（单向阀问题，备注待买侧授权后启用）——已落台账并随 server 重启（第三次）生效。测试：rule_confirm 套件扩至 23 项（is_rule_enabled 四态 + 引擎门控 2 + 组合器门控 3 含黄金兼容），黄金基线+策略引擎+集中度回归 29 passed。
- [修复] U4 打新策略非交易日成本与过期提醒（09-26 新发现项）：`cb_new_issue` 非交易日直接跳过全量 akshare 拉网（实测周六约 64 秒纯浪费——打新提醒由后台任务独立三段式推送，决策包汇总是盘前场景）；提醒清单过滤 `reference_date < 今日` 的过期事项（实测曾出现 9 天前缴款残留）。测试同步：原 2 用例补交易日 context（新守卫下空 context=周六会被正确拦截），新增"非交易日不构造日历服务""过期过滤"2 用例，19 passed。server 已重启（PID 12408），U0 规则确认命令/U1 message_id 留存/U4 三项修复全部在线上生效。
- [新功能] U1 漏斗第一步：飞书发送侧 message_id 留存（v5.0 计划 U1，现状发送成功即丢 SDK 返回值，"建议→回应→回填"漏斗无法关联）：`feishu_sender` 新增旁路出站台账 `data/feishu_dispatch.jsonl`（追加式：at/message_id/logical_id/msg_type/content_sha16/source，线程锁串行写，**留痕失败只告警绝不影响发送**）；`logical_id` 从 `NotificationService.send_with_results` 的 dedup_key（即 NotificationEvent.logical_id）穿参至 `_app_send_raw` 成功分支提取 message_id（webhook 响应无 message_id 不记录，生产为 App Bot 模式不受影响）；无 logical_id 的消息（bot 回复等）记 content 指纹便于与 bus 对账；分片发送逐片记录。新增 8 项单测（成功/无 message_id/失败不记/穿参/分片逐片/webhook 不记/留痕失败不影响发送/路径归属），conftest 全局 autouse fixture 隔离台账防测试污染生产数据；`test_notification.py` 12 处 mock 断言同步新调用契约（logical_id 关键字），通知回归 110 passed。漏斗第二步（回应命令）与按钮升级按计划在第二波。
- [新功能] U0 意图归化文本命令版（v5.0 计划 U0，关闭 v2.0 审计#1 的入口）：新增 `/规则确认` 命令（bot/commands/rule_confirm.py，别名 规则/ruleconfirm）——`/规则确认` 列出 5 族系统规则（R1 价位锚/R2 集中度 35%/R3 E2 门/R4 打新/R5 逆回购）各自的"做什么/依据/验证状态/当前确认状态"；`/规则确认 <编号> 确认|停用 [备注]` 签署（裸编号自动归一 R 前缀，坏编号/坏动作给出可读错误）。确认台账为旁路追加式 JSONL `data/rule_confirmations.jsonl`（at/rule_id/action/note/source，同规则最后一次记录为准，坏行跳过）——不写回 strategies.yaml（保护行内注释）。按钮形态随 U1 卡片回调设施升级（计划已修订）。未确认期间行为不变（建议照常产出，决策包依据披露引用确认状态为 U0 第二步接线）。新增 14 项单测（清单/状态/动作/追加式/错误路径/坏行容错/别名注册）；命令注册回归 32 passed（24 命令无重名）。
- [修复] P0.5/U4 备份计划任务 0x800710E0 三连败修复（09-24/25/26 LastResult=2147946720）：根因为 py.exe 直调形态在计划任务上下文被拒——与健康任务 DSA_Server_Keepalive 逐字段 XML 对比仅 Action 形态不同（同 LogonType/同电池条件/同 RunLevel，排除其余因素）。新增 `scripts/backup_ledger.ps1` powershell 包装（-NoProfile -File 形态与 Keepalive 同款，输出落 `logs/backup_task.log`，透传退出码 0/2/3/1）；`schtasks /Change /TR` 单字段替换 Action（每日 08:30 触发器/InteractiveToken/电池设置原样保留）。**任务上下文实跑验证 LastResult=0**（19:09 触发：热备份 49.1MB + verify 校验通过 + db/.env/strategies.yaml/snapshot/order_sheets 五件套齐全），当日缺失备份已补上。开发中实测并规避两个 PowerShell 5.1 坑（已写入脚本注释与 disaster-recovery.md）：①无 BOM UTF-8 被按 ANSI 代码页误读，行尾中文字符可吞掉换行符使下一行并入 `#` 注释（两条赋值语句凭空消失）——包装脚本必须纯 ASCII；②EAP=Stop 下 native 命令 stderr 首行即 NativeCommandError 中断管道——native 调用段放宽为 Continue、以 $LASTEXITCODE 为准。验收闭环=连续 3 日自然触发成功（观察点 09-27/28/29 08:30，本次仅完成首日）。disaster-recovery.md 注册命令同步为包装形态。
- [chore] server 重启使非交易日门修复（b9ef600c）生效：终止旧实例（PID 17600，09-25 11:42 启动）→ 以 Keepalive 同形态拉起（新 PID 11128）；验证端口 8000 监听、/docs 200、`feishu_stream_alive=true`（bot 命令通道重连正常）。周一 09-28 开市起策略引擎路径的非交易日门全量生效。
- [文档] v5.0 计划执行前调研修订（GitHub/官方 SDK 调研 + 代码核实后定稿执行形态）：**U0 交付形态定为文本命令**（`/规则确认 <编号> 确认|停用`）——lark-oapi 1.7.1 实测虽已支持长连接卡片按钮回调（Builder 含 register_p2_card_action_trigger，无需公网/无需升级依赖），但需飞书后台手工订阅 card.action.trigger、漏配即完全静默（卡片能发、点击无反应、无日志）且代码无法自证配置到位；按钮形态随 U1 的回调基础设施一并升级，不为 U0 单独建一次。**确认台账改为旁路 JSONL**（data/rule_confirmations.jsonl 追加式，不重写 strategies.yaml——现有 yaml 写回会抹掉全部行内注释）。**U1 漏斗砍除"已读"层**（SDK 支持 reaction/已读事件但需新增 scope+订阅，成本最高信息量最低），漏斗=送达→回应→回填；第一步改为发送侧 message_id 留存（现状发送成功即丢返回值，漏斗无法关联的根因）；策略类建议（逆回购/打新）不进操作单、漏斗止步"回应"层写为诚实边界。**U2 计数源改为实例 ID**（logical_id 是刷新替换语义不能直接计数；噪声冷却 process-local 重启即丢也不能用；静默复用 set_registry_status 幂等状态机）。**U4 日历澄清**：exchange_calendars XSHG 数据无过期问题（实测覆盖至 2026-12-31，9/25-9/27 中秋、10/1-10/7 国庆逐日与交易所公告吻合），此前"09-25 周五 0 条异常"判断有误——那天是中秋假期，0 条正是守卫正确行为；2026 年末前刷新日历数据包记为低优先级维护项。顺序改为两波：第一波（U4 提交+重启+备份修复 → U0 文本命令 → U1 message_id）→ 第二波（U1 漏斗+U2 休眠+按钮形态）。
- [文档] v5.0 计划实测微调（用户要求"实际跑项目看现状再微调"）：09-26 实测复核四项——① server 健康（uptime 28.9h，keepalive 实证有效、stream 存活）；② P4 非交易日门在**管线层实证生效**（周六 09:27 管线跑到 calendar_gate 正确跳过），此前漏的只是 strategy_engine 路径（修复已单测锁定，待提交+重启）；③ 备份任务**三连败定案**（09-24/25/26，0x800710E0=ERROR_REQUEST_REFUSED，py.exe 直调形态被拒），U4 修复路径明确为改 Keepalive 同款 powershell 包装；④ **新发现**：cb_new_issue 周六仍全量 akshare 拉网约 64 秒（非交易日网络成本）且可能残留过期缴款提醒——三项（跳过拉网/上市卖出提醒非交易日不产出/缴款窗口过期检查）并入 U4 验收。计划"执行现状/关键旁证/U4"三节据此更新。
- [文档] 策略中心重构计划 **v5.0——使用中心计划**（基于 2026-09-26 磁盘核实）：核心论点为**建设已超前于使用**——P1/P1.5/P2/P3◐/P4/P4.5/P5◐ 已提交落地、09-24 操作单证明建议质量达标（减半观察+保底一手非清仓），但真实账本最新成交停在 09-07、**零执行持续 19 天**；三轮审视（v4.1 十四条/v4.2 五条/本次核实）收敛同一结论，再给"没人执行的建议"加功能是重复犯错。更深层根因：系统每日执行的规则（结构锚价位/35% 集中度/E2 门）无一条经用户确认（v2.0 审计#1 至今未闭环）——人不执行自己没同意过的纪律。新阶段 U 系列：**U4** 耐久性修复（备份任务已注册但每日失败 0x800710E0、周六逆回购建议漏非交易日门——立即）；**U0 意图归化**（飞书卡片逐条确认规则：确认/修改/停用，strategies.yaml 记 confirmed_at，关闭审计#1）；**U1 执行漏斗仪表**（送达→已读→回应→回填四环可追溯）；**U2 建议休眠**（N 次无回应→静默+一次性确认询问，根治"你又说了又说"）；**U3** 依赖后台线（ETF 等 quant 裁决报告、打新熔断等破发数据源）；**U5** 文件治理（本计划文件按"单一版本+沿革指针"重写，v4.x 四层版本头压缩归 CHANGELOG）。含诚实条款：若用户确认后停用多数规则，"今日无待办"是正确输出而非失败。
- [修复] 非交易日逆回购建议（U4，实测 2026-09-26 周六策略引擎仍建议"今日操作 GC001"）：P4 非交易日门此前只覆盖操作单路径，漏了 `strategy_engine.py` 的 `reverse_repo_window`——补"今日必须可交易"前置门（非交易日直接无信号），新增单测 `test_non_trading_day_no_signal`（周六+高现金→无信号），17 passed。
- [文档] 文件治理（v5.0 U5 首批）：`EXECUTION-BLUEPRINT` 从属标注更新到 v5.0；`account-decision-rules.md` 头部两条叠更正注合并为一条（09-19 与 09-26 更正合并），引用同步 v5.0；计划文件本身从"v4.x 四层版本头+批评处置表叠加"重写为单一版本+沿革指针。
- [重构] P5 模块增删收敛·低风险批（v4.2 计划 P5，第四节删除总表，批评#11）：物理删除两个"未注册使用/与 A 股主线无关"的低耦合模块，为后续高耦合批（13 个 notification sender + dingtalk）验证删减纪律。①**删 bot 平台 discord**——`bot/platforms/discord.py` 从未在 `ALL_PLATFORMS`（仅 dingtalk）注册、唯一引用是自身测试，连同 `tests/test_discord_platform.py` 一并删除；`bot/platforms/__init__.py` 无需改动（本就未导入）。②**删 `src/brokers/futu` 券商持仓导入**——港股券商持仓导入（`FutuPortfolioError`/`load_futu_stock_codes`）与 A 股账户主线无关，物理删除整个 `src/brokers/` 目录；`main.py` 清理：移除 import、`_resolve_portfolio_stock_codes` 改为非空 portfolio 一律 `raise ValueError`（保留入口兼容仍传 portfolio 的 API 调用方，不再静默支持任何券商）、移除 futu 空持仓短路/skip_futu_stock_analysis 分支/futu 相关日志文案、清理 `--portfolio` 覆盖提示与 runtime_scheduler 透传；`runtime_scheduler.py` 从 `SCHEDULE_ARGS_OVERRIDE_KEYS` 与默认 args 移除 portfolio。**边界保留**（不同模块）：`data_provider/futu_fetcher.py` 数据源与 `futu-api` PyPI 依赖（供 fetcher 用）保留，CI 的 `import futu` 探针与 desktop 打包 `--collect-all futu` 均不变——CI `futu_packaging` 过滤器只移除已删的 `src/brokers/futu/**` 路径条目。测试同步：重写 `test_main_portfolio.py`（改为断言非空 portfolio 抛 ValueError、runtime_scheduler 不再携带 portfolio 覆盖）、`test_main_schedule_mode.py`（futu 加载失败/成功用例替换为"不支持 portfolio 返回非零"、serve 模式吞 ValueError 继续运行）、`test_futu_distribution_contract.py`（移除 `src/brokers/futu/**` 断言，其余分发契约保留）。flake8 关键检查零告警，main/schedule/portfolio/CI 契约/分发契约相关回归 74+4 passed。**P5 部分完成**——低风险两模块已零残留删除（全仓 grep 仅剩计划表历史条目）；13 个 notification sender + dingtalk 平台因与 NotificationService 多继承高耦合延后。

- [新功能] P3 策略准入裁决闭环（v4.2 计划 P3 dsa 侧，批评#4/#6/#14）：把"策略从研究到实盘授权"的准入做成可审计的文件契约管道 + 运行态降级打通，跨项目只走文件不 import 代码。①**strategy_intake.py 准入管道**——裁决报告 schema（`strategy_intake_verdict_v1`，必填 schema_version/strategy_id/pit_end/data_as_of/generated_at/oos_window/metrics/verdict）+ fail-closed 校验（结构问题一律拒绝推进）；**数据新鲜度门**（批评#4）：verdict=promote 先过 data_as_of 滞后门（超阈值交易日则拒绝并告警，不静默用过期数据裁决，E2 分位滞后两天正是此门要拦的场景），再按状态机推进一档（registered→shadow→active，不允许跳级）；verdict=reject→rejected、hold→保持；`process_intake_dir` 批量消费目录、单份失败不拖垮其余；apply=True 才落盘 strategies.yaml（原子替换）。②**挂每日管线**——daily_pipeline 3.45 步消费 quant 侧 `quant_research/output/strategy_intake/` 裁决报告并推进注册表状态、写状态文件；失败不阻塞主决策。③**DecisionSignal 加 strategy source_type**（decision_signal_service + api schema Literal 同步）——策略建议可落库为 source_type=strategy。④**autostop 挂线 + 跑输幅度门 + 注册表打通**（批评#14）——跑输判定从"严格小于基准"改为"跑输超过 margin_pct"（新增 STRATEGY_AUTOSTOP_UNDERPERFORM_MARGIN_PCT，默认 1%，避免跑输 0.01% 也累计触发降级）；触发暂停时把注册表对应策略同步为 dormant（此前 autostop 用独立表、与 strategies.yaml 脱节，两套状态打通）。⑤**命中率口径诚实标注**（批评#14）——outcome 聚合的 hit_rate_pct 显式标 `hit_rate_is_absolute=True` + caveat，声明是绝对方向命中率非相对基准 alpha，策略真实能力须结合影子跟踪误差判读（买入执行率在零执行期是虚荣指标）。新增 22 项测试（报告校验 5 + 新鲜度门 3 + 状态机 6 + set_registry_status 3 + 批处理 2 + autostop 幅度门 3），outcome/signal 回归 100 passed，flake8 关键检查零告警；.env.example 同步新配置项。**P3 部分完成**——dsa 侧准入管道/新鲜度门/状态机/autostop 打通全部落地；**未做**：打新破发率熔断（需外部破发数据源）、ETF 四资产全程（需 quant 侧产出裁决报告）——依赖 quant 侧产物，非 dsa 侧可独立完成。
- [新功能] P4.5 决策包归档契约（v4.2 计划 P4.5，批评#10——归档无人认领）：把 `/操作单 历史` 从"只回放订单"升级为"回放系统当天为什么这么判"的完整判断，并让 content_hash 从文案变成真正的校验契约。①**归档当时的原判而非事后重算**（核心修复）——`build_snapshot()` 新增 `decision/rendered_text/portfolio_snapshot/order_sheet/execution_mode` 入参，`refresh(**kwargs)` 透传；`_build_sheet_text` 三个落单分支（新单 generated / 沿用单 reused / 暂停 halted）均把**当时生成**的 AccountDecision 与渲染原文传入归档，根治"盘中价格/规则变化后重算的归档与用户实际收到的指令不一致"；仅现金/恢复交易/管线等无参入口降级重算（标 `recomputed`）。`_capture_decision` 完整快照每票判决（verdict/target/reason/rule_state/ai_note/**破位诊断 breach**）+ 现金/E2/集中度阈值 + 观察池 + 策略信号。②**content_hash 成为校验契约**——从 16 位截断升级为全长 64 位 sha256（截断指纹抗碰撞裕度不足）；新增 `verify_snapshot()` 读回重算比对（hmac.compare_digest 常量时间），`/操作单 历史` 对每份归档校验、篡改/损坏标 ⚠；旧档兼容（缺 hash 返回 True 不误报、16 位旧档按前缀比对）。③**历史命令完整回放 + 加固**——展示判决/破位/现金结论/execution_mode 标签，日期参数经 `normalize_archive_day` ISO 校验（拒绝 `../` 路径穿越），非 dict 归档结构防御，旧档无 account_decision 时降级只显订单不崩。④**落盘加固**——latest.json 与 archive 均改唯一 tmp 名 + os.replace 原子替换，写操作加 `_SNAPSHOT_WRITE_LOCK` 串行化（多刷新入口并发安全），归档同样原子写并清理残留 tmp；快照加 `schema_version=2`。新增 18 项测试（normalize 4 + capture 3 + hash 校验 6 + 历史回放 5 含旧档兼容/篡改可见/路径穿越拒绝 + 同日原子覆盖仍每日一档）；decision_snapshot/审计/CB 全链路回归 52 passed，flake8 关键检查零告警。**P4.5 完成**——任取一天可回放"系统当天为什么这么判"且 hash 可校验。
- [新功能] P4 通知事件化 + 非交易日门 + 两套话术消除 + ai_note 新鲜度（v4.2 计划 P4，批评#8/#9）：①**统一出站事件契约**（`src/services/notification_events.py`）——`NotificationEvent`（logical_id/route_type/priority/symbols/time_sensitive/bypass_digest/payload）+ `to_send_kwargs()` 映射到既有 send_with_results 参数，与既有 logical_id 体系（daily_operation_sheet/event_alert）对齐；发送方产事件、渠道消费的契约就位（渐进迁移，不强制一次性重写所有 sender）。②**非交易日门**（批评#9）——`is_trading_day`（复用 trading_calendar，fail-open）+ `time_sensitive_suppressed_note`；决策包渲染在非交易日顶部加"今日非交易日"说明并**抑制挂单边界**（开盘放弃/14:50 撤单只在交易日有意义），回填命令仍保留（成交后才发、不带时效）。③**两套话术消除**（批评#8）——告警文案从"结合决策包人工确认/不自动下单"改为"不给操作口径，发 /操作单 看今日待办（同一事件的卖出/减仓由决策包统一裁决）"，告警与决策包不再各说一套。④**ai_note 新鲜度**（P4-5）——`_latest_ai_notes` 对超过 days 窗口的分析加 `[陈旧·N天前]` 标记，AI 解释不再冒充当前观点（治"旧报告一句话与当日决策矛盾"）。新增 11 项测试（事件契约 2 + 非交易日门 3 + 决策包门 2 + ai_note 新鲜度 2 + 交易日钉死修复既有渲染断言）；相关回归 91 passed（含 alert_worker/golden/service）。黄金基线通过交易日 monkeypatch 保持边界行断言稳定。
- [重构] P2 后半：position_sizer 预算闸门 + 组合器参数进 P0.9 纪律 + 买侧授权配置（v4.2 计划 P2 收尾，均为 A 类——无当日判决变更）：①**position_sizer 闸门**（`portfolio_compositor.apply_budget_gate`）——把此前零接线的三层仓位管理（`build_position_sizer_from_config`）接为**买入**预算闸门：单票上限（max_position_pct 25%）+ 总敞口上限（max_total_exposure_pct 95%，扣除已持仓市值算余量）双重裁剪、整手取整；卖出/减仓腿不受约束（持有多少都能卖）。当前买侧只读（观察池不落单），真实账户无买入腿 → 闸门空转，不改判决；买侧授权后自动生效。②**组合器参数进 P0.9 回放纪律**（decision-layer-changelog）——补齐此前缺席的第三层：优先级链/容忍带/预算闸门参数登记入三层参数清单，并记"无判决变更"对照（compose 为新增函数未切主链、闸门只约束买入而买侧只读），敏感性说明三者均为结构值无网格调参空间。③**买侧授权配置**（strategies.yaml `buy_side` 段 + `strategy_engine.load_buy_side`）——intent=observe（默认只读）/signal（授权落单）+ universe 标的池；读取失败 fail-closed 到 observe（买侧永不因配置故障意外放开）。这是 v4.2"买侧不无限期悬空、但授权是增强非前提"的落点：不填=正式交付形态（观察池只读+现金管理兜底），填了=激活。新增 9 项测试（闸门四态：卖出不裁剪/单票上限/总敞口/无买入腿空转；买侧授权：默认 observe/缺文件 fail-closed；契约与组合器沿用前半 15 项）；P2 全量回归 45+36 passed，黄金基线零改动。**P2 完成**——StrategyOutput 同构 + 注册表合一 + 组合器归并 + 闸门 + 买侧授权全部落地。
- [重构] P2 前半：策略层同构化清偿 + 组合器 compose()（v4.2 计划 P2 前置子项——P1 "同构化名不副实"欠账的完整清偿）：①**StrategyOutput 统一契约**（`strategies/types.py`）——目标持仓腿 TargetLeg（symbol/target_quantity/weight_pct/constraint）+ StrategyOutput（tier/cadence/legs/cash_action/reason/constraint_notes/meta），TIER_PRIORITY 显式优先级链（exit_rule 10 > risk_control 20 > cash_management 30 > low_risk 35 > satellite 40，社区共识：离场>风控>现金管理>配置型）；P1 三模块异构输出（PositionDecision/原地改 list/Tuple）与 strategy_engine 纯展示 StrategySignal 从此有统一内部契约，StrategySignal 降为渲染投影。②**适配层**（`strategies/adapters.py`，A 类零破坏——不改任何既有函数签名，黄金基线与 monkeypatch 目标不动）：user_rules_output（只抽 SELL 腿，WAIT/HOLD 不产腿）/concentration_output（REDUCE 腿，P1.5 保底一手语义进 constraint）/e2_timing_output（防守 cash_action）/signal_to_output（现金策略操作进 cash_action 不产持仓腿）/decisions_to_outputs（编排产物一键组装全套输出）。③**注册表合一**：strategies.yaml 新增 3 个系统策略条目（user_rules/concentration/e2_timing，system: true 标记 + params_source 指明参数真源——身份登记不夺参数真源）；strategy_engine.evaluate 跳过系统条目（重上下文策略由 compositor 编排内适配，不走轻上下文评估），新增 evaluate_strategy_outputs 统一契约出口。④**组合器 compose()**（`portfolio_compositor.py`，A 类落地——新函数不切现有编排，黄金等价性测试守护）：优先级归并（同 symbol 冲突取高优先级并记 conflicts）/容忍带（目标==当前剔除、差额不足一手记 note 保留披露，与 order_sheet 既有口径一致）/cadence 排他（再平衡优先跳过日频微调，当前全 daily 预留）。新增 15 项测试（契约/优先级链/适配器四态/注册表合一/compose 冲突-容忍带-cadence/黄金场景等价性——adapters→compose 归并目标与现有编排路径订单一致）；P2 相关回归 59 passed。
- [新功能] P0.5-fix 备份计划任务注册 + P1.5 集中度变更用户确认收官：①`DSA_Ledger_Backup` 计划任务已注册（每日 08:30，`backup_ledger.py --verify --retention 14`，py.exe 绝对路径防 PATH 差异），今日备份已产出并校验通过（43.8MB 热备份 + 核心表齐全）；**首个运行态证据观察点=明日 08:30 自然触发**（v4.2 运行态条款：连续 ≥3 日有当日新备份才算 P0.5 达标；今日手动 /run 触发曾遇调度器 Queued 卡住，已 /end 清回 Ready，若明早未跑则改 Keepalive 同款 powershell 包装形态）。②decision-layer-changelog 集中度 B 类变更人工确认为"已采纳"（用户 2026-09-23 过目真实账户只读渲染后裁决）——P1.5 三项验收全部关闭（①集中度不机械清仓✅②paper 闭环替代验收✅③驱动规则标注✅）。③依据行截断 96→110 字符（"稀释"一词曾被截掉一个字）。
- [新功能] P1.5 替代验收通过 + 回填链两处 symbol 形态缺陷修复（v4.2 P1.5 边界条款：真实成交需用户券商下单，接受隔离 paper 账户完整闭环作为替代验收）：①新增 `scripts/acceptance_p15_paper_loop.py` 可复跑验收脚本——隔离环境（DATABASE_PATH/SHEETS_DIR/SimulationLedger 全指 tmp，真实 .env 价位规则只读加载）跑通全闭环：paper 账户登记（入金 ¥14,000 + 买入 000899/002475，成本与真实账户一致）→ 决策包（断言 P1.5 新集中度算法：002475 保底一手非清仓）→ 操作单 → 模拟账本 → `/成交回填` 一笔（002475 卖 100 @54.50，偏离限价 -0.62%）→ 真实账本记账（fee=7.83 estimated）→ 操作单标单（100/100）→ `/对比` 产出非空真实偏差（模拟 54.84 vs 真实 54.50，-0.62%）。②**验收暴露两个真实生产缺陷并修复**——(a) `fill._do_fill` 腿匹配缺陷：回填侧统一 canonical 前缀形态（SZ002475）与操作单腿的存储形态（股票决策链=裸码 002475）精确匹配永不命中——**股票操作单的回填标单自 09-15 上线以来从未生效**（转债链恰好前缀形态兼容所以未暴露），修复为 canonical 归一匹配 + 标单/fills 用腿原始形态；(b) `SimulationLedger.compare_with_real` 配对缺陷：匹配键只 upper() 未真正归一（docstring 声称的"归一形态"名不副实），股票腿在 /对比 里永远显示"未回填"，修复为两侧经 canonical_symbol 归一配对。新增 2 项回归测试（裸码腿回填标单/裸码-前缀配对），fill+simulation 15 passed。
- [新功能] P1.5 建议可执行性与首笔引导（v4.2 计划 P1.5 前半，发现#4/#5/#6）：①**账户规模感知集中度**——阈值内预算不足一手时旧逻辑"减仓到阈值内"数学上等于清仓（实测 002475：35% 预算 ¥4,711 < 一手 ¥5,495 → 连续输出"卖出全部 200 股"，操作单 09-15~09-23 连续 9 天 pending/fills=0，不可执行建议很可能是零执行成因），`strategies/concentration.py` 修正为：多手持仓 → 保底一手分批降低（target=1 手）并披露"卖出后仍超阈值"；仅持一手 → 持有 + "账户过小需加仓/入金稀释"提示；预算充足场景与止损/止盈路径逐字节不变（黄金基线零改动通过）。真实账户只读验证：002475 判决从"卖 200"变"卖 100 留 100"，依据行讲清"为什么不是全卖"。B 类语义变更已按 P0.9 纪律留痕（docs/decision-layer-changelog.md 含变更前后对照表，待人工确认）。②**动作卡驱动规则标签**（发现#6）——决策包动作卡依据行加 `[止损规则]/[止盈规则]/[集中度规则]` 前缀，"止损减半与集中度清仓交替主导导致卖出量 200→100→200 跳变"的机制切换从此可见；依据行截断 52→110 字符（"保底一手"等关键披露不得被截掉）。③**首笔引导**（发现#4）——账户无任何真实成交记录时，决策包尾部提示"如何完成第一笔回填"（复制卡片命令→记账→/对比 开始量化偏差），查询失败静默降级。新增 7 项单测（保底一手/仅一手持有/真实账户回归钉死/驱动标签渲染/首笔引导三态），更新 1 项旧断言（test_concentration_reduce_target_lots 固化的正是本次修正的"清仓"缺陷）；相关子集 36+19 passed。
- [文档] 交接与导航文档规范修订（用户指出交接单"写得不好、有些东西不靠谱"并要求规范全部文档）：①`.scratch/dsa-handoff-20260923.md`——删除第 0 节"通道探针"（静态文件两次 md5 对比探不出任何真实故障、且为 bash 语法在本机 PowerShell 跑不通；替换为行为规则：工具失败停手报告、不重试循环不换会话碰运气），全部核实命令 PowerShell 化，"P1 完成"补 A 类限定（同构欠账 StrategyOutput/注册表合一显式移 P2），补价位规则现值与 P0.9 关键发现（价位锚 window 才是卖出开关）；②`docs/INDEX.md`——演进区从 v4.1 更新至 v4.2（P1.5 首笔执行闭环前置 P2/运行态证据条款/当前进度链 P0✅→P0.5⚠→P0.9◐→P1✅→下一步 P1.5），补从属链说明，新增"运维与可靠性"分区收纳 disaster-recovery 与 decision-layer-changelog（此前仅在场景表、无分区归属），account-decision-rules 与 strategy-catalog 移出"配置"区消除重复归类（归演进区单一归属）；③`docs/EXECUTION-BLUEPRINT.md`——头部效力声明按 v4.2 第八节限定为"已交付形态（①-④）事实说明、⑤及以后规划权归重构计划"，修正头部与正文矛盾（头部曾标 ⑤⏳ 待启动、正文实为 ✅ 09-07 完成），版本 v1.1→v1.2；④`docs/account-decision-rules.md` 头部规划真源引用 v4.1→v4.2。INDEX.md 全量 40 个本地链接扫描零死链；INDEX_EN.md 无演进/运维区对应内容，本次无需同步。
- [文档] 策略中心重构计划 v4.2（基于对 P0–P1 执行现实的磁盘核实，吸收 5 项发现，核心是把验收从"系统说得对不对"扩到"建议有没有被执行"）：①**新增 P1.5 首笔执行闭环**前置于 P2——实测操作单连续 9 天 `pending`/`fills=0`、真实账本最新成交停在 09-07，P0–P5 无一阶段管"建议是否被执行"，零执行下 P2 买侧/P3 命中率/P0.9 回放价值均无法验证；②**"减仓=清仓"不可执行建议**（发现#5 深化）——集中度规则对当前 2 股小账户产出"卖出全部 002475"（35% 预算 ¥4,711 < 一手 ¥5,495 → 目标 0），P1.5 加"账户规模感知集中度（保底一手/分批）"为验收项；③**P1"同构化"名不副实**——`StrategyOutput` 目标持仓契约全仓不存在、且存在两套平行策略概念（`strategy_engine`/`strategies.yaml` 纯展示不产订单 vs `strategies/` 驱动订单但无注册表），"新策略零改主干接入"下移为 P2 显式验收项（前置：定义 StrategyOutput + 注册表合一）；④**P0.5 备份为一次性演练非常态**——脚本与还原演练为真但定时任务从未注册、备份停在 09-21，根因是验收标准弱于正文，v4.2 给所有"定时/无人值守"阶段加"运行态证据"硬条款；⑤**P0.9 只覆盖两层**——破位分档+价位锚已建，组合器参数层随 P2 补齐。同步更新三件套表（插 P1.5、修 P0.5◐/P0.9◐/P1✅ 状态、加运行态证据条款）、顺序约束、模块增删表。
- [重构] 账户决策引擎策略同构 P1 收尾（v4.1 计划 P1——`account_decision_service.py` 编排体抽离，门面仅剩契约 re-export + 渲染 + helper）：①`AccountDecision` 数据类下沉 `strategies/types.py`（与 `PositionDecision` 同处，契约类零外部依赖），门面 re-export 保持兼容；②新建 `portfolio_compositor.py`（L2 组合层）承载 `compose_account_decision` 编排：拆持仓→逐票规则决策→集中度目标修正→现金/E2→买入观察池+策略引擎信号→组装 `AccountDecision`；③`account_decision_service.build_account_decision` 改为薄委派。为保持既有约 11 处测试 monkeypatch 目标（`ads.compute_e2_percentile`/`load_price_rules`/`_latest_ai_notes`/`build_account_decision`）**零改动**，compositor 经门面命名空间惰性调用这三个 helper（避免循环导入 + 保 patch 语义）。**行为不变（A 类·黄金基线逐字节）**：golden 3 + service + concentration 4 + audit 3 = 29 passed，无一处测试文件改动。冲突裁决优先序与买侧目标持仓语义属 P2，届时在 compositor 落地。
- [重构] 账户决策引擎策略同构 P1 step3/4（v4.1 计划 P1——`account_decision_service.py` 逐步拆为 `strategies/*` + 门面）：①集中度减仓目标修正抽到 `strategies/concentration.py`（`apply_concentration_targets` 纯函数：REDUCE 决策按组合总市值近似出阈值内可持有量、整手取整，减仓不足一手退化为持有）；②E2 择时抽到 `strategies/e2_timing.py`（`compute_e2_percentile` + `E2_DEFENSIVE_THRESHOLD` + `decide_cash_verdict` 现金决策映射），门面 re-export 保持 `ads.*` 命名空间兼容（测试 monkeypatch 目标不变）。**行为不变（A 类·黄金基线逐字节一致）**：`test_account_decision_golden` 3 项 + `test_account_decision_service` + 新增 `test_concentration_strategy` 4 项共 26 passed；E2 抽出后实测分位与抽出前逐位一致（0.9080213903743316/2026-09-18，验证 `parents[4]` PIT 路径校正正确——该路径无测试覆盖，靠运行时比对守住）。v4.1 中 E2 降级为卫星预算系数属 B 类语义变更，不在本步。
- [修复] 测试隔离：`test_cb_signal_bridge` 的 `OrderSheetCommand` 全链路测试会 `refresh()` 决策快照，此前未隔离 `SNAPSHOT_DIR`，跑一次即覆写真实 `output/decision_snapshot/latest.json`（Web 横幅/托盘/状态端点数据源）。新增 `isolated_snapshot_dir` fixture 把 `SNAPSHOT_DIR` 指向 tmp。同时修正两处陈旧断言（决策包渲染早前重写为"今日待办"卡片式，断言仍查已移除的"账户决策包" header）。
- [修复] 成交回填方向护栏（同一 symbol 在操作单中同时存在买卖双腿时，`mark_order_filled` 原按 symbol 取第一条腿，可能错腿回填污染单据状态）：`mark_order_filled` 新增 `direction` 参数按方向定位目标腿，同 symbol 多方向且未指定 direction 时抛 `ValueError` 拒绝执行（不再静默取第一条）；`/成交回填` 命令传入 `direction=side`。单腿单不指定 direction 保持原逻辑向后兼容。新增 3 项回归测试（双腿未指定拒绝/双腿指定命中正确腿/单腿兼容）。
- [修复] 交易日历周末门（`infer_market_phase` 在 xcals 日历库缺失/异常时把周末误报为 UNKNOWN）：周六/周日的确定性判定前移至 `_XCALS_AVAILABLE` 依赖之前，日历库不可用时周末仍恒定返回 NON_TRADING。新增 1 项回归测试（无日历库时周末返回非交易日）。
- [修复] 每日管线非交易日门（周末/节假日 09:00 仍跑全管线并推送带 T+1 时效的操作单——无新截面无新价，产出只能是重复单或陈旧单）：`run_daily_pipeline` 在幂等检查后、执行前新增交易日历门，`infer_market_phase("cn")` 判非交易日则跳过并写状态；`force=True` 手动补跑可越过，日历不可用时 fail-open 维持既有行为。
- [修复] 决策快照持仓价格陈旧告警（快照携带持仓 price_date 但无陈旧检测——价格源断流回退旧收盘价、新买入尚无 PIT 价时，操作单会按旧价生成而无提示）：`build_snapshot` 对持仓估值价与信号数据日（pit_end）比对，价格缺失或日期落后于 pit_end 的持仓计入 `quality.warnings`。
- [新功能] 在线决策层回放基线（v4.1 计划 P0.9——把"每天对用户输出指令却免检"的三层纳入与策略同级的验证纪律）：①破位分档阈值从硬编码提为 `BreachThresholds`（deep_pct/shallow_pct/persist_days/volume_spike/volume_shrink/fresh_days/wait_max_consecutive，默认值=原硬编码值，`diagnose_breach(thresholds=None)` 行为逐字节不变，19 项单测通过）——阈值可注入扰动；②`scripts/replay_decision_layer.py`——逐评估日回放历史判决 + 参数扰动敏感性（只读本地日线、不联网、无副作用）；③`docs/decision-layer-changelog.md`——三层参数清单 + 基线回放 + 变更留痕规范（今后改参数必附回放 diff，否则视为静默调参）。**基线关键发现**：破位分档阈值在真实数据上几乎不改判决（60 评估日各种扰动恒为 hold×59+half×1）——结构锚价位下历史破位本就极稀，分档是过度设计；真正决定卖出触发的是价位锚 window 参数（10日破位3次/20日1次/30日0次），它才是该验证的对象。印证外部审视"复合无回放"风险点、且定位到风险在价位锚而非分档。
- [新功能] 账本备份与单机 DR（v4.1 计划 P0.5 耐久性前置——补齐"账户真源零备份"这一致命缺陷）：①`scripts/backup_ledger.py`——SQLite 在线 backup API 热备份 `stock_analysis.db`（运行中也一致、不锁库）+ `.env` + `strategies.yaml` + `output/decision_snapshot/` + `output/order_sheets/` 到 `data/backups/<日期>/`（含 MANIFEST，`data/` 已 gitignore 不入库），每日一份滚动保留 14 份，`--verify` 校验备份 db 可打开且 5 张核心 portfolio 表齐全；②`docs/disaster-recovery.md`——备份对象/Windows 计划任务注册命令/三类崩溃场景（账本损坏、配置丢失、整机迁移）的还原步骤/边界（只做本机备份不外传、跨项目契约与 PIT 缓存可重建不备份）；③实跑验收：备份 41MB 库 + 临时副本还原演练（账户 2/交易 5/现金流水 2 全部可读）通过。
- [文档] 策略中心重构计划 v4.1（吸收对 v4.0 计划本身的 14 条外部审阅，修正"验证纪律覆盖反了"这一系统性盲区）：①新增 **P0.5 耐久性前置**（账本 8 表+.env+strategies.yaml 定时备份、每阶段 pre-<阶段> 还原 tag、单机 DR 步骤）——重组 2 万行前先有还原点；②新增 **P0.9 在线决策层回放基线**——把结构锚价位/破位分档/组合器参数这三层"每天真正对用户说话却免检"的逻辑纳入与策略同级的回放集+参数扰动敏感性表+decision-layer-changelog 留痕（000899 判决翻转即此盲区实证）；③**P1 拆两类基线**解矛盾——A 类行为不变部分逐字节、B 类语义变更部分走前后对照+人工确认；④**买侧不再无限期悬空**——给默认推进路径（观察池只读+现金管理兜底）、授权交互（strategies.yaml 的 buy_universe/buy_intent）、搁置时限（P5 前未授权则以兜底形态正式交付）；⑤**裁决报告契约**——strategy_intake 消费的 quant 回测 JSON 定 schema + 数据新鲜度门（data_as_of 滞后超阈值拒绝 promote 并告警，拦 E2 已滞后两天这类场景）；⑥**免验证策略熔断**——逆回购/打新虽免回测 active 但挂降级触发器；⑦**非交易日门**并入前移的 P4（周日不发带 T+1 时效的挂单指令）；⑧**P4.5 决策包归档契约**——破位诊断/判决/依据脚注一并进 content_hash 防篡改归档；⑨阶段序调整 P0.5→P0.9→P1→P2→P4→P4.5→P3→P5；⑩成功指标改为带对照（命中率相对基准）、代码量口径改为"活跃代码量"（删除+冻结移出主 CI）；⑪第八节理清"三个唯一真源"从属：重构计划=规划真源、蓝图=已交付形态说明、策略目录=策略面真源。同步更新 INDEX 演进表版本标注（v4.0→v4.1）与 account-decision-rules 价位过时更正引导。
- [文档] docs 全量职责体检与治理（用户要求"确定每个文档职责，过时/无用/重复的删除，其余更新现状"）：对 55 个 md 逐个核对职责与代码现状（search agent 交叉验证 src/ 实现）。①**删除**：`bot/dingding-bot-config.md`、`bot/discord-bot-config.md`（钉钉/Discord 属计划砍除的 13 渠道；对应 sender 代码深嵌 20+ 文件，留待 P5 随代码同步下线，本次仅删纯文档）。②**加 ARCHIVED/历史标注**（只标不删，保留知识可追溯）：run-diagnostics-p0/p1/p2/p3（#1391 交付记录，功能已落地）、quant_research_architecture_research（描述外部独立项目，本仓库无对应实现）、ASSISTANT-GAP-AUDIT-20260910（时点审计）、CLOSURE-FIX-PLAN（诉求已处置）、DESKTOP-OVERHAUL-PLAN（桌面端已冻结）。③**加冻结标注**（内容仍准确、对应模块将冻结不删）：multi-strategy-contract、screening-engine、agent-stream-events。④**修死链**：INDEX.md/INDEX_EN.md/openclaw-skill-integration.md 中指向不存在的 `grok-bot-integration.md` 的 4 处本地链接全部移除，INDEX Bot 接入行改为"（飞书）"。⑤全库死链复扫确认零残留。稳定文档（full-guide/DEPLOY/FAQ/LLM_CONFIG/notifications 等约 30 个）无需改动，权威契约文档（analysis-context-pack/decision-signals/intelligence-sources/image-extract-prompt）保留。
- [文档] 策略中心重构计划 v4.0（用户授权"审阅整个项目，可删可增模块"——基于全项目代码实测盘点重写，纠正 v3.0 事实错误）：**v3.0 把地基方向搞反了**——它声称 quant_research 有 event-sourced 的 AccountRepository、dsa 该降级为读侧投影；实测证伪：quant 全仓无 AccountRepository/append-only/payload_hash，其 trade/ 只有内存态 PaperBroker(回测用)+executor+sizer、无 account.py。真正的持久化账户真源在 dsa（8 张 portfolio_* 表 + payload_hash 防篡改 + portfolio_event_audit append-only）。v4.0 方向：dsa=账户真源+决策+交互（保留强化），quant=回测裁决所（策略准入唯一权威，只走文件契约，遵 AGENTS.md 两项目边界）。含实测行数/引用盘点（system_config 5563、screening 3893/275 引用冻结不删、agent 21534 例行冻结、14 sender 砍 13）、模块增删总表（删：13 sender+dingtalk/discord 平台+brokers/futu；冻结：screening/agent 例行/桌面端；收缩：system_config/run_diagnostics；新增：strategies/ 目录+portfolio_compositor+strategy_intake+notification_events）、阶段序 P0✅→P1 策略同构→P2 组合器+买侧→P3 quant 裁决闭环→P4 通知/LLM→P5 增删收敛，每阶段强制验收/指标/回滚三件套。v1.1/v2.0/v3.0 计划作废。
- [改进] 决策包渲染整体重写为"待办动作卡片"式（用户反馈"飞书发的还是老一套文字墙，让你改你当看不见"——S4b 指令台化提前落地）：旧格式 10 行依据披露开场 + 每票一段小作文 + 观察池列 4 只全买不起的票，动作埋在中间。新结构动作优先：①编号动作区（交易单+策略现金操作统一编号，每条含一句话依据/边界规则/**可直接复制的回填命令**如 `/成交回填 002475 卖出 200 54.1`）；②持有观察区一票一行（现价/浮亏/规则状态/AI 一句话——AI 注释只在此区展示，动作卡片保持干净）；③现金与策略区两行；④观察池**仅在现金买得起一手时展开**（现金不足时一行说明"最便宜一手约 ¥X"），回答"观察池对我有没有用"；⑤依据溯源压缩为一行。实测对比：同日决策包从 ~40 行降至 ~22 行，前 4 行内出现全部可执行动作。同步清理：删除今日 bus 中旧价位（regen 前）触发的两条脏告警（旧 server 进程内存残留，与决策包新价位同日矛盾）。新增/更新渲染断言（待办标题/回填命令/破位一行式/WAIT 行无卖出）。
- [文档] 策略中心重构计划 v3.0（用户要求"自由追求最好的方案"——重写而非修订）：本版不再浮于架构图，直面项目真正的根结——quant_research 已有生产级交易引擎（AccountRepository 事件溯源账户/PaperBroker 真实费率/两段式 PIT 回测/RuleBook 品种规则），但 dsa 侧从未用它，反而用轮子重搭了半个（两套账本语义/两套仓位管理/两套成交假设并存）。v3.0 的唯一目标是让 quant 接管"交易事实层"（账户+策略评估+回测），dsa 只保留"决策与交互"（组合器+指令台+解释层）。核心决策：A1 quant 的 AccountRepository 成为唯一账本（/成交回填 落到 quant 而非 dsa 的 portfolio_trades）；A2 策略统一入口 compute_target_portfolio（输出目标持仓而非买卖指令，天然解决"光卖不买"）；A3 用户规则降级为约束（破位诊断是约束紧急程度标记，不是决策）；A4 E2 择时降级为卫星预算系数；A6 通知事件化（v1.1 D6 保留）。阶段序：P0✅ → P1 账户真源对齐 → P2 策略统一入口（quant 侧 strategy/ 目录）→ P3 组合器与执行对齐 → P4 验证闭环 → P5 交互指令台 → P6 买侧落地（组合器输出即调仓单）→ P7 收敛治理。每阶段强制验收/指标/回滚三件套。
- [文档] 策略中心重构计划 v2.0（按用户 12 项审计重排全部优先级）：核心变更为**信任先行**——正确性/诚实性/可用性未建立前不动架构（v1.1 的"架构先行"被审计证伪）。新阶段序：P0 已完成（骨架+审计 6/7/8/10/1 修复）→ P1 最后一公里（股票卖出→/成交回填→账本联动 E2E + 回填时延/规则遵循率/止损滑点三度量基线 + 影子度量语义重定基线——人工否决与偏差分桶）→ P2 规则语义修正（分级执行条款显式化/规则休眠/暂缓记忆落盘/阈值配置化/集中度单一来源/regen 每周管线化）→ P3 决策引擎拆分（黄金基线前提=P1+P2）→ P4 验证与成绩单（快照含决策包全文入 hash 保护——审计 #11）→ P5 买侧结构（买入触发规则位/候选池/position_sizer 闸门/E2 降级为卫星预算系数——审计 #3/#4，唯一外部 block=用户买入范围意图）→ P6 交互通知 AI 归位（审计 #12）→ P7 收敛 → P8 持续线+文档治理（FINAL-PLAN 标注 superseded）。每阶段强制验收标准/成功指标/回滚方式三件套制度化（审计 #5）。
- [新功能] price_cross 价位按市场结构重新生成（用户裁决"重新生成，根据市场行情变动价格"——替换成本±固定百分比机械模板）：①新增 `scripts/regen_price_rules.py`——从本地日线（与破位诊断同源）按"结构锚 + 波幅"生成四档价位：止损一档=近20日收盘最低点（跌破=20日结构破坏）、止损二档=最低点−1.5×近20日平均日波幅、止盈一档=近20日最高点（上穿=动量突破）、止盈二档=最高点+1.5×日均波幅；默认干跑打印新旧对比，`--apply` 写回 .env（只替换目标标的的 price_cross，涨跌幅/量比等其他规则逐字节保留）；标的缺省取当前持仓快照；建议每 1-2 周或显著波动后重跑。②已应用（2026-09-19，数据截至 09-16）：000899 止损 9.35/9.18（原 10.87/10.65）·止盈 10.05/10.22（原 11.77/12.89）；002475 止损 51.63/50.0（原 55.07/53.93）·止盈 57.62/59.25（原 59.61/65.29）——000899 从"每日重复全卖指令"变为结构止损观察（现价高于 20 日低点止损档），002475 集中度减仓决策不受影响。③依据披露文案同步：来源从"机械模板（成本±固定百分比）"改为"结构锚生成（近20日低/高±1.5×日均波幅，脚本按行情重跑更新）"。server 已重启加载新规则并验证决策输出。
- [修复] 审视修复三连（用户 2026-09-19 全面审计的第 6/7/8 条，半仓流程必经路径上的正确性缺陷）：①WAIT 档指令矛盾——破位诊断"建议暂缓一日观察"时订单仍生成全量卖出（`decide_position` 只处理了减半档），现为持有决策（目标=当前量、无卖出腿、文案与指令一致）；②`load_latest_sheet` 同日多单按文件名（uuid 十六进制）排序选"最新"等于抽签，`/成交回填` 与决策快照都压在该函数上——改按修改时间排序；③当日 partially_filled 单重跑 /操作单 会另存新单叠加（幂等分支只认 pending），而"卖100留100"的半仓流程使部分成交成为预期路径——partially_filled 同样沿用既有单。新增 4 项回归测试（WAIT 持有无卖出腿/mtime 压过字典序/部分成交沿用不另存/无单返回 None）。
- [修复] 决策文案来源诚实化（审计第 1 条部分）：止损/止盈执行文案从"你设定的价位已被跌破"改为"止损位已被跌破（价位为系统登记的规则，见依据披露）"——反推证实四档价位为成本±固定百分比机械模板生成、用户从未确认，不得断言为用户意图；完整归化（确认价位/改波动率基准/移除）待用户裁决。
- [新功能] server 运行守护（审计第 10 条：09-18 整个交易日因 server 进程死亡丢决策包，账户中心可用性=server 进程可用性）：①`scripts/keepalive_server.ps1`——端口探测（2s 超时）不通才拉起 hidden 窗口实例，`logs/keepalive.log` 留痕，已验证存活时零动作；②Windows 计划任务 `DSA_Server_Keepalive` 每 10 分钟（已注册验证 Ready）。已知限制：本机守护，关机即全停。server 已于 09-19 重启（running=true、feishu_stream_alive=true、监控恢复）。
- [文档] 策略中心重构计划 `docs/REFACTOR-PLAN-STRATEGY-CENTRIC.md` v1.1（用户定调"根据策略做整个项目的重构"，并要求覆盖通知与其余全部模块）：①全项目模块处置总表——通知系统 14 个 sender 实测盘点（保飞书 1、砍 13，deprecate 先行）、新增统一决策事件消息模型（一切出站消息=logical_id/priority/action_hint 的事件，发送方只产事件渠道只消费）；Bot 20 命令分保留强化/标的收敛两档；API 19 endpoint 分保留/冻结/并入策略管道三档；Web 14 页保留 9、砍除合并 4；桌面端冻结不删；数据源/Agent/LLM 管线各自的收敛规则；②八项核心决策（新增 D6 通知事件模型、D7 桌面端冻结、D8 砍除先 deprecate）；③S0-S6 阶段细化为 S4a 通知事件模型/S4b 指令台化/S4c LLM 归位、S5a 通知砍除/S5c 产品面收敛，含顺序约束（S4a 先于 S5a 防消息断流）。
- [新功能] 策略部署层（重构第一步，用户要求"为部署调研所得策略而重构项目"）：①仓库根新增 `strategies.yaml` 策略注册表（mandate.yaml 先例：改参数不改代码），每条策略带 tier/risk/status/params，状态机 registered→replicating→shadow→active（rejected/dormant 可达），与 `docs/strategy-catalog.md` 一一对应；②新增 `src/services/strategy_engine.py` 统一评估引擎——只评估 active 策略，输出统一 StrategySignal 契约（tier/risk/action/reason/detail），单策略失败隔离不拖垮其余；③首批 active 策略上线（免回测的规则性正期望/无风险两类）：国债逆回购窗口（明日非交易日=周五/节前跨日计息 + 月末窗口触发，金额按可用现金 1000 整数倍，品种 GC001/R-001）与转债打新汇总（复用 bond_new_issue_calendar 扫描做盘前清单，不重复推送）；④`BondNewIssueCalendarService` 新增只读公开方法 `upcoming_reminders(days)`（发行表一次拉取多日复用，不推送不写状态），`_collect_reminders` 增加可选 records 参数避免重复拉网；⑤决策包现金块新增"策略操作建议"区（AccountDecision 增 strategy_signals 字段，快照 to_dict 同步）。实测（2026-09-18 周五）：逆回购信号触发（¥1,549 现金→操作 GC001 ¥1,000，理由"明日非交易日跨日计息"）；打新汇总拉到瑞鹄转02 缴款提醒。新增 14 项单测（注册表加载/周五窗口/月末+国庆双理由/普通日无信号/最低现金/整千取整/打新汇总/失败隔离/信号契约）。
- [文档] 策略目录 `docs/strategy-catalog.md`（2026-09-15~18 多轮社区调研沉淀）：风险谱系总表（零风险→高风险五层）+ 每条策略的规则/社区实证/风险来源/接入点/验证状态；状态机与接入管道（登记→换源复现→对照实验→影子→准入）；明确排除项（LLM 直接交易指令、下修博弈、LOF 高溢价等，均带证据）；已否决项（本项目自测：双低合成因子、下修博弈）。免回测白名单的两类（逆回购=无风险利率、打新=规则性正期望）与目录状态机对应。
- [修复] 决策快照被空持仓覆盖（决策快照 portfolio 为空且与当日真实持仓/操作单不一致的根因）：实测 `DATABASE_PATH` 默认是相对路径（`./data/stock_analysis.db`），**数据库取决于进程工作目录**——工作目录不同会读到不同（甚至全新空）的库。已确定性复现：项目目录下读到现金 1549+两只持仓，仓库根/用户主目录下读到 0/0。当另一进程（不同 cwd / 不同 DATABASE_PATH）刷新同一份快照时，就会把有持仓的快照覆盖成空仓。①`build_snapshot` 新增 `data_versions.database_path`（本次进程实际使用的数据库绝对路径）——快照“哪份数据算出来的”可回溯；②`refresh` 新增降级覆盖护栏：同日 + 既有快照有持仓 + 新快照无持仓 + 数据库路径不同 → 拒绝覆盖并告警（合法清仓、同一数据库不受影响）。新增 5 项单测。
- [新功能] 决策包"依据与验证状态"披露（用户问"决策引擎的策略哪里来的、需不需要验证"）：`/操作单` 账户决策包标题下新增固定的诚实分级块——逐条列明止损/止盈（你在 .env 配的 price_cross 价位，机械模板·未经回测验证）、破位分级（深度/持续性/均线/量能启发式·未验证）、集中度（35% 共识阈值·未在本账户规模验证）、E2 择时（转债估值分位·实验性）、AI 分析（仅解释不决策）、买入候选（观点非信号），让"规则从哪来、验证到什么程度"每天随决策包可见，而不是只藏在文档里。
- [修复] price_cross 破位告警改"状态型"去重（用户反馈"你又说了又说"——同一破位状态每天重复推送）：此前 legacy 价格规则靠内存指纹 TTL 24h 去重，导致 000899/002475 在 09-14/15/16 各收到几乎相同的"跌破价位"告警。现按"被跌破档位集合"签名判定——签名未变（同一破位状态持续）不再重复推送，新增档位跌破或复位后再次破位才推；签名持久化到 `data/cache/alert_breach_state.json`（原子写+异常安全），进程重启不再重发；本周期确认无触发即清零（复位）。触发器记录与审计不受影响，仅抑制重复的用户通知；其余告警类型（成交量/涨跌幅）行为不变。新增 `breach_state_suppressed` 统计与单测（同态持续/新增档位/复位重推/跨实例持久化）。
- [新功能] 买入命令 `/买入`（用户反馈"光卖不买"——买入侧最小闭环，用户确认才落单）：①`/买入 <代码> [数量] [价格]`（别名 加仓、买）把一条买入腿追加进**当日已存在的**操作单（追加而非重建，保留既有 orders/fills 与回填状态），并记入模拟账本（幂等）；②闸门全部复用既有实现且不抛栈——交易暂停拒绝、当日无操作单则提示先看 `/操作单`、现金 ≤0 拒绝并提示 `/入金`、非整手拒绝、超单笔 20,000 元上限拒绝、成本门给出往返成本与回本涨幅；③限价缺省用最近收盘价（全市场快照→本地日线既有取价路径，不新增数据源），数量缺省按可用现金整手计算并受单笔上限截断；④命令回复含方向/数量/限价/金额/成本/回本涨幅与 `/成交回填` 指引，并标注溯源（今日观察池候选 / 你直接指定）；⑤决策包"买入观察池"段为每个候选补"参考执行"行（限价·可买手数·往返成本·回本涨幅）并给出"回复 /买入 生成买单"指引，回答"卖出的钱去哪"。`order_sheet_service` 新增 `recalculate_totals` 与 `generate_order_sheet` 的 reasons/hold_reasons 注入参数（决策引擎按标的注入理由）。新增 9 项买入命令单测（正常落单/暂停/无单据/现金为 0/超上限/非整手/缺省数量/异常不抛栈/参数不足）。
- [新功能] 买入观察池 + market_scan 管线接线（用户反馈"光卖不买"——买入侧此前无候选来源）：①`market_scan_service`（全市场快照 + 规则漏斗，蓝图 ②-B 建成后一直未接线）正式接入每日管线——每交易日盘前自动落库全市场截面快照并跑规则漏斗（5563 → 流动性/市值/估值/ST 过滤 → 候选池），失败不阻塞主决策但写入 pipeline_status 留痕；②新增 `buy_watchlist_service`——从候选池按确定性规则打分（温和上行 0~7% / 量比 0.8~3.0 / 换手 0.5~10% 硬过滤；涨幅 1~5%、量比 1~2.5、PE≤30、换手 1~5% 结构值加分，参数不做网格调参），剔除北交所与已持仓，输出 top5 买入观察列表；③账户决策包新增"买入观察池"附注区（观点非信号——未经回测验证、不产生买卖指令、不进 order_sheet 状态机），回答"卖出的钱去哪"；E2 防守区照常展示但标注择时风险；新浪降级快照缺量比/换手/PE 列时打分自动退化为涨幅+成交额（缺列不扣分）；快照停更 >3 天 source_note 告警、>7 天观察区降级为空并提示 market_scan 未运行；④新增 14 项单测（打分规则/北交排除/持仓排除/缺列容错/快照回溯/停更告警/降级）。
- [新功能] 破位动态诊断（用户反馈"持仓已跌破限价，你该根据目前变化详细判断"，而非机械全卖）：规则触发后新增三维诊断——①破位深度（现价低于最深止损档）②持续性（连续收盘低于止损档天数）③均线结构（MA5/10/20 排列 + 价格站上几条）④量能（近5日/近20日均量比）；按明确优先级树输出三档建议：缩量浅破位→**暂缓一日观察**、深破位/长期破位/放量→**立即全部卖出**（但连续仅 1 日则降档）、其余→**减半观察**。**减半建议会真的减半**（目标数量同步整手减半，不足一手时明确标注"无法拆分"并退回全卖），杜绝"文案说减半、订单却全卖"的指令矛盾。只读本地日线、不联网、失败不阻塞决策。实测当日：000899（连续22日·均线纠缠·放量）→立即全卖 100 股；002475（连续1日·空头排列·量能平稳）→减半卖 100 股保留 100 股，同一规则对两只票给出差异化处理。
- [文档] 交接文档补齐（用户反馈"通知不满意但我看不到配置在哪"）：①新增 `docs/feishu-handoff.md`——飞书三种接入方式（群 Webhook / App Bot / Stream）的区别、当前实际生效配置（含 `FEISHU_CHAT_ID` 私聊时实存 open_id 的命名陷阱、行内注释隐患）、发送与交互链路图、三类通知路由表、每日摘要折叠与例外、按现象查的排障手册、新环境迁移步骤与安全边界；②新增 `docs/account-decision-rules.md`——决策规则溯源：price_cross 升级语义、当前价位实为"成本 ±固定百分比"机械模板（反推比例已列表）并非研究结论、四条依据各自的验证成熟度、为什么现在只有卖没有买（买入侧无合格信号源 + E2 防守区）、破位分级机制与未经验证的诚实边界、规则不休眠等已知缺口；③`docs/bot/feishu-bot-config.md` 补私聊命名陷阱、群解散错误 230002 处置、行内注释禁忌与交接文档入口；④`.env.example` 补应用凭据不等于推送开启、私聊语义、Stream 事件订阅前提。
- [修复] 通知诊断过时文案：`NOTIFICATION_DAILY_DIGEST_ENABLED=true` 时诊断曾报"当前为预留配置；P4 不会发送每日摘要"，与已实现的摘要总线（JSONL 总线 + logical_id 折叠 + 到点聚合）完全相反，会误导交接——改为 info 级说明实际行为与两处即时发送例外。
- [新功能] 账户中心决策引擎（FINAL-PLAN-ACCOUNT-CENTRIC R1）：/操作单 与每日管线推送从"CB 策略目标 diff"重构为"账户决策包"——决策对象是用户真实持仓+现金（000899/002475/¥1,549），决策依据按优先级为①用户价格规则（AGENT_EVENT_ALERT_RULES_JSON 的 price_cross 升级为决策语义：止损位跌破/止盈位上穿 → 卖出全部）②组合集中度（超 35% → 减仓到阈值内，整手取整）③E2 择时（估值分位 >80% → 现金防守不新增买入）④AI 分析（每条决策附最近一次分析的一句话解释，只解释不决策）；CB 策略目标降级为"研究观察"附注段（paper tracking 状态可见但不再指导操作）。卖出/减仓指令继续由 order_sheet 状态机承载（限价/放弃条件/14:50 撤单/成本门/单笔上限/回填幂等全部复用）；新增 account_decision_service + 12 项单测，规则匹配修复两处缺陷（Config 须走 get_instance 单例而非直构；规则键统一为持仓快照的裸码形态）。实测当日决策：000899 与 002475 止损位均已跌破 → 两条卖出建议（¥975 + ¥10,556）。
- [改进] 股票分析报告语言清理（用户反馈"优化语言"）：①筹码结构行从裸管道数字（"32.8 | 10.5964 | 16.81 警惕"）改为带标签中文（"获利盘 32.8% · 平均成本 10.60元 · 90%集中度 16.8%（警惕）"），数值口径自适应（0-1 小数与百分数两种历史格式）；②量比缺失不再打印 "None"，改为"缺失"（与状态"量能正常（量比数据缺失）"不再自相矛盾）；③报告 prompt 的 data_limitations 示例明确要求完整中文句子、禁止照抄 technical: partial 等原始枚举键值——LLM 报告不再泄漏英文枚举。
- [修复] 管线并发互斥与超时根治：①server 5 分钟重试与手动补跑可能并发执行 pit_tail/assemble——run_daily_pipeline 加 O_EXCL 锁文件互斥（陈旧锁=持锁进程已死可抢占）；②akshare 底层请求无超时，单只债网络挂起拖死整步——fetch 加 30s socket 级超时；③update_pit_tail 新增 --time-budget 优雅退出（增量断点安全，部分进度 rc=0），管线预算 420s 为 600s 步骤超时留 DNS 挂起余量（getaddrinfo 不受 socket 超时约束）。
- [新功能] E2 真实账本事件完整性（RESEARCH-BROAD 批次收官，蓝图 options-monitor repository_core）：①payload_hash 列（INSERT 时应用层对财务字段算 sha256，事后改值可检测，历史行已回填）；②财务字段 UPDATE 即 ABORT 的存储层触发器（trade/cash 两表按各自列适配）；③DELETE 强制审计留痕——before-payload 写入 portfolio_event_audit（该表自身 append-only 触发器保护）。设计取舍：API 修正删除流保留（delete 后重新登记），未采用无条件 append-only ABORT 以免破坏已文档化的修正路径。验收四反例：hash 维护/UPDATE ABORT/DELETE 留痕/审计表防改全过，portfolio 73 项回归通过。
- [新功能] E3 信号状态体系（RESEARCH-BROAD 批次）：导出契约目标三态分层——executable（有有效价格，随单下发）/ blocked（生命周期，带原因）/ manual_review（无有效价格，人工核实，不虚构不静默）；targets 只装 executable；操作单新增"信号状态：executable×N · blocked×M"汇总行与人工核实明细段。消除"current_plan 里出现的就是能买的"歧义。quant 导出测试同步 v2 断言。
- [新功能] E1 成本门与生成侧风控（RESEARCH-BROAD-20260913，先例：ToFu fee_book / vnpy OrderSizeRule / Ghostfolio fee 一等字段）：①操作单每笔订单显示往返成本与回本涨幅（"需涨 0.84% 才回本"，≥1% 提示确认值得再做）；费率复用 simulation_ledger 纯函数，转债免印花税；②生成侧单笔金额上限 20,000 元（异常价格数据截断或拦截并要求人工核实）；③/成交回填 支持可选 费用N 参数，未传按费率模型估算并标注 estimated（Ghostfolio fee 一等字段语义——费用不缺席）；④影子周报偏差标签化：超量执行/价格偏离/延迟回填分类计数入周行。
- [新功能] 模拟账本无主条目隔离（批次C5）：sheet 文件已不存在的条目自动移入 quarantined 区保留审计，不参与对比统计——修复历史操作单重建/删除导致的失配污染（实测隔离 38 条，含无主 sheet 与已删单据残留）；账本加载时幂等执行，判据只查 sheet 存在性（不按今天退市状态改写历史）。/对比 口径自此以活跃条目为准，影子期执行率基线重建。
- [新功能] 组合集中度风险行（批次D）：/健康 接入 PortfolioRiskService.get_risk_report——单标的持仓占比超阈值（默认 35%）显式预警并显示持仓市值；实测用户账户 002475 占 91.7% 触发预警。复用既有风控服务，不新建第二套计算。
- [新功能] 影子期执行度量（OPTIMIZATION-PLAN-V2 第三批）：新增 shadow_metrics_service——按周聚合执行率（数量口径，合理放弃剔出分母）、金额加权平均滑点（买贵/卖便宜为不利方向）、放弃率、漏回填腿数与平均回填时延；/对比 周报 输出近 4 周明细，每日摘要尾部自动附本周指标行（有单据才显示）。验收：已知场景（一腿足额买贵 0.354%+一腿放弃）指标精确命中。
- [改进] 个人持仓展示成本与浮动盈亏（用户反馈"当时的买价不是现价"）：操作单个人持仓行现显示 现价/市值 + 成本/浮动盈亏（元与百分比），数据来自 /成交回填 记录的真实买价（fifo avg_cost）。
- [修复] 操作单三处显示缺陷：①部分成交 hold 文案按现金状态区分（available_cash<=0 才提示未登记，否则显示可用金额与本手所需）；②E2 择时行因 quant_research 内外层包名遮蔽在 server 进程内 import 必炸且被静默吞掉——改为内联 expanding 分位计算（与 /健康 同算法同 PIT），择时行恢复显示；③修复后 /操作单 首次输出完整可执行决策包（买入限价+张数+放弃条件+择时提示+生命周期阻断+个人持仓）。
- [新功能] /入金 /出金 命令（修复 P0.4 闭环缺口）：此前 /持仓登记 只支持买卖交易、入金无命令可走，现金闸门的恢复路径指向了不存在的操作——新增现金登记命令复用 record_cash_ledger 单一真源，登记后自动刷新决策快照并即时反馈账面现金与闸门状态。
- [文档] ytm_true 接班实验预注册（ytm-true-preregistration.md）：五门槛运行前写死（净收益超双低+2pp、2×压力档不翻负、回撤 ≤1.1×、分年稳健 ≥60%、D2 残差 IC 检查），fail 即关闭；状态"已预注册未运行"。
- [修复] 研究证据链重建（OPTIMIZATION-PLAN-V2 批次C）：①E1 评估器重写——premium 逐日 PIT 对齐（旧实现窗口末值映射历史，实测前视中位偏差 17.5pp/排序相关 0.146）、调仓日收敛为季度首日（旧用 263 个采样日）、现金守恒的整手换仓、修正转债免印花税；修正后重跑：双低 -30.45% / ytm_true +13.11%（最强臂）/ 合成 -36.98%，gate 仍 fail（维持关闭），ytm_true 待独立预注册；②E2 current_state 补 as_of，/健康 弃静态 JSON 改按最新 PIT 动态重算 expanding 分位（与操作单同源，实测静态 95.1% vs 动态 88.8%）；③双低 verdict 方向勘误：原始双低负 IC 是因子有效方向，"先反转后归零"表述修正；④E1/E2 旧结论 superseded 标注保留审计轨迹。
- [新功能] 成交回填完整性（OPTIMIZATION-PLAN-V2 批次A）：①幂等键 trade_uid（腿+日+量+价派生）——同一笔回填两次只入账一次（此前实证双记账）；②先写真实账本、成功后才标操作单（账本失败不留半状态）；③部分成交累计量语义：fills 累计而非覆盖，单据状态对齐 FIX OrdStatus（pending/partially_filled/filled/cancelled/expired），加权均价记录 fill_count；④量价合理性门：回填价偏离限价 ±5% 或量超计划剩余需追加"确认"参数；⑤/撤单 命令（部分成交后撤剩余、已成交量保留）；⑥跨日 pending 单读取时自动过期（昨日限价今日不可执行）。重复回填实验数据已清理。
- [修复] 通知真实回执（批次B）：每日摘要与每日管线检查 send_with_results 的 success——通知失败不再写 digest_sent 标记、不再置 pipeline ok=true；pipeline_status 新增 notify_ok 字段与"决策完成≠通知送达"分离；通知失败推 system_error 并次日重试。反例实测：mock success=False 时无 sent 标记。
- [修复] 安全契约复核 R0（SAFETY-AND-EVIDENCE-REVISION-20260912）：①暂停/负现金闸门从"清空目标"改为**观察模式**——此前 targets={} 会被生成器解释为目标 0，已持有转债会生成清仓卖单（暂停反而触发卖出）；反例实测：暂停与负现金均零指令、个人持仓照常展示。②旧 pending 操作单在闸门命中时标注"不可执行，仅留档"。③决策快照修复 OrderLine 序列化缺失（非空订单曾导致快照丢失操作单块）；新增 signal_available 字段，契约缺失/PIT 错误不再伪装 fresh=true。④暂停状态不可读时按阻断处理（fail-closed）。122 项回归通过。
- [新功能] /暂停交易 /恢复交易 命令（业务级 kill switch，FINAL-MODIFICATION-PLAN P0.7）：暂停后数据/监控/查询照常，但操作单不再生成任何买卖指令；状态原子落盘（trading_halt.json），每次切换记录原因/操作者/时间；恢复时自动刷新决策快照。操作单幂等命中旧单时同样显示暂停/现金闸门状态，杜绝"旧单看起来仍可执行"。
- [新功能] 信号契约升级 v2（cb_current_plan_v2）：每个目标携带 price_date/price_source/data_version，plan 携带 pit_data_version（PIT parquet sha256 前 16 位）——下游可校验"价格是哪天的、来自哪份数据"；bridge 双 schema 白名单兼容。
- [新功能] 现金硬闸门（P0.4）：现金为负（账户缺资金入账）时买入目标全部降级人工核验并显式说明原因，现金未登记（¥0）时买单不给出张数；闸门在新单与幂等旧单两条路径统一生效。
- [修复] 操作单盘前直发：report 路由默认被每日摘要总线拦截，导致 09:00 生成的操作单压到 18:00 才送达——管线推送改为"总线留索引 + bypass 直发"（与告警同模式），恢复蓝图"盘前推送操作单"契约；信号新鲜度拒绝时改走 system_error 即时告警。
- [修复] PIT 部分日截面保护：盘后增量只刷新部分券时，当日截面会残缺（实测 18/283）并扭曲 E2 分位数与 min_candidates 池判定——assemble 时裁掉截面数不足前一日 60% 的尾部日期，PIT 末端始终停在最后一个完整日。
- [改进] LLM 配置收敛为单渠道单模型：主力切换为火山方舟托管的 `openai/deepseek-v4-pro-ga-260813`（实测 3.7s 正常返回）；删除欠费（402）的 DeepSeek 官方渠道与 key 失效（403）的 wawapii 中转渠道；按用户要求不使用方舟其他模型（doubao 系全部移除）。
- [改进] LLM 备用线路补充：新增 tokenrhythm 中转渠道作为唯一 fallback，模型按用户指定为 `glm-5.3-flash`（实测 4.5s 正常返回）——主力失败时降级到中转线路，实现线路级冗余而非跨模型降级。
- [新功能] Decision Snapshot 单一事实源（FINAL-SOLUTION W3）：新增 decision_snapshot_service——信号契约/持仓现金/操作单/PIT 数据版本（sha256+截面券数）收拢为版本化快照（latest.json 原子写 + 按日归档保留 90 天）；每日管线导出后与 /操作单 两条路径自动刷新；/健康 新增快照行，/api/v1/assistant/runtime/status 新增 decision_snapshot 字段供 Web 横幅与桌面托盘共用；计划新鲜度评估下沉为服务层唯一实现，操作单门控与健康视图共用同一口径。
- [新功能] paper tracking 现金季度记录：空调仓季度（min_candidates 让位现金）不再报错缺表，诚实记录为平盘权益+零成交+零费用行；2026Q1/Q2 已补录，三表恢复 2025Q4 起连续（2026Q3 待季末）。
- [改进] /健康 增加可用现金状态行：现金未登记且存在买入目标时显式提醒 /持仓登记 记账，闭合现金登记提醒环。
- [修复] PIT 数据管道断裂修复（FINAL-SOLUTION P0）：`update_pit_tail --limit 50` 每日滚动导致 PIT 截面从 300 只衰减到 17 只、2026 全年调仓空转 11 个月——周日全量刷新（914 只约 2 小时）+ 工作日增量优先队列；assemble 后新增截面覆盖率护栏（<200 只推 system_error 提示全量刷新）。
- [修复] 生命周期硬阻断：quant 导出计划前消费 cb_calls/cb_terms 生命周期事件——强赎已实施/到期赎回/已到期/行情缺失超 7 天的标的一律剔除并记入 plan.blocked（含原因），存续权重重新归一化；DSA 操作单展示阻断明细；123089.SZ（2025-09-16 公告强赎、2025-10-23 退市）不再出现在目标中。
- [修复] 操作单信号新鲜度门槛：pit_end 超 7 天或 generated_at 早于 pit_end 时拒绝生成操作指令（诚实降级为"信号过期"），绝不渲染陈旧计划。
- [修复] 通知总线收敛：引入 artifact_type/logical_id/symbols 业务身份，同一操作单刷新替换旧摘要；逐规则告警按标的/类型/方向聚合为一条用户通知，同时保留每条规则的审计记录；测试推送支持 test_mode，避免污染生产摘要。
- [改进] 操作单与组合可见性：股票持仓只展示股数和实时/最近收盘参考价，不进入转债目标 diff；/健康增加自选股/真实持仓与个性化告警规则覆盖诊断；操作单载荷带 PIT 末端、计划生成时间和 stale 标的。
- [修复] 通知缺口修复（配置审计发现）：①每日摘要总线不再拦截 alert 类推送——盯盘告警/止损止盈/监控告警恢复即时推送（此前 digest 开启后全部延迟到 18:00，盘中止损信号收盘后才达）；②删除 .env 中三个无代码消费者的 tushare backup 死变量及误导性"三级 failover"注释；③ETF 溢价监控标的显式声明（511380 转债 ETF）。
- [修复] G6 清理与解冻：E2 择时硬编码日期截断改为跟随 current_plan 的 pit_end 动态计算；删除 .env 幽灵配置（STRATEGY_SIGNAL/ALPHASIFT）与 config.py 过时的 digest 预留告警；simulation_ledger 路径层级修正（parents[1]→[2]）并合并历史分裂账本（8 条）；bot 文档 webhook URL 描述改为 Stream 模式说明；打开三个市场监控开关。
- [新功能] G2 运行状态端点：GET /api/v1/assistant/runtime/status（uptime/飞书在线/管线最近执行），Web 横幅与桌面托盘 tooltip 共用数据源。
- [新功能] G4 每日自动化管线：runtime_scheduler 注册 daily_pipeline 任务（09:00 轮询触发）——PIT 增量（子进程+网络重试）→ assemble → 信号导出 → 操作单生成（幂等）→ 推送，任一步失败推 system_error 告警；状态落 pipeline_status.json 供 Web 横幅；修复 update_pit_tail 的 --limit 语义（PIT 已最新时快速退出防超时）与网络抖动重试。
- [新功能] G5 成交回填闭环：bot /成交回填 命令 + POST /api/v1/assistant/order-sheets/fills 端点——操作单匹配腿标 filled + PortfolioService 记真实账本 + /对比 立即可见；canonical_symbol 扩展股票裸码（6 沪 / 0、3 深）。
- [新功能] 桌面端 P5 开机自启：托盘菜单 checkbox 开关 + desktop:get/set-launch-at-login IPC（Web 设置页可调用），Electron 31 正确 args 处理（--hidden 启动直接进托盘，读写传相同 args），dev 模式禁用防误注册 electron.exe。
- [新功能] 桌面端 P4 通知桥：后端新增免鉴权 SSE 通知流端点（/api/v1/assistant/stream/notifications，StreamingResponse + 5s 轮询 mtime 增量推送 + keepalive 心跳），主进程 fetch 流式订阅 → Windows 系统通知弹出（点击聚焦主窗口），断线退避重连（上限 5 次防挂起）；手机推送链路（企微/飞书 webhook）不变，双路并存。
- [新功能] 桌面端大修（P1-P3）：AppUserModelID 设置、单实例锁、崩溃自动重启（指数退避+稳态重置）、稳态健康监控（30s 轮询+unref）、托盘常驻三态图标（关窗缩到托盘继续运行）、系统通知基础（Notification+点击聚焦）
- [文档] 桌面端大修计划更新为 v2：基于 Electron 官方文档与参考项目（every-pdf 进程生命周期模式）调研修订——ICO 托盘三态、免鉴权 SSE 通知端点（照抄仓库内 analysis.py 先例）、every-pdf 式崩溃退避重启+稳态健康监控、Electron 31 正确的自启 args 处理；取消单文件拆分（测试绑定），改单文件分区改造（P1-P6 含已验证行号）。
- [文档] 新增 DESKTOP-OVERHAUL-PLAN.md：桌面端彻底大修计划（G0 前置 + D1-D8）——main.js 模块化拆分、托盘常驻与状态灯、SSE 通知桥（桌面系统通知与手机推送双路并存）、后端崩溃自动重启、单实例锁；吸收并替代 CLOSURE-FIX-PLAN v2 的 G1。
- [文档] CLOSURE-FIX-PLAN 重写为 v2（G1-G7）：核心变化是围绕用户痛点重设计——一键启动/停止桌面入口（无终端）、Web 首页运行状态横幅（看得见系统活着）、飞书早安心跳、每日管线自动跑；v1 的 F1/F2 已完成并标记。
- [文档] 新增 CLOSURE-FIX-PLAN.md：基于全仓端到端审计的 12 条断裂链路修复计划（F1-F7），含平台决定（飞书 Stream）、执行顺序、逐项验收标准与 GLM-5.3F 执行注意事项。
- [文档] 新增 quant_research/docs/CB-RESEARCH-PLAN.md：基于三路独立调研（双低失效考古/YTM 因子与死亡判定方法论/接班候选面）与本地 PIT 实证的转债策略诊断与接班研究计划（D1-D3 诊断线 + E1-E3 实验线，全部预注册、N 计入 registry）。
- [修复] 恢复被意外覆盖的 .env.example（内容曾被写成执行蓝图全文）：从最近健康提交还原并重新套用 screening/AGENT_MODE 冻结标注；配套修复 run 补交的 evals 模块与 assistant 端点漏 add 问题，全仓 71 文件变更逐一审计确认污染面仅此一文件。
- [文档] 蓝图阶段④砍除核实结论：screening（SCREENING_ENABLED 默认 false + 入口把关）与 Agent 多智能体例行模式（AGENT_MODE 默认 false 显式 opt-in）本就不在每日默认路径；.env.example 补冻结标注与成本警示，run_diagnostics/配置三件套收缩降级为按使用反馈再议。
- [新功能] Web 新增助手三页（/assistant/health、/assistant/compare、/assistant/stats）：运行健康五要素、模拟vs真实逐笔对比、信号后验统计；后端新增 /api/v1/assistant 视图端点（health-view/comparison/order-sheets）。
- [新功能] /操作单 生成即记模拟账本（幂等）；bot 新增 /对比 命令：模拟 vs 真实成交逐笔对比（价格/费用/回填状态），量化信号可信度。
- [新功能] 模拟账本 simulation_ledger：操作单生成时按限价假设成交记模拟侧（费率模型与 quant_research PaperBroker 数字对齐：佣金地板/卖出印花税/过户费，滑点按 F6 解析口径单列），与真实账本（PortfolioService）逐笔对比并渲染成交价偏差——量化"要不要信它"。
- [新功能] 全市场扫描数据地基（market_scan_service）：每日全市场截面快照落库（东财主源+新浪降级，parquet 按日增量），零 LLM 规则漏斗（流动性/市值/估值带/ST 剔除/截断，参数读仓库根 mandate.yaml 声明文件），全市场 5555 → 候选池 300 真实验证。
- [新功能] bot 新增 /健康 命令（运行健康视图）：CB 信号数据新鲜度、今日推送总线计数与摘要状态、当日操作单状态、活跃决策信号数、异常探测（契约缺失/解析失败/数据超 7 天），30 秒讲清系统运行状况。
- [新功能] 每日摘要总线落地（NOTIFICATION_DAILY_DIGEST_ENABLED 由预留变真实实现）：非 system_error 静态推送写入当日 JSONL 总线（持久化去重，重启不丢），每日 NOTIFICATION_DIGEST_TIME 聚合为一条分级摘要（持仓相关>重要>其他），由 runtime_scheduler 注册后台任务到点发送；system_error 与 bot 会话回复不受影响。
- [新功能] 转债信号桥（cb_signal_bridge）+ /操作单 命令：quant_research 以 current_plan.json 契约导出选债计划（含 T-1 收盘价，跨项目只走文件不 import），dsa 侧读取后经仓位上限/现金约束生成操作单；信号无报价（疑似强赎退市）显式示警，契约缺失诚实降级。
- [新功能] 操作单生成器 order_sheet_service：目标持仓 diff → 人可照抄执行的具体限价操作单（限价=T-1收盘、开盘越界放弃、14:50 未成交撤单），含现金贪心分配、先卖后买、文件账本状态机（pending→filled/cancelled）与 bot 渲染格式；先卖后买、整数手与费用假设复用量化研究侧模型。
- [新功能] 接线 position_sizer 三层仓位管理（此前零引用的孤儿模块）：新增 build_target_position_caps 把持仓快照接到风险预算/单票上限/总敞口三层约束上，含全局敞口二次裁剪与离线成本估值净值语义，为操作单生成器提供仓位上限。
- [文档] 新增执行蓝图 EXECUTION-BLUEPRINT.md：半自动交易助手终局形态与五阶段执行顺序（布线→数据地基→账本→结构性砍除→慢线），含验收总表与执行注意事项；作为后续执行顺序的唯一真源。
- [新功能] bot 新增 /持仓、/持仓登记、/清空持仓 命令：持仓登记落库（PortfolioService），查看与清空以对话完成，报告的持仓建议不再依赖口头描述。
- [新功能] CLI/定时分析主链路注入真实持仓上下文（per-stock portfolio_context_map）：LLM 的"持仓者建议"基于真实数量与成本；无持仓或读取失败时静默降级，不影响分析流程。

- [测试] 新增 Bot 指数入口 transport-independent 在线 E2E smoke（`scripts/smoke_bot_index_entry.py`）：worker 子进程经真实 `CommandDispatcher.dispatch_async` 提交并在同进程轮询 `TaskService` 贯穿到 `StockAnalysisPipeline`，父进程只负责 deadline、进程树清理（Windows `taskkill /T /F`、POSIX 杀进程组）与退出码（0=成功/1=失败/124=超时），输出单行 `E2E_EVENT {json}` 事件（`phase=submitted|completed|failed|timeout`）；smoke 覆盖 `SH.000016`/`上证50`/`930955.CSI` 矩阵，期望 code/name 取脚本内置权威映射（不信任响应/结果自报身份，提交 code mismatch 输出含期望值与实际值的显式错误并携带结构化实际 `stock_code`，dispatcher 路由错误也失败），矩阵外 target 与非正 `--timeout` 在提交与 spawn 之前即被拒绝（退出码 2），completed 须 exact canonical code、exact 注册名称且 `analysis_summary`/`operation_advice`/`trend_prediction` 非空（仅空白视为空），失败或结果不完整即非零退出；超时清理进程树（Windows `taskkill /T /F`、POSIX 杀进程组），清理成功输出 `timeout` 事件并退出 124、清理失败输出含清理错误的 `failed` 事件并退出 1，不回滚 DB/报告/通知副作用；用户 Ctrl-C 中止时父进程同样先清理进程树，清理成功透传中断、清理失败输出含清理错误的 `failed` 事件并退出 1，绝不静默吞掉清理失败；worker 意外异常输出 `failed` 事件并退出 1（stderr 保留异常证据，`KeyboardInterrupt` 不按普通失败处理），父进程将 worker 任意其他退出码归一化为 1（运行时契约只暴露 0/1/124）；父进程以内部 `--worker` flag 显式拉起子进程（不依赖环境变量，防外部预置绕过硬超时）；不 mock 在线依赖、不 dry-run、不修 transport，不加入离线 gate。
- [新功能] Bot `/analyze` 支持已登记指数入口：显式代码（`sh000016`）、CSI alias（`930955.CSI` 收敛为 `csi930955`）与注册中文名（`上证50`）均可提交，指数以结构化 `AnalysisTarget` 经 `TaskService` 贯穿到 Pipeline `process_single_stock`（`sh000016` 不再被改写为 `SH000016`）；注册名称查询独立于 parser identity alias（中文名不进入 `find_by_explicit_key`/`parse_analysis_target`），同名歧义返回明确错误并要求显式代码，未登记 CSI 与未知名称返回明确错误且不提交任务；个股代码（A/HK/US）保持既有 legacy code 路径不变，股票名称输入（如 `贵州茅台`）由本次 Bot 入口新暴露——复用既有名称解析器（`resolve_name_to_code`）解析后提交 legacy code，不携带结构化 target；提交成功响应在 `BotResponse.extra` 暴露内部任务 identity（`task_id`/`stock_code`）供在线验收等内部流程使用，文本与错误路径不变、平台适配器可忽略 `extra`。
- [新功能] 新增最小 Agent 轨迹评估入口 `evals/agent_trajectory/`(Refs #1956):纯函数指标层只消费真实 `tool_calls_log + AgentResult`,冻结最小指标契约(工具命中、冗余/缓存、失败/重试、总步数/max_steps),`run_eval.py` 经 `build_agent_executor` 真实执行并输出文本摘要 + 结构化 JSON 报告;评估为 reporter 非 gate,零 `src/` 改动

- [修复] 将 litellm 依赖窗口上界收敛到 `<1.99.0`：1.99.0 起把 `prompt_cache_key` 透传给 OpenAI provider，破坏 provider 缓存测试对不透传行为的既有断言（CI backend-tests 3/3 与 backend-gate 失败）；保留历史最低版本与 `!=1.82.7`/`!=1.82.8` 事故排除，同时同步更新各 LLM 兼容文档中写死的依赖约束表述，避免文档与 requirements.txt 漂移

- [新功能] 新增 `SEARXNG_TIMEOUT_SECONDS` 配置自建 SearXNG 单次搜索超时（默认 10 秒），已接线全部 SearchService 构造入口（含题材搜索子进程重建）与默认 GitHub Actions 工作流

- [修复] 美股日线路由现按各数据源当前优先级排序，单项 `*_PRIORITY` 配置（如 `YFINANCE_PRIORITY=0`）对美股即时生效；指数固定首选与 Longbridge preferred 语义保持不变

- [新功能] 新增个股研究聚合 API，以统一 canonical code 返回行情、历史、研究产物、资讯、缓存持仓关系和监控规则，并对每个块独立标记 fresh/partial/unavailable。
- [修复] 个股研究聚合拒绝交易所冲突的股票身份，在市场限定后无历史候选时保持空结果，兼容市场限定裸码与混合大小写旧数据，并从独立基本面快照补齐 ResearchArtifact 的财报与分红证据。

- [新功能] 支持通过 `main.py --stocks` 一次性分析已登记板块指数，自动使用指数适用的数据与分析能力，并保持报告、历史和决策信号兼容。
- [修复] `main.py --stocks` 在解析股票列表前先 best-effort 刷新股票索引注册表，保证首次运行能吃到刷新后的指数 alias/身份；刷新失败、超时或禁用不阻断分析。
- [修复] 交易日过滤对市场未知的指数 code（如 `sh000016`/`csi930955`/`930955.CSI`）按 `market=cn` 参与 A 股休市过滤，避免休市日指数被 fail-open 保留；市场仍未知的非指数 code 继续保留。
- [修复] 指数分析将实际命中的日线数据源归因保存到历史记录，并由 Dashboard/Brief aggregate 报告展示；来源无效时保持原有输出。
- [文档] 在中英繁 README 顶部关联 DSA arXiv 论文，并新增 `CITATION.cff` 统一项目引用信息。
- [新功能] 新增数据源能力与数据集质量只读契约，提供 `/api/v1/data/overview` 和 `/api/v1/data/capabilities`，为大盘看板、数据中心、个股详情和自选 2.0 统一暴露 provider capability、dataset quality 和 source priority。
- [修复] 统一美股指数实时行情与数据能力概览为 YFinance-only 路由，避免 YFinance 失败后误用 Longbridge fallback。
- [改进] PR CI 增加文档路径检测：仅修改普通文档、非治理 Markdown 或 LICENSE 时跳过后端测试分片、Docker、Web 与桌面打包，保留轻量治理和门禁汇总；契约文档、静态 API 规格与测试 fixture 仍执行后端回归。
- [新功能] 新增 ResearchArtifact 结构化研究产物契约，在 `AnalysisReport.structured_report` 中承载 Thesis、Evidence、Invalidation Conditions、Next Actions 和 Data Quality，并提供从现有报告生成结构化产物的后端 helper 与 Web 类型。
- [修复] 同步 ResearchArtifact 与 `AnalysisReport.structured_report` 到静态 OpenAPI，避免公开 API 规格与运行时契约漂移。
- [修复] Linux/Docker 分享图补齐 Noto CJK 字体与中韩文字体栈，避免 PNG 只显示数字和英文、中文或韩文内容消失。
- [修复] 股票名称归一：AkShare 部分名称带无意义内嵌空格（“五 粮 液”、“万  科Ａ”）与全角宽度拼写（“京东方Ａ” 的全角 Ａ），统一经 `_normalize_stock_name()` 做 NFKC 宽度归一 + 去空白（原 `_compact_stock_name` 仅去空白）：本地映射初值、`_build_name_map_from_df()` 构建与 `extend_AkShare()` 合并、磁盘缓存加载三个入库口（含归一后为空的条目守卫）与 `resolver_name_to_code_list()` / `is_known_stock_name()` / `resolve_name_to_code()` 三个查询入口同源归一；消除空格/全角拼写与本地无空格半角拼写比较不相等造成的假性改名别名，源形态输入（带空格/全角）与常规拼写同样可解析，覆盖 `/analyze` API、按名称导入与 Bot 文本解析等全部调用路径；全角拼写此前与分词管道 NFKC 归一后的半角输入（“京东方A”）永不相等——全名精确匹配落空且会被更短库内名误切出错误实体（“京东”），归一后半角/全角输入产出一致、展示名统一为归一拼写；磁盘缓存中的历史未归一数据（带空格/全角）经合并与加载入口自动归一，无需迁移。
- [新功能] Web Chat 意图识别层新增分词模块：`web_intent_tokenizer` 六步管道（多股票全名实体扫描 → 标点/空白切分 → 代码形提取 → 市场关键词 → 无歧义关键词 → 残存 gap 多策略 DFS 匹配）把用户消息切分为携带语义标签的 Token 序列；配套 `web_intent_types` 数据字典（Token 结构、Market 枚举、21 个语义 tag、clean/extend 双词池与正则机器）。核心原则"宁可不做，不可做错"：Step 1~5 只做精确匹配，Step 6 要求整段 TAG 全覆盖（交叉验证）才产出，未覆盖片段保持空 tag 交下游 LLM 兜底；代码形 token 辨认为 `stock_code`（附 code/name/market 三元组）/ `wrong_{market}_code` / `unknown_{market}_code` 三态，token 层代码拼写统一 canonical 归一（a=6 位裸数字、hk=HK+5 位、us=大写 ticker）。意图枚举与意图识别结果随后续 `web_intent_resolver` PR 引入。新增 183 个分词单元测试。
<!-- 新条目格式：- [类型] 描述（类型取值：新功能/改进/修复/文档/测试/chore）-->
<!-- 每条独立一行追加到本段末尾，无需分类标题，合并时冲突最小 -->
- [新功能] 完善 Futu OpenD 港股数据源接入：系统设置支持 OpenD 地址、端口和港股实时数据源优先级，保留 Longbridge、AkShare、YFinance fallback。
- [测试] 增加 Futu 配置 schema、港股实时路由和 fallback 契约覆盖。

- [新功能] 建立唯一、可生成、可校验、可降级的指数身份注册表：由 `scripts/stock_index_seeds/index_registry.csv` 的 31 项 manifest 确定性合并进 `apps/dsa-web/public/stocks.index.json`，运行时唯一真源为 JSON 中通过校验的 `active=true`/`assetType=index` 行，移除 `stock_list_parser` 的 5 项硬编码白名单；支持 `--index-only` 生成与字节稳定输出。
- [新功能] 补齐显式 SH/SZ/CSI 指数 alias 收敛与 CSI 身份：`sh000300`/`000300.SH`/`sz399300`/`399300.SZ`/`000300.CSI` 均解析到 `sh000300`，`csi930955`/`930955.CSI` 解析到 `csi930955`；未登记 `.CSI` 输入返回 `unsupported`；裸数字恒为 stock 并仅通过 `matched_index` 暴露歧义。
- [新功能] 数据管理器按 SH/SZ/CSI 支持矩阵映射 provider symbol：CSI 仅 AkShare 支持（`csi{code}`），Tencent/TickFlow/Yahoo 返回空 symbol 并记录 `unsupported` provider-run，不触发指数健康熔断。
- [改进] 存储层 `_derive_canonical_id` 统一为 parser 推导（裸码=stock、显式指数=index），并新增幂等分批修复历史裸码错误 canonical 串桶（`000001`/`000016`/`000688`/`930955` 等），显式指数行与正确 stock 行不受影响，registry 为空时修复 no-op。
- [改进] Web loader 完整解压含 index 的共享 payload，但在返回给 autocomplete/popular/group 消费面前过滤 `assetType=index`，股票与 ETF 行为保持不变。
- [测试] 为生成器、loader、parser、provider 路由、存储修复与 Web 门槛补充 TDD 回归锚点。
- [修复] PR #2267 review 收敛 CSI 显式身份：将 `csi` prefix（canonical）与 `.CSI` suffix（显式 alias）在 parser/build/runtime 规范化器中分离，未登记显式 `csiNNNNNN`/`NNNNNN.CSI` 一律返回 `unsupported`（不再落入美股或猜测 SH/SZ），并防止未登记 `csi000300` 被等价成已登记 `000300.CSI` alias；存储 `_derive_canonical_id` 对 unsupported 输入返回 NULL，避免进入持久化 canonical 桶。
- [修复] 在 seed、build entry 与 runtime candidate 三层严格校验 alias 唯一性与整数 popularity：NFKC/casefold 等价 alias 跨条目冲突被拒绝（无静默覆盖），非负整数之外（小数/布尔/负值/字符串）popularity 一律拒绝，整数 `100` 保持有效。
- [修复] 收敛已登记 CSI 显式身份在 resolver、任务去重键与历史候选中的分裂：`csi930955`/`930955.CSI`/`CSI930955` 统一解析为 parser canonical `csi930955`，未登记 `csi930956`/`930956.CSI` 保持既有降级语义；`is_code_like()`、REST/watchlist 输入边界与完整 Pipeline 透传不变。
- [修复] 阻止任意更新的非 bundled 指数候选（含 legacy `static` 子集）在 remote 缺失/损坏时以 active-index 子集覆盖 bundled baseline：所有非 bundled 候选必须为 bundled active-index canonical 集合的合法超集，否则回退 bundled 并记录 WARNING。
- [新功能] 桌面端全局右上角增加更新入口，与设置页共用更新状态；普通浏览器 WebUI 不展示，且不会在挂载时重复触发后台检查。
- [修复] 桌面端右上角更新入口与设置页共用检查中状态，避免一侧检查时另一侧仍可重复触发 GitHub Releases 检查；主进程手动检查路径同步增加 in-flight 防重。
- [新功能] Web 自动补全与搜索放行已登记指数（注册中文名/`sh`/`sz` 前缀/`csi`/`.CSI` 显式形式均可检索与提交），热门候选仍仅股票；`/analyze` API 对显式指数输入构造结构化 `AnalysisTarget`（INDEX 用 `canonical_id` 去重，与同码个股互不折叠，CSI alias 收敛），未登记 CSI 单请求返回明确 4xx、异步批量仅该目标进入响应 `rejected` 列表；指数 target 经任务队列贯穿到 Pipeline `process_single_stock`，`DecisionSignal` 以 `market_override="cn"` 落库并有真实分支测试。
- [修复] `/analyze` 在解析前按 strip 后非空原始 token 数限制 50 上限，rejected/duplicate token 也计入，防止用拒绝或重复 token 绕过批量上限；以唯一 `is_single = len(stock_codes) == 1 and not rejected_entries` 统一驱动 metadata、409 与单任务 202，duplicate+rejected 混合批次不再误返 legacy 409（单 duplicate 仍 409、部分 rejected 仍 202、全 rejected 仍 400）。
- [新功能] 报告 meta 补充可选 `asset_type`（`stock`/`index`），由后端 canonical code 经 `parse_analysis_target` 生成权威类型；指数报告在 Web 报告页与 Chat 自选入口隐藏 stock-only 自选操作，裸同码股票（如 `000016`）保持股票行为，market review 与旧客户端可缺省。
- [修复] Web 批量分析把 accepted/duplicates/rejected 三类计入确认数，含 rejected 的完整 chunk 继续提交下一 chunk 而非误报 incomplete，最终以 warning 展示拒绝数量与首个拒绝原因（中英文文案）。
- [修复] 历史筛选/删除/计数与 stock-bar 对已登记指数按 parser canonical 身份隔离：`sh000016`/`SH000016`/`000016.SH` 等显式形态互相可达（lowercase canonical + uppercase legacy canonical + 显式 alias），但永远不命中同码裸股票，裸码查询也不会命中指数记录；同一指数多条显式形态旧记录在 `/history/stocks` 合并为一行并计数全部形态，无记录删除仍返回 `deleted=0`。SH/SZ/CSI 共用同一 parser 分支，股票 alias、港股与海外市场行为不变。历史列表、历史详情与 stock-bar 对已登记指数（含旧 uppercase/显式 alias 持久化记录，如 `SZ399300`、`000300.CSI`）的 API `stock_code` 一律输出 parser canonical（`sh000300`/`csi930955`）。
- [改进] 任务列表/SSE 事件、历史列表项与 stock-bar 项追加可选 `asset_type`（`stock`/`index`）：任务侧从已提交的 `analysis_target` 透传（不重新猜测），历史与 stock-bar 侧由持久化 `record.code` 经 `parse_analysis_target` 生成；旧客户端与 market review 可缺省，字段可选追加不破坏既有契约。
- [修复] Web 首页与自选工作区改用资产感知身份键：任务/报告/历史的 `assetType` 优先，且被后端保证为 parser canonical 的代码只做**大小写折叠**（`SH000016`→`sh000016`），禁止再用前缀/后缀正则猜 canonical（否则 `000300.CSI` 会被误猜成 `csi000300`、`sz399300` 被误当成独立 canonical，违反注册表唯一判型真源）；仅 watchlist 原始字符串缺少类型时，才用已加载 `stocks.index.json` 的 `assetType=index` 行 canonical/display/显式 alias 精确命中（不先 normalize、不用前缀正则猜测；加载期间禁用批量分析，加载失败或请求超过 10 秒时按既有股票语义 fail-open）；行选中、active task 与完成自动选中按资产类型分桶，`sh000016` 指数行与 `000016` 股票行状态独立，完成后自动选中正确 canonical 指数报告。
- [修复] Chat 消息恢复、发送与报告追问对显式 SH/SZ/CSI 已登记指数统一按注册表 canonical 判型并覆盖默认 LiteLLM 与 Codex：所有 Chat 后端首帧加载 registry，加载期间延迟 URL/历史恢复并禁用发送，settle 后 `sh000016`/`sz399001`/`000016.SH`/`930955.CSI`/`csi930955` 只产出一个 lowercase canonical；后端 `resolve_stock_scope`、工具守卫与 cache key 复用 parser `INDEX` 身份，保持指数与裸同码股票隔离；未登记、空 registry 或加载失败时维持既有股票 fail-open，绝不按前缀猜指数。

## [3.31.0] - 2026-08-23

### 发布亮点

- feat: Agent 工具调用新增按类别和单工具配置的超时契约，并补齐防重试、协作取消、并发预算与热重载一致性。
- feat: 股票名称解析、`canonical_id` 双写和 A 股指数多数据源路由共同完善股票身份与行情降级链路。
- improve: 新闻检索为空时在报告中如实披露证据边界，Anspire 默认覆盖全球区域，公共 SearXNG 实例改为显式启用。
- fix: 定时任务恢复、无报告失败反馈、通知发送和大盘复盘历史/诊断信息进一步收敛，减少静默失败与误导展示。
- security: 桌面端升级 `builder-util-runtime`，修复 CVE-2026-54673 涉及的重定向凭据头信息泄露风险。
- docs: 增加 xAI Grok 的 LiteLLM 配置示例、Grok Bot 集成说明与可复用 Skill。

### 变更明细

- [修复] 大盘复盘历史列表与详情统一展示持久化短摘要；旧记录缺少摘要时从完整 Markdown 生成无内部标记的纯文本节选。
- [修复] 大盘复盘按实际执行的生成后端和模型记录诊断，避免 Codex CLI 或 fallback 被误显示为配置模型。
- [修复] 已配置钉钉 Webhook 时不再误报“未配置通知渠道”；钉钉 Stream 仍仅用于交互，不作为定时静态推送渠道。
- [修复] WebUI/API/Desktop 以 `--serve-only` 重启后会恢复已启用的定时任务，同时保持启动时不立即执行分析；通知路由示例补充钉钉 Webhook 渠道。
- [改进] AIHubMix 注册与引流链接统一使用 inferera.com，改善中国大陆网络直连体验。
- [新功能] 回测指标新增风险调整收益：夏普比率、年化夏普、最大回撤、卡尔玛比率、盈亏比、平均盈亏、年化收益率与累积收益率，并在前端 PerformanceCard 展示。
- [改进] BacktestSummary 表新增 9 个风险指标列，附带 SQLite ALTER TABLE 自动迁移。
- [新功能] 新增三层仓位管理服务 position_sizer.py：基础仓位（风险敞口）× 账户净值动态调整 × 机会分类风险映射，支持全局总仓位上限与配置化注入。
- [新功能] 新增策略自动停止服务 strategy_autostop_service.py：回撤超阈值或连续跑输基准时暂停策略并发送告警，状态持久化到 strategy_autostop_state 表，支持手动暂停/恢复与自动恢复两种模式，active→paused 状态变化时去重通知。
- [新功能] 新增策略自动停止 API（/api/v1/strategy-autostop）：含评估、状态列表、单个状态查询、手动暂停、手动恢复 5 个端点。
- [改进] config.py 与 .env.example 同步 position_sizer 与 strategy_autostop 相关配置项。
- [chore] .gitignore 补充 apps/dsa-desktop/dist-v*/ 与 old-installers/ 忽略规则，避免历史打包产物入库。
- [新功能] 新增独立量化研究子项目 quant_research/（P0 骨架）：配置层（Hydra + Pydantic）、数据层（Tushare/Baostock/AKShare 多源 fallback + Parquet 缓存 + 退市股 universe 还原）、下载脚本 download_data.py 与单元测试，与主项目解耦。
- [chore] .gitignore 为 quant_research 子项目加例外：保留 data/ 目录结构入库，仅忽略 cache/ 与 raw/ 大文件缓存。
- [改进] quant_research 转债 PIT 覆盖率 39.71%→100%：新增 scripts/backfill_cb_from_akshare.py（AKShare 退市券补采，41 只 iFinD 缺失券全部入库），PIT 重组为 59,609 行/68 只/0 脏行，双低回测幸存者偏差消除。
- [新功能] quant_research 新增 scripts/build_feeds_snapshot.py：ETF 冻结快照构建工具（强制源选择、基线 diff、收益率断点扫描校验）；universe 由 13 只扩展至 17 只（中证2000/红利低波/黄金/货币停靠）。
- [修复] quant_research 规避 tushare ETF 日线不处理份额分拆的数据缺陷（分拆日假跳变 ±50%~300%），快照构建统一走 AKShare 东财口径。
- [修复] quant_research DataLoader ETF 数据链改为 akshare 优先，并清除被 tushare 假断点污染的 ETF hfq 行情缓存。
- [改进] quant_research PIT schema 扩展至 8 列（新增 maturity_date/issue_size 静态字段，100% 覆盖）；转债 meta 的 list_date 修正为真实上市时间，backfill 脚本新增 --enrich-only 模式。
- [改进] quant_research 固化月频基线配置 etf_mwu_cb_monthly.yaml；完整 universe（68 只）复核回测显示月频基线 -3.45%（幸存者偏差修复后），修正旧 +0.18% 的失真结论。
- [新功能] quant_research 转债双低专家 v2 生命周期过滤（转股价值上限/临期排除/价格硬顶，默认关闭）；universe 扩至 854 只全量发行券（PIT 624,637 行/849 只/每日中位 362 只候选）。
- [新功能] quant_research 新增候选并集预计算 scripts/precompute_cb_union.py 与 run_backtest --cb-symbols-file，全量池回测 feed 由 849 只压缩至 276 只。
- [改进] quant_research 全量池+v2 过滤月频基线 -1.44%（68 只池 -3.45% → 净改善 2pp）；实证"过滤规则必须在足够大的池上运作"（68 只池上 v2 掏空候选致 -29.21%）。
- [新功能] quant_research Walk-Forward 支持 etf_mwu_cb 策略（冻结三输入 + 三 SHA、网格键自动路由专家、测试指标按测试窗裁剪）；新增 CB 日线冻结快照脚本 build_cb_feeds_snapshot.py 与候选并集全参数化（网格超集原则）。
- [chore] .gitignore 补 quant_research/data/pit/raw/ 忽略规则（原规则漏覆盖 914 个原始缓存目录）。
- [测试] quant_research MWU+转债 8 折 Walk-Forward：4 组合 OOS 全负（-1.65%~-13.2%），训练/测试一致性仅 2-3/8，按预注册纪律不接入实盘；fold 8 巨亏根因为池萎缩集中风险（已诊断，候选缓解留待下轮）。
- [新功能] quant_research 转债双低专家新增 min_candidates 池规模下限（候选不足时专家让位现金；过滤链抽取为单一来源 _filter_double_low_pool helper）。全局验证 4×8 折：OOS 全部改善、最大回撤 21.15%→9.89%、正常期干扰 |Δ|<1.8pp，规则采纳为新基线（阈值结构值 top_n×3，未网格扫）。
- [文档] quant_research 最终战略方案定稿：全品类广域调研后确立三层小资金多策略体系（第 1 层事件套利监控+转债打新提醒 / 第 2 层被动底仓 / 第 3 层 WF 验证通过的进攻策略），数据源经实测验证（全市场公告关键词过滤命中真实要约收购案例）。详见 HANDOFF.md 第 4 节与架构研究文档 6.2.6 节。
- [新功能] 新增市场监控后台任务（schedule 模式）：事件套利监控（扫描全市场公告中的要约收购/现金选择权/私有化/主动退市事件，附巴菲特四问核查表）与转债打新日历（申购/中签缴款/上市首日三段式提醒）。配置项 EVENT_ARBITRAGE_MONITOR_ENABLED / BOND_NEW_ISSUE_MONITOR_ENABLED / MARKET_MONITOR_INTERVAL_MINUTES，含持久化去重与网络失败兜底，17 项单元测试覆盖。
- [改进] 转债打新日历新增 tushare 备源（cb_issue 申购日期 + cb_basic 上市日期/简称），AKShare 主源失败时自动降级；实测 1135 条发行记录与主源近期券申购/上市日期全部一致（YYYYMMDD/YYYY-MM-DD 双格式由 _parse_date 统一兼容）。
- [改进] 事件套利监控关键词新增"吸收合并"（私有化/合并退市标准措辞），同时排除"吸收合并全资子公司"类母公司内部重组噪声，降低误报。
- [新功能] quant_research P2 回测层：封装 Backtrader 引擎（BacktestEngine + BacktestResult），实现 A 股佣金/印花税/过户费/最低5元、T+1 限制、涨跌停过滤（主板10%/创业板科创板20%/北交所30%），内置 SMA 双均线示例策略与 run_backtest.py 脚本。
- [修复] quant_research 回测佣金计算：CommInfoBase 缺少 percabs=True 导致 backtrader 将 commission 从绝对小数再乘 0.01，费率缩小 100 倍；同步修复 TradeAnalyzer 盈亏比提取（pnl.total 而非 pnl.net.total）。
- [测试] quant_research 新增回测引擎测试 test_backtest.py（21 项）：覆盖佣金计算、T+1 限制、涨跌停过滤、涨跌停幅度判定、引擎完整流程与边界场景。
- [chore] 仓库目录重构：主项目内容（api/apps/bot/data_provider/docker/docs/scripts/src/strategies/templates/tests/main.py/server.py 等）移入 daily_stock_analysis/ 子目录，与 quant_research/ 并列；仓库根保留 .github/.claude/AGENTS.md/CLAUDE.md/LICENSE/.gitignore 等治理文件。
- [改进] 同步更新 CI workflows（6 个文件加 working-directory: daily_stock_analysis 或路径前缀）、AGENTS.md 路径引用、.gitignore 锚定路径、check_ai_assets.py/ci_test_shard.py/ci_gate.sh 脚本的 ROOT 解析与 .github/ 路径引用。
- [改进] 目录重构路径修复（第二轮）：修复 ai_review.py/build_release_notes.py/generate_notification_actions_env_table.py 脚本路径；.env.example 移入 daily_stock_analysis/；更新 pr-review.yml isReviewable 逻辑、copilot-instructions.md、instructions/*.md applyTo glob、PULL_REQUEST_TEMPLATE.md 路径引用；修复 README.md 和 docs/ 下 8 个文档的快速开始命令链与失效链接；修复 8 个测试文件的 .github/ 路径解析与 CI 契约断言。
- [修复] 单股推送模式在未配置通知渠道时仍会落盘本地个股报告；CLI 启动分析若因空股票列表、个股结果全失败或本地报告保存失败而未生成报告，会显式返回失败并记录原因。
- [修复] 合并推送模式下即使个股汇总报告落盘失败，仍会先发送已有的合并通知；仅启用大盘复盘但最终未生成任何复盘内容时，分析任务会显式返回失败。
- [修复] 修复 DatabaseManager.delete_analysis_history_records 定义写事务后未实际执行的问题：删除历史记录功能失效并使删除接口返回 500，同时影响数据清理统计与观点样本孤儿数据清理。
- [chore] 修复 CI 后端依赖清单 .github/requirements-ci.txt 在目录重构后的相对路径引用（../requirements.txt → ../daily_stock_analysis/requirements.txt），backend-tests 依赖安装不再失败。
- [修复] 修复 Web 设置页 API 测试面板在渲染期间调用 performance.now() 触发 react-hooks/purity lint 错误导致 web-gate 阻断的问题，总耗时改为已完成测试耗时求和。
- [测试] test_pipeline_single_stock_notify 断言的报告文件名由硬编码日期改为动态当天日期，消除跨日运行失败。
- [修复] history_service.py 在 TYPE_CHECKING 块中补充 RunFlowSnapshot 导入，修复 flake8 F821 未定义名称导致 backend-gate 阻断的问题。
- [新功能] quant_research P1 ETF 动量轮动策略（ETFMomentum）：双动量（绝对+相对）+ 年线过滤 + 流动性过滤 + 周度调仓 + 100 份整手下单，策略参数与 universe 独立配置（config/strategy/etf_momentum.yaml），download_data.py / run_backtest.py 支持 --strategy-config。
- [改进] BacktestEngine 支持多标的日期对齐（晚上市 ETF 早期 NaN 填充，由策略层过滤）与 commission_overrides 费率覆盖；ETF 回测免印花税与过户费。
- [修复] AKShare ETF 数据新增新浪源兜底（fund_etf_hist_sina）：东财源在部分网络环境 TLS 失败时自动降级，并检测 ETF 份额折算跳变（拆分/合并，如 512480 单日 -50%）做前复权调整，消除动量/均线计算的致命失真。
- [修复] Parquet 缓存 get_bars 增加区间覆盖校验（容差 10 天）：缓存起点晚于请求起点或终点早于请求终点时视为 miss 触发重新下载，消除"请求 2013、静默返回 2015 起切片"的截断问题。
- [改进] run_backtest.py etf_momentum 数据加载起点自动前移预热期（最长窗口 ×1.7 日历日），回测起点不再因均线窗口数据不足而空转。
- [测试] 新增 ETF 份额折算调整测试（5 项）与缓存覆盖校验测试（2 项），quant_research 测试全量 83 项通过；12 只 ETF 11.5 年真实数据端到端回测验证。
- [新功能] quant_research P2 策略增强：ETFMomentum 支持多窗口动量、波动率调整排序、止损带与国债 ETF 防御资产轮动（含债券 ETF 10 张申报单位、买入手数 2% 现金缓冲）。
- [新功能] 新增参数网格扫描脚本 run_grid.py：笛卡尔积组合 + 训练/测试分段（--split-date）+ 数据快照冻结（--snapshot）+ 组合预算上限防过拟合。
- [修复] 回测引擎多标的对齐时对标的存续期内缺失交易日（数据洞）前向填充：此前 NaN 收盘价使持仓按 0 估值，产生单日 -95% 级伪回撤并全面扭曲参数扫描结论（含回归测试）。
- [修复] run_grid.py 无 --split-date 时 full 段未按起止日期切片，训练段扫描实际包含测试期数据（未来函数泄漏）。
- [测试] 同步 test_config 对 universe 13 只（含 511010 防御资产）的断言；quant_research 测试全量 89 项通过。
- [文档] 架构文档新增 6.2.2 P2 参数优化验证记录：OFAT/组合扫描/一次性样本外验证均按纪律执行，调优参数在 2022-2026 测试段失效（年化 -15%），不予采纳，维持 P1 默认参数。
- [新功能] quant_research P3 多策略融合（MWU，Multiplicative Weights Update）：三类专家（动量 / 均值回归 RSI2+MA200 / 国债防御）+ 乘性权重更新 + Fixed Share 回拉防权重锁死，策略配置 config/strategy/etf_mwu.yaml。
- [新功能] quant_research P4 执行模块：AbstractBroker 统一券商抽象 + PaperBroker 模拟账户（T+1/手续费/滑点）+ TDXJKBroker 通达信交易 DLL（TJyaid.dll，9 个导出函数 ctypes 绑定）；离散整数手分配 sizer（债券 ETF 10 张/手，买入现金约束等比缩减）；执行引擎 Executor（先卖后买/5% 容忍/交易时段风控/拆单预留）；实盘 MWU 信号层 LiveMWU 复用回测专家。
- [新功能] 新增实盘运行入口 scripts/run_live.py：paper 模拟（默认，全链路演练）/ tdxjk 实盘两种模式，单次或定时轮询调仓。
- [修复] quant_research 执行层两处缺陷：同 bar 多买单按差额升序提交（先提交大额单会挤占现金导致连环 Margin 拒单，实测拒单率 ~1/3）；离散分配器卖出回笼必须遍历 current（被清仓的非目标标的也要计回笼，否则误判现金不足把新目标缩成 0）。
- [测试] quant_research 新增执行模块测试 test_trade.py（17 项）与 test_mwu.py（18 项）：PaperBroker 撮合/费用、整数手分配、交易时段风控、先卖后买、LiveMWU 权重随胜负更新；全量 124 项通过。
- [文档] 架构文档新增 6.2.3 P3/P4 验证记录：MWU 融合方法论（知乎执行模块文章 + 评论区修正）、执行模块架构、tdxjk 通达信接口调研结论、Paper 全链路实测（MWU 选出 3 只动量 + 国债防御，4 笔委托成交）。
- [新功能] quant_research P5 可转债双低轮动策略：双低评分纯函数（价格+转股溢价率×100，含评级/溢价率上限/价格中位数/次新债过滤）、ConvertibleDoubleLow 回测策略（快照注入 + top_n 等权轮动 + 10 张/手申报单位 + 月频调仓）、可转债列表/日线数据通道（AKShare 当日快照 + Tushare cb_daily 日线）。
- [修复] run_backtest.py 可转债双低分支把 yaml 中策略类不认识的参数（candidate_pool/exclude_force_redeem 等选债过滤项）直接传给 Backtrader 导致 TypeError；现按策略 params 白名单过滤后再传入。
- [测试] quant_research 全量 137 项通过；可转债双低 2026-01~08 真实数据回测跑通（5 只持仓整 8 个月未轮出，0 笔平仓，-3.97%/回撤 7.72%），验证数据通道与策略执行链路正常。
- [新功能] quant_research 新增 `etf_mwu_cb` 四专家组合回测入口，运行期合并 ETF 与可转债日线并注入双低快照，支持动量/均值回归/可转债双低/国债防御专家融合。
- [修复] ETFMWU 按标的类型区分申报单位：可转债 10 张/手、国债 ETF 10 张/手、普通 ETF 100 份/手，避免混合组合把可转债按 ETF 手数下单。
- [测试] `etf_mwu_cb` 真实回测（2026-01~08）跑通：最终资金 9,373.01 元、总收益 -6.27%、最大回撤 15.27%、0 笔已平仓 round-trip；quant_research 全量 145 项通过。TradeAnalyzer 缺失节点的 KeyError 已修复，订单数与换手统计仍需独立订单级分析器。
- [修复] BacktestEngine 对 TradeAnalyzer 缺失 `closed/won/lost` 节点做安全读取，持仓到期末的回测不再触发交易统计提取异常。
- [新功能] BacktestEngine 新增订单级分析器，统计已成交订单、买卖成交额、手续费、拒单/保证金不足/撤单和区间换手率，并在回测摘要中展示。
- [新功能] 新增严格 PIT 可转债历史快照契约与 `PITConvertibleDoubleLowExpert`，`--pit-snapshots` 仅接受含 `as_of/symbol/price/premium_rate/rating/list_date` 的 csv/parquet/pkl 文件，缺少 PIT 数据时不回退到当日快照。
- [测试] `etf_mwu_cb` 订单级复核得到 105 笔成交订单、78,282.17 元成交额和 7.87x 区间换手率；仓库当前没有完整 PIT 快照文件，长期 PIT 训练/测试回测暂不输出收益结论。
- [新功能] quant_research 新增 iFinD 可转债 PIT 采集链路：`IFinDClient`（HTTP 直连 bond MCP，token 从 `IFIND_AUTH_TOKEN` 环境变量读取）+ `build_pit_snapshot.py`（按单券×单年分批，截断后下载全量 CSV；历史评级/上市日期按表头定位解析并前向映射；断点续跑、空 meta 不缓存）。
- [新功能] 新增 `validate_pit_snapshot()`：硬性校验字段/空表/`as_of` 可解析/无未来数据泄漏，软性统计每日期标的数量、评级覆盖、未来上市行等，输出 coverage 报告。
- [测试] 生成真实 PIT 快照 `data/pit/convertible_pit.parquet`（2021-01~2026-08，10,675 行、1,356 交易日、8 只转债、评级覆盖 100%、无未来数据）；`etf_mwu_cb` 真实 PIT 长期回测：测试段 2022-01~2026-08 总收益 -0.62%、最大回撤 26.38%、35 笔成交、换手 3.40x；长窗口 2021-06~2026-08 总收益 -7.09%、最大回撤 31.76%、115 笔成交、换手 9.04x。universe 偏小且有幸存者偏差，不构成盈利结论。
- [测试] quant_research 全量 164 项通过（新增 iFinD 解析 / PIT 校验 15 项，覆盖 CSV/markdown 解析、评级列序不固定、未来泄漏拒绝）。
- [新功能] build_pit_snapshot.py 支持 `--assemble-only`（仅从 raw 缓存重建 parquet，不发网络）；年份切块按上市日期裁剪；`parse_daily_csv` 对列宽不一致的坏 CSV 跳过坏行、缺列返回空表，采集循环对单只 try/except 隔离（已退市券不再导致整批崩溃）。
- [测试] 扩容真实 PIT 池：universe 从本地 8 只扩到 2019-2021 上市现代券 27 只（日均候选 14.22 只、26,172 行、2018-2026 窗口、评级覆盖 100%）；实证 2007-2013 老券 iFinD 无转股溢价率、仅现代券可用；`etf_mwu_cb` 真实 PIT 回测：周频长窗 2020-2026 总收益 -38.52%/回撤 55.86%/换手 22.16x，**月频**长窗 +0.18%/回撤 25.89%/换手 12.13x、测试段 2022-2026 -0.67%/回撤 17.59%/换手 4.75x——调仓频率是 1 万本金下决定性成本变量。
- [测试] quant_research 全量 165 项通过（新增坏行回归等，覆盖 `on_bad_lines` 与缺列空表行为）。
- [改进] 可转债 PIT 覆盖率报告增加原始采集缺失分类和每只有效数据的首末观测日期，避免将数据缺口误判为退市或到期。
- [新功能] 新增 ETF 动量滚动 Walk-Forward 验证入口：每折只用训练窗选参并锁定后运行测试窗，输出冻结快照 SHA-256 与逐折样本外指标。
- [测试] quant_research 全量 170 项通过，覆盖 PIT 原始采集审计和滚动 Walk-Forward 参数锁定。
- [文档] 2026-08-28 广域调研（知乎 API 12 组 + 论文 + GitHub + 社区实盘）：确认 MWU regret 界为相对保证、2025-2026 转债存量坍缩至 5578 亿/双低中位数 >170 高估（fold 8 失败为周期尾段 regime 现象）、PBO/CSCV/DSR 可从现有 WF 数据近零成本升级；产出改进计划 P0-P3（.scratch/quant-improvement-plan-20260828.md）。
- [文档] 2026-08-29 架构调研与彻底重构方案：六框架深读（qlib/rqalpha/vnpy/vectorbt/LEAN/Nautilus）+ 平台 API 与 xtquant 实盘通道；定稿六层蓝图与 R1-R5 渐进迁移路径（.scratch/quant-refactor-plan-20260829.md）。
- [新功能] quant_research 新增 core 包：MarketView/BarSeries 数据视图协议（适配方向反转，协议真源不再模仿 backtrader line）与 MWUCore 融合核（回测 ETFMWU 与实盘 LiveMWU 共用唯一权重更新实现）；合成数据等价性对拍逐位一致。
- [新功能] quant_research 新增 RuleBook 交易规则表（core/rules.py）：品种 × 日期 → 费率/涨跌停/T+1 查表，含印花税 2023-08-28 减半、创业板 2020-08-24 注册制 10%→20%、创业板/科创板 ETF ±20%、转债 2022-08-01 起 ±20% 等历史口径。
- [改进] TPlus1Broker 升级为执行路径强制闸：涨停不可买/跌停不可卖/T+1 品种当日买入不可卖出在 broker 提交路径拒单（此前为被动组件且无策略调用，规则实际未生效）；买入成交日期由 broker 自动记录。
- [改进] MWU loss 映射修正为理论一致的线性映射（ρ=clip(r/scale,-1,1)，ℓ=(1-ρ)/2），空选专家按现金收益 r=0（ℓ=0.5）参与更新，消除"盈利冻结权重/空选豁免"的语义漏洞（P0-1）；MWU+CB 路线 t5p20 8 折 OOS 由 -0.89% 变为 -0.50%，定性结论不变（不接实盘）；ETF 动量路线不经过 MWU 层、逐折无影响。
- [修复] run_live.py `_load_price_window` 返回 dict 与 LiveMWU.update 的 tuple 解包契约不匹配（paper 模式必崩），统一为 {symbol: (closes, amounts)}。
- [改进] 过户费默认值修正为 2022-07 降费后口径 0.001%（原 0.002%）；止损测试场景改用物理可行的 -9.5%×2 连续暴跌（原 -20% 单日超出主板跌停，在强制闸下不成立）。
- [测试] quant_research 全量 218 项通过（新增 MWUCore 算术/RuleBook 查表等 27 项，支撑后续 R3-R5 重构与 P1 策略实验）。
- [新功能] quant_research 重构 R3-R5 完成：Runner 编排层（参数表/网格/warmup/切片/锁参准则单一来源，WF 输出逐字节一致）、实验注册层（run_id + index.jsonl，试验数 N 机器可追溯供 DSR 校正）、Panel 截面矩阵与因子层（命名注册因子 + RankIC/IC 评估）、两段式转债回测（PIT 全量池矩阵选债 → 仅被选券 feed 执行模拟，废除候选并集预计算）。
- [修复] 两段式回测暴露共享执行逻辑隐性 bug：目标外 1 手持仓因"超额×0.98 取整"永远无法卖出（小资金每仓恰好 1 手 → 永不换仓 → 现金耗尽），修正为目标外整仓卖出（与 ETFMomentum 的 close() 全平语义对齐）；PIT 合成 feed 对退市券价格前向填充至区间末端（否则 NaN 估值防御把持仓计为 0、净值塌方）。
- [测试] 两段式新基线（转债双低月频 v2 过滤，2020-2026，1 万本金，收盘价近似口径）：+15.28%/6.6 年（年化 +1.85%）、回撤 25.30%、成交 190 笔、换手 52.12x——新管线不可与旧 MWU 组合基线逐位对比，作为独立基线记录。
- [测试] 因子 IC 报告（849 只全量池 2019-2026）：双低因子 RankIC -0.05~-0.06、|t| 12.8-16.6（远超 HLZ t>3 门槛）且周期越长越强——横截面预测力统计显著，为"WFO 负结果源于成本/regime 吞噬而非信号缺失"提供证据；单独溢价率因子不显著（RankIC≈0）。
- [测试] quant_research 全量 237 项通过（新增 Panel/因子 IC/两段式 14 项）。
- [新功能] quant_research P0-2 过拟合审计工具：CSCV/PBO、Deflated Sharpe、HLZ t 门槛（无 scipy 依赖）；预注册修订有记录——固定矩阵互补恒等式诅咒实测推翻两次预期，PBO 降级为诊断参考，主门槛为 DSR<0.5 + HLZ |t|>3；run_overfit_audit.py 宽矩阵审计入口（诚实试验数 N 显式输入）。
- [测试] ETF 动量路线审计（18 配置×3387 日，N=44）：DSR 0.6447 通过主门槛（非纯噪声），但 HLZ 日频 t 全部 18 配置不显著（最高 1.06≪3）——无统计显著日频预测力，叠加 WF OOS 全负维持不实盘。CB 两段式路线审计（6 配置，N=10）：DSR 0.7363 通过，HLZ 同样全不显著（最高 1.78）。
- [测试] P1-1 温度计门控预注册验证不采纳：8 折 WF 门控版 OOS -13.66% vs 基线 +1.94%（Δ-15.6pp）——2023-2025 双低中位数几乎全程处于 140-171 中间带（三年砍半仓位砍掉正收益），2026 全程清仓但 fold 8 仅改善 0.4pp（亏损源于 ETF 腿与存量持仓）；教训：静态绝对阈值施加在漂移市场统计量上 regime 脆弱，相对阈值留待未来独立预注册。
- [测试] quant_research 全量 250 项通过（新增过拟合审计 10 项、温度计门控 3 项）。
- [改进] 事件套利监控加厚（P2-1）：公告标题提取要约价并获取现价计算价差，价差 ≤0 自动降级为"投机盘，非套利"标注（假套利排除）；推送新增事件检查清单（前置生效条件/审核中止立案/部分要约比例/时间成本）与格雷厄姆年化公式骨架；抢权配售类公告排除出套利信号。
- [新功能] 转债打新日历新增配债登记阶段（P2-2）：申购日前一交易日提醒持有人可优先配债，显式标注抢权正股敞口风险（社区教训：龙建股份抢权正股 -9%）；原三段式语义与消费方保持兼容。
- [新功能] 新增 ETF 溢价率买点监控（P2-3）：底仓（默认 511380 转债 ETF）溢价率超过阈值（默认 1.5%）时提醒暂缓买入，帮助执行低溢价分批建仓纪律；新增配置 ETF_PREMIUM_MONITOR_ENABLED / ETF_PREMIUM_SYMBOL / ETF_PREMIUM_MAX_PCT（默认关闭，已同步 .env.example）。
- [测试] 主项目监控测试 38 → 44 项（新增要约价提取/价差分类/配售噪声/配债登记/溢价监控 14 项）；全量离线套件 5843 通过（78 失败为既有的跨模块测试隔离污染——基线对照运行同样 57 失败且集合混沌不重合，涉改模块单文件与邻接运行均全过，非本次改动引入）。
- [修复] 测试环境根治收尾：conftest 双层环境隔离重构（session 级干净基线 undo collection 阶段写入 + 逐测试恢复"本测试开始前"状态并保留 setUpClass 设置、回填 PYTEST_CURRENT_TEST）；进程级默认 ENV_FILE（极简 .env）随基线捕获——任何测试 teardown pop 掉它之后由快照恢复自动带回，后台线程（AlertWorker/task_queue worker）任意时刻 get_config() → setup_env() 永远读干净文件而非真实 .env（跨线程污染终级根治，泄漏审计 fixture 留作长期哨兵）；ConfigManager .env 原子替换在 Windows 共享冲突（WinError 5/32）下重试 8×0.2s 后回退 in-place 重写。
- [测试] 全量离线套件失败数 57-81（混沌）→ 稳定 ≤3：跨测试环境污染多层全部根治（env 注入/collection 写入/bootstrap 标志/teardown pop/后台线程/WinError 5 竞态），残余为 intelligence fail_open 单个负载敏感测试（隔离必过，全量长负载下偶发 saved_count=0，feedparser 全局状态考古留待专项）。
- [修复] 修复六类测试环境/Windows 平台 bug（全量离线失败 57-81 → 24）：①conftest 新增 autouse 的 os.environ 快照/恢复 + Config bootstrap 捕获标志重置（根因：ENV_FILE 未设时真实 .env 被 load_dotenv 进进程环境且只增不减，跨测试污染 LLM 配置类测试）；②serve/Web 模式 runtime scheduler 此前未注册事件套利/转债打新/ETF 溢价三个监控（仅 CLI schedule 注册），已按 agent_event_monitor 同模式接入；③run_live.py 重放日期硬编码 2026-08-08 改为从快照数据推导；④codex 传输/工具进程测试在 native Windows 上按产品平台护栏跳过（POSIX 进程组语义，31+12 项）；⑤local CLI 后端三个真生产 bug——子进程 stdio 强制 UTF-8（Windows locale GBK 导致中文 JSON 乱码）、终止时 taskkill /F /T 树杀（原只杀直接子进程，孙进程泄漏持锁临时目录）、诊断预览 CRLF 归一化后再截断；⑥macOS 签名审计测试与 provider_cache 的环境/超时假设修正。

- [修复] 选股结果持久化恢复：选股页新增历史记录区块，任务完成后保留 run_id，刷新页面可从历史 API 恢复上次选股结果（此前刷新后结果丢失）。
- [修复] Web/API runtime scheduler 使用跨平台独立进程执行分析，并在默认 45 分钟硬超时或服务停止后清理进程树；停止返回后不再派发新的自动任务，避免一次卡死阻断后续调度。
- [修复] SearXNG 公共实例发现的默认值由启用改为关闭：公共实例普遍存在限流、下线或不返回 JSON 的情况，默认开启会让未配置搜索 key 的用户每次分析多耗 30~60 秒且新闻面最终为空。运行时默认值、配置模板、中英文档与工作流诊断同步调整；显式设为 true 的用户行为不变。
- [改进] 新闻检索未执行或零命中时，报告中如实标注结论未纳入新闻面证据：零命中与「未配置搜索渠道」使用各自独立的文案，覆盖日报 / dashboard / brief / 个股 / 企业微信与模板渲染的详细与摘要分支、历史报告与分享导出、报告详情 API 与 Web 报告详情页，并按 `zh` / `en` / `ko` 分别本地化。此前该情况下消息面章节直接消失，读者无从区分「确实没有新闻」与「检索静默失败」。披露以本次分析实际收到的消息面证据为准，涵盖实时检索、社交情绪与本地已落库的资讯池三路来源；搜索命中数仅用于在确无证据时说明原因（未配置渠道 / 检索零命中），避免把已用到本地或社交证据的分析误报成「未纳入新闻面证据」。Agent 模式的命中数取自 Agent 实际消费的搜索工具结果，而非分析结束后为持久化情报而补打的查询。

- [新功能] Agent 工具调用支持按类别（data/search/analysis/action/market）配置默认超时，并允许单工具声明 `timeout_seconds`；有效超时按 first-wins 优先级解析（显式 per-run `tool_call_timeout_seconds` > 单工具显式 `timeout_seconds` > 类别默认 > 无限制），剩余 wall-clock 预算仅作不可突破的外层 cap，超时后返回结构化 `{"timeout": true}` 错误（标记 `retriable: false` 并写入 `non_retriable_tool_results` 防重试重复执行）供 Agent 继续执行而非中断循环（fixes #1890）。
- [修复] Agent 工具注册表（`src/agent/factory.get_tool_registry`）由模块级缓存改为按「类别超时映射的值」比对失效，规避 CPython 回收对象后地址复用（`id(config)` 相同）导致配置 reload 后的 `Config` 被误判为未变、沿用过期超时的真 bug；新增 `_coerce_config_timeout` 类型白名单，使调用方传入 `MagicMock` / 缺属性 stub / 脏字符串（如 `float(MagicMock())` 静默得到 1.0）时降级为「无类别限制」而非崩溃或强加 1 秒超时；`build_agent_executor(config)` / `build_agent_chat_executor(config)` 现已把调用方 `config` 透传给 `get_tool_registry(config)`（不再无参调用冻结首构 registry）；`main._reload_runtime_config` 与 `SystemConfigService._reload_runtime_singletons`（及 `update()`→`reload_now` 路径）在配置热重载时调用 `reset_tool_registry()` 强制重建；回归测试补充「传入新 config 后 registry 重建」「reload 后新超时应生效」及「builder 透传 config」三类场景（#1890 的 review follow-up，闭环 OR-COM-dd1e8fa7 / OR-COM-bff42110）
- [修复] Agent 工具超时 review 闭环（fixes #1890 的 4 个 blocker）：超时解析由 min 契约改为 first-wins（显式 per-run `tool_call_timeout_seconds` > 单工具 `ToolDefinition.timeout_seconds` > 类别默认 > 无限制，剩余 wall-clock 预算只作不可突破的外层 cap；research 路径不再传 `tool_call_timeout_seconds` 以免覆盖类别限制）；超时结果标记 `retriable: false` 并写入 `non_retriable_tool_results` 阻断 LLM 同调用重试重入，且超时触发时为仍在后台运行的 handler 武装协作取消信号（`is_tool_cancellation_requested()` 与既有 `check_tool_execution()` 检查点均响应，handler 从不轮询则行为不变），作为 review 要求的「handler 内协作取消」缓解，规避 Python 线程无法 force-stop 导致的重复执行与副作用；`_coerce_config_timeout` 对 `inf`/`nan`/负数降级为「无限制」，根绝 `future.result(timeout=inf)` 触发 `OverflowError`；`get_tool_registry` / `reset_tool_registry` 加 `threading.Lock` 双检锁，且重建后返回本次构建的局部 registry（而非全局缓存），消除并发重建竞态与跨调用超时串扰；`@tool` 装饰器将 `ToolPolicy.timeout_seconds` 折叠进 `ToolDefinition` 单一来源；统一单/并行工具超时包装（单一 executor + deadline 驱动的 wait loop，消除并行路径嵌套 executor 与线程翻倍，duration 精确到各工具自身超时值），并新增快慢工具混合并行回归；同步 `docs/full-guide_EN.md` 的超时环境变量文档；测试覆盖 first-wins、non-retriable、协作取消接线、finite 校验、缓存线程安全与快慢混合并行。
- [修复] 按最新 review 复核收敛 3 处正确性问题（OR-COM-7f3d3f5b / 3d6b61f8 / a1e8b0c2）：`BaseAgent._filtered_registry()` 携带源 registry 的类别超时映射（工具子集仍生效类别上限，不再绕过 #1890 类别超时）；并行批次 >5 时排队调用的 per-tool 超时自 worker 实际开始起算（不再提交即烧预算导致对未启动调用的假超时）；`get_tool_registry()` 缓存命中快路径在锁内读取一致对（消除与 `reset_tool_registry()` 竞态返回 `None` 或错配 registry）。新增对应回归测试。
- [新功能] 股票名称解析引擎重构增强：新增 `resolver_name_to_code_list()` 公开 API，返回按市场排序（A 股→港股→美股）的 `Stock` 候选列表（最多 5 个），新增 `US_stock_code_match()` 匹配美股 ticker（1~5 位字母且仅限本地库已存在代码，避免 hello/open 等英文词误判为股票）；AkShare 全量 A 股数据经幂等 `extend_AkShare()` 合并进全局 `stockDB`（30 分钟缓存 + 失败 5 分钟退避 + Future 单飞：TTL 过期 stale-while-revalidate 零等待、冷启动等待上界由拉取超时推导（拉取经子进程封顶 25s）、worker 先清账唤醒等待者再做日志/落盘（finally 兜底 BaseException）、成功拉取落盘 `data/cache` 跨重启复用，非中文输入跳过网络扩展），匹配策略升级为「精确→子串（≥2 汉字）→拼音子串（≥5 字母）→difflib 模糊（0.8，单字误写 0.7 兜底）」；`resolve_name_to_code()` 保持既有本地优先语义（本地精确命中零网络，调用方离线低延迟契约不变），跨市场候选能力由 `resolver_name_to_code_list()` 独立提供；解析全链路线程安全（`stockDB` 读写加锁、名称/拼音索引随库变更自动失效），新增 40 个单元测试覆盖精确/跨市场排序/子串/拼音/模糊/幂等扩展/失败退避/多候选场景。
- [改进] `StockDaily` 表新增可空 `canonical_id` 列并支持双写（Expand-Contract PR2，issue #2207）：自愈式迁移幂等加列 + 普通索引 `ix_stock_daily_canonical_id`，存量行与 `save_daily_data` 未显式传参时均经 index-aware 推导（裸指数码命中注册表时统一到指数 `canonical_id`，避免同一指数按输入形态分裂到不同桶——例如裸 `000300` 与显式 `sh000300` 现在都收敛到 `sh000300`，而非裸码被推导为 `sz000300`），推导失败写 NULL 降级；读路径仍用 `code` 列，`(code, date)` 唯一约束保留不变。显式登记契约漂移：PRD Glossary/FR-1/DD-3 与架构 AD-1/AD-7 中 canonical_id 的点分格式描述（`000016.SH`）已被 Phase 1 已合入代码的前缀格式（`sh000016`）取代，本变更遵循代码，PRD/架构文档的同步修正留待后续 PR 统一收敛。
- [新功能] 当前注册表已识别的 5 个沪深 A 股指数以显式市场输入按 canonical 身份路由：名称优先使用注册表并以 Tencent、AkShare、TickFlow 兜底，日线固定使用 Tencent、AkShare、TickFlow、yfinance 多源降级链，不读取普通 A 股日 K 的 `*_PRIORITY` 配置；裸代码仍按股票处理，并隔离同码股票名称缓存。
- [修复] Anspire 搜索默认切换为全球区域模式（`region_mode=2`），使海外股票新闻检索能够覆盖境外信息。
- [修复] 桌面端将 `builder-util-runtime` 升级至 9.7.0，修复 CVE-2026-54673 涉及的 HTTP 重定向凭据头信息泄露风险。
- [文档] 增加 xAI Grok 的 LiteLLM 配置示例、Grok Bot 集成指南和异步分析 Skill，明确分析模型与 AI teammate 两类接入边界。
- [测试] 固定 yfinance 股息 TTM 与单股报告文件名的时间夹具，消除跨日期和合并后时间基准冲突造成的 CI 波动。

## [3.30.0] - 2026-08-09

### 发布亮点

- feat: LLM 渠道新增显式 Chat Completions / Responses API Surface，统一连接测试、分析、选股、图片识别与状态诊断的协议路由。
- feat: Agent Chat 按会话持久化 Skill 选择，刷新和切换会话后可恢复，并完整保留省略、显式空列表与非空选择三态。
- feat: Electron 桌面端恢复历史报告、市场复盘和完整报告分享图；未配置自定义品牌时，统一使用随包二维码与默认“小红书@霸天土小豆”账号文案。
- feat: 新增单条分析目标解析契约，收紧交易所后缀、指数别名及美股代码的规范化边界。
- fix: 修复移动端侧栏滚动、自选股详情状态、长通知标题分片及 Lark 国际域名等用户可见稳定性问题。
- improve: 后端 CI 按测试文件分成三个 runner 并行执行，并收紧 Web 共享资产与跨层契约的门禁范围。

### 新功能

- LLM 渠道支持显式选择 Chat Completions 或 Responses API Surface，兼容 Responses-only 模型，并让连接测试、主分析、选股、图片识别和状态诊断复用统一路由契约。
- Agent Chat 将 Skill 选择按会话持久化，刷新或切换会话后恢复；历史会话继续保留运行时默认，非法 Skill 请求不会误清空已有选择。
- Electron 桌面端复用安装包自带 Chromium，为历史个股报告、市场复盘和完整报告生成 PNG 分享图；Web 与桌面端统一使用随包分发的小红书二维码。
- `STOCK_LIST` 新增 `parse_analysis_target()` 单条目解析契约，并对外暴露可注入的指数注册表及解析结果类型。

### 改进

- 优化首页侧栏任务面板和自选股工作区，支持折叠任务摘要、自选股直接打开最新详情，并压缩头部操作以释放列表空间。
- 后端 CI 按完整测试文件拆分为三个 runner 并行执行，由统一 `backend-gate` 汇总结果；继续保留稳定的离线测试语义并降低全局状态竞态风险。

### 修复

- 固定分享图小红书二维码下方的账号文案格式为“小红书@昵称”，未配置自定义昵称时默认显示“小红书@霸天土小豆”；不再渲染数字 ID，历史 ID 配置不会改变分享图模板。
- 修复首页移动端历史、自选和今日列表无法稳定纵向触摸滚动的问题，同时保持桌面端卡片裁剪行为。
- 长通知包含一级 Markdown 标题时按对应标题边界正确分片，避免错误递归耗尽长度预算并中断发送。
- 收敛自选股详情与今日状态语义：刷新和查询期间不再开放过期报告，失败时不会将旧历史误标为今日分析，并限制逐股票 fallback 并发及取消失效批次。
- 收敛 Responses 渠道的协议、provider、route alias 与 wire-model 契约，拒绝协议不匹配、同名 alias 混用 Surface 及非法历史配置。
- 飞书交互机器人在 `FEISHU_DOMAIN=lark` 时让 Stream 长连接和消息回复统一使用 Lark 国际版 API 域名，避免连接国内域名后返回 `Incorrect domain name`。
- 显式交易所后缀、畸形混合 alias、dotted-prefix 及外盘半显式后缀的非法输入不再静默改写或降级为错误市场。
- `us` 前缀保持大小写不敏感，但 ticker base 必须满足规范的大写美股代码形态；非法小写、标点或数字输入直接返回 `unsupported`。
- 带 `.US` 后缀的规范美股代码不再因前两字符碰撞 `sh`、`hk`、`bj` 或 `us` 前缀而被错误拆分。

### 测试

- 非 Web 改动默认执行完整后端门禁；纯 Web、共享 public 资产、渠道模板和设置帮助的过滤语义补充回归测试，Docker 构建继续按实际输入过滤。

### 文档

- FAQ 补充 macOS 桌面应用被 Gatekeeper quarantine 阻止启动时，对受信任安装包进行临时放行的步骤。

## [3.29.0] - 2026-08-02

### 发布亮点

- feat: 将参考 AlphaSift 实现的选股核心与策略正式纳入 DSA，新增选股运行历史、数据源历史和候选深度分析链路。
- feat: 新增 1080px 个股决策卡与高密度市场复盘分享图，支持 Web 原生分享和下载回退。
- feat: 新增 Skill Opinion Outcome 计算、表现统计与基于真实样本的有界运行时权重。
- improve: 优化选股快照复用、热点按需加载、多源并发和候选轮换，缩短长流程等待并提升结果多样性。
- fix: 加固关闭认证、短凭证诊断脱敏、CI 超时取证和桌面冻结包启动链路。
- fix: 修复 Longbridge 量比、股票代码窗口解析、选股后置重排及分享图交互等稳定性问题。

### 新功能

- SkillAggregator 基于独立满足 30 条 evaluated 门槛的真实 Skill Outcome bucket，使用 Beta 先验收缩、unable 惩罚和多周期证据加权生成有界运行时权重；缺失、低样本或异常统计保持中性。
- 选股结果按 `run_id` 持久化到 DSA 数据库，新增运行历史和数据源历史 API，接入公告事件上下文及其搜索缓存，并支持将候选连同筛选策略映射的 skill 交给单股深度分析。
- 新增按 skill、horizon 与 outcome engine version 独立聚合的只读 Skill Opinion 表现统计；少于 30 条 evaluated 样本时仅返回观察性计数，不输出表现指标或调整运行时权重。
- 新增按 individual SkillAgent 自身 signal、版本化 engine 与本地已存同源日线窗口计算并持久化 `skill_opinion_outcomes` 的核心服务。

### 改进

- 选中热点后先展示榜单已有摘要和核心股，后台再补充完整详情，并将单次热点源等待上限收紧为 8 秒。
- 热点成分股并行获取东方财富与同花顺数据，并按固定数据源优先级合并；真实供应商调用增加限流、可终止 timeout、并发槽和 worker 回收，题材详情可按需复用 DSA 原生搜索服务补充安全且带链接的近期消息。
- 精简选股页面的重复说明，将任务标识、快照统计和排序诊断折叠到运行详情。
- 将参考 AlphaSift 实现的选股核心与策略正式纳入 DSA，统一使用 `ScreeningService`、`SCREENING_ENABLED` 和 `/api/v1/screening`，并保留 Apache-2.0 归因与来源版本记录。
- Web 选股使用浏览器匿名种子与运行 ID 在最终评分后的有界近分池中生成每次运行的候选组合；本地评分覆盖完整短名单，远程分析继续遵守数量上限，硬过滤、风险否决和得分保持不变。
- 热点榜单刷新与选股长流程解除双向串行等待，热点详情改为选中后按需加载；选股默认复用 5 分钟内且数据源优先级一致的成功全市场快照，并展示快照、候选上下文、LLM 重排、最终评分和新闻事件增强阶段。
- 图片报告改用独立的 1080px 个股决策卡和高密度市场复盘卡，优先从结构化 payload 精确填充数据并保留 Markdown 回退；小红书账号与二维码支持关闭或替换，Web 支持原生分享与下载回退。

### 修复

- Web 分享图在按需生成完成后通过第二次用户点击同步打开系统分享，避免首次异步生成使原生分享退化为下载。
- Web 分享图改为用户点击“分享”后才按需生成，不再在报告加载时自动请求。
- 移除基础设置选股卡片中仍跳转到“数据源”的过期“查看配置项”按钮，并将 `SCREENING_ENABLED` 及 Web 选股功能开关归入“基础设置”。
- `scripts/ci_gate.sh` 的离线测试增加单测 timeout 与 faulthandler 取证，并同步 Docker 发布流程的 CI 依赖，避免无 traceback 卡住或发布门禁缺少 `pytest-timeout`。
- 选股策略栏稳定展示完整中文策略列表，并保留自定义策略 ID 入口。
- 选股热点详情统一使用中文业务文案，不再显示内部类名、字段名和原始数据源错误。
- 刷新热点榜单并保留当前题材时同步绕过详情缓存重拉该题材，避免新榜单继续搭配旧路线与成分股。
- 选股尾部轮换以分析器输入顺序为权威并保留并列分候选顺序；热点消息增强、共享缓存 owner、全局并发容量和新闻搜索 deadline 统一收敛。
- Outcome 候选按上次尝试时间公平调度，避免持续新增的缺失 key 使旧 `pending` outcome 永久得不到重试。
- 选股主模型返回空内容、非 JSON 或低覆盖结构时继续尝试备用模型；全部失败时明确展示确定性因子排序状态，且不把 `reasoning_content` 当作最终结果。
- 选股日线增强改用请求级 DSA-first fetcher 注入，多个后置分析器按最新分数逐级重排，远程分析状态跟随实际提交候选，避免重叠请求泄漏 wrapper 或改写未提交候选。
- 统一等价股票代码的本地日线候选与同源窗口解析；冲突沪深交易所代码不再降级匹配裸码，回测仅接受快照或交易日历确认的起点。
- 关闭认证时强制再次校验当前管理员密码，命中 rate limit 时返回 429，前端在当前密码缺失时阻止提交并显示内联提示（#1970）。
- 本地 CLI 的 `stdout_preview` / `stderr_preview` 按环境变量、JSON、YAML/日志标量与 URL 的独立契约脱敏短凭证，避免 API key、secret 或 token 进入诊断（refs #1784）。
- PyInstaller 冻结包在 NLTK 3.10 导入保护下误判内置 `_internal` 标准库时不再启动失败；Windows/macOS 打包脚本统一接入兼容 runtime hook。
- 分享图按字段合并历史结构化数据与 Markdown，多市场逐区域复用持久化 payload，隐藏不可用市场灯号维度并保留配色方案；中英韩模板跟随报告语言，原生分享失败时自动回退下载。
- 飞书文件报告在写入或上传前清理隐藏的市场 metadata；桌面运行时默认隐藏未随包提供 renderer 的 Web 分享按钮。
- `redact_diagnostic_text()` 的命令替换扫描不再吞掉尾随非敏感诊断字段，并统一 `export FOO=$(...)` 与 `FOO=$(...)` 的脱敏行为。
- Longbridge 量比改用 adaptive keyword args 调用 `history_candlesticks_by_offset`，兼容 0.2.74 与 4.x SDK 参数顺序（fixes #2100）。

## [3.28.0] - 2026-07-26

### 发布亮点

- feat: Multi-Agent 多策略综合支持分层 deliberation、mediator/self-review、revision projection 与 multi-round，并统一最终动作和解释契约。
- feat: AI 建议页新增按决策风格分组的历史表现，specialist opinion 样本可持久化并用于后验评估。
- feat: 新增 `--portfolio futu`，可只读导入 Futu OpenD 真实账户的沪深 A 股、港股和美股 LONG 正股持仓。
- feat: Web 首页与 API 支持按单个或多个市场临时触发大盘复盘，不修改全局配置。
- feat: Tushare 支持通过 `TUSHARE_HTTP_URL` 接入自建网关或兼容镜像。
- fix: 改进港股行情路由与缓存、外股英文新闻匹配、数据源兜底顺序及桌面端发包稳定性。

### 新功能

- Multi-Agent 多策略综合新增受控 deliberation v0、可注入 mediator/self-review v1-v2、只读 revision projection v3 与 multi-round v4；增强层相对上一层 baseline 只能保持或继续 softened，不覆盖权威最终信号。
- `specialist` 模式最多选择 4 个策略专家，并通过 `AGENT_SKILL_CONCURRENCY` 控制 1–4 个 worker 并发；worker 继承主管线冻结的 target date 等上下文，单个 skill 失败不阻断其它策略或最终决策。
- Multi-Agent 报告按八态用户 action 追踪 Pipeline 最终调整，排除非法 Agent 意见；仅在 canonical action 可唯一解析时生成 explanation 与 DecisionSignal，并以同一个 `final_action` 统一最终动作契约。
- specialist 在分析历史保存成功后持久化版本化、低敏且幂等的有效 opinion 样本，为后续后验评估提供真实数据；本阶段不计算 outcome、不统计表现、不调整权重。
- AI 建议页新增决策风格历史表现，按每个分组独立的 30 个已完成样本门槛展示命中、区间涨跌、无法评估和最大不利波动，并保持旧统计接口兼容。
- 新增 `--portfolio futu`，只读导入 Futu OpenD 真实账户的沪深 A 股、港股和美股 LONG 正股持仓作为分析列表。
- Web 首页与 `POST /api/v1/analysis/market-review` 支持用严格校验的 `region` 临时选择单个或多个复盘市场；一次性覆盖不读写全局配置，并贯穿任务提交、状态、SSE、结果与历史记录。
- Tushare 数据源支持通过 `TUSHARE_HTTP_URL` 自定义接入地址；留空时继续使用官方默认地址（fixes #1985）。

### 改进

- 暂停 PR Review 的自动触发，仅保留 `workflow_dispatch` 手动入口，避免辅助评审重复运行及评论权限失败产生误导性红灯；正式 CI 检查保持不变。
- `.env.example` 与每日分析 workflow 同步映射 `TUSHARE_HTTP_URL`，保持本地和云端配置入口一致。

### 修复

- 修复外股代码映射到中文显示名时英文新闻相关性漏判，统一外股代码、英文名和别名解析，并对展开后的检索词去重（fixes #2026）。
- 特权 `pull_request_target` 流程不再检出 fork PR head；敏感步骤仅执行主分支可信脚本，PR 元数据与 diff 通过 GitHub API 读取（fixes #2051）。
- PR Review 事件载荷缺失、不可读或 JSON 非法时输出可定位且不泄露载荷的警告，并保留原有降级行为（fixes #2070）。
- 修复 Windows 上 `mimetypes` 冷启动读取注册表导致进程卡死的问题。
- 统一 `DataFetcherManager`、AkShare 与 Longbridge 对 4–5 位裸港股码的识别，避免 4 位代码被错误路由或静默失败（fixes #2091）。
- AkShare 港股实时行情增加 20 分钟全市场缓存与并发冷启动 single-flight，热缓存命中不再等待网络限速，主接口异常时仍保留新浪备用接口降级（refs #1852）。
- 将 `TencentFetcher` 默认优先级调整为 A 股日 K 数据源的最终兜底，并新增 `TENCENT_PRIORITY` 显式覆盖项（refs #2032）。
- Web 设置页和通知测试入口补齐普通钉钉群机器人配置，支持安全遮罩保存 webhook 与 secret、查看帮助并发送测试通知（refs #1957）。
- Agent Chat 普通与流式接口在请求未指定 `report_language` 时继承全局 `REPORT_LANGUAGE`，显式请求值仍优先。
- WebUI 分开展示发布版本、代码版本与构建时间，并用构建输入摘要避免复用时间戳未变化的旧静态资源（fixes #2093）。
- macOS unsigned 打包显式禁用 Electron 签名与 Hardened Runtime，在冻结后端和 electron-builder 阶段清理残缺签名，并审计原始应用与 DMG 产物；该缓解不替代 Apple Developer 签名与公证（refs #2075）。

### 文档

- 修复文档中的失效相对链接。
- [修复] #2026 外股代码映射到中文显示名时英文新闻相关性判定漏判：新增同源 STOCK_ENGLISH_NAME_MAP 单一真源、canonicalize_foreign_stock_code 规范化入口与 _foreign_english_query_terms 别名解析，使 AAPL/00700/BABA 等 ticker 即使 stock_name 为中文也能在查询构建、相关性打分与多维度情报路径上复用 canonical 英文名，并补齐 .US/.HK suffix / HK 前缀全形式的归类与回归用例；同时在 _score_news_relevance 对 alias 展开 term 做去重，避免 legal alias 展开短名与显式 short alias 重复计分。
- [新功能] Tushare 数据源支持通过 `TUSHARE_HTTP_URL` 环境变量自定义接入地址，便于网络无法直达 `api.tushare.pro` 时切换自建网关或第三方兼容镜像；留空保持官方默认地址不变（fixes #1985）
- [文档] `.env.example` 与 `.github/workflows/00-daily-analysis.yml` 同步映射 `TUSHARE_HTTP_URL`，避免出现"配置项有但 workflow 漏映射"的半修状态
- [修复] #2051 PR Review 的特权 `pull_request_target` 流程不再检出 fork PR head：敏感文件、标签、报告与 AI 审查统一通过 GitHub API 将 PR 元数据和 diff 作为数据读取，只执行主分支可信脚本；Python 语法、Flake8、确定性检查和离线测试继续由无 secrets 的 `pull_request` CI / `backend-gate` 执行，兼容 `actions/checkout` 新增的 fork checkout 安全保护。
- [修复] 修复 Windows 上 mimetypes 冷启动时读取注册表导致的进程卡死

## [3.27.0] - 2026-07-19

### 发布亮点

- feat: 新增 Codex App Server single-agent 问股实验原型，并保持 LiteLLM、Multi Agent、普通报告和定时任务等默认链路不变。
- feat: Web AI 建议页支持保存基于历史报告快照重算的决策风格信号，补齐去重、续期、失效和可审计 guardrail 语义。
- feat: 引入多策略观点结构化输出第一阶段契约，覆盖观点标准化、基础冲突检测、聚合元数据和报告兼容边界。
- improve: 报告页明确展示输入数据状态、来源、异常影响、处理建议和诊断码，并区分页面资讯与本次分析输入。
- fix: 修复 MiniMax 推理内容污染最终 JSON、字符串 `<think>` 包装兼容及多 Agent 风险覆盖后结论未按最终信号收敛的问题。
- fix: 补齐美股实时行情 PE/PB 估值字段、多市场工具描述和 macOS Gatekeeper 安装排障说明。

### 新功能

- 新增 #1743 Phase 6 Codex App Server single-agent 问股实验原型，仅开放三个既有只读 Tool Surface 工具；默认 LiteLLM、Multi Agent、Deep Research、普通报告、定时任务与 Phase 1/2 `codex_cli` 路径保持不变。
- Web AI 建议页支持确认保存基于历史报告快照重算的决策风格信号，以 created/existing/refreshed 区分新建、原样复用和既有记录续期或维度补齐，并复用 profile-aware 去重与失效语义。
- 多策略观点结构化输出第一版新增策略观点标准化、基础冲突检测与聚合 metadata，作为 #1964 的阶段性基础契约；本版本不声明完成并发执行、完整策略调度 MVP 或前端完整多语言展示。

### 改进

- Codex 设置页仅检查配置、命令和所需协议是否允许尝试，用户保存后可直接提问；Chat 以服务端 `accepted` 事件提交问题并按实际 backend 停止。
- Web 报告页输入数据块沿用状态、来源、告警和说明字段，在说明中补充异常影响、处理建议与诊断码，并区分报告页资讯和本次分析输入。
- 更新 Anspire 数据源的项目展示信息，并将 `get_stock_info` 工具说明从 A 股限定修正为覆盖 A 股、港股和美股。

### 修复

- 修复 MiniMax 分析与渠道 JSON 测试把推理内容和最终文本拼接后导致结果无法解析、无法持久化的问题；字符串响应仅剥离开头完整的 `<think>` 包装，并保留 JSON 内容中的同名字面标签。
- 修正多 Agent 内部 runtime facts 的 timeout 归因，并让 risk application 覆盖后的 dashboard 决策字段及一句话核心结论基于 post-risk signal 完成 finalization。
- 收敛多策略综合器语义：正确处理 Signal 枚举、缺失 signal、有效 opinion_count 和 deterministic synthesis，并兼容历史与外部 dashboard 的宽松字段形状。
- Codex 问股只接受 App Server 明确完成的终态回答，并统一整体时限、累计输出、事件、工具预算和进程回收边界。
- `codex_cli` 普通分析显式固定无人值守批准策略与只读沙箱，避免新版 Codex 在非交互任务中因请求人工批准而中断。
- yfinance 美股实时行情补齐 `pe_ratio` 和 `pb_ratio`，供估值分析和下游报告使用。

### 文档

- 补充 macOS 未签名、未公证 DMG 被 Gatekeeper 拦截时的架构选择、安全排查与官方安装包临时放行步骤。

## [3.26.1] - 2026-07-12

### 发布亮点

- feat: Web 首页新增历史、自选与今日工作区，支持批量分析、今日覆盖判断和评分排行。
- feat: 新增 A 股市场结构与题材主线上下文，并贯通报告、Agent、DecisionSignal 与 Web 展示。
- feat: 飞书支持文件形式推送报告，多 Agent 支持子 Agent 独立超时钳位。
- feat: 补齐内部 DSA Tool Surface、DecisionAgent 分歧摘要和 DecisionSignal profile 契约。
- fix: 统一报告动作口径，修复按股票代码批量删除历史记录和通知理由静默截断问题。
- fix: 改进 Web、桌面端、数据源缓存及发行包资源的稳定性。

### 新功能

- 新增 A 股市场结构与题材主线上下文，并在报告、Agent、DecisionSignal 和 Web 市场位置卡中复用。
- 飞书推送新增文件上传能力：`FeishuSender.send_feishu_file(file_path)` 通过 App Bot SDK (`im.v1.file.create`) 上传文件并发送文件消息；Webhook 模式回退为发送文件内容文本；新增 `FEISHU_SEND_AS_FILE=true` 配置开关，开启后飞书以文件形式发送报告而非文字消息。
- 多 Agent 编排 Pipeline 新增子 Agent 独立超时钳位：支持 6 个环境变量为 TechnicalAgent、IntelAgent、RiskAgent、DecisionAgent、PortfolioAgent、SkillAgent 各自配置独立硬上限，互不挤占配额；默认 0 表示关闭钳位。

### 改进

- 为 multi-agent DecisionAgent 增加内部低敏分歧摘要输入管线，作为 #1904 P1 解释输出的前置 plumbing；不改变 public API、dashboard schema 或最终解释字段。
- GitHub Actions 每日分析工作流补齐 TickFlow 数据源环境变量映射，并收敛 README 数据源稳定性说明到完整指南。
- Web 首页个股栏新增历史 / 自选 / 今日切换，保留历史分析默认视图，并支持在自选页一键分析全部或仅分析今日未覆盖股票、在今日页按评分查看当天分析排行；分块提交部分失败时保留已确认计数、停止后续提交并刷新任务列表。
- GitHub Actions 每日分析工作流新增钉钉通知环境变量映射，支持在云端定时任务中直接使用钉钉机器人。
- `STOCK_LIST` 自选股解析支持中文逗号、顿号、分号、空格和换行等常见粘贴分隔符，运行时、定时热刷新、CLI `--stocks`、Web 设置保存和自选 API 统一识别，并在写回时规范为英文逗号。
- 新增 `NEWS_INTEL_AUTO_FETCH_ENABLED` 单开关，开启后个股分析、Agent 分析和大盘复盘会 fail-open 自动初始化并刷新 RSS/Atom/NewsNow 本地资讯池。
- Web AI 建议页新增主股票上下文，复用最近分析和股票索引候选，并改进表现统计零样本说明。
- DecisionSignal 将 `decision_profile` 升级为正式 nullable 字段，统一 same-profile 查询、去重、续期和失效语义，并保持 create metadata `null` 兼容与 SQLite 幂等回填诊断。
- 设置页移动端分类导航改为横向滚动列表并保证设置内容首屏可见，桌面端保留分类说明并收紧字段布局层级与间距。
- 新增 #1743 Phase 6a 内部 DSA Tool Surface 契约，统一工具 schema、stock scope fail-closed guard、结构化错误、审计摘要和脱敏诊断边界，并明确外部 AgentBackend 工具能力仍需 wire-level probe 证明。
- `src/services/analysis_service.py` 在 `report` 详情层新增 `details.raw_result` 回填，补齐与 API/历史详情的报告载荷一致性；不改变 provider、model、Base URL 或配置迁移语义。

### 修复

- 按股票代码删除历史记录时分批清理全部匹配项，并拒绝空白代码，避免超过 10000 条后残留记录或无筛选删除。
- 市场结构概念排行为空或超时时复用本轮负结果，避免批量个股分析重复请求同一概念排行数据源。
- Windows/macOS 桌面后端打包显式收集并校验 AkShare `file_fold/calendar.json`，避免发行包因缺少交易日历 package data 导致热点题材和选股日线增强降级。
- 邮件、Telegram 与报告共享的 DecisionSignal 摘要完整展示已脱敏的理由，避免固定 120 字符在句中无提示截断；Telegram 按最终 Markdown payload 长度安全分片。
- 推送报告、Jinja 报告与历史 Markdown 导出复用 Web/API 的评分-action 口径：高分但旧 `operation_advice` 仍为持有且无降级原因时，建议文案与三类统计展示为买入；有明确 guardrail reason 时继续保留持有/观望。
- WebUI 启动时显式 `--host` / `--port` 不再被 `.env` 中的 `WEBUI_HOST` / `WEBUI_PORT` 覆盖，未传 CLI 参数时统一使用解析后的运行时配置。
- Web 首页今日状态与排行使用带时区偏移的历史时间戳和完整分页数据，在查询失败、跨服务器时区边界或任务完成刷新时保持安全且准确。
- Web 首页 stock bar 刷新序列化：并发或乱序返回时仅最新请求可清除 `stockBarRefreshFailed`，避免旧响应覆盖任务完成后的刷新结果。
- Web 持仓页首屏快照改用 `include_realtime=false` 快速估值，跳过逐票实时行情预取后先展示持仓列表，避免外部实时行情源变慢时长时间空白等待。
- 修复任务状态接口重建报告动作字段时把合法情绪分 `0` 当成空值的问题，确保低分报告能按评分口径纠正为卖出建议。
- 修复 Agent 流式回复在未收到完成事件就断开时被显示为“（无内容）”的问题，改为提示流式响应中断并保留用户消息。
- 修复桌面端 `WEBUI_HOST=*` / `WEBUI_HOST=[::]` 会被原样传给端口探测和后端启动导致无法监听的问题，启动前分别规范化为 `0.0.0.0` / `::`。

### 文档

- 在 README 快速开始中补充行情数据源配置说明（`TUSHARE_TOKEN` / Longbridge），明确未配置时仍可使用 AkShare、Baostock、YFinance 等免费兜底源，并同步中英文完整指南。

## [3.25.0] - 2026-07-03

### 发布亮点

- feat: 新增 `claude_code_cli`、`opencode_cli` generation-only 本地 CLI backend，并补齐生成后端状态诊断、预览、冒烟测试 API 和 Web 状态面板。
- feat: 台股报告完整接入三大法人资料，覆盖报告渲染、LLM prompt、TWD 币别标示、收盘集合竞价识别和 fetcher 韧性加固。
- feat: 新增钉钉群机器人通知、韩语报告输出和 AI 建议决策风格重评估预览。
- feat: Agent `/chat/stream` 标准化 progress event，新增阶段开始/完成、pipeline timeout 和预算跳过语义。
- fix: 修复桌面端 WebUI host/port 绑定、macOS Homebrew CLI PATH 诊断、Discord 长报告分片、AlphaSift 超时、yfinance 分红解析、A 股回测代码归一化等稳定性问题。

### 新功能

- 钉钉群机器人通知支持 `DINGTALK_WEBHOOK_URL` 和 `DINGTALK_SECRET`，并对长文本自动切片以适配 20KB 限制。
- 报告输出语言新增韩语（`REPORT_LANGUAGE=ko`），覆盖个股报告、大盘复盘、Prompt 输出语言、决策护栏、通知模板标签与 Web 报告详情页文案。
- 新增 `claude_code_cli` 与 `opencode_cli` generation-only 本地 CLI backend，保留 LiteLLM 默认路径、Agent 工具调用边界、per-preset extractor、最小 env allowlist 与结构化错误。
- 新增生成后端状态、预览和冒烟测试 API，以及 Web 生成后端状态面板，区分轻量检查与 JSON 冒烟测试，并保持本地 CLI “仅生成、不支持问股工具调用”的边界。
- Agent `/chat/stream` progress event 新增 `stage_start`、`stage_done`、`pipeline_timeout`、`pipeline_budget_skipped`，补齐阶段进度、超时和预算跳过语义。
- 台股个股报告的 institution 区块展示 TWSE T86 / TPEx 三大法人原始买卖超净额，并将三大法人净买卖超表格注入 LLM 分析 prompt 作为台股筹码过滤器。
- 新增 AI 建议决策风格重评估预览接口与页面预览。

### 改进

- 台股三大法人 fetcher 增加并发缓存防击穿、TWSE/TPEx 分市场熔断、TPEx 日期保护和剩余 stage 预算复用，降低限流、端点故障和冷抓取超时带来的降级概率。
- AlphaSift 默认依赖 pin 更新到 `9f522747caafd3c0b1ddb7e14d5cf44c8580b6cf`，接入 wrapper 数据源 caller-side timeout、东财直连限速/抖动、策略目录元数据和防守策略。
- 选股任务状态轮询遇到可恢复超时时提示后台任务仍会自动重试，`.env.example` 补充相关超时调优项。
- 收敛个股分析评分与 DecisionSignal action 口径，统一 80/60/40/20 分段，并在风控降级时记录 raw/adjusted score、final action 与原因。
- Web 设置页左侧分类切换时仅在相关分类展示首次启动检查和 AlphaSift 辅助卡片，减少跨分类残留。

### 修复

- 修复 Windows 桌面端启动后端时固定传入 `--host 127.0.0.1` 导致 `.env` 中 `WEBUI_HOST=0.0.0.0` 不生效、局域网无法访问 WebUI 的问题；桌面端仍默认使用 `127.0.0.1`，仅在显式配置 `WEBUI_HOST` 后按配置绑定。
- 修复桌面端启动时 `.env` 中 `WEBUI_PORT` 与 Electron 自动选择端口不一致，导致窗口继续等待旧端口并连接超时的问题。
- 修复 macOS 桌面端从 Finder/Dock 启动时后端 PATH 看不到 Homebrew Codex CLI 的问题，并明确 Codex CLI 主分析与 Agent LiteLLM 工具调用分流诊断。
- 修复 Discord 长报告推送按 2000 字符上限分片逐段发送，遇到 429 限流会按 `retry_after`/`Retry-After` 有限重试，避免中途失败后只收到前半段报告。
- 修复日股、韩股和台股 `market_phase` 收盘集合竞价识别，避免临近收盘阶段仍被标记为普通 `intraday`。
- 修复 A 股个股分析遇到空 `belong_boards` 占位时不会继续补查所属板块、关联板块模块展示不稳定的问题。
- 修复大盘复盘在 LLM 标题漂移或正文缺少板块段时，Web 与推送报告偶发缺少板块主线的问题。
- 修复 Web 大盘复盘结构化数据成交额、指数点位、涨跌幅和高/低值格式化，避免浮点长尾或缺失值 `0.00` 直接展示。
- 修复 Web 首页个股栏在 stock-bar 摘要字段缺失或动作建议无法归类时隐藏情绪分与建议标识的问题。
- 修复 Web 设置页定时任务“立即执行一次”后台线程未传 `stock_codes` 导致任务崩溃的问题。
- 修复 `opencode_cli` 静态指令，避免全局 JSON-only 约束影响 `generate_text()` 与大盘复盘自由文本输出。
- 修复 yfinance 1.2.x 将 `Ticker.dividends` 返回为单列 DataFrame 时分红解析被丢弃的问题，恢复 TTM 每股分红与分红次数计算。
- 修复台股财务金额币别标示，将 TWD 金额标注为“新台币”，避免在 A 股语境下误读为人民币。
- 修复回测日线补全将 `605066.SH`、`SS605066`、`SS.605066` 等 A 股等价代码误向数据源请求 `SS605066`，导致回测数据不足的问题。

### 文档

- 新增 Agent `/chat/stream` progress event 契约文档，说明新增事件字段语义、Web 兼容边界、验证方式和回滚方式。
- 同步本地 CLI backend 隐私/部署边界，明确 local CLI 不是离线模型，Docker/CI/远端需自行安装登录，DSA 不读取 Claude/OpenCode credential 文件。
- 更新 README 三语入口和市场支持边界，说明台股 `.TW` / `.TWO`、三大法人报告区块、TWD 标注与收盘竞价识别能力边界。

### 测试

- 台股三大法人 fetcher 新增 live-smoke 脚本与 `@pytest.mark.network` 漂移检测测试，用于非阻断 network-smoke 定时任务核对 TWSE T86 / TPEx 核心字段与解析结果。

## [3.24.1] - 2026-06-28

### 修复

- 修正 Longbridge SDK 版本约束为按平台选择可安装版本，避免桌面与 Docker 发布在 `pip install -r requirements.txt` 时因不存在的 `0.2.75` 版本失败。

## [3.24.0] - 2026-06-28

### 发布亮点

- feat: 扩展台股、日股、韩股市场支持，覆盖台股 suffix-only 分析、台股三大法人资料层、JP/KR 大盘复盘和跨服务市场枚举。
- feat: 新增 GenerationBackend 抽象、`codex_cli` 本地 CLI backend、reserved Hermes 本地 HTTP 渠道和 prompt cache capability registry。
- feat: Web/API/Desktop 支持多时间定时推送与 runtime scheduler 热重建，Web 设置页补齐首次启动检查与定时任务面板。
- feat: 报告链路补齐信号归因、单股信号时间线、概念板块排行和通知/报告关联板块展示。
- fix: 修复 Docker/启动探针、静态资源 MIME、回测空结果、组合估值、通知 Markdown、AlphaSift 数据源和测试环境隔离等稳定性问题。

### 新功能

- 新增台股 suffix-only 个股分析 MVP：`.TW`/`.TWO` 代码可走 YFinance 日线与近实时行情，并补齐市场识别、交易日历和 Prompt 能力边界。
- 台股 `tw` 纳入 DecisionSignal、Portfolio、Intelligence 服务层、API 枚举和 Web 筛选，避免台股分析信号被市场归一化静默丢弃。
- 新增台股三大法人资料层 fetcher `TwInstitutionalFetcher`，支持 TWSE/TPEx 来源、日期转换、单日缓存和 fail-open 退化。
- 大盘复盘新增 `jp`/`kr` 市场，支持日经225/TOPIX、KOSPI/KOSDAQ 指数复盘，并扩展 `MARKET_REVIEW_REGION`、交易日过滤和 Web 设置枚举。
- 新增 GenerationBackend Phase 1 抽象和显式 opt-in 的 `codex_cli` 本地 CLI generation backend，提供结构化错误、fallback、stream 降级和 usage unavailable contract。
- 新增 reserved Hermes 本地 HTTP generation 渠道，提供 JSON generation、no-proxy 本地调用和 saved secret endpoint 绑定。
- 新增 Provider Cache Capability Registry，按 provider、API surface、gateway 与 verification status 建模 prompt cache 能力。
- 支持 `SCHEDULE_TIMES` 多时间定时推送，长运行 Web/API/Desktop 进程保存调度配置后可热启停或重建 runtime scheduler。
- 新增信号归因分析和 Web AI 建议页单股信号时间线，并为自动生成与历史回填的 DecisionSignal 写入默认 `decision_profile` metadata。
- 大盘复盘、Web 报告页和通知关联板块补齐概念板块排行与概念信号展示。

### 改进

- TickFlow 扩展为可选 A 股日 K、实时行情、股票列表/名称数据源，并增加 count、完整性校验和批量预取缓存保护。
- 硬化 JP/KR/TW suffix 识别、日韩股票种子索引、YFinance 报价/基本面上下文，以及 JP/KR Portfolio 与 Market Light 边界。
- Web 设置页新增首次启动配置检查卡与定时任务面板，隐藏内部 `SCHEDULE_TIMES` 键，并改善重复任务提示的关闭与自动消失体验。
- Web 历史报告详情不再内嵌 AI 建议卡片，结构化决策信号集中到 AI 建议页，并保留来源报告 ID/URL 参数精确定位。
- `GENERATION_BACKEND=codex_cli` 下普通分析与大盘复盘不再因缺少 LiteLLM API Key 被误判不可用，并改用 `--output-last-message` 文件读取最终响应。
- 本地 CLI backend 对 stdout/stderr 诊断预览和最终响应实行执行期总量上限，并补齐新增 generation backend 数字配置最大值校验。
- AlphaSift 默认依赖 pin 更新到 `0a7b9cd59e81718f851890535241bc105d4ddc64`，并默认走 DSA EastMoney 兜底 provider、暴露 source health 诊断。
- Docker Compose 默认内存建议提升到 1G；每日分析 workflow 兼容误将 `STOCK_LIST` 配到同名 Environment variables 的场景。
- Agent 路径同步 signal attribution prompt，通知报告摘要不再展开 AI 决策信号明细，完整信号保留在个股详情与单股报告。

### 修复

- API 异步批量分析共享概念板块排行缓存，避免同批多股重复拉取全市场概念排行。
- 修复通知 Markdown 表格转换在空单元格后将后续内容错配到错误表头的问题。
- 修复 Market Light 区域归一化拒绝 `jp`/`kr`、日韩历史列表市场阶段摘要误传 `analysis_phase` 和默认通知报告缺少 `dashboard.phase_decision` 的问题。
- 固定 Docker 可安装的 Longbridge SDK 版本为 0.2.75，并修复 Docker 镜像中 efinance 缓存目录属主导致 A 股数据源降级的问题。
- 持仓快照今日估值改为受限并发预取实时价，减少持仓较多时 Web 组合页面刷新超时。
- Web 首页重新分析完成后自动切换到同一股票最新报告，并修复 Windows 环境下 Web/Desktop 静态 JS 资源可能以 `text/plain` 返回导致黑屏的问题。
- 修复 `--serve --schedule` 与 Web/API runtime scheduler 状态脱节、立即执行忙碌状态误提示、重建定时任务重复监听和启动参数语义丢失。
- 修复 `main.py --serve-only` 在低配主机上因惰性 import 应用超出 uvicorn 启动自检窗口而反复重启的问题。
- 修复 Web 回测未传分析日期范围、股票代码未归一化导致成功响应但结果为空的问题，并为空候选、行情不足和非法后缀提供诊断信息。
- 修复 unsupported `GENERATION_BACKEND` 被当成空响应/模板 fallback、`codex_cli` stdout 重复计入输出上限和主分析 JSON schema fallback 语义回退的问题。
- Docker 部署中 Web 设置页保存自定义 Webhook 模板时会转义 `$content_json` 等占位符，并在运行时还原，避免 Compose 重新部署展开为空。

### 文档

- 补齐概念板块排行字段契约、通知报告行业/概念类型列展示和数据源稳定性与故障处理图示。
- 补充 JP/KR/TW suffix-only MVP、`MARKET_REVIEW_REGION` 保存/校验/回退矩阵、Market Light 边界和 PR 提交流程约束。
- 补充本地 CLI backend 隐私边界、非离线模型说明、Docker/CI 登录态限制和 `codex_cli` experimental/limited 状态。
- 补充回测请求链路说明，并同步更新 `docs/full-guide.md` 与 `docs/full-guide_EN.md` 示例。

### 测试

- 新增/更新台股、JP/KR 大盘复盘、GenerationBackend、`codex_cli`、Hermes、本地 CLI、runtime scheduler、回测和概念板块排行相关回归测试。
- 加强 `tests/test_analysis_api_contract.py`、`tests/test_analysis_history.py` 与 `tests/test_backtest_service.py` 的临时 `.env` 隔离，避免本地真实 `.env` 污染系统配置测试。

## [3.23.0] - 2026-06-20

### 发布亮点

- feat: DecisionSignal 贯通报告提取、Web 展示、反馈/后验、告警通知和组合风险，AI 建议信号进入可追踪闭环。
- feat: 新增合规 RSS/Atom 与 NewsNow 资讯源情报池，分析、Agent 和大盘复盘可 fail-open 复用本地资讯 evidence。
- feat: 新增日本/韩国 suffix-only 个股分析 MVP，支持 `.T`、`.KS`、`.KQ` 标的通过 YFinance 获取行情与技术上下文。
- feat: 新增 Token 用量监控看板、legacy LLM usage telemetry 和 message stability audit，增强 LLM 调用可观测性。
- fix: 修复运行流 live 状态、AlphaSift 缓存/字段兼容、发布说明诊断和日韩股票输入/历史展示等稳定性问题。

### 新功能

- 个股分析历史成功保存后会从最终报告 best-effort 提取 `DecisionSignal` 决策信号，复用现有信号去重、计划质量计算和脱敏契约。
- 新增 Web AI 建议页、持仓页 latest active 信号摘要、历史报告信号展示和更完整的信号详情卡片，展示评分、置信度、价格计划、催化、风险与失效条件。
- 新增 DecisionSignal 用户反馈、信号级日线后验评估、统计 API 与 Web 展示，使用 outcome/feedback sidecar 表并保留主信号表契约。
- 将 DecisionSignal 复用到告警、通知和组合风险：告警触发关联 latest active 信号或创建最小 alert 信号，通知追加低敏信号摘要，持仓风险聚合 active sell/reduce/alert 信号并保持 fail-open。
- 新增合规 RSS/Atom 资讯源配置、拉取、去重、入库、查询、retention 与基础安全校验 API，作为个股/市场资讯情报池基线。
- 资讯源新增 `newsnow` 类型、`NEWSNOW_BASE_URL` 配置和 `/api/v1/intelligence/sources/defaults` 默认源初始化接口，内置财联社热门、雪球热门股票、华尔街见闻快讯、金十数据和格隆汇事件等财经热点源。
- 个股分析、Agent 分析和大盘复盘会 fail-open 读取本地资讯/情报池，并把来源链接作为新闻上下文和 evidence 输入。
- 新增日本/韩国 suffix-only 个股分析 MVP：手输 `.T` / `.KS` / `.KQ` 代码可走 YFinance 日线与近实时行情，补充市场识别、交易日历、Prompt 语义、Web/API 类型和能力边界文档。
- 新增 Token 用量监控看板与 `/api/v1/usage/dashboard` 接口，展示 LLM 调用总量、Prompt/Completion 拆分、模型用量、调用类型分布和最近调用明细。

### 改进

- 为 `DecisionSignal` 补齐默认生命周期、同源窄 relaxed 去重、相反 active 信号自动 invalidated、terminal 状态不可 PATCH 复活和低敏 market phase hints 提取。
- 补充 Web decision-signals typed API wrapper 与契约隔离测试，并将历史报告 AI 建议查询收口到精确报告懒提取。
- DSA 数据源链路新增 Tencent 日 K 直连 fetcher、daily source health 短期熔断，并升级 AlphaSift 默认 pin/runtime bridge。
- 默认启用 `DAILY_SOURCE=auto`、Sina snapshot 优先级、候选级 quote context 与 LLM ranking timeout/max tokens 边界。
- 新增 legacy LLM usage provider/cache telemetry、message HMAC 诊断字段和普通个股分析 legacy message stability audit，不改变公开 Usage API、prompt 或 provider 参数。
- 问股页移动端策略选择改为默认收起的按钮入口，展开后仍可多选策略并在发送后自动收起，减少对对话内容的遮挡。

### 修复

- 修复运行流 live SSE 脱敏、后期 LLM/通知卡片重复、数据源聚合卡片过早成功、Web 首页窄侧栏挤压股票信息，以及个股分析自动生成大盘上下文时运行诊断互相串扰的问题。
- 修复 AlphaSift 热点题材 EastMoney 瞬断且无缓存时的空态、桌面更新热点缓存保留，以及 `leader_stocks` / `stocks` 双字段兼容问题。
- 修复 Web AI 建议页筛选/状态更新分页、价格计划单边入场价展示、持仓 latest 信号刷新、详情 JSON 安全渲染和卡片交互语义问题。
- 仅允许历史报告存在明确 `action` 或可解析动作时才触发决策信号懒回填，避免 `decision_type=hold` 等统计口径在建议不明确场景误回填。
- 修复 #1390 P6 DecisionSignal 在组合风险快照语义和默认聚合通知展示中的遗漏。
- 默认禁用 `/api/v1/intelligence/sources/defaults` 新建源，避免公开示例 NewsNow 实例被默认启用，同时统一 500 响应细节仅入日志、响应返回通用错误信息。
- Web 股票自动补全、输入校验、历史/任务展示和筛选补齐日韩 Yahoo 后缀代码、常用日韩股票索引与股票池裸码解析，避免 `000660`、`005930`、`7203.T`、`005930.KS`、`035720.KQ` 等场景崩溃、误入 A 股语义或历史分裂展示。
- 日韩个股分析在本地历史上下文缺失时会用 YFinance 日线兜底构造 K 线与技术指标上下文，避免报告误称日股/韩股核心行情和技术数据不可用。
- 发布说明生成查询 PR 作者失败时保留降级并输出包含 PR 编号和异常类型的 warning，便于排查 token、权限、网络或 GitHub API 异常。

### 文档

- README、完整指南和市场支持文档补充日股/韩股示例（`7203.T`、`005930.KS`），并明确 `.T/.KS/.KQ` 当前为 YFinance-only MVP。
- 新增 DecisionSignal 决策信号专题文档，补齐字段/API/Web/告警通知/组合风险/后验评估、脱敏、迁移与回滚说明，并收口 Web i18n 显示边界。
- 补充 AlphaSift 迁移与回退边界：明确 `ALPHASIFT_INSTALL_SPEC` 显式覆盖语义、`requirements.txt + DEFAULT_ALPHASIFT_INSTALL_SPEC` 与运行时兼容边界。
- 补充资讯源基线文档，说明 `NEWS_INTEL_*` 配置、NewsNow 自建建议、模型/provider/base URL 不变更边界，以及禁用或移除情报源变量的回退路径。

### 测试

- 新增/更新 DecisionSignal 服务、提取、反馈/后验、摘要、文档、通知、告警、持仓风险、Web 展示和 label 的回归覆盖。
- 新增/更新 RSS/Atom / NewsNow 情报源服务、API、安全校验、分析接入和配置兼容测试。
- 新增/更新日韩市场识别、股票索引、YFinance 行情兜底、Web 自动补全和输入校验测试。
- 新增/更新 LLM usage、运行流、AlphaSift、发布说明生成和移动端交互相关回归。


## [3.22.0] - 2026-06-13

### 发布亮点

- feat: 新增 DecisionSignal 独立存储与 API、运行流快照 API 和 Web 运行流视图，补齐建议动作结构化字段与历史/回测展示链路。
- feat: AlphaSift 热点题材链路升级为新版合约，支持热点榜单、题材详情、发酵路线、概念股详情、缓存与兜底数据源。
- feat: 个股分析默认注入当日大盘环境摘要，并在高风险/退潮环境下软化激进买入建议。
- fix: 修复问股历史追问标的上下文、自选股等价代码匹配、低质量新闻过滤、运行流脱敏与 AlphaSift 热点详情展示等稳定性问题。

### 新功能

- 新增独立 `DecisionSignal` 存储、Repository、Service 与 `/api/v1/decision-signals` API，支持来源/市场/股票/动作/期限/阶段去重、查询、续期、状态更新、懒过期、持仓过滤和敏感信息脱敏。
- 新增分析任务与历史报告运行流快照 API，提供 lanes、nodes、edges、events、summary 等统一契约，并从任务队列、运行诊断和 AnalysisContextPack overview 构建脱敏数据流/信息流。
- Web 端为活跃任务、历史报告和大盘复盘报告补充运行流视图入口，支持查看运行摘要、拓扑节点、事件流和基础排障详情。
- 新增 AlphaSift 热点题材链路：后端提供 `/api/v1/alphasift/hotspots` 与 `/api/v1/alphasift/hotspots/{topic}` API，Web 选股页新增热点题材区域并支持发酵路线与概念股查看。

### 改进

- 个股分析新增按当日/市场复用的大盘环境摘要，普通 Pipeline 与 Agent 分析 Prompt 可读取低敏大盘背景；新增默认开启的 `DAILY_MARKET_CONTEXT_ENABLED` 配置，用户仍可显式关闭。
- 个股分析与历史/回测展示新增可选八态 `action` / `action_label` 建议动作字段，保留 `operation_advice` 自由文本和 `decision_type=buy|hold|sell` 统计口径。
- 补充 Web decision-signals typed API wrapper 与契约隔离测试，暂不接入 UI。
- 完善运行时日志上下文，补充 logger name、触发来源、市场统计与实时行情预取链路状态，便于排查调度、API、Bot 和数据源降级路径。
- 持仓管理页新增持仓账户删除入口，复用现有账户软删除接口，误建账户会从默认列表、快照、风险、录入入口和事件列表隐藏且不物理清理历史流水。
- AlphaSift 依赖锁定更新到 `d038c52c468543726fc1fd830b53c27d3f09d6da`，并为新版 last-good snapshot、日线历史、行业/概念 provider cache、hotspot 榜单、题材发酵路线、概念股详情、上次成功热点缓存与 post-analysis 元信息补齐 DSA 运行期和 Web 适配。
- AlphaSift 热点题材读取默认优先使用上次成功缓存，手动刷新才实时拉取并覆盖缓存，实时拉取失败时尽量回退旧缓存。
- AlphaSift 热点题材区域改为默认折叠，展开并选中具体题材后再读取详情；发酵路线改为带时间标记的时间线展示，概念股可点击进入首页并直接启动分析。
- AlphaSift 热点题材数据链路复用同一次东方财富板块异动快照，并从真实涨跌幅、异动次数和高频个股推导趋势分、持续分、阶段与龙头样本。
- AlphaSift 热点题材刷新在合约层返回少量或缺少关键字段时改用 DSA 东方财富板块异动直连榜单，忽略少于 3 条的本地热点缓存，并补齐板块兜底字段。
- AlphaSift 热点题材卡片改为更紧凑的多列布局，概念股列表改为独立“分析”按钮触发个股分析；详情优先合并东方财富成分股、同花顺解析和板块异动龙头兜底并按日聚合发酵时间线。
- AlphaSift 热点题材详情新增 DSA 侧 30 分钟磁盘缓存，重复点开同一题材时复用发酵时间线与概念股详情；题材事件仅展示 AlphaSift 合约时间线、同花顺摘要、已配置新闻搜索或东财板块异动等真实来源。
- AlphaSift 热点题材消息催化改为摘要展示：配置 LLM 时优先压缩为一句题材催化摘要，未配置或调用失败时回退本地短摘要。
- AlphaSift 热点题材列表新增可选 `include_details` 详情预取，Web 默认随热点列表批量带回 Top 题材发酵路线与概念股并复用前端内存缓存；新闻催化在 LLM 不可用时改为本地事件归纳。
- 改造 `main.py --webui-only` 启动行为：若 FastAPI 监听端口已被占用，启动即 fail-fast 抛出明确错误并退出。

### 修复

- 问股从历史报告进入后的追问会持续携带当前标的，切回或重载已有会话时可从历史消息恢复基础当前标的，并由后端阻断未明确切换时的错误股票工具调用、交易所片段和指标缩写误路由。
- 自选股加入和删除按等价股票代码匹配港股及大小写美股变体，避免 `00700`、`HK00700`、`00700.HK` 或 `aapl`、`AAPL` 被误判为不同标的。
- 收紧建议动作 legacy fallback：否定/回避表达、中文金融上下文、`buy or sell`、多 guard 歧义文本以及英文复合词不再误渲染成 action badge；有结构化 `action` 时回测/历史趋势等入口按界面语言显示 action 标签。
- 股票新闻与多维情报搜索在相关度排序后新增域名无关的准入过滤，剔除下载/安装包/应用评分页及成人/招嫖服务垃圾页，并在同批已有有效标的/行业候选时移除 `score=0` 背景填充项。
- 修复历史报告运行流快照在混合时区事件时间戳下返回 500 的问题。
- 修复运行流 live SSE 事件未复用快照层递归脱敏规则的问题，避免本地路径、prompt/raw response、代理头等敏感诊断字段在 refetch 前短暂暴露。
- AlphaSift 热点题材默认加载在无缓存且旧适配层缺少 `alphasift.hotspot` 模块时返回空态，不再一打开选股页就显示 AlphaSift 未就绪；手动刷新仍会提示依赖需更新。
- 为 THS 发酵路线补充列名兜底：当 `stock_board_concept_summary_ths` 返回缺列时仅跳过该来源富化，不影响热点题材详情 API 返回。
- 桌面发布打包改用冻结可执行文件运行时探针校验 `alphasift.dsa_adapter`，避免 macOS PyInstaller 将模块内嵌进可执行文件时被文件系统/zip 扫描误判为缺失。
- AlphaSift 热点题材详情展示改为优先使用后端融合后的 `route`，避免旧 `timeline` 覆盖新闻/LLM 摘要；手动刷新热点榜单时会同步绕过同题材详情缓存。

### 文档

- README 与繁中 README 快速开始入口补充视频教程链接，并将桌面客户端入口文案调整为客户端配置教程。
- 补充 `docs/alphasift-integration.md`：明确 AlphaSift 锁定 commit 来源、Hotspot 契约边界、LLM/LiteLLM 兼容语义与关闭开关下回退路径。
- 补充 #1381 运行时范围、兼容边界、官方语义依据与常规发布回滚说明。

### 测试

- 覆盖 #1381 后端 runtime 与兼容核验：`tests/test_main_schedule_mode.py`、`tests/test_pipeline_daily_market_context.py`、`tests/test_daily_market_context.py`、`tests/test_daily_market_context_guardrail.py`、`tests/test_agent_executor.py`、`tests/test_config_env_compat.py`、`tests/test_config_registry.py` 与 `apps/dsa-web/tests/system_config_i18n.test.ts`。
- 新增/更新 AlphaSift 后端回归：`python -m pytest tests/test_alphasift_api.py -q`、`python -m pytest tests/test_docker_entrypoint.py -q`、`python -m pytest tests/test_main_schedule_mode.py -q -k "start_api_server_fails_before_thread_when_port_is_busy"`。

## [3.21.0] - 2026-06-07

### 发布亮点

- feat: 新增 Web UI 中英文界面语言切换和飞书 App Bot 通知模式，提升多人部署和企业通知场景体验。
- feat: 大盘复盘报告、历史入口和个股栏继续收口到结构化数据与统一 Markdown/GFM 渲染，Web/API 人工触发入口不再被交易日 gate 短路。
- feat: AlphaSift 选股链路改为可恢复后台任务，并完善 DSA LLM runtime bridge、默认适配层预置和兼容回归。
- fix: 修复英文界面残留中文、诊断展示、运行时环境变量展示、健康检查、桌面更新路径、工作流变量读取和多处 Web 窄布局问题。

### 新功能

- WebUI 新增独立界面语言状态与中英文切换入口，覆盖主导航、首页、登录、设置页和通用控件文案；UI 语言与 `report_language` 解耦，不改写报告语言链路。
- 飞书通知新增应用机器人（App Bot）模式，支持通过 `FEISHU_APP_ID` / `FEISHU_APP_SECRET` / `FEISHU_CHAT_ID` 配置，无需额外创建自定义机器人。
- Web 大盘复盘报告新增专用展示视图，历史入口和首页即时结果统一使用 Markdown/GFM 渲染并隐藏个股专属模块。
- 大盘复盘新增结构化 `market_review_payload`，Web、历史详情和推送统一基于结构化数据渲染，并保留 Markdown 兼容展示。
- 新增默认关闭的 AlphaSift 选股页签，通过 `ALPHASIFT_ENABLED` 明确控制，并保留 `/install` 作为显式修复路径。

### 改进

- Web/API 大盘复盘人工触发入口不再因交易日检查或相关市场休市而短路跳过；定时任务、GitHub Actions 手动运行和 CLI 默认入口仍保持原交易日 gate。
- AlphaSift Web 选股改为后台任务提交与状态轮询，新增可恢复任务状态展示，避免外部快照、行情或 LLM 变慢时浏览器长请求超时。
- AlphaSift 选股 API 与服务层收敛到 `AlphaSiftService`，endpoint 仅做路由参数接收与错误映射。
- AlphaSift 与 DSA 的运行时 LLM 兼容桥接改为调用期注入，保留 `provider/model/base_url/custom headers/fallback` 语义链路，不做持久化迁移。
- Web 首页侧栏不再单独展示大盘复盘历史集合，最新大盘复盘作为 `MARKET` 并入个股栏，按最近分析时间参与排序，并复用个股栏的选择、删除、完整报告与历史趋势查看能力。
- 多股通知报告将市场阶段收敛为总览下方单行 `市场状态`，不再在每只股票摘要下重复展示数据质量和限制详情。
- API 错误响应构造收敛到共享 helper，保持既有错误 envelope 形状并降低 endpoint 重复代码。
- WebUI 绑定公网地址或 CORS 全开放且未启用管理员认证时新增运行时 warning；仅增加可观测性，不阻断启动、不改写配置。
- 数据库初始化新增 `schema_migrations` baseline 标记表与幂等记录，用于后续 schema 演进追踪；不迁移、不清理、不改写既有业务表数据。
- #1386 P6 复用市场阶段与 AnalysisContextPack 公开摘要联动告警、持仓手动分析、历史、回测和通知展示，不新增数据库迁移。

### 修复

- Web 英文界面补齐回测、组合风险与告警规则相关文案本地化，避免英文模式下残留中文筛选器、按钮和枚举标签。
- 综合情报搜索中的机构分析与业绩预期维度改用 180 天 provider 请求窗口，避免默认短新闻窗口漏掉财报、研报等周期性财经材料。
- Web 个股栏和历史卡片在窄布局下不再让市场阶段标签遮挡股票名称。
- 问股自由文本追问不再将 TTM、PE、YOY 等金融缩写误识别为新股票代码。
- [修复] GitHub Actions 每日分析工作流读取 SearXNG 自建实例地址时支持 Variables 优先、Secrets 回退，修复仅配置 Variables 时 URL 不生效的问题。
- Web/桌面端左侧导航选中态改用 border 实现，避免蓝色竖条指示器溢出侧栏边界；侧栏展开宽度 116px -> 136px，新增 rail 紧凑模式。
- Windows 桌面端自动更新安装目录不再预先加引号，避免带空格路径在自动安装时触发“缺少快捷方式 / 找不到 Daily Stock Analysis.exe”的系统弹窗。
- Agent 分析路径生成 AnalysisContextPack overview 前复用已落库日线分析上下文，避免日线已抓取成功仍显示 `daily_bars_missing`。
- 修正大盘复盘结构化 `breadth` 的可用性判断：当市场不支持或抓取失败时不下发 `breadth`，前端展示“暂无数据”，避免误导性 0 值。
- 大盘复盘语言行为遵循全局 `report_language`，并在美股中文场景下本地化市场标签与策略蓝图，避免混入英文策略段落。
- Docker Web 设置页读取配置时在活跃 `.env` 文件缺项时回退展示启动注入的同名环境变量，并补清相关挂载边界文档。
- 报告页运行诊断会区分数据源抓取成功与进入 LLM 分析输入，相关新闻区标注为报告页补充/后续检索资讯，避免与输入数据块状态互相误读。
- `/health` 根路径健康检查现在始终返回 JSON，避免静态 Web fallback 吞掉健康探针；`/api/health` 与 `/api/v1/health` 继续保持兼容。
- `ALPHASIFT_ENABLED` 关闭时不触发 `alphasift` 运行时注入；开启后优先复用已配置的 DSA/provider 配置并注入 `LITELLM_*` 与 `LLM_*` 运行时变量。
- 补齐 openai-compatible 场景下 base URL、`extra_headers` 与 `LITELLM_FALLBACK_MODELS` 的兼容路径与回退链验证。
- 桌面/镜像打包链路保持与运行时一致的 AlphaSift 适配层预置，避免 `pip install` 作为线上修复依赖。

### 文档

- 明确 Issue #777 UI 语言切换采用仓内 `UiLanguageContext` + `uiText` 实现，持久化 key 为 `dsa.uiLanguage`，并补充对应可视化验收指引。
- 明确大盘复盘展示链路、结构化 payload、语言行为、交易日 gate 差异和回滚边界。
- 补充 LLM / LiteLLM 兼容键在 Settings 展示与校验上下文中的回退边界，说明不改写、不迁移、不清理用户现有 provider/model/base URL 持久化配置。
- 补齐 #1602 运行诊断口径修复覆盖范围，说明仅统一输入与展示口径，回滚方式为常规发布回滚。
- 明确 AnalysisContextPack P6 文档、迁移与回滚边界，并同步既有 `SAVE_CONTEXT_SNAPSHOT` 到 `.env.example`、配置注册表、Web 设置帮助和完整指南。
- 补齐 #1386 P7 盘前/盘中/盘后分析的入口、迁移、回滚和用户可见说明。
- 为 AlphaSift runtime bridge 增加官方兼容依据落点，明确 provider/model/base_url/extra_headers/fallback 与回退边界。

### 测试

- Web 方向执行 `npm run lint`、`npm run build`、相关 Vitest 和 smoke 命令；未设置 `DSA_WEB_SMOKE_PASSWORD` 时 smoke 用例按设计 skip。
- Web 测试运行时声明 Node `>=20.19.0 <27` 与 npm `>=10`，并补 localStorage 测试兜底以稳定 Vitest。
- 增补 AlphaSift runtime bridge 与打包脚本静态验证，覆盖 `LLM_CHANNELS`、`LITELLM_FALLBACK_MODELS`、`alphasift.dsa_adapter`、`--collect-all alphasift`。

### chore

- 移除随 issue / PR 验收流程误入库的截图资产，并明确一次性截图证据应保留在 PR 描述、评论、附件或 artifact 中，不作为仓库文件合入。

## [3.20.0] - 2026-06-03

### 发布亮点

- feat: 新增 AlphaSift 选股入口、自动安装与稳定适配层，支持 Web 策略执行、LLM 重排展示和默认关闭的可控启用。
- feat: 完善个股历史、自选队列、市场阶段与 AnalysisContextPack 可见性，增强 Web 报告和 API 的结构化上下文能力。
- feat: MiniMax 默认模型升级到 `MiniMax-M3`，并补齐相关价格、预设和测试覆盖。
- fix: 修复健康检查、Windows 桌面更新与首次运行编码、ETF 日线 secid、LLM base_url 校验和 Agent 日线上下文误判等稳定性问题。

### 新功能

- 新增默认关闭的 AlphaSift 选股页签，通过 `ALPHASIFT_ENABLED` 开启后经由稳定适配层读取策略并执行选股。
- Web 首页左侧栏改为个股栏，按股票去重展示，大盘复盘置顶，点击个股加载最新报告，支持按代码变体（.SZ/.SH/.SS）归一化去重合并。保留全选、批量删除和删除确认入口；新增按股票代码批量删除 API `DELETE /api/v1/history/by-code/{stock_code}`。
- 报告详情右侧栏新增自选操作入口，支持查看当前股票是否在自选队列、一键加入或移除；大盘复盘报告不显示该操作。
- 问股页面输入区上方新增自选操作按钮，用户发送包含股票代码的消息后自动显示加入自选/从自选删除入口。
- Web 报告页新增同股历史趋势抽屉入口，历史列表摘要补充趋势、摘要、模型和分析时行情字段，支持按当前股票查看历史分析并加载更多。
- AnalysisContextPack P4 低敏 overview 接入历史详情、同步分析响应、completed 任务状态和 Web 报告页，展示数据块状态、来源、缺失原因与降级摘要。
- #1386 P5 为个股分析报告新增 `dashboard.phase_decision` 盘中决策护栏，并在保存历史前按市场阶段与数据质量限制高置信盘中买卖结论。
- #1386 P4a 新增 `analysis_phase=auto|premarket|intraday|postmarket` API 参数，并在异步任务 accepted、内存 status、list、SSE 与分析 pipeline 中透传请求阶段。
- #1386 P4b Web 报告页新增最终市场阶段标签，任务面板展示请求阶段，并复用 AnalysisContextPack 低敏数据质量摘要。
- MiniMax 渠道模型列表升级：新增 `MiniMax-M3` 并作为默认，按官方 OpenAI-compatible 文档支持 1M 输入上下文（项目保守注册为 `<=512K` 价格档：context_window 512K、`max_tokens` 128K，对应 $0.6/M 输入、$2.4/M 输出，>512K 输入价格档未建模），保留 `MiniMax-M2.7` 与 `MiniMax-M2.7-highspeed`，并保留 `MiniMax-M2.5` legacy 价格条目以兼容现有用户配置的成本估算。Web 设置页 MiniMax 预设模型与价格按 M3 刷新。
- 新增 AnalysisContextPack P1 内部契约与脱敏序列化测试。
- 市场阶段低敏摘要接入历史详情、同步分析响应和 completed 任务状态的 report metadata。

### 改进

- 首次运行配置校验补充缺失 AI Key、空 STOCK_LIST、Telegram/邮件成对字段和 Webhook URL 前缀诊断。
- AlphaSift 选股入口在 Web 侧边栏中移动到“问股”下方，贴近 Agent/研究辅助工作流。
- Docker 镜像构建阶段预置默认 AlphaSift 适配层，与桌面发布包一样避免运行期额外安装。
- AlphaSift 选股改为依赖 `alphasift.dsa_adapter` 的稳定接口，Web 策略列表由 AlphaSift 动态提供，不再在前端硬编码。
- AlphaSift 选股页补充 Run ID、快照数、过滤后数量、因子和风险详情，展开候选时展示真实明细，并暂时仅开放当前支持的 A 股市场。
- Web 设置页新增 AlphaSift 选股开关卡片，可直接开启或关闭选股页签。
- 开启 AlphaSift 选股时先切换 `ALPHASIFT_ENABLED` 并检查适配层可用性，缺失时自动调用受控安装接口，不再要求用户额外点击安装。
- AlphaSift 已开启但适配层缺失时，策略列表和选股接口会串行化自动安装锁定来源，并强制重装以覆盖旧版 `alphasift` 包。
- AlphaSift 选股页合并重复的快照源 fallback 提示，并保留 AlphaSift 自身的 Tushare 优先快照源逻辑。
- AlphaSift 选股页在 LLM 重排降级时展示 warning/source error/parse error，并避免把本地因子评分误显示为 LLM 判断。
- Web 设置页不再把 `ALPHASIFT_ENABLED` 作为普通数据源配置项重复展示，该值仅作为“开启选股”按钮背后的持久化状态。
- AlphaSift 关闭时隐藏 Web 左侧“选股”导航入口，避免误导未开启用户。
- 补充 AlphaSift 选股自定义策略显示逻辑，避免未匹配预设项时误显示“均衡多因子”。
- 新增 GET /api/v1/history/stocks 端点按 code 分组返回不重复个股列表；新增 GET /api/v1/stocks/watchlist、POST /api/v1/stocks/watchlist/add、POST /api/v1/stocks/watchlist/remove 端点支持自选队列增删查。STOCK_LIST 读写保持原样，不做自动归一化；add/remove 时归一化比较判断等价代码变体。
- 新增 useWatchlist hook 统一管理自选队列前端状态，复用 SystemConfigService 的 STOCK_LIST 配置项实现持久化。
- AnalysisContextPack P5 增加数据质量评分、`fetch_failed` 状态、Prompt 数据限制区块和 Web 低敏质量展示。
- #1386 P2-full 在 AnalysisContextPack Prompt 数据限制中追加市场阶段与降级数据的交叉约束，并修正中文分析 Prompt 的阶段化行情标签。
- 通知报告默认发送路径恢复既有渠道兼容转换与分片逻辑，新增 renderer 能力仅保留为未来扩展基础。
- 关联板块缺少类型数据时改为单行展示板块名称，避免生成整列 `N/A` 的板块表格。
- 优化 Web 报告详情页信息层级，将输入数据块和运行诊断下移为主体内容后的折叠辅助信息。
- 盘中分析补齐实时行情获取时间、provider 时间、stale、fallback 与 partial/estimated 标记，供 AnalysisContextPack 映射输入数据限制。

### 修复

- Agent 分析路径生成 AnalysisContextPack overview 前复用已落库日线分析上下文，避免日线已抓取成功仍显示 `daily_bars_missing`。
- 注册 /api/v1/health 路由并加入认证豁免，修复该路径返回 404 以及开启 ADMIN_AUTH_ENABLED 后健康探针收到 401 的问题。
- Windows 本地首次运行环境检查兼容非 UTF-8 控制台输出，并将 `requirements.txt` 注释改为 ASCII 以降低默认代码页下的依赖安装失败概率。
- AlphaSift DSA 适配层默认开启 LLM 重排，后端显式请求 `use_llm=True`，选股页展示 LLM 分数、判断、覆盖率和关注项。
- AlphaSift 嵌入 DSA 时复用 DSA 已解析的 LLM 模型、渠道和密钥配置，避免 Web 已配置 LLM 但选股 LLM 重排仍因缺少 provider key 降级。
- AlphaSift 选股复用 DSA LLM 路由时过滤未声明的托管 provider 备选模型，并把已声明渠道模型补入回退链，避免残留 Gemini fallback 覆盖可用的 DSA 渠道。
- AlphaSift 默认安装来源改为锁定 commit 的受信任 GitHub 地址；桌面模式自动安装不要求管理员会话，非桌面部署要求管理员认证会话，并继续限制安装来源。
- 修复 Web 开启 AlphaSift 时先安装后写配置导致默认关闭状态无法开启的问题。
- AlphaSift 状态与安装接口不再返回 `install_spec` 明文，仅返回 `install_spec_is_default` 等非敏感状态字段。
- AlphaSift 状态探测区分可选依赖缺失与非预期异常，异常场景记录 warning 并返回非敏感诊断信息。
- 调整 AlphaSift 筛选调用兼容：`screen` 以 `max_results` 为主并支持历史 `max_output` 关键词，同时允许策略透传以对齐前端手动策略参数。
- AlphaSift Web 选股请求使用独立长超时，避免开启 LLM 重排后被通用 30 秒 API 超时提前中断。
- 桌面端打包阶段预置 AlphaSift 并收集适配层，避免发布包运行时再要求管理员自动安装。
- AlphaSift 自动安装仅在 `status` 诊断为 `missing_module` 时触发（仅模块缺失场景）；适配层可导入但运行时异常不再自动 `pip install`，而是返回 `424` 并保留诊断，避免把真实运行时故障掩盖为重装。
- 收口 Web 中文界面残留英文文案与设置页 help 缺口，回测页改为中文展示，并让 Web 设置页仅展示已注册且带说明的配置项。
- Windows 桌面端自动更新静默安装时显式复用当前安装目录，避免自定义安装目录场景下卸载旧版本文件失败。
- Windows 安装器重试旧卸载器时对 `_?=` 安装目录参数加引号，修复旧版本安装在带空格路径时返回 2 导致自动更新失败。
- Windows 桌面端自动更新传给 NSIS 的 `/D=` 目录参数在包含空格时自动加引号，避免安装位置注册表被截断。
- 加固 LLM channel base_url 校验，避免解析差异导致 SSRF 绕过。
- 修正 efinance ETF 日线 Eastmoney secid 路由，避免沪市 ETF 被按深市 quote id 查询导致日线为空。

### 文档

- 明确 AlphaSift 与 LiteLLM 兼容边界：仅桥接 DSA 已声明 provider/model/base URL 为调用期注入，不对 `.env` 做 provider/model 路由迁移；回退方式为关闭 AlphaSift 并恢复原有 `LITELLM_*`/`LLM_*` 配置。
- 明确 AlphaSift 仅复用 DSA 现有 LLM/LiteLLM 配置语义，不新增 `LITELLM_MODEL`、`OPENAI_MODEL`、`OPENAI_BASE_URL`、`LLM_TIMEOUT_SEC` 等模型语义迁移；失败提示与回退路径统一沿用既有系统配置链路，仅影响 AlphaSift 选股能力本身。
- 明确 AlphaSift 自动安装来源锁定、`missing_module` 与运行时异常行为边界，以及 LLM/provider/base URL 与自定义通道回退路径，便于问题溯源与回滚到原有 LLM 配置。
- 明确同股历史趋势新增模型字段为历史快照展示元数据，不影响运行时 LLM Provider/Model/Base URL 路由与配置迁移清理；回退方式为按常规发布回滚本变更。
- 明确 #1311 的兼容性边界：渲染层仅消费分析结果 `model_used` 展示字段，未改动 `wechat/slack/feishu/telegram` sender 发送链路，不触发 provider/model/base_url 兼容迁移。
- 明确 AlphaSift 锁定 commit 的 `alphasift.dsa_adapter` 契约依据，以及当前 DSA API/Web 调用结构的兼容边界。
- 明确 Settings 页面对 LLM 配置仅做展示分组与字段归并，不改写或触发 LLM 迁移/回退路径；兼容现有 `LLM` 配置保存与回退语义。
- 新增 AnalysisContextPack P0 上下文盘点。
- 补齐告警中心 P8 文档与配置收口说明，明确 legacy JSON、高级规则、Web/API、Docker、GitHub Actions 与 Desktop 边界。

### 测试

- 同步更新 `llmProviderTemplates`、LiteLLM fallback pricing 与 MiniMax 预设相关单测，断言新默认模型。
- 补充 ETF 日线数据源路由、输入变体、fallback 与 MA 字段回归覆盖。

### chore

- 新增通知报告渠道能力画像、PreparedMessage 与结构感知 Markdown 分片基础设施，为 #1311 全渠道渲染适配打底。
- 预置企业微信、飞书、Telegram、钉钉、Slack 平台 renderer 元数据，暂不改变默认推送报告入口和可见版式。

## [3.19.0] - 2026-05-29

### 新功能

- 落地 #1391 Phase 1 运行诊断最小链路：任务/SSE 追加 trace_id，并记录日线与实时行情 ProviderRun 快照。
- 告警中心新增 P7 大盘红绿灯结构化规则，支持 `market_light_status` 与 `market_light_score_drop` 并复用现有 worker、触发历史、通知和冷却链路。
- 落地 #1391 Phase 2 运行诊断摘要：生成用户可读 RunDiagnosticSummary，提供历史报告诊断 API 与脱敏复制文本。
- 落地 #1391 Phase 3 运行诊断可见性：报告详情和任务面板默认折叠展示运行状态、trace 与可复制排障信息；后端通过 `api/v1/history/{record_id}/diagnostics` 与 `context_snapshot.diagnostics` 提供历史链路回填。
- 新增 AnalysisContextPack P1 内部契约与脱敏序列化测试。
- 新增 AnalysisContextPack P2 builder，从普通分析 pipeline 已有 artifacts 组装内部上下文包。
- 问股新增默认关闭的可见对话上下文压缩，支持 Web 开关、Agent 高级 preset、滚动摘要和最近轮次原文保护，降低长会话 token 消耗。
- 股票自动补全索引默认支持从 GitHub main 远程刷新并缓存到本地，Web/CLI 分析入口失败时自动降级到内置索引，降低摘帽和更名后旧简称污染分析的概率。
- 普通分析与 Agent 运行时 Prompt 接入 AnalysisContextPack 低敏摘要，保持 history/API/Web 输出兼容。

### 改进

- `scripts/fetch_tushare_stock_list.py` 可对 A 股中带 `XD`/`XR`/`DR`/`N`/`C` 前缀的名称进行回填修正，供自动补全刷新流程默认使用。
- Web 路由页面改为按需加载，降低首包体积并增加路由加载失败恢复提示。
- Web 完整报告 Markdown 抽屉改为按需加载。
- 新增市场阶段推断基线并明确盘前、盘中、午休、临近收盘、盘后和非交易日语义。
- 新增运行态市场阶段上下文构造与降级测试。
- 设置页配置帮助阶段性补齐 Web 设置页实际展示/可配置字段的中英双语文案，覆盖 Agent、回测、报告、通知路由、系统运行时、AI legacy、数据源和通知高级配置。
- P2-min：LLM Prompt 注入市场阶段上下文。

### 修复

- 股票自动补全索引生成缺少 `pypinyin` 时改为直接失败，避免写出缺失拼音字段的降级索引。
- 归一腾讯实时行情成交量为股口径，避免量能变化倍数被放大并误导分析报告。
- Docker 默认部署移除 `.env` 单文件挂载，避免 WebUI 保存配置时因 `os.replace` 更新挂载点触发 `Device or resource busy`。
- 收敛 #1391 Phase 0 A 股代码归属边界：补齐 `SH`/`SZ` 前缀场景的归属一致性，明确 `data_provider/baostock_fetcher.py`、`data_provider/pytdx_fetcher.py`、`data_provider/tushare_fetcher.py` 的本轮修复范围。
- 修复 `STOCK_LIST` 使用裸 A 股代码时 Baostock 等数据源 fallback 的内部格式转换，保持用户配置继续使用 6 位股票编号。
- Windows 桌面端自动更新在用户确认重启安装后改为静默执行安装器，并在停止内置后端后清理进程引用，降低安装器提示“每日股票分析无法关闭”的概率。
- macOS 桌面端将运行时配置迁移到用户数据目录，并在旧 `.app` 包内文件仍可访问时迁移 `.env`、数据库和日志，避免后续替换升级后重新配置。
- 恢复 Agent/历史兼容快照中的关联板块与板块联动字段提取，修复新版首页报告缺少“板块联动”的回归问题。
- 修正 Web 设置帮助中 legacy 告警 JSON 字段名与静默时段投递语义说明。
- 修复 Web 中文设置页在数据源、通知、系统与 Agent 区域的配置标题、说明和关键下拉选项漏翻问题。
- 修复问股会话切换和首页任务重连后可能残留 Agent/分析任务进行中状态的问题。
- 问股 single-agent 新增 provider-aware trace 分轨，跨轮保留 DeepSeek V4 thinking + tool-call 的 `reasoning_content` 与工具协议材料。
- 为 Akshare 新浪/腾讯 A 股历史兜底接口增加调用级超时，并补齐 Tushare `605xxx` 沪市代码路由回归测试，避免定时分析因数据源无响应而挂起。
- 将 `exchange-calendars` 依赖下限提升到 `4.13.0`，避免 pandas 3 环境导入交易日历时因 Timedelta 单位 `T` 失效导致分析失败。
- 交互式命令（钉钉会话、飞书会话、Telegram）触发的分析结果只回到来源会话，不再同时广播到静态通知渠道。
- 适配 Longbridge OAuth 2.0 认证与 token 缓存恢复，避免新后台无 Legacy Access Token 时长桥数据源被误判为未配置。
- Longbridge OAuth 路径在当前 SDK 不支持 `OAuthBuilder` / `Config.from_oauth` 时明确日志降级，避免 Linux/Docker 仅可安装旧 SDK 时构建失败。
- 兼容 YFinance 日线返回未命名日期索引的场景，避免标准化后缺少 `date` 列导致美股日线 fallback 中断。

### 文档

- 新增 #1391 Phase 0 运行诊断契约文档，明确 trace_id、诊断摘要、关键链路范围与脱敏/fail-open/retention 边界。
- 补齐告警中心 P8 文档与配置收口说明，明确 legacy JSON、高级规则、Web/API、Docker、GitHub Actions 与 Desktop 边界。
- 说明本次桌面修复仅覆盖 Windows NSIS 更新安装链路与后端进程生命周期清理；未改动设置项保存/模型运行时清理语义。移除此前误入的 `docker/Dockerfile` `npm registry` 变更，恢复部署构建与更新修复的职责隔离。
- 新增 AnalysisContextPack P0 上下文盘点，明确字段质量状态、现有状态映射和首版 pack 边界。
- 明确 #1391 Phase 2 的结构化检测告警为非配置迁移信号：`agent_max_steps`/`agent_orchestrator_timeout_s` 非法值会 fallback 至默认并产生日志告警，新增诊断链路仅新增 `context_snapshot`/`RunDiagnosticSummary` 读写字段，不改写 `litellm_model`、`agent_litellm_model`、`openai_base_url`、LLM channel 路由或配置迁移语义。
- 补充 #1391 Phase 3 兼容性说明：记录后端诊断持久化、历史查询与通知回写链路变更边界与回滚策略，并补齐后端门禁级验证要求。

### 测试

- 收敛 #1391 Phase 3 后端/API 与 Web 回归检查：`./scripts/ci_gate.sh`、`test_pipeline_market_phase_context.py`、`test_analysis_api_contract.py`、`test_analysis_history.py`、`npm run lint`、`npm run build`。
- 执行 `python -c "import exchange_calendars as xcals; xcals.get_calendar('XSHG'); print('ok')"` 通过验证，以覆盖导入与交易日历初始化兼容性。

## [3.18.0] - 2026-05-21

### 发布亮点

- feat: 告警中心扩展到 P2-P6，补齐后台评估、真实通知结果、业务冷却、技术指标规则，以及自选股 / 持仓 / 账户联动规则。
- feat: 个股分析支持策略选择，新增热点题材、事件驱动、成长质量和预期重估策略，并为 HK/US 报告补充基本面、财务摘要、股东回报和关联板块。
- feat: 新增 Finnhub / AlphaVantage 美股数据源适配器，扩展美股日线 failover 链，提升美股行情获取韧性。
- fix: 修复桌面端发布打包、分析状态接口、AlphaVantage 涨跌幅、持仓实时估值、告警历史去重、数据库冷启动和 fallback pricing 注册等稳定性问题。

### What's Changed

- feat: Add alert-center P2-P6, Web strategy selection, HK/US fundamental context, static-report financial sections, and Finnhub / AlphaVantage US-market fallback.
- improve: Refine LiteLLM parameter recovery, yfinance currency/dividend handling, RSI calculation, market-review presentation, stock-news relevance ranking, and report table rendering.
- fix: Harden desktop packaging/update assets, completed analysis-status responses, AlphaVantage pct_chg routing, portfolio realtime snapshots, alert trigger dedupe, DatabaseManager cold start, and fallback pricing registration.
- docs/tests: Add beginner setup and settings-help docs, document compatibility/rollback boundaries, and extend regression coverage for API, alert, packaging, and release paths.

## [3.17.1] - 2026-05-16

### 发布亮点

- fix: 桌面端 Windows / macOS 打包脚本显式关闭 electron-builder 自动发布，避免 tag 构建时因缺少 `GH_TOKEN` 在本地打包完成后失败；Release workflow 继续负责上传和发布产物。

### What's Changed

- fix: Add `--publish never` to the Windows and macOS Electron packaging scripts so tag builds only create local artifacts and GitHub Actions handles release upload/publish.

## [3.17.0] - 2026-05-16

### 发布亮点

- feat: 新增 Alert API MVP，支持告警规则 CRUD、启停、一次性测试以及触发/通知结果查询，首版覆盖 `price_cross` / `price_change_percent` / `volume_spike` 并保持 legacy 配置兼容。
- feat: 通知网关新增 ntfy 与 Gotify 一等渠道，并补齐通知降噪、静态渠道隔离、诊断、Web 测试和 GitHub Actions env 对照校验。
- feat: Windows 桌面安装版接入自动更新安装链路，支持后台下载、确认重启安装、运行时文件备份/恢复和发布产物元数据校验。
- improve: 大盘复盘新增概念排行、人气股、涨停池等底层数据源，支持指数涨跌颜色语义配置，并将复盘结果写入历史记录。
- improve: Web 设置页支持 `.env` 配置备份导入/导出和通知/Agent 区域局部错误兜底；报告新增 `REPORT_SHOW_LLM_MODEL` 开关控制模型信息展示。
- improve: Docker 启动入口自动修复挂载目录权限并在日志目录不可写时降级到控制台，减少普通部署的手动修复步骤。
- fix: 数据源缺凭据或连接失败时更温和降级，Longbridge / Pytdx 加入冷却，资金流缺失时避免输出高置信买入结论。
- fix: 分析与报告链路兼容 OpenAI-compatible `content_blocks` 响应，归一策略价格字段，并修复大盘复盘滚动和历史记录丢失问题。
- docs: 补齐通知、告警中心、桌面打包、README / 指南和 PR title 治理说明，明确多处配置兼容边界与回滚路径。
- test: 增加 Alert API、通知降噪/路由、Docker entrypoint、数据源预取、桌面更新链路和分析历史等回归覆盖。

### What's Changed

- feat: Add an Alert API MVP with rule CRUD, enable/disable, one-shot testing, trigger history, notification results, and legacy config compatibility.
- feat: Promote ntfy and Gotify to first-class notification channels with Web tests, routing, Actions integration, diagnostics, and noise control.
- feat: Add the Windows desktop auto-update install flow with runtime state backup/restore and release artifact metadata verification.
- improve: Extend market review data sources, add configurable index color semantics, and persist market review results into analysis history.
- improve: Add Web `.env` backup import/export, local settings panel error boundaries, and a report model visibility toggle.
- improve: Harden Docker startup by repairing mounted directory permissions and falling back to console logging when mounted logs are not writable.
- fix: Cool down unavailable optional fetchers, reduce noisy Longbridge/Pytdx retries, and downgrade buy advice when capital flow data is missing.
- fix: Handle OpenAI-compatible `content_blocks`, normalize strategy price fields, and recover market review scrolling/history behavior.
- docs/tests: Update notification, alert, desktop packaging, README/guide, and governance docs; add focused regression coverage for the new release paths.

## [3.16.0] - 2026-05-10

### 发布亮点

- feat: Web 首页新增“大盘复盘”触发入口、任务轮询与完成后报告直出；首次启动配置状态可提示缺口并引导到系统设置。
- feat: 新增通知路由策略，支持按 report、alert、system_error 将通知收窄到指定渠道；Web 设置页支持通知渠道一键测试。
- feat: 系统设置页新增配置项帮助入口与多语言帮助文案基础设施，首批覆盖自选股、LLM 主模型、LLM 渠道、飞书 Webhook 与 WebUI 监听地址。
- improve: 大盘复盘 API、CLI、Bot 共用 `build_market_review_runtime` 装配路径，补齐 `litellm_model` / `llm_model_list` 与 legacy key 回退说明。
- improve: 个股报告操作建议结合支撑/压力、量能、筹码与主力资金流校准，减少买入/卖出剧烈切换，并补强 Agent 决策兜底。
- improve: Docker 镜像支持非 root 用户运行，LiteLLM 依赖约束放宽到后续安全 1.x 修复版本。
- fix: 修正 LLM 渠道测试中 `Model disabled`、provider blocked 等错误分类，避免被误报为网络异常。
- fix: 港股日线跳过不支持港股的内置历史数据源；北交所 `BJ` 前缀与 `.BJ` 后缀代码校验保持一致。
- fix: Web 大盘复盘按钮可观测性、Windows fallback 锁进程探测和催化线索展示更稳健。
- docs: 新增文档中心与配置帮助维护说明，清理 README、完整指南与配置指南中的临时 PR/文档同步说明。

### What's Changed

- feat: Add a Web home market-review trigger with task polling and inline report display; setup status now points users to missing configuration.
- feat: Add notification routing by report, alert, and system_error; add one-click notification channel testing in Web settings.
- feat: Add settings field help infrastructure with multilingual help text for the first batch of core configuration fields.
- improve: Share `build_market_review_runtime` across API, CLI, and Bot market review paths; document `litellm_model` / `llm_model_list` and legacy key fallback behavior.
- improve: Calibrate stock advice with support/resistance, volume, chips, and main-force capital flow; strengthen Agent decision fallback behavior.
- improve: Run Docker images as a non-root user and relax LiteLLM constraints to allow safe future 1.x fixes.
- fix: Classify `Model disabled`, provider blocked, and related LLM channel test errors more accurately instead of reporting them as generic network failures.
- fix: Avoid unsupported built-in historical providers for Hong Kong daily data; align Beijing Stock Exchange `BJ` prefix and `.BJ` suffix validation.
- fix: Improve Web market-review observability, Windows fallback lock probing, and market catalyst snippet rendering.
- docs: Add the documentation index and settings-help maintenance guide; remove temporary PR/doc-sync notes from README and user-facing guides.

## [3.15.0] - 2026-05-05

### 发布亮点

- LLM 渠道配置体验继续升级：新增 Anspire OpenAI-compatible 网关接入，并补齐常用服务商预设、官方来源、能力标签、配置注意事项和 GitHub Actions 显式映射。
- Web LLM 配置检测更可诊断：细分错误 reason，并支持用户显式触发 JSON、tools、vision、stream 运行时 smoke。
- LLM 运行时配置清理更稳健：只清理托管 provider 的失效运行时选择，并保留 `cohere/*`、`google/*`、`xai/*` 等直连 provider 兼容语义。
- 通知与 Bot 状态可观测性增强：自定义 Webhook 支持 JSON body 模板，Bot `/status` 展示更完整的 LLM、Agent 与通知渠道状态。
- 大盘复盘、实时告警、Agent weak 兜底和持仓估值继续补强，降低默认值覆盖、缺价污染和配置排障成本。

### 新功能

- 支持 `ANSPIRE_API_KEYS` 默认接入 Anspire OpenAI-compatible 大模型网关，并在 LLM 渠道编辑器补充 Anspire Open 预设。
- 自定义 Webhook 支持 `CUSTOM_WEBHOOK_BODY_TEMPLATE` JSON body 模板，便于适配 AstrBot、NapCat 和自建推送服务。
- 大盘复盘结构化区块新增大盘红绿灯结论，基于盘面温度输出 green/yellow/red、核心原因和操作建议。
- EventMonitor 支持 `price_change_percent` 涨跌幅阈值规则，可按上涨或下跌方向触发实时告警。
- Web LLM 渠道编辑器新增常用服务商配置模板与预设，覆盖 MiniMax、火山方舟、OpenAI、Claude、Gemini、Kimi、Qwen、GLM、豆包等入口。

### 改进

- Web LLM 配置检测补充细分错误分类，并新增显式触发的 JSON/tools/vision/stream 运行时 smoke；默认测试和保存流程不变，检测结果仅作为当前配置的一次 best-effort 诊断。
- Bot `/status` 展示统一 LLM 主模型、Agent 模型、渠道模式、YAML 配置和更多通知渠道状态。
- Web LLM 渠道编辑器展示 provider 能力标签、官方来源链接和配置注意事项提示；这些标签仅用于配置参考，不代表运行时能力已验证通过。
- 抽出 Web LLM provider preset 单一模板数据源，保持现有配置保存语义不变。
- 补齐 LLM provider channel 在 GitHub Actions 中的显式映射，并同步 `.env` 示例与配置文档。

### 修复

- Agent weak 完整性兜底在模型缺少评分、趋势、操作建议或 dashboard 关键块时优先保留本地趋势分析结果，并只补齐真正缺失的仪表盘字段，避免首页评分被默认 50 覆盖。
- 统一持仓快照输出现价、市值、浮盈亏、收益率与价格元信息，避免缺价或 stale 价格污染持仓估值。
- LLM 渠道测试补充结构化诊断与设置页排障提示，便于定位 provider、模型、Base URL 和鉴权配置问题。
- 明确 runtime 清理兼容边界：仅对托管 provider（`gemini`、`vertex_ai`、`anthropic`、`openai`、`deepseek`）触发保存前失效值清理，`cohere/*`、`google/*`、`xai/*` 直连值按 legacy 兼容路径保留，不做无提示迁移或覆写。
- 将 MiniMax 预设调整为官方 OpenAI-compatible Base URL 和当前模型示例，并补充 MiniMax、火山方舟、LiteLLM 兼容来源与回退说明。
- 移除截图识别对 Gemini 3 Vision 模型的过时降级逻辑，默认推断改用当前 Gemini 模型配置。

### 文档

- 完善 LLM provider 配置文档，补充配置方式选择、Actions 变量对照、运行时检测边界、错误 reason 排障和回滚路径（#1180）。
- 补充 LLM 渠道编辑器的官方来源、依赖兼容窗口、保存时的运行时模型清理规则，以及旧配置回退路径说明。
- 为 `cohere/*`、`google/*`、`xai/*` 直连语义补充官方 provider/model 说明、`litellm>=1.80.10,<1.82.7` 兼容依据引用，并明确示例模型名仅为配置保留行为说明而非可用性背书。
- 明确 `price_change_percent` 事件告警仅为配置与运行时规则扩展，未变更模型/provider/base URL/LiteLLM 兼容语义；回退路径为关闭/移除 Event Monitor 配置。
- 同步 README、DEPLOY、full-guide、Anspire、AIHubMix 与 SerpAPI 相关说明，统一外链、配置口径和评审一致性说明。

### 测试

- 补齐 AI 配置页与 `task_queue` 的 LLM 运行时清理/同步回归证据：恢复渠道模型时保留 fallback、编辑模型列表期间不静默清空运行时选择，渠道无可用模型时清理失效 runtime 引用，并覆盖 legacy key 与 `cohere/*`、`google/*`、`xai/*` 直连 provider 保留语义。
- 覆盖 Web LLM 配置检测的细分错误分类，以及 JSON、tools、vision、stream 运行时 smoke 的显式触发路径。

## [3.14.2] - 2026-04-30

### 发布亮点

- 大盘复盘扩展到港股，并让 Bot `/market` 与 CLI/调度入口使用一致的交易日过滤语义。
- 问股与 Agent 链路增强配置缺失、决策 fallback 和多策略选择体验。
- LLM 与分析报告链路提升稳定性：非法 JSON 响应会继续尝试备用模型，LiteLLM DEBUG 日志默认降噪。
- 新增只读首次启动配置状态接口，为后续配置向导和 smoke run 奠定基础。

### 新功能

- 大盘复盘支持港股市场：`MARKET_REVIEW_REGION` 新增 `hk` 选项；`both` 扩展为 A股+港股+美股，并新增港股指数（HSI/HSTECH/HSCEI）复盘链路。
- 新增只读首次启动配置状态接口 `GET /api/v1/system/config/setup/status`，用于识别 LLM、Agent、自选股、通知和本地存储配置缺口；该接口不会重载运行时、写入 `.env` 或创建数据库文件。

### 改进

- 问股页面支持组合选择多个 Agent 策略。

### 修复

- Bot `/market` 命令复用 `get_open_markets_today()` / `compute_effective_region()` 做交易日过滤：结果作为 `override_region` 透传给 `run_market_review`；若结果为空字符串则跳过复盘并推送“今日相关市场休市”，与 CLI/调度入口行为一致。
- 问股 Agent 在未配置可用 LLM 时保留后端真实错误原因并维持 `done.success=false` 失败语义，避免前端把配置缺失误当成成功回答。
- Agent 模式未生成有效决策仪表盘时保留本地趋势分析的评分、趋势和操作建议，并将强买/强卖 fallback 归一到兼容的 `buy`/`sell` 决策类型，避免首页结果被 `50 / 观望 / 未知` 缺省值覆盖。
- 持仓快照现价缺失时不再静默回退为持仓成本；当天快照优先使用历史收盘价，仅在缺失时使用实时价 fallback，缺价持仓不再污染市值与未实现盈亏汇总，并为持仓明细返回价格来源、日期、stale 与缺价状态。
- 分析 Prompt 在注入 `trend_analysis` 前按最终 `trend_status` / `ma_alignment` 清洗互斥理由：空头结构移除看多理由、多头结构移除空头结构风险，并在事件/技术冲突与异常放量（>10 倍）时强制提示“事件先行、技术待确认”与量能降权。
- LLM 返回非 JSON 响应时同样触发备用模型切换：主模型成功返回但无法解析 JSON 时，不再立即降级为纯文本 fallback，而是依次尝试 `LITELLM_FALLBACK_MODELS` 中的备用模型；所有模型均无法返回合法 JSON 时，再降级为文本 fallback。
- LiteLLM 内部 DEBUG 日志默认压低到 WARNING，避免流式生成时 token 级日志污染 `stock_analysis_debug_*.log`；如需排查 LiteLLM 内部细节，可临时设置 `LITELLM_LOG_LEVEL=DEBUG`（Fixes #1156）。

### 文档

- 补充 LLM 配置指南与 FAQ，明确问股 Agent 对 `LITELLM_CONFIG` / `LLM_CHANNELS` / legacy `GEMINI_*` `OPENAI_*` `ANTHROPIC_*` 的兼容优先级、回退路径与“不静默迁移旧配置”的结论。

### 测试

- 新增 `tests/test_bot_market_command.py`，覆盖 `MARKET_REVIEW_REGION=both` + open markets `{"cn","us"}` / `{"cn","hk"}` 的 `override_region` 透传断言，并覆盖全市场休市跳过与关闭交易日检查路径；新增 `tests/test_yfinance_hk_indices.py` 覆盖港股指数符号映射与部分/全部失败降级路径。
- 补齐 `task_queue` 轻量导入 stub 的股票代码规范化函数，恢复 `tests/test_task_queue_config_sync.py` 收集与运行。

## [3.14.1] - 2026-04-26
- [测试] 修正大盘复盘 prompt 测试对“明日交易计划”标题的断言，并同步桌面端版本号，恢复发布 gate。

## [3.14.0] - 2026-04-26

### 发布亮点

- 📊 **大盘复盘升级为盘后工作台式结构** — A 股复盘固定输出盘面温度、指数明细、板块 Top 表、新闻催化、明日交易计划和风险提示，减少纯文字复盘的重复与空泛。
- 🖥️ **桌面端新增 GitHub Release 更新提醒** — Windows/macOS 桌面端启动后自动检测新版本，也可从设置页手动检查并跳转下载页。
- 🤖 **Pipeline Agent 数据加载大幅降噪** — K 线工具改为 DB-first 并预热 240 天历史数据，避免同一只股票重复 HTTP 请求。
- 🐳 **Docker 发布链路整理** — 发布工作流收敛为正式发布与手动补发两条路径，官方 Docker Hub 镜像名统一为 `zhulinsen/daily_stock_analysis`。
- 🔧 **LLM 渠道与 DeepSeek V4 配置补强** — GitHub Actions 定时分析补齐多渠道变量透传，DeepSeek 官方渠道预设与示例同步到 V4。
- 🧩 **桌面端静态资源一致性校验** — 打包链路和运行时都能更早发现静态资源错配，降低 Release 包白屏排查成本。

### 新功能

- 🏠 **Web 首页历史报告区新增重新分析入口** — 支持基于原始 prompt 重做同一只股票同日期的分析。
- 🖥️ **Windows/macOS 桌面端新增 GitHub Release 更新提醒** — 启动后自动检测新版本，并支持从设置页手动检查后跳转下载页。

### 改进

- 📊 **A 股大盘复盘报告改为结构化盘后工作台版式** — 固定输出盘面温度、指数明细、板块 Top 表、新闻催化和明日交易计划。
- 🐳 **Docker 发布工作流收敛** — 更清晰地区分正式发布与手动补发链路，并统一官方 Docker Hub 镜像名为 `zhulinsen/daily_stock_analysis`。
- 🤖 **Agent 日线工具优先复用本地缓存** — 同时持久化新获取的日线与新闻情报，减少重复数据源调用。

### 修复

- 🤖 **Pipeline Agent K 线工具 DB-first 加载** — `get_daily_history` / `analyze_trend` / `calculate_ma` / `get_volume_analysis` / `analyze_pattern` 改为优先读取本地 DB，消除同一只股票 9x5=45 次重复 HTTP 请求（Fixes #1066）。
- 🤖 **Pipeline Agent 执行前按需预热 240 天 K 线历史到 DB** — 正常情况下 K 线工具调用无需重复网络请求。
- 🕒 **冻结 `target_date` 并通过 ContextVar 透传到 Pipeline Agent K 线工具线程** — 消除跨收盘边界时间漂移。
- 🪟 **Windows 桌面端后端日志转抄编码修复** — 转抄 stdout/stderr 时优先使用 UTF-8，并兼容本地代码页回退，避免中文日志乱码。
- ⚙️ **GitHub Actions 每日分析工作流补齐 LLM 渠道变量透传** — 支持 `LLM_CHANNELS`、多 Key 与常用 `LLM_<NAME>_*`，避免本地可用的多模型配置在云端定时任务中失效（Fixes #1063, #872）。
- 📈 **历史报告详情接口修正 `change_pct` 取值** — 使用 `is None` 判断避免把 0.0（平盘）当作缺失值丢弃，移除错误的 `change_60d` 兜底，并在缺失时回退到原始实时行情字段（Fixes #1084）。
- 🔧 **DeepSeek 官方渠道预设与示例配置同步到 V4** — 保留 legacy `deepseek-chat` 默认值并增加废弃提示，同时修正模型发现后旧运行时选择导致保存失败的问题（Fixes #1108, #1109）。
- 🧩 **桌面端打包链路新增静态资源一致性检查** — `scripts/check_static_assets.py` 会在源 `static/` 与 PyInstaller 产物中校验 `index.html` 引用的资源是否真实存在，运行时也会在错配时写入明确日志，避免重现 Release 包打开后白屏（Refs #1064 / #1065 / #1050）。
- 🧩 **后端 `/assets/*` 改为显式路由托管** — 资源缺失时返回与请求扩展名匹配的 `text/javascript` / `text/css` 404，减少默认 JSON 错误响应带来的排查误导（Refs #1064）。
- 🌙 **`kimi-k2.6` 自动使用固定温度** — 主分析、大盘复盘和 Agent 调用该模型时自动使用 `temperature=1.0`，避免模型拒绝默认温度请求（Fixes #1102）。

### 文档

- 🐳 **补充官方 Docker 镜像使用说明** — 增加镜像拉取、`docker run` 用法与 `.env` / 数据目录映射说明，不再只覆盖 Compose 部署路径。
- 📨 **修正飞书自定义机器人 Webhook 示例** — `feishu_sender.py` 中的示例改为 interactive card JSON，并补充飞书自动化 Webhook 触发器配置教程。
- 📚 **优化根 README 结构** — 保留首页级功能特性、技术栈、快速开始、推送效果、Web、Agent、赞助商和新闻源入口，将细配置、交易纪律和基本面语义收口到完整指南，并将 Docker 徽章指向官方镜像页。
- 🌐 **同步英文与繁中 README 的精简入口结构** — 同时补齐完整指南中的 LLM 用量 API 与持仓管理说明。
- 🤝 **调整 AI 协作与 PR 模板中的 README 维护规则** — 明确 README 非必要不更新，细节优先进入专题文档。

### 测试

- 🧪 **稳定市场复盘相关测试的 LiteLLM stub 行为** — 避免本机安装的 LiteLLM 在测试收集顺序变化时影响市场复盘单元测试。
- 🧪 **pytest 默认跳过前端依赖目录** — 本地存在 `apps/dsa-web/node_modules` 时不再被后端测试递归扫描，避免发布前 gate 被无关目录拖慢。

## [3.13.0] - 2026-04-21

### 发布亮点

- 🌉 **长桥 OpenAPI 数据源接入** — 美股/港股行情优先使用 Longbridge，YFinance / AkShare 自动兜底；未配置时行为不变。
- 📈 **Tushare 港股全链路扩展** — 港股日线通过 `hk_daily` 获取；筹码分布对港股返回 `None`；换算单位跟随港股口径，不再套用 A 股手/千元规则。
- 🔍 **Anspire Search 语义搜索接入** — 配置 `ANSPIRE_*` 后即可使用 Anspire Search 获取实时行情及资讯，未配置时完全透明。
- 🚀 **普通分析链路支持 LLM 流式生成** — 首页任务 SSE 新增 `task_progress` 事件，进度更细化；不支持流式的 provider 自动回退到非流式调用。
- 🤖 **Web 渠道编辑器支持按需拉取可用模型列表** — `/v1/models` 统一模型发现入口，多选写回 `LLM_{CHANNEL}_MODELS`，拉取失败时保留手动输入降级。
- 🛡️ **Agent 稳定性与预算护栏全面补强** — `AGENT_MAX_STEPS` 语义统一、技能降级不中断管线、SSE 异常透传、技能加载 warning 日志补齐。
- 🛠️ **SQLite 写入链路原子化** — 批量原子 upsert + WAL + `busy_timeout` + 有限写入重试，显著降低批量分析并发锁竞争。

### 新功能

- 🌉 **集成 Longbridge OpenAPI 作为美股/港股可选数据源**（fixes #981）— 配置 `LONGBRIDGE_*` 后优先使用长桥获取日线与实时行情，YFinance / AkShare 兜底；未配置时行为与此前一致。联调使用 `tests/longbridge_live_smoke.py`（手动脚本，不参与 pytest 收集）。
- 📈 **Tushare 支持港股日线查询** — 配置 Tushare 凭证后调用 `hk_daily` 接口获取港股数据；权限不足时抛出异常，与原流程一致。
- 🔍 **集成 Anspire Search 可选语义搜索后端** — 配置 `ANSPIRE_*` 可使用 Anspire Search 获取实时行情及新闻资讯；未配置时行为与此前一致。联调使用 `tests/test_anspire_search.py`（手动脚本）。
- 🚀 **普通分析链路支持 LiteLLM 流式生成与更细任务进度** — 股票分析在 LLM 阶段优先尝试 `stream=True` 并在服务端累积 chunk，首页任务 SSE 新增 `task_progress` 事件与更细的 `message/progress` 更新；仅在最终 JSON 解析成功后持久化历史报告；不支持流式的 provider 自动回退到非流式调用。
- 🤖 **Web AI 模型配置支持按渠道获取可用模型列表** — 渠道编辑器支持调用 `/v1/models` 拉取可用模型，并以多选方式写回 `LLM_{CHANNEL}_MODELS`；拉取失败时保留手动输入作为降级路径。

### 改进

- 🔎 **SerpAPI 正文补抓范围收敛** — 自然搜索结果不再逐条同步抓取网页正文；仅对极少数高位且摘要不足的结果做延迟补抓，优先复用 SerpAPI 已返回的结构化摘要，降低搜索链路尾延迟与慢站点放大风险。
- 🤖 **LLM 接入体验简化** — 面向用户的 AI 模型接入文案统一为"主模型 / Agent 主模型 / 备选模型 / 模型渠道"，不再把 LiteLLM 当作普通用户必学概念，现有 `LITELLM_*` / `LLM_CHANNELS` 配置键保持兼容。
- 🧠 **IntelAgent 新增公司公告搜索与主力资金流工具** — 增加上交所/深交所/cninfo 公告搜索维度与 `get_capital_flow` 工具，修复 Agent 模式下公告和资金流数据经常缺失的问题。
- 📦 **后端股票名称解析优先复用 `stocks.index.json`** — 懒加载缓存前端静态索引，纯后端/缺失静态资源场景静默降级回 `STOCK_NAME_MAP` 与原有数据源回退链路。
- 📊 **TushareFetcher 港股单位适配** — `get_chip_distribution` 对港股直接返回 `None`（港股暂不支持筹码分布）；`_normalize_data` 对港股（`hk_daily`）不再做 A 股手→股、千元→元的缩放，与 Tushare 港股字段语义一致。
- ⏱️ **Agent 超步数错误增加 `AGENT_MAX_STEPS` 调整提示** — 帮助用户自助排查步数限制问题。
- ⚙️ **GitHub Actions 分析任务超时支持 `vars` 配置** — `daily_analysis.yml` 任务超时从 repository variables 读取，无需修改代码即可调整运行超时上限（fixes #1014）。

### 修复

- 📣 **大盘复盘链路接入 `REPORT_LANGUAGE`** — `REPORT_LANGUAGE=en` 时，A 股/合并复盘的 Prompt、章节标题、模板兜底文案与通知包装标题统一输出英文，避免英文正文搭配中文标题的混排问题。
- 📈 **EfinanceFetcher 指数开盘价映射兼容**（fixes #1043）— `get_main_indices()` 的开盘价映射改为兼容 `今开 → 开盘 → open`，修复部分 efinance 版本下指数开盘价被读成缺失值的问题。
- 🤖 **AGENT_MAX_STEPS 语义统一**（fixes #1026）— 在 orchestrator 多 Agent 模式下明确为"各子 Agent 步数上限而非硬覆盖"；TechnicalAgent 等高默认值 Agent 会被封顶，低默认值 Agent 保持原值；用户主动调高（>10）时统一覆盖所有子 Agent。修复了用户设置 12 但 TechnicalAgent 仍以默认 6 步运行并报 "Agent exceeded max steps" 的问题。
- 🛡️ **Specialist（Skill）Agent 失败改为优雅降级** — 技能 Agent 失败不再中断整个分析管线，与 intel/risk 保持相同的降级策略。
- 🔧 **MiniMax-M2.7 连接测试修复** — 修复 LLM 通道连接测试在 MiniMax-M2.7 下返回 "Empty response" 的问题；将 `max_tokens` 上限从 8 提升至 256 以容纳思考过程，并添加 `content_blocks` 格式解析逻辑。
- 📊 **移除 `sentiment_score` 范围约束**（fixes #942）— 移除 `HistoryItem` 与 `ReportSummary` 响应 Schema 中 `sentiment_score` 的 `ge=0/le=100` 约束，历史库中存储的超范围值不再触发 Pydantic ValidationError。
- 🖥️ **WebUI 前端资源缺失时发出明确警告** — `webui_frontend.py` 在 `static/index.html` 存在但 `static/assets/` 缺失时发出 warning，避免 CSS/JS 资源缺失导致页面异常变大却无从排查（fixes #944）。
- 🔗 **分析管线可选服务降级初始化** — `StockAnalysisPipeline` 搜索服务与社交舆情服务任一初始化异常时，记录 warning 并以禁用状态继续运行，避免外部依赖抖动阻塞主分析链路。
- 🖥️ **桌面端版本展示统一读取 `package.json`** — 统一读取 `apps/dsa-desktop/package.json`，移除 preload 中硬编码的 `0.1.0`，设置页展示真实桌面端版本；修复版本号显示错误（fixes #1048）。
- 🐋 **港股名称获取失败修复**（fixes #940）— 修复主数据源字段缺失时无法正确回退到备用字段获取港股名称的问题。
- 🔄 **SSE 任务流断开时 `CancelledError` 正确 re-raise**（fixes #967）— 修复 SSE 流中断时异常被静默吞掉导致故障无日志可查的问题。
- 🔄 **Agent SSE 清理阶段后台任务异常正确上报**（fixes #969）— 流结束时后台执行器异常现在正确记录并上报，避免错误无法感知。
- 🔇 **技能加载异常补充 `logger.warning` 日志**（fixes #970）— 在 `ask.py`、`skills/aggregator.py`、`skills/router.py` 的静默 except 块补充日志，确保技能列表为空时有日志可查。
- 🛠️ **SQLite 写入链路原子化**（fixes #878）— `stock_daily(code,date)` 使用批量原子 upsert；文件型 SQLite 连接默认启用 WAL + `busy_timeout` + 有限写入重试；"新增数"改按本次真正插入窗口计算。
- 💰 **多 Agent / 单 Agent 预算护栏语义统一** — 剩余预算低于最小阈值时主动跳过并降级；已完成阶段可构建降级报告时返回 `success=True` 并携带非空内容，否则返回 `success=False`。
- ⚙️ **GitHub Actions `daily_analysis.yml` 补齐 `REPORT_LANGUAGE` 注入**（fixes #1013）— 修复用户在 Secrets/Variables 中配置 `REPORT_LANGUAGE` 后不生效的问题。
- 📊 **任务状态 API 补齐实时价格字段**（fixes #983）— `GET /api/v1/analysis/status/{task_id}` 从数据库回填已完成任务时补齐 `current_price` / `change_pct`，修复首页报告股票名旁不显示实时价格的问题。
- 📅 **非交易日数据返回最近交易日**（fixes #1009）— 修复非交易日（周末/节假日）筹码分布与板块排行返回倒数第二个交易日数据的问题，现在正常返回最近交易日数据。
- 🔍 **A 股资讯搜索恢复中文优先** — `search_stock_news()` 在首个 provider 主要返回英文资讯时继续尝试后续引擎，并将同批结果中的中文资讯排到前面；非美股查询不再默认沿用 Brave 的 `en/US` 区域语言偏好。
- 📨 **飞书群机器人通知支持签名校验** — 飞书通知现在支持 `FEISHU_WEBHOOK_SECRET` / `FEISHU_WEBHOOK_KEYWORD`；Web 设置与文档明确区分 Webhook 推送模式和 `FEISHU_APP_ID` / `FEISHU_APP_SECRET` 应用模式，降低误配风险。
- ⚡ **LLM 适配层新增 `RateLimitError` 和 `ContextWindowExceeded` 检测** — 识别并处理速率限制与上下文窗口超出错误，提升分析链路在高负载或长文本场景下的健壮性（fixes #1002）。

### 测试

- 🧪 **TushareFetcher 港股相关单元测试** — 新增 `get_chip_distribution` 筹码分布获取与 `_normalize_data` 港股/A 股/ETF 单位处理的单元测试，覆盖港股特殊路径。

### 文档

- 📘 **DEPLOY.md 补充 UI 元素异常变大排查步骤** — 新增重建 Docker 镜像或手动执行 `npm run build` 的排查指南；`deploy-webui-cloud.md` 同步更新。
- 📨 **飞书 Webhook 配置说明补全** — 强调 `FEISHU_WEBHOOK_URL` 是群通知必填项、签名校验须两端同时启用或关闭、`FEISHU_APP_SECRET` 仅用于应用/Stream Bot 模式；`.env.example` 补充内联注释；同步英文指南。
- 🤝 **FAQ 补充 Ollama 连接失败排障条目（Q12c）** — 覆盖服务未启动、URL 配置错误、模型前缀缺失、模型未下载、远程防火墙等 5 个检查点（fixes #854）。
- 🌉 **README 补充长桥数据源使用说明** — 中/英/繁 README 明确长桥"首选 / 兜底 / 未配置不调用"边界；`docs/` 内相对路径链接修复；`LONGBRIDGE_PRINT_QUOTE_PACKAGES` 配置与代码及 `.env.example` 对齐。
- 🐋 **Docker 安装场景版本说明** — 补充最小化文档，明确 Docker 安装场景下应以 Git tag / 镜像 tag 判断版本（fixes #1091）。

## [3.12.0] - 2026-04-01

### 发布亮点

- 📊 **回测页新增"次日验证"视图** — 可按股票与日期范围查看 AI 预测 vs 次日实际涨跌，复用历史分析与 1 日回测结果，快速验证分析准确率。
- 🔧 **LLM 接入体验简化** — 用户侧文案统一收口为"主模型 / 备选模型 / 模型渠道"，不再把 LiteLLM 当作普通用户必学概念，现有配置键保持兼容。
- 🐳 **Docker / WebUI 运行时稳态补强** — 修复系统设置保存后配置不生效、启动早期日志缺失、预构建静态资源复用等问题，降低容器化部署的运维摩擦。
- 🔒 **安全与并发稳定性同步增强** — Discord 入站 Webhook 补齐 Ed25519 验签，修复并发执行时共享状态未加锁、单股推送模式通知并发复用等问题。
- 🖥️ **桌面端与定时任务细节打磨** — Windows 安装器支持自选安装目录，内置定时调度器感知运行中 SCHEDULE_TIME 变更，断点续传改按市场时区判断。

### 新功能

- 📊 **回测页新增"次日验证 / 1 日窗口"视图** — 可按股票代码与分析日期范围查看 AI 预测、次日实际涨跌及筛选区间准确率，复用历史分析与 1 日回测结果实现。
- 🏷️ **Web 设置页新增版本信息卡片** — `apps/dsa-web` 现在会在构建时注入前端包版本与构建时间，系统设置页新增只读"版本信息"区块，展示 `WebUI 版本 / 构建标识 / 构建时间`；当 `package.json` 仍为占位版本 `0.0.0` 时，会自动回退为构建标识，方便 Docker 重建后快速确认当前静态资源是否已经生效。
- 🪟 **Windows 桌面安装器支持自选安装目录** — 安装器改为支持在安装向导中自定义安装目录，安装到非默认盘符后仍沿用现有打包态目录逻辑在安装目录旁读写 `.env`、`data/stock_analysis.db` 和 `logs/desktop.log`，同时保留 `win-unpacked` 免安装分发方式。安装器仅支持当前用户安装、已禁用管理员提权（`allowElevation: false`），并通过 NSIS `.onVerifyInstDir` 阻止选择系统保护目录。

### 改进

- 🔎 **SerpAPI 正文补抓范围收敛** — 自然搜索结果不再逐条同步抓取网页正文；现在仅对极少数高位且摘要明显不足的结果，在更短超时预算内做延迟补抓，并优先复用 SerpAPI 已返回的结构化摘要，降低搜索链路尾延迟与慢站点放大风险。
- 🤖 **LLM 接入体验简化** — 面向用户的 AI 模型接入文案已统一收口为"主模型 / Agent 主模型 / 备选模型 / 模型渠道 / 高级模型路由配置"；Web 设置页、配置元数据、校验提示与中英文文档不再把 LiteLLM 当作普通用户默认必学概念，现有 `LITELLM_*` / `LLM_CHANNELS` 配置键仍保持兼容。

### 修复

- 🚀 **启动早期失败时暴露真实根因** — `python main.py` 现在通过 stderr 暴露真实根因，bootstrap 阶段不再向硬编码 `logs/` 目录写入文件日志，文件日志推迟到 `config.log_dir` 可用后创建，避免健康启动在非预期路径残留日志文件。
- 🐳 **Docker WebUI 运行时优先复用预构建静态资源** — `prepare_webui_frontend_assets()` 现在会先检查镜像内已有的 `static/index.html` 是否可直接复用；当容器运行时不包含 `apps/dsa-web` 源码目录且未安装 `npm` 时，也不会误报"未找到前端项目，无法自动构建"，从而恢复 Docker 部署后的 WebUI 打开能力。
- 🐳 **Docker WebUI 系统设置保存后配置生效** — Docker 场景下 WebUI 保存 `STOCK_LIST`、`SCHEDULE_ENABLED`、`SCHEDULE_TIME`、`SCHEDULE_RUN_IMMEDIATELY`、`RUN_IMMEDIATELY` 后，`Config` 会优先读取持久化 `.env` 中的新值，避免被容器创建时注入的旧环境变量覆盖。
- 📈 **市场复盘 LLM max_tokens 提升** — 市场复盘生成链路将 LLM `max_tokens` 从 `2048` 提升到 `8192`，降低长复盘输出因 `MAX_TOKENS` 提前截断导致内容未完成的概率。
- ⏰ **内置定时调度器感知 SCHEDULE_TIME 运行时变更** — 调度器现在会在运行中感知 WebUI 保存后的 `SCHEDULE_TIME` 变化，并在下一轮检查时重绑 daily job。
- 🪟 **Windows Release 渠道编辑器保留 MiniMax 模型前缀** — 渠道模式下填写 `minimax/<模型名>` 时，后端归一化与 Web 设置页运行时模型列表都会保留该值原样，不再误改写成 `openai/minimax/<模型名>`。
- 🤖 **Discord 入站 Webhook 补齐 Ed25519 验签** — `DiscordPlatform` 现在会基于 `X-Signature-Ed25519`、`X-Signature-Timestamp` 和原始请求体校验 Discord Interaction 签名；缺失签名头、公钥格式非法或签名不匹配时直接拒绝请求，同时对 timestamp 做 ±5 分钟时效窗口校验以防御重放攻击。
- ⚙️ **STOCK_GROUP_N / EMAIL_GROUP_N 配置关系明确化** — 明确与 `STOCK_LIST` 的关系，并在配置校验中对超出 `STOCK_LIST` 的邮件分组给出 warning。
- 🗓️ **断点续传改按市场时区和交易日历判断**（fixes #880）— 股票数据存在性检查不再直接使用服务器自然日，而是按 A 股 / 港股 / 美股各自市场时区解析"最新可复用交易日"。
- 📨 **单股推送模式不再并发复用共享通知实例** — `StockAnalysisPipeline.run()` 现在会保留个股分析并发，但把 `SINGLE_STOCK_NOTIFY=true` 下的即时通知挪到结果收集侧串行发送。
- 🔇 **实时行情降级提示收口为单次告警** — 分析主流程获取股票名称时不再提前触发一次实时行情查询，只有在全部数据源都不可用时才提示已降级为历史收盘价继续分析。
- 🔍 **A 股中文资讯搜索恢复中文优先** — `search_stock_news()` 现在会在首个 provider 主要返回英文资讯时继续尝试后续引擎，并将同批结果中的中文资讯排到前面。
- 🔒 **并发执行时共享状态补齐统一加锁** — 修复并发执行时共享状态缺少统一加锁的问题，避免多线程场景下的数据竞争。

### 测试

- 🧪 **补充设置页版本信息回归测试** — 新增 Web 设置页版本信息渲染断言，并覆盖占位版本 `0.0.0` 自动回退为构建标识的逻辑。
- 🧪 **UI 治理与关键路径回归补强** — 补充 `SidebarNav`、`ChatPage`、`BacktestPage` 等组件测试，并新增 UI governance 守卫，持续防止交互元素重新引入原生 `title` 属性或旧 `input-terminal` 样式回流。同步更新 smoke / markdown drawer 相关验证，覆盖主题升级后的关键主链路。

## [3.11.0] - 2026-03-27

### 发布亮点

- 🎨 **Web 工作台完成一轮 UI 统一与双主题升级** — 首页、问股、回测、持仓和设置页进一步收口到统一设计 token、输入表面和状态表达；新增完整浅色主题，并支持浅色 / 深色一键切换与持久化保存。
- 🤖 **Bot / Agent 能力重新补回主分支** — 恢复 `/history`、`/strategies`、`/research` 等命令，`/ask` 继续支持多股对比与组合视角；Deep Research、事件监控与 schedule 轮询链路重新接回主线能力。
- 🔒 **安全性与运行稳态同步补强** — 修复 `X-Forwarded-For` 限流绕过风险，恢复 LiteLLM 官方 PyPI 安装路径，Tushare 初始化不再依赖本地 SDK，降低 Docker、桌面打包和环境重建时的脆弱点。
- 🖥️ **日常使用细节继续打磨** — 修复首页港股自动补全提交、登录页首屏主题闪烁、历史长股票名重叠，以及 Telegram Markdown 解析失败时整条通知发送中断等问题。

### 新功能

- 🎨 **全新浅色主题与双主题切换上线** — Web 工作台新增完整浅色主题，并支持在侧边栏中一键切换浅色 / 深色模式；主题选择会持久化保存，刷新页面后仍保持当前偏好。此次升级不是局部配色微调，而是对卡片层级、边界对比、输入表面、状态提示和页面背景做了一整套 light theme 重绘。
- 🤖 **补回主分支缺失的 Agent / Bot 能力** — `#648` / `#649` 已重新补回 `main`：Bot 恢复 `/history`、`/strategies`、`/research`，`/ask` 保留多股对比与组合视角；Deep Research 与 Event Monitor 的配置重新在 Web 设置页可见并可编辑，schedule 模式也重新接入事件告警轮询。

### 改进

- 🖥️ **核心页面统一到同一套工作台视觉语言** — `Home / Chat / Backtest / Portfolio / Settings` 进一步收口到共享设计 token、`input-surface` 输入体系、空态/错误态表达和抽屉遮罩语义，减少页面之间的视觉割裂与局部私有样式漂移。
- 💬 **问股交互可达性与反馈增强** — 问股页补强了会话导出、通知发送、消息复制、历史删除与追问上下文提示；AI 回复操作不再过度依赖 hover，触屏设备和小屏场景下也能直接触达关键按钮。
- 📊 **回测与持仓页表面和状态表达继续标准化** — 回测页筛选控件、布尔状态、结果表格与汇总卡片统一到共享输入/状态原语；持仓页的导入反馈、汇率刷新提示、空态与警示信息进一步归口到共享组件，减少页面级重复实现。
- 🧭 **导航与页面壳层协同优化** — 侧边栏主题切换、问股完成角标、移动端抽屉遮罩和主内容滚动契约进一步统一，首页、问股和回测在桌面端与移动端的切页体验更稳定。

### 测试

- 🧪 **UI 治理与关键路径回归补强** — 补充 `SidebarNav`、`ChatPage`、`BacktestPage` 等组件测试，并新增 UI governance 守卫，持续防止交互元素重新引入原生 `title` 属性或旧 `input-terminal` 样式回流。同步更新 smoke / markdown drawer 相关验证，覆盖主题升级后的关键主链路。

### 修复

- 🌗 **Web 首屏默认主题预设为深色** — `apps/dsa-web/index.html` 现在会在 React 挂载前读取本地保存的主题偏好；若没有已保存值，则立即给 `<html>` 预设 `dark` 并同步 `color-scheme`，避免首页和登录页首屏先闪出浅色主题。
- 🔐 **登录页独立主题层收口** — 登录页输入框、标签、切换按钮和按钮文案现在使用独立的 `--login-*` 视觉 token，不再继承全局浅/深主题文字色；即使浏览器缓存了浅色主题，登录页仍保持稳定的深色视觉与青色密码输入表现，避免密码圆点和文案落成黑色。
- 🖥️ **首页港股代码输入修复** — Web 首页分析输入框现在可正确接受港股代码与自动完成选中的港股项，补齐 `00700.HK` / `HK00700` 等格式识别，避免提交时误报“请输入有效的股票代码或股票名称”。

- 🔒 **认证限流 X-Forwarded-For 取值修复（CWE-345）**（#841 / #842）— `get_client_ip()` 从取 `X-Forwarded-For` 最左值改为最右值，防止攻击者通过伪造首部旋转限流桶绕过暴力破解保护；仅影响 `TRUST_X_FORWARDED_FOR=true` 且单层可信反向代理的部署场景，多级代理环境需按部署文档评估配置。
- 📦 **恢复 LiteLLM 官方 PyPI 安装并锁定安全上限** — `requirements.txt` 重新使用 `pip install litellm` 的官方 PyPI 安装路径，并在保留历史最低要求 `>=1.80.10` 的同时增加 `<1.82.7` 的安全上限，避免误装已被移除的 `1.82.7` / `1.82.8` 风险版本；Windows 桌面打包脚本也同步回退到标准 `pip install -r requirements.txt` 链路，减少特殊下载分支带来的维护成本。
- 📨 **Telegram Markdown 解析失败回退纯文本**（fixes #850）— `src/notification_sender/telegram_sender.py` 现在会在 Telegram 返回 `HTTP 400` 且包含 `can't parse entities` / Markdown 解析错误时，自动去掉 `parse_mode` 后重试纯文本发送，避免 `*ST` 等正文内容直接导致整条通知失败。
- 🔢 **A 股同码实时行情保留交易所提示**（fixes #852）— `DataFetcherManager` 与 `TushareFetcher` 现在会保留 `SZ000001` / `000001.SZ` 这类显式沪深提示，旧版 Tushare 实时行情降级分支不再把深市 `000001` 误判成 `sh000001` 上证指数。
- 🎯 **多 Agent 次优买点不再盲目复制理想买点**（fixes #851）— 当多智能体结果缺少独立 `secondary_buy` 时，仪表盘现在优先展示 `N/A` 而不是把 fallback 值硬拷贝成与 `ideal_buy` 完全相同，减少误导性的双买点展示。
- 🧩 **Tushare 初始化不再强依赖本地 SDK 包** — `TushareFetcher` 现在直接使用内置 HTTP client 访问 Tushare Pro，不再在启动阶段先 `import tushare` 才能初始化；修复了 Docker、桌面打包或环境重建后因缺少 `tushare` 包而提前报 `No module named 'tushare'` 的问题，并补充对应回归测试。
- ⚙️ **`daily_analysis` 工作流补齐 `DEEPSEEK_API_KEY` 映射** — GitHub Actions 每日分析工作流现在会正确透传 `DEEPSEEK_API_KEY`，避免云端任务配置了密钥却在运行时拿不到对应环境变量。
- 🖥️ **历史列表过长股票名称截断与悬停展示**（fixes #815）— 历史列表中过长的股票名称, 现在会按字符类型自动截断（英文15/中文8/混合10字符），默认显示截断结果，悬停时展示完整名称；解决 1920x1080 分辨率下股票名称与右侧状态标签文字重叠的问题。新增 `stockName.ts` 工具函数并补充对应测试。

### 文档

- 🧾 **README 捐赠入口更新为小红书二维码** — README 及中英文说明中的赞助入口更新为小红书二维码素材，保持展示口径一致。

## [3.10.1] - 2026-03-24

### 新功能

- 🔔 **Web 端分析推送通知开关**（#808）— 首页分析按钮旁新增「推送通知」复选框，默认勾选；取消勾选时本次分析不发送 Telegram/企业微信等推送。API `POST /api/v1/analysis/analyze` 新增 `notify` 字段（`bool`，默认 `true`），不传时行为与修改前一致，Bot 和定时任务不受影响。

### 改进

- 🖥️ **问股 / 回测页面布局与壳层协同优化** — 统一 Chat / Backtest 页面容器、共享 UI 状态和跟随问答交互路径，移除部分硬编码高度限制，让导航框架内的填充与滚动行为更连贯。
- 🎨 **全局视觉与共享组件继续收敛** — Light theme 引入动态 HSL 阴影体系，统一侧边栏激活态、告警组件对比度和聊天气泡样式，并把部分零散内联样式收口为语义化 CSS 变量，提升一致性与可维护性。

### 修复

- 🖼️ **系统设置智能导入文件选择恢复** — 修复了“系统设置 > 基础设置 > 智能导入”模块中 “选择图片 / 选择文件” 两个按钮点击无响应的问题。
- 🖥️ **移动端滚动与交互层级修复** — 解决主题切换菜单在移动端被主内容遮挡的 z-index 冲突，并恢复首页长报告场景下的正常纵向滚动，不影响其他页面现有滚动行为。
- 🧾 **Markdown 纯文本复制清洗增强** — 改进纯文本导出算法，复制分析报告时会更稳定地清除表格分隔符等 Markdown 痕迹，提升分享和归档内容的纯净度。
- 🧠 **Trading philosophy injection 覆盖 legacy + Agent 全链路**（#810）— `GeminiAnalyzer`、单 Agent 模式和 skill-aware Prompt 现在共享同一套策略注入状态；只有隐式回落到内置默认 `bull_trend` 时才保留旧的趋势型提示，显式策略选择或自定义默认 skill 不再被偷偷叠加 `MA5>MA10>MA20` 多头基线。
- 🛠️ **后端 CI 依赖安装链路稳态化**（#835）— 拆分 backend gate 阶段、为依赖安装增加重试，并把 CI 用的 `litellm` 安装来源调整为更稳定的 GitHub 源，降低依赖解析抖动导致的 backend gate 偶发失败。
- 🪟 **Windows 桌面发版构建恢复 LiteLLM 安装兼容性** — `scripts/build-backend.ps1` 现在会先过滤 `requirements.txt` 中的 LiteLLM GitHub 源包，再下载对应 tag 的 zipball 到本地移除上游可选 `enterprise/` 目录后安装，绕过 Windows runner 上 Poetry 构建 wheel 时把目录误当文件打包导致的失败；同时补上 `pip install` 退出码检查，避免依赖安装失败后只在后续 `python-multipart` 校验阶段才暴露成次生报错。

### 测试

- 🧪 **问股 / 回测 / 智能导入回归覆盖补齐** — 同步更新 E2E 冒烟期望，补充 `DashboardStateBlock`、Chat 页、智能导入文件选择与相关交互回归断言，确保近期 UI 调整后的关键路径仍可稳定通过。

## [3.10.0] - 2026-03-24

### 发布亮点

- 🔎 **自动补全与索引工具扩展到三市场** — 补全索引生成链路现在同时覆盖 A 股、港股、美股，配套新增 Tushare 股票列表抓取工具与更完整的静态索引数据，让首页搜索入口从“能用”走向“更全、更稳”。
- 🖥️ **Dashboard 与报告查看体验继续收口** — 首页 Dashboard 面板、状态边界、字体层级和完整报告表格密度完成一轮统一；报告详情也补齐了 Markdown/纯文本复制与更可靠的按钮交互，减少历史报告查看与分享时的摩擦。
- 🤖 **Agent skill 与市场语义边界更清晰** — skill bundle、默认策略、回测汇总语义和兼容接口进一步收敛；同时分析 Prompt 不再默认写死 A 股上下文，美股和港股分析也能按各自市场规则生成更贴切的内容。
- ⏰ **定时与桌面配置能力更贴近真实使用场景** — 桌面端支持 `.env` 导入导出；`python main.py --schedule --stocks ...` 也不再把启动时股票快照错误带入后续计划执行，定时任务会跟随最新保存的 `STOCK_LIST`。
### 新功能

- 💾 **桌面端 `.env` 备份/恢复入口**（#754）— 桌面模式下的系统设置页新增 `导出 .env` / `导入 .env` 按钮，可直接备份当前已保存配置，或把备份文件中的键值合并恢复到当前桌面端 `.env`；导入沿用现有 `config_version` 冲突保护与运行时重载链路，不改变现有桌面端便携模式路径。
- 📊 **Tushare 股票列表获取工具** — 新增 `scripts/fetch_tushare_stock_list.py`，支持从 Tushare Pro 获取 A股、港股、美股列表信息并保存为 CSV，配有分页读取、智能限流、错误处理和进度提示；新增对应使用文档 `docs/TUSHARE_STOCK_LIST_GUIDE.md`。
- 🔎 **索引生成脚本多市场支持** — `generate_index_from_csv.py` 重构为支持 Tushare 和 AkShare 双数据源，同时覆盖 A股、港股、美股三个市场；新增按市场分类的别名映射（A股、港股常见别名，美股常用股票英文缩写）；添加 `--source` 参数切换数据源、`--test` 参数验证模式；严格过滤美股 DUMMY 记录。
- 🔎 **索引生成脚本增强** — `generate_stock_index.py` 新增 `--test`/`-t` 测试模式和 `--verbose`/`-v` 详细输出模式，添加市场分布统计，优化 JSON 输出格式。
- 📋 **首页完整报告支持双模式复制** — 历史报告详情头部新增“复制 Markdown 源码”和“复制纯文本”工具按钮；前者保留原始 Markdown 结构，后者去除常见 Markdown 格式符号，方便分享、归档和跨报告比对。复制按钮文案会跟随 `REPORT_LANGUAGE` 保持中英文一致，避免英文报告页出现中文固定文案。
- 🧩 **个股分析页补齐关联板块展示**（#669）— A 股分析写路径现在会把 `belong_boards` 一次性写入 `fundamental_context` / `fundamental_snapshot`，结构化报告详情同步新增 `belong_boards` 与 `sector_rankings` 字段，Web 个股分析页首屏可直接展示所属板块及其是否命中当日板块涨跌榜；无数据时保持 fail-open 隐藏，不影响现有分析主流程。

### 改进

- 🖥️ **Dashboard 面板统一化（PR7-2）** — 新增 `DashboardPanelHeader` 和 `DashboardStateBlock` 作为历史、报告、资讯、任务和透明度等面板的通用组件；统一了各面板标题层级、加载/空态/错误态和 CSS 变量 token。
- 🖥️ **HomePage 状态边界收口（PR7-2）** — 引入 `useHomeDashboardState` hook，集中 `stockPoolStore` 状态选取逻辑，移除 `HomePage` 中重复的本地状态派生和回调定义。
- 🧭 **Agent skill 统一到单一配置语义** — Multi-Agent runtime、API、Web chat 和配置元数据统一围绕 `skill` 概念收敛；`/api/v1/agent/skills` 成为主发现入口，`AGENT_SKILL_*` 成为主配置面，内置 skill 元数据也开始声明默认启用、排序优先级、market regime tag 等信息，减少默认策略散落在代码里的隐式耦合。
- 🔎 **自动补全索引数据更新** — 重新生成 `stocks.index.json`，涵盖 A股、港股、美股三个市场，提升自动补全覆盖率。
- 🧾 **Dashboard 字体与完整报告表格密度微调** — 收敛首页侧栏、空状态、历史操作区的字体层级，并将完整 Markdown 报告表格 `th/td` 的内边距调整到更紧凑的 4-6px 区间，让信息密度与现有 Dashboard 视觉节奏更一致。

### 修复

- ⏰ **定时模式不再锁定启动时 CLI 股票快照** — `python main.py --schedule --stocks ...` 现在不会让后续计划执行沿用启动时的旧股票列表；定时任务每次触发前都会重新读取最新保存的 `STOCK_LIST`，确保 WebUI 或 `.env` 更新后的自选股配置能参与后续推送。
- 🌍 **LLM Prompt 按股票市场动态注入上下文** — 分析链路不再把市场规则写死成 A 股；系统 Prompt 会根据股票代码识别 A 股、港股或美股，并注入对应的角色描述与交易规则提示，减少跨市场分析出现口径错位或结论失真的问题。
- 🔎 **美股自动补全复用 ticker 去重** — `generate_index_from_csv.py` 在导入 Tushare `us_basic` CSV 时会先按 `ts_code` 折叠复用的美股 ticker，优先保留更可能仍在使用的记录，避免 `stocks.index.json` 出现重复 `canonicalCode` 后让 Web 自动补全展示历史名称或提交歧义代码。
- 🧾 **Web 报告详情复制交互稳定性修复**（#749）— `ReportDetails` 中“原始分析结果 / 分析快照”的复制按钮补齐可点击层级，避免被下方 JSON 内容覆盖；两个面板的复制提示也改为各自独立，不再出现复制一个后两个按钮同时显示“已复制”的误导反馈。
- 📊 **Agent skill 回测与兼容接口语义收敛** — `get_skill_backtest_summary` 现在要求显式传入 `skill_id`，缺失时返回明确校验提示；仓库尚未持久化真实 skill 级汇总时会返回明确的 unsupported/info 响应，并保留 `normalized` 与 `*_pct` 兼容字段，避免沿用 overall 指标误导 Agent 或用户。
- 🔧 **Skill 默认选择与兼容层行为加固** — `allowed-tools` 会继续仅作为 `SKILL.md` bundle 元数据保留，不再泄露到运行时工具选择；`/api/v1/agent/strategies` 恢复旧 payload 形状；显式传入 `skills: []` 时会清空陈旧上下文；当用户明确选择策略 skill 时不再偷偷叠加默认 bull-trend，而在 `AGENT_SKILLS` 为空时则统一只回落到单一主默认 skill。

### 测试

- 🧪 **Dashboard 组件测试覆盖率扩展（PR7-2）** — 新增 `ReportNews` 和 `TaskPanel` 测试；对 `HistoryList`、`ReportDetails`、`HomePage`、`useDashboardLifecycle` 和 `stockPoolStore` 增强了断言覆盖，包括删除回退、移动端抽屉和任务生命周期等场景。
- 🧪 **多市场索引生成测试补齐** — 新增 `tests/test_generate_index_from_csv.py`，覆盖 Tushare/AkShare 双数据源解析、多市场判断、美股 DUMMY 过滤与重复 ticker 去重等核心路径。
- 🧪 **关联板块写入与 API 契约回归** — 新增 `tests/test_pipeline_related_boards.py`，并补充分析历史与分析接口契约测试，确保 `belong_boards` / `sector_rankings` 只做增量扩展且保持 fail-open。
- 🧪 **定时模式股票列表语义回归测试** — 新增 `tests/test_main_schedule_mode.py`，覆盖定时模式忽略启动时 `--stocks` 快照、单次运行仍保留 CLI 股票覆盖的边界场景。

### 文档

- 📘 **新增 Tushare 股票列表工具文档** — 新增 `docs/TUSHARE_STOCK_LIST_GUIDE.md`，说明股票列表抓取工具的使用方法、数据格式和常见问题。
- 🌍 **补齐定时模式与关联板块的双语说明** — `docs/full-guide.md` / `docs/full-guide_EN.md` 现在明确说明 scheduled mode 会在每次执行前重新读取 `STOCK_LIST`，并同步补充个股关联板块展示能力说明，减少配置预期偏差。
- 🧭 **调整 Agent 术语兼容文案** — README、双语文档、设置页与问股界面继续以“策略”作为用户入口主称呼，同时补充 `skill` 作为内部统一命名，降低迁移期理解成本。

## [3.9.0] - 2026-03-20

### 发布亮点

- 🤖 **模型链路与报告语言更灵活** — Agent 现在可以通过 `AGENT_LITELLM_MODEL` 独立选择模型链路，普通分析与 Agent 报告也可通过 `REPORT_LANGUAGE=zh|en` 输出统一语言，减少“英文内容 + 中文壳子”这类混排问题，并允许团队分别权衡主分析与 Agent 的成本、速度和能力。
- 🔎 **首页分析体验完成一轮闭环优化** — 首页新增 A 股自动补全，支持代码、中文名、拼音和别名检索；同时 Dashboard 状态收口到统一 store，历史、报告、新闻与 Markdown 抽屉的交互更稳定，“Ask AI” 追问也会优先携带当前报告上下文。
- 💬 **通知与检索能力继续外扩** — 新增 Slack 一等通知渠道；SearXNG 在未配置自建实例时可以自动发现公共实例并按受控轮询降级；Tavily 时效新闻链路修复后，严格时效过滤不再错误丢光有效结果。
- 💼 **持仓与市场复盘链路更稳** — A 股 market review 可选接入 TickFlow 强化指数与涨跌统计；持仓账本写入改为串行化以缩小并发超卖窗口；汇率刷新入口和禁用态提示也更加清晰，减少用户误判。

### 新功能

- 🔎 **Web 股票自动补全 MVP** — 首页分析输入框新增本地索引驱动的自动补全，支持股票代码、中文名、拼音和别名匹配；选中候选后会提交 canonical code，并透传 `stock_name`、`original_query`、`selection_source` 到分析请求、任务状态和 SSE 事件；索引加载失败时自动退回旧输入模式，不阻断原有提交流程。同步补充了静态索引加载器、索引生成脚本和前后端契约测试。分阶段进行开发，第一阶段仅支持 A 股。
- 💬 **Slack 一等通知渠道** — 新增 Slack 原生通知支持，同时支持 Bot Token 和 Incoming Webhook 两种接入方式；同时配置时优先使用 Bot API，确保文本与图片发送到同一频道；Bot Token 模式支持图片上传（raw body POST，不使用 multipart）；新增 `SLACK_BOT_TOKEN`、`SLACK_CHANNEL_ID`、`SLACK_WEBHOOK_URL` 配置项，GitHub Actions 工作流同步补齐对应 Secrets 传递。
- 🌍 **报告输出语言可配置**（Issue #758）— 新增 `REPORT_LANGUAGE=zh|en`，默认 `zh`；语言设置会同步注入普通分析与 Agent Prompt，并覆盖 Markdown/Jinja 模板、通知 fallback、历史/API `report_language` 元数据及 Web 报告页固定文案，避免“英文内容 + 中文壳子”的混合输出。
- 🚀 **Agent 与普通分析模型解耦**（Issue #692）— 新增 `AGENT_LITELLM_MODEL`（留空继承 `LITELLM_MODEL`，无前缀按 `openai/<model>` 归一）；Agent 执行链路与 `/api/v1/agent/models` 的 `is_primary/is_fallback` 标记改为基于 Agent 实际模型链路；系统配置与启动期校验补齐 `AGENT_LITELLM_MODEL` 的 `unknown_model/missing_runtime_source` 检查；Web 设置页新增 Agent 主模型选择并与渠道模式运行时配置同步。
- 🔎 **SearXNG 公共实例自动发现与受控轮询**（#752）— 新增 `SEARXNG_PUBLIC_INSTANCES_ENABLED`，在未配置 `SEARXNG_BASE_URLS` 时默认从 `searx.space` 拉取公共实例列表，并按受控轮询顺序选择实例；同次请求内遇到超时、连接错误、HTTP 非 200 或无效 JSON 会自动切换到下一个实例。已配置自建实例的用户保持原有优先级与语义不变；`daily_analysis` GitHub Actions 工作流也已支持显式透传该开关并在启动日志中展示当前状态。
- 📈 **TickFlow market review enhancement** (#632) — 新增可选 `TICKFLOW_API_KEY`；配置后，A 股大盘复盘的主要指数行情优先尝试 TickFlow；若当前 TickFlow 套餐支持标的池查询，市场涨跌统计也会优先尝试 TickFlow。失败或权限不足时立即回退到现有 `AkShare / Tushare / efinance` 链路；板块涨跌榜回退顺序保持不变。接入层同时适配了真实 SDK 契约：主指数查询按单次请求上限分批拉取，并将 TickFlow 返回的比例型 `change_pct` / `amplitude` 统一转换为项目内部的百分比口径。

### 改进

- **Dashboard state slice and workspace closure** — moved Home / Dashboard state into `stockPoolStore`, consolidated history selection, report loading, task syncing, polling refresh, and markdown drawer handling under a single state slice.
- **Dashboard panel standardization** — kept the current dashboard layout contract stable while unifying history, report, news, and markdown presentation with shared tokens, standardized states, and bounded in-panel scrolling for the history list.
- **Dashboard-to-chat follow-up bridge** — routed “Ask AI” follow-ups through report-context hydration instead of direct cross-page state coupling, while keeping chat sends usable when enriched history context is still loading.
- 💼 **持仓账本并发写入串行化**（#742）— 持仓源事件写入/删除现在会在 SQLite 下先获取串行化写锁，减少并发卖出把超售流水写入账本的窗口；直接持仓写接口在锁竞争时返回 `409 portfolio_busy`，CSV 导入保持逐条提交并把 busy 计入 `failed_count`。
- 💱 **持仓页汇率手动刷新入口补齐**（#748）— Web `/portfolio` 页面现在会在“汇率状态”卡片中展示“刷新汇率”按钮，直接调用现有 `POST /api/v1/portfolio/fx/refresh` 接口；刷新后会仅重载快照与风险数据，并以内联摘要反馈“已更新 / 仍 stale / 刷新失败”的结果，减少用户对 `fxStale` 长时间停留的误解。

### 修复

- 🔎 **Web 自动补全 Enter 提交语义修正** — 股票自动补全在搜索命中候选时不再默认高亮第一项；候选列表展开但用户尚未用方向键或鼠标明确选中时，按 Enter 会继续提交原始输入，避免手动输入被第一条候选静默覆盖。
- 🌍 **补齐 `REPORT_LANGUAGE` 启动解析与历史展示本地化边界** — `Config` 在启动时继续遵循“真实环境变量优先、`.env` 兜底”的既有语义，并在两者冲突时输出显式告警，减少 `REPORT_LANGUAGE` 来源不清带来的误判；同时 `/api/v1/history/{id}` 英文详情响应会同步本地化 `sentiment_label`，历史 Markdown 也会正确识别英文 `bias_status` 的风险等级 emoji，避免出现 `乐观` 或 `🚨Safe` 这类中英混排/误报展示。
- 📰 **Tavily 时效新闻检索发布时间映射修复**（#782）— Tavily 在股票新闻和严格时效的情报维度中现在会显式使用 `topic="news"`，并兼容 `published_date` / `publishedDate` 两种发布时间字段；修复了 Tavily 明明返回结果却在后续硬过滤阶段被全部记为 `drop_unknown` 丢弃的问题，同时将机构分析、业绩预期、行业分析等分析型维度恢复为宽源搜索，不再被统一压缩成新闻模式。
- 💱 **持仓页汇率刷新禁用语义修正**（#772）— 当 `PORTFOLIO_FX_UPDATE_ENABLED=false` 时，`POST /api/v1/portfolio/fx/refresh` 现在会返回显式 `refresh_enabled=false` 与 `disabled_reason`，Web `/portfolio` 页面会明确提示“汇率在线刷新已被禁用”，不再误报“当前范围无可刷新的汇率对”。
- 🤖 **Agent timeout and config hardening** — `AGENT_ORCHESTRATOR_TIMEOUT_S` now also protects the legacy single-agent ReAct loop, parallel tool batches stop waiting once the remaining budget is exhausted, and invalid numeric `.env` values fall back to safe defaults with warnings instead of crashing startup.
- 🌐 **CORS wildcard + credentials compatibility** — `CORS_ALLOW_ALL=true` no longer combines `allow_origins=["*"]` with credentialed requests, avoiding browser-side cross-origin failures in demo/development setups.
- 🧭 **Unavailable Agent settings hidden from Web UI** — Deep Research / Event Monitor controls are now treated as compatibility-only metadata in the current branch and are removed from the Settings page to avoid exposing non-functional toggles.

### 文档

- 新增 Ollama 本地模型配置说明，同步更新 `README.md` 与 `docs/README_EN.md`（Fixes #690）
- 完善 Ollama 配置说明：`docs/full-guide.md` / `docs/full-guide_EN.md` 环境变量表与 Note 补充 `OLLAMA_API_BASE`，避免英文用户误以为 Ollama 不能作为独立配置入口；合并重复的 `OLLAMA_API_BASE` 条目为单一条目
- 明确文档同步治理边界：补充 `README.md`、专题文档、双语文档与交付说明之间的默认同步规则，减少后续文档漂移

## [3.8.0] - 2026-03-17

### 发布亮点

- 🎨 **Web 界面完成一轮骨架升级** — 新的 App Shell、侧边导航、主题能力、登录与系统设置流程已经串成统一体验，桌面端加载背景也完成对齐。
- 📈 **分析上下文继续补强** — 美股新增社交舆情情报，A 股补齐财报与分红结构化上下文，Tushare 新接入筹码分布和行业板块涨跌数据。
- 🔒 **运行稳定性与配置兼容性提升** — 退出登录会立即让旧会话失效，定时启动兼容旧配置，运行中的 `MAX_WORKERS` 调整和新闻时效窗口反馈更清晰。
- 💼 **持仓纠错链路更完整** — 超售会被前置拦截，错误交易/资金流水/公司行为可以直接删除回滚，便于修复脏数据。

### 新功能

- 📱 **美股社交舆情情报** — 新增 Reddit / X / Polymarket 社交媒体情绪数据源，为美股分析提供实时社交热度、情绪评分和提及量等补充指标；完全可选，仅在配置 `SOCIAL_SENTIMENT_API_KEY` 后对美股生效。
- 📊 **A 股财报与分红结构化增强**（Issue #710）— `fundamental_context.earnings.data` 新增 `financial_report` 与 `dividend` 字段；分红统一按“仅现金分红、税前口径”计算，并补充 `ttm_cash_dividend_per_share` 与 `ttm_dividend_yield_pct`；分析/历史 API 的 `details` 追加 `financial_report`、`dividend_metrics` 可选字段，保持 fail-open 与向后兼容。
- 🔍 **接入 Tushare 筹码与行业板块接口** — 新增筹码分布、行业板块涨跌数据获取能力，并统一纳入配置化数据源优先级；默认按上海时间区分盘中/盘后交易日取数，优先使用 Tushare 同花顺接口，必要时降级到东财。
- 🧱 **Web UI 基础骨架升级** — 重建共享设计令牌与通用组件，新增 App Shell、Theme Provider、侧边导航，并同步调整 Electron 加载背景，为 Web / Desktop 的统一体验打底。
- 🔐 **登录与系统设置流程重做** — 重构 Login、Settings 与 Auth 管理流程，补上显式的认证 setup-state 处理，并让 Web 端与运行时认证配置 API 行为对齐。
- 🧪 **前端回归与冒烟覆盖补强** — 新增并扩展登录、首页、聊天、移动端 Shell、设置页、回测入口等关键路径的组件测试与 Playwright smoke coverage。

### 变更

- 🧭 **页面接入新 Shell 布局契约** — Home、Chat、Settings、Backtest 已统一接入新的页面容器、抽屉和滚动约定，降低 UI 迁移期间的页面行为不一致。
- 💾 **设置页状态同步更稳** — 优化草稿保留、直接保存同步与冲突处理，减少模块级保存后前后端配置状态不一致的问题。
- 🎭 **登录页视觉基线回归** — 登录页恢复到既有 `006` 分支的视觉基线，同时保留新的认证状态逻辑和统一表单交互模型。
- 🏛️ **AI 协作治理资产加固** — 收敛并加强 `AGENTS.md`、`CLAUDE.md`、Copilot 指令和校验脚本的一致性约束，降低治理资产长期漂移风险。

### Added

- **Web UI foundation refresh** — rebuilt shared design tokens and common primitives, introduced the app shell, theme provider, sidebar navigation, and Electron loading background alignment for the upgraded desktop/web experience
- **Settings and auth workflow overhaul** — rebuilt the Login, Settings, and Auth management flows, added explicit auth setup-state handling, and aligned the Web UI with the runtime auth configuration APIs
- **UI regression coverage and smoke checks** — expanded targeted frontend tests and added Playwright smoke coverage for login, home, chat, mobile shell, settings, and backtest entry flows

### Changed

- **Shell-driven page integration** — aligned Home, Chat, Settings, and Backtest with the new shell layout contract so routing, drawer behavior, and page-level scrolling are consistent during the UI migration
- **Settings state consistency** — refined draft preservation, direct-save synchronization, and conflict handling so module-level saves no longer leave the page out of sync with backend config state
- **Login visual baseline** — restored the login page visual treatment to the established `006` branch baseline while keeping the newer auth-state logic and unified form interaction model

### 修复

- ⏰ **定时启动立即执行兼容旧配置**（Issue #726）— `SCHEDULE_RUN_IMMEDIATELY` 未设置时会回退读取 `RUN_IMMEDIATELY`，修复升级后旧 `.env` 在定时模式下的兼容性问题；同时澄清 `.env.example` / README 中两个配置项的适用范围，并注明 Outlook / Exchange 强制 OAuth2 暂不支持。
- 🧵 **运行期 `MAX_WORKERS` 配置生效与可解释性增强**（#633）— 修复异步分析队列未按 `MAX_WORKERS` 同步的问题；新增任务队列并发 in-place 同步机制（空闲即时生效、繁忙延后），并在设置保存反馈与运行日志中明确输出 `profile/max/effective`，减少“参数未生效”误解。
- 🔐 **退出登录立即失效现有会话** — `POST /api/v1/auth/logout` 现在会轮换 session secret，避免旧 cookie 在退出后仍可继续访问受保护接口；同浏览器标签页和并发页面会被同步登出。认证开启时，该接口也不再属于匿名白名单，未登录请求会返回 `401`，避免匿名请求触发全局 session 失效。
- 🧮 **Tushare 板块/筹码调用限流与跨日缓存修复** — 新增的 `trade_cal`、行业板块排行、筹码分布链路统一接入 `_check_rate_limit()`；交易日历缓存改为按自然日刷新，避免服务跨天运行后继续沿用旧交易日判断取数日期。
- 💼 **持仓超售拦截与错误流水恢复**（#718）— `POST /api/v1/portfolio/trades` 现在会在写入前校验可卖数量，超售返回 `409 portfolio_oversell`；持仓页新增交易 / 资金流水 / 公司行为删除能力，删除后会同步失效仓位缓存与未来快照，便于从错误流水中直接恢复。
- 📧 **邮件中文发件人名编码**（#708）— 邮件通知现在会对包含中文的 `EMAIL_SENDER_NAME` 自动做 RFC 2047 编码，并在异常路径补充 SMTP 连接清理，修复 GitHub Actions / QQ SMTP 下 `'ascii' codec can't encode characters` 导致的发送失败。
- 🐛 **港股 Agent 实时行情去重与快速路由** — 统一 `HK01810` / `1810.HK` / `01810` 等港股代码归一规则；港股实时行情改为直接走单次 `akshare_hk` 路径，避免按 A 股 source priority 重复触发同一失败接口；Agent 运行期对显式 `retriable=false` 的工具失败增加短路缓存，减少同轮分析中的重复失败调用。
- 📰 **新闻时效硬过滤与策略分窗**（#697）— 新增 `NEWS_STRATEGY_PROFILE`（`ultra_short/short/medium/long`）并与 `NEWS_MAX_AGE_DAYS` 统一计算有效窗口；搜索结果在返回后执行发布时间硬过滤（时间未知剔除、超窗剔除、未来仅容忍 1 天），并在历史 fallback 链路追加相同约束，避免旧闻再次进入“最新动态/风险警报”。

### 文档

- ☁️ **新增云服务器 Web 界面部署与访问教程**（Fixes #686）— 补充从云端部署到外部访问的落地说明，降低远程自托管门槛。
- 🌍 **补齐英文文档索引与协作文档** — 新增英文文档索引、贡献指南、Bot 命令文档，并补充中英双语 issue / PR 模板，方便中英文协作与外部贡献者理解项目入口。
- 🏷️ **本地化 README 补充 Trendshift badge** — 在多语言 README 中同步补上新版能力入口标识，减少中英文说明面不一致。

## [3.7.0] - 2026-03-15

### 新功能

- 💼 **持仓管理 P0 全功能上线**（#677，对应 Issue #627）
  - **核心账本与快照闭环**：新增账户、交易、现金流水、企业行为、持仓缓存、每日快照等核心数据模型与 API 端点；支持 FIFO / AVG 双成本法回放；同日事件顺序固定为 `现金 → 企业行为 → 交易`；持仓快照写入采用原子事务。
  - **券商 CSV 导入**：支持华泰 / 中信 / 招商首批适配，含列名别名兼容；两阶段接口（解析预览 + 确认提交）；`trade_uid` 优先、key-field hash 兜底的幂等去重；前导零股票代码完整保留。
  - **组合风险报告**：集中度风险（Top Positions + A 股板块口径）、历史回撤监控（支持回填缺失快照）、止损接近预警；多币种统一换算 CNY 口径；汲取失败时回退最近成功汇率并标记 stale。
  - **Web 持仓页**（`/portfolio`）：组合总览、持仓明细、集中度饼图、风险摘要、全组合 / 单账户切换；手工录入交易 / 资金流水 / 企业行为；内嵌账户创建入口；CSV 解析 + 提交闭环与券商选择器。
  - **Agent 持仓工具**：新增 `get_portfolio_snapshot` 数据工具，默认紧凑摘要，可选持仓明细与风险数据。
  - **事件查询 API**：新增 `GET /portfolio/trades`、`GET /portfolio/cash-ledger`、`GET /portfolio/corporate-actions`，支持日期过滤与分页。
  - **可扩展 Parser Registry**：应用级共享注册，支持运行时注册新券商；新增 `GET /portfolio/imports/csv/brokers` 发现接口。

- 🎨 **前端设计系统与原子组件库**（#662）
  - 引入渐进式双主题架构（HSL 变量化设计令牌），清理历史 Legacy CSS；重构 Button / Card / Badge / Collapsible / Input / Select 等 20+ 核心组件；新增 `clsx` + `tailwind-merge` 类名合并工具；提升历史记录、LLM 配置等页面可读性。

- ⚡ **分析 API 异步契约与启动优化**（#656）
  - 规范 `POST /api/v1/analysis/analyze` 异步请求的返回契约；优化服务启动辅助逻辑；修复前端报告类型联合定义与后端响应对齐问题。

### 修复

- 🔔 **Discord 环境变量向后兼容**（#659）：运行时新增 `DISCORD_CHANNEL_ID` → `DISCORD_MAIN_CHANNEL_ID` 的 fallback 读取；历史配置用户无需修改即可恢复 Discord Bot 通知；全部相关文档与 `.env.example` 对齐。
- 🔧 **GitHub Actions Node 24 升级**（#665）：将所有 GitHub 官方 actions 升级至 Node 24 兼容版本，消除 CI 日志中的 Node.js 20 deprecation warning（影响 2026-06-02 强制升级窗口）。
- 📅 **持仓页默认日期本地化**：手工录入表单默认日期改用本地时间（`getFullYear/Month/Date`），修复 UTC-N 时区用户在当天晚间出现日期偏移的问题。
- 🔁 **CSV 导入去重逻辑加固**：dedup hash 纳入行序号作为区分因子，确保同字段合法分笔成交不被误折叠；同时在 `trade_uid` 存在时也持久化 hash，防止混合来源重复写入。

### 变更

- `POST /api/v1/portfolio/trades` 在同账户内 `trade_uid` 冲突时返回 `409`。
- 持仓风险响应新增 `sector_concentration` 字段（增量扩展），原有 `concentration` 字段保持不变。
- 分析 API `analyze` 接口异步行为契约文档化；前端报告类型联合更新。

### 测试

- 新增持仓核心服务测试（FIFO / AVG 部分卖出、同日事件顺序、重复 `trade_uid` 返回 409、快照 API 契约）。
- 新增 CSV 导入幂等性、合法分笔成交不误去重、去重边界、风险阈值边界、汇率降级行为测试。
- 新增 Agent `get_portfolio_snapshot` 工具调用测试。
- 新增分析 API 异步契约回归测试。

## [3.6.0] - 2026-03-14

### Added
- 📊 **Web UI Design System** — implemented dual-theme architecture and terminal-inspired atomic UI components
- 📊 **UI Components Refactoring** — integrated `clsx` and `tailwind-merge` for robust class composition across Web UI

- 🗑️ **History batch deletion** — Web UI now supports multi-selection and batch deletion of analysis history; added `POST /api/v1/history/batch-delete` endpoint and `ConfirmDialog` component.
- 🔐 **Auth settings API** — new `POST /api/v1/auth/settings` endpoint to enable or disable Web authentication at runtime and set the initial admin password when needed
- openclaw Skill 集成指南 — 新增 [docs/openclaw-skill-integration.md](openclaw-skill-integration.md)，说明如何通过 openclaw Skill 调用 DSA API
- ⚙️ **LLM channel protocol/test UX** — `.env` and Web settings now share the same channel shape (`LLM_CHANNELS` + `LLM_<NAME>_PROTOCOL/BASE_URL/API_KEY/MODELS/ENABLED`); settings page adds per-channel connection testing, primary/fallback/vision model selection, and protocol-aware model prefixing
- 🤖 **Agent architecture Phase 0+1** — shared protocols (`AgentContext`, `AgentOpinion`, `StageResult`), extracted `run_agent_loop()` runner, `AGENT_ARCH` switch (`single`/`multi`), config registry entries
- 🔍 **Bot NL routing** — two-layer natural-language routing: cheap regex pre-filter (stock codes + finance keywords) → lightweight LLM intent parsing; controlled by `AGENT_NL_ROUTING=true`; supports multi-stock and strategy extraction
- 💬 **`/ask` multi-stock analysis** — comma or `vs` separated codes (max 5), parallel thread execution with 150s timeout (preserves partial results), Markdown comparison summary table at top
- 📋 **`/history` command** — per-user session isolation via `{platform}_{user_id}:{scope}` format (colon delimiter prevents prefix collision); lists both `/chat` and `/ask` sessions; view detail or clear
- 📊 **`/strategies` command** — lists available strategy YAML files grouped by category (趋势/形态/反转/框架) with ✅/⬜ activation status
- 🔧 **Backtest summary tools** — `get_strategy_backtest_summary` and `get_stock_backtest_summary` registered as read-only Agent tools
- ⚙️ **Agent auto-detection** — `is_agent_available()` auto-detects from `LITELLM_MODEL`; explicit `AGENT_MODE=true/false` takes full precedence
- 🏗️ **Multi-Agent orchestrator (Phase 2)** — `AgentOrchestrator` with 4 modes (`quick`/`standard`/`full`/`strategy`); drop-in replacement for `AgentExecutor` via `AGENT_ARCH=multi`; `BaseAgent` ABC with tool subset filtering, cached data injection, and structured `AgentOpinion` output
- 🧩 **Specialised agents (Phase 2-4)** — `TechnicalAgent` (8 tools, trend/MA/MACD/volume/pattern analysis), `IntelAgent` (news & sentiment, risk flag propagation), `DecisionAgent` (synthesis into Decision Dashboard JSON), `RiskAgent` (7 risk categories, two-level severity with soft/hard override)
- 📈 **Strategy system (Phase 3)** — `StrategyAgent` (per-strategy evaluation from YAML skills), `StrategyRouter` (rule-based regime detection → strategy selection), `StrategyAggregator` (weighted consensus with backtest performance factor)
- 🔬 **Deep Research agent (Phase 5)** — `ResearchAgent` with 3-phase approach (decompose → research sub-questions → synthesise report); token budget tracking; new `/research` bot command with aliases (`/深研`, `/deepsearch`)
- 🧠 **Memory & calibration (Phase 6)** — `AgentMemory` with prediction accuracy tracking, confidence calibration (activates after minimum sample threshold), strategy auto-weighting based on historical win rate
- 📊 **Portfolio Agent (Phase 7)** — `PortfolioAgent` for multi-stock portfolio analysis (position sizing, sector concentration, correlation risk, cross-market linkage, rebalance suggestions)
- 🔔 **Event-driven alerts (Phase 7)** — `EventMonitor` with `PriceAlert`, `VolumeAlert`, `SentimentAlert` rules; async checking, callback notifications, serializable persistence
- ⚙️ **New config entries** — `AGENT_ORCHESTRATOR_MODE`, `AGENT_RISK_OVERRIDE`, `AGENT_DEEP_RESEARCH_BUDGET`, `AGENT_MEMORY_ENABLED`, `AGENT_STRATEGY_AUTOWEIGHT`, `AGENT_STRATEGY_ROUTING` — all registered in `config.py` + `config_registry.py` (WebUI-configurable)

### Changed
- 🔐 **Auth password state semantics** — stored password existence is now tracked independently from auth enablement; when auth is disabled, `/api/v1/auth/status` returns `passwordSet=false` while preserving the saved password for future re-enable
- 🔐 **Auth settings re-enable hardening** — re-enabling auth with a stored password now requires `currentPassword`, and failed session creation rolls back the auth toggle to avoid lockout
- ♻️ **AgentExecutor refactored** — `_run_loop` delegates to shared `runner.run_agent_loop()`; removed duplicated serialization/parsing/thinking-label code
- ♻️ **Unified agent switch** — Bot, API, and Pipeline all use `config.is_agent_available()` instead of divergent `config.agent_mode` checks
- 📖 **README.md** — expanded Bot commands section (ask/chat/strategies/history), added NL routing note, updated agent mode description
- 📖 **.env.example** — added `AGENT_ARCH` and `AGENT_NL_ROUTING` configuration documentation
- 🔌 **Analysis API async contract** — `POST /api/v1/analysis/analyze` now documents distinct async `202` payloads for single-stock vs batch requests, and `report_type=full` is treated consistently with the existing full-report behavior

### Fixed
- 🐛 **Analysis API blank-code guardrails** — `POST /api/v1/analysis/analyze` now drops whitespace-only entries before batch enqueue and returns `400` when no valid stock code remains
- 🐛 **Bare `/api` SPA fallback** — unknown API paths now return JSON `404` consistently for both `/api/...` and the exact `/api` path
- 🎮 **Discord channel env compatibility** — runtime now accepts legacy `DISCORD_CHANNEL_ID` as a fallback for `DISCORD_MAIN_CHANNEL_ID`, and the docs/examples now use the same variable name as the actual workflow/config implementation
- 🐛 **Session secret rotation on Windows** — use atomic replace so auth toggles invalidate existing sessions even when `.session_secret` already exists
- 🐛 **Auth toggle atomicity** — persist `ADMIN_AUTH_ENABLED` before rotating session secret; on rotation failure, roll back to the previous auth state
- 🔧 **LLM runtime selection guardrails** — YAML 模式下渠道编辑器不再覆盖 `LITELLM_MODEL` / fallback / Vision；系统配置校验补上全部渠道禁用后的运行时来源检查，并修复 `vertexai/...` 这类协议别名模型被重复加前缀的问题
- 🐛 **Multi-stock `/ask` follow-up regressions** — portfolio overlay now shares the same timeout budget as the per-stock phase and is skipped on timeout instead of blocking the bot reply; `/history` now stores the readable per-stock summary instead of raw dashboard JSON; condensed multi-stock output now renders numeric `sniper_points` values
- 🐛 **Decision dashboard enum compatibility** — multi-agent `DecisionAgent` now keeps `decision_type` within the legacy `buy|hold|sell` contract and normalizes stray `strong_*` outputs before risk override, pipeline conversion, and downstream统计/通知汇总
- 🛟 **Multi-Agent partial-result fallback** — `IntelAgent` now caches parsed intel for downstream reuse, shared JSON parsing tolerates lightly malformed model output, and the orchestrator preserves/synthesizes a minimal dashboard on timeout or mid-pipeline parse failure instead of always collapsing to `50/观望/未知`
- 🐛 **Shared LiteLLM routing restored** — bot NL intent parsing and `ResearchAgent` planning/synthesis now reuse the same LiteLLM adapter / Router / fallback / `api_base` injection path as the main Agent flow, so `LLM_CHANNELS` / `LITELLM_CONFIG` / OpenAI-compatible deployments behave consistently
- 🐛 **Bot chat session backward compatibility** — `/chat` now keeps using the legacy `{platform}_{user_id}` session id when old history already exists, and `/history` can still list / view / clear those pre-migration sessions alongside the new `{platform}_{user_id}:chat` format
- 🐛 **EventMonitor unsupported rule rejection** — config validation/runtime loading now reject or skip alert types the monitor cannot actually evaluate yet, so schedule mode no longer silently accepts permanent no-op rules
- 🐛 **P0 基本面聚合稳定性修复** (#614) — 修复 `get_stock_info` 板块语义回归（新增 `belong_boards` 并保留 `boards` 兼容别名）、引入基本面上下文精简返回以控制 token、为基本面缓存增加最大条目淘汰，并补齐 ETF 总体状态聚合与 NaN 板块字段过滤，保证 fail-open 与最小入侵。
- 🔧 **GitHub Actions 搜索引擎环境变量补充** — 工作流新增 `MINIMAX_API_KEYS`、`BRAVE_API_KEYS`、`SEARXNG_BASE_URLS` 环境变量映射，使 GitHub Actions 用户可配置 MiniMax、Brave、SearXNG 搜索服务（此前 v3.5.0 已添加 provider 实现但缺少工作流配置）
- 🤖 **Multi-Agent runtime consistency** — `AGENT_MAX_STEPS` now propagates to each orchestrated sub-agent; added cooperative `AGENT_ORCHESTRATOR_TIMEOUT_S` budget to stop overlong pipelines before they cascade further
- 🔌 **Multi-Agent feature wiring** — `AGENT_RISK_OVERRIDE` now actively downgrades final dashboards on hard risk findings; `AGENT_MEMORY_ENABLED` now injects recent analysis memory + confidence calibration into specialised agents; multi-stock `/ask` now runs `PortfolioAgent` to add portfolio-level allocation and concentration guidance
- 🔔 **EventMonitor runtime wiring** — schedule mode can now load alert rules from `AGENT_EVENT_ALERT_RULES_JSON`, poll them at `AGENT_EVENT_MONITOR_INTERVAL_MINUTES`, and send triggered alerts through the existing notification service
- 🛠️ **Follow-up stability fixes** — multi-stock `/ask` now falls back to usable text output when dashboard JSON parsing fails; EventMonitor skips semantically invalid rules instead of aborting schedule startup; background alert polling now runs independently of the main scheduled analysis loop
- 🧪 **Multi-Agent regression coverage** — added orchestrator execution tests for `run()`, `chat()`, critical-stage failure, graceful degradation, and timeout handling
- 🧹 **PortfolioAgent cleanup** — `post_process()` now reuses shared JSON parsing and removed stale unused imports
- 🚦 **Bot async dispatch** — `CommandDispatcher` now exposes `dispatch_async()`; NL intent parsing and default command execution are offloaded from the event loop, DingTalk stream awaits async handlers directly, and Feishu stream processing is moved off the SDK callback thread
- 🌐 **Async webhook handler** — new `handle_webhook_async()` function in `bot/handler.py` for use from async contexts (e.g. FastAPI); calls `dispatch_async()` directly without thread bridging
- 🧵 **Feishu stream ThreadPoolExecutor** — replaced unbounded per-message `Thread` spawning with a capped `ThreadPoolExecutor(max_workers=8)` to prevent thread explosion under message bursts
- 🔒 **EventMonitor safety** — `_check_volume()` now safely handles `get_daily_data` returning `None` (no tuple-unpacking crash); `on_trigger` callbacks support both sync and async callables via `asyncio.to_thread`/`await`
- 🧹 **ResearchAgent dedup** — `_filtered_registry()` now delegates to `BaseAgent._filtered_registry()` instead of duplicating the filtering logic
- 🧹 **Bot trailing whitespace cleanup** — removed W291/W293 whitespace issues across `bot/handler.py`, `bot/dispatcher.py`, `bot/commands/base.py`, `bot/platforms/feishu_stream.py`, `bot/platforms/dingtalk_stream.py`
- 🐛 **Dispatcher `_parse_intent_via_llm` safety** — replaced fragile `'raw' in dir()` with `'raw' in locals()` for undefined-variable guard in `JSONDecodeError` handler
- 🐛 **筹码结构 LLM 未填写时兜底补全** (#589) — DeepSeek 等模型未正确填写 `chip_structure` 时，自动用数据源已获取的筹码数据补全，保证各模型展示一致；普通分析与 Agent 模式均生效
- 🐛 **历史报告狙击点位显示原始文本** (#452) — 历史详情页现优先展示 `raw_result.dashboard.battle_plan.sniper_points` 中的原始字符串，避免 `analysis_history` 数值列把区间、说明文字或复杂点位压缩成单个数字；保留原有数值列作为回退
- 🐛 **Session prefix collision** — user ID `123` could see sessions of user `1234` via `startswith`; fixed with colon delimiter in session_id format
- 🐛 **NL pre-filter false positives** — `re.IGNORECASE` caused `[A-Z]{2,5}` to match common English words like "hello"; removed global flag, use inline `(?i:...)` only for English finance keywords
- 🐛 **Dotted ticker in strategy args** — `_get_strategy_args()` didn't recognize `BRK.B` as a stock code, leaving it in strategy text; now accepts `TICKER.CLASS` format
- ⏱️ **efinance 长调用挂起修复** (#660) — 为所有 efinance API 调用引入 `_ef_call_with_timeout()` 包装（默认 30 秒，可通过 `EFINANCE_CALL_TIMEOUT` 配置）；使用 `executor.shutdown(wait=False)` 确保超时后不再阻塞主线程，彻底消除 81 分钟挂起问题
- 🛡️ **类型安全内容完整性检查** (#660) — `check_content_integrity()` 现在将非字符串类型的 `operation_advice` / `analysis_summary` 视为缺失字段，避免下游 `get_emoji()` 因 `dict.strip()` 崩溃
- 📄 **报告保存与通知解耦** (#660) — `_save_local_report()` 不再依赖 `send_notification` 标志触发，`--no-notify` 模式下本地报告照常保存
- 🔄 **operation_advice 字典归一化** (#660) — Pipeline 和 BacktestEngine 现在将 LLM 返回的 `dict` 格式 `operation_advice` 通过 `decision_type`（不区分大小写）映射为标准字符串，防止因模型输出格式变化导致崩溃
- 🛡️ **runner.py usage None 防护** (#660) — `response.usage` 为 `None` 时不再抛出 `AttributeError`，回退为 0 token 计数
- 📋 **orchestrator 静默失败改为日志警告** (#660) — `IntelAgent` / `RiskAgent` 阶段失败现在记录 `WARNING` 而非静默跳过，便于诊断

### Notes
- ⚠️ **Multi-worker auth toggles** — runtime auth updates are process-local; multi-worker deployments must restart/roll workers to keep auth state consistent

## [3.5.0] - 2026-03-12

### Added
- 📊 **Web UI full report drawer** (Fixes #214) — history page adds "Full Report" button to display the complete Markdown analysis report in a side drawer; new `GET /api/v1/history/{record_id}/markdown` endpoint
- 📊 **LLM cost tracking** — all LLM calls (analysis, agent, market review) recorded in `llm_usage` table; new `GET /api/v1/usage/summary?period=today|month|all` endpoint returns aggregated token usage by call type and model
- 🔍 **SearXNG search provider** (Fixes #550) — quota-free self-hosted search fallback; priority: Bocha > Tavily > Brave > SerpAPI > MiniMax > SearXNG
- 🔍 **MiniMax web search provider** — `MiniMaxSearchProvider` with circuit breaker (3 failures → 300s cooldown) and dual time-filtering; configured via `MINIMAX_API_KEYS`
- 🤖 **Agent models discovery API** — `GET /api/v1/agent/models` returns available model deployments (primary/fallback/source/api_base) for Web UI model selector
- 🤖 **Agent chat export & send** (#495) — export conversation to .md file; send to configured notification channels; new `POST /api/v1/agent/chat/send`
- 🤖 **Agent background execution** (#495) — analysis continues when switching pages; badge notification on completion; auto-cancel in-progress stream on session switch
- 📝 **Report Engine P0** — Pydantic schema validation for LLM JSON; Jinja2 templates (markdown/wechat/brief) with legacy fallback; content integrity checks with retry; brief mode (`REPORT_TYPE=brief`); history signal comparison
- 📦 **Smart import** — multi-source import from image/CSV/Excel/clipboard; Vision LLM extracts code+name+confidence; name→code resolver (local map + pinyin + AkShare); confidence-tiered confirmation
- ⚙️ **GitHub Actions LiteLLM config** — workflow supports `LITELLM_CONFIG`/`LITELLM_CONFIG_YAML` for flexible AI provider configuration
- ⚙️ **Config engine refactor & system API** (#602) — unified config registry, validation and API exposure
- 📖 **LLM configuration guide** — new `docs/LLM_CONFIG_GUIDE.md` covering 3-tier config, quick start, Vision/Agent/troubleshooting

### Fixed
- 🐛 **analyze_trend always reports No historical data** (#600) — now fetches from DB/DataFetcher instead of broken `get_analysis_context`
- 🐛 **Chip structure fallback when LLM omits it** (#589) — auto-fills from data source chip data for consistent display across models
- 🐛 **History sniper points show raw text** (#452) — prioritizes original strings over compressed numeric values
- 🐛 **GitHub Actions ENABLE_CHIP_DISTRIBUTION configurable** (#617) — no longer hardcoded, supports vars/secrets override
- 🐛 **`.env` save preserves comments and blank lines** — Web settings no longer destroys `.env` formatting
- 🐛 **Agent model discovery fixes** — legacy mode includes LiteLLM-native providers; source detection aligned with runtime; fallback deployments no longer expanded per-key
- 🐛 **Stooq US stock previous close semantics** — no longer misuses open price as previous close
- 🐛 **Stock name prefetch regression** — prioritizes local `STOCK_NAME_MAP` before remote queries
- 🐛 **AkShare limit-up/down calculation** (#555) — fixed market analysis statistics
- 🐛 **AkShare Tencent source field index & ETF quote mapping** (#579)
- 🐛 **Pytdx stock name cache pagination** (#573) — prevents cache overflow
- 🐛 **PushPlus oversized report chunking** (#489) — auto-segments long content
- 🐛 **Agent chat cancel & switch** (#495) — cancel no longer misreports as failure; fast switch no longer overwrites stream state
- 🐛 **MiniMax search status in `/status` command** (#587)
- 🐛 **config_registry duplicate BOCHA_API_KEYS** — removed duplicate dict entry that silently overwrote config

### Changed
- 🔎 **Fetcher failure observability** — logs record start/success/failure with elapsed time, failover transitions; Efinance/Akshare include upstream endpoint and classified failure categories
- ♻️ **Data source resilience & cleanup** (#602) — fallback chain optimization
- ♻️ **Image extract API response extension** — new `items` field (code/name/confidence); `codes` preserved for backward compatibility
- ♻️ **Import parse error messages** — specific failure reasons for Excel/CSV; improved logging with file type and size

### Docs
- 📖 LLM config guide refactored for clarity (#583)
- 📖 `image-extract-prompt.md` with full prompt documentation
- 📖 AkShare fallback cache TTL documentation
## [3.4.10] - 2026-03-07

### Fixed
- 🐛 **EfinanceFetcher ETF OHLCV data** (#541, #527) — switch `_fetch_etf_data` from `ef.fund.get_quote_history` (NAV-only, no OHLCV, no `beg`/`end` params) to `ef.stock.get_quote_history`; ETFs now return proper open/high/low/close/volume/amount instead of zeros; remove obsolete NAV column mappings from `_normalize_data`
- 🐛 **tiktoken 0.12.0 `Unknown encoding cl100k_base`** (#537) — pin `tiktoken>=0.8.0,<0.12.0` in requirements.txt to avoid plugin-registration regression introduced in 0.12.0
- 🐛 **Web UI API error classification** (#540) — frontend no longer treats every HTTP 400 as the same "server/network" failure; now distinguishes Agent disabled / missing params / model-tool incompatibility / upstream LLM errors / local connection failures
- 🐛 **北交所代码识别失败** (#491, #533) — 8/4/92 开头的 6 位代码现正确识别为北交所；Tushare/Akshare/Yfinance 等数据源支持 .BJ 或 bj 前缀；Baostock/Pytdx 对北交所代码显式切换数据源；避免误判上海 B 股 900xxx
- 🐛 **狙击点位解析错误** (#488, #532) — 理想买入/二次买入等字段在无「元」字时误提取括号内技术指标数字；现先截去第一个括号后内容再提取

### Added
- **Markdown-to-image for dashboard report** (#455, #535) — 个股日报汇总支持 markdown 转图片推送（Telegram、WeChat、Custom、Email），与大盘复盘行为一致
- **markdown-to-file engine** (#455) — `MD2IMG_ENGINE=markdown-to-file` 可选，对 emoji 支持更好，需 `npm i -g markdown-to-file`
- **PREFETCH_REALTIME_QUOTES** (#455) — 设为 `false` 可禁用实时行情预取，避免 efinance/akshare_em 全市场拉取
- **Stock name prefetch** (#455) — 分析前预取股票名称，减少报告中「股票xxxxx」占位符
- 📊 **分析报告模型标记** (#528, #534) — 在分析报告 meta、报告末尾、推送内容中展示 `model_used`（完整 LLM 模型名）；Agent 多轮调用时记录并展示每轮实际使用的模型（支持 fallback 切换）

### Changed
- **Enhanced markdown-to-image failure warning** (#455) — 转图失败时提示具体依赖（wkhtmltopdf 或 m2f）
- **WeChat-only image routing optimization** (#455) — 仅配置企业微信图片时，不再对完整报告做冗余转图，避免误导性失败日志
- **Stock name prefetch lightweight mode** (#455) — 名称预取阶段跳过 realtime quote 查询，减少额外网络开销

## [3.4.9] - 2026-03-06

### Added
- 🧠 **Structured config validation** — `ConfigIssue` dataclass and `validate_structured()` with severity-aware logging; `CONFIG_VALIDATE_MODE=strict` aborts startup on errors
- 🖼️ **Vision model config** — `VISION_MODEL` and `VISION_PROVIDER_PRIORITY` for image stock extraction; provider fallback (Gemini → Anthropic → OpenAI → DeepSeek) when primary fails
- 🚀 **CLI init wizard** — `python -m dsa init` 3-step interactive bootstrap (model → data source → notification), 9 provider presets, incremental merge by default
- 🔧 **Multi-channel LLM support** with visual channel editor (#494)

### Changed
- ♻️ **Vision extraction** — migrated from gemini-3 hardcode to `litellm.completion()` with configurable model and provider fallback; `OPENAI_VISION_MODEL` deprecated in favor of `VISION_MODEL`
- ♻️ **Market analyzer** — uses `Analyzer.generate_text()` for LLM calls; fixes bypass and Anthropic `AttributeError` when using non-Router path
- ♻️ **Config validation refinements** — test_env output format syncs with `validate_structured` (severity-aware ✓/✗/⚠/·); Vision key warning when `VISION_MODEL` set but no provider API key; market_analyzer test covers `generate_market_review` fallback when `generate_text` returns None
- ⚙️ **Auto-tag workflow defaults to NO tag** — only tags when commit message explicitly contains `#patch`, `#minor`, or `#major`
- ♻️ **Formatter and notification refactor** (#516)

### Fixed
- 🐛 **STOCK_LIST not refreshed on scheduled runs** — `.env` or WebUI changes to `STOCK_LIST` now hot-reload before each scheduled analysis (#529)
- 🐛 **WebUI fails to load with MIME type error** — SPA fallback route now resolves correct `Content-Type` for JS/CSS files (#520)
- 🐛 **AstrBot sender docstring misplaced** — `import time` placed before docstring in `_send_astrbot`, causing it to become dead code
- 🐛 **Telegram Markdown link escaping** — `_convert_to_telegram_markdown` escaped `[]()` characters, breaking all Markdown links in reports
- 🐛 **Duplicate `discord_bot_status` field** in Config dataclass — second declaration silently shadowed the first
- 🧹 **Unused imports** — removed `shutil`/`subprocess` from `main.py`
- 🔧 **Config validation and Vision key check** (#525)

### Docs
- 📝 Clarified GitHub Actions non-trading-day manual run controls (`TRADING_DAY_CHECK_ENABLED` + `force_run`) for Issue #461 / PR #466

## [3.4.8] - 2026-03-02

### Fixed
- 🐛 **Desktop exe crashes on startup with `FileNotFoundError`** — PyInstaller build was missing litellm's JSON data files (e.g. `model_prices_and_context_window_backup.json`). Added `--collect-data litellm` to both Windows and macOS build scripts so the files are correctly bundled in the executable.

### CI
- 🔧 Cache Electron binaries on macOS CI runners to prevent intermittent EOF download failures when fetching `electron-vX.Y.Z-darwin-*.zip` from GitHub CDN
- 🔧 Fix macOS DMG `hdiutil Resource busy` error during desktop packaging

### Docs
- 📝 Clarify non-trading-day manual run controls for GitHub Actions (`TRADING_DAY_CHECK_ENABLED` + `force_run`) (#474)

## [3.4.7] - 2026-02-28

### Added
- 🧠 **CN/US Market Strategy Blueprint System** (#395) — market review prompt injects region-specific strategy blueprints with position sizing and risk trigger recommendations

### Fixed
- 🐛 **`TRADING_DAY_CHECK_ENABLED` env var and `--force-run` for GitHub Actions** (#466)
- 🐛 **Agent pipeline preserved resolved stock names** (#464) — placeholder names no longer leak into reports
- 🐛 **Code cleanup** (#462, Fixes #422)
- 🐛 **WebUI auto-build on startup** (#460)
- 🐛 **ARCH_ARGS unbound variable** (#458)
- 🐛 **Time zone inconsistency & right panel flash** (#439)

### Docs
- 📝 Clarify potential ambiguities in code (#343)
- 📝 ENABLE_EASTMONEY_PATCH guidance for Issue #453 (#456)

## [3.4.0] - 2026-02-27

### Added
- 📡 **LiteLLM Direct Integration + Multi API Key Support** (#454, Fixes #421 #428)
  - Removed native SDKs (google-generativeai, google-genai, anthropic); unified through `litellm>=1.80.10`
  - New config: `LITELLM_MODEL`, `LITELLM_FALLBACK_MODELS`, `GEMINI_API_KEYS`, `ANTHROPIC_API_KEYS`, `OPENAI_API_KEYS`
  - Multi-key auto-builds LiteLLM Router (simple-shuffle) with 429 cooldown
  - **Breaking**: `.env` `GEMINI_MODEL` (no prefix) only for fallback; explicit config must include provider prefix

### Changed
- ♻️ **Notification Refactoring** (#435) — extracted 10 sender classes into `src/notification_sender/`

### Fixed
- 🐛 LLM NoneType crash, history API 422, sniper points extraction
- 🐛 Auto-build frontend on WebUI startup — `WEBUI_AUTO_BUILD` env var (default `true`)
- 🐛 Docker explicit project name (#448)
- 🐛 Bocha search SSL retry (#445, #446) — transient errors retry up to 3 times
- 🐛 Gemini google-genai SDK migration (Fixes #440, #444)
- 🐛 Mobile home page scrolling (Fixes #419, #433)
- 🐛 History list scroll reset (#431)
- 🐛 Settings save button false positive (fixes #417, #430)

## [3.3.22] - 2026-02-26

### Added
- 💬 **Chat History Persistence** (Fixes #400, #414) — `/chat` page survives refresh, sidebar session list
- 🎨 Project VI Assets — logo icon set, PSD, vector, banner (#425)
- 🚀 Desktop CI Auto-Release (#426) — Windows + macOS parallel builds

### Fixed
- 🐛 Agent Reasoning 400 & LiteLLM Proxy (fixes #409, #427)
- 🐛 Discord chunked sending (#413) — `DISCORD_MAX_WORDS` config
- 🐛 yfinance shared DataFrame (#412)
- 🐛 sniper_points parsing (#408)
- 🐛 Agent framework category missing (#406)
- 🐛 Date inconsistency & query id (fixes #322, #363)

## [3.3.12] - 2026-02-24

### Added
- 📈 **Intraday Realtime Technical Indicators** (Issue #234, #397) — MA calculated from realtime price, config: `ENABLE_REALTIME_TECHNICAL_INDICATORS`
- 🤖 **Agent Strategy Chat** (#367) — full ReAct pipeline, 11 YAML strategies, SSE streaming, multi-turn chat
- 📢 PushPlus Group Push — `PUSHPLUS_TOPIC` (#402)
- 📅 Trading Day Check (Issue #373, #375) — `TRADING_DAY_CHECK_ENABLED`, `--force-run`

### Fixed
- 🐛 DeepSeek reasoning mode (Issue #379, #386)
- 🐛 Agent news intel persistence (Fixes #396, #405)
- 🐛 Bare except clauses replaced with `except Exception` (#398)
- 🐛 UUID fallback for HTTP non-secure context (fixes #377, #381)
- 🐛 Docker DNS resolution (Fixes #372, #374)
- 🐛 Agent session/strategy bugs — multiple follow-up fixes for #367
- 🐛 yfinance parallel download data filtering

### Changed
- Market review strategy consistency — unified cn/us template
- Agent test assertions updated (`6 -> 11`)


## [3.2.11] - 2026-02-23

### 修复（#patch）
- 🐛 **StockTrendAnalyzer 从未执行** (Issue #357)
  - 根因：`get_analysis_context` 仅返回 2 天数据且无 `raw_data`，pipeline 中 `raw_data in context` 始终为 False
  - 修复：Step 3 直接调用 `get_data_range` 获取 90 日历天（约 60 交易日）历史数据用于趋势分析
  - 改善：趋势分析失败时用 `logger.warning(..., exc_info=True)` 记录完整 traceback

## [3.2.10] - 2026-02-22

### 新增
- ⚙️ 支持 `RUN_IMMEDIATELY` 配置项，设为 `true` 时定时任务触发后立即执行一次分析，无需等待首个定时点

### 修复
- 🐛 修复 Web UI 页面居中问题
- 🐛 修复 Settings 返回 500 错误

## [3.2.9] - 2026-02-22

### 修复
- 🐛 **ETF 分析仅关注指数走势**（Issue #274）
  - 美股/港股 ETF（如 VOO、QQQ）与 A 股 ETF 不再纳入基金公司层面风险（诉讼、声誉等）
  - 搜索维度：ETF/指数专用 risk_check、earnings、industry 查询，避免命中基金管理人新闻
  - AI 提示：指数型标的分析约束，`risk_alerts` 不得出现基金管理人公司经营风险

## [3.2.8] - 2026-02-21

### 修复
- 🐛 **BOT 与 WEB UI 股票代码大小写统一**（Issue #355）
  - BOT `/analyze` 与 WEB UI 触发分析的股票代码统一为大写（如 `aapl` → `AAPL`）
  - 新增 `canonical_stock_code()`，在 BOT、API、Config、CLI、task_queue 入口处规范化
  - 历史记录与任务去重逻辑可正确识别同一股票（大小写不再影响）

## [3.2.7] - 2026-02-20

### 新增
- 🔐 **Web 页面密码验证**（Issue #320, #349）
  - 支持 `ADMIN_AUTH_ENABLED=true` 启用 Web 登录保护
  - 首次访问在网页设置初始密码；支持「系统设置 > 修改密码」和 CLI `python -m src.auth reset_password` 重置

## [3.2.6] - 2026-02-20
### ⚠️ 破坏性变更（Breaking Changes）

- **历史记录 API 变更 (Issue #322)**
  - 路由变更：`GET /api/v1/history/{query_id}` → `GET /api/v1/history/{record_id}`
  - 参数变更：`query_id` (字符串) → `record_id` (整数)
  - 新闻接口变更：`GET /api/v1/history/{query_id}/news` → `GET /api/v1/history/{record_id}/news`
  - 原因：`query_id` 在批量分析时可能重复，无法唯一标识单条历史记录。改用数据库主键 `id` 确保唯一性
  - 影响范围：使用旧版历史详情 API 的所有客户端需同步更新

### 修复
- 修复美股（如 ADBE）技术指标矛盾：akshare 美股复权数据异常，统一美股历史数据源为 YFinance（Issue #311）
- 🐛 **历史记录查询和显示问题 (Issue #322)**
  - 修复历史记录列表查询中日期不一致问题：使用明天作为 endDate，确保包含今天全天的数据
  - 修复服务器 UI 报告选择问题：原因是多条记录共享同一 `query_id`，导致总是显示第一条。现改用 `analysis_history.id` 作为唯一标识
  - 历史详情、新闻接口及前端组件已全面适配 `record_id`
  - 新增后台轮询（每 30s）与页面可见性变更时静默刷新历史列表，确保 CLI 发起的分析完成后前端能及时同步，使用 `silent` 模式避免触发 loading 状态
- 🐛 **美股指数实时行情与日线数据** (Issue #273)
  - 修复 SPX、DJI、IXIC、NDX、VIX、RUT 等美股指数无法获取实时行情的问题
  - 新增 `us_index_mapping` 模块，将用户输入（如 SPX）映射为 Yahoo Finance 符号（如 ^GSPC）
  - 美股指数与美股股票日线数据直接路由至 YfinanceFetcher，避免遍历不支持的数据源
  - 消除重复的美股识别逻辑，统一使用 `is_us_stock_code()` 函数

### 优化
- 🎨 **首页输入栏与 Market Sentiment 布局对齐优化**
  - 股票代码输入框左缘与历史记录 glass-card 框左对齐
  - 分析按钮右缘与 Market Sentiment 外框右对齐
  - Market Sentiment 卡片向下拉伸填满格子，消除与 STRATEGY POINTS 之间的空隙
  - 窄屏时输入栏填满宽度，响应式对齐保持一致

## [3.2.5] - 2026-02-19

### 新增
- 🌍 **大盘复盘可选区域**（Issue #299）
  - 支持 `MARKET_REVIEW_REGION` 环境变量：`cn`（A股）、`us`（美股）、`both`（两者）
  - us 模式使用 SPX/纳斯达克/道指/VIX 等指数；both 模式可同时复盘 A 股与美股
  - 默认 `cn`，保持向后兼容

## [3.2.4] - 2026-02-18

### 修复
- 🐛 **统一美股数据源为 YFinance**（Issue #311）
  - akshare 美股复权数据异常，统一美股历史数据源为 YFinance
  - 修复 ADBE 等美股股票技术指标矛盾问题

## [3.2.3] - 2026-02-18

### 修复
- 🐛 **标普500实时数据缺失**（Issue #273）
  - 修复 SPX、DJI、IXIC、NDX、VIX、RUT 等美股指数无法获取实时行情的问题
  - 新增 `us_index_mapping` 模块，将用户输入（如 SPX）映射为 Yahoo Finance 符号（如 `^GSPC`）
  - 美股指数与美股股票日线数据直接路由至 YfinanceFetcher，避免遍历不支持的数据源

## [3.2.2] - 2026-02-16

### 新增
- 📊 **PE 指标支持**（Issue #296）
  - AI System Prompt 增加 PE 估值关注
- 📰 **新闻时效性筛查**（Issue #296）
  - `NEWS_MAX_AGE_DAYS`：新闻最大时效（天），默认 3，避免使用过时信息
- 📈 **强势趋势股乖离率放宽**（Issue #296）
  - `BIAS_THRESHOLD`：乖离率阈值（%），默认 5.0，可配置
  - 强势趋势股（多头排列且趋势强度 ≥70）自动放宽乖离率到 1.5 倍

## [3.2.1] - 2026-02-16

### 新增
- 🔧 **东财接口补丁可配置开关**
  - 支持 `EFINANCE_PATCH_ENABLED` 环境变量开关东财接口补丁（默认 `true`）
  - 补丁不可用时可降级关闭，避免影响主流程

## [3.2.0] - 2026-02-15

### 新增
- 🔒 **CI 门禁统一（P0）**
  - 新增 `scripts/ci_gate.sh` 作为后端门禁单一入口
  - 主 CI 改为 `backend-gate`、`docker-build`、`web-gate` 三段式
  - CI 触发改为所有 PR，避免 Required Checks 因路径过滤缺失而卡住合并
  - `web-gate` 支持前端路径变更按需触发
  - 新增 `network-smoke` 工作流承载非阻断网络场景回归
- 📦 **发布链路收敛（P0）**
  - `docker-publish` 调整为 tag 主触发，并增加发布前门禁校验
  - 手动发布增加 `release_tag` 输入与 semver/changelog 强校验
  - 发布前新增 Docker smoke（关键模块导入）
- 📝 **PR 模板升级（P0）**
  - 增加背景、范围、验证命令与结果、回滚方案、Issue 关联等必填项
- 🤖 **AI 审查覆盖增强（P0）**
  - `pr-review` 纳入 `.github/workflows/**` 范围
  - 新增 `AI_REVIEW_STRICT` 开关，可选将 AI 审查失败升级为阻断

## [3.1.13] - 2026-02-15

### 新增
- 📊 **仅分析结果摘要**（Issue #262）
  - 支持 `REPORT_SUMMARY_ONLY` 环境变量，设为 `true` 时只推送汇总，不含个股详情
  - 默认 `false`，多股时适合快速浏览

## [3.1.12] - 2026-02-15

### 新增
- 📧 **个股与大盘复盘合并推送**（Issue #190）
  - 支持 `MERGE_EMAIL_NOTIFICATION` 环境变量，设为 `true` 时将个股分析与大盘复盘合并为一次推送
  - 默认 `false`，减少邮件数量、降低被识别为垃圾邮件的风险

## [3.1.11] - 2026-02-15

### 新增
- 🤖 **Anthropic Claude API 支持**（Issue #257）
  - 支持 `ANTHROPIC_API_KEY`、`ANTHROPIC_MODEL`、`ANTHROPIC_TEMPERATURE`、`ANTHROPIC_MAX_TOKENS`
  - AI 分析优先级：Gemini > Anthropic > OpenAI
- 📷 **从图片识别股票代码**（Issue #257）
  - 上传自选股截图，通过 Vision LLM 自动提取股票代码
  - API: `POST /api/v1/stocks/extract-from-image`；支持 JPEG/PNG/WebP/GIF，最大 5MB
  - 支持 `OPENAI_VISION_MODEL` 单独配置图片识别模型
- ⚙️ **通达信数据源手动配置**（Issue #257）
  - 支持 `PYTDX_HOST`、`PYTDX_PORT` 或 `PYTDX_SERVERS` 配置自建通达信服务器

## [3.1.10] - 2026-02-15

### 新增
- ⚙️ **立即运行配置**（Issue #332）
  - 支持 `RUN_IMMEDIATELY` 环境变量，`true` 时定时任务启动后立即执行一次
- 🐛 修复 Docker 构建问题

## [3.1.9] - 2026-02-14

### 新增
- 🔌 **东财接口补丁机制**
  - 新增 `patch/eastmoney_patch.py` 修复 efinance 上游接口变更
  - 不影响其他数据源的正常运行

## [3.1.8] - 2026-02-14

### 新增
- 🔐 **Webhook 证书校验开关**（Issue #265）
  - 支持 `WEBHOOK_VERIFY_SSL` 环境变量，可关闭 HTTPS 证书校验以支持自签名证书
  - 默认保持校验，关闭存在 MITM 风险，仅建议在可信内网使用

## [3.1.7] - 2026-02-14

### 修复
- 🐛 修复包导入错误（package import error）

## [3.1.6] - 2026-02-13

### 修复
- 🐛 修复 `news_intel` 中 `query_id` 不一致问题

## [3.1.5] - 2026-02-13

### 新增
- 📷 **Markdown 转图片通知**（Issue #289）
  - 支持 `MARKDOWN_TO_IMAGE_CHANNELS` 配置，对 Telegram、企业微信、自定义 Webhook（Discord）、邮件发送图片格式报告
  - 邮件为内联附件，增强对不支持 HTML 客户端的兼容性
  - 需安装 `wkhtmltopdf` 和 `imgkit`

## [3.1.4] - 2026-02-12

### 新增
- 📧 **股票分组发往不同邮箱**（Issue #268）
  - 支持 `STOCK_GROUP_N` + `EMAIL_GROUP_N` 配置，不同股票组报告发送到对应邮箱
  - 大盘复盘发往所有配置的邮箱

## [3.1.3] - 2026-02-12

### 修复
- 🐛 修复 Docker 内运行时通过页面修改配置报错 `[Errno 16] Device or resource busy` 的问题

## [3.1.2] - 2026-02-11

### 修复
- 🐛 修复 Docker 一致性问题，解决关键批次处理与通知 Bug

## [3.1.1] - 2026-02-11

### 变更
- ♻️ `API_HOST` → `WEBUI_HOST`：Docker Compose 配置项统一

## [3.1.0] - 2026-02-11

### 新增
- 📊 **ETF 支持增强与代码规范化**
  - 统一各数据源 ETF 代码处理逻辑
  - 新增 `canonical_stock_code()` 统一代码格式，确保数据源路由正确

## [3.0.5] - 2026-02-08

### 修复
- 🐛 修复信号 emoji 与建议不一致的问题（复合建议如"卖出/观望"未正确映射）
- 🐛 修复 `*ST` 股票名在微信/Dashboard 中 markdown 转义问题
- 🐛 修复 `idx.amount` 为 None 时大盘复盘 TypeError
- 🐛 修复分析 API 返回 `report=None` 及 ReportStrategy 类型不一致问题
- 🐛 修复 Tushare 返回类型错误（dict → UnifiedRealtimeQuote）及 API 端点指向

### 新增
- 📊 大盘复盘报告注入结构化数据（涨跌统计、指数表格、板块排名）
- 🔍 搜索结果 TTL 缓存（500 条上限，FIFO 淘汰）
- 🔧 Tushare Token 存在时自动注入实时行情优先级
- 📰 新闻摘要截断长度 50→200 字

### 优化
- ⚡ 补充行情字段请求限制为最多 1 次，减少无效请求

## [3.0.4] - 2026-02-07

### 新增
- 📈 **回测引擎** (PR #269)
  - 新增基于历史分析记录的回测系统，支持收益率、胜率、最大回撤等指标评估
  - WebUI 集成回测结果展示

## [3.0.3] - 2026-02-07

### 修复
- 🐛 修复狙击点位数据解析错误问题 (PR #271)

## [3.0.2] - 2026-02-06

### 新增
- ✉️ 可配置邮件发送者名称 (PR #272)
- 🌐 外国股票支持英文关键词搜索

## [3.0.1] - 2026-02-06

### 修复
- 🐛 修复 ETF 实时行情获取、市场数据回退、企业微信消息分块问题
- 🔧 CI 流程简化

## [3.0.0] - 2026-02-06

### 移除
- 🗑️ **移除旧版 WebUI**
  - 删除基于 `http.server.ThreadingHTTPServer` 的旧版 WebUI（`web/` 包）
  - 旧版 WebUI 的功能已完全被 FastAPI（`api/`）+ React 前端替代
  - `--webui` / `--webui-only` 命令行参数标记为弃用，自动重定向到 `--serve` / `--serve-only`
  - `WEBUI_ENABLED` / `WEBUI_HOST` / `WEBUI_PORT` 环境变量保持兼容，自动转发到 FastAPI 服务
  - `webui.py` 保留为兼容入口，启动时直接调用 FastAPI 后端
  - Docker Compose 中移除 `webui` 服务定义，统一使用 `server` 服务

### 变更
- ♻️ **服务层重构**
  - 将 `web/services.py` 中的异步任务服务迁移至 `src/services/task_service.py`
  - Bot 分析命令（`bot/commands/analyze.py`）改为使用 `src.services.task_service`
  - Docker 环境变量 `WEBUI_HOST`/`WEBUI_PORT` 更名为 `API_HOST`/`API_PORT`（旧名仍兼容）

## [2.3.0] - 2026-02-01

### 新增
- 🇺🇸 **增强美股支持** (Issue #153)
  - 实现基于 Akshare 的美股历史数据获取 (`ak.stock_us_daily()`)
  - 实现基于 Yfinance 的美股实时行情获取（优先策略）
  - 增加对不支持数据源（Tushare/Baostock/Pytdx/Efinance）的美股代码过滤和快速降级

### 修复
- 🐛 修复 AMD 等美股代码被误识别为 A 股的问题 (Issue #153)

## [2.2.5] - 2026-02-01

### 新增
- 🤖 **AstrBot 消息推送** (PR #217)
  - 新增 AstrBot 通知渠道，支持推送到 QQ 和微信
  - 支持 HMAC SHA256 签名验证，确保通信安全
  - 通过 `ASTRBOT_URL` 和 `ASTRBOT_TOKEN` 配置

## [2.2.4] - 2026-02-01

### 新增
- ⚙️ **可配置数据源优先级** (PR #215)
  - 支持通过环境变量（如 `YFINANCE_PRIORITY=0`）动态调整数据源优先级
  - 无需修改代码即可优先使用特定数据源（如 Yahoo Finance）

## [2.2.3] - 2026-01-31

### 修复
- 📦 更新 requirements.txt，增加 `lxml_html_clean` 依赖以解决兼容性问题

## [2.2.2] - 2026-01-31

### 修复
- 🐛 修复代理配置区分大小写问题 (fixes #211)

## [2.2.1] - 2026-01-31

### 修复
- 🐛 **YFinance 兼容性修复** (PR #210, fixes #209)
  - 修复新版 yfinance 返回 MultiIndex 列名导致的数据解析错误

## [2.2.0] - 2026-01-31

### 新增
- 🔄 **多源回退策略增强**
  - 实现了更健壮的数据获取回退机制 (feat: multi-source fallback strategy)
  - 优化了数据源故障时的自动切换逻辑

### 修复
- 🐛 修复 analyzer 运行后无法通过改 .env 文件的 stock_list 内容调整跟踪的股票

## [2.1.14] - 2026-01-31

### 文档
- 📝 更新 README 和优化 auto-tag 规则

## [2.1.13] - 2026-01-31

### 修复
- 🐛 **Tushare 优先级与实时行情** (Fixed #185)
  - 修复 Tushare 数据源优先级设置问题
  - 修复 Tushare 实时行情获取功能

## [2.1.12] - 2026-01-30

### 修复
- 🌐 修复代理配置在某些情况下的区分大小写问题
- 🌐 修复本地环境禁用代理的逻辑

## [2.1.11] - 2026-01-30

### 优化
- 🚀 **飞书消息流优化** (PR #192)
  - 优化飞书 Stream 模式的消息类型处理
  - 修改 Stream 消息模式默认为关闭，防止配置错误运行时报错

## [2.1.10] - 2026-01-30

### 合并
- 📦 合并 PR #154 贡献

## [2.1.9] - 2026-01-30

### 新增
- 💬 **微信文本消息支持** (PR #137)
  - 新增微信推送的纯文本消息类型支持
  - 添加 `WECHAT_MSG_TYPE` 配置项

## [2.1.8] - 2026-01-30

### 修复
- 🐛 修正日志中 API 提供商显示错误 (PR #197)

## [2.1.7] - 2026-01-30

### 修复
- 🌐 禁用本地环境的代理设置，避免网络连接问题

## [2.1.6] - 2026-01-29

### 新增
- 📡 **Pytdx 数据源 (Priority 2)**
  - 新增通达信数据源，免费无需注册
  - 多服务器自动切换
  - 支持实时行情和历史数据
- 🏷️ **多源股票名称解析**
  - DataFetcherManager 新增 `get_stock_name()` 方法
  - 新增 `batch_get_stock_names()` 批量查询
  - 自动在多数据源间回退
  - Tushare 和 Baostock 新增股票名称/列表方法
- 🔍 **增强搜索回退**
  - 新增 `search_stock_price_fallback()` 用于数据源全部失败时
  - 新增搜索维度：市场分析、行业分析
  - 最大搜索次数从 3 增加到 5
  - 改进搜索结果格式（每维度 4 条结果）

### 改进
- 更新搜索查询模板以提高相关性
- 增强 `format_intel_report()` 输出结构

## [2.1.5] - 2026-01-29

### 新增
- 📡 新增 Pytdx 数据源和多源股票名称解析功能

## [2.1.4] - 2026-01-29

### 文档
- 📝 更新赞助商信息

## [2.1.3] - 2026-01-28

### 文档
- 📝 重构 README 布局
- 🌐 新增繁体中文翻译 (README_CHT.md)

### 修复
- 🐛 修复 WebUI 无法输入美股代码问题
  - 输入框逻辑改成所有字母都转换成大写
  - 支持 `.` 的输入（如 `BRK.B`）

## [2.1.2] - 2026-01-27

### 修复
- 🐛 修复个股分析推送失败和报告路径问题 (fixes #166)
- 🐛 修改 CR 错误，确保微信消息最大字节配置生效

## [2.1.1] - 2026-01-26

### 新增
- 🔧 添加 GitHub Actions auto-tag 工作流
- 📡 添加 yfinance 兜底数据源及数据缺失警告

### 修复
- 🐳 修复 docker-compose 路径和文档命令
- 🐳 Dockerfile 补充 copy src 文件夹 (fixes #145)

## [2.1.0] - 2026-01-25

### 新增
- 🇺🇸 **美股分析支持**
  - 支持美股代码直接输入（如 `AAPL`, `TSLA`）
  - 使用 YFinance 作为美股数据源
- 📈 **MACD 和 RSI 技术指标**
  - MACD：趋势确认、金叉死叉信号（零轴上金叉⭐、金叉✅、死叉❌）
  - RSI：超买超卖判断（超卖⭐、强势✅、超买⚠️）
  - 指标信号纳入综合评分系统
- 🎮 **Discord 推送支持** (PR #124, #125, #144)
  - 支持 Discord Webhook 和 Bot API 两种方式
  - 通过 `DISCORD_WEBHOOK_URL` 或 `DISCORD_BOT_TOKEN` + `DISCORD_MAIN_CHANNEL_ID` 配置
- 🤖 **机器人命令交互**
  - 钉钉机器人支持 `/分析 股票代码` 命令触发分析
  - 支持 Stream 长连接模式
- 🌡️ **AI 温度参数可配置** (PR #142)
  - 支持自定义 AI 模型温度参数
- 🐳 **Zeabur 部署支持**
  - 添加 Zeabur 镜像部署工作流
  - 支持 commit hash 和 latest 双标签

### 重构
- 🏗️ **项目结构优化**
  - 核心代码移至 `src/` 目录，根目录更清爽
  - 文档移至 `docs/` 目录
  - Docker 配置移至 `docker/` 目录
  - 修复所有 import 路径，保持向后兼容
- 🔄 **数据源架构升级**
  - 新增数据源熔断机制，单数据源连续失败自动切换
  - 实时行情缓存优化，批量预取减少 API 调用
  - 网络代理智能分流，国内接口自动直连
- 🤖 Discord 机器人重构为平台适配器架构

### 修复
- 🌐 **网络稳定性增强**
  - 自动检测代理配置，对国内行情接口强制直连
  - 修复 EfinanceFetcher 偶发的 `ProtocolError`
  - 增加对底层网络错误的捕获和重试机制
- 📧 **邮件渲染优化**
  - 修复邮件中表格不渲染问题 (#134)
  - 优化邮件排版，更紧凑美观
- 📢 **企业微信推送修复**
  - 修复大盘复盘推送不完整问题
  - 增强消息分割逻辑，支持更多标题格式
  - 增加分批发送间隔，避免限流丢失
- 👷 **CI/CD 修复**
  - 修复 GitHub Actions 中路径引用的错误

## [2.0.0] - 2026-01-24

### 新增
- 🇺🇸 **美股分析支持**
  - 支持美股代码直接输入（如 `AAPL`, `TSLA`）
  - 使用 YFinance 作为美股数据源
- 🤖 **机器人命令交互** (PR #113)
  - 钉钉机器人支持 `/分析 股票代码` 命令触发分析
  - 支持 Stream 长连接模式
  - 支持选择精简报告或完整报告
- 🎮 **Discord 推送支持** (PR #124)
  - 支持 Discord Webhook 推送
  - 添加 Discord 环境变量到工作流

### 修复
- 🐳 修复 WebUI 在 Docker 中绑定 0.0.0.0 (fixed #118)
- 🔔 修复飞书长连接通知问题
- 🐛 修复 `analysis_delay` 未定义错误
- 🔧 启动时 config.py 检测通知渠道，修复已配置自定义渠道情况下仍然提示未配置问题

### 改进
- 🔧 优化 Tushare 优先级判断逻辑，提升封装性
- 🔧 修复 Tushare 优先级提升后仍排在 Efinance 之后的问题
- ⚙️ 配置 TUSHARE_TOKEN 时自动提升 Tushare 数据源优先级
- ⚙️ 实现 4 个用户反馈 issue (#112, #128, #38, #119)

## [1.6.0] - 2026-01-19

### 新增
- 🖥️ WebUI 管理界面及 API 支持（PR #72）
  - 全新 Web 架构：分层设计（Server/Router/Handler/Service）
  - 核心 API：支持 `/analysis` (触发分析), `/tasks` (查询进度), `/health` (健康检查)
  - 交互界面：支持页面直接输入代码并触发分析，实时展示进度
  - 运行模式：新增 `--webui-only` 模式，仅启动 Web 服务
  - 解决了 [#70](https://github.com/ZhuLinsen/daily_stock_analysis/issues/70) 的核心需求（提供触发分析的接口）
- ⚙️ GitHub Actions 配置灵活性增强（[#79](https://github.com/ZhuLinsen/daily_stock_analysis/issues/79)）
  - 支持从 Repository Variables 读取非敏感配置（如 STOCK_LIST, GEMINI_MODEL）
  - 保持对 Secrets 的向下兼容

### 修复
- 🐛 修复企业微信/飞书报告截断问题（[#73](https://github.com/ZhuLinsen/daily_stock_analysis/issues/73)）
  - 移除 notification.py 中不必要的长度硬截断逻辑
  - 依赖底层自动分片机制处理长消息
- 🐛 修复 GitHub Workflow 环境变量缺失（[#80](https://github.com/ZhuLinsen/daily_stock_analysis/issues/80)）
  - 修复 `CUSTOM_WEBHOOK_BEARER_TOKEN` 未正确传递到 Runner 的问题

## [1.5.0] - 2026-01-17

### 新增
- 📲 单股推送模式（[#55](https://github.com/ZhuLinsen/daily_stock_analysis/issues/55)）
  - 每分析完一只股票立即推送，不用等全部分析完
  - 命令行参数：`--single-notify`
  - 环境变量：`SINGLE_STOCK_NOTIFY=true`
- 🔐 自定义 Webhook Bearer Token 认证（[#51](https://github.com/ZhuLinsen/daily_stock_analysis/issues/51)）
  - 支持需要 Token 认证的 Webhook 端点
  - 环境变量：`CUSTOM_WEBHOOK_BEARER_TOKEN`

## [1.4.0] - 2026-01-17

### 新增
- 📱 Pushover 推送支持（PR #26）
  - 支持 iOS/Android 跨平台推送
  - 通过 `PUSHOVER_USER_KEY` 和 `PUSHOVER_API_TOKEN` 配置
- 🔍 博查搜索 API 集成（PR #27）
  - 中文搜索优化，支持 AI 摘要
  - 通过 `BOCHA_API_KEYS` 配置
- 📊 Efinance 数据源支持（PR #59）
  - 新增 efinance 作为数据源选项
- 🇭🇰 港股支持（PR #17）
  - 支持 5 位代码或 HK 前缀（如 `hk00700`、`hk1810`）

### 修复
- 🔧 飞书 Markdown 渲染优化（PR #34）
  - 使用交互卡片和格式化器修复渲染问题
- ♻️ 股票列表热重载（PR #42 修复）
  - 分析前自动重载 `STOCK_LIST` 配置
- 🐛 钉钉 Webhook 20KB 限制处理
  - 长消息自动分块发送，避免被截断
- 🔄 AkShare API 重试机制增强
  - 添加失败缓存，避免重复请求失败接口

### 改进
- 📝 README 精简优化
  - 高级配置移至 `docs/full-guide.md`


## [1.3.0] - 2026-01-12

### 新增
- 🔗 自定义 Webhook 支持
  - 支持任意 POST JSON 的 Webhook 端点
  - 自动识别钉钉、Discord、Slack、Bark 等常见服务格式
  - 支持配置多个 Webhook（逗号分隔）
  - 通过 `CUSTOM_WEBHOOK_URLS` 环境变量配置

### 修复
- 📝 企业微信长消息分批发送
  - 解决自选股过多时内容超过 4096 字符限制导致推送失败的问题
  - 智能按股票分析块分割，每批添加分页标记（如 1/3, 2/3）
  - 批次间隔 1 秒，避免触发频率限制

## [1.2.0] - 2026-01-11

### 新增
- 📢 多渠道推送支持
  - 企业微信 Webhook
  - 飞书 Webhook（新增）
  - 邮件 SMTP（新增）
  - 自动识别渠道类型，配置更简单

### 改进
- 统一使用 `NOTIFICATION_URL` 配置，兼容旧的 `WECHAT_WEBHOOK_URL`
- 邮件支持 Markdown 转 HTML 渲染

## [1.1.0] - 2026-01-11

### 新增
- 🤖 OpenAI 兼容 API 支持
  - 支持 DeepSeek、通义千问、Moonshot、智谱 GLM 等
  - Gemini 和 OpenAI 格式二选一
  - 自动降级重试机制

## [1.0.0] - 2026-01-10

### 新增
- 🎯 AI 决策仪表盘分析
  - 一句话核心结论
  - 精确买入/止损/目标点位
  - 检查清单（✅⚠️❌）
  - 分持仓建议（空仓者 vs 持仓者）
- 📊 大盘复盘功能
  - 主要指数行情
  - 涨跌统计
  - 板块涨跌榜
  - AI 生成复盘报告
- 🔍 多数据源支持
  - AkShare（主数据源，免费）
  - Tushare Pro
  - Baostock
  - YFinance
- 📰 新闻搜索服务
  - Tavily API
  - SerpAPI
- 💬 企业微信机器人推送
- ⏰ 定时任务调度
- 🐳 Docker 部署支持
- 🚀 GitHub Actions 零成本部署

### 技术特性
- Gemini AI 模型（gemini-3-flash-preview）
- 429 限流自动重试 + 模型切换
- 请求间延时防封禁
- 多 API Key 负载均衡
- SQLite 本地数据存储

---

[Unreleased]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v3.31.0...HEAD
[3.31.0]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v3.30.0...v3.31.0
[3.30.0]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v3.29.0...v3.30.0
[3.29.0]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v3.28.0...v3.29.0
[3.28.0]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v3.27.0...v3.28.0
[3.27.0]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v3.26.1...v3.27.0
[3.26.1]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v3.25.0...v3.26.1
[3.25.0]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v3.24.1...v3.25.0
[3.24.1]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v3.24.0...v3.24.1
[3.24.0]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v3.23.0...v3.24.0
[3.23.0]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v3.22.0...v3.23.0
[3.22.0]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v3.21.1...v3.22.0
[3.21.1]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v3.21.0...v3.21.1
[3.21.0]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v3.20.0...v3.21.0
[3.20.0]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v3.19.0...v3.20.0
[3.19.0]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v3.18.0...v3.19.0
[3.18.0]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v3.17.1...v3.18.0
[3.17.1]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v3.17.0...v3.17.1
[3.17.0]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v3.16.0...v3.17.0
[3.16.0]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v3.15.0...v3.16.0
[3.15.0]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v3.14.2...v3.15.0
[3.14.2]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v3.14.1...v3.14.2
[3.14.1]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v3.14.0...v3.14.1
[3.14.0]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v3.13.0...v3.14.0
[3.13.0]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v3.12.0...v3.13.0
[3.12.0]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v3.11.0...v3.12.0
[3.11.0]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v3.10.1...v3.11.0
[3.10.1]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v3.10.0...v3.10.1
[3.10.0]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v3.9.0...v3.10.0
[3.9.0]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v3.8.0...v3.9.0
[3.8.0]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v3.7.0...v3.8.0
[3.7.0]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v3.6.0...v3.7.0
[3.6.0]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v3.5.0...v3.6.0
[3.5.0]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v3.4.10...v3.5.0
[3.4.10]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v3.4.9...v3.4.10
[3.4.9]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v3.4.8...v3.4.9
[3.4.8]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v3.4.7...v3.4.8
[3.4.7]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v3.4.0...v3.4.7
[3.4.0]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v3.3.22...v3.4.0
[3.3.22]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v3.3.12...v3.3.22
[3.3.12]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v3.2.11...v3.3.12
[3.2.11]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v3.2.10...v3.2.11
[2.3.0]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v2.2.5...v2.3.0
[2.2.5]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v2.2.4...v2.2.5
[2.2.4]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v2.2.3...v2.2.4
[2.2.3]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v2.2.2...v2.2.3
[2.2.2]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v2.2.1...v2.2.2
[2.2.1]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v2.2.0...v2.2.1
[2.2.0]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v2.1.14...v2.2.0
[2.1.14]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v2.1.13...v2.1.14
[2.1.13]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v2.1.12...v2.1.13
[2.1.12]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v2.1.11...v2.1.12
[2.1.11]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v2.1.10...v2.1.11
[2.1.10]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v2.1.9...v2.1.10
[2.1.9]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v2.1.8...v2.1.9
[2.1.8]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v2.1.7...v2.1.8
[2.1.7]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v2.1.6...v2.1.7
[2.1.6]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v2.1.5...v2.1.6
[2.1.5]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v2.1.4...v2.1.5
[2.1.4]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v2.1.3...v2.1.4
[2.1.3]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v2.1.2...v2.1.3
[2.1.2]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v2.1.1...v2.1.2
[2.1.1]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v2.1.0...v2.1.1
[2.1.0]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v2.0.0...v2.1.0
[2.0.0]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v1.6.0...v2.0.0
[1.6.0]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v1.5.0...v1.6.0
[1.5.0]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v1.4.0...v1.5.0
[1.4.0]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v1.3.0...v1.4.0
[1.3.0]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v1.2.0...v1.3.0
[1.2.0]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v1.1.0...v1.2.0
[1.1.0]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v1.0.0...v1.1.0
[1.0.0]: https://github.com/ZhuLinsen/daily_stock_analysis/releases/tag/v1.0.0
