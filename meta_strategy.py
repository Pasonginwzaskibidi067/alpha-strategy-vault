"""Omni All-Regime Meta-Strategy: 5 Uncorrelated Sub-Engines Unified Into 1 System.

Combines:
  - Engine 1 (Growth & Vol Control): vol_managed
  - Engine 2 (Macro & Intermarket Credit): 0.5 * ai_rate_aware_macro + 0.5 * credit_trend_canary
  - Engine 3 (Inflation & Crisis Canary): 0.65 * ai_hybrid_canary_mom + 0.35 * ewmac_carver
  - Engine 4 (HMM & Multi-Speed Trend): 0.5 * hmm_regime + 0.5 * ai_vol_scaled_trend_mom
  - Engine 5 (Uncorrelated Satellite Alpha): 0.5 * rsi2_limit_scaled + 0.5 * kalman_pairs

Three-Layer Strictly Causal Meta-Controller (Zero Look-Ahead):
  - Layer A: Causal Monthly Expanding HRP Risk Budget across the 5 sub-engines
  - Layer B: Causal 4-State Market Regime Compass (CALM_BULL / CHOP_SIDEWAYS /
             DEFLATION_CRASH / INFLATION_RATE_SHOCK) with dynamic tilt
  - Layer C: Consolidated Weight Netting + Portfolio Volatility Targeting +
             Causal Gradual Drawdown Ladder + 10% Position Inertia Buffer
"""

from __future__ import annotations

import math
import threading
from typing import Any, Optional

import numpy as np
import pandas as pd

import backtester
from config import BENCHMARK_TICKER, DEFAULT_COST_BPS, DEFAULT_EVAL_START, DEFAULT_OOS_START, RISK_FREE_TICKER
from external_feeds import get_fred_macro
from metrics import TRADING_DAYS, compute_period_metrics, sanitize_json
import portfolio_optimizer
from strategies import STRATEGIES, _month_end_mask

ENGINE_SPECS = [
    {
        "id": "E1_growth_vol",
        "short": "E1 Growth/Vol",
        "name_en": "Growth & Volatility Control",
        "name_th": "เครื่องยนต์ 1: เติบโตและคุมความผันผวน (Vol-Managed)",
        "role_th": "เก็บผลตอบแทนตลาดขาขึ้นและหดพอร์ตอัตโนมัติทันทีที่ความผันผวนพุ่ง",
        "sub_strategies": ["vol_managed"],
        "color": "#38bdf8",
    },
    {
        "id": "E2_macro_credit",
        "short": "E2 Macro/Credit",
        "name_en": "Macro & Intermarket Credit",
        "name_th": "เครื่องยนต์ 2: มหภาค FRED และสุขภาพเครดิต (Macro + HYG/IEF)",
        "role_th": "ตรวจจับความตึงเครียดด้านดอกเบี้ย-เครดิต-VIX เพื่อสลับหลบภัยและทำกำไรช่วงตลาดผันผวน",
        "sub_strategies": ["ai_rate_aware_macro", "credit_trend_canary"],
        "color": "#10b981",
    },
    {
        "id": "E3_inflation_crisis",
        "short": "E3 Inflation/Crisis",
        "name_en": "Inflation & Crisis Canary",
        "name_th": "เครื่องยนต์ 3: เตือนภัยเงินเฟ้อและสินค้าโภคภัณฑ์ (TIPS Canary + EWMAC)",
        "role_th": "เกราะป้องกันหลักในตลาดหมีเงินเฟ้อปี 2022 (TIP, GLD, DBC) และวิกฤตที่แนวโน้มชัด",
        "sub_strategies": ["ai_hybrid_canary_mom", "ewmac_carver"],
        "color": "#f59e0b",
    },
    {
        "id": "E4_hmm_trend",
        "short": "E4 HMM/Trend",
        "name_en": "HMM & Multi-Speed Trend",
        "name_th": "เครื่องยนต์ 4: แนวโน้ม HMM และ Plateau Ensemble",
        "role_th": "จับแนวโน้มหลักด้วย Hidden Markov Model แบบ Walk-Forward และ SMA 3 ระดับความเร็ว",
        "sub_strategies": ["hmm_regime", "ai_vol_scaled_trend_mom"],
        "color": "#818cf8",
    },
    {
        "id": "E5_uncorr_sat",
        "short": "E5 Sat Alpha",
        "name_en": "Uncorrelated Satellite Alpha",
        "name_th": "เครื่องยนต์ 5: ซื้อย่อระยะสั้น + อาร์บิทราจคู่หุ้น (RSI-2 + Kalman)",
        "role_th": "สร้างผลตอบแทนเสริมที่มีสหสัมพันธ์ต่ำ/ติดลบกับหุ้นหลักในช่วงตลาดแกว่งตัวไร้ทิศทาง",
        "sub_strategies": ["rsi2_limit_scaled", "kalman_pairs"],
        "color": "#ec4899",
    },
]

