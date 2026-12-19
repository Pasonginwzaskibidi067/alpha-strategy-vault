"""Comprehensive unit & integration tests for AlphaVault Quant Lab (20 strategies + Quant Factory)."""

import json
import math
import unittest

import pandas as pd
from tornado.testing import AsyncHTTPTestCase

import alpha_decay
import all_weather
import app as web_app
import broker_planner
import clenow_adaptive
import database as db
import exness_nexus
import global_rotation
import kelly_hyper_compounder
import meta_strategy
import portfolio_optimizer
import quant_firewall
from backtester import run_strategy_backtest
from config import (
    COMMODITY_CORE_UNIVERSE,
    DEFAULT_CRITERIA,
    EXNESS_CORE_UNIVERSE,
    GICS_11_SECTORS,
    GLOBAL_ROTATION_UNIVERSE,
    RISK_TIER_MAP,
    SINGLE_STOCK_UNIVERSE,
    STAGGERED_UNIVERSE,
    STOCK_11SECTOR_EXTRA,
    STOCK_11SECTOR_UNIVERSE,
)
from data_loader import get_live_usdthb_rate, get_prices
from external_feeds import (
    compute_factor_attribution,
    get_binance_crypto,
    get_ecb_fx,
    get_fred_macro,
    get_ken_french_factors,
    get_macro_telemetry,
)
from metrics import classify_risk_profile, evaluate_criteria
from paper_harvester import search_open_access_papers
from strategies import STRATEGIES
import sync_manager


class QuantEngineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        db.init_db()
        cls.prices = get_prices()

    def test_01_price_data_29_tickers_clean(self) -> None:
        self.assertGreater(len(self.prices), 4000)
        self.assertGreaterEqual(len(self.prices.columns), 29)
        self.assertIn("SPY", self.prices.columns)
        self.assertIn("HYG", self.prices.columns)
        self.assertIn("EEM", self.prices.columns)
        non_staggered = [c for c in self.prices.columns if c not in set(STAGGERED_UNIVERSE)]
        self.assertEqual(int(self.prices[non_staggered].isna().sum().sum()), 0)
        self.assertTrue(bool(self.prices.loc[:"2021-12-31", "CEG"].isna().all()))
        self.assertIn("BTCUSD", self.prices.columns)
        self.assertTrue(bool(self.prices.loc[:"2014-09-16", "BTCUSD"].isna().all()))

    def test_02_external_free_feeds(self) -> None:
        fred = get_fred_macro(force_refresh=False)
        self.assertIn("VIXCLS", fred.columns)
        self.assertIn("BAA10Y", fred.columns)
        self.assertGreater(len(fred), 3000)

        kf = get_ken_french_factors(force_refresh=False)
        self.assertTrue({"Mkt-RF", "SMB", "HML", "Mom", "RF"}.issubset(kf.columns))
        self.assertGreater(len(kf), 3000)

        crypto = get_binance_crypto(force_refresh=False)
        self.assertIn("CRYPTO:BTC", crypto.columns)
        self.assertGreater(len(crypto), 900)

        fx = get_ecb_fx(force_refresh=False)
        self.assertIn("EURUSD", fx.columns)
        self.assertGreater(len(fx), 2000)

        tel = get_macro_telemetry()
        self.assertIn("VIXCLS", tel)
        self.assertIn("CRYPTO:BTC", tel)
        self.assertIn("EURUSD", tel)

    def test_03_zero_lookahead_including_new_strategies(self) -> None:
        """Perturbing prices strictly after cutoff date T must NOT alter weights on or before T."""
        cutoff = pd.Timestamp("2022-06-30")
        perturbed = self.prices.copy()
        after_mask = perturbed.index > cutoff
        perturbed.loc[after_mask, :] = perturbed.loc[after_mask, :] * 1.45 + 12.0

        for sid in [
            "tsmom",
            "vol_managed",
            "adaptive_aa",
            "hmm_regime",
            "vaa_momentum",
            "fred_macro_regime",
            "credit_trend_canary",
            "vol_target_trend",
            "kalman_pairs",
            "ewmac_carver",
            "tom_eom_flow",
            "rsi2_limit_scaled",
            "ai_rate_aware_macro",
            "ai_hybrid_canary_mom",
            "ai_vol_scaled_trend_mom",
            "ai_relaxed_risk_parity",
            "ai_combo_mr_mom",
            "ai_cross_asset_relval",
            "omni_all_regime_meta",
            "exness_xau_macro_ls",
            "exness_ewmac_ls",
            "exness_tsmom_ls",
            "exness_donchian_turtle_ls",
            "exness_fx_cross_ls",
            "exness_mr_zscore_ls",
            "ai_exness_apex_macro_ls",
            "ai_exness_gold_barbell_ls",
            "ai_exness_fed_carry_ls",
            "ai_exness_hmm_multi_ls",
            "comm_multi_trend_ls",
            "comm_gold_copper_macro_ls",
            "oil_energy_tactical_ls",
            "stock_clenow_mom_rot",
            "stock_dual_mom_ls",
            "cross_asset_bench_rot",
            "dalio_all_weather_classic",
            "dalio_all_weather_dynamic",
            "ai_exness_uncorr_nexus_ls",
            "stock_clenow_11sector_adaptive",
            "global_multi_asset_btc_rot",
            "apex_kelly_safe_pass",
            "apex_kelly_hyper_compounder",
            "apex_kelly_cash_1x",
            "apex_kelly_etf_1x",
        ]:
            meta = STRATEGIES[sid]
            w_orig = meta["fn"](self.prices, meta["default_params"])
            w_pert = meta["fn"](perturbed, meta["default_params"])
            diff = (w_orig.loc[:cutoff] - w_pert.loc[:cutoff]).abs().max().max()
            self.assertAlmostEqual(
                float(diff),
                0.0,
                places=10,
                msg=f"Look-ahead leakage detected in {sid}!",
            )

    def test_04_all_50_strategies_valid_firewall_and_decay(self) -> None:
        self.assertEqual(len(STRATEGIES), 54)
        for sid, meta in STRATEGIES.items():
            self.assertTrue(len(meta["source_code"]) > 40)
            res = run_strategy_backtest(sid, self.prices, trial_source="unit_test")
            full = res["metrics"]["full"]
            oos = res["metrics"]["out_of_sample"]
            fa = res["metrics"]["factor_attribution"]
            fw = res["firewall"]
            dec = res["alpha_decay"]
            ls = res["metrics"]["long_short_stats"]
            self.assertIn("is_bidirectional", ls)
            self.assertTrue(math.isfinite(ls["long_pnl_pct"]))
            self.assertTrue(math.isfinite(ls["short_pnl_pct"]))

            for k in ["cagr_pct", "sharpe", "max_drawdown_pct", "calmar"]:
                self.assertTrue(math.isfinite(full[k]), f"{sid} full.{k} not finite")
                self.assertTrue(math.isfinite(oos[k]), f"{sid} oos.{k} not finite")
            self.assertLessEqual(full["max_drawdown_pct"], 0.0)
            self.assertTrue(fa.get("available"), f"{sid} missing factor attribution")
            self.assertTrue(math.isfinite(fa["alpha_ann_pct"]))
            self.assertGreater(len(res["metrics"]["monthly_matrix"]), 10)

            # Anti-Overfitting Firewall payload (DSR / Block Bootstrap / WFER)
            dsr = fw["dsr"]
            boot = fw["bootstrap"]
            wfer = fw["wfer"]
            self.assertTrue(0.0 <= dsr["dsr"] <= 1.0, f"{sid} invalid DSR: {dsr['dsr']}")
            self.assertTrue(math.isfinite(dsr["sr_ann"]) and math.isfinite(dsr["sr0_ann"]))
            self.assertGreaterEqual(dsr["n_trials"], 20)
            self.assertLessEqual(boot["dd_99_pct"], boot["dd_95_pct"] + 1e-6)
            self.assertLessEqual(boot["dd_95_pct"], boot["dd_median_pct"] + 1e-6)
            self.assertLessEqual(boot["dd_median_pct"], 0.0)
            self.assertTrue(0.0 <= boot["prob_positive_cagr"] <= 1.0)
            self.assertTrue(math.isfinite(wfer["wfer_rolling"]))
            self.assertTrue(math.isfinite(wfer["wfer_anchored"]))
            self.assertGreaterEqual(len(wfer["folds"]), 2)
            self.assertIn(fw["firewall_score"], range(0, 5))

            # 4-Pillar Alpha Decay & Traffic-Light Governance payload
            self.assertIn(dec["tier"], {"GREEN", "YELLOW", "RED"})
            self.assertIn(dec["recommended_size_pct"], {0, 50, 100})
            cusum = dec["cusum"]
            sprt = dec["sprt"]
            bocpd = dec["bocpd"]
            cost_drag = dec["cost_drag"]
            self.assertGreaterEqual(cusum["current_cusum"], 0.0)
            self.assertLessEqual(len(cusum["series"]), 260)
            self.assertIn(sprt["status"], {"DECAY_CONFIRMED", "EDGE_CONFIRMED", "MONITORING"})
            self.assertLessEqual(len(sprt["series"]), 260)
            self.assertTrue(0.0 <= bocpd["latest_cp_prob"] <= 1.0)
            self.assertGreaterEqual(bocpd["latest_expected_run_weeks"], 0.0)
            self.assertLessEqual(len(bocpd["cp_prob_series"]), 260)
            self.assertEqual(len(cost_drag["levels"]), 4)
            self.assertTrue(math.isfinite(cost_drag["breakeven_cost_bps"]))
            self.assertEqual(len(dec["ladder_steps"]), 5)
            self.assertIn("verdict_th", dec["forensic_audit_th"])

    def test_05_crypto_binance_custom_backtest(self) -> None:
        c_prices = get_prices(["CRYPTO:BTC", "CRYPTO:ETH", "SPY", "SHY"])
        self.assertIn("CRYPTO:BTC", c_prices.columns)
        spy_ret = c_prices["SPY"].pct_change().dropna()
        fa = compute_factor_attribution(spy_ret)
        self.assertTrue(fa["available"])
        self.assertAlmostEqual(fa["beta_mkt"], 1.0, delta=0.1)

    def test_06_criteria_gate_flip(self) -> None:
        full_m = {"sharpe": 0.75, "max_drawdown_pct": -18.0, "cagr_pct": 9.5, "calmar": 0.52}
        oos_m = {"sharpe": 0.62}
        ev_pass = evaluate_criteria(full_m, oos_m, DEFAULT_CRITERIA)
        self.assertTrue(ev_pass["passed"])
        self.assertEqual(ev_pass["score"], 5)

        strict = dict(DEFAULT_CRITERIA, min_sharpe=1.20)
        ev_fail = evaluate_criteria(full_m, oos_m, strict)
        self.assertFalse(ev_fail["passed"])
        self.assertEqual(ev_fail["score"], 4)

    def test_07_five_open_access_paper_sources(self) -> None:
        res = search_open_access_papers("momentum trading", source="all", limit=15)
        self.assertGreaterEqual(res["count"], 5)
        by_src = res["by_source"]
        # At least 4 of the 5 public repositories should return live papers
        active_sources = sum(1 for v in by_src.values() if v > 0)
        self.assertGreaterEqual(active_sources, 4, f"Active paper sources too low: {by_src}")
        for p in res["papers"]:
            self.assertIn("title", p)
            self.assertTrue(p.get("oa_url"))

    def test_08_cpcv_pbo_audit_and_plateau_grid(self) -> None:
        for sid in ["credit_trend_canary", "ewmac_carver"]:
            audit = quant_firewall.run_cpcv_pbo_audit(sid, self.prices, cost_bps=10.0)
            self.assertTrue(0.0 <= audit["pbo"] <= 1.0, f"{sid} PBO out of [0,1]: {audit['pbo']}")
            self.assertIn(audit["pbo_grade"], {"Robust", "Good", "Caution", "Overfit"})
            self.assertEqual(audit["n_splits"], 70)
            self.assertGreaterEqual(len(audit["grid_results"]), 4)
            self.assertTrue(0.0 <= audit["plateau_ratio"] <= 1.0)
            for row in audit["grid_results"]:
                self.assertTrue(math.isfinite(row["sharpe"]))
                self.assertTrue(math.isfinite(row["cagr_pct"]))
                self.assertLessEqual(row["max_dd_pct"], 0.0)

    def test_09_hrp_multi_strategy_portfolio_and_causality(self) -> None:
        sids = ["credit_trend_canary", "ewmac_carver", "tom_eom_flow", "kalman_pairs"]
        res = portfolio_optimizer.build_multi_strategy_portfolio(
            strategy_ids=sids,
            prices=self.prices,
            method="hrp",
            target_vol=0.12,
            kelly_fraction=0.50,
            inertia_buffer=0.10,
            cost_bps=10.0,
        )
        weights = res["weights"]
        self.assertEqual(set(weights.keys()), set(sids))
        for sid, w in weights.items():
            self.assertGreaterEqual(w, 0.0, f"Negative HRP weight for {sid}")
        self.assertAlmostEqual(sum(weights.values()), 1.0, delta=1e-3)
        self.assertTrue(1.0 <= res["diversification_multiplier"] <= 2.5)
        self.assertEqual(len(res["corr_matrix"]), len(sids))
        for k in ["cagr_pct", "sharpe", "max_drawdown_pct", "calmar"]:
            self.assertTrue(math.isfinite(res["portfolio_metrics_full"][k]))
            self.assertTrue(math.isfinite(res["portfolio_metrics_oos"][k]))
        self.assertTrue(res["factor_attribution"]["available"])
        self.assertIn("recommended_kelly_fraction", res["kelly"])

        # Causality check on alpha_decay (CUSUM / SPRT / BOCPD) via truncation at 2023-06-30
        spy_ret = self.prices["SPY"].pct_change().dropna()
        shy_ret = self.prices["SHY"].pct_change().dropna()
        cut = pd.Timestamp("2023-06-30")
        c_full = alpha_decay.compute_page_cusum(spy_ret, rf_ret=shy_ret)
        c_trunc = alpha_decay.compute_page_cusum(spy_ret.loc[:cut], rf_ret=shy_ret.loc[:cut])
        self.assertGreaterEqual(c_full["max_cusum"], c_trunc["max_cusum"] - 1e-6)
        b_trunc = alpha_decay.compute_bocpd(spy_ret.loc[:cut])
        self.assertTrue(0.0 <= b_trunc["latest_cp_prob"] <= 1.0)

    def test_10_omni_all_regime_meta_and_netting(self) -> None:
        rep = meta_strategy.build_meta_strategy_report(self.prices)
        self.assertEqual(len(rep["regime_scorecard"]), 5)
        self.assertEqual(len(rep["compass_distribution"]), 4)
        self.assertEqual(len(rep["live_compass"]["engine_weights"]), 5)
        eng_sum = sum(e["weight_pct"] for e in rep["live_compass"]["engine_weights"])
        self.assertAlmostEqual(eng_sum, 100.0, delta=0.5)
        net = rep["netting_savings"]
        self.assertLessEqual(net["netted_turnover_pct"], net["unnetted_turnover_pct"])
        self.assertGreaterEqual(net["reduction_pct"], 0.0)
        self.assertTrue(rep["backtest"]["evaluation"]["passed"])

    def test_11_exness_cfd_long_short_integrity(self) -> None:
        for sym in EXNESS_CORE_UNIVERSE:
            self.assertIn(sym, self.prices.columns)
            self.assertGreater(float(self.prices[sym].min()), 0.0, f"{sym} has non-positive price")
        self.assertEqual(int(self.prices[EXNESS_CORE_UNIVERSE].isna().sum().sum()), 0)

        btc_df = get_prices(["BTCUSD", "XAUUSD", "SPY", "SHY"])
        self.assertIn("BTCUSD", btc_df.columns)
        self.assertGreater(float(btc_df["BTCUSD"].min()), 0.0)

        exness_sids = [
            "exness_xau_macro_ls",
            "exness_ewmac_ls",
            "exness_tsmom_ls",
            "exness_donchian_turtle_ls",
            "exness_fx_cross_ls",
            "exness_mr_zscore_ls",
            "ai_exness_apex_macro_ls",
            "ai_exness_gold_barbell_ls",
            "ai_exness_fed_carry_ls",
            "ai_exness_hmm_multi_ls",
            "ai_exness_uncorr_nexus_ls",
        ]
        for sid in exness_sids:
            res = run_strategy_backtest(sid, self.prices, trial_source="unit_test")
            ls = res["metrics"]["long_short_stats"]
            self.assertTrue(ls["is_bidirectional"], f"{sid} is not bidirectional L/S: {ls}")
            self.assertGreaterEqual(ls["long_days_pct"], 5.0)
            self.assertGreaterEqual(ls["short_days_pct"], 5.0)

    def test_12_commodities_and_single_stock_integrity(self) -> None:
        for sym in list(COMMODITY_CORE_UNIVERSE) + list(SINGLE_STOCK_UNIVERSE):
            self.assertIn(sym, self.prices.columns)
            self.assertGreater(float(self.prices[sym].min()), 0.0, f"{sym} has non-positive price")
        self.assertEqual(int(self.prices[list(COMMODITY_CORE_UNIVERSE) + list(SINGLE_STOCK_UNIVERSE)].isna().sum().sum()), 0)

        res_clenow = run_strategy_backtest("stock_clenow_mom_rot", self.prices, trial_source="unit_test")
        self.assertTrue(res_clenow["evaluation"]["passed"], f"Clenow stock rotation expected PASS: {res_clenow['evaluation']}")

        for sid in ["comm_multi_trend_ls", "comm_gold_copper_macro_ls", "oil_energy_tactical_ls", "stock_dual_mom_ls"]:
            res = run_strategy_backtest(sid, self.prices, trial_source="unit_test")
            ls = res["metrics"]["long_short_stats"]
            self.assertTrue(ls["is_bidirectional"], f"{sid} is not bidirectional L/S: {ls}")

    def test_13_dalio_all_weather_report(self) -> None:
        res_dyn = run_strategy_backtest("dalio_all_weather_dynamic", self.prices, trial_source="unit_test")
        self.assertTrue(res_dyn["evaluation"]["passed"], f"Dalio Dynamic expected PASS: {res_dyn['evaluation']}")
        res_cls = run_strategy_backtest("dalio_all_weather_classic", self.prices, trial_source="unit_test")
        self.assertTrue(math.isfinite(res_cls["metrics"]["full"]["sharpe"]))

        rep = all_weather.build_all_weather_report(self.prices)
        self.assertEqual(len(rep["season"]["quadrants"]), 4)
        self.assertEqual(sum(1 for q in rep["season"]["quadrants"] if q["is_current"]), 1)
        self.assertEqual(len(rep["allocations"]), 7)
        self.assertAlmostEqual(sum(a["dynamic_cash_pct"] for a in rep["allocations"]), 100.0, delta=0.3)
        self.assertAlmostEqual(sum(a["classic_pct"] for a in rep["allocations"]), 100.0, delta=0.3)
        self.assertEqual(len(rep["watchlist"]), 9)
        for item in rep["watchlist"]:
            self.assertIn(item["status"], {"OK", "WATCH", "ALERT"})
            self.assertTrue(len(item["action_th"]) > 5)

    def test_14_auto_sync_pipeline_and_versioning(self) -> None:
        all_fp, bt_fp = sync_manager.compute_data_fingerprints()
        self.assertEqual(len(all_fp), 16)
        self.assertEqual(len(bt_fp), 16)
        int(all_fp, 16)
        int(bt_fp, 16)

        st = sync_manager.get_auto_sync_status()
        for key in [
            "enabled",
            "interval_hours",
            "auto_rerun_backtests",
            "auto_harvest_papers",
            "data_version",
            "next_sync_in_sec",
            "feeds_online_count",
        ]:
            self.assertIn(key, st)
        self.assertEqual(st["feeds_online_count"], 10)

        fx_val, fx_date = get_live_usdthb_rate(force_refresh=False)
        self.assertGreater(fx_val, 20.0)
        self.assertTrue(bool(fx_date))

        sync_res = sync_manager.run_full_sync(
            sync_type="unit_test",
            refresh_market=True,
            harvest_papers=False,
            rerun_backtests=False,
            force_refresh_market=True,
        )
        self.assertEqual(sync_res["feeds"].get("etf_proxies_feed"), "ok")
        self.assertEqual(sync_res["feeds"].get("usdthb_fx"), "ok")

        called = []
        sync_manager.register_post_sync_callback(lambda: called.append(True))
        v_before = int(sync_manager.get_auto_sync_status()["data_version"])
        v_after = sync_manager.bump_data_version(mark_backtest=False)
        self.assertEqual(v_after, v_before + 1)
        self.assertTrue(len(called) >= 1)

    def test_15_risk_dd_tier_classification_and_rescues(self) -> None:
        saved = db.get_all_backtest_results()
        counts = {tid: 0 for tid in RISK_TIER_MAP}
        profiles = {}
        for sid in STRATEGIES:
            self.assertIn(sid, saved)
            m = saved[sid]["metrics"]
            rp = classify_risk_profile(m["full"], m["out_of_sample"], m["evaluation"])
            self.assertIn(rp["tier_id"], RISK_TIER_MAP)
            counts[rp["tier_id"]] += 1
            profiles[sid] = rp

        self.assertEqual(sum(counts.values()), len(STRATEGIES))
        for tid, cnt in counts.items():
            self.assertGreaterEqual(cnt, 3, f"Tier {tid} has too few strategies: {cnt}")

        for hi_sid in ["stock_dual_mom_ls", "golden_cross", "fred_macro_regime"]:
            self.assertEqual(profiles[hi_sid]["tier_id"], "high_risk_high_dd")
            self.assertTrue(profiles[hi_sid]["is_rescued"])
            self.assertEqual(profiles[hi_sid]["rescue_category"], "HIGH_RETURN_DD_REJECT")
            self.assertLess(profiles[hi_sid]["suggested_sleeve_pct"], 100)

        self.assertEqual(profiles["omni_all_regime_meta"]["tier_id"], "low_risk_low_dd")
        self.assertEqual(profiles["omni_all_regime_meta"]["suggested_sleeve_pct"], 100)

    def test_16_exness_uncorr_nexus_report(self) -> None:
        res_nx = run_strategy_backtest("ai_exness_uncorr_nexus_ls", self.prices, trial_source="unit_test")
        self.assertTrue(res_nx["evaluation"]["passed"], f"Exness Nexus expected PASS: {res_nx['evaluation']}")
        self.assertTrue(res_nx["metrics"]["long_short_stats"]["is_bidirectional"])

        rep = exness_nexus.build_exness_nexus_report(self.prices)
        self.assertEqual(len(rep["engines"]), 5)
        self.assertEqual(len(rep["correlation"]["matrix"]), 5)
        self.assertLess(rep["correlation"]["mean_abs_corr"], 0.15)
        self.assertGreaterEqual(rep["correlation"]["idm"], 1.5)
        self.assertEqual(len(rep["live_positions"]), 9)
        self.assertTrue(rep["cost_comparison"]["exness_raw_4bps"]["passed"])
        self.assertTrue(rep["cost_comparison"]["strict_gate_10bps"]["passed"])

    def test_17_clenow_11sector_adaptive_and_bankruptcy_guard(self) -> None:
        self.assertEqual(len(GICS_11_SECTORS), 11)
        self.assertEqual(len(STOCK_11SECTOR_UNIVERSE), 73)
        for sym in STOCK_11SECTOR_UNIVERSE:
            self.assertIn(sym, self.prices.columns)
            self.assertGreater(int(self.prices[sym].dropna().shape[0]), 500)
        self.assertEqual(int(self.prices[list(SINGLE_STOCK_UNIVERSE)].isna().sum().sum()), 0)

        res_v2 = run_strategy_backtest("stock_clenow_11sector_adaptive", self.prices, trial_source="unit_test")
        self.assertTrue(res_v2["evaluation"]["passed"], f"Clenow 2.0 11-sector expected PASS: {res_v2['evaluation']}")

        rep = clenow_adaptive.build_clenow_adaptive_report(self.prices, include_stress=True)
        self.assertEqual(len(rep["sectors_summary"]), 11)
        self.assertEqual(len(rep["stock_snapshots"]), 73)
        self.assertTrue(rep["comparison"]["adaptive_11sector"]["passed"])
        ev_types = {e["event"] for e in rep["events"]}
        self.assertTrue({"DEMOTED", "IPO_PROMOTED"}.issubset(ev_types), f"Missing lifecycle events: {ev_types}")

        st = rep["stress_test"]
        self.assertIsNotNone(st)
        self.assertGreaterEqual(len(st["targets"]), 3)
        self.assertGreater(
            st["protected"]["max_drawdown_pct"],
            st["unprotected"]["max_drawdown_pct"],
            f"Daily circuit breaker should reduce MaxDD under bankruptcy shocks: {st}",
        )

    def test_18_global_multi_asset_btc_rotation(self) -> None:
        for sym in GLOBAL_ROTATION_UNIVERSE:
            self.assertIn(sym, self.prices.columns)
            self.assertGreater(int(self.prices[sym].dropna().shape[0]), 2500)

        res_glb = run_strategy_backtest("global_multi_asset_btc_rot", self.prices, trial_source="unit_test")
        self.assertTrue(res_glb["evaluation"]["passed"], f"Global Rotation expected PASS: {res_glb['evaluation']}")
        fm = res_glb["metrics"]["full"]
        om = res_glb["metrics"]["out_of_sample"]
        self.assertGreaterEqual(fm["sharpe"], 0.85)
        self.assertGreaterEqual(om["sharpe"], 0.95)
        self.assertGreaterEqual(fm["max_drawdown_pct"], -15.0)
        self.assertGreaterEqual(fm["calmar"], 0.75)

        rep = global_rotation.build_global_rotation_report(self.prices)
        self.assertEqual(len(rep["scoreboard"]), len(GLOBAL_ROTATION_UNIVERSE))
        self.assertGreaterEqual(len(rep["benchmarks"]), 10)
        self.assertGreater(
            rep["comparison"]["with_btc"]["sharpe"],
            rep["comparison"]["without_btc"]["sharpe"],
        )

    def test_19_kelly_hyper_compounder_and_ruin_audit(self) -> None:
        res_safe = run_strategy_backtest("apex_kelly_safe_pass", self.prices, trial_source="unit_test")
        self.assertTrue(res_safe["evaluation"]["passed"], f"Kelly Safe-Pass expected PASS: {res_safe['evaluation']}")
        sf = res_safe["metrics"]["full"]
        self.assertGreaterEqual(sf["cagr_pct"], 20.0)
        self.assertGreaterEqual(sf["sharpe"], 1.05)
        self.assertGreaterEqual(sf["max_drawdown_pct"], -25.0)
        self.assertGreaterEqual(sf["calmar"], 0.90)

        res_hyp = run_strategy_backtest("apex_kelly_hyper_compounder", self.prices, trial_source="unit_test")
        hf = res_hyp["metrics"]["full"]
        ho = res_hyp["metrics"]["out_of_sample"]
        self.assertGreaterEqual(hf["cagr_pct"], 35.0)
        self.assertGreaterEqual(hf["sharpe"], 1.10)
        self.assertGreaterEqual(hf["max_drawdown_pct"], -45.0)
        rp = classify_risk_profile(hf, ho, res_hyp["evaluation"])
        self.assertEqual(rp["rescue_category"], "HIGH_RETURN_DD_REJECT")

        rep = kelly_hyper_compounder.build_kelly_compounder_report(self.prices)
        self.assertEqual(len(rep["presets"]), 4)
        self.assertEqual(len(rep["sleeve_attribution"]), 4)
        self.assertLessEqual(rep["active"]["prob_dd_70_ruin_pct"], 2.0)
        self.assertTrue(rep["safepass"]["passed"])

        res_c1 = run_strategy_backtest("apex_kelly_cash_1x", self.prices, trial_source="unit_test")
        self.assertTrue(res_c1["evaluation"]["passed"], f"Cash 1.0x expected PASS: {res_c1['evaluation']}")
        self.assertGreaterEqual(res_c1["metrics"]["full"]["cagr_pct"], 20.0)
        self.assertGreaterEqual(res_c1["metrics"]["full"]["max_drawdown_pct"], -25.0)

        res_e1 = run_strategy_backtest("apex_kelly_etf_1x", self.prices, trial_source="unit_test")
        self.assertTrue(res_e1["evaluation"]["passed"], f"ETF-Only 1.0x expected PASS: {res_e1['evaluation']}")
        self.assertGreaterEqual(res_e1["metrics"]["full"]["cagr_pct"], 18.0)
        self.assertGreaterEqual(res_e1["metrics"]["full"]["max_drawdown_pct"], -25.0)

    def test_20_rebalance_and_dd_brake_tracker(self) -> None:
        kel_rep = kelly_hyper_compounder.build_kelly_compounder_report(self.prices)
        glb_rep = global_rotation.build_global_rotation_report(self.prices)
        clw_rep = clenow_adaptive.build_clenow_adaptive_report(self.prices, include_stress=False)

        # Verify zero regression on flagship headline metrics
        self.assertGreaterEqual(kel_rep["active"]["cagr_pct"], 35.0)
        self.assertTrue(kel_rep["safepass"]["passed"])
        self.assertTrue(glb_rep["comparison"]["with_btc"]["passed"])
        self.assertTrue(clw_rep["comparison"]["adaptive_11sector"]["passed"])

        for name, mt in [
            ("kelly_hyper", kel_rep["monthly_tracker"]),
            ("kelly_safe", kel_rep["safepass_diagnostics"]["monthly_tracker"]),
            ("kelly_cash_1x", kel_rep["cash_1x_diagnostics"]["monthly_tracker"]),
            ("kelly_etf_1x", kel_rep["etf_only_1x_diagnostics"]["monthly_tracker"]),
            ("global_btc", glb_rep["monthly_tracker"]),
            ("clenow_11sec", clw_rep["monthly_tracker"]),
        ]:
            ledger = mt["monthly_ledger"]
            tc = mt["timeline_chart"]
            self.assertGreaterEqual(len(ledger), 100, f"{name} expected >= 100 months")
            self.assertEqual(len(tc["months"]), len(ledger))
            for row in ledger[:24]:
                for ch in row["changes"]:
                    self.assertLess(abs((ch["prev_pct"] + ch["delta_pct"]) - ch["new_pct"]), 0.15)
            if name in ("kelly_cash_1x", "kelly_etf_1x"):
                for row in ledger:
                    self.assertLessEqual(row["gross_risky_pct"], 100.5)
                    self.assertGreaterEqual(row["shy_pct"], -0.5)
            if name == "kelly_etf_1x":
                tracked = set(mt["summary"]["tracked_tickers"])
                self.assertTrue(tracked.isdisjoint({"USOIL", "COPPER", "USDJPY", "EURUSD", "GBPUSD"}))
                self.assertTrue(any(sym in tracked for sym in ("USO", "CPER", "UUP", "GLD")))

        self.assertTrue(kel_rep["etf_only_1x"]["passed"])
        self.assertGreaterEqual(kel_rep["etf_only_1x"]["cagr_pct"], 18.0)

        cash_events = kel_rep["cash_1x_diagnostics"]["protection_events"]
        self.assertGreater(len(cash_events), 0)
        for e in cash_events:
            if e["event_type"] != "DD_BRAKE_RECOVER":
                for cut in e["assets_cut"]:
                    self.assertGreater(cut["before_pct"], cut["after_pct"])

        kel_events = kel_rep["protection_events"]
        self.assertTrue(any(str(e["event_type"]).startswith("DD_BRAKE_TIER_") and e["assets_cut"] for e in kel_events))
        self.assertTrue(any(e["event_type"] == "BTC_CRASH_STOP" and e["assets_cut"] for e in kel_events))
        for e in kel_events:
            if e["event_type"] != "DD_BRAKE_RECOVER":
                for cut in e["assets_cut"]:
                    self.assertGreater(cut["before_pct"], cut["after_pct"])

        glb_events = glb_rep["protection_events"]
        self.assertTrue(any(e["event_type"] == "BTC_CRASH_STOP" and e["assets_cut"] for e in glb_events))
        self.assertTrue(any(e["event_type"] in ("VOL_TARGET_BRAKE", "DEFENSIVE_CASCADE") and e["assets_cut"] for e in glb_events))

        clw_events = clw_rep["protection_events"]
        self.assertTrue(any(e["event_type"] == "STOCK_CIRCUIT_EJECT" and e["assets_cut"] for e in clw_events))
        self.assertTrue(any(e["event_type"] == "BEAR_GATE_EXIT" and e["assets_cut"] for e in clw_events))

    def test_21_broker_etf_planner_and_dca_calculator(self) -> None:
        kel_rep = kelly_hyper_compounder.build_kelly_compounder_report(self.prices)
        glb_rep = global_rotation.build_global_rotation_report(self.prices)
        aw_rep = all_weather.build_all_weather_report(self.prices)
        tracks = {
            "kelly_etf_1x": {
                "id": "kelly_etf_1x",
                "title_th": "1.0x Stock & ETF-Only",
                **kel_rep["etf_only_1x"],
                "monthly_tracker": kel_rep["etf_only_1x_diagnostics"]["monthly_tracker"],
            },
            "kelly_hyper": {
                "id": "kelly_hyper",
                "title_th": "Apex Kelly 2.0x",
                **kel_rep["active"],
                "monthly_tracker": kel_rep["monthly_tracker"],
            },
            "global_btc": {
                "id": "global_btc",
                "title_th": "Global Multi-Asset + BTC",
                **glb_rep["comparison"]["with_btc"],
                "monthly_tracker": glb_rep["monthly_tracker"],
            },
        }
        forbidden_direct = {"USOIL", "COPPER", "USDJPY", "EURUSD", "GBPUSD", "AUDUSD", "BTCUSD", "NATGAS"}
        cases = [
            {"strategy_key": "kelly_etf_1x", "currency": "THB", "fx_rate": 34.5, "initial_capital": 150000, "monthly_dca": 15000, "btc_mode": "ibit"},
            {"strategy_key": "global_btc", "currency": "USD", "fx_rate": 34.5, "initial_capital": 12000, "monthly_dca": 800, "btc_mode": "mstr"},
            {"strategy_key": "kelly_hyper", "currency": "THB", "fx_rate": 35.0, "initial_capital": 200000, "monthly_dca": 20000, "btc_mode": "none"},
            {"strategy_key": "all_weather", "currency": "USD", "fx_rate": 34.5, "initial_capital": 10000, "monthly_dca": 500, "btc_mode": "ibit"},
        ]
        for req in cases:
            plan = broker_planner.calculate_broker_allocation_plan(
                prices=self.prices,
                tracker_tracks=tracks,
                all_weather_rep=aw_rep,
                kelly_rep=kel_rep,
                req=req,
            )
            init_rows = plan["initial_rows"]
            mon_rows = plan["monthly_rows"]
            self.assertGreater(len(init_rows), 0)
            self.assertEqual(len(init_rows), len(mon_rows))
            sum_wt = sum(r["weight_pct"] for r in init_rows)
            self.assertAlmostEqual(sum_wt, 100.0, delta=0.5)
            sum_init_usd = sum(r["amount_usd"] for r in init_rows)
            self.assertAlmostEqual(sum_init_usd, plan["initial_usd"], delta=0.10)
            sum_prop_usd = sum(r["prop_usd"] for r in mon_rows)
            sum_smart_usd = sum(r["smart_usd"] for r in mon_rows)
            self.assertAlmostEqual(sum_prop_usd, plan["monthly_usd"], delta=0.10)
            self.assertAlmostEqual(sum_smart_usd, plan["monthly_usd"], delta=0.10)
            for r in init_rows:
                self.assertNotIn(r["broker_ticker"], forbidden_direct)
                self.assertGreater(r["price_usd"], 0.0)
                if req["btc_mode"] == "none":
                    self.assertNotIn(r["broker_ticker"], {"IBIT", "MSTR", "BTCUSD"})


