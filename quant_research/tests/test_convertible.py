"""可转债双低策略测试

覆盖：评级排序 / 代码归一化 / 双低评分过滤 / 回测引擎冒烟。
评分与回测均用合成数据，不依赖网络。
"""
from __future__ import annotations

import logging
import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from quant_research.backtest.convertible import (
    ConvertibleDoubleLow,
    PITConvertibleDoubleLowExpert,
    compute_double_low_scores,
    load_pit_snapshot,
    normalize_cb_symbol,
    rating_rank,
    snapshot_picks,
    validate_pit_snapshot,
)
from quant_research.backtest.engine import BacktestEngine
from quant_research.config.schema import (
    AppConfig,
    BacktestConfig,
    DataConfig,
    DataSource,
    TushareConfig,
)

_BUILD_PIT_SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "build_pit_snapshot.py"
_BUILD_PIT_SPEC = importlib.util.spec_from_file_location("build_pit_snapshot", _BUILD_PIT_SCRIPT)
build_pit_snapshot = importlib.util.module_from_spec(_BUILD_PIT_SPEC)
assert _BUILD_PIT_SPEC.loader is not None
_BUILD_PIT_SPEC.loader.exec_module(build_pit_snapshot)


def _make_config(initial_capital: float = 10000.0) -> AppConfig:
    return AppConfig(
        data=DataConfig(primary=DataSource.BAOSTOCK),
        tushare=TushareConfig(token=""),
        backtest=BacktestConfig(initial_capital=initial_capital),
    )


def _make_bond_df() -> pd.DataFrame:
    return pd.DataFrame({
        "symbol": ["123456.SZ", "110000.SH", "123457.SZ", "110001.SH", "128000.SZ"],
        "price": [100.0, 130.0, 95.0, 120.0, 108.0],
        "premium_rate": [5.0, 25.0, 3.0, 8.0, -2.0],
        "rating": ["AA", "AA", "A+", "AA+", "AA-"],
        "list_date": ["2024-06-01"] * 5,
    })


def _make_bond_bars(n: int = 60, start_price: float = 100.0, drift: float = 0.0) -> pd.DataFrame:
    dates = pd.bdate_range("2026-06-01", periods=n)
    close = start_price * (1.0 + drift) ** np.arange(n)
    return pd.DataFrame({
        "date": dates,
        "open": close,
        "high": close * 1.005,
        "low": close * 0.995,
        "close": close,
        "volume": np.full(n, 1e6),
        "amount": close * 1e6,
    })


class TestRatingRank:
    def test_order(self):
        assert rating_rank("AAA") < rating_rank("AA+") < rating_rank("AA") < rating_rank("AA-")
        assert rating_rank("AA-") < rating_rank("A+")

    def test_unknown_is_worst(self):
        assert rating_rank("NR") == len([ "AAA", "AA+", "AA", "AA-", "A+", "A", "A-",
                                          "BBB+", "BBB", "BBB-", "BB+", "BB", "B+"])

    def test_case_insensitive(self):
        assert rating_rank("aa-") == rating_rank("AA-")


class TestNormalizeSymbol:
    def test_sh(self):
        assert normalize_cb_symbol("110000") == "110000.SH"
        assert normalize_cb_symbol("110076") == "110076.SH"

    def test_sz(self):
        assert normalize_cb_symbol("128134") == "128134.SZ"
        assert normalize_cb_symbol("123065") == "123065.SZ"

    def test_already_normalized(self):
        assert normalize_cb_symbol("123456.SZ") == "123456.SZ"