ENGINE_IDS = [e["id"] for e in ENGINE_SPECS]

REGIME_LABELS = {
    "CALM_BULL": {
        "name_th": "ตลาดขาขึ้นสงบ (Calm Bull Expansion)",
        "badge_class": "badge-pass",
        "color": "#10b981",
        "desc_th": "VIX ต่ำกว่าเกณฑ์, ส่วนต่างเครดิตปกติ และไม่เกิดช็อกดอกเบี้ย -> เร่งเครื่องยนต์ Growth/Vol และ HMM Trend",
    },
    "CHOP_SIDEWAYS": {
        "name_th": "ตลาดแกว่งตัวไร้ทิศทาง (Sideways Chop)",
        "badge_class": "badge-grade",
        "color": "#38bdf8",
        "desc_th": "โมเมนตัมหุ้น 6 เดือนชะลอตัวหรือ VIX ระดับกลาง (17–24) -> เพิ่มน้ำหนัก Macro/Credit และ Satellite RSI-2/Kalman",
    },
    "DEFLATION_CRASH": {
        "name_th": "วิกฤตสภาพคล่อง/ความกลัวพุ่ง (Deflationary Stress)",
        "badge_class": "badge-fail",
        "color": "#f43f5e",
        "desc_th": "VIX >= 24 หรือ Credit Spread BAA10Y/HYG ส่งสัญญาณเตือน -> ลดความเสี่ยงหุ้น เน้น Macro/Credit และ Safe Haven",
    },
    "INFLATION_RATE_SHOCK": {
        "name_th": "วิกฤตดอกเบี้ยพุ่ง/เงินเฟ้อ (Inflation & Rate Shock)",
        "badge_class": "badge-branch",
        "color": "#f59e0b",
        "desc_th": "บอนด์ยิลด์ 10 ปีพุ่งเหนือค่าเฉลี่ยหรือ TIP ส่งสัญญาณเงินเฟ้อ -> เทน้ำหนักสู่ Inflation Canary (GLD/DBC/TIP) และหลบพันธบัตรยาว",
    },
}

RAW_REGIME_TILTS = {
    "CALM_BULL": np.array([1.25, 0.95, 0.95, 1.25, 0.70], dtype=float),
    "CHOP_SIDEWAYS": np.array([0.80, 1.25, 0.95, 0.85, 1.35], dtype=float),
    "DEFLATION_CRASH": np.array([0.60, 1.35, 1.35, 0.75, 1.00], dtype=float),
    "INFLATION_RATE_SHOCK": np.array([0.55, 1.25, 1.65, 0.70, 1.00], dtype=float),
}

HISTORICAL_REGIMES = [
    ("Bull Expansion (2012–2019)", "2012-01-03", "2019-12-31"),
    ("Sideways Chop (2015–2016)", "2015-01-02", "2016-12-30"),
    ("COVID Crash & Recovery (2020)", "2020-01-02", "2020-12-31"),
    ("Inflation Dual-Crash (2022)", "2022-01-03", "2022-12-30"),
    ("High-Rate AI Cycle (2023–2026)", "2023-01-03", "2099-12-31"),
]

