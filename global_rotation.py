"""Global Multi-Asset & BTC Max-Sharpe Index Rotation Engine (Strictly Causal, Zero Look-Ahead)."""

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
    GLOBAL_ASSET_LABELS_TH,
    GLOBAL_ROTATION_PILLARS,
    GLOBAL_ROTATION_UNIVERSE,
    RISK_FREE_TICKER,
)
from external_feeds import compute_factor_attribution
from metrics import compute_period_metrics, evaluate_criteria, sanitize_json
from rebalance_tracker import build_monthly_rebalance_ledger, classify_asset_bucket, summarize_protection_events

GLOBAL_OFFENSIVE_ASSETS = ["QQQ", "SPY", "IWM", "EFA", "EEM", "VNQ", "GLD", "DBC"]
GLOBAL_EQUITY_SET = {"QQQ", "SPY", "IWM", "EFA", "EEM"}
GLOBAL_SAFE_HARBORS = ["GLD", "DBC", "IEF", "TLT", "TIP"]
GLOBAL_ALL_RISKY = ["QQQ", "SPY", "IWM", "EFA", "EEM", "VNQ", "GLD", "DBC", "TLT", "IEF", "TIP", "BTCUSD"]

DEFAULT_GLOBAL_ROTATION_PARAMS: dict[str, Any] = {
    "slope_window": 90,
    "top_k": 4,
    "max_equities": 2,
    "target_vol": 0.13,
    "btc_cap": 0.15,
    "btc_vol_budget": 0.055,
    "btc_crash_stop": -0.20,
    "include_btc": True,
}

_PILLAR_META = {p["id"]: p for p in GLOBAL_ROTATION_PILLARS}


def _month_end_mask(index: pd.DatetimeIndex) -> np.ndarray:
    """Boolean mask True on the last available trading day of each calendar month."""
    months = pd.Series(index).dt.to_period("M").values
    mask = np.zeros(len(index), dtype=bool)
    if len(index) > 1:
        mask[:-1] = months[:-1] != months[1:]
    if len(index) > 0:
        mask[-1] = True
    return mask


