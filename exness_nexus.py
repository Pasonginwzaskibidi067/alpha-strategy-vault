"""Antigravity Uncorrelated 5-Engine Multi-Asset Exness CFD Nexus (Long + Short)."""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd

from config import DEFAULT_CRITERIA, DEFAULT_EVAL_START, DEFAULT_OOS_START, EXNESS_CORE_UNIVERSE
from data_loader import get_prices
from external_feeds import compute_factor_attribution, get_fred_macro
from metrics import compute_period_metrics, evaluate_criteria, sanitize_json

EXNESS_NEXUS_ENGINES_META = [
    {
        "id": "E1_Index_VolTrend_LS",
        "name_en": "Equity Index Vol-Managed Trend & Crisis Short",
        "name_th": "เครื่องยนต์ที่ 1: ดัชนีหุ้นสหรัฐฯ (Vol-Managed + Short วิกฤต)",
        "short": "E1: US500/USTEC",
        "assets": ["US500", "USTEC"],
        "color": "#38bdf8",
    },
    {
        "id": "E2_Metals_Barbell_LS",
        "name_en": "Precious Metals Safe-Haven & Gold/Silver Ratio Barbell",
        "name_th": "เครื่องยนต์ที่ 2: โลหะมีค่า & สัดส่วนทอง/เงิน (Safe-Haven + Short โลหะอ่อน)",
        "short": "E2: XAU/XAG",
        "assets": ["XAUUSD", "XAGUSD"],
        "color": "#f59e0b",
    },
    {
        "id": "E3_G10_FX_Carry_Trend",
        "name_en": "G10 FX Fed-Policy Carry & Trend Divergence",
        "name_th": "เครื่องยนต์ที่ 3: ค่าเงิน G10 ตามนโยบายดอกเบี้ยเฟด",
        "short": "E3: G10 FX",
        "assets": ["USDJPY", "EURUSD", "GBPUSD", "AUDUSD"],
        "color": "#10b981",
    },
    {
        "id": "E4_Oil_Macro_CTA",
        "name_en": "Crude Oil Supply-Cycle Momentum CTA",
        "name_th": "เครื่องยนต์ที่ 4: น้ำมันดิบ WTI ตามวัฏจักรอุปทาน",
        "short": "E4: USOIL CTA",
        "assets": ["USOIL"],
        "color": "#f97316",
    },
    {
        "id": "E5_Tech_Spread_Neutral",
        "name_en": "Market-Neutral Tech-vs-Broad Dispersion Spread",
        "name_th": "เครื่องยนต์ที่ 5: Market-Neutral คู่ต่างกลุ่มเทคเทียบตลาดใหญ่",
        "short": "E5: Tech Spread",
        "assets": ["USTEC", "US500"],
        "color": "#a855f7",
    },
]

_ASSET_CLASS_TH = {
    "US500": "ดัชนีหุ้น S&P 500",
    "USTEC": "ดัชนีหุ้น Nasdaq-100",
    "XAUUSD": "ทองคำแท่ง (Safe-Haven)",
    "XAGUSD": "แร่เงิน (Silver CFD)",
    "USOIL": "น้ำมันดิบ WTI",
    "USDJPY": "FX Policy Carry (USD/JPY)",
    "EURUSD": "FX Major (EUR/USD)",
    "GBPUSD": "FX Major (GBP/USD)",
    "AUDUSD": "FX Commodity (AUD/USD)",
}


def _month_end_mask(index: pd.DatetimeIndex) -> np.ndarray:
    """Boolean mask True on the last available trading day of each calendar month."""
    months = index.to_period("M")
    mask = np.zeros(len(index), dtype=bool)
    for i in range(len(index) - 1):
        if months[i] != months[i + 1]:
            mask[i] = True
    if len(index) > 0:
        mask[-1] = True
    return mask


def _cap_and_apply_inertia(
    raw: pd.Series, cur: pd.Series, max_gross: float, inertia_buf: float, min_floor: float = 0.06
) -> pd.Series:
    gross = float(raw.abs().sum())
    if gross > max_gross and gross > 1e-8:
        raw = raw * (max_gross / gross)
    out = cur.copy()
    for col in raw.index:
        if abs(float(raw[col]) - float(cur[col])) > inertia_buf * max(abs(float(cur[col])), min_floor):
            out[col] = float(raw[col])
    return out


