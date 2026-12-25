"""Institutional Risk Overlays: Tail-5% Crisis Correlation, Profit-Sweep Vault,
Equity-Curve Circuit Breaker, and 4-Regime Allocation Map.
"""

from __future__ import annotations

import math
from typing import Any, Optional

import numpy as np
import pandas as pd

from config import BENCHMARK_TICKER, DEFAULT_EVAL_START, RISK_FREE_TICKER
from metrics import TRADING_DAYS, compute_equity_and_drawdown, sanitize_json
from strategies import STRATEGIES

_CORE_CROSS_ASSETS: list[tuple[str, str]] = [
    ("SPY", "S&P 500"),
    ("QQQ", "Nasdaq-100"),
    ("TLT", "US 20Y Bond"),
    ("GLD", "Gold ETF"),
    ("XAUUSD", "XAUUSD Spot"),
    ("USOIL", "WTI Oil"),
    ("USDJPY", "USD/JPY"),
    ("EURUSD", "EUR/USD"),
    ("BTCUSD", "Bitcoin"),
]

REGIME_ALLOCATION_TABLE: dict[str, dict[str, Any]] = {
    "LOW_VOL_BULL": {
        "label": "Low-Vol Bull",
        "label_th": "ขาขึ้นผันผวนต่ำ (Trend & Momentum)",
        "color": "#10b981",
        "rule_th": "SPY > SMA200 • Vol/VIX ต่ำ • Breadth แข็งแกร่ง",
        "buckets": {
            "trend": 0.25,
            "momentum": 0.35,
            "mean_rev": 0.05,
            "all_weather": 0.20,
            "exness_ls": 0.10,
            "cash_shy": 0.05,
        },
    },
    "HIGH_VOL_BULL": {
        "label": "High-Vol Bull",
        "label_th": "ขาขึ้นผันผวนสูง (Selective Risk-On)",
        "color": "#38bdf8",
        "rule_th": "SPY > SMA200 • แต่ VIX ≥ 18 หรือ 20D Vol ≥ 18%",
        "buckets": {
            "trend": 0.25,
            "momentum": 0.20,
            "mean_rev": 0.05,
            "all_weather": 0.25,
            "exness_ls": 0.15,
            "cash_shy": 0.10,
        },
    },
    "CHOP": {
        "label": "Chop / Sideways",
        "label_th": "ตลาดไซด์เวย์ / ไร้เทรนด์ (Mean-Rev & Cash)",
        "color": "#f59e0b",
        "rule_th": "|SPY − SMA200| ≤ 3% หรือ Kaufman ER20 < 0.28",
        "buckets": {
            "trend": 0.10,
            "momentum": 0.10,
            "mean_rev": 0.25,
            "all_weather": 0.15,
            "exness_ls": 0.15,
            "cash_shy": 0.25,
        },
    },
    "BEAR_CRASH": {
        "label": "Bear / Crash",
        "label_th": "ขาลง / วิกฤต (Defensive Hedge & SHY)",
        "color": "#f43f5e",
        "rule_th": "SPY < SMA200 และ (VIX ≥ 22 หรือ Vol ≥ 22% หรือ Breadth < 40%)",
        "buckets": {
            "trend": 0.10,
            "momentum": 0.00,
            "mean_rev": 0.05,
            "all_weather": 0.25,
            "exness_ls": 0.25,
            "cash_shy": 0.35,
        },
    },
}

BUCKET_LABELS: dict[str, tuple[str, str]] = {
    "trend": ("Trend Following", "#38bdf8"),
    "momentum": ("Momentum & Rotation", "#10b981"),
    "mean_rev": ("Mean Reversion", "#a855f7"),
    "all_weather": ("All-Weather / Risk Parity", "#eab308"),
    "exness_ls": ("Exness L/S Hedge", "#f97316"),
    "cash_shy": ("Cash / SHY T-Bills", "#94a3b8"),
}