class TestDoubleLowScores:
    def test_ranking(self):
        df = _make_bond_df()
        picks = compute_double_low_scores(df, top_n=10, min_rating="AA-", max_premium=20.0)
        # 双低 = price + premium；123456(100+5=105) 最低排第一
        assert picks.iloc[0]["double_low"] == pytest.approx(105.0)
        # 110000（溢价 25 > 20）与 123457（评级 A+ < AA-）被过滤
        assert "110000.SH" not in picks["symbol"].values
        assert "123457.SZ" not in picks["symbol"].values

    def test_median_price_filter(self):
        df = _make_bond_df()
        # max_price_median=True → 价格 120 的 110001 被剔除（高于中位 108）
        picks = compute_double_low_scores(df, top_n=10, min_rating="AA-", max_premium=20.0,
                                          max_price_median=True)
        assert "110001.SH" not in picks["symbol"].values

    def test_new_bond_excluded(self):
        df = _make_bond_df()
        df.loc[0, "list_date"] = "2026-08-01"  # 次新债
        picks = compute_double_low_scores(df, top_n=10, min_rating="AA-", max_premium=20.0,
                                          exclude_new_days=30, as_of="2026-08-15")
        assert "123456.SZ" not in picks["symbol"].values

    def test_missing_columns_raise(self):
        with pytest.raises(ValueError, match="缺必要列"):
            compute_double_low_scores(pd.DataFrame({"symbol": ["1"], "price": [1.0]}))


    def test_min_price_lower_bound(self):
        """min_price 下限：低于该价的不选（挡低价信用风险债）。

        2026-11-21 实测 2026-11-20 池内有 3 只价格 <115，属「价格低但基本面差」；
        社区双低轮动（ConvertBondWheel 默认 min_price=115）同设下限。
        """
        # 123457 原评级 A+（会被评级过滤掉），先升到 AA 让它只剩价格这一个维度
        df2 = _make_bond_df()
        df2.loc[2, "rating"] = "AA"
        without = compute_double_low_scores(df2, top_n=10, min_rating="AA-", max_premium=20.0,
                                           max_price_median=False)
        assert "123457.SZ" in without["symbol"].values
        with_bound = compute_double_low_scores(df2, top_n=10, min_rating="AA-", max_premium=20.0,
                                              max_price_median=False, min_price=115.0)
        assert "123457.SZ" not in with_bound["symbol"].values

    def test_min_double_low_lower_bound(self):
        """min_double_low 下限：双低值（价格+溢价）过低的不选。

        挡「低价高溢价」的伪双低标的；默认 None 保持既有语义不变。
        """
        df = _make_bond_df()
        # 123456: 100+5=105；128000: 108-2=106 → 都低于 125
        without = compute_double_low_scores(df, top_n=10, min_rating="AA-", max_premium=20.0,
                                           max_price_median=False)
        assert "123456.SZ" in without["symbol"].values
        with_bound = compute_double_low_scores(df, top_n=10, min_rating="AA-", max_premium=20.0,
                                              max_price_median=False, min_double_low=125.0)
        assert "123456.SZ" not in with_bound["symbol"].values
        assert "128000.SZ" not in with_bound["symbol"].values

    def test_min_issue_size_lower_bound(self):
        """min_issue_size 下限：剩余规模不足的不选；缺列时该条自动跳过。

        社区实践 min_curr_iss_amt=9（亿元），小盘债流动性差、易被操纵。
        """
        df = _make_bond_df()
        df["issue_size"] = [20.0, 20.0, 20.0, 20.0, 3.0]  # 128000 仅 3 亿
        without = compute_double_low_scores(df, top_n=10, min_rating="AA-", max_premium=20.0,
                                           max_price_median=False)
        assert "128000.SZ" in without["symbol"].values
        with_bound = compute_double_low_scores(df, top_n=10, min_rating="AA-", max_premium=20.0,
                                              max_price_median=False, min_issue_size=9.0)
        assert "128000.SZ" not in with_bound["symbol"].values
        # 缺 issue_size 列时不报错、该条自动跳过
        df_no_col = _make_bond_df()
        ok = compute_double_low_scores(df_no_col, top_n=10, min_rating="AA-", max_premium=20.0,
                                      max_price_median=False, min_issue_size=9.0)
        assert "128000.SZ" in ok["symbol"].values

    def test_lower_bounds_default_off(self):
        """三条下限默认 None：不传时结果与引入前完全一致（向后兼容）。"""
        df = _make_bond_df()
        a = compute_double_low_scores(df, top_n=10, min_rating="AA-", max_premium=20.0,
                                     max_price_median=False)
        b = compute_double_low_scores(df, top_n=10, min_rating="AA-", max_premium=20.0,
                                     max_price_median=False, min_price=None,
                                     min_double_low=None, min_issue_size=None)
        assert list(a["symbol"]) == list(b["symbol"])

    def test_snapshot_picks_returns_list(self):
        picks = snapshot_picks(_make_bond_df(), top_n=2, min_rating="AA-", max_premium=20.0)
        assert isinstance(picks, list)
        assert len(picks) == 2


