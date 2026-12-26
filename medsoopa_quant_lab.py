"""System 13: MedSoopa Quant Research Lab (Distilled from https://www.tiktok.com/@med.soopa).

Implements the 5 genuinely new, non-overlapping institutional quant models from @med.soopa
(skipping NISQ quantum hype and models already covered in Systems 7-12):
1. Log-HAR-RV Realized Volatility Forecaster (Corsi 2009) + Hawkes Crash-Clustering
   Branching Ratio (alpha/beta) + ZEROLINE_sigma.1 Dispersion Regime Classifier
   + Strictly Causal HAR-RV + Hawkes Adaptive Allocator Proof (2008-2026)
2. Hill Tail Index (alpha) & Empirical 3sigma/4sigma/5sigma/6sigma Fat-Tail Reality Check
3. Student-t Copula Lower Tail Dependence (lambda_L) vs Gaussian (0.0%)
4. 4 Pre-Backtest Statistical Hypothesis Tests (ADF level & returns, Ljung-Box, Jarque-Bera, ARCH-LM)
5. Default Payloads & Monthly Return Series for Pure-Python Bayesian Overfit & 2-and-20 HWM Fee Simulators
"""

from __future__ import annotations

from datetime import datetime, timezone
import json
import math
from typing import Any, Optional

import numpy as np
import pandas as pd
import scipy.stats as ss

import cockpit_pure
from config import DATA_DIR
import data_loader
from metrics import sanitize_json

MEDSOOPA_CACHE_PATH = DATA_DIR / "medsoopa_lab_cache.json"

CORE_ASSETS: tuple[str, ...] = ("SPY", "QQQ", "GLD", "TLT", "BTCUSD", "XAUUSD", "USOIL", "EURUSD")
COPULA_PAIRS: tuple[tuple[str, str], ...] = (
    ("SPY", "QQQ"),
    ("SPY", "BTCUSD"),
    ("SPY", "GLD"),
    ("SPY", "TLT"),
    ("XAUUSD", "BTCUSD"),
    ("QQQ", "BTCUSD"),
)


def _load_full_prices(prices: Optional[pd.DataFrame] = None) -> pd.DataFrame:
    df = prices.copy() if prices is not None else data_loader.get_prices().copy()
    if any(c not in df.columns for c in ("XAUUSD", "USOIL", "EURUSD")):
        try:
            ex = data_loader.get_exness_cfd_prices()
            for c in ("XAUUSD", "USOIL", "EURUSD"):
                if c in ex.columns and c not in df.columns:
                    df[c] = ex[c]
        except Exception:
            pass
    return df


def _adf_simple(x: np.ndarray) -> tuple[float, float]:
    """Augmented Dickey-Fuller (lag=1 with constant): dy_t = c + g*y_{t-1} + b1*dy_{t-1}."""
    y = np.asarray(x, dtype=float)
    dy = np.diff(y)
    if len(dy) < 40:
        return 0.0, 1.0
    Y = dy[1:]
    X = np.column_stack([np.ones(len(Y)), y[1:-1], dy[:-1]])
    b, *_ = np.linalg.lstsq(X, Y, rcond=None)
    resid = Y - X @ b
    s2 = float(np.sum(resid * resid)) / max(len(Y) - 3, 1)
    cov = s2 * np.linalg.pinv(X.T @ X)
    t_stat = float(b[1] / max(math.sqrt(max(float(cov[1, 1]), 1e-18)), 1e-12))
    # MacKinnon asymptotic critical values (with constant): 1%=-3.43, 5%=-2.86, 10%=-2.57
    if t_stat < -4.0:
        p_approx = 0.001
    elif t_stat < -3.43:
        p_approx = 0.01
    elif t_stat < -2.86:
        p_approx = 0.05
    elif t_stat < -2.57:
        p_approx = 0.10
    else:
        p_approx = 0.50
    return round(t_stat, 2), p_approx


def _ljung_box(x: np.ndarray, lags: int = 10) -> tuple[float, float]:
    y = np.asarray(x, dtype=float)
    y = y - float(np.mean(y))
    n = len(y)
    denom = float(np.sum(y * y))
    if denom <= 1e-18 or n <= lags + 2:
        return 0.0, 1.0
    q = 0.0
    for k in range(1, lags + 1):
        rk = float(np.sum(y[k:] * y[:-k])) / denom
        q += (rk * rk) / (n - k)
    q *= n * (n + 2)
    p = float(1.0 - ss.chi2.cdf(q, df=lags))
    return round(q, 2), p


