# quant_research

> 定位：独立个人量化研究子项目入口，涵盖 PIT 数据管线、因子评估、成本感知回测与过拟合审计
> 状态：参考
> 关联：[quant 文档索引](docs/INDEX.md)、[项目交接](HANDOFF.md)、[文档编写规范](../daily_stock_analysis/docs/DOCUMENTATION-STANDARD.md)
> 最近修订：2026-12-03

独立个人量化研究子项目：PIT 数据管线、因子注册、成本感知回测、过拟合审计。

## 状态

433 项离线测试 + 2 项网络冒烟。当前状态、2026-12-03 勘误与交接事项见 [`HANDOFF.md`](HANDOFF.md)；文档导航见 [`docs/INDEX.md`](docs/INDEX.md)；历史交付见 [`docs/ROADMAP-V2.md`](docs/ROADMAP-V2.md)，深度审视见 [`docs/ROADMAP.md`](docs/ROADMAP.md)。

## 快速开始

```bash
# 1) 安装（锁版本，见下方"可复现性"）
pip install -r requirements.lock.txt
pip install -e .

# 2) 测试（离线套件；`-m network` 为数据源冒烟）
py -m pytest -q -m "not network"

# 3) 回测（两段式转债双低，季频，真实费率；终点严守 holdout 边界 2026-08-08）
py scripts/run_cb_backtest.py --pit data/pit/convertible_pit.parquet \
    --start 2020-01-01 --end 2026-08-08
```

## 目录结构

```text
quant_research/
├── quant_research/       # 主包
│   ├── core/             # 数据面板 / 因子注册 / MWU 融合 / RuleBook / 过拟合审计 / 实验注册
│   ├── data/             # 多源数据客户端 (akshare/tushare/baostock/iFinD) + parquet 缓存
│   ├── backtest/         # 引擎 (backtrader) / 转债选债 / 两段式回测 / RuleBook 强制闸
│   ├── trade/            # PaperBroker / 整数手 sizer / 执行器
│   └── config/           # omegaconf + pydantic 配置
├── scripts/              # CLI 入口（回测 / 数据采集 / 审计 / paper tracking）
├── tests/                # 299 项测试（+2 network 冒烟）
├── data/                 # PIT 快照 + raw 缓存（gitignore，可重建）
└── docs/                 # INDEX / ROADMAP / 预注册文档
```

## 可复现性

1. 依赖锁定：`pip install -r requirements.lock.txt`（版本精确）。
2. 随机种子：回测/选债路径为确定性（无随机调用）；含随机数的研究（CSCV 置换、bootstrap）使用固定 seed 并记录到实验注册。
3. 数据版本：PIT 快照与冻结 feed 均记录 SHA-256（HANDOFF.md / 实验注册）。
4. 一键重建：`bash scripts/rebuild_all.sh`（raw 缓存 → PIT → 快照）。

## 免责声明

仅供学习和研究使用，不构成投资建议。
