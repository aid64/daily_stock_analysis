# -*- coding: utf-8 -*-
"""v6.0 跨资产集中动量 ETF 引擎与 YTM/E3 Bug 修复的离线单元测试"""
from __future__ import annotations

import importlib.util
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from quant_research.backtest.cross_asset_etf import (
    CrossAssetConfig,
    build_price_panel,
    build_zhangle_conditional_orders,
    compute_atr14,
    resolve_active_pool_with_substitutes,
    run_cross_asset_backtest,
    score_universe,
    select_targets_with_buffer,
    weighted_r2_log_slope,
)

_SCRIPTS_DIR = Path(__file__).resolve().parents[1] / "scripts"


def _load_script(name: str):
    spec = importlib.util.spec_from_file_location(name, _SCRIPTS_DIR / f"{name}.py")
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _make_trend_df(start: str, n: int, daily_rate: float, base: float = 1.0) -> pd.DataFrame:
    dates = pd.bdate_range(start, periods=n)
    close = base * (1.0 + daily_rate) ** np.arange(n)
    return pd.DataFrame({
        "date": dates,
        "open": close * 0.999,
        "high": close * 1.005,
        "low": close * 0.995,
        "close": close,
        "volume": np.full(n, 1_000_000.0),
        "amount": close * 1_000_000.0,
    })


class TestWeightedR2LogSlope:
    def test_smooth_uptrend_beats_noisy_uptrend(self):
        smooth = 1.0 * (1.004 ** np.arange(25))
        rng = np.random.default_rng(42)
        noisy = smooth * (1.0 + rng.normal(0.0, 0.03, size=25))
        s_smooth = weighted_r2_log_slope(smooth)
        s_noisy = weighted_r2_log_slope(noisy)
        assert np.isfinite(s_smooth) and s_smooth > 0.5
        assert s_smooth > s_noisy

    def test_invalid_inputs_return_nan(self):
        assert np.isnan(weighted_r2_log_slope(np.array([1.0, 2.0])))
        assert np.isnan(weighted_r2_log_slope(np.array([1.0, np.nan, 1.1, 1.2, 1.3])))
        assert np.isnan(weighted_r2_log_slope(np.array([1.0, 0.0, 1.1, 1.2, 1.3])))


class TestZeroLookaheadAndGuards:
    def test_score_universe_is_strictly_past_only(self):
        feeds = {
            "510300.SH": _make_trend_df("2024-01-02", 40, 0.002),
            "513100.SH": _make_trend_df("2024-01-02", 40, 0.003),
        }
        cfg = CrossAssetConfig(symbols=("510300.SH", "513100.SH"), lookback=20)
        px_raw, px_mtm = build_price_panel(feeds, cfg.symbols)
        s1 = score_universe(px_mtm, px_raw, 25, cfg)

        # 篡改第 25 日（当日）收盘价，得分必须完全不变（零未来函数）
        px_raw_mod = px_raw.copy()
        px_mtm_mod = px_mtm.copy()
        px_raw_mod.iloc[25, 0] *= 10.0
        px_mtm_mod.iloc[25, 0] *= 10.0
        s2 = score_universe(px_mtm_mod, px_raw_mod, 25, cfg)
        assert s1 == s2

    def test_qdii_premium_gate_blocks_overpriced_etf(self):
        feeds = {
            "510300.SH": _make_trend_df("2024-01-02", 40, 0.002),
            "513100.SH": _make_trend_df("2024-01-02", 40, 0.004),
            "159985.SZ": _make_trend_df("2024-01-02", 40, 0.005),
        }
        cfg = CrossAssetConfig(
            symbols=("510300.SH", "513100.SH", "159985.SZ"), lookback=20, max_qdii_premium_pct=5.0
        )
        px_raw, px_mtm = build_price_panel(feeds, cfg.symbols)
        # QDII（513100.SH）与非 QDII 商品 ETF（159985.SZ）溢价 > 5% 均须被拦截
        scores = score_universe(
            px_mtm, px_raw, 25, cfg, qdii_premiums={"513100.SH": 8.5, "159985.SZ": 6.2}
        )
        assert "513100.SH" not in scores
        assert "159985.SZ" not in scores
        assert "510300.SH" in scores

    def test_single_day_crash_guard_blocks_entry(self):
        df = _make_trend_df("2024-01-02", 40, 0.004)
        # 昨日暴跌 -6%
        df.loc[24, "close"] = df.loc[23, "close"] * 0.94
        cfg = CrossAssetConfig(symbols=("510300.SH",), lookback=20, max_1d_drop=-0.04)
        px_raw, px_mtm = build_price_panel({"510300.SH": df}, cfg.symbols)
        scores = score_universe(px_mtm, px_raw, 25, cfg)
        assert "510300.SH" not in scores