def _arch_lm(x: np.ndarray, lags: int = 5) -> tuple[float, float]:
    arr = np.asarray(x, dtype=float)
    e2 = (arr - float(np.mean(arr))) ** 2
    n = len(e2) - lags
    if n < 30:
        return 0.0, 1.0
    Y = e2[lags:]
    X = np.column_stack([np.ones(n)] + [e2[lags - k : -k] for k in range(1, lags + 1)])
    b, *_ = np.linalg.lstsq(X, Y, rcond=None)
    pred = X @ b
    tot = max(float(np.sum((Y - float(np.mean(Y))) ** 2)), 1e-18)
    r2 = 1.0 - float(np.sum((Y - pred) ** 2)) / tot
    stat = max(0.0, n * r2)
    p = float(1.0 - ss.chi2.cdf(stat, df=lags))
    return round(stat, 2), p


def _fit_hawkes_crash(z_vals: np.ndarray) -> dict[str, Any]:
    """Exact O(N_ev) recursive Hawkes MLE on crash shocks (z < -2.0)."""
    ev_idx = np.where(z_vals < -2.0)[0].astype(float)
    t_tot = float(len(z_vals))
    if len(ev_idx) < 5 or t_tot < 60:
        return {
            "n_shocks": int(len(ev_idx)),
            "branching_ratio": 0.0,
            "half_life_days": 0.0,
            "live_excitation_x": 1.0,
            "contagion_status": "CALM",
            "series_excitation": np.ones(len(z_vals), dtype=float),
        }

    best_ll = -1e18
    best = (0.01, 0.01, 0.18, 0.25, 0.01)
    for b_val in (0.05, 0.10, 0.18, 0.30, 0.50, 0.80):
        A = np.zeros(len(ev_idx), dtype=float)
        for i in range(1, len(ev_idx)):
            A[i] = math.exp(-b_val * (ev_idx[i] - ev_idx[i - 1])) * (1.0 + A[i - 1])
        tail_int = float(np.sum(1.0 - np.exp(-b_val * (t_tot - ev_idx))))
        for br in (0.10, 0.25, 0.40, 0.55, 0.65, 0.75, 0.85, 0.92):
            a_val = br * b_val
            mu = max(1e-5, (len(ev_idx) - br * tail_int) / t_tot)
            lam = mu + a_val * A
            if np.any(lam <= 0.0):
                continue
            ll = float(np.sum(np.log(lam)) - mu * t_tot - br * tail_int)
            if ll > best_ll:
                best_ll = ll
                lam_now = float(mu + a_val * (math.exp(-b_val * (t_tot - ev_idx[-1])) * (1.0 + A[-1])))
                best = (mu, a_val, b_val, br, lam_now)

    mu, a_val, b_val, br, lam_now = best
    exc_x = lam_now / max(mu, 1e-8)
    status = "CONTAGION_ALERT" if exc_x >= 3.0 else ("ELEVATED" if exc_x >= 1.5 else "CALM")

    # Daily excitation ratio λ(t)/μ for charting
    exc_series = np.ones(len(z_vals), dtype=float)
    shock_mask = (z_vals < -2.0).astype(float)
    state = 0.0
    decay = math.exp(-b_val)
    for i in range(len(z_vals)):
        if i > 0:
            state = decay * state + shock_mask[i - 1]
        exc_series[i] = (mu + a_val * state) / max(mu, 1e-8)

    return {
        "n_shocks": int(len(ev_idx)),
        "branching_ratio": round(float(br), 2),
        "half_life_days": round(math.log(2.0) / max(b_val, 1e-6), 1),
        "live_excitation_x": round(float(exc_x), 2),
        "contagion_status": status,
        "series_excitation": exc_series,
    }


