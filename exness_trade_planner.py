"""Exness CFD Live Trade Tracker, Entry/Exit Signal Engine, and Leverage/Lot-Size Calculator."""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd

from config import DEFAULT_EVAL_START, EXNESS_ALL_UNIVERSE, EXNESS_CONTRACT_SPECS
from metrics import sanitize_json
from strategies import STRATEGIES

DEFAULT_FX_THB_USD = 34.50

EXNESS_PLANNER_STRATEGIES: list[dict[str, str]] = [
    {
        "id": "ai_exness_uncorr_nexus_ls",
        "label_th": "⚡ Antigravity 5-Engine Uncorrelated Nexus (PASS 5/5 • Grade A • แนะนำ)",
        "exit_rule_th": "Trailing EMA50/SMA150 + Volatility Inertia Rebalance • ปิด/กลับฝั่งทันทีเมื่อ Score เปลี่ยน",
        "rebalance_freq_th": "สิ้นเดือน & Signal Shift (รายวัน)",
    },
    {
        "id": "ai_exness_apex_macro_ls",
        "label_th": "🏆 Apex Macro Dual-Side L/S 9 สินทรัพย์ (PASS 5/5 • Grade A)",
        "exit_rule_th": "ออกเมื่อหลุด Regime Trend 200D หรือ Fast-Risk Credit Canary เตือน",
        "rebalance_freq_th": "รายเดือน + Fast-Risk Check",
    },
    {
        "id": "ai_exness_gold_barbell_ls",
        "label_th": "🥇 XAUUSD Macro Barbell L/S (PASS 5/5 • Grade A • ทองคำ + FX + ดัชนี)",
        "exit_rule_th": "Real-Yield & Dollar-Beta Flip → ปิด/ลดน้ำหนักทองคำเมื่อ Real Yield พุ่งเหนือ MA",
        "rebalance_freq_th": "รายเดือน / Signal Threshold",
    },
    {
        "id": "exness_xau_macro_ls",
        "label_th": "🪙 Gold & Macro Yield L/S Overlay (PASS 5/5 • Grade A)",
        "exit_rule_th": "สลับฝั่งตาม XAU/USD Trend + 10Y Treasury Yield Regime",
        "rebalance_freq_th": "รายสัปดาห์ / สิ้นเดือน",
    },
    {
        "id": "ai_exness_fed_carry_ls",
        "label_th": "🏦 Fed-Rate Carry & Dollar Cycle L/S (9 สินทรัพย์)",
        "exit_rule_th": "ออกเมื่อ Fed Rate Slope & FX Carry Spread กลับทิศ",
        "rebalance_freq_th": "รายเดือน",
    },
    {
        "id": "exness_ewmac_ls",
        "label_th": "📈 Carver Multi-Scale EWMAC 10 สินทรัพย์ (รวม BTCUSD 24/7)",
        "exit_rule_th": "Fast/Slow EMA Crossover Forecast กลับฝั่ง (0 → Flat / -Forecast → Short)",
        "rebalance_freq_th": "Dynamic Daily Vol-Scaled",
    },
    {
        "id": "exness_tsmom_ls",
        "label_th": "🔥 Moskowitz TSMOM Multi-Asset 10 สินทรัพย์ (รวม BTCUSD 24/7)",
        "exit_rule_th": "ออก/กลับฝั่งเมื่อ 12M & 3M Excess Return เปลี่ยนเครื่องหมาย",
        "rebalance_freq_th": "สิ้นเดือน",
    },
    {
        "id": "exness_donchian_turtle_ls",
        "label_th": "🐢 Donchian 20/55 Turtle Breakout 10 สินทรัพย์ (รวม BTCUSD)",
        "exit_rule_th": "ออกเมื่อราคาทะลุ Channel 20 วันด้านตรงข้าม หรือ Chandelier ATR Stop",
        "rebalance_freq_th": "รายวัน (Breakout)",
    },
    {
        "id": "exness_fx_cross_ls",
        "label_th": "💱 G10 FX Cross-Sectional Momentum (EUR/GBP/JPY/AUD)",
        "exit_rule_th": "หมุน Long คู่แข็งสุด / Short คู่อ่อนสุดทุกสิ้นเดือน",
        "rebalance_freq_th": "สิ้นเดือน",
    },
    {
        "id": "exness_mr_zscore_ls",
        "label_th": "🔁 Short-Term Mean-Reversion Z-Score L/S (9 สินทรัพย์)",
        "exit_rule_th": "Take Profit เมื่อ Z-Score กลับเข้าใกล้ 0 (Mean) หรือ Time-Stop 5–10 วัน",
        "rebalance_freq_th": "รายวัน (Swing สั้น)",
    },
    {
        "id": "ai_exness_hmm_multi_ls",
        "label_th": "🤖 Causal HMM Multi-Regime 10 สินทรัพย์ (รวม BTCUSD)",
        "exit_rule_th": "เปลี่ยนสถานะเมื่อ Causal Hidden Markov Model ยืนยัน Regime ใหม่",
        "rebalance_freq_th": "รายเดือน / Regime Shift",
    },
]

_STRAT_PLANNER_MAP = {s["id"]: s for s in EXNESS_PLANNER_STRATEGIES}


def _wilder_rsi_last(series: pd.Series, period: int = 14) -> float:
    s = pd.to_numeric(series, errors="coerce").dropna()
    if len(s) < period + 2:
        return 50.0
    delta = s.diff()
    gain = delta.clip(lower=0.0).ewm(alpha=1.0 / period, adjust=False).mean()
    loss = (-delta.clip(upper=0.0)).ewm(alpha=1.0 / period, adjust=False).mean()
    g = float(gain.iloc[-1])
    l = float(loss.iloc[-1])
    if l <= 1e-12:
        return 100.0 if g > 0.0 else 50.0
    rs = g / l
    return round(100.0 - (100.0 / (1.0 + rs)), 1)