_BUCKET_CANDIDATES: dict[str, list[str]] = {
    "trend": ["tsmom", "ewmac_carver", "vol_target_trend", "ai_vol_scaled_trend_mom"],
    "momentum": ["apex_kelly_etf_1x", "stock_clenow_mom_rot", "global_multi_asset_btc_rot", "quant_vi_quality_compounder", "dual_momentum"],
    "mean_rev": ["rsi2_limit_scaled", "bollinger_mr", "ai_combo_mr_mom", "rsi2_reversion"],
    "all_weather": ["dalio_all_weather_dynamic", "ai_rate_aware_macro", "omni_all_regime_meta", "credit_trend_canary"],
    "exness_ls": ["ai_exness_uncorr_nexus_ls", "ai_exness_apex_macro_ls", "ai_exness_gold_barbell_ls", "exness_xau_macro_ls"],
}


def _safe_corr_matrix(df: pd.DataFrame, order: list[str]) -> np.ndarray:
    if df.empty or len(df) < 3:
        m = np.eye(len(order), dtype=float)
        return m
    c = df[order].corr().fillna(0.0).to_numpy(dtype=float)
    c = np.clip(c, -1.0, 1.0)
    c = 0.5 * (c + c.T)
    np.fill_diagonal(c, 1.0)
    return c


def _mean_off_diag(mat: np.ndarray) -> float:
    k = mat.shape[0]
    if k <= 1:
        return 0.0
    iu = np.triu_indices(k, k=1)
    vals = mat[iu]
    vals = vals[np.isfinite(vals)]
    return float(np.mean(vals)) if len(vals) else 0.0


def compute_tail_correlation_analysis(
    returns_df: pd.DataFrame,
    order: Optional[list[str]] = None,
    tail_quantile: float = 0.05,
    labels_map: Optional[dict[str, str]] = None,
    stress_series: Optional[pd.Series] = None,
) -> dict[str, Any]:
    """Compare Normal-regime correlation matrix vs Drawdown/High-Vol Stress-State correlation matrix."""
    clean = returns_df.dropna(how="all").fillna(0.0)
    cols = [c for c in (order or list(clean.columns)) if c in clean.columns]
    if len(cols) < 2 or len(clean) < 40:
        return sanitize_json(
            {
                "computed": False,
                "labels": cols,
                "normal_matrix": [[1.0 if i == j else 0.0 for j in range(len(cols))] for i in range(len(cols))],
                "crisis_matrix": [[1.0 if i == j else 0.0 for j in range(len(cols))] for i in range(len(cols))],
                "delta_matrix": [[0.0 for _ in range(len(cols))] for _ in range(len(cols))],
                "avg_normal_corr": 0.0,
                "avg_crisis_corr": 0.0,
                "corr_spike": 0.0,
                "diversification_collapse_pct": 0.0,
                "worst_pairs": [],
                "n_normal_days": int(len(clean)),
                "n_crisis_days": 0,
                "tail_quantile_pct": round(float(tail_quantile) * 100.0, 1),
            }
        )

    sub = clean[cols]
    ref_ret = (
        pd.to_numeric(stress_series, errors="coerce").reindex(sub.index).fillna(0.0).astype(float)
        if stress_series is not None
        else sub.mean(axis=1)
    )
    q = float(np.clip(tail_quantile, 0.03, 0.20))
    ref_eq = (1.0 + ref_ret).cumprod()
    ref_dd = ref_eq / ref_eq.cummax() - 1.0
    ref_vol20 = ref_ret.rolling(20, min_periods=10).std(ddof=1)
    dd_cut = float(ref_dd.quantile(q))
    vol_clean = ref_vol20.dropna()
    vol_cut = float(vol_clean.quantile(1.0 - q)) if len(vol_clean) else float("inf")
    crisis_mask = (ref_dd <= dd_cut) | (ref_vol20 >= vol_cut)
    normal_mask = ~crisis_mask

    # Ensure enough crisis observations (floor 20 days if history allows)
    if int(crisis_mask.sum()) < 20 and len(sub) >= 60:
        order_idx = np.argsort(ref_dd.to_numpy(dtype=float))[:20]
        crisis_mask = pd.Series(False, index=sub.index)
        crisis_mask.iloc[order_idx] = True
        normal_mask = ~crisis_mask

    n_mat = _safe_corr_matrix(sub.loc[normal_mask], cols)
    c_mat = _safe_corr_matrix(sub.loc[crisis_mask], cols)
    d_mat = np.clip(c_mat - n_mat, -2.0, 2.0)

    avg_n = _mean_off_diag(n_mat)
    avg_c = _mean_off_diag(c_mat)
    spike = avg_c - avg_n

    # Diversification benefit collapses when avg correlation converges toward +1.0
    div_n = max(1e-6, 1.0 - max(0.0, avg_n))
    div_c = max(0.0, 1.0 - max(0.0, avg_c))
    collapse_pct = max(0.0, min(100.0, ((div_n - div_c) / div_n) * 100.0))

    pairs: list[dict[str, Any]] = []
    k = len(cols)
    for i in range(k):
        for j in range(i + 1, k):
            nm_i = (labels_map or {}).get(cols[i], cols[i])
            nm_j = (labels_map or {}).get(cols[j], cols[j])
            nv = float(n_mat[i, j])
            cv = float(c_mat[i, j])
            dv = cv - nv
            pairs.append(
                {
                    "a": cols[i],
                    "b": cols[j],
                    "label": f"{nm_i} × {nm_j}",
                    "normal_corr": round(nv, 3),
                    "crisis_corr": round(cv, 3),
                    "delta_corr": round(dv, 3),
                }
            )
    pairs.sort(key=lambda r: (r["delta_corr"] * 0.6 + r["crisis_corr"] * 0.4), reverse=True)

    return sanitize_json(
        {
            "computed": True,
            "labels": cols,
            "normal_matrix": [[round(float(n_mat[i, j]), 3) for j in range(k)] for i in range(k)],
            "crisis_matrix": [[round(float(c_mat[i, j]), 3) for j in range(k)] for i in range(k)],
            "delta_matrix": [[round(float(d_mat[i, j]), 3) for j in range(k)] for i in range(k)],
            "avg_normal_corr": round(avg_n, 3),
            "avg_crisis_corr": round(avg_c, 3),
            "corr_spike": round(spike, 3),
            "diversification_collapse_pct": round(collapse_pct, 1),
            "tail_threshold_daily_pct": round(dd_cut * 100.0, 2),
            "worst_pairs": pairs[:6],
            "n_normal_days": int(normal_mask.sum()),
            "n_crisis_days": int(crisis_mask.sum()),
            "tail_quantile_pct": round(q * 100.0, 1),
        }
    )


