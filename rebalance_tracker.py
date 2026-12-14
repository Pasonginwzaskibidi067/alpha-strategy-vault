"""Monthly Rebalance & DD-Brake / Circuit-Breaker Audit Tracker for Flagship Engines."""

from __future__ import annotations

from collections import defaultdict
from typing import Any

import numpy as np
import pandas as pd

from config import DEFAULT_EVAL_START, RISK_FREE_TICKER, STOCK_11SECTOR_UNIVERSE
from metrics import sanitize_json

ASSET_BUCKETS: list[dict[str, str]] = [
    {"id": "stocks", "label_th": "หุ้นรายตัว (11 กลุ่ม)", "color": "#10b981"},
    {"id": "indices", "label_th": "ดัชนีหุ้น (Indices)", "color": "#38bdf8"},
    {"id": "btc", "label_th": "Bitcoin (BTC)", "color": "#f97316"},
    {"id": "bonds", "label_th": "พันธบัตร (Bonds)", "color": "#818cf8"},
    {"id": "gold_comm", "label_th": "ทองคำ/โภคภัณฑ์", "color": "#eab308"},
    {"id": "reit_fx", "label_th": "อสังหาฯ/FX", "color": "#ec4899"},
    {"id": "shy", "label_th": "SHY / เงินสด & Margin", "color": "#94a3b8"},
]

_BUCKET_META: dict[str, tuple[str, str]] = {
    b["id"]: (b["label_th"], b["color"]) for b in ASSET_BUCKETS
}

_INDEX_SET = {"SPY", "QQQ", "DIA", "IWM", "EFA", "EEM"}
_BOND_SET = {"TLT", "IEF", "TIP", "LQD", "HYG", "AGG"}
_GOLD_COMM_SET = {"GLD", "SLV", "DBC", "USOIL", "COPPER", "USO", "CPER", "COPX", "UNG", "DBA", "AGRI"}
_REIT_FX_SET = {"VNQ", "USDJPY", "EURUSD", "GBPUSD", "AUDUSD", "UUP", "DXJ", "FXE", "FXB", "FXA"}
_BTC_SET = {"BTCUSD", "IBIT", "BITO", "MSTR", "COIN"}
_STOCK_SET = set(STOCK_11SECTOR_UNIVERSE)


def classify_asset_bucket(ticker: str) -> tuple[str, str, str]:
    """Return (bucket_id, label_th, color) for a given asset ticker."""
    sym = str(ticker or "").strip().upper()
    if sym in _BTC_SET:
        bid = "btc"
    elif sym == RISK_FREE_TICKER:
        bid = "shy"
    elif sym in _INDEX_SET:
        bid = "indices"
    elif sym in _BOND_SET:
        bid = "bonds"
    elif sym in _GOLD_COMM_SET:
        bid = "gold_comm"
    elif sym in _REIT_FX_SET:
        bid = "reit_fx"
    elif sym in _STOCK_SET:
        bid = "stocks"
    else:
        bid = "stocks"
    lbl, col = _BUCKET_META[bid]
    return bid, lbl, col


