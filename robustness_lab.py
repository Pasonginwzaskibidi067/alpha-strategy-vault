"""Universal Monte Carlo & Robustness Validation Lab for AlphaVault Quant Lab.

Evaluates every strategy across 5 institutional robustness pillars:
1. Monte Carlo Path & Fan-Chart Simulation (Politis-Romano Stationary Block Bootstrap)
2. Monte Carlo Edge Significance & Circular Signal-Shift Permutation + Newey-West HAC
3. Execution Delay (T+1..T+5), Slippage Cost Ladder & Random Fill-Noise Stress
4. Historical Macro Crisis Regimes & Leave-One-Year-Out Jackknife Stability
5. Monte Carlo Joint Parameter Perturbation & Per-Parameter Sensitivity
"""

from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
import math
import multiprocessing
import time
from typing import Any, Optional

import numpy as np
import pandas as pd
from scipy.stats import kurtosis, norm, skew

import database as db
from config import BENCHMARK_TICKER, DEFAULT_COST_BPS, DEFAULT_EVAL_START, DEFAULT_OOS_START, RISK_FREE_TICKER
from data_loader import get_prices
from metrics import TRADING_DAYS, sanitize_json
from strategies import CUSTOM_TEMPLATES, STRATEGIES, run_custom_template

SQRT_252 = math.sqrt(TRADING_DAYS)

CRISIS_WINDOWS: list[tuple[str, str, str]] = [
    ("2015–16 China/Oil Selloff", "2015-05-01", "2016-02-29"),
    ("2018 Q4 Fed Tightening", "2018-09-20", "2018-12-24"),
    ("2020 COVID Crash", "2020-02-19", "2020-04-30"),
    ("2022 Rate-Hike Bear", "2022-01-03", "2022-12-30"),
    ("2023–24 AI Bull / High Rates", "2023-01-03", "2024-12-31"),
    ("2025–26 Live Out-of-Sample", "2025-01-02", "2099-12-31"),
]


# ==============================================================================
# Shared Numerical & Parameter Helpers
# ==============================================================================
def _annualized_sharpe_np(excess_arr: np.ndarray) -> float:
    arr = np.asarray(excess_arr, dtype=np.float64)
    arr = arr[np.isfinite(arr)]
    if len(arr) < 10:
        return 0.0
    sd = float(np.std(arr, ddof=1))
    if not math.isfinite(sd) or sd <= 1e-12:
        return 0.0
    val = float(np.mean(arr) / sd * SQRT_252)
    return val if math.isfinite(val) else 0.0


def _cagr_and_mdd_np(ret_arr: np.ndarray) -> tuple[float, float]:
    arr = np.asarray(ret_arr, dtype=np.float64)
    arr = np.where(np.isfinite(arr), arr, 0.0)
    if len(arr) == 0:
        return 0.0, 0.0
    eq = np.cumprod(np.maximum(1.0 + arr, 1e-9))
    peak = np.maximum.accumulate(eq)
    mdd = float(np.min(eq / peak - 1.0) * 100.0)
    years = max(len(arr) / TRADING_DAYS, 1e-6)
    terminal = float(eq[-1])
    cagr = ((terminal ** (1.0 / years)) - 1.0) * 100.0 if terminal > 0.0 else -100.0
    return (cagr if math.isfinite(cagr) else 0.0), (mdd if math.isfinite(mdd) else 0.0)