class TestConvertibleDoubleLowEngine:
    def test_smoke_runs(self):
        """双低策略引擎冒烟：选 2 只、月调仓、不崩"""
        cfg = _make_config()
        engine = BacktestEngine(cfg, logger=logging.getLogger("test"))
        bond_df = pd.DataFrame({
            "symbol": ["B1.SZ", "B2.SZ", "B3.SZ"],
            "price": [100.0, 105.0, 150.0],
            "premium_rate": [3.0, 6.0, 30.0],
            "rating": ["AA", "AA", "AA"],
            "list_date": ["2024-01-01"] * 3,
        })
        feeds = {
            "B1.SZ": _make_bond_bars(80, 100.0, 0.002),
            "B2.SZ": _make_bond_bars(80, 105.0, 0.001),
            "B3.SZ": _make_bond_bars(80, 150.0, 0.0),
        }
        params = {
            "bond_table": bond_df,
            "top_n": 2,
            "min_rating": "AA-",
            "max_premium": 20.0,
            "rebalance_freq": "M",
            "lot_size": 10,
        }
        result = engine.run(ConvertibleDoubleLow, params, feeds)
        assert result.final_value > 0
        assert result.total_trades >= 0  # 冒烟：不崩即可

    def test_requires_bond_table(self):
        """缺 bond_table 参数应报错"""
        cfg = _make_config()
        engine = BacktestEngine(cfg, logger=logging.getLogger("test"))
        feeds = {"B1.SZ": _make_bond_bars(30)}
        with pytest.raises(ValueError, match="需要 bond_table"):
            engine.run(ConvertibleDoubleLow, {"top_n": 1}, feeds)


