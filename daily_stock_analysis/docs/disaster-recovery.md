# 单机灾难恢复（DR）说明

> 定位：账本与配置的单机备份对象、计划任务注册命令与三类崩溃场景的还原步骤
> 状态：真源
> 关联：[文档索引](INDEX.md)、[多策略对比盘](strategy-compare-deck.md)、[文档编写规范](DOCUMENTATION-STANDARD.md)
> 最近修订：2026-12-19

账户真源为单机单 SQLite（`data/stock_analysis.db`，含 `portfolio_*` 表与 append-only 审计），本文定义备份集合、计划任务与崩溃还原路径。

### 2026-12-19 灾备现状与量化快照闭环

1. **备份集合与校验**：`scripts/backup_ledger.py` 已覆盖账户库、`.env`、`strategies.yaml`、`mandate.yaml`、`output/v6_paper_ledger.json` 与 `output/v6_experimental_ledger.json`（均含 `--verify` 结构校验与 `MANIFEST.txt` SHA-256）、`output/sse_trade_cal_cache.json`、`data/cache/event_arbitrage_state.json`、`data/feishu_dispatch.jsonl`、`output/decision_snapshot/`、`output/order_sheets/`、`output/simulation_ledger/` 与对比盘台账；`DSA_Ledger_Backup` 与 `DSA_ETF_Signal` 均走同步透传退出码包装。
2. **保留期收紧与量化快照纳入收盘备份**：`backup_ledger.ps1`（08:30 晨间）保留最新 **1 份**（~185 MB），`backup_close.ps1`（17:25 收盘）保留最近 **3 份**账本全备，并在账本备份成功后自动追加调用 `scripts/backup_quant_snapshot.py` 向 `data/backups_close/quant/<日期>/` 保留最近 **2 份** SHA-256 校验量化快照（含 `convertible_pit.parquet`、`feeds_snapshot.pkl`、`feeds_snapshot_v6_meta.json`、全量分页无截断 `dividend_pit_snapshot.pkl`、v6.0 / 纯个股实验轨实时信号与全部 6 份审计 JSON，含 `chip_concentration_audit_2019_2026.json`，共 16 个文件）；同块物理硬盘的重复任务 `DSA_Offsite_Copy` 保持停用。`quant_research/data/pit/sse_trade_cal_cache.json` 与 `quant_research/output/experimental_daily_tail_cache.parquet` 均支持按需自动重建。
3. **远端与调度状态**：代码与配置变更已推送至个人远端分支 `mirror/chore/tidy-structure`；`DSA_Deck_Intraday` 已收拢为周一至周五 `09:20–15:20` 且 `WakeToRun=False`（消除周末每 20 分钟无意义唤醒）；运行态账本尚无真正物理隔离的外置盘/网盘目标，接入后修改 `scripts/backup_offsite_task.ps1` 的 `$Destination` 并重新启用 `DSA_Offsite_Copy` 即可。

## 一、备份什么、备在哪

备份脚本 `scripts/backup_ledger.py`（SQLite 在线 backup API，运行中热备份也一致、不锁库）。

一份完整还原所需的最小集：