_SUB_CACHE_LOCK = threading.Lock()
_SUB_ENGINE_CACHE: dict[tuple, dict[str, Any]] = {}


def _prices_cache_key(prices: pd.DataFrame) -> tuple:
    cols = tuple(prices.columns)
    n = len(prices)
    last_dt = prices.index[-1].strftime("%Y-%m-%d") if n else ""
    checksum = round(float(np.nansum(prices.to_numpy(dtype=float))), 4)
    return (cols, n, last_dt, checksum)


def _align_to_cols(w_df: pd.DataFrame, cols: list[str], index: pd.DatetimeIndex) -> np.ndarray:
    arr = np.zeros((len(index), len(cols)), dtype=float)
    col_map = {c: idx for idx, c in enumerate(cols)}
    for c in w_df.columns:
        if c in col_map:
            arr[:, col_map[c]] = w_df[c].reindex(index).fillna(0.0).values
    return arr


def _get_sub_engines(prices: pd.DataFrame) -> dict[str, Any]:
    key = _prices_cache_key(prices)
    with _SUB_CACHE_LOCK:
        if key in _SUB_ENGINE_CACHE:
            return _SUB_ENGINE_CACHE[key]

    union_cols = list(
        dict.fromkeys(
            [
                t
                for t in [
                    "SPY", "QQQ", "IWM", "EFA", "XLK", "XLV", "GLD", "DBC",
                    "HYG", "IEF", "TLT", "TIP", "KO", "PEP", "SHY",
                ]
                if t in prices.columns
            ]
        )
    )
    if "SHY" not in union_cols:
        union_cols.append("SHY")

    idx = prices.index
    sub_ids = [
        "vol_managed",
        "ai_rate_aware_macro",
        "credit_trend_canary",
        "ai_hybrid_canary_mom",
        "ewmac_carver",
        "hmm_regime",
        "ai_vol_scaled_trend_mom",
        "rsi2_limit_scaled",
        "kalman_pairs",
    ]
    raw_w: dict[str, np.ndarray] = {}
    for sid in sub_ids:
        meta = STRATEGIES[sid]
        w_df = meta["fn"](prices, meta["default_params"])
        raw_w[sid] = _align_to_cols(w_df, union_cols, idx)

    engine_w = {
        "E1_growth_vol": raw_w["vol_managed"],
        "E2_macro_credit": 0.50 * raw_w["ai_rate_aware_macro"] + 0.50 * raw_w["credit_trend_canary"],
        "E3_inflation_crisis": 0.65 * raw_w["ai_hybrid_canary_mom"] + 0.35 * raw_w["ewmac_carver"],
        "E4_hmm_trend": 0.50 * raw_w["hmm_regime"] + 0.50 * raw_w["ai_vol_scaled_trend_mom"],
        "E5_uncorr_sat": 0.50 * raw_w["rsi2_limit_scaled"] + 0.50 * raw_w["kalman_pairs"],
    }

    asset_rets = prices[union_cols].pct_change().fillna(0.0).to_numpy(dtype=float)
    risky_mask = np.array([c != "SHY" for c in union_cols], dtype=bool)

    engine_rets: dict[str, np.ndarray] = {}
    engine_traded: dict[str, np.ndarray] = {}
    for eid, w_arr in engine_w.items():
        exec_w = np.zeros_like(w_arr)
        exec_w[1:] = w_arr[:-1]
        risky_exec = exec_w[:, risky_mask]
        traded = np.zeros(len(idx), dtype=float)
        traded[1:] = np.sum(np.abs(risky_exec[1:] - risky_exec[:-1]), axis=1)
        traded[0] = np.sum(np.abs(risky_exec[0]))
        net_r = np.sum(exec_w * asset_rets, axis=1) - traded * (DEFAULT_COST_BPS / 10000.0)
        engine_rets[eid] = net_r
        engine_traded[eid] = traded

    payload = {
        "cols": union_cols,
        "risky_mask": risky_mask,
        "asset_rets": asset_rets,
        "engine_w": engine_w,
        "engine_rets_df": pd.DataFrame(engine_rets, index=idx),
        "engine_traded": engine_traded,
    }
    with _SUB_CACHE_LOCK:
        if len(_SUB_ENGINE_CACHE) >= 6:
            _SUB_ENGINE_CACHE.clear()
        _SUB_ENGINE_CACHE[key] = payload
    return payload