def build_exness_nexus_engines(prices: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Construct 5 strictly causal orthogonal Exness Long/Short engines across 9 instruments."""
    ex_cols = [c for c in EXNESS_CORE_UNIVERSE if c in prices.columns]
    rets = prices[ex_cols].pct_change().fillna(0.0)
    vol20 = rets.rolling(20).std() * math.sqrt(252.0)
    vol60 = rets.rolling(60).std() * math.sqrt(252.0)
    sma50 = prices[ex_cols].rolling(50).mean()
    sma100 = prices[ex_cols].rolling(100).mean()
    sma150 = prices[ex_cols].rolling(150).mean()
    sma200 = prices[ex_cols].rolling(200).mean()
    ema50 = prices[ex_cols].ewm(span=50, adjust=False).mean()
    ema200 = prices[ex_cols].ewm(span=200, adjust=False).mean()
    r63 = prices[ex_cols] / prices[ex_cols].shift(63) - 1.0
    r126 = prices[ex_cols] / prices[ex_cols].shift(126) - 1.0
    r252 = prices[ex_cols] / prices[ex_cols].shift(252) - 1.0

    try:
        fred = get_fred_macro(force_refresh=False).reindex(prices.index).ffill()
        vix = fred["VIXCLS"] if "VIXCLS" in fred.columns else pd.Series(np.nan, index=prices.index)
        baa = fred["BAA10Y"] if "BAA10Y" in fred.columns else pd.Series(np.nan, index=prices.index)
        dgs10 = fred["DGS10"] if "DGS10" in fred.columns else pd.Series(np.nan, index=prices.index)
        ff = fred["FEDFUNDS"] if "FEDFUNDS" in fred.columns else pd.Series(np.nan, index=prices.index)
    except Exception:
        vix = pd.Series(np.nan, index=prices.index)
        baa = pd.Series(np.nan, index=prices.index)
        dgs10 = pd.Series(np.nan, index=prices.index)
        ff = pd.Series(np.nan, index=prices.index)

    baa_ma = baa.rolling(252, min_periods=60).mean()
    dgs_ma = dgs10.rolling(126, min_periods=60).mean()
    ff_chg = ff - ff.shift(126)

    idx = prices.index
    n = len(prices)
    mask_m = _month_end_mask(idx)

    # Engine 1: Equity Index Vol-Managed Macro Trend + Crisis Short (US500, USTEC)
    w1 = pd.DataFrame(0.0, index=idx, columns=ex_cols)
    cur1 = pd.Series(0.0, index=ex_cols)
    eq_syms = [c for c in ["US500", "USTEC"] if c in ex_cols]
    for i in range(210, n):
        if i % 10 == 0:
            vx = float(vix.iloc[i]) if pd.notna(vix.iloc[i]) else 18.0
            ba, bm = baa.iloc[i], baa_ma.iloc[i]
            stress = (vx >= 24.0) or (pd.notna(ba) and pd.notna(bm) and float(ba) > float(bm) + 0.35)
            dg, dm = dgs10.iloc[i], dgs_ma.iloc[i]
            rate_shock = pd.notna(dg) and pd.notna(dm) and float(dg) > float(dm) + 0.45
            raw1 = pd.Series(0.0, index=ex_cols)
            for a in eq_syms:
                p = float(prices[a].iloc[i])
                v_fast = max(float(vol20[a].iloc[i]) if pd.notna(vol20[a].iloc[i]) else 0.18, 0.08)
                v_slow = max(float(vol60[a].iloc[i]) if pd.notna(vol60[a].iloc[i]) else 0.18, 0.08)
                vv = max(v_fast, v_slow) if stress else v_fast
                sz = min(0.08 / vv, 0.60)
                up = p > float(sma150[a].iloc[i]) and float(ema50[a].iloc[i]) > float(ema200[a].iloc[i])
                dn = (
                    p < float(sma100[a].iloc[i])
                    and p < float(sma200[a].iloc[i])
                    and float(ema50[a].iloc[i]) < float(ema200[a].iloc[i])
                )
                if up and not stress:
                    raw1[a] = sz * (0.75 if rate_shock else 1.15)
                elif up and stress:
                    raw1[a] = sz * 0.35
                elif dn and (stress or rate_shock):
                    raw1[a] = -sz * 0.80
                elif dn:
                    raw1[a] = -sz * 0.30
            cur1 = _cap_and_apply_inertia(raw1, cur1, max_gross=1.15, inertia_buf=0.20, min_floor=0.06)
        w1.iloc[i] = cur1

    # Engine 2: Precious Metals Safe-Haven & Gold/Silver Ratio Barbell (XAUUSD, XAGUSD)
    w2 = pd.DataFrame(0.0, index=idx, columns=ex_cols)
    if "XAUUSD" in ex_cols and "XAGUSD" in ex_cols:
        gs = prices["XAUUSD"] / prices["XAGUSD"].replace(0.0, np.nan)
        gs_ma = gs.rolling(60).mean()
    else:
        gs = pd.Series(np.nan, index=idx)
        gs_ma = pd.Series(np.nan, index=idx)
    cur2 = pd.Series(0.0, index=ex_cols)
    for i in range(210, n):
        if i % 10 == 0 and "XAUUSD" in ex_cols and "XAGUSD" in ex_cols:
            vx = float(vix.iloc[i]) if pd.notna(vix.iloc[i]) else 18.0
            ba, bm = baa.iloc[i], baa_ma.iloc[i]
            stress = (vx >= 23.0) or (pd.notna(ba) and pd.notna(bm) and float(ba) > float(bm) + 0.35)
            dg, dm = dgs10.iloc[i], dgs_ma.iloc[i]
            rate_shock = pd.notna(dg) and pd.notna(dm) and float(dg) > float(dm) + 0.35
            gs_hi = pd.notna(gs.iloc[i]) and pd.notna(gs_ma.iloc[i]) and float(gs.iloc[i]) > float(gs_ma.iloc[i]) * 1.03
            gs_lo = pd.notna(gs.iloc[i]) and pd.notna(gs_ma.iloc[i]) and float(gs.iloc[i]) < float(gs_ma.iloc[i]) * 0.97

            raw2 = pd.Series(0.0, index=ex_cols)
            v_au = max(float(vol60["XAUUSD"].iloc[i]), 0.08)
            v_ag = max(float(vol60["XAGUSD"].iloc[i]), 0.14)
            p_au = float(prices["XAUUSD"].iloc[i])
            p_ag = float(prices["XAGUSD"].iloc[i])
            au_up = p_au > float(sma100["XAUUSD"].iloc[i]) and float(ema50["XAUUSD"].iloc[i]) > float(ema200["XAUUSD"].iloc[i])
            au_dn = (
                p_au < float(sma100["XAUUSD"].iloc[i])
                and float(ema50["XAUUSD"].iloc[i]) < float(ema200["XAUUSD"].iloc[i])
                and float(r126["XAUUSD"].iloc[i]) < -0.04
            )
            ag_up = p_ag > float(sma100["XAGUSD"].iloc[i]) and float(ema50["XAGUSD"].iloc[i]) > float(ema200["XAGUSD"].iloc[i])
            ag_dn = p_ag < float(sma100["XAGUSD"].iloc[i]) and float(ema50["XAGUSD"].iloc[i]) < float(ema200["XAGUSD"].iloc[i])

            if au_up:
                raw2["XAUUSD"] = min((0.12 if (stress or rate_shock) else 0.10) / v_au, 0.80)
            elif au_dn and not stress:
                raw2["XAUUSD"] = -min(0.035 / v_au, 0.25)

            if gs_hi and ag_dn:
                raw2["XAGUSD"] = -min(0.070 / v_ag, 0.35)
            elif gs_lo and ag_up and not stress:
                raw2["XAGUSD"] = min(0.065 / v_ag, 0.35)
            cur2 = _cap_and_apply_inertia(raw2, cur2, max_gross=1.10, inertia_buf=0.20, min_floor=0.06)
        w2.iloc[i] = cur2

    # Engine 3: G10 FX Fed-Policy Carry + Trend Divergence (USDJPY, EURUSD, GBPUSD, AUDUSD)
    fx_pairs = [c for c in ["USDJPY", "EURUSD", "GBPUSD", "AUDUSD"] if c in ex_cols]
    w3 = pd.DataFrame(0.0, index=idx, columns=ex_cols)
    cur3 = pd.Series(0.0, index=ex_cols)
    for i in range(260, n):
        if mask_m[i]:
            dg, dm = dgs10.iloc[i], dgs_ma.iloc[i]
            fc = ff_chg.iloc[i]
            usd_hawk = (pd.notna(dg) and pd.notna(dm) and float(dg) > float(dm) + 0.15) or (
                pd.notna(fc) and float(fc) > 0.25
            )
            usd_dove = (pd.notna(dg) and pd.notna(dm) and float(dg) < float(dm) - 0.15) or (
                pd.notna(fc) and float(fc) < -0.25
            )
            raw3 = pd.Series(0.0, index=ex_cols)
            for a in fx_pairs:
                vv = max(float(vol60[a].iloc[i]) if pd.notna(vol60[a].iloc[i]) else 0.09, 0.04)
                p = float(prices[a].iloc[i])
                s_tr = (
                    np.sign(float(r63[a].iloc[i]))
                    + np.sign(float(r126[a].iloc[i]))
                    + np.sign(float(r252[a].iloc[i]))
                ) / 3.0
                up = p > float(sma150[a].iloc[i])
                dn = p < float(sma150[a].iloc[i])
                if a == "USDJPY":
                    if up and (s_tr > 0 or usd_hawk):
                        raw3[a] = min((0.080 if usd_hawk else 0.055) / vv, 0.70)
                    elif dn and usd_dove and s_tr < -0.3:
                        raw3[a] = -min(0.045 / vv, 0.40)
                else:
                    if up and s_tr >= 0.33 and not usd_hawk:
                        raw3[a] = min(0.040 / vv, 0.40)
                    elif dn and s_tr <= -0.33 and usd_hawk:
                        raw3[a] = -min(0.050 / vv, 0.45)
            cur3 = _cap_and_apply_inertia(raw3, cur3, max_gross=1.20, inertia_buf=0.20, min_floor=0.06)
        w3.iloc[i] = cur3

    # Engine 4: Crude Oil Supply-Cycle Momentum CTA (USOIL)
    w4 = pd.DataFrame(0.0, index=idx, columns=ex_cols)
    cur4 = pd.Series(0.0, index=ex_cols)
    for i in range(260, n):
        if i % 10 == 0 and "USOIL" in ex_cols:
            raw4 = pd.Series(0.0, index=ex_cols)
            p = float(prices["USOIL"].iloc[i])
            vv = max(float(vol60["USOIL"].iloc[i]) if pd.notna(vol60["USOIL"].iloc[i]) else 0.30, 0.14)
            s50 = float(sma50["USOIL"].iloc[i])
            s150 = float(sma150["USOIL"].iloc[i])
            r6 = float(r63["USOIL"].iloc[i])
            r12 = float(r126["USOIL"].iloc[i])
            if p > s50 and p > s150 and r6 > 0.03 and r12 > 0.0:
                raw4["USOIL"] = min(0.11 / vv, 0.55)
            elif p < s50 and p < s150 and r6 < -0.04 and r12 < -0.05:
                raw4["USOIL"] = -min(0.10 / vv, 0.50)
            cur4 = _cap_and_apply_inertia(raw4, cur4, max_gross=0.60, inertia_buf=0.20, min_floor=0.08)
        w4.iloc[i] = cur4

    # Engine 5: Market-Neutral Tech vs Broad Equity Leadership Spread (USTEC vs US500)
    w5 = pd.DataFrame(0.0, index=idx, columns=ex_cols)
    if "USTEC" in ex_cols and "US500" in ex_cols:
        rel_eq = prices["USTEC"] / prices["US500"].replace(0.0, np.nan)
        rel_eq_ma60 = rel_eq.rolling(60).mean()
        rel_eq_ma150 = rel_eq.rolling(150).mean()
    else:
        rel_eq = pd.Series(np.nan, index=idx)
        rel_eq_ma60 = pd.Series(np.nan, index=idx)
        rel_eq_ma150 = pd.Series(np.nan, index=idx)
    cur5 = pd.Series(0.0, index=ex_cols)
    for i in range(210, n):
        if mask_m[i] and "USTEC" in ex_cols and "US500" in ex_cols:
            raw5 = pd.Series(0.0, index=ex_cols)
            if pd.notna(rel_eq.iloc[i]) and pd.notna(rel_eq_ma60.iloc[i]) and pd.notna(rel_eq_ma150.iloc[i]):
                v_nq = max(float(vol60["USTEC"].iloc[i]), 0.12)
                v_sp = max(float(vol60["US500"].iloc[i]), 0.10)
                rv = float(rel_eq.iloc[i])
                m60 = float(rel_eq_ma60.iloc[i])
                m150 = float(rel_eq_ma150.iloc[i])
                if rv > m60 and rv > m150:
                    raw5["USTEC"] = min(0.13 / v_nq, 0.70)
                    raw5["US500"] = -min(0.11 / v_sp, 0.60)
                elif rv < m60 and rv < m150:
                    raw5["USTEC"] = -min(0.10 / v_nq, 0.55)
                    raw5["US500"] = min(0.11 / v_sp, 0.60)
            cur5 = _cap_and_apply_inertia(raw5, cur5, max_gross=1.35, inertia_buf=0.20, min_floor=0.08)
        w5.iloc[i] = cur5

    return {
        "E1_Index_VolTrend_LS": w1,
        "E2_Metals_Barbell_LS": w2,
        "E3_G10_FX_Carry_Trend": w3,
        "E4_Oil_Macro_CTA": w4,
        "E5_Tech_Spread_Neutral": w5,
    }


def _run_nexus_core(prices: pd.DataFrame, params: dict[str, Any]) -> dict[str, Any]:
    from portfolio_optimizer import compute_hrp_weights

    ex_cols = [c for c in EXNESS_CORE_UNIVERSE if c in prices.columns]
    ex_rets = prices[ex_cols].pct_change().fillna(0.0)
    target_vol = float(params.get("target_vol", 0.115))
    max_gross = float(params.get("max_gross", 1.55))
    inertia_buf = float(params.get("inertia_buf", 0.20))
    hrp_quality_tilt = float(params.get("hrp_quality_tilt", 0.35))
    max_asset_w = float(params.get("max_asset_w", 0.45))

    engines = build_exness_nexus_engines(prices)
    eng_names = [m["id"] for m in EXNESS_NEXUS_ENGINES_META]

    eng_rets_raw = pd.DataFrame(index=prices.index)
    eng_rets_volstd = pd.DataFrame(index=prices.index)
    for name in eng_names:
        ew = engines[name].shift(1).fillna(0.0)
        to = ew.diff().abs().sum(axis=1).fillna(0.0)
        ex_r = (ew * ex_rets).sum(axis=1) - to * 0.0010
        eng_rets_raw[name] = ex_r
        rv = ex_r.rolling(126, min_periods=40).std().shift(1) * math.sqrt(252.0)
        eng_rets_volstd[name] = (ex_r * (0.10 / rv.clip(lower=0.03))).fillna(0.0)

    w_comb = pd.DataFrame(0.0, index=prices.index, columns=ex_cols + ["SHY"])
    mask_m = _month_end_mask(prices.index)
    eng_w = pd.Series(1.0 / len(eng_names), index=eng_names)
    cur_port = pd.Series(0.0, index=ex_cols)
    vol_scale = 1.4
    unnetted_prev = {nm: pd.Series(0.0, index=ex_cols) for nm in eng_names}
    unnetted_to = pd.Series(0.0, index=prices.index)
    last_legs: dict[str, pd.Series] = {}

    for i in range(len(prices)):
        if i >= 260 and mask_m[i]:
            hist = eng_rets_volstd.iloc[max(210, i - 504) : i + 1]
            if len(hist) >= 90:
                try:
                    hrp_dict = compute_hrp_weights(hist)["weights"]
                    hrp_s = pd.Series({nm: float(hrp_dict.get(nm, 0.2)) for nm in eng_names})
                    tr_sh = pd.Series(
                        {
                            nm: float(
                                np.clip(
                                    hist[nm].mean() / max(float(hist[nm].std()), 1e-6) * math.sqrt(252.0),
                                    -0.5,
                                    1.2,
                                )
                            )
                            for nm in eng_names
                        }
                    )
                    qual = 1.0 + hrp_quality_tilt * tr_sh
                    raw_ew = (hrp_s * qual).clip(lower=0.08)
                    eng_w = (raw_ew / raw_ew.sum()).clip(0.10, 0.34)
                    eng_w = eng_w / eng_w.sum()
                except Exception:
                    pass

        if i >= 260 and (i % 10 == 0 or mask_m[i]):
            net_pos = pd.Series(0.0, index=ex_cols)
            step_unnet = 0.0
            step_legs: dict[str, pd.Series] = {}
            for nm in eng_names:
                e_leg = float(eng_w[nm]) * engines[nm].iloc[i]
                step_legs[nm] = e_leg
                net_pos += e_leg
                step_unnet += float((e_leg - unnetted_prev[nm]).abs().sum())
                unnetted_prev[nm] = e_leg

            if mask_m[i] and net_pos.abs().sum() > 1e-6:
                h_ex = ex_rets.iloc[max(0, i - 60 + 1) : i + 1]
                pvol = float((h_ex @ net_pos).std() * math.sqrt(252.0)) if len(h_ex) >= 20 else 0.07
                vol_scale = float(np.clip(target_vol / max(pvol, 0.035), 0.75, 2.35))
            unnetted_to.iloc[i] = step_unnet * vol_scale
            raw_p = (net_pos * vol_scale).clip(-max_asset_w, max_asset_w)
            cur_port = _cap_and_apply_inertia(raw_p, cur_port, max_gross=max_gross, inertia_buf=inertia_buf, min_floor=0.06)
            last_legs = {nm: step_legs[nm] * vol_scale for nm in eng_names}

        if i >= 260:
            for c in ex_cols:
                w_comb.iloc[i, w_comb.columns.get_loc(c)] = float(cur_port[c])
        w_comb.iloc[i, w_comb.columns.get_loc("SHY")] = 1.0

    # Ensure last_legs reflects final bar contributions accurately
    if len(prices) > 260:
        final_legs = {nm: float(eng_w[nm]) * engines[nm].iloc[-1] * vol_scale for nm in eng_names}
    else:
        final_legs = last_legs

    return {
        "weights": w_comb,
        "engines": engines,
        "engine_weights": eng_w,
        "engine_excess_returns": eng_rets_raw,
        "unnetted_turnover": unnetted_to,
        "final_legs": final_legs,
    }


def strat_ai_exness_uncorr_nexus_ls(prices: pd.DataFrame, params: dict[str, Any]) -> pd.DataFrame:
    """Antigravity Uncorrelated 5-Engine Multi-Asset Exness CFD Nexus (Long + Short)."""
    return _run_nexus_core(prices, params)["weights"]


def build_exness_nexus_report(prices: pd.DataFrame | None = None) -> dict[str, Any]:
    """Generate correlation proof, per-engine stats, cost comparison & live BUY/SELL Exness positions."""
    req_cols = list(dict.fromkeys(list(EXNESS_CORE_UNIVERSE) + ["SPY", "SHY"]))
    if prices is None:
        prices = get_prices(req_cols)

    core = _run_nexus_core(prices, {"target_vol": 0.115, "max_gross": 1.55, "inertia_buf": 0.20, "hrp_quality_tilt": 0.35})
    w_comb = core["weights"]
    engines = core["engines"]
    eng_w = core["engine_weights"]
    eng_rets_raw = core["engine_excess_returns"]
    unnetted_to = core["unnetted_turnover"]
    final_legs = core["final_legs"]

    ex_cols = [c for c in EXNESS_CORE_UNIVERSE if c in prices.columns]
    ex_rets = prices[ex_cols].pct_change().fillna(0.0)
    shy_r = prices["SHY"].pct_change().fillna(0.0)
    spy_r = prices["SPY"].pct_change().fillna(0.0)
    ev_ts = prices.index[prices.index >= pd.Timestamp(DEFAULT_EVAL_START)][0]
    oos_ts = pd.Timestamp(DEFAULT_OOS_START)

    # 1. Per-Engine Standalone Analytics & HRP Weights
    engines_out: list[dict[str, Any]] = []
    for meta in EXNESS_NEXUS_ENGINES_META:
        nm = meta["id"]
        ew = engines[nm].shift(1).fillna(0.0)
        to = ew.diff().abs().sum(axis=1).fillna(0.0)
        r4 = shy_r + (ew * ex_rets).sum(axis=1) - to * 0.0004
        r10 = shy_r + (ew * ex_rets).sum(axis=1) - to * 0.0010
        m4 = compute_period_metrics(r4.loc[ev_ts:], spy_r.loc[ev_ts:], rf_ret=shy_r.loc[ev_ts:], turnover=to.loc[ev_ts:])
        m10 = compute_period_metrics(r10.loc[ev_ts:], spy_r.loc[ev_ts:], rf_ret=shy_r.loc[ev_ts:], turnover=to.loc[ev_ts:])
        o10 = compute_period_metrics(r10.loc[oos_ts:], spy_r.loc[oos_ts:], rf_ret=shy_r.loc[oos_ts:])
        engines_out.append(
            {
                **meta,
                "hrp_weight_pct": round(float(eng_w.get(nm, 0.2)) * 100.0, 1),
                "cagr_10bps_pct": m10["cagr_pct"],
                "sharpe_10bps": m10["sharpe"],
                "oos_sharpe_10bps": o10["sharpe"],
                "max_dd_10bps_pct": m10["max_drawdown_pct"],
                "ann_vol_pct": m10["ann_vol_pct"],
                "sharpe_4bps": m4["sharpe"],
            }
        )

    # 2. 5x5 Excess-Return Correlation Matrix & Carver Diversification Multiplier (IDM)
    eng_names = [m["id"] for m in EXNESS_NEXUS_ENGINES_META]
    corr_df = eng_rets_raw[eng_names].loc[ev_ts:].corr().fillna(0.0)
    off = corr_df.values[~np.eye(len(corr_df), dtype=bool)]
    wv = np.array([float(eng_w.get(nm, 0.2)) for nm in eng_names], dtype=float)
    idm = 1.0 / math.sqrt(max(float(wv @ corr_df.values @ wv), 1e-6))

    correlation_out = {
        "labels": [m["short"] for m in EXNESS_NEXUS_ENGINES_META],
        "matrix": [[round(float(corr_df.iloc[r, c]), 3) for c in range(len(eng_names))] for r in range(len(eng_names))],
        "mean_corr": round(float(off.mean()), 3),
        "mean_abs_corr": round(float(np.abs(off).mean()), 3),
        "max_abs_corr": round(float(np.abs(off).max()), 3),
        "idm": round(float(idm), 2),
    }

    # 3. Trade Netting & Cost Comparison (4 bps Exness Raw vs 10 bps Strict Gate)
    ew_comb = w_comb.shift(1).fillna(0.0)
    to_comb = ew_comb[ex_cols].diff().abs().sum(axis=1).fillna(0.0)
    gross_r = (ew_comb[ex_cols] * ex_rets).sum(axis=1) + ew_comb["SHY"] * shy_r

    unnet_ann = float(unnetted_to.loc[ev_ts:].mean() * 252.0 * 100.0)
    net_ann = float(to_comb.loc[ev_ts:].mean() * 252.0 * 100.0)
    net_red = max(0.0, (1.0 - net_ann / max(unnet_ann, 1e-6)) * 100.0)
    saved_turnover = max(0.0, unnet_ann - net_ann)

    cost_comparison: dict[str, Any] = {}
    for key, bps in [("exness_raw_4bps", 4.0), ("strict_gate_10bps", 10.0)]:
        r_net = gross_r - to_comb * (bps / 10000.0)
        fm = compute_period_metrics(r_net.loc[ev_ts:], spy_r.loc[ev_ts:], rf_ret=shy_r.loc[ev_ts:], turnover=to_comb.loc[ev_ts:])
        om = compute_period_metrics(r_net.loc[oos_ts:], spy_r.loc[oos_ts:], rf_ret=shy_r.loc[oos_ts:], turnover=to_comb.loc[oos_ts:])
        ev = evaluate_criteria(fm, om, DEFAULT_CRITERIA)
        fa = compute_factor_attribution(r_net.loc[ev_ts:])
        l_pnl = float((ew_comb[ex_cols].clip(lower=0.0) * ex_rets).sum(axis=1).loc[ev_ts:].sum() * 100.0)
        s_pnl = float((ew_comb[ex_cols].clip(upper=0.0) * ex_rets).sum(axis=1).loc[ev_ts:].sum() * 100.0)
        cost_comparison[key] = {
            "cost_bps": bps,
            "passed": bool(ev["passed"]),
            "score": int(ev["score"]),
            "max_score": int(ev["max_score"]),
            "grade": ev["grade"],
            "cagr_pct": fm["cagr_pct"],
            "sharpe": fm["sharpe"],
            "oos_sharpe": om["sharpe"],
            "max_drawdown_pct": fm["max_drawdown_pct"],
            "calmar": fm["calmar"],
            "ann_vol_pct": fm["ann_vol_pct"],
            "ann_turnover_pct": fm["ann_turnover_pct"],
            "alpha_ann_pct": fa.get("alpha_ann_pct", 0.0),
            "beta_mkt": fa.get("beta_mkt", 0.0),
            "r_squared": fa.get("r_squared", 0.0),
            "long_pnl_pct": round(l_pnl, 1),
            "short_pnl_pct": round(s_pnl, 1),
        }

    # 4. Live Net Exness CFD Positions & Contributors (Latest Date)
    vol60_all = (prices[ex_cols].pct_change().rolling(60).std() * math.sqrt(252.0) * 100.0).iloc[-1]
    latest_row = w_comb[ex_cols].iloc[-1]
    live_positions: list[dict[str, Any]] = []
    for sym in ex_cols:
        nw = round(float(latest_row[sym]) * 100.0, 1)
        side = "BUY" if nw > 0.5 else ("SELL" if nw < -0.5 else "FLAT")
        contribs = []
        for meta in EXNESS_NEXUS_ENGINES_META:
            leg_s = final_legs.get(meta["id"])
            if leg_s is not None and sym in leg_s.index:
                cw = round(float(leg_s[sym]) * 100.0, 1)
                if abs(cw) >= 0.5:
                    contribs.append({"engine": meta["id"], "short": meta["short"], "weight_pct": cw})
        live_positions.append(
            {
                "symbol": sym,
                "asset_class_th": _ASSET_CLASS_TH.get(sym, "Exness CFD"),
                "side": side,
                "net_weight_pct": nw,
                "notional_per_10k_usd": round(abs(nw) / 100.0 * 10000.0, 0),
                "vol_60d_pct": round(float(vol60_all.get(sym, 0.0) or 0.0), 1),
                "price_last": round(float(prices[sym].iloc[-1]), 4 if sym in ("EURUSD", "GBPUSD", "AUDUSD") else 2),
                "contributors": contribs,
            }
        )
    live_positions.sort(key=lambda r: abs(r["net_weight_pct"]), reverse=True)

    return sanitize_json(
        {
            "as_of_date": str(prices.index[-1].date()),
            "engines": engines_out,
            "correlation": correlation_out,
            "netting": {
                "unnetted_turnover_pct": round(unnet_ann, 0),
                "netted_turnover_pct": round(net_ann, 0),
                "reduction_pct": round(net_red, 1),
                "fee_saved_4bps_yr": round(saved_turnover * 0.04, 2),
                "fee_saved_10bps_yr": round(saved_turnover * 0.10, 2),
            },
            "cost_comparison": cost_comparison,
            "live_positions": live_positions,
        }
    )