class TestBufferAndExecution:
    def test_buffer_blocks_marginal_switch_but_exits_negative_immediately(self):
        cfg = CrossAssetConfig(top_k=1, min_hold_days=5, buffer_abs=0.10, buffer_ratio=0.15)
        # 新第一名只比现持仓高一点点，被缓冲带拦住不换仓
        targets = select_targets_with_buffer(
            scores={"A": 0.50, "B": 0.58},
            current_holds={"A": 1000},
            hold_ages={"A": 10},
            cfg=cfg,
        )
        assert targets == ["A"]

        # 新第一名显著领先（0.90 > 0.50*1.15 + 0.10 = 0.675），允许换仓
        targets2 = select_targets_with_buffer(
            scores={"A": 0.50, "B": 0.90},
            current_holds={"A": 1000},
            hold_ages={"A": 10},
            cfg=cfg,
        )
        assert targets2 == ["B"]

        # 现持仓破零（<=0），即使刚买 1 天（age < min_hold_days）也立刻止损退出
        targets3 = select_targets_with_buffer(
            scores={"A": -0.05, "B": 0.40},
            current_holds={"A": 1000},
            hold_ages={"A": 1},
            cfg=cfg,
        )
        assert targets3 == ["B"]

    def test_backtest_enforces_huatai_min_5_fee_and_100_lot(self):
        feeds = {
            "510300.SH": _make_trend_df("2024-01-02", 60, 0.002, base=3.5),
            "518880.SH": _make_trend_df("2024-01-02", 60, -0.001, base=5.0),
        }
        cfg = CrossAssetConfig(
            symbols=("510300.SH", "518880.SH"),
            lookback=20,
            top_k=1,
            initial_capital=15000.0,
            min_commission=5.0,
            slippage_bps=10.0,
        )
        res = run_cross_asset_backtest(feeds, cfg, start_date="2024-01-01")
        assert res.total_trades >= 1
        assert all(t["qty"] % 100 == 0 for t in res.trade_log)
        assert all(t["fee"] >= 5.0 for t in res.trade_log)
        assert res.final_value > 15000.0

    def test_zhangle_conditional_order_params(self):
        df = _make_trend_df("2024-01-02", 30, 0.002, base=2.0)
        atr = compute_atr14(df)
        assert atr is not None and atr > 0
        cond = build_zhangle_conditional_orders("513100.SH", entry_price=2.0, shares=7000, atr14=atr)
        assert cond["hard_stop_order"]["trigger_price"] < 2.0
        assert cond["trailing_take_profit_order"]["activate_price"] == pytest.approx(2.1, abs=1e-3)