def _compute_perf_stats(rets: pd.Series, shy_rets: pd.Series) -> dict[str, Any]:
    s = rets.dropna()
    if len(s) < 20:
        return {"cagr_pct": 0.0, "vol_pct": 0.0, "sharpe": 0.0, "max_dd_pct": 0.0, "calmar": 0.0}
    nav = (1.0 + s).cumprod()
    yrs = len(s) / 252.0
    cagr = (float(nav.iloc[-1]) ** (1.0 / max(yrs, 0.25)) - 1.0) * 100.0
    vol = float(s.std(ddof=1)) * math.sqrt(252.0) * 100.0
    rf = float(shy_rets.reindex(s.index).fillna(0.0).mean())
    sr = ((float(s.mean()) - rf) / max(float(s.std(ddof=1)), 1e-9)) * math.sqrt(252.0)
    mdd = float(((nav / nav.cummax()) - 1.0).min()) * 100.0
    calmar = cagr / max(abs(mdd), 0.1)
    return {
        "cagr_pct": round(cagr, 2),
        "vol_pct": round(vol, 2),
        "sharpe": round(sr, 2),
        "max_dd_pct": round(mdd, 2),
        "calmar": round(calmar, 2),
    }


def _year_ret_pct(rets: pd.Series, year: int) -> Optional[float]:
    sub = rets[rets.index.year == year].dropna()
    if len(sub) < 20:
        return None
    return round(float((1.0 + sub).prod() - 1.0) * 100.0, 2)


def _fmt_pval(p: float) -> str:
    if p < 1e-4:
        return "<0.0001"
    return f"{p:.4f}"


