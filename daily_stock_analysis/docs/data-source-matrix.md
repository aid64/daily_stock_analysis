# 数据源矩阵（Data Source Matrix）

> 定位：逐源事实清单与限频纪律，配合对比盘与主流程的 fallback 链路查阅 ｜ 最近修订：2026-11-14
> 关联文档：`docs/strategy-compare-deck.md`（运维真源）
> 状态：真源（数据源事实与限频）｜最近修订：2026-10-31

> 2026-10-03 建立并实测；2026-10-31 增补可转债 PIT 链路。对比盘与主流程的数据源全景——每个源：能力/状态/限制/用途。
> 原则：任何单源故障不得拖垮流程（数据链自动降级）；阈值信号**当前为单源+保守回落**（多源交叉验证尚未实施，见 §六 纪律第 1 条）。
> 关联：[文档索引](INDEX.md)、[文档编写规范](DOCUMENTATION-STANDARD.md)

## 一、实时行情（优先级链：`REALTIME_SOURCE_PRIORITY`）

| 源 | 优先级 | 状态 | 限制 | 实测 |
|---|---|---|---|---|
| **TickFlow** | **第1（用户配置最高）** | ✅ 主力 | 官方口径（Free/A 股）：日线 **1标的/次** 10/min（周期 1d/1w/1M/1Q/1Y）；实时 **5标的/次** 10/min。上列限额为官方公告值，本仓仅实测"实时/K线可取"与接口可用性，**未逐项实测限频**；fetcher 本地 BATCH_SIZE=100 为并发分批非 API 批量 | 实时/K线实测成功；`get_main_indices` ✅ |
| tushare | P-1（日频/实时均高优先） | ✅ 主力 | 官方 15000 积分档 **500 次/分钟**——本仓仅在**已验证端点子集**（§二 15 个接口）下使用，不推广到全部端点；daily 单次 6000 行需分页/分日 | 多接口实测 |
| 腾讯直连 | 链内+审计直连 | ✅ | 无 | 全市场 |
| 东财 efinance/akshare | 链内 | ⚠ 不稳定 | 盘后/晚间频繁 RemoteDisconnected | 降级链正常 |
| 新浪/PyTDX/Baostock/Yfinance | 链内兜底 | ✅ | 各自限制 | 降级链正常 |

**TickFlow 独有接口**（2026-10-03 实测）：`get_main_indices`（主要指数完整行情）✅；`get_market_stats`/`get_sector_rankings` 返回 None（fail-open，待查）。

## 二、tushare 15000 积分接口（15/16 实测可用）

| 接口 | 用途 | 已落地 |
|---|---|---|
| daily_basic | 市值/估值/换手（K/M 槽选股、快照补列） | ✅ |
| stock_basic / daily / index_daily / index_dailybasic | 基础数据、PE 分位总闸（10年PE） | ✅ |
| moneyflow_hsgt | 北向净买入（L 槽信号） | ✅ |
| cb_daily / forecast / stk_holdernumber / fund_div | E2/I/M 槽核心 | ✅ |
| **limit_list_d** | 全市场跌停家数（熔断第三信号） | ✅ |
| **cyq_perf / cyq_chips** | 真·筹码获利比例（M 槽二次验证） | ✅ |
| moneyflow | 个股资金流（J 崩刀过滤） | 清单 |
| income / sw_daily / margin / top_list / block_trade / hk_hold / repurchase / dividend | 排雷/行业/情绪/事件 | 备用 |
| report_rc | 研报评级 | ⚠ 额度 10 次/天 |
| tracker | 一致预期 | ❌ 接口名无效 |

## 三、akshare（独立补充源）

| 接口 | 状态 | 用途 |
|---|---|---|
| stock_zh_a_spot_em | ⚠ 不稳定（晚间频繁断连） | 全市场快照（降级→新浪，缺列由 tushare 补） |
| fund_etf_spot_em | ⚠ 不稳定 | ETF 快照 |
| stock_notice_report | ✅ | 全市场公告流（X 事件扫描核心） |
| stock_zt_pool_dtgc_em | ✅ | 跌停池（9 行/日，与 limit_list_d 交叉验证） |
| stock_margin_sse | ✅ | 两融明细 |
| stock_index_pe_lg | ⚠ 仅 258 行 | PE 分位兜底（主源 tushare） |
| stock_news_em | ❌ 参数/解析异常 | 个股新闻（观察，待换接口） |

## 四、baostock（交叉验证源）

- ✅ 日线（复权）稳定；Sequoia-X 主数据源
- **audit 多源一致性检查**：baostock vs 腾讯 同标的收盘偏差 ≤0.5%（实测 4.432=4.432 PASS）

## 五、可转债 PIT（东财 `RPTA_WEB_KZZ_LS`）

> 2026-10-31 增补。E/H 转债专家与账户操作单的输入；运维入口见 [对比盘 §8.4](strategy-compare-deck.md)。

