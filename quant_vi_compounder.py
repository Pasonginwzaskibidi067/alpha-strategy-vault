"""Quantitative Value Investing (Quant VI) Engine & Financial-Statement Compounder."""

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
    GICS_11_SECTOR_MAP,
    RISK_FREE_TICKER,
    STOCK_11SECTOR_UNIVERSE,
    STOCK_TO_SECTOR_MAP,
)
from external_feeds import compute_factor_attribution
from metrics import compute_period_metrics, evaluate_criteria, sanitize_json
from rebalance_tracker import build_monthly_rebalance_ledger, classify_asset_bucket, summarize_protection_events
import sec_fundamentals as sf

QUANT_VI_UNIVERSE = list(dict.fromkeys(list(STOCK_11SECTOR_UNIVERSE) + ["SPY", "GLD", "SHY"]))

QUALITY_VI_DEFAULT_PARAMS: dict[str, Any] = {
    "top_k": 10,
    "max_per_sector": 2,
    "w_val": 0.30,
    "w_qual": 0.35,
    "w_fscore": 0.20,
    "w_fortress": 0.15,
    "min_f_score": 5.5,
    "min_z_score": 1.8,
    "trend_filter": False,
    "use_regime_shield": True,
    "target_vol": 0.18,
    "max_stock_weight": 0.16,
    "stock_crash_stop": -0.20,
    "dd_brake_1": -0.14,
    "dd_brake_2": -0.20,
    "dd_brake_3": -0.26,
    "rolling_peak_win": 252,
}

MAGIC_VI_DEFAULT_PARAMS: dict[str, Any] = {
    "top_k": 10,
    "max_per_sector": 2,
    "w_val": 0.35,
    "w_qual": 0.40,
    "w_fscore": 0.15,
    "w_fortress": 0.10,
    "min_f_score": 5.0,
    "min_z_score": 1.8,
    "trend_filter": False,
    "use_regime_shield": False,
    "target_vol": 0.18,
    "max_stock_weight": 0.16,
    "stock_crash_stop": -0.22,
    "dd_brake_1": -0.16,
    "dd_brake_2": -0.24,
    "dd_brake_3": -0.30,
    "rolling_peak_win": 504,
}

DEEP_VI_DEFAULT_PARAMS: dict[str, Any] = {
    "top_k": 12,
    "max_per_sector": 2,
    "w_val": 0.45,
    "w_qual": 0.20,
    "w_fscore": 0.20,
    "w_fortress": 0.15,
    "min_f_score": 6.0,
    "min_z_score": 1.8,
    "trend_filter": False,
    "use_regime_shield": False,
    "target_vol": 0.18,
    "max_stock_weight": 0.15,
    "stock_crash_stop": -0.22,
    "dd_brake_1": -0.16,
    "dd_brake_2": -0.24,
    "dd_brake_3": -0.30,
    "rolling_peak_win": 504,
}

CONCENTRATED_VI_DEFAULT_PARAMS: dict[str, Any] = {
    "top_k": 6,
    "max_per_sector": 2,
    "w_val": 0.20,
    "w_qual": 0.45,
    "w_fscore": 0.20,
    "w_fortress": 0.15,
    "min_f_score": 6.0,
    "min_z_score": 2.2,
    "trend_filter": True,
    "use_regime_shield": True,
    "target_vol": 0.20,
    "max_stock_weight": 0.22,
    "stock_crash_stop": -0.18,
    "dd_brake_1": -0.12,
    "dd_brake_2": -0.18,
    "dd_brake_3": -0.24,
    "rolling_peak_win": 504,
}

VI_PRESETS: list[tuple[str, str, str, dict[str, Any]]] = [
    (
        "vi_deep_value",
        "Deep Value + Piotroski F≥6",
        "เน้นหุ้นถูกสุด (Graham EY+FCF) + งบผ่าน F-Score ≥ 6",
        DEEP_VI_DEFAULT_PARAMS,
    ),
    (
        "vi_magic_formula",
        "Magic Formula 2.0 (EY+ROIC+GP/A)",
        "สูตร Joel Greenblatt + Novy-Marx Quality Profitability",
        MAGIC_VI_DEFAULT_PARAMS,
    ),
    (
        "vi_quality_compounder",
        "Quant VI Quality-Value 1.0x (Core)",
        "รุ่นเรือธง 1.0x เงินสด + Value-Trend + Regime Shield",
        QUALITY_VI_DEFAULT_PARAMS,
    ),
    (
        "vi_concentrated_moat",
        "Concentrated Buffett Moat Top-6",
        "เน้น 6 หุ้น Moat กำไรต่อทุนสูงสุด (Z ≥ 2.2 • F ≥ 6)",
        CONCENTRATED_VI_DEFAULT_PARAMS,
    ),
]


def _pct_rank(vals: list[float]) -> list[float]:
    if not vals:
        return []
    s = pd.Series(vals, dtype=float)
    r = s.rank(method="average", pct=True).fillna(0.5) * 100.0
    return [float(x) for x in r]