def _compute_causal_regimes(prices: pd.DataFrame) -> tuple[list[str], dict[str, Any]]:
    idx = prices.index
    fred = get_fred_macro(force_refresh=False).reindex(idx).ffill()
    vix = (fred["VIXCLS"] if "VIXCLS" in fred.columns else pd.Series(18.0, index=idx)).ffill().fillna(18.0)
    baa = (fred["BAA10Y"] if "BAA10Y" in fred.columns else pd.Series(2.0, index=idx)).ffill().fillna(2.0)
    dgs10 = (fred["DGS10"] if "DGS10" in fred.columns else pd.Series(2.5, index=idx)).ffill().fillna(2.5)

    baa_ma = baa.rolling(252, min_periods=60).mean()
    dgs10_ma = dgs10.rolling(126, min_periods=40).mean()

    hyg_ief = (prices["HYG"] / prices["IEF"]) if ("HYG" in prices.columns and "IEF" in prices.columns) else pd.Series(1.0, index=idx)
    hyg_ief_ma = hyg_ief.rolling(100, min_periods=40).mean()

    spy_6m = prices["SPY"] / prices["SPY"].shift(126) - 1.0
    spy_sma150 = prices["SPY"].rolling(150, min_periods=60).mean()

    if "TIP" in prices.columns and "SHY" in prices.columns:
        tip_6m = prices["TIP"] / prices["TIP"].shift(126) - 1.0
        shy_6m = prices["SHY"] / prices["SHY"].shift(126) - 1.0
        tip_ex_6m = tip_6m - shy_6m
    else:
        tip_ex_6m = pd.Series(0.0, index=idx)

    vix_arr = vix.to_numpy(dtype=float)
    baa_arr = baa.to_numpy(dtype=float)
    baa_ma_arr = baa_ma.to_numpy(dtype=float)
    dgs10_arr = dgs10.to_numpy(dtype=float)
    dgs10_ma_arr = dgs10_ma.to_numpy(dtype=float)
    credit_arr = hyg_ief.to_numpy(dtype=float)
    credit_ma_arr = hyg_ief_ma.to_numpy(dtype=float)
    spy_6m_arr = spy_6m.to_numpy(dtype=float)
    spy_px_arr = prices["SPY"].to_numpy(dtype=float)
    spy_ma_arr = spy_sma150.to_numpy(dtype=float)
    tip_ex_arr = tip_ex_6m.to_numpy(dtype=float)

    regimes: list[str] = []
    for i in range(len(idx)):
        v = vix_arr[i]
        sp = baa_arr[i]
        sp_avg = baa_ma_arr[i] if np.isfinite(baa_ma_arr[i]) else sp
        r10 = dgs10_arr[i]
        r10_avg = dgs10_ma_arr[i] if np.isfinite(dgs10_ma_arr[i]) else r10
        cr = credit_arr[i]
        cr_avg = credit_ma_arr[i] if np.isfinite(credit_ma_arr[i]) else cr
        s6 = spy_6m_arr[i] if np.isfinite(spy_6m_arr[i]) else 0.05
        tip_ex = tip_ex_arr[i] if np.isfinite(tip_ex_arr[i]) else 0.0
        spy_weak = np.isfinite(spy_ma_arr[i]) and (spy_px_arr[i] < spy_ma_arr[i])

        rate_shock = (r10 > r10_avg + 0.40) or (tip_ex < -0.02 and spy_weak)
        credit_stress = (cr < cr_avg * 0.985) and spy_weak
        stress = (v >= 23.0) or (sp > sp_avg + 0.35) or credit_stress

        if rate_shock and (stress or spy_weak):
            regimes.append("INFLATION_RATE_SHOCK")
        elif stress:
            regimes.append("DEFLATION_CRASH")
        elif (-0.04 <= s6 <= 0.08) or (17.0 <= v < 23.0):
            regimes.append("CHOP_SIDEWAYS")
        else:
            regimes.append("CALM_BULL")

    latest_signals = {
        "vix": round(float(vix_arr[-1]), 2),
        "baa10y": round(float(baa_arr[-1]), 2),
        "baa10y_ma252": round(float(baa_ma_arr[-1]) if np.isfinite(baa_ma_arr[-1]) else float(baa_arr[-1]), 2),
        "dgs10": round(float(dgs10_arr[-1]), 2),
        "dgs10_ma126": round(float(dgs10_ma_arr[-1]) if np.isfinite(dgs10_ma_arr[-1]) else float(dgs10_arr[-1]), 2),
        "hyg_ief_above_ma": bool(credit_arr[-1] >= credit_ma_arr[-1]) if np.isfinite(credit_ma_arr[-1]) else True,
        "spy_6m_pct": round(float(spy_6m_arr[-1]) * 100.0 if np.isfinite(spy_6m_arr[-1]) else 0.0, 2),
        "tip_excess_6m_pct": round(float(tip_ex_arr[-1]) * 100.0 if np.isfinite(tip_ex_arr[-1]) else 0.0, 2),
    }
    return regimes, latest_signals