| 项 | 说明 |
|---|---|
| 接口 | 东方财富 `datacenter-web.eastmoney.com/api/data/get`，`type=RPTA_WEB_KZZ_LS`；按 `DATE`/`FCLOSE`/`SWAPOR` **字段名**解析，不依赖 akshare 列位 |
| 增量 | `quant_research/scripts/update_pit_tail.py`：当前目标债 → 活跃券（120 天内，缓存最旧优先）→ 陈旧券；`.tail_cursor.json` 滚动续跑；只请求 `date>=last_date` 的缺失区间，已到完成日直接跳过 |
| 装配 | `quant_research/scripts/build_pit_snapshot.py --assemble-only --start 2018`；raw CSV 与 parquet 均临时文件 + `os.replace` 原子写 |
| 快照 | `quant_research/data/pit/convertible_pit.parquet`：`as_of/symbol/price/premium_rate/rating/list_date/maturity_date/issue_size` |
| 调度 | `DSA_PIT_Daily` 周一至周六 07:30 active；`DSA_PIT_WeeklyFull` 周日 04:00 full；`DSA_PIT_Close` 周一至周五 16:40 active；09:00 管线 `--limit 150` 兜底 |
| 完成日 | 15:30 前排除当天盘中行；周末/节假日 cutoff 回退上一交易日；盘中只允许已完成交易日 |
| 截面保护 | 尾部日截面 < 前一日 60% → 视为增量未完成并裁掉；内部日 < 邻域中位数 60% → 写入 `coverage.json.partial_dates` 并告警（不静默删历史） |
| 锁 | `quant_research/data/pit/.pit_update.lock.json` 与装配共用；持锁进程存活时另一进程跳过（返回 0，但后续新鲜度护栏会阻断操作单） |

**失败模式与处置**：

| 现象 | 根因 | 处置 |
|---|---|---|
| `ValueError`/列位错乱 | 东财新增列，akshare 固定列位失效 | 已改为字段名解析；不要回退到 akshare 包装 |
| 部分日截面（如 95/292） | 盘前任务被休眠/锁竞争跳过，管线 50 只/轮在弱网下补不完 | `DSA_PIT_Close` 16:40 收盘后补齐；手工 `update_pit_tail.py --active-only --time-budget 2700` → assemble |
| PIT 末端落后最近完整交易日 | 增量未完成或装配裁剪 | 管线日期护栏阻断操作单；盘前 `morning_check` FAIL；审计 `PIT 新鲜度` WARN |
| 单券请求慢/失败 | 东财网络抖动 10054/10060 | 连接/读取超时 8s/20s、3 次退避；失败计入 `failed`，下一轮滚动续跑 |
| 退出码/告警 | 活跃券或当前目标债失败；陈旧/退市券历史缺口 | 活跃失败 → rc=1（重试/告警）；仅陈旧失败 → rc=0 并 warning，避免周全量每周固定误报 |

**手工检查/恢复**（在 `quant_research/` 下）：

```bash
py scripts/update_pit_tail.py --active-only --time-budget 2700
py scripts/build_pit_snapshot.py --assemble-only --start 2018
py -c "import pandas as pd; d=pd.read_parquet('data/pit/convertible_pit.parquet',columns=['as_of','symbol']); print(d['as_of'].max(), d[d['as_of']==d['as_of'].max()]['symbol'].nunique())"
```

2026-10-30 修复后基线：raw 10-28/29/30 各 295 只，parquet 末端 10-30 截面 292 只；低于 200 只或落后最近已完成交易日应视为异常。

## 六、限频对策略的影响（官方口径 2026-10-03）

- **tushare 官方 500 次/分**（已验证端点子集）：月度窗的全市场循环（I=40次/J=21次/M=2次）无压力；daily 6000 行上限靠分日调用绕开
- **TickFlow 官方 10/min**（本仓未逐项实测限频）：实时批量≤5 → 18 槽全量预热需 4 批；**周/月/季/年线**接口可用于 G/H 引擎降拉取量（月线 450 天≈15 根，待预注册后启用）
- 东财 KZZ LS：逐券约 5s（含网络），无公开配额；靠逐券节流（默认 0.8s）与滚动游标控制，不并发轰炸
- 三者限频独立，互不挤占——实时走 TickFlow、历史走 tushare、转债 PIT 走东财是最优分工

## 七、纪律

1. 阈值信号（熔断/PE分位/E2）**双源交叉验证未实施**——当前为单源+保守回落：数据失败时不动仓位（E2 缺数据保持仓位、熔断信号缺失不触发、PE分位走乐咕兜底），禁止把缺数据当作有效触发
2. 单源限速（tickflow 10/min、report_rc 10/天、tushare 积分）——调用前查缓存，禁止无谓重复拉取
3. 新数据源接入必须先进本矩阵登记+实测，再写代码

## 回滚与已知局限

| 场景 | 操作 | 校验 |
| --- | --- | --- |
| 新接入的增强源不稳定 | 保持 fail-open 回退到免费源；必要时移除该源凭据并重启服务 | 日志中该源不再被调用，主流程仍出报告 |
| 限频策略调得过激 | 退回单源 + 保守回落口径 | 阈值信号恢复单源判断，不再出现交叉验证冲突 |
| 上游接口变更导致整段失效 | 在本矩阵记录失效日期与现象，启用同能力备用源 | 该能力项仍有可用源 |

已知局限：

- 阈值信号当前为单源 + 保守回落，多源交叉验证尚未实施，价格分歧不会被自动否决。
- 实测结论带日期口径，接口与限额随时可能变化，本矩阵不承诺长期有效。
- TickFlow 能力按套餐权限分层，权限不足时 fail-open 回退，不能当作全市场唯一来源。