def _score_universe_at_date(
    idx_fund: dict[str, list[dict[str, Any]]],
    unadj_df: pd.DataFrame,
    prices: pd.DataFrame,
    stocks: list[str],
    day_idx: int,
    px_mat: np.ndarray,
    col_to_i: dict[str, int],
    s200_mat: np.ndarray,
    v60_mat: np.ndarray,
    ret6m_mat: np.ndarray,
    cfg: dict[str, Any],
) -> list[dict[str, Any]]:
    """Evaluate all stocks causally on day_idx using point-in-time SEC filings <= dt."""
    dt = prices.index[day_idx]
    dt_str = dt.strftime("%Y-%m-%d")
    unadj_row = None
    if unadj_df is not None and not unadj_df.empty:
        pos = unadj_df.index.searchsorted(dt, side="right") - 1
        if pos >= 0:
            unadj_row = unadj_df.iloc[pos]

    raw_rows: list[dict[str, Any]] = []
    for sym in stocks:
        j = col_to_i[sym]
        tot_px = float(px_mat[day_idx, j])
        if not math.isfinite(tot_px) or tot_px <= 0.0:
            continue
        u_px = tot_px
        if unadj_row is not None and sym in unadj_row.index:
            v_u = unadj_row[sym]
            if pd.notna(v_u) and float(v_u) > 0.0:
                u_px = float(v_u)
        m = sf.compute_vi_metrics_for_ticker(sym, idx_fund.get(sym, []), u_px, dt_str)
        if m is None:
            continue

        s200 = float(s200_mat[day_idx, j])
        v60 = float(v60_mat[day_idx, j])
        r6m = float(ret6m_mat[day_idx, j])
        above_sma200 = bool(math.isfinite(s200) and tot_px >= s200)
        m["above_sma200"] = above_sma200
        m["vol_60d"] = v60 if (math.isfinite(v60) and v60 > 0.05) else 0.25
        m["ret_6m"] = r6m if math.isfinite(r6m) else 0.0
        raw_rows.append(m)

    if not raw_rows:
        return []

    ey_r = _pct_rank([r["ey"] for r in raw_rows])
    fcf_r = _pct_rank([r["fcf_yield"] for r in raw_rows])
    bm_r = _pct_rank([r["bm"] for r in raw_rows])
    roic_r = _pct_rank([r["roic"] for r in raw_rows])
    gpa_r = _pct_rank([r["gpa"] for r in raw_rows])
    opm_r = _pct_rank([r["op_margin"] for r in raw_rows])
    acc_r = _pct_rank([-r["accruals"] for r in raw_rows])
    z_r = _pct_rank([r["altman_z"] for r in raw_rows])
    bb_r = _pct_rank([r["buyback_yield"] for r in raw_rows])
    lev_r = _pct_rank([-r["debt_ratio"] for r in raw_rows])

    wv = max(float(cfg.get("w_val", 0.25)), 0.0)
    wq = max(float(cfg.get("w_qual", 0.35)), 0.0)
    wf = max(float(cfg.get("w_fscore", 0.20)), 0.0)
    ws = max(float(cfg.get("w_fortress", 0.20)), 0.0)
    w_tot = max(wv + wq + wf + ws, 1e-6)

    min_f = float(cfg.get("min_f_score", 5.5))
    min_z = float(cfg.get("min_z_score", 1.8))
    trend_filter = bool(cfg.get("trend_filter", True))

    for k, m in enumerate(raw_rows):
        val_sc = 0.45 * ey_r[k] + 0.40 * fcf_r[k] + 0.15 * bm_r[k]
        qual_sc = 0.45 * roic_r[k] + 0.35 * gpa_r[k] + 0.20 * opm_r[k]
        f_sc = 0.70 * min(m["f_score"] / 9.0 * 100.0, 100.0) + 0.30 * acc_r[k]
        fort_sc = 0.50 * z_r[k] + 0.30 * bb_r[k] + 0.20 * lev_r[k]
        vi_score = (wv * val_sc + wq * qual_sc + wf * f_sc + ws * fort_sc) / w_tot

        reasons: list[str] = []
        if m["f_score"] < min_f:
            reasons.append(f"F-Score {m['f_score']:.1f} < {min_f:.1f}")
        if (not m["is_fin"]) and m["altman_z"] < min_z:
            reasons.append(f"Altman Z {m['altman_z']:.2f} < {min_z:.1f} (เสี่ยงหนี้)")
        if m["roic"] <= 0.0:
            reasons.append("ROIC ≤ 0%")
        if m["cfo"] <= 0.0:
            reasons.append("CFO ติดลบ")
        if trend_filter and ((not m["above_sma200"] and m["ret_6m"] < -0.05) or m["ret_6m"] < -0.25):
            reasons.append("ขาลง (< SMA200)")

        m["val_score"] = round(val_sc, 1)
        m["qual_score"] = round(qual_sc, 1)
        m["fscore_score"] = round(f_sc, 1)
        m["fortress_score"] = round(fort_sc, 1)
        m["vi_score"] = round(vi_score, 1)
        m["eligible"] = len(reasons) == 0
        m["reject_reasons"] = reasons
        sec_info = GICS_11_SECTOR_MAP.get(m["sector_id"], {})
        m["sector_th"] = sec_info.get("name_th", m["sector_id"])
        m["sector_color"] = sec_info.get("color", "#38bdf8")

    raw_rows.sort(key=lambda r: (1 if r["eligible"] else 0, r["vi_score"]), reverse=True)
    return raw_rows