def compute_omni_meta_details(prices: pd.DataFrame, params: Optional[dict[str, Any]] = None) -> dict[str, Any]:
    """Compute causal weights, regime series, 5-engine weights, and trade-netting audit."""
    p = params or {}
    target_vol = float(p.get("target_vol", 0.115))
    tilt_strength = float(p.get("regime_tilt_strength", 0.70))
    inertia_buf = float(p.get("inertia_buf", 0.10))
    dd_trigger = abs(float(p.get("dd_ladder_trigger", 10.0))) / 100.0
    max_exp = float(p.get("max_exposure", 1.25))
    rebal_days = int(p.get("rebalance_days", 5))
    vol_win = int(p.get("vol_window", 21))

    sub = _get_sub_engines(prices)
    cols = sub["cols"]
    risky_mask = sub["risky_mask"]
    asset_rets = sub["asset_rets"]
    engine_w = sub["engine_w"]
    eng_rets_df = sub["engine_rets_df"]
    idx = prices.index
    n = len(idx)
    n_cols = len(cols)
    col_shy = cols.index("SHY")

    regimes, latest_signals = _compute_causal_regimes(prices)
    month_mask = _month_end_mask(idx)

    # Layer A: Causal monthly expanding HRP weights on vol-normalized sub-engines
    # (normalizing each engine causally to equal target vol prevents low-vol cash sleeves from
    #  monopolizing capital in inverse-variance HRP bisection)
    eng_vol_roll = eng_rets_df.rolling(60, min_periods=20).std() * math.sqrt(TRADING_DAYS)
    eng_norm_rets = eng_rets_df / eng_vol_roll.clip(lower=0.04).shift(1).fillna(0.10) * 0.10

    hrp_base_arr = np.full((n, 5), 0.20, dtype=float)
    cur_hrp = np.full(5, 0.20, dtype=float)
    for i in range(n):
        if i >= 252 and month_mask[i]:
            try:
                hrp_res = portfolio_optimizer.compute_hrp_weights(eng_norm_rets.iloc[: i + 1])
                raw_hrp = np.array([hrp_res["weights"][eid] for eid in ENGINE_IDS], dtype=float)
                # Bound each engine's base capital share in [10%, 35%] so all 5 engines contribute
                raw_hrp = np.clip(raw_hrp, 0.10, 0.35)
                cur_hrp = raw_hrp / float(np.sum(raw_hrp))
            except Exception:
                pass
        hrp_base_arr[i] = cur_hrp

    # Layer B & C: Regime tilt + Consolidated Netting + Vol Targeting + Causal DD Ladder + Inertia
    stack_w = np.stack([engine_w[eid] for eid in ENGINE_IDS], axis=0)  # (5, n, n_cols)
    final_w = np.zeros((n, n_cols), dtype=float)
    eng_eff_hist = np.zeros((n, 5), dtype=float)
    unnetted_trade = np.zeros(n, dtype=float)

    current_w = np.zeros(n_cols, dtype=float)
    current_w[col_shy] = 1.0
    prev_target = np.zeros(n_cols, dtype=float)
    prev_target[col_shy] = 1.0

    # Causal equity & drawdown tracker using T+1 executed weights on past days only
    eq = 1.0
    peak_eq = 1.0
    dd_scale = 1.0

    for i in range(n):
        if i > 0:
            # Update causal equity from yesterday's weight * today's return (before deciding today's close target)
            day_r = float(np.sum(final_w[i - 1] * asset_rets[i]))
            eq = max(eq * (1.0 + day_r), 1e-6)
            if eq > peak_eq:
                peak_eq = eq
            cur_dd = eq / peak_eq - 1.0
            if cur_dd <= -(dd_trigger + 0.05):
                dd_scale = 0.65
            elif cur_dd <= -dd_trigger:
                dd_scale = 0.80
            elif cur_dd >= -(dd_trigger * 0.60):
                dd_scale = 1.00

        raw_mult = RAW_REGIME_TILTS[regimes[i]]
        eff_mult = 1.0 + tilt_strength * (raw_mult - 1.0)
        eff_eng = hrp_base_arr[i] * eff_mult
        s_eng = float(np.sum(eff_eng))
        if s_eng > 0.0:
            eff_eng = eff_eng / s_eng
        eng_eff_hist[i] = eff_eng

        if i < 252:
            final_w[i] = current_w
            continue

        # Consolidated net target before vol scaling
        w_blend = np.tensordot(eff_eng, stack_w[:, i, :], axes=(0, 0))  # (n_cols,)

        # Track what 5 separate sleeves would trade (un-netted baseline)
        if i > 252:
            unnetted_trade[i] = float(
                sum(
                    eff_eng[k] * np.sum(np.abs(stack_w[k, i, risky_mask] - stack_w[k, i - 1, risky_mask]))
                    for k in range(5)
                )
            )

        if i % max(rebal_days, 1) == 0:
            # Trailing vol of blended target portfolio (causal [:i+1])
            hist_rets = asset_rets[max(0, i - vol_win + 1) : i + 1]
            port_hist = hist_rets @ w_blend
            if len(port_hist) >= 10:
                p_vol = float(np.std(port_hist, ddof=1) * math.sqrt(TRADING_DAYS))
            else:
                p_vol = target_vol
            vol_scale = float(np.clip(target_vol / max(p_vol, 0.03), 0.35, max_exp))
            combined_scale = min(vol_scale * dd_scale, max_exp)

            target_w = np.zeros(n_cols, dtype=float)
            target_w[risky_mask] = w_blend[risky_mask] * combined_scale
            risky_sum = float(np.sum(target_w[risky_mask]))
            if risky_sum > max_exp and risky_sum > 0.0:
                target_w[risky_mask] *= max_exp / risky_sum
                risky_sum = max_exp
            target_w[col_shy] = 1.0 - risky_sum

            # 10% Position Inertia Buffer
            changed = False
            for j in range(n_cols):
                if j == col_shy:
                    continue
                if abs(target_w[j] - current_w[j]) > inertia_buf * max(abs(target_w[j]), 0.03):
                    current_w[j] = target_w[j]
                    changed = True
            if changed:
                r_sum = float(np.sum(current_w[risky_mask]))
                if r_sum > max_exp and r_sum > 0.0:
                    current_w[risky_mask] *= max_exp / r_sum
                    r_sum = max_exp
                current_w[col_shy] = 1.0 - r_sum
            prev_target = target_w

        final_w[i] = current_w

    weights_df = pd.DataFrame(final_w, index=idx, columns=cols)
    regime_series = pd.Series(regimes, index=idx, name="regime")
    engine_weights_df = pd.DataFrame(eng_eff_hist, index=idx, columns=ENGINE_IDS)

    # Calculate netted risky turnover vs un-netted turnover over eval period
    eval_mask = idx >= pd.Timestamp(DEFAULT_EVAL_START)
    exec_risky = weights_df.shift(1).fillna(0.0).iloc[:, risky_mask].to_numpy(dtype=float)
    netted_daily = np.zeros(n, dtype=float)
    netted_daily[1:] = np.sum(np.abs(exec_risky[1:] - exec_risky[:-1]), axis=1)

    unnetted_ann = float(np.mean(unnetted_trade[eval_mask]) * TRADING_DAYS * 100.0)
    netted_ann = float(np.mean(netted_daily[eval_mask]) * TRADING_DAYS * 100.0)
    reduction_pct = ((unnetted_ann - netted_ann) / unnetted_ann * 100.0) if unnetted_ann > 1e-6 else 0.0
    fee_saved_bps = max(0.0, (unnetted_ann - netted_ann) / 100.0 * DEFAULT_COST_BPS)

    latest_eng = {eid: round(float(eng_eff_hist[-1, k]) * 100.0, 1) for k, eid in enumerate(ENGINE_IDS)}
    return {
        "weights": weights_df,
        "regime_series": regime_series,
        "engine_weights_df": engine_weights_df,
        "latest_regime": regimes[-1],
        "latest_signals": latest_signals,
        "latest_engine_weights": latest_eng,
        "netting_savings": {
            "unnetted_turnover_pct": round(unnetted_ann, 1),
            "netted_turnover_pct": round(netted_ann, 1),
            "reduction_pct": round(max(0.0, reduction_pct), 1),
            "fee_saved_bps_yr": round(fee_saved_bps, 1),
        },
    }