def compute_symbol_technicals(prices: pd.DataFrame) -> dict[str, dict[str, Any]]:
    """Compute causal end-of-day price levels, ATR proxy, SMAs, Donchian channels, and RSI per Exness symbol."""
    out: dict[str, dict[str, Any]] = {}
    for sym in EXNESS_ALL_UNIVERSE:
        if sym not in prices.columns:
            continue
        s = pd.to_numeric(prices[sym], errors="coerce").dropna()
        s = s[s > 0.0]
        if len(s) < 25:
            continue
        spec = EXNESS_CONTRACT_SPECS[sym]
        dec = int(spec["decimals"])
        close_px = float(s.iloc[-1])
        prev_px = float(s.iloc[-2]) if len(s) >= 2 else close_px
        day_chg_pct = ((close_px / prev_px) - 1.0) * 100.0 if prev_px > 0.0 else 0.0

        abs_diff = s.diff().abs().dropna()
        atr_20 = float(abs_diff.tail(20).mean()) if len(abs_diff) >= 5 else close_px * 0.01
        if not math.isfinite(atr_20) or atr_20 <= 0.0:
            atr_20 = max(close_px * 0.01, spec["pip_size"])

        rets = s.pct_change().dropna()
        vol20_ann = float(rets.tail(20).std() * math.sqrt(252.0) * 100.0) if len(rets) >= 10 else 15.0

        sma20 = float(s.tail(20).mean())
        sma50 = float(s.tail(min(50, len(s))).mean())
        sma100 = float(s.tail(min(100, len(s))).mean())
        sma200 = float(s.tail(min(200, len(s))).mean())
        hi20 = float(s.tail(20).max())
        lo20 = float(s.tail(20).min())
        rsi14 = _wilder_rsi_last(s, 14)

        out[sym] = {
            "ticker": sym,
            "as_of_date": s.index[-1].strftime("%Y-%m-%d"),
            "close": round(close_px, dec),
            "day_chg_pct": round(day_chg_pct, 2),
            "atr_20": round(atr_20, dec + 1),
            "atr_pct": round((atr_20 / close_px) * 100.0, 2) if close_px > 0.0 else 1.0,
            "vol20_ann_pct": round(vol20_ann, 1),
            "sma_20": round(sma20, dec),
            "sma_50": round(sma50, dec),
            "sma_100": round(sma100, dec),
            "sma_200": round(sma200, dec),
            "donchian_hi_20": round(hi20, dec),
            "donchian_lo_20": round(lo20, dec),
            "rsi_14": rsi14,
            "trend_bias": "UP" if close_px >= sma50 else "DOWN",
        }
    return out


def _extract_active_positions(
    w_row: pd.Series,
    w_df: pd.DataFrame,
    row_idx: int,
    prices: pd.DataFrame,
    min_abs_pct: float = 0.5,
) -> list[dict[str, Any]]:
    """Extract active BUY/SELL positions with causal entry date, entry price, holding days & floating PnL%."""
    out: list[dict[str, Any]] = []
    cur_date = w_df.index[row_idx]
    for sym, w_val in w_row.items():
        if sym not in EXNESS_CONTRACT_SPECS:
            continue
        wt_pct = float(w_val) * 100.0
        if abs(wt_pct) < min_abs_pct:
            continue
        direction = "BUY" if wt_pct > 0.0 else "SELL"
        sgn = 1 if wt_pct > 0.0 else -1

        # Scan backward in daily weights to find when this continuous direction started
        col_arr = pd.to_numeric(w_df[sym], errors="coerce").fillna(0.0).to_numpy(dtype=float, copy=True)
        start_i = row_idx
        while start_i > 0:
            prev_pct = col_arr[start_i - 1] * 100.0
            prev_sgn = 1 if prev_pct >= min_abs_pct else (-1 if prev_pct <= -min_abs_pct else 0)
            if prev_sgn != sgn:
                break
            start_i -= 1

        since_dt = w_df.index[start_i]
        holding_days = max(1, int((cur_date - since_dt).days) + 1)

        entry_px = 0.0
        cur_px = 0.0
        pnl_pct = 0.0
        if sym in prices.columns:
            p_ser = pd.to_numeric(prices[sym], errors="coerce")
            p_cur = p_ser.reindex([cur_date]).iloc[0]
            p_ent = p_ser.reindex([since_dt]).iloc[0]
            dec = int(EXNESS_CONTRACT_SPECS[sym]["decimals"])
            if pd.notna(p_cur) and float(p_cur) > 0.0:
                cur_px = round(float(p_cur), dec)
            if pd.notna(p_ent) and float(p_ent) > 0.0:
                entry_px = round(float(p_ent), dec)
            if entry_px > 0.0 and cur_px > 0.0:
                raw_ret = (cur_px / entry_px) - 1.0
                pnl_pct = round((raw_ret if direction == "BUY" else -raw_ret) * 100.0, 2)

        out.append(
            {
                "ticker": sym,
                "direction": direction,
                "weight_pct": round(wt_pct, 1),
                "abs_weight_pct": round(abs(wt_pct), 1),
                "since_date": since_dt.strftime("%Y-%m-%d"),
                "signal_entry_px": entry_px,
                "current_px": cur_px,
                "holding_days": holding_days,
                "unrealized_pnl_pct": pnl_pct,
            }
        )
    out.sort(key=lambda r: r["abs_weight_pct"], reverse=True)
    return out


