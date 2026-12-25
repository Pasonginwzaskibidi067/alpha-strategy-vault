"""Live Execution Cockpit & Shadow Forward-Test (Paper-Trading) Engine."""

from __future__ import annotations

import math
from typing import Any, Optional

import numpy as np
import pandas as pd

import cockpit_pure
import database as db
from metrics import sanitize_json
from strategies import STRATEGIES

DEFAULT_SHADOW_INCEPTION = "2026-09-01"

COCKPIT_MODEL_DEFS: list[tuple[str, str, str]] = [
    ("velocity_surge_1x", "apex_velocity_surge_1x", "⚡ Velocity Surge 1.0x (หุ้น & ETF พุ่งแรงรายวัน)"),
    ("kelly_etf_1x", "apex_kelly_etf_1x", "🏦 Apex Kelly ETF 1.0x (หุ้น & ETF ล้วน)"),
    ("quant_vi", "quant_vi_quality_compounder", "💎 Quant VI Quality-Value 1.0x (งบการเงิน SEC)"),
    ("all_weather", "dalio_all_weather_dynamic", "⚖️ Ray Dalio All Weather Dynamic"),
    ("global_btc", "global_multi_asset_btc_rot", "🌍 Global Multi-Asset + BTC Max-Sharpe"),
    ("ext_haa_balanced", "ext_haa_balanced", "🛡️ HAA-Balanced (YouTube / Allocate Smartly)"),
    ("ext_yt_btc_gold_tech_trend", "ext_yt_btc_gold_tech_trend", "🟡 Multi-EMA BTC-Gold-Tech Trend (Grade A)"),
]


def _extract_actual_positions_from_trades(trades: list[dict[str, Any]]) -> list[dict[str, Any]]:
    pos_qty: dict[str, float] = {}
    pos_cost: dict[str, float] = {}
    for tr in trades:
        if str(tr.get("mode") or "spot").lower() != "spot":
            continue
        tk = str(tr.get("ticker") or "").strip().upper()
        act = str(tr.get("action") or "BUY").upper()
        qty = float(tr.get("qty") or 0.0)
        px = float(tr.get("price") or 0.0)
        if not tk or qty <= 0:
            continue
        if act == "BUY":
            old_q = pos_qty.get(tk, 0.0)
            old_c = pos_cost.get(tk, 0.0) * old_q
            pos_qty[tk] = old_q + qty
            pos_cost[tk] = (old_c + qty * px) / max(pos_qty[tk], 1e-9)
        elif act == "SELL":
            pos_qty[tk] = max(0.0, pos_qty.get(tk, 0.0) - qty)
        elif act == "SPLIT":
            pos_qty[tk] = pos_qty.get(tk, 0.0) * qty
            pos_cost[tk] = pos_cost.get(tk, 0.0) / max(qty, 1e-9)
    return [
        {"ticker": tk, "qty": round(q, 6), "avg_cost": round(pos_cost.get(tk, 0.0), 4)}
        for tk, q in pos_qty.items()
        if q > 1e-6
    ]


def _latest_weights_from_strategy(sid: str, prices: pd.DataFrame) -> dict[str, float]:
    meta = STRATEGIES.get(sid)
    if not meta:
        return {"SHY": 100.0}
    try:
        cols = [c for c in dict.fromkeys(list(meta["universe"]) + ["SPY", "SHY"]) if c in prices.columns]
        w_df = meta["fn"](prices[cols], meta["default_params"])
        if len(w_df) == 0:
            return {"SHY": 100.0}
        last = w_df.iloc[-1]
        out = {str(c).upper(): round(float(v) * 100.0, 2) for c, v in last.items() if abs(float(v)) >= 0.005}
        return out or {"SHY": 100.0}
    except Exception:
        return {"SHY": 100.0}