def build_medsoopa_lab_snapshot(prices: Optional[pd.DataFrame] = None) -> dict[str, Any]:
    """Build complete System 13 MedSoopa Quant Research Lab snapshot."""
    df = _load_full_prices(prices)
    present_assets = [c for c in CORE_ASSETS if c in df.columns]

    har_hawkes: list[dict[str, Any]] = []
    hill_tails: list[dict[str, Any]] = []
    stat_tests: list[dict[str, Any]] = []
    spy_har_chart: dict[str, Any] = {}
    spy_sigma_chart: dict[str, Any] = {}

    for sym in present_assets:
        r = pd.to_numeric(df[sym], errors="coerce").dropna().pct_change().dropna()
        px = pd.to_numeric(df[sym], errors="coerce").dropna().loc[r.index]
        if len(r) < 250:
            continue
        r_vals = r.to_numpy(dtype=float)
        n_obs = len(r_vals)
        yrs = max(n_obs / 252.0, 1.0)

        # 1a. Log-HAR-RV (Corsi 2009)
        rv1 = (r.abs() * math.sqrt(math.pi / 2.0) * math.sqrt(252.0) * 100.0).clip(lower=1.0)
        rv5 = (r.rolling(5).std(ddof=1) * math.sqrt(252.0) * 100.0).clip(lower=1.0)
        rv22 = (r.rolling(22).std(ddof=1) * math.sqrt(252.0) * 100.0).clip(lower=1.0)
        hdf = pd.DataFrame({
            "y": np.log(rv5.shift(-5)),
            "d": np.log(rv1),
            "w": np.log(rv5),
            "m": np.log(rv22),
        }).dropna()
        split = int(len(hdf) * 0.65)
        tr, te = hdf.iloc[:split], hdf.iloc[split:]
        Xtr = np.column_stack([np.ones(len(tr)), tr[["d", "w", "m"]].to_numpy(dtype=float)])
        beta, *_ = np.linalg.lstsq(Xtr, tr["y"].to_numpy(dtype=float), rcond=None)
        Xte = np.column_stack([np.ones(len(te)), te[["d", "w", "m"]].to_numpy(dtype=float)])
        pred_te = Xte @ beta
        y_te = te["y"].to_numpy(dtype=float)
        ss_tot = max(float(np.sum((y_te - float(np.mean(y_te))) ** 2)), 1e-12)
        r2_har = 1.0 - float(np.sum((y_te - pred_te) ** 2)) / ss_tot
        r2_rw = 1.0 - float(np.sum((y_te - te["w"].to_numpy(dtype=float)) ** 2)) / ss_tot

        # Live 5d-ahead forecast
        last_x = np.array([1.0, math.log(float(rv1.iloc[-1])), math.log(float(rv5.iloc[-1])), math.log(float(rv22.iloc[-1]))])
        har_fc = float(np.clip(math.exp(float(last_x @ beta)), 1.0, 250.0))
        rv1_now = float(rv1.iloc[-1])
        rv5_now = float(rv5.iloc[-1])
        rv22_now = float(rv22.iloc[-1])
        if rv1_now > rv5_now > rv22_now:
            cascade = "BREAKOUT"
        elif rv1_now < rv5_now < rv22_now:
            cascade = "COOLING"
        else:
            cascade = "STABLE"

        # 1b. Hawkes crash clustering
        std_all = max(float(np.std(r_vals, ddof=1)), 1e-9)
        z_vals = (r_vals - float(np.mean(r_vals))) / std_all
        hk = _fit_hawkes_crash(z_vals)

        # 1c. ZEROLINE_sigma.1 normalized Fano dispersion (last 250 days, 5d blocks)
        u_arr = (r_vals[-250:] > 0.0).astype(float)
        p_hat = max(0.05, min(0.95, float(np.mean(u_arr))))
        blks = [float(np.sum(u_arr[i : i + 5])) for i in range(0, len(u_arr) - 4, 5)]
        fano_d = float(np.var(blks, ddof=1) / max(5.0 * p_hat * (1.0 - p_hat), 1e-6)) if len(blks) > 5 else 1.0
        if fano_d < 0.85:
            z_reg = "MEAN_REVERTING"
        elif fano_d > 1.15:
            z_reg = "TRENDING"
        else:
            z_reg = "DIFFUSIVE"

        har_hawkes.append({
            "symbol": sym,
            "har_oos_r2": round(r2_har, 3),
            "rw_oos_r2": round(r2_rw, 3),
            "har_fc_5d_pct": round(har_fc, 1),
            "rv5_now_pct": round(rv5_now, 1),
            "rv22_now_pct": round(rv22_now, 1),
            "cascade": cascade,
            "n_shocks": hk["n_shocks"],
            "hawkes_br": hk["branching_ratio"],
            "hawkes_hl_days": hk["half_life_days"],
            "hawkes_exc_x": hk["live_excitation_x"],
            "contagion_status": hk["contagion_status"],
            "zeroline_d": round(fano_d, 2),
            "zeroline_regime": z_reg,
        })

        if sym == "SPY":
            # Compact 180-day chart of actual RV5 vs causal HAR prediction & Hawkes excitation
            pred_all_s = pd.Series(
                np.clip(np.exp(np.column_stack([np.ones(len(hdf)), hdf[["d", "w", "m"]].to_numpy(dtype=float)]) @ beta), 1.0, 200.0),
                index=hdf.index,
            )
            exc_s = pd.Series(hk["series_excitation"], index=r.index)
            tail_idx = r.index[-180:]
            spy_har_chart = {
                "dates": [d.strftime("%Y-%m-%d") for d in tail_idx],
                "rv5_actual": [round(float(rv5.loc[d]), 1) for d in tail_idx],
                "har_pred": [round(float(pred_all_s.loc[d]), 1) if d in pred_all_s.index else None for d in tail_idx],
                "hawkes_exc": [round(float(exc_s.loc[d]), 2) for d in tail_idx],
            }

        # 2. Hill Tail Index (alpha) + Empirical 3/4/5/6 sigma counts
        losses = np.sort(-r_vals[r_vals < 0.0])[::-1]
        k = max(20, int(len(losses) * 0.05))
        if len(losses) > k and losses[k] > 1e-8:
            hill_alpha = float(1.0 / np.mean(np.log(losses[:k] / losses[k])))
        else:
            hill_alpha = 4.0
        if hill_alpha < 2.0:
            tail_cls = "EXTREME_INFINITE_VAR"
        elif hill_alpha < 4.0:
            tail_cls = "HEAVY_INFINITE_KURT"
        else:
            tail_cls = "MODERATE_TAIL"

        c3 = int(np.sum(np.abs(z_vals) >= 3.0))
        c4 = int(np.sum(np.abs(z_vals) >= 4.0))
        c5 = int(np.sum(np.abs(z_vals) >= 5.0))
        c6 = int(np.sum(np.abs(z_vals) >= 6.0))
        worst_day_pct = round(float(np.min(r_vals)) * 100.0, 2)
        worst_sigma = round(float(np.min(z_vals)), 1)
        hill_tails.append({
            "symbol": sym,
            "n_days": n_obs,
            "years": round(yrs, 1),
            "hill_alpha": round(hill_alpha, 2),
            "tail_class": tail_cls,
            "cnt_3s": c3,
            "cnt_4s": c4,
            "cnt_5s": c5,
            "cnt_6s": c6,
            "freq_3s_yr": round(yrs / max(c3, 1), 2) if c3 else None,
            "freq_4s_yr": round(yrs / max(c4, 1), 2) if c4 else None,
            "worst_day_pct": worst_day_pct,
            "worst_sigma": worst_sigma,
        })

        if sym == "SPY":
            # Compare Gaussian expected counts over sample yrs vs actual observed counts
            exp3 = round(n_obs * 2.0 * float(1.0 - ss.norm.cdf(3.0)), 2)
            exp4 = round(n_obs * 2.0 * float(1.0 - ss.norm.cdf(4.0)), 3)
            exp5 = round(n_obs * 2.0 * float(1.0 - ss.norm.cdf(5.0)), 5)
            exp6 = round(n_obs * 2.0 * float(1.0 - ss.norm.cdf(6.0)), 7)
            spy_sigma_chart = {
                "labels": ["≥ 3σ", "≥ 4σ", "≥ 5σ", "≥ 6σ"],
                "gaussian_expected": [exp3, exp4, exp5, exp6],
                "observed_actual": [c3, c4, c5, c6],
                "gauss_freq_txt": ["1.4 ปี", "60 ปี", "6,600 ปี", "1.9M ปี"],
                "obs_freq_txt": [
                    f"{yrs / max(c3, 1):.2f} ปี" if c3 else "ไม่เกิด",
                    f"{yrs / max(c4, 1):.2f} ปี" if c4 else "ไม่เกิด",
                    f"{yrs / max(c5, 1):.2f} ปี" if c5 else "ไม่เกิด",
                    f"{yrs / max(c6, 1):.2f} ปี" if c6 else "ไม่เกิด",
                ],
                "years": round(yrs, 1),
            }

        # 4. Pre-Backtest 4 Statistical Hypothesis Tests
        adf_lvl_t, adf_lvl_p = _adf_simple(np.log(np.maximum(px.to_numpy(dtype=float), 1e-8)))
        adf_ret_t, adf_ret_p = _adf_simple(r_vals)
        lb_q, lb_p = _ljung_box(r_vals, lags=10)
        jb_stat, jb_p = ss.jarque_bera(r_vals)
        arch_s, arch_p = _arch_lm(r_vals, lags=5)
        fit_notes = []
        if lb_p < 0.05:
            fit_notes.append("มี Autocorrelation (ใช้ Mom/MR ได้)")
        else:
            fit_notes.append("ใกล้ Random Walk")
        if arch_p < 0.05:
            fit_notes.append("ต้องใช้ Vol-Scaling/HAR")
        if float(jb_p) < 0.01:
            fit_notes.append("Fat-Tail (ห้ามใช้ Gaussian VaR)")
        stat_tests.append({
            "symbol": sym,
            "adf_lvl_t": adf_lvl_t,
            "adf_lvl_nonstat": adf_lvl_p >= 0.05,
            "adf_ret_t": adf_ret_t,
            "adf_ret_stat": adf_ret_p < 0.05,
            "lb_q": lb_q,
            "lb_p_txt": _fmt_pval(lb_p),
            "lb_sig": lb_p < 0.05,
            "jb_stat": round(float(jb_stat), 0),
            "jb_p_txt": _fmt_pval(float(jb_p)),
            "jb_nonnormal": float(jb_p) < 0.05,
            "arch_lm": arch_s,
            "arch_p_txt": _fmt_pval(arch_p),
            "arch_cluster": arch_p < 0.05,
            "verdict_th": " • ".join(fit_notes),
        })

    # 3. Student-t Copula Lower Tail Dependence (lambda_L)
    t_copula: list[dict[str, Any]] = []
    for a, b in COPULA_PAIRS:
        if a not in df.columns or b not in df.columns:
            continue
        sub = df[[a, b]].apply(pd.to_numeric, errors="coerce").dropna().pct_change().dropna()
        if len(sub) < 200:
            continue
        ra = sub[a].to_numpy(dtype=float)
        rb = sub[b].to_numpy(dtype=float)
        rho_s = float(ss.spearmanr(ra, rb).statistic)
        rho = max(-0.99, min(0.99, 2.0 * math.sin(math.pi * rho_s / 6.0)))
        n = len(ra)
        u = ss.rankdata(ra) / (n + 1.0)
        v = ss.rankdata(rb) / (n + 1.0)
        best_nu = 10.0
        best_ll = -1e18
        for nu in (2.5, 3.0, 4.0, 5.0, 6.0, 8.0, 12.0, 20.0, 40.0):
            x = ss.t.ppf(u, df=nu)
            y = ss.t.ppf(v, df=nu)
            q = (x * x - 2.0 * rho * x * y + y * y) / (1.0 - rho * rho)
            c_const = (
                math.lgamma((nu + 2.0) / 2.0)
                + math.lgamma(nu / 2.0)
                - 2.0 * math.lgamma((nu + 1.0) / 2.0)
                - 0.5 * math.log(1.0 - rho * rho)
            )
            ll = float(
                np.sum(
                    c_const
                    - ((nu + 2.0) / 2.0) * np.log1p(q / nu)
                    + ((nu + 1.0) / 2.0) * (np.log1p(x * x / nu) + np.log1p(y * y / nu))
                )
            )
            if ll > best_ll:
                best_ll = ll
                best_nu = nu
        arg = -math.sqrt((best_nu + 1.0) * (1.0 - rho) / (1.0 + rho))
        lam_l = float(2.0 * ss.t.cdf(arg, df=best_nu + 1.0)) * 100.0
        emp5 = float(np.mean((u <= 0.05) & (v <= 0.05)) / 0.05) * 100.0
        if lam_l >= 35.0 or emp5 >= 35.0:
            vd = "ล้มพร้อมกันหนัก (ไม่ช่วยกระจาย)"
        elif lam_l >= 12.0 or emp5 >= 15.0:
            vd = "พัวพันหางซ้ายปานกลาง"
        else:
            vd = "กระจายความเสี่ยงวิกฤตได้ดี"
        t_copula.append({
            "pair": f"{a} / {b}",
            "n_days": n,
            "rho": round(rho, 2),
            "df_nu": round(best_nu, 1),
            "t_lam_l_pct": round(lam_l, 1),
            "gauss_lam_l_pct": 0.0,
            "emp_tail5_pct": round(emp5, 1),
            "verdict_th": vd,
        })

    # Causal Strategy Proof: HAR-RV + Hawkes Adaptive Allocator vs Naive VT12% vs SPY B&H
    causal_proof: dict[str, Any] = {}
    fee_drag_series: dict[str, Any] = {}
    need_cols = ["SPY", "QQQ", "GLD", "TLT", "SHY"]
    if all(c in df.columns for c in need_cols):
        sub_p = df[need_cols].apply(pd.to_numeric, errors="coerce").dropna()
        rets_p = sub_p.pct_change().dropna()
        spy_r = rets_p["SPY"]
        shy_r = rets_p["SHY"]

        rv1_s = (spy_r.abs() * math.sqrt(math.pi / 2.0) * math.sqrt(252.0)).clip(lower=0.02)
        rv5_s = spy_r.rolling(5).std(ddof=1).bfill().clip(lower=0.02) * math.sqrt(252.0)
        rv22_s = spy_r.rolling(22).std(ddof=1).bfill().clip(lower=0.02) * math.sqrt(252.0)
        har_vol = (0.15 * rv1_s + 0.35 * rv5_s + 0.50 * rv22_s).shift(1).bfill()

        roll_sd = spy_r.rolling(63).std(ddof=1).shift(1).bfill().clip(lower=0.003)
        is_shock = (spy_r < -2.0 * roll_sd).to_numpy(dtype=float)
        lam = np.zeros(len(spy_r), dtype=float)
        decay = math.exp(-0.12)
        for i in range(1, len(spy_r)):
            lam[i] = decay * lam[i - 1] + is_shock[i - 1]  # strictly causal (i-1)
        lam_s = pd.Series(lam, index=spy_r.index)

        # Baseline 1: Naive 12% Vol-Target SPY (10 bps/side)
        w_naive = (0.12 / rv22_s.shift(1).clip(lower=0.04)).clip(0.0, 1.0)
        r_naive = w_naive * spy_r + (1.0 - w_naive) * shy_r - w_naive.diff().abs().fillna(0.0) * 0.001

        # Strategy: HAR-RV + Hawkes Adaptive Allocator (strict T+1, 10 bps/side, unlevered 1.0x cash)
        hawkes_damp = (1.0 / (1.0 + 0.45 * lam_s.clip(lower=0.0))).clip(0.25, 1.0)
        eq_w = ((0.13 / har_vol.clip(lower=0.05)).clip(0.0, 1.0) * hawkes_damp).clip(0.0, 1.0)

        tlt_sma = sub_p["TLT"].rolling(100).mean().shift(1).reindex(rets_p.index).to_numpy(dtype=float)
        tlt_px = sub_p["TLT"].shift(1).reindex(rets_p.index).to_numpy(dtype=float)
        gld_sma = sub_p["GLD"].rolling(100).mean().shift(1).reindex(rets_p.index).to_numpy(dtype=float)
        gld_px = sub_p["GLD"].shift(1).reindex(rets_p.index).to_numpy(dtype=float)
        tlt_ok = pd.Series(np.where(np.isfinite(tlt_sma) & (tlt_px > tlt_sma), 1.0, 0.0), index=rets_p.index)
        gld_ok = pd.Series(np.where(np.isfinite(gld_sma) & (gld_px > gld_sma), 1.0, 0.0), index=rets_p.index)

        def_r = (
            0.45 * (gld_ok * rets_p["GLD"] + (1.0 - gld_ok) * shy_r)
            + 0.30 * (tlt_ok * rets_p["TLT"] + (1.0 - tlt_ok) * shy_r)
            + 0.25 * shy_r
        )
        eq_r = 0.55 * spy_r + 0.45 * rets_p["QQQ"]
        r_med = eq_w * eq_r + (1.0 - eq_w) * def_r - eq_w.diff().abs().fillna(0.0) * 0.001

        rows = []
        for label, key, s_ret in (
            ("SPY Buy & Hold", "SPY_BH", spy_r),
            ("Naive 12% Vol-Target (SPY)", "NAIVE_VT12", r_naive),
            ("HAR-RV + Hawkes Allocator (1.0x)", "HAR_HAWKES", r_med),
        ):
            st_full = _compute_perf_stats(s_ret, shy_r)
            st_oos = _compute_perf_stats(s_ret.loc["2020-01-01":], shy_r.loc["2020-01-01":])
            rows.append({
                "key": key,
                "label": label,
                "full": st_full,
                "oos": st_oos,
                "ret_2020_pct": _year_ret_pct(s_ret, 2020),
                "ret_2022_pct": _year_ret_pct(s_ret, 2022),
            })

        # Monthly sampled NAVs (base 100)
        nav_spy = (1.0 + spy_r).cumprod() * 100.0
        nav_naive = (1.0 + r_naive).cumprod() * 100.0
        nav_med = (1.0 + r_med).cumprod() * 100.0
        m_dates = nav_spy.resample("ME").last().index
        causal_proof = {
            "window": f"{rets_p.index[0].strftime('%Y-%m-%d')} → {rets_p.index[-1].strftime('%Y-%m-%d')}",
            "rows": rows,
            "live_spy_eq_weight_pct": round(float(eq_w.iloc[-1]) * 100.0, 1),
            "live_spy_hawkes_damp": round(float(hawkes_damp.iloc[-1]), 2),
            "dates": [d.strftime("%Y-%m") for d in m_dates],
            "spy_nav": [round(float(x), 2) for x in nav_spy.resample("ME").last().to_numpy(dtype=float)],
            "naive_nav": [round(float(x), 2) for x in nav_naive.resample("ME").last().to_numpy(dtype=float)],
            "har_hawkes_nav": [round(float(x), 2) for x in nav_med.resample("ME").last().to_numpy(dtype=float)],
        }

        # Monthly return series for pure-Python 2-and-20 HWM fee drag simulator
        m_ret_df = pd.DataFrame({
            "SPY": (1.0 + spy_r).resample("ME").prod() - 1.0,
            "QQQ": (1.0 + rets_p["QQQ"]).resample("ME").prod() - 1.0,
            "HAR_HAWKES": (1.0 + r_med).resample("ME").prod() - 1.0,
            "GLD": (1.0 + rets_p["GLD"]).resample("ME").prod() - 1.0,
        }).dropna()
        if "BTCUSD" in df.columns:
            btc_r = pd.to_numeric(df["BTCUSD"], errors="coerce").dropna().pct_change().dropna()
            btc_m = ((1.0 + btc_r).resample("ME").prod() - 1.0)
            btc_aligned = btc_m.reindex(m_ret_df.index)
        else:
            btc_aligned = None

        series_map: dict[str, list[float]] = {
            "SPY": [round(float(x), 5) for x in m_ret_df["SPY"].to_numpy(dtype=float)],
            "QQQ": [round(float(x), 5) for x in m_ret_df["QQQ"].to_numpy(dtype=float)],
            "HAR_HAWKES": [round(float(x), 5) for x in m_ret_df["HAR_HAWKES"].to_numpy(dtype=float)],
            "GLD": [round(float(x), 5) for x in m_ret_df["GLD"].to_numpy(dtype=float)],
        }
        dates_m = [d.strftime("%Y-%m") for d in m_ret_df.index]
        btc_dates_m: list[str] = []
        btc_rets_m: list[float] = []
        if btc_aligned is not None:
            valid_btc = btc_aligned.dropna()
            btc_dates_m = [d.strftime("%Y-%m") for d in valid_btc.index]
            btc_rets_m = [round(float(x), 5) for x in valid_btc.to_numpy(dtype=float)]

        fee_drag_series = {
            "dates": dates_m,
            "monthly_rets": series_map,
            "btc_dates": btc_dates_m,
            "btc_rets": btc_rets_m,
        }

    default_bayesian = cockpit_pure.simulate_bayesian_overfit_pure(
        prior_pct=5.0, power_pct=80.0, alpha_pct=5.0, n_trials=50,
    )
    default_fee_drag = (
        cockpit_pure.simulate_hwm_fee_drag_pure(
            dates=fee_drag_series["dates"],
            monthly_rets=fee_drag_series["monthly_rets"]["SPY"],
            asset_label="SPY",
            mgmt_fee_pct=2.0,
            perf_fee_pct=20.0,
            capital_usd=10000.0,
        )
        if fee_drag_series.get("dates")
        else {}
    )

    as_of = df.index[-1].strftime("%Y-%m-%d") if len(df.index) else datetime.now(timezone.utc).strftime("%Y-%m-%d")
    spy_hk = next((x for x in har_hawkes if x["symbol"] == "SPY"), {})
    spy_hl = next((x for x in hill_tails if x["symbol"] == "SPY"), {})
    sq_tc = next((x for x in t_copula if x["pair"] == "SPY / QQQ"), {})

    payload = sanitize_json({
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "as_of_date": as_of,
        "source_url": "https://www.tiktok.com/@med.soopa",
        "headline_kpis": {
            "spy_har_r2": spy_hk.get("har_oos_r2"),
            "spy_rw_r2": spy_hk.get("rw_oos_r2"),
            "spy_hawkes_br": spy_hk.get("hawkes_br"),
            "spy_hawkes_exc_x": spy_hk.get("hawkes_exc_x"),
            "spy_contagion": spy_hk.get("contagion_status"),
            "spy_hill_alpha": spy_hl.get("hill_alpha"),
            "spy_qqq_tail_dep_pct": sq_tc.get("t_lam_l_pct"),
            "spy_3s_count": spy_hl.get("cnt_3s"),
            "spy_4s_count": spy_hl.get("cnt_4s"),
            "n_assets": len(har_hawkes),
            "n_pairs": len(t_copula),
        },
        "har_hawkes": har_hawkes,
        "spy_har_chart": spy_har_chart,
        "causal_proof": causal_proof,
        "hill_tails": hill_tails,
        "spy_sigma_chart": spy_sigma_chart,
        "t_copula": t_copula,
        "stat_tests": stat_tests,
        "fee_drag_series": fee_drag_series,
        "default_bayesian": default_bayesian,
        "default_fee_drag": default_fee_drag,
    })

    try:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        tmp = MEDSOOPA_CACHE_PATH.with_suffix(".tmp")
        tmp.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        tmp.replace(MEDSOOPA_CACHE_PATH)
    except Exception:
        pass
    return payload


def load_cached_medsoopa_lab() -> Optional[dict[str, Any]]:
    if not MEDSOOPA_CACHE_PATH.exists():
        return None
    try:
        data = json.loads(MEDSOOPA_CACHE_PATH.read_text(encoding="utf-8"))
        if isinstance(data, dict) and data.get("har_hawkes"):
            return data
    except Exception:
        return None
    return None