def _extract_strategy_exness_track(
    sid: str,
    meta: dict[str, Any],
    prices: pd.DataFrame,
    saved_bt: dict[str, Any] | None,
    max_months: int = 60,
) -> dict[str, Any]:
    """Run causal daily weight engine for one Exness strategy and summarize live + monthly L/S history."""
    strat_spec = _STRAT_PLANNER_MAP[sid]
    bt = saved_bt or {}
    used_params = dict(bt.get("params") or meta.get("default_params") or {})
    full_m = (bt.get("metrics") or {}).get("full") or {}
    oos_m = (bt.get("metrics") or {}).get("out_of_sample") or {}

    univ_cols = [c for c in meta.get("universe", []) if c in prices.columns]
    p_sub = prices[univ_cols].copy()
    w_df = meta["fn"](p_sub, used_params)

    cfd_cols = [c for c in w_df.columns if c in EXNESS_CONTRACT_SPECS]
    w_cfd = w_df[cfd_cols].fillna(0.0) if cfd_cols else pd.DataFrame(index=w_df.index)
    if not w_cfd.empty:
        w_sub = w_cfd.loc[pd.Timestamp(DEFAULT_EVAL_START) :]
        if w_sub.empty:
            w_sub = w_cfd
    else:
        w_sub = w_cfd

    latest_positions: list[dict[str, Any]] = []
    last_active_positions: list[dict[str, Any]] = []
    latest_date = ""
    last_active_date = ""
    monthly_rows: list[dict[str, Any]] = []
    timeline_months: list[str] = []
    timeline_long: list[float] = []
    timeline_short: list[float] = []
    timeline_net: list[float] = []
    timeline_gross: list[float] = []

    if not w_sub.empty and len(cfd_cols) > 0:
        last_idx = len(w_sub) - 1
        latest_date = w_sub.index[last_idx].strftime("%Y-%m-%d")
        latest_positions = _extract_active_positions(w_sub.iloc[last_idx], w_sub, last_idx, prices)

        # Fallback to most recent active day if today is flat
        if latest_positions:
            last_active_positions = list(latest_positions)
            last_active_date = latest_date
        else:
            abs_sum = w_sub.abs().sum(axis=1)
            active_idx = np.where(abs_sum.to_numpy(dtype=float, copy=True) >= 0.005)[0]
            if len(active_idx) > 0:
                ai = int(active_idx[-1])
                last_active_date = w_sub.index[ai].strftime("%Y-%m-%d")
                last_active_positions = _extract_active_positions(w_sub.iloc[ai], w_sub, ai, prices)

        # Build monthly month-end Long/Short rebalance & flip ledger (last max_months)
        months = pd.Series(w_sub.index).dt.to_period("M").to_numpy()
        mask_m = np.zeros(len(w_sub), dtype=bool)
        if len(w_sub) > 1:
            mask_m[:-1] = months[:-1] != months[1:]
        mask_m[-1] = True
        m_pos = np.where(mask_m)[0]
        if len(m_pos) > max_months + 1:
            m_pos = m_pos[-(max_months + 1) :]

        prev_w = pd.Series(0.0, index=cfd_cols)
        for step_k, pos_i in enumerate(m_pos):
            row = w_sub.iloc[pos_i]
            dt = w_sub.index[pos_i]
            if step_k == 0 and len(m_pos) > max_months:
                prev_w = row.copy()
                continue

            opened_inc: list[dict[str, Any]] = []
            closed_dec: list[dict[str, Any]] = []
            active_m: list[dict[str, Any]] = []
            long_sum = 0.0
            short_sum = 0.0
            turn_sum = 0.0

            for col in cfd_cols:
                curr = float(row[col]) * 100.0
                prev = float(prev_w[col]) * 100.0
                diff = curr - prev
                turn_sum += abs(diff)
                if curr >= 0.5:
                    long_sum += curr
                    active_m.append({"ticker": col, "direction": "BUY", "weight_pct": round(curr, 1)})
                elif curr <= -0.5:
                    short_sum += abs(curr)
                    active_m.append({"ticker": col, "direction": "SELL", "weight_pct": round(curr, 1)})

                if abs(diff) < 1.0:
                    continue

                if abs(curr) < 0.5 and abs(prev) >= 0.5:
                    closed_dec.append(
                        {
                            "ticker": col,
                            "direction": "SELL" if prev < 0 else "BUY",
                            "prev_pct": round(prev, 1),
                            "curr_pct": 0.0,
                            "delta_pct": round(diff, 1),
                            "tag": "EXIT",
                        }
                    )
                elif prev * curr < -0.25:
                    opened_inc.append(
                        {
                            "ticker": col,
                            "direction": "BUY" if curr > 0 else "SELL",
                            "prev_pct": round(prev, 1),
                            "curr_pct": round(curr, 1),
                            "delta_pct": round(diff, 1),
                            "tag": "FLIP_BUY" if curr > 0 else "FLIP_SELL",
                        }
                    )
                elif abs(curr) > abs(prev) + 0.5:
                    tag = ("NEW_BUY" if abs(prev) < 0.5 else "ADD_BUY") if curr > 0 else ("NEW_SELL" if abs(prev) < 0.5 else "ADD_SELL")
                    opened_inc.append(
                        {
                            "ticker": col,
                            "direction": "BUY" if curr > 0 else "SELL",
                            "prev_pct": round(prev, 1),
                            "curr_pct": round(curr, 1),
                            "delta_pct": round(diff, 1),
                            "tag": tag,
                        }
                    )
                else:
                    closed_dec.append(
                        {
                            "ticker": col,
                            "direction": "BUY" if prev > 0 else "SELL",
                            "prev_pct": round(prev, 1),
                            "curr_pct": round(curr, 1),
                            "delta_pct": round(diff, 1),
                            "tag": "TRIM",
                        }
                    )

            opened_inc.sort(key=lambda z: abs(z["curr_pct"]), reverse=True)
            closed_dec.sort(key=lambda z: abs(z["delta_pct"]), reverse=True)
            active_m.sort(key=lambda z: abs(z["weight_pct"]), reverse=True)

            m_str = dt.strftime("%Y-%m")
            gross_sum = long_sum + short_sum
            net_sum = long_sum - short_sum
            timeline_months.append(m_str)
            timeline_long.append(round(long_sum, 1))
            timeline_short.append(round(-short_sum, 1))
            timeline_net.append(round(net_sum, 1))
            timeline_gross.append(round(gross_sum, 1))

            monthly_rows.append(
                {
                    "month": m_str,
                    "year": int(dt.year),
                    "date": dt.strftime("%Y-%m-%d"),
                    "long_pct": round(long_sum, 1),
                    "short_pct": round(short_sum, 1),
                    "gross_pct": round(gross_sum, 1),
                    "net_pct": round(net_sum, 1),
                    "turnover_pct": round(turn_sum, 1),
                    "opened_or_increased": opened_inc[:10],
                    "closed_or_reduced": closed_dec[:10],
                    "active_positions": active_m[:10],
                }
            )
            prev_w = row.copy()

    monthly_rows.reverse()

    return {
        "id": sid,
        "name_en": meta.get("name_en", sid),
        "name_th": meta.get("name_th", sid),
        "label_th": strat_spec["label_th"],
        "exit_rule_th": strat_spec["exit_rule_th"],
        "rebalance_freq_th": strat_spec["rebalance_freq_th"],
        "universe": cfd_cols,
        "latest_date": latest_date,
        "latest_positions": latest_positions,
        "last_active_date": last_active_date,
        "last_active_positions": last_active_positions,
        "monthly_ledger": monthly_rows,
        "timeline_chart": {
            "months": timeline_months,
            "long_pct": timeline_long,
            "short_pct": timeline_short,
            "net_pct": timeline_net,
            "gross_pct": timeline_gross,
        },
        "stats": {
            "passed": bool(bt.get("passed", False)),
            "grade": str(bt.get("grade") or "-"),
            "score": int(bt.get("score") or 0),
            "cagr_pct": round(float(full_m.get("cagr_pct") or 0.0), 2),
            "sharpe": round(float(full_m.get("sharpe") or 0.0), 2),
            "oos_sharpe": round(float(oos_m.get("sharpe") or 0.0), 2),
            "max_drawdown_pct": round(float(full_m.get("max_drawdown_pct") or 0.0), 2),
            "calmar": round(float(full_m.get("calmar") or 0.0), 2),
            "ann_vol_pct": round(float(full_m.get("ann_vol_pct") or 0.0), 2),
        },
    }


