"""4-Pillar Real-Time Alpha Decay & Traffic-Light Governance Monitor.

Implements strictly causal quantitative decay diagnostics grounded in:
- Page (1954): One-sided CUSUM for downside alpha erosion
- Wald (1945): Sequential Probability Ratio Test (SPRT) for OOS edge confirmation vs decay
- Adams & MacKay (2007): Exact Bayesian Online Change-Point Detection (BOCPD) with NIG prior
- Perold (1988) & McLean & Pontiff (2016): Implementation Shortfall / Cost-Drag Audit
- Retail Quant Governance Handbook: Traffic-Light Tiers (GREEN/YELLOW/RED), Gradual Drawdown Ladder,
  and 3-Way Forensic Diagnosis (Execution Drag vs Regime Shift vs Structural Alpha Decay).
"""

from __future__ import annotations

import math
from typing import Any, Optional

import numpy as np
import pandas as pd
from scipy.special import gammaln

from metrics import TRADING_DAYS, compute_equity_and_drawdown, sanitize_json

MAX_SERIES_POINTS = 260


def _downsample_indices(
    n: int,
    max_points: int = MAX_SERIES_POINTS,
    keep_indices: Optional[list[int]] = None,
) -> np.ndarray:
    """Return sorted unique indices of length <= max_points, preserving endpoints and extrema."""
    if n <= 0:
        return np.array([], dtype=int)
    if n <= max_points:
        return np.arange(n, dtype=int)

    forced: set[int] = {0, n - 1}
    if keep_indices:
        for k in keep_indices:
            if 0 <= int(k) < n:
                forced.add(int(k))

    if len(forced) >= max_points:
        return np.array(sorted(forced)[:max_points], dtype=int)

    budget = max_points - len(forced)
    grid = np.linspace(0, n - 1, num=max_points, dtype=int)
    selected = set(forced)
    for g in grid:
        gi = int(g)
        if gi not in selected:
            selected.add(gi)
            if len(selected) >= max_points:
                break

    # Safety fill if rounding produced duplicates
    if len(selected) < min(max_points, n) and budget > 0:
        step = max(1, n // max_points)
        for i in range(0, n, step):
            selected.add(i)
            if len(selected) >= max_points:
                break

    return np.array(sorted(selected)[:max_points], dtype=int)


def _format_dates(index: pd.Index, idx: np.ndarray) -> list[str]:
    """Format DatetimeIndex or generic Index entries cleanly to ISO YYYY-MM-DD strings."""
    if len(idx) == 0:
        return []
    sub = index[idx]
    out: list[str] = []
    for d in sub:
        if isinstance(d, pd.Timestamp):
            out.append(d.strftime("%Y-%m-%d"))
        else:
            out.append(str(d)[:10])
    return out


def _align_excess_returns(
    daily_ret: pd.Series,
    rf_ret: Optional[pd.Series] = None,
) -> tuple[pd.Series, pd.Series]:
    """Drop NaNs from daily_ret and align risk-free returns cleanly."""
    ret = daily_ret.dropna().astype(float)
    if ret.empty:
        return ret, ret.copy()
    if rf_ret is not None:
        rf = rf_ret.reindex(ret.index).fillna(0.0).astype(float)
    else:
        rf = pd.Series(0.0, index=ret.index, dtype=float)
    return ret, (ret - rf)


def compute_page_cusum(
    daily_ret: pd.Series,
    rf_ret: pd.Series | None = None,
    omega: float = 0.05,
    threshold_warn: float = 4.5,
    threshold_kill: float = 7.5,
) -> dict[str, Any]:
    """Compute strictly causal one-sided downside Page (1954) CUSUM on standardized excess returns.

    Standardizes daily excess returns causally using expanding mean & std shifted by 1 day
    (first 252 trading days warm-up). Accumulates:
        S_t = max(0.0, S_{t-1} - z_t - omega)
    """
    ret, excess = _align_excess_returns(daily_ret, rf_ret)
    n = len(excess)
    if n < 30:
        return sanitize_json(
            {
                "current_cusum": 0.0,
                "max_cusum": 0.0,
                "threshold_warn": float(threshold_warn),
                "threshold_kill": float(threshold_kill),
                "breach_warn": False,
                "breach_kill": False,
                "dates": _format_dates(excess.index, np.arange(n, dtype=int)),
                "series": [0.0] * n,
            }
        )

    warmup = 252 if n >= 260 else max(20, n // 4)
    exp_mean = excess.expanding(min_periods=warmup).mean().shift(1).values
    exp_std = excess.expanding(min_periods=warmup).std(ddof=1).shift(1).values
    ex_vals = excess.values

    # Floor expected excess mean at 0.0 so a chronically losing strategy is not treated as "expected"
    s_arr = np.zeros(n, dtype=float)
    s_prev = 0.0
    omega_f = float(omega)

    for i in range(warmup, n):
        sd = exp_std[i]
        mu = exp_mean[i]
        if not np.isfinite(sd) or sd <= 1e-8 or not np.isfinite(mu):
            z = 0.0
        else:
            mu_ref = mu if mu > 0.0 else 0.0
            z = (ex_vals[i] - mu_ref) / sd
            if z > 10.0:
                z = 10.0
            elif z < -10.0:
                z = -10.0
        s_prev = max(0.0, s_prev - z - omega_f)
        s_arr[i] = s_prev

    current_cusum = float(s_arr[-1])
    max_idx = int(np.argmax(s_arr))
    max_cusum = float(s_arr[max_idx])

    idx = _downsample_indices(n, max_points=MAX_SERIES_POINTS, keep_indices=[max_idx])
    return sanitize_json(
        {
            "current_cusum": round(current_cusum, 4),
            "max_cusum": round(max_cusum, 4),
            "threshold_warn": float(threshold_warn),
            "threshold_kill": float(threshold_kill),
            "breach_warn": bool(current_cusum >= float(threshold_warn)),
            "breach_kill": bool(current_cusum >= float(threshold_kill)),
            "dates": _format_dates(excess.index, idx),
            "series": [round(float(v), 4) for v in s_arr[idx]],
        }
    )


def compute_wald_sprt(
    daily_ret: pd.Series,
    rf_ret: pd.Series | None = None,
    target_sharpe_ann: float = 0.70,
    alpha: float = 0.05,
    beta: float = 0.10,
    oos_start: str | None = None,
) -> dict[str, Any]:
    """Compute strictly causal Wald Sequential Probability Ratio Test (SPRT) on OOS / recent window.

    Tests:
        H0 (Edge intact): daily mean = (target_sharpe_ann / sqrt(252)) * sigma
        H1 (Decayed to zero edge): daily mean = 0

    Cumulative Log-Likelihood Ratio:
        S_n = sum(log(f_1(x_i) / f_0(x_i))) = sum(0.5 * theta^2 - theta * (x_i / sigma_i))
    where theta = target_sharpe_ann / sqrt(252). Positive S_n favors H1 (decay).
    Upper stop boundary B = ln((1 - beta) / alpha) -> DECAY_CONFIRMED
    Lower confirm boundary A = ln(beta / (1 - alpha)) -> EDGE_CONFIRMED
    """
    alpha_c = min(max(float(alpha), 1e-6), 0.49)
    beta_c = min(max(float(beta), 1e-6), 0.49)
    upper_b = math.log((1.0 - beta_c) / alpha_c)
    lower_a = math.log(beta_c / (1.0 - alpha_c))

    ret, excess = _align_excess_returns(daily_ret, rf_ret)
    n_total = len(excess)
    if n_total < 30:
        return sanitize_json(
            {
                "current_llr": 0.0,
                "upper_bound_B": round(upper_b, 4),
                "lower_bound_A": round(lower_a, 4),
                "status": "MONITORING",
                "dates": _format_dates(excess.index, np.arange(n_total, dtype=int)),
                "series": [0.0] * n_total,
            }
        )

    # Strictly causal expanding volatility computed on the full history BEFORE slicing OOS
    causal_sigma = excess.expanding(min_periods=60).std(ddof=1).shift(1)

    # Select OOS / recent evaluation window
    window_start_idx = 0
    if isinstance(excess.index, pd.DatetimeIndex):
        cutoff_str = oos_start if oos_start else "2020-01-01"
        cutoff_ts = pd.Timestamp(cutoff_str)
        mask_oos = excess.index >= cutoff_ts
        if int(mask_oos.sum()) >= 126:
            window_start_idx = int(np.argmax(mask_oos))
        else:
            window_start_idx = max(60, n_total - 756) if n_total > 120 else max(0, n_total // 3)
    else:
        window_start_idx = max(60, n_total - 756) if n_total > 120 else max(0, n_total // 3)

    win_excess = excess.iloc[window_start_idx:]
    win_sigma = causal_sigma.iloc[window_start_idx:].values
    win_vals = win_excess.values
    m = len(win_vals)

    theta = float(target_sharpe_ann) / math.sqrt(TRADING_DAYS)
    half_theta_sq = 0.5 * theta * theta

    llr = np.zeros(m, dtype=float)
    cum = 0.0
    for i in range(m):
        sd = win_sigma[i]
        if not np.isfinite(sd) or sd <= 1e-8:
            # Causal fallback if window begins before 60-day warm-up completes
            if i >= 20:
                sd = float(np.std(win_vals[:i], ddof=1))
            else:
                sd = 0.0
        if sd > 1e-8:
            z = win_vals[i] / sd
            if z > 10.0:
                z = 10.0
            elif z < -10.0:
                z = -10.0
            step_llr = half_theta_sq - theta * z
            cum += step_llr
        llr[i] = cum

    current_llr = float(llr[-1]) if m > 0 else 0.0
    if current_llr >= upper_b:
        status = "DECAY_CONFIRMED"
    elif current_llr <= lower_a:
        status = "EDGE_CONFIRMED"
    else:
        status = "MONITORING"

    max_idx = int(np.argmax(llr)) if m > 0 else 0
    min_idx = int(np.argmin(llr)) if m > 0 else 0
    idx = _downsample_indices(m, max_points=MAX_SERIES_POINTS, keep_indices=[max_idx, min_idx])

    return sanitize_json(
        {
            "current_llr": round(current_llr, 4),
            "upper_bound_B": round(upper_b, 4),
            "lower_bound_A": round(lower_a, 4),
            "status": status,
            "dates": _format_dates(win_excess.index, idx),
            "series": [round(float(v), 4) for v in llr[idx]],
        }
    )


def _to_weekly_returns(daily_ret: pd.Series) -> tuple[np.ndarray, list[str]]:
    """Compound daily returns into weekly returns using actual last trading date per week."""
    ret = daily_ret.dropna().astype(float)
    if ret.empty:
        return np.array([], dtype=float), []

    if isinstance(ret.index, pd.DatetimeIndex):
        weekly_vals = (1.0 + ret).resample("W-FRI").prod() - 1.0
        last_dates = ret.index.to_series().resample("W-FRI").last()
        valid = last_dates.notna()
        weekly_vals = weekly_vals[valid]
        last_dates = last_dates[valid]
        dates = [d.strftime("%Y-%m-%d") for d in last_dates]
        return weekly_vals.values.astype(float), dates

    # Fallback for non-DatetimeIndex: group into 5-day chunks
    vals = ret.values
    n = len(vals)
    chunks: list[float] = []
    dates: list[str] = []
    for start in range(0, n, 5):
        end = min(start + 5, n)
        chunks.append(float(np.prod(1.0 + vals[start:end]) - 1.0))
        dates.append(str(ret.index[end - 1])[:10])
    return np.array(chunks, dtype=float), dates


def compute_bocpd(
    daily_ret: pd.Series,
    hazard_rate: float = 1.0 / 120.0,
    max_run: int = 250,
) -> dict[str, Any]:
    """Exact causal Adams & MacKay (2007) Bayesian Online Change-Point Detection on weekly returns.

    Uses a Normal-Inverse-Gamma (NIG) conjugate prior yielding a Student-t predictive likelihood.
    Tracks the run-length posterior P(r_t | x_{1:t}), expected run length E[r_t], and short-run
    change-point probability P(r_t <= 4). Flags `recent_changepoint` if P(r_t <= 4) > 0.35 within
    the last 12 weeks accompanied by a mean drop or volatility spike.
    """
    w_ret, w_dates = _to_weekly_returns(daily_ret)
    n = len(w_ret)
    if n < 12:
        return sanitize_json(
            {
                "recent_changepoint": False,
                "latest_cp_prob": 0.0,
                "latest_expected_run_weeks": float(n),
                "dates": w_dates,
                "cp_prob_series": [0.0] * n,
                "expected_run_series": [float(i) for i in range(n)],
            }
        )

    h = min(max(float(hazard_rate), 1e-5), 0.5)
    one_minus_h = 1.0 - h
    cap = max(20, int(max_run))

    # Strictly causal empirical prior scale from initial 26-week warm-up (fixed for any T >= 26)
    alpha0 = 2.0
    kappa0 = 1.0
    mu0 = 0.0
    if n >= 26:
        s0_sq = float(np.var(w_ret[:26], ddof=1))
        if not np.isfinite(s0_sq) or s0_sq < 1e-6:
            s0_sq = 1e-4
        s0_sq = min(max(s0_sq, 1e-6), 0.05)
    else:
        s0_sq = 4e-4
    # For NIG prior, E[sigma^2] = beta0 / (alpha0 - 1) = beta0 when alpha0 = 2.0
    beta0 = s0_sq * (alpha0 - 1.0)

    # Precompute all run-length-only NIG / Student-t constants for r = 0..cap
    size = cap + 1
    r_grid = np.arange(size, dtype=float)
    kappa_grid = kappa0 + r_grid
    alpha_grid = alpha0 + 0.5 * r_grid
    df_grid = 2.0 * alpha_grid
    half_dfp1_grid = 0.5 * (df_grid + 1.0)
    scale_mult_grid = (kappa_grid + 1.0) / (alpha_grid * kappa_grid)
    k_over_k1 = kappa_grid / (kappa_grid + 1.0)
    inv_k1 = 1.0 / (kappa_grid + 1.0)
    k_over_2k1 = kappa_grid / (2.0 * (kappa_grid + 1.0))
    log_c_grid = (
        gammaln(half_dfp1_grid)
        - gammaln(alpha_grid)
        - 0.5 * np.log(math.pi * df_grid)
    )

    # Preallocated double buffers (only R, mu, beta vary with x_t)
    R = np.empty(size, dtype=float)
    new_R = np.empty(size, dtype=float)
    mu = np.empty(size, dtype=float)
    mu_next = np.empty(size, dtype=float)
    beta = np.empty(size, dtype=float)
    beta_next = np.empty(size, dtype=float)

    R[0] = 1.0
    mu[0] = mu0
    beta[0] = beta0
    L = 1

    cp_prob_arr = np.zeros(n, dtype=float)
    exp_run_arr = np.zeros(n, dtype=float)

    for t in range(n):
        x = float(w_ret[t])

        # Student-t predictive log-likelihood for active run lengths r = 0..L-1
        scale_sq = np.maximum(beta[:L] * scale_mult_grid[:L], 1e-12)
        diff = x - mu[:L]
        diff_sq = diff * diff
        log_pred = (
            log_c_grid[:L]
            - 0.5 * np.log(scale_sq)
            - half_dfp1_grid[:L] * np.log1p(diff_sq / (df_grid[:L] * scale_sq))
        )

        # Shift log-likelihood by max before exp for exact numerical stability
        pred = np.exp(log_pred - float(np.max(log_pred)))
        joint = R[:L] * pred
        total_joint = float(np.sum(joint))
        if total_joint <= 1e-300 or not math.isfinite(total_joint):
            joint = R[:L].copy()
            total_joint = float(np.sum(joint))

        if L < size:
            new_L = L + 1
            new_R[0] = h * total_joint
            new_R[1:new_L] = one_minus_h * joint
        else:
            new_L = size
            new_R[0] = h * total_joint
            new_R[1:cap] = one_minus_h * joint[: cap - 1]
            # Fold truncated tail mass into the cap bin to preserve total probability
            new_R[cap] = one_minus_h * (float(joint[cap - 1]) + float(joint[cap]))

        # Normalize run-length posterior
        probs = new_R[:new_L]
        probs /= float(np.sum(probs))

        # Record E[r_t] and P(r_t <= 4 and r_t < t) (excludes trivial startup run r_t == t)
        exp_run_arr[t] = float(np.dot(r_grid[:new_L], probs))
        upper_cp_idx = 5 if t >= 5 else t
        cp_prob_arr[t] = float(np.sum(probs[:upper_cp_idx])) if upper_cp_idx > 0 else 0.0

        # Update NIG conjugate sufficient statistics (mu and beta) in double buffers
        shift_len = new_L - 1
        mu_next[0] = mu0
        mu_next[1:new_L] = k_over_k1[:shift_len] * mu[:shift_len] + inv_k1[:shift_len] * x
        beta_next[0] = beta0
        beta_next[1:new_L] = beta[:shift_len] + k_over_2k1[:shift_len] * diff_sq[:shift_len]

        R, new_R = new_R, R
        mu, mu_next = mu_next, mu
        beta, beta_next = beta_next, beta
        L = new_L

    # Recent change-point check over last 12 weeks: P(r_t <= 4) > 0.35 + mean drop or vol spike
    recent_win = min(12, n)
    max_recent_cp = float(np.max(cp_prob_arr[-recent_win:]))
    mean_drop = False
    vol_spike = False
    if n >= 24:
        recent_slice = w_ret[-recent_win:]
        base_start = max(0, n - recent_win - 52)
        base_slice = w_ret[base_start : n - recent_win]
        if len(base_slice) >= 8:
            base_mean = float(np.mean(base_slice))
            base_vol = float(np.std(base_slice, ddof=1))
            rec_mean = float(np.mean(recent_slice))
            rec_vol = float(np.std(recent_slice, ddof=1))
            if base_vol > 1e-8:
                mean_drop = bool(
                    rec_mean < base_mean - 0.5 * base_vol / math.sqrt(recent_win)
                    or (rec_mean < 0.0 and rec_mean < base_mean)
                )
                vol_spike = bool(rec_vol > 1.35 * base_vol)
            else:
                mean_drop = bool(rec_mean < base_mean)
                vol_spike = bool(rec_vol > 1e-4)

    recent_changepoint = bool(max_recent_cp > 0.35 and (mean_drop or vol_spike))
    latest_cp_prob = float(cp_prob_arr[-1])
    latest_expected_run = float(exp_run_arr[-1])

    max_cp_idx = int(np.argmax(cp_prob_arr))
    recent_peak_idx = (n - recent_win) + int(np.argmax(cp_prob_arr[-recent_win:]))
    idx = _downsample_indices(
        n,
        max_points=MAX_SERIES_POINTS,
        keep_indices=[max_cp_idx, recent_peak_idx],
    )

    return sanitize_json(
        {
            "recent_changepoint": recent_changepoint,
            "latest_cp_prob": round(latest_cp_prob, 4),
            "max_recent_cp_prob": round(max_recent_cp, 4),
            "latest_expected_run_weeks": round(latest_expected_run, 2),
            "mean_drop_detected": mean_drop,
            "vol_spike_detected": vol_spike,
            "dates": [w_dates[int(i)] for i in idx],
            "cp_prob_series": [round(float(cp_prob_arr[int(i)]), 4) for i in idx],
            "expected_run_series": [round(float(exp_run_arr[int(i)]), 2) for i in idx],
        }
    )


def compute_cost_drag_audit(
    gross_ret: pd.Series,
    traded_notional: pd.Series,
    cost_bps_levels: tuple = (0.0, 10.0, 20.0, 30.0),
) -> dict[str, Any]:
    """Implementation Shortfall / Shadow-Paper vs Retail Cost sensitivity audit (Perold 1988).

    Evaluates net CAGR and Sharpe across multiple transaction cost tiers (0, 10, 20, 30 bps),
    annualized cost drag at 10 bps, and breakeven cost (bps where net Sharpe hits 0).
    """
    gross = gross_ret.dropna().astype(float)
    n = len(gross)
    if n < 20:
        empty_levels = [
            {
                "cost_bps": float(bps),
                "label": f"{float(bps):g} bps",
                "cagr_pct": 0.0,
                "sharpe": 0.0,
                "ann_cost_drag_pct": 0.0,
            }
            for bps in cost_bps_levels
        ]
        return sanitize_json(
            {
                "levels": empty_levels,
                "annual_turnover_pct": 0.0,
                "annual_cost_drag_pct": 0.0,
                "breakeven_cost_bps": 0.0,
                "cost_vulnerable": False,
            }
        )

    traded = traded_notional.reindex(gross.index).fillna(0.0).astype(float).abs()
    years = max(n / TRADING_DAYS, 1e-6)
    mean_traded = float(traded.mean())
    mean_gross = float(gross.mean())
    annual_turnover_pct = mean_traded * TRADING_DAYS * 100.0
    annual_cost_drag_10bps = mean_traded * TRADING_DAYS * (10.0 / 10000.0) * 100.0

    if mean_gross <= 0.0:
        breakeven_cost_bps = 0.0
    elif mean_traded <= 1e-12:
        breakeven_cost_bps = 500.0
    else:
        breakeven_cost_bps = min(500.0, max(0.0, (mean_gross / mean_traded) * 10000.0))

    label_map = {
        0.0: "Shadow Paper (0 bps)",
        10.0: "IBKR / Large ETF (10 bps)",
        20.0: "Mid-Cap / ETF (20 bps)",
        30.0: "Small-Cap / Crypto (30 bps)",
    }

    levels: list[dict[str, Any]] = []
    for bps in cost_bps_levels:
        bps_f = float(bps)
        net = gross - traded * (bps_f / 10000.0)
        eq_end = float(np.prod(1.0 + net.values))
        if eq_end > 0.0:
            cagr_pct = (eq_end ** (1.0 / years) - 1.0) * 100.0
        else:
            cagr_pct = -100.0
        sd = float(net.std(ddof=1))
        sharpe = (float(net.mean()) / sd * math.sqrt(TRADING_DAYS)) if sd > 1e-12 else 0.0
        drag_pct = mean_traded * TRADING_DAYS * (bps_f / 10000.0) * 100.0
        levels.append(
            {
                "cost_bps": bps_f,
                "label": label_map.get(bps_f, f"{bps_f:g} bps"),
                "cagr_pct": round(cagr_pct, 2),
                "sharpe": round(sharpe, 2),
                "ann_cost_drag_pct": round(drag_pct, 2),
            }
        )

    cost_vulnerable = bool(breakeven_cost_bps < 20.0 or annual_cost_drag_10bps > 1.5)

    return sanitize_json(
        {
            "levels": levels,
            "annual_turnover_pct": round(annual_turnover_pct, 1),
            "annual_cost_drag_pct": round(annual_cost_drag_10bps, 2),
            "breakeven_cost_bps": round(breakeven_cost_bps, 1),
            "cost_vulnerable": cost_vulnerable,
        }
    )


def _compute_rolling_sharpe(
    daily_ret: pd.Series,
    rf_ret: Optional[pd.Series] = None,
    oos_start: str = "2020-01-01",
    window: int = 252,
) -> dict[str, Any]:
    """Compute strictly causal 252-day rolling annualized Sharpe ratio."""
    ret, excess = _align_excess_returns(daily_ret, rf_ret)
    n = len(ret)
    if n < 60:
        return {
            "dates": [],
            "rolling_sharpe": [],
            "latest": 0.0,
            "oos_mean": 0.0,
        }

    min_p = min(126, max(30, n // 3))
    roll_mean = excess.rolling(window=window, min_periods=min_p).mean()
    roll_std = ret.rolling(window=window, min_periods=min_p).std(ddof=1)
    rs = (roll_mean / roll_std.replace(0.0, np.nan)) * math.sqrt(TRADING_DAYS)
    rs = rs.replace([np.inf, -np.inf], np.nan).dropna()

    if rs.empty:
        return {
            "dates": [],
            "rolling_sharpe": [],
            "latest": 0.0,
            "oos_mean": 0.0,
        }

    latest = float(rs.iloc[-1])
    if isinstance(rs.index, pd.DatetimeIndex):
        oos_rs = rs.loc[rs.index >= pd.Timestamp(oos_start)]
        oos_mean = float(oos_rs.mean()) if not oos_rs.empty else float(rs.mean())
    else:
        oos_mean = float(rs.mean())

    vals = rs.values
    m = len(vals)
    idx = _downsample_indices(
        m,
        max_points=MAX_SERIES_POINTS,
        keep_indices=[int(np.argmin(vals)), int(np.argmax(vals))],
    )
    return {
        "dates": _format_dates(rs.index, idx),
        "rolling_sharpe": [round(float(v), 3) for v in vals[idx]],
        "latest": round(latest, 3),
        "oos_mean": round(oos_mean, 3),
    }


def _build_drawdown_ladder(dd_ratio: float) -> list[dict[str, Any]]:
    """Build the Retail Quant Handbook Gradual Drawdown Ladder schedule."""
    steps = [
        {
            "dd_mult": 0.75,
            "size_pct": 100,
            "action_th": "ปกติ (<= 0.75× IS MDD) — เดินพอร์ตเต็มขนาด 100% และติดตาม CUSUM/BOCPD ตามรอบ",
        },
        {
            "dd_mult": 1.0,
            "size_pct": 75,
            "action_th": "เฝ้าระวังระดับ 1 (1.0× IS MDD) — ลดขนาดพอร์ตเหลือ 75% และเริ่มตรวจ Execution/Cost Drag",
        },
        {
            "dd_mult": 1.25,
            "size_pct": 50,
            "action_th": "เตือนภัยระดับ 2 (1.25× IS MDD / YELLOW) — หั่นขนาดพอร์ตครึ่งหนึ่งเหลือ 50% และตรวจ Regime Shift",
        },
        {
            "dd_mult": 1.5,
            "size_pct": 25,
            "action_th": "วิกฤตระดับ 3 (1.5× IS MDD) — ลดขนาดพอร์ตเหลือ 25% เตรียมย้ายเข้า Shadow Quarantine",
        },
        {
            "dd_mult": 2.0,
            "size_pct": 0,
            "action_th": "ตัดวงจรฉุกเฉิน (2.0× IS MDD / RED Kill-Switch) — หยุดเทรดเงินจริง 0% และกักกันใน Shadow Mode",
        },
    ]

    # Mark the currently active ladder rung
    active_idx = 0
    if dd_ratio >= 2.0:
        active_idx = 4
    elif dd_ratio >= 1.5:
        active_idx = 3
    elif dd_ratio >= 1.25:
        active_idx = 2
    elif dd_ratio >= 1.0:
        active_idx = 1

    for i, step in enumerate(steps):
        step["active"] = bool(i == active_idx)
    return steps


def evaluate_alpha_decay(
    daily_ret: pd.Series,
    rf_ret: pd.Series | None = None,
    gross_ret: pd.Series | None = None,
    traded_notional: pd.Series | None = None,
    is_mdd_pct: float = -15.0,
    bootstrap_dd95_pct: float | None = None,
    oos_start: str = "2020-01-01",
) -> dict[str, Any]:
    """Synthesize 4-Pillar Alpha Decay diagnostics and assign Traffic-Light Governance Tier."""
    ret = daily_ret.dropna().astype(float)
    cusum = compute_page_cusum(ret, rf_ret=rf_ret)
    sprt = compute_wald_sprt(ret, rf_ret=rf_ret, oos_start=oos_start)
    bocpd = compute_bocpd(ret)

    g_ret = gross_ret if gross_ret is not None else ret
    t_notional = (
        traded_notional
        if traded_notional is not None
        else pd.Series(0.0, index=g_ret.index, dtype=float)
    )
    cost_drag = compute_cost_drag_audit(g_ret, t_notional)
    rolling_sharpe = _compute_rolling_sharpe(ret, rf_ret=rf_ret, oos_start=oos_start)

    # Current drawdown vs IS Backtest MDD ratio
    if len(ret) >= 2:
        _, dd_series = compute_equity_and_drawdown(ret)
        current_dd_pct = float(dd_series.iloc[-1])
        recent_max_dd_pct = float(dd_series.iloc[-min(63, len(dd_series)) :].min())
    else:
        current_dd_pct = 0.0
        recent_max_dd_pct = 0.0

    ref_mdd_abs = max(abs(float(is_mdd_pct)), 5.0)
    dd_ratio = abs(current_dd_pct) / ref_mdd_abs
    breach_dd95 = bool(
        bootstrap_dd95_pct is not None and current_dd_pct < float(bootstrap_dd95_pct)
    )

    latest_rs = float(rolling_sharpe.get("latest", 0.0) or 0.0)
    oos_rs_mean = float(rolling_sharpe.get("oos_mean", 0.0) or 0.0)

    # Evaluate Kill (RED) and Warning (YELLOW) triggers using multi-pillar corroboration
    red_triggers: list[str] = []
    yellow_triggers: list[str] = []

    cusum_kill_corroborated = bool(
        cusum["breach_kill"]
        and latest_rs < 0.0
        and sprt["status"] != "EDGE_CONFIRMED"
        and (
            dd_ratio >= 1.0
            or sprt["current_llr"] > 0.0
            or cusum["current_cusum"] >= 2.0 * cusum["threshold_kill"]
        )
    )

    if cusum_kill_corroborated:
        red_triggers.append(
            f"Page's CUSUM ทะลุเกณฑ์ตัดวงจร ({cusum['current_cusum']:.2f} >= {cusum['threshold_kill']:.1f}) ร่วมกับ Rolling Sharpe ติดลบ ({latest_rs:.2f}) — ยืนยันการเสื่อมของ Alpha"
        )
    elif cusum["breach_kill"]:
        yellow_triggers.append(
            f"Page's CUSUM สูงเกินเกณฑ์ ({cusum['current_cusum']:.2f} >= {cusum['threshold_kill']:.1f}) แต่เสาหลักอื่นยังไม่ยืนยันการพังถาวร — ลดขนาดพอร์ต 50% เพื่อเฝ้าระวัง"
        )
    elif cusum["breach_warn"]:
        yellow_triggers.append(
            f"Page's CUSUM เข้าเขตเตือนภัย ({cusum['current_cusum']:.2f} >= {cusum['threshold_warn']:.1f}) — เริ่มเห็นสัญญาณ Alpha อ่อนแรง"
        )

    if sprt["status"] == "DECAY_CONFIRMED":
        red_triggers.append(
            f"Wald's SPRT ยืนยันการเสื่อมของ Edge ทางสถิติ (LLR {sprt['current_llr']:.2f} >= B={sprt['upper_bound_B']:.2f})"
        )
    elif sprt["current_llr"] >= 0.65 * sprt["upper_bound_B"]:
        yellow_triggers.append(
            f"Wald's SPRT ขยับใกล้ขอบเขต Decay (LLR {sprt['current_llr']:.2f} / B={sprt['upper_bound_B']:.2f})"
        )

    if dd_ratio >= 2.0:
        red_triggers.append(
            f"Drawdown ปัจจุบัน ({current_dd_pct:.1f}%) ลึกเกิน 2.0× ของ IS MDD ({is_mdd_pct:.1f}%, อัตราส่วน {dd_ratio:.2f}×)"
        )
    elif dd_ratio >= 1.25:
        yellow_triggers.append(
            f"Drawdown ปัจจุบัน ({current_dd_pct:.1f}%) เกิน 1.25× ของ IS MDD ({is_mdd_pct:.1f}%, อัตราส่วน {dd_ratio:.2f}×)"
        )

    if breach_dd95:
        if latest_rs < 0.0:
            red_triggers.append(
                f"Drawdown ปัจจุบัน ({current_dd_pct:.1f}%) ทะลุหาง Block-Bootstrap DD95 ({bootstrap_dd95_pct:.1f}%) พร้อม Rolling Sharpe ติดลบ ({latest_rs:.2f})"
            )
        else:
            yellow_triggers.append(
                f"Drawdown ปัจจุบัน ({current_dd_pct:.1f}%) ลึกกว่ากรอบ Block-Bootstrap DD95 ({bootstrap_dd95_pct:.1f}%)"
            )

    if bocpd["recent_changepoint"]:
        yellow_triggers.append(
            f"BOCPD ตรวจพบ Regime Change-Point ในช่วง 12 สัปดาห์ล่าสุด (ความน่าจะเป็นสูงสุด {bocpd['max_recent_cp_prob'] * 100:.0f}%)"
        )

    if latest_rs < 0.0:
        yellow_triggers.append(
            f"Rolling 252-Day Sharpe ติดลบ ({latest_rs:.2f}) บ่งชี้ผลตอบแทนส่วนเกิน 1 ปีหลังอ่อนแอกว่าพันธบัตรระยะสั้น"
        )

    if red_triggers:
        tier = "RED"
        recommended_size_pct = 0
    elif yellow_triggers:
        tier = "YELLOW"
        recommended_size_pct = 50
    else:
        tier = "GREEN"
        recommended_size_pct = 100

    triggers_th = red_triggers + yellow_triggers
    ladder_steps = _build_drawdown_ladder(dd_ratio)

    # 3-Way Thai Forensic Audit: Execution Drag vs Regime Shift vs Structural Signal Decay
    drag_10 = float(cost_drag["annual_cost_drag_pct"])
    be_bps = float(cost_drag["breakeven_cost_bps"])
    turnover = float(cost_drag["annual_turnover_pct"])
    if cost_drag["cost_vulnerable"]:
        execution_check_th = (
            f"พบความเสี่ยงด้านต้นทุนซื้อขาย (Cost Drag): Turnover เฉลี่ย {turnover:.0f}%/ปี ทำให้ต้นทุนที่ 10 bps "
            f"กัดกินผลตอบแทน {drag_10:.2f}%/ปี และจุดคุ้มทุน (Breakeven Cost) อยู่ที่ {be_bps:.1f} bps — "
            "ควรตรวจ Slippage หรือลดความถี่การ Rebalance ก่อนสรุปว่าสัญญาณเสื่อม"
        )
    else:
        execution_check_th = (
            f"ต้นทุนซื้อขายอยู่ในเกณฑ์ปลอดภัย: Turnover เฉลี่ย {turnover:.0f}%/ปี เสีย Cost Drag เพียง {drag_10:.2f}%/ปี "
            f"ที่ 10 bps โดยมีจุดคุ้มทุนสูงถึง {be_bps:.1f} bps — ผลตอบแทนไม่ได้ถูกทำลายด้วยค่าธรรมเนียม"
        )

    exp_run = float(bocpd["latest_expected_run_weeks"])
    cp_pct = float(bocpd["latest_cp_prob"]) * 100.0
    if bocpd["recent_changepoint"]:
        shift_cause = []
        if bocpd.get("mean_drop_detected"):
            shift_cause.append("ค่าเฉลี่ยผลตอบแทนลดลง")
        if bocpd.get("vol_spike_detected"):
            shift_cause.append("ความผันผวนพุ่งสูงขึ้น")
        cause_str = "และ".join(shift_cause) if shift_cause else "การกระจายผลตอบแทนเปลี่ยนรูป"
        regime_check_th = (
            f"พบสัญญาณ Regime Shift ล่าสุด: BOCPD ตรวจจับจุดเปลี่ยนโครงสร้างตลาด ({cause_str}) "
            f"อายุ Regime เฉลี่ยล่าสุดเหลือ {exp_run:.1f} สัปดาห์ (P(r<=4) ล่าสุด {cp_pct:.1f}%) — "
            "พฤติกรรมอ่อนแรงอาจเกิดจากภาวะตลาดเปลี่ยนผ่านชั่วคราวมากกว่าตัวโมเดลพังถาวร"
        )
    else:
        regime_check_th = (
            f"ไม่พบ Regime Shift รุนแรงในช่วง 12 สัปดาห์หลัง: อายุ Regime เฉลี่ยอยู่ที่ {exp_run:.1f} สัปดาห์ "
            f"(P(r<=4) = {cp_pct:.1f}%, อัตราส่วน Drawdown {dd_ratio:.2f}× IS MDD) — ตลาดยังอยู่ในกรอบพฤติกรรมเดิม"
        )

    sprt_status = sprt["status"]
    cusum_val = float(cusum["current_cusum"])
    if tier == "RED":
        signal_decay_check_th = (
            f"ตรวจพบ Structural Alpha Decay ชัดเจน: Page's CUSUM = {cusum_val:.2f} และ Wald's SPRT = {sprt['current_llr']:.2f} "
            f"(สถานะ {sprt_status}, Rolling Sharpe ล่าสุด {latest_rs:.2f}) — แนะนำหยุดเทรดเงินจริง (0%) "
            "และนำกลยุทธ์เข้า Shadow Quarantine เพื่อตรวจสมมติฐานทางเศรษฐศาสตร์ใหม่"
        )
    elif cusum["breach_warn"] or latest_rs < 0.0:
        signal_decay_check_th = (
            f"สัญญาณเริ่มอ่อนแรงแต่ยังไม่ยืนยันการเสื่อมถาวร: Page's CUSUM = {cusum_val:.2f}, "
            f"Wald's SPRT = {sprt['current_llr']:.2f} ({sprt_status}), Rolling Sharpe ล่าสุด {latest_rs:.2f} "
            f"(เฉลี่ย OOS {oos_rs_mean:.2f}) — ลดขนาดพอร์ตเหลือ 50% และติดตามใกล้ชิด"
        )
    else:
        signal_decay_check_th = (
            f"Edge เชิงสถิติยังแข็งแรง: Page's CUSUM = {cusum_val:.2f} ต่ำกว่าเกณฑ์เตือน, "
            f"Wald's SPRT = {sprt['current_llr']:.2f} ({sprt_status}), Rolling Sharpe ล่าสุด {latest_rs:.2f} — "
            "ไม่พบหลักฐานของการเสื่อมสภาพเชิงโครงสร้าง (Alpha Decay)"
        )

    # Synthesize overall forensic verdict
    if tier == "RED":
        if cost_drag["cost_vulnerable"] and not cusum["breach_kill"]:
            verdict_label = "EXECUTION_DRAG"
            verdict_th = "วินิจฉัยหลัก: Execution / Cost Drag สูงเกินเกณฑ์ร่วมกับผลการดำเนินงานเสื่อม — ต้องปรับการส่งคำสั่งและกักกันใน Shadow Mode"
        else:
            verdict_label = "STRUCTURAL_DECAY"
            verdict_th = "วินิจฉัยหลัก: Structural Alpha Decay — ยืนยันสัญญาณเสื่อมทางสถิติ แนะนำตัดวงจรเงินจริง (0%) และเฝ้าดูใน Shadow Mode"
    elif tier == "YELLOW":
        if bocpd["recent_changepoint"] and not cusum["breach_warn"]:
            verdict_label = "REGIME_SHIFT"
            verdict_th = "วินิจฉัยหลัก: Regime Shift — ตลาดเพิ่งเปลี่ยนผ่านระบอบความเสี่ยง แนะนำลดขนาดพอร์ตเหลือ 50% เพื่อรอเสถียรภาพ"
        elif cost_drag["cost_vulnerable"]:
            verdict_label = "EXECUTION_DRAG"
            verdict_th = "วินิจฉัยหลัก: Cost Drag & Warning — ต้นทุนซื้อขายและแรงกดดันระยะสั้นเริ่มบั่นทอนผลตอบแทน แนะนำลดขนาดพอร์ตเหลือ 50%"
        else:
            verdict_label = "REGIME_SHIFT"
            verdict_th = "วินิจฉัยหลัก: Early Decay / Regime Stress — พบสัญญาณเตือนระดับ YELLOW แนะนำลดขนาดพอร์ตเหลือ 50% ตาม Drawdown Ladder"
    else:
        verdict_label = "NORMAL_VARIANCE"
        verdict_th = "วินิจฉัยหลัก: Normal Variance — กลยุทธ์ยังทำงานในกรอบสถิติปกติ สามารถเดินพอร์ตเต็มขนาด 100%"

    return sanitize_json(
        {
            "tier": tier,
            "recommended_size_pct": int(recommended_size_pct),
            "current_dd_pct": round(current_dd_pct, 2),
            "recent_max_dd_pct": round(recent_max_dd_pct, 2),
            "is_mdd_pct": round(float(is_mdd_pct), 2),
            "bootstrap_dd95_pct": round(float(bootstrap_dd95_pct), 2) if bootstrap_dd95_pct is not None else None,
            "dd_ratio": round(dd_ratio, 3),
            "breach_dd95": breach_dd95,
            "latest_rolling_sharpe": rolling_sharpe["latest"],
            "cusum": cusum,
            "sprt": sprt,
            "bocpd": bocpd,
            "cost_drag": cost_drag,
            "rolling_sharpe": rolling_sharpe,
            "ladder_steps": ladder_steps,
            "triggers_th": triggers_th,
            "forensic_audit_th": {
                "execution_check_th": execution_check_th,
                "regime_check_th": regime_check_th,
                "signal_decay_check_th": signal_decay_check_th,
                "verdict_label": verdict_label,
                "verdict_th": verdict_th,
            },
        }
    )