def build_monthly_rebalance_ledger(
    w_df: pd.DataFrame,
    eval_start: str = DEFAULT_EVAL_START,
    min_display_pct: float = 0.5,
) -> dict[str, Any]:
    """Build month-by-month asset weight changes, category buckets, and timeline chart series."""
    if w_df is None or w_df.empty:
        return sanitize_json(
            {
                "monthly_ledger": [],
                "timeline_chart": {
                    "months": [],
                    "stocks": [],
                    "indices": [],
                    "btc": [],
                    "bonds": [],
                    "gold_comm": [],
                    "reit_fx": [],
                    "shy": [],
                    "gross_risky": [],
                },
                "summary": {
                    "total_months": 0,
                    "avg_monthly_turnover_pct": 0.0,
                    "latest_month": None,
                    "available_years": [],
                    "tracked_tickers": [],
                },
            }
        )

    w_sub = w_df.loc[pd.Timestamp(eval_start) :]
    if w_sub.empty:
        w_sub = w_df

    months = pd.Series(w_sub.index).dt.to_period("M").values
    mask_m = np.zeros(len(w_sub), dtype=bool)
    if len(w_sub) > 1:
        mask_m[:-1] = months[:-1] != months[1:]
    mask_m[-1] = True
    m_pos = np.where(mask_m)[0]

    cols = list(w_sub.columns)
    risky_cols = [c for c in cols if c != RISK_FREE_TICKER]
    bucket_keys = [b["id"] for b in ASSET_BUCKETS]
    col_buckets = {c: classify_asset_bucket(c) for c in cols}

    monthly_rows: list[dict[str, Any]] = []
    timeline: dict[str, list[Any]] = {
        "months": [],
        "stocks": [],
        "indices": [],
        "btc": [],
        "bonds": [],
        "gold_comm": [],
        "reit_fx": [],
        "shy": [],
        "gross_risky": [],
    }
    tracked_set: set[str] = set()
    years_set: set[int] = set()
    turnovers: list[float] = []
    prev_buckets: dict[str, float] | None = None

    for m_idx, pos in enumerate(m_pos):
        dt = w_sub.index[pos]
        cur_w = w_sub.iloc[pos]
        if m_idx > 0:
            prev_w = w_sub.iloc[m_pos[m_idx - 1]]
        else:
            prev_w = pd.Series(0.0, index=cols, dtype=float)
            if RISK_FREE_TICKER in prev_w.index:
                prev_w[RISK_FREE_TICKER] = 1.0

        changes: list[dict[str, Any]] = []
        active_holdings: list[dict[str, Any]] = []
        buckets: dict[str, float] = {k: 0.0 for k in bucket_keys}

        for c in cols:
            b_id, b_lbl, b_col = col_buckets[c]
            cur_val = float(cur_w.get(c, 0.0) or 0.0)
            prev_val = float(prev_w.get(c, 0.0) or 0.0)
            buckets[b_id] += cur_val * 100.0

            p_pct = round(prev_val * 100.0, 1)
            n_pct = round(cur_val * 100.0, 1)
            d_pct = round(n_pct - p_pct, 1)

            if abs(n_pct) >= min_display_pct:
                tracked_set.add(c)
                active_holdings.append(
                    {
                        "ticker": c,
                        "bucket": b_id,
                        "bucket_label_th": b_lbl,
                        "color": b_col,
                        "weight_pct": n_pct,
                    }
                )

            if abs(p_pct) < min_display_pct and abs(n_pct) < min_display_pct:
                continue

            tracked_set.add(c)
            if c == RISK_FREE_TICKER:
                if d_pct >= min_display_pct:
                    action = "INCREASE"
                elif d_pct <= -min_display_pct:
                    action = "DECREASE"
                else:
                    action = "HOLD"
            else:
                if abs(p_pct) < min_display_pct and abs(n_pct) >= min_display_pct:
                    action = "NEW"
                elif abs(p_pct) >= min_display_pct and abs(n_pct) < min_display_pct:
                    action = "EXIT"
                elif d_pct >= min_display_pct:
                    action = "INCREASE"
                elif d_pct <= -min_display_pct:
                    action = "DECREASE"
                else:
                    action = "HOLD"

            changes.append(
                {
                    "ticker": c,
                    "bucket": b_id,
                    "bucket_label_th": b_lbl,
                    "color": b_col,
                    "prev_pct": p_pct,
                    "new_pct": n_pct,
                    "delta_pct": d_pct,
                    "action": action,
                }
            )

        changes.sort(key=lambda z: abs(z["delta_pct"]), reverse=True)
        active_holdings.sort(key=lambda z: z["weight_pct"], reverse=True)
        increases = [ch for ch in changes if ch["ticker"] != RISK_FREE_TICKER and ch["action"] in ("NEW", "INCREASE")]
        decreases = [ch for ch in changes if ch["ticker"] != RISK_FREE_TICKER and ch["action"] in ("EXIT", "DECREASE")]

        buckets_rounded = {k: round(buckets[k], 1) for k in bucket_keys}
        if prev_buckets is None:
            bucket_deltas = {k: round(buckets_rounded[k] - (100.0 if k == "shy" else 0.0), 1) for k in bucket_keys}
        else:
            bucket_deltas = {k: round(buckets_rounded[k] - prev_buckets[k], 1) for k in bucket_keys}
        prev_buckets = buckets_rounded

        gross_risky_pct = round(float(cur_w[risky_cols].abs().sum() * 100.0), 1) if risky_cols else 0.0
        net_risky_pct = round(float(cur_w[risky_cols].sum() * 100.0), 1) if risky_cols else 0.0
        shy_pct = round(float(cur_w.get(RISK_FREE_TICKER, 0.0) * 100.0), 1)
        turnover_pct = (
            round(float((cur_w[risky_cols] - prev_w[risky_cols]).abs().sum() * 50.0), 1) if risky_cols else 0.0
        )
        turnovers.append(turnover_pct)

        m_str = dt.strftime("%Y-%m")
        yr = int(dt.year)
        years_set.add(yr)

        timeline["months"].append(m_str)
        for k in bucket_keys:
            timeline[k].append(buckets_rounded[k])
        timeline["gross_risky"].append(gross_risky_pct)

        monthly_rows.append(
            {
                "month": m_str,
                "year": yr,
                "date": dt.strftime("%Y-%m-%d"),
                "gross_risky_pct": gross_risky_pct,
                "net_risky_pct": net_risky_pct,
                "shy_pct": shy_pct,
                "turnover_pct": turnover_pct,
                "buckets": buckets_rounded,
                "bucket_deltas": bucket_deltas,
                "changes": changes,
                "increases": increases,
                "decreases": decreases,
                "active_holdings": active_holdings,
            }
        )

    monthly_rows.reverse()
    avg_turnover = round(float(np.mean(turnovers)), 1) if turnovers else 0.0

    return sanitize_json(
        {
            "monthly_ledger": monthly_rows,
            "timeline_chart": timeline,
            "summary": {
                "total_months": len(monthly_rows),
                "avg_monthly_turnover_pct": avg_turnover,
                "latest_month": monthly_rows[0]["month"] if monthly_rows else None,
                "available_years": sorted(years_set, reverse=True),
                "tracked_tickers": sorted(tracked_set),
            },
        }
    )