def run_quant_vi_engine(
    prices: pd.DataFrame,
    params: Optional[dict[str, Any]] = None,
    collect_diagnostics: bool = False,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Run strictly causal Monthly-Rebalanced Quant VI compounder with 3-tier anti-ruin DD brake."""
    cfg = dict(QUALITY_VI_DEFAULT_PARAMS)
    if params:
        cfg.update(params)

    top_k = max(int(cfg["top_k"]), 3)
    max_per_sec = max(int(cfg["max_per_sector"]), 1)
    use_shield = bool(cfg.get("use_regime_shield", True))
    target_vol = max(float(cfg["target_vol"]), 0.08)
    max_stk_w = min(max(float(cfg["max_stock_weight"]), 0.08), 0.35)
    crash_stop = float(cfg.get("stock_crash_stop", -0.18))
    dd1 = float(cfg.get("dd_brake_1", -0.10))
    dd2 = float(cfg.get("dd_brake_2", -0.15))
    dd3 = float(cfg.get("dd_brake_3", -0.20))
    peak_win = int(cfg.get("rolling_peak_win", 504))

    fund_df, unadj_df = sf.fetch_sec_fundamentals(STOCK_11SECTOR_UNIVERSE, force_refresh=False)
    idx_fund = sf.prepare_fundamentals_index(fund_df)

    stocks = [t for t in STOCK_11SECTOR_UNIVERSE if t in prices.columns]
    rf_col = RISK_FREE_TICKER if RISK_FREE_TICKER in prices.columns else stocks[0]
    gld_col = "GLD" if "GLD" in prices.columns else rf_col
    spy_col = BENCHMARK_TICKER if BENCHMARK_TICKER in prices.columns else stocks[0]

    cols = list(dict.fromkeys(stocks + [gld_col, rf_col]))
    col_to_i = {c: k for k, c in enumerate(cols)}
    n_days = len(prices.index)
    n_cols = len(cols)

    # Staggered IPO/delist price hygiene: keep NaN before first valid quote, avoid filling across permanent halts
    px_df = prices[cols].apply(pd.to_numeric, errors="coerce").where(lambda x: x > 0.0)
    rets_mat = px_df.pct_change(fill_method=None).fillna(0.0).to_numpy(dtype=float)
    px_mat = px_df.to_numpy(dtype=float)
    s200_mat = px_df.rolling(200, min_periods=120).mean().to_numpy(dtype=float)
    v60_mat = (px_df.pct_change(fill_method=None).rolling(60, min_periods=30).std() * math.sqrt(252.0)).to_numpy(dtype=float)
    ret6m_mat = (px_df / px_df.shift(126) - 1.0).to_numpy(dtype=float)
    roll_pk60_mat = px_df.rolling(60, min_periods=10).max().to_numpy(dtype=float)

    spy_s = pd.to_numeric(prices[spy_col], errors="coerce").ffill()
    spy_p = spy_s.to_numpy(dtype=float)
    spy_s200 = spy_s.rolling(200, min_periods=120).mean().to_numpy(dtype=float)

    gld_s = pd.to_numeric(prices[gld_col], errors="coerce").ffill()
    gld_p = gld_s.to_numpy(dtype=float)
    gld_s150 = gld_s.rolling(150, min_periods=90).mean().to_numpy(dtype=float)

    idx = prices.index
    months = pd.Series(idx).dt.to_period("M").values
    mask_m = np.zeros(n_days, dtype=bool)
    if n_days > 1:
        mask_m[:-1] = months[:-1] != months[1:]
    if n_days > 0:
        mask_m[-1] = True

    idx_gld = col_to_i[gld_col]
    idx_shy = col_to_i[rf_col]

    w_out = np.zeros((n_days, n_cols), dtype=float)
    w_out[:, idx_shy] = 1.0
    cur_target = np.zeros(n_cols, dtype=float)
    cur_target[idx_shy] = 1.0
    active_stops: set[int] = set()

    nav_hist = np.ones(n_days, dtype=float)
    prev_w = np.zeros(n_cols, dtype=float)
    prev_w[idx_shy] = 1.0
    last_mult = 1.0
    brake_days = 0
    crash_stop_count = 0
    protection_events: list[dict[str, Any]] = []
    eval_ts_dt = pd.Timestamp(DEFAULT_EVAL_START)

    last_scored: list[dict[str, Any]] = []
    last_selected_syms: set[str] = set()
    last_regime_bear = False

    for i in range(n_days):
        if i > 0:
            dr = float(np.dot(prev_w, rets_mat[i]))
            nav_hist[i] = max(nav_hist[i - 1] * (1.0 + dr), 1e-6)
        win_start = max(0, i - peak_win + 1) if peak_win > 0 else 0
        pk_win = float(nav_hist[win_start : i + 1].max())
        live_dd = nav_hist[i] / max(pk_win, 1e-8) - 1.0

        # Monthly Rebalance (using only point-in-time filings filed <= idx[i] and past prices)
        if mask_m[i] and i >= 210:
            active_stops.clear()
            scored = _score_universe_at_date(
                idx_fund, unadj_df, prices, stocks, i, px_mat, col_to_i, s200_mat, v60_mat, ret6m_mat, cfg
            )
            last_scored = scored
            eligible = [r for r in scored if r["eligible"]]

            selected: list[dict[str, Any]] = []
            sec_counts: dict[str, int] = {}
            for r in eligible:
                sec = r["sector_id"]
                if sec_counts.get(sec, 0) >= max_per_sec:
                    continue
                selected.append(r)
                sec_counts[sec] = sec_counts.get(sec, 0) + 1
                if len(selected) >= top_k:
                    break

            last_selected_syms = {r["ticker"] for r in selected}
            new_w = np.zeros(n_cols, dtype=float)

            is_bear = bool(use_shield and np.isfinite(spy_p[i]) and np.isfinite(spy_s200[i]) and spy_p[i] < spy_s200[i])
            last_regime_bear = is_bear

            if selected:
                raw_w = np.array(
                    [max(r["vi_score"], 10.0) / max(r["vol_60d"], 0.12) for r in selected],
                    dtype=float,
                )
                raw_w /= max(float(raw_w.sum()), 1e-8)
                # Iterative cap enforcement at max_stk_w
                for _ in range(4):
                    over = raw_w > max_stk_w
                    if not over.any():
                        break
                    excess = float((raw_w[over] - max_stk_w).sum())
                    raw_w[over] = max_stk_w
                    under = raw_w < max_stk_w - 1e-6
                    if under.any() and raw_w[under].sum() > 0:
                        raw_w[under] += excess * (raw_w[under] / raw_w[under].sum())

                # Causal portfolio volatility targeting (1.0x unlevered ceiling)
                look_start = max(0, i - 60)
                sel_indices = [col_to_i[r["ticker"]] for r in selected]
                sub_rets = rets_mat[look_start : i + 1, sel_indices]
                if len(sub_rets) >= 20:
                    port_daily = sub_rets @ raw_w
                    port_vol = float(np.std(port_daily) * math.sqrt(252.0))
                else:
                    port_vol = target_vol
                vol_scale = min(target_vol / max(port_vol, 0.08), 1.0)
                regime_mult = 0.45 if is_bear else 1.0
                eq_budget = min(vol_scale * regime_mult, 1.0)
                raw_w *= eq_budget
                for r, w_val in zip(selected, raw_w):
                    new_w[col_to_i[r["ticker"]]] = float(w_val)

            rem = max(1.0 - float(new_w.sum()), 0.0)
            if is_bear and rem > 0.02 and gld_col != rf_col:
                gld_trend = bool(np.isfinite(gld_p[i]) and np.isfinite(gld_s150[i]) and gld_p[i] >= gld_s150[i])
                if gld_trend:
                    gld_w = min(0.35, rem * 0.65)
                    new_w[idx_gld] = gld_w
                    rem -= gld_w
            new_w[idx_shy] += rem
            cur_target = new_w

        # Daily causal single-stock crash stop + portfolio 3-tier DD brake
        day_w = cur_target.copy()
        d_str = idx[i].strftime("%Y-%m-%d")
        yr_int = int(idx[i].year)
        risky_mask = np.ones(n_cols, dtype=bool)
        risky_mask[idx_shy] = False

        for sym in list(last_selected_syms):
            j = col_to_i[sym]
            if day_w[j] <= 0.0 or j in active_stops:
                continue
            p_now = px_mat[i, j]
            p_pk = roll_pk60_mat[i, j]
            if math.isfinite(p_now) and math.isfinite(p_pk) and p_pk > 0:
                if (p_now / p_pk - 1.0) <= crash_stop:
                    w_cut = float(day_w[j])
                    g_bef = float(day_w[risky_mask].sum()) * 100.0
                    active_stops.add(j)
                    crash_stop_count += 1
                    day_w[j] = 0.0
                    day_w[idx_shy] += w_cut
                    g_aft = float(day_w[risky_mask].sum()) * 100.0
                    if collect_diagnostics and idx[i] >= eval_ts_dt:
                        protection_events.append(
                            {
                                "date": d_str,
                                "year": yr_int,
                                "event_type": "STOCK_CIRCUIT_EJECT",
                                "badge_th": "⚡ STOCK CIRCUIT STOP",
                                "severity": "high",
                                "trigger_metric_th": f"ราคา {sym} ร่วงจากจุดสูงสุด 60 วัน ≤ {crash_stop * 100:.0f}%",
                                "gross_before_pct": round(g_bef, 1),
                                "gross_after_pct": round(g_aft, 1),
                                "assets_cut": [
                                    {
                                        "ticker": sym,
                                        "bucket": "stocks",
                                        "before_pct": round(w_cut * 100.0, 1),
                                        "after_pct": 0.0,
                                        "delta_pct": round(-w_cut * 100.0, 1),
                                    }
                                ],
                                "destination_th": f"ตัด {sym} โยกเข้า SHY (กัน Value Trap ขาลง)",
                            }
                        )

        for j in active_stops:
            if day_w[j] > 0.0:
                day_w[idx_shy] += day_w[j]
                day_w[j] = 0.0

        if live_dd <= dd3:
            dd_mult = 0.15
        elif live_dd <= dd2:
            dd_mult = 0.40
        elif live_dd <= dd1:
            dd_mult = 0.70
        else:
            dd_mult = 1.00

        if dd_mult < 1.0:
            brake_days += 1
            if collect_diagnostics and idx[i] >= eval_ts_dt and abs(dd_mult - last_mult) > 1e-6:
                g_bef = float(day_w[risky_mask].sum()) * 100.0
                g_aft = g_bef * dd_mult
                shy_bef = float(day_w[idx_shy]) * 100.0
                shy_aft = max(100.0 - g_aft, 0.0)
                assets_cut: list[dict[str, Any]] = []
                for k_i in np.where(risky_mask & (day_w >= 0.005))[0]:
                    b_p = round(float(day_w[k_i]) * 100.0, 1)
                    a_p = round(float(day_w[k_i]) * dd_mult * 100.0, 1)
                    assets_cut.append(
                        {
                            "ticker": cols[k_i],
                            "bucket": classify_asset_bucket(cols[k_i])[0],
                            "before_pct": b_p,
                            "after_pct": a_p,
                            "delta_pct": round(a_p - b_p, 1),
                        }
                    )
                assets_cut.sort(key=lambda z: z["delta_pct"])
                if dd_mult <= 0.15:
                    et, bt, sev = "DD_BRAKE_TIER_3", "🚨 DD BRAKE ขั้น 3 (0.15x)", "critical"
                elif dd_mult <= 0.40:
                    et, bt, sev = "DD_BRAKE_TIER_2", "🛑 DD BRAKE ขั้น 2 (0.40x)", "high"
                else:
                    et, bt, sev = "DD_BRAKE_TIER_1", "⚠️ DD BRAKE ขั้น 1 (0.70x)", "warn"
                if assets_cut:
                    protection_events.append(
                        {
                            "date": d_str,
                            "year": yr_int,
                            "event_type": et,
                            "badge_th": bt,
                            "severity": sev,
                            "trigger_metric_th": f"Rolling DD แตะ {live_dd * 100:.1f}% → ลดตัวคูณจาก {last_mult:.2f}x เหลือ {dd_mult:.2f}x",
                            "gross_before_pct": round(g_bef, 1),
                            "gross_after_pct": round(g_aft, 1),
                            "assets_cut": assets_cut,
                            "destination_th": f"ลดน้ำหนักหุ้น VI เข้า SHY ({shy_bef:.1f}% → {shy_aft:.1f}%)",
                        }
                    )
            day_w[risky_mask] *= dd_mult
            day_w[idx_shy] = max(1.0 - float(day_w[risky_mask].sum()), 0.0)
        elif collect_diagnostics and idx[i] >= eval_ts_dt and last_mult < 1.0:
            g_aft = float(day_w[risky_mask].sum()) * 100.0
            g_bef = g_aft * last_mult
            protection_events.append(
                {
                    "date": d_str,
                    "year": yr_int,
                    "event_type": "DD_BRAKE_RECOVER",
                    "badge_th": f"✅ คลายเบรก DD ({last_mult:.2f}x → 1.00x)",
                    "severity": "recover",
                    "trigger_metric_th": f"พอร์ตฟื้นตัว Rolling DD {live_dd * 100:.1f}% กลับสู่สภาวะปกติ",
                    "gross_before_pct": round(g_bef, 1),
                    "gross_after_pct": round(g_aft, 1),
                    "assets_cut": [],
                    "destination_th": "คืนสัดส่วนหุ้น Quant VI ตามสัญญาณงบการเงิน 1.0x",
                }
            )

        last_mult = dd_mult
        w_out[i] = day_w
        prev_w = day_w

    w_df = pd.DataFrame(w_out, index=idx, columns=cols)
    diagnostics: dict[str, Any] = {}
    if collect_diagnostics:
        last_w = w_df.iloc[-1] if not w_df.empty else pd.Series(dtype=float)
        scored_map = {r["ticker"]: r for r in last_scored}
        cur_holdings: list[dict[str, Any]] = []
        port_fund = {"ey_pct": 0.0, "fcf_yield_pct": 0.0, "roic_pct": 0.0, "gpa_pct": 0.0, "f_score": 0.0, "altman_z": 0.0, "buyback_yield_pct": 0.0, "vi_score": 0.0}
        eq_w_sum = 0.0

        for col in w_df.columns:
            wv = float(last_w.get(col, 0.0) or 0.0)
            if wv < 0.005:
                continue
            rm = scored_map.get(col)
            entry = {
                "ticker": col,
                "weight_pct": round(wv * 100.0, 1),
                "sector_th": rm["sector_th"] if rm else ("Safe-Haven / Cash" if col in ("GLD", "SHY") else STOCK_TO_SECTOR_MAP.get(col, "-")),
                "vi_score": rm["vi_score"] if rm else None,
                "f_score": rm["f_score"] if rm else None,
                "ey_pct": rm["ey_pct"] if rm else None,
                "fcf_yield_pct": rm["fcf_yield_pct"] if rm else None,
                "roic_pct": rm["roic_pct"] if rm else None,
                "gpa_pct": rm["gpa_pct"] if rm else None,
                "altman_z": rm["altman_z"] if rm else None,
                "buyback_yield_pct": rm["buyback_yield_pct"] if rm else None,
                "filed": rm["filed"] if rm else None,
            }
            cur_holdings.append(entry)
            if rm is not None:
                eq_w_sum += wv
                for k in port_fund:
                    port_fund[k] += wv * float(rm.get(k) or 0.0)

        cur_holdings.sort(key=lambda x: x["weight_pct"], reverse=True)
        if eq_w_sum > 0:
            for k in port_fund:
                port_fund[k] = round(port_fund[k] / eq_w_sum, 2)

        univ_medians = {}
        if last_scored:
            for k in ("ey_pct", "fcf_yield_pct", "roic_pct", "gpa_pct", "f_score", "altman_z", "buyback_yield_pct", "vi_score"):
                univ_medians[k] = round(float(np.median([float(r.get(k) or 0.0) for r in last_scored])), 2)

        held_set = {h["ticker"] for h in cur_holdings}
        screener_rows: list[dict[str, Any]] = []
        rejected_traps: list[dict[str, Any]] = []
        for r in last_scored:
            in_port = r["ticker"] in held_set
            status_code = "HELD" if in_port else ("PASS" if r["eligible"] else "TRAP")
            row_s = {
                "ticker": r["ticker"],
                "sector_id": r["sector_id"],
                "sector_th": r["sector_th"],
                "sector_color": r["sector_color"],
                "status": status_code,
                "weight_pct": next((h["weight_pct"] for h in cur_holdings if h["ticker"] == r["ticker"]), 0.0),
                "vi_score": r["vi_score"],
                "f_score": r["f_score"],
                "ey_pct": r["ey_pct"],
                "fcf_yield_pct": r["fcf_yield_pct"],
                "roic_pct": r["roic_pct"],
                "gpa_pct": r["gpa_pct"],
                "altman_z": r["altman_z"],
                "buyback_yield_pct": r["buyback_yield_pct"],
                "debt_ratio_pct": r["debt_ratio_pct"],
                "pe": r["pe"],
                "ev_ebit": r["ev_ebit"],
                "filed": r["filed"],
                "above_sma200": r["above_sma200"],
                "reject_reason": " • ".join(r["reject_reasons"]) if r["reject_reasons"] else "ผ่านทุกเกณฑ์ VI",
            }
            screener_rows.append(row_s)
            if not r["eligible"]:
                rejected_traps.append(row_s)

        screener_rows.sort(
            key=lambda x: (2 if x["status"] == "HELD" else (1 if x["status"] == "PASS" else 0), x["vi_score"]),
            reverse=True,
        )

        protection_events.reverse()
        monthly_tracker = build_monthly_rebalance_ledger(w_df, eval_start=DEFAULT_EVAL_START)
        prot_summary = summarize_protection_events(protection_events)
        diagnostics = {
            "as_of_date": idx[-1].strftime("%Y-%m-%d") if len(idx) else "",
            "live_dd_pct": round(float(nav_hist[-1] / max(nav_hist[max(0, n_days - peak_win):].max(), 1e-8) - 1.0) * 100.0, 2) if n_days else 0.0,
            "live_brake_mult": last_mult,
            "live_regime_bear": last_regime_bear,
            "brake_days": int(brake_days),
            "crash_stop_count": int(crash_stop_count),
            "equity_weight_pct": round(eq_w_sum * 100.0, 1),
            "gld_weight_pct": round(float(last_w.get(gld_col, 0.0) or 0.0) * 100.0, 1) if gld_col != rf_col else 0.0,
            "shy_weight_pct": round(float(last_w.get(rf_col, 0.0) or 0.0) * 100.0, 1),
            "current_holdings": cur_holdings,
            "portfolio_fundamentals": port_fund,
            "universe_medians": univ_medians,
            "screener": screener_rows,
            "rejected_traps": rejected_traps[:15],
            "rejected_traps_count": len(rejected_traps),
            "eligible_count": sum(1 for r in last_scored if r["eligible"]),
            "universe_covered": len(last_scored),
            "monthly_tracker": monthly_tracker,
            "protection_events": protection_events,
            "protection_summary": prot_summary,
        }

    return w_df, diagnostics


def strat_quant_vi_quality_compounder(prices: pd.DataFrame, params: dict[str, Any]) -> pd.DataFrame:
    """Strictly causal 1.0x Quant VI Quality-Value Compounder across 73 SEC-filing US stocks."""
    w, _ = run_quant_vi_engine(prices, params={**QUALITY_VI_DEFAULT_PARAMS, **(params or {})}, collect_diagnostics=False)
    return w


def strat_quant_vi_magic_formula(prices: pd.DataFrame, params: dict[str, Any]) -> pd.DataFrame:
    """Strictly causal Quant VI Magic Formula 2.0 (Greenblatt EY+ROIC + Novy-Marx GP/A)."""
    w, _ = run_quant_vi_engine(prices, params={**MAGIC_VI_DEFAULT_PARAMS, **(params or {})}, collect_diagnostics=False)
    return w


def _evaluate_vi_run(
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

    r_arr = net_ret.to_numpy(dtype=float)
    rng = np.random.default_rng(42)
    blk = 20
    n_blk = max(len(r_arr) // blk, 1)
    ruin50 = 0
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

    r22 = net_ret.loc["2022-01-01":"2022-12-31"]
    y22 = float(((1.0 + r22).prod() - 1.0) * 100.0) if len(r22) > 0 else 0.0
    mult = float((1.0 + net_ret).prod())
    worst_day = float(net_ret.min() * 100.0) if len(net_ret) else 0.0

    return net_ret, {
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
        "wealth_10k_usd": round(10000.0 * mult, 0),
        "cum_mult": round(mult, 1),
        "worst_day_pct": round(worst_day, 2),
        "boot_dd_95_pct": round(float(np.percentile(boot_dds, 5) * 100.0), 1) if boot_dds else -20.0,
        "prob_dd_50_pct": round(ruin50 / 10.0, 1),
    }


def build_quant_vi_report(
    prices: pd.DataFrame,
    params: Optional[dict[str, Any]] = None,
    cost_bps: float = DEFAULT_COST_BPS,
) -> dict[str, Any]:
    """Build complete Quant VI dashboard report: 4 presets, 5 VI pillars, 73-stock screener, yearly & wealth chart."""
    active_params = dict(QUALITY_VI_DEFAULT_PARAMS)
    if params:
        active_params.update(params)

    presets_out: list[dict[str, Any]] = []
    qual_net = None
    qual_stats: dict[str, Any] = {}
    qual_diag: dict[str, Any] = {}
    magic_net = None
    magic_stats: dict[str, Any] = {}

    for pid, label_en, label_th, pcfg in VI_PRESETS:
        w_p, diag_p = run_quant_vi_engine(prices, params=pcfg, collect_diagnostics=(pid == "vi_quality_compounder"))
        net_p, st_p = _evaluate_vi_run(w_p, prices, cost_bps=cost_bps)
        presets_out.append({"id": pid, "label_en": label_en, "label_th": label_th, "params": pcfg, **st_p})
        if pid == "vi_quality_compounder":
            qual_net = net_p
            qual_stats = st_p
            qual_diag = diag_p
        elif pid == "vi_magic_formula":
            magic_net = net_p
            magic_stats = st_p

    if params is not None:
        w_act, diag_act = run_quant_vi_engine(prices, params=active_params, collect_diagnostics=True)
        net_act, st_act = _evaluate_vi_run(w_act, prices, cost_bps=cost_bps)
        active_out, active_diag, active_net = st_act, diag_act, net_act
    else:
        active_out, active_diag, active_net = qual_stats, qual_diag, qual_net

    pf = active_diag.get("portfolio_fundamentals", {})
    um = active_diag.get("universe_medians", {})
    pillars = [
        {
            "id": "valuation",
            "name_th": "1. ถูกเมื่อเทียบกำไร & กระแสเงินสด (Valuation Yield)",
            "formula": "45% EY (EBIT/EV) + 40% FCF/MktCap + 15% B/M",
            "port_val": f"EY {pf.get('ey_pct', 0):.1f}% • FCF {pf.get('fcf_yield_pct', 0):.1f}%",
            "univ_val": f"EY {um.get('ey_pct', 0):.1f}% • FCF {um.get('fcf_yield_pct', 0):.1f}%",
            "color": "#14b8a6",
        },
        {
            "id": "moat_quality",
            "name_th": "2. ความสามารถทำกำไร & คูเมือง (Moat Profitability)",
            "formula": "45% ROIC + 35% Novy-Marx GP/A + 20% OpMargin",
            "port_val": f"ROIC {pf.get('roic_pct', 0):.1f}% • GP/A {pf.get('gpa_pct', 0):.1f}%",
            "univ_val": f"ROIC {um.get('roic_pct', 0):.1f}% • GP/A {um.get('gpa_pct', 0):.1f}%",
            "color": "#38bdf8",
        },
        {
            "id": "piotroski",
            "name_th": "3. สุขภาพงบ 9 ข้อ & เงินสดจริง (Piotroski + Accruals)",
            "formula": "70% F-Score (0–9) + 30% Low Sloan Accruals",
            "port_val": f"F-Score {pf.get('f_score', 0):.1f} / 9",
            "univ_val": f"F-Score {um.get('f_score', 0):.1f} / 9",
            "color": "#10b981",
        },
        {
            "id": "fortress",
            "name_th": "4. เกราะกันล้มละลาย & คืนทุน (Altman Z + Buyback)",
            "formula": "50% Altman Z-Score + 30% Net Buyback Yield + 20% Low Debt",
            "port_val": f"Altman Z {pf.get('altman_z', 0):.2f} • BB {pf.get('buyback_yield_pct', 0):+.1f}%",
            "univ_val": f"Altman Z {um.get('altman_z', 0):.2f} • BB {um.get('buyback_yield_pct', 0):+.1f}%",
            "color": "#a855f7",
        },
        {
            "id": "anti_trap",
            "name_th": "5. ระบบคัดทิ้งหุ้นกับดัก & Regime Shield",
            "formula": "ตัด F<เกณฑ์, Z<1.8, ROIC≤0, ขาลง<-25% + SPY<SMA200→GLD/SHY",
            "port_val": f"ถือ {active_diag.get('equity_weight_pct', 0):.0f}% หุ้น • ตัดทิ้ง {active_diag.get('rejected_traps_count', 0)} ตัว",
            "univ_val": f"ผ่านเกณฑ์ {active_diag.get('eligible_count', 0)} / {active_diag.get('universe_covered', 73)} บริษัท",
            "color": "#f59e0b",
        },
    ]

    spy_eval = prices[BENCHMARK_TICKER].pct_change(fill_method=None).loc[active_net.index].fillna(0.0)
    yearly: list[dict[str, Any]] = []
    for yr, grp in active_net.groupby(active_net.index.year):
        m_grp = magic_net.loc[grp.index]
        b_grp = spy_eval.loc[grp.index]
        yearly.append(
            {
                "year": int(yr),
                "vi_pct": round(float(((1.0 + grp).prod() - 1.0) * 100.0), 1),
                "magic_pct": round(float(((1.0 + m_grp).prod() - 1.0) * 100.0), 1),
                "spy_pct": round(float(((1.0 + b_grp).prod() - 1.0) * 100.0), 1),
            }
        )

    eq_act = (1.0 + active_net).cumprod() * 10000.0
    eq_mag = (1.0 + magic_net).cumprod() * 10000.0
    eq_spy = (1.0 + spy_eval).cumprod() * 10000.0
    step = max(len(eq_act) // 320, 1)
    idxs = list(range(0, len(eq_act), step))
    if idxs[-1] != len(eq_act) - 1:
        idxs.append(len(eq_act) - 1)

    wealth_chart = {
        "dates": [eq_act.index[k].strftime("%Y-%m-%d") for k in idxs],
        "vi_10k": [round(float(eq_act.iloc[k]), 0) for k in idxs],
        "magic_10k": [round(float(eq_mag.iloc[k]), 0) for k in idxs],
        "spy_10k": [round(float(eq_spy.iloc[k]), 0) for k in idxs],
    }

    return sanitize_json(
        {
            "as_of_date": active_diag["as_of_date"],
            "params": active_params,
            "cost_bps": float(cost_bps),
            "active": active_out,
            "magic_formula": magic_stats,
            "diagnostics": active_diag,
            "presets": presets_out,
            "pillars": pillars,
            "screener": active_diag.get("screener", []),
            "rejected_traps": active_diag.get("rejected_traps", []),
            "portfolio_fundamentals": pf,
            "universe_medians": um,
            "yearly": yearly,
            "wealth_chart": wealth_chart,
            "monthly_tracker": active_diag["monthly_tracker"],
            "protection_events": active_diag["protection_events"],
            "protection_summary": active_diag["protection_summary"],
        }
    )


if __name__ == "__main__":
    from data_loader import get_prices

    px = get_prices(QUANT_VI_UNIVERSE)
    rep = build_quant_vi_report(px)
    print(f"=== Quant VI Financial-Statement Compounder (as of {rep['as_of_date']}) ===")
    for p in rep["presets"]:
        print(
            f"  {p['id']:22s} | PASS={p['passed']} ({p['score']}/5) | "
            f"CAGR={p['cagr_pct']:6.2f}% | Sharpe={p['sharpe']:.2f} | OOS={p['oos_sharpe']:.2f} | "
            f"MaxDD={p['max_drawdown_pct']:6.2f}% | Calmar={p['calmar']:.2f} | 2022={p['ret_2022_pct']:+5.1f}%"
        )
    print("Portfolio Avg Fundamentals:", rep["portfolio_fundamentals"])
    print("Universe Medians          :", rep["universe_medians"])
    print("Live Holdings:", [(h["ticker"], h["weight_pct"], h.get("vi_score"), h.get("f_score"), h.get("roic_pct")) for h in rep["diagnostics"]["current_holdings"]])
    print("Sample Rejected Traps:", [(r["ticker"], r["reject_reason"]) for r in rep["rejected_traps"][:8]])
