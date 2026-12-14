"""Clenow 2.0 Adaptive 11-Sector Stock Rotation with Causal Demotion, Bankruptcy Guard & Replacement."""

from __future__ import annotations

import math
from typing import Any, Optional

import numpy as np
import pandas as pd

from config import (
    BENCHMARK_TICKER,
    DEFAULT_COST_BPS,
    DEFAULT_CRITERIA,
    DEFAULT_EVAL_START,
    DEFAULT_OOS_START,
    GICS_11_SECTORS,
    GICS_11_SECTOR_MAP,
    RISK_FREE_TICKER,
    STOCK_11SECTOR_NOTES_TH,
    STOCK_11SECTOR_UNIVERSE,
    STOCK_TO_SECTOR_MAP,
)
from external_feeds import compute_factor_attribution
from metrics import compute_period_metrics, evaluate_criteria, sanitize_json
from rebalance_tracker import build_monthly_rebalance_ledger, summarize_protection_events

CLENOW_ADAPTIVE_UNIVERSE = list(STOCK_11SECTOR_UNIVERSE) + ["SPY", "GLD", "SHY"]

DEFAULT_CLENOW_ADAPTIVE_PARAMS: dict[str, Any] = {
    "slope_window": 90,
    "top_k": 8,
    "max_per_sector": 2,
    "target_vol": 0.14,
    "demote_dd_hard": -0.60,
    "demote_dd_soft": -0.45,
    "circuit_stop": -0.18,
    "downside_gap_limit": -0.25,
    "min_listing_days": 252,
}


def _month_end_mask(index: pd.DatetimeIndex) -> np.ndarray:
    """Boolean mask True on the last available trading day of each calendar month."""
    months = pd.Series(index).dt.to_period("M").values
    mask = np.zeros(len(index), dtype=bool)
    if len(index) > 1:
        mask[:-1] = months[:-1] != months[1:]
    if len(index) > 0:
        mask[-1] = True
    return mask