def build_cockpit_overview(
    prices: pd.DataFrame,
    tracker_payload: Optional[dict[str, Any]] = None,
    velocity_rep: Optional[dict[str, Any]] = None,
    market_pulse_snap: Optional[dict[str, Any]] = None,
    fx_usdthb: float = 34.0,
    earnings_warnings: Optional[list[str]] = None,
) -> dict[str, Any]:
    """Assemble live target weights, latest prices, regime banner, and default trade diff ticket."""
    as_of = prices.index[-1].strftime("%Y-%m-%d") if len(prices) else ""
    latest_prices: dict[str, float] = {}
    for c in prices.columns:
        s = pd.to_numeric(prices[c], errors="coerce").dropna()
        s = s[s > 0]
        if len(s) > 0:
            latest_prices[str(c).upper()] = round(float(s.iloc[-1]), 4)

    tracks = (tracker_payload or {}).get("tracks") or {}
    models: dict[str, dict[str, Any]] = {}
    for mkey, sid, label_th in COCKPIT_MODEL_DEFS:
        weights: dict[str, float] = {}
        dd_mult = 1.0
        if mkey == "velocity_surge_1x" and isinstance(velocity_rep, dict):
            diag = velocity_rep.get("pure_1x_diagnostics") or velocity_rep.get("diagnostics") or {}
            holds = diag.get("current_holdings") or []
            weights = {str(h["ticker"]).upper(): float(h["weight_pct"]) for h in holds if abs(float(h.get("weight_pct") or 0)) >= 0.1}
            dd_mult = float(diag.get("live_brake_mult") or 1.0)
        if not weights and mkey in tracks:
            tr = tracks[mkey]
            holds = tr.get("current_holdings") or tr.get("latest_holdings") or []
            if isinstance(holds, list) and holds:
                weights = {str(h["ticker"]).upper(): float(h["weight_pct"]) for h in holds if abs(float(h.get("weight_pct") or 0)) >= 0.1}
            elif isinstance(tr.get("latest_weights"), dict):
                weights = {str(k).upper(): round(float(v) * 100.0, 2) for k, v in tr["latest_weights"].items() if abs(float(v)) >= 0.001}
        if not weights:
            weights = _latest_weights_from_strategy(sid, prices)
        models[mkey] = {
            "key": mkey,
            "strategy_id": sid,
            "label_th": label_th,
            "dd_brake_mult": round(dd_mult, 2),
            "weights_pct": weights,
        }

    regime_label = ""
    if isinstance(market_pulse_snap, dict):
        reg = market_pulse_snap.get("regime") or {}
        regime_label = str(reg.get("label_th") or reg.get("name_en") or reg.get("regime_id") or "")

    try:
        actual_pos = _extract_actual_positions_from_trades(db.list_my_portfolio_trades("pf_main"))
    except Exception:
        actual_pos = []

    default_key = "velocity_surge_1x"
    default_m = models[default_key]
    default_ticket = cockpit_pure.compute_trade_diff_ticket(
        target_weights=default_m["weights_pct"],
        actual_positions=actual_pos,
        latest_prices=latest_prices,
        budget_usd=100000.0 / max(fx_usdthb, 1.0),
        fx_usdthb=fx_usdthb,
        commission_bps=10.0,
        strategy_label=default_m["label_th"],
        as_of_date=as_of,
        regime_label=regime_label,
        dd_brake_mult=default_m["dd_brake_mult"],
        earnings_warnings=earnings_warnings,
    )

    return sanitize_json(
        {
            "as_of_date": as_of,
            "fx_usdthb": round(float(fx_usdthb), 2),
            "regime_label": regime_label or "Neutral / Risk-Aware",
            "actual_positions_count": len(actual_pos),
            "actual_positions": actual_pos,
            "models": models,
            "model_list": [{"key": k, "strategy_id": m["strategy_id"], "label_th": m["label_th"]} for k, m in models.items()],
            "default_strategy_key": default_key,
            "default_ticket": default_ticket,
            "earnings_warnings": list(earnings_warnings or []),
        }
    )