def build_exness_tracker_snapshot(
    prices: pd.DataFrame,
    saved_backtests: dict[str, Any],
    live_fx: float = DEFAULT_FX_THB_USD,
    fx_date: str = "",
) -> dict[str, Any]:
    """Build complete multi-strategy Exness L/S signal tracker & contract snapshot."""
    technicals = compute_symbol_technicals(prices)
    tracks: dict[str, dict[str, Any]] = {}
    for spec in EXNESS_PLANNER_STRATEGIES:
        sid = spec["id"]
        meta = STRATEGIES.get(sid)
        if not meta:
            continue
        tracks[sid] = _extract_strategy_exness_track(
            sid=sid,
            meta=meta,
            prices=prices,
            saved_bt=saved_backtests.get(sid),
            max_months=60,
        )

    as_of_dates = [t.get("as_of_date", "") for t in technicals.values() if t.get("as_of_date")]
    as_of_date = max(as_of_dates) if as_of_dates else (prices.index[-1].strftime("%Y-%m-%d") if len(prices) else "")

    return sanitize_json(
        {
            "as_of_date": as_of_date,
            "fx_usdthb": round(float(live_fx or DEFAULT_FX_THB_USD), 2),
            "fx_date": fx_date or as_of_date,
            "contract_specs": EXNESS_CONTRACT_SPECS,
            "symbol_technicals": technicals,
            "strategies": EXNESS_PLANNER_STRATEGIES,
            "tracks": tracks,
        }
    )