class TestPITConvertibleDoubleLow:
    def _pit(self):
        return pd.DataFrame({
            "as_of": ["2026-06-01", "2026-06-01", "2026-06-08"],
            "symbol": ["110076", "128134.SZ", "110076.SH"],
            "price": [110.0, 112.0, 120.0],
            "premium_rate": [5.0, 3.0, 5.0],
            "rating": ["AA", "AA+", "AA"],
            "list_date": ["2024-01-01"] * 3,
        })

    def test_requires_complete_pit_columns(self):
        with pytest.raises(ValueError, match="缺少字段"):
            PITConvertibleDoubleLowExpert(self._pit().drop(columns=["rating"]))

    def test_normalizes_symbols_and_keeps_as_of(self):
        expert = PITConvertibleDoubleLowExpert(self._pit(), top_n=5)
        assert set(expert._pit_table["symbol"]) == {"110076.SH", "128134.SZ"}
        assert expert._pit_table["as_of"].dt.strftime("%Y-%m-%d").unique().tolist() == [
            "2026-06-01", "2026-06-08"
        ]

    def test_load_pit_snapshot_rejects_unknown_extension(self, tmp_path):
        path = tmp_path / "pit.txt"
        path.write_text("invalid", encoding="utf-8")
        with pytest.raises(ValueError, match="仅支持"):
            load_pit_snapshot(path)

    def test_load_pit_snapshot_requires_columns(self, tmp_path):
        path = tmp_path / "pit.csv"
        pd.DataFrame({"as_of": ["2026-06-01"], "symbol": ["110076.SH"]}).to_csv(
            path, index=False
        )
        with pytest.raises(ValueError, match="缺少字段"):
            load_pit_snapshot(path)

    def test_validate_pit_snapshot_reports_requested_universe_gap(self):
        report = validate_pit_snapshot(
            self._pit(),
            start="2026-01-01",
            end="2026-12-31",
            requested_symbols=["110076.SH", "128134.SZ", "123456.SZ", "999999.SZ"],
        )
        assert report["requested_symbols"] == 4
        assert report["distinct_symbols"] == 2
        assert report["universe_coverage"] == pytest.approx(2 / 4)
        assert report["missing_symbols"] == ["123456.SZ", "999999.SZ"]

    def test_collection_audit_classifies_missing_raw_data(self, tmp_path):
        raw_dir = tmp_path / "raw"
        cached = raw_dir / "110076.SH"
        cached.mkdir(parents=True)
        (cached / "meta.json").write_text("{}", encoding="utf-8")
        (cached / "2026.csv").write_text("date,close,premium_rate\n", encoding="utf-8")
        no_pit = raw_dir / "128134.SZ"
        no_pit.mkdir()
        (no_pit / "meta.json").write_text("{}", encoding="utf-8")
        (no_pit / "2026.csv").write_text("date,close,premium_rate\n", encoding="utf-8")

        audit = build_pit_snapshot._collection_audit(
            ["110076.SH", "128134.SZ", "123456.SZ"], raw_dir, self._pit()
        )

        assert audit["missing_meta_symbols"] == ["123456.SZ"]
        assert audit["missing_daily_symbols"] == []
        assert audit["no_usable_pit_symbols"] == []
        assert audit["observed_lifecycle"]["110076.SH"] == {
            "first_observed": "2026-06-01",
            "last_observed": "2026-06-08",
        }

    def _pit_v2(self):
        """v2 过滤测试数据：3 只券覆盖三类剔除场景 + 1 只正常保留。"""
        return pd.DataFrame({
            "as_of": ["2026-06-01"] * 4,
            "symbol": ["110076.SH", "128134.SZ", "113042.SH", "113524.SH"],
            "price": [150.0, 112.0, 105.0, 110.0],
            "premium_rate": [5.0, 3.0, 30.0, 8.0],
            "rating": ["AA", "AA+", "AAA", "AA"],
            "list_date": ["2024-01-01"] * 4,
            "maturity_date": ["2026-09-01", "2030-01-01", "2030-01-01", "2030-01-01"],
        })

    def test_v2_filter_excludes_high_conv_value(self):
        # 110076: conv_value = 150/(1.05) = 142.9 > 135 → 强赎风险区剔除
        expert = PITConvertibleDoubleLowExpert(
            self._pit_v2(), top_n=5, max_conv_value=135.0
        )
        snapshot = expert._pit_table[expert._pit_table["as_of"] == pd.Timestamp("2026-06-01")]
        filtered = expert._apply_v2_filters(snapshot, pd.Timestamp("2026-06-01"))
        assert "110076.SH" not in set(filtered["symbol"])
        assert {"128134.SZ", "113524.SH"} <= set(filtered["symbol"])

    def test_v2_filter_excludes_near_maturity(self):
        # 110076 maturity=2026-09-01，as_of=2026-06-01 剩余 92 天 < 365 → 临期剔除
        expert = PITConvertibleDoubleLowExpert(
            self._pit_v2(), top_n=5, min_maturity_days=365
        )
        snapshot = expert._pit_table[expert._pit_table["as_of"] == pd.Timestamp("2026-06-01")]
        filtered = expert._apply_v2_filters(snapshot, pd.Timestamp("2026-06-01"))
        assert "110076.SH" not in set(filtered["symbol"])
        assert "113524.SH" in set(filtered["symbol"])

    def test_v2_filter_excludes_high_price(self):
        expert = PITConvertibleDoubleLowExpert(self._pit_v2(), top_n=5, max_price=120.0)
        snapshot = expert._pit_table[expert._pit_table["as_of"] == pd.Timestamp("2026-06-01")]
        filtered = expert._apply_v2_filters(snapshot, pd.Timestamp("2026-06-01"))
        assert "110076.SH" not in set(filtered["symbol"])

    def test_v2_filters_default_off_backward_compatible(self):
        # 默认 None 时不过滤（向后兼容）：高转股价值/临期/高价全部保留
        expert = PITConvertibleDoubleLowExpert(self._pit_v2(), top_n=5)
        snapshot = expert._pit_table[expert._pit_table["as_of"] == pd.Timestamp("2026-06-01")]
        filtered = expert._apply_v2_filters(snapshot, pd.Timestamp("2026-06-01"))
        assert len(filtered) == 4

    def test_v2_filter_tolerates_missing_maturity_column(self):
        # 无 maturity_date 列时 min_maturity_days 静默跳过（宽容）
        pit = self._pit_v2().drop(columns=["maturity_date"])
        expert = PITConvertibleDoubleLowExpert(pit, top_n=5, min_maturity_days=365)
        snapshot = expert._pit_table[expert._pit_table["as_of"] == pd.Timestamp("2026-06-01")]
        filtered = expert._apply_v2_filters(snapshot, pd.Timestamp("2026-06-01"))
        assert len(filtered) == 4

    def test_min_candidates_default_off(self):
        # 默认 None：不启用池规模下限（向后兼容）
        expert = PITConvertibleDoubleLowExpert(self._pit_v2(), top_n=5)
        assert expert.min_candidates is None

    def test_min_candidates_pool_semantics(self):
        # 池语义：阈值比较的是完整过滤链后的候选数（评级→溢价→中位→新债），
        # 不是 v2 过滤后的 snapshot 行数。4 只样本经 compute 同口径过滤后
        # （中位数过滤约砍半）剩余 < 4，min_candidates=4 应触发退出。
        expert = PITConvertibleDoubleLowExpert(
            self._pit_v2(), top_n=5, min_candidates=4
        )
        # 模拟 _snapshot 输出：as_of 当日行
        snapshot = expert._pit_table[expert._pit_table["as_of"] == pd.Timestamp("2026-06-01")].copy()
        from quant_research.backtest.convertible import _filter_double_low_pool
        pool = _filter_double_low_pool(
            snapshot,
            min_rating=expert.min_rating,
            max_premium=expert.max_premium,
            exclude_new_days=expert.exclude_new_days,
            max_price_median=True,
            as_of="2026-06-01",
        )
        assert len(pool) < 4  # 中位数过滤后不足 4 只
        assert expert.min_candidates is not None and len(pool) < expert.min_candidates