| 内容 | 路径 | 为什么 |
|---|---|---|
| 账户真源 | `data/stock_analysis.db` | 持仓/现金/交易/审计的唯一真源 |
| 配置与凭据 | `.env` | 价格规则、飞书、LLM、数据源 key |
| 策略注册表与账户约束 | `strategies.yaml`、`mandate.yaml`（仓库根） | 策略状态机与账户风控硬约束真源 |
| v6.0 前向验证与运行缓存 | `output/v6_paper_ledger.json`、`output/v6_experimental_ledger.json`、`output/sse_trade_cal_cache.json`、`data/cache/event_arbitrage_state.json` | 核心前向纸面台账与物理隔离纯个股实验台账（均含 `--verify` 校验与 SHA-256）、2026–2027 上交所休市缓存、卫星 A 14 日事件雷达 |
| 决策快照归档 | `output/decision_snapshot/` | `/操作单 历史` 的审计留痕 |
| 历史操作单与模拟账本 | `output/order_sheets/`、`output/simulation_ledger/` | 回填/对比与模拟账本依据 |
| 对比盘台账 | `.scratch/dsa-strategy-validation/compare_strategies.json` | cohort 真源（prereg/marks/`_control`/活槽持仓）；`archive/cohort-manifest.jsonl`（如存在）一并备份。`ledger-seal-manifest.json` 属一次性封存证据，不在每日备份内 |
| 晨间/收盘滚动备份 | `data/backups/<日期>/`（保留 **1 份**）与 `data/backups_close/<日期>/`（保留 **3 份**） | 08:30 `DSA_Ledger_Backup` 满足盘前检查；17:25 `DSA_Ledger_CloseBackup` 独立保存收盘后完整热备，两者总占用 < 1 GB |

布局：`data/backups/<YYYY-MM-DD>/…` 与 `data/backups_close/<YYYY-MM-DD>/…`，每份含 `MANIFEST.txt`（备份时间/大小/源库路径；`v6_paper_ledger.json` 与对比盘台账存在时另含各自字节数与 SHA-256）。
`data/` 已在 `.gitignore`，备份不入库、不产生脏 diff。

## 二、每天怎么备（Windows 计划任务）

```powershell
# 每日 08:30 备份并校验，默认保留最近 1 份（收盘完整备份 data/backups_close 保留最近 3 份）
# 必须走 powershell -File 包装形态（与 DSA_Server_Keepalive 同款）。
# 直接 py.exe 直调在计划任务上下文会 0x800710E0（2026-09-24~26 三连败实测）。
schtasks /Create /TN "DSA_Ledger_Backup" /TR ^
  "powershell.exe -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File D:\daily_stock_analysis\daily_stock_analysis\scripts\backup_ledger.ps1" ^
  /SC DAILY /ST 08:30 /F
```

**根因两层（2026-09-27 补齐第二层）**：①Action 形态（py.exe 直调被任务上下文拒——powershell 包装修复）；②**任务条件**（`DisallowStartIfOnBatteries=true` + `StartWhenAvailable=false`——笔记本 08:30 常在睡眠/电池，触发即被拒 0x800710E0，09-27 自然触发实证）。②的修复：
```powershell
$s = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable -MultipleInstances IgnoreNew
Set-ScheduledTask -TaskName "DSA_Ledger_Backup" -Settings $s
```
（45MB 本地拷贝允许电池态运行；错过 08:30 后唤醒即补跑。）验收=连续 3 日自然触发成功（09-27 条件修复后重新起算）。

**server 自愈（`DSA_Server_Keepalive`）**：每 10 分钟探测 8000；若端口未通但已有 `main.py --serve` 进程（启动中），只等待、不再启动第二个 server（2026-10-29 02:01 手动与计划任务并发实测会留下重复进程）；无进程时才隐藏启动 `py main.py --serve`。端口等待上限 **180s**（原 60s 在 2026-10-28 23:51 实测不足，server 进程 23:51:06 已启动但端口监听被 LiteLLM import 时远程 cost map 拉取拖过 60s）。脚本显式设置 `LITELLM_LOCAL_MODEL_COST_MAP=True`，与 `.env` 默认一致；失败告警的 Python 子进程需在 `$ErrorActionPreference=Continue` 下调用，避免 stderr 被 PowerShell 当作终止错误、失败日志被 LiteLLM 警告污染；健康/失败日志使用实际发生时间而不是启动时刻。2026-11-09 增补：keepalive 启动前会剥离 `NO_PROXY` 中的 `[::1]` 形式（Qoder 等 agent shell 会注入，httpx/LiteLLM 将其误解析为非法端口 `:1]`，导致所有模型调用失败），保留 `::1`/`127.0.0.1` 覆盖，并默认将国内直连域名（`open.feishu.cn`/`.feishu.cn`/`qt.gtimg.cn`/`api.waditu.com`/`.eastmoney.com`/`hq.sinajs.cn`）纳入 `NO_PROXY`（`main.py` 同步兜底），避免本机系统代理未启动时阻断飞书长连接、操作单推送与国内行情接口。