def calculate_exness_trade_plan(
    snapshot: dict[str, Any],
    req: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Compute exact Exness Lot Sizes, Entry/Pullback/SL/TP1/TP2/Trailing levels, Margin, and SL Risk% (pure stdlib)."""
    r = req or {}
    specs = snapshot.get("contract_specs") or {}
    technicals = snapshot.get("symbol_technicals") or {}
    tracks = snapshot.get("tracks") or {}

    strategy_id = str(r.get("strategy_id") or "ai_exness_uncorr_nexus_ls").strip()
    if strategy_id not in tracks:
        strategy_id = next(iter(tracks.keys()), "ai_exness_uncorr_nexus_ls")
    track = tracks.get(strategy_id) or {}

    basis_mode = str(r.get("basis_mode") or "live").strip().lower()
    if basis_mode not in ("live", "last_active"):
        basis_mode = "live"

    currency = str(r.get("currency") or "THB").strip().upper()
    if currency not in ("THB", "USD"):
        currency = "THB"

    default_fx = float(snapshot.get("fx_usdthb") or DEFAULT_FX_THB_USD)
    fx_rate = max(float(r.get("fx_rate") or default_fx), 1.0)
    raw_cap = max(float(r.get("capital", 100000.0 if currency == "THB" else 3000.0) or 0.0), 1.0)

    equity_usd = raw_cap / fx_rate if currency == "THB" else raw_cap
    equity_thb = raw_cap if currency == "THB" else raw_cap * fx_rate

    account_type = str(r.get("account_type") or "standard").strip().lower()
    if account_type not in ("standard", "cent"):
        account_type = "standard"
    lot_mult = 0.01 if account_type == "cent" else 1.0

    broker_lev = int(min(max(int(float(r.get("broker_leverage") or 200)), 10), 2000))

    sizing_mode = str(r.get("sizing_mode") or "portfolio_weight").strip().lower()
    if sizing_mode not in ("portfolio_weight", "risk_per_trade"):
        sizing_mode = "portfolio_weight"

    exposure_mult = min(max(float(r.get("exposure_mult") or 1.0), 0.1), 10.0)
    max_risk_pct = min(max(float(r.get("max_risk_pct") or 5.0), 0.5), 25.0)
    sl_atr_mult = min(max(float(r.get("sl_atr_mult") or 2.0), 1.0), 4.0)

    live_pos = track.get("latest_positions") or []
    active_fallback = track.get("last_active_positions") or []
    using_fallback = False
    if basis_mode == "live" and live_pos:
        chosen_pos = live_pos
        signal_date = track.get("latest_date") or snapshot.get("as_of_date") or ""
    elif active_fallback:
        chosen_pos = active_fallback
        signal_date = track.get("last_active_date") or track.get("latest_date") or ""
        using_fallback = len(live_pos) == 0
    else:
        chosen_pos = []
        signal_date = track.get("latest_date") or snapshot.get("as_of_date") or ""

    gross_w_pct = sum(abs(float(p.get("weight_pct") or 0.0)) for p in chosen_pos)
    orders: list[dict[str, Any]] = []
    skipped_below_min = 0

    for p in chosen_pos:
        sym = str(p.get("ticker") or "").upper()
        spec = specs.get(sym)
        tech = technicals.get(sym)
        if not spec or not tech:
            continue

        wt_pct = float(p.get("weight_pct") or 0.0)
        abs_wt = abs(wt_pct)
        direction = "BUY" if wt_pct > 0.0 else "SELL"
        dec = int(spec["decimals"])
        px = float(tech["close"])
        atr = max(float(tech["atr_20"]), spec["pip_size"])
        sma50 = float(tech.get("sma_50") or px)
        hi20 = float(tech.get("donchian_hi_20") or px + atr)
        lo20 = float(tech.get("donchian_lo_20") or px - atr)

        # Compute structural + ATR Stop-Loss, Pullback Entry, TP1 (1:2 R:R), TP2 (1:3.5 R:R), Trailing Exit
        sl_dist = sl_atr_mult * atr
        if direction == "BUY":
            if px > lo20 and (1.2 * atr) <= (px - lo20) <= (3.5 * atr):
                sl_dist = 0.5 * (sl_atr_mult * atr) + 0.5 * (px - lo20)
            sl_dist = min(max(sl_dist, 1.0 * atr), 4.5 * atr)
            entry_px = round(px, dec)
            pullback_px = round(max(lo20, px - 0.5 * atr), dec)
            sl_px = round(entry_px - sl_dist, dec)
            if sl_px >= entry_px:
                sl_px = round(entry_px - spec["pip_size"], dec)
            tp1_px = round(entry_px + 2.0 * sl_dist, dec)
            tp2_px = round(entry_px + 3.5 * sl_dist, dec)
            trailing_px = round(sma50 if sma50 < entry_px and sma50 > sl_px else lo20, dec)
            trailing_note = "ออกถ้าปิดต่ำกว่า SMA50 / หลุด Low 20D"
        else:
            if hi20 > px and (1.2 * atr) <= (hi20 - px) <= (3.5 * atr):
                sl_dist = 0.5 * (sl_atr_mult * atr) + 0.5 * (hi20 - px)
            sl_dist = min(max(sl_dist, 1.0 * atr), 4.5 * atr)
            entry_px = round(px, dec)
            pullback_px = round(min(hi20, px + 0.5 * atr), dec)
            sl_px = round(entry_px + sl_dist, dec)
            if sl_px <= entry_px:
                sl_px = round(entry_px + spec["pip_size"], dec)
            tp1_px = round(entry_px - 2.0 * sl_dist, dec)
            tp2_px = round(entry_px - 3.5 * sl_dist, dec)
            trailing_px = round(sma50 if sma50 > entry_px and sma50 < sl_px else hi20, dec)
            trailing_note = "ออกถ้าปิดเหนือ SMA50 / ทะลุ High 20D"

        contract_eff = float(spec["contract_size"]) * lot_mult
        if spec["quote_mode"] == "usd_base":
            notional_1lot = contract_eff
            usd_per_1pt = contract_eff / max(px, 1e-6)
        else:
            notional_1lot = contract_eff * px
            usd_per_1pt = contract_eff

        pip_value_1lot = usd_per_1pt * float(spec["pip_size"])
        effective_lev = min(broker_lev, int(spec["max_leverage"]))

        if sizing_mode == "risk_per_trade" and gross_w_pct > 0.0:
            leg_risk_usd = (equity_usd * (max_risk_pct / 100.0)) * (abs_wt / gross_w_pct)
            exact_lots = leg_risk_usd / max(sl_dist * usd_per_1pt, 1e-6)
        else:
            target_notional_usd = equity_usd * (abs_wt / 100.0) * exposure_mult
            exact_lots = target_notional_usd / max(notional_1lot, 1e-6)

        rec_lots = round(math.floor(exact_lots / 0.01 + 1e-9) * 0.01, 2)
        below_min = exact_lots > 0.0 and rec_lots < 0.01
        if below_min:
            skipped_below_min += 1

        actual_notional_usd = rec_lots * notional_1lot
        margin_usd = actual_notional_usd / effective_lev
        margin_thb = margin_usd * fx_rate
        sl_risk_usd = rec_lots * abs(entry_px - sl_px) * usd_per_1pt
        sl_risk_thb = sl_risk_usd * fx_rate
        sl_risk_pct = (sl_risk_usd / equity_usd) * 100.0
        tp1_usd = rec_lots * abs(tp1_px - entry_px) * usd_per_1pt
        tp2_usd = rec_lots * abs(tp2_px - entry_px) * usd_per_1pt
        pip_val_order = rec_lots * pip_value_1lot

        orders.append(
            {
                "ticker": sym,
                "name_th": spec["name_th"],
                "asset_class_th": spec["asset_class_th"],
                "direction": direction,
                "weight_pct": round(wt_pct, 1),
                "abs_weight_pct": round(abs_wt, 1),
                "decimals": dec,
                "current_px": entry_px,
                "entry_limit_px": pullback_px,
                "stop_loss_px": sl_px,
                "tp1_px": tp1_px,
                "tp2_px": tp2_px,
                "trailing_exit_px": trailing_px,
                "trailing_note_th": trailing_note,
                "atr_20": tech["atr_20"],
                "atr_pct": tech["atr_pct"],
                "rsi_14": tech["rsi_14"],
                "since_date": p.get("since_date") or signal_date,
                "signal_entry_px": p.get("signal_entry_px") or entry_px,
                "holding_days": int(p.get("holding_days") or 1),
                "unrealized_pnl_pct": float(p.get("unrealized_pnl_pct") or 0.0),
                "contract_size_eff": round(contract_eff, 4),
                "effective_leverage": effective_lev,
                "lev_capped": broker_lev > int(spec["max_leverage"]),
                "exact_lots": round(exact_lots, 4),
                "recommended_lots": rec_lots,
                "below_min_lot": below_min,
                "cent_equiv_lots": round(exact_lots * 100.0, 2) if account_type == "standard" else rec_lots,
                "min_lot_notional_usd": round(0.01 * notional_1lot, 2),
                "actual_notional_usd": round(actual_notional_usd, 2),
                "actual_notional_thb": round(actual_notional_usd * fx_rate, 0),
                "margin_usd": round(margin_usd, 2),
                "margin_thb": round(margin_thb, 0),
                "sl_risk_usd": round(sl_risk_usd, 2),
                "sl_risk_thb": round(sl_risk_thb, 0),
                "sl_risk_pct": round(sl_risk_pct, 2),
                "tp1_profit_usd": round(tp1_usd, 2),
                "tp2_profit_usd": round(tp2_usd, 2),
                "pip_value_usd": round(pip_val_order, 3),
                "usd_per_1pt": round(usd_per_1pt, 4),
            }
        )

    long_notional_usd = round(sum(o["actual_notional_usd"] for o in orders if o["direction"] == "BUY"), 2)
    short_notional_usd = round(sum(o["actual_notional_usd"] for o in orders if o["direction"] == "SELL"), 2)
    total_notional_usd = round(long_notional_usd + short_notional_usd, 2)
    total_margin_usd = round(sum(o["margin_usd"] for o in orders), 2)
    total_margin_thb = round(total_margin_usd * fx_rate, 0)
    free_margin_usd = round(max(0.0, equity_usd - total_margin_usd), 2)
    free_margin_thb = round(free_margin_usd * fx_rate, 0)
    margin_level_pct = round((equity_usd / total_margin_usd) * 100.0, 1) if total_margin_usd > 0.0 else None
    effective_port_lev = round(total_notional_usd / equity_usd, 2)
    total_sl_risk_usd = round(sum(o["sl_risk_usd"] for o in orders), 2)
    total_sl_risk_thb = round(total_sl_risk_usd * fx_rate, 0)
    total_sl_risk_pct = round((total_sl_risk_usd / equity_usd) * 100.0, 2)
    total_lots = round(sum(o["recommended_lots"] for o in orders), 2)
    active_orders_count = sum(1 for o in orders if o["recommended_lots"] >= 0.01)

    if len(orders) == 0:
        safety_level = "flat"
        safety_label_th = "พักเงินสด (Flat — ไม่มีสถานะเปิด)"
    elif total_sl_risk_pct <= 8.0 and effective_port_lev <= 2.5 and (margin_level_pct is None or margin_level_pct >= 500.0):
        safety_level = "safe"
        safety_label_th = "ปลอดภัย (Institutional Safe)"
    elif total_sl_risk_pct <= 18.0 and effective_port_lev <= 5.0 and (margin_level_pct is None or margin_level_pct >= 200.0):
        safety_level = "moderate"
        safety_label_th = "ความเสี่ยงปานกลาง (Moderate)"
    else:
        safety_level = "high_risk"
        safety_label_th = "ความเสี่ยงสูง (Over-Leveraged — แนะนำลดตัวคูณ/ความเสี่ยง)"

    if account_type == "standard" and equity_usd < 1000.0 and skipped_below_min > 0:
        suggest_cent = True
        notice_th = (
            f"บัญชี Standard ใช้ขั้นต่ำ 0.01 Lot (~$1,000+ ต่อขา FX) จึงมี {skipped_below_min} สินทรัพย์ที่ Lot คำนวณได้ต่ำกว่า 0.01 "
            "— แนะนำกดสลับเป็นบัญชี Standard Cent (1 Lot = 1/100) เพื่อเปิดตามสัดส่วนได้ครบทุกขา!"
        )
    elif skipped_below_min > 0:
        suggest_cent = account_type == "standard"
        notice_th = (
            f"มี {skipped_below_min} สินทรัพย์ที่ขนาด Lot คำนวณได้เล็กกว่า 0.01 Lot "
            "(สามารถเพิ่มเงินทุน, เพิ่ม Exposure, หรือใช้บัญชี Standard Cent เพื่อเปิดครบทุกตัว)"
        )
    elif using_fallback:
        suggest_cent = False
        notice_th = f"สัญญาณล่าสุด ({track.get('latest_date')}) ระบบสั่งพักพอร์ต (Flat 0%) — ด้านล่างแสดงชุดสัญญาณ Active ล่าสุด ณ {signal_date} เพื่อดูตัวอย่าง Lot"
    else:
        suggest_cent = False
        notice_th = (
            f"พร้อมส่งคำสั่งบน Exness ({'Standard / Raw / Pro' if account_type == 'standard' else 'Standard Cent'}) "
            f"• Effective Leverage จริงของพอร์ต {effective_port_lev:.2f}x (ใช้ Margin แค่ {((total_margin_usd / equity_usd) * 100.0):.1f}% ของพอร์ต)"
        )

    stop_out_pct = min(max(float(r.get("stop_out_pct") if r.get("stop_out_pct") is not None else 0.0), 0.0), 100.0)
    margin_call_pct = min(max(float(r.get("margin_call_pct") if r.get("margin_call_pct") is not None else 60.0), 10.0), 200.0)
    margin_stress = simulate_combined_margin_stress(
        orders=orders,
        equity_usd=equity_usd,
        total_margin_usd=total_margin_usd,
        fx_rate=fx_rate,
        specs=specs,
        stop_out_pct=stop_out_pct,
        margin_call_pct=margin_call_pct,
    )

    contract_specs_list = [
        {"ticker": k, **v} for k, v in specs.items() if k in EXNESS_CONTRACT_SPECS
    ]

    return {
        "strategy_id": strategy_id,
        "strategy_label_th": track.get("label_th", strategy_id),
        "strategy_name_en": track.get("name_en", strategy_id),
        "exit_rule_th": track.get("exit_rule_th", ""),
        "rebalance_freq_th": track.get("rebalance_freq_th", ""),
        "stats": track.get("stats") or {},
        "as_of_date": snapshot.get("as_of_date") or signal_date,
        "signal_date": signal_date,
        "using_fallback_active": using_fallback,
        "currency": currency,
        "fx_rate": round(fx_rate, 2),
        "capital": round(raw_cap, 2),
        "equity_usd": round(equity_usd, 2),
        "equity_thb": round(equity_thb, 0),
        "account_type": account_type,
        "broker_leverage": broker_lev,
        "sizing_mode": sizing_mode,
        "exposure_mult": round(exposure_mult, 2),
        "max_risk_pct": round(max_risk_pct, 2),
        "sl_atr_mult": round(sl_atr_mult, 2),
        "basis_mode": basis_mode,
        "stop_out_pct": round(stop_out_pct, 1),
        "margin_call_pct": round(margin_call_pct, 1),
        "summary": {
            "active_orders_count": active_orders_count,
            "signal_legs_count": len(orders),
            "skipped_below_min": skipped_below_min,
            "total_lots": total_lots,
            "long_notional_usd": long_notional_usd,
            "short_notional_usd": short_notional_usd,
            "total_notional_usd": total_notional_usd,
            "effective_portfolio_leverage": effective_port_lev,
            "total_margin_usd": total_margin_usd,
            "total_margin_thb": total_margin_thb,
            "free_margin_usd": free_margin_usd,
            "free_margin_thb": free_margin_thb,
            "margin_level_pct": margin_level_pct,
            "total_sl_risk_usd": total_sl_risk_usd,
            "total_sl_risk_thb": total_sl_risk_thb,
            "total_sl_risk_pct": total_sl_risk_pct,
            "safety_level": safety_level,
            "safety_label_th": safety_label_th,
            "suggest_cent_account": suggest_cent,
            "notice_th": notice_th,
        },
        "margin_stress": margin_stress,
        "orders": orders,
        "monthly_ledger": track.get("monthly_ledger") or [],
        "timeline_chart": track.get("timeline_chart") or {},
        "contract_specs_list": contract_specs_list,
    }


def simulate_combined_margin_stress(
    orders: list[dict[str, Any]],
    equity_usd: float,
    total_margin_usd: float,
    fx_rate: float = DEFAULT_FX_THB_USD,
    specs: dict[str, Any] | None = None,
    stop_out_pct: float = 0.0,
    margin_call_pct: float = 60.0,
) -> dict[str, Any]:
    """Simulate simultaneous Stop-Loss, 3-ATR/5-ATR spikes (Corr=+1), and HMR Vol x2 margin shocks."""
    eq0 = max(float(equity_usd or 0.0), 1.0)
    m0 = max(float(total_margin_usd or 0.0), 0.0)
    fx = max(float(fx_rate or DEFAULT_FX_THB_USD), 1.0)
    so_lvl = max(0.0, float(stop_out_pct or 0.0))
    mc_lvl = max(so_lvl, float(margin_call_pct or 60.0))

    if not orders or m0 <= 0.0:
        return {
            "stop_out_pct": round(so_lvl, 1),
            "margin_call_pct": round(mc_lvl, 1),
            "base_margin_level_pct": None,
            "max_safe_exposure_mult": 10.0,
            "worst_status": "SAFE",
            "scenarios": [],
        }

    # Estimate USD loss per 1.0 ATR adverse move across every active order simultaneously
    atr1_loss = 0.0
    all_sl_loss = 0.0
    for o in orders:
        lots = float(o.get("recommended_lots") or 0.0)
        if lots <= 0.0:
            continue
        atr = float(o.get("atr_20") or 0.0)
        px = max(float(o.get("current_px") or 1.0), 1e-6)
        all_sl_loss += float(o.get("sl_risk_usd") or 0.0)
        if o.get("usd_per_1pt"):
            u_pt = float(o["usd_per_1pt"])
        else:
            c_eff = float(o.get("contract_size_eff") or 1.0)
            spec = (specs or {}).get(str(o.get("ticker") or "").upper()) or {}
            u_pt = (c_eff / px) if spec.get("quote_mode") == "usd_base" else c_eff
        atr1_loss += lots * atr * u_pt

    raw_scenarios = [
        ("all_sl", "ทุกขาโดน SL พร้อมกัน", "All Legs Hit Stop-Loss", all_sl_loss, 1.0),
        ("swing_15", "แกว่งสวน 1.5 ATR (Corr +1)", "Broad 1.5-ATR Adverse Swing", 1.5 * atr1_loss, 1.0),
        ("spike_3atr", "Spike 3 ATR พร้อมกัน (Corr +1)", "3-ATR Liquidity Shock", 3.0 * atr1_loss, 1.0),
        ("hmr_vol2x", "ข่าวแรง HMR Margin ×2 + สวน 2 ATR", "News Vol ×2 Margin Call", 2.0 * atr1_loss, 2.0),
        ("flash_5atr", "Black Swan 5 ATR Flash Crash", "5-ATR Liquidation Crash", 5.0 * atr1_loss, 1.0),
    ]

    scenarios: list[dict[str, Any]] = []
    worst_rank = 0
    rank_map = {"SAFE": 0, "WARNING": 1, "MARGIN_CALL": 2, "STOP_OUT": 3}
    for sid, lbl_th, lbl_en, loss_usd, m_mult in raw_scenarios:
        loss_u = max(0.0, float(loss_usd))
        rem_eq = eq0 - loss_u
        eff_m = m0 * m_mult
        ml = (max(0.0, rem_eq) / eff_m) * 100.0 if eff_m > 0.0 else 9999.0
        stop_out_hit = bool(rem_eq <= eff_m * (so_lvl / 100.0) or rem_eq <= 0.0)
        mc_hit = bool(ml <= mc_lvl or stop_out_hit)
        if stop_out_hit:
            status = "STOP_OUT"
        elif mc_hit:
            status = "MARGIN_CALL"
        elif ml <= 200.0 or (loss_u / eq0) >= 0.35:
            status = "WARNING"
        else:
            status = "SAFE"
        worst_rank = max(worst_rank, rank_map[status])
        buf_usd = max(0.0, rem_eq - eff_m * (so_lvl / 100.0))
        scenarios.append(
            {
                "id": sid,
                "label_th": lbl_th,
                "label_en": lbl_en,
                "margin_mult": m_mult,
                "shock_loss_usd": round(loss_u, 2),
                "shock_loss_thb": round(loss_u * fx, 0),
                "loss_pct_equity": round((loss_u / eq0) * 100.0, 1),
                "remaining_equity_usd": round(max(0.0, rem_eq), 2),
                "effective_margin_usd": round(eff_m, 2),
                "margin_level_pct": round(min(ml, 99999.0), 1),
                "margin_call_triggered": mc_hit,
                "stop_out_triggered": stop_out_hit,
                "buffer_to_stop_out_usd": round(buf_usd, 2),
                "status": status,
            }
        )

    # Max safe multiplier before 5-ATR crash hits stop-out level
    denom_5 = (5.0 * atr1_loss) + m0 * (so_lvl / 100.0)
    max_safe_mult = round(min(10.0, eq0 / denom_5), 2) if denom_5 > 1e-6 else 10.0
    inv_rank = {v: k for k, v in rank_map.items()}
    return {
        "stop_out_pct": round(so_lvl, 1),
        "margin_call_pct": round(mc_lvl, 1),
        "base_margin_level_pct": round((eq0 / m0) * 100.0, 1),
        "atr1_total_usd": round(atr1_loss, 2),
        "max_safe_exposure_mult": max_safe_mult,
        "worst_status": inv_rank[worst_rank],
        "scenarios": scenarios,
    }


def calculate_multi_engine_exness_stress(
    snapshot: dict[str, Any],
    req: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Compute combined Exness margin & stop-out stress across multiple selected engines."""
    r = req or {}
    tracks = snapshot.get("tracks") or {}
    specs = snapshot.get("contract_specs") or {}
    raw_ids = r.get("strategy_ids") or ["ai_exness_uncorr_nexus_ls", "ai_exness_apex_macro_ls", "ai_exness_gold_barbell_ls"]
    clean_ids = [str(s).strip() for s in raw_ids if str(s).strip() in tracks]
    if not clean_ids:
        clean_ids = [next(iter(tracks.keys()), "ai_exness_uncorr_nexus_ls")]

    currency = str(r.get("currency") or "THB").strip().upper()
    default_fx = float(snapshot.get("fx_usdthb") or DEFAULT_FX_THB_USD)
    fx_rate = max(float(r.get("fx_rate") or default_fx), 1.0)
    raw_cap = max(float(r.get("capital", 100000.0 if currency == "THB" else 3000.0) or 0.0), 1.0)
    total_eq_usd = raw_cap / fx_rate if currency == "THB" else raw_cap
    per_engine_cap = raw_cap / float(len(clean_ids))

    combined_orders: list[dict[str, Any]] = []
    engine_summaries: list[dict[str, Any]] = []
    total_margin = 0.0
    total_sl = 0.0
    total_notional = 0.0
    for sid in clean_ids:
        plan = calculate_exness_trade_plan(
            snapshot,
            {
                **r,
                "strategy_id": sid,
                "capital": per_engine_cap,
            },
        )
        sm = plan.get("summary") or {}
        total_margin += float(sm.get("total_margin_usd") or 0.0)
        total_sl += float(sm.get("total_sl_risk_usd") or 0.0)
        total_notional += float(sm.get("total_notional_usd") or 0.0)
        for o in plan.get("orders") or []:
            if float(o.get("recommended_lots") or 0.0) > 0.0:
                combined_orders.append({**o, "engine_id": sid})
        engine_summaries.append(
            {
                "strategy_id": sid,
                "name_en": plan.get("strategy_name_en", sid),
                "allocated_usd": round(total_eq_usd / len(clean_ids), 2),
                "active_legs": sm.get("active_orders_count", 0),
                "margin_usd": round(float(sm.get("total_margin_usd") or 0.0), 2),
                "sl_risk_usd": round(float(sm.get("total_sl_risk_usd") or 0.0), 2),
            }
        )

    stop_out_pct = min(max(float(r.get("stop_out_pct") if r.get("stop_out_pct") is not None else 0.0), 0.0), 100.0)
    margin_call_pct = min(max(float(r.get("margin_call_pct") if r.get("margin_call_pct") is not None else 60.0), 10.0), 200.0)
    stress = simulate_combined_margin_stress(
        orders=combined_orders,
        equity_usd=total_eq_usd,
        total_margin_usd=total_margin,
        fx_rate=fx_rate,
        specs=specs,
        stop_out_pct=stop_out_pct,
        margin_call_pct=margin_call_pct,
    )
    return {
        "strategy_ids": clean_ids,
        "engine_count": len(clean_ids),
        "equity_usd": round(total_eq_usd, 2),
        "equity_thb": round(total_eq_usd * fx_rate, 0),
        "total_notional_usd": round(total_notional, 2),
        "effective_leverage": round(total_notional / max(total_eq_usd, 1.0), 2),
        "total_margin_usd": round(total_margin, 2),
        "total_sl_risk_usd": round(total_sl, 2),
        "total_sl_risk_pct": round((total_sl / max(total_eq_usd, 1.0)) * 100.0, 2),
        "active_orders_count": len(combined_orders),
        "engines": engine_summaries,
        "margin_stress": stress,
    }