class TestPITPricesToFeed:
    """H 槽 CB feed 生成（单一真源）: 债券价格序列 → backtrader OHLCV。"""

    def _table(self):
        return pd.DataFrame({
            "as_of": pd.to_datetime(["2026-06-01", "2026-06-03", "2026-06-08"]),
            "symbol": ["110076.SH"] * 3,
            "price": [110.0, 111.5, 120.0],
            "premium_rate": [5.0, 5.0, 5.0],
            "rating": ["AA"] * 3,
            "list_date": pd.to_datetime(["2024-01-01"] * 3),
        })

    def test_feed_shape_and_values(self):
        from quant_research.backtest.convertible.snapshot import pit_prices_to_feed
        feed = pit_prices_to_feed(self._table(), "110076.SH")
        assert len(feed) == 3
        assert list(feed.columns) == ["open", "high", "low", "close",
                                      "volume", "amount", "openinterest"]
        assert feed["close"].tolist() == [110.0, 111.5, 120.0]
        assert feed.index.name == "date"
        assert feed.index.is_monotonic_increasing
        # amount=0 → 动量/均值回归的流动性过滤不选债券
        assert (feed["amount"] == 0).all()

    def test_drops_nonpositive_and_nan_prices(self):
        from quant_research.backtest.convertible.snapshot import pit_prices_to_feed
        table = self._table()
        table.loc[1, "price"] = 0.0        # 停牌/异常价剔除
        table.loc[2, "price"] = float("nan")
        feed = pit_prices_to_feed(table, "110076.SH")
        assert len(feed) == 1
        assert feed["close"].iloc[0] == 110.0

    def test_unknown_symbol_yields_empty(self):
        from quant_research.backtest.convertible.snapshot import pit_prices_to_feed
        assert pit_prices_to_feed(self._table(), "999999.SH").empty


class TestPITExpertFeedDependency:
    """H 槽"四专家"声明的机制证明：无 feed → 空选(现金)；有 feed → 真实参与。"""

    def _pit(self):
        rows = []
        for i in range(40):   # 40 只 → 价格中位数过滤后约 20 只 ≥ min_candidates=15
            rows.append({
                "as_of": pd.Timestamp("2026-06-01"),
                "symbol": f"11{i:04d}.SH",
                "price": 100.0 + i,
                "premium_rate": 5.0,
                "rating": "AA",
                "list_date": pd.Timestamp("2024-01-01"),
                "maturity_date": pd.Timestamp("2030-01-01"),
            })
        return pd.DataFrame(rows)

    class _Series:
        def __init__(self, name, price):
            self.name = name
            self._price = price

        def last_close(self):
            return self._price

    class _View:
        def __init__(self, series):
            self._series = series

        def all_series(self):
            return list(self._series)

        def current_date(self):
            return pd.Timestamp("2026-06-01").date()

    def _expert(self):
        return PITConvertibleDoubleLowExpert(
            self._pit(), top_n=5, min_candidates=15,
            max_conv_value=135.0, min_maturity_days=365,
        )

    def test_no_feed_yields_empty_selection(self):
        """无 feed（datas 里没有这些券）→ 全部候选被无价格过滤 → 空选。"""
        picks = self._expert().select(self._View([]))
        assert picks == {}

    def test_with_feed_expert_participates(self):
        """有 feed（CB price feed 注入）→ 专家按双低选出目标券。"""
        view = self._View([self._Series(f"11{i:04d}.SH", 100.0 + i) for i in range(40)])
        picks = self._expert().select(view)
        assert len(picks) == 5
        assert all(v == pytest.approx(0.2) for v in picks.values())
        assert all(s.endswith(".SH") for s in picks)
