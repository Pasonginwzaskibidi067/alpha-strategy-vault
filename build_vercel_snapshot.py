"""Generate compact JSON snapshots in api/_snapshot/ for Zero-Dependency Vercel hosting."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd

import all_weather
import alpha_regen
import ai_trading_desk
import medsoopa_quant_lab
import global_free_intel
import institutional_flow_tracker
import frontier_quant_lab
import quantleak_desk_lab
import internet_frontier_desk
import app as web_app
import clenow_adaptive
import crisis_and_thai_lab
import database as db
import event_risk_guard
import exness_nexus
import exness_mt5_bots
import exness_trade_planner
import external_feeds
import external_strategies
import global_rotation
import kelly_hyper_compounder
import live_cockpit
import market_pulse
import meta_strategy
import portfolio_optimizer
import quant_vi_compounder
import quantfinance_togo_lab
import quantpedia_lab
import quant_academy
import quant_expansion_lab
import rule_dsl_builder
import sync_manager
import textbook_quant_lab
import velocity_surge
import webhook_alerts
from config import (
    BENCHMARK_TICKER,
    BRANCH_MAP,
    BROKER_ETF_PROXY_MAP,
    EXNESS_CONTRACT_SPECS,
    RISK_FREE_TICKER,
    RISK_TIER_THRESHOLDS,
    STOCK_11SECTOR_UNIVERSE,
)
from data_loader import get_live_usdthb_rate, get_prices
from metrics import classify_risk_profile, sanitize_json
from sec_fundamentals import get_known_splits_map
from strategies import STRATEGIES

BASE_DIR = Path(__file__).resolve().parent
SNAP_DIR = BASE_DIR / "api" / "_snapshot"
STRAT_DIR = SNAP_DIR / "strategies"


def _write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(sanitize_json(data), ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    path.write_text(text, encoding="utf-8")


def _build_risk_tiers_payload(ov: dict[str, Any]) -> dict[str, Any]:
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


def build_all_snapshots() -> dict[str, Any]:
    """Run all cached report builders and export JSON snapshots to api/_snapshot/."""
    web_app.ensure_initialized()
    SNAP_DIR.mkdir(parents=True, exist_ok=True)
    STRAT_DIR.mkdir(parents=True, exist_ok=True)

    print("[Snapshot] Building overview, risk tiers, and governance summary...")
    overview = web_app._build_overview_payload()
    risk_tiers = _build_risk_tiers_payload(overview)
    governance = web_app._build_governance_summary()
    robustness_lb = web_app._build_robustness_leaderboard()

    _write_json(SNAP_DIR / "overview.json", overview)
    _write_json(SNAP_DIR / "risk_tiers.json", risk_tiers)
    _write_json(SNAP_DIR / "governance_summary.json", governance)
    _write_json(SNAP_DIR / "robustness_leaderboard.json", robustness_lb)
    _write_json(SNAP_DIR / "criteria.json", db.get_criteria())

    print("[Snapshot] Building flagship module reports (Meta, All Weather, Exness, Clenow, Global, Kelly)...")
    p_meta = get_prices(STRATEGIES["omni_all_regime_meta"]["universe"])
    _write_json(SNAP_DIR / "meta_strategy.json", meta_strategy.build_meta_strategy_report(p_meta))

    p_aw = get_prices(all_weather.ALL_WEATHER_UNIVERSE)
    aw_rep = all_weather.build_all_weather_report(p_aw)
    _write_json(SNAP_DIR / "all_weather.json", aw_rep)
    web_app._ALL_WEATHER_CACHE["default"] = aw_rep

    p_nx = get_prices(STRATEGIES["ai_exness_uncorr_nexus_ls"]["universe"])
    _write_json(SNAP_DIR / "exness_nexus.json", exness_nexus.build_exness_nexus_report(p_nx))

    p_clw = get_prices(clenow_adaptive.CLENOW_ADAPTIVE_UNIVERSE)
    clw_rep = clenow_adaptive.build_clenow_adaptive_report(p_clw, include_stress=True)
    _write_json(SNAP_DIR / "clenow_adaptive.json", clw_rep)
    web_app._CLENOW_ADAPTIVE_CACHE["default"] = clw_rep

    p_glb = get_prices(STRATEGIES["global_multi_asset_btc_rot"]["universe"])
    glb_rep = global_rotation.build_global_rotation_report(p_glb)
    _write_json(SNAP_DIR / "global_rotation.json", glb_rep)
    web_app._GLOBAL_ROTATION_CACHE["default"] = glb_rep

    p_kel = get_prices(kelly_hyper_compounder.KELLY_ALL_UNIVERSE)
    kel_rep = kelly_hyper_compounder.build_kelly_compounder_report(p_kel)
    web_app._KELLY_COMPOUNDER_CACHE["default"] = kel_rep
    kel_slim = {
        k: v
        for k, v in kel_rep.items()
        if k not in ("safepass_diagnostics", "cash_1x_diagnostics", "etf_only_1x_diagnostics", "monthly_tracker", "protection_events")
    }
    if isinstance(kel_slim.get("diagnostics"), dict):
        kel_slim["diagnostics"] = {
            k: v for k, v in kel_slim["diagnostics"].items() if k not in ("monthly_tracker", "protection_events")
        }
    _write_json(SNAP_DIR / "kelly_compounder.json", kel_slim)

    print("[Snapshot] Building Apex Velocity Surge (Daily Rocket Rotator) snapshot...")
    p_vel = get_prices(velocity_surge.VELOCITY_ALL_UNIVERSE)
    vel_rep = velocity_surge.build_velocity_surge_report(p_vel)
    web_app._VELOCITY_SURGE_CACHE["default"] = vel_rep
    vel_slim = {
        k: v
        for k, v in vel_rep.items()
        if k not in ("pure_1x_diagnostics", "monthly_tracker", "protection_events")
    }
    if isinstance(vel_slim.get("diagnostics"), dict):
        vel_slim["diagnostics"] = {
            k: v
            for k, v in vel_slim["diagnostics"].items()
            if k not in ("monthly_tracker", "protection_events")
        }
    _write_json(SNAP_DIR / "velocity_surge.json", vel_slim)

    print("[Snapshot] Building Quant VI Financial-Statement Compounder snapshot...")
    p_vi = get_prices(quant_vi_compounder.QUANT_VI_UNIVERSE)
    vi_rep = quant_vi_compounder.build_quant_vi_report(p_vi)
    web_app._QUANT_VI_CACHE["default"] = vi_rep
    vi_slim = {
        k: v for k, v in vi_rep.items() if k not in ("monthly_tracker", "protection_events")
    }
    if isinstance(vi_slim.get("diagnostics"), dict):
        vi_slim["diagnostics"] = {
            k: v for k, v in vi_slim["diagnostics"].items() if k not in ("monthly_tracker", "protection_events")
        }
    _write_json(SNAP_DIR / "quant_vi.json", vi_slim)

    print("[Snapshot] Building 7-track Rebalance Tracker & Broker ETF Planner snapshots...")
    tracker_rep = web_app._ensure_tracker_payload(force=True)
    _write_json(SNAP_DIR / "rebalance_tracker.json", tracker_rep)

    live_fx, fx_date = get_live_usdthb_rate(force_refresh=False)
    bp_default = web_app._compute_broker_plan_sync(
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
    _write_json(
        SNAP_DIR / "broker_planner_meta.json",
        {
            "strategies": web_app.broker_planner.SUPPORTED_PLANNER_STRATEGIES,
            "default_fx_rate": live_fx,
            "fx_as_of_date": fx_date,
            "default_plan": bp_default,
        },
    )

    print("[Snapshot] Building Exness L/S Live Signal Tracker & Lot Planner snapshots...")
    all_prices = get_prices()
    saved_all = db.get_all_backtest_results()
    ex_snap = exness_trade_planner.build_exness_tracker_snapshot(
        prices=all_prices,
        saved_backtests=saved_all,
        live_fx=live_fx,
        fx_date=fx_date,
    )
    _write_json(SNAP_DIR / "exness_tracker.json", ex_snap)
    ex_default_plan = exness_trade_planner.calculate_exness_trade_plan(
        ex_snap,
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
    _write_json(
        SNAP_DIR / "exness_planner_meta.json",
        {
            "strategies": exness_trade_planner.EXNESS_PLANNER_STRATEGIES,
            "default_fx_rate": live_fx,
            "fx_as_of_date": fx_date,
            "contract_specs": ex_snap.get("contract_specs", {}),
            "default_plan": ex_default_plan,
        },
    )

    print("[Snapshot] Building Exness MT5 Bot Factory snapshot (10 assets x 3 risk modes + MQL5 code)...")
    mt5_rep = exness_mt5_bots.build_mt5_bots_report(include_all_modes=True)
    _write_json(SNAP_DIR / "mt5_bots.json", mt5_rep)

    print("[Snapshot] Writing latest_prices.json for live Vercel DCA & Portfolio valuation...")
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
    _write_json(
        SNAP_DIR / "latest_prices.json",
        {
            "as_of_date": all_prices.index[-1].strftime("%Y-%m-%d") if len(all_prices) else "",
            "fx_usdthb": live_fx,
            "fx_date": fx_date,
            "prices": latest_px,
            "prev_prices": prev_px,
            "day_chg_pct": day_chg,
            "contract_specs": EXNESS_CONTRACT_SPECS,
            "proxy_map": BROKER_ETF_PROXY_MAP,
            "stock_11sector_universe": list(STOCK_11SECTOR_UNIVERSE),
            "splits": get_known_splits_map(),
        },
    )

    print("[Snapshot] Pre-computing default Multi-Strategy HRP Portfolio...")
    saved = db.get_all_backtest_results()
    passed_ids = [sid for sid in STRATEGIES.keys() if saved.get(sid, {}).get("passed")]
    if len(passed_ids) < 2:
        passed_ids = list(STRATEGIES.keys())[:4]
    tickers_set = {BENCHMARK_TICKER, RISK_FREE_TICKER}
    tickers_set.update(portfolio_optimizer.PORTFOLIO_BENCHMARK_TICKERS)
    for sid in passed_ids:
        for t in STRATEGIES[sid]["universe"]:
            tickers_set.add(t)
    p_hrp = get_prices(sorted(tickers_set))
    hrp_port = portfolio_optimizer.build_multi_strategy_portfolio(
        strategy_ids=passed_ids,
        prices=p_hrp,
        method="hrp",
        target_vol=0.12,
        kelly_fraction=0.50,
        inertia_buffer=0.10,
    )
    _write_json(SNAP_DIR / "default_portfolio.json", hrp_port)

    print("[Snapshot] Building External Strategy Scout 15-candidate Gauntlet snapshot...")
    ext_gauntlet = external_strategies.build_external_gauntlet_report(all_prices)
    web_app._EXTERNAL_GAUNTLET_CACHE["default"] = ext_gauntlet
    _write_json(SNAP_DIR / "external_gauntlet.json", ext_gauntlet)

    print("[Snapshot] Writing Data Hub sources, auto-sync status, and Open-Access papers...")
    sources_snap = sync_manager.get_sources_overview()
    _write_json(SNAP_DIR / "sources.json", sources_snap)
    _write_json(SNAP_DIR / "auto_sync_status.json", sync_manager.get_auto_sync_status())
    _write_json(
        SNAP_DIR / "alert_preview.json",
        {
            "settings": webhook_alerts.sanitize_settings_for_ui(db.get_alert_settings()),
            "history": [],
            "cloud_readonly": True,
        },
    )
    papers = db.list_discovered_papers(limit=500)
    for p in papers:
        p["branch_name_th"] = BRANCH_MAP.get(p.get("branch_id", ""), {}).get("name_th", "")
    stats = db.get_discovered_paper_stats()
    _write_json(
        SNAP_DIR / "papers_catalog.json",
        {"total": stats["total"], "by_source": stats["by_source"], "papers": papers},
    )
    _write_json(SNAP_DIR / "papers_saved.json", {"papers": db.list_saved_papers()})

    print(f"[Snapshot] Writing individual JSONs for {len(STRATEGIES)} strategies...")
    criteria = db.get_criteria()
    rob_map = db.get_all_robustness_results()

    print("[Snapshot] Building Market Pulse, Macro Regime, Consensus & Strategy Arena snapshot...")
    try:
        fred_df = external_feeds.get_fred_macro(force_refresh=False)
    except Exception:
        fred_df = None
    pulse_snap = market_pulse.build_market_pulse_snapshot(
        prices=all_prices,
        fred_df=fred_df,
        saved_backtests=saved_all,
        rob_map=rob_map,
        include_news=True,
    )
    _write_json(SNAP_DIR / "market_pulse.json", pulse_snap)

    print("[Snapshot] Building Alpha Regeneration & Self-Healing Replacement snapshot...")
    regen_snap = alpha_regen.build_alpha_regen_overview(
        prices=all_prices,
        saved_backtests=saved_all,
        rob_map=rob_map,
        use_parallel=True,
        batch_max_candidates=4,
    )
    _write_json(SNAP_DIR / "alpha_regen.json", regen_snap)

    print("[Snapshot] Building Alpha Regeneration Walk-Forward Cadence Lab snapshot (1M/3M/1Y/3Y/5Y)...")
    cad_snap = alpha_regen.build_cadence_study_snapshot(
        prices=all_prices,
        saved_backtests=saved_all,
    )
    _write_json(SNAP_DIR / "alpha_regen_cadence.json", cad_snap)

    print("[Snapshot] Building 6-System Live Trading Cockpit snapshots...")
    held_vel = {str(h.get("ticker") or "").upper() for h in ((vel_rep.get("pure_1x_diagnostics") or {}).get("current_holdings") or [])}
    ev_snap = event_risk_guard.build_event_risk_report(all_prices, held_tickers=held_vel)
    _write_json(SNAP_DIR / "event_risk_guard.json", ev_snap)
    cockpit_ov = live_cockpit.build_cockpit_overview(
        prices=all_prices,
        tracker_payload=tracker_rep,
        velocity_rep=vel_rep,
        market_pulse_snap=pulse_snap,
        fx_usdthb=live_fx,
        earnings_warnings=ev_snap.get("earnings_warnings") or [],
    )
    _write_json(SNAP_DIR / "cockpit_overview.json", cockpit_ov)
    fwd_snap = live_cockpit.build_forward_test_report(all_prices, saved_all)
    _write_json(SNAP_DIR / "forward_test.json", fwd_snap)
    def_w_shock = ((cockpit_ov.get("models") or {}).get("velocity_surge_1x") or {}).get("weights_pct")
    crisis_snap = crisis_and_thai_lab.build_crisis_replay_report(all_prices, saved_all, default_weights=def_w_shock)
    _write_json(SNAP_DIR / "crisis_replay.json", crisis_snap)
    thai_snap = crisis_and_thai_lab.build_thai_reality_report(all_prices, saved_all)
    _write_json(SNAP_DIR / "thai_reality.json", thai_snap)
    dsl_snap = rule_dsl_builder.build_dsl_presets_snapshot(all_prices)
    _write_json(SNAP_DIR / "dsl_presets.json", dsl_snap)
    qf_snap = quantfinance_togo_lab.build_qf_lab_report(all_prices, saved_all, fx_usdthb=live_fx)
    _write_json(SNAP_DIR / "qf_lab.json", qf_snap)
    print("[Snapshot] Building Quantpedia Screener & Anomaly Labs snapshot...")
    qp_snap = quantpedia_lab.build_quantpedia_screener_report(all_prices, saved_all, rob_map)
    _write_json(SNAP_DIR / "quantpedia_screener.json", qp_snap)
    print("[Snapshot] Building Quant Academy & Visual Infographics snapshot...")
    ac_snap = quant_academy.build_quant_academy_report(all_prices, saved_all, rob_map)
    _write_json(SNAP_DIR / "quant_academy.json", ac_snap)
    print("[Snapshot] Building Textbook & Global Quant Models Lab (System 8) snapshot...")
    tb_snap = textbook_quant_lab.build_textbook_lab_report(all_prices, saved_all)
    _write_json(SNAP_DIR / "textbook_lab.json", tb_snap)
    print("[Snapshot] Building 5-System Quant Expansion snapshots (Blender/FIRE, Factor Lab, Intraday/Funding, Survivorship/Digest)...")
    bl_snap = quant_expansion_lab.build_strategy_blender_snapshot(all_prices, saved_all, tracker_payload=tracker_rep)
    _write_json(SNAP_DIR / "strategy_blender.json", bl_snap)
    fl_snap = quant_expansion_lab.build_factor_lab_snapshot(all_prices)
    _write_json(SNAP_DIR / "factor_lab.json", fl_snap)
    inf_snap = quant_expansion_lab.build_intraday_funding_snapshot(all_prices)
    _write_json(SNAP_DIR / "intraday_funding.json", inf_snap)
    sd_snap = quant_expansion_lab.build_survivorship_and_digest_snapshot(
        prices=all_prices,
        saved_backtests=saved_all,
        overview=overview,
        market_pulse=pulse_snap,
        event_risk=ev_snap,
        alpha_regen=regen_snap,
        intraday_funding=inf_snap,
        sources=sources_snap,
    )
    _write_json(SNAP_DIR / "survivorship_digest.json", sd_snap)
    print("[Snapshot] Building System 12 AI Trading Desk snapshot (SMC + 4-Agent Committee + Forecast + Order Flow)...")
    desk_snap = ai_trading_desk.build_ai_trading_desk_snapshot(prices=all_prices, live_binance=True)
    _write_json(SNAP_DIR / "ai_trading_desk.json", desk_snap)
    print("[Snapshot] Building System 13 MedSoopa Quant Lab snapshot (HAR-RV, Hawkes, Hill, t-Copula, 4 Stat Tests)...")
    ms_snap = medsoopa_quant_lab.build_medsoopa_lab_snapshot(prices=all_prices)
    _write_json(SNAP_DIR / "medsoopa_lab.json", ms_snap)
    print("[Snapshot] Building System 14 Global Free-Data Intel snapshot (NY Fed, Treasury, CFTC COT, DeFiLlama, Mempool, F&G, Crowding)...")
    gi_snap = global_free_intel.build_global_intel_snapshot(prices=all_prices)
    _write_json(SNAP_DIR / "global_intel.json", gi_snap)
    print("[Snapshot] Building System 15 Whale & Gov Flow Tracker snapshot (SEC 13F-HR, Treasury TIC, Fed SOMA, CFTC Disagg, CoinGecko)...")
    wf_snap = institutional_flow_tracker.build_whale_flows_snapshot()
    _write_json(SNAP_DIR / "whale_flows.json", wf_snap)
    print("[Snapshot] Building System 16 Frontier Quant Lab snapshot (ACI, PSY BSADF, Turbulence+CS, OHLC/Almgren-Chriss, FFD d*, 5 Live Feeds)...")
    fq_snap = frontier_quant_lab.build_frontier_quant_snapshot(fetch_live=True)
    _write_json(SNAP_DIR / "frontier_quant.json", fq_snap)
    print("[Snapshot] Building System 17 QuantLeak Institutional Desk snapshot (DIX/GEX, Rough Vol RFSV, CSCV PBO, Ken French FF5+MOM, VPIN, Avellaneda-Stoikov)...")
    ql_snap = quantleak_desk_lab.build_quantleak_desk_snapshot(fetch_live=True)
    _write_json(SNAP_DIR / "quantleak_desk.json", ql_snap)
    print("[Snapshot] Building System 19 Global Frontier Desk snapshot (Polymarket, Kalshi, FRED, Auctions, FINRA, DefiLlama, HL, Mempool, 5 pure-stdlib engines)...")
    s19_snap = internet_frontier_desk.build_sys19_desk_snapshot(fetch_live=True, write_cache=True, timeout=6.0)
    _write_json(SNAP_DIR / "sys19_desk.json", s19_snap)
    for sid in STRATEGIES.keys():
        meta = web_app.get_strategy_metadata(sid)
        bt = saved.get(sid)
        if not meta or not bt:
            continue
        merged_rob = web_app._merge_strategy_robustness(sid, bt, rob_map=rob_map)
        if merged_rob is not None:
            bt["metrics"]["robustness"] = merged_rob
        rp = classify_risk_profile(
            bt["metrics"].get("full", {}),
            bt["metrics"].get("out_of_sample", {}),
            bt["metrics"].get("evaluation", {}),
        )
        _write_json(
            STRAT_DIR / f"{sid}.json",
            {
                "meta": meta,
                "criteria": criteria,
                "backtest": bt,
                "risk_profile": rp,
            },
        )

    total_bytes = sum(f.stat().st_size for f in SNAP_DIR.rglob("*.json"))
    total_mb = round(total_bytes / (1024 * 1024), 2)
    print(f"[Snapshot] Done! Generated {len(list(SNAP_DIR.rglob('*.json')))} files ({total_mb} MB) in {SNAP_DIR}")
    return {"files": len(list(SNAP_DIR.rglob("*.json"))), "size_mb": total_mb}


if __name__ == "__main__":
    build_all_snapshots()