def _newey_west_tstat(excess_arr: np.ndarray, max_lag: int = 10) -> tuple[float, float]:
    """Compute Bartlett-kernel Newey-West HAC t-stat & one-sided normal p-value."""
    arr = np.asarray(excess_arr, dtype=np.float64)
    arr = arr[np.isfinite(arr)]
    n = len(arr)
    if n < 20:
        return 0.0, 0.5
    mu = float(np.mean(arr))
    u = arr - mu
    gamma0 = float(np.dot(u, u) / n)
    lrv = gamma0
    lag_cap = min(int(max_lag), max(1, n // 5))
    for lag in range(1, lag_cap + 1):
        w = 1.0 - lag / (lag_cap + 1.0)
        cov = float(np.dot(u[lag:], u[:-lag]) / n)
        lrv += 2.0 * w * cov
    lrv = max(lrv, 1e-18)
    se = math.sqrt(lrv / n)
    t_stat = mu / se if se > 1e-15 else 0.0
    if not math.isfinite(t_stat):
        return 0.0, 0.5
    p_val = float(norm.sf(t_stat))
    return t_stat, min(max(p_val, 1e-6), 1.0)


def _make_hist(values: np.ndarray, n_bins: int = 14) -> dict[str, Any]:
    vals = np.asarray(values, dtype=np.float64)
    vals = vals[np.isfinite(vals)]
    if len(vals) == 0:
        return {"bins": [], "counts": []}
    if float(np.ptp(vals)) <= 1e-9:
        return {"bins": [round(float(vals[0]), 3)], "counts": [int(len(vals))]}
    counts, edges = np.histogram(vals, bins=int(n_bins))
    bins = [round(float(0.5 * (edges[i] + edges[i + 1])), 3) for i in range(len(counts))]
    return {"bins": bins, "counts": [int(c) for c in counts]}


def _snap_param(val: float, p_min: float, p_max: float, p_step: float, p_type: str) -> Any:
    clamped = min(max(float(val), float(p_min)), float(p_max))
    if p_step > 0:
        snapped = float(p_min) + round((clamped - float(p_min)) / float(p_step)) * float(p_step)
        clamped = min(max(snapped, float(p_min)), float(p_max))
    if p_type == "int":
        return int(round(clamped))
    return round(float(clamped), 4)


def _is_valid_param_combo(cfg: dict[str, Any]) -> bool:
    for fast_k, slow_k in [("fast_sma", "slow_sma"), ("fast_win", "slow_win"), ("short_window", "long_window")]:
        if fast_k in cfg and slow_k in cfg and float(cfg[fast_k]) >= float(cfg[slow_k]):
            return False
    if "exit_z" in cfg and "entry_z" in cfg and float(cfg["exit_z"]) >= float(cfg["entry_z"]):
        return False
    if "exit_sma" in cfg and "trend_sma" in cfg and float(cfg["exit_sma"]) >= float(cfg["trend_sma"]):
        return False
    if "skip_days" in cfg and "lookback_days" in cfg and float(cfg["skip_days"]) >= float(cfg["lookback_days"]) * 0.5:
        return False
    if "vol_window" in cfg and float(cfg["vol_window"]) < 5:
        return False
    if "top_k" in cfg and float(cfg["top_k"]) < 1:
        return False
    return True


def _causal_net_returns(
    target_w: pd.DataFrame,
    prices: pd.DataFrame,
    cost_bps: float,
    eval_ts: pd.Timestamp,
    lag: int = 1,
) -> tuple[pd.Series, pd.Series]:
    """Strictly causal T+lag weight execution with transaction costs on risky turnover."""
    exec_w = target_w.shift(int(lag)).fillna(0.0)
    asset_rets = prices[exec_w.columns].pct_change(fill_method=None).fillna(0.0)
    exec_eval = exec_w.loc[eval_ts:]
    rets_eval = asset_rets.loc[eval_ts:]
    risky_cols = [c for c in exec_eval.columns if c != RISK_FREE_TICKER]
    if risky_cols:
        traded = (
            exec_eval[risky_cols]
            .diff()
            .abs()
            .sum(axis=1)
            .fillna(exec_eval[risky_cols].iloc[0].abs().sum())
        )
    else:
        traded = pd.Series(0.0, index=exec_eval.index, dtype=float)
    gross = (exec_eval * rets_eval).sum(axis=1)
    net = gross - traded * (float(cost_bps) / 10000.0)
    return net, traded


def _max_underwater_days_1d(ret_arr: np.ndarray) -> int:
    arr = np.asarray(ret_arr, dtype=np.float64)
    arr = np.where(np.isfinite(arr), arr, 0.0)
    if len(arr) == 0:
        return 0
    eq = np.cumprod(np.maximum(1.0 + arr, 1e-9))
    pk = np.maximum.accumulate(eq)
    not_uw = (eq / pk - 1.0) >= -1e-9
    pos_idx = np.arange(len(arr), dtype=np.int64)
    last_high = np.maximum.accumulate(np.where(not_uw, pos_idx, -1))
    return int(np.max(pos_idx - last_high))


def _max_consec_losses(arr: np.ndarray) -> int:
    best = 0
    cur = 0
    for x in arr:
        if x < 0.0:
            cur += 1
            if cur > best:
                best = cur
        else:
            cur = 0
    return int(best)


def compute_quant_tear_sheet(
    net_ret: pd.Series,
    bench_ret: Optional[pd.Series] = None,
    rf_ret: Optional[pd.Series] = None,
) -> dict[str, Any]:
    """Compute 35+ institutional Quant return-quality, tail-risk, Kelly, and CAPM metrics."""
    ret_s = net_ret.dropna().astype(float)
    n = len(ret_s)
    if n < 20:
        return sanitize_json({"computed": False})

    arr = ret_s.to_numpy(dtype=np.float64)
    rf_vec = (
        rf_ret.reindex(ret_s.index).fillna(0.0).to_numpy(dtype=np.float64)
        if rf_ret is not None
        else np.zeros(n, dtype=np.float64)
    )
    b_vec = (
        bench_ret.reindex(ret_s.index).fillna(0.0).to_numpy(dtype=np.float64)
        if bench_ret is not None
        else np.zeros(n, dtype=np.float64)
    )
    excess = arr - rf_vec
    b_excess = b_vec - rf_vec

    eq = np.cumprod(np.maximum(1.0 + arr, 1e-9))
    pk = np.maximum.accumulate(eq)
    dd_pct_vec = (eq / pk - 1.0) * 100.0
    total_ret_pct = (float(eq[-1]) - 1.0) * 100.0
    cagr_pct, mdd_pct = _cagr_and_mdd_np(arr)
    sharpe = _annualized_sharpe_np(excess)

    down_ex = np.minimum(excess, 0.0)
    down_sd = float(np.sqrt(np.mean(down_ex ** 2))) * SQRT_252
    sortino = float(np.mean(excess) * TRADING_DAYS / down_sd) if down_sd > 1e-12 else 0.0
    sortino = float(np.clip(sortino, -20.0, 20.0))
    calmar = float(cagr_pct / abs(mdd_pct)) if abs(mdd_pct) > 0.05 else 0.0

    pos_ex_sum = float(np.sum(np.maximum(excess, 0.0)))
    neg_ex_sum = float(np.sum(np.maximum(-excess, 0.0)))
    omega = min(20.0, pos_ex_sum / max(neg_ex_sum, 1e-12))

    pain_sum = float(np.sum(np.maximum(-arr, 0.0)))
    gtp = float(np.clip(float(np.sum(arr)) / max(pain_sum, 1e-12), -10.0, 20.0))

    pos_d = arr[arr > 0.0]
    neg_d = arr[arr < 0.0]
    pf_daily = min(20.0, float(np.sum(pos_d)) / max(abs(float(np.sum(neg_d))), 1e-12))

    p95_d = float(np.percentile(arr, 95))
    p5_d = float(np.percentile(arr, 5))
    tail_ratio = min(10.0, abs(p95_d) / max(abs(p5_d), 1e-9))
    csr = float(np.clip(tail_ratio * gtp, -20.0, 50.0))

    ulcer = float(np.sqrt(np.mean(dd_pct_vec ** 2)))
    martin = float(cagr_pct / max(ulcer, 0.05))
    recovery_factor = float(total_ret_pct / max(abs(mdd_pct), 0.1))

    skew_val = float(skew(arr, bias=False)) if n >= 10 else 0.0
    if not math.isfinite(skew_val):
        skew_val = 0.0
    ex_kurt = float(kurtosis(arr, fisher=True, bias=False)) if n >= 10 else 0.0
    if not math.isfinite(ex_kurt):
        ex_kurt = 0.0

    var95 = float(np.percentile(arr, 5))
    cvar95 = float(np.mean(arr[arr <= var95])) if np.any(arr <= var95) else var95
    var99 = float(np.percentile(arr, 1))
    cvar99 = float(np.mean(arr[arr <= var99])) if np.any(arr <= var99) else var99

    mu_d = float(np.mean(arr))
    sd_d = float(np.std(arr, ddof=1))
    z95 = -1.6448536269514722
    z_cf = (
        z95
        + ((z95 ** 2 - 1.0) * skew_val / 6.0)
        + ((z95 ** 3 - 3.0 * z95) * ex_kurt / 24.0)
        - ((2.0 * (z95 ** 3) - 5.0 * z95) * (skew_val ** 2) / 36.0)
    )
    cf_var95_pct = (mu_d + z_cf * sd_d) * 100.0 if sd_d > 1e-12 else var95 * 100.0

    # Monthly series without deprecated resample aliases
    m_ret_s = ret_s.groupby(ret_s.index.to_period("M")).apply(lambda s: float((1.0 + s).prod() - 1.0))
    m_arr = m_ret_s.to_numpy(dtype=np.float64)
    pos_m = m_arr[m_arr > 0.0]
    neg_m = m_arr[m_arr < 0.0]
    pf_monthly = min(20.0, float(np.sum(pos_m)) / max(abs(float(np.sum(neg_m))), 1e-12)) if len(m_arr) else 0.0
    win_month_pct = float(np.mean(m_arr > 0.0) * 100.0) if len(m_arr) else 0.0
    worst_month_pct = float(np.min(m_arr) * 100.0) if len(m_arr) else 0.0
    best_month_pct = float(np.max(m_arr) * 100.0) if len(m_arr) else 0.0

    ex_var = float(np.var(excess, ddof=1))
    full_kelly = float(np.clip(float(np.mean(excess)) / max(ex_var, 1e-12), 0.0, 5.0))
    win_day_pct = float(np.mean(arr > 0.0) * 100.0)
    avg_win = float(np.mean(pos_d)) if len(pos_d) else 0.0
    avg_loss = abs(float(np.mean(neg_d))) if len(neg_d) else 1e-9
    payoff_ratio = min(10.0, avg_win / max(avg_loss, 1e-9))
    exp_bps = mu_d * 10000.0

    # CAPM / Benchmark Attribution & Up/Down Capture
    b_var = float(np.var(b_excess, ddof=1))
    cov_sb = float(np.cov(excess, b_excess, ddof=1)[0, 1]) if n > 2 else 0.0
    beta = cov_sb / max(b_var, 1e-12) if b_var > 1e-12 else 0.0
    ann_alpha_pct = (float(np.mean(excess)) - beta * float(np.mean(b_excess))) * TRADING_DAYS * 100.0
    b_sd = float(np.std(b_vec, ddof=1))
    corr_spy = float(np.corrcoef(arr, b_vec)[0, 1]) if (sd_d > 1e-12 and b_sd > 1e-12) else 0.0
    if not math.isfinite(corr_spy):
        corr_spy = 0.0
    active = arr - b_vec
    act_sd_ann = float(np.std(active, ddof=1)) * SQRT_252
    info_ratio = (float(np.mean(active)) * TRADING_DAYS) / max(act_sd_ann, 1e-9) if act_sd_ann > 1e-9 else 0.0

    if bench_ret is not None and len(m_arr) > 2:
        b_s = pd.Series(b_vec, index=ret_s.index)
        bm_arr = b_s.groupby(b_s.index.to_period("M")).apply(lambda s: float((1.0 + s).prod() - 1.0)).to_numpy(dtype=np.float64)
        up_m = bm_arr > 0.0
        dn_m = bm_arr < 0.0
        up_cap = (float(np.mean(m_arr[up_m])) / max(float(np.mean(bm_arr[up_m])), 1e-9) * 100.0) if np.any(up_m) else 0.0
        dn_cap = (float(np.mean(m_arr[dn_m])) / float(np.mean(bm_arr[dn_m])) * 100.0) if np.any(dn_m) and abs(float(np.mean(bm_arr[dn_m]))) > 1e-9 else 0.0
        cap_ratio = up_cap / max(abs(dn_cap), 10.0) if dn_cap > 0.0 else (up_cap / 10.0)
    else:
        up_cap, dn_cap, cap_ratio = 0.0, 0.0, 0.0

    return sanitize_json(
        {
            "computed": True,
            "sharpe": round(sharpe, 3),
            "sortino": round(sortino, 3),
            "calmar": round(calmar, 3),
            "omega_ratio": round(omega, 3),
            "gain_to_pain": round(gtp, 3),
            "profit_factor_daily": round(pf_daily, 3),
            "profit_factor_monthly": round(pf_monthly, 3),
            "tail_ratio": round(tail_ratio, 3),
            "common_sense_ratio": round(csr, 3),
            "ulcer_index": round(ulcer, 2),
            "martin_ratio": round(martin, 3),
            "recovery_factor": round(recovery_factor, 2),
            "skewness": round(skew_val, 3),
            "excess_kurtosis": round(ex_kurt, 2),
            "var_95_daily_pct": round(var95 * 100.0, 2),
            "cvar_95_daily_pct": round(cvar95 * 100.0, 2),
            "var_99_daily_pct": round(var99 * 100.0, 2),
            "cvar_99_daily_pct": round(cvar99 * 100.0, 2),
            "cornish_fisher_var_95_pct": round(cf_var95_pct, 2),
            "worst_day_pct": round(float(np.min(arr) * 100.0), 2),
            "best_day_pct": round(float(np.max(arr) * 100.0), 2),
            "worst_month_pct": round(worst_month_pct, 2),
            "best_month_pct": round(best_month_pct, 2),
            "full_kelly_x": round(full_kelly, 2),
            "half_kelly_x": round(0.5 * full_kelly, 2),
            "quarter_kelly_x": round(0.25 * full_kelly, 2),
            "win_day_pct": round(win_day_pct, 1),
            "win_month_pct": round(win_month_pct, 1),
            "payoff_ratio": round(payoff_ratio, 3),
            "expectancy_bps_day": round(exp_bps, 2),
            "max_consec_loss_days": _max_consec_losses(arr),
            "max_consec_loss_months": _max_consec_losses(m_arr),
            "max_underwater_days": _max_underwater_days_1d(arr),
            "beta": round(beta, 3),
            "ann_alpha_pct": round(ann_alpha_pct, 2),
            "correlation_spy": round(corr_spy, 3),
            "r_squared": round(corr_spy ** 2, 3),
            "tracking_error_pct": round(act_sd_ann * 100.0, 2),
            "information_ratio": round(info_ratio, 3),
            "up_capture_pct": round(up_cap, 1),
            "down_capture_pct": round(dn_cap, 1),
            "capture_ratio": round(cap_ratio, 2),
        }
    )


# ==============================================================================
# Pillar 1: Monte Carlo Path & Fan-Chart Simulation
# ==============================================================================
def run_mc_path_simulation(
    daily_ret: pd.Series,
    bench_ret: Optional[pd.Series] = None,
    rf_ret: Optional[pd.Series] = None,
    n_paths: int = 5000,
    avg_block_len: int = 10,
    seed: int = 42,
) -> dict[str, Any]:
    """Chunked Vectorized Politis-Romano Stationary Block Bootstrap (up to 20,000 paths)."""
    ret_s = daily_ret.dropna().astype(float)
    ret = ret_s.to_numpy(dtype=np.float64)
    t_len = len(ret)
    paths = min(max(int(n_paths), 200), 20000)
    block_len = min(max(int(avg_block_len), 3), 30)

    if t_len < 30:
        return sanitize_json(
            {
                "n_paths": paths,
                "avg_block_len": block_len,
                "actual_cagr_pct": 0.0,
                "cagr_p5": 0.0,
                "cagr_p25": 0.0,
                "cagr_p50": 0.0,
                "cagr_p75": 0.0,
                "cagr_p95": 0.0,
                "actual_sharpe": 0.0,
                "sharpe_p5": 0.0,
                "sharpe_p25": 0.0,
                "sharpe_p50": 0.0,
                "sharpe_p75": 0.0,
                "sharpe_p95": 0.0,
                "sortino_p5": 0.0,
                "sortino_p50": 0.0,
                "sortino_p95": 0.0,
                "calmar_p5": 0.0,
                "calmar_p50": 0.0,
                "calmar_p95": 0.0,
                "actual_mdd_pct": 0.0,
                "mdd_p50": 0.0,
                "mdd_p95": 0.0,
                "mdd_p99": 0.0,
                "max_underwater_days": 0,
                "mc_underwater_p50_days": 0,
                "mc_underwater_p95_days": 0,
                "prob_positive_cagr_pct": 0.0,
                "prob_cagr_gt_10_pct": 0.0,
                "prob_positive_sharpe_pct": 0.0,
                "prob_sharpe_gt_05_pct": 0.0,
                "prob_sharpe_gt_10_pct": 0.0,
                "prob_beat_bench_pct": 0.0,
                "prob_ruin_15_pct": 0.0,
                "prob_ruin_25_pct": 0.0,
                "prob_ruin_30_pct": 0.0,
                "prob_ruin_50_pct": 0.0,
                "fan_chart": {"dates": [], "actual": [], "p5": [], "p25": [], "p50": [], "p75": [], "p95": []},
                "sharpe_hist": {"bins": [], "counts": []},
                "mdd_hist": {"bins": [], "counts": []},
                "cagr_hist": {"bins": [], "counts": []},
            }
        )

    rf_vec = (
        rf_ret.reindex(ret_s.index).fillna(0.0).to_numpy(dtype=np.float64)
        if rf_ret is not None
        else np.zeros(t_len, dtype=np.float64)
    )
    bench_vec = (
        bench_ret.reindex(ret_s.index).fillna(0.0).to_numpy(dtype=np.float64)
        if bench_ret is not None
        else None
    )

    actual_cagr, actual_mdd = _cagr_and_mdd_np(ret)
    actual_sharpe = _annualized_sharpe_np(ret - rf_vec)
    actual_uw = _max_underwater_days_1d(ret)
    actual_eq = 100.0 * np.cumprod(np.maximum(1.0 + ret, 1e-9))

    n_pts = min(60, t_len)
    sample_idx = np.unique(np.round(np.linspace(0, t_len - 1, n_pts)).astype(np.int64))
    dates_all = [d.strftime("%Y-%m-%d") for d in ret_s.index]
    fan_dates = [dates_all[int(i)] for i in sample_idx]
    fan_actual = [round(float(actual_eq[int(i)]), 2) for i in sample_idx]

    rng = np.random.default_rng(int(seed))
    p_new = 1.0 / float(block_len)
    pos = np.arange(t_len, dtype=np.int64)[None, :]
    years = max(t_len / TRADING_DAYS, 1e-6)
    chunk_size = 1000

    cagr_chunks: list[np.ndarray] = []
    sr_chunks: list[np.ndarray] = []
    so_chunks: list[np.ndarray] = []
    cal_chunks: list[np.ndarray] = []
    mdd_chunks: list[np.ndarray] = []
    uw_chunks: list[np.ndarray] = []
    beat_chunks: list[np.ndarray] = []
    fan_chunks: list[np.ndarray] = []

    for start in range(0, paths, chunk_size):
        m = min(chunk_size, paths - start)
        new_block = rng.random((m, t_len)) < p_new
        new_block[:, 0] = True
        rand_starts = rng.integers(0, t_len, size=(m, t_len))
        start_pos = np.where(new_block, pos, 0)
        last_start_pos = np.maximum.accumulate(start_pos, axis=1)
        row_idx = np.arange(m, dtype=np.int64)[:, None]
        boot_idx = (rand_starts[row_idx, last_start_pos] + (pos - last_start_pos)) % t_len

        boot_rets = ret[boot_idx]
        boot_rf = rf_vec[boot_idx]
        boot_ex = boot_rets - boot_rf

        boot_eq = 100.0 * np.cumprod(np.maximum(1.0 + boot_rets, 1e-9), axis=1)
        boot_peak = np.maximum.accumulate(boot_eq, axis=1)
        ratio = boot_eq / boot_peak - 1.0
        boot_mdd = np.min(ratio, axis=1) * 100.0

        not_uw = ratio >= -1e-9
        last_high = np.maximum.accumulate(np.where(not_uw, pos, -1), axis=1)
        chunk_uw = np.max(pos - last_high, axis=1)

        term_mult = boot_eq[:, -1] / 100.0
        chunk_cagr = np.where(term_mult > 0.0, (term_mult ** (1.0 / years) - 1.0) * 100.0, -100.0)
        ex_sd = np.std(boot_ex, axis=1, ddof=1)
        chunk_sr = np.where(ex_sd > 1e-12, np.mean(boot_ex, axis=1) / ex_sd * SQRT_252, 0.0)

        down_sd = np.sqrt(np.mean(np.minimum(boot_ex, 0.0) ** 2, axis=1)) * SQRT_252
        chunk_so = np.where(down_sd > 1e-12, np.clip(np.mean(boot_ex, axis=1) * TRADING_DAYS / down_sd, -20.0, 20.0), 0.0)
        chunk_cal = np.where(np.abs(boot_mdd) > 0.05, np.clip(chunk_cagr / np.abs(boot_mdd), -10.0, 20.0), 0.0)

        if bench_vec is not None:
            b_boot = bench_vec[boot_idx]
            b_term = np.prod(np.maximum(1.0 + b_boot, 1e-9), axis=1)
            b_cagr = np.where(b_term > 0.0, (b_term ** (1.0 / years) - 1.0) * 100.0, -100.0)
            beat_chunks.append(chunk_cagr > b_cagr)
        else:
            beat_chunks.append(chunk_cagr > 0.0)

        cagr_chunks.append(chunk_cagr)
        sr_chunks.append(chunk_sr)
        so_chunks.append(chunk_so)
        cal_chunks.append(chunk_cal)
        mdd_chunks.append(boot_mdd)
        uw_chunks.append(chunk_uw)
        fan_chunks.append(boot_eq[:, sample_idx])

    boot_cagr = np.concatenate(cagr_chunks)
    boot_sharpe = np.concatenate(sr_chunks)
    boot_sortino = np.concatenate(so_chunks)
    boot_calmar = np.concatenate(cal_chunks)
    boot_mdd = np.concatenate(mdd_chunks)
    boot_uw = np.concatenate(uw_chunks)
    boot_beat = np.concatenate(beat_chunks)
    fan_eq = np.vstack(fan_chunks)

    p5_arr, p25_arr, p50_arr, p75_arr, p95_arr = np.percentile(fan_eq, [5, 25, 50, 75, 95], axis=0)

    return sanitize_json(
        {
            "n_paths": paths,
            "avg_block_len": block_len,
            "actual_cagr_pct": round(actual_cagr, 2),
            "cagr_p5": round(float(np.percentile(boot_cagr, 5)), 2),
            "cagr_p25": round(float(np.percentile(boot_cagr, 25)), 2),
            "cagr_p50": round(float(np.percentile(boot_cagr, 50)), 2),
            "cagr_p75": round(float(np.percentile(boot_cagr, 75)), 2),
            "cagr_p95": round(float(np.percentile(boot_cagr, 95)), 2),
            "actual_sharpe": round(actual_sharpe, 3),
            "sharpe_p5": round(float(np.percentile(boot_sharpe, 5)), 3),
            "sharpe_p25": round(float(np.percentile(boot_sharpe, 25)), 3),
            "sharpe_p50": round(float(np.percentile(boot_sharpe, 50)), 3),
            "sharpe_p75": round(float(np.percentile(boot_sharpe, 75)), 3),
            "sharpe_p95": round(float(np.percentile(boot_sharpe, 95)), 3),
            "sortino_p5": round(float(np.percentile(boot_sortino, 5)), 3),
            "sortino_p50": round(float(np.percentile(boot_sortino, 50)), 3),
            "sortino_p95": round(float(np.percentile(boot_sortino, 95)), 3),
            "calmar_p5": round(float(np.percentile(boot_calmar, 5)), 3),
            "calmar_p50": round(float(np.percentile(boot_calmar, 50)), 3),
            "calmar_p95": round(float(np.percentile(boot_calmar, 95)), 3),
            "actual_mdd_pct": round(actual_mdd, 2),
            "mdd_p50": round(float(np.percentile(boot_mdd, 50)), 2),
            "mdd_p95": round(float(np.percentile(boot_mdd, 5)), 2),
            "mdd_p99": round(float(np.percentile(boot_mdd, 1)), 2),
            "max_underwater_days": actual_uw,
            "mc_underwater_p50_days": int(round(float(np.percentile(boot_uw, 50)))),
            "mc_underwater_p95_days": int(round(float(np.percentile(boot_uw, 95)))),
            "prob_positive_cagr_pct": round(float(np.mean(boot_cagr > 0.0) * 100.0), 1),
            "prob_cagr_gt_10_pct": round(float(np.mean(boot_cagr > 10.0) * 100.0), 1),
            "prob_positive_sharpe_pct": round(float(np.mean(boot_sharpe > 0.0) * 100.0), 1),
            "prob_sharpe_gt_05_pct": round(float(np.mean(boot_sharpe > 0.5) * 100.0), 1),
            "prob_sharpe_gt_10_pct": round(float(np.mean(boot_sharpe > 1.0) * 100.0), 1),
            "prob_beat_bench_pct": round(float(np.mean(boot_beat) * 100.0), 1),
            "prob_ruin_15_pct": round(float(np.mean(boot_mdd <= -15.0) * 100.0), 1),
            "prob_ruin_25_pct": round(float(np.mean(boot_mdd <= -25.0) * 100.0), 1),
            "prob_ruin_30_pct": round(float(np.mean(boot_mdd <= -30.0) * 100.0), 1),
            "prob_ruin_50_pct": round(float(np.mean(boot_mdd <= -50.0) * 100.0), 1),
            "fan_chart": {
                "dates": fan_dates,
                "actual": fan_actual,
                "p5": [round(float(x), 2) for x in p5_arr],
                "p25": [round(float(x), 2) for x in p25_arr],
                "p50": [round(float(x), 2) for x in p50_arr],
                "p75": [round(float(x), 2) for x in p75_arr],
                "p95": [round(float(x), 2) for x in p95_arr],
            },
            "sharpe_hist": _make_hist(boot_sharpe, n_bins=16),
            "mdd_hist": _make_hist(boot_mdd, n_bins=16),
            "cagr_hist": _make_hist(boot_cagr, n_bins=16),
        }
    )


# ==============================================================================
# Pillar 2: Monte Carlo Edge Significance & Circular Signal Permutation
# ==============================================================================
def run_mc_edge_permutation_test(
    exec_w: pd.DataFrame,
    asset_rets: pd.DataFrame,
    traded: pd.Series,
    net_ret: pd.Series,
    rf_ret: Optional[pd.Series] = None,
    cost_bps: float = DEFAULT_COST_BPS,
    n_perm: int = 1000,
    seed: int = 101,
) -> dict[str, Any]:
    """Verify edge via Circular Time-Shift Permutation, Block-Sign-Flip, PSR, MinTRL, Smart Sharpe & NW HAC."""
    idx = net_ret.index
    t_len = len(idx)
    perms = min(max(int(n_perm), 100), 3000)
    sign_perms = min(max(perms * 2, 1000), 5000)

    rf_vec = (
        rf_ret.reindex(idx).fillna(0.0).to_numpy(dtype=np.float64)
        if rf_ret is not None
        else np.zeros(t_len, dtype=np.float64)
    )
    net_vec = net_ret.to_numpy(dtype=np.float64)
    excess_vec = net_vec - rf_vec
    actual_sr = _annualized_sharpe_np(excess_vec)
    nw_t, nw_p = _newey_west_tstat(excess_vec, max_lag=10)

    # Analytical Quant Inference: PSR (Bailey & Lopez de Prado 2012), MinTRL, Lo (2002) Smart Sharpe
    ex_sd = float(np.std(excess_vec, ddof=1)) if t_len > 2 else 0.0
    sr_daily = float(np.mean(excess_vec) / ex_sd) if ex_sd > 1e-12 else 0.0
    g3 = float(skew(excess_vec, bias=False)) if t_len >= 10 else 0.0
    if not math.isfinite(g3):
        g3 = 0.0
    g4_p = float(kurtosis(excess_vec, fisher=False, bias=False)) if t_len >= 10 else 3.0
    if not math.isfinite(g4_p):
        g4_p = 3.0

    def _psr_pct(sr0_ann: float) -> float:
        sr0_d = sr0_ann / SQRT_252
        denom_sq = max(1e-9, 1.0 - g3 * sr_daily + ((g4_p - 1.0) / 4.0) * (sr_daily ** 2))
        z_stat = ((sr_daily - sr0_d) * math.sqrt(max(t_len - 1, 1))) / math.sqrt(denom_sq)
        return float(norm.cdf(z_stat) * 100.0)

    psr_0_pct = _psr_pct(0.0)
    psr_05_pct = _psr_pct(0.5)
    actual_years = float(t_len / TRADING_DAYS)
    if sr_daily > 1e-4:
        denom_trl = max(1e-9, 1.0 - g3 * sr_daily + ((g4_p - 1.0) / 4.0) * (sr_daily ** 2))
        min_trl_days = 1.0 + denom_trl * ((1.6448536269514722 / sr_daily) ** 2)
        min_trl_years = min(99.9, float(min_trl_days / TRADING_DAYS))
    else:
        min_trl_years = 99.9

    rho1 = float(np.corrcoef(excess_vec[1:], excess_vec[:-1])[0, 1]) if (t_len > 20 and ex_sd > 1e-12) else 0.0
    if not math.isfinite(rho1):
        rho1 = 0.0
    rho1 = float(np.clip(rho1, -0.5, 0.7))
    smart_factor = math.sqrt(max(0.25, (1.0 + rho1) / max(1.0 - rho1, 0.05)))
    smart_sharpe = actual_sr / smart_factor

    # Analytical SE of annualized Sharpe (Lo 2002 / Mertens)
    sr_se_ann = math.sqrt(max(1e-6, (1.0 - g3 * sr_daily + ((g4_p - 1.0) / 4.0) * (sr_daily ** 2)) / max(t_len - 1, 1))) * SQRT_252
    ci_low = actual_sr - 1.96 * sr_se_ann
    ci_high = actual_sr + 1.96 * sr_se_ann

    if t_len < 60:
        return sanitize_json(
            {
                "n_perm": perms,
                "sign_perm_count": sign_perms,
                "actual_sharpe": round(actual_sr, 3),
                "smart_sharpe": round(smart_sharpe, 3),
                "lag1_autocorr": round(rho1, 3),
                "psr_0_pct": round(psr_0_pct, 1),
                "psr_05_pct": round(psr_05_pct, 1),
                "min_trl_years": round(min_trl_years, 2),
                "actual_years": round(actual_years, 2),
                "trl_sufficient": bool(actual_years >= min_trl_years),
                "sharpe_ci95_low": round(ci_low, 3),
                "sharpe_ci95_high": round(ci_high, 3),
                "perm_mean_sharpe": 0.0,
                "perm_std_sharpe": 0.0,
                "perm_p95_sharpe": 0.0,
                "timing_p_value": 0.5,
                "timing_z_score": 0.0,
                "alpha_p_value": 0.5,
                "nw_t_stat": round(nw_t, 3),
                "nw_p_value": round(nw_p, 5),
                "edge_class": "NO_EDGE",
                "verdict_th": "ข้อมูลประวัติศาสตร์สั้นเกินไปสำหรับทดสอบ Edge Permutation",
                "timing_hist": {"bins": [], "counts": []},
            }
        )

    # Test A: Circular Time-Shift Signal Permutation (preserves exact exposure & turnover, breaks timing)
    cols = list(exec_w.columns)
    w_mat = exec_w.reindex(idx).fillna(0.0).to_numpy(dtype=np.float64)
    r_mat = asset_rets[cols].reindex(idx).fillna(0.0).to_numpy(dtype=np.float64)
    cost_vec = traded.reindex(idx).fillna(0.0).to_numpy(dtype=np.float64) * (float(cost_bps) / 10000.0)

    rng = np.random.default_rng(int(seed))
    min_shift = min(21, max(1, t_len // 10))
    valid_shifts = np.arange(min_shift, t_len - min_shift, dtype=np.int64)
    if len(valid_shifts) == 0:
        valid_shifts = np.arange(1, t_len, dtype=np.int64)
    replace_flag = len(valid_shifts) < perms
    shifts = rng.choice(valid_shifts, size=perms, replace=replace_flag)

    perm_sharpes = np.empty(perms, dtype=np.float64)
    for i, k in enumerate(shifts):
        kk = int(k)
        w_roll = np.roll(w_mat, kk, axis=0)
        c_roll = np.roll(cost_vec, kk)
        gross_p = np.einsum("ij,ij->i", w_roll, r_mat)
        ex_p = (gross_p - c_roll) - rf_vec
        perm_sharpes[i] = _annualized_sharpe_np(ex_p)

    perm_mean = float(np.mean(perm_sharpes))
    perm_std = float(np.std(perm_sharpes, ddof=1)) if perms > 1 else 0.0
    perm_p95 = float(np.percentile(perm_sharpes, 95))
    timing_p = float((1 + int(np.sum(perm_sharpes >= actual_sr))) / (1 + perms))
    timing_z = float((actual_sr - perm_mean) / perm_std) if perm_std > 1e-6 else 0.0

    # Test B: Chunked 10-day Block Sign-Flip Excess-Alpha Permutation (H0: E[excess] = 0)
    block_len = 10
    n_blocks = int(math.ceil(t_len / float(block_len)))
    sign_ge_cnt = 0
    for s_off in range(0, sign_perms, 1000):
        m = min(1000, sign_perms - s_off)
        signs = rng.choice(np.array([-1.0, 1.0], dtype=np.float64), size=(m, n_blocks))
        day_signs = np.repeat(signs, block_len, axis=1)[:, :t_len]
        flipped_ex = day_signs * excess_vec[None, :]
        flip_sd = np.std(flipped_ex, axis=1, ddof=1)
        flip_sr = np.where(flip_sd > 1e-12, np.mean(flipped_ex, axis=1) / flip_sd * SQRT_252, 0.0)
        sign_ge_cnt += int(np.sum(flip_sr >= actual_sr))
    alpha_p = float((1 + sign_ge_cnt) / (1 + sign_perms))

    if timing_p <= 0.10 and alpha_p <= 0.10:
        edge_class = "TIMING_AND_ALPHA"
        verdict_th = (
            f"มี Timing & Selection Edge แท้จริง: เอาชนะพอร์ตสุ่มเวลา 90%+ (Timing p={timing_p:.3f}, "
            f"Z={timing_z:+.2f}) และ Excess Alpha มีนัยสำคัญ (Sign-Flip p={alpha_p:.3f}, PSR={psr_0_pct:.1f}%, NW t={nw_t:.2f})"
        )
    elif timing_p <= 0.15 and actual_sr > perm_mean:
        edge_class = "TIMING_ONLY"
        verdict_th = (
            f"สัญญาณจังหวะเข้า-ออกช่วยเพิ่ม Sharpe เหนือค่าเฉลี่ยสุ่ม (Timing p={timing_p:.3f}, Z={timing_z:+.2f}) "
            f"แต่ความเชื่อมั่นรวมของ Excess Alpha ยังระดับปานกลาง (p={alpha_p:.3f}, PSR={psr_0_pct:.1f}%)"
        )
    elif alpha_p <= 0.10 and nw_p <= 0.10:
        edge_class = "RISK_PREMIUM_EDGE"
        verdict_th = (
            f"Edge มาจาก Structural Risk Premium / Buy-and-Hold Asset Exposure เป็นหลัก (Alpha p={alpha_p:.3f}, "
            f"PSR={psr_0_pct:.1f}%, NW t={nw_t:.2f}) แต่ Timing Signal ไม่ได้ชนะการสุ่มเวลา (Timing p={timing_p:.3f})"
        )
    else:
        edge_class = "NO_EDGE"
        verdict_th = (
            f"ยังไม่พบ Statistical Edge ชัดเจน (Timing p={timing_p:.3f}, Alpha p={alpha_p:.3f}, PSR={psr_0_pct:.1f}%, NW t={nw_t:.2f}): "
            f"ผลตอบแทนใกล้เคียงการสุ่มหรือแรงเหวี่ยงของสินทรัพย์อ้างอิง"
        )

    return sanitize_json(
        {
            "n_perm": perms,
            "sign_perm_count": sign_perms,
            "actual_sharpe": round(actual_sr, 3),
            "smart_sharpe": round(smart_sharpe, 3),
            "lag1_autocorr": round(rho1, 3),
            "psr_0_pct": round(psr_0_pct, 1),
            "psr_05_pct": round(psr_05_pct, 1),
            "min_trl_years": round(min_trl_years, 2),
            "actual_years": round(actual_years, 2),
            "trl_sufficient": bool(actual_years >= min_trl_years),
            "sharpe_ci95_low": round(ci_low, 3),
            "sharpe_ci95_high": round(ci_high, 3),
            "perm_mean_sharpe": round(perm_mean, 3),
            "perm_std_sharpe": round(perm_std, 3),
            "perm_p95_sharpe": round(perm_p95, 3),
            "timing_p_value": round(timing_p, 4),
            "timing_z_score": round(timing_z, 2),
            "alpha_p_value": round(alpha_p, 4),
            "nw_t_stat": round(nw_t, 3),
            "nw_p_value": round(nw_p, 5),
            "edge_class": edge_class,
            "verdict_th": verdict_th,
            "timing_hist": _make_hist(perm_sharpes, n_bins=16),
        }
    )


# ==============================================================================
# Pillar 3: Execution Delay, Cost Ladder, Fill-Noise & Outlier/Vol-Shock Stress
# ==============================================================================
def run_execution_and_noise_stress(
    target_w: pd.DataFrame,
    prices: pd.DataFrame,
    eval_ts: pd.Timestamp,
    rf_ret: Optional[pd.Series] = None,
    base_cost_bps: float = DEFAULT_COST_BPS,
    n_noise_paths: int = 1000,
    seed: int = 202,
) -> dict[str, Any]:
    """Stress-test signal latency (T+1..T+5), slippage ladder (0..100 bps), random fill noise & outlier shock."""
    net1, traded1 = _causal_net_returns(target_w, prices, cost_bps=base_cost_bps, eval_ts=eval_ts, lag=1)
    idx = net1.index
    rf_vec = (
        rf_ret.reindex(idx).fillna(0.0).to_numpy(dtype=np.float64)
        if rf_ret is not None
        else np.zeros(len(idx), dtype=np.float64)
    )
    arr1 = net1.to_numpy(dtype=np.float64)
    base_sr = _annualized_sharpe_np(arr1 - rf_vec)
    base_cagr, _ = _cagr_and_mdd_np(arr1)

    delay_ladder: list[dict[str, Any]] = []
    delay_t2_ret = 0.0
    for lag in (1, 2, 3, 5):
        n_l, _ = _causal_net_returns(target_w, prices, cost_bps=base_cost_bps, eval_ts=eval_ts, lag=lag)
        arr_l = n_l.to_numpy(dtype=np.float64)
        sr_l = _annualized_sharpe_np(arr_l - rf_vec)
        cagr_l, mdd_l = _cagr_and_mdd_np(arr_l)
        ret_pct = (sr_l / base_sr * 100.0) if base_sr > 0.05 else (100.0 if lag == 1 else 0.0)
        if lag == 2:
            delay_t2_ret = ret_pct if base_sr > 0.05 else 0.0
        delay_ladder.append(
            {
                "lag": lag,
                "label": f"T+{lag}" + (" (Baseline)" if lag == 1 else f" (+{lag - 1}d Delay)"),
                "sharpe": round(sr_l, 3),
                "cagr_pct": round(cagr_l, 2),
                "max_dd_pct": round(mdd_l, 2),
                "retention_pct": round(ret_pct, 1),
            }
        )

    # Cost Ladder (0..100 bps) + Breakeven Cost Calculation
    gross1 = (net1 + traded1 * (float(base_cost_bps) / 10000.0)).to_numpy(dtype=np.float64)
    tr1_vec = traded1.to_numpy(dtype=np.float64)
    cost_ladder: list[dict[str, Any]] = []
    for bps in (0, 10, 20, 30, 50, 75, 100):
        arr_c = gross1 - tr1_vec * (float(bps) / 10000.0)
        sr_c = _annualized_sharpe_np(arr_c - rf_vec)
        cagr_c, mdd_c = _cagr_and_mdd_np(arr_c)
        cost_ladder.append(
            {
                "cost_bps": bps,
                "sharpe": round(sr_c, 3),
                "cagr_pct": round(cagr_c, 2),
                "max_dd_pct": round(mdd_c, 2),
            }
        )

    breakeven_bps = 0.0
    sr_at_0 = _annualized_sharpe_np(gross1 - rf_vec)
    if sr_at_0 <= 0.0:
        breakeven_bps = 0.0
    else:
        sr_at_200 = _annualized_sharpe_np((gross1 - tr1_vec * (200.0 / 10000.0)) - rf_vec)
        if sr_at_200 > 0.0:
            breakeven_bps = 200.0
        else:
            lo, hi = 0.0, 200.0
            for _ in range(20):
                mid = 0.5 * (lo + hi)
                sr_m = _annualized_sharpe_np((gross1 - tr1_vec * (mid / 10000.0)) - rf_vec)
                if sr_m > 0.0:
                    lo = mid
                else:
                    hi = mid
            breakeven_bps = round(0.5 * (lo + hi), 1)

    # Chunked Monte Carlo Random Fill-Noise (extra 0..20 bps slippage + 10% prob of 1-day fill delay)
    net2, traded2 = _causal_net_returns(target_w, prices, cost_bps=base_cost_bps, eval_ts=eval_ts, lag=2)
    gross2 = (net2 + traded2 * (float(base_cost_bps) / 10000.0)).to_numpy(dtype=np.float64)
    tr2_vec = traded2.to_numpy(dtype=np.float64)
    n_noise = min(max(int(n_noise_paths), 200), 3000)
    rng = np.random.default_rng(int(seed))
    t_len = len(idx)
    years = max(t_len / TRADING_DAYS, 1e-6)

    nsr_chunks: list[np.ndarray] = []
    ncagr_chunks: list[np.ndarray] = []
    nmdd_chunks: list[np.ndarray] = []
    for s_off in range(0, n_noise, 500):
        m = min(500, n_noise - s_off)
        delay_mask = rng.random((m, t_len)) < 0.10
        extra_slip = rng.uniform(0.0, 20.0 / 10000.0, size=(m, t_len))
        sim_gross = np.where(delay_mask, gross2[None, :], gross1[None, :])
        sim_tr = np.where(delay_mask, tr2_vec[None, :], tr1_vec[None, :])
        sim_net = sim_gross - sim_tr * ((float(base_cost_bps) / 10000.0) + extra_slip)
        sim_ex = sim_net - rf_vec[None, :]
        sim_sd = np.std(sim_ex, axis=1, ddof=1)
        nsr_chunks.append(np.where(sim_sd > 1e-12, np.mean(sim_ex, axis=1) / sim_sd * SQRT_252, 0.0))

        n_eq = np.cumprod(np.maximum(1.0 + sim_net, 1e-9), axis=1)
        n_pk = np.maximum.accumulate(n_eq, axis=1)
        nmdd_chunks.append(np.min(n_eq / n_pk - 1.0, axis=1) * 100.0)
        ncagr_chunks.append(np.where(n_eq[:, -1] > 0.0, (n_eq[:, -1] ** (1.0 / years) - 1.0) * 100.0, -100.0))

    noise_srs = np.concatenate(nsr_chunks)
    noise_cagrs = np.concatenate(ncagr_chunks)
    noise_mdds = np.concatenate(nmdd_chunks)

    noise_p5 = float(np.percentile(noise_srs, 5))
    noise_p50 = float(np.percentile(noise_srs, 50))
    noise_cagr_p5 = float(np.percentile(noise_cagrs, 5))
    noise_mdd_p95 = float(np.percentile(noise_mdds, 5))
    noise_ret = (noise_p50 / base_sr * 100.0) if base_sr > 0.05 else 0.0

    # Outlier-Day Removal & Volatility-Shock Stress
    order_idx = np.argsort(arr1)
    arr_ex_b5 = arr1.copy()
    arr_ex_b5[order_idx[-min(5, t_len):]] = 0.0
    cagr_b5, _ = _cagr_and_mdd_np(arr_ex_b5)
    sr_b5 = _annualized_sharpe_np(arr_ex_b5 - rf_vec)

    arr_ex_b10 = arr1.copy()
    arr_ex_b10[order_idx[-min(10, t_len):]] = 0.0
    cagr_b10, _ = _cagr_and_mdd_np(arr_ex_b10)
    sr_b10 = _annualized_sharpe_np(arr_ex_b10 - rf_vec)

    arr_ex_w5 = arr1.copy()
    arr_ex_w5[order_idx[:min(5, t_len)]] = 0.0
    cagr_w5, _ = _cagr_and_mdd_np(arr_ex_w5)
    sr_w5 = _annualized_sharpe_np(arr_ex_w5 - rf_vec)

    mu_1 = float(np.mean(arr1))
    _, shock15_mdd = _cagr_and_mdd_np(np.maximum(mu_1 + 1.5 * (arr1 - mu_1), -0.95))
    _, shock20_mdd = _cagr_and_mdd_np(np.maximum(mu_1 + 2.0 * (arr1 - mu_1), -0.95))

    return sanitize_json(
        {
            "n_noise_paths": n_noise,
            "base_sharpe": round(base_sr, 3),
            "delay_t2_retention_pct": round(delay_t2_ret, 1),
            "breakeven_cost_bps": round(breakeven_bps, 1),
            "noise_sharpe_p5": round(noise_p5, 3),
            "noise_sharpe_p50": round(noise_p50, 3),
            "noise_cagr_p5": round(noise_cagr_p5, 2),
            "noise_mdd_p95": round(noise_mdd_p95, 2),
            "noise_retention_pct": round(noise_ret, 1),
            "delay_ladder": delay_ladder,
            "cost_ladder": cost_ladder,
            "outlier_stress": {
                "base_cagr_pct": round(base_cagr, 2),
                "base_sharpe": round(base_sr, 3),
                "ex_best_5d_cagr_pct": round(cagr_b5, 2),
                "ex_best_5d_sharpe": round(sr_b5, 3),
                "ex_best_10d_cagr_pct": round(cagr_b10, 2),
                "ex_best_10d_sharpe": round(sr_b10, 3),
                "ex_worst_5d_cagr_pct": round(cagr_w5, 2),
                "ex_worst_5d_sharpe": round(sr_w5, 3),
                "vol_shock_15x_mdd_pct": round(shock15_mdd, 2),
                "vol_shock_20x_mdd_pct": round(shock20_mdd, 2),
            },
        }
    )


# ==============================================================================
# Pillar 4: Macro Crisis Regimes & Leave-One-Year-Out Jackknife Stability
# ==============================================================================
def run_regime_and_jackknife_stability(
    net_ret: pd.Series,
    bench_ret: pd.Series,
    rf_ret: Optional[pd.Series] = None,
) -> dict[str, Any]:
    """Evaluate 6 historical macro crisis windows + leave-one-year-out jackknife dependence."""
    ret = net_ret.dropna().astype(float)
    b_ret = bench_ret.reindex(ret.index).fillna(0.0).astype(float)
    rf = rf_ret.reindex(ret.index).fillna(0.0).astype(float) if rf_ret is not None else pd.Series(0.0, index=ret.index)

    full_sr = _annualized_sharpe_np((ret - rf).to_numpy(dtype=np.float64))

    crisis_rows: list[dict[str, Any]] = []
    for label, s_dt, e_dt in CRISIS_WINDOWS:
        mask = (ret.index >= pd.Timestamp(s_dt)) & (ret.index <= pd.Timestamp(e_dt))
        if int(mask.sum()) < 15:
            continue
        r_sub = ret.loc[mask].to_numpy(dtype=np.float64)
        b_sub = b_ret.loc[mask].to_numpy(dtype=np.float64)
        rf_sub = rf.loc[mask].to_numpy(dtype=np.float64)

        strat_tot = (float(np.prod(1.0 + r_sub)) - 1.0) * 100.0
        bench_tot = (float(np.prod(1.0 + b_sub)) - 1.0) * 100.0
        _, mdd_sub = _cagr_and_mdd_np(r_sub)
        sr_sub = _annualized_sharpe_np(r_sub - rf_sub)
        crisis_rows.append(
            {
                "label": label,
                "start": ret.index[mask][0].strftime("%Y-%m-%d"),
                "end": ret.index[mask][-1].strftime("%Y-%m-%d"),
                "strat_ret_pct": round(strat_tot, 2),
                "bench_ret_pct": round(bench_tot, 2),
                "alpha_pct": round(strat_tot - bench_tot, 2),
                "max_dd_pct": round(mdd_sub, 2),
                "sharpe": round(sr_sub, 2),
            }
        )

    # Leave-One-Year-Out Jackknife
    years_all = sorted(set(int(y) for y in ret.index.year))
    jack_rows: list[dict[str, Any]] = []
    pos_year_cnt = 0
    best_yr: Optional[int] = None
    best_yr_ret = -9999.0

    for yr in years_all:
        yr_mask = ret.index.year == yr
        if int(yr_mask.sum()) < 20:
            continue
        yr_tot = (float(np.prod(1.0 + ret.loc[yr_mask].to_numpy(dtype=np.float64))) - 1.0) * 100.0
        if yr_tot > 0.0:
            pos_year_cnt += 1
        if yr_tot > best_yr_ret:
            best_yr_ret = yr_tot
            best_yr = yr

        keep_mask = ~yr_mask
        if int(keep_mask.sum()) < 30:
            continue
        r_keep = ret.loc[keep_mask].to_numpy(dtype=np.float64)
        rf_keep = rf.loc[keep_mask].to_numpy(dtype=np.float64)
        sr_wo = _annualized_sharpe_np(r_keep - rf_keep)
        cagr_wo, _ = _cagr_and_mdd_np(r_keep)
        jack_rows.append(
            {
                "year": yr,
                "year_ret_pct": round(yr_tot, 2),
                "sharpe_without": round(sr_wo, 3),
                "cagr_without_pct": round(cagr_wo, 2),
            }
        )

    n_valid_yrs = max(len(jack_rows), 1)
    pos_years_pct = float(pos_year_cnt / n_valid_yrs * 100.0)
    min_jack_sr = min((x["sharpe_without"] for x in jack_rows), default=full_sr)
    sr_wo_best = next((x["sharpe_without"] for x in jack_rows if x["year"] == best_yr), full_sr)
    if full_sr > 0.05:
        best_yr_drop_pct = max(0.0, (full_sr - sr_wo_best) / full_sr * 100.0)
    else:
        best_yr_drop_pct = 0.0
    one_hit_wonder = bool(
        best_yr_drop_pct > 35.0 or (full_sr >= 0.50 and sr_wo_best < 0.25)
    )

    # Rolling 1Y (252d) and 3Y (756d) Positive Return Consistency
    r_arr = ret.to_numpy(dtype=np.float64)
    if len(r_arr) >= 252:
        log_r = np.log1p(np.maximum(r_arr, -0.9999))
        csum = np.concatenate(([0.0], np.cumsum(log_r)))
        roll_1y = np.expm1(csum[252:] - csum[:-252])
        roll_1y_pos = float(np.mean(roll_1y > 0.0) * 100.0)
    else:
        roll_1y_pos = 100.0 if float(np.prod(1.0 + r_arr) - 1.0) > 0.0 else 0.0

    if len(r_arr) >= 756:
        log_r = np.log1p(np.maximum(r_arr, -0.9999))
        csum = np.concatenate(([0.0], np.cumsum(log_r)))
        roll_3y = np.expm1(csum[756:] - csum[:-756])
        roll_3y_pos = float(np.mean(roll_3y > 0.0) * 100.0)
    else:
        roll_3y_pos = roll_1y_pos

    return sanitize_json(
        {
            "crises": crisis_rows,
            "best_year": best_yr,
            "best_year_ret_pct": round(best_yr_ret if best_yr is not None else 0.0, 2),
            "sharpe_without_best_year": round(sr_wo_best, 3),
            "best_year_sharpe_drop_pct": round(best_yr_drop_pct, 1),
            "min_jackknife_sharpe": round(min_jack_sr, 3),
            "one_hit_wonder_flag": one_hit_wonder,
            "positive_years_pct": round(pos_years_pct, 1),
            "rolling_1y_pos_pct": round(roll_1y_pos, 1),
            "rolling_3y_pos_pct": round(roll_3y_pos, 1),
            "jackknife_years": jack_rows,
        }
    )


# ==============================================================================
# Pillar 5: Monte Carlo Joint Parameter Perturbation & Sensitivity
# ==============================================================================
def _build_mc_perturbation_configs(
    default_params: dict[str, Any],
    param_schema: list[dict[str, Any]],
    n_samples: int = 16,
    jitter_pct: float = 0.25,
    seed: int = 303,
) -> list[dict[str, Any]]:
    """Build exact default + axial 1-at-a-time sweeps + joint Monte Carlo parameter jitter configs."""
    num_specs = [
        s
        for s in param_schema
        if s.get("type") in ("int", "float")
        and s.get("key") in default_params
        and s.get("min") is not None
        and s.get("max") is not None
    ]
    if not num_specs:
        return [
            {
                "params": dict(default_params),
                "kind": "default",
                "varied_param": None,
                "distance_pct": 0.0,
                "label": "Default",
            }
        ]

    target_n = min(max(int(n_samples), 4), 64)
    jit = min(max(float(jitter_pct), 0.05), 0.60)
    candidates: list[dict[str, Any]] = []
    seen: set[tuple[tuple[str, Any], ...]] = set()

    def _dist_pct(cfg: dict[str, Any]) -> float:
        diffs: list[float] = []
        for s in num_specs:
            k = s["key"]
            d_v = float(default_params[k])
            c_v = float(cfg[k])
            span = max(abs(d_v), float(s["max"]) - float(s["min"]), 1e-6)
            denom = abs(d_v) if abs(d_v) > 1e-6 else span
            diffs.append(abs(c_v - d_v) / denom * 100.0)
        return round(float(math.sqrt(sum(x * x for x in diffs) / max(len(diffs), 1))), 1)

    def _try_add(cfg: dict[str, Any], kind: str, varied: Optional[str] = None) -> bool:
        if not _is_valid_param_combo(cfg):
            return False
        sig = tuple(sorted((str(k), v) for k, v in cfg.items()))
        if sig in seen:
            return False
        seen.add(sig)
        lbl = "Default" if kind == "default" else ", ".join(f"{s['key']}={cfg[s['key']]}" for s in num_specs[:3])
        if len(num_specs) > 3 and kind != "default":
            lbl += "…"
        candidates.append(
            {
                "params": cfg,
                "kind": kind,
                "varied_param": varied,
                "distance_pct": 0.0 if kind == "default" else _dist_pct(cfg),
                "label": lbl,
            }
        )
        return True

    _try_add(dict(default_params), "default", None)

    # Axial 1-at-a-time sweeps (-jitter, +jitter) for per-parameter sensitivity
    for s in num_specs:
        k = s["key"]
        p_type = str(s.get("type", "float"))
        p_min = float(s["min"])
        p_max = float(s["max"])
        p_step = float(s.get("step", 1 if p_type == "int" else 0.01))
        d_val = float(default_params[k])
        span = p_max - p_min
        delta = max(abs(d_val) * jit, span * (jit * 0.5), p_step)
        for sign in (-1.0, 1.0):
            cfg = dict(default_params)
            cfg[k] = _snap_param(d_val + sign * delta, p_min, p_max, p_step, p_type)
            if not _try_add(cfg, "axial", k):
                # Try 2x step away if snapped onto boundary or default
                cfg2 = dict(default_params)
                cfg2[k] = _snap_param(d_val + sign * max(2.0 * p_step, delta), p_min, p_max, p_step, p_type)
                _try_add(cfg2, "axial", k)

    # Joint Monte Carlo parameter perturbations across all numeric parameters simultaneously
    rng = np.random.default_rng(int(seed))
    attempts = 0
    max_attempts = max(target_n * 25, 150)
    while len(candidates) < target_n and attempts < max_attempts:
        attempts += 1
        cfg = dict(default_params)
        for s in num_specs:
            k = s["key"]
            p_type = str(s.get("type", "float"))
            p_min = float(s["min"])
            p_max = float(s["max"])
            p_step = float(s.get("step", 1 if p_type == "int" else 0.01))
            d_val = float(default_params[k])
            span = p_max - p_min
            if abs(d_val) > 1e-6:
                raw_v = d_val * (1.0 + float(rng.uniform(-jit, jit)))
            else:
                raw_v = d_val + float(rng.uniform(-jit, jit)) * span * 0.5
            cfg[k] = _snap_param(raw_v, p_min, p_max, p_step, p_type)
        _try_add(cfg, "mc_joint", "ALL")

    return candidates[: max(target_n, len(num_specs) * 2 + 1)]


def run_parameter_perturbation(
    strategy_id: str,
    prices: pd.DataFrame,
    params: Optional[dict[str, Any]] = None,
    cost_bps: float = DEFAULT_COST_BPS,
    eval_start: str = DEFAULT_EVAL_START,
    oos_start: str = DEFAULT_OOS_START,
    n_samples: int = 16,
    jitter_pct: float = 0.25,
    seed: int = 303,
    custom_spec: Optional[dict[str, Any]] = None,
    max_seconds: Optional[float] = None,
) -> dict[str, Any]:
    """Perturb strategy parameters via axial + joint Monte Carlo sampling to detect parameter cliffs."""
    if custom_spec is not None:
        tmpl = next((t for t in CUSTOM_TEMPLATES if t["id"] == custom_spec["template_id"]), CUSTOM_TEMPLATES[0])
        base_params = dict(custom_spec.get("params", {}))
        param_schema = list(tmpl.get("param_schema", []))

        def _run_fn(cfg: dict[str, Any]) -> pd.DataFrame:
            return run_custom_template(custom_spec["template_id"], prices, custom_spec["tickers"], cfg)

    elif strategy_id in STRATEGIES:
        meta = STRATEGIES[strategy_id]
        base_params = dict(meta["default_params"])
        param_schema = list(meta.get("param_schema", []))

        def _run_fn(cfg: dict[str, Any]) -> pd.DataFrame:
            return meta["fn"](prices, cfg)

    else:
        spec = db.get_custom_strategy(strategy_id)
        if spec is None:
            raise KeyError(f"Unknown strategy_id: {strategy_id}")
        tmpl = next((t for t in CUSTOM_TEMPLATES if t["id"] == spec["template_id"]), CUSTOM_TEMPLATES[0])
        base_params = dict(spec["params"])
        param_schema = list(tmpl.get("param_schema", []))

        def _run_fn(cfg: dict[str, Any]) -> pd.DataFrame:
            return run_custom_template(spec["template_id"], prices, spec["tickers"], cfg)

    if params:
        base_params.update(params)

    eval_ts = pd.Timestamp(eval_start)
    if eval_ts not in prices.index:
        valid_dates = prices.index[prices.index >= eval_ts]
        if len(valid_dates) == 0:
            raise ValueError(f"No data available on or after eval_start={eval_start}")
        eval_ts = valid_dates[0]

    oos_ts = pd.Timestamp(oos_start)
    rf_series = (
        prices[RISK_FREE_TICKER].pct_change().loc[eval_ts:].fillna(0.0)
        if RISK_FREE_TICKER in prices.columns
        else pd.Series(0.0, index=prices.loc[eval_ts:].index, dtype=float)
    )

    candidates = _build_mc_perturbation_configs(
        base_params,
        param_schema,
        n_samples=n_samples,
        jitter_pct=jitter_pct,
        seed=seed,
    )

    t0 = time.monotonic()
    samples_out: list[dict[str, Any]] = []
    min_eval = min(6, len(candidates))

    for idx_c, cand in enumerate(candidates):
        if (
            max_seconds is not None
            and idx_c >= min_eval
            and (time.monotonic() - t0) >= float(max_seconds)
        ):
            break
        try:
            tw = _run_fn(cand["params"])
            net_r, _ = _causal_net_returns(tw, prices, cost_bps=cost_bps, eval_ts=eval_ts, lag=1)
            rf_al = rf_series.reindex(net_r.index).fillna(0.0).to_numpy(dtype=np.float64)
            arr_full = net_r.to_numpy(dtype=np.float64)
            sr_full = _annualized_sharpe_np(arr_full - rf_al)
            cagr_full, mdd_full = _cagr_and_mdd_np(arr_full)

            oos_mask = net_r.index >= oos_ts
            if int(oos_mask.sum()) >= 20:
                sr_oos = _annualized_sharpe_np(arr_full[oos_mask] - rf_al[oos_mask])
            else:
                sr_oos = sr_full

            samples_out.append(
                {
                    "label": cand["label"],
                    "kind": cand["kind"],
                    "varied_param": cand["varied_param"],
                    "distance_pct": cand["distance_pct"],
                    "params": dict(cand["params"]),
                    "sharpe": round(sr_full, 3),
                    "oos_sharpe": round(sr_oos, 3),
                    "cagr_pct": round(cagr_full, 2),
                    "max_dd_pct": round(mdd_full, 2),
                }
            )
        except Exception:
            continue

    if not samples_out:
        return sanitize_json({"computed": False, "n_samples": 0, "verdict_th": "ไม่สามารถสุ่มทดสอบพารามิเตอร์ได้"})

    srs = np.array([s["sharpe"] for s in samples_out], dtype=np.float64)
    oos_srs = np.array([s["oos_sharpe"] for s in samples_out], dtype=np.float64)
    def_row = next((s for s in samples_out if s["kind"] == "default"), samples_out[0])
    def_sr = float(def_row["sharpe"])
    def_oos_sr = float(def_row["oos_sharpe"])

    mean_sr = float(np.mean(srs))
    med_sr = float(np.median(srs))
    std_sr = float(np.std(srs, ddof=1)) if len(srs) > 1 else 0.0
    min_sr = float(np.min(srs))
    p10_sr = float(np.percentile(srs, 10))
    p25_sr = float(np.percentile(srs, 25))
    p75_sr = float(np.percentile(srs, 75))
    p90_sr = float(np.percentile(srs, 90))
    sharpe_iqr = max(0.0, p75_sr - p25_sr)
    param_cv = (std_sr / abs(mean_sr)) if abs(mean_sr) > 0.05 else 9.99
    med_oos_sr = float(np.median(oos_srs))
    worst_mdd_pct = float(min(s["max_dd_pct"] for s in samples_out))

    if def_sr > 0.05:
        retention_pct = max(0.0, min(150.0, (med_sr / def_sr) * 100.0))
        pct_retain_70 = float(np.mean(srs >= 0.70 * def_sr) * 100.0)
    else:
        retention_pct = 100.0 if med_sr >= def_sr else 0.0
        pct_retain_70 = float(np.mean(srs > 0.0) * 100.0)

    if def_oos_sr > 0.05:
        oos_retention_pct = max(0.0, min(150.0, (med_oos_sr / def_oos_sr) * 100.0))
    else:
        oos_retention_pct = 100.0 if med_oos_sr >= def_oos_sr else 0.0

    pct_pos_sr = float(np.mean(srs > 0.0) * 100.0)
    pct_sr_ge_07 = float(np.mean(srs >= 0.70) * 100.0)
    pct_oos_pos = float(np.mean(oos_srs > 0.0) * 100.0)
    cliff_flag = bool(
        (def_sr >= 0.50 and retention_pct < 65.0)
        or (def_sr >= 0.50 and pct_retain_70 < 50.0)
        or (def_sr > 0.30 and p10_sr < 0.0)
    )

    # Per-parameter sensitivity from axial sweeps
    schema_labels = {s["key"]: s.get("label_th") or s["key"] for s in param_schema if s.get("key")}
    per_param: list[dict[str, Any]] = []
    seen_pkeys: list[str] = []
    for s in param_schema:
        k = s.get("key")
        if k and s.get("type") in ("int", "float") and k in base_params:
            seen_pkeys.append(k)
    for pk in seen_pkeys:
        ax = [x for x in samples_out if x["kind"] == "axial" and x["varied_param"] == pk]
        ax_vals = [x["sharpe"] for x in ax] + [def_sr]
        lo_sr = min(ax_vals)
        hi_sr = max(ax_vals)
        spread = hi_sr - lo_sr
        if def_sr > 0.05:
            sens_pct = min(200.0, spread / def_sr * 100.0)
        else:
            sens_pct = spread * 100.0
        per_param.append(
            {
                "key": pk,
                "label_th": schema_labels.get(pk, pk),
                "default_value": base_params.get(pk),
                "min_sharpe": round(lo_sr, 3),
                "max_sharpe": round(hi_sr, 3),
                "spread_sharpe": round(spread, 3),
                "sensitivity_pct": round(sens_pct, 1),
                "n_tested": len(ax),
            }
        )
    per_param.sort(key=lambda x: x["spread_sharpe"], reverse=True)

    if cliff_flag:
        verdict_th = (
            f"พบความเสี่ยง Parameter Cliff: เมื่อสุ่มขยับพารามิเตอร์ ±{int(round(jitter_pct * 100))}% "
            f"Median Sharpe เหลือ {med_sr:.2f} (Retention {retention_pct:.0f}%, 10th% = {p10_sr:.2f}) — กลยุทธ์ไวต่อค่าพารามิเตอร์สูง"
        )
    elif retention_pct >= 85.0 and pct_retain_70 >= 75.0 and def_sr > 0.2:
        verdict_th = (
            f"พารามิเตอร์อยู่บน Broad Plateau แข็งแกร่ง: สุ่มขยับ ±{int(round(jitter_pct * 100))}% "
            f"({len(samples_out)} ชุด) รักษา Sharpe เฉลี่ยได้ {retention_pct:.0f}% และ {pct_retain_70:.0f}% ของชุดสุ่มยังทำได้ ≥70% ของค่าตั้งต้น"
        )
    else:
        verdict_th = (
            f"ความเสถียรพารามิเตอร์ระดับปานกลาง (Retention {retention_pct:.0f}%, Plateau≥70% = {pct_retain_70:.0f}%, "
            f"Median Sharpe {med_sr:.2f} เทียบค่าตั้งต้น {def_sr:.2f})"
        )

    samples_sorted = sorted(samples_out, key=lambda x: (x["distance_pct"], -x["sharpe"]))
    return sanitize_json(
        {
            "computed": True,
            "n_samples": int(len(samples_out)),
            "jitter_pct": round(float(jitter_pct) * 100.0, 1),
            "default_sharpe": round(def_sr, 3),
            "mean_sharpe": round(mean_sr, 3),
            "median_sharpe": round(med_sr, 3),
            "std_sharpe": round(std_sr, 3),
            "min_sharpe": round(min_sr, 3),
            "p10_sharpe": round(p10_sr, 3),
            "p25_sharpe": round(p25_sr, 3),
            "p75_sharpe": round(p75_sr, 3),
            "p90_sharpe": round(p90_sr, 3),
            "sharpe_iqr": round(sharpe_iqr, 3),
            "param_cv": round(param_cv, 3),
            "default_oos_sharpe": round(def_oos_sr, 3),
            "median_oos_sharpe": round(med_oos_sr, 3),
            "oos_retention_pct": round(oos_retention_pct, 1),
            "sharpe_retention_pct": round(retention_pct, 1),
            "pct_positive_sharpe": round(pct_pos_sr, 1),
            "pct_retain_70": round(pct_retain_70, 1),
            "pct_sharpe_ge_07": round(pct_sr_ge_07, 1),
            "pct_oos_positive": round(pct_oos_pos, 1),
            "worst_mdd_pct": round(worst_mdd_pct, 2),
            "cliff_flag": cliff_flag,
            "per_param_sensitivity": per_param,
            "samples": samples_sorted,
            "verdict_th": verdict_th,
        }
    )


# ==============================================================================
# Composite Robustness Scorer & Orchestrators
# ==============================================================================
def compute_robustness_score(
    mc_paths: dict[str, Any],
    edge_test: dict[str, Any],
    execution_stress: dict[str, Any],
    regime_stability: dict[str, Any],
    param_perturbation: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """Combine the 5 pillars into a 0..100 institutional Robustness Score & Grade."""
    def _clamp01(x: float) -> float:
        return max(0.0, min(1.0, float(x)))

    # Pillar 1: Monte Carlo Paths & Tail Quality (0..20)
    sr_p5_sc = _clamp01((float(mc_paths.get("sharpe_p5") or -1.0) + 0.10) / 0.80)
    p_cagr_sc = _clamp01((float(mc_paths.get("prob_positive_cagr_pct") or 0.0) - 60.0) / 40.0)
    dd95 = abs(float(mc_paths.get("mdd_p95") or -100.0))
    dd95_sc = _clamp01((45.0 - dd95) / 30.0)
    beat_sc = _clamp01(float(mc_paths.get("prob_beat_bench_pct") or 0.0) / 75.0)
    mc_score = 20.0 * (0.30 * sr_p5_sc + 0.20 * p_cagr_sc + 0.30 * dd95_sc + 0.20 * beat_sc)

    # Pillar 2: Edge Significance & Timing Skill (0..25)
    t_p = float(edge_test.get("timing_p_value") or 1.0)
    a_p = float(edge_test.get("alpha_p_value") or 1.0)
    nw_t = float(edge_test.get("nw_t_stat") or 0.0)
    a_sc = _clamp01((0.15 - a_p) / 0.14)
    nw_sc = _clamp01((nw_t - 0.5) / 3.0)
    t_sc = _clamp01((0.35 - t_p) / 0.32)
    edge_score = 25.0 * (0.35 * a_sc + 0.25 * nw_sc + 0.40 * t_sc)

    # Pillar 3: Execution Delay, Cost & Fill-Noise (0..15)
    t2_sc = _clamp01((float(execution_stress.get("delay_t2_retention_pct") or 0.0) - 50.0) / 45.0)
    be_sc = _clamp01(float(execution_stress.get("breakeven_cost_bps") or 0.0) / 80.0)
    noise_sr_sc = _clamp01(float(execution_stress.get("noise_sharpe_p5") or 0.0) / 0.85)
    exec_score = 15.0 * (0.35 * t2_sc + 0.30 * be_sc + 0.35 * noise_sr_sc)

    # Pillar 4: Crisis Survival & Jackknife Stability (0..15)
    min_jk_sc = _clamp01((float(regime_stability.get("min_jackknife_sharpe") or 0.0) - 0.10) / 0.85)
    pos_yr_sc = _clamp01((float(regime_stability.get("positive_years_pct") or 0.0) - 45.0) / 45.0)
    crises = regime_stability.get("crises") or []
    bear_crises = [c for c in crises if float(c.get("bench_ret_pct") or 0.0) < 0.0]
    if bear_crises:
        avg_alpha = sum(float(c.get("alpha_pct") or 0.0) for c in bear_crises) / len(bear_crises)
        crisis_sc = _clamp01((avg_alpha + 5.0) / 20.0)
    else:
        crisis_sc = _clamp01(float(regime_stability.get("rolling_3y_pos_pct") or 0.0) / 100.0)
    one_hit_pen = 0.70 if regime_stability.get("one_hit_wonder_flag") else 1.0
    regime_score = 15.0 * one_hit_pen * (0.35 * min_jk_sc + 0.30 * pos_yr_sc + 0.35 * crisis_sc)

    # Pillar 5: Parameter Perturbation Plateau & OOS Strength (0..25, or reweighted out of 75 if not computed yet)
    has_param = bool(param_perturbation and param_perturbation.get("computed"))
    if has_param:
        ret_sc = _clamp01((float(param_perturbation.get("sharpe_retention_pct") or 0.0) - 40.0) / 55.0)
        plat_sc = _clamp01((float(param_perturbation.get("pct_retain_70") or 0.0) - 30.0) / 65.0)
        oos_sr_sc = _clamp01(float(param_perturbation.get("median_oos_sharpe") or 0.0) / 0.90)
        p10_sc = _clamp01((float(param_perturbation.get("p10_sharpe") or -1.0) + 0.05) / 0.75)
        cliff_pen = 0.72 if param_perturbation.get("cliff_flag") else 1.0
        param_score = 25.0 * cliff_pen * (0.30 * ret_sc + 0.30 * plat_sc + 0.25 * oos_sr_sc + 0.15 * p10_sc)
        total_score = mc_score + edge_score + exec_score + regime_score + param_score
    else:
        param_score = 0.0
        total_score = (mc_score + edge_score + exec_score + regime_score) / 0.75

    total_score = round(min(max(total_score, 0.0), 100.0), 1)
    if total_score >= 85.0:
        grade = "A+"
        tier_th = "ความแข็งแกร่งระดับสถาบันสูงสุด (Elite Anti-Fragile)"
    elif total_score >= 74.0:
        grade = "A"
        tier_th = "แข็งแกร่งสูง (Institutional Robust)"
    elif total_score >= 60.0:
        grade = "B"
        tier_th = "แข็งแกร่งดี (Solid — ใช้ได้จริง)"
    elif total_score >= 45.0:
        grade = "C"
        tier_th = "ปานกลาง / เฝ้าระวัง (Moderate — ควรลดขนาดพอร์ต)"
    elif total_score >= 30.0:
        grade = "D"
        tier_th = "เปราะบาง (Fragile — มีจุดอ่อนด้านพารามิเตอร์หรือช่วงเวลา)"
    else:
        grade = "F"
        tier_th = "ไม่ผ่านเกณฑ์ความทนทาน (Fail — เสี่ยง Overfit / No Edge)"

    return sanitize_json(
        {
            "score": total_score,
            "grade": grade,
            "tier_label_th": tier_th,
            "has_param_perturbation": has_param,
            "pillar_scores": {
                "mc": round(mc_score, 1),
                "edge": round(edge_score, 1),
                "param": round(param_score, 1),
                "execution": round(exec_score, 1),
                "regime": round(regime_score, 1),
            },
            "verdict_th": f"คะแนนความทนทาน {total_score:.1f}/100 (Grade {grade}) — {tier_th}",
        }
    )


def run_fast_robustness_pillars(
    strategy_id: str,
    target_w: pd.DataFrame,
    exec_w: pd.DataFrame,
    asset_rets: pd.DataFrame,
    traded: pd.Series,
    net_ret: pd.Series,
    bench_ret: pd.Series,
    rf_ret: pd.Series,
    prices: pd.DataFrame,
    eval_ts: pd.Timestamp,
    cost_bps: float = DEFAULT_COST_BPS,
    n_mc_paths: int = 2000,
    n_perm: int = 500,
    existing_param_perturbation: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """Run fast Pillars 1–4 + Quant Tear-Sheet and preserve any persisted Pillar 5 audit."""
    mc_paths = run_mc_path_simulation(net_ret, bench_ret=bench_ret, rf_ret=rf_ret, n_paths=n_mc_paths)
    edge_test = run_mc_edge_permutation_test(
        exec_w=exec_w,
        asset_rets=asset_rets,
        traded=traded,
        net_ret=net_ret,
        rf_ret=rf_ret,
        cost_bps=cost_bps,
        n_perm=n_perm,
    )
    exec_stress = run_execution_and_noise_stress(
        target_w=target_w,
        prices=prices,
        eval_ts=eval_ts,
        rf_ret=rf_ret,
        base_cost_bps=cost_bps,
        n_noise_paths=500,
    )
    regime_stab = run_regime_and_jackknife_stability(net_ret=net_ret, bench_ret=bench_ret, rf_ret=rf_ret)
    quant_metrics = compute_quant_tear_sheet(net_ret=net_ret, bench_ret=bench_ret, rf_ret=rf_ret)
    param_p = (
        existing_param_perturbation
        if isinstance(existing_param_perturbation, dict) and existing_param_perturbation.get("computed")
        else {"computed": False, "verdict_th": "ยังไม่ได้รัน Monte Carlo Parameter Perturbation (กดรันได้ในแท็บนี้หรือ Leaderboard)"}
    )
    summary = compute_robustness_score(mc_paths, edge_test, exec_stress, regime_stab, param_p)
    return sanitize_json(
        {
            "strategy_id": strategy_id,
            "summary": summary,
            "quant_metrics": quant_metrics,
            "mc_paths": mc_paths,
            "edge_test": edge_test,
            "execution_stress": exec_stress,
            "regime_stability": regime_stab,
            "param_perturbation": param_p,
        }
    )


def run_full_robustness_audit(
    strategy_id: str,
    prices: pd.DataFrame,
    params: Optional[dict[str, Any]] = None,
    cost_bps: float = DEFAULT_COST_BPS,
    eval_start: str = DEFAULT_EVAL_START,
    oos_start: str = DEFAULT_OOS_START,
    n_mc_paths: int = 5000,
    n_perm: int = 1000,
    n_noise_paths: int = 1000,
    n_param_samples: int = 16,
    jitter_pct: float = 0.25,
    avg_block_len: int = 10,
    custom_spec: Optional[dict[str, Any]] = None,
    max_param_seconds: Optional[float] = None,
) -> dict[str, Any]:
    """Run complete 5-Pillar Monte Carlo, Parameter Perturbation & Institutional Quant Tear-Sheet."""
    if custom_spec is not None:
        used_params = dict(custom_spec.get("params", {}))
        if params:
            used_params.update(params)
        target_w = run_custom_template(custom_spec["template_id"], prices, custom_spec["tickers"], used_params)
    elif strategy_id in STRATEGIES:
        meta = STRATEGIES[strategy_id]
        used_params = dict(meta["default_params"])
        if params:
            used_params.update(params)
        target_w = meta["fn"](prices, used_params)
    else:
        spec = db.get_custom_strategy(strategy_id)
        if spec is None:
            raise KeyError(f"Unknown strategy_id: {strategy_id}")
        used_params = dict(spec["params"])
        if params:
            used_params.update(params)
        target_w = run_custom_template(spec["template_id"], prices, spec["tickers"], used_params)

    eval_ts = pd.Timestamp(eval_start)
    if eval_ts not in prices.index:
        valid_dates = prices.index[prices.index >= eval_ts]
        if len(valid_dates) == 0:
            raise ValueError(f"No data available on or after eval_start={eval_start}")
        eval_ts = valid_dates[0]

    exec_w = target_w.shift(1).fillna(0.0)
    asset_rets = prices[exec_w.columns].pct_change(fill_method=None).fillna(0.0)
    exec_eval = exec_w.loc[eval_ts:]
    rets_eval = asset_rets.loc[eval_ts:]
    risky_cols = [c for c in exec_eval.columns if c != RISK_FREE_TICKER]
    if risky_cols:
        traded = (
            exec_eval[risky_cols]
            .diff()
            .abs()
            .sum(axis=1)
            .fillna(exec_eval[risky_cols].iloc[0].abs().sum())
        )
    else:
        traded = pd.Series(0.0, index=exec_eval.index, dtype=float)
    net_ret = (exec_eval * rets_eval).sum(axis=1) - traded * (float(cost_bps) / 10000.0)
    bench_ret = prices[BENCHMARK_TICKER].pct_change(fill_method=None).loc[eval_ts:].fillna(0.0)
    rf_ret = (
        prices[RISK_FREE_TICKER].pct_change(fill_method=None).loc[eval_ts:].fillna(0.0)
        if RISK_FREE_TICKER in prices.columns
        else pd.Series(0.0, index=net_ret.index, dtype=float)
    )

    mc_paths = run_mc_path_simulation(
        net_ret,
        bench_ret=bench_ret,
        rf_ret=rf_ret,
        n_paths=n_mc_paths,
        avg_block_len=avg_block_len,
    )
    edge_test = run_mc_edge_permutation_test(
        exec_w=exec_eval,
        asset_rets=rets_eval,
        traded=traded,
        net_ret=net_ret,
        rf_ret=rf_ret,
        cost_bps=cost_bps,
        n_perm=n_perm,
    )
    exec_stress = run_execution_and_noise_stress(
        target_w=target_w,
        prices=prices,
        eval_ts=eval_ts,
        rf_ret=rf_ret,
        base_cost_bps=cost_bps,
        n_noise_paths=n_noise_paths,
    )
    regime_stab = run_regime_and_jackknife_stability(net_ret=net_ret, bench_ret=bench_ret, rf_ret=rf_ret)
    quant_metrics = compute_quant_tear_sheet(net_ret=net_ret, bench_ret=bench_ret, rf_ret=rf_ret)
    param_p = run_parameter_perturbation(
        strategy_id=strategy_id,
        prices=prices,
        params=used_params,
        cost_bps=cost_bps,
        eval_start=eval_start,
        oos_start=oos_start,
        n_samples=n_param_samples,
        jitter_pct=jitter_pct,
        custom_spec=custom_spec,
        max_seconds=max_param_seconds,
    )
    summary = compute_robustness_score(mc_paths, edge_test, exec_stress, regime_stab, param_p)
    return sanitize_json(
        {
            "strategy_id": strategy_id,
            "params": used_params,
            "cost_bps": float(cost_bps),
            "eval_start": eval_ts.strftime("%Y-%m-%d"),
            "oos_start": oos_start,
            "summary": summary,
            "quant_metrics": quant_metrics,
            "mc_paths": mc_paths,
            "edge_test": edge_test,
            "execution_stress": exec_stress,
            "regime_stability": regime_stab,
            "param_perturbation": param_p,
        }
    )


# ==============================================================================
# Parallel Batch Pre-Computation Across All Strategies
# ==============================================================================
_WORKER_PRICES: Optional[pd.DataFrame] = None


def _init_worker() -> None:
    global _WORKER_PRICES
    _WORKER_PRICES = get_prices()


def _audit_one_worker(task_args: tuple[str, int, float, int, int, int, float, str, str]) -> tuple[str, dict[str, Any]]:
    sid, n_mc_paths, jitter_pct, n_perm, n_noise_paths, n_param_samples, cost_bps, eval_start, oos_start = task_args
    prices = _WORKER_PRICES if _WORKER_PRICES is not None else get_prices()
    if sid not in STRATEGIES:
        c_spec = db.get_custom_strategy(sid)
        if c_spec and any(t.upper().startswith("CRYPTO:") or t.upper() == "BTCUSD" for t in c_spec.get("tickers", [])):
            prices = get_prices(c_spec["tickers"] + [BENCHMARK_TICKER, RISK_FREE_TICKER])
    payload = run_full_robustness_audit(
        strategy_id=sid,
        prices=prices,
        cost_bps=cost_bps,
        eval_start=eval_start,
        oos_start=oos_start,
        n_mc_paths=n_mc_paths,
        n_perm=n_perm,
        n_noise_paths=n_noise_paths,
        n_param_samples=n_param_samples,
        jitter_pct=jitter_pct,
        max_param_seconds=28.0,
    )
    return sid, payload


def run_all_robustness_audits(
    n_mc_paths: int = 5000,
    n_perm: int = 1000,
    n_noise_paths: int = 1000,
    n_param_samples: int = 16,
    jitter_pct: float = 0.25,
    cost_bps: float = DEFAULT_COST_BPS,
    eval_start: str = DEFAULT_EVAL_START,
    oos_start: str = DEFAULT_OOS_START,
    max_workers: int = 6,
    verbose: bool = True,
) -> list[dict[str, Any]]:
    """Run full 5-pillar robustness audit across all built-in + custom strategies in parallel."""
    db.init_db()
    custom_list = db.list_custom_strategies()
    all_ids = list(STRATEGIES.keys()) + [c["strategy_id"] for c in custom_list]
    tasks = [
        (sid, n_mc_paths, jitter_pct, n_perm, n_noise_paths, n_param_samples, cost_bps, eval_start, oos_start)
        for sid in all_ids
    ]

    t0 = time.time()
    summary_rows: list[dict[str, Any]] = []
    n_total = len(tasks)
    workers = max(1, min(int(max_workers), n_total))

    if workers <= 1:
        _init_worker()
        for idx, t in enumerate(tasks, 1):
            sid, payload = _audit_one_worker(t)
            db.save_robustness_result(sid, payload, cost_bps=cost_bps, eval_start=eval_start)
            sm = payload["summary"]
            ed = payload["edge_test"]
            pp = payload["param_perturbation"]
            summary_rows.append({"strategy_id": sid, "score": sm["score"], "grade": sm["grade"]})
            if verbose:
                print(
                    f"[{idx}/{n_total}] {sid:32s} -> Score {sm['score']:5.1f} ({sm['grade']:2s}) | "
                    f"Edge p={ed['alpha_p_value']:.3f} Tim p={ed['timing_p_value']:.3f} | "
                    f"Plateau={pp.get('pct_retain_70', 0):.0f}% ({pp.get('n_samples', 0)} runs)",
                    flush=True,
                )
    else:
        mp_ctx = multiprocessing.get_context("spawn")
        with ProcessPoolExecutor(max_workers=workers, mp_context=mp_ctx, initializer=_init_worker) as pool:
            for idx, (sid, payload) in enumerate(pool.map(_audit_one_worker, tasks), 1):
                db.save_robustness_result(sid, payload, cost_bps=cost_bps, eval_start=eval_start)
                sm = payload["summary"]
                ed = payload["edge_test"]
                pp = payload["param_perturbation"]
                summary_rows.append({"strategy_id": sid, "score": sm["score"], "grade": sm["grade"]})
                if verbose:
                    print(
                        f"[{idx}/{n_total}] {sid:32s} -> Score {sm['score']:5.1f} ({sm['grade']:2s}) | "
                        f"Edge p={ed['alpha_p_value']:.3f} Tim p={ed['timing_p_value']:.3f} | "
                        f"Plateau={pp.get('pct_retain_70', 0):.0f}% ({pp.get('n_samples', 0)} runs)",
                        flush=True,
                    )

    if verbose:
        summary_rows.sort(key=lambda r: r["score"], reverse=True)
        print(f"\n[RobustnessLab] Completed {n_total} strategies in {time.time() - t0:.1f}s")
        print("TOP 5:", summary_rows[:5])
        print("BOTTOM 5:", summary_rows[-5:])
    return summary_rows


def rescore_saved_robustness_results() -> dict[str, Any]:
    """Recompute composite summary scores & grades across all saved robustness_results rows."""
    saved = db.get_all_robustness_results()
    grades: dict[str, int] = {}
    ranked: list[tuple[float, str, str]] = []
    for sid, rec in saved.items():
        payload = dict(rec.get("payload") or {})
        sm = compute_robustness_score(
            payload.get("mc_paths") or {},
            payload.get("edge_test") or {},
            payload.get("execution_stress") or {},
            payload.get("regime_stability") or {},
            payload.get("param_perturbation"),
        )
        payload["summary"] = sm
        db.save_robustness_result(
            sid,
            payload,
            cost_bps=float(rec.get("cost_bps", DEFAULT_COST_BPS)),
            eval_start=str(rec.get("eval_start", DEFAULT_EVAL_START)),
        )
        g = sm["grade"]
        grades[g] = grades.get(g, 0) + 1
        ranked.append((float(sm["score"]), g, sid))
    ranked.sort(reverse=True)
    return {
        "count": len(ranked),
        "grades": grades,
        "top5": [{"id": s, "score": sc, "grade": g} for sc, g, s in ranked[:5]],
        "bottom5": [{"id": s, "score": sc, "grade": g} for sc, g, s in ranked[-5:]],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="AlphaVault Universal Monte Carlo & Robustness Lab CLI")
    parser.add_argument("--all", action="store_true", help="Audit all built-in and custom strategies")
    parser.add_argument("--strategy", type=str, default="", help="Single strategy_id to audit")
    parser.add_argument("--mc-paths", type=int, default=5000)
    parser.add_argument("--perm", type=int, default=1000)
    parser.add_argument("--noise-paths", type=int, default=1000)
    parser.add_argument("--samples", type=int, default=16)
    parser.add_argument("--jitter", type=float, default=0.25)
    parser.add_argument("--workers", type=int, default=6)
    args = parser.parse_args()

    if args.all:
        run_all_robustness_audits(
            n_mc_paths=args.mc_paths,
            n_perm=args.perm,
            n_noise_paths=args.noise_paths,
            n_param_samples=args.samples,
            jitter_pct=args.jitter,
            max_workers=args.workers,
            verbose=True,
        )
    elif args.strategy:
        p = get_prices()
        res = run_full_robustness_audit(
            strategy_id=args.strategy,
            prices=p,
            n_mc_paths=args.mc_paths,
            n_perm=args.perm,
            n_noise_paths=args.noise_paths,
            n_param_samples=args.samples,
            jitter_pct=args.jitter,
        )
        db.save_robustness_result(args.strategy, res, cost_bps=DEFAULT_COST_BPS, eval_start=DEFAULT_EVAL_START)
        print(res["summary"])
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