def compute_cross_asset_tail_correlation(prices: pd.DataFrame, tail_quantile: float = 0.08) -> dict[str, Any]:
    """Compute Normal vs SPY Drawdown/High-Vol Stress-State correlation across global & Exness assets."""
    cols: list[str] = []
    lmap: dict[str, str] = {}
    for sym, label in _CORE_CROSS_ASSETS:
        if sym in prices.columns:
            s = pd.to_numeric(prices[sym], errors="coerce").dropna()
            if len(s) >= 200:
                cols.append(sym)
                lmap[sym] = label
    if len(cols) < 3:
        return {"computed": False, "labels": cols}
    rets = prices[cols].pct_change(fill_method=None).dropna(how="all").fillna(0.0).iloc[-2520:]
    stress_s = rets["SPY"] if "SPY" in rets.columns else None
    res = compute_tail_correlation_analysis(
        rets, order=cols, tail_quantile=tail_quantile, labels_map=lmap, stress_series=stress_s
    )
    res["display_names"] = [lmap.get(c, c) for c in cols]
    return res


def _summarize_wealth_curve(wealth: np.ndarray, daily_rets: np.ndarray, rf_arr: np.ndarray) -> dict[str, float]:
    n = len(daily_rets)
    years = max(n / float(TRADING_DAYS), 1e-6)
    init_v = max(float(wealth[0]), 1e-9)
    end_v = float(wealth[-1])
    total_ret = ((end_v / init_v) - 1.0) * 100.0
    cagr = ((max(end_v, 1e-9) / init_v) ** (1.0 / years) - 1.0) * 100.0
    peak = np.maximum.accumulate(wealth)
    dd = (wealth / np.maximum(peak, 1e-9) - 1.0) * 100.0
    mdd = float(np.min(dd))
    ex = daily_rets - rf_arr
    sd = float(np.std(ex, ddof=1)) if n > 2 else 0.0
    sr = (float(np.mean(ex)) / sd * math.sqrt(TRADING_DAYS)) if sd > 1e-10 else 0.0
    cal = (cagr / abs(mdd)) if abs(mdd) > 0.1 else 0.0
    return {
        "final_wealth": round(end_v, 2),
        "total_return_pct": round(total_ret, 2),
        "cagr_pct": round(cagr, 2),
        "sharpe": round(sr, 2),
        "max_dd_pct": round(mdd, 2),
        "calmar": round(cal, 2),
    }