def summarize_protection_events(events: list[dict[str, Any]]) -> dict[str, Any]:
    """Summarize DD-Brake, crash-stop, circuit-breaker, and bear-gate ejection events."""
    dd_hits = 0
    dd_recovers = 0
    btc_stops = 0
    stock_circuits = 0
    bear_exits = 0
    vol_brakes = 0
    delisted_ejects = 0
    ticker_cuts: dict[str, list[tuple[str, float]]] = defaultdict(list)

    for ev in events or []:
        etype = str(ev.get("event_type", ""))
        if etype.startswith("DD_BRAKE_TIER_"):
            dd_hits += 1
        elif etype == "DD_BRAKE_RECOVER":
            dd_recovers += 1
        elif etype == "BTC_CRASH_STOP":
            btc_stops += 1
        elif etype == "STOCK_CIRCUIT_EJECT":
            stock_circuits += 1
        elif etype in ("BEAR_GATE_EXIT", "DEFENSIVE_CASCADE"):
            bear_exits += 1
        elif etype == "VOL_TARGET_BRAKE":
            vol_brakes += 1
        elif etype in ("DELISTED_EJECT", "LIFECYCLE_DEMOTE"):
            delisted_ejects += 1

        if etype != "DD_BRAKE_RECOVER":
            for item in ev.get("assets_cut", []) or []:
                t = str(item.get("ticker", "")).strip()
                if not t or t == RISK_FREE_TICKER:
                    continue
                delta = float(item.get("delta_pct", 0.0) or 0.0)
                if delta < 0.0:
                    b_id = str(item.get("bucket") or classify_asset_bucket(t)[0])
                    ticker_cuts[t].append((b_id, delta))

    top_ejected: list[dict[str, Any]] = []
    for t, entries in ticker_cuts.items():
        b_id = entries[0][0]
        avg_cut = round(float(np.mean([e[1] for e in entries])), 1)
        top_ejected.append({"ticker": t, "bucket": b_id, "count": len(entries), "avg_cut_pct": avg_cut})

    top_ejected.sort(key=lambda z: (z["count"], -z["avg_cut_pct"]), reverse=True)

    return sanitize_json(
        {
            "total_events": len(events or []),
            "dd_brake_hits": dd_hits,
            "dd_brake_recoveries": dd_recovers,
            "btc_stops": btc_stops,
            "stock_circuits": stock_circuits,
            "bear_gate_exits": bear_exits,
            "vol_brakes": vol_brakes,
            "delisted_ejects": delisted_ejects,
            "top_ejected_tickers": top_ejected[:6],
        }
    )