包装脚本 `scripts/backup_ledger.ps1`（2026-09-26 U4 修复引入）调用 py 脚本并把输出落到
`logs/backup_task.log`、透传退出码给调度器。**该脚本必须保持纯 ASCII**：PowerShell 5.1
对无 BOM 的 UTF-8 按系统 ANSI 代码页误读，行尾中文可能吞掉换行符把下一行并进注释
（实测发生过：两条赋值语句消失，`$LogFile` 为空）。

手动执行（在 `daily_stock_analysis/` 下）：

```bash
py scripts/backup_ledger.py --verify              # 备份 + 校验 db 与对比盘台账
py scripts/backup_ledger.py --retention 30        # 改保留份数（0=不删）
schtasks /Run /TN "DSA_Ledger_Backup"             # 计划任务上下文验证（改包装后必做）
```

`--verify` 会打开备份出的 db 确认 `portfolio_accounts/trades/cash_ledger/positions/event_audit`
五张核心表齐全；若对比盘台账存在，还会确认其可解析且保留 `strategies` / `marks` / `_control`
三块容器。任一校验失败退出码非 0（计划任务可据此告警）。干净检出/未启用对比盘时台账缺失只告警，不阻断账户备份。

> 建议：`data/backups/` 只在本机等于"同盘副本"，防不了盘坏。真要抗硬件故障，
> 再把 `data/backups/` 定期同步到第二块盘或网盘（本脚本不做外部上传，避免把
> 账本/凭据推到三方——需要时由你显式配置同步工具）。

### 2.1 离机同步（第二存储）

`scripts/backup_offsite.py` 把**最新一份**每日备份复制到用户指定的第二存储
（外置盘/网盘同步目录），逐文件 sha256 校验并写 `OFFSITE_MANIFEST.txt`：

```bash
# 先预览，再执行；--date 可选，默认最新日期
py scripts/backup_offsite.py --destination E:\DSA-Backup --dry-run
py scripts/backup_offsite.py --destination E:\DSA-Backup
py scripts/backup_offsite.py --destination E:\DSA-Backup --retention 8

# 仅当目标是加密存储时，才把 .env 一并同步
py scripts/backup_offsite.py --destination E:\DSA-Backup --include-env

# 收盘备份（data/backups_close）作为源，同步最新收盘全量
py scripts/backup_offsite.py --destination E:\DSA-Backup --source-root data\backups_close
```

- 默认布局：`<destination>/daily_stock_analysis/<YYYY-MM-DD>/`；默认保留最近 14 份，
  只清理本脚本管理的日期目录，不触碰目标里的其他文件。
- **默认跳过 `.env`**（含飞书/LLM/数据源凭据）；目标未加密时不要把明文凭据复制过去。
  完整还原需要 `.env` 时，用 `--include-env` 并确保目标是加密盘/加密卷，或把 `.env`
  单独保存在密码管理器。默认模式会删除目标同日目录里上次遗留的 `.env`。
