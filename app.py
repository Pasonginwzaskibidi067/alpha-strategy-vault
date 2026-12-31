"""Tornado web server and REST API for AlphaVault Quant Lab."""

import argparse
import asyncio
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import time
from typing import Any, Optional
import urllib.error
from urllib.parse import quote_plus, unquote
import urllib.request

import tornado.ioloop
import tornado.web

import database as db
import portfolio_optimizer
import quant_firewall
import robustness_lab
import pandas as pd
from backtester import (
    get_strategy_metadata,
    reevaluate_saved_results,
    run_all_backtests,
    run_strategy_backtest,
)
from config import (
    BENCHMARK_ASSETS,
    BENCHMARK_TICKER,
    BRANCHES,
    BRANCH_MAP,
    DEFAULT_COST_BPS,
    DEFAULT_EVAL_START,
    DEFAULT_OOS_START,
    EXNESS_CONTRACT_SPECS,
    EXNESS_SYMBOL_MAP,
    PRICE_CACHE_PATH,
    RISK_FREE_TICKER,
    RISK_TIER_THRESHOLDS,
    RISK_TIERS,
    STATIC_DIR,
    STOCK_11SECTOR_UNIVERSE,
)
from data_loader import get_data_info, get_live_usdthb_rate, get_prices
from metrics import classify_risk_profile, compute_period_metrics, downsample_series, sanitize_json
import all_weather
import alpha_regen
import ai_trading_desk
import medsoopa_quant_lab
import global_free_intel
import institutional_flow_tracker
import base64
import frontier_quant_lab
import quantleak_desk_lab
import internet_frontier_desk
import mt5_report_analyzer
import mt5_alpha_recovery
import broker_planner
import clenow_adaptive
import exness_nexus
import exness_mt5_bots
import mt5_internet_lab
import cockpit_pure
import crisis_and_thai_lab
import event_risk_guard
import exness_trade_planner
import external_strategies
import global_rotation
import kelly_hyper_compounder
import live_cockpit
import market_pulse
import meta_strategy
import news_sentiment
from paper_harvester import search_open_access_papers
import quant_vi_compounder
import quantfinance_togo_lab
import quantpedia_lab
import quant_academy
import quant_expansion_lab
import rule_dsl_builder
from sec_fundamentals import get_known_splits_map
from strategies import CUSTOM_TEMPLATES, STRATEGIES
import sync_manager
import textbook_quant_lab
import velocity_surge
import webhook_alerts

EXECUTOR = ThreadPoolExecutor(max_workers=6)
INTERACTIVE_EXECUTOR = ThreadPoolExecutor(max_workers=4)
SYNC_EXECUTOR = ThreadPoolExecutor(max_workers=1)
_META_REPORT_CACHE: dict[str, Any] = {}
_ALL_WEATHER_CACHE: dict[str, Any] = {}
_EXNESS_NEXUS_CACHE: dict[str, Any] = {}
_CLENOW_ADAPTIVE_CACHE: dict[str, Any] = {}
_GLOBAL_ROTATION_CACHE: dict[str, Any] = {}
_KELLY_COMPOUNDER_CACHE: dict[str, Any] = {}
_QUANT_VI_CACHE: dict[str, Any] = {}
_TRACKER_CACHE: dict[str, Any] = {}
_EXNESS_PLANNER_CACHE: dict[str, Any] = {}
_MT5_BOTS_CACHE: dict[str, Any] = {}
_MARKET_PULSE_CACHE: dict[str, Any] = {}
_ALPHA_REGEN_CACHE: dict[str, Any] = {}
_ALPHA_CADENCE_CACHE: dict[str, Any] = {}
_PORT_OVERLAY_CACHE: dict[str, Any] = {}
_VELOCITY_SURGE_CACHE: dict[str, Any] = {}
_EXTERNAL_GAUNTLET_CACHE: dict[str, Any] = {}
_COCKPIT_CACHE: dict[str, Any] = {}
_FORWARD_TEST_CACHE: dict[str, Any] = {}
_EVENT_RISK_CACHE: dict[str, Any] = {}
_CRISIS_REPLAY_CACHE: dict[str, Any] = {}
_THAI_REALITY_CACHE: dict[str, Any] = {}
_DSL_PRESETS_CACHE: dict[str, Any] = {}
_QF_LAB_CACHE: dict[str, Any] = {}
_QP_SCREENER_CACHE: dict[str, Any] = {}
_QUANT_ACADEMY_CACHE: dict[str, Any] = {}
_TEXTBOOK_LAB_CACHE: dict[str, Any] = {}
_BLENDER_CACHE: dict[str, Any] = {}
_FACTOR_LAB_CACHE: dict[str, Any] = {}
_INTRADAY_CACHE: dict[str, Any] = {}
_SURV_DIGEST_CACHE: dict[str, Any] = {}
_AI_DESK_CACHE: dict[str, Any] = {}
_MEDSOOPA_CACHE: dict[str, Any] = {}
_GLOBAL_INTEL_CACHE: dict[str, Any] = {}
_WHALE_FLOWS_CACHE: dict[str, Any] = {}
_FRONTIER_QUANT_CACHE: dict[str, Any] = {}
_QUANTLEAK_DESK_CACHE: dict[str, Any] = {}
_SYS19_DESK_CACHE: dict[str, Any] = {}


def _invalidate_report_caches() -> None:
    _META_REPORT_CACHE.clear()
    _ALL_WEATHER_CACHE.clear()
    _EXNESS_NEXUS_CACHE.clear()
    _CLENOW_ADAPTIVE_CACHE.clear()
    _GLOBAL_ROTATION_CACHE.clear()
    _KELLY_COMPOUNDER_CACHE.clear()
    _QUANT_VI_CACHE.clear()
    _TRACKER_CACHE.clear()
    _EXNESS_PLANNER_CACHE.clear()
    _MT5_BOTS_CACHE.clear()
    _MARKET_PULSE_CACHE.clear()
    _ALPHA_REGEN_CACHE.clear()
    _ALPHA_CADENCE_CACHE.clear()
    _PORT_OVERLAY_CACHE.clear()
    _VELOCITY_SURGE_CACHE.clear()
    _EXTERNAL_GAUNTLET_CACHE.clear()
    _COCKPIT_CACHE.clear()
    _FORWARD_TEST_CACHE.clear()
    _EVENT_RISK_CACHE.clear()
    _CRISIS_REPLAY_CACHE.clear()
    _THAI_REALITY_CACHE.clear()
    _DSL_PRESETS_CACHE.clear()
    _QF_LAB_CACHE.clear()
    _QP_SCREENER_CACHE.clear()
    _QUANT_ACADEMY_CACHE.clear()
    _TEXTBOOK_LAB_CACHE.clear()
    _BLENDER_CACHE.clear()
    _FACTOR_LAB_CACHE.clear()
    _INTRADAY_CACHE.clear()
    _SURV_DIGEST_CACHE.clear()
    _AI_DESK_CACHE.clear()
    _MEDSOOPA_CACHE.clear()
    _GLOBAL_INTEL_CACHE.clear()
    _WHALE_FLOWS_CACHE.clear()
    _FRONTIER_QUANT_CACHE.clear()
    _QUANTLEAK_DESK_CACHE.clear()
    _SYS19_DESK_CACHE.clear()


sync_manager.register_post_sync_callback(_invalidate_report_caches)


def _slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")
    return slug[:36] or "custom_strategy"


def _merge_strategy_robustness(
    sid: str,
    bt: dict[str, Any],
    rob_map: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any] | None:
    """Merge persisted 5-pillar robustness audit from SQLite with backtest metrics."""
    bt_rob = (bt.get("metrics") or {}).get("robustness")
    persisted = rob_map.get(sid) if rob_map is not None else db.get_robustness_result(sid)
    if persisted and isinstance(persisted.get("payload"), dict):
        p_rob = persisted["payload"]
        bt_has_p = bool((bt_rob or {}).get("param_perturbation", {}).get("computed"))
        p_has_p = bool(p_rob.get("param_perturbation", {}).get("computed"))
        if not bt_rob or (p_has_p and not bt_has_p) or (str(persisted.get("updated_at", "")) >= str(bt.get("updated_at", ""))):
            return p_rob
    return bt_rob


def _build_robustness_leaderboard() -> dict[str, Any]:
    """Build ranked 5-pillar Robustness Leaderboard across all built-in + custom strategies."""
    saved_results = db.get_all_backtest_results()
    rob_map = db.get_all_robustness_results()
    custom_specs = {c["strategy_id"]: c for c in db.list_custom_strategies()}
    ordered_ids = list(STRATEGIES.keys()) + list(custom_specs.keys())

    items: list[dict[str, Any]] = []
    grade_counts = {"A+": 0, "A": 0, "B": 0, "C": 0, "D": 0, "F": 0}
    audited_with_param = 0
    pass_edge_count = 0
    pass_plateau_count = 0

    for sid in ordered_ids:
        meta = get_strategy_metadata(sid)
        bt = saved_results.get(sid)
        if not meta or not bt:
            continue
        rob = _merge_strategy_robustness(sid, bt, rob_map=rob_map) or {}
        sm = rob.get("summary") or {}
        qm = rob.get("quant_metrics") or {}
        mc = rob.get("mc_paths") or {}
        ed = rob.get("edge_test") or {}
        ex = rob.get("execution_stress") or {}
        rg = rob.get("regime_stability") or {}
        pp = rob.get("param_perturbation") or {}
        out_s = ex.get("outlier_stress") or {}

        score = float(sm.get("score") or 0.0)
        grade = str(sm.get("grade") or "F")
        if grade in grade_counts:
            grade_counts[grade] += 1
        has_p = bool(pp.get("computed"))
        if has_p:
            audited_with_param += 1
        if float(ed.get("alpha_p_value") or 1.0) <= 0.10:
            pass_edge_count += 1
        if has_p and float(pp.get("pct_retain_70") or 0.0) >= 60.0:
            pass_plateau_count += 1

        full = (bt.get("metrics") or {}).get("full") or {}
        items.append(
            {
                "id": sid,
                "name_en": meta["name_en"],
                "name_th": meta["name_th"],
                "branch_id": meta["branch_id"],
                "branch_name_th": BRANCH_MAP.get(meta["branch_id"], {}).get("name_th", ""),
                "passed": bool(bt.get("passed")),
                "sharpe": full.get("sharpe"),
                "cagr_pct": full.get("cagr_pct"),
                "max_drawdown_pct": full.get("max_drawdown_pct"),
                "robustness_score": score,
                "robustness_grade": grade,
                "pillar_scores": sm.get("pillar_scores") or {},
                "has_param_perturbation": has_p,
                "mc_cagr_p5": mc.get("cagr_p5"),
                "mc_cagr_p50": mc.get("cagr_p50"),
                "mc_dd_95_pct": mc.get("mdd_p95"),
                "mc_p_pos_cagr_pct": mc.get("prob_positive_cagr_pct"),
                "mc_prob_ruin_30_pct": mc.get("prob_ruin_30_pct"),
                "mc_n_paths": mc.get("n_paths"),
                "n_perm": ed.get("n_perm"),
                "psr_0_pct": ed.get("psr_0_pct"),
                "smart_sharpe": ed.get("smart_sharpe"),
                "sortino": qm.get("sortino"),
                "omega_ratio": qm.get("omega_ratio"),
                "tail_ratio": qm.get("tail_ratio"),
                "cvar_95_daily_pct": qm.get("cvar_95_daily_pct"),
                "half_kelly_x": qm.get("half_kelly_x"),
                "up_capture_pct": qm.get("up_capture_pct"),
                "down_capture_pct": qm.get("down_capture_pct"),
                "information_ratio": qm.get("information_ratio"),
                "edge_class": ed.get("edge_class"),
                "alpha_p_value": ed.get("alpha_p_value"),
                "timing_p_value": ed.get("timing_p_value"),
                "nw_t_stat": ed.get("nw_t_stat"),
                "param_retention_pct": pp.get("sharpe_retention_pct") if has_p else None,
                "param_plateau_pct": pp.get("pct_retain_70") if has_p else None,
                "param_cv": pp.get("param_cv") if has_p else None,
                "param_cliff_flag": bool(pp.get("cliff_flag")) if has_p else False,
                "param_n_samples": pp.get("n_samples", 0) if has_p else 0,
                "delay_t2_retention_pct": ex.get("delay_t2_retention_pct"),
                "breakeven_cost_bps": ex.get("breakeven_cost_bps"),
                "noise_retention_pct": ex.get("noise_retention_pct"),
                "ex_best_5d_sharpe": out_s.get("ex_best_5d_sharpe"),
                "min_jackknife_sharpe": rg.get("min_jackknife_sharpe"),
                "one_hit_wonder_flag": bool(rg.get("one_hit_wonder_flag")),
                "positive_years_pct": rg.get("positive_years_pct"),
                "updated_at": (rob_map.get(sid) or {}).get("updated_at") or bt.get("updated_at"),
            }
        )

    items.sort(key=lambda x: (x["robustness_score"], float(x["sharpe"] or -99.0)), reverse=True)
    avg_score = round(sum(x["robustness_score"] for x in items) / len(items), 1) if items else 0.0
    return sanitize_json(
        {
            "summary": {
                "total": len(items),
                "audited_with_param": audited_with_param,
                "avg_score": avg_score,
                "grade_counts": grade_counts,
                "pass_edge_count": pass_edge_count,
                "pass_plateau_count": pass_plateau_count,
            },
            "items": items,
        }
    )