def strat_omni_all_regime_meta(prices: pd.DataFrame, params: dict[str, Any]) -> pd.DataFrame:
    """Return strictly causal daily target weights for the 5-in-1 Omni All-Regime Meta-Strategy."""
    return compute_omni_meta_details(prices, params)["weights"]


def build_meta_strategy_report(
    prices: pd.DataFrame,
    params: Optional[dict[str, Any]] = None,
    cost_bps: float = DEFAULT_COST_BPS,
    eval_start: str = DEFAULT_EVAL_START,
    oos_start: str = DEFAULT_OOS_START,
) -> dict[str, Any]:
    """Run full backtest + 5-historical-regime scorecard + live regime compass + netting audit."""
    meta = STRATEGIES["omni_all_regime_meta"]
    used_params = dict(meta["default_params"])
    if params:
        used_params.update(params)

    details = compute_omni_meta_details(prices, used_params)
    target_w = details["weights"]
    bt = backtester.run_strategy_backtest(
        "omni_all_regime_meta",
        prices,
        params=used_params,
        cost_bps=cost_bps,
        eval_start=eval_start,
        oos_start=oos_start,
        trial_source="meta_lab",
    )

    # Reconstruct net daily returns on eval period for exact 5-regime & regime-compass breakdown
    exec_w = target_w.shift(1).fillna(0.0)
    asset_rets = prices[exec_w.columns].pct_change().fillna(0.0)
    eval_ts = pd.Timestamp(bt["eval_start"])
    exec_eval = exec_w.loc[eval_ts:]
    rets_eval = asset_rets.loc[eval_ts:]
    risky_cols = [c for c in exec_eval.columns if c != RISK_FREE_TICKER]
    traded = exec_eval[risky_cols].diff().abs().sum(axis=1).fillna(exec_eval[risky_cols].iloc[0].abs().sum())
    net_ret = (exec_eval * rets_eval).sum(axis=1) - traded * (float(cost_bps) / 10000.0)
    bench_ret = prices[BENCHMARK_TICKER].pct_change().loc[eval_ts:].fillna(0.0)
    rf_ret = prices[RISK_FREE_TICKER].pct_change().loc[eval_ts:].fillna(0.0)

    # 1. 5-Historical-Regime Scorecard vs SPY
    regime_scorecard = []
    wins = 0
    for name, s_str, e_str in HISTORICAL_REGIMES:
        sub_r = net_ret.loc[s_str:e_str]
        sub_b = bench_ret.loc[sub_r.index]
        sub_rf = rf_ret.loc[sub_r.index]
        if len(sub_r) < 30:
            continue
        m_sub = compute_period_metrics(sub_r, sub_b, rf_ret=sub_rf, turnover=traded.loc[sub_r.index])
        b_sub = compute_period_metrics(sub_b, sub_b, rf_ret=sub_rf, turnover=None)
        # In positive bull windows check Sharpe/DD balance; in crash/chop check excess return or Sharpe beat
        beat_spy = (m_sub["sharpe"] >= b_sub["sharpe"]) or (m_sub["cagr_pct"] > b_sub["cagr_pct"])
        if beat_spy:
            wins += 1
        regime_scorecard.append(
            {
                "regime_name": name,
                "start": sub_r.index[0].strftime("%Y-%m-%d"),
                "end": sub_r.index[-1].strftime("%Y-%m-%d"),
                "days": int(len(sub_r)),
                "meta_cagr_pct": m_sub["cagr_pct"],
                "spy_cagr_pct": b_sub["cagr_pct"],
                "excess_cagr_pct": round(m_sub["cagr_pct"] - b_sub["cagr_pct"], 2),
                "meta_sharpe": m_sub["sharpe"],
                "spy_sharpe": b_sub["sharpe"],
                "meta_mdd_pct": m_sub["max_drawdown_pct"],
                "spy_mdd_pct": b_sub["max_drawdown_pct"],
                "beat_spy_risk_adj": beat_spy,
            }
        )

    # 2. Performance inside each detected Causal Compass Regime
    reg_eval = details["regime_series"].reindex(net_ret.index)
    compass_perf = []
    for r_key, r_meta in REGIME_LABELS.items():
        mask = reg_eval == r_key
        cnt = int(mask.sum())
        pct_days = round(cnt / max(len(net_ret), 1) * 100.0, 1)
        if cnt >= 10:
            sub_r = net_ret.loc[mask]
            sub_b = bench_ret.loc[mask]
            sub_rf = rf_ret.loc[mask]
            ann_meta = float(((1.0 + sub_r).prod() ** (TRADING_DAYS / cnt) - 1.0) * 100.0)
            ann_spy = float(((1.0 + sub_b).prod() ** (TRADING_DAYS / cnt) - 1.0) * 100.0)
            ex_sd = float((sub_r - sub_rf).std(ddof=1))
            sh_meta = float((sub_r - sub_rf).mean() / ex_sd * math.sqrt(TRADING_DAYS)) if ex_sd > 1e-12 else 0.0
        else:
            ann_meta = 0.0
            ann_spy = 0.0
            sh_meta = 0.0
        compass_perf.append(
            {
                "regime_id": r_key,
                "name_th": r_meta["name_th"],
                "color": r_meta["color"],
                "days": cnt,
                "pct_days": pct_days,
                "meta_ann_pct": round(ann_meta, 2),
                "spy_ann_pct": round(ann_spy, 2),
                "meta_sharpe": round(sh_meta, 2),
            }
        )

    latest_r = details["latest_regime"]
    engine_breakdown = []
    for spec in ENGINE_SPECS:
        eid = spec["id"]
        engine_breakdown.append(
            {
                **spec,
                "weight_pct": details["latest_engine_weights"].get(eid, 0.0),
            }
        )

    return sanitize_json(
        {
            "strategy_id": "omni_all_regime_meta",
            "params": used_params,
            "cost_bps": float(cost_bps),
            "backtest": bt,
            "regime_scorecard": regime_scorecard,
            "regime_wins": wins,
            "compass_distribution": compass_perf,
            "live_compass": {
                "regime_id": latest_r,
                "regime_info": REGIME_LABELS[latest_r],
                "signals": details["latest_signals"],
                "engine_weights": engine_breakdown,
                "latest_asset_weights": bt["metrics"]["latest_weights"],
            },
            "netting_savings": details["netting_savings"],
        }
    )
