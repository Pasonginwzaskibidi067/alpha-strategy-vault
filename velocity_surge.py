"""Apex Velocity Surge (Daily Rocket Rotator): High-Velocity Stock & ETF Breakout Screener
& Daily Rotation Compounding Engine (Strictly Causal T+1, 10 bps/side, real SHY financing).
"""

from __future__ import annotations

import math
from typing import Any, Optional

import numpy as np
import pandas as pd

from config import (
    BENCHMARK_TICKER,
    CORE_UNIVERSE,
    DEFAULT_COST_BPS,
    DEFAULT_CRITERIA,
    DEFAULT_EVAL_START,
    DEFAULT_OOS_START,
    ETF_PROXY_TICKERS,
    GICS_11_SECTORS,
    RISK_FREE_TICKER,
    STOCK_11SECTOR_UNIVERSE,
    STOCK_TO_SECTOR_MAP,
)
from external_feeds import compute_factor_attribution
from metrics import compute_period_metrics, evaluate_criteria, sanitize_json
from rebalance_tracker import build_monthly_rebalance_ledger, classify_asset_bucket, summarize_protection_events

VELOCITY_ETF_POOL: list[str] = list(
    dict.fromkeys(
        [t for t in CORE_UNIVERSE if t not in ("SHY", "BIL", "KO", "PEP")]
        + [t for t in ETF_PROXY_TICKERS if t not in ("FXE", "FXB", "FXA")]
    )
)
VELOCITY_PURE_UNIVERSE: list[str] = list(
    dict.fromkeys(list(STOCK_11SECTOR_UNIVERSE) + VELOCITY_ETF_POOL + [RISK_FREE_TICKER])
)
VELOCITY_ALL_UNIVERSE: list[str] = list(dict.fromkeys(VELOCITY_PURE_UNIVERSE + ["BTCUSD"]))

_STOCK_SET = set(STOCK_11SECTOR_UNIVERSE)
_HEDGE_SET = {"GLD", "SLV", "TLT", "IEF", "UUP", "USO", "DBC", "TIP"}
_SECTOR_TH_MAP: dict[str, str] = {s["id"]: s["name_th"] for s in GICS_11_SECTORS}

VELOCITY_PURE_1X_DEFAULT_PARAMS: dict[str, Any] = {
    "include_btc": False,
    "top_k": 5,
    "swap_margin": 1.60,
    "rank_buf": 24,
    "trail_stop": -0.14,
    "min_hold": 7,
    "max_per_sec": 2,
    "max_gross": 1.00,
    "target_vol": 0.30,
    "asset_cap": 0.30,
    "dd_brake_1": -0.12,
    "dd_brake_2": -0.18,
    "dd_brake_3": -0.25,
    "inertia": 0.14,
}

VELOCITY_BTC_1X_DEFAULT_PARAMS: dict[str, Any] = {
    **VELOCITY_PURE_1X_DEFAULT_PARAMS,
    "include_btc": True,
}

VELOCITY_SAFEPASS_15X_DEFAULT_PARAMS: dict[str, Any] = {
    "include_btc": True,
    "top_k": 5,
    "swap_margin": 1.55,
    "rank_buf": 22,
    "trail_stop": -0.14,
    "min_hold": 7,
    "max_per_sec": 2,
    "max_gross": 1.50,
    "target_vol": 0.34,
    "asset_cap": 0.38,
    "dd_brake_1": -0.11,
    "dd_brake_2": -0.17,
    "dd_brake_3": -0.22,
    "inertia": 0.14,
}

VELOCITY_HYPER_2X_DEFAULT_PARAMS: dict[str, Any] = {
    "include_btc": True,
    "top_k": 5,
    "swap_margin": 1.55,
    "rank_buf": 22,
    "trail_stop": -0.14,
    "min_hold": 7,
    "max_per_sec": 2,
    "max_gross": 2.00,
    "target_vol": 0.44,
    "asset_cap": 0.48,
    "dd_brake_1": -0.15,
    "dd_brake_2": -0.23,
    "dd_brake_3": -0.30,
    "inertia": 0.14,
}

VELOCITY_PRESETS: list[tuple[str, str, str, dict[str, Any]]] = [
    ("surge_pure_1x", "1.0x Pure Stock & ETF (Daily)", "เงินสด 100% หุ้น+ETF ล้วน ไม่กู้ Margin", VELOCITY_PURE_1X_DEFAULT_PARAMS),
    ("surge_btc_1x", "1.0x Stock/ETF + BTC (Daily)", "เงินสด 100% เสริมจรวด BTC/IBIT", VELOCITY_BTC_1X_DEFAULT_PARAMS),
    ("surge_safepass_15x", "1.5x Safe-Pass Rocket", "เร่งโตสมดุล 1.5x + DD Brake แน่น", VELOCITY_SAFEPASS_15X_DEFAULT_PARAMS),
    ("surge_hyper_20x", "2.0x Hyper Velocity Rocket", "ทบต้นสูงสุดแบบสับเปลี่ยนรายวัน (Max CAGR)", VELOCITY_HYPER_2X_DEFAULT_PARAMS),
]