def _causal_preprocess(
    prices: pd.DataFrame,
    tickers: list[str],
    spy_series: pd.Series,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Build staggered-IPO-safe aligned price matrix and causal liveness trackers.

    - NEVER forward-fills before a stock's first valid quote (no pre-IPO leakage).
    - Tracks consecutive missing days after IPO (`stale_missing`) AND consecutive flat
      unchanged prices while SPY moves (`stale_flat`) to detect delistings or suspended feeds.
    """
    idx = prices.index
    aligned = pd.DataFrame(np.nan, index=idx, columns=tickers, dtype=float)
    valid_obs = pd.DataFrame(0, index=idx, columns=tickers, dtype=int)
    stale_missing = pd.DataFrame(0, index=idx, columns=tickers, dtype=int)
    stale_flat = pd.DataFrame(0, index=idx, columns=tickers, dtype=int)

    spy_moved = spy_series.diff().abs().fillna(0.0) > 1e-8

    for t in tickers:
        if t not in prices.columns:
            continue
        s = pd.to_numeric(prices[t], errors="coerce")
        s = s.where(s > 0.0)
        is_obs = s.notna()
        valid_obs[t] = is_obs.cumsum().astype(int)
        fv = s.first_valid_index()
        if fv is not None:
            after_ipo = s.index >= fv
            miss = (~is_obs) & after_ipo
            stale_missing[t] = miss.groupby((~miss).cumsum()).cumsum().astype(int)

            # Holiday forward-fill capped at 5 trading days only after IPO
            s_fill = s.ffill(limit=5)
            aligned[t] = s_fill

            flat = after_ipo & s_fill.notna() & (s_fill.diff().abs().fillna(1.0) < 1e-12) & spy_moved
            stale_flat[t] = flat.groupby((~flat).cumsum()).cumsum().astype(int)

    return aligned, valid_obs, stale_missing, stale_flat


def run_clenow_adaptive_engine(
    prices: pd.DataFrame,
    params: Optional[dict[str, Any]] = None,
    collect_diagnostics: bool = False,
    enable_circuit_breaker: bool = True,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Run strictly causal 11-GICS-Sector Clenow 2.0 adaptive lifecycle & portfolio allocation."""
    cfg = dict(DEFAULT_CLENOW_ADAPTIVE_PARAMS)
    if params:
        cfg.update(params)

    slope_win = max(int(cfg["slope_window"]), 30)
    top_k = max(int(cfg["top_k"]), 2)
    max_per_sector = max(int(cfg["max_per_sector"]), 1)
    target_vol = float(cfg["target_vol"])
    demote_dd_hard = float(cfg["demote_dd_hard"])
    demote_dd_soft = float(cfg["demote_dd_soft"])
    circuit_stop = float(cfg["circuit_stop"])
    downside_gap_limit = float(cfg["downside_gap_limit"])
    min_listing_days = max(int(cfg["min_listing_days"]), 126)

    tickers = [t for t in STOCK_11SECTOR_UNIVERSE if t in prices.columns]
    if not tickers:
        tickers = [t for t in ["SPY", "QQQ", "DIA"] if t in prices.columns]

    idx = prices.index
    n_days = len(idx)
    spy_col = "SPY" if "SPY" in prices.columns else tickers[0]
    spy = pd.to_numeric(prices[spy_col], errors="coerce").ffill()
    gld = pd.to_numeric(prices["GLD"], errors="coerce").ffill() if "GLD" in prices.columns else None

    aligned, valid_obs, stale_missing, stale_flat = _causal_preprocess(prices, tickers, spy)

    spy_sma200 = spy.rolling(200).mean()
    spy_ret252 = spy / spy.shift(252) - 1.0
    gld_sma150 = gld.rolling(150).mean() if gld is not None else None

    log_p = np.log(aligned)
    rets = aligned.pct_change(fill_method=None)
    ret5 = aligned / aligned.shift(5) - 1.0
    ret126 = aligned / aligned.shift(126) - 1.0
    ret252 = aligned / aligned.shift(252) - 1.0
    vol20 = rets.rolling(20).std() * math.sqrt(252.0)
    vol60 = rets.rolling(60).std() * math.sqrt(252.0)
    sma50 = aligned.rolling(50).mean()
    sma100 = aligned.rolling(100).mean()
    sma200 = aligned.rolling(200).mean()
    dd504 = aligned / aligned.rolling(504, min_periods=126).max() - 1.0
    min_gap90 = rets.rolling(90).min()

    x = np.arange(slope_win, dtype=float)
    xm = x - x.mean()
    x_ss = max(float((xm ** 2).sum()), 1e-8)
    mask_m = _month_end_mask(idx)

    cols = list(dict.fromkeys(tickers + (["GLD"] if gld is not None else []) + [RISK_FREE_TICKER]))
    w = pd.DataFrame(0.0, index=idx, columns=cols, dtype=float)
    cur = pd.Series(0.0, index=cols, dtype=float)
    cur[RISK_FREE_TICKER] = 1.0

    status: dict[str, str] = {t: "UNLISTED" for t in tickers}
    cooldown_until: dict[str, int] = {t: -1 for t in tickers}
    held_peak: dict[str, float] = {}
    events: list[dict[str, Any]] = []
    circuit_hits: list[dict[str, Any]] = []
    protection_events: list[dict[str, Any]] = []
    prev_bull: Optional[bool] = None
    eval_ts_dt = pd.Timestamp(DEFAULT_EVAL_START)

    def _clenow_score(ticker: str, row_idx: int) -> Optional[float]:
        if row_idx - slope_win + 1 < 0:
            return None
        y_slice = log_p[ticker].iloc[row_idx - slope_win + 1 : row_idx + 1].to_numpy(dtype=float)
        if not np.all(np.isfinite(y_slice)):
            return None
        ym = y_slice - y_slice.mean()
        slope = float((xm * ym).sum() / x_ss)
        y_ss = float((ym ** 2).sum())
        r2 = ((slope ** 2) * x_ss / y_ss) if y_ss > 1e-12 else 0.0
        # Cap extreme slopes to avoid float overflow on artificial stress ticks
        ann_slope = math.exp(float(np.clip(slope * 252.0, -4.0, 4.0))) - 1.0
        score = ann_slope * max(0.0, min(1.0, r2))
        return score if math.isfinite(score) else None

    for i in range(n_days):
        # 1. Daily Causal Bankruptcy / Delisting / Crash Circuit Breaker
        if enable_circuit_breaker and i >= 260:
            for t in list(held_peak.keys()):
                wt_cur = float(cur[t])
                if wt_cur <= 0.0:
                    held_peak.pop(t, None)
                    continue
                p_val = aligned[t].iloc[i]
                sd_miss = int(stale_missing[t].iloc[i])
                sd_flat = int(stale_flat[t].iloc[i])
                if pd.isna(p_val) or sd_miss >= 5 or sd_flat >= 10:
                    gross_before = round(float(cur.drop(labels=[RISK_FREE_TICKER], errors="ignore").abs().sum()) * 100.0, 1)
                    shy_before = round(float(cur.get(RISK_FREE_TICKER, 0.0)) * 100.0, 1)
                    cur[RISK_FREE_TICKER] += wt_cur
                    cur[t] = 0.0
                    status[t] = "DELISTED"
                    cooldown_until[t] = i + 252
                    held_peak.pop(t, None)
                    if collect_diagnostics:
                        d_str = idx[i].strftime("%Y-%m-%d")
                        events.append(
                            {
                                "date": d_str,
                                "ticker": t,
                                "sector_id": STOCK_TO_SECTOR_MAP.get(t, "tech"),
                                "sector_name_th": GICS_11_SECTOR_MAP.get(STOCK_TO_SECTOR_MAP.get(t, "tech"), {}).get("name_th", ""),
                                "event": "DELISTED",
                                "reason_th": "ข้อมูลราคาหยุดอัปเดตหรือถูกเพิกถอนกลางเดือน (Auto-Eject เข้า SHY)",
                                "replacement": "SHY (ทันทีระหว่างเดือน)",
                                "replacement_sector_id": "defensive",
                                "dd_504_pct": None,
                                "rs_12m_pct": None,
                                "price": None,
                            }
                        )
                        if idx[i] >= eval_ts_dt and wt_cur >= 0.005:
                            gross_after = round(float(cur.drop(labels=[RISK_FREE_TICKER], errors="ignore").abs().sum()) * 100.0, 1)
                            shy_after = round(float(cur.get(RISK_FREE_TICKER, 0.0)) * 100.0, 1)
                            protection_events.append(
                                {
                                    "date": d_str,
                                    "year": int(idx[i].year),
                                    "event_type": "DELISTED_EJECT",
                                    "badge_th": "💀 DELISTED EJECT",
                                    "severity": "critical",
                                    "live_dd_pct": None,
                                    "prev_mult": 1.0,
                                    "new_mult": 0.0,
                                    "trigger_metric_th": f"{t} หยุดซื้อขาย/ถูกเพิกถอนกลางเดือน",
                                    "gross_before_pct": gross_before,
                                    "gross_after_pct": gross_after,
                                    "shy_before_pct": shy_before,
                                    "shy_after_pct": shy_after,
                                    "assets_cut": [
                                        {
                                            "ticker": t,
                                            "bucket": "stocks",
                                            "before_pct": round(wt_cur * 100.0, 1),
                                            "after_pct": 0.0,
                                            "delta_pct": round(-wt_cur * 100.0, 1),
                                        }
                                    ],
                                    "destination_th": "ปลดหุ้นเพิกถอนกลางเดือน โยกเข้า SHY ทันที",
                                }
                            )
                    continue

                pf = float(p_val)
                held_peak[t] = max(held_peak[t], pf)
                tr_dd = pf / max(held_peak[t], 1e-8) - 1.0
                r1 = rets[t].iloc[i]
                r5 = ret5[t].iloc[i]
                hit_1d = pd.notna(r1) and float(r1) <= -0.15
                hit_5d = pd.notna(r5) and float(r5) <= -0.22
                hit_tr = tr_dd <= circuit_stop
                if hit_1d or hit_5d or hit_tr:
                    gross_before = round(float(cur.drop(labels=[RISK_FREE_TICKER], errors="ignore").abs().sum()) * 100.0, 1)
                    shy_before = round(float(cur.get(RISK_FREE_TICKER, 0.0)) * 100.0, 1)
                    cur[RISK_FREE_TICKER] += wt_cur
                    cur[t] = 0.0
                    held_peak.pop(t, None)
                    if collect_diagnostics:
                        d_str = idx[i].strftime("%Y-%m-%d")
                        trigger_why = (
                            f"ดิ่งวันเดียว {float(r1)*100:.1f}%"
                            if hit_1d
                            else (f"ร่วง 5 วัน {float(r5)*100:.1f}%" if hit_5d else f"Trailing Stop {tr_dd*100:.1f}%")
                        )
                        circuit_hits.append(
                            {
                                "date": d_str,
                                "ticker": t,
                                "sector_id": STOCK_TO_SECTOR_MAP.get(t, "tech"),
                                "trigger_th": trigger_why,
                                "weight_saved_pct": round(wt_cur * 100.0, 1),
                            }
                        )
                        if idx[i] >= eval_ts_dt and wt_cur >= 0.005:
                            gross_after = round(float(cur.drop(labels=[RISK_FREE_TICKER], errors="ignore").abs().sum()) * 100.0, 1)
                            shy_after = round(float(cur.get(RISK_FREE_TICKER, 0.0)) * 100.0, 1)
                            protection_events.append(
                                {
                                    "date": d_str,
                                    "year": int(idx[i].year),
                                    "event_type": "STOCK_CIRCUIT_EJECT",
                                    "badge_th": "⚡ CIRCUIT BREAKER",
                                    "severity": "high",
                                    "live_dd_pct": round(tr_dd * 100.0, 1),
                                    "prev_mult": 1.0,
                                    "new_mult": 0.0,
                                    "trigger_metric_th": trigger_why,
                                    "gross_before_pct": gross_before,
                                    "gross_after_pct": gross_after,
                                    "shy_before_pct": shy_before,
                                    "shy_after_pct": shy_after,
                                    "assets_cut": [
                                        {
                                            "ticker": t,
                                            "bucket": "stocks",
                                            "before_pct": round(wt_cur * 100.0, 1),
                                            "after_pct": 0.0,
                                            "delta_pct": round(-wt_cur * 100.0, 1),
                                        }
                                    ],
                                    "destination_th": "ตัดหุ้นร่วงแรงกลางเดือน โยกเข้า SHY ทันที",
                                }
                            )

        # 2. Month-End Causal Lifecycle Transition + Adaptive 11-Sector Rotation
        if i >= max(260, slope_win + 5) and mask_m[i]:
            sr252 = float(spy_ret252.iloc[i]) if pd.notna(spy_ret252.iloc[i]) else 0.0
            pending_demotions: list[tuple[str, str, str, float, float, float]] = []

            for t in tickers:
                obs = int(valid_obs[t].iloc[i])
                sd_miss = int(stale_missing[t].iloc[i])
                sd_flat = int(stale_flat[t].iloc[i])
                p_val = aligned[t].iloc[i]

                if obs < min_listing_days or pd.isna(p_val):
                    if obs >= 60 and (sd_miss >= 5 or sd_flat >= 10):
                        if status[t] != "DELISTED" and collect_diagnostics:
                            pending_demotions.append((t, "DELISTED", "ถูกเพิกถอน/หยุดซื้อขาย", -99.0, 0.0, 0.0))
                        status[t] = "DELISTED"
                        cooldown_until[t] = i + 252
                    else:
                        status[t] = "UNLISTED"
                    continue

                if sd_miss >= 5 or sd_flat >= 10:
                    if status[t] != "DELISTED" and collect_diagnostics:
                        pending_demotions.append((t, "DELISTED", "ราคาหยุดเคลื่อนไหว/เพิกถอน", -99.0, 0.0, float(p_val)))
                    status[t] = "DELISTED"
                    cooldown_until[t] = i + 252
                    continue

                pf = float(p_val)
                dd_v = float(dd504[t].iloc[i]) if pd.notna(dd504[t].iloc[i]) else 0.0
                v60 = float(vol60[t].iloc[i]) if pd.notna(vol60[t].iloc[i]) else 0.25
                s50 = float(sma50[t].iloc[i]) if pd.notna(sma50[t].iloc[i]) else pf
                s200 = float(sma200[t].iloc[i]) if pd.notna(sma200[t].iloc[i]) else pf
                r126 = float(ret126[t].iloc[i]) if pd.notna(ret126[t].iloc[i]) else 0.0
                r252 = float(ret252[t].iloc[i]) if pd.notna(ret252[t].iloc[i]) else 0.0
                rs252 = r252 - sr252

                penny_bankrupt = (pf < 2.0 and dd_v <= -0.80)
                severe_distress = (
                    penny_bankrupt
                    or (dd_v <= demote_dd_hard and pf < s200)
                    or (dd_v <= demote_dd_soft and pf < s200 and s50 < s200 and rs252 <= -0.30)
                    or (v60 >= 0.90 and pf < s200 and r126 <= -0.25)
                )
                probation = (pf < s200) and ((dd_v <= -0.30) or (rs252 <= -0.15))
                healed = (pf > s200 and s50 > s200 and r126 > 0.05 and dd_v > -0.35 and v60 < 0.75 and pf >= 3.0)

                prev = status[t]
                if prev == "UNLISTED":
                    if severe_distress:
                        status[t] = "DELISTED" if penny_bankrupt else "DEMOTED"
                        cooldown_until[t] = i + (252 if penny_bankrupt else 63)
                    elif probation:
                        status[t] = "PROBATION"
                    else:
                        status[t] = "ACTIVE"
                        if collect_diagnostics and i > 270:
                            sec_id = STOCK_TO_SECTOR_MAP.get(t, "tech")
                            events.append(
                                {
                                    "date": idx[i].strftime("%Y-%m-%d"),
                                    "ticker": t,
                                    "sector_id": sec_id,
                                    "sector_name_th": GICS_11_SECTOR_MAP.get(sec_id, {}).get("name_th", ""),
                                    "event": "IPO_PROMOTED",
                                    "reason_th": f"เทรดครบเกณฑ์ {obs} วันทำการ (Zero Pre-IPO Leak)",
                                    "replacement": t,
                                    "replacement_sector_id": sec_id,
                                    "dd_504_pct": round(dd_v * 100.0, 1),
                                    "rs_12m_pct": round(rs252 * 100.0, 1),
                                    "price": round(pf, 2),
                                }
                            )
                elif prev in ("DEMOTED", "DELISTED"):
                    if penny_bankrupt:
                        if prev != "DELISTED" and collect_diagnostics:
                            pending_demotions.append((t, "DELISTED", f"ราคาเหลือ ${pf:.2f} (DD {dd_v*100:.0f}%)", dd_v * 100.0, rs252 * 100.0, pf))
                        status[t] = "DELISTED"
                        cooldown_until[t] = max(cooldown_until[t], i + 252)
                    elif i >= cooldown_until[t] and healed:
                        status[t] = "ACTIVE"
                        if collect_diagnostics:
                            sec_id = STOCK_TO_SECTOR_MAP.get(t, "tech")
                            events.append(
                                {
                                    "date": idx[i].strftime("%Y-%m-%d"),
                                    "ticker": t,
                                    "sector_id": sec_id,
                                    "sector_name_th": GICS_11_SECTOR_MAP.get(sec_id, {}).get("name_th", ""),
                                    "event": "RECOVERED",
                                    "reason_th": f"กลับยืนเหนือ SMA200 + RS6M +{r126*100:.0f}%",
                                    "replacement": t,
                                    "replacement_sector_id": sec_id,
                                    "dd_504_pct": round(dd_v * 100.0, 1),
                                    "rs_12m_pct": round(rs252 * 100.0, 1),
                                    "price": round(pf, 2),
                                }
                            )
                else:
                    if severe_distress:
                        ev_kind = "DELISTED" if penny_bankrupt else "DEMOTED"
                        status[t] = ev_kind
                        cooldown_until[t] = i + (252 if penny_bankrupt else 63)
                        if collect_diagnostics:
                            reason_th = f"2Y DD {dd_v*100:.0f}%, RS12M {rs252*100:+.0f}%, ราคา ${pf:.2f}"
                            pending_demotions.append((t, ev_kind, reason_th, dd_v * 100.0, rs252 * 100.0, pf))
                    elif probation:
                        status[t] = "PROBATION"
                    else:
                        status[t] = "ACTIVE"

            # Record explicit replacement pairings for every demoted/delisted stock
            if collect_diagnostics and pending_demotions:
                for dt, ev_kind, rsn_th, dd_pct, rs_pct, px in pending_demotions:
                    sec_id = STOCK_TO_SECTOR_MAP.get(dt, "tech")
                    sec_peers = [
                        p
                        for p in GICS_11_SECTOR_MAP.get(sec_id, {}).get("tickers", [])
                        if p != dt and status.get(p) == "ACTIVE" and p in aligned.columns
                    ]
                    best_rep: Optional[str] = None
                    best_sc = -1e9
                    for p in sec_peers:
                        sc = _clenow_score(p, i)
                        if sc is not None and sc > best_sc:
                            best_sc, best_rep = sc, p
                    if best_rep is None:
                        for p in tickers:
                            if p != dt and status.get(p) == "ACTIVE":
                                sc = _clenow_score(p, i)
                                if sc is not None and sc > best_sc:
                                    best_sc, best_rep = sc, p
                    rep_sec = STOCK_TO_SECTOR_MAP.get(best_rep, sec_id) if best_rep else "defensive"
                    events.append(
                        {
                            "date": idx[i].strftime("%Y-%m-%d"),
                            "ticker": dt,
                            "sector_id": sec_id,
                            "sector_name_th": GICS_11_SECTOR_MAP.get(sec_id, {}).get("name_th", ""),
                            "event": ev_kind,
                            "reason_th": rsn_th,
                            "replacement": best_rep or "SHY",
                            "replacement_sector_id": rep_sec,
                            "dd_504_pct": round(dd_pct, 1),
                            "rs_12m_pct": round(rs_pct, 1),
                            "price": round(px, 2),
                        }
                    )

            # Portfolio selection across all 11 sectors
            prev_cur = cur.copy()
            cur[:] = 0.0
            held_peak.clear()
            pre_scale_map: dict[str, float] = {}
            applied_scale = 1.0
            applied_pvol = 0.0
            selected_flag = False
            bull = pd.notna(spy.iloc[i]) and pd.notna(spy_sma200.iloc[i]) and float(spy.iloc[i]) > float(spy_sma200.iloc[i])
            if bull:
                cands: list[tuple[str, str, float, float]] = []
                for t in tickers:
                    if status[t] != "ACTIVE":
                        continue
                    p_val = aligned[t].iloc[i]
                    if pd.isna(p_val):
                        continue
                    pf = float(p_val)
                    s100 = float(sma100[t].iloc[i]) if pd.notna(sma100[t].iloc[i]) else pf + 1.0
                    s200 = float(sma200[t].iloc[i]) if pd.notna(sma200[t].iloc[i]) else pf + 1.0
                    mgap = float(min_gap90[t].iloc[i]) if pd.notna(min_gap90[t].iloc[i]) else 0.0
                    if pf <= s100 or pf <= s200 or mgap < downside_gap_limit:
                        continue
                    sc = _clenow_score(t, i)
                    if sc is not None and sc > 0.0:
                        vv = float(vol20[t].iloc[i]) if pd.notna(vol20[t].iloc[i]) else 0.25
                        cands.append((t, STOCK_TO_SECTOR_MAP.get(t, "tech"), sc, vv))

                cands.sort(key=lambda z: z[2], reverse=True)
                selected: list[tuple[str, str, float, float]] = []
                sec_counts: dict[str, int] = {}
                for item in cands:
                    if sec_counts.get(item[1], 0) >= max_per_sector:
                        continue
                    selected.append(item)
                    sec_counts[item[1]] = sec_counts.get(item[1], 0) + 1
                    if len(selected) >= top_k:
                        break

                if selected:
                    selected_flag = True
                    inv_v = np.array([1.0 / max(z[3], 0.12) for z in selected], dtype=float)
                    wts = inv_v / inv_v.sum()
                    wts = np.minimum(wts, 0.22)
                    wts = wts / wts.sum()
                    sel_names = [z[0] for z in selected]
                    pre_scale_map = {t: float(wt) for t, wt in zip(sel_names, wts)}
                    hist = rets[sel_names].iloc[max(0, i - 60 + 1) : i + 1].fillna(0.0)
                    pvol = float((hist.to_numpy(dtype=float) @ wts).std() * math.sqrt(252.0)) if len(hist) >= 20 else target_vol
                    scale = float(np.clip(target_vol / max(pvol, 0.05), 0.35, 1.0))
                    applied_scale = scale
                    applied_pvol = pvol
                    for t, wt in zip(sel_names, wts * scale):
                        cur[t] = float(wt)
                        held_peak[t] = float(aligned[t].iloc[i])
                    cur[RISK_FREE_TICKER] = max(0.0, 1.0 - float(cur[sel_names].sum()))
                else:
                    cur[RISK_FREE_TICKER] = 1.0
            else:
                if gld is not None and gld_sma150 is not None and pd.notna(gld.iloc[i]) and pd.notna(gld_sma150.iloc[i]) and float(gld.iloc[i]) > float(gld_sma150.iloc[i]):
                    cur["GLD"] = 0.40
                    cur[RISK_FREE_TICKER] = 0.60
                else:
                    cur[RISK_FREE_TICKER] = 1.0

            if collect_diagnostics and idx[i] >= eval_ts_dt:
                d_str = idx[i].strftime("%Y-%m-%d")
                yr_int = int(idx[i].year)
                gross_before = round(float(prev_cur.drop(labels=[RISK_FREE_TICKER], errors="ignore").abs().sum()) * 100.0, 1)
                gross_after = round(float(cur.drop(labels=[RISK_FREE_TICKER], errors="ignore").abs().sum()) * 100.0, 1)
                shy_before = round(float(prev_cur.get(RISK_FREE_TICKER, 0.0)) * 100.0, 1)
                shy_after = round(float(cur.get(RISK_FREE_TICKER, 0.0)) * 100.0, 1)

                if not bull and (prev_bull is True or float(prev_cur[tickers].sum()) >= 0.05):
                    bear_cuts = [
                        {
                            "ticker": t,
                            "bucket": "stocks",
                            "before_pct": round(float(prev_cur[t]) * 100.0, 1),
                            "after_pct": 0.0,
                            "delta_pct": round(-float(prev_cur[t]) * 100.0, 1),
                        }
                        for t in tickers
                        if float(prev_cur[t]) >= 0.005
                    ]
                    bear_cuts.sort(key=lambda z: z["delta_pct"])
                    if bear_cuts:
                        dest_th = "โยกเข้า GLD 40% + SHY 60%" if float(cur.get("GLD", 0.0)) > 0.01 else "พักเงินสด SHY 100%"
                        protection_events.append(
                            {
                                "date": d_str,
                                "year": yr_int,
                                "event_type": "BEAR_GATE_EXIT",
                                "badge_th": "🐻 SPY < SMA200 BEAR GATE",
                                "severity": "critical",
                                "live_dd_pct": None,
                                "prev_mult": 1.0,
                                "new_mult": 0.0,
                                "trigger_metric_th": "SPY หลุดเส้น SMA200 → ล้างพอร์ตหุ้นทั้งหมด",
                                "gross_before_pct": gross_before,
                                "gross_after_pct": gross_after,
                                "shy_before_pct": shy_before,
                                "shy_after_pct": shy_after,
                                "assets_cut": bear_cuts,
                                "destination_th": dest_th,
                            }
                        )
                elif bull:
                    if selected_flag and applied_scale < 0.85:
                        vol_cuts = []
                        for t, pre_wt in pre_scale_map.items():
                            b_p = round(pre_wt * 100.0, 1)
                            a_p = round(float(cur.get(t, 0.0)) * 100.0, 1)
                            d_p = round(a_p - b_p, 1)
                            if d_p <= -0.5:
                                vol_cuts.append(
                                    {
                                        "ticker": t,
                                        "bucket": "stocks",
                                        "before_pct": b_p,
                                        "after_pct": a_p,
                                        "delta_pct": d_p,
                                    }
                                )
                        vol_cuts.sort(key=lambda z: z["delta_pct"])
                        if vol_cuts:
                            protection_events.append(
                                {
                                    "date": d_str,
                                    "year": yr_int,
                                    "event_type": "VOL_TARGET_BRAKE",
                                    "badge_th": f"⚠️ VOL BRAKE ({applied_scale:.2f}x)",
                                    "severity": "warn",
                                    "live_dd_pct": round(applied_pvol * 100.0, 1),
                                    "prev_mult": 1.0,
                                    "new_mult": round(applied_scale, 2),
                                    "trigger_metric_th": f"Port Vol {applied_pvol*100:.1f}% > Target {target_vol*100:.0f}% → หั่นสัดส่วนเหลือ {applied_scale*100:.0f}%",
                                    "gross_before_pct": 100.0,
                                    "gross_after_pct": gross_after,
                                    "shy_before_pct": 0.0,
                                    "shy_after_pct": shy_after,
                                    "assets_cut": vol_cuts,
                                    "destination_th": f"ลดขนาดหุ้นเข้า SHY ({shy_after:.1f}%)",
                                }
                            )

                    demoted_held = [
                        {
                            "ticker": t,
                            "bucket": "stocks",
                            "before_pct": round(float(prev_cur[t]) * 100.0, 1),
                            "after_pct": 0.0,
                            "delta_pct": round(-float(prev_cur[t]) * 100.0, 1),
                        }
                        for t in tickers
                        if float(prev_cur[t]) >= 0.005 and status[t] in ("DEMOTED", "DELISTED") and float(cur[t]) < 0.005
                    ]
                    if demoted_held:
                        demoted_held.sort(key=lambda z: z["delta_pct"])
                        protection_events.append(
                            {
                                "date": d_str,
                                "year": yr_int,
                                "event_type": "LIFECYCLE_DEMOTE",
                                "badge_th": "🔻 ปลดหุ้นตกชั้น",
                                "severity": "high",
                                "live_dd_pct": None,
                                "prev_mult": 1.0,
                                "new_mult": 0.0,
                                "trigger_metric_th": "หุ้นที่ถืออยู่ตกเกณฑ์ความแข็งแกร่ง/ล้มละลาย",
                                "gross_before_pct": gross_before,
                                "gross_after_pct": gross_after,
                                "shy_before_pct": shy_before,
                                "shy_after_pct": shy_after,
                                "assets_cut": demoted_held,
                                "destination_th": "แทนที่ด้วยหุ้นผู้นำกลุ่มใหม่หรือ SHY",
                            }
                        )
            prev_bull = bull

        w.iloc[i] = cur

    diagnostics: dict[str, Any] = {}
    if collect_diagnostics and n_days > 0:
        last_i = n_days - 1
        spy_last = float(spy.iloc[last_i]) if pd.notna(spy.iloc[last_i]) else 0.0
        spy_s200_last = float(spy_sma200.iloc[last_i]) if pd.notna(spy_sma200.iloc[last_i]) else spy_last
        gld_last = float(gld.iloc[last_i]) if (gld is not None and pd.notna(gld.iloc[last_i])) else 0.0
        gld_s150_last = float(gld_sma150.iloc[last_i]) if (gld_sma150 is not None and pd.notna(gld_sma150.iloc[last_i])) else gld_last
        sr252_last = float(spy_ret252.iloc[last_i]) if pd.notna(spy_ret252.iloc[last_i]) else 0.0

        stock_snapshots: list[dict[str, Any]] = []
        ready_cands: list[tuple[str, str, float, float]] = []

        for t in tickers:
            st = status[t]
            sec_id = STOCK_TO_SECTOR_MAP.get(t, "tech")
            sec_meta = GICS_11_SECTOR_MAP.get(sec_id, {})
            p_val = aligned[t].iloc[last_i]
            pf = float(p_val) if pd.notna(p_val) else 0.0
            s100 = float(sma100[t].iloc[last_i]) if pd.notna(sma100[t].iloc[last_i]) else pf
            s200 = float(sma200[t].iloc[last_i]) if pd.notna(sma200[t].iloc[last_i]) else pf
            dd_v = float(dd504[t].iloc[last_i]) if pd.notna(dd504[t].iloc[last_i]) else 0.0
            r252 = float(ret252[t].iloc[last_i]) if pd.notna(ret252[t].iloc[last_i]) else 0.0
            rs252 = r252 - sr252_last
            v20 = float(vol20[t].iloc[last_i]) if pd.notna(vol20[t].iloc[last_i]) else 0.25
            sc = _clenow_score(t, last_i)
            vs_s200 = (pf / s200 - 1.0) * 100.0 if (pf > 0 and s200 > 0) else 0.0
            w_cur = float(w.iloc[last_i].get(t, 0.0)) * 100.0

            stock_snapshots.append(
                {
                    "ticker": t,
                    "sector_id": sec_id,
                    "sector_name_en": sec_meta.get("name_en", ""),
                    "sector_name_th": sec_meta.get("name_th", ""),
                    "sector_color": sec_meta.get("color", "#38bdf8"),
                    "status": st,
                    "price": round(pf, 2) if pf > 0 else None,
                    "dd_2y_pct": round(dd_v * 100.0, 1),
                    "vs_sma200_pct": round(vs_s200, 1),
                    "rs_12m_pct": round(rs252 * 100.0, 1),
                    "clenow_score": round(float(sc), 3) if sc is not None else None,
                    "vol_20d_pct": round(v20 * 100.0, 1),
                    "current_weight_pct": round(w_cur, 1),
                    "note_th": STOCK_11SECTOR_NOTES_TH.get(t, ""),
                }
            )

            mgap = float(min_gap90[t].iloc[last_i]) if pd.notna(min_gap90[t].iloc[last_i]) else 0.0
            if st == "ACTIVE" and pf > s100 and pf > s200 and mgap >= downside_gap_limit and sc is not None and sc > 0.0:
                ready_cands.append((t, sec_id, float(sc), v20))

        ready_cands.sort(key=lambda z: z[2], reverse=True)
        ready_sel: list[tuple[str, str, float, float]] = []
        ready_sec_cnt: dict[str, int] = {}
        for item in ready_cands:
            if ready_sec_cnt.get(item[1], 0) >= max_per_sector:
                continue
            ready_sel.append(item)
            ready_sec_cnt[item[1]] = ready_sec_cnt.get(item[1], 0) + 1
            if len(ready_sel) >= top_k:
                break

        ready_leaders: list[dict[str, Any]] = []
        if ready_sel:
            iv = np.array([1.0 / max(z[3], 0.12) for z in ready_sel], dtype=float)
            wts = iv / iv.sum()
            wts = np.minimum(wts, 0.22)
            wts = wts / wts.sum()
            rnames = [z[0] for z in ready_sel]
            hist = rets[rnames].iloc[max(0, last_i - 60 + 1) : last_i + 1].fillna(0.0)
            pvol = float((hist.to_numpy(dtype=float) @ wts).std() * math.sqrt(252.0)) if len(hist) >= 20 else target_vol
            scale = float(np.clip(target_vol / max(pvol, 0.05), 0.35, 1.0))
            for idx_r, (t, sec_id, sc, v20) in enumerate(ready_sel):
                sec_meta = GICS_11_SECTOR_MAP.get(sec_id, {})
                ready_leaders.append(
                    {
                        "rank": idx_r + 1,
                        "ticker": t,
                        "sector_id": sec_id,
                        "sector_name_th": sec_meta.get("name_th", ""),
                        "sector_color": sec_meta.get("color", "#38bdf8"),
                        "clenow_score": round(sc, 3),
                        "vol_20d_pct": round(v20 * 100.0, 1),
                        "bull_target_weight_pct": round(float(wts[idx_r] * scale * 100.0), 1),
                        "actual_weight_pct": round(float(w.iloc[last_i].get(t, 0.0)) * 100.0, 1),
                    }
                )

        # 11-Sector summary breakdown
        sectors_summary: list[dict[str, Any]] = []
        for sec in GICS_11_SECTORS:
            sec_id = sec["id"]
            rows = [r for r in stock_snapshots if r["sector_id"] == sec_id]
            active_rows = sorted(
                [r for r in rows if r["status"] == "ACTIVE" and r["clenow_score"] is not None],
                key=lambda z: float(z["clenow_score"]),
                reverse=True,
            )
            sectors_summary.append(
                {
                    "id": sec_id,
                    "name_en": sec["name_en"],
                    "name_th": sec["name_th"],
                    "etf": sec["etf"],
                    "color": sec["color"],
                    "total_stocks": len(rows),
                    "active_count": sum(1 for r in rows if r["status"] == "ACTIVE"),
                    "probation_count": sum(1 for r in rows if r["status"] == "PROBATION"),
                    "demoted_count": sum(1 for r in rows if r["status"] == "DEMOTED"),
                    "delisted_count": sum(1 for r in rows if r["status"] == "DELISTED"),
                    "top_leader": active_rows[0]["ticker"] if active_rows else (rows[0]["ticker"] if rows else "-"),
                    "top_score": active_rows[0]["clenow_score"] if active_rows else None,
                    "tickers": sec["tickers"],
                }
            )

        status_counts = {
            st_k: sum(1 for r in stock_snapshots if r["status"] == st_k)
            for st_k in ("ACTIVE", "PROBATION", "DEMOTED", "DELISTED", "UNLISTED")
        }

        last_row = w.iloc[last_i]
        current_holdings = [
            {
                "ticker": col,
                "sector_id": STOCK_TO_SECTOR_MAP.get(col, "defensive"),
                "sector_name_th": GICS_11_SECTOR_MAP.get(STOCK_TO_SECTOR_MAP.get(col, ""), {}).get("name_th", "สินทรัพย์ป้องกันความเสี่ยง"),
                "weight_pct": round(float(val) * 100.0, 1),
            }
            for col, val in last_row.items()
            if float(val) >= 0.005
        ]
        current_holdings.sort(key=lambda x: x["weight_pct"], reverse=True)

        protection_events.sort(key=lambda e: e["date"], reverse=True)
        monthly_tracker = build_monthly_rebalance_ledger(w, eval_start=DEFAULT_EVAL_START)
        prot_summary = summarize_protection_events(protection_events)

        diagnostics = {
            "as_of_date": idx[last_i].strftime("%Y-%m-%d"),
            "regime": {
                "spy_bull": bool(spy_last > spy_s200_last),
                "spy_price": round(spy_last, 2),
                "spy_sma200": round(spy_s200_last, 2),
                "spy_dist_pct": round((spy_last / max(spy_s200_last, 1e-6) - 1.0) * 100.0, 2),
                "gld_bull": bool(gld_last > gld_s150_last),
                "gld_price": round(gld_last, 2),
                "gld_sma150": round(gld_s150_last, 2),
                "mode_th": (
                    "BULL GATE ON: SPY ยืนเหนือ SMA200 → หมุนเวียนหุ้นนำ Top-8 จาก 11 อุตสาหกรรม"
                    if spy_last > spy_s200_last
                    else (
                        "BEAR DEFENSIVE: SPY ต่ำกว่า SMA200 → พัก 40% GLD + 60% SHY (เตรียมรอเข้าเมื่อตลาดฟื้น)"
                        if gld_last > gld_s150_last
                        else "RISK-OFF CASH GUARD: SPY < SMA200 และ GLD < SMA150 → พักเงินสดพันธบัตร SHY 100% รอซื้อผู้นำรอบใหม่"
                    )
                ),
            },
            "status_counts": status_counts,
            "sectors_summary": sectors_summary,
            "stock_snapshots": stock_snapshots,
            "current_holdings": current_holdings,
            "ready_leaders": ready_leaders,
            "events": list(reversed(events)),
            "circuit_hits": list(reversed(circuit_hits)),
            "monthly_tracker": monthly_tracker,
            "protection_events": protection_events,
            "protection_summary": prot_summary,
        }

    return w, diagnostics


def strat_stock_clenow_11sector_adaptive(prices: pd.DataFrame, params: dict[str, Any]) -> pd.DataFrame:
    """Clenow 2.0 Adaptive 11-Sector Stock Rotation with causal bankruptcy/demotion replacement."""
    w, _ = run_clenow_adaptive_engine(prices, params=params, collect_diagnostics=False, enable_circuit_breaker=True)
    return w


def _evaluate_weights_frame(
    target_w: pd.DataFrame,
    prices: pd.DataFrame,
    cost_bps: float = DEFAULT_COST_BPS,
    eval_start: str = DEFAULT_EVAL_START,
    oos_start: str = DEFAULT_OOS_START,
) -> dict[str, Any]:
    exec_w = target_w.shift(1).fillna(0.0)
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
    gross_ret = (exec_eval * rets_eval).sum(axis=1)
    net_ret = gross_ret - traded * (float(cost_bps) / 10000.0)
    bench_ret = prices[BENCHMARK_TICKER].pct_change(fill_method=None).loc[eval_ts:].fillna(0.0)
    rf_ret = prices[RISK_FREE_TICKER].pct_change(fill_method=None).loc[eval_ts:].fillna(0.0)
    oos_ts = pd.Timestamp(oos_start)
    full_m = compute_period_metrics(net_ret, bench_ret, rf_ret=rf_ret, turnover=traded)
    oos_m = compute_period_metrics(
        net_ret.loc[oos_ts:],
        bench_ret.loc[oos_ts:],
        rf_ret=rf_ret.loc[oos_ts:],
        turnover=traded.loc[oos_ts:],
    )
    ev = evaluate_criteria(full_m, oos_m, DEFAULT_CRITERIA)
    fa = compute_factor_attribution(net_ret)
    return {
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
        "ann_turnover_pct": full_m.get("ann_turnover_pct", 0.0),
        "alpha_ann_pct": fa.get("alpha_ann_pct", 0.0),
        "beta_mkt": fa.get("beta_mkt", 0.0),
    }


def run_bankruptcy_stress_test(
    prices: pd.DataFrame,
    base_weights: pd.DataFrame,
    params: Optional[dict[str, Any]] = None,
    cost_bps: float = DEFAULT_COST_BPS,
) -> dict[str, Any]:
    """Inject 3 synthetic mid-month bankruptcy spirals + delistings into top-held stocks (2016, 2019, 2023)."""
    shocked = prices.copy()
    stock_cols = [c for c in STOCK_11SECTOR_UNIVERSE if c in shocked.columns]
    targets: list[dict[str, Any]] = []
    decay_curve = [0.84, 0.72, 0.58, 0.42, 0.28, 0.18, 0.11, 0.06]

    for yr in (2016, 2019, 2023):
        sub_w = base_weights.loc[f"{yr}-04-01":f"{yr}-06-30", stock_cols]
        if sub_w.empty or float(sub_w.sum().sum()) <= 0.0:
            continue
        top_t = str(sub_w.mean().idxmax())
        may_days = shocked.loc[f"{yr}-05-05":].index
        if len(may_days) <= len(decay_curve) + 2:
            continue
        d0 = may_days[0]
        p0 = float(shocked.loc[d0, top_t])
        if not math.isfinite(p0) or p0 <= 0.0:
            continue
        for k, mult in enumerate(decay_curve):
            shocked.loc[may_days[k + 1], top_t] = p0 * mult
        shocked.loc[may_days[len(decay_curve) + 1 :], top_t] = np.nan
        targets.append({"year": yr, "ticker": top_t, "sector_id": STOCK_TO_SECTOR_MAP.get(top_t, "tech"), "start_date": d0.strftime("%Y-%m-%d")})

    w_prot, _ = run_clenow_adaptive_engine(shocked, params=params, collect_diagnostics=False, enable_circuit_breaker=True)
    w_noprot, _ = run_clenow_adaptive_engine(shocked, params=params, collect_diagnostics=False, enable_circuit_breaker=False)
    m_prot = _evaluate_weights_frame(w_prot, shocked, cost_bps=cost_bps)
    m_noprot = _evaluate_weights_frame(w_noprot, shocked, cost_bps=cost_bps)

    return {
        "targets": targets,
        "protected": m_prot,
        "unprotected": m_noprot,
        "dd_saved_pct": round(float(m_prot["max_drawdown_pct"]) - float(m_noprot["max_drawdown_pct"]), 2),
        "cagr_saved_pct": round(float(m_prot["cagr_pct"]) - float(m_noprot["cagr_pct"]), 2),
    }


def build_clenow_adaptive_report(
    prices: pd.DataFrame,
    params: Optional[dict[str, Any]] = None,
    cost_bps: float = DEFAULT_COST_BPS,
    include_stress: bool = True,
) -> dict[str, Any]:
    """Assemble full 11-sector comparison, live health snapshots, replacement ledger & stress report."""
    from strategies import strat_stock_clenow_mom_rot

    used_params = dict(DEFAULT_CLENOW_ADAPTIVE_PARAMS)
    if params:
        used_params.update(params)

    w_v2, diag = run_clenow_adaptive_engine(prices, params=used_params, collect_diagnostics=True, enable_circuit_breaker=True)
    v2_metrics = _evaluate_weights_frame(w_v2, prices, cost_bps=cost_bps)

    w_classic = strat_stock_clenow_mom_rot(prices, {"slope_window": 90, "top_k": 5, "target_vol": 0.14})
    classic_metrics = _evaluate_weights_frame(w_classic, prices, cost_bps=cost_bps)

    stress_res = run_bankruptcy_stress_test(prices, w_v2, params=used_params, cost_bps=cost_bps) if include_stress else None

    return sanitize_json(
        {
            "as_of_date": diag["as_of_date"],
            "params": used_params,
            "cost_bps": float(cost_bps),
            "universe_size": len([t for t in STOCK_11SECTOR_UNIVERSE if t in prices.columns]),
            "sector_count": len(GICS_11_SECTORS),
            "comparison": {
                "adaptive_11sector": v2_metrics,
                "classic_22stock": classic_metrics,
            },
            "regime": diag["regime"],
            "status_counts": diag["status_counts"],
            "sectors_summary": diag["sectors_summary"],
            "stock_snapshots": diag["stock_snapshots"],
            "current_holdings": diag["current_holdings"],
            "ready_leaders": diag["ready_leaders"],
            "events": diag["events"],
            "circuit_hits": diag["circuit_hits"],
            "monthly_tracker": diag["monthly_tracker"],
            "protection_events": diag["protection_events"],
            "protection_summary": diag["protection_summary"],
            "stress_test": stress_res,
        }
    )