def _build_overview_payload() -> dict[str, Any]:
    criteria = db.get_criteria()
    saved_results = db.get_all_backtest_results()
    rob_map = db.get_all_robustness_results()
    custom_specs = {c["strategy_id"]: c for c in db.list_custom_strategies()}
    data_info = get_data_info()

    # Compute SPY + Multi-Asset Benchmark Suite over the default evaluation period
    bench_summary = {
        "ticker": BENCHMARK_TICKER,
        "cagr_pct": 0.0,
        "sharpe": 0.0,
        "oos_sharpe": 0.0,
        "max_drawdown_pct": 0.0,
        "calmar": 0.0,
        "ann_vol_pct": 0.0,
    }
    benchmarks_list: list[dict[str, Any]] = []
    try:
        bench_tickers = [b["id"] for b in BENCHMARK_ASSETS]
        prices = get_prices(list(dict.fromkeys(bench_tickers + [RISK_FREE_TICKER])))
        eval_ts = prices.index[prices.index >= DEFAULT_EVAL_START][0]
        shy_r = prices[RISK_FREE_TICKER].pct_change().loc[eval_ts:].fillna(0.0)
        is_mask = shy_r.index < DEFAULT_OOS_START
        oos_mask = shy_r.index >= DEFAULT_OOS_START

        for bmeta in BENCHMARK_ASSETS:
            tid = bmeta["id"]
            if tid not in prices.columns:
                continue
            br = prices[tid].pct_change().loc[eval_ts:].fillna(0.0)
            bfull = compute_period_metrics(br, br, rf_ret=shy_r)
            bis = compute_period_metrics(br.loc[is_mask], br.loc[is_mask], rf_ret=shy_r.loc[is_mask])
            boos = compute_period_metrics(br.loc[oos_mask], br.loc[oos_mask], rf_ret=shy_r.loc[oos_mask])
            b_ds = downsample_series(br, br, max_points=380)
            b_dates = b_ds.get("dates", [])
            b_eq = b_ds.get("strategy_equity", [])
            b_dd = b_ds.get("strategy_dd", [])
            if len(b_eq) > 60:
                bstep = max(1, len(b_eq) // 60)
                sp_dates = b_dates[::bstep]
                sp_eq = b_eq[::bstep]
                if sp_dates[-1] != b_dates[-1]:
                    sp_dates.append(b_dates[-1])
                    sp_eq.append(b_eq[-1])
            else:
                sp_dates = b_dates
                sp_eq = b_eq

            b_entry = {
                "id": tid,
                "ticker": tid,
                "name": bmeta["name"],
                "short": bmeta["short"],
                "category": bmeta["category"],
                "color": bmeta["color"],
                "cagr_pct": bfull["cagr_pct"],
                "sharpe": bfull["sharpe"],
                "oos_sharpe": boos["sharpe"],
                "max_drawdown_pct": bfull["max_drawdown_pct"],
                "calmar": bfull["calmar"],
                "ann_vol_pct": bfull["ann_vol_pct"],
                "full": bfull,
                "in_sample": bis,
                "out_of_sample": boos,
                "dates": b_dates,
                "equity": b_eq,
                "dd": b_dd,
                "spark_dates": sp_dates,
                "spark_equity": sp_eq,
            }
            benchmarks_list.append(b_entry)
            if tid == BENCHMARK_TICKER:
                bench_summary = {
                    "ticker": tid,
                    "cagr_pct": bfull["cagr_pct"],
                    "sharpe": bfull["sharpe"],
                    "oos_sharpe": boos["sharpe"],
                    "max_drawdown_pct": bfull["max_drawdown_pct"],
                    "calmar": bfull["calmar"],
                    "ann_vol_pct": bfull["ann_vol_pct"],
                }
    except Exception:
        pass

    ordered_ids = list(STRATEGIES.keys()) + list(custom_specs.keys())
    items: list[dict[str, Any]] = []
    branch_counts = {b["id"]: {"passed": 0, "total": 0, "top_strategy": None, "top_sharpe": -999.0} for b in BRANCHES}

    for sid in ordered_ids:
        meta = get_strategy_metadata(sid)
        bt = saved_results.get(sid)
        if not meta or not bt:
            continue

        full = bt["metrics"].get("full", {})
        is_m = bt["metrics"].get("in_sample", {})
        oos = bt["metrics"].get("out_of_sample", {})
        ev = bt["metrics"].get("evaluation", {})
        fw = bt["metrics"].get("firewall", {}) or {}
        dec = bt["metrics"].get("alpha_decay", {}) or {}
        ls_stats = bt["metrics"].get("long_short_stats") or {}
        eq = bt.get("equity", {})

        # Downsample sparkline to ~60 points for ultra-fast SVG rendering
        eq_dates = eq.get("dates", [])
        s_eq = eq.get("strategy_equity", [])
        b_eq = eq.get("benchmark_equity", [])
        if len(s_eq) > 60:
            step = max(1, len(s_eq) // 60)
            spark_dates = eq_dates[::step] if len(eq_dates) == len(s_eq) else []
            spark_strat = s_eq[::step]
            spark_bench = b_eq[::step]
            if spark_strat[-1] != s_eq[-1]:
                if len(eq_dates) == len(s_eq):
                    spark_dates.append(eq_dates[-1])
                spark_strat.append(s_eq[-1])
                spark_bench.append(b_eq[-1])
        else:
            spark_dates = eq_dates
            spark_strat = s_eq
            spark_bench = b_eq

        b_id = meta["branch_id"]
        if b_id in branch_counts:
            branch_counts[b_id]["total"] += 1
            if bt["passed"]:
                branch_counts[b_id]["passed"] += 1
            sh_val = float(full.get("sharpe") or 0.0)
            if sh_val > branch_counts[b_id]["top_sharpe"]:
                branch_counts[b_id]["top_sharpe"] = sh_val
                branch_counts[b_id]["top_strategy"] = meta["name_en"]

        rp = classify_risk_profile(full, oos, ev)
        rob = _merge_strategy_robustness(sid, bt, rob_map=rob_map) or {}
        rob_sm = rob.get("summary") or {}
        rob_mc = rob.get("mc_paths") or {}
        rob_ed = rob.get("edge_test") or {}
        rob_ex = rob.get("execution_stress") or {}
        rob_pp = rob.get("param_perturbation") or {}

        items.append(
            {
                "id": sid,
                "name_en": meta["name_en"],
                "name_th": meta["name_th"],
                "branch_id": b_id,
                "branch_name_th": BRANCH_MAP.get(b_id, {}).get("name_th", ""),
                "branch_color": BRANCH_MAP.get(b_id, {}).get("color", "#38bdf8"),
                "is_custom": meta["is_custom"],
                "universe": meta["universe"],
                "paper": meta["paper"],
                "intuition_th": meta["how_it_works"]["intuition_th"],
                "rebalance_freq_th": meta["how_it_works"]["rebalance_freq_th"],
                "passed": bt["passed"],
                "grade": bt["grade"],
                "score": bt["score"],
                "max_score": bt["max_score"],
                "evaluation": ev,
                "full": full,
                "in_sample": is_m,
                "out_of_sample": oos,
                "latest_weights": bt["metrics"].get("latest_weights", []),
                "dsr": (fw.get("dsr") or {}).get("dsr"),
                "passed_dsr": (fw.get("dsr") or {}).get("passed_dsr"),
                "dd_95_pct": (fw.get("bootstrap") or {}).get("dd_95_pct"),
                "wfer": (fw.get("wfer") or {}).get("wfer"),
                "firewall_score": fw.get("firewall_score"),
                "decay_tier": dec.get("tier", "GREEN"),
                "recommended_size_pct": dec.get("recommended_size_pct", 100),
                "robustness_score": rob_sm.get("score"),
                "robustness_grade": rob_sm.get("grade"),
                "has_param_perturbation": bool(rob_pp.get("computed")),
                "mc_p_pos_cagr_pct": rob_mc.get("prob_positive_cagr_pct"),
                "mc_dd_95_pct": rob_mc.get("mdd_p95"),
                "edge_p_value": rob_ed.get("alpha_p_value"),
                "timing_p_value": rob_ed.get("timing_p_value"),
                "param_retention_pct": rob_pp.get("sharpe_retention_pct") if rob_pp.get("computed") else None,
                "param_plateau_pct": rob_pp.get("pct_retain_70") if rob_pp.get("computed") else None,
                "delay_t2_retention_pct": rob_ex.get("delay_t2_retention_pct"),
                "is_bidirectional": bool(ls_stats.get("is_bidirectional", False)),
                "long_short_stats": ls_stats,
                "risk_profile": rp,
                "sparkline": {"dates": spark_dates, "strategy": spark_strat, "benchmark": spark_bench},
                "cost_bps": bt["cost_bps"],
                "eval_start": bt["eval_start"],
                "updated_at": bt["updated_at"],
            }
        )

    branches_enriched = []
    for b in BRANCHES:
        bc = branch_counts[b["id"]]
        branches_enriched.append(
            {
                **b,
                "passed_count": bc["passed"],
                "total_count": bc["total"],
                "top_strategy": bc["top_strategy"],
            }
        )

    risk_tiers_enriched = []
    for t in RISK_TIERS:
        t_items = [x for x in items if (x.get("risk_profile") or {}).get("tier_id") == t["id"]]
        t_cnt = len(t_items)
        t_passed = sum(1 for x in t_items if x["passed"])
        t_rescued = sum(1 for x in t_items if (x.get("risk_profile") or {}).get("is_rescued"))
        t_hi_cagr = sum(1 for x in t_items if float(x["full"].get("cagr_pct") or 0.0) >= 6.0)
        top_t = max(t_items, key=lambda x: float(x["full"].get("cagr_pct") or -99.0), default=None)
        risk_tiers_enriched.append(
            {
                **t,
                "count": t_cnt,
                "passed_count": t_passed,
                "rescued_count": t_rescued,
                "high_cagr_count": t_hi_cagr,
                "avg_cagr_pct": round(sum(float(x["full"].get("cagr_pct") or 0.0) for x in t_items) / t_cnt, 2) if t_cnt else 0.0,
                "avg_vol_pct": round(sum(float(x["full"].get("ann_vol_pct") or 0.0) for x in t_items) / t_cnt, 2) if t_cnt else 0.0,
                "avg_max_dd_pct": round(sum(float(x["full"].get("max_drawdown_pct") or 0.0) for x in t_items) / t_cnt, 2) if t_cnt else 0.0,
                "avg_sharpe": round(sum(float(x["full"].get("sharpe") or 0.0) for x in t_items) / t_cnt, 2) if t_cnt else 0.0,
                "top_strategy": top_t["name_en"] if top_t else "-",
                "top_cagr_pct": float(top_t["full"].get("cagr_pct") or 0.0) if top_t else 0.0,
            }
        )

    passed_items = [x for x in items if x["passed"]]
    rescued_items = [x for x in items if (x.get("risk_profile") or {}).get("is_rescued")]
    hi_dd_rescued_cnt = sum(
        1 for x in rescued_items if (x.get("risk_profile") or {}).get("rescue_category") == "HIGH_RETURN_DD_REJECT"
    )
    near_miss_cnt = sum(
        1 for x in rescued_items if (x.get("risk_profile") or {}).get("rescue_category") == "NEAR_MISS_QUALITY"
    )
    avg_stock_sharpe = (
        round(sum(x["full"].get("sharpe", 0.0) for x in passed_items) / len(passed_items), 2)
        if passed_items
        else 0.0
    )
    top_sharpe_item = max(items, key=lambda x: x["full"].get("sharpe", -99), default=None)
    best_dd_item = max(items, key=lambda x: x["full"].get("max_drawdown_pct", -100), default=None)

    return sanitize_json(
        {
            "summary": {
                "total_tested": len(items),
                "passed_count": len(passed_items),
                "failed_count": len(items) - len(passed_items),
                "rescued_count": len(rescued_items),
                "high_return_dd_reject_count": hi_dd_rescued_cnt,
                "near_miss_count": near_miss_cnt,
                "avg_stock_sharpe": avg_stock_sharpe,
                "top_sharpe_strategy": top_sharpe_item["name_en"] if top_sharpe_item else "-",
                "top_sharpe_value": top_sharpe_item["full"]["sharpe"] if top_sharpe_item else 0.0,
                "best_dd_strategy": best_dd_item["name_en"] if best_dd_item else "-",
                "best_dd_value": best_dd_item["full"]["max_drawdown_pct"] if best_dd_item else 0.0,
            },
            "benchmark": bench_summary,
            "benchmarks": benchmarks_list,
            "criteria": criteria,
            "data_info": data_info,
            "branches": branches_enriched,
            "risk_tiers": risk_tiers_enriched,
            "risk_tier_thresholds": RISK_TIER_THRESHOLDS,
            "custom_templates": CUSTOM_TEMPLATES,
            "strategies": items,
        }
    )


def _build_governance_summary() -> dict[str, Any]:
    saved_results = db.get_all_backtest_results()
    custom_specs = {c["strategy_id"]: c for c in db.list_custom_strategies()}
    trial_stats = db.get_trial_stats()
    ordered_ids = list(STRATEGIES.keys()) + list(custom_specs.keys())

    counts = {"GREEN": 0, "YELLOW": 0, "RED": 0}
    rows: list[dict[str, Any]] = []

    for sid in ordered_ids:
        meta = get_strategy_metadata(sid)
        bt = saved_results.get(sid)
        if not meta or not bt:
            continue
        metrics = bt.get("metrics", {})
        full = metrics.get("full", {})
        oos = metrics.get("out_of_sample", {})
        fw = metrics.get("firewall", {}) or {}
        dec = metrics.get("alpha_decay", {}) or {}
        cusum = dec.get("cusum") or {}
        sprt = dec.get("sprt") or {}
        bocpd = dec.get("bocpd") or {}
        dsr_obj = fw.get("dsr") or {}
        boot_obj = fw.get("bootstrap") or {}
        wfer_obj = fw.get("wfer") or {}
        wfm_obj = fw.get("wfm_matrix") or {}
        forensic = dec.get("forensic_audit_th") or {}

        tier = str(dec.get("tier") or "GREEN").upper()
        if tier not in counts:
            tier = "GREEN"
        counts[tier] += 1

        rows.append(
            {
                "id": sid,
                "name_en": meta["name_en"],
                "name_th": meta["name_th"],
                "branch_id": meta["branch_id"],
                "branch_name_th": BRANCH_MAP.get(meta["branch_id"], {}).get("name_th", ""),
                "passed": bt["passed"],
                "grade": bt["grade"],
                "sharpe": full.get("sharpe"),
                "oos_sharpe": oos.get("sharpe"),
                "cagr_pct": full.get("cagr_pct"),
                "max_drawdown_pct": full.get("max_drawdown_pct"),
                "tier": tier,
                "recommended_size_pct": dec.get("recommended_size_pct", 100),
                "current_cusum": cusum.get("current_cusum"),
                "cusum_warn": bool(cusum.get("breach_warn", False)),
                "cusum_kill": bool(cusum.get("breach_kill", False)),
                "sprt_status": sprt.get("status", "MONITORING"),
                "sprt_llr": sprt.get("current_llr"),
                "bocpd_changepoint": bool(bocpd.get("recent_changepoint", False)),
                "bocpd_cp_prob": bocpd.get("latest_cp_prob"),
                "bocpd_expected_run_weeks": bocpd.get("latest_expected_run_weeks"),
                "dsr": dsr_obj.get("dsr"),
                "dsr_luck_pct": dsr_obj.get("luck_probability_pct"),
                "passed_dsr": bool(dsr_obj.get("passed_dsr", False)),
                "dd_95_pct": boot_obj.get("dd_95_pct"),
                "dd_99_pct": boot_obj.get("dd_99_pct"),
                "wfer": wfer_obj.get("wfer"),
                "wfm_pct_positive": wfm_obj.get("pct_positive_oos"),
                "wfm_n_windows": wfm_obj.get("n_windows"),
                "wfm_grade": wfm_obj.get("consistency_grade"),
                "firewall_score": fw.get("firewall_score"),
                "triggers_th": dec.get("triggers_th") or [],
                "verdict_label": forensic.get("verdict_label", "NORMAL"),
                "verdict_th": forensic.get("verdict_th", ""),
            }
        )

    return sanitize_json(
        {
            "counts": {
                "GREEN": counts["GREEN"],
                "YELLOW": counts["YELLOW"],
                "RED": counts["RED"],
                "total": len(rows),
            },
            "trial_ledger": {
                "total_trials": trial_stats.get("total_trials", 0),
                "sharpe_var": trial_stats.get("sharpe_var", 0.0),
            },
            "strategies": rows,
        }
    )


class BaseAPIHandler(tornado.web.RequestHandler):
    def set_default_headers(self) -> None:
        self.set_header("Content-Type", "application/json; charset=utf-8")
        self.set_header("Cache-Control", "no-store")

    def write_json(self, payload: Any, status: int = 200) -> None:
        self.set_status(status)
        self.write(json.dumps(sanitize_json(payload), ensure_ascii=False, allow_nan=False))

    def parse_json_body(self) -> dict[str, Any]:
        if not self.request.body:
            return {}
        try:
            return json.loads(self.request.body.decode("utf-8"))
        except Exception as exc:
            raise tornado.web.HTTPError(400, reason=f"Invalid JSON body: {exc}")

    def write_error(self, status_code: int, **kwargs: Any) -> None:
        exc_info = kwargs.get("exc_info")
        msg = self._reason
        if exc_info and len(exc_info) >= 2 and exc_info[1]:
            msg = str(exc_info[1])
        self.set_header("Content-Type", "application/json; charset=utf-8")
        self.set_status(status_code)
        self.finish(json.dumps({"error": msg, "status": status_code}, ensure_ascii=False))


class NoCacheStaticFileHandler(tornado.web.StaticFileHandler):
    def set_extra_headers(self, path: str) -> None:
        self.set_header("Cache-Control", "no-store, no-cache, must-revalidate, max-age=0")


class IndexHandler(tornado.web.RequestHandler):
    def get(self) -> None:
        index_file = STATIC_DIR / "index.html"
        css_ver = int((STATIC_DIR / "styles.css").stat().st_mtime) if (STATIC_DIR / "styles.css").exists() else 1
        js_ver = int((STATIC_DIR / "app.js").stat().st_mtime) if (STATIC_DIR / "app.js").exists() else 1
        gl_ver = int((STATIC_DIR / "system_glossary.js").stat().st_mtime) if (STATIC_DIR / "system_glossary.js").exists() else js_ver
        sg_ver = int((STATIC_DIR / "system_guide.js").stat().st_mtime) if (STATIC_DIR / "system_guide.js").exists() else js_ver
        mil_ver = int((STATIC_DIR / "mt5_internet_lab.js").stat().st_mtime) if (STATIC_DIR / "mt5_internet_lab.js").exists() else js_ver
        html = index_file.read_text(encoding="utf-8")
        html = html.replace('href="/static/styles.css"', f'href="/static/styles.css?v={css_ver}"')
        html = html.replace('src="/static/app.js"', f'src="/static/app.js?v={js_ver}"')
        html = html.replace('src="/static/system_glossary.js"', f'src="/static/system_glossary.js?v={gl_ver}"')
        html = html.replace('src="/static/system_guide.js"', f'src="/static/system_guide.js?v={sg_ver}"')
        html = html.replace('src="/static/mt5_internet_lab.js"', f'src="/static/mt5_internet_lab.js?v={mil_ver}"')
        self.set_header("Content-Type", "text/html; charset=utf-8")
        self.set_header("Cache-Control", "no-store, no-cache, must-revalidate, max-age=0")
        self.write(html)


class FaviconHandler(tornado.web.RequestHandler):
    def get(self) -> None:
        self.set_status(204)


class OverviewHandler(BaseAPIHandler):
    async def get(self) -> None:
        loop = asyncio.get_running_loop()
        payload = await loop.run_in_executor(EXECUTOR, _build_overview_payload)
        self.write_json(payload)


class RiskTiersHandler(BaseAPIHandler):
    async def get(self) -> None:
        loop = asyncio.get_running_loop()

        def _work() -> dict[str, Any]:
            ov = _build_overview_payload()
            strats = ov.get("strategies", [])
            tiers_out = []
            for t in ov.get("risk_tiers", []):
                t_strats = [s for s in strats if (s.get("risk_profile") or {}).get("tier_id") == t["id"]]
                t_strats.sort(key=lambda s: float(s["full"].get("cagr_pct") or -99.0), reverse=True)
                tiers_out.append({**t, "strategies": t_strats})
            rescued = [s for s in strats if (s.get("risk_profile") or {}).get("is_rescued")]
            rescued.sort(key=lambda s: float(s["full"].get("cagr_pct") or -99.0), reverse=True)
            return sanitize_json(
                {
                    "thresholds": ov.get("risk_tier_thresholds", RISK_TIER_THRESHOLDS),
                    "summary": ov.get("summary", {}),
                    "tiers": tiers_out,
                    "rescued_strategies": rescued,
                }
            )

        payload = await loop.run_in_executor(EXECUTOR, _work)
        self.write_json(payload)


class StrategyDetailHandler(BaseAPIHandler):
    async def get(self, strategy_id: str) -> None:
        sid = unquote(strategy_id)
        meta = get_strategy_metadata(sid)
        if not meta:
            self.write_json({"error": f"Strategy '{sid}' not found"}, status=404)
            return
        bt = db.get_backtest_result(sid)
        if not bt:
            loop = asyncio.get_running_loop()
            req_tickers = list(dict.fromkeys(list(meta["universe"]) + [BENCHMARK_TICKER, RISK_FREE_TICKER]))
            prices = await loop.run_in_executor(EXECUTOR, lambda: get_prices(req_tickers))
            bt_run = await loop.run_in_executor(EXECUTOR, lambda: run_strategy_backtest(sid, prices))
            ev = bt_run["evaluation"]
            db.save_backtest_result(
                sid, ev["passed"], ev["grade"], ev["score"], ev["max_score"],
                bt_run["metrics"], bt_run["equity"], bt_run["params"],
                bt_run["cost_bps"], bt_run["eval_start"],
            )
            bt = db.get_backtest_result(sid)

        merged_rob = _merge_strategy_robustness(sid, bt)
        if merged_rob is None:
            loop = asyncio.get_running_loop()
            req_tickers = list(dict.fromkeys(list(meta["universe"]) + [BENCHMARK_TICKER, RISK_FREE_TICKER]))
            prices = await loop.run_in_executor(EXECUTOR, lambda: get_prices(req_tickers))
            bt_run = await loop.run_in_executor(
                EXECUTOR,
                lambda: run_strategy_backtest(
                    sid, prices, params=bt.get("params"), cost_bps=bt.get("cost_bps", DEFAULT_COST_BPS), eval_start=bt.get("eval_start", DEFAULT_EVAL_START), trial_source="lazy_rob"
                ),
            )
            merged_rob = (bt_run.get("metrics") or {}).get("robustness")
        if merged_rob is not None:
            bt["metrics"]["robustness"] = merged_rob

        rp = classify_risk_profile(
            bt["metrics"].get("full", {}),
            bt["metrics"].get("out_of_sample", {}),
            bt["metrics"].get("evaluation", {}),
        )
        self.write_json(
            {
                "meta": meta,
                "criteria": db.get_criteria(),
                "backtest": bt,
                "risk_profile": rp,
            }
        )


class StrategySimulateHandler(BaseAPIHandler):
    async def post(self, strategy_id: str) -> None:
        sid = unquote(strategy_id)
        meta = get_strategy_metadata(sid)
        if not meta:
            self.write_json({"error": f"Strategy '{sid}' not found"}, status=404)
            return

        body = self.parse_json_body()
        params = body.get("params") or {}
        cost_bps = float(body.get("cost_bps", DEFAULT_COST_BPS))
        eval_start = str(body.get("eval_start", DEFAULT_EVAL_START))
        save_flag = bool(body.get("save", False))

        loop = asyncio.get_running_loop()

        def _work() -> dict[str, Any]:
            req_tickers = list(dict.fromkeys(list(meta["universe"]) + [BENCHMARK_TICKER, RISK_FREE_TICKER]))
            prices = get_prices(req_tickers)
            res = run_strategy_backtest(
                sid,
                prices,
                params=params,
                cost_bps=cost_bps,
                eval_start=eval_start,
                trial_source="simulate",
            )
            if save_flag:
                ev = res["evaluation"]
                db.save_backtest_result(
                    sid, ev["passed"], ev["grade"], ev["score"], ev["max_score"],
                    res["metrics"], res["equity"], res["params"],
                    res["cost_bps"], res["eval_start"],
                )
            return res

        res = await loop.run_in_executor(INTERACTIVE_EXECUTOR, _work)
        self.write_json(res)


class StrategyFirewallAuditHandler(BaseAPIHandler):
    async def post(self, strategy_id: str) -> None:
        sid = unquote(strategy_id)
        meta = get_strategy_metadata(sid)
        if not meta:
            self.write_json({"error": f"Strategy '{sid}' not found"}, status=404)
            return

        body = self.parse_json_body()
        cost_bps = float(body.get("cost_bps", DEFAULT_COST_BPS))
        eval_start = str(body.get("eval_start", DEFAULT_EVAL_START))
        n_blocks = int(body.get("n_blocks", 8))
        embargo_days = int(body.get("embargo_days", 10))

        loop = asyncio.get_running_loop()

        def _work() -> dict[str, Any]:
            tickers = list(dict.fromkeys(list(meta["universe"]) + [BENCHMARK_TICKER, RISK_FREE_TICKER]))
            prices = get_prices(tickers)
            return quant_firewall.run_cpcv_pbo_audit(
                sid,
                prices,
                cost_bps=cost_bps,
                eval_start=eval_start,
                n_blocks=n_blocks,
                embargo_days=embargo_days,
            )

        try:
            audit = await loop.run_in_executor(INTERACTIVE_EXECUTOR, _work)
            self.write_json(audit)
        except Exception as exc:
            self.write_json({"error": str(exc)}, status=400)


class StrategyRobustnessHandler(BaseAPIHandler):
    async def post(self, strategy_id: str) -> None:
        sid = unquote(strategy_id)
        meta = get_strategy_metadata(sid)
        if not meta:
            self.write_json({"error": f"Strategy '{sid}' not found"}, status=404)
            return

        body = self.parse_json_body()
        params = body.get("params")
        cost_bps = float(body.get("cost_bps", DEFAULT_COST_BPS))
        eval_start = str(body.get("eval_start", DEFAULT_EVAL_START))
        n_mc_paths = int(body.get("n_mc_paths", 5000))
        n_perm = int(body.get("n_perm", 1000))
        n_noise_paths = int(body.get("n_noise_paths", 1000))
        n_param_samples = int(body.get("n_param_samples", 20))
        jitter_pct = float(body.get("jitter_pct", 0.25))
        avg_block_len = int(body.get("avg_block_len", 10))
        save_flag = bool(body.get("save", True))

        loop = asyncio.get_running_loop()

        def _work() -> dict[str, Any]:
            tickers = list(dict.fromkeys(list(meta["universe"]) + [BENCHMARK_TICKER, RISK_FREE_TICKER]))
            prices = get_prices(tickers)
            res = robustness_lab.run_full_robustness_audit(
                strategy_id=sid,
                prices=prices,
                params=params,
                cost_bps=cost_bps,
                eval_start=eval_start,
                n_mc_paths=n_mc_paths,
                n_perm=n_perm,
                n_noise_paths=n_noise_paths,
                n_param_samples=n_param_samples,
                jitter_pct=jitter_pct,
                avg_block_len=avg_block_len,
            )
            if save_flag and not params:
                db.save_robustness_result(sid, res, cost_bps=cost_bps, eval_start=res.get("eval_start", eval_start))
            return res

        try:
            audit = await loop.run_in_executor(INTERACTIVE_EXECUTOR, _work)
            self.write_json(audit)
        except Exception as exc:
            self.write_json({"error": str(exc)}, status=400)


class RobustnessLeaderboardHandler(BaseAPIHandler):
    async def get(self) -> None:
        loop = asyncio.get_running_loop()
        payload = await loop.run_in_executor(EXECUTOR, _build_robustness_leaderboard)
        self.write_json(payload)


class RobustnessRunAllHandler(BaseAPIHandler):
    async def post(self) -> None:
        body = self.parse_json_body()
        n_mc_paths = int(body.get("n_mc_paths", 5000))
        n_perm = int(body.get("n_perm", 1000))
        n_noise_paths = int(body.get("n_noise_paths", 1000))
        n_param_samples = int(body.get("n_param_samples", 14))
        jitter_pct = float(body.get("jitter_pct", 0.25))
        loop = asyncio.get_running_loop()

        def _work() -> dict[str, Any]:
            robustness_lab.run_all_robustness_audits(
                n_mc_paths=n_mc_paths,
                n_perm=n_perm,
                n_noise_paths=n_noise_paths,
                n_param_samples=n_param_samples,
                jitter_pct=jitter_pct,
                max_workers=4,
                verbose=False,
            )
            sync_manager.bump_data_version(mark_backtest=False)
            return _build_robustness_leaderboard()

        try:
            payload = await loop.run_in_executor(SYNC_EXECUTOR, _work)
            self.write_json(payload)
        except Exception as exc:
            self.write_json({"error": str(exc)}, status=500)


class GovernanceSummaryHandler(BaseAPIHandler):
    async def get(self) -> None:
        loop = asyncio.get_running_loop()
        payload = await loop.run_in_executor(EXECUTOR, _build_governance_summary)
        self.write_json(payload)


class PortfolioBuildHandler(BaseAPIHandler):
    async def post(self) -> None:
        body = self.parse_json_body()
        raw_ids = body.get("strategy_ids")
        if not raw_ids:
            saved = db.get_all_backtest_results()
            raw_ids = [sid for sid in STRATEGIES.keys() if saved.get(sid, {}).get("passed")]
            if len(raw_ids) < 2:
                raw_ids = list(STRATEGIES.keys())[:4]

        strategy_ids = [str(s).strip() for s in raw_ids if str(s).strip() in STRATEGIES]
        if len(strategy_ids) < 1:
            self.write_json({"error": "Select at least 1 valid built-in strategy_id"}, status=400)
            return

        method = str(body.get("method", "hrp")).strip().lower()
        if method not in ("hrp", "inverse_vol", "equal"):
            method = "hrp"
        target_vol = float(body.get("target_vol", 0.12))
        if target_vol > 1.5:
            target_vol = target_vol / 100.0
        kelly_fraction = float(body.get("kelly_fraction", 0.50))
        inertia_buffer = float(body.get("inertia_buffer", 0.10))
        if inertia_buffer > 1.0:
            inertia_buffer = inertia_buffer / 100.0
        cost_bps = float(body.get("cost_bps", DEFAULT_COST_BPS))
        eval_start = str(body.get("eval_start", DEFAULT_EVAL_START))
        oos_start = str(body.get("oos_start", DEFAULT_OOS_START))

        loop = asyncio.get_running_loop()

        def _work() -> dict[str, Any]:
            tickers_set = {BENCHMARK_TICKER, RISK_FREE_TICKER}
            tickers_set.update(portfolio_optimizer.PORTFOLIO_BENCHMARK_TICKERS)
            for sid in strategy_ids:
                for t in STRATEGIES[sid]["universe"]:
                    tickers_set.add(t)
            prices = get_prices(sorted(tickers_set))
            return portfolio_optimizer.build_multi_strategy_portfolio(
                strategy_ids=strategy_ids,
                prices=prices,
                method=method,
                target_vol=target_vol,
                kelly_fraction=kelly_fraction,
                inertia_buffer=inertia_buffer,
                cost_bps=cost_bps,
                eval_start=eval_start,
                oos_start=oos_start,
            )

        try:
            res = await loop.run_in_executor(EXECUTOR, _work)
            self.write_json(res)
        except Exception as exc:
            self.write_json({"error": str(exc)}, status=400)


class MetaStrategyReportHandler(BaseAPIHandler):
    async def get(self) -> None:
        force = self.get_argument("refresh", "0") == "1"
        if not force and "default" in _META_REPORT_CACHE:
            self.write_json(_META_REPORT_CACHE["default"])
            return

        loop = asyncio.get_running_loop()

        def _work() -> dict[str, Any]:
            prices = get_prices(STRATEGIES["omni_all_regime_meta"]["universe"])
            rep = meta_strategy.build_meta_strategy_report(prices)
            _META_REPORT_CACHE["default"] = rep
            return rep

        rep = await loop.run_in_executor(EXECUTOR, _work)
        self.write_json(rep)


class ExnessNexusReportHandler(BaseAPIHandler):
    async def get(self) -> None:
        force = self.get_argument("refresh", "0") == "1"
        if not force and "default" in _EXNESS_NEXUS_CACHE:
            self.write_json(_EXNESS_NEXUS_CACHE["default"])
            return

        loop = asyncio.get_running_loop()

        def _work() -> dict[str, Any]:
            prices = get_prices(STRATEGIES["ai_exness_uncorr_nexus_ls"]["universe"])
            rep = exness_nexus.build_exness_nexus_report(prices)
            _EXNESS_NEXUS_CACHE["default"] = rep
            return rep

        rep = await loop.run_in_executor(EXECUTOR, _work)
        self.write_json(rep)


class MetaStrategySimulateHandler(BaseAPIHandler):
    async def post(self) -> None:
        body = self.parse_json_body()
        params = {}
        for k in ["target_vol", "regime_tilt_strength", "inertia_buf", "dd_ladder_trigger", "max_exposure"]:
            if k in body and body[k] is not None:
                val = float(body[k])
                if k in ("target_vol", "inertia_buf") and val > 1.0:
                    val = val / 100.0
                params[k] = val
        cost_bps = float(body.get("cost_bps", DEFAULT_COST_BPS))

        loop = asyncio.get_running_loop()

        def _work() -> dict[str, Any]:
            prices = get_prices(STRATEGIES["omni_all_regime_meta"]["universe"])
            return meta_strategy.build_meta_strategy_report(prices, params=params, cost_bps=cost_bps)

        try:
            rep = await loop.run_in_executor(EXECUTOR, _work)
            self.write_json(rep)
        except Exception as exc:
            self.write_json({"error": str(exc)}, status=400)


class AllWeatherReportHandler(BaseAPIHandler):
    async def get(self) -> None:
        force = self.get_argument("refresh", "0") == "1"
        if not force and "default" in _ALL_WEATHER_CACHE:
            self.write_json(_ALL_WEATHER_CACHE["default"])
            return

        loop = asyncio.get_running_loop()

        def _work() -> dict[str, Any]:
            prices = get_prices(all_weather.ALL_WEATHER_UNIVERSE)
            rep = all_weather.build_all_weather_report(prices)
            _ALL_WEATHER_CACHE["default"] = rep
            return rep

        rep = await loop.run_in_executor(EXECUTOR, _work)
        self.write_json(rep)


class ExnessNexusReportHandler(BaseAPIHandler):
    async def get(self) -> None:
        force = self.get_argument("refresh", "0") == "1"
        if not force and "default" in _EXNESS_NEXUS_CACHE:
            self.write_json(_EXNESS_NEXUS_CACHE["default"])
            return

        loop = asyncio.get_running_loop()

        def _work() -> dict[str, Any]:
            prices = get_prices(STRATEGIES["ai_exness_uncorr_nexus_ls"]["universe"])
            rep = exness_nexus.build_exness_nexus_report(prices)
            _EXNESS_NEXUS_CACHE["default"] = rep
            return rep

        rep = await loop.run_in_executor(EXECUTOR, _work)
        self.write_json(rep)


class ClenowAdaptiveReportHandler(BaseAPIHandler):
    async def get(self) -> None:
        force = self.get_argument("refresh", "0") == "1"
        if not force and "default" in _CLENOW_ADAPTIVE_CACHE:
            self.write_json(_CLENOW_ADAPTIVE_CACHE["default"])
            return

        loop = asyncio.get_running_loop()

        def _work() -> dict[str, Any]:
            prices = get_prices(clenow_adaptive.CLENOW_ADAPTIVE_UNIVERSE)
            rep = clenow_adaptive.build_clenow_adaptive_report(prices, include_stress=True)
            _CLENOW_ADAPTIVE_CACHE["default"] = rep
            return rep

        rep = await loop.run_in_executor(EXECUTOR, _work)
        self.write_json(rep)


class ClenowAdaptiveSimulateHandler(BaseAPIHandler):
    async def post(self) -> None:
        body = self.parse_json_body()
        params: dict[str, Any] = {}
        for k in ["slope_window", "top_k", "max_per_sector", "min_listing_days"]:
            if k in body and body[k] is not None:
                params[k] = int(body[k])
        for k in ["target_vol", "demote_dd_hard", "demote_dd_soft", "circuit_stop", "downside_gap_limit"]:
            if k in body and body[k] is not None:
                v = float(body[k])
                if k == "target_vol" and v > 1.0:
                    v = v / 100.0
                elif k in ("demote_dd_hard", "demote_dd_soft", "circuit_stop", "downside_gap_limit"):
                    if v > 1.0:
                        v = -abs(v) / 100.0
                    elif v < -1.0:
                        v = v / 100.0
                params[k] = v
        cost_bps = float(body.get("cost_bps", DEFAULT_COST_BPS))
        include_stress = bool(body.get("include_stress", True))

        loop = asyncio.get_running_loop()

        def _work() -> dict[str, Any]:
            prices = get_prices(clenow_adaptive.CLENOW_ADAPTIVE_UNIVERSE)
            return clenow_adaptive.build_clenow_adaptive_report(
                prices,
                params=params,
                cost_bps=cost_bps,
                include_stress=include_stress,
            )

        try:
            rep = await loop.run_in_executor(EXECUTOR, _work)
            self.write_json(rep)
        except Exception as exc:
            self.write_json({"error": str(exc)}, status=400)


class GlobalRotationReportHandler(BaseAPIHandler):
    async def get(self) -> None:
        force = self.get_argument("refresh", "0") == "1"
        if not force and "default" in _GLOBAL_ROTATION_CACHE:
            self.write_json(_GLOBAL_ROTATION_CACHE["default"])
            return

        loop = asyncio.get_running_loop()

        def _work() -> dict[str, Any]:
            prices = get_prices(STRATEGIES["global_multi_asset_btc_rot"]["universe"])
            rep = global_rotation.build_global_rotation_report(prices)
            _GLOBAL_ROTATION_CACHE["default"] = rep
            return rep

        rep = await loop.run_in_executor(EXECUTOR, _work)
        self.write_json(rep)


class GlobalRotationSimulateHandler(BaseAPIHandler):
    async def post(self) -> None:
        body = self.parse_json_body()
        params: dict[str, Any] = {}
        for k in ["slope_window", "top_k", "max_equities"]:
            if k in body and body[k] is not None:
                params[k] = int(body[k])
        for k in ["target_vol", "btc_cap", "btc_vol_budget", "btc_crash_stop"]:
            if k in body and body[k] is not None:
                v = float(body[k])
                if k in ("target_vol", "btc_cap", "btc_vol_budget") and v > 1.0:
                    v = v / 100.0
                elif k == "btc_crash_stop":
                    if v > 1.0:
                        v = -abs(v) / 100.0
                    elif v < -1.0:
                        v = v / 100.0
                params[k] = v
        if "include_btc" in body and body["include_btc"] is not None:
            params["include_btc"] = bool(body["include_btc"])
        cost_bps = float(body.get("cost_bps", DEFAULT_COST_BPS))

        loop = asyncio.get_running_loop()

        def _work() -> dict[str, Any]:
            prices = get_prices(STRATEGIES["global_multi_asset_btc_rot"]["universe"])
            return global_rotation.build_global_rotation_report(prices, params=params, cost_bps=cost_bps)

        try:
            rep = await loop.run_in_executor(EXECUTOR, _work)
            self.write_json(rep)
        except Exception as exc:
            self.write_json({"error": str(exc)}, status=400)


class KellyCompounderReportHandler(BaseAPIHandler):
    async def get(self) -> None:
        force = self.get_argument("refresh", "0") == "1"
        if not force and "default" in _KELLY_COMPOUNDER_CACHE:
            self.write_json(_KELLY_COMPOUNDER_CACHE["default"])
            return

        loop = asyncio.get_running_loop()

        def _work() -> dict[str, Any]:
            prices = get_prices(kelly_hyper_compounder.KELLY_ALL_UNIVERSE)
            rep = kelly_hyper_compounder.build_kelly_compounder_report(prices)
            _KELLY_COMPOUNDER_CACHE["default"] = rep
            return rep

        rep = await loop.run_in_executor(EXECUTOR, _work)
        self.write_json(rep)


class KellyCompounderSimulateHandler(BaseAPIHandler):
    async def post(self) -> None:
        body = self.parse_json_body()
        params: dict[str, Any] = dict(kelly_hyper_compounder.HYPER_2X_DEFAULT_PARAMS)
        if body.get("top_k_stocks") is not None:
            params["top_k_stocks"] = int(body["top_k_stocks"])
        if body.get("max_gross") is not None:
            mg = float(body["max_gross"])
            params["max_gross"] = mg
            # Scale sleeve shares proportionally if presets weren't passed explicitly
            if body.get("stock_share") is None:
                params["stock_share"] = round(min(1.05, 0.45 * mg), 2)
            if body.get("macro_share") is None:
                params["macro_share"] = round(min(0.60, 0.25 * mg), 2)
        for k in ["target_vol", "btc_max", "btc_vol_target", "btc_stop", "dd_brake_1", "dd_brake_2", "dd_brake_3", "stock_share", "macro_share"]:
            if k in body and body[k] is not None:
                v = float(body[k])
                if k in ("target_vol", "btc_max", "btc_vol_target") and v > 1.0:
                    v = v / 100.0
                elif k in ("btc_stop", "dd_brake_1", "dd_brake_2", "dd_brake_3"):
                    if v > 1.0:
                        v = -abs(v) / 100.0
                    elif v < -1.0:
                        v = v / 100.0
                params[k] = v
        cost_bps = float(body.get("cost_bps", DEFAULT_COST_BPS))

        loop = asyncio.get_running_loop()

        def _work() -> dict[str, Any]:
            prices = get_prices(kelly_hyper_compounder.KELLY_ALL_UNIVERSE)
            return kelly_hyper_compounder.build_kelly_compounder_report(prices, params=params, cost_bps=cost_bps)

        try:
            rep = await loop.run_in_executor(EXECUTOR, _work)
            self.write_json(rep)
        except Exception as exc:
            self.write_json({"error": str(exc)}, status=400)


class ExternalGauntletHandler(BaseAPIHandler):
    async def get(self) -> None:
        force = self.get_argument("refresh", "0") == "1"
        if not force and "default" in _EXTERNAL_GAUNTLET_CACHE:
            self.write_json(_EXTERNAL_GAUNTLET_CACHE["default"])
            return
        loop = asyncio.get_running_loop()

        def _work() -> dict[str, Any]:
            prices = get_prices()
            rep = external_strategies.build_external_gauntlet_report(prices)
            _EXTERNAL_GAUNTLET_CACHE["default"] = rep
            return rep

        rep = await loop.run_in_executor(EXECUTOR, _work)
        self.write_json(rep)


_LATEST_PX_DATE_MEMO: tuple[float, str] = (0.0, "")


def _latest_price_date() -> str:
    global _LATEST_PX_DATE_MEMO
    try:
        mt = PRICE_CACHE_PATH.stat().st_mtime if PRICE_CACHE_PATH.exists() else 0.0
        if mt == _LATEST_PX_DATE_MEMO[0] and _LATEST_PX_DATE_MEMO[1]:
            return _LATEST_PX_DATE_MEMO[1]
        ed = str((get_data_info() or {}).get("end_date") or "")[:10]
        _LATEST_PX_DATE_MEMO = (mt, ed)
        return ed
    except Exception:
        return ""


def _is_payload_fresh(
    payload: Any,
    path: Optional[Path] = None,
    max_age_sec: Optional[float] = None,
) -> bool:
    if not isinstance(payload, dict) or not payload:
        return False
    latest_px = _latest_price_date()
    p_date = str(
        payload.get("as_of_date")
        or payload.get("as_of")
        or ((payload.get("meta") or {}).get("as_of_date") if isinstance(payload.get("meta"), dict) else "")
        or ""
    )[:10]
    if p_date and latest_px and len(p_date) == 10 and p_date < latest_px:
        return False
    if path is not None and path.exists():
        try:
            st = path.stat()
            if max_age_sec is not None and (time.time() - st.st_mtime) > max_age_sec:
                return False
            if (
                PRICE_CACHE_PATH.exists()
                and st.st_mtime < PRICE_CACHE_PATH.stat().st_mtime
                and not (p_date and latest_px and len(p_date) == 10 and p_date >= latest_px)
            ):
                return False
        except Exception:
            pass
    return True


def _hydrate_from_snapshot(filename: str) -> dict[str, Any] | None:
    try:
        p = Path(__file__).resolve().parent / "api" / "_snapshot" / filename
        if p.exists():
            data = json.loads(p.read_text(encoding="utf-8"))
            if not _is_payload_fresh(data, p):
                return None
            return data
    except Exception:
        pass
    return None


def _ensure_cockpit_overview_sync(force: bool = False) -> dict[str, Any]:
    if not force and "default" in _COCKPIT_CACHE:
        return _COCKPIT_CACHE["default"]
    if not force:
        snap = _hydrate_from_snapshot("cockpit_overview.json")
        if snap:
            _COCKPIT_CACHE["default"] = snap
            return snap
    prices = get_prices()
    tracker = _ensure_tracker_payload(force=False)
    if "default" not in _VELOCITY_SURGE_CACHE:
        p_vel = get_prices(velocity_surge.VELOCITY_ALL_UNIVERSE)
        _VELOCITY_SURGE_CACHE["default"] = velocity_surge.build_velocity_surge_report(p_vel)
    vel_rep = _VELOCITY_SURGE_CACHE["default"]
    fx, _ = get_live_usdthb_rate(force_refresh=False)
    mp = _MARKET_PULSE_CACHE.get("default")
    ev_rep = _ensure_event_risk_sync(force=False)
    rep = live_cockpit.build_cockpit_overview(
        prices=prices,
        tracker_payload=tracker,
        velocity_rep=vel_rep,
        market_pulse_snap=mp,
        fx_usdthb=fx,
        earnings_warnings=ev_rep.get("earnings_warnings") or [],
    )
    _COCKPIT_CACHE["default"] = rep
    return rep


def _ensure_event_risk_sync(force: bool = False) -> dict[str, Any]:
    if not force and "default" in _EVENT_RISK_CACHE:
        return _EVENT_RISK_CACHE["default"]
    if not force:
        snap = _hydrate_from_snapshot("event_risk_guard.json")
        if snap:
            _EVENT_RISK_CACHE["default"] = snap
            return snap
    prices = get_prices()
    held: set[str] = set()
    try:
        for tr in db.list_my_portfolio_trades("pf_main"):
            if str(tr.get("ticker") or "").strip():
                held.add(str(tr["ticker"]).strip().upper())
    except Exception:
        pass
    if "default" in _VELOCITY_SURGE_CACHE:
        diag = _VELOCITY_SURGE_CACHE["default"].get("pure_1x_diagnostics") or _VELOCITY_SURGE_CACHE["default"].get("diagnostics") or {}
        for h in diag.get("current_holdings") or []:
            held.add(str(h.get("ticker") or "").upper())
    rep = event_risk_guard.build_event_risk_report(prices, held_tickers=held)
    _EVENT_RISK_CACHE["default"] = rep
    return rep


class CockpitOverviewHandler(BaseAPIHandler):
    async def get(self) -> None:
        force = self.get_argument("refresh", "0") == "1"
        loop = asyncio.get_running_loop()
        rep = await loop.run_in_executor(EXECUTOR, lambda: _ensure_cockpit_overview_sync(force=force))
        self.write_json(rep)


class CockpitTradeDiffHandler(BaseAPIHandler):
    async def post(self) -> None:
        body = self.parse_json_body()
        loop = asyncio.get_running_loop()

        def _work() -> dict[str, Any]:
            ov = _ensure_cockpit_overview_sync(force=False)
            mkey = str(body.get("strategy_key") or ov.get("default_strategy_key") or "velocity_surge_1x")
            model = (ov.get("models") or {}).get(mkey) or next(iter((ov.get("models") or {}).values()), {})
            prices = get_prices()
            px_map = {str(c).upper(): float(prices[c].dropna().iloc[-1]) for c in prices.columns if len(prices[c].dropna()) > 0}
            fx = float(body.get("fx_usdthb") or ov.get("fx_usdthb") or 34.0)
            comm = float(body.get("commission_bps") if body.get("commission_bps") is not None else 10.0)
            min_trd = float(body.get("min_trade_usd") if body.get("min_trade_usd") is not None else 25.0)
            use_mp = bool(body.get("use_my_portfolio", True))
            actual_pos = body.get("actual_positions")
            if actual_pos is None:
                actual_pos = ov.get("actual_positions") if use_mp else []
            cap_thb = float(body.get("capital_thb") or 100000.0)
            extra_cash = float(body.get("extra_cash_usd") or 0.0)
            return cockpit_pure.compute_trade_diff_ticket(
                target_weights=model.get("weights_pct") or {"SHY": 100.0},
                actual_positions=actual_pos,
                latest_prices=px_map,
                extra_cash_usd=extra_cash,
                budget_usd=cap_thb / max(fx, 1.0),
                fx_usdthb=fx,
                commission_bps=comm,
                min_trade_usd=min_trd,
                strategy_label=model.get("label_th") or mkey,
                as_of_date=ov.get("as_of_date") or "",
                regime_label=ov.get("regime_label") or "",
                dd_brake_mult=float(model.get("dd_brake_mult") or 1.0),
                earnings_warnings=ov.get("earnings_warnings") or [],
            )

        self.write_json(await loop.run_in_executor(EXECUTOR, _work))


class CockpitSendBriefHandler(BaseAPIHandler):
    async def post(self) -> None:
        body = self.parse_json_body()
        title = str(body.get("title") or "📋 AlphaVault Morning Brief")
        msg = str(body.get("message") or "").strip()
        if not msg:
            self.write_json({"dispatched": False, "reason": "ไม่มีข้อความ Morning Brief"}, status=400)
            return
        res = webhook_alerts.dispatch_custom_brief(
            settings=db.get_alert_settings(),
            title=title,
            message_text=msg,
            record_history_fn=db.record_alert_history,
        )
        self.write_json(res)


class CockpitForwardTestHandler(BaseAPIHandler):
    async def get(self) -> None:
        force = self.get_argument("refresh", "0") == "1"
        if not force and "default" in _FORWARD_TEST_CACHE:
            self.write_json(_FORWARD_TEST_CACHE["default"])
            return
        if not force:
            snap = _hydrate_from_snapshot("forward_test.json")
            if snap:
                _FORWARD_TEST_CACHE["default"] = snap
                self.write_json(snap)
                return
        loop = asyncio.get_running_loop()

        def _work() -> dict[str, Any]:
            rep = live_cockpit.build_forward_test_report(get_prices(), db.get_all_backtest_results())
            _FORWARD_TEST_CACHE["default"] = rep
            return rep

        self.write_json(await loop.run_in_executor(EXECUTOR, _work))


class CockpitEventRiskHandler(BaseAPIHandler):
    async def get(self) -> None:
        force = self.get_argument("refresh", "0") == "1"
        loop = asyncio.get_running_loop()
        rep = await loop.run_in_executor(EXECUTOR, lambda: _ensure_event_risk_sync(force=force))
        self.write_json(rep)


class CockpitCrisisReplayHandler(BaseAPIHandler):
    async def get(self) -> None:
        force = self.get_argument("refresh", "0") == "1"
        if not force and "default" in _CRISIS_REPLAY_CACHE:
            self.write_json(_CRISIS_REPLAY_CACHE["default"])
            return
        if not force:
            snap = _hydrate_from_snapshot("crisis_replay.json")
            if snap:
                _CRISIS_REPLAY_CACHE["default"] = snap
                self.write_json(snap)
                return
        loop = asyncio.get_running_loop()

        def _work() -> dict[str, Any]:
            ov = _ensure_cockpit_overview_sync(force=False)
            def_w = ((ov.get("models") or {}).get("velocity_surge_1x") or {}).get("weights_pct")
            rep = crisis_and_thai_lab.build_crisis_replay_report(get_prices(), db.get_all_backtest_results(), default_weights=def_w)
            _CRISIS_REPLAY_CACHE["default"] = rep
            return rep

        self.write_json(await loop.run_in_executor(EXECUTOR, _work))


class CockpitMacroShockHandler(BaseAPIHandler):
    async def post(self) -> None:
        body = self.parse_json_body()
        loop = asyncio.get_running_loop()

        def _work() -> dict[str, Any]:
            ov = _ensure_cockpit_overview_sync(force=False)
            mkey = str(body.get("strategy_key") or "velocity_surge_1x")
            weights = body.get("weights") or ((ov.get("models") or {}).get(mkey) or {}).get("weights_pct") or {"SPY": 60, "TLT": 25, "GLD": 15}
            return cockpit_pure.simulate_custom_macro_shock(
                portfolio_weights=weights,
                capital_thb=float(body.get("capital_thb") or 500000.0),
                fx_usdthb=float(body.get("fx_usdthb") or ov.get("fx_usdthb") or 34.0),
                shocks=body.get("shocks") or body,
            )

        self.write_json(await loop.run_in_executor(EXECUTOR, _work))


class CockpitThaiRealityHandler(BaseAPIHandler):
    async def get(self) -> None:
        force = self.get_argument("refresh", "0") == "1"
        if not force and "default" in _THAI_REALITY_CACHE:
            self.write_json(_THAI_REALITY_CACHE["default"])
            return
        if not force:
            snap = _hydrate_from_snapshot("thai_reality.json")
            if snap:
                _THAI_REALITY_CACHE["default"] = snap
                self.write_json(snap)
                return
        loop = asyncio.get_running_loop()

        def _work() -> dict[str, Any]:
            rep = crisis_and_thai_lab.build_thai_reality_report(get_prices(), db.get_all_backtest_results())
            _THAI_REALITY_CACHE["default"] = rep
            return rep

        self.write_json(await loop.run_in_executor(EXECUTOR, _work))


class CockpitThaiRealitySimHandler(BaseAPIHandler):
    async def post(self) -> None:
        body = self.parse_json_body()
        loop = asyncio.get_running_loop()

        def _work() -> dict[str, Any]:
            if "default" not in _THAI_REALITY_CACHE:
                snap = _hydrate_from_snapshot("thai_reality.json")
                if snap:
                    _THAI_REALITY_CACHE["default"] = snap
                else:
                    _THAI_REALITY_CACHE["default"] = crisis_and_thai_lab.build_thai_reality_report(get_prices(), db.get_all_backtest_results())
            base = _THAI_REALITY_CACHE["default"]
            sid = str(body.get("strategy_id") or base.get("default_strategy_id") or "SPY")
            st = next((x for x in (base.get("strategies") or []) if x.get("id") == sid), (base.get("strategies") or [{}])[0])
            return cockpit_pure.simulate_thai_investor_reality(
                strategy_stats=st,
                fx_stats=base.get("fx_stats") or {},
                params=body,
            )

        self.write_json(await loop.run_in_executor(EXECUTOR, _work))


def _ensure_qf_lab_sync(force: bool = False) -> dict[str, Any]:
    if not force and "default" in _QF_LAB_CACHE:
        return _QF_LAB_CACHE["default"]
    if not force:
        snap = _hydrate_from_snapshot("qf_lab.json")
        if snap:
            _QF_LAB_CACHE["default"] = snap
            return snap
    fx, _ = get_live_usdthb_rate(force_refresh=False)
    rep = quantfinance_togo_lab.build_qf_lab_report(get_prices(), db.get_all_backtest_results(), fx_usdthb=fx)
    _QF_LAB_CACHE["default"] = rep
    return rep


class QFLabReportHandler(BaseAPIHandler):
    async def get(self) -> None:
        force = self.get_argument("refresh", "0") == "1"
        loop = asyncio.get_running_loop()
        rep = await loop.run_in_executor(EXECUTOR, lambda: _ensure_qf_lab_sync(force=force))
        self.write_json(rep)


class QFBetaHedgeHandler(BaseAPIHandler):
    async def post(self) -> None:
        body = self.parse_json_body()
        loop = asyncio.get_running_loop()

        def _work() -> dict[str, Any]:
            qf = _ensure_qf_lab_sync(force=False)
            profs = qf.get("ito_profiles") or []
            sid = str(body.get("strategy_id") or (profs[0]["id"] if profs else "SPY"))
            prof = next((p for p in profs if p.get("id") == sid), profs[0] if profs else {"beta": 1.0, "label_th": sid})
            return cockpit_pure.simulate_beta_hedge_pure(
                portfolio_beta=float(body.get("portfolio_beta") if body.get("portfolio_beta") is not None else prof.get("beta", 0.6)),
                portfolio_value_usd=float(body.get("portfolio_value_usd") or 10000.0),
                target_beta=float(body.get("target_beta") if body.get("target_beta") is not None else 0.0),
                spy_price=float(qf.get("spy_price") or 580.0),
                us500_price=float(qf.get("us500_price") or 5800.0),
                fx_usdthb=float(qf.get("fx_usdthb") or 34.0),
                strategy_label=str(prof.get("label_th") or sid),
            )

        self.write_json(await loop.run_in_executor(EXECUTOR, _work))


class QFItoCurveHandler(BaseAPIHandler):
    async def post(self) -> None:
        body = self.parse_json_body()
        loop = asyncio.get_running_loop()

        def _work() -> dict[str, Any]:
            qf = _ensure_qf_lab_sync(force=False)
            profs = qf.get("ito_profiles") or []
            sid = str(body.get("strategy_id") or (profs[0]["id"] if profs else "SPY"))
            prof = next((p for p in profs if p.get("id") == sid), profs[0] if profs else {"cagr_pct": 14.0, "vol_pct": 17.0, "label_th": sid})
            return cockpit_pure.compute_ito_leverage_curve_pure(
                cagr_pct=float(body.get("cagr_pct") if body.get("cagr_pct") is not None else prof.get("cagr_pct", 14.0)),
                vol_pct=float(body.get("vol_pct") if body.get("vol_pct") is not None else prof.get("vol_pct", 17.0)),
                rf_pct=float(body.get("rf_pct") if body.get("rf_pct") is not None else 3.5),
                strategy_label=str(prof.get("label_th") or sid),
            )

        self.write_json(await loop.run_in_executor(EXECUTOR, _work))


def _ensure_textbook_lab_sync(force: bool = False) -> dict[str, Any]:
    if not force and "default" in _TEXTBOOK_LAB_CACHE:
        return _TEXTBOOK_LAB_CACHE["default"]
    if not force:
        snap = _hydrate_from_snapshot("textbook_lab.json")
        if snap:
            _TEXTBOOK_LAB_CACHE["default"] = snap
            return snap
    rep = textbook_quant_lab.build_textbook_lab_report(get_prices(), db.get_all_backtest_results())
    _TEXTBOOK_LAB_CACHE["default"] = rep
    return rep


class TextbookLabReportHandler(BaseAPIHandler):
    async def get(self) -> None:
        force = self.get_argument("refresh", "0") == "1"
        loop = asyncio.get_running_loop()
        rep = await loop.run_in_executor(EXECUTOR, lambda: _ensure_textbook_lab_sync(force=force))
        self.write_json(rep)


class TextbookLabCalcHandler(BaseAPIHandler):
    async def post(self) -> None:
        body = self.parse_json_body()
        loop = asyncio.get_running_loop()

        def _work() -> dict[str, Any]:
            tb = _ensure_textbook_lab_sync(force=False)
            mode = str(body.get("mode") or "black_litterman").strip().lower()
            if mode == "fundamental_law":
                return cockpit_pure.compute_fundamental_law_pure(
                    ic=float(body.get("ic") if body.get("ic") is not None else 0.05),
                    breadth=int(body.get("breadth") or 100),
                    tc=float(body.get("tc") if body.get("tc") is not None else 0.80),
                    active_vol_pct=float(body.get("active_vol_pct") if body.get("active_vol_pct") is not None else 12.0),
                )
            if mode == "cppi":
                cl = tb.get("cppi_lab") or {}
                rets_map = cl.get("weekly_rets") or {}
                asset = str(body.get("asset") or cl.get("default_asset") or "QQQ").upper()
                if asset not in rets_map:
                    asset = str(cl.get("default_asset") or "QQQ")
                return cockpit_pure.simulate_cppi_pure(
                    dates=cl.get("weekly_dates") or [],
                    risky_rets=rets_map.get(asset) or [],
                    rf_rets=rets_map.get("SHY") or [],
                    floor_pct=float(body.get("floor_pct") if body.get("floor_pct") is not None else 85.0),
                    multiplier=float(body.get("multiplier") if body.get("multiplier") is not None else 4.0),
                    asset_label=asset,
                )
            bl = tb.get("black_litterman") or {}
            views = {
                "qqq_vs_spy_pct": float(body.get("qqq_vs_spy_pct") if body.get("qqq_vs_spy_pct") is not None else 2.0),
                "gld_view_pct": float(body.get("gld_view_pct") if body.get("gld_view_pct") is not None else 8.0),
                "btc_view_pct": float(body.get("btc_view_pct") if body.get("btc_view_pct") is not None else 18.0),
            }
            return cockpit_pure.solve_black_litterman_pure(
                assets=bl.get("assets") or [],
                cov_ann=bl.get("cov_ann") or [],
                w_mkt=bl.get("w_mkt") or [],
                rf_pct=float(bl.get("rf_pct") if bl.get("rf_pct") is not None else 3.5),
                delta=float(bl.get("delta") if bl.get("delta") is not None else 2.5),
                tau=float(bl.get("tau") if bl.get("tau") is not None else 0.05),
                views=views,
                confidence_pct=float(body.get("confidence_pct") if body.get("confidence_pct") is not None else 50.0),
            )

        self.write_json(await loop.run_in_executor(EXECUTOR, _work))


def _ensure_blender_sync(force: bool = False) -> dict[str, Any]:
    if not force and "default" in _BLENDER_CACHE:
        return _BLENDER_CACHE["default"]
    if not force:
        snap = _hydrate_from_snapshot("strategy_blender.json")
        if snap:
            _BLENDER_CACHE["default"] = snap
            return snap
    rep = quant_expansion_lab.build_strategy_blender_snapshot(get_prices(), db.get_all_backtest_results())
    _BLENDER_CACHE["default"] = rep
    return rep


def _ensure_factor_lab_sync(force: bool = False) -> dict[str, Any]:
    if not force and "default" in _FACTOR_LAB_CACHE:
        return _FACTOR_LAB_CACHE["default"]
    if not force:
        snap = _hydrate_from_snapshot("factor_lab.json")
        if snap:
            _FACTOR_LAB_CACHE["default"] = snap
            return snap
    rep = quant_expansion_lab.build_factor_lab_snapshot(get_prices())
    _FACTOR_LAB_CACHE["default"] = rep
    return rep


def _ensure_intraday_sync(force: bool = False) -> dict[str, Any]:
    if not force and "default" in _INTRADAY_CACHE:
        return _INTRADAY_CACHE["default"]
    if not force:
        snap = _hydrate_from_snapshot("intraday_funding.json")
        if snap:
            _INTRADAY_CACHE["default"] = snap
            return snap
    rep = quant_expansion_lab.build_intraday_funding_snapshot(get_prices())
    _INTRADAY_CACHE["default"] = rep
    return rep


def _ensure_surv_digest_sync(force: bool = False) -> dict[str, Any]:
    if not force and "default" in _SURV_DIGEST_CACHE:
        return _SURV_DIGEST_CACHE["default"]
    if not force:
        snap = _hydrate_from_snapshot("survivorship_digest.json")
        if snap:
            _SURV_DIGEST_CACHE["default"] = snap
            return snap
    rep = quant_expansion_lab.build_survivorship_and_digest_snapshot(
        prices=get_prices(),
        saved_backtests=db.get_all_backtest_results(),
        overview=_build_overview_payload(),
        market_pulse=_hydrate_from_snapshot("market_pulse.json") or {},
        event_risk=_hydrate_from_snapshot("event_risk_guard.json") or {},
        alpha_regen=_hydrate_from_snapshot("alpha_regen.json") or {},
        intraday_funding=_ensure_intraday_sync(force=False),
        sources=sync_manager.get_sources_overview(),
    )
    _SURV_DIGEST_CACHE["default"] = rep
    return rep


class BlenderSnapshotHandler(BaseAPIHandler):
    async def get(self) -> None:
        force = self.get_argument("refresh", "0") == "1"
        loop = asyncio.get_running_loop()
        self.write_json(await loop.run_in_executor(EXECUTOR, lambda: _ensure_blender_sync(force=force)))


class BlenderSimulateHandler(BaseAPIHandler):
    async def post(self) -> None:
        body = self.parse_json_body()
        loop = asyncio.get_running_loop()

        def _work() -> dict[str, Any]:
            bl = _ensure_blender_sync(force=False)
            meta_map = {s["id"]: s for s in (bl.get("strategies") or [])}
            mode = str(body.get("mode") or "blend").strip().lower()
            sids = body.get("strategy_ids") or []
            wts = body.get("weights_pct") or []
            blend = cockpit_pure.simulate_strategy_blender_pure(
                strategy_ids=sids,
                weights_pct=wts,
                monthly_dates=bl.get("monthly_dates") or [],
                strat_monthly_rets=bl.get("strat_monthly_rets") or {},
                spy_rets=bl.get("spy_rets") or [],
                shy_rets=bl.get("shy_rets") or [],
                latest_holdings=bl.get("latest_holdings") or {},
                strat_meta=meta_map,
                rebal_fee_bps=float(body.get("rebal_fee_bps") if body.get("rebal_fee_bps") is not None else 10.0),
                benchmark_monthly_rets=bl.get("benchmark_monthly_rets"),
                benchmark_meta=bl.get("benchmark_meta"),
            )
            if mode == "fire":
                fire = cockpit_pure.simulate_fire_sequence_pure(
                    monthly_dates=bl.get("monthly_dates") or [],
                    blended_monthly_rets=blend.get("blended_monthly_rets") or [],
                    initial_thb=float(body.get("initial_thb") if body.get("initial_thb") is not None else 500000.0),
                    monthly_dca_thb=float(body.get("monthly_dca_thb") if body.get("monthly_dca_thb") is not None else 15000.0),
                    years_accum=int(body.get("years_accum") or 10),
                    years_retire=int(body.get("years_retire") or 20),
                    swr_pct=float(body.get("swr_pct") if body.get("swr_pct") is not None else 4.0),
                    inflation_pct=float(body.get("inflation_pct") if body.get("inflation_pct") is not None else 2.5),
                )
                return fire
            return {k: v for k, v in blend.items() if k != "blended_monthly_rets"}

        self.write_json(await loop.run_in_executor(EXECUTOR, _work))


class PortfolioAttributionHandler(BaseAPIHandler):
    async def post(self) -> None:
        body = self.parse_json_body()
        loop = asyncio.get_running_loop()

        def _work() -> dict[str, Any]:
            bl = _ensure_blender_sync(force=False)
            strat_rets = bl.get("strat_monthly_rets") or {}
            model_id = str(body.get("model_id") or "qf_ito_vol_drag_optimal").strip()
            if model_id not in strat_rets and strat_rets:
                model_id = next(iter(strat_rets.keys()))
            meta_map = {s["id"]: s for s in (bl.get("strategies") or [])}
            label = str((meta_map.get(model_id) or {}).get("short_name") or model_id)
            px_snap = _hydrate_from_snapshot("latest_prices.json") or {}
            fx = float(body.get("fx_usdthb") or px_snap.get("fx_usdthb") or 34.5)
            return cockpit_pure.compute_portfolio_attribution_pure(
                trades=body.get("trades") or [],
                holdings=body.get("holdings") or [],
                model_label=label,
                model_monthly_dates=bl.get("monthly_dates") or [],
                model_monthly_rets=strat_rets.get(model_id) or [],
                latest_prices=body.get("latest_prices") or px_snap.get("prices") or {},
                fx_usdthb=fx,
            )

        self.write_json(await loop.run_in_executor(EXECUTOR, _work))


class FactorLabHandler(BaseAPIHandler):
    async def get(self) -> None:
        force = self.get_argument("refresh", "0") == "1"
        loop = asyncio.get_running_loop()
        self.write_json(await loop.run_in_executor(EXECUTOR, lambda: _ensure_factor_lab_sync(force=force)))


class IntradayFundingHandler(BaseAPIHandler):
    async def get(self) -> None:
        force = self.get_argument("refresh", "0") == "1"
        loop = asyncio.get_running_loop()
        self.write_json(await loop.run_in_executor(EXECUTOR, lambda: _ensure_intraday_sync(force=force)))


def _ensure_ai_desk_sync(force: bool = False) -> dict[str, Any]:
    if not force and "default" in _AI_DESK_CACHE:
        return _AI_DESK_CACHE["default"]
    if not force:
        snap = _hydrate_from_snapshot("ai_trading_desk.json")
        if snap and snap.get("assets"):
            _AI_DESK_CACHE["default"] = snap
            return snap
        disk = ai_trading_desk.load_cached_ai_desk()
        if disk is not None and _is_payload_fresh(disk, ai_trading_desk.AI_DESK_CACHE_PATH, max_age_sec=12 * 3600):
            _AI_DESK_CACHE["default"] = disk
            return disk
    rep = ai_trading_desk.build_ai_trading_desk_snapshot(prices=get_prices(), live_binance=True)
    _AI_DESK_CACHE["default"] = rep
    return rep


class AiTradingDeskHandler(BaseAPIHandler):
    async def get(self) -> None:
        force = self.get_argument("refresh", "0") == "1"
        loop = asyncio.get_running_loop()
        self.write_json(await loop.run_in_executor(EXECUTOR, lambda: _ensure_ai_desk_sync(force=force)))


class AiTradingDeskOptionsHandler(BaseAPIHandler):
    async def get(self) -> None:
        force = self.get_argument("refresh", "0") == "1"
        loop = asyncio.get_running_loop()

        def _work() -> dict[str, Any]:
            desk = _ensure_ai_desk_sync(force=False)
            cached_opts = desk.get("deribit_options") or {}
            if not force and any((v or {}).get("status") == "LIVE" for v in cached_opts.values()):
                return {
                    "generated_at": desk.get("generated_at"),
                    "currencies": [c for c in ("BTC", "ETH") if c in cached_opts],
                    "options": cached_opts,
                    "fallback": False,
                }
            live = cockpit_pure.fetch_deribit_options_surface_pure()
            if any((v or {}).get("status") == "LIVE" for v in live.values()):
                if "default" in _AI_DESK_CACHE:
                    _AI_DESK_CACHE["default"]["deribit_options"] = live
                    _AI_DESK_CACHE["default"]["deribit_options_currencies"] = [c for c in ("BTC", "ETH") if c in live]
                return {
                    "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                    "currencies": [c for c in ("BTC", "ETH") if c in live],
                    "options": live,
                    "fallback": False,
                }
            return {
                "generated_at": desk.get("generated_at"),
                "currencies": [c for c in ("BTC", "ETH") if c in cached_opts],
                "options": cached_opts,
                "fallback": True,
            }

        self.write_json(await loop.run_in_executor(INTERACTIVE_EXECUTOR, _work))


class AiTradingDeskReplayHandler(BaseAPIHandler):
    async def post(self) -> None:
        body = self.parse_json_body()
        loop = asyncio.get_running_loop()

        def _work() -> dict[str, Any]:
            desk = _ensure_ai_desk_sync(force=False)
            sym = str(body.get("symbol") or "BTCUSD").upper()
            asset = (desk.get("assets") or {}).get(sym)
            if not asset:
                raise ValueError(f"Asset '{sym}' not found")
            fv = ((asset.get("committee") or {}).get("final_verdict")) or {}
            return cockpit_pure.simulate_kronos_forecast_replay_pure(
                symbol=sym,
                last_price=float(asset.get("last_price") or 1.0),
                recent_daily_rets=asset.get("recent_daily_rets") or [],
                vol_scale=max(0.70, min(1.60, float(asset.get("vol_ratio") or 1.0))),
                horizon_days=int(body.get("horizon_days") or 20),
                side=str(body.get("side") or fv.get("pref_side") or "LONG"),
                entry_px=body.get("entry_px"),
                stop_px=body.get("stop_px"),
                t1_px=body.get("t1_px"),
                t2_px=body.get("t2_px"),
                n_paths=int(body.get("n_paths") or 1000),
            )

        try:
            self.write_json(await loop.run_in_executor(INTERACTIVE_EXECUTOR, _work))
        except Exception as exc:
            self.write_json({"error": str(exc)}, status=400)


def _ensure_sys19_desk_sync(force: bool = False, full: bool = False) -> dict[str, Any]:
    base = _SYS19_DESK_CACHE.get("default")
    if base is None:
        snap = _hydrate_from_snapshot("sys19_desk.json")
        if snap and snap.get("engines"):
            base = snap
            _SYS19_DESK_CACHE["default"] = base
        else:
            disk = internet_frontier_desk.load_cached_sys19_desk()
            if disk is not None and _is_payload_fresh(disk, internet_frontier_desk.CACHE_PATH, max_age_sec=12 * 3600):
                base = disk
                _SYS19_DESK_CACHE["default"] = base
    if not force and base is not None:
        return base
    if force and not full and base is not None:
        live = internet_frontier_desk.fetch_all_live_feeds(timeout=6.0)
        merged = internet_frontier_desk.merge_sys19_live_pure(base, live)
        _SYS19_DESK_CACHE["default"] = merged
        try:
            raw_json = json.dumps(merged, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
            internet_frontier_desk.CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
            internet_frontier_desk.CACHE_PATH.write_text(raw_json, encoding="utf-8")
        except Exception:
            pass
        return merged
    rep = internet_frontier_desk.build_sys19_desk_snapshot(fetch_live=True, write_cache=True, timeout=6.0)
    _SYS19_DESK_CACHE["default"] = rep
    return rep


class Sys19DeskHandler(BaseAPIHandler):
    async def get(self) -> None:
        force = self.get_argument("refresh", "0") == "1"
        full = self.get_argument("full", "0") == "1"
        loop = asyncio.get_running_loop()
        self.write_json(
            await loop.run_in_executor(
                INTERACTIVE_EXECUTOR if (force and not full) else EXECUTOR,
                lambda: _ensure_sys19_desk_sync(force=force, full=full),
            )
        )


class Sys19CalcHandler(BaseAPIHandler):
    async def post(self) -> None:
        body = self.parse_json_body()
        loop = asyncio.get_running_loop()

        def _work() -> dict[str, Any]:
            snap = _ensure_sys19_desk_sync(force=False)
            return internet_frontier_desk.run_sys19_calc_pure(snap, body)

        try:
            self.write_json(await loop.run_in_executor(INTERACTIVE_EXECUTOR, _work))
        except Exception as exc:
            self.write_json({"error": str(exc)}, status=400)


def _ensure_medsoopa_sync(force: bool = False) -> dict[str, Any]:
    if not force and "default" in _MEDSOOPA_CACHE:
        return _MEDSOOPA_CACHE["default"]
    if not force:
        snap = _hydrate_from_snapshot("medsoopa_lab.json")
        if snap and snap.get("har_hawkes"):
            _MEDSOOPA_CACHE["default"] = snap
            return snap
        disk = medsoopa_quant_lab.load_cached_medsoopa_lab()
        if disk is not None and _is_payload_fresh(disk, medsoopa_quant_lab.MEDSOOPA_CACHE_PATH, max_age_sec=12 * 3600):
            _MEDSOOPA_CACHE["default"] = disk
            return disk
    rep = medsoopa_quant_lab.build_medsoopa_lab_snapshot(prices=get_prices())
    _MEDSOOPA_CACHE["default"] = rep
    return rep


class MedSoopaLabHandler(BaseAPIHandler):
    async def get(self) -> None:
        force = self.get_argument("refresh", "0") == "1"
        loop = asyncio.get_running_loop()
        self.write_json(await loop.run_in_executor(EXECUTOR, lambda: _ensure_medsoopa_sync(force=force)))


class MedSoopaCalcHandler(BaseAPIHandler):
    async def post(self) -> None:
        body = self.parse_json_body()
        loop = asyncio.get_running_loop()

        def _work() -> dict[str, Any]:
            mode = str(body.get("mode") or "bayesian").strip().lower()
            if mode == "fee_drag":
                ms = _ensure_medsoopa_sync(force=False)
                fds = ms.get("fee_drag_series") or {}
                asset = str(body.get("asset") or "SPY").upper()
                if asset == "BTCUSD" and fds.get("btc_dates"):
                    dates_arr = fds["btc_dates"]
                    rets_arr = fds["btc_rets"]
                else:
                    dates_arr = fds.get("dates") or []
                    m_map = fds.get("monthly_rets") or {}
                    rets_arr = m_map.get(asset) or m_map.get("SPY") or []
                    if asset not in m_map:
                        asset = "SPY"
                return cockpit_pure.simulate_hwm_fee_drag_pure(
                    dates=dates_arr,
                    monthly_rets=rets_arr,
                    asset_label=asset,
                    mgmt_fee_pct=float(body.get("mgmt_fee_pct") if body.get("mgmt_fee_pct") is not None else 2.0),
                    perf_fee_pct=float(body.get("perf_fee_pct") if body.get("perf_fee_pct") is not None else 20.0),
                    capital_usd=float(body.get("capital_usd") or 10000.0),
                )
            return cockpit_pure.simulate_bayesian_overfit_pure(
                prior_pct=float(body.get("prior_pct") if body.get("prior_pct") is not None else 5.0),
                power_pct=float(body.get("power_pct") if body.get("power_pct") is not None else 80.0),
                alpha_pct=float(body.get("alpha_pct") if body.get("alpha_pct") is not None else 5.0),
                n_trials=int(body.get("n_trials") or 50),
            )

        try:
            self.write_json(await loop.run_in_executor(INTERACTIVE_EXECUTOR, _work))
        except Exception as exc:
            self.write_json({"error": str(exc)}, status=400)


def _ensure_sys19_desk_sync(force: bool = False, full: bool = False) -> dict[str, Any]:
    base = _SYS19_DESK_CACHE.get("default")
    if base is None:
        snap = _hydrate_from_snapshot("sys19_desk.json")
        if snap and snap.get("engines"):
            base = snap
            _SYS19_DESK_CACHE["default"] = base
        else:
            disk = internet_frontier_desk.load_cached_sys19_desk()
            if disk is not None and _is_payload_fresh(disk, internet_frontier_desk.CACHE_PATH, max_age_sec=12 * 3600):
                base = disk
                _SYS19_DESK_CACHE["default"] = base
    if not force and base is not None:
        return base
    if force and not full and base is not None:
        live = internet_frontier_desk.fetch_all_live_feeds(timeout=6.0)
        merged = internet_frontier_desk.merge_sys19_live_pure(base, live)
        _SYS19_DESK_CACHE["default"] = merged
        try:
            raw_json = json.dumps(merged, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
            internet_frontier_desk.CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
            internet_frontier_desk.CACHE_PATH.write_text(raw_json, encoding="utf-8")
        except Exception:
            pass
        return merged
    rep = internet_frontier_desk.build_sys19_desk_snapshot(fetch_live=True, write_cache=True, timeout=6.0)
    _SYS19_DESK_CACHE["default"] = rep
    return rep


class Sys19DeskHandler(BaseAPIHandler):
    async def get(self) -> None:
        force = self.get_argument("refresh", "0") == "1"
        full = self.get_argument("full", "0") == "1"
        loop = asyncio.get_running_loop()
        self.write_json(
            await loop.run_in_executor(
                INTERACTIVE_EXECUTOR if (force and not full) else EXECUTOR,
                lambda: _ensure_sys19_desk_sync(force=force, full=full),
            )
        )


class Sys19CalcHandler(BaseAPIHandler):
    async def post(self) -> None:
        body = self.parse_json_body()
        loop = asyncio.get_running_loop()

        def _work() -> dict[str, Any]:
            snap = _ensure_sys19_desk_sync(force=False)
            return internet_frontier_desk.run_sys19_calc_pure(snap, body)

        try:
            self.write_json(await loop.run_in_executor(INTERACTIVE_EXECUTOR, _work))
        except Exception as exc:
            self.write_json({"error": str(exc)}, status=400)


def _ensure_global_intel_sync(force: bool = False) -> dict[str, Any]:
    base = _GLOBAL_INTEL_CACHE.get("default")
    if base is None:
        snap = _hydrate_from_snapshot("global_intel.json")
        if snap and snap.get("source_audit_rows"):
            base = snap
            _GLOBAL_INTEL_CACHE["default"] = base
        else:
            disk = global_free_intel.load_cached_global_intel()
            if disk is not None and _is_payload_fresh(disk, global_free_intel.GLOBAL_INTEL_CACHE_PATH, max_age_sec=12 * 3600):
                base = disk
                _GLOBAL_INTEL_CACHE["default"] = base
    if not force and base is not None:
        return base
    if force and base is not None:
        live = cockpit_pure.fetch_global_free_intel_pure(timeout=10.0, include_raw_histories=False)
        if live.get("live_count", 0) > 0:
            merged = cockpit_pure.merge_global_intel_live_pure(base, live)
            _GLOBAL_INTEL_CACHE["default"] = merged
            return merged
        return {**base, "fallback": True}
    rep = global_free_intel.build_global_intel_snapshot(prices=get_prices())
    _GLOBAL_INTEL_CACHE["default"] = rep
    return rep


class GlobalIntelHandler(BaseAPIHandler):
    async def get(self) -> None:
        force = self.get_argument("refresh", "0") == "1"
        loop = asyncio.get_running_loop()
        self.write_json(await loop.run_in_executor(INTERACTIVE_EXECUTOR if force else EXECUTOR, lambda: _ensure_global_intel_sync(force=force)))


def _ensure_whale_flows_sync(force: bool = False, full: bool = False) -> dict[str, Any]:
    base = _WHALE_FLOWS_CACHE.get("default")
    if base is None:
        snap = _hydrate_from_snapshot("whale_flows.json")
        if snap and snap.get("entities"):
            base = snap
            _WHALE_FLOWS_CACHE["default"] = base
        else:
            disk = institutional_flow_tracker.load_cached_whale_flows()
            if disk is not None and _is_payload_fresh(disk, institutional_flow_tracker.WHALE_FLOWS_CACHE_PATH, max_age_sec=12 * 3600):
                base = disk
                _WHALE_FLOWS_CACHE["default"] = base
    if not force and base is not None:
        return base
    if force and not full and base is not None:
        fast = cockpit_pure.fetch_whale_fast_feeds_pure(timeout=10.0)
        merged = cockpit_pure.merge_whale_flows_live_pure(base, fast)
        _WHALE_FLOWS_CACHE["default"] = merged
        return merged
    rep = institutional_flow_tracker.build_whale_flows_snapshot()
    _WHALE_FLOWS_CACHE["default"] = rep
    return rep


class WhaleFlowsHandler(BaseAPIHandler):
    async def get(self) -> None:
        force = self.get_argument("refresh", "0") == "1"
        full = self.get_argument("full", "0") == "1"
        loop = asyncio.get_running_loop()
        self.write_json(await loop.run_in_executor(INTERACTIVE_EXECUTOR if (force and not full) else EXECUTOR, lambda: _ensure_whale_flows_sync(force=force, full=full)))


def _ensure_frontier_quant_sync(force: bool = False, full: bool = False) -> dict[str, Any]:
    base = _FRONTIER_QUANT_CACHE.get("default")
    if base is None:
        snap = _hydrate_from_snapshot("frontier_quant.json")
        if snap and snap.get("aci_conformal"):
            base = snap
            _FRONTIER_QUANT_CACHE["default"] = base
        else:
            disk = frontier_quant_lab.load_cached_frontier_quant()
            if disk is not None and _is_payload_fresh(disk, frontier_quant_lab.FRONTIER_CACHE_PATH, max_age_sec=12 * 3600):
                base = disk
                _FRONTIER_QUANT_CACHE["default"] = base
    if not force and base is not None:
        return base
    if force and not full and base is not None:
        live = cockpit_pure.fetch_frontier_live_feeds_pure(timeout=5.0)
        merged = cockpit_pure.merge_frontier_quant_live_pure(base, live)
        merged["consensus_preview"] = cockpit_pure.compute_cross_system_consensus_pure(
            event_risk=_hydrate_from_snapshot("event_risk_guard.json"),
            cockpit_overview=_hydrate_from_snapshot("cockpit_overview.json"),
            ai_desk=_hydrate_from_snapshot("ai_trading_desk.json"),
            medsoopa=_hydrate_from_snapshot("medsoopa_lab.json"),
            global_intel=_hydrate_from_snapshot("global_intel.json"),
            whale_flows=_hydrate_from_snapshot("whale_flows.json"),
            frontier_quant=merged,
        )
        merged.setdefault("headline_kpis", {})["frontier_risk_score"] = merged["consensus_preview"].get("frontier_risk_score")
        _FRONTIER_QUANT_CACHE["default"] = merged
        return merged
    rep = frontier_quant_lab.build_frontier_quant_snapshot(fetch_live=True)
    _FRONTIER_QUANT_CACHE["default"] = rep
    return rep


class FrontierQuantHandler(BaseAPIHandler):
    async def get(self) -> None:
        force = self.get_argument("refresh", "0") == "1"
        full = self.get_argument("full", "0") == "1"
        loop = asyncio.get_running_loop()
        self.write_json(
            await loop.run_in_executor(
                INTERACTIVE_EXECUTOR if (force and not full) else EXECUTOR,
                lambda: _ensure_frontier_quant_sync(force=force, full=full),
            )
        )


class FrontierCalcHandler(BaseAPIHandler):
    async def post(self) -> None:
        body = self.parse_json_body()
        loop = asyncio.get_running_loop()

        def _work() -> dict[str, Any]:
            snap = _ensure_frontier_quant_sync(force=False)
            return cockpit_pure.run_frontier_calc_pure(snap, body)

        try:
            self.write_json(await loop.run_in_executor(INTERACTIVE_EXECUTOR, _work))
        except Exception as exc:
            self.write_json({"error": str(exc)}, status=400)


def _ensure_sys19_desk_sync(force: bool = False, full: bool = False) -> dict[str, Any]:
    base = _SYS19_DESK_CACHE.get("default")
    if base is None:
        snap = _hydrate_from_snapshot("sys19_desk.json")
        if snap and snap.get("engines"):
            base = snap
            _SYS19_DESK_CACHE["default"] = base
        else:
            disk = internet_frontier_desk.load_cached_sys19_desk()
            if disk is not None and _is_payload_fresh(disk, internet_frontier_desk.CACHE_PATH, max_age_sec=12 * 3600):
                base = disk
                _SYS19_DESK_CACHE["default"] = base
    if not force and base is not None:
        return base
    if force and not full and base is not None:
        live = internet_frontier_desk.fetch_all_live_feeds(timeout=6.0)
        merged = internet_frontier_desk.merge_sys19_live_pure(base, live)
        _SYS19_DESK_CACHE["default"] = merged
        try:
            raw_json = json.dumps(merged, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
            internet_frontier_desk.CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
            internet_frontier_desk.CACHE_PATH.write_text(raw_json, encoding="utf-8")
        except Exception:
            pass
        return merged
    rep = internet_frontier_desk.build_sys19_desk_snapshot(fetch_live=True, write_cache=True, timeout=6.0)
    _SYS19_DESK_CACHE["default"] = rep
    return rep


class Sys19DeskHandler(BaseAPIHandler):
    async def get(self) -> None:
        force = self.get_argument("refresh", "0") == "1"
        full = self.get_argument("full", "0") == "1"
        loop = asyncio.get_running_loop()
        self.write_json(
            await loop.run_in_executor(
                INTERACTIVE_EXECUTOR if (force and not full) else EXECUTOR,
                lambda: _ensure_sys19_desk_sync(force=force, full=full),
            )
        )


class Sys19CalcHandler(BaseAPIHandler):
    async def post(self) -> None:
        body = self.parse_json_body()
        loop = asyncio.get_running_loop()

        def _work() -> dict[str, Any]:
            snap = _ensure_sys19_desk_sync(force=False)
            return internet_frontier_desk.run_sys19_calc_pure(snap, body)

        try:
            self.write_json(await loop.run_in_executor(INTERACTIVE_EXECUTOR, _work))
        except Exception as exc:
            self.write_json({"error": str(exc)}, status=400)


def _ensure_quantleak_desk_sync(force: bool = False, full: bool = False) -> dict[str, Any]:
    base = _QUANTLEAK_DESK_CACHE.get("default")
    if base is None:
        snap = _hydrate_from_snapshot("quantleak_desk.json")
        if snap and snap.get("dix_gex_vrp"):
            base = snap
            _QUANTLEAK_DESK_CACHE["default"] = base
        else:
            disk = quantleak_desk_lab.load_cached_quantleak_desk()
            if disk is not None and _is_payload_fresh(disk, quantleak_desk_lab.CACHE_PATH, max_age_sec=12 * 3600):
                base = disk
                _QUANTLEAK_DESK_CACHE["default"] = base
    if not force and base is not None:
        return base
    if force and not full and base is not None:
        live = cockpit_pure.fetch_quantleak_live_feeds_pure(timeout=6.0)
        merged = cockpit_pure.merge_quantleak_desk_live_pure(base, live)
        _QUANTLEAK_DESK_CACHE["default"] = merged
        return merged
    rep = quantleak_desk_lab.build_quantleak_desk_snapshot(fetch_live=True)
    _QUANTLEAK_DESK_CACHE["default"] = rep
    return rep


class QuantLeakDeskHandler(BaseAPIHandler):
    async def get(self) -> None:
        force = self.get_argument("refresh", "0") == "1"
        full = self.get_argument("full", "0") == "1"
        loop = asyncio.get_running_loop()
        self.write_json(
            await loop.run_in_executor(
                INTERACTIVE_EXECUTOR if (force and not full) else EXECUTOR,
                lambda: _ensure_quantleak_desk_sync(force=force, full=full),
            )
        )


class QuantLeakCalcHandler(BaseAPIHandler):
    async def post(self) -> None:
        body = self.parse_json_body()
        loop = asyncio.get_running_loop()

        def _work() -> dict[str, Any]:
            snap = _ensure_quantleak_desk_sync(force=False)
            return cockpit_pure.run_quantleak_calc_pure(snap, body)

        try:
            self.write_json(await loop.run_in_executor(INTERACTIVE_EXECUTOR, _work))
        except Exception as exc:
            self.write_json({"error": str(exc)}, status=400)


def _ensure_sys19_desk_sync(force: bool = False, full: bool = False) -> dict[str, Any]:
    base = _SYS19_DESK_CACHE.get("default")
    if base is None:
        snap = _hydrate_from_snapshot("sys19_desk.json")
        if snap and snap.get("engines"):
            base = snap
            _SYS19_DESK_CACHE["default"] = base
        else:
            disk = internet_frontier_desk.load_cached_sys19_desk()
            if disk is not None and _is_payload_fresh(disk, internet_frontier_desk.CACHE_PATH, max_age_sec=12 * 3600):
                base = disk
                _SYS19_DESK_CACHE["default"] = base
    if not force and base is not None:
        return base
    if force and not full and base is not None:
        live = internet_frontier_desk.fetch_all_live_feeds(timeout=6.0)
        merged = internet_frontier_desk.merge_sys19_live_pure(base, live)
        _SYS19_DESK_CACHE["default"] = merged
        try:
            raw_json = json.dumps(merged, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
            internet_frontier_desk.CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
            internet_frontier_desk.CACHE_PATH.write_text(raw_json, encoding="utf-8")
        except Exception:
            pass
        return merged
    rep = internet_frontier_desk.build_sys19_desk_snapshot(fetch_live=True, write_cache=True, timeout=6.0)
    _SYS19_DESK_CACHE["default"] = rep
    return rep


class Sys19DeskHandler(BaseAPIHandler):
    async def get(self) -> None:
        force = self.get_argument("refresh", "0") == "1"
        full = self.get_argument("full", "0") == "1"
        loop = asyncio.get_running_loop()
        self.write_json(
            await loop.run_in_executor(
                INTERACTIVE_EXECUTOR if (force and not full) else EXECUTOR,
                lambda: _ensure_sys19_desk_sync(force=force, full=full),
            )
        )


class Sys19CalcHandler(BaseAPIHandler):
    async def post(self) -> None:
        body = self.parse_json_body()
        loop = asyncio.get_running_loop()

        def _work() -> dict[str, Any]:
            snap = _ensure_sys19_desk_sync(force=False)
            return internet_frontier_desk.run_sys19_calc_pure(snap, body)

        try:
            self.write_json(await loop.run_in_executor(INTERACTIVE_EXECUTOR, _work))
        except Exception as exc:
            self.write_json({"error": str(exc)}, status=400)


class MT5AnalyzeHandler(BaseAPIHandler):
    async def post(self) -> None:
        body = self.parse_json_body()
        loop = asyncio.get_running_loop()

        def _work() -> dict[str, Any]:
            is_demo = bool(body.get("demo"))
            filename = str(body.get("filename") or ("AlphaVault_Demo_XAUUSD_H2.xlsx" if is_demo else "report.xlsx"))
            n_trials = int(body.get("n_trials") or 20)
            mc_paths = int(body.get("mc_paths") or 1000)
            extra_cost = float(body.get("extra_cost_per_lot") or 0.0)
            if is_demo:
                raw_bytes = mt5_report_analyzer.build_demo_mt5_xlsx_bytes(thai=bool(body.get("thai_demo")))
            else:
                b64 = str(body.get("file_b64") or "").strip()
                if "," in b64 and b64.startswith("data:"):
                    b64 = b64.split(",", 1)[1]
                if not b64:
                    raise ValueError("กรุณาอัปโหลดไฟล์รายงาน MT5 (.xlsx, .htm, .xml, .csv)")
                raw_bytes = base64.b64decode(b64, validate=False)
                if len(raw_bytes) > 4 * 1024 * 1024:
                    raise ValueError("ขนาดไฟล์เกิน 4 MB")
            return mt5_report_analyzer.analyze_mt5_report_bytes(
                raw_bytes,
                filename=filename,
                n_trials=n_trials,
                mc_paths=mc_paths,
                extra_cost_per_lot=extra_cost,
                is_demo=is_demo,
            )

        try:
            self.write_json(await loop.run_in_executor(INTERACTIVE_EXECUTOR, _work))
        except Exception as exc:
            self.write_json({"error": str(exc)}, status=400)


def _ensure_sys19_desk_sync(force: bool = False, full: bool = False) -> dict[str, Any]:
    base = _SYS19_DESK_CACHE.get("default")
    if base is None:
        snap = _hydrate_from_snapshot("sys19_desk.json")
        if snap and snap.get("engines"):
            base = snap
            _SYS19_DESK_CACHE["default"] = base
        else:
            disk = internet_frontier_desk.load_cached_sys19_desk()
            if disk is not None and _is_payload_fresh(disk, internet_frontier_desk.CACHE_PATH, max_age_sec=12 * 3600):
                base = disk
                _SYS19_DESK_CACHE["default"] = base
    if not force and base is not None:
        return base
    if force and not full and base is not None:
        live = internet_frontier_desk.fetch_all_live_feeds(timeout=6.0)
        merged = internet_frontier_desk.merge_sys19_live_pure(base, live)
        _SYS19_DESK_CACHE["default"] = merged
        try:
            raw_json = json.dumps(merged, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
            internet_frontier_desk.CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
            internet_frontier_desk.CACHE_PATH.write_text(raw_json, encoding="utf-8")
        except Exception:
            pass
        return merged
    rep = internet_frontier_desk.build_sys19_desk_snapshot(fetch_live=True, write_cache=True, timeout=6.0)
    _SYS19_DESK_CACHE["default"] = rep
    return rep


class Sys19DeskHandler(BaseAPIHandler):
    async def get(self) -> None:
        force = self.get_argument("refresh", "0") == "1"
        full = self.get_argument("full", "0") == "1"
        loop = asyncio.get_running_loop()
        self.write_json(
            await loop.run_in_executor(
                INTERACTIVE_EXECUTOR if (force and not full) else EXECUTOR,
                lambda: _ensure_sys19_desk_sync(force=force, full=full),
            )
        )


class Sys19CalcHandler(BaseAPIHandler):
    async def post(self) -> None:
        body = self.parse_json_body()
        loop = asyncio.get_running_loop()

        def _work() -> dict[str, Any]:
            snap = _ensure_sys19_desk_sync(force=False)
            return internet_frontier_desk.run_sys19_calc_pure(snap, body)

        try:
            self.write_json(await loop.run_in_executor(INTERACTIVE_EXECUTOR, _work))
        except Exception as exc:
            self.write_json({"error": str(exc)}, status=400)


class MT5ParseAssetHandler(BaseAPIHandler):
    async def post(self) -> None:
        body = self.parse_json_body()
        loop = asyncio.get_running_loop()

        def _work() -> dict[str, Any]:
            if body.get("demo_multi"):
                return {"assets": mt5_report_analyzer.build_demo_multi_asset_entries()}
            filename = str(body.get("filename") or "report.xlsx")
            extra_cost = float(body.get("extra_cost_per_lot") or 0.0)
            if body.get("demo"):
                raw_bytes = mt5_report_analyzer.build_demo_mt5_xlsx_bytes(thai=bool(body.get("thai_demo")))
            else:
                b64 = str(body.get("file_b64") or "").strip()
                if "," in b64 and b64.startswith("data:"):
                    b64 = b64.split(",", 1)[1]
                if not b64:
                    raise ValueError("กรุณาอัปโหลดไฟล์รายงาน MT5 (.xlsx, .htm, .xml, .csv)")
                raw_bytes = base64.b64decode(b64, validate=False)
                if len(raw_bytes) > 4 * 1024 * 1024:
                    raise ValueError("ขนาดไฟล์เกิน 4 MB")
            return {"asset": mt5_report_analyzer.parse_mt5_asset_bytes(raw_bytes, filename=filename, extra_cost_per_lot=extra_cost)}

        try:
            self.write_json(await loop.run_in_executor(INTERACTIVE_EXECUTOR, _work))
        except Exception as exc:
            self.write_json({"error": str(exc)}, status=400)


def _ensure_sys19_desk_sync(force: bool = False, full: bool = False) -> dict[str, Any]:
    base = _SYS19_DESK_CACHE.get("default")
    if base is None:
        snap = _hydrate_from_snapshot("sys19_desk.json")
        if snap and snap.get("engines"):
            base = snap
            _SYS19_DESK_CACHE["default"] = base
        else:
            disk = internet_frontier_desk.load_cached_sys19_desk()
            if disk is not None and _is_payload_fresh(disk, internet_frontier_desk.CACHE_PATH, max_age_sec=12 * 3600):
                base = disk
                _SYS19_DESK_CACHE["default"] = base
    if not force and base is not None:
        return base
    if force and not full and base is not None:
        live = internet_frontier_desk.fetch_all_live_feeds(timeout=6.0)
        merged = internet_frontier_desk.merge_sys19_live_pure(base, live)
        _SYS19_DESK_CACHE["default"] = merged
        try:
            raw_json = json.dumps(merged, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
            internet_frontier_desk.CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
            internet_frontier_desk.CACHE_PATH.write_text(raw_json, encoding="utf-8")
        except Exception:
            pass
        return merged
    rep = internet_frontier_desk.build_sys19_desk_snapshot(fetch_live=True, write_cache=True, timeout=6.0)
    _SYS19_DESK_CACHE["default"] = rep
    return rep


class Sys19DeskHandler(BaseAPIHandler):
    async def get(self) -> None:
        force = self.get_argument("refresh", "0") == "1"
        full = self.get_argument("full", "0") == "1"
        loop = asyncio.get_running_loop()
        self.write_json(
            await loop.run_in_executor(
                INTERACTIVE_EXECUTOR if (force and not full) else EXECUTOR,
                lambda: _ensure_sys19_desk_sync(force=force, full=full),
            )
        )


class Sys19CalcHandler(BaseAPIHandler):
    async def post(self) -> None:
        body = self.parse_json_body()
        loop = asyncio.get_running_loop()

        def _work() -> dict[str, Any]:
            snap = _ensure_sys19_desk_sync(force=False)
            return internet_frontier_desk.run_sys19_calc_pure(snap, body)

        try:
            self.write_json(await loop.run_in_executor(INTERACTIVE_EXECUTOR, _work))
        except Exception as exc:
            self.write_json({"error": str(exc)}, status=400)


class MT5PortfolioHandler(BaseAPIHandler):
    async def post(self) -> None:
        body = self.parse_json_body()
        loop = asyncio.get_running_loop()

        def _work() -> dict[str, Any]:
            is_demo = bool(body.get("demo_multi"))
            assets = body.get("assets")
            if is_demo and not assets:
                assets = mt5_report_analyzer.build_demo_multi_asset_entries()
            if not isinstance(assets, list) or not assets:
                raise ValueError("กรุณาเพิ่มไฟล์รายงาน MT5 อย่างน้อย 1 ไฟล์ก่อนรันวัดผลพอร์ตรวม")
            return mt5_report_analyzer.analyze_multi_asset_portfolio(
                assets=assets,
                shared_capital=float(body.get("shared_capital") or 10000.0),
                combine_mode=str(body.get("combine_mode") or "auto"),
                weight_scheme=str(body.get("weight_scheme") or "custom"),
                overlap_only=bool(body.get("overlap_only")),
                leverage=float(body.get("leverage") or 200.0),
                n_trials=int(body.get("n_trials") or 20),
                mc_paths=int(body.get("mc_paths") or 1000),
                extra_cost_per_lot=float(body.get("extra_cost_per_lot") or 0.0),
                is_demo=is_demo,
            )

        try:
            self.write_json(await loop.run_in_executor(INTERACTIVE_EXECUTOR, _work))
        except Exception as exc:
            self.write_json({"error": str(exc)}, status=400)


class MT5AlphaLabHandler(BaseAPIHandler):
    async def post(self) -> None:
        body = self.parse_json_body()
        loop = asyncio.get_running_loop()

        def _work() -> dict[str, Any]:
            raw_bytes = None
            filename = str(body.get("filename") or "report.xlsx")
            is_demo = bool(body.get("demo"))
            is_demo_multi = bool(body.get("demo_multi"))
            assets = body.get("assets")
            if not is_demo and not is_demo_multi and not (isinstance(assets, list) and len(assets) >= 2):
                b64 = str(body.get("file_b64") or "").strip()
                if "," in b64 and b64.startswith("data:"):
                    b64 = b64.split(",", 1)[1]
                if not b64:
                    raise ValueError("กรุณาอัปโหลดไฟล์รายงาน MT5 หรือโหลดตัวอย่างก่อนรัน Alpha Recovery Lab")
                raw_bytes = base64.b64decode(b64, validate=False)
                if len(raw_bytes) > 4 * 1024 * 1024:
                    raise ValueError("ขนาดไฟล์เกิน 4 MB")
            return mt5_alpha_recovery.run_mt5_alpha_recovery_lab(
                raw_bytes=raw_bytes,
                filename=filename,
                demo=is_demo,
                demo_multi=is_demo_multi,
                assets=assets if isinstance(assets, list) else None,
                shared_capital=float(body.get("shared_capital") or 10000.0),
                combine_mode=str(body.get("combine_mode") or "auto"),
                weight_scheme=str(body.get("weight_scheme") or "custom"),
                overlap_only=bool(body.get("overlap_only")),
                leverage=float(body.get("leverage") or 200.0),
                train_months=int(body.get("train_months") if body.get("train_months") is not None else 24),
                objective=str(body.get("objective") or "sharpe_dd"),
                hysteresis=float(body.get("hysteresis") if body.get("hysteresis") is not None else 0.08),
                switch_cost_bps=float(body.get("switch_cost_bps") if body.get("switch_cost_bps") is not None else 10.0),
                n_boot=int(body.get("n_boot") or 300),
                extra_cost_per_lot=float(body.get("extra_cost_per_lot") or 0.0),
            )

        try:
            self.write_json(await loop.run_in_executor(INTERACTIVE_EXECUTOR, _work))
        except Exception as exc:
            self.write_json({"error": str(exc)}, status=400)


def _ensure_sys19_desk_sync(force: bool = False, full: bool = False) -> dict[str, Any]:
    base = _SYS19_DESK_CACHE.get("default")
    if base is None:
        snap = _hydrate_from_snapshot("sys19_desk.json")
        if snap and snap.get("engines"):
            base = snap
            _SYS19_DESK_CACHE["default"] = base
        else:
            disk = internet_frontier_desk.load_cached_sys19_desk()
            if disk is not None and _is_payload_fresh(disk, internet_frontier_desk.CACHE_PATH, max_age_sec=12 * 3600):
                base = disk
                _SYS19_DESK_CACHE["default"] = base
    if not force and base is not None:
        return base
    if force and not full and base is not None:
        live = internet_frontier_desk.fetch_all_live_feeds(timeout=6.0)
        merged = internet_frontier_desk.merge_sys19_live_pure(base, live)
        _SYS19_DESK_CACHE["default"] = merged
        try:
            raw_json = json.dumps(merged, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
            internet_frontier_desk.CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
            internet_frontier_desk.CACHE_PATH.write_text(raw_json, encoding="utf-8")
        except Exception:
            pass
        return merged
    rep = internet_frontier_desk.build_sys19_desk_snapshot(fetch_live=True, write_cache=True, timeout=6.0)
    _SYS19_DESK_CACHE["default"] = rep
    return rep


class Sys19DeskHandler(BaseAPIHandler):
    async def get(self) -> None:
        force = self.get_argument("refresh", "0") == "1"
        full = self.get_argument("full", "0") == "1"
        loop = asyncio.get_running_loop()
        self.write_json(
            await loop.run_in_executor(
                INTERACTIVE_EXECUTOR if (force and not full) else EXECUTOR,
                lambda: _ensure_sys19_desk_sync(force=force, full=full),
            )
        )


class Sys19CalcHandler(BaseAPIHandler):
    async def post(self) -> None:
        body = self.parse_json_body()
        loop = asyncio.get_running_loop()

        def _work() -> dict[str, Any]:
            snap = _ensure_sys19_desk_sync(force=False)
            return internet_frontier_desk.run_sys19_calc_pure(snap, body)

        try:
            self.write_json(await loop.run_in_executor(INTERACTIVE_EXECUTOR, _work))
        except Exception as exc:
            self.write_json({"error": str(exc)}, status=400)


class SurvivorshipDigestHandler(BaseAPIHandler):
    async def get(self) -> None:
        force = self.get_argument("refresh", "0") == "1"
        loop = asyncio.get_running_loop()
        self.write_json(await loop.run_in_executor(EXECUTOR, lambda: _ensure_surv_digest_sync(force=force)))


class ExpansionCalcHandler(BaseAPIHandler):
    async def post(self) -> None:
        body = self.parse_json_body()
        loop = asyncio.get_running_loop()

        def _work() -> dict[str, Any]:
            mode = str(body.get("mode") or "factor_combine").strip().lower()
            if mode == "funding_carry":
                inf = (_ensure_intraday_sync(force=False).get("funding_lab")) or {}
                return cockpit_pure.simulate_funding_carry_pure(
                    dates=inf.get("dates") or [],
                    coin_daily_funding_pct=inf.get("coin_daily_pct") or {},
                    selected_coins=body.get("selected_coins") or list((inf.get("coin_daily_pct") or {}).keys()),
                    capital_usd=float(body.get("capital_usd") or 10000.0),
                    leverage=float(body.get("leverage") if body.get("leverage") is not None else 1.0),
                    fee_bps_rt=float(body.get("fee_bps_rt") if body.get("fee_bps_rt") is not None else 12.0),
                    neg_stop_pct=float(body.get("neg_stop_pct") if body.get("neg_stop_pct") is not None else -0.03),
                )
            if mode == "survivorship":
                sd = (_ensure_surv_digest_sync(force=False).get("survivorship_audit")) or {}
                rows = sd.get("rows") or []
                sid = str(body.get("strategy_id") or (rows[0]["id"] if rows else ""))
                r0 = next((r for r in rows if r["id"] == sid), rows[0] if rows else {"id": sid, "base_cagr_pct": 12.0, "base_vol_pct": 14.0, "base_sharpe": 0.9, "base_mdd_pct": -18.0, "avg_holdings": 12})
                return cockpit_pure.simulate_survivorship_stress_pure(
                    {
                        "id": r0["id"],
                        "cagr_pct": r0["base_cagr_pct"],
                        "vol_pct": r0.get("base_vol_pct", 14.0),
                        "sharpe": r0["base_sharpe"],
                        "max_dd_pct": r0["base_mdd_pct"],
                    },
                    annual_bankruptcy_pct=float(body.get("annual_bankruptcy_pct") if body.get("annual_bankruptcy_pct") is not None else 2.0),
                    delist_loss_pct=float(body.get("delist_loss_pct") if body.get("delist_loss_pct") is not None else -90.0),
                    haircut_bps=float(body.get("haircut_bps") if body.get("haircut_bps") is not None else 100.0),
                    avg_holdings=int(body.get("avg_holdings") or r0.get("avg_holdings") or 12),
                )
            fl = _ensure_factor_lab_sync(force=False)
            return cockpit_pure.combine_factors_pure(
                weights_map=body.get("weights_map") or fl.get("default_weights") or {},
                factor_catalog=fl.get("factors") or [],
                ic_corr_matrix=fl.get("ic_corr_matrix") or [],
                stock_zscores=fl.get("stock_zscores") or {},
            )

        self.write_json(await loop.run_in_executor(EXECUTOR, _work))


class WeeklyDigestSendHandler(BaseAPIHandler):
    async def post(self) -> None:
        body = self.parse_json_body()
        loop = asyncio.get_running_loop()

        def _work() -> dict[str, Any]:
            sd = _ensure_surv_digest_sync(force=False)
            text = str(body.get("digest_text") or (sd.get("weekly_digest") or {}).get("digest_text") or "")
            saved = db.get_alert_settings()
            eff = {**saved, **{k: v for k, v in (body or {}).items() if k in ("telegram_bot_token", "telegram_chat_id", "discord_webhook_url") and v}}
            return webhook_alerts.dispatch_weekly_digest(eff, text, record_history_fn=db.record_alert_event)

        self.write_json(await loop.run_in_executor(EXECUTOR, _work))


def _ensure_qp_screener_sync(force: bool = False) -> dict[str, Any]:
    if not force and "default" in _QP_SCREENER_CACHE:
        return _QP_SCREENER_CACHE["default"]
    if not force:
        snap = _hydrate_from_snapshot("quantpedia_screener.json")
        if snap:
            _QP_SCREENER_CACHE["default"] = snap
            return snap
    rep = quantpedia_lab.build_quantpedia_screener_report(
        get_prices(),
        db.get_all_backtest_results(),
        db.get_all_robustness_results(),
    )
    _QP_SCREENER_CACHE["default"] = rep
    return rep


class QuantpediaScreenerHandler(BaseAPIHandler):
    async def get(self) -> None:
        force = self.get_argument("refresh", "0") == "1"
        loop = asyncio.get_running_loop()
        rep = await loop.run_in_executor(EXECUTOR, lambda: _ensure_qp_screener_sync(force=force))
        self.write_json(rep)


class QuantpediaShannonSimHandler(BaseAPIHandler):
    async def post(self) -> None:
        body = self.parse_json_body()
        loop = asyncio.get_running_loop()

        def _work() -> dict[str, Any]:
            qp = _ensure_qp_screener_sync(force=False)
            wk = ((qp.get("shannon_crypto_audit") or {}).get("weekly_series")) or {}
            return cockpit_pure.simulate_shannon_rebal_pure(
                weekly_dates=wk.get("dates") or [],
                weekly_returns=wk.get("returns") or [],
                coin_labels=wk.get("coins") or [],
                rebal_weeks=int(body.get("rebal_weeks") or 1),
                cash_pct=float(body.get("cash_pct") if body.get("cash_pct") is not None else 0.0),
                fee_bps=float(body.get("fee_bps") if body.get("fee_bps") is not None else 10.0),
            )

        self.write_json(await loop.run_in_executor(EXECUTOR, _work))


def _ensure_quant_academy_sync(force: bool = False) -> dict[str, Any]:
    if not force and "default" in _QUANT_ACADEMY_CACHE:
        return _QUANT_ACADEMY_CACHE["default"]
    if not force:
        snap = _hydrate_from_snapshot("quant_academy.json")
        if snap:
            _QUANT_ACADEMY_CACHE["default"] = snap
            return snap
    rep = quant_academy.build_quant_academy_report(
        get_prices(),
        db.get_all_backtest_results(),
        db.get_all_robustness_results(),
    )
    _QUANT_ACADEMY_CACHE["default"] = rep
    return rep


class QuantAcademyHandler(BaseAPIHandler):
    async def get(self) -> None:
        force = self.get_argument("refresh", "0") == "1"
        loop = asyncio.get_running_loop()
        rep = await loop.run_in_executor(EXECUTOR, lambda: _ensure_quant_academy_sync(force=force))
        self.write_json(rep)


class QuantAcademyCalcHandler(BaseAPIHandler):
    async def post(self) -> None:
        body = self.parse_json_body()
        loop = asyncio.get_running_loop()

        def _work() -> dict[str, Any]:
            mode = str(body.get("mode") or "drawdown").strip().lower()
            if mode == "custom_rp":
                ac = _ensure_quant_academy_sync(force=False)
                rp = ac.get("risk_parity_infographic") or {}
                return cockpit_pure.compute_risk_contribution_pure(
                    weights_pct=body.get("weights_pct") or {},
                    assets=rp.get("assets") or ["SPY", "EFA", "GLD", "IEF"],
                    cov_ann=rp.get("cov_ann") or [],
                    mean_ann_pct=rp.get("mean_ann_pct") or [],
                )
            if mode == "black_scholes":
                return cockpit_pure.compute_black_scholes_pure(
                    spot=float(body.get("spot") or 100.0),
                    strike=float(body.get("strike") or 100.0),
                    days_to_exp=int(body.get("days_to_exp") or 45),
                    vol_pct=float(body.get("vol_pct") or 20.0),
                    rate_pct=float(body.get("rate_pct") if body.get("rate_pct") is not None else 4.5),
                    option_type=str(body.get("option_type") or "call"),
                )
            return cockpit_pure.compute_drawdown_recovery_pure(
                drawdown_pct=float(body.get("drawdown_pct") if body.get("drawdown_pct") is not None else -25.0),
                expected_cagr_pct=float(body.get("expected_cagr_pct") if body.get("expected_cagr_pct") is not None else 12.0),
                capital_usd=float(body.get("capital_usd") if body.get("capital_usd") is not None else 10000.0),
                monthly_dca_usd=float(body.get("monthly_dca_usd") if body.get("monthly_dca_usd") is not None else 0.0),
            )

        self.write_json(await loop.run_in_executor(EXECUTOR, _work))


class DslPresetsHandler(BaseAPIHandler):
    async def get(self) -> None:
        force = self.get_argument("refresh", "0") == "1"
        if not force and "default" in _DSL_PRESETS_CACHE:
            self.write_json(_DSL_PRESETS_CACHE["default"])
            return
        if not force:
            snap = _hydrate_from_snapshot("dsl_presets.json")
            if snap:
                _DSL_PRESETS_CACHE["default"] = snap
                self.write_json(snap)
                return
        loop = asyncio.get_running_loop()

        def _work() -> dict[str, Any]:
            rep = rule_dsl_builder.build_dsl_presets_snapshot(get_prices())
            _DSL_PRESETS_CACHE["default"] = rep
            return rep

        self.write_json(await loop.run_in_executor(EXECUTOR, _work))


class DslParseHandler(BaseAPIHandler):
    async def post(self) -> None:
        body = self.parse_json_body()
        prompt = str(body.get("prompt") or "")
        yt_url = str(body.get("youtube_url") or "")
        loop = asyncio.get_running_loop()

        def _work() -> dict[str, Any]:
            prices = get_prices()
            return cockpit_pure.parse_strategy_prompt_pure(prompt, youtube_url=yt_url, known_tickers=list(prices.columns))

        self.write_json(await loop.run_in_executor(EXECUTOR, _work))


class DslTestHandler(BaseAPIHandler):
    async def post(self) -> None:
        body = self.parse_json_body()
        spec = body.get("dsl_spec") or body
        cost_bps = float(body.get("cost_bps") if body.get("cost_bps") is not None else DEFAULT_COST_BPS)
        loop = asyncio.get_running_loop()

        def _work() -> dict[str, Any]:
            return rule_dsl_builder.test_dsl_strategy(get_prices(), spec, cost_bps=cost_bps)

        try:
            self.write_json(await loop.run_in_executor(EXECUTOR, _work))
        except Exception as exc:
            self.write_json({"error": str(exc)}, status=400)


class DslPromoteHandler(BaseAPIHandler):
    async def post(self) -> None:
        body = self.parse_json_body()
        spec = body.get("dsl_spec") or {}
        tickers = [str(t).strip().upper() for t in (spec.get("tickers") or ["QQQ", "SPY"])]
        name_en = str(spec.get("name_en") or "Custom DSL Strategy").strip()
        name_th = str(spec.get("name_th") or name_en).strip()
        strategy_id = f"custom_dsl_{_slugify(name_en)}_{int(time.time()) % 10000}"
        custom_spec = {
            "strategy_id": strategy_id,
            "name_en": name_en,
            "name_th": name_th,
            "branch_id": "momentum_rotation" if spec.get("mode") == "momentum_rank" else "trend_following",
            "template_id": "dsl_rule_graph",
            "paper_title": name_en,
            "paper_authors": "Rule-to-Backtest DSL Builder",
            "paper_year": 2026,
            "paper_url": str(body.get("youtube_url") or ""),
            "summary_th": str(body.get("summary_th") or "สร้างและทดสอบจาก Safe Rule-to-Backtest DSL Builder (T+1 ไร้ eval/exec)"),
            "tickers": tickers,
            "params": dict(spec),
        }
        loop = asyncio.get_running_loop()

        def _work() -> dict[str, Any]:
            prices = get_prices(list(dict.fromkeys(tickers + [str(spec.get("defensive_asset") or "SHY"), BENCHMARK_TICKER, RISK_FREE_TICKER])))
            res = run_strategy_backtest(strategy_id, prices, params=dict(spec), cost_bps=DEFAULT_COST_BPS, eval_start=DEFAULT_EVAL_START, custom_spec=custom_spec, trial_source="dsl_promote")
            db.save_custom_strategy(custom_spec)
            ev = res["evaluation"]
            db.save_backtest_result(strategy_id, ev["passed"], ev["grade"], ev["score"], ev["max_score"], res["metrics"], res["equity"], res["params"], res["cost_bps"], res["eval_start"])
            return res

        try:
            res = await loop.run_in_executor(EXECUTOR, _work)
            overview = await loop.run_in_executor(EXECUTOR, _build_overview_payload)
            self.write_json({"strategy_id": strategy_id, "result": res, "overview": overview}, status=201)
        except Exception as exc:
            self.write_json({"error": str(exc)}, status=400)


class VelocitySurgeReportHandler(BaseAPIHandler):
    async def get(self) -> None:
        force = self.get_argument("refresh", "0") == "1"
        if not force and "default" in _VELOCITY_SURGE_CACHE:
            self.write_json(_VELOCITY_SURGE_CACHE["default"])
            return
        loop = asyncio.get_running_loop()

        def _work() -> dict[str, Any]:
            prices = get_prices(velocity_surge.VELOCITY_ALL_UNIVERSE)
            rep = velocity_surge.build_velocity_surge_report(prices)
            _VELOCITY_SURGE_CACHE["default"] = rep
            return rep

        rep = await loop.run_in_executor(EXECUTOR, _work)
        self.write_json(rep)


class VelocitySurgeSimulateHandler(BaseAPIHandler):
    async def post(self) -> None:
        body = self.parse_json_body()
        params: dict[str, Any] = dict(velocity_surge.VELOCITY_HYPER_2X_DEFAULT_PARAMS)
        if body.get("preset_id"):
            pid = str(body["preset_id"]).strip()
            for xid, _, _, pcfg in velocity_surge.VELOCITY_PRESETS:
                if xid == pid:
                    params = dict(pcfg)
                    break
        if body.get("include_btc") is not None:
            params["include_btc"] = bool(body["include_btc"])
        for ik in ("top_k", "rank_buf", "min_hold", "max_per_sec"):
            if body.get(ik) is not None:
                params[ik] = int(body[ik])
        for fk in ("swap_margin", "max_gross", "target_vol", "asset_cap", "trail_stop", "dd_brake_1", "dd_brake_2", "dd_brake_3", "inertia"):
            if body.get(fk) is not None:
                v = float(body[fk])
                if fk in ("target_vol", "asset_cap", "inertia") and v > 1.0:
                    v = v / 100.0
                elif fk in ("trail_stop", "dd_brake_1", "dd_brake_2", "dd_brake_3"):
                    if v > 1.0:
                        v = -abs(v) / 100.0
                    elif v < -1.0:
                        v = v / 100.0
                    elif v > 0.0:
                        v = -abs(v)
                params[fk] = v
        cost_bps = float(body.get("cost_bps", DEFAULT_COST_BPS))
        loop = asyncio.get_running_loop()

        def _work() -> dict[str, Any]:
            prices = get_prices(velocity_surge.VELOCITY_ALL_UNIVERSE)
            return velocity_surge.build_velocity_surge_report(prices, params=params, cost_bps=cost_bps)

        try:
            rep = await loop.run_in_executor(INTERACTIVE_EXECUTOR, _work)
            self.write_json(rep)
        except Exception as exc:
            self.write_json({"error": str(exc)}, status=400)


class QuantVIReportHandler(BaseAPIHandler):
    async def get(self) -> None:
        force = self.get_argument("refresh", "0") == "1"
        if not force and "default" in _QUANT_VI_CACHE:
            self.write_json(_QUANT_VI_CACHE["default"])
            return

        loop = asyncio.get_running_loop()

        def _work() -> dict[str, Any]:
            prices = get_prices(quant_vi_compounder.QUANT_VI_UNIVERSE)
            rep = quant_vi_compounder.build_quant_vi_report(prices)
            _QUANT_VI_CACHE["default"] = rep
            return rep

        rep = await loop.run_in_executor(EXECUTOR, _work)
        self.write_json(rep)


class QuantVISimulateHandler(BaseAPIHandler):
    async def post(self) -> None:
        body = self.parse_json_body()
        params: dict[str, Any] = dict(quant_vi_compounder.QUALITY_VI_DEFAULT_PARAMS)
        if body.get("top_k") is not None:
            params["top_k"] = int(body["top_k"])
        for k in ["w_val", "w_qual", "w_fscore", "w_fortress", "min_f_score", "min_z_score", "target_vol", "dd_brake_1", "dd_brake_2", "dd_brake_3", "stock_crash_stop"]:
            if k in body and body[k] is not None:
                v = float(body[k])
                if k in ("w_val", "w_qual", "w_fscore", "w_fortress", "target_vol") and v > 1.0:
                    v = v / 100.0
                elif k in ("dd_brake_1", "dd_brake_2", "dd_brake_3", "stock_crash_stop"):
                    if v > 1.0:
                        v = -abs(v) / 100.0
                    elif v < -1.0:
                        v = v / 100.0
                params[k] = v
        if body.get("trend_filter") is not None:
            params["trend_filter"] = bool(body["trend_filter"])
        if body.get("use_regime_shield") is not None:
            params["use_regime_shield"] = bool(body["use_regime_shield"])
        cost_bps = float(body.get("cost_bps", DEFAULT_COST_BPS))

        loop = asyncio.get_running_loop()

        def _work() -> dict[str, Any]:
            prices = get_prices(quant_vi_compounder.QUANT_VI_UNIVERSE)
            return quant_vi_compounder.build_quant_vi_report(prices, params=params, cost_bps=cost_bps)

        try:
            rep = await loop.run_in_executor(EXECUTOR, _work)
            self.write_json(rep)
        except Exception as exc:
            self.write_json({"error": str(exc)}, status=400)


def _ensure_tracker_payload(force: bool = False) -> dict[str, Any]:
    """Build or return cached unified 7-track Rebalance & DD-Brake tracker payload."""
    if not force and "default" in _TRACKER_CACHE:
        return _TRACKER_CACHE["default"]

    if force or "default" not in _KELLY_COMPOUNDER_CACHE:
        prices_kel = get_prices(kelly_hyper_compounder.KELLY_ALL_UNIVERSE)
        _KELLY_COMPOUNDER_CACHE["default"] = kelly_hyper_compounder.build_kelly_compounder_report(prices_kel)
    if force or "default" not in _VELOCITY_SURGE_CACHE:
        prices_vel = get_prices(velocity_surge.VELOCITY_ALL_UNIVERSE)
        _VELOCITY_SURGE_CACHE["default"] = velocity_surge.build_velocity_surge_report(prices_vel)
    if force or "default" not in _QUANT_VI_CACHE:
        prices_vi = get_prices(quant_vi_compounder.QUANT_VI_UNIVERSE)
        _QUANT_VI_CACHE["default"] = quant_vi_compounder.build_quant_vi_report(prices_vi)
    if force or "default" not in _GLOBAL_ROTATION_CACHE:
        prices_glb = get_prices(STRATEGIES["global_multi_asset_btc_rot"]["universe"])
        _GLOBAL_ROTATION_CACHE["default"] = global_rotation.build_global_rotation_report(prices_glb)
    if force or "default" not in _CLENOW_ADAPTIVE_CACHE:
        prices_clw = get_prices(clenow_adaptive.CLENOW_ADAPTIVE_UNIVERSE)
        _CLENOW_ADAPTIVE_CACHE["default"] = clenow_adaptive.build_clenow_adaptive_report(
            prices_clw, include_stress=True
        )

    kel_rep = _KELLY_COMPOUNDER_CACHE["default"]
    vel_rep = _VELOCITY_SURGE_CACHE["default"]
    vi_rep = _QUANT_VI_CACHE["default"]
    glb_rep = _GLOBAL_ROTATION_CACHE["default"]
    clw_rep = _CLENOW_ADAPTIVE_CACHE["default"]

    kel_act = kel_rep.get("active", {})
    kel_safe = kel_rep.get("safepass", {})
    kel_safe_diag = kel_rep.get("safepass_diagnostics", {})
    kel_cash = kel_rep.get("cash_1x", {})
    kel_cash_diag = kel_rep.get("cash_1x_diagnostics", {})
    kel_etf = kel_rep.get("etf_only_1x", {})
    kel_etf_diag = kel_rep.get("etf_only_1x_diagnostics", {})
    glb_m = glb_rep.get("comparison", {}).get("with_btc", {})
    clw_m = clw_rep.get("comparison", {}).get("adaptive_11sector", {})

    tracks = {
        "kelly_hyper": {
            "id": "kelly_hyper",
            "strategy_id": "apex_kelly_hyper_compounder",
            "title_th": "🔥 Apex Kelly 2.0x",
            "subtitle_th": "85 Multi-Asset (หุ้น 11 กลุ่ม + BTC + ทอง/น้ำมัน/ทองแดง/FX/TLT + SHY Margin) • 3-Tier DD Brake",
            "cagr_pct": kel_act.get("cagr_pct"),
            "sharpe": kel_act.get("sharpe"),
            "max_drawdown_pct": kel_act.get("max_drawdown_pct"),
            "passed": bool(kel_act.get("passed", False)),
            "monthly_tracker": kel_rep.get("monthly_tracker", {}),
            "protection_events": kel_rep.get("protection_events", []),
            "protection_summary": kel_rep.get("protection_summary", {}),
        },
        "kelly_safe": {
            "id": "kelly_safe",
            "strategy_id": "apex_kelly_safe_pass",
            "title_th": "🛡️ Kelly Safe-Pass 1.5x",
            "subtitle_th": "รุ่นผ่านเกณฑ์สถาบัน 5/5 (Grade A) • คันเร่ง 1.5x + DD Brake (-11%/-17%/-22%)",
            "cagr_pct": kel_safe.get("cagr_pct"),
            "sharpe": kel_safe.get("sharpe"),
            "max_drawdown_pct": kel_safe.get("max_drawdown_pct"),
            "passed": bool(kel_safe.get("passed", True)),
            "monthly_tracker": kel_safe_diag.get("monthly_tracker", {}),
            "protection_events": kel_safe_diag.get("protection_events", []),
            "protection_summary": kel_safe_diag.get("protection_summary", {}),
        },
        "kelly_cash_1x": {
            "id": "kelly_cash_1x",
            "strategy_id": "apex_kelly_cash_1x",
            "title_th": "💵 1.0x Cash Compounder (No Leverage)",
            "subtitle_th": "เงินสด 100% ไม่กู้ Margin (Max Gross ≤ 1.0x • หุ้น 11 กลุ่ม + BTC ≤ 32% + Macro + SHY) • 3-Tier DD Brake (-12%/-18%/-24%)",
            "cagr_pct": kel_cash.get("cagr_pct"),
            "sharpe": kel_cash.get("sharpe"),
            "max_drawdown_pct": kel_cash.get("max_drawdown_pct"),
            "passed": bool(kel_cash.get("passed", True)),
            "monthly_tracker": kel_cash_diag.get("monthly_tracker", {}),
            "protection_events": kel_cash_diag.get("protection_events", []),
            "protection_summary": kel_cash_diag.get("protection_summary", {}),
        },
        "kelly_etf_1x": {
            "id": "kelly_etf_1x",
            "strategy_id": "apex_kelly_etf_1x",
            "title_th": "🏦 1.0x Stock & ETF-Only",
            "subtitle_th": "หุ้น & ETF สหรัฐฯ 100% ไม่มี Forex/Futures (USO+CPER+UUP+GLD+TLT+QQQ+73 หุ้น+IBIT) • No Leverage • PASS 5/5",
            "cagr_pct": kel_etf.get("cagr_pct"),
            "sharpe": kel_etf.get("sharpe"),
            "max_drawdown_pct": kel_etf.get("max_drawdown_pct"),
            "passed": bool(kel_etf.get("passed", True)),
            "monthly_tracker": kel_etf_diag.get("monthly_tracker", {}),
            "protection_events": kel_etf_diag.get("protection_events", []),
            "protection_summary": kel_etf_diag.get("protection_summary", {}),
        },
        "velocity_surge_1x": {
            "id": "velocity_surge_1x",
            "strategy_id": "apex_velocity_surge_1x",
            "title_th": "⚡ Velocity Surge 1.0x (Daily)",
            "subtitle_th": "คัดกรองหุ้น & ETF พุ่งแรง สับเปลี่ยนรายวัน T+1 (~105 สินทรัพย์) • Breakout + Takeover Swap + Trailing Stop -14%",
            "cagr_pct": (vel_rep.get("pure_1x") or {}).get("cagr_pct"),
            "sharpe": (vel_rep.get("pure_1x") or {}).get("sharpe"),
            "max_drawdown_pct": (vel_rep.get("pure_1x") or {}).get("max_drawdown_pct"),
            "passed": bool((vel_rep.get("pure_1x") or {}).get("passed", True)),
            "monthly_tracker": (vel_rep.get("pure_1x_diagnostics") or {}).get("monthly_tracker", {}),
            "protection_events": (vel_rep.get("pure_1x_diagnostics") or {}).get("protection_events", []),
            "protection_summary": (vel_rep.get("pure_1x_diagnostics") or {}).get("protection_summary", {}),
        },
        "velocity_rocket_2x": {
            "id": "velocity_rocket_2x",
            "strategy_id": "apex_velocity_rocket_2x",
            "title_th": "🚀 Velocity Rocket 2.0x (Daily)",
            "subtitle_th": "รุ่นเร่งกำลังสูงสุด 2.0x (+BTC/IBIT) สับเปลี่ยนรายวัน • Max-CAGR พร้อม 3-Tier DD Brake",
            "cagr_pct": (vel_rep.get("active") or {}).get("cagr_pct"),
            "sharpe": (vel_rep.get("active") or {}).get("sharpe"),
            "max_drawdown_pct": (vel_rep.get("active") or {}).get("max_drawdown_pct"),
            "passed": bool((vel_rep.get("active") or {}).get("passed", False)),
            "monthly_tracker": (vel_rep.get("diagnostics") or {}).get("monthly_tracker", {}),
            "protection_events": (vel_rep.get("diagnostics") or {}).get("protection_events", []),
            "protection_summary": (vel_rep.get("diagnostics") or {}).get("protection_summary", {}),
        },
        "quant_vi": {
            "id": "quant_vi",
            "strategy_id": "quant_vi_quality_compounder",
            "title_th": "💎 Quant VI Compounder",
            "subtitle_th": "งบการเงิน SEC XBRL 10-K/10-Q (73 หุ้นสหรัฐฯ • F-Score + ROIC + EY + Altman Z) • Regime Shield & DD Brake",
            "cagr_pct": vi_rep.get("active", {}).get("cagr_pct"),
            "sharpe": vi_rep.get("active", {}).get("sharpe"),
            "max_drawdown_pct": vi_rep.get("active", {}).get("max_drawdown_pct"),
            "passed": bool(vi_rep.get("active", {}).get("passed", True)),
            "monthly_tracker": vi_rep.get("monthly_tracker", {}),
            "protection_events": vi_rep.get("protection_events", []),
            "protection_summary": vi_rep.get("protection_summary", {}),
        },
        "global_btc": {
            "id": "global_btc",
            "strategy_id": "global_multi_asset_btc_rot",
            "title_th": "🌍 Global Multi-Asset + BTC",
            "subtitle_th": "โยก 13 สินทรัพย์โลก (QQQ/SPY/IWM/EFA/EEM/VNQ + BTC + GLD/DBC/TLT/IEF/TIP/SHY) • BTC -20% Guard & Vol Brake",
            "cagr_pct": glb_m.get("cagr_pct"),
            "sharpe": glb_m.get("sharpe"),
            "max_drawdown_pct": glb_m.get("max_drawdown_pct"),
            "passed": bool(glb_m.get("passed", True)),
            "monthly_tracker": glb_rep.get("monthly_tracker", {}),
            "protection_events": glb_rep.get("protection_events", []),
            "protection_summary": glb_rep.get("protection_summary", {}),
        },
        "clenow_11sec": {
            "id": "clenow_11sec",
            "strategy_id": "stock_clenow_11sector_adaptive",
            "title_th": "🚀 Clenow 2.0 11-Sector",
            "subtitle_th": "หมุนเวียน 73 หุ้น 11 กลุ่ม + SPY Bear Gate (< SMA200 → GLD/SHY) + Daily Crash Circuit Breaker",
            "cagr_pct": clw_m.get("cagr_pct"),
            "sharpe": clw_m.get("sharpe"),
            "max_drawdown_pct": clw_m.get("max_drawdown_pct"),
            "passed": bool(clw_m.get("passed", True)),
            "monthly_tracker": clw_rep.get("monthly_tracker", {}),
            "protection_events": clw_rep.get("protection_events", []),
            "protection_summary": clw_rep.get("protection_summary", {}),
        },
    }

    payload = sanitize_json(
        {
            "as_of_date": kel_rep.get("as_of_date") or glb_rep.get("as_of_date") or clw_rep.get("as_of_date"),
            "tracks": tracks,
        }
    )
    _TRACKER_CACHE["default"] = payload
    return payload


class RebalanceTrackerHandler(BaseAPIHandler):
    async def get(self) -> None:
        force = self.get_argument("refresh", "0") == "1"
        if not force and "default" in _TRACKER_CACHE:
            self.write_json(_TRACKER_CACHE["default"])
            return

        loop = asyncio.get_running_loop()
        payload = await loop.run_in_executor(EXECUTOR, lambda: _ensure_tracker_payload(force=force))
        self.write_json(payload)


def _compute_broker_plan_sync(req: dict[str, Any] | None = None) -> dict[str, Any]:
    tracker_rep = _ensure_tracker_payload(force=False)
    if "default" not in _ALL_WEATHER_CACHE:
        prices_aw = get_prices(all_weather.ALL_WEATHER_UNIVERSE)
        _ALL_WEATHER_CACHE["default"] = all_weather.build_all_weather_report(prices_aw)
    prices = get_prices()
    return broker_planner.calculate_broker_allocation_plan(
        prices=prices,
        tracker_tracks=tracker_rep.get("tracks", {}),
        all_weather_rep=_ALL_WEATHER_CACHE.get("default"),
        kelly_rep=_KELLY_COMPOUNDER_CACHE.get("default"),
        req=req,
    )


class BrokerPlannerMetaHandler(BaseAPIHandler):
    async def get(self) -> None:
        loop = asyncio.get_running_loop()

        def _work() -> dict[str, Any]:
            live_fx, fx_date = get_live_usdthb_rate(force_refresh=False)
            default_plan = _compute_broker_plan_sync(
                {
                    "strategy_key": "kelly_etf_1x",
                    "basis_mode": "last_active",
                    "btc_mode": "ibit",
                    "currency": "THB",
                    "fx_rate": live_fx,
                    "initial_capital": 100000,
                    "monthly_dca": 10000,
                    "dca_mode": "smart_rebalance",
                    "allow_fractional": True,
                }
            )
            return {
                "strategies": broker_planner.SUPPORTED_PLANNER_STRATEGIES,
                "default_fx_rate": live_fx,
                "fx_as_of_date": fx_date,
                "default_plan": default_plan,
            }

        res = await loop.run_in_executor(EXECUTOR, _work)
        self.write_json(res)


class BrokerPlannerCalculateHandler(BaseAPIHandler):
    async def post(self) -> None:
        body = self.parse_json_body()
        loop = asyncio.get_running_loop()
        try:
            plan = await loop.run_in_executor(EXECUTOR, lambda: _compute_broker_plan_sync(body))
            self.write_json(plan)
        except Exception as exc:
            self.write_json({"error": str(exc)}, status=400)


def _ensure_exness_tracker_snapshot(force: bool = False) -> dict[str, Any]:
    if not force and "default" in _EXNESS_PLANNER_CACHE:
        return _EXNESS_PLANNER_CACHE["default"]
    prices = get_prices()
    saved = db.get_all_backtest_results()
    live_fx, fx_date = get_live_usdthb_rate(force_refresh=False)
    snap = exness_trade_planner.build_exness_tracker_snapshot(
        prices=prices,
        saved_backtests=saved,
        live_fx=live_fx,
        fx_date=fx_date,
    )
    _EXNESS_PLANNER_CACHE["default"] = snap
    return snap


class ExnessPlannerMetaHandler(BaseAPIHandler):
    async def get(self) -> None:
        force = self.get_argument("refresh", "0") == "1"
        loop = asyncio.get_running_loop()

        def _work() -> dict[str, Any]:
            snap = _ensure_exness_tracker_snapshot(force=force)
            live_fx, fx_date = get_live_usdthb_rate(force_refresh=False)
            default_plan = exness_trade_planner.calculate_exness_trade_plan(
                snap,
                {
                    "strategy_id": "ai_exness_uncorr_nexus_ls",
                    "basis_mode": "live",
                    "currency": "THB",
                    "fx_rate": live_fx,
                    "capital": 100000,
                    "account_type": "standard",
                    "broker_leverage": 200,
                    "sizing_mode": "portfolio_weight",
                    "exposure_mult": 1.0,
                    "max_risk_pct": 5.0,
                    "sl_atr_mult": 2.0,
                },
            )
            return {
                "strategies": exness_trade_planner.EXNESS_PLANNER_STRATEGIES,
                "default_fx_rate": live_fx,
                "fx_as_of_date": fx_date,
                "contract_specs": snap.get("contract_specs", {}),
                "default_plan": default_plan,
            }

        res = await loop.run_in_executor(EXECUTOR, _work)
        self.write_json(res)


class ExnessPlannerCalculateHandler(BaseAPIHandler):
    async def post(self) -> None:
        body = self.parse_json_body()
        loop = asyncio.get_running_loop()
        try:
            def _work() -> dict[str, Any]:
                snap = _ensure_exness_tracker_snapshot(force=False)
                return exness_trade_planner.calculate_exness_trade_plan(snap, body)

            plan = await loop.run_in_executor(EXECUTOR, _work)
            self.write_json(plan)
        except Exception as exc:
            self.write_json({"error": str(exc)}, status=400)


def _ensure_mt5_bots_report(force: bool = False) -> dict[str, Any]:
    if not force and "default" in _MT5_BOTS_CACHE:
        return _MT5_BOTS_CACHE["default"]
    rep = exness_mt5_bots.build_mt5_bots_report(include_all_modes=True, force_refresh_ohlc=force)
    _MT5_BOTS_CACHE["default"] = rep
    return rep


class MT5BotsReportHandler(BaseAPIHandler):
    async def get(self) -> None:
        force = self.get_argument("refresh", "0") == "1"
        if not force and "default" in _MT5_BOTS_CACHE:
            self.write_json(_MT5_BOTS_CACHE["default"])
            return
        loop = asyncio.get_running_loop()
        rep = await loop.run_in_executor(EXECUTOR, lambda: _ensure_mt5_bots_report(force=force))
        self.write_json(rep)


class MT5BotsSimulateHandler(BaseAPIHandler):
    async def post(self) -> None:
        body = self.parse_json_body()
        loop = asyncio.get_running_loop()
        try:
            def _work() -> dict[str, Any]:
                risk_mode = str(body.get("risk_mode") or "balanced").strip().lower()
                initial_capital = max(float(body.get("initial_capital") or 10000.0), 10.0)
                leverage = max(float(body.get("leverage") or 200.0), 1.0)
                account_type = str(body.get("account_type") or "standard").strip().lower()
                spread_mult = max(float(body.get("spread_mult") or 1.0), 0.1)
                swap_free = bool(body.get("swap_free", True))
                magic_base = int(body.get("magic_number") or 202600)
                return exness_mt5_bots.build_mt5_bots_report(
                    risk_mode=risk_mode,
                    initial_capital=initial_capital,
                    leverage=leverage,
                    account_type=account_type,
                    spread_mult=spread_mult,
                    swap_free=swap_free,
                    magic_base=magic_base,
                    include_all_modes=True,
                )

            rep = await loop.run_in_executor(EXECUTOR, _work)
            self.write_json(rep)
        except Exception as exc:
            self.write_json({"error": str(exc)}, status=400)


class MT5BotsDownloadHandler(tornado.web.RequestHandler):
    async def get(self) -> None:
        sym = self.get_argument("symbol", "XAUUSD").strip().upper()
        risk_mode = self.get_argument("risk_mode", "balanced").strip().lower()
        fmt = self.get_argument("fmt", "mq5").strip().lower()
        leverage = max(float(self.get_argument("leverage", "200") or 200.0), 1.0)
        account_type = self.get_argument("account_type", "standard").strip().lower()
        swap_free = self.get_argument("swap_free", "1").strip().lower() not in ("0", "false", "no")
        magic = int(self.get_argument("magic", "202601") or 202601)

        rm = exness_mt5_bots.MT5_RISK_MODES.get(risk_mode, exness_mt5_bots.MT5_RISK_MODES["balanced"])
        if fmt == "master":
            content = exness_mt5_bots.generate_master_exness_mql5(
                rm, leverage=leverage, account_type=account_type, magic_base=magic, swap_free=swap_free
            )
            fname = f"AlphaVault_Exness_Master_{rm['id']}.mq5"
        elif fmt == "set":
            cfg = exness_mt5_bots.MT5_ASSET_PROFILES.get(sym, exness_mt5_bots.MT5_ASSET_PROFILES["XAUUSD"])
            content = exness_mt5_bots.generate_mt5_set_file(
                sym, cfg, rm, leverage=leverage, account_type=account_type, magic=magic, swap_free=swap_free
            )
            fname = f"AlphaVault_{sym}_{rm['id']}.set"
        else:
            cfg = exness_mt5_bots.MT5_ASSET_PROFILES.get(sym, exness_mt5_bots.MT5_ASSET_PROFILES["XAUUSD"])
            content = exness_mt5_bots.generate_single_asset_mql5(
                sym, cfg, rm, leverage=leverage, account_type=account_type, magic=magic, swap_free=swap_free
            )
            fname = f"AlphaVault_{sym}_MT5.mq5"

        self.set_header("Content-Type", "text/plain; charset=utf-8")
        self.set_header("Content-Disposition", f'attachment; filename="{fname}"')
        self.set_header("Cache-Control", "no-store")
        self.write(content)


class MT5InternetLabReportHandler(tornado.web.RequestHandler):
    async def get(self) -> None:
        force = self.get_argument("force", "0").strip().lower() in ("1", "true", "yes")
        loop = asyncio.get_running_loop()
        rep = await loop.run_in_executor(EXECUTOR, lambda: mt5_internet_lab.load_or_build_report(force=force))
        self.set_header("Content-Type", "application/json; charset=utf-8")
        self.set_header("Cache-Control", "no-store")
        self.write(json.dumps(rep, ensure_ascii=False, allow_nan=False))


class MT5InternetLabDownloadHandler(tornado.web.RequestHandler):
    async def get(self) -> None:
        strat = self.get_argument("strategy", "hull_hma_btc").strip()
        tier = self.get_argument("tier", "balanced").strip().lower()
        capital = max(float(self.get_argument("capital", "1000") or 1000.0), 50.0)
        account_type = self.get_argument("account_type", "standard").strip().lower()
        leverage = int(max(float(self.get_argument("leverage", "200") or 200.0), 10.0))
        swap_free = self.get_argument("swap_free", "1").strip().lower() not in ("0", "false", "no")
        magic = int(self.get_argument("magic", "202700") or 202700)
        kind = self.get_argument("kind", "mq5").strip().lower()
        if kind == "set":
            content, fname = mt5_internet_lab.generate_strategy_set(
                strat, tier_id=tier, leverage=leverage, swap_free=swap_free, magic=magic
            )
        else:
            content, fname = mt5_internet_lab.generate_strategy_mql5(
                strat, tier_id=tier, capital=capital, account_type=account_type,
                leverage=leverage, swap_free=swap_free, magic=magic
            )
        self.set_header("Content-Type", "text/plain; charset=utf-8")
        self.set_header("Content-Disposition", f'attachment; filename="{fname}"')
        self.set_header("Cache-Control", "no-store")
        self.write(content)


def _fetch_yahoo_splits_for_symbol(yf_sym: str, min_date: str = "2015-01-01") -> list[list[Any]]:
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{quote_plus(yf_sym)}?range=10y&interval=3mo&events=split"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 AlphaVaultQuantLab/1.3"})
        with urllib.request.urlopen(req, timeout=4) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        res = (payload.get("chart") or {}).get("result") or []
        if not res:
            return []
        sp_map = (res[0].get("events") or {}).get("splits") or {}
        out: list[list[Any]] = []
        for ev in sp_map.values():
            ts = ev.get("date")
            num = float(ev.get("numerator") or 0.0)
            den = float(ev.get("denominator") or 0.0)
            if ts is None or den <= 0.0 or num <= 0.0:
                continue
            dt_str = datetime.fromtimestamp(int(ts), tz=timezone.utc).strftime("%Y-%m-%d")
            ratio = round(num / den, 6)
            if dt_str >= min_date and abs(ratio - 1.0) > 1e-4:
                out.append([dt_str, ratio])
        out.sort(key=lambda x: x[0])
        return out
    except Exception:
        return []


def _fetch_live_quote_yahoo(ticker: str) -> dict[str, Any]:
    sym = str(ticker or "").strip().upper()
    if not sym:
        raise ValueError("ticker is required")
    yf_sym = EXNESS_SYMBOL_MAP.get(sym, sym)
    known_splits = get_known_splits_map()
    if sym in known_splits or sym in STOCK_11SECTOR_UNIVERSE:
        splits_list = known_splits.get(sym, [])
    else:
        splits_list = _fetch_yahoo_splits_for_symbol(yf_sym)
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{quote_plus(yf_sym)}?range=5d&interval=1d"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 AlphaVaultQuantLab/1.3"})
        with urllib.request.urlopen(req, timeout=6) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        res = (payload.get("chart") or {}).get("result") or []
        if res:
            meta = res[0].get("meta") or {}
            closes = (((res[0].get("indicators") or {}).get("quote") or [{}])[0]).get("close") or []
            clean_c = [float(x) for x in closes if x is not None and float(x) > 0.0]
            px = float(meta.get("regularMarketPrice") or (clean_c[-1] if clean_c else 0.0))
            prev = float(meta.get("chartPreviousClose") or (clean_c[-2] if len(clean_c) >= 2 else px))
            if px > 0.0:
                chg = round(((px / prev) - 1.0) * 100.0, 2) if prev > 0.0 else 0.0
                return {
                    "ticker": sym,
                    "yf_symbol": yf_sym,
                    "price": round(px, 5),
                    "prev_close": round(prev, 5),
                    "day_chg_pct": chg,
                    "currency": str(meta.get("currency") or "USD"),
                    "source": "yahoo_live",
                    "splits": splits_list,
                }
    except Exception:
        pass

    prices = get_prices()
    if sym in prices.columns:
        s = pd.to_numeric(prices[sym], errors="coerce").dropna()
        s = s[s > 0.0]
        if len(s) > 0:
            last_v = float(s.iloc[-1])
            prev_v = float(s.iloc[-2]) if len(s) >= 2 else last_v
            chg = round(((last_v / prev_v) - 1.0) * 100.0, 2) if prev_v > 0.0 else 0.0
            return {
                "ticker": sym,
                "yf_symbol": yf_sym,
                "price": round(last_v, 5),
                "prev_close": round(prev_v, 5),
                "day_chg_pct": chg,
                "currency": "USD",
                "source": "local_cache",
                "splits": splits_list,
            }
    raise ValueError(f"ไม่พบราคาของ {sym} ในระบบหรือ Yahoo Finance")


class PortfolioPricesHandler(BaseAPIHandler):
    async def get(self) -> None:
        force = self.get_argument("refresh", "0") == "1"
        loop = asyncio.get_running_loop()

        def _work() -> dict[str, Any]:
            all_prices = get_prices(force_refresh=force)
            live_fx, fx_date = get_live_usdthb_rate(force_refresh=force)
            latest_px: dict[str, float] = {}
            prev_px: dict[str, float] = {}
            day_chg: dict[str, float] = {}
            for col in all_prices.columns:
                s = pd.to_numeric(all_prices[col], errors="coerce").dropna()
                s = s[s > 0.0]
                if len(s) > 0:
                    sym = str(col).upper()
                    last_v = float(s.iloc[-1])
                    prev_v = float(s.iloc[-2]) if len(s) >= 2 else last_v
                    latest_px[sym] = round(last_v, 5)
                    prev_px[sym] = round(prev_v, 5)
                    day_chg[sym] = round(((last_v / prev_v) - 1.0) * 100.0, 2) if prev_v > 0.0 else 0.0
            return sanitize_json(
                {
                    "as_of_date": all_prices.index[-1].strftime("%Y-%m-%d") if len(all_prices) else "",
                    "fx_usdthb": live_fx,
                    "fx_date": fx_date,
                    "prices": latest_px,
                    "prev_prices": prev_px,
                    "day_chg_pct": day_chg,
                    "contract_specs": EXNESS_CONTRACT_SPECS,
                    "splits": get_known_splits_map(),
                }
            )

        res = await loop.run_in_executor(EXECUTOR, _work)
        self.write_json(res)


class PortfolioQuoteHandler(BaseAPIHandler):
    async def get(self) -> None:
        ticker = self.get_argument("ticker", "")
        loop = asyncio.get_running_loop()
        try:
            res = await loop.run_in_executor(EXECUTOR, lambda: _fetch_live_quote_yahoo(ticker))
            self.write_json(res)
        except Exception as exc:
            self.write_json({"error": str(exc)}, status=404)


class MyPortfoliosHandler(BaseAPIHandler):
    async def get(self) -> None:
        self.write_json({"portfolios": db.list_my_portfolios(), "storage": "sqlite"})

    async def post(self) -> None:
        body = self.parse_json_body()
        try:
            saved = db.upsert_my_portfolio(body)
            self.write_json(
                {
                    "portfolio": saved,
                    "portfolios": db.list_my_portfolios(),
                    "saved": True,
                    "storage": "sqlite",
                }
            )
        except Exception as exc:
            self.write_json({"error": str(exc)}, status=400)


class MyPortfolioItemHandler(BaseAPIHandler):
    async def delete(self, portfolio_id: str) -> None:
        reassign_to = self.get_argument("reassign_to", "").strip() or None
        try:
            res = db.delete_my_portfolio(unquote(portfolio_id), reassign_to=reassign_to)
            self.write_json(res)
        except ValueError as exc:
            self.write_json({"error": str(exc)}, status=400)


class MyPortfolioTradesHandler(BaseAPIHandler):
    async def get(self) -> None:
        pf_id = self.get_argument("portfolio_id", "").strip() or None
        self.write_json(
            {
                "trades": db.list_my_portfolio_trades(pf_id),
                "portfolios": db.list_my_portfolios(),
                "storage": "sqlite",
            }
        )

    async def post(self) -> None:
        body = self.parse_json_body()
        try:
            saved = db.upsert_my_portfolio_trade(body)
            self.write_json({"trade": saved, "saved": True, "storage": "sqlite"})
        except Exception as exc:
            self.write_json({"error": str(exc)}, status=400)

    async def delete(self) -> None:
        pf_id = self.get_argument("portfolio_id", "").strip() or None
        cnt = db.clear_my_portfolio_trades(pf_id)
        self.write_json({"deleted": True, "cleared_count": cnt, "portfolio_id": pf_id})


class MyPortfolioTradeItemHandler(BaseAPIHandler):
    async def delete(self, trade_id: str) -> None:
        ok = db.delete_my_portfolio_trade(unquote(trade_id))
        self.write_json({"deleted": ok, "trade_id": unquote(trade_id)})


_CLOUD_SYNC_PROXY_URL = os.environ.get(
    "ALPHAVAULT_CLOUD_SYNC_URL",
    "https://alpha-strategy-vault.vercel.app/api/my-portfolio/cloud-sync",
).rstrip("/")


def _proxy_cloud_sync_request(
    method: str,
    suffix: str = "",
    query: str = "",
    payload: dict[str, Any] | None = None,
) -> tuple[int, dict[str, Any]]:
    url = f"{_CLOUD_SYNC_PROXY_URL}{suffix}"
    if query:
        url = f"{url}?{query}"
    data_b = None
    hdrs = {"User-Agent": "AlphaVaultQuantLab-LocalBridge/1.4", "Accept": "application/json"}
    if payload is not None:
        data_b = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        hdrs["Content-Type"] = "application/json; charset=utf-8"
    req = urllib.request.Request(url, data=data_b, headers=hdrs, method=method)
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return int(resp.status), json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="ignore")
        try:
            return int(exc.code), json.loads(raw)
        except Exception:
            return int(exc.code), {"error": raw or f"Cloud proxy HTTP {exc.code}"}


class MyPortfolioCloudSyncStatusHandler(BaseAPIHandler):
    async def get(self) -> None:
        from api import index as cloud_sync_api

        token, store_id = cloud_sync_api._vercel_blob_config()
        if token and store_id:
            self.write_json({"configured": True, "provider": "vercel_blob_private", "region": "sin1", "bridge": "direct"})
            return
        loop = asyncio.get_running_loop()
        try:
            code, res = await loop.run_in_executor(EXECUTOR, lambda: _proxy_cloud_sync_request("GET", suffix="/status"))
            if isinstance(res, dict):
                res.setdefault("bridge", "vercel_proxy")
            self.write_json(res, status=code)
        except Exception as exc:
            self.write_json({"configured": False, "error": f"เชื่อมต่อ Cloud Sync ไม่ได้: {exc}"}, status=502)


class MyPortfolioCloudSyncHandler(BaseAPIHandler):
    async def get(self) -> None:
        from api import index as cloud_sync_api

        raw_key = self.get_argument("key", "") or self.get_argument("sync_key", "")
        token, store_id = cloud_sync_api._vercel_blob_config()
        loop = asyncio.get_running_loop()

        def _work() -> tuple[int, dict[str, Any]]:
            if token and store_id:
                try:
                    vault_id = cloud_sync_api._portfolio_vault_id(raw_key)
                    doc = cloud_sync_api._blob_read_portfolio(vault_id)
                    return 200, {
                        "configured": True,
                        "found": bool(doc),
                        "vault_hint": vault_id[:10],
                        "updated_at": doc.get("updated_at") if doc else None,
                        "server_saved_at": doc.get("server_saved_at") if doc else None,
                        "device_label": doc.get("device_label", "") if doc else "",
                        "data": doc,
                        "bridge": "direct",
                    }
                except ValueError as exc:
                    return 400, {"error": str(exc)}
                except Exception as exc:
                    return 502, {"error": f"ไม่สามารถอ่านข้อมูลจาก Cloud ได้: {exc}"}
            try:
                cloud_sync_api._normalize_sync_key(raw_key)
            except ValueError as exc:
                return 400, {"error": str(exc)}
            return _proxy_cloud_sync_request("GET", query=f"key={quote_plus(raw_key)}")

        try:
            code, res = await loop.run_in_executor(EXECUTOR, _work)
            self.write_json(res, status=code)
        except Exception as exc:
            self.write_json({"error": f"ไม่สามารถดึงข้อมูลจาก Cloud ได้: {exc}"}, status=502)

    async def post(self) -> None:
        from api import index as cloud_sync_api

        body = self.parse_json_body()
        token, store_id = cloud_sync_api._vercel_blob_config()
        loop = asyncio.get_running_loop()

        def _work() -> tuple[int, dict[str, Any]]:
            raw_key = body.get("sync_key") or body.get("key")
            raw_data = body.get("data") if isinstance(body.get("data"), dict) else body
            if token and store_id:
                try:
                    vault_id = cloud_sync_api._portfolio_vault_id(raw_key)
                    doc = cloud_sync_api._sanitize_cloud_portfolio_doc(raw_data)
                    cloud_sync_api._blob_write_portfolio(vault_id, doc)
                    return 200, {
                        "saved": True,
                        "configured": True,
                        "vault_hint": vault_id[:10],
                        "updated_at": doc["updated_at"],
                        "server_saved_at": doc["server_saved_at"],
                        "portfolios_count": len(doc["portfolios"]),
                        "trades_count": len(doc["trades"]),
                        "bridge": "direct",
                    }
                except ValueError as exc:
                    return 400, {"error": str(exc)}
                except Exception as exc:
                    return 502, {"error": f"ไม่สามารถบันทึกข้อมูลขึ้น Cloud ได้: {exc}"}
            try:
                cloud_sync_api._normalize_sync_key(raw_key)
                doc = cloud_sync_api._sanitize_cloud_portfolio_doc(raw_data)
            except ValueError as exc:
                return 400, {"error": str(exc)}
            return _proxy_cloud_sync_request("POST", payload={"sync_key": str(raw_key).strip(), "data": doc})

        try:
            code, res = await loop.run_in_executor(EXECUTOR, _work)
            self.write_json(res, status=code)
        except Exception as exc:
            self.write_json({"error": f"ไม่สามารถบันทึกข้อมูลขึ้น Cloud ได้: {exc}"}, status=502)


class RunAllBacktestHandler(BaseAPIHandler):
    async def post(self) -> None:
        _invalidate_report_caches()
        body = self.parse_json_body()
        cost_bps = float(body.get("cost_bps", DEFAULT_COST_BPS))
        eval_start = str(body.get("eval_start", DEFAULT_EVAL_START))
        criteria = body.get("criteria")
        force_refresh = bool(body.get("force_refresh_data", False))

        loop = asyncio.get_running_loop()
        await loop.run_in_executor(
            EXECUTOR,
            lambda: run_all_backtests(
                cost_bps=cost_bps,
                eval_start=eval_start,
                criteria=criteria,
                force_refresh_data=force_refresh,
            ),
        )
        await loop.run_in_executor(EXECUTOR, lambda: sync_manager.bump_data_version(mark_backtest=True))
        payload = await loop.run_in_executor(EXECUTOR, _build_overview_payload)
        self.write_json(payload)


class CriteriaHandler(BaseAPIHandler):
    async def post(self) -> None:
        body = self.parse_json_body()
        loop = asyncio.get_running_loop()
        await loop.run_in_executor(EXECUTOR, lambda: reevaluate_saved_results(body))
        await loop.run_in_executor(EXECUTOR, lambda: sync_manager.bump_data_version(mark_backtest=False))
        payload = await loop.run_in_executor(EXECUTOR, _build_overview_payload)
        self.write_json(payload)


class PaperSearchHandler(BaseAPIHandler):
    async def get(self) -> None:
        q = self.get_argument("q", "momentum trading")
        source = self.get_argument("source", "all")
        limit = int(self.get_argument("limit", "15"))
        loop = asyncio.get_running_loop()
        res = await loop.run_in_executor(
            EXECUTOR, lambda: search_open_access_papers(q, source=source, limit=limit)
        )
        self.write_json(res)


class PaperCatalogHandler(BaseAPIHandler):
    def get(self) -> None:
        branch = self.get_argument("branch", "all")
        source = self.get_argument("source", "all")
        q = self.get_argument("q", "")
        limit = int(self.get_argument("limit", "60"))
        papers = db.list_discovered_papers(branch_id=branch, source=source, query=q, limit=limit)
        for p in papers:
            p["branch_name_th"] = BRANCH_MAP.get(p.get("branch_id", ""), {}).get("name_th", "")
        stats = db.get_discovered_paper_stats()
        self.write_json({"total": stats["total"], "by_source": stats["by_source"], "papers": papers})


class SourcesHandler(BaseAPIHandler):
    async def get(self) -> None:
        loop = asyncio.get_running_loop()
        payload = await loop.run_in_executor(EXECUTOR, sync_manager.get_sources_overview)
        self.write_json(payload)


class SourcesSyncHandler(BaseAPIHandler):
    async def post(self) -> None:
        _invalidate_report_caches()
        body = self.parse_json_body()
        refresh_market = bool(body.get("refresh_market", True))
        harvest_papers = body.get("harvest_papers")
        if harvest_papers is not None:
            harvest_papers = bool(harvest_papers)
        rerun_backtests = body.get("rerun_backtests")
        if rerun_backtests is not None:
            rerun_backtests = bool(rerun_backtests)
        loop = asyncio.get_running_loop()
        sync_summary = await loop.run_in_executor(
            SYNC_EXECUTOR,
            lambda: sync_manager.run_full_sync(
                sync_type="manual",
                refresh_market=refresh_market,
                harvest_papers=harvest_papers,
                rerun_backtests=rerun_backtests,
                force_refresh_market=True,
            ),
        )
        sources = await loop.run_in_executor(EXECUTOR, sync_manager.get_sources_overview)
        overview = await loop.run_in_executor(EXECUTOR, _build_overview_payload)
        self.write_json(
            {
                "sync_summary": sync_summary,
                "sources": sources,
                "overview": overview,
                "auto_sync_status": sources.get("auto_sync_status"),
            }
        )


class SourcesScheduleHandler(BaseAPIHandler):
    def post(self) -> None:
        body = self.parse_json_body()
        patch: dict[str, Any] = {}
        if "enabled" in body and body["enabled"] is not None:
            patch["enabled"] = bool(body["enabled"])
        if "interval_hours" in body and body["interval_hours"] is not None:
            patch["interval_hours"] = min(max(float(body["interval_hours"]), 0.25), 168.0)
        if "auto_rerun_backtests" in body and body["auto_rerun_backtests"] is not None:
            patch["auto_rerun_backtests"] = bool(body["auto_rerun_backtests"])
        if "auto_harvest_papers" in body and body["auto_harvest_papers"] is not None:
            patch["auto_harvest_papers"] = bool(body["auto_harvest_papers"])
        updated = db.save_sync_settings(patch)
        self.write_json({"sync_settings": updated, "auto_sync_status": sync_manager.get_auto_sync_status()})


class AutoSyncStatusHandler(BaseAPIHandler):
    async def get(self) -> None:
        loop = asyncio.get_running_loop()
        status = await loop.run_in_executor(EXECUTOR, sync_manager.get_auto_sync_status)
        self.write_json(status)


class SavedPapersHandler(BaseAPIHandler):
    def get(self) -> None:
        self.write_json({"papers": db.list_saved_papers()})

    def post(self) -> None:
        body = self.parse_json_body()
        if not body.get("paper_id") or not body.get("title"):
            self.write_json({"error": "paper_id and title are required"}, status=400)
            return
        saved = db.save_paper(body)
        self.write_json({"paper": saved}, status=201)


class SavedPaperItemHandler(BaseAPIHandler):
    def delete(self, paper_id: str) -> None:
        pid = unquote(paper_id)
        deleted = db.delete_saved_paper(pid)
        self.write_json({"deleted": deleted, "paper_id": pid})


class CustomStrategyTestHandler(BaseAPIHandler):
    async def post(self) -> None:
        body = self.parse_json_body()
        template_id = str(body.get("template_id", "tsmom_template"))
        raw_tickers = body.get("tickers") or ["SPY", "QQQ", "EFA", "TLT", "GLD"]
        if isinstance(raw_tickers, str):
            tickers = [t.strip().upper() for t in raw_tickers.split(",") if t.strip()]
        else:
            tickers = [str(t).strip().upper() for t in raw_tickers if str(t).strip()]
        params = body.get("params") or {}
        cost_bps = float(body.get("cost_bps", DEFAULT_COST_BPS))
        eval_start = str(body.get("eval_start", DEFAULT_EVAL_START))

        loop = asyncio.get_running_loop()

        def _work() -> dict[str, Any]:
            prices = get_prices(tickers + [BENCHMARK_TICKER, RISK_FREE_TICKER])
            spec = {
                "template_id": template_id,
                "tickers": tickers,
                "params": params,
            }
            return run_strategy_backtest(
                "custom_preview",
                prices,
                params=params,
                cost_bps=cost_bps,
                eval_start=eval_start,
                custom_spec=spec,
                trial_source="custom_test",
            )

        try:
            res = await loop.run_in_executor(EXECUTOR, _work)
            self.write_json(res)
        except Exception as exc:
            self.write_json({"error": str(exc)}, status=400)


class CustomStrategyPromoteHandler(BaseAPIHandler):
    async def post(self) -> None:
        body = self.parse_json_body()
        name_en = str(body.get("name_en", "")).strip() or "Custom Research Strategy"
        name_th = str(body.get("name_th", "")).strip() or name_en
        template_id = str(body.get("template_id", "tsmom_template"))
        tmpl = next((t for t in CUSTOM_TEMPLATES if t["id"] == template_id), CUSTOM_TEMPLATES[0])
        branch_id = str(body.get("branch_id", tmpl["branch_id"]))
        if branch_id not in BRANCH_MAP:
            branch_id = tmpl["branch_id"]

        raw_tickers = body.get("tickers") or tmpl["default_tickers"]
        if isinstance(raw_tickers, str):
            tickers = [t.strip().upper() for t in raw_tickers.split(",") if t.strip()]
        else:
            tickers = [str(t).strip().upper() for t in raw_tickers if str(t).strip()]

        params = body.get("params") or tmpl["default_params"]
        cost_bps = float(body.get("cost_bps", DEFAULT_COST_BPS))
        eval_start = str(body.get("eval_start", DEFAULT_EVAL_START))

        strategy_id = body.get("strategy_id") or f"custom_{_slugify(name_en)}_{int(time.time()) % 10000}"

        spec = {
            "strategy_id": strategy_id,
            "name_en": name_en,
            "name_th": name_th,
            "branch_id": branch_id,
            "template_id": template_id,
            "paper_title": str(body.get("paper_title", name_en)),
            "paper_authors": str(body.get("paper_authors", "Open-Access Research")),
            "paper_year": body.get("paper_year"),
            "paper_url": str(body.get("paper_url", "")),
            "summary_th": str(body.get("summary_th", "")),
            "tickers": tickers,
            "params": params,
        }

        loop = asyncio.get_running_loop()

        def _work() -> dict[str, Any]:
            prices = get_prices(tickers + [BENCHMARK_TICKER, RISK_FREE_TICKER])
            res = run_strategy_backtest(
                strategy_id,
                prices,
                params=params,
                cost_bps=cost_bps,
                eval_start=eval_start,
                custom_spec=spec,
                trial_source="custom_promote",
            )
            db.save_custom_strategy(spec)
            ev = res["evaluation"]
            db.save_backtest_result(
                strategy_id,
                ev["passed"],
                ev["grade"],
                ev["score"],
                ev["max_score"],
                res["metrics"],
                res["equity"],
                res["params"],
                res["cost_bps"],
                res["eval_start"],
            )
            return res

        try:
            res = await loop.run_in_executor(EXECUTOR, _work)
            overview = await loop.run_in_executor(EXECUTOR, _build_overview_payload)
            self.write_json({"result": res, "overview": overview}, status=201)
        except Exception as exc:
            self.write_json({"error": str(exc)}, status=400)


class CustomStrategyDeleteHandler(BaseAPIHandler):
    async def delete(self, strategy_id: str) -> None:
        sid = unquote(strategy_id)
        deleted = db.delete_custom_strategy(sid)
        loop = asyncio.get_running_loop()
        overview = await loop.run_in_executor(EXECUTOR, _build_overview_payload)
        self.write_json({"deleted": deleted, "overview": overview})


class MarketPulseHandler(BaseAPIHandler):
    async def get(self) -> None:
        force = self.get_argument("refresh", "0") == "1"
        cached = _MARKET_PULSE_CACHE.get("default")
        if not force and cached and (time.time() - cached[0]) < 900.0:
            self.write_json(cached[1])
            return

        loop = asyncio.get_running_loop()

        def _work() -> dict[str, Any]:
            rep = market_pulse.build_market_pulse_snapshot(include_news=True)
            _MARKET_PULSE_CACHE["default"] = (time.time(), rep)
            return rep

        rep = await loop.run_in_executor(EXECUTOR, _work)
        self.write_json(rep)


class MarketPulseNewsHandler(BaseAPIHandler):
    async def get(self) -> None:
        topic = self.get_argument("topic", "market")
        q = self.get_argument("q", "")
        raw_tickers = self.get_argument("tickers", "")
        tickers = [t.strip().upper() for t in raw_tickers.split(",") if t.strip()]
        limit = int(self.get_argument("limit", "24") or 24)
        force = self.get_argument("refresh", "0") == "1"

        loop = asyncio.get_running_loop()
        res = await loop.run_in_executor(
            EXECUTOR,
            lambda: news_sentiment.fetch_market_news(
                topic=topic,
                query=q,
                tickers=tickers,
                limit=limit,
                force_refresh=force,
            ),
        )
        self.write_json(res)


def _ensure_cadence_snapshot(force: bool = False) -> dict[str, Any]:
    if not force and "default" in _ALPHA_CADENCE_CACHE:
        return _ALPHA_CADENCE_CACHE["default"]
    if not force:
        snap = _hydrate_from_snapshot("alpha_regen_cadence.json")
        if snap and snap.get("grids"):
            _ALPHA_CADENCE_CACHE["default"] = snap
            return snap
        disk = alpha_regen.load_cached_cadence_overview()
        if disk is not None and _is_payload_fresh(disk, alpha_regen.ALPHA_REGEN_CADENCE_CACHE_PATH, max_age_sec=12 * 3600):
            _ALPHA_CADENCE_CACHE["default"] = disk
            return disk
    rep = alpha_regen.build_cadence_study_snapshot(get_prices(), db.get_all_backtest_results())
    _ALPHA_CADENCE_CACHE["default"] = rep
    return rep


class AlphaRegenCadenceHandler(BaseAPIHandler):
    async def get(self) -> None:
        force = self.get_argument("refresh", "0") == "1"
        loop = asyncio.get_running_loop()
        snap = await loop.run_in_executor(EXECUTOR, lambda: _ensure_cadence_snapshot(force=force))
        self.write_json(
            {
                "generated_at": snap.get("generated_at"),
                "benchmark_ids": snap.get("benchmark_ids") or [],
                "available_instant_ids": list((snap.get("grids") or {}).keys()),
                "default_aggregate": snap.get("default_aggregate"),
                "default_studies": snap.get("default_studies"),
                "default_strategy_swap": snap.get("default_strategy_swap"),
            }
        )

    async def post(self) -> None:
        body = self.parse_json_body()
        mode = str(body.get("mode") or "param").strip().lower()
        sid = str(body.get("strategy_id") or "ALL").strip()
        train_months = int(body.get("train_months") if body.get("train_months") is not None else 36)
        objective = str(body.get("objective") or "sharpe_dd").strip()
        hysteresis = float(body.get("hysteresis") if body.get("hysteresis") is not None else 0.05)
        switch_cost_bps = float(body.get("switch_cost_bps") if body.get("switch_cost_bps") is not None else 15.0)
        top_k = int(body.get("top_k") or 4)
        loop = asyncio.get_running_loop()

        def _work() -> dict[str, Any]:
            snap = _ensure_cadence_snapshot(force=False)
            mkeys = snap.get("monthly_dates") or []
            spy_rets = snap.get("spy_rets") or []
            shy_rets = snap.get("shy_rets") or []
            grids = snap.get("grids") or {}

            if mode == "strategy_swap":
                bl = _ensure_blender_sync(force=False)
                meta_map = {s["id"]: s for s in (bl.get("strategies") or [])}
                return cockpit_pure.simulate_strategy_swap_cadence_pure(
                    monthly_dates=bl.get("monthly_dates") or [],
                    strat_monthly_rets=bl.get("strat_monthly_rets") or {},
                    spy_rets=bl.get("spy_rets") or [],
                    shy_rets=bl.get("shy_rets") or [],
                    strat_meta=meta_map,
                    top_k=top_k,
                    eval_start="2015-01",
                    oos_start=DEFAULT_OOS_START[:7],
                    train_months=train_months,
                    objective=objective,
                    hysteresis=hysteresis,
                    switch_cost_bps=switch_cost_bps,
                )

            if sid == "ALL":
                studies = [
                    cockpit_pure.simulate_param_cadence_pure(
                        strategy_id=gsid,
                        strategy_name=g["name_en"],
                        tier=g["tier"],
                        monthly_dates=mkeys,
                        cand_params=g["cand_params"],
                        cand_monthly_rets=g["cand_monthly_rets"],
                        spy_rets=spy_rets,
                        shy_rets=shy_rets,
                        eval_start="2012-01",
                        oos_start=DEFAULT_OOS_START[:7],
                        train_months=train_months,
                        objective=objective,
                        hysteresis=hysteresis,
                        switch_cost_bps=switch_cost_bps,
                        n_boot=100,
                    )
                    for gsid, g in grids.items()
                ]
                return cockpit_pure.aggregate_cadence_studies_pure(studies)

            if sid in grids:
                g = grids[sid]
                return cockpit_pure.simulate_param_cadence_pure(
                    strategy_id=sid,
                    strategy_name=g["name_en"],
                    tier=g["tier"],
                    monthly_dates=mkeys,
                    cand_params=g["cand_params"],
                    cand_monthly_rets=g["cand_monthly_rets"],
                    spy_rets=spy_rets,
                    shy_rets=shy_rets,
                    eval_start="2012-01",
                    oos_start=DEFAULT_OOS_START[:7],
                    train_months=train_months,
                    objective=objective,
                    hysteresis=hysteresis,
                    switch_cost_bps=switch_cost_bps,
                )

            return alpha_regen.run_reopt_cadence_study(
                strategy_id=sid,
                prices=get_prices(),
                saved_backtests=db.get_all_backtest_results(),
                train_months=train_months,
                objective=objective,
                hysteresis=hysteresis,
                switch_cost_bps=switch_cost_bps,
            )

        try:
            res = await loop.run_in_executor(INTERACTIVE_EXECUTOR, _work)
            self.write_json(res)
        except Exception as exc:
            self.write_json({"error": str(exc)}, status=400)


class AlphaRegenOverviewHandler(BaseAPIHandler):
    async def get(self) -> None:
        force = self.get_argument("refresh", "0") == "1"
        cached = _ALPHA_REGEN_CACHE.get("default")
        if not force and cached and (time.time() - cached[0]) < 1800.0:
            self.write_json(cached[1])
            return
        if not force:
            snap = _hydrate_from_snapshot("alpha_regen.json")
            if snap and snap.get("plans") and snap.get("self_healing"):
                overrides = db.get_all_strategy_param_overrides()
                history = db.list_alpha_regen_history(limit=30)
                snap["overrides"] = overrides
                snap["history"] = history
                _ALPHA_REGEN_CACHE["default"] = (time.time(), snap)
                self.write_json(snap)
                return
            disk = alpha_regen.load_cached_overview()
            if disk is not None and _is_payload_fresh(disk, alpha_regen.ALPHA_REGEN_CACHE_PATH, max_age_sec=12 * 3600):
                _ALPHA_REGEN_CACHE["default"] = (time.time(), disk)
                self.write_json(disk)
                return

        loop = asyncio.get_running_loop()

        def _work() -> dict[str, Any]:
            rep = alpha_regen.build_alpha_regen_overview(use_parallel=True, batch_max_candidates=4)
            _ALPHA_REGEN_CACHE["default"] = (time.time(), rep)
            return rep

        rep = await loop.run_in_executor(EXECUTOR, _work)
        self.write_json(rep)


class AlphaRegenDiagnoseHandler(BaseAPIHandler):
    async def post(self, strategy_id: str) -> None:
        sid = unquote(strategy_id)
        if not get_strategy_metadata(sid):
            self.write_json({"error": f"Strategy '{sid}' not found"}, status=404)
            return
        body = self.parse_json_body()
        cost_bps = float(body.get("cost_bps", DEFAULT_COST_BPS))
        eval_start = str(body.get("eval_start", DEFAULT_EVAL_START))
        max_candidates = int(body.get("max_candidates", 12))

        loop = asyncio.get_running_loop()
        t0 = time.time()
        print(f"[AlphaRegen] diagnose {sid} started (max_candidates={max_candidates})")
        try:
            plan = await loop.run_in_executor(
                INTERACTIVE_EXECUTOR,
                lambda: alpha_regen.diagnose_strategy_regen(
                    sid,
                    deep=True,
                    cost_bps=cost_bps,
                    eval_start=eval_start,
                    max_candidates=max_candidates,
                ),
            )
            if "default" in _ALPHA_REGEN_CACHE:
                _ALPHA_REGEN_CACHE["default"][1].setdefault("plans", {})[sid] = plan
            print(f"[AlphaRegen] diagnose {sid} done in {time.time() - t0:.1f}s (action={plan.get('primary_action')})")
            self.write_json(plan)
        except Exception as exc:
            print(f"[AlphaRegen] diagnose {sid} error in {time.time() - t0:.1f}s: {exc}")
            self.write_json({"error": str(exc)}, status=400)


class AlphaRegenApplyHandler(BaseAPIHandler):
    async def post(self) -> None:
        body = self.parse_json_body()
        action = str(body.get("action", "")).strip()
        sid = str(body.get("strategy_id", "")).strip()
        cost_bps = float(body.get("cost_bps", DEFAULT_COST_BPS))
        eval_start = str(body.get("eval_start", DEFAULT_EVAL_START))

        loop = asyncio.get_running_loop()

        def _work() -> dict[str, Any]:
            meta = get_strategy_metadata(sid)
            if not meta and action != "promote_challenger":
                raise ValueError(f"Strategy '{sid}' not found")

            if action == "apply_params":
                new_params = body.get("params")
                if not isinstance(new_params, dict) or not new_params:
                    raise ValueError("params dict is required")
                old_bt = db.get_backtest_result(sid) or {}
                old_m = old_bt.get("metrics") or {}
                req = list(dict.fromkeys(list(meta["universe"]) + [BENCHMARK_TICKER, RISK_FREE_TICKER]))
                prices = get_prices(req)
                res = run_strategy_backtest(
                    sid, prices, params=new_params, cost_bps=cost_bps, eval_start=eval_start, trial_source="alpha_regen_apply"
                )
                ev = res["evaluation"]
                new_m = res["metrics"]
                db.save_strategy_param_override(
                    strategy_id=sid,
                    params=res["params"],
                    reason_th=str(body.get("reason_th") or "Walk-Forward Alpha Regeneration Re-Calibration"),
                    before_sharpe=(old_m.get("full") or {}).get("sharpe"),
                    after_sharpe=(new_m.get("full") or {}).get("sharpe"),
                    before_oos_sharpe=(old_m.get("out_of_sample") or {}).get("sharpe"),
                    after_oos_sharpe=(new_m.get("out_of_sample") or {}).get("sharpe"),
                    before_tier=(old_m.get("alpha_decay") or {}).get("tier"),
                    after_tier=(new_m.get("alpha_decay") or {}).get("tier"),
                )
                db.save_backtest_result(
                    sid, ev["passed"], ev["grade"], ev["score"], ev["max_score"],
                    new_m, res["equity"], res["params"], res["cost_bps"], res["eval_start"],
                )
                if bool(body.get("audit_robustness", True)):
                    try:
                        rob = robustness_lab.run_full_robustness_audit(
                            sid, prices, params=res["params"], cost_bps=cost_bps, eval_start=eval_start,
                            n_mc_paths=2000, n_perm=500, n_noise_paths=500, n_param_samples=12,
                        )
                        db.save_robustness_result(
                            sid,
                            float(rob["summary"]["score"]),
                            str(rob["summary"]["grade"]),
                            rob,
                            cost_bps=cost_bps,
                            eval_start=eval_start,
                        )
                    except Exception:
                        pass
                db.record_alpha_regen_event(
                    strategy_id=sid,
                    action_type="apply_params",
                    target_id=sid,
                    summary_th=f"ปรับพารามิเตอร์ {meta['name_en']}: OOS SR {(old_m.get('out_of_sample') or {}).get('sharpe')} → {(new_m.get('out_of_sample') or {}).get('sharpe')}",
                    before_payload={"params": old_bt.get("params"), "oos_sharpe": (old_m.get("out_of_sample") or {}).get("sharpe"), "tier": (old_m.get("alpha_decay") or {}).get("tier")},
                    after_payload={"params": res["params"], "oos_sharpe": (new_m.get("out_of_sample") or {}).get("sharpe"), "tier": (new_m.get("alpha_decay") or {}).get("tier")},
                )
                _invalidate_report_caches()
                return {
                    "applied": True,
                    "action": action,
                    "strategy_id": sid,
                    "result": res,
                    "overview": _build_overview_payload(),
                    "governance": _build_governance_summary(),
                    "overrides": db.get_all_strategy_param_overrides(),
                    "history": db.list_alpha_regen_history(limit=30),
                }

            if action == "revert_params":
                old_bt = db.get_backtest_result(sid) or {}
                deleted = db.delete_strategy_param_override(sid)
                req = list(dict.fromkeys(list(meta["universe"]) + [BENCHMARK_TICKER, RISK_FREE_TICKER]))
                prices = get_prices(req)
                res = run_strategy_backtest(
                    sid, prices, params=meta.get("default_params"), cost_bps=cost_bps, eval_start=eval_start, trial_source="alpha_regen_revert"
                )
                ev = res["evaluation"]
                db.save_backtest_result(
                    sid, ev["passed"], ev["grade"], ev["score"], ev["max_score"],
                    res["metrics"], res["equity"], res["params"], res["cost_bps"], res["eval_start"],
                )
                db.record_alpha_regen_event(
                    strategy_id=sid,
                    action_type="revert_params",
                    target_id=sid,
                    summary_th=f"ย้อนคืนค่าตั้งต้น (Default Params) ของ {meta['name_en']}",
                    before_payload={"params": old_bt.get("params")},
                    after_payload={"params": res["params"]},
                )
                _invalidate_report_caches()
                return {
                    "reverted": bool(deleted),
                    "action": action,
                    "strategy_id": sid,
                    "result": res,
                    "overview": _build_overview_payload(),
                    "governance": _build_governance_summary(),
                    "overrides": db.get_all_strategy_param_overrides(),
                    "history": db.list_alpha_regen_history(limit=30),
                }

            if action == "promote_challenger":
                ch = body.get("challenger") or {}
                tid = str(ch.get("template_id") or "adaptive_regen_shield")
                tickers = [str(t).strip().upper() for t in (ch.get("tickers") or []) if str(t).strip()]
                params = ch.get("params") or {}
                cid = str(ch.get("challenger_id") or f"regen_{_slugify(sid)}_{int(time.time()) % 10000}")
                tpl = next((t for t in CUSTOM_TEMPLATES if t["id"] == tid), CUSTOM_TEMPLATES[0])
                spec = {
                    "strategy_id": cid,
                    "name_en": str(ch.get("name_en") or cid),
                    "name_th": str(ch.get("name_th") or cid),
                    "branch_id": str(ch.get("branch_id") or tpl["branch_id"]),
                    "template_id": tid,
                    "paper_title": f"AlphaVault Next-Gen Challenger ({tid})",
                    "paper_authors": "AlphaVault Regeneration Engine",
                    "paper_year": datetime.now(timezone.utc).year,
                    "paper_url": "",
                    "summary_th": str(ch.get("summary_th") or "สร้างโดย Alpha Regeneration Engine"),
                    "tickers": tickers or tpl["default_tickers"],
                    "params": params or tpl["default_params"],
                }
                prices = get_prices(list(dict.fromkeys(spec["tickers"] + [BENCHMARK_TICKER, RISK_FREE_TICKER])))
                res = run_strategy_backtest(
                    cid, prices, params=spec["params"], cost_bps=cost_bps, eval_start=eval_start, custom_spec=spec, trial_source="alpha_regen_promote"
                )
                db.save_custom_strategy(spec)
                ev = res["evaluation"]
                db.save_backtest_result(
                    cid, ev["passed"], ev["grade"], ev["score"], ev["max_score"],
                    res["metrics"], res["equity"], res["params"], res["cost_bps"], res["eval_start"],
                )
                db.record_alpha_regen_event(
                    strategy_id=sid or cid,
                    action_type="promote_challenger",
                    target_id=cid,
                    summary_th=f"บรรจุกลยุทธ์รุ่นใหม่ {spec['name_en']} เข้าคลัง ({ev['grade']}, OOS SR {(res['metrics'].get('out_of_sample') or {}).get('sharpe')})",
                    before_payload={"old_strategy_id": sid},
                    after_payload={"challenger_id": cid, "oos_sharpe": (res["metrics"].get("out_of_sample") or {}).get("sharpe"), "tier": (res["metrics"].get("alpha_decay") or {}).get("tier")},
                )
                _invalidate_report_caches()
                return {
                    "promoted": True,
                    "action": action,
                    "strategy_id": cid,
                    "result": res,
                    "overview": _build_overview_payload(),
                    "governance": _build_governance_summary(),
                    "overrides": db.get_all_strategy_param_overrides(),
                    "history": db.list_alpha_regen_history(limit=30),
                }

            raise ValueError(f"Unsupported action: {action}")

        try:
            payload = await loop.run_in_executor(INTERACTIVE_EXECUTOR, _work)
            self.write_json(payload)
        except Exception as exc:
            self.write_json({"error": str(exc)}, status=400)


class PortfolioOverlaySimulateHandler(BaseAPIHandler):
    """Simulate Profit-Sweep HWM Vault + Equity-Curve MA Circuit Breaker on a portfolio."""

    async def post(self) -> None:
        import risk_overlays
        body = self.parse_json_body()
        loop = asyncio.get_running_loop()

        def _work() -> dict[str, Any]:
            raw_ids = body.get("strategy_ids") or []
            clean_ids = [str(s).strip() for s in raw_ids if str(s).strip()]
            if not clean_ids:
                saved = db.get_all_backtest_results()
                clean_ids = [sid for sid in STRATEGIES.keys() if saved.get(sid, {}).get("passed")][:8]
                if not clean_ids:
                    clean_ids = list(STRATEGIES.keys())[:4]
            method = str(body.get("method") or "hrp")
            target_vol = float(body.get("target_vol") or 0.12)
            kelly_frac = float(body.get("kelly_fraction") or 0.50)
            inertia = float(body.get("inertia_buffer") or 0.10)
            cost_bps = float(body.get("cost_bps") or DEFAULT_COST_BPS)

            _PORT_OV_CACHE = globals().setdefault("_PORT_OVERLAY_CACHE", {})
            pkey = (tuple(sorted(clean_ids)), method, round(target_vol, 4), round(kelly_frac, 4), round(inertia, 4), round(cost_bps, 2))
            if pkey in _PORT_OV_CACHE:
                port, rf_base = _PORT_OV_CACHE[pkey]
            else:
                tickers_set = {BENCHMARK_TICKER, RISK_FREE_TICKER}
                tickers_set.update(portfolio_optimizer.PORTFOLIO_BENCHMARK_TICKERS)
                for sid in clean_ids:
                    if sid in STRATEGIES:
                        tickers_set.update(STRATEGIES[sid]["universe"])
                prices = get_prices(sorted(tickers_set))
                port = portfolio_optimizer.build_multi_strategy_portfolio(
                    strategy_ids=clean_ids,
                    prices=prices,
                    method=method,
                    target_vol=target_vol,
                    kelly_fraction=kelly_frac,
                    inertia_buffer=inertia,
                    cost_bps=cost_bps,
                )
                import pandas as _pd
                rf_base = _pd.to_numeric(prices[RISK_FREE_TICKER], errors="coerce").pct_change().fillna(0.0)
                if len(_PORT_OV_CACHE) > 8:
                    _PORT_OV_CACHE.clear()
                _PORT_OV_CACHE[pkey] = (port, rf_base)
            eq_obj = port.get("equity") or {}
            dates = eq_obj.get("dates") or []
            p_eq = eq_obj.get("portfolio_equity") or []
            b_eq = eq_obj.get("benchmark_equity") or []
            if len(dates) >= 30 and len(p_eq) == len(dates):
                import pandas as _pd
                idx = _pd.to_datetime(dates)
                p_ser = _pd.Series(p_eq, index=idx, dtype=float).pct_change().fillna(0.0)
                b_ser = _pd.Series(b_eq, index=idx, dtype=float).pct_change().fillna(0.0) if len(b_eq) == len(dates) else None
                rf_raw = rf_base.reindex(idx, method="ffill").fillna(0.0)
                overlay = risk_overlays.simulate_equity_overlays(
                    p_ser,
                    rf_ret=rf_raw,
                    bench_ret=b_ser,
                    initial_capital=float(body.get("initial_capital") or 100000.0),
                    sweep_trigger_pct=float(body.get("sweep_trigger_pct") or 15.0),
                    skim_ratio_pct=float(body.get("skim_ratio_pct") or 50.0),
                    park_asset=str(body.get("park_asset") or "SHY"),
                    max_active_cap_usd=float(body.get("max_active_cap_usd") or 0.0),
                    ec_ma_days=int(body.get("ec_ma_days") or 100),
                    derisk_mult=float(body.get("derisk_mult") if body.get("derisk_mult") is not None else 0.50),
                    dd_hard_stop_pct=float(body.get("dd_hard_stop_pct") or 0.0),
                )
            else:
                overlay = port.get("risk_overlay") or {"computed": False}
            return {"overlay": overlay, "method": method, "strategy_ids": clean_ids}

        try:
            self.write_json(await loop.run_in_executor(INTERACTIVE_EXECUTOR, _work))
        except Exception as exc:
            self.write_json({"error": str(exc)}, status=400)


def _ensure_sys19_desk_sync(force: bool = False, full: bool = False) -> dict[str, Any]:
    base = _SYS19_DESK_CACHE.get("default")
    if base is None:
        snap = _hydrate_from_snapshot("sys19_desk.json")
        if snap and snap.get("engines"):
            base = snap
            _SYS19_DESK_CACHE["default"] = base
        else:
            disk = internet_frontier_desk.load_cached_sys19_desk()
            if disk is not None and _is_payload_fresh(disk, internet_frontier_desk.CACHE_PATH, max_age_sec=12 * 3600):
                base = disk
                _SYS19_DESK_CACHE["default"] = base
    if not force and base is not None:
        return base
    if force and not full and base is not None:
        live = internet_frontier_desk.fetch_all_live_feeds(timeout=6.0)
        merged = internet_frontier_desk.merge_sys19_live_pure(base, live)
        _SYS19_DESK_CACHE["default"] = merged
        try:
            raw_json = json.dumps(merged, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
            internet_frontier_desk.CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
            internet_frontier_desk.CACHE_PATH.write_text(raw_json, encoding="utf-8")
        except Exception:
            pass
        return merged
    rep = internet_frontier_desk.build_sys19_desk_snapshot(fetch_live=True, write_cache=True, timeout=6.0)
    _SYS19_DESK_CACHE["default"] = rep
    return rep


class Sys19DeskHandler(BaseAPIHandler):
    async def get(self) -> None:
        force = self.get_argument("refresh", "0") == "1"
        full = self.get_argument("full", "0") == "1"
        loop = asyncio.get_running_loop()
        self.write_json(
            await loop.run_in_executor(
                INTERACTIVE_EXECUTOR if (force and not full) else EXECUTOR,
                lambda: _ensure_sys19_desk_sync(force=force, full=full),
            )
        )


class Sys19CalcHandler(BaseAPIHandler):
    async def post(self) -> None:
        body = self.parse_json_body()
        loop = asyncio.get_running_loop()

        def _work() -> dict[str, Any]:
            snap = _ensure_sys19_desk_sync(force=False)
            return internet_frontier_desk.run_sys19_calc_pure(snap, body)

        try:
            self.write_json(await loop.run_in_executor(INTERACTIVE_EXECUTOR, _work))
        except Exception as exc:
            self.write_json({"error": str(exc)}, status=400)


class ExnessMultiStressHandler(BaseAPIHandler):
    """Combined margin & stop-out stress test across multiple Exness engines."""

    async def post(self) -> None:
        body = self.parse_json_body()
        loop = asyncio.get_running_loop()

        def _work() -> dict[str, Any]:
            snap = _EXNESS_PLANNER_CACHE.get("default")
            if snap is None:
                snap_path = Path(__file__).resolve().parent / "api" / "_snapshot" / "exness_tracker.json"
                if snap_path.exists():
                    snap = json.loads(snap_path.read_text(encoding="utf-8"))
                    _EXNESS_PLANNER_CACHE["default"] = snap
                else:
                    snap = _ensure_exness_tracker_snapshot(force=False)
            return exness_trade_planner.calculate_multi_engine_exness_stress(snap, body)

        try:
            self.write_json(await loop.run_in_executor(INTERACTIVE_EXECUTOR, _work))
        except Exception as exc:
            self.write_json({"error": str(exc)}, status=400)


def _ensure_sys19_desk_sync(force: bool = False, full: bool = False) -> dict[str, Any]:
    base = _SYS19_DESK_CACHE.get("default")
    if base is None:
        snap = _hydrate_from_snapshot("sys19_desk.json")
        if snap and snap.get("engines"):
            base = snap
            _SYS19_DESK_CACHE["default"] = base
        else:
            disk = internet_frontier_desk.load_cached_sys19_desk()
            if disk is not None and _is_payload_fresh(disk, internet_frontier_desk.CACHE_PATH, max_age_sec=12 * 3600):
                base = disk
                _SYS19_DESK_CACHE["default"] = base
    if not force and base is not None:
        return base
    if force and not full and base is not None:
        live = internet_frontier_desk.fetch_all_live_feeds(timeout=6.0)
        merged = internet_frontier_desk.merge_sys19_live_pure(base, live)
        _SYS19_DESK_CACHE["default"] = merged
        try:
            raw_json = json.dumps(merged, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
            internet_frontier_desk.CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
            internet_frontier_desk.CACHE_PATH.write_text(raw_json, encoding="utf-8")
        except Exception:
            pass
        return merged
    rep = internet_frontier_desk.build_sys19_desk_snapshot(fetch_live=True, write_cache=True, timeout=6.0)
    _SYS19_DESK_CACHE["default"] = rep
    return rep


class Sys19DeskHandler(BaseAPIHandler):
    async def get(self) -> None:
        force = self.get_argument("refresh", "0") == "1"
        full = self.get_argument("full", "0") == "1"
        loop = asyncio.get_running_loop()
        self.write_json(
            await loop.run_in_executor(
                INTERACTIVE_EXECUTOR if (force and not full) else EXECUTOR,
                lambda: _ensure_sys19_desk_sync(force=force, full=full),
            )
        )


class Sys19CalcHandler(BaseAPIHandler):
    async def post(self) -> None:
        body = self.parse_json_body()
        loop = asyncio.get_running_loop()

        def _work() -> dict[str, Any]:
            snap = _ensure_sys19_desk_sync(force=False)
            return internet_frontier_desk.run_sys19_calc_pure(snap, body)

        try:
            self.write_json(await loop.run_in_executor(INTERACTIVE_EXECUTOR, _work))
        except Exception as exc:
            self.write_json({"error": str(exc)}, status=400)


class AlertSettingsHandler(BaseAPIHandler):
    def get(self) -> None:
        import webhook_alerts
        raw = db.get_alert_settings()
        self.write_json(
            {
                "settings": webhook_alerts.sanitize_settings_for_ui(raw),
                "history": db.list_alert_history(limit=25),
            }
        )

    def post(self) -> None:
        import webhook_alerts
        body = self.parse_json_body()
        saved = db.save_alert_settings(body)
        self.write_json(
            {
                "saved": True,
                "settings": webhook_alerts.sanitize_settings_for_ui(saved),
                "history": db.list_alert_history(limit=25),
            }
        )


class AlertEvaluateHandler(BaseAPIHandler):
    async def post(self) -> None:
        import webhook_alerts
        body = self.parse_json_body()
        force_send = bool(body.get("send_now", False))
        dd_in = body.get("portfolio_dd_pct")
        port_dd = float(dd_in) if (dd_in is not None and str(dd_in).strip() != "") else None
        loop = asyncio.get_running_loop()

        def _work() -> dict[str, Any]:
            mp = _MARKET_PULSE_CACHE.get("default")
            if mp is None:
                mp_path = Path(__file__).resolve().parent / "api" / "_snapshot" / "market_pulse.json"
                if mp_path.exists():
                    mp = json.loads(mp_path.read_text(encoding="utf-8"))
                    _MARKET_PULSE_CACHE["default"] = mp
                else:
                    import market_pulse as _mp
                    mp = _mp.build_market_pulse_snapshot(include_news=False)
                    _MARKET_PULSE_CACHE["default"] = mp
            return webhook_alerts.evaluate_and_dispatch_alerts(
                auto_sync_status=sync_manager.get_auto_sync_status(),
                feed_statuses=sync_manager.get_sources_overview().get("data_sources") or [],
                market_pulse=mp,
                portfolio_dd_pct=port_dd,
                settings=db.get_alert_settings(),
                save_settings_fn=db.save_alert_settings,
                record_history_fn=db.record_alert_history,
                force_send=force_send,
            )

        try:
            res = await loop.run_in_executor(INTERACTIVE_EXECUTOR, _work)
            self.write_json({**res, "history": db.list_alert_history(limit=25)})
        except Exception as exc:
            self.write_json({"error": str(exc)}, status=400)


class AlertTestHandler(BaseAPIHandler):
    async def post(self) -> None:
        import webhook_alerts
        body = self.parse_json_body()
        loop = asyncio.get_running_loop()

        def _work() -> dict[str, Any]:
            base = dict(db.get_alert_settings())
            for k in ("telegram_bot_token", "telegram_chat_id", "discord_webhook_url"):
                val = str(body.get(k) or "").strip()
                if val and not val.startswith("••••"):
                    base[k] = val
            res = webhook_alerts.dispatch_test_alert(base, custom_text=str(body.get("message") or ""))
            db.record_alert_history(
                {
                    "alert_type": "TEST",
                    "severity": "INFO",
                    "channel": ",".join(r.get("channel", "") for r in (res.get("results") or [])),
                    "message": "ทดสอบส่ง Webhook Alert (Telegram / Discord)",
                    "status": "sent" if res.get("sent") else "failed",
                }
            )
            return {**res, "history": db.list_alert_history(limit=25)}

        try:
            self.write_json(await loop.run_in_executor(INTERACTIVE_EXECUTOR, _work))
        except Exception as exc:
            self.write_json({"error": str(exc)}, status=400)


def _ensure_sys19_desk_sync(force: bool = False, full: bool = False) -> dict[str, Any]:
    base = _SYS19_DESK_CACHE.get("default")
    if base is None:
        snap = _hydrate_from_snapshot("sys19_desk.json")
        if snap and snap.get("engines"):
            base = snap
            _SYS19_DESK_CACHE["default"] = base
        else:
            disk = internet_frontier_desk.load_cached_sys19_desk()
            if disk is not None and _is_payload_fresh(disk, internet_frontier_desk.CACHE_PATH, max_age_sec=12 * 3600):
                base = disk
                _SYS19_DESK_CACHE["default"] = base
    if not force and base is not None:
        return base
    if force and not full and base is not None:
        live = internet_frontier_desk.fetch_all_live_feeds(timeout=6.0)
        merged = internet_frontier_desk.merge_sys19_live_pure(base, live)
        _SYS19_DESK_CACHE["default"] = merged
        try:
            raw_json = json.dumps(merged, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
            internet_frontier_desk.CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
            internet_frontier_desk.CACHE_PATH.write_text(raw_json, encoding="utf-8")
        except Exception:
            pass
        return merged
    rep = internet_frontier_desk.build_sys19_desk_snapshot(fetch_live=True, write_cache=True, timeout=6.0)
    _SYS19_DESK_CACHE["default"] = rep
    return rep


class Sys19DeskHandler(BaseAPIHandler):
    async def get(self) -> None:
        force = self.get_argument("refresh", "0") == "1"
        full = self.get_argument("full", "0") == "1"
        loop = asyncio.get_running_loop()
        self.write_json(
            await loop.run_in_executor(
                INTERACTIVE_EXECUTOR if (force and not full) else EXECUTOR,
                lambda: _ensure_sys19_desk_sync(force=force, full=full),
            )
        )


class Sys19CalcHandler(BaseAPIHandler):
    async def post(self) -> None:
        body = self.parse_json_body()
        loop = asyncio.get_running_loop()

        def _work() -> dict[str, Any]:
            snap = _ensure_sys19_desk_sync(force=False)
            return internet_frontier_desk.run_sys19_calc_pure(snap, body)

        try:
            self.write_json(await loop.run_in_executor(INTERACTIVE_EXECUTOR, _work))
        except Exception as exc:
            self.write_json({"error": str(exc)}, status=400)


class AlertHistoryHandler(BaseAPIHandler):
    def get(self) -> None:
        self.write_json({"history": db.list_alert_history(limit=30)})


def make_app() -> tornado.web.Application:
    return tornado.web.Application(
        [
            (r"/", IndexHandler),
            (r"/favicon.ico", FaviconHandler),
            (r"/api/overview", OverviewHandler),
            (r"/api/risk-tiers", RiskTiersHandler),
            (r"/api/strategies/([^/]+)", StrategyDetailHandler),
            (r"/api/strategies/([^/]+)/simulate", StrategySimulateHandler),
            (r"/api/strategies/([^/]+)/firewall-audit", StrategyFirewallAuditHandler),
            (r"/api/strategies/([^/]+)/robustness", StrategyRobustnessHandler),
            (r"/api/robustness/leaderboard", RobustnessLeaderboardHandler),
            (r"/api/robustness/run-all", RobustnessRunAllHandler),
            (r"/api/governance/summary", GovernanceSummaryHandler),
            (r"/api/portfolio/build", PortfolioBuildHandler),
            (r"/api/portfolio/overlay-simulate", PortfolioOverlaySimulateHandler),
            (r"/api/meta-strategy/report", MetaStrategyReportHandler),
            (r"/api/meta-strategy/simulate", MetaStrategySimulateHandler),
            (r"/api/all-weather/report", AllWeatherReportHandler),
            (r"/api/exness-nexus/report", ExnessNexusReportHandler),
            (r"/api/clenow-adaptive/report", ClenowAdaptiveReportHandler),
            (r"/api/clenow-adaptive/simulate", ClenowAdaptiveSimulateHandler),
            (r"/api/global-rotation/report", GlobalRotationReportHandler),
            (r"/api/global-rotation/simulate", GlobalRotationSimulateHandler),
            (r"/api/kelly-compounder/report", KellyCompounderReportHandler),
            (r"/api/kelly-compounder/simulate", KellyCompounderSimulateHandler),
            (r"/api/velocity-surge/report", VelocitySurgeReportHandler),
            (r"/api/velocity-surge/simulate", VelocitySurgeSimulateHandler),
            (r"/api/external-scout/gauntlet", ExternalGauntletHandler),
            (r"/api/cockpit/overview", CockpitOverviewHandler),
            (r"/api/cockpit/trade-diff", CockpitTradeDiffHandler),
            (r"/api/cockpit/send-brief", CockpitSendBriefHandler),
            (r"/api/cockpit/forward-test", CockpitForwardTestHandler),
            (r"/api/cockpit/event-risk", CockpitEventRiskHandler),
            (r"/api/cockpit/crisis-replay", CockpitCrisisReplayHandler),
            (r"/api/cockpit/macro-shock", CockpitMacroShockHandler),
            (r"/api/cockpit/thai-reality", CockpitThaiRealityHandler),
            (r"/api/cockpit/thai-reality/simulate", CockpitThaiRealitySimHandler),
            (r"/api/dsl-builder/presets", DslPresetsHandler),
            (r"/api/dsl-builder/parse", DslParseHandler),
            (r"/api/dsl-builder/test", DslTestHandler),
            (r"/api/dsl-builder/promote", DslPromoteHandler),
            (r"/api/cockpit/qf-lab", QFLabReportHandler),
            (r"/api/cockpit/beta-hedge", QFBetaHedgeHandler),
            (r"/api/cockpit/ito-curve", QFItoCurveHandler),
            (r"/api/cockpit/textbook-lab", TextbookLabReportHandler),
            (r"/api/cockpit/textbook-calc", TextbookLabCalcHandler),
            (r"/api/factory/blender", BlenderSnapshotHandler),
            (r"/api/factory/blender/simulate", BlenderSimulateHandler),
            (r"/api/my-portfolio/attribution", PortfolioAttributionHandler),
            (r"/api/cockpit/factor-lab", FactorLabHandler),
            (r"/api/cockpit/intraday-funding", IntradayFundingHandler),
            (r"/api/cockpit/survivorship-digest", SurvivorshipDigestHandler),
            (r"/api/cockpit/ai-desk", AiTradingDeskHandler),
            (r"/api/cockpit/ai-desk/options", AiTradingDeskOptionsHandler),
            (r"/api/cockpit/ai-desk/replay", AiTradingDeskReplayHandler),
            (r"/api/cockpit/medsoopa-lab", MedSoopaLabHandler),
            (r"/api/cockpit/medsoopa-calc", MedSoopaCalcHandler),
            (r"/api/cockpit/global-intel", GlobalIntelHandler),
            (r"/api/cockpit/whale-flows", WhaleFlowsHandler),
            (r"/api/cockpit/frontier-quant", FrontierQuantHandler),
            (r"/api/cockpit/frontier-calc", FrontierCalcHandler),
            (r"/api/cockpit/quantleak-desk", QuantLeakDeskHandler),
            (r"/api/cockpit/quantleak-calc", QuantLeakCalcHandler),
            (r"/api/cockpit/sys19-desk", Sys19DeskHandler),
            (r"/api/cockpit/sys19-calc", Sys19CalcHandler),
            (r"/api/mt5-analyzer/analyze", MT5AnalyzeHandler),
            (r"/api/mt5-analyzer/parse-asset", MT5ParseAssetHandler),
            (r"/api/mt5-analyzer/portfolio", MT5PortfolioHandler),
            (r"/api/mt5-analyzer/alpha-lab", MT5AlphaLabHandler),
            (r"/api/cockpit/expansion-calc", ExpansionCalcHandler),
            (r"/api/cockpit/weekly-digest/send", WeeklyDigestSendHandler),
            (r"/api/quantpedia/screener", QuantpediaScreenerHandler),
            (r"/api/quantpedia/shannon-sim", QuantpediaShannonSimHandler),
            (r"/api/quant-academy", QuantAcademyHandler),
            (r"/api/quant-academy/calc", QuantAcademyCalcHandler),
            (r"/api/quant-vi/report", QuantVIReportHandler),
            (r"/api/quant-vi/simulate", QuantVISimulateHandler),
            (r"/api/rebalance-tracker", RebalanceTrackerHandler),
            (r"/api/broker-planner/meta", BrokerPlannerMetaHandler),
            (r"/api/broker-planner/calculate", BrokerPlannerCalculateHandler),
            (r"/api/exness-planner/meta", ExnessPlannerMetaHandler),
            (r"/api/exness-planner/calculate", ExnessPlannerCalculateHandler),
            (r"/api/exness-planner/multi-stress", ExnessMultiStressHandler),
            (r"/api/alerts/settings", AlertSettingsHandler),
            (r"/api/alerts/evaluate", AlertEvaluateHandler),
            (r"/api/alerts/test", AlertTestHandler),
            (r"/api/alerts/history", AlertHistoryHandler),
            (r"/api/mt5-bots/report", MT5BotsReportHandler),
            (r"/api/mt5-bots/simulate", MT5BotsSimulateHandler),
            (r"/api/mt5-bots/download", MT5BotsDownloadHandler),
            (r"/api/mt5-internet-lab/report", MT5InternetLabReportHandler),
            (r"/api/mt5-internet-lab/download", MT5InternetLabDownloadHandler),
            (r"/api/portfolio-prices", PortfolioPricesHandler),
            (r"/api/portfolio-prices/quote", PortfolioQuoteHandler),
            (r"/api/market-pulse", MarketPulseHandler),
            (r"/api/market-pulse/news", MarketPulseNewsHandler),
            (r"/api/alpha-regen/overview", AlphaRegenOverviewHandler),
            (r"/api/alpha-regen/cadence-study", AlphaRegenCadenceHandler),
            (r"/api/alpha-regen/diagnose/([^/]+)", AlphaRegenDiagnoseHandler),
            (r"/api/alpha-regen/apply", AlphaRegenApplyHandler),
            (r"/api/my-portfolio/cloud-sync/status", MyPortfolioCloudSyncStatusHandler),
            (r"/api/my-portfolio/cloud-sync", MyPortfolioCloudSyncHandler),
            (r"/api/my-portfolio/portfolios", MyPortfoliosHandler),
            (r"/api/my-portfolio/portfolios/([^/]+)", MyPortfolioItemHandler),
            (r"/api/my-portfolio/trades", MyPortfolioTradesHandler),
            (r"/api/my-portfolio/trades/([^/]+)", MyPortfolioTradeItemHandler),
            (r"/api/backtest/run-all", RunAllBacktestHandler),
            (r"/api/criteria", CriteriaHandler),
            (r"/api/papers/search", PaperSearchHandler),
            (r"/api/papers/catalog", PaperCatalogHandler),
            (r"/api/papers/saved", SavedPapersHandler),
            (r"/api/papers/saved/(.+)", SavedPaperItemHandler),
            (r"/api/sources", SourcesHandler),
            (r"/api/sources/sync", SourcesSyncHandler),
            (r"/api/sources/schedule", SourcesScheduleHandler),
            (r"/api/auto-sync/status", AutoSyncStatusHandler),
            (r"/api/custom-strategies/test", CustomStrategyTestHandler),
            (r"/api/custom-strategies/promote", CustomStrategyPromoteHandler),
            (r"/api/custom-strategies/([^/]+)", CustomStrategyDeleteHandler),
            (r"/static/(.*)", NoCacheStaticFileHandler, {"path": str(STATIC_DIR)}),
        ],
        debug=False,
    )


def ensure_initialized() -> None:
    db.init_db()
    sync_manager.ensure_initial_feeds_and_catalog()
    existing = db.get_all_backtest_results()
    needs_upgrade = len(existing) < len(STRATEGIES) or any(
        sid not in existing
        or "firewall" not in existing[sid].get("metrics", {})
        or "alpha_decay" not in existing[sid].get("metrics", {})
        or "long_short_stats" not in existing[sid].get("metrics", {})
        for sid in STRATEGIES.keys()
    )
    if needs_upgrade:
        print(f"[AlphaVault] Initializing market cache and running {len(STRATEGIES)} Python strategy backtests + Firewall/Decay...")
        run_all_backtests()


_BG_SYNC_ACTIVE = False


async def _background_sync_tick() -> None:
    global _BG_SYNC_ACTIVE
    if _BG_SYNC_ACTIVE:
        return
    try:
        settings = db.get_sync_settings()
        if not settings.get("enabled"):
            return
        interval_sec = max(float(settings.get("interval_hours", 1.0)), 0.25) * 3600.0
        last_iso = settings.get("last_sync_at")
        due = False
        if not last_iso:
            due = True
        else:
            try:
                last_dt = datetime.fromisoformat(last_iso)
                if last_dt.tzinfo is None:
                    last_dt = last_dt.replace(tzinfo=timezone.utc)
                elapsed = (datetime.now(timezone.utc) - last_dt).total_seconds()
                due = elapsed >= interval_sec
            except Exception:
                due = True
        if due:
            _BG_SYNC_ACTIVE = True
            loop = asyncio.get_running_loop()
            res = await loop.run_in_executor(
                SYNC_EXECUTOR,
                lambda: sync_manager.run_full_sync(
                    sync_type="scheduled",
                    refresh_market=True,
                    harvest_papers=None,
                    rerun_backtests=None,
                    force_refresh_market=True,
                ),
            )
            print(
                f"[AlphaVault Auto-Sync] Completed in {res.get('duration_sec')}s | "
                f"data_v={res.get('data_version')} | backtests_rerun={res.get('backtests_rerun')} | "
                f"papers=+{res.get('papers', {}).get('added', 0)}"
            )
    except Exception as exc:
        print(f"[AlphaVault Auto-Sync] Background tick error: {exc}")
    finally:
        _BG_SYNC_ACTIVE = False


def main() -> None:
    parser = argparse.ArgumentParser(description="AlphaVault Quant Lab Server")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()

    ensure_initialized()
    app = make_app()
    app.listen(args.port, address=args.host)
    io_loop = tornado.ioloop.IOLoop.current()
    tornado.ioloop.PeriodicCallback(_background_sync_tick, 60_000).start()
    io_loop.call_later(45.0, lambda: asyncio.ensure_future(_background_sync_tick()))
    print(f"[AlphaVault] Server running at http://{args.host}:{args.port}")
    io_loop.start()


if __name__ == "__main__":
    main()