class WebAPITests(AsyncHTTPTestCase):
    def get_app(self):
        web_app.ensure_initialized()
        return web_app.make_app()

    def fetch(self, path: str, raise_error: bool = False, **kwargs):
        kwargs.setdefault("request_timeout", 60.0)
        return self.io_loop.run_sync(
            lambda: self.http_client.fetch(self.get_url(path), raise_error=raise_error, **kwargs),
            timeout=60.0,
        )

    def test_api_endpoints(self) -> None:
        r_idx = self.fetch("/")
        self.assertEqual(r_idx.code, 200)
        self.assertIn("AlphaVault Quant Lab", r_idx.body.decode("utf-8"))

        r_ov = self.fetch("/api/overview", request_timeout=30)
        self.assertEqual(r_ov.code, 200)
        ov = json.loads(r_ov.body.decode("utf-8"))
        self.assertGreaterEqual(ov["summary"]["total_tested"], 52)
        self.assertEqual(len(ov["branches"]), 8)
        self.assertEqual(len(ov["benchmarks"]), 6)
        self.assertEqual({b["id"] for b in ov["benchmarks"]}, {"SPY", "QQQ", "DIA", "GLD", "DBC", "USOIL"})
        for b in ov["benchmarks"]:
            self.assertTrue(math.isfinite(b["cagr_pct"]))
            self.assertTrue(math.isfinite(b["sharpe"]))
            self.assertGreater(len(b["equity"]), 100)
            self.assertGreater(len(b["dd"]), 100)
        first_s = ov["strategies"][0]
        self.assertIn("dsr", first_s)
        self.assertIn("decay_tier", first_s)
        self.assertIn("recommended_size_pct", first_s)
        self.assertIn("is_bidirectional", first_s)

        r_det = self.fetch("/api/strategies/credit_trend_canary", request_timeout=30)
        self.assertEqual(r_det.code, 200)
        det = json.loads(r_det.body.decode("utf-8"))
        self.assertIn("strat_credit_trend_canary", det["meta"]["source_code"])
        self.assertTrue(det["backtest"]["metrics"]["factor_attribution"]["available"])
        self.assertIn("firewall", det["backtest"]["metrics"])
        self.assertIn("alpha_decay", det["backtest"]["metrics"])

        # New Governance Summary endpoint
        r_gov = self.fetch("/api/governance/summary", request_timeout=30)
        self.assertEqual(r_gov.code, 200)
        gov = json.loads(r_gov.body.decode("utf-8"))
        self.assertGreaterEqual(gov["counts"]["total"], 20)
        self.assertEqual(
            gov["counts"]["GREEN"] + gov["counts"]["YELLOW"] + gov["counts"]["RED"],
            gov["counts"]["total"],
        )
        self.assertGreaterEqual(gov["trial_ledger"]["total_trials"], 20)
        self.assertGreaterEqual(len(gov["strategies"]), 20)

        # New Multi-Strategy HRP Portfolio Build endpoint
        r_port = self.fetch(
            "/api/portfolio/build",
            method="POST",
            body=json.dumps(
                {
                    "strategy_ids": ["credit_trend_canary", "ewmac_carver", "tom_eom_flow", "hmm_regime"],
                    "method": "hrp",
                    "target_vol": 0.12,
                    "kelly_fraction": 0.5,
                    "inertia_buffer": 0.10,
                    "cost_bps": 10,
                }
            ),
            request_timeout=60,
        )
        self.assertEqual(r_port.code, 200)
        port = json.loads(r_port.body.decode("utf-8"))
        self.assertEqual(port["method"], "hrp")
        self.assertAlmostEqual(sum(port["weights"].values()), 1.0, delta=1e-3)
        self.assertTrue(math.isfinite(port["portfolio_metrics_full"]["sharpe"]))

        # New Live CPCV / PBO Firewall Audit endpoint
        r_fw = self.fetch(
            "/api/strategies/credit_trend_canary/firewall-audit",
            method="POST",
            body=json.dumps({"cost_bps": 10, "n_blocks": 8, "embargo_days": 10}),
            request_timeout=60,
        )
        self.assertEqual(r_fw.code, 200)
        fw_audit = json.loads(r_fw.body.decode("utf-8"))
        self.assertTrue(0.0 <= fw_audit["pbo"] <= 1.0)
        self.assertEqual(fw_audit["n_splits"], 70)
        self.assertGreaterEqual(len(fw_audit["grid_results"]), 4)

        r_src = self.fetch("/api/sources", request_timeout=30)
        self.assertEqual(r_src.code, 200)
        src = json.loads(r_src.body.decode("utf-8"))
        self.assertEqual(len(src["paper_sources"]), 5)
        self.assertEqual(len(src["data_sources"]), 10)
        self.assertGreater(src["catalog_stats"]["total"], 0)

        r_cat = self.fetch("/api/papers/catalog?limit=10", request_timeout=30)
        self.assertEqual(r_cat.code, 200)
        cat = json.loads(r_cat.body.decode("utf-8"))
        self.assertGreater(len(cat["papers"]), 0)

        r_sched = self.fetch(
            "/api/sources/schedule",
            method="POST",
            body=json.dumps({
                "enabled": True,
                "interval_hours": 1.0,
                "auto_rerun_backtests": True,
                "auto_harvest_papers": True,
            }),
            request_timeout=30,
        )
        self.assertEqual(r_sched.code, 200)
        sched_res = json.loads(r_sched.body.decode("utf-8"))
        self.assertEqual(float(sched_res["auto_sync_status"]["interval_hours"]), 1.0)
        self.assertTrue(sched_res["auto_sync_status"]["auto_rerun_backtests"])
        self.assertTrue(sched_res["auto_sync_status"]["auto_harvest_papers"])

        r_as = self.fetch("/api/auto-sync/status", request_timeout=30)
        self.assertEqual(r_as.code, 200)
        as_res = json.loads(r_as.body.decode("utf-8"))
        self.assertEqual(as_res["feeds_online_count"], 10)
        self.assertGreaterEqual(int(as_res["data_version"]), 1)

        r_sim = self.fetch(
            "/api/strategies/tsmom/simulate",
            method="POST",
            body=json.dumps({"params": {"lookback_days": 189, "target_vol": 0.16}, "cost_bps": 10}),
            request_timeout=60,
        )
        self.assertEqual(r_sim.code, 200)
        sim = json.loads(r_sim.body.decode("utf-8"))
        self.assertIn("cagr_pct", sim["metrics"]["full"])
        self.assertIn("firewall", sim)
        self.assertIn("alpha_decay", sim)

        r_meta = self.fetch("/api/meta-strategy/report", request_timeout=60)
        self.assertEqual(r_meta.code, 200)
        meta_rep = json.loads(r_meta.body.decode("utf-8"))
        self.assertEqual(len(meta_rep["regime_scorecard"]), 5)

        r_msim = self.fetch(
            "/api/meta-strategy/simulate",
            method="POST",
            body=json.dumps({"target_vol": 0.12, "regime_tilt_strength": 0.8, "cost_bps": 10}),
            request_timeout=60,
        )
        self.assertEqual(r_msim.code, 200)
        msim = json.loads(r_msim.body.decode("utf-8"))
        self.assertIn("netting_savings", msim)

        # Exness Long+Short simulate & custom L/S template test
        r_ex_sim = self.fetch(
            "/api/strategies/exness_xau_macro_ls/simulate",
            method="POST",
            body=json.dumps({"params": {"sma_window": 100}, "cost_bps": 4}),
            request_timeout=60,
        )
        self.assertEqual(r_ex_sim.code, 200)
        ex_sim = json.loads(r_ex_sim.body.decode("utf-8"))
        self.assertTrue(ex_sim["metrics"]["long_short_stats"]["is_bidirectional"])

        r_cust_ls = self.fetch(
            "/api/custom-strategies/test",
            method="POST",
            body=json.dumps({
                "template_id": "tsmom_ls_template",
                "tickers": ["XAUUSD", "US500", "EURUSD", "USDJPY"],
                "params": {"lookback_days": 126, "vol_window": 60, "target_vol": 0.12, "max_gross": 1.4},
                "cost_bps": 4,
            }),
            request_timeout=60,
        )
        self.assertEqual(r_cust_ls.code, 200)
        cust_ls = json.loads(r_cust_ls.body.decode("utf-8"))
        self.assertTrue(cust_ls["metrics"]["long_short_stats"]["is_bidirectional"])

        r_ai_gold = self.fetch(
            "/api/strategies/ai_exness_gold_barbell_ls/simulate",
            method="POST",
            body=json.dumps({"params": {"gs_ratio_mult": 1.03}, "cost_bps": 4}),
            request_timeout=60,
        )
        self.assertEqual(r_ai_gold.code, 200)
        ai_gold = json.loads(r_ai_gold.body.decode("utf-8"))
        self.assertTrue(ai_gold["metrics"]["long_short_stats"]["is_bidirectional"])

        r_stk_sim = self.fetch(
            "/api/strategies/stock_clenow_mom_rot/simulate",
            method="POST",
            body=json.dumps({"params": {"slope_window": 90, "top_k": 5}, "cost_bps": 10}),
            request_timeout=60,
        )
        self.assertEqual(r_stk_sim.code, 200)
        self.assertTrue(math.isfinite(json.loads(r_stk_sim.body.decode("utf-8"))["metrics"]["full"]["cagr_pct"]))

        r_cu_sim = self.fetch(
            "/api/strategies/comm_gold_copper_macro_ls/simulate",
            method="POST",
            body=json.dumps({"params": {"target_vol": 0.115}, "cost_bps": 10}),
            request_timeout=60,
        )
        self.assertEqual(r_cu_sim.code, 200)
        self.assertTrue(json.loads(r_cu_sim.body.decode("utf-8"))["metrics"]["long_short_stats"]["is_bidirectional"])

        r_aw = self.fetch("/api/all-weather/report", request_timeout=60)
        self.assertEqual(r_aw.code, 200)
        aw_rep = json.loads(r_aw.body.decode("utf-8"))
        self.assertEqual(len(aw_rep["allocations"]), 7)
        self.assertEqual(len(aw_rep["watchlist"]), 9)
        self.assertIn(aw_rep["season"]["active_id"], {"GOLDILOCKS", "REFLATION", "STAGFLATION", "DEFLATION"})

        self.assertEqual(len(ov["risk_tiers"]), 6)
        self.assertGreaterEqual(sum(t["count"] for t in ov["risk_tiers"]), 52)

        r_rt = self.fetch("/api/risk-tiers", request_timeout=30)
        self.assertEqual(r_rt.code, 200)
        rt_rep = json.loads(r_rt.body.decode("utf-8"))
        self.assertEqual(len(rt_rep["tiers"]), 6)
        self.assertGreaterEqual(len(rt_rep["rescued_strategies"]), 8)

        r_nx = self.fetch("/api/exness-nexus/report", request_timeout=60)
        self.assertEqual(r_nx.code, 200)
        nx_rep = json.loads(r_nx.body.decode("utf-8"))
        self.assertEqual(len(nx_rep["engines"]), 5)
        self.assertEqual(len(nx_rep["live_positions"]), 9)
        self.assertLess(nx_rep["correlation"]["mean_abs_corr"], 0.15)

        r_clw = self.fetch("/api/clenow-adaptive/report", request_timeout=60)
        self.assertEqual(r_clw.code, 200)
        clw_rep = json.loads(r_clw.body.decode("utf-8"))
        self.assertEqual(len(clw_rep["sectors_summary"]), 11)
        self.assertEqual(len(clw_rep["stock_snapshots"]), 73)
        self.assertTrue(clw_rep["comparison"]["adaptive_11sector"]["passed"])

        r_clw_sim = self.fetch(
            "/api/clenow-adaptive/simulate",
            method="POST",
            body=json.dumps({"top_k": 10, "max_per_sector": 2, "target_vol": 14, "cost_bps": 10, "include_stress": False}),
            request_timeout=60,
        )
        self.assertEqual(r_clw_sim.code, 200)
        clw_sim = json.loads(r_clw_sim.body.decode("utf-8"))
        self.assertIn("cagr_pct", clw_sim["comparison"]["adaptive_11sector"])

        r_clw_strat_sim = self.fetch(
            "/api/strategies/stock_clenow_11sector_adaptive/simulate",
            method="POST",
            body=json.dumps({"params": {"top_k": 8, "max_per_sector": 2}, "cost_bps": 10}),
            request_timeout=60,
        )
        self.assertEqual(r_clw_strat_sim.code, 200)
        self.assertTrue(json.loads(r_clw_strat_sim.body.decode("utf-8"))["evaluation"]["passed"])

        r_glb = self.fetch("/api/global-rotation/report", request_timeout=60)
        self.assertEqual(r_glb.code, 200)
        glb_rep = json.loads(r_glb.body.decode("utf-8"))
        self.assertEqual(len(glb_rep["scoreboard"]), 13)
        self.assertTrue(glb_rep["comparison"]["with_btc"]["passed"])

        r_glb_sim = self.fetch(
            "/api/global-rotation/simulate",
            method="POST",
            body=json.dumps({"top_k": 4, "max_equities": 2, "target_vol": 13, "btc_cap": 15, "include_btc": True, "cost_bps": 10}),
            request_timeout=60,
        )
        self.assertEqual(r_glb_sim.code, 200)
        glb_sim = json.loads(r_glb_sim.body.decode("utf-8"))
        self.assertTrue(glb_sim["comparison"]["with_btc"]["passed"])

        r_glb_strat_sim = self.fetch(
            "/api/strategies/global_multi_asset_btc_rot/simulate",
            method="POST",
            body=json.dumps({"params": {"top_k": 4, "target_vol": 13}, "cost_bps": 10}),
            request_timeout=60,
        )
        self.assertEqual(r_glb_strat_sim.code, 200)
        self.assertTrue(json.loads(r_glb_strat_sim.body.decode("utf-8"))["evaluation"]["passed"])

        r_kel = self.fetch("/api/kelly-compounder/report", request_timeout=60)
        self.assertEqual(r_kel.code, 200)
        kel_rep = json.loads(r_kel.body.decode("utf-8"))
        self.assertEqual(len(kel_rep["presets"]), 4)
        self.assertTrue(kel_rep["safepass"]["passed"])
        self.assertGreaterEqual(kel_rep["active"]["cagr_pct"], 35.0)

        r_kel_sim = self.fetch(
            "/api/kelly-compounder/simulate",
            method="POST",
            body=json.dumps({"max_gross": 1.5, "target_vol": 21, "btc_max": 35, "btc_stop": -20, "top_k_stocks": 8, "cost_bps": 10}),
            request_timeout=60,
        )
        self.assertEqual(r_kel_sim.code, 200)
        kel_sim = json.loads(r_kel_sim.body.decode("utf-8"))
        self.assertGreaterEqual(kel_sim["active"]["cagr_pct"], 18.0)

        r_kel_strat_sim = self.fetch(
            "/api/strategies/apex_kelly_hyper_compounder/simulate",
            method="POST",
            body=json.dumps({"params": {"max_gross": 2.0, "target_vol": 34}, "cost_bps": 10}),
            request_timeout=60,
        )
        self.assertEqual(r_kel_strat_sim.code, 200)
        self.assertGreaterEqual(json.loads(r_kel_strat_sim.body.decode("utf-8"))["metrics"]["full"]["cagr_pct"], 35.0)

        r_trk = self.fetch("/api/rebalance-tracker", request_timeout=60)
        self.assertEqual(r_trk.code, 200)
        trk_rep = json.loads(r_trk.body.decode("utf-8"))
        self.assertEqual(
            set(trk_rep["tracks"].keys()),
            {"kelly_hyper", "kelly_safe", "kelly_cash_1x", "kelly_etf_1x", "quant_vi", "global_btc", "clenow_11sec"},
        )
        for tid, tr in trk_rep["tracks"].items():
            self.assertGreaterEqual(len(tr["monthly_tracker"]["monthly_ledger"]), 100, tid)
            self.assertGreater(len(tr["protection_events"]), 0, tid)
        self.assertEqual(trk_rep["tracks"]["kelly_cash_1x"]["strategy_id"], "apex_kelly_cash_1x")
        self.assertEqual(trk_rep["tracks"]["kelly_etf_1x"]["strategy_id"], "apex_kelly_etf_1x")

        r_c1 = self.fetch("/api/strategies/apex_kelly_cash_1x", request_timeout=30)
        self.assertEqual(r_c1.code, 200)
        self.assertIn("strat_apex_kelly_cash_1x", json.loads(r_c1.body.decode("utf-8"))["meta"]["source_code"])

        r_e1 = self.fetch("/api/strategies/apex_kelly_etf_1x", request_timeout=30)
        self.assertEqual(r_e1.code, 200)
        self.assertIn("strat_apex_kelly_etf_1x", json.loads(r_e1.body.decode("utf-8"))["meta"]["source_code"])

        r_bpm = self.fetch("/api/broker-planner/meta", request_timeout=60)
        self.assertEqual(r_bpm.code, 200)
        bpm = json.loads(r_bpm.body.decode("utf-8"))
        self.assertGreaterEqual(len(bpm["strategies"]), 7)
        self.assertGreater(len(bpm["default_plan"]["initial_rows"]), 0)

        r_bpc = self.fetch(
            "/api/broker-planner/calculate",
            method="POST",
            body=json.dumps({
                "strategy_key": "kelly_etf_1x",
                "basis_mode": "last_active",
                "btc_mode": "ibit",
                "currency": "THB",
                "fx_rate": 34.5,
                "initial_capital": 250000,
                "monthly_dca": 20000,
            }),
            request_timeout=60,
        )
        self.assertEqual(r_bpc.code, 200)
        bpc = json.loads(r_bpc.body.decode("utf-8"))
        self.assertAlmostEqual(sum(r["amount_thb"] for r in bpc["initial_rows"]), 250000.0, delta=5.0)
        self.assertAlmostEqual(sum(r["smart_thb"] for r in bpc["monthly_rows"]), 20000.0, delta=5.0)

        r_exm = self.fetch("/api/exness-planner/meta", request_timeout=60)
        self.assertEqual(r_exm.code, 200)
        exm = json.loads(r_exm.body.decode("utf-8"))
        self.assertEqual(len(exm["strategies"]), 11)
        self.assertIn("XAUUSD", exm["contract_specs"])

        r_exc = self.fetch(
            "/api/exness-planner/calculate",
            method="POST",
            body=json.dumps({
                "strategy_id": "ai_exness_uncorr_nexus_ls",
                "currency": "THB",
                "fx_rate": 34.0,
                "capital": 340000,
                "account_type": "standard",
                "broker_leverage": 500,
                "sizing_mode": "portfolio_weight",
                "exposure_mult": 1.0,
                "sl_atr_mult": 2.0,
            }),
            request_timeout=60,
        )
        self.assertEqual(r_exc.code, 200)
        exc = json.loads(r_exc.body.decode("utf-8"))
        self.assertEqual(exc["equity_usd"], 10000.0)
        self.assertGreater(len(exc["orders"]), 0)
        self.assertGreater(exc["summary"]["total_margin_usd"], 0.0)

    def test_22_exness_trade_planner_and_lot_sizing(self) -> None:
        import exness_trade_planner

        prices = get_prices()
        saved = db.get_all_backtest_results()
        snap = exness_trade_planner.build_exness_tracker_snapshot(prices, saved, live_fx=34.0, fx_date="2026-12-15")
        self.assertEqual(len(snap["tracks"]), 11)
        for sym in ("XAUUSD", "XAGUSD", "USOIL", "EURUSD", "GBPUSD", "USDJPY", "AUDUSD", "US500", "USTEC", "BTCUSD"):
            self.assertIn(sym, snap["symbol_technicals"])
            self.assertIn(sym, snap["contract_specs"])

        plan_std_200 = exness_trade_planner.calculate_exness_trade_plan(
            snap,
            {
                "strategy_id": "ai_exness_uncorr_nexus_ls",
                "currency": "USD",
                "capital": 20000,
                "account_type": "standard",
                "broker_leverage": 200,
                "sizing_mode": "portfolio_weight",
                "exposure_mult": 1.0,
                "sl_atr_mult": 2.0,
            },
        )
        plan_std_1000 = exness_trade_planner.calculate_exness_trade_plan(
            snap,
            {
                "strategy_id": "ai_exness_uncorr_nexus_ls",
                "currency": "USD",
                "capital": 20000,
                "account_type": "standard",
                "broker_leverage": 1000,
                "sizing_mode": "portfolio_weight",
                "exposure_mult": 1.0,
                "sl_atr_mult": 2.0,
            },
        )
        self.assertGreater(len(plan_std_200["orders"]), 0)
        # Higher broker leverage preserves exact Lot sizes while reducing required Margin
        self.assertEqual(plan_std_200["summary"]["total_lots"], plan_std_1000["summary"]["total_lots"])
        self.assertGreater(plan_std_200["summary"]["total_margin_usd"], plan_std_1000["summary"]["total_margin_usd"])

        # Verify BUY/SELL price ordering, US500/USTEC 400x cap, and Cent account 100x scaling
        for o in plan_std_1000["orders"]:
            if o["ticker"] in ("US500", "USTEC", "BTCUSD"):
                self.assertEqual(o["effective_leverage"], 400)
                self.assertTrue(o["lev_capped"])
            if o["direction"] == "BUY":
                self.assertLess(o["stop_loss_px"], o["current_px"])
                self.assertLess(o["current_px"], o["tp1_px"])
                self.assertLess(o["tp1_px"], o["tp2_px"])
            else:
                self.assertGreater(o["stop_loss_px"], o["current_px"])
                self.assertGreater(o["current_px"], o["tp1_px"])
                self.assertGreater(o["tp1_px"], o["tp2_px"])

        plan_cent = exness_trade_planner.calculate_exness_trade_plan(
            snap,
            {
                "strategy_id": "ai_exness_uncorr_nexus_ls",
                "currency": "THB",
                "fx_rate": 34.0,
                "capital": 10000,
                "account_type": "cent",
                "broker_leverage": 500,
                "sizing_mode": "risk_per_trade",
                "max_risk_pct": 5.0,
                "sl_atr_mult": 2.0,
            },
        )
        self.assertGreater(plan_cent["summary"]["active_orders_count"], 0)
        self.assertLessEqual(plan_cent["summary"]["total_sl_risk_pct"], 5.2)

    def test_23_my_portfolio_api_and_prices(self) -> None:
        r_px = self.fetch("/api/portfolio-prices", request_timeout=60)
        self.assertEqual(r_px.code, 200)
        px_data = json.loads(r_px.body.decode("utf-8"))
        self.assertGreaterEqual(len(px_data["prices"]), 100)
        self.assertIn("NVDA", px_data["prices"])
        self.assertIn("XAUUSD", px_data["prices"])
        self.assertIn("prev_prices", px_data)
        self.assertIn("day_chg_pct", px_data)
        self.assertIn("contract_specs", px_data)

        tid = "unittest_myport_trade_1"
        r_post = self.fetch(
            "/api/my-portfolio/trades",
            method="POST",
            body=json.dumps({
                "trade_id": tid,
                "ticker": "NVDA",
                "mode": "spot",
                "action": "BUY",
                "trade_date": "2026-12-01",
                "price": 115.0,
                "qty": 10.0,
                "amount_usd": 1150.0,
                "fee_usd": 1.5,
                "note": "unittest",
            }),
            request_timeout=30,
        )
        self.assertEqual(r_post.code, 200)
        self.assertTrue(json.loads(r_post.body.decode("utf-8"))["saved"])

        r_get = self.fetch("/api/my-portfolio/trades", request_timeout=30)
        self.assertEqual(r_get.code, 200)
        trades = json.loads(r_get.body.decode("utf-8"))["trades"]
        self.assertTrue(any(t["trade_id"] == tid and t["ticker"] == "NVDA" for t in trades))

        # Edit/upsert the existing trade with revised numbers
        r_edit = self.fetch(
            "/api/my-portfolio/trades",
            method="POST",
            body=json.dumps({
                "trade_id": tid,
                "ticker": "NVDA",
                "mode": "spot",
                "action": "BUY",
                "trade_date": "2026-12-01",
                "price": 108.5,
                "qty": 12.0,
                "amount_usd": 1302.0,
                "fee_usd": 2.25,
                "note": "edited_unittest",
            }),
            request_timeout=30,
        )
        self.assertEqual(r_edit.code, 200)
        r_get2 = self.fetch("/api/my-portfolio/trades", request_timeout=30)
        self.assertEqual(r_get2.code, 200)
        matched = [t for t in json.loads(r_get2.body.decode("utf-8"))["trades"] if t["trade_id"] == tid]
        self.assertEqual(len(matched), 1)
        self.assertEqual(matched[0]["price"], 108.5)
        self.assertEqual(matched[0]["qty"], 12.0)
        self.assertEqual(matched[0]["amount_usd"], 1302.0)
        self.assertEqual(matched[0]["fee_usd"], 2.25)
        self.assertEqual(matched[0]["note"], "edited_unittest")

        r_del = self.fetch(f"/api/my-portfolio/trades/{tid}", method="DELETE", request_timeout=30)
        self.assertEqual(r_del.code, 200)
        self.assertTrue(json.loads(r_del.body.decode("utf-8"))["deleted"])

    def test_24_my_portfolios_multi_crud(self) -> None:
        r_list = self.fetch("/api/my-portfolio/portfolios", request_timeout=30)
        self.assertEqual(r_list.code, 200)
        pfs = json.loads(r_list.body.decode("utf-8"))["portfolios"]
        self.assertTrue(any(p["portfolio_id"] == "pf_main" for p in pfs))

        pf_id = "unittest_pf_2"
        r_create = self.fetch(
            "/api/my-portfolio/portfolios",
            method="POST",
            body=json.dumps({
                "portfolio_id": pf_id,
                "name": "Exness Unittest",
                "icon": "⚡",
                "color": "#f59e0b",
                "default_mode": "cfd",
                "compare_strategy": "exness_nexus",
                "note": "unittest multi portfolio",
            }),
            request_timeout=30,
        )
        self.assertEqual(r_create.code, 200)
        self.assertEqual(json.loads(r_create.body.decode("utf-8"))["portfolio"]["portfolio_id"], pf_id)

        tid = "unittest_multi_tr_1"
        r_tr = self.fetch(
            "/api/my-portfolio/trades",
            method="POST",
            body=json.dumps({
                "trade_id": tid,
                "portfolio_id": pf_id,
                "ticker": "XAUUSD",
                "mode": "cfd",
                "action": "BUY",
                "trade_date": "2026-12-05",
                "price": 3600.0,
                "qty": 0.05,
                "amount_usd": 90.0,
                "fee_usd": 2.0,
                "leverage": 200,
            }),
            request_timeout=30,
        )
        self.assertEqual(r_tr.code, 200)

        r_f2 = self.fetch(f"/api/my-portfolio/trades?portfolio_id={pf_id}", request_timeout=30)
        self.assertEqual(r_f2.code, 200)
        t_f2 = json.loads(r_f2.body.decode("utf-8"))["trades"]
        self.assertTrue(any(t["trade_id"] == tid and t["portfolio_id"] == pf_id for t in t_f2))

        r_f1 = self.fetch("/api/my-portfolio/trades?portfolio_id=pf_main", request_timeout=30)
        self.assertEqual(r_f1.code, 200)
        t_f1 = json.loads(r_f1.body.decode("utf-8"))["trades"]
        self.assertFalse(any(t["trade_id"] == tid for t in t_f1))

        # Move trade from unittest_pf_2 to pf_main
        r_move = self.fetch(
            "/api/my-portfolio/trades",
            method="POST",
            body=json.dumps({
                "trade_id": tid,
                "portfolio_id": "pf_main",
                "ticker": "XAUUSD",
                "mode": "cfd",
                "action": "BUY",
                "trade_date": "2026-12-05",
                "price": 3600.0,
                "qty": 0.05,
                "amount_usd": 90.0,
                "fee_usd": 2.0,
                "leverage": 200,
            }),
            request_timeout=30,
        )
        self.assertEqual(r_move.code, 200)
        r_f1_after = self.fetch("/api/my-portfolio/trades?portfolio_id=pf_main", request_timeout=30)
        self.assertTrue(any(t["trade_id"] == tid for t in json.loads(r_f1_after.body.decode("utf-8"))["trades"]))

        r_del_pf = self.fetch(f"/api/my-portfolio/portfolios/{pf_id}", method="DELETE", request_timeout=30)
        self.assertEqual(r_del_pf.code, 200)
        self.assertTrue(json.loads(r_del_pf.body.decode("utf-8"))["deleted"])

        r_del_tr = self.fetch(f"/api/my-portfolio/trades/{tid}", method="DELETE", request_timeout=30)
        self.assertEqual(r_del_tr.code, 200)

    def test_25_quant_vi_compounder_api_and_fundamentals(self) -> None:
        r_vi = self.fetch("/api/quant-vi/report", request_timeout=180)
        self.assertEqual(r_vi.code, 200)
        vi_data = json.loads(r_vi.body.decode("utf-8"))
        self.assertEqual(len(vi_data.get("presets", [])), 4)
        self.assertEqual(len(vi_data.get("pillars", [])), 5)
        self.assertGreaterEqual(len(vi_data.get("screener", [])), 60)
        self.assertTrue(vi_data["active"]["passed"])
        self.assertGreaterEqual(len(vi_data.get("yearly", [])), 10)
        self.assertGreaterEqual(len(vi_data.get("wealth_chart", {}).get("dates", [])), 50)
        sample_scr = vi_data["screener"][0]
        for k in ("ticker", "vi_score", "f_score", "ey_pct", "roic_pct", "altman_z", "filed"):
            self.assertIn(k, sample_scr)

        r_trk = self.fetch("/api/rebalance-tracker", request_timeout=180)
        self.assertEqual(r_trk.code, 200)
        tracks = json.loads(r_trk.body.decode("utf-8")).get("tracks", {})
        self.assertIn("quant_vi", tracks)

        r_bp = self.fetch(
            "/api/broker-planner/calculate",
            method="POST",
            body=json.dumps({
                "strategy_key": "quant_vi",
                "basis_mode": "last_active",
                "currency": "THB",
                "initial_capital": 100000,
                "monthly_dca": 10000,
            }),
            request_timeout=120,
        )
        self.assertEqual(r_bp.code, 200)
        bp_data = json.loads(r_bp.body.decode("utf-8"))
        self.assertGreaterEqual(len(bp_data.get("initial_rows", [])), 1)

    def test_26_stock_splits_support(self) -> None:
        import pandas as pd

        # 1. Verify /api/portfolio-prices exposes merged stock & ETF split history
        r_px = self.fetch("/api/portfolio-prices", request_timeout=60)
        self.assertEqual(r_px.code, 200)
        px_data = json.loads(r_px.body.decode("utf-8"))
        splits = px_data.get("splits") or {}
        for sym in ("NVDA", "BKNG", "NFLX", "CMG", "AVGO", "WMT", "MSTR", "XLE", "XLK"):
            self.assertIn(sym, splits, f"Missing split history for {sym}")
        self.assertTrue(any(d == "2024-06-10" and abs(r - 10.0) < 1e-4 for d, r in splits["NVDA"]))
        self.assertTrue(any(d == "2026-04-06" and abs(r - 25.0) < 1e-4 for d, r in splits["BKNG"]))

        # 2. Verify /api/portfolio-prices/quote returns splits alongside live price
        r_q = self.fetch("/api/portfolio-prices/quote?ticker=NVDA", request_timeout=30)
        self.assertEqual(r_q.code, 200)
        q_data = json.loads(r_q.body.decode("utf-8"))
        self.assertGreater(q_data["price"], 0.0)
        self.assertTrue(any(d == "2024-06-10" and abs(r - 10.0) < 1e-4 for d, r in (q_data.get("splits") or [])))

        # 3. Verify SPLIT action CRUD in /api/my-portfolio/trades
        sp_tid = "unittest_split_nvda_1"
        r_sp = self.fetch(
            "/api/my-portfolio/trades",
            method="POST",
            body=json.dumps({
                "trade_id": sp_tid,
                "portfolio_id": "pf_main",
                "ticker": "NVDA",
                "mode": "spot",
                "action": "SPLIT",
                "trade_date": "2024-06-10",
                "price": 0.0,
                "qty": 10.0,
                "amount_usd": 0.0,
                "fee_usd": 0.0,
                "note": "unittest 10:1 split",
            }),
            request_timeout=30,
        )
        self.assertEqual(r_sp.code, 200)
        saved_tr = json.loads(r_sp.body.decode("utf-8"))["trade"]
        self.assertEqual(saved_tr["action"], "SPLIT")
        self.assertEqual(saved_tr["qty"], 10.0)
        self.assertEqual(saved_tr["price"], 0.0)
        self.assertEqual(saved_tr["amount_usd"], 0.0)

        r_del = self.fetch(f"/api/my-portfolio/trades/{sp_tid}", method="DELETE", request_timeout=30)
        self.assertEqual(r_del.code, 200)
        self.assertTrue(json.loads(r_del.body.decode("utf-8"))["deleted"])

        # 4. Verify sec_fundamentals_cache has zero double-counting share spikes on split tickers
        sec_df = pd.read_csv("data/sec_fundamentals_cache.csv")
        for sym in ("GOOGL", "NFLX", "SHW", "FCX", "DUK", "CMG", "BKNG", "MNST", "NVDA", "AVGO", "WMT"):
            grp = sec_df[sec_df["ticker"] == sym].sort_values(["filed", "period_end"])
            sh = pd.to_numeric(grp["shares_split_adj"], errors="coerce")
            ratio = (sh / sh.shift(1)).dropna()
            if len(ratio):
                self.assertLessEqual(float(ratio.max()), 3.5, f"Unexpected upward share spike in {sym}: {float(ratio.max())}")
                self.assertGreaterEqual(float(ratio.min()), 0.30, f"Unexpected downward share drop in {sym}: {float(ratio.min())}")

    def test_27_exness_mt5_bots_and_mql5(self) -> None:
        import exness_mt5_bots

        # 1. Verify full 10-asset report & all 3 risk modes pass Monte Carlo Ruin Audit
        rep = exness_mt5_bots.build_mt5_bots_report(include_all_modes=True)
        self.assertEqual(len(rep["asset_order"]), 10)
        self.assertEqual(set(rep["bundles"].keys()), {"safe", "balanced", "max_profit"})
        for mkey, bundle in rep["bundles"].items():
            m = bundle["master"]
            self.assertEqual(m["mc_audit"]["ruin_prob_pct"], 0.0, f"Ruin prob > 0 in {mkey}")
            self.assertEqual(m["total_margin_calls"], 0, f"Margin calls > 0 in {mkey}")
            self.assertGreaterEqual(m["min_margin_level_pct"], 200.0, f"Low margin level in {mkey}")
            self.assertGreater(m["full"]["cagr_pct"], 5.0)
            self.assertGreater(m["full"]["sharpe"], 0.7)

            # Check Master EA MQL5 structural & brace integrity
            master_code = bundle["master_mq5_code"]
            self.assertEqual(master_code.count("{"), master_code.count("}"))
            self.assertEqual(master_code.count("("), master_code.count(")"))
            for kw in (
                "#property strict",
                "#include <Trade\\Trade.mqh>",
                "int OnInit()",
                "void OnDeinit(",
                "void OnTick()",
                "double OnTester()",
                "IndicatorRelease(",
                "CalculateSafeLots(",
                "GetDrawdownMultiplier(",
                "MQL_TESTER",
                "StringFind(uSym,",
            ):
                self.assertIn(kw, master_code, f"Master EA missing {kw}")

            for sym, a in bundle["assets"].items():
                self.assertGreater(a["profit_factor"], 0.5, f"Invalid PF for {sym}")
                code = a["mq5_code"]
                self.assertEqual(code.count("{"), code.count("}"), f"Unbalanced braces in {sym}")
                self.assertEqual(code.count("("), code.count(")"), f"Unbalanced parens in {sym}")
                self.assertIn("#property strict", code)
                self.assertIn("OnTick()", code)
                self.assertIn("OnTester()", code)
                self.assertIn("InpMagicNumber=", a["set_code"])

        # 2. Verify zero look-ahead bias on single-asset MT5 simulator
        ohlc = exness_mt5_bots.get_exness_ohlc()
        cutoff = pd.Timestamp("2022-06-30")
        df_orig = ohlc["XAUUSD"].copy()
        df_pert = df_orig.copy()
        after = df_pert.index > cutoff
        df_pert.loc[after, ["Open", "High", "Low", "Close"]] *= 1.35
        r_orig = exness_mt5_bots.simulate_asset_mt5_bot(df_orig, "XAUUSD", exness_mt5_bots.MT5_ASSET_PROFILES["XAUUSD"])
        r_pert = exness_mt5_bots.simulate_asset_mt5_bot(df_pert, "XAUUSD", exness_mt5_bots.MT5_ASSET_PROFILES["XAUUSD"])
        diff = (r_orig["_daily_series"].loc[:cutoff] - r_pert["_daily_series"].loc[:cutoff]).abs().max()
        self.assertLess(float(diff), 1e-6, "Look-ahead leakage in MT5 bot simulator!")

        # 3. Verify HTTP GET /api/mt5-bots/report, POST /api/mt5-bots/simulate, and GET /api/mt5-bots/download
        r_rep = self.fetch("/api/mt5-bots/report", request_timeout=120)
        self.assertEqual(r_rep.code, 200)
        d_rep = json.loads(r_rep.body.decode("utf-8"))
        self.assertEqual(len(d_rep["asset_order"]), 10)

        r_sim = self.fetch(
            "/api/mt5-bots/simulate",
            method="POST",
            body=json.dumps({
                "risk_mode": "max_profit",
                "initial_capital": 25000,
                "leverage": 400,
                "account_type": "standard",
                "swap_free": True,
                "magic_number": 777000,
            }),
            request_timeout=120,
        )
        self.assertEqual(r_sim.code, 200)
        d_sim = json.loads(r_sim.body.decode("utf-8"))
        self.assertEqual(d_sim["params"]["risk_mode"], "max_profit")
        self.assertIn("777000", d_sim["active"]["master_mq5_code"])

        for fmt_arg in ("mq5", "master", "set"):
            r_dl = self.fetch(f"/api/mt5-bots/download?symbol=BTCUSD&risk_mode=balanced&fmt={fmt_arg}&leverage=400&magic=555000", request_timeout=60)
            self.assertEqual(r_dl.code, 200)
            body_txt = r_dl.body.decode("utf-8")
            self.assertIn("555000", body_txt)

    def test_28_my_portfolio_cloud_sync(self) -> None:
        import os
        import subprocess
        import sys
        from unittest.mock import patch
        from api import index as cloud_api

        # 1. Key normalization & SHA-256 vault isolation
        self.assertEqual(cloud_api._normalize_sync_key("  AV-MyPort-2026 "), "av-myport-2026")
        with self.assertRaises(ValueError):
            cloud_api._normalize_sync_key("abc")
        with self.assertRaises(ValueError):
            cloud_api._normalize_sync_key("bad key spaces!")

        v1 = cloud_api._portfolio_vault_id("AV-MyPort-2026")
        v2 = cloud_api._portfolio_vault_id("av-myport-2026")
        v3 = cloud_api._portfolio_vault_id("AV-OtherPort-2026")
        self.assertEqual(v1, v2)
        self.assertEqual(len(v1), 40)
        self.assertNotEqual(v1, v3)

        # 2. Store ID extraction from BLOB_READ_WRITE_TOKEN
        with patch.dict(os.environ, {"BLOB_READ_WRITE_TOKEN": "vercel_blob_rw_AbCdEf1234567890_secretToken"}):
            tok, sid = cloud_api._vercel_blob_config()
            self.assertEqual(sid, "abcdef1234567890")
            self.assertTrue(tok.startswith("vercel_blob_rw_"))

        # 3. Payload sanitization & bounds
        doc = cloud_api._sanitize_cloud_portfolio_doc({
            "portfolios": [{"portfolio_id": "pf_main", "name": "Main"}],
            "active_portfolio_id": "pf_main",
            "trades": [{"trade_id": "tr_1", "ticker": "NVDA", "qty": 10, "price": 120}],
            "custom_prices": {"NVDA": 135.5},
            "dismissed_splits": {},
            "updated_at": "2026-12-16T04:00:00Z",
            "device_label": "PC (test)",
        })
        self.assertEqual(doc["version"], 2)
        self.assertEqual(len(doc["trades"]), 1)
        with self.assertRaises(ValueError):
            cloud_api._sanitize_cloud_portfolio_doc({"portfolios": "not_a_list", "trades": []})

        # 4. Pure-stdlib subprocess check on api.index
        chk = subprocess.run(
            [
                sys.executable,
                "-c",
                "import sys; import api.index as idx; heavy=[m for m in ('numpy','pandas','scipy','tornado','yfinance') if m in sys.modules]; assert not heavy, heavy; print('STDLIB_OK')",
            ],
            capture_output=True,
            text=True,
            check=True,
        )
        self.assertIn("STDLIB_OK", chk.stdout)

        # 5. End-to-end Tornado HTTP round-trip with mocked Blob I/O
        mem_store: dict[str, dict] = {}

        def _fake_write(vid: str, payload: dict) -> dict:
            mem_store[vid] = payload
            return {"url": f"https://example.private.blob.vercel-storage.com/portfolios/{vid}.json"}

        def _fake_read(vid: str):
            return mem_store.get(vid)

        with patch.dict(os.environ, {"BLOB_READ_WRITE_TOKEN": "vercel_blob_rw_TestStore9999_secretXYZ"}), \
             patch.object(cloud_api, "_blob_write_portfolio", side_effect=_fake_write), \
             patch.object(cloud_api, "_blob_read_portfolio", side_effect=_fake_read):

            r_st = self.fetch("/api/my-portfolio/cloud-sync/status", request_timeout=20)
            self.assertEqual(r_st.code, 200)
            st_json = json.loads(r_st.body.decode("utf-8"))
            self.assertTrue(st_json["configured"])

            r_bad = self.fetch("/api/my-portfolio/cloud-sync?key=abc", request_timeout=20)
            self.assertEqual(r_bad.code, 400)

            r_miss = self.fetch("/api/my-portfolio/cloud-sync?key=AV-TEST-KEY-99", request_timeout=20)
            self.assertEqual(r_miss.code, 200)
            self.assertFalse(json.loads(r_miss.body.decode("utf-8"))["found"])

            r_post = self.fetch(
                "/api/my-portfolio/cloud-sync",
                method="POST",
                body=json.dumps({
                    "sync_key": "AV-TEST-KEY-99",
                    "data": {
                        "portfolios": [{"portfolio_id": "pf_main", "name": "พอร์ตทดสอบคลาวด์"}],
                        "active_portfolio_id": "pf_main",
                        "trades": [{"trade_id": "tr_sync_1", "portfolio_id": "pf_main", "ticker": "NVDA", "action": "BUY", "qty": 10, "price": 120}],
                        "custom_prices": {},
                        "dismissed_splits": {},
                        "updated_at": "2026-12-16T04:10:00Z",
                    },
                }),
                request_timeout=20,
            )
            self.assertEqual(r_post.code, 200)
            post_json = json.loads(r_post.body.decode("utf-8"))
            self.assertTrue(post_json["saved"])
            self.assertEqual(post_json["trades_count"], 1)

            # Read back case-insensitively as a phone device would
            r_hit = self.fetch("/api/my-portfolio/cloud-sync?key=av-test-key-99", request_timeout=20)
            self.assertEqual(r_hit.code, 200)
            hit_json = json.loads(r_hit.body.decode("utf-8"))
            self.assertTrue(hit_json["found"])
            self.assertEqual(hit_json["data"]["trades"][0]["ticker"], "NVDA")
            self.assertEqual(hit_json["data"]["portfolios"][0]["name"], "พอร์ตทดสอบคลาวด์")

    def test_29_sec_edgar_feed_status(self) -> None:
        import warnings
        import external_feeds

        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always", UserWarning)
            statuses = external_feeds.get_feed_statuses()

        user_warnings = [w for w in caught if issubclass(w.category, UserWarning)]
        self.assertEqual(user_warnings, [], f"Unexpected UserWarnings: {[str(w.message) for w in user_warnings]}")

        by_id = {s["id"]: s for s in statuses}
        self.assertIn("sec_edgar_fundamentals", by_id)
        sec = by_id["sec_edgar_fundamentals"]
        self.assertEqual(sec["status"], "online")
        self.assertGreater(sec["rows"], 1000)
        self.assertTrue(sec["start_date"])
        self.assertTrue(sec["end_date"])
        self.assertLessEqual(sec["start_date"], sec["end_date"])
        self.assertTrue(sec["updated_at"])
        self.assertGreaterEqual(len(sec["cols"]), 60)

        r_src = self.fetch("/api/sources", request_timeout=30)
        self.assertEqual(r_src.code, 200)
        src_data = json.loads(r_src.body.decode("utf-8"))
        api_by_id = {s["id"]: s for s in src_data["data_sources"]}
        self.assertIn("sec_edgar_fundamentals", api_by_id)
        api_sec = api_by_id["sec_edgar_fundamentals"]
        self.assertEqual(api_sec["status"], "online")
        self.assertGreater(api_sec["rows"], 1000)
        self.assertGreaterEqual(len(api_sec["cols"]), 60)
        for feed in src_data["data_sources"]:
            self.assertEqual(feed["status"], "online", f"Feed {feed['id']} is not online: {feed}")

    def test_30_universal_robustness_lab(self) -> None:
        import math
        import robustness_lab
        from data_loader import get_prices

        prices = get_prices()
        for sid in ("tsmom", "dual_momentum", "rsi2_reversion"):
            res = robustness_lab.run_full_robustness_audit(
                strategy_id=sid,
                prices=prices,
                n_mc_paths=300,
                n_perm=150,
                n_param_samples=8,
                jitter_pct=0.25,
            )
            sm = res["summary"]
            self.assertGreaterEqual(sm["score"], 0.0)
            self.assertLessEqual(sm["score"], 100.0)
            self.assertIn(sm["grade"], {"A+", "A", "B", "C", "D", "F"})
            self.assertTrue(sm["has_param_perturbation"])

            # Fan chart percentiles must be monotonically ordered
            fan = res["mc_paths"]["fan_chart"]
            self.assertGreaterEqual(len(fan["dates"]), 20)
            for i in range(len(fan["dates"])):
                self.assertLessEqual(fan["p5"][i], fan["p25"][i] + 1e-6)
                self.assertLessEqual(fan["p25"][i], fan["p50"][i] + 1e-6)
                self.assertLessEqual(fan["p50"][i], fan["p75"][i] + 1e-6)
                self.assertLessEqual(fan["p75"][i], fan["p95"][i] + 1e-6)

            # Quant tear-sheet & enhanced MC tail metrics
            qm = res["quant_metrics"]
            self.assertTrue(qm["computed"])
            for k in (
                "sortino", "calmar", "omega_ratio", "gain_to_pain",
                "tail_ratio", "var_95_daily_pct", "cvar_95_daily_pct",
                "cornish_fisher_var_95_pct", "ulcer_index", "martin_ratio",
                "half_kelly_x", "up_capture_pct", "down_capture_pct", "information_ratio",
            ):
                self.assertIn(k, qm)
                self.assertTrue(math.isfinite(qm[k]))

            mc = res["mc_paths"]
            self.assertIn("mc_underwater_p95_days", mc)
            self.assertIn("prob_cagr_gt_10_pct", mc)
            self.assertIn("prob_ruin_15_pct", mc)
            self.assertIn("sortino_p50", mc)

            # Edge permutation test + PSR / Smart Sharpe / MinTRL
            ed = res["edge_test"]
            self.assertGreater(ed["alpha_p_value"], 0.0)
            self.assertLessEqual(ed["alpha_p_value"], 1.0)
            self.assertGreater(ed["timing_p_value"], 0.0)
            self.assertLessEqual(ed["timing_p_value"], 1.0)
            self.assertIn(ed["edge_class"], {"TIMING_AND_ALPHA", "RISK_PREMIUM_EDGE", "TIMING_ONLY", "NO_EDGE"})
            self.assertIn("psr_0_pct", ed)
            self.assertIn("smart_sharpe", ed)
            self.assertIn("min_trl_years", ed)
            self.assertGreaterEqual(ed["sign_perm_count"], 1000)

            # Parameter perturbation + dispersion metrics
            pp = res["param_perturbation"]
            self.assertTrue(pp["computed"])
            self.assertGreaterEqual(pp["n_samples"], 5)
            self.assertTrue(math.isfinite(pp["sharpe_retention_pct"]))
            self.assertTrue(math.isfinite(pp["pct_retain_70"]))
            self.assertIn("param_cv", pp)
            self.assertIn("sharpe_iqr", pp)
            self.assertGreaterEqual(len(pp["per_param_sensitivity"]), 1)

            # Execution stress, 7 cost tiers, outlier/vol-shock stress & crisis stability
            ex = res["execution_stress"]
            self.assertEqual(len(ex["delay_ladder"]), 4)
            self.assertEqual(len(ex["cost_ladder"]), 7)
            self.assertIn("outlier_stress", ex)
            self.assertIn("ex_best_5d_sharpe", ex["outlier_stress"])
            self.assertIn("vol_shock_20x_mdd_pct", ex["outlier_stress"])
            rg = res["regime_stability"]
            self.assertGreaterEqual(len(rg["crises"]), 3)
            self.assertIn("min_jackknife_sharpe", rg)

        # HTTP endpoints (institutional 2000 paths / 500 perms test)
        r_lb = self.fetch("/api/robustness/leaderboard", request_timeout=60)
        self.assertEqual(r_lb.code, 200)
        lb_data = json.loads(r_lb.body.decode("utf-8"))
        self.assertIn("items", lb_data)
        self.assertGreaterEqual(len(lb_data["items"]), 50)
        self.assertIn("psr_0_pct", lb_data["items"][0])
        self.assertIn("omega_ratio", lb_data["items"][0])

        r_post = self.fetch(
            "/api/strategies/tsmom/robustness",
            method="POST",
            body=json.dumps({"n_mc_paths": 2000, "n_perm": 500, "n_noise_paths": 500, "n_param_samples": 10, "jitter_pct": 0.25}),
            request_timeout=180,
        )
        self.assertEqual(r_post.code, 200)
        post_data = json.loads(r_post.body.decode("utf-8"))
        self.assertEqual(post_data["mc_paths"]["n_paths"], 2000)
        self.assertEqual(post_data["edge_test"]["n_perm"], 500)
        self.assertTrue(post_data["quant_metrics"]["computed"])
        self.assertTrue(post_data["param_perturbation"]["computed"])

        r_det = self.fetch("/api/strategies/tsmom", request_timeout=60)
        self.assertEqual(r_det.code, 200)
        det_data = json.loads(r_det.body.decode("utf-8"))
        self.assertIn("robustness", det_data["backtest"]["metrics"])
        self.assertTrue(det_data["backtest"]["metrics"]["robustness"]["param_perturbation"]["computed"])

    def test_31_market_pulse_and_news_sentiment(self) -> None:
        import market_pulse
        import news_sentiment

        b = news_sentiment.score_headline_sentiment("NVDA surges to record high after strong AI earnings beat")
        self.assertEqual(b["label"], "BULLISH")
        self.assertGreater(b["score"], 0.0)

        r = news_sentiment.score_headline_sentiment("Stock market tumbles on hawkish Fed inflation warning and recession fear")
        self.assertEqual(r["label"], "BEARISH")
        self.assertLess(r["score"], 0.0)

        n = news_sentiment.score_headline_sentiment("Federal Reserve schedules next policy meeting in January")
        self.assertEqual(n["label"], "NEUTRAL")
        self.assertEqual(n["score"], 0.0)

        snap = market_pulse.build_market_pulse_snapshot(include_news=False)
        rg = snap["macro_regime"]
        self.assertGreaterEqual(rg["regime_score"], 0.0)
        self.assertLessEqual(rg["regime_score"], 100.0)
        self.assertEqual(len(rg["macro_cards"]), 6)
        self.assertEqual(len(rg["regime_picks"]), 5)

        mm = snap["market_map"]
        self.assertEqual(len(mm["sectors"]), 11)
        self.assertGreaterEqual(len(mm["indices_bonds"]), 8)
        self.assertGreaterEqual(len(mm["commodities_fx_crypto"]), 10)
        self.assertGreaterEqual(mm["total_assets_tracked"], 70)

        con = snap["consensus"]
        self.assertGreaterEqual(con["n_strategies_sampled"], 10)
        self.assertGreaterEqual(len(con["top_holdings"]), 5)

        ar = snap["arena"]
        self.assertGreaterEqual(len(ar["dates"]), 100)
        self.assertEqual(len(ar["strategies"]), 54)
        for st in ar["strategies"]:
            self.assertEqual(len(st["equity"]), len(ar["dates"]))
            self.assertEqual(len(st["dd"]), len(ar["dates"]))
            self.assertIsNotNone(st.get("rob_score"))
            self.assertIsNotNone(st.get("rob_grade"))
            self.assertIsNotNone(st.get("smart_sharpe"))
            self.assertIsNotNone(st.get("psr_0_pct"))

        # HTTP endpoints on Tornado app
        r_mp = self.fetch("/api/market-pulse", request_timeout=60)
        self.assertEqual(r_mp.code, 200)
        mp_data = json.loads(r_mp.body.decode("utf-8"))
        self.assertEqual(len(mp_data["arena"]["strategies"]), 54)

        r_nw = self.fetch("/api/market-pulse/news?topic=market&limit=10", request_timeout=30)
        self.assertEqual(r_nw.code, 200)
        nw_data = json.loads(r_nw.body.decode("utf-8"))
        self.assertIn("summary", nw_data)
        self.assertIn("items", nw_data)

    def test_32_alpha_regeneration_and_auto_replace(self) -> None:
        import pandas as pd
        import alpha_regen
        import database as db
        from data_loader import get_prices
        from strategies import STRATEGIES, run_custom_template

        # 1. Zero look-ahead check for new adaptive_regen_shield template
        univ = ["SPY", "QQQ", "EFA", "TLT", "GLD", "SHY"]
        px = get_prices(univ)
        cutoff = pd.Timestamp("2022-06-30")
        pert = px.copy()
        mask = pert.index > cutoff
        pert.loc[mask, :] = pert.loc[mask, :] * 1.45 + 5.0
        cfg = {"fast_days": 126, "slow_days": 252, "trend_sma": 180, "top_k": 3, "target_vol": 0.12}
        w1 = run_custom_template("adaptive_regen_shield", px, univ[:-1], cfg)
        w2 = run_custom_template("adaptive_regen_shield", pert, univ[:-1], cfg)
        max_diff = float((w1.loc[:cutoff] - w2.loc[:cutoff]).abs().max().max())
        self.assertLessEqual(max_diff, 1e-10)

        # 2. Direct 3-Stage Diagnosis & Self-Healing Simulation
        gtaa_cols = list(dict.fromkeys(STRATEGIES["gtaa"]["universe"] + ["SPY", "SHY"]))
        plan = alpha_regen.diagnose_strategy_regen("gtaa", prices=px if set(gtaa_cols).issubset(px.columns) else None, deep=True, max_candidates=6)
        self.assertIn(plan["primary_action"], {"RECALIBRATE", "REPLACE", "SYNTHESIZE", "KEEP"})
        self.assertGreaterEqual(len(plan["stage2_replacements"]), 2)
        self.assertGreaterEqual(len(plan["stage3_challengers"]), 3)
        self.assertIn("status", plan["stage1_recalibration"])

        saved = db.get_all_backtest_results()
        robs = db.get_all_robustness_results()
        heal = alpha_regen.simulate_self_healing_portfolio(saved, rob_map=robs, cost_bps=10.0)
        self.assertTrue(heal["computed"])
        self.assertGreaterEqual(len(heal["curves"]["dates"]), 30)
        self.assertIn("alpha_preserved", heal)

        # 3. HTTP endpoints (+ clean apply_params -> revert_params roundtrip)
        r_ov = self.fetch("/api/alpha-regen/overview", request_timeout=180)
        self.assertEqual(r_ov.code, 200)
        ov_data = json.loads(r_ov.body.decode("utf-8"))
        self.assertIn("self_healing", ov_data)
        self.assertIn("plans", ov_data)

        r_diag = self.fetch(
            "/api/alpha-regen/diagnose/gtaa",
            method="POST",
            body=json.dumps({"max_candidates": 6}),
            request_timeout=120,
        )
        self.assertEqual(r_diag.code, 200)
        diag_data = json.loads(r_diag.body.decode("utf-8"))
        self.assertTrue(diag_data["deep_scanned"])
        best_p = diag_data["stage1_recalibration"]["best_params"]

        orig_bt = db.get_backtest_result("gtaa")
        try:
            r_ap = self.fetch(
                "/api/alpha-regen/apply",
                method="POST",
                body=json.dumps({"action": "apply_params", "strategy_id": "gtaa", "params": best_p, "audit_robustness": False}),
                request_timeout=120,
            )
            self.assertEqual(r_ap.code, 200)
            ap_data = json.loads(r_ap.body.decode("utf-8"))
            self.assertTrue(ap_data["applied"])
            self.assertIsNotNone(db.get_strategy_param_override("gtaa"))
        finally:
            r_rv = self.fetch(
                "/api/alpha-regen/apply",
                method="POST",
                body=json.dumps({"action": "revert_params", "strategy_id": "gtaa"}),
                request_timeout=120,
            )
            self.assertEqual(r_rv.code, 200)
            self.assertIsNone(db.get_strategy_param_override("gtaa"))
            # Remove test audit log entries cleanly
            conn = db.get_connection()
            try:
                with conn:
                    conn.execute("DELETE FROM alpha_regen_history WHERE strategy_id = 'gtaa'")
            finally:
                conn.close()
            if orig_bt:
                db.save_backtest_result(
                    "gtaa", orig_bt["passed"], orig_bt["grade"], orig_bt["score"], orig_bt["max_score"],
                    orig_bt["metrics"], orig_bt["equity"], orig_bt["params"], orig_bt["cost_bps"], orig_bt["eval_start"],
                )


if __name__ == "__main__":
    unittest.main()