def run_global_rotation_engine(
    prices: pd.DataFrame,
    params: Optional[dict[str, Any]] = None,
    collect_diagnostics: bool = False,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Run strictly causal multi-asset index + BTC rotation optimizing risk-adjusted Sharpe & Calmar."""
    cfg = dict(DEFAULT_GLOBAL_ROTATION_PARAMS)
    if params:
        cfg.update(params)

    slope_win = max(int(cfg["slope_window"]), 30)
    top_k = max(int(cfg["top_k"]), 2)
    max_equities = max(int(cfg["max_equities"]), 1)
    target_vol = float(cfg["target_vol"])
    btc_cap = max(float(cfg["btc_cap"]), 0.0)
    btc_vol_budget = max(float(cfg["btc_vol_budget"]), 0.0)
    btc_crash_stop = float(cfg["btc_crash_stop"])
    include_btc = bool(cfg["include_btc"]) and btc_cap > 0.0

    avail_all = [a for a in GLOBAL_ALL_RISKY if a in prices.columns]
    off_list = [a for a in GLOBAL_OFFENSIVE_ASSETS if a in prices.columns]
    safe_list = [a for a in GLOBAL_SAFE_HARBORS if a in prices.columns]
    has_btc = include_btc and ("BTCUSD" in prices.columns)

    idx = prices.index
    n_days = len(idx)
    rf_col = RISK_FREE_TICKER if RISK_FREE_TICKER in prices.columns else avail_all[0]

    # Preserve pre-listing NaNs (never forward-fill before first valid price!)
    p_panel = pd.DataFrame(index=idx, columns=avail_all, dtype=float)
    for a in avail_all:
        s = pd.to_numeric(prices[a], errors="coerce").where(lambda x: x > 0.0)
        fv = s.first_valid_index()
        p_panel[a] = s.ffill(limit=5) if fv is not None else np.nan
    shy_s = pd.to_numeric(prices[rf_col], errors="coerce").ffill()

    rets = p_panel.pct_change(fill_method=None)
    vol20 = rets.rolling(20).std() * math.sqrt(252.0)
    vol60 = rets.rolling(60).std() * math.sqrt(252.0)
    sma50 = p_panel.rolling(50).mean()
    sma100 = p_panel.rolling(100).mean()
    sma150 = p_panel.rolling(150).mean()
    sma200 = p_panel.rolling(200).mean()
    valid_obs = pd.DataFrame(
        {a: pd.to_numeric(prices[a], errors="coerce").notna().cumsum() for a in avail_all},
        index=idx,
    )

    r63 = p_panel / p_panel.shift(63) - 1.0
    r126 = p_panel / p_panel.shift(126) - 1.0
    r252 = p_panel / p_panel.shift(252) - 1.0
    shy63 = shy_s / shy_s.shift(63) - 1.0
    shy126 = shy_s / shy_s.shift(126) - 1.0
    log_p = np.log(p_panel.where(p_panel > 0.0))

    x = np.arange(slope_win, dtype=float)
    xm = x - x.mean()
    x_ss = max(float((xm ** 2).sum()), 1e-8)
    mask_m = _month_end_mask(idx)

    cols = list(dict.fromkeys(avail_all + [rf_col]))
    w = pd.DataFrame(0.0, index=idx, columns=cols, dtype=float)
    cur = pd.Series(0.0, index=cols, dtype=float)
    cur[rf_col] = 1.0

    btc_guard_hits: list[dict[str, Any]] = []
    rotation_history: list[dict[str, Any]] = []
    protection_events: list[dict[str, Any]] = []
    eval_ts_dt = pd.Timestamp(DEFAULT_EVAL_START)

    def _clenow_score(ticker: str, row_idx: int) -> Optional[float]:
        if row_idx - slope_win + 1 < 0:
            return None
        y = log_p[ticker].iloc[row_idx - slope_win + 1 : row_idx + 1].to_numpy(dtype=float)
        if not np.all(np.isfinite(y)):
            return None
        ym = y - y.mean()
        sl = float((xm * ym).sum() / x_ss)
        y_ss = float((ym ** 2).sum())
        r2 = ((sl ** 2) * x_ss / y_ss) if y_ss > 1e-12 else 0.0
        ann_sl = math.exp(float(np.clip(sl * 252.0, -3.5, 3.5))) - 1.0
        sc = ann_sl * max(0.0, min(1.0, r2))
        return sc if math.isfinite(sc) else None

    for i in range(n_days):
        # 1. Daily Causal BTC Tail-Crash Circuit Breaker
        if has_btc and i >= 260 and float(cur["BTCUSD"]) > 0.005 and pd.notna(p_panel["BTCUSD"].iloc[i]):
            bp = float(p_panel["BTCUSD"].iloc[i])
            bpk = float(p_panel["BTCUSD"].iloc[max(0, i - 20) : i + 1].max())
            dd20 = bp / max(bpk, 1e-8) - 1.0
            if dd20 <= btc_crash_stop:
                saved_wt = float(cur["BTCUSD"])
                gross_before = round(float(cur[avail_all].abs().sum()) * 100.0, 1)
                shy_before = round(float(cur[rf_col]) * 100.0, 1)
                cur[rf_col] += saved_wt
                cur["BTCUSD"] = 0.0
                if collect_diagnostics:
                    d_str = idx[i].strftime("%Y-%m-%d")
                    btc_guard_hits.append(
                        {
                            "date": d_str,
                            "dd20_pct": round(dd20 * 100.0, 1),
                            "weight_exited_pct": round(saved_wt * 100.0, 1),
                        }
                    )
                    if idx[i] >= eval_ts_dt and saved_wt >= 0.005:
                        gross_after = round(float(cur[avail_all].abs().sum()) * 100.0, 1)
                        shy_after = round(float(cur[rf_col]) * 100.0, 1)
                        protection_events.append(
                            {
                                "date": d_str,
                                "year": int(idx[i].year),
                                "event_type": "BTC_CRASH_STOP",
                                "badge_th": "🛑 BTC CRASH GUARD (-20%)",
                                "severity": "high",
                                "live_dd_pct": round(dd20 * 100.0, 1),
                                "prev_mult": 1.0,
                                "new_mult": 0.0,
                                "trigger_metric_th": f"BTC ร่วง {dd20*100:.1f}% จาก 20d Peak (เกณฑ์ {btc_crash_stop*100:.0f}%)",
                                "gross_before_pct": gross_before,
                                "gross_after_pct": gross_after,
                                "shy_before_pct": shy_before,
                                "shy_after_pct": shy_after,
                                "assets_cut": [
                                    {
                                        "ticker": "BTCUSD",
                                        "bucket": "btc",
                                        "before_pct": round(saved_wt * 100.0, 1),
                                        "after_pct": 0.0,
                                        "delta_pct": round(-saved_wt * 100.0, 1),
                                    }
                                ],
                                "destination_th": "ตัด BTC กลางเดือน โยกเข้า SHY ทันที",
                            }
                        )

        # 2. Month-End Multi-Asset Offensive + BTC Overlay + Safe-Harbor Cascade
        if i >= max(260, slope_win + 5) and mask_m[i]:
            cands: list[tuple[str, float, float]] = []
            for a in off_list:
                if int(valid_obs[a].iloc[i]) < 252 or pd.isna(p_panel[a].iloc[i]):
                    continue
                pf = float(p_panel[a].iloc[i])
                s50 = float(sma50[a].iloc[i]) if pd.notna(sma50[a].iloc[i]) else pf
                s100 = float(sma100[a].iloc[i]) if pd.notna(sma100[a].iloc[i]) else pf
                s200 = float(sma200[a].iloc[i]) if pd.notna(sma200[a].iloc[i]) else pf
                ex126 = float(r126[a].iloc[i] - shy126.iloc[i]) if pd.notna(r126[a].iloc[i]) else -1.0
                if not (pf > s100 and (pf > s200 or s50 > s200) and ex126 > 0.0):
                    continue
                sc = _clenow_score(a, i)
                if sc is not None and sc > 0.0:
                    vv20 = max(float(vol20[a].iloc[i]) if pd.notna(vol20[a].iloc[i]) else 0.16, 0.08)
                    cands.append((a, sc, vv20))

            cands.sort(key=lambda z: z[1], reverse=True)
            sel: list[tuple[str, float, float]] = []
            eq_cnt = 0
            for item in cands:
                is_eq = item[0] in GLOBAL_EQUITY_SET
                if is_eq and eq_cnt >= max_equities:
                    continue
                sel.append(item)
                if is_eq:
                    eq_cnt += 1
                if len(sel) >= top_k:
                    break

            raw = pd.Series(0.0, index=cols, dtype=float)
            off_frac = min(1.0, len(sel) / float(top_k))

            # Dedicated BTC Convexity Sleeve when BTC confirms multi-horizon uptrend
            btc_alloc = 0.0
            if has_btc and int(valid_obs["BTCUSD"].iloc[i]) >= 252 and pd.notna(p_panel["BTCUSD"].iloc[i]):
                bp = float(p_panel["BTCUSD"].iloc[i])
                s100_b = float(sma100["BTCUSD"].iloc[i]) if pd.notna(sma100["BTCUSD"].iloc[i]) else bp + 1.0
                s200_b = float(sma200["BTCUSD"].iloc[i]) if pd.notna(sma200["BTCUSD"].iloc[i]) else bp + 1.0
                ex63_b = float(r63["BTCUSD"].iloc[i] - shy63.iloc[i]) if pd.notna(r63["BTCUSD"].iloc[i]) else -1.0
                ex126_b = float(r126["BTCUSD"].iloc[i] - shy126.iloc[i]) if pd.notna(r126["BTCUSD"].iloc[i]) else -1.0
                if bp > s100_b and bp > s200_b and ex63_b > 0.0 and ex126_b > 0.0:
                    bvol = max(float(vol60["BTCUSD"].iloc[i]) if pd.notna(vol60["BTCUSD"].iloc[i]) else 0.60, 0.30)
                    btc_alloc = min(btc_cap, btc_vol_budget / bvol)

            # Correlation-Adjusted Inverse-Vol Weighting across selected offensive leaders
            if sel:
                sel_names = [z[0] for z in sel]
                inv_v = np.array([1.0 / z[2] for z in sel], dtype=float)
                if len(sel_names) >= 2:
                    h126 = rets[sel_names].iloc[max(0, i - 125) : i + 1].dropna()
                    if len(h126) >= 40:
                        corr = h126.corr().fillna(0.0).to_numpy(dtype=float, copy=True)
                        np.fill_diagonal(corr, 1.0)
                        avg_pos_c = np.maximum(corr, 0.0).mean(axis=1)
                        inv_v = inv_v / np.maximum(avg_pos_c, 0.30)
                wts = inv_v / inv_v.sum()
                avail_off = max(0.0, off_frac * (1.0 - btc_alloc))
                for a, wt in zip(sel_names, wts * avail_off):
                    raw[a] = float(wt)

            if btc_alloc > 0.0:
                raw["BTCUSD"] += btc_alloc

            # Unfilled offensive budget cascades into top trending Safe Harbors (GLD/DBC/IEF/TLT/TIP) + SHY
            rem = max(0.0, 1.0 - float(raw[avail_all].sum()))
            if rem > 0.01:
                sh_cands: list[tuple[str, float, float]] = []
                for sa in safe_list:
                    if raw[sa] > 0.01 or pd.isna(p_panel[sa].iloc[i]):
                        continue
                    pf = float(p_panel[sa].iloc[i])
                    s150 = float(sma150[sa].iloc[i]) if pd.notna(sma150[sa].iloc[i]) else pf + 1.0
                    ex126 = float(r126[sa].iloc[i] - shy126.iloc[i]) if pd.notna(r126[sa].iloc[i]) else -1.0
                    vv = max(float(vol60[sa].iloc[i]) if pd.notna(vol60[sa].iloc[i]) else 0.12, 0.05)
                    if pf > s150 and ex126 > 0.0:
                        sh_cands.append((sa, ex126 / vv, vv))
                sh_cands.sort(key=lambda z: z[1], reverse=True)
                sh_cands = sh_cands[:2]
                if sh_cands:
                    ivs = np.array([1.0 / z[2] for z in sh_cands], dtype=float)
                    ivs = ivs / ivs.sum()
                    for (sa, _, _), fw in zip(sh_cands, ivs):
                        raw[sa] += rem * 0.75 * float(fw)

            # Portfolio Volatility Targeting (causal max(vol20, vol60), zero leverage)
            prev_cur = cur.copy()
            pre_scale_raw = raw.copy()
            applied_scale = 1.0
            applied_pvol = 0.0
            act = [a for a in avail_all if raw[a] > 1e-6]
            if act:
                wv = raw[act].to_numpy(dtype=float)
                h60 = rets[act].iloc[max(0, i - 59) : i + 1].fillna(0.0)
                h20 = rets[act].iloc[max(0, i - 19) : i + 1].fillna(0.0)
                pv60 = float((h60.to_numpy(dtype=float) @ wv).std() * math.sqrt(252.0)) if len(h60) >= 20 else target_vol
                pv20 = float((h20.to_numpy(dtype=float) @ wv).std() * math.sqrt(252.0)) if len(h20) >= 15 else pv60
                pvol = max(pv60, pv20)
                scale = float(np.clip(target_vol / max(pvol, 0.04), 0.30, 1.0))
                applied_scale = scale
                applied_pvol = pvol
                for a in act:
                    raw[a] *= scale
                if has_btc and raw["BTCUSD"] > btc_cap:
                    raw["BTCUSD"] = btc_cap

            raw[rf_col] = max(0.0, 1.0 - float(raw[avail_all].sum()))
            cur = raw

            if collect_diagnostics and idx[i] >= eval_ts_dt:
                d_str = idx[i].strftime("%Y-%m-%d")
                yr_int = int(idx[i].year)
                gross_before = round(float(prev_cur[avail_all].abs().sum()) * 100.0, 1)
                gross_after = round(float(cur[avail_all].abs().sum()) * 100.0, 1)
                shy_before = round(float(prev_cur[rf_col]) * 100.0, 1)
                shy_after = round(float(cur[rf_col]) * 100.0, 1)

                if applied_scale < 0.85:
                    vol_cuts = []
                    for a in act:
                        b_p = round(float(pre_scale_raw[a]) * 100.0, 1)
                        a_p = round(float(raw[a]) * 100.0, 1)
                        d_p = round(a_p - b_p, 1)
                        if d_p <= -0.5:
                            vol_cuts.append(
                                {
                                    "ticker": a,
                                    "bucket": classify_asset_bucket(a)[0],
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
                                "gross_before_pct": round(float(pre_scale_raw[avail_all].sum()) * 100.0, 1),
                                "gross_after_pct": gross_after,
                                "shy_before_pct": round(max(0.0, 1.0 - float(pre_scale_raw[avail_all].sum())) * 100.0, 1),
                                "shy_after_pct": shy_after,
                                "assets_cut": vol_cuts,
                                "destination_th": f"ลดขนาดพอร์ตเข้า SHY ({shy_after:.1f}%)",
                            }
                        )

                exited = [
                    a
                    for a in (off_list + (["BTCUSD"] if has_btc else []))
                    if float(prev_cur.get(a, 0.0)) >= 0.03 and float(cur.get(a, 0.0)) < 0.005
                ]
                if len(sel) <= 1 and exited:
                    casc_cuts = [
                        {
                            "ticker": a,
                            "bucket": classify_asset_bucket(a)[0],
                            "before_pct": round(float(prev_cur[a]) * 100.0, 1),
                            "after_pct": 0.0,
                            "delta_pct": round(-float(prev_cur[a]) * 100.0, 1),
                        }
                        for a in exited
                    ]
                    casc_cuts.sort(key=lambda z: z["delta_pct"])
                    sh_dest = [
                        f"{sa} {float(cur[sa])*100:.0f}%"
                        for sa in safe_list
                        if float(cur.get(sa, 0.0)) >= 0.03
                    ]
                    dest_label = f"โยกเข้า {', '.join(sh_dest)} + SHY {shy_after:.0f}%" if sh_dest else f"พักเงินสด SHY {shy_after:.1f}%"
                    protection_events.append(
                        {
                            "date": d_str,
                            "year": yr_int,
                            "event_type": "DEFENSIVE_CASCADE",
                            "badge_th": "🛡️ RISK-OFF CASCADE",
                            "severity": "high",
                            "live_dd_pct": None,
                            "prev_mult": 1.0,
                            "new_mult": round(len(sel) / float(top_k), 2),
                            "trigger_metric_th": f"ดัชนีเชิงรุกหลุดเทรนด์ (ผ่านเกณฑ์ {len(sel)}/{top_k} ตัว)",
                            "gross_before_pct": gross_before,
                            "gross_after_pct": gross_after,
                            "shy_before_pct": shy_before,
                            "shy_after_pct": shy_after,
                            "assets_cut": casc_cuts,
                            "destination_th": dest_label,
                        }
                    )

            if collect_diagnostics:
                top_pos = [
                    {"ticker": a, "weight_pct": round(float(cur[a]) * 100.0, 1)}
                    for a in cols
                    if float(cur[a]) >= 0.02
                ]
                top_pos.sort(key=lambda z: z["weight_pct"], reverse=True)
                rotation_history.append(
                    {
                        "date": idx[i].strftime("%Y-%m-%d"),
                        "offensive_count": len(sel),
                        "btc_active": bool(cur.get("BTCUSD", 0.0) >= 0.005),
                        "allocations": top_pos,
                    }
                )

        w.iloc[i] = cur

    diagnostics: dict[str, Any] = {}
    if collect_diagnostics and n_days > 0:
        last_i = n_days - 1
        scoreboard: list[dict[str, Any]] = []
        for ticker in GLOBAL_ROTATION_UNIVERSE:
            if ticker not in prices.columns:
                continue
            label_th, pillar_id = GLOBAL_ASSET_LABELS_TH.get(ticker, (ticker, "us_equity"))
            p_meta = _PILLAR_META.get(pillar_id, {"name_en": "Cash / T-Bills", "name_th": "เงินสด/พันธบัตรสั้น", "color": "#94a3b8"})
            px_s = pd.to_numeric(prices[ticker], errors="coerce").dropna()
            pf = float(px_s.iloc[-1]) if len(px_s) else 0.0
            if ticker == rf_col:
                r63_v = float(shy63.iloc[last_i]) * 100.0 if pd.notna(shy63.iloc[last_i]) else 0.0
                r126_v = float(shy126.iloc[last_i]) * 100.0 if pd.notna(shy126.iloc[last_i]) else 0.0
                r252_v = float((shy_s.iloc[last_i] / shy_s.iloc[max(0, last_i - 252)] - 1.0) * 100.0) if last_i >= 252 else 0.0
                vs_s200 = 0.0
                sc_v = None
                vol60_v = float(shy_s.pct_change().rolling(60).std().iloc[last_i] * math.sqrt(252.0) * 100.0) if last_i >= 60 else 0.8
                st_label = "SAFE_CASH"
            else:
                r63_v = float(r63[ticker].iloc[last_i] * 100.0) if (ticker in r63 and pd.notna(r63[ticker].iloc[last_i])) else 0.0
                r126_v = float(r126[ticker].iloc[last_i] * 100.0) if (ticker in r126 and pd.notna(r126[ticker].iloc[last_i])) else 0.0
                r252_v = float(r252[ticker].iloc[last_i] * 100.0) if (ticker in r252 and pd.notna(r252[ticker].iloc[last_i])) else 0.0
                s200_v = float(sma200[ticker].iloc[last_i]) if (ticker in sma200 and pd.notna(sma200[ticker].iloc[last_i])) else pf
                vs_s200 = (pf / s200_v - 1.0) * 100.0 if (pf > 0 and s200_v > 0) else 0.0
                sc_v = _clenow_score(ticker, last_i) if ticker in log_p else None
                vol60_v = float(vol60[ticker].iloc[last_i] * 100.0) if (ticker in vol60 and pd.notna(vol60[ticker].iloc[last_i])) else 0.0
                wt_now = float(w.iloc[last_i].get(ticker, 0.0))
                if wt_now >= 0.005:
                    st_label = "HELD"
                elif vs_s200 > 0 and r126_v > float(shy126.iloc[last_i] * 100.0):
                    st_label = "ELIGIBLE"
                else:
                    st_label = "DEFENSIVE_OUT"

            scoreboard.append(
                {
                    "ticker": ticker,
                    "label_th": label_th,
                    "pillar_id": pillar_id,
                    "pillar_name_th": p_meta.get("name_th", ""),
                    "pillar_color": p_meta.get("color", "#94a3b8"),
                    "price": round(pf, 2),
                    "ret_3m_pct": round(r63_v, 1),
                    "ret_6m_pct": round(r126_v, 1),
                    "ret_12m_pct": round(r252_v, 1),
                    "vs_sma200_pct": round(vs_s200, 1),
                    "clenow_score": round(float(sc_v), 3) if sc_v is not None else None,
                    "vol_60d_pct": round(vol60_v, 1),
                    "weight_pct": round(float(w.iloc[last_i].get(ticker, 0.0)) * 100.0, 1),
                    "status": st_label,
                }
            )
        scoreboard.sort(key=lambda r: (r["weight_pct"], r["clenow_score"] or -9.0), reverse=True)

        current_holdings = [
            {"ticker": r["ticker"], "label_th": r["label_th"], "weight_pct": r["weight_pct"], "color": r["pillar_color"]}
            for r in scoreboard
            if r["weight_pct"] >= 0.5
        ]

        protection_events.sort(key=lambda e: e["date"], reverse=True)
        monthly_tracker = build_monthly_rebalance_ledger(w, eval_start=DEFAULT_EVAL_START)
        prot_summary = summarize_protection_events(protection_events)

        diagnostics = {
            "as_of_date": idx[last_i].strftime("%Y-%m-%d"),
            "scoreboard": scoreboard,
            "current_holdings": current_holdings,
            "rotation_history": list(reversed(rotation_history[-12:])),
            "btc_guard_hits": list(reversed(btc_guard_hits)),
            "monthly_tracker": monthly_tracker,
            "protection_events": protection_events,
            "protection_summary": prot_summary,
        }

    return w, diagnostics


def strat_global_multi_asset_btc_rot(prices: pd.DataFrame, params: dict[str, Any]) -> pd.DataFrame:
    """Strictly causal Global Multi-Asset Index & BTC Max-Sharpe Rotation strategy."""
    w, _ = run_global_rotation_engine(prices, params=params, collect_diagnostics=False)
    return w


def _eval_portfolio_series(
    target_w: pd.DataFrame,
    prices: pd.DataFrame,
    cost_bps: float = DEFAULT_COST_BPS,
    eval_start: str = DEFAULT_EVAL_START,
    oos_start: str = DEFAULT_OOS_START,
) -> tuple[pd.Series, pd.DataFrame, dict[str, Any]]:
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
    r22 = net_ret.loc["2022-01-01":"2022-12-31"]
    y22 = float(((1.0 + r22).prod() - 1.0) * 100.0) if len(r22) > 0 else 0.0
    summary = {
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
        "ret_2022_pct": round(y22, 1),
    }
    return net_ret, exec_eval * rets_eval, summary


def build_global_rotation_report(
    prices: pd.DataFrame,
    params: Optional[dict[str, Any]] = None,
    cost_bps: float = DEFAULT_COST_BPS,
) -> dict[str, Any]:
    """Assemble benchmark comparison, 13-asset live scoreboard, PnL attribution & 12m rotation ledger."""
    used_params = dict(DEFAULT_GLOBAL_ROTATION_PARAMS)
    if params:
        used_params.update(params)

    w_active, diag = run_global_rotation_engine(prices, params=used_params, collect_diagnostics=True)
    net_active, daily_contrib, m_active = _eval_portfolio_series(w_active, prices, cost_bps=cost_bps)

    no_btc_params = dict(used_params, include_btc=False)
    w_nobtc, _ = run_global_rotation_engine(prices, params=no_btc_params, collect_diagnostics=False)
    _, _, m_nobtc = _eval_portfolio_series(w_nobtc, prices, cost_bps=cost_bps)

    # Benchmarks: Strategy, No-BTC, 60/40 (SPY/IEF), and Individual Global Indices (cost=0 for Buy&Hold ETFs)
    benchmarks: list[dict[str, Any]] = [
        {"id": "global_btc_rot", "label": "Global + BTC Rotation (แนะนำ)", **m_active},
        {"id": "global_no_btc", "label": "Global Rotation (ไม่ใส่ BTC)", **m_nobtc},
    ]

    eval_ts = net_active.index[0]
    oos_ts = pd.Timestamp(DEFAULT_OOS_START)
    bench_spy = prices[BENCHMARK_TICKER].pct_change(fill_method=None).loc[eval_ts:].fillna(0.0)
    rf_shy = prices[RISK_FREE_TICKER].pct_change(fill_method=None).loc[eval_ts:].fillna(0.0)

    # Traditional 60/40 SPY + IEF portfolio
    if "SPY" in prices.columns and "IEF" in prices.columns:
        r6040 = (0.60 * prices["SPY"].pct_change().fillna(0.0) + 0.40 * prices["IEF"].pct_change().fillna(0.0)).loc[eval_ts:]
        fm = compute_period_metrics(r6040, bench_spy, rf_ret=rf_shy)
        om = compute_period_metrics(r6040.loc[oos_ts:], bench_spy.loc[oos_ts:], rf_ret=rf_shy.loc[oos_ts:])
        r22 = r6040.loc["2022-01-01":"2022-12-31"]
        benchmarks.append(
            {
                "id": "60_40",
                "label": "พอร์ต 60/40 (SPY+IEF)",
                "passed": False,
                "grade": "B",
                "cagr_pct": fm["cagr_pct"],
                "sharpe": fm["sharpe"],
                "oos_sharpe": om["sharpe"],
                "max_drawdown_pct": fm["max_drawdown_pct"],
                "calmar": fm["calmar"],
                "ann_vol_pct": fm["ann_vol_pct"],
                "ret_2022_pct": round(float(((1.0 + r22).prod() - 1.0) * 100.0), 1),
            }
        )

    for bsym, blabel in [
        ("SPY", "S&P 500 (SPY)"),
        ("QQQ", "Nasdaq-100 (QQQ)"),
        ("EFA", "Global Developed (EFA)"),
        ("EEM", "Emerging Mkts (EEM)"),
        ("TLT", "20Y+ Treasury (TLT)"),
        ("GLD", "Gold (GLD)"),
        ("VNQ", "Real Estate (VNQ)"),
        ("DBC", "Commodities (DBC)"),
    ]:
        if bsym not in prices.columns:
            continue
        br = prices[bsym].pct_change(fill_method=None).loc[eval_ts:].fillna(0.0)
        fm = compute_period_metrics(br, bench_spy, rf_ret=rf_shy)
        om = compute_period_metrics(br.loc[oos_ts:], bench_spy.loc[oos_ts:], rf_ret=rf_shy.loc[oos_ts:])
        ev = evaluate_criteria(fm, om, DEFAULT_CRITERIA)
        r22 = br.loc["2022-01-01":"2022-12-31"]
        benchmarks.append(
            {
                "id": bsym,
                "label": blabel,
                "passed": bool(ev["passed"]),
                "grade": ev["grade"],
                "cagr_pct": fm["cagr_pct"],
                "sharpe": fm["sharpe"],
                "oos_sharpe": om["sharpe"],
                "max_drawdown_pct": fm["max_drawdown_pct"],
                "calmar": fm["calmar"],
                "ann_vol_pct": fm["ann_vol_pct"],
                "ret_2022_pct": round(float(((1.0 + r22).prod() - 1.0) * 100.0), 1),
            }
        )

    # Per-asset Gross PnL attribution & average weight (2012-present)
    exec_eval = w_active.shift(1).fillna(0.0).loc[eval_ts:]
    gross_sum = (daily_contrib.sum() * 100.0).to_dict()
    avg_w_map = (exec_eval.mean() * 100.0).to_dict()
    act_days_map = ((exec_eval > 0.005).mean() * 100.0).to_dict()

    attribution: list[dict[str, Any]] = []
    for ticker in GLOBAL_ROTATION_UNIVERSE:
        if ticker not in exec_eval.columns:
            continue
        label_th, pillar_id = GLOBAL_ASSET_LABELS_TH.get(ticker, (ticker, "us_equity"))
        p_meta = _PILLAR_META.get(pillar_id, {"color": "#94a3b8"})
        attribution.append(
            {
                "ticker": ticker,
                "label_th": label_th,
                "color": p_meta.get("color", "#94a3b8"),
                "gross_pnl_pct": round(float(gross_sum.get(ticker, 0.0)), 1),
                "avg_weight_pct": round(float(avg_w_map.get(ticker, 0.0)), 1),
                "active_days_pct": round(float(act_days_map.get(ticker, 0.0)), 1),
            }
        )
    attribution.sort(key=lambda r: r["gross_pnl_pct"], reverse=True)

    return sanitize_json(
        {
            "as_of_date": diag["as_of_date"],
            "params": used_params,
            "cost_bps": float(cost_bps),
            "pillars": GLOBAL_ROTATION_PILLARS,
            "comparison": {
                "with_btc": m_active,
                "without_btc": m_nobtc,
                "btc_cagr_boost_pct": round(float(m_active["cagr_pct"]) - float(m_nobtc["cagr_pct"]), 2),
                "btc_sharpe_boost": round(float(m_active["sharpe"]) - float(m_nobtc["sharpe"]), 2),
                "btc_calmar_boost": round(float(m_active["calmar"]) - float(m_nobtc["calmar"]), 2),
            },
            "benchmarks": benchmarks,
            "attribution": attribution,
            "scoreboard": diag["scoreboard"],
            "current_holdings": diag["current_holdings"],
            "rotation_history": diag["rotation_history"],
            "btc_guard_hits": diag["btc_guard_hits"],
            "monthly_tracker": diag["monthly_tracker"],
            "protection_events": diag["protection_events"],
            "protection_summary": diag["protection_summary"],
        }
    )