def simulate_equity_overlays(
    daily_ret: pd.Series,
    rf_ret: Optional[pd.Series] = None,
    bench_ret: Optional[pd.Series] = None,
    *,
    initial_capital: float = 100000.0,
    sweep_trigger_pct: float = 15.0,
    skim_ratio_pct: float = 50.0,
    park_asset: str = "SHY",
    max_active_cap_usd: float = 0.0,
    ec_ma_days: int = 100,
    derisk_mult: float = 0.50,
    dd_hard_stop_pct: float = 0.0,
    max_points: int = 180,
) -> dict[str, Any]:
    """Strictly causal Profit-Sweep HWM Vault + Equity-Curve MA Circuit Breaker simulator."""
    ret_s = pd.to_numeric(daily_ret, errors="coerce").dropna().astype(float)
    n = len(ret_s)
    if n < 30:
        return sanitize_json({"computed": False, "error": "Insufficient history for overlay simulation"})

    idx = ret_s.index
    r_arr = ret_s.to_numpy(dtype=float)
    rf_arr = (
        pd.to_numeric(rf_ret, errors="coerce").reindex(idx).fillna(0.0).to_numpy(dtype=float)
        if rf_ret is not None
        else np.full(n, 0.03 / TRADING_DAYS, dtype=float)
    )
    spy_arr = (
        pd.to_numeric(bench_ret, errors="coerce").reindex(idx).fillna(0.0).to_numpy(dtype=float)
        if bench_ret is not None
        else rf_arr.copy()
    )

    cap0 = max(100.0, float(initial_capital or 100000.0))
    trig = float(np.clip(sweep_trigger_pct, 2.0, 200.0)) / 100.0
    skim = float(np.clip(skim_ratio_pct, 5.0, 100.0)) / 100.0
    park_key = str(park_asset or "SHY").upper()
    if park_key not in ("SHY", "SPY", "CASH"):
        park_key = "SHY"
    park_arr = rf_arr if park_key == "SHY" else (spy_arr if park_key == "SPY" else np.zeros(n, dtype=float))
    max_cap = float(max_active_cap_usd or 0.0)
    ma_len = max(20, min(int(ec_ma_days or 100), max(25, n // 2)))
    d_mult = float(np.clip(derisk_mult, 0.0, 1.0))
    hard_dd = -abs(float(dd_hard_stop_pct)) if float(dd_hard_stop_pct or 0.0) != 0.0 else 0.0

    # Precompute strictly causal raw equity curve & its MA/DD signal shifted by 1 day
    raw_w = np.empty(n, dtype=float)
    raw_w[0] = cap0
    for i in range(1, n):
        raw_w[i] = max(1e-6, raw_w[i - 1] * (1.0 + r_arr[i]))
    raw_s = pd.Series(raw_w, index=idx)
    raw_ma = raw_s.rolling(ma_len, min_periods=max(10, ma_len // 3)).mean().to_numpy(dtype=float)
    raw_peak = np.maximum.accumulate(raw_w)
    raw_dd_pct = (raw_w / np.maximum(raw_peak, 1e-9) - 1.0) * 100.0

    # Causal multiplier evaluated at close of i-1 for day i
    mult = np.ones(n, dtype=float)
    breaker_switches = 0
    for i in range(1, n):
        prev_eq = raw_w[i - 1]
        prev_ma = raw_ma[i - 1]
        m_i = 1.0
        if np.isfinite(prev_ma) and prev_eq < prev_ma:
            m_i = d_mult
        if hard_dd < 0.0 and raw_dd_pct[i - 1] <= hard_dd:
            m_i = min(m_i, min(d_mult, 0.25))
        mult[i] = m_i
        if i >= 2 and abs(mult[i] - mult[i - 1]) > 1e-6:
            breaker_switches += 1

    # Simulate 4 wealth trajectories
    brk_r = mult * r_arr + (1.0 - mult) * rf_arr
    brk_w = np.empty(n, dtype=float)
    brk_w[0] = cap0
    for i in range(1, n):
        brk_w[i] = max(1e-6, brk_w[i - 1] * (1.0 + brk_r[i]))

    def _run_sweep(active_rets: np.ndarray, record_ledger: bool = False) -> tuple[np.ndarray, np.ndarray, np.ndarray, list[dict[str, Any]]]:
        act_w = np.empty(n, dtype=float)
        vlt_w = np.empty(n, dtype=float)
        tot_w = np.empty(n, dtype=float)
        act = cap0
        vlt = 0.0
        hwm_ref = cap0
        ledger: list[dict[str, Any]] = []
        act_w[0] = act
        vlt_w[0] = vlt
        tot_w[0] = act + vlt
        for i in range(1, n):
            act = max(1e-6, act * (1.0 + active_rets[i]))
            vlt = max(0.0, vlt * (1.0 + park_arr[i]))
            swept = 0.0
            reason = ""
            # Optional active capital ceiling for compounding bots (prevent lot/margin blow-up)
            if max_cap > 0.0 and act > max_cap:
                swept = act - max_cap
                act = max_cap
                hwm_ref = act
                reason = f"CAP_LIMIT (${max_cap:,.0f})"
            elif act >= hwm_ref * (1.0 + trig):
                gain = act - hwm_ref
                swept = gain * skim
                act -= swept
                hwm_ref = act
                reason = f"HWM +{trig * 100.0:.0f}%"
            if swept > 0.0:
                vlt += swept
                if record_ledger:
                    ledger.append(
                        {
                            "date": idx[i].strftime("%Y-%m-%d"),
                            "reason": reason,
                            "swept_amount": round(swept, 2),
                            "vault_total": round(vlt, 2),
                            "active_after": round(act, 2),
                            "total_wealth": round(act + vlt, 2),
                            "park_asset": park_key,
                        }
                    )
            act_w[i] = act
            vlt_w[i] = vlt
            tot_w[i] = act + vlt
        return act_w, vlt_w, tot_w, ledger

    _, sw_vlt, sw_tot, _ = _run_sweep(r_arr, record_ledger=False)
    cb_act, cb_vlt, cb_tot, cb_ledger = _run_sweep(brk_r, record_ledger=True)

    sw_r = np.zeros(n, dtype=float)
    sw_r[1:] = (sw_tot[1:] / np.maximum(sw_tot[:-1], 1e-9)) - 1.0
    cb_r = np.zeros(n, dtype=float)
    cb_r[1:] = (cb_tot[1:] / np.maximum(cb_tot[:-1], 1e-9)) - 1.0

    m_raw = _summarize_wealth_curve(raw_w, r_arr, rf_arr)
    m_sw = _summarize_wealth_curve(sw_tot, sw_r, rf_arr)
    m_brk = _summarize_wealth_curve(brk_w, brk_r, rf_arr)
    m_cb = _summarize_wealth_curve(cb_tot, cb_r, rf_arr)

    time_derisked_pct = round(float(np.mean(mult < 0.999) * 100.0), 1)
    total_swept = round(float(sum(ev["swept_amount"] for ev in cb_ledger)), 2)
    vault_final = float(cb_vlt[-1])
    vault_pct = round((vault_final / max(float(cb_tot[-1]), 1e-9)) * 100.0, 1)

    if n > max_points:
        step = max(1, n // max_points)
        idxs = sorted(set(list(range(0, n, step)) + [0, n - 1, int(np.argmin(raw_dd_pct))]))
    else:
        idxs = list(range(n))

    return sanitize_json(
        {
            "computed": True,
            "params": {
                "initial_capital": round(cap0, 2),
                "sweep_trigger_pct": round(trig * 100.0, 1),
                "skim_ratio_pct": round(skim * 100.0, 1),
                "park_asset": park_key,
                "max_active_cap_usd": round(max_cap, 2),
                "ec_ma_days": ma_len,
                "derisk_mult": round(d_mult, 2),
                "dd_hard_stop_pct": round(hard_dd, 1),
            },
            "metrics": {
                "raw": m_raw,
                "sweep_only": {**m_sw, "vault_final": round(float(sw_vlt[-1]), 2)},
                "breaker_only": {**m_brk, "time_derisked_pct": time_derisked_pct, "n_switches": breaker_switches},
                "combined": {
                    **m_cb,
                    "active_final": round(float(cb_act[-1]), 2),
                    "vault_final": round(vault_final, 2),
                    "vault_pct_of_wealth": vault_pct,
                    "total_swept": total_swept,
                    "n_sweeps": len(cb_ledger),
                    "time_derisked_pct": time_derisked_pct,
                    "n_switches": breaker_switches,
                    "dd_saved_pct": round(m_cb["max_dd_pct"] - m_raw["max_dd_pct"], 2),
                    "sharpe_gain": round(m_cb["sharpe"] - m_raw["sharpe"], 2),
                },
            },
            "sweep_ledger": list(reversed(cb_ledger[-40:])),
            "curves": {
                "dates": [idx[i].strftime("%Y-%m-%d") for i in idxs],
                "raw": [round(float(raw_w[i]), 2) for i in idxs],
                "sweep_only": [round(float(sw_tot[i]), 2) for i in idxs],
                "breaker_only": [round(float(brk_w[i]), 2) for i in idxs],
                "combined": [round(float(cb_tot[i]), 2) for i in idxs],
                "combined_active": [round(float(cb_act[i]), 2) for i in idxs],
                "combined_vault": [round(float(cb_vlt[i]), 2) for i in idxs],
                "derisk_active": [int(mult[i] < 0.999) for i in idxs],
            },
        }
    )


def compute_regime_allocation_map(
    prices: pd.DataFrame,
    fred_df: Optional[pd.DataFrame],
    saved_backtests: dict[str, dict[str, Any]],
    rob_map: dict[str, dict[str, Any]],
    eval_start: str = DEFAULT_EVAL_START,
    cost_bps: float = 10.0,
) -> dict[str, Any]:
    """Classify market into 4 regimes (Low-Vol Bull, High-Vol Bull, Chop, Bear Crash),
    map target bucket & concrete live strategy weights, and prove causal switching alpha.
    """
    if BENCHMARK_TICKER not in prices.columns or RISK_FREE_TICKER not in prices.columns:
        return {"computed": False}

    spy = pd.to_numeric(prices[BENCHMARK_TICKER], errors="coerce").dropna()
    if len(spy) < 220:
        return {"computed": False}

    sma200 = spy.rolling(200).mean()
    spy_ret = spy.pct_change(fill_method=None).fillna(0.0)
    vol20 = spy_ret.rolling(20).std(ddof=1) * math.sqrt(TRADING_DAYS) * 100.0
    # 20D Kaufman Efficiency Ratio: |net move| / sum(|daily moves|) -> low means chop/sideways
    abs_chg = spy.diff().abs()
    er20 = (spy.diff(20).abs() / abs_chg.rolling(20).sum().replace(0.0, np.nan)).fillna(0.5)

    vix_s: Optional[pd.Series] = None
    if fred_df is not None and not fred_df.empty and "VIXCLS" in fred_df.columns:
        vix_s = pd.to_numeric(fred_df["VIXCLS"], errors="coerce").reindex(spy.index).ffill()

    def _classify_bar(dist_pct: float, vix_val: float, vol_val: float, er_val: float) -> str:
        eff_vol = vix_val if (math.isfinite(vix_val) and vix_val > 0.0) else vol_val
        if dist_pct < -2.0 and eff_vol >= 22.0:
            return "BEAR_CRASH"
        if dist_pct < -5.0:
            return "BEAR_CRASH"
        if abs(dist_pct) <= 3.0 or (er_val < 0.25 and dist_pct < 6.0):
            return "CHOP"
        if eff_vol >= 18.0:
            return "HIGH_VOL_BULL"
        return "LOW_VOL_BULL"

    # Compute causal daily regime label across history
    dist_arr = ((spy / sma200.replace(0.0, np.nan)) - 1.0).fillna(0.0).to_numpy(dtype=float) * 100.0
    vix_arr = vix_s.to_numpy(dtype=float) if vix_s is not None else np.full(len(spy), np.nan)
    vol_arr = vol20.fillna(15.0).to_numpy(dtype=float)
    er_arr = er20.fillna(0.5).to_numpy(dtype=float)

    regimes_hist: list[str] = [
        _classify_bar(dist_arr[i], vix_arr[i], vol_arr[i], er_arr[i]) for i in range(len(spy))
    ]
    regime_series = pd.Series(regimes_hist, index=spy.index)

    cur_regime_id = str(regime_series.iloc[-1])
    cur_meta = REGIME_ALLOCATION_TABLE[cur_regime_id]

    # Pick healthiest non-RED champion per bucket
    def _pick_bucket_champion(bucket_key: str) -> Optional[dict[str, Any]]:
        if bucket_key == "cash_shy":
            return {"id": "SHY", "name_en": "US 1-3Y Treasury (SHY)", "tier": "GREEN", "rob_score": 100.0}
        cands = _BUCKET_CANDIDATES.get(bucket_key, [])
        scored: list[tuple[float, str, str, float]] = []
        for sid in cands:
            bt = saved_backtests.get(sid)
            if not bt or sid not in STRATEGIES:
                continue
            tier = str(((bt.get("metrics") or {}).get("alpha_decay") or {}).get("tier") or "GREEN").upper()
            raw_r = rob_map.get(sid)
            rp = raw_r.get("payload") if isinstance(raw_r, dict) and isinstance(raw_r.get("payload"), dict) else (raw_r or {})
            rob_sc = float(((rp or {}).get("summary") or {}).get("score") or 50.0)
            tier_bonus = 30.0 if tier == "GREEN" else (12.0 if tier == "YELLOW" else -20.0)
            pass_bonus = 8.0 if bt.get("passed") else 0.0
            scored.append((rob_sc + tier_bonus + pass_bonus, sid, tier, rob_sc))
        if not scored:
            return None
        scored.sort(key=lambda x: x[0], reverse=True)
        _, best_sid, best_tier, best_rob = scored[0]
        return {
            "id": best_sid,
            "name_en": STRATEGIES[best_sid]["name_en"],
            "name_th": STRATEGIES[best_sid]["name_th"],
            "tier": best_tier,
            "rob_score": round(best_rob, 1),
        }

    champions: dict[str, dict[str, Any]] = {}
    for bk in BUCKET_LABELS.keys():
        pick = _pick_bucket_champion(bk)
        if pick:
            champions[bk] = pick

    live_engine_weights: list[dict[str, Any]] = []
    for bk, wt in cur_meta["buckets"].items():
        if wt <= 0.001 or bk not in champions:
            continue
        ch = champions[bk]
        lbl, col = BUCKET_LABELS[bk]
        live_engine_weights.append(
            {
                "bucket": bk,
                "bucket_label": lbl,
                "color": col,
                "strategy_id": ch["id"],
                "name_en": ch["name_en"],
                "tier": ch["tier"],
                "rob_score": ch["rob_score"],
                "weight_pct": round(wt * 100.0, 1),
            }
        )
    live_engine_weights.sort(key=lambda r: r["weight_pct"], reverse=True)

    # Historical causal Regime-Switching backtest using actual strategy net returns
    eval_ts = pd.Timestamp(eval_start)
    rf_ret = pd.to_numeric(prices[RISK_FREE_TICKER], errors="coerce").pct_change(fill_method=None).reindex(spy.index).fillna(0.0)

    bucket_rets: dict[str, pd.Series] = {"cash_shy": rf_ret}
    for bk in ("trend", "momentum", "mean_rev", "all_weather", "exness_ls"):
        ch = champions.get(bk)
        if not ch or ch["id"] not in STRATEGIES:
            bucket_rets[bk] = rf_ret
            continue
        sid = ch["id"]
        meta = STRATEGIES[sid]
        try:
            tw = meta["fn"](prices, dict(meta["default_params"]))
            ew = tw.shift(1).fillna(0.0)
            ar = prices[ew.columns].pct_change(fill_method=None).fillna(0.0)
            rc = [c for c in ew.columns if c != RISK_FREE_TICKER]
            tr = ew[rc].diff().abs().sum(axis=1).fillna(0.0) if rc else pd.Series(0.0, index=ew.index)
            nr = ((ew * ar).sum(axis=1) - tr * (float(cost_bps) / 10000.0)).reindex(spy.index).fillna(0.0)
            bucket_rets[bk] = nr
        except Exception:
            bucket_rets[bk] = rf_ret

    b_df = pd.DataFrame(bucket_rets).loc[eval_ts:].fillna(0.0)
    reg_eval = regime_series.loc[b_df.index]
    reg_prev = reg_eval.shift(1).bfill()  # Strictly causal T+1 regime switch!

    b_keys = list(BUCKET_LABELS.keys())
    sw_r = np.zeros(len(b_df), dtype=float)
    st_r = b_df[["trend", "momentum", "mean_rev", "all_weather", "exness_ls"]].mean(axis=1).to_numpy(dtype=float)
    b_vals = b_df[b_keys].to_numpy(dtype=float)

    prev_w = np.array([REGIME_ALLOCATION_TABLE[reg_prev.iloc[0]]["buckets"][k] for k in b_keys], dtype=float)
    n_switches = 0
    for i in range(len(b_df)):
        cur_w = np.array([REGIME_ALLOCATION_TABLE[reg_prev.iloc[i]]["buckets"][k] for k in b_keys], dtype=float)
        turn = float(np.sum(np.abs(cur_w - prev_w)))
        if turn > 0.01:
            n_switches += 1
        sw_r[i] = float(np.dot(cur_w, b_vals[i])) - turn * (float(cost_bps) / 10000.0)
        prev_w = cur_w

    rf_ev = rf_ret.reindex(b_df.index).fillna(0.0).to_numpy(dtype=float)
    sw_eq, _ = compute_equity_and_drawdown(pd.Series(sw_r, index=b_df.index))
    st_eq, _ = compute_equity_and_drawdown(pd.Series(st_r, index=b_df.index))
    sp_eq, _ = compute_equity_and_drawdown(spy_ret.reindex(b_df.index).fillna(0.0))

    sw_m = _summarize_wealth_curve(sw_eq.to_numpy(dtype=float), sw_r, rf_ev)
    st_m = _summarize_wealth_curve(st_eq.to_numpy(dtype=float), st_r, rf_ev)

    # Time distribution across 4 regimes
    vc = reg_eval.value_counts(normalize=True) * 100.0
    matrix_rows: list[dict[str, Any]] = []
    for rid, info in REGIME_ALLOCATION_TABLE.items():
        matrix_rows.append(
            {
                "id": rid,
                "label": info["label"],
                "label_th": info["label_th"],
                "color": info["color"],
                "rule_th": info["rule_th"],
                "is_active": rid == cur_regime_id,
                "hist_pct": round(float(vc.get(rid, 0.0)), 1),
                "weights_pct": {k: round(v * 100.0, 0) for k, v in info["buckets"].items()},
            }
        )

    n_ev = len(b_df)
    idxs = sorted(set(list(range(0, n_ev, max(1, n_ev // 150))) + [0, n_ev - 1])) if n_ev > 150 else list(range(n_ev))

    return sanitize_json(
        {
            "computed": True,
            "current_regime_id": cur_regime_id,
            "current_regime_label": cur_meta["label"],
            "current_regime_label_th": cur_meta["label_th"],
            "current_regime_color": cur_meta["color"],
            "signals": {
                "spy_dist_sma200_pct": round(float(dist_arr[-1]), 2),
                "vix_latest": round(float(vix_arr[-1]), 2) if math.isfinite(float(vix_arr[-1])) else None,
                "spy_vol20_pct": round(float(vol_arr[-1]), 2),
                "kaufman_er20": round(float(er_arr[-1]), 3),
            },
            "bucket_labels": {k: {"label": v[0], "color": v[1]} for k, v in BUCKET_LABELS.items()},
            "matrix": matrix_rows,
            "live_engine_weights": live_engine_weights,
            "hrp_seed_ids": [r["strategy_id"] for r in live_engine_weights if r["strategy_id"] != "SHY"],
            "backtest": {
                "regime_switched": sw_m,
                "static_equal": st_m,
                "n_switches": n_switches,
                "dd_saved_pct": round(sw_m["max_dd_pct"] - st_m["max_dd_pct"], 2),
                "sharpe_gain": round(sw_m["sharpe"] - st_m["sharpe"], 2),
                "curves": {
                    "dates": [b_df.index[i].strftime("%Y-%m-%d") for i in idxs],
                    "regime_eq": [round(float(sw_eq.iloc[i]), 2) for i in idxs],
                    "static_eq": [round(float(st_eq.iloc[i]), 2) for i in idxs],
                    "spy_eq": [round(float(sp_eq.iloc[i]), 2) for i in idxs],
                },
            },
        }
    )