- 脚本拒绝把目标放在 `data/backups/` 内（那不是离机）；也不做任何自动上传/云 API。
- **2026-12-06 同盘重复副本已停用**：由于本机 C:/D: 属同一块物理盘，原 `DSA_Offsite_Copy`（每日向 `C:\DSA-Backup` 复制 7 份、占用 ~1.27 GB）既不防物理盘损坏又造成空间重复，已停用该计划任务并删除 `C:\DSA-Backup`。接入真正的外置盘或加密网盘后，修改 `scripts/backup_offsite_task.ps1` 的 `$Destination` 并执行 `Enable-ScheduledTask -TaskName 'DSA_Offsite_Copy'` 即可恢复自动离机同步。
- **quant 信号输入副本（`scripts/backup_quant_snapshot.py`）**：已接入每日 17:25 `DSA_Ledger_CloseBackup`（`scripts/backup_close.ps1`），自动把 `convertible_pit.parquet`、`paper_tracking/current_plan.json`、最新 `feeds_snapshot_v*.pkl`、`feeds_snapshot_v6_meta.json`、`dividend_pit_snapshot.pkl`、v6.0 实时信号与统计/压测审计 JSON、最新 H 目标缓存和 `etf_mwu_cb_monthly.yaml` 复制到 `data/backups_close/quant/<date>/`（保留最近 **2 份**），逐文件 sha256 并写 `QUANT_MANIFEST.txt`；启用外置盘离机同步时也会按同结构复制到 `<destination>\quant\<date>\`。

### 2.2 PIT / quant 快照恢复（2026-10-31 增）

PIT 是 E/H 与账户操作单的输入，但不是账户真源；优先级是“先恢复快照/副本，再重建”。

1. **优先从本地收盘量化快照副本恢复**（或外置盘离机副本）：
   `data/backups_close/quant/<date>/convertible_pit.parquet`（及 `feeds_snapshot.pkl` / `dividend_pit_snapshot.pkl`）→
   对应 `quant_research/` 目标路径；同时核对 `QUANT_MANIFEST.txt` 的 sha256。
2. **raw 缓存仍在时重建**（`quant_research/` 下）：
   ```bash
   py scripts/update_pit_tail.py --active-only --time-budget 2700
   py scripts/build_pit_snapshot.py --assemble-only --start 2018
   ```
3. **raw 也丢失时**：运行 `DSA_PIT_WeeklyFull`（周日 04:00，914 只/9000s），或手工
   `py scripts/update_pit_tail.py --time-budget 9000` 后再 assemble；首次全量按 5s/券估算约 1~1.5 小时。
4. **验收**：parquet 末端 = 最近已完成交易日，末端截面 ≥200 只（正常约 292）；
   `coverage.json.partial_dates` 为空或仅早期稀疏日；随后跑 `morning_check.py` 的 PIT 检查与
   `compare_deck_audit.py` 的 `PIT 新鲜度`。
5. **任务恢复**：整机迁移后除 `DSA_PIT_Daily`（07:30 active）/`DSA_PIT_WeeklyFull`（周日 04:00）
   外，还要注册 `DSA_PIT_Close`（工作日 16:40 active，`WakeToRun=False`，`StartWhenAvailable=True`，
   上限 1h；命令模板见 [对比盘 §8.4](strategy-compare-deck.md)）。
- 计划任务：真正离机目标确定后，将 `DSA_Offsite_Copy` 的 `$Destination` 指向外置盘/网盘同步目录；
  本脚本不做自动上传/云 API。
- 还原：把 `<destination>/daily_stock_analysis/<date>/` 复制回
  `data/backups/<date>/`，再按场景 A/B/C 执行；若未同步 `.env`，从密码管理器恢复。

## 三、崩了怎么还原

### 场景 A：账本损坏/误删（最常见）

1. 停掉 server（避免还原时被写覆盖）：结束 `server.py` 进程，或先停 keepalive 计划任务。
2. 选一份可用备份（默认取最新，或按需选更早的一天）：
   ```
   data/backups/<日期>/stock_analysis.db
   ```
3. 覆盖回主库：
   ```bash
   cp data/backups/<日期>/stock_analysis.db data/stock_analysis.db
   # 若存在 WAL/SHM 残留，一并清掉避免旧未提交写回放
   rm -f data/stock_analysis.db-wal data/stock_analysis.db-shm
   ```
4. 校验：
   ```bash
   py -X utf8 -c "import sqlite3; c=sqlite3.connect('data/stock_analysis.db'); print(sorted(r[0] for r in c.execute(\"select name from sqlite_master where type='table' and name like 'portfolio%'\")))"
   ```
   应列出 9 张 `portfolio_*` 表。
5. 重启 server，`/持仓` 与 `/健康` 确认账户数据正确。

### 场景 B：配置/规则丢失

从备份取回 `.env` 与 `strategies.yaml` 覆盖回原位（`.env` 在 `daily_stock_analysis/`，
`strategies.yaml` 在仓库根），重启 server。

### 场景 C：整机迁移

1. clone 仓库（代码是 git 真源）；
2. 从备份恢复 `data/stock_analysis.db`、`.env`、`strategies.yaml`、
   `output/decision_snapshot/`、`output/order_sheets/`，以及
   `dsa-strategy-validation/compare_strategies.json` 与
   `dsa-strategy-validation/archive/cohort-manifest.jsonl`；quant 信号输入从
   `data/backups_close/quant/<date>/`（或外置盘 `<destination>\quant\<date>\`）恢复（含 PIT parquet，见 §2.2）；
3. `pip install -r requirements.txt` → 重启 server → 重注册 keepalive、备份、PIT Daily/WeeklyFull/Close 等计划任务。

## 四、边界与已知限制

- **默认只做本机备份**，不外传；离机需显式运行 `backup_offsite.py` 到你指定的第二存储（默认排除 `.env`）。抗盘坏需你实际配置目标。
- **备份时点与保留期**：每日 08:30 的 `DSA_Ledger_Backup` 写入 `data/backups/<日期>/`（保留 **1 份**，满足盘前检查）；17:25 `DSA_Ledger_CloseBackup` 写入 `data/backups_close/<日期>/`（DB/.env/v6 纸面台账/对比盘台账，保留 **3 份**）并追加写入 `data/backups_close/quant/<日期>/`（SHA-256 量化快照与审计证据，保留 **2 份**），不覆盖早上备份。17:30 `DSA_Deck_Audit` 另有台账快照（保留 30 份）并新增非阻断项 `量化快照备份` 检查。**这些都在本机 D 盘，同盘 `C:\DSA-Backup` 重复副本已停用清理**；抗盘坏仍需接外置盘/网盘后启用 `backup_offsite.py`。
- **审计检查范围**：`DSA_Deck_Audit` 会检查 08:30 备份新鲜度、当日收盘备份、量化快照备份（`QUANT_MANIFEST.txt`）、收盘台账快照（与 live 台账 sha 一致且 15:00 后）和 `DSA_Ledger_Backup` 结果；但**不检查离机目标或审计任务自身**。审计 FAIL 会 best-effort 推飞书；备份失败仍需看 `logs/backup_task.log` / `logs/backup_close.log`。
- 备份是**只增**的（滚动删旧），恢复是覆盖式，无回滚需求。
- 跨项目契约 `quant_research/output/paper_tracking/current_plan.json` 是**运行时生成**的
  （由 `run_paper_tracking.py`），未纳入每日账户备份——丢失时重跑管线即可再生；收盘量化快照副本已随 `DSA_Ledger_CloseBackup` 每日另存一份到 `data/backups_close/quant/<日期>/`。
- PIT 数据（`quant_research/data/pit/*.parquet`）是可重建的数据缓存：parquet 会随 `DSA_Ledger_CloseBackup`（以及启用后的 `DSA_Offsite_Copy`）的 quant 快照另存一份，raw CSV 缓存不在；
  恢复顺序与验收见 §2.2，不把它当作账户真源，也不要求在每日账户备份里。

## 已知局限

- 只覆盖单机场景：整机损毁期间账本不可用，本文不提供高可用或双机热备。
- 备份落在本地目录，未覆盖异地容灾；机器连同磁盘一起丢失时只能依赖异地副本。
- 计划任务注册命令针对 Windows，其他平台的等价调度需自行适配。
- 还原后需人工确认最近一个交易日的 PIT 截面与 marks 是否补齐，脚本不会自动回填历史缺口。