def _asset_label_th(ticker: str) -> tuple[str, str]:
    sym = str(ticker).upper()
    if sym in _STOCK_SET:
        sec_id = STOCK_TO_SECTOR_MAP.get(sym, "")
        return "Stock", _SECTOR_TH_MAP.get(sec_id, "หุ้นสหรัฐฯ")
    if sym == "BTCUSD":
        return "Crypto", "Bitcoin Spot / IBIT"
    if sym in ("GLD", "SLV", "CPER", "COPX", "USO", "UNG", "DBC"):
        return "ETF", "โภคภัณฑ์ & โลหะมีค่า"
    if sym in ("TLT", "IEF", "TIP", "LQD", "HYG", "AGG", "UUP"):
        return "ETF", "พันธบัตร / ดอลลาร์"
    if sym in ("IBIT", "MSTR"):
        return "ETF" if sym == "IBIT" else "Stock", "กลุ่ม Crypto Proxy"
    return "ETF", "ดัชนี & Sector ETF"


def run_velocity_surge_engine(
    prices: pd.DataFrame,
    params: Optional[dict[str, Any]] = None,
    collect_diagnostics: bool = False,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Run strictly causal daily high-velocity breakout screener & rotation engine."""
    cfg = dict(VELOCITY_HYPER_2X_DEFAULT_PARAMS)
    if params:
        cfg.update(params)

    include_btc = bool(cfg.get("include_btc", True))
    top_k = max(3, min(12, int(cfg.get("top_k", 5))))
    swap_margin = max(1.05, min(3.0, float(cfg.get("swap_margin", 1.55))))
    rank_buf = max(top_k + 4, min(60, int(cfg.get("rank_buf", 22))))
    trail_stop = float(cfg.get("trail_stop", -0.14))
    if trail_stop > 0.0:
        trail_stop = -abs(trail_stop)
    if trail_stop < -1.0:
        trail_stop = trail_stop / 100.0
    trail_stop = max(-0.40, min(-0.05, trail_stop))
    min_hold = max(1, min(30, int(cfg.get("min_hold", 7))))
    max_per_sec = max(1, min(5, int(cfg.get("max_per_sec", 2))))
    max_gross = max(0.50, min(2.50, float(cfg.get("max_gross", 2.00))))
    target_vol = max(0.10, min(0.60, float(cfg.get("target_vol", 0.44))))
    asset_cap = max(0.15, min(0.60, float(cfg.get("asset_cap", 0.48))))
    dd1 = float(cfg.get("dd_brake_1", -0.15))
    dd2 = float(cfg.get("dd_brake_2", -0.23))
    dd3 = float(cfg.get("dd_brake_3", -0.30))
    inertia = max(0.0, min(0.40, float(cfg.get("inertia", 0.14))))

    univ_raw = VELOCITY_ALL_UNIVERSE if include_btc else VELOCITY_PURE_UNIVERSE
    risky = [c for c in univ_raw if c in prices.columns and c != RISK_FREE_TICKER]
    rf_col = RISK_FREE_TICKER if RISK_FREE_TICKER in prices.columns else (risky[0] if risky else "SPY")
    cols = list(dict.fromkeys(risky + [rf_col]))
    n_days = len(prices.index)
    n_a = len(risky)
    if n_days == 0 or n_a == 0:
        return pd.DataFrame(index=prices.index, columns=cols), {}

    p_raw = prices[risky].apply(pd.to_numeric, errors="coerce").where(lambda x: x > 0.0)
    obs = p_raw.notna().cumsum().to_numpy(dtype=int)
    p_ff = p_raw.ffill()
    P = p_ff.to_numpy(dtype=float)
    R = p_ff.pct_change(fill_method=None).fillna(0.0).to_numpy(dtype=float)

    def _roll_ret(k: int) -> np.ndarray:
        arr = np.full_like(P, np.nan)
        if n_days > k:
            arr[k:] = P[k:] / np.where(P[:-k] > 0, P[:-k], np.nan) - 1.0
        return arr

    r5 = _roll_ret(5)
    r10 = _roll_ret(10)
    r21 = _roll_ret(21)
    r63 = _roll_ret(63)
    r126 = _roll_ret(126)

    sma20 = p_ff.rolling(20).mean().to_numpy(dtype=float)
    sma50 = p_ff.rolling(50).mean().to_numpy(dtype=float)
    sma100 = p_ff.rolling(100).mean().to_numpy(dtype=float)
    hi50 = p_ff.rolling(50).max().to_numpy(dtype=float)
    hi252 = p_ff.rolling(252, min_periods=60).max().to_numpy(dtype=float)

    vol20 = (p_ff.pct_change(fill_method=None).rolling(20).std() * math.sqrt(252.0)).to_numpy(dtype=float)
    vol60 = (p_ff.pct_change(fill_method=None).rolling(60).std() * math.sqrt(252.0)).to_numpy(dtype=float)
    v_eff = np.maximum(np.maximum(np.nan_to_num(vol20, nan=0.35), np.nan_to_num(vol60, nan=0.35) * 0.75), 0.14)
    er20 = np.abs(r21) / np.maximum(pd.DataFrame(np.abs(R)).rolling(21).sum().to_numpy(dtype=float), 1e-6)
    prox50 = P / np.where(hi50 > 0, hi50, np.nan)
    prox252 = P / np.where(hi252 > 0, hi252, np.nan)
    min_r63 = pd.DataFrame(R).rolling(63).min().to_numpy(dtype=float)

    # Composite Velocity + Acceleration + Breakout Quality Score (strictly causal)
    accel = np.clip(r21 - (r63 / 3.0), -0.15, 0.45)
    raw_sc = (0.15 * r10 + 0.30 * r21 + 0.25 * r63 + 0.30 * r126 + 0.35 * accel) / np.power(v_eff, 0.55)
    raw_sc = raw_sc * (0.55 + 0.45 * np.clip(prox252, 0.5, 1.0)) * (0.75 + 0.25 * np.clip(er20, 0.0, 1.0))

    # Strict breakout entry gate vs broad valid rank hysteresis
    entry_elig = (
        (obs >= 150)
        & np.isfinite(raw_sc)
        & (raw_sc > 0.0)
        & np.isfinite(sma20)
        & np.isfinite(sma50)
        & np.isfinite(sma100)
        & (P > sma20)
        & (P > sma50)
        & (P > sma100)
        & (r21 > 0.0)
        & (r63 > 0.0)
        & (r126 > 0.0)
        & (prox50 >= 0.90)
        & (min_r63 > -0.28)
    )
    valid_rank = (obs >= 150) & np.isfinite(raw_sc) & (raw_sc > 0.0)

    sec_of = [STOCK_TO_SECTOR_MAP.get(c, "etf_macro") for c in risky]
    is_hedge = [c in _HEDGE_SET for c in risky]

    spy_col = BENCHMARK_TICKER if BENCHMARK_TICKER in prices.columns else cols[0]
    spy_p = pd.to_numeric(prices[spy_col], errors="coerce").ffill().to_numpy(dtype=float)
    spy_s50 = pd.Series(spy_p).rolling(50).mean().to_numpy(dtype=float)
    spy_s200 = pd.Series(spy_p).rolling(200).mean().to_numpy(dtype=float)
    rf_r = pd.to_numeric(prices[rf_col], errors="coerce").pct_change(fill_method=None).fillna(0.0).to_numpy(dtype=float)

    idx = prices.index
    eval_ts_dt = pd.Timestamp(DEFAULT_EVAL_START)
    w_risky = np.zeros((n_days, n_a), dtype=float)
    held: dict[int, tuple[int, float, float]] = {}  # a_idx -> (entry_i, entry_px, peak_px)
    nav = np.ones(n_days, dtype=float)
    prev_w = np.zeros(n_a, dtype=float)
    prev_shy = 1.0
    prev_dd_m = 1.0

    daily_swaps: list[dict[str, Any]] = []
    protection_events: list[dict[str, Any]] = []
    hold_durations: list[int] = []
    total_swaps = 0
    brake_days = 0
    last_order = np.array([], dtype=int)
    last_entry_ord = np.array([], dtype=int)

    for i in range(n_days):
        if i > 0:
            dr = float(np.dot(prev_w, R[i])) + prev_shy * rf_r[i]
            nav[i] = max(nav[i - 1] * (1.0 + dr), 1e-6)
        if i < 252:
            continue

        sc_row = raw_sc[i]
        vr_idx = np.where(valid_rank[i])[0]
        if len(vr_idx) > 0:
            all_ord = vr_idx[np.argsort(sc_row[vr_idx])[::-1]]
            all_rank = {int(a): rk for rk, a in enumerate(all_ord)}
        else:
            all_ord = np.array([], dtype=int)
            all_rank = {}

        el_idx = np.where(entry_elig[i])[0]
        entry_ord = el_idx[np.argsort(sc_row[el_idx])[::-1]] if len(el_idx) > 0 else np.array([], dtype=int)
        if i == n_days - 1:
            last_order = all_ord
            last_entry_ord = entry_ord

        spy_bull = bool(np.isfinite(spy_s200[i]) and spy_p[i] > spy_s200[i])
        spy_fast = bool(np.isfinite(spy_s50[i]) and spy_p[i] > spy_s50[i])
        d_str = idx[i].strftime("%Y-%m-%d")
        rec_diag = collect_diagnostics and (idx[i] >= eval_ts_dt)
        changed = False

        # 1. Daily Exit Checks (trailing stop, SMA50 break, negative 63d trend, rank fade)
        for a, (ent_i, ent_px, pk) in list(held.items()):
            cur_p = P[i, a]
            if not np.isfinite(cur_p) or cur_p <= 0.0:
                held.pop(a, None)
                changed = True
                total_swaps += 1
                continue
            new_pk = max(pk, cur_p)
            held[a] = (ent_i, ent_px, new_pk)
            dd_a = cur_p / new_pk - 1.0
            rk = all_rank.get(a, 999)
            hit_trail = dd_a <= trail_stop
            hit_sma50 = bool(np.isfinite(sma50[i, a]) and cur_p < sma50[i, a])
            hit_r63 = bool(np.isfinite(r63[i, a]) and r63[i, a] < 0.0)
            weak_rank = ((i - ent_i) >= min_hold) and (rk >= rank_buf)
            if hit_trail or hit_sma50 or hit_r63 or weak_rank:
                held.pop(a, None)
                changed = True
                total_swaps += 1
                hd = int(i - ent_i)
                hold_durations.append(hd)
                if rec_diag:
                    act_tag = "TRAILING_STOP" if hit_trail else ("SMA50_BREAK" if (hit_sma50 or hit_r63) else "RANK_FADE")
                    rsn = (
                        f"Trailing Stop ({dd_a * 100.0:.1f}% จากจุดสูงสุด)"
                        if hit_trail
                        else (f"หลุด SMA50 / โมเมนตัม 63D ติดลบ" if (hit_sma50 or hit_r63) else f"อันดับตกลงมาที่ #{rk + 1} (≥ {rank_buf})")
                    )
                    daily_swaps.append(
                        {
                            "date": d_str,
                            "action": act_tag,
                            "ticker": risky[a],
                            "replaced_ticker": "",
                            "reason_th": rsn,
                            "price": round(float(cur_p), 2),
                            "hold_days": hd,
                            "trade_pnl_pct": round(((cur_p / max(ent_px, 1e-8)) - 1.0) * 100.0, 1),
                        }
                    )

        # 2. Daily Super-Rocket Takeover Swap
        if len(held) >= top_k and len(entry_ord) > 0:
            weakest = min(held.keys(), key=lambda a: float(sc_row[a]) if np.isfinite(sc_row[a]) else -1.0)
            ent_w, ent_w_px, _ = held[weakest]
            if (i - ent_w) >= min_hold:
                w_sc = float(sc_row[weakest]) if np.isfinite(sc_row[weakest]) else 0.0
                for cand in entry_ord[:top_k]:
                    ci = int(cand)
                    if ci in held:
                        continue
                    sec_c = sec_of[ci]
                    if sum(1 for a in held if a != weakest and sec_of[a] == sec_c) >= max_per_sec:
                        continue
                    c_sc = float(sc_row[ci])
                    if w_sc <= 0.0 or c_sc >= w_sc * swap_margin:
                        old_sym = risky[weakest]
                        old_p = P[i, weakest]
                        hd = int(i - ent_w)
                        hold_durations.append(hd)
                        held.pop(weakest, None)
                        held[ci] = (i, P[i, ci], P[i, ci])
                        changed = True
                        total_swaps += 1
                        if rec_diag:
                            ratio = (c_sc / w_sc) if w_sc > 0 else 9.9
                            daily_swaps.append(
                                {
                                    "date": d_str,
                                    "action": "ROCKET_TAKEOVER",
                                    "ticker": risky[ci],
                                    "replaced_ticker": old_sym,
                                    "reason_th": f"คะแนนพุ่งแรงกว่าตัวอ่อนสุด {ratio:.2f}x (≥ {swap_margin:.2f}x)",
                                    "price": round(float(P[i, ci]), 2),
                                    "hold_days": hd,
                                    "trade_pnl_pct": round(((old_p / max(ent_w_px, 1e-8)) - 1.0) * 100.0, 1),
                                }
                            )
                        break

        # 3. Regime Slot Cap & Daily Entries
        eff_k = top_k if spy_bull else max(2, int(round(top_k * 0.6)))
        if len(held) > eff_k:
            for a in sorted(held.keys(), key=lambda x: all_rank.get(x, 999))[eff_k:]:
                ent_i_t, ent_px_t, _ = held.pop(a)
                changed = True
                total_swaps += 1
                hd = int(i - ent_i_t)
                hold_durations.append(hd)
                if rec_diag:
                    daily_swaps.append(
                        {
                            "date": d_str,
                            "action": "REGIME_TRIM",
                            "ticker": risky[a],
                            "replaced_ticker": "",
                            "reason_th": "ตลาดหลุด SMA200 → ลดจำนวนถือครอง",
                            "price": round(float(P[i, a]), 2),
                            "hold_days": hd,
                            "trade_pnl_pct": round(((P[i, a] / max(ent_px_t, 1e-8)) - 1.0) * 100.0, 1),
                        }
                    )

        for cand in entry_ord:
            if len(held) >= eff_k:
                break
            ci = int(cand)
            if ci in held:
                continue
            if (not spy_bull) and (not is_hedge[ci]) and (not (np.isfinite(prox252[i, ci]) and prox252[i, ci] >= 0.96)):
                continue
            sec_c = sec_of[ci]
            if sum(1 for a in held if sec_of[a] == sec_c) >= max_per_sec:
                continue
            held[ci] = (i, P[i, ci], P[i, ci])
            changed = True
            total_swaps += 1
            if rec_diag:
                rk_c = all_rank.get(ci, 0) + 1
                daily_swaps.append(
                    {
                        "date": d_str,
                        "action": "NEW_BREAKOUT",
                        "ticker": risky[ci],
                        "replaced_ticker": "",
                        "reason_th": f"Breakout อันดับ #{rk_c} • 21D {r21[i, ci] * 100.0:+.1f}% • ใกล้ High50 {prox50[i, ci] * 100.0:.0f}%",
                        "price": round(float(P[i, ci]), 2),
                        "hold_days": 0,
                        "trade_pnl_pct": None,
                    }
                )

        # 4. Target Weights + 3-Tier DD Brake + Inertia
        target = np.zeros(n_a, dtype=float)
        dd_m = 1.0
        live_dd = 0.0
        if held:
            a_list = list(held.keys())
            vs = np.array([max(v_eff[i, a], 0.14) for a in a_list], dtype=float)
            scs = np.array([max(float(sc_row[a]) if np.isfinite(sc_row[a]) else 0.1, 0.05) for a in a_list], dtype=float)
            ws = np.power(scs, 0.35) / np.power(vs, 0.85)
            ws /= ws.sum()

            pk504 = float(nav[max(0, i - 503) : i + 1].max())
            live_dd = nav[i] / max(pk504, 1e-8) - 1.0
            if live_dd <= dd3:
                dd_m = 0.25
            elif live_dd <= dd2:
                dd_m = 0.50
            elif live_dd <= dd1:
                dd_m = 0.75
            else:
                dd_m = 1.0
            if dd_m < 1.0:
                brake_days += 1
            if not spy_bull:
                dd_m = min(dd_m, 0.65)
            elif not spy_fast:
                dd_m = min(dd_m, 0.85)

            p_r20 = R[max(0, i - 19) : i + 1, a_list] @ ws
            p_r60 = R[max(0, i - 59) : i + 1, a_list] @ ws
            pvol = max(float(p_r20.std() * math.sqrt(252.0)), float(p_r60.std() * math.sqrt(252.0)), 0.08)
            gross = min(max_gross * dd_m, (target_vol * dd_m) / pvol)
            w_vec = np.minimum(ws * gross, asset_cap)
            target[a_list] = w_vec

        if (not changed) and (np.abs(target - prev_w).sum() < inertia):
            w_risky[i] = prev_w
        else:
            w_risky[i] = target

        if rec_diag and dd_m != prev_dd_m:
            g_bef = round(float(np.abs(prev_w).sum()) * 100.0, 1)
            g_aft = round(float(np.abs(w_risky[i]).sum()) * 100.0, 1)
            s_bef = round((1.0 - float(prev_w.sum())) * 100.0, 1)
            s_aft = round((1.0 - float(w_risky[i].sum())) * 100.0, 1)
            sev = "recover" if dd_m > prev_dd_m else ("critical" if dd_m <= 0.25 else ("high" if dd_m <= 0.50 else "warn"))
            protection_events.append(
                {
                    "date": d_str,
                    "year": int(idx[i].year),
                    "event_type": "DD_BRAKE_RECOVER" if dd_m > prev_dd_m else f"DD_BRAKE_{sev.upper()}",
                    "badge_th": f"DD BRAKE ({prev_dd_m:.2f}x → {dd_m:.2f}x)",
                    "severity": sev,
                    "live_dd_pct": round(live_dd * 100.0, 1),
                    "prev_mult": prev_dd_m,
                    "new_mult": dd_m,
                    "trigger_metric_th": f"Rolling 2Y DD {live_dd * 100.0:.1f}% → ตัวคูณ {dd_m:.2f}x",
                    "gross_before_pct": g_bef,
                    "gross_after_pct": g_aft,
                    "shy_before_pct": s_bef,
                    "shy_after_pct": s_aft,
                    "assets_cut": [],
                    "destination_th": f"ปรับน้ำหนักรวม {g_bef:.0f}% → {g_aft:.0f}% (SHY {s_aft:.0f}%)",
                }
            )
            prev_dd_m = dd_m

        prev_w = w_risky[i]
        prev_shy = 1.0 - float(prev_w.sum())

    w_full = np.zeros((n_days, len(cols)), dtype=float)
    w_full[:, :n_a] = w_risky
    w_full[:, -1] = 1.0 - w_risky.sum(axis=1)
    w_df = pd.DataFrame(w_full, index=idx, columns=cols)

    diagnostics: dict[str, Any] = {}
    if collect_diagnostics and n_days > 0:
        last_i = n_days - 1
        last_w_risky = w_risky[last_i]
        entry_set = set(int(x) for x in last_entry_ord)

        live_radar: list[dict[str, Any]] = []
        for a_obj in last_order[:25]:
            ai = int(a_obj)
            sym = risky[ai]
            atype, sec_th = _asset_label_th(sym)
            cur_px = float(P[last_i, ai])
            wt_pct = round(float(last_w_risky[ai]) * 100.0, 1)
            in_port = ai in held
            pk_px = float(held[ai][2]) if in_port else cur_px
            stop_px = round(pk_px * (1.0 + trail_stop), 2)
            status = "IN_PORTFOLIO" if in_port else ("BREAKOUT_READY" if ai in entry_set else "SURGING_WATCH")
            live_radar.append(
                {
                    "rank": len(live_radar) + 1,
                    "ticker": sym,
                    "asset_type": atype,
                    "sector_th": sec_th,
                    "price": round(cur_px, 2),
                    "r5_pct": round(float(r5[last_i, ai]) * 100.0, 1) if np.isfinite(r5[last_i, ai]) else 0.0,
                    "r10_pct": round(float(r10[last_i, ai]) * 100.0, 1) if np.isfinite(r10[last_i, ai]) else 0.0,
                    "r21_pct": round(float(r21[last_i, ai]) * 100.0, 1) if np.isfinite(r21[last_i, ai]) else 0.0,
                    "r63_pct": round(float(r63[last_i, ai]) * 100.0, 1) if np.isfinite(r63[last_i, ai]) else 0.0,
                    "accel_pct": round(float(accel[last_i, ai]) * 100.0, 1) if np.isfinite(accel[last_i, ai]) else 0.0,
                    "prox50_pct": round(float(prox50[last_i, ai]) * 100.0, 1) if np.isfinite(prox50[last_i, ai]) else 0.0,
                    "prox252_pct": round(float(prox252[last_i, ai]) * 100.0, 1) if np.isfinite(prox252[last_i, ai]) else 0.0,
                    "er20": round(float(er20[last_i, ai]), 2) if np.isfinite(er20[last_i, ai]) else 0.0,
                    "vol20_pct": round(float(v_eff[last_i, ai]) * 100.0, 1),
                    "surge_score": round(float(raw_sc[last_i, ai]), 3) if np.isfinite(raw_sc[last_i, ai]) else 0.0,
                    "status": status,
                    "weight_pct": wt_pct,
                    "trail_stop_px": stop_px,
                    "bucket": classify_asset_bucket(sym)[0],
                }
            )

        holdings = [
            {"ticker": c, "weight_pct": round(float(w_df.iloc[last_i][c]) * 100.0, 1)}
            for c in cols
            if abs(float(w_df.iloc[last_i][c])) >= 0.005
        ]
        holdings.sort(key=lambda r: abs(r["weight_pct"]), reverse=True)
        last_dd = (nav[-1] / max(float(nav[max(0, n_days - 504) :].max()), 1e-8) - 1.0) * 100.0
        last_mult = 0.25 if last_dd / 100.0 <= dd3 else (0.50 if last_dd / 100.0 <= dd2 else (0.75 if last_dd / 100.0 <= dd1 else 1.0))
        daily_swaps.reverse()
        protection_events.sort(key=lambda e: e["date"], reverse=True)

        diagnostics = {
            "as_of_date": idx[-1].strftime("%Y-%m-%d"),
            "live_dd_pct": round(float(last_dd), 2),
            "live_brake_mult": last_mult,
            "brake_days": int(brake_days),
            "total_swaps": int(total_swaps),
            "avg_hold_days": round(float(np.mean(hold_durations)), 1) if hold_durations else 0.0,
            "gross_risky_pct": round(float(np.abs(last_w_risky).sum()) * 100.0, 1),
            "shy_pct": round((1.0 - float(last_w_risky.sum())) * 100.0, 1),
            "universe_size": int(n_a),
            "spy_above_sma200": bool(np.isfinite(spy_s200[last_i]) and spy_p[last_i] > spy_s200[last_i]),
            "current_holdings": holdings,
            "live_radar": live_radar,
            "daily_swaps": daily_swaps[:60],
            "monthly_tracker": build_monthly_rebalance_ledger(w_df, eval_start=DEFAULT_EVAL_START),
            "protection_events": protection_events,
            "protection_summary": summarize_protection_events(protection_events),
        }

    return w_df, diagnostics


def strat_apex_velocity_surge_1x(prices: pd.DataFrame, params: dict[str, Any]) -> pd.DataFrame:
    """Strictly causal 1.0x Pure Stock & ETF Daily Velocity Surge Rotator (No Leverage)."""
    w, _ = run_velocity_surge_engine(prices, params={**VELOCITY_PURE_1X_DEFAULT_PARAMS, **(params or {})}, collect_diagnostics=False)
    return w


def strat_apex_velocity_rocket_2x(prices: pd.DataFrame, params: dict[str, Any]) -> pd.DataFrame:
    """Strictly causal 2.0x Hyper Velocity Rocket Daily Rotator (Max-CAGR with DD Brake)."""
    w, _ = run_velocity_surge_engine(prices, params={**VELOCITY_HYPER_2X_DEFAULT_PARAMS, **(params or {})}, collect_diagnostics=False)
    return w


def _evaluate_velocity_run(
    w_df: pd.DataFrame,
    prices: pd.DataFrame,
    cost_bps: float = DEFAULT_COST_BPS,
    eval_start: str = DEFAULT_EVAL_START,
    oos_start: str = DEFAULT_OOS_START,
) -> tuple[pd.Series, dict[str, Any]]:
    exec_w = w_df.shift(1).fillna(0.0)
    asset_rets = prices[exec_w.columns].pct_change(fill_method=None).fillna(0.0)
    eval_ts = pd.Timestamp(eval_start)
    if eval_ts not in asset_rets.index:
        eval_ts = asset_rets.index[asset_rets.index >= eval_ts][0]
    exec_eval = exec_w.loc[eval_ts:]
    rets_eval = asset_rets.loc[eval_ts:]
    risky_cols = [c for c in exec_eval.columns if c != RISK_FREE_TICKER]
    traded = (
        exec_eval[risky_cols].diff().abs().sum(axis=1).fillna(exec_eval[risky_cols].iloc[0].abs().sum())
        if risky_cols
        else pd.Series(0.0, index=exec_eval.index)
    )
    net_ret = (exec_eval * rets_eval).sum(axis=1) - traded * (float(cost_bps) / 10000.0)
    bench_ret = prices[BENCHMARK_TICKER].pct_change(fill_method=None).loc[eval_ts:].fillna(0.0)
    rf_ret = prices[RISK_FREE_TICKER].pct_change(fill_method=None).loc[eval_ts:].fillna(0.0)
    oos_ts = pd.Timestamp(oos_start)

    full_m = compute_period_metrics(net_ret, bench_ret, rf_ret=rf_ret, turnover=traded)
    oos_m = compute_period_metrics(net_ret.loc[oos_ts:], bench_ret.loc[oos_ts:], rf_ret=rf_ret.loc[oos_ts:], turnover=traded.loc[oos_ts:])
    ev = evaluate_criteria(full_m, oos_m, DEFAULT_CRITERIA)
    fa = compute_factor_attribution(net_ret)

    # 1,000-path Block Bootstrap Ruin Audit (block=20d)
    r_arr = net_ret.to_numpy(dtype=float)
    rng = np.random.default_rng(77)
    blk = 20
    n_blk = max(len(r_arr) // blk, 1)
    ruin50 = 0
    ruin70 = 0
    boot_dds: list[float] = []
    if len(r_arr) > blk + 5:
        for _ in range(1000):
            starts = rng.integers(0, len(r_arr) - blk, size=n_blk)
            sim = np.concatenate([r_arr[s : s + blk] for s in starts])
            eq = np.cumprod(1.0 + sim)
            mdd = float((eq / np.maximum.accumulate(eq) - 1.0).min())
            boot_dds.append(mdd)
            if mdd <= -0.50:
                ruin50 += 1
            if mdd <= -0.70:
                ruin70 += 1

    r22 = net_ret.loc["2022-01-01":"2022-12-31"]
    y22 = float(((1.0 + r22).prod() - 1.0) * 100.0) if len(r22) > 0 else 0.0
    mult = float((1.0 + net_ret).prod())
    avg_gross = float(exec_eval[risky_cols].abs().sum(axis=1).mean()) if risky_cols else 0.0
    ann_to = float(traded.mean() * 252.0)

    stats = {
        "passed": bool(ev["passed"]),
        "score": int(ev["score"]),
        "max_score": int(ev["max_score"]),
        "grade": ev["grade"],
        "cagr_pct": full_m["cagr_pct"],
        "sharpe": full_m["sharpe"],
        "oos_sharpe": oos_m["sharpe"],
        "oos_cagr_pct": oos_m["cagr_pct"],
        "max_drawdown_pct": full_m["max_drawdown_pct"],
        "calmar": full_m["calmar"],
        "ann_vol_pct": full_m["ann_vol_pct"],
        "ann_turnover_x": round(ann_to, 1),
        "alpha_ann_pct": fa.get("alpha_ann_pct", 0.0),
        "beta_mkt": fa.get("beta_mkt", 0.0),
        "ret_2022_pct": round(y22, 1),
        "wealth_10k_usd": round(10000.0 * mult, 0),
        "cum_mult": round(mult, 1),
        "avg_gross_leverage": round(avg_gross, 2),
        "boot_dd_95_pct": round(float(np.percentile(boot_dds, 5) * 100.0), 1) if boot_dds else -30.0,
        "prob_dd_50_pct": round(ruin50 / 10.0, 1),
        "prob_dd_70_ruin_pct": round(ruin70 / 10.0, 1),
    }
    return net_ret, stats


def build_velocity_surge_report(
    prices: pd.DataFrame,
    params: Optional[dict[str, Any]] = None,
    cost_bps: float = DEFAULT_COST_BPS,
) -> dict[str, Any]:
    """Build complete 4-preset Apex Velocity Surge report with Live Rocket Radar & Daily Swap Ledger."""
    active_params = dict(VELOCITY_HYPER_2X_DEFAULT_PARAMS)
    if params:
        active_params.update(params)

    presets_out: list[dict[str, Any]] = []
    hyper_net = None
    hyper_stats: dict[str, Any] = {}
    hyper_diag: dict[str, Any] = {}
    pure_net = None
    pure_stats: dict[str, Any] = {}
    pure_diag: dict[str, Any] = {}
    btc1x_stats: dict[str, Any] = {}
    safe15_stats: dict[str, Any] = {}

    for pid, label_en, label_th, pcfg in VELOCITY_PRESETS:
        need_diag = pid in ("surge_hyper_20x", "surge_pure_1x")
        w_p, diag_p = run_velocity_surge_engine(prices, params=pcfg, collect_diagnostics=need_diag)
        net_p, st_p = _evaluate_velocity_run(w_p, prices, cost_bps=cost_bps)
        presets_out.append({"id": pid, "label_en": label_en, "label_th": label_th, "params": pcfg, **st_p})
        if pid == "surge_hyper_20x":
            hyper_net, hyper_stats, hyper_diag = net_p, st_p, diag_p
        elif pid == "surge_pure_1x":
            pure_net, pure_stats, pure_diag = net_p, st_p, diag_p
        elif pid == "surge_btc_1x":
            btc1x_stats = st_p
        elif pid == "surge_safepass_15x":
            safe15_stats = st_p

    if params is not None:
        w_act, diag_act = run_velocity_surge_engine(prices, params=active_params, collect_diagnostics=True)
        net_act, st_act = _evaluate_velocity_run(w_act, prices, cost_bps=cost_bps)
        active_net, active_out, active_diag = net_act, st_act, diag_act
    else:
        active_net, active_out, active_diag = hyper_net, hyper_stats, hyper_diag

    spy_eval = prices[BENCHMARK_TICKER].pct_change(fill_method=None).loc[active_net.index].fillna(0.0)
    qqq_eval = (
        prices["QQQ"].pct_change(fill_method=None).loc[active_net.index].fillna(0.0)
        if "QQQ" in prices.columns
        else spy_eval
    )
    yearly: list[dict[str, Any]] = []
    for yr, grp in active_net.groupby(active_net.index.year):
        yearly.append(
            {
                "year": int(yr),
                "hyper_pct": round(float(((1.0 + grp).prod() - 1.0) * 100.0), 1),
                "pure1x_pct": round(float(((1.0 + pure_net.loc[grp.index]).prod() - 1.0) * 100.0), 1),
                "qqq_pct": round(float(((1.0 + qqq_eval.loc[grp.index]).prod() - 1.0) * 100.0), 1),
                "spy_pct": round(float(((1.0 + spy_eval.loc[grp.index]).prod() - 1.0) * 100.0), 1),
            }
        )

    eq_act = (1.0 + active_net).cumprod() * 10000.0
    eq_pure = (1.0 + pure_net).cumprod() * 10000.0
    eq_qqq = (1.0 + qqq_eval).cumprod() * 10000.0
    eq_spy = (1.0 + spy_eval).cumprod() * 10000.0
    step = max(len(eq_act) // 280, 1)
    idxs = list(range(0, len(eq_act), step))
    if idxs[-1] != len(eq_act) - 1:
        idxs.append(len(eq_act) - 1)

    wealth_chart = {
        "dates": [eq_act.index[k].strftime("%Y-%m-%d") for k in idxs],
        "hyper_10k": [round(float(eq_act.iloc[k]), 0) for k in idxs],
        "pure1x_10k": [round(float(eq_pure.iloc[k]), 0) for k in idxs],
        "qqq_10k": [round(float(eq_qqq.iloc[k]), 0) for k in idxs],
        "spy_10k": [round(float(eq_spy.iloc[k]), 0) for k in idxs],
    }

    return sanitize_json(
        {
            "as_of_date": active_diag.get("as_of_date", ""),
            "params": active_params,
            "cost_bps": float(cost_bps),
            "active": active_out,
            "pure_1x": pure_stats,
            "btc_1x": btc1x_stats,
            "safepass_15x": safe15_stats,
            "presets": presets_out,
            "diagnostics": active_diag,
            "pure_1x_diagnostics": pure_diag,
            "yearly": yearly,
            "wealth_chart": wealth_chart,
        }
    )