class TestQuantBugFixRegressions:
    def test_ytm_true_coupon_is_percentage_not_100x(self):
        mod = _load_script("rebuild_true_ytm")
        # 剩余 3 年、面值 100、赎回价 108（含末期票息）、年票息 1.0%/1.5%/2.0%、现价 100
        cf = {
            "maturity_date": date(2028, 1, 1),
            "redeem_price": 108.0,
            "schedule": [
                (date(2025, 1, 1), date(2026, 1, 1), 1.0),
                (date(2026, 1, 1), date(2027, 1, 1), 1.5),
                (date(2027, 1, 1), date(2028, 1, 1), 2.0),
            ],
        }
        ytm = mod.ytm_true_at(cf, date(2025, 1, 1), dirty_price=100.0, tax_adjust=False)
        assert ytm is not None
        # 真实 YTM 应在 3%–4% 附近，绝不是旧 Bug 的 60%–100%
        assert 0.025 < ytm < 0.045

    def test_e3_future_redemption_does_not_drop_past_revision(self):
        mod = _load_script("e3_revision_events")
        calls = pd.DataFrame({
            "ts_code": ["110001.SH", "110002.SH"],
            "is_call": ["公告实施强赎", "公告实施强赎"],
            "ann_date": ["20240601", "20230101"],
        })
        excl = mod.build_redemption_exclusion(calls)
        assert isinstance(excl, dict)
        # 110001 在 2023-06 下修、直到 2024-06 才公告强赎 → 不可提前排除
        # 110002 在 2023-01 已公告强赎、2023-06 才出现下修 → 必须排除
        dates = pd.bdate_range("2023-06-01", periods=30)
        panel = pd.DataFrame(
            {"110001.SH": np.linspace(100, 110, 30), "110002.SH": np.linspace(100, 110, 30)},
            index=dates,
        )
        eq_idx = pd.Series(np.ones(30), index=dates)
        revs = pd.DataFrame({
            "ts_code": ["110001.SH", "110002.SH"],
            "event_date": [pd.Timestamp("2023-06-02"), pd.Timestamp("2023-06-02")],
            "prev_price": [10.0, 10.0],
            "convert_price": [8.0, 8.0],
            "drop_pct": [20.0, 20.0],
        })
        out = mod.run_event_window(revs, panel, eq_idx, excl)
        syms = [e["ts_code"] for e in out["events"]]
        assert syms == ["110001.SH"]

    def test_tushare_qfq_eliminates_etf_share_split_jump(self):
        mod = _load_script("build_cross_asset_snapshot")

        class _FakePro:
            def fund_daily(self, ts_code, start_date, end_date):
                if start_date.startswith("2015"):
                    return pd.DataFrame()
                # 模拟 2021-10-25 1 拆 2 拆分：前一日 1.60，次日 0.80
                return pd.DataFrame({
                    "ts_code": [ts_code, ts_code],
                    "trade_date": ["20211022", "20211025"],
                    "open": [1.60, 0.80],
                    "high": [1.62, 0.81],
                    "low": [1.58, 0.79],
                    "close": [1.60, 0.80],
                    "vol": [1000.0, 2000.0],
                    "amount": [1600.0, 1600.0],
                })

            def fund_adj(self, ts_code, start_date, end_date):
                if start_date.startswith("2015"):
                    return pd.DataFrame()
                return pd.DataFrame({
                    "ts_code": [ts_code, ts_code],
                    "trade_date": ["20211022", "20211025"],
                    "adj_factor": [1.0, 2.0],
                })

        df = mod.fetch_etf_tushare_qfq(_FakePro(), "512890.SH")
        assert len(df) == 2
        # 复权后拆分日涨跌幅为 0%，且最新日 close 严格等于实盘名义价 0.80
        assert df["close"].iloc[0] == pytest.approx(0.80, abs=1e-6)
        assert df["close"].iloc[1] == pytest.approx(0.80, abs=1e-6)
        assert df["raw_close"].iloc[0] == pytest.approx(1.60, abs=1e-6)

    def test_vol_adjust_favors_smooth_low_vol_trend_over_noisy_high_vol(self):
        # 相同总涨幅趋势，低波平滑资产经波动率调整后得分必须高于高波剧震资产
        low_vol = _make_trend_df("2024-01-02", 40, 0.002)
        high_vol = _make_trend_df("2024-01-02", 40, 0.0025)
        jitter = np.where(np.arange(40) % 2 == 0, 1.015, 0.985)
        high_vol["close"] = high_vol["close"] * jitter
        feeds = {"518880.SH": low_vol, "512480.SH": high_vol}
        cfg = CrossAssetConfig(symbols=("518880.SH", "512480.SH"), lookback=25, vol_adjust=True)
        px_raw, px_mtm = build_price_panel(feeds, cfg.symbols)
        scores = score_universe(px_mtm, px_raw, 30, cfg)
        assert scores["518880.SH"] > scores["512480.SH"]

    def test_qdii_substitute_chain_activates_first_low_premium_etf(self):
        base = ("510300.SH", "513100.SH", "518880.SH")
        avail = ("510300.SH", "513100.SH", "518880.SH", "159941.SZ", "513500.SH", "513520.SH")
        # 1) 513100 溢价正常（1.2% <= 5%）时不启用替补
        pool_ok, subs_ok = resolve_active_pool_with_substitutes(
            base, qdii_premiums={"513100.SH": 1.2, "513520.SH": 2.0}, max_premium_pct=5.0, available_symbols=avail
        )
        assert pool_ok == base
        assert subs_ok == []

        # 2) 513100/159941/513500 全部高溢价，自动跳过并启用低溢价 513520.SH
        pool_sub, subs = resolve_active_pool_with_substitutes(
            base,
            qdii_premiums={"513100.SH": 15.9, "159941.SZ": 14.3, "513500.SH": 9.0, "513520.SH": 2.63},
            max_premium_pct=5.0,
            available_symbols=avail,
        )
        assert "513520.SH" in pool_sub
        assert len(subs) == 1
        assert subs[0]["blocked_symbol"] == "513100.SH"
        assert subs[0]["substitute_symbol"] == "513520.SH"
        assert len(subs[0]["skipped_high_premium_candidates"]) == 2

    def test_build_snapshot_preserves_cached_qfq_on_tushare_failure(self, tmp_path, monkeypatch):
        import pickle

        mod = _load_script("build_cross_asset_snapshot")
        pkl_p = tmp_path / "feeds_snapshot_v6.pkl"
        meta_p = tmp_path / "feeds_snapshot_v6_meta.json"
        cached_df = pd.DataFrame({
            "date": pd.to_datetime(["2026-12-03", "2026-12-04"]),
            "open": [1.24, 1.245], "high": [1.25, 1.25], "low": [1.23, 1.24],
            "close": [1.24, 1.245], "raw_close": [1.24, 1.245], "adj_factor": [2.0, 2.0],
        })
        # 预置 8 只带 adj_factor 的旧复权缓存
        small_universe = {f"51000{i}.SH": (f"sh51000{i}", f"ETF{i}") for i in range(8)}
        with pkl_p.open("wb") as f:
            pickle.dump({s: cached_df.copy() for s in small_universe}, f)

        monkeypatch.setattr(mod, "CROSS_ASSET_UNIVERSE", small_universe)
        monkeypatch.setattr(mod, "OUT_PKL", pkl_p)
        monkeypatch.setattr(mod, "OUT_META", meta_p)
        monkeypatch.setattr(mod, "_load_tushare_token", lambda: None)
        sina_called = []
        monkeypatch.setattr(mod, "fetch_etf_sina", lambda code: (sina_called.append(code), pd.DataFrame())[1])
        monkeypatch.setattr(mod.time, "sleep", lambda _s: None)

        rc = mod.main()
        assert rc == 0
        # Tushare 不可用时必须保留现有带 adj_factor 的复权缓存，不得静默降级至未复权新浪源
        assert sina_called == []
        assert pkl_p.exists() and meta_p.exists()
        assert not pkl_p.with_suffix(".pkl.tmp").exists()

    def test_generate_live_signal_blocks_intraday_crash_over_4pct(self):
        mod = _load_script("run_cross_asset_v6")
        strong = _make_trend_df("2024-01-02", 40, 0.004, base=2.0)
        steady = _make_trend_df("2024-01-02", 40, 0.002, base=3.0)
        feeds = {"518880.SH": strong, "510300.SH": steady}
        cfg = CrossAssetConfig(
            symbols=("518880.SH", "510300.SH"),
            lookback=25,
            top_k=1,
            max_1d_drop=-0.04,
            vol_adjust=True,
        )
        # 518880 昨日动量排名第一，但今日盘中暴跌 -5.5% -> 实时拒追，顺位切换至 510300
        prev_strong = float(strong["close"].iloc[-1])
        prev_steady = float(steady["close"].iloc[-1])
        sig = mod.generate_live_signal(
            feeds,
            cfg,
            capital=13000.0,
            live_prices={"518880.SH": prev_strong * 0.945, "510300.SH": prev_steady * 1.002},
        )
        assert sig["selected"] == ["510300.SH"]
        assert len(sig["blocked_intraday_crash"]) == 1
        assert sig["blocked_intraday_crash"][0]["symbol"] == "518880.SH"
        assert sig["blocked_intraday_crash"][0]["intraday_pct"] <= -4.0

    def test_qdii_missing_premium_fails_closed_in_live_signal_and_keeps_backtest_unchanged(self):
        mod = _load_script("run_cross_asset_v6")
        nasdaq = _make_trend_df("2024-01-02", 40, 0.005, base=2.0)
        nikkei = _make_trend_df("2024-01-02", 40, 0.003, base=1.5)
        hs300 = _make_trend_df("2024-01-02", 40, 0.002, base=3.5)
        feeds = {"513100.SH": nasdaq, "513520.SH": nikkei, "510300.SH": hs300}
        cfg = CrossAssetConfig(
            symbols=("513100.SH", "510300.SH"),
            lookback=25,
            top_k=1,
            max_qdii_premium_pct=5.0,
            vol_adjust=True,
        )
        px_raw, px_mtm = build_price_panel(feeds, cfg.symbols)

        # 1) 默认 fail_closed_qdii_without_premium=False：保持历史回测行为完全不变
        scores_bt = score_universe(px_mtm, px_raw, 30, cfg, qdii_premiums=None)
        assert "513100.SH" in scores_bt

        # 2) fail_closed_qdii_without_premium=True 且实时溢价全缺：禁止盲买 513100.SH，且不启用同样缺溢价的 QDII 替补
        pool_none, subs_none = resolve_active_pool_with_substitutes(
            cfg.symbols,
            qdii_premiums={},
            max_premium_pct=5.0,
            available_symbols=list(feeds.keys()),
            fail_closed_qdii_without_premium=True,
        )
        assert pool_none == cfg.symbols
        assert subs_none == []

        sig_none = mod.generate_live_signal(feeds, cfg, capital=13000.0, qdii_premiums={})
        assert sig_none["selected"] == ["510300.SH"]
        assert [b["symbol"] for b in sig_none["blocked_missing_premium"]] == ["513100.SH"]

        # 3) 513100 缺溢价、513520 有正常实时溢价（+2.1% <= 5%）：自动安全替补启用 513520.SH
        sig_sub = mod.generate_live_signal(
            feeds, cfg, capital=13000.0, qdii_premiums={"513520.SH": 2.1}
        )
        assert sig_sub["selected"] == ["513520.SH"]
        assert len(sig_sub["qdii_substitutions"]) == 1
        assert sig_sub["qdii_substitutions"][0]["blocked_reason"] == "missing_live_iopv"
        assert sig_sub["qdii_substitutions"][0]["substitute_symbol"] == "513520.SH"
        assert [b["symbol"] for b in sig_sub["blocked_missing_premium"]] == ["513100.SH"]

    def test_build_snapshot_appends_cn_hosts_to_no_proxy(self, monkeypatch):
        import os

        mod = _load_script("build_cross_asset_snapshot")
        monkeypatch.setenv("NO_PROXY", "localhost")
        mod._ensure_cn_api_no_proxy()
        assert "localhost" in os.environ["NO_PROXY"]
        assert "api.waditu.com" in os.environ["NO_PROXY"]
        assert "qt.gtimg.cn" in os.environ["NO_PROXY"]