def build_forward_test_report(
    prices: pd.DataFrame,
    saved_backtests: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    """Track all passing strategies in Shadow Forward-Test mode from locked inception date."""
    passed_items = [
        (sid, bt)
        for sid, bt in (saved_backtests or {}).items()
        if bt.get("passed") and sid in STRATEGIES
    ]
    inception_seed = [
        {
            "strategy_id": sid,
            "inception_date": DEFAULT_SHADOW_INCEPTION,
            "backtest_sharpe": float(((bt.get("metrics") or {}).get("full") or {}).get("sharpe") or 0.0),
            "backtest_cagr_pct": float(((bt.get("metrics") or {}).get("full") or {}).get("cagr_pct") or 0.0),
            "backtest_vol_pct": float(((bt.get("metrics") or {}).get("full") or {}).get("ann_vol_pct") or 12.0),
        }
        for sid, bt in passed_items
    ]
    inceptions = db.ensure_forward_inceptions(inception_seed)

    rows: list[dict[str, Any]] = []
    status_counts = {"OUTPERFORMING": 0, "ON_TRACK": 0, "WATCH_DRIFT": 0, "ALERT_2SIGMA": 0}
    as_of = ""

    for sid, bt in passed_items:
        eq = bt.get("equity") or {}
        dates = eq.get("dates") or []
        strat_eq = eq.get("strategy_equity") or eq.get("strategy") or []
        if len(dates) < 10 or len(dates) != len(strat_eq):
            continue
        if not as_of or dates[-1] > as_of:
            as_of = dates[-1]

        inc = inceptions.get(sid) or {}
        inc_dt = str(inc.get("inception_date") or DEFAULT_SHADOW_INCEPTION)
        full_m = (bt.get("metrics") or {}).get("full") or {}
        bt_sr = float(full_m.get("sharpe") or inc.get("backtest_sharpe") or 0.0)
        bt_cagr = float(full_m.get("cagr_pct") or inc.get("backtest_cagr_pct") or 0.0)
        bt_vol = max(float(full_m.get("ann_vol_pct") or inc.get("backtest_vol_pct") or 12.0), 3.0)

        idx_start = next((i for i, d in enumerate(dates) if d >= inc_dt), max(0, len(dates) - 10))
        sub_dates = dates[idx_start:]
        sub_eq = [float(x) for x in strat_eq[idx_start:]]
        if len(sub_eq) < 3 or sub_eq[0] <= 0:
            idx_start = max(0, len(dates) - 10)
            sub_dates = dates[idx_start:]
            sub_eq = [float(x) for x in strat_eq[idx_start:]]
        if len(sub_eq) < 3 or sub_eq[0] <= 0:
            continue

        # Scale correctly whether saved equity is daily or sampled bi-weekly
        d0 = pd.Timestamp(sub_dates[0])
        d1 = pd.Timestamp(sub_dates[-1])
        cal_days = max((d1 - d0).days, 7)
        years_elapsed = cal_days / 365.25
        approx_td = max(1, int(round(years_elapsed * 252.0)))
        nav = [v / sub_eq[0] for v in sub_eq]
        rets = [(nav[i] / nav[i - 1]) - 1.0 for i in range(1, len(nav)) if nav[i - 1] > 0]
        obs_per_yr = max(1.0, len(rets) / max(years_elapsed, 0.05))
        tot_ret_pct = (nav[-1] - 1.0) * 100.0
        ann_cagr_pct = ((nav[-1] ** (1.0 / max(years_elapsed, 0.05))) - 1.0) * 100.0
        mean_r = float(np.mean(rets)) if rets else 0.0
        std_r = float(np.std(rets, ddof=1)) if len(rets) > 1 else 0.0
        live_sr = (math.sqrt(obs_per_yr) * mean_r / std_r) if std_r > 1e-6 else 0.0

        peak = nav[0]
        max_dd = 0.0
        for v in nav:
            if v > peak:
                peak = v
            dd = (v / peak) - 1.0
            if dd < max_dd:
                max_dd = dd

        # Expected log-return cone from backtest CAGR & Vol
        mu_yr = math.log(max(1.0 + bt_cagr / 100.0, 0.5))
        sig_yr = bt_vol / 100.0
        exp_log = mu_yr * years_elapsed
        sd_log = sig_yr * math.sqrt(max(years_elapsed, 0.02))
        actual_log = math.log(max(nav[-1], 0.01))
        drift_z = (actual_log - exp_log) / max(sd_log, 1e-4)

        if drift_z >= 0.75:
            status = "OUTPERFORMING"
        elif drift_z >= -1.0:
            status = "ON_TRACK"
        elif drift_z >= -2.0:
            status = "WATCH_DRIFT"
        else:
            status = "ALERT_2SIGMA"
        status_counts[status] += 1

        step = max(len(sub_dates) // 36, 1)
        idxs = list(range(0, len(sub_dates), step))
        if idxs[-1] != len(sub_dates) - 1:
            idxs.append(len(sub_dates) - 1)
        cone_dates = [sub_dates[k] for k in idxs]
        cone_actual = [round(nav[k] * 100.0, 2) for k in idxs]
        cone_exp = []
        cone_u1 = []
        cone_l1 = []
        cone_l2 = []
        for k in idxs:
            yk = max((pd.Timestamp(sub_dates[k]) - d0).days, 0) / 365.25
            cone_exp.append(round(math.exp(mu_yr * yk) * 100.0, 2))
            cone_u1.append(round(math.exp(mu_yr * yk + sig_yr * math.sqrt(yk)) * 100.0, 2))
            cone_l1.append(round(math.exp(mu_yr * yk - sig_yr * math.sqrt(yk)) * 100.0, 2))
            cone_l2.append(round(math.exp(mu_yr * yk - 2.0 * sig_yr * math.sqrt(yk)) * 100.0, 2))

        meta = STRATEGIES[sid]
        rows.append(
            {
                "strategy_id": sid,
                "name_en": meta.get("name_en", sid),
                "name_th": meta.get("name_th", sid),
                "grade": bt.get("grade", "-"),
                "inception_date": sub_dates[0],
                "live_days": approx_td,
                "live_return_pct": round(tot_ret_pct, 2),
                "live_ann_cagr_pct": round(ann_cagr_pct, 1),
                "live_sharpe": round(live_sr, 2),
                "live_max_dd_pct": round(max_dd * 100.0, 2),
                "backtest_sharpe": round(bt_sr, 2),
                "backtest_cagr_pct": round(bt_cagr, 1),
                "live_to_bt_ratio": round(live_sr / bt_sr, 2) if bt_sr > 0.1 else 0.0,
                "drift_z_score": round(drift_z, 2),
                "health_status": status,
                "cone_chart": {
                    "dates": cone_dates,
                    "actual_nav": cone_actual,
                    "expected_nav": cone_exp,
                    "upper_1s": cone_u1,
                    "lower_1s": cone_l1,
                    "lower_2s": cone_l2,
                },
            }
        )

    rows.sort(key=lambda r: r["drift_z_score"], reverse=True)
    return sanitize_json(
        {
            "as_of_date": as_of,
            "default_inception_date": DEFAULT_SHADOW_INCEPTION,
            "summary": {
                "total_tracked": len(rows),
                "outperforming": status_counts["OUTPERFORMING"],
                "on_track": status_counts["ON_TRACK"],
                "watch_drift": status_counts["WATCH_DRIFT"],
                "alert_2sigma": status_counts["ALERT_2SIGMA"],
                "avg_live_return_pct": round(float(np.mean([r["live_return_pct"] for r in rows])), 2) if rows else 0.0,
                "avg_drift_z": round(float(np.mean([r["drift_z_score"] for r in rows])), 2) if rows else 0.0,
            },
            "strategies": rows,
        }
    )
