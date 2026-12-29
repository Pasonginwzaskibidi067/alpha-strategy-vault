"""Pure-Stdlib MT5 Alpha Recovery Center & Walk-Forward Cadence Lab.

Zero heavy dependencies (100% Python stdlib — safe for Vercel Serverless `api/index.py`).
Supports BOTH:
  - Single MT5 Strategy Tester reports (`.xlsx`, `.htm/.html`, `.xls`, `.xml`, `.csv`)
  - Multi-Asset MT5 portfolios (2-10 combined bots/assets)

Provides:
  1. Alpha Decay diagnostics (IS / OOS / Recent Tail Sharpe, one-sided negative CUSUM)
  2. Anytime-Valid Sequential E-Values (GROW Safe t-Test + ONS betting martingale)
  3. Outlier-Robust Log-Space BOCPD (Adams & MacKay 2007 + IMQ damping)
  4. Root-Cause Failure Forensics (toxic hours, side asymmetry, tilt streaks, tail risk)
  5. Causal Recovery Overlay Policies (8 single-EA / 7 multi-asset, zero look-ahead)
  6. Walk-Forward Cadence Lab (Static / 1M / 3M / 6M / 1Y / 3Y / 5Y) with full
     robustness & overfitting audit: WFE, CSCV PBO (Bailey et al. 2015), Empirical PBO,
     DSR (deflated for re-opt count), Spearman IS->OOS rank persistence, Paired
     Block-Bootstrap vs Static, 2x Switch Cost Stress, Regime Consistency, and a
     5-Pillar Composite WF Robustness Score (0-100, Grade A+..F).
"""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime
import itertools
import math
import random
import statistics
from typing import Any

import mt5_report_analyzer as mra


_CADENCE_SPECS: tuple[tuple[str, int, str], ...] = (
    ("static", 0, "Static (Baseline)"),
    ("1m", 1, "1M (Monthly)"),
    ("3m", 3, "3M (Quarterly)"),
    ("6m", 6, "6M (Semi-Annual)"),
    ("1y", 12, "1Y (Annual)"),
    ("3y", 36, "3Y (Triennial)"),
    ("5y", 60, "5Y (5-Year)"),
)


# ---------------------------------------------------------------------------
# Low-level Pure-Stdlib Math Helpers
# ---------------------------------------------------------------------------
def _logsumexp(vals: list[float]) -> float:
    if not vals:
        return -1e300
    mx = max(vals)
    if not math.isfinite(mx):
        return -1e300
    return mx + math.log(sum(math.exp(max(-700.0, v - mx)) for v in vals))


def _mean_std(vals: list[float]) -> tuple[float, float]:
    n = len(vals)
    if n == 0:
        return 0.0, 0.0
    mu = sum(vals) / float(n)
    if n < 2:
        return mu, 0.0
    var = sum((x - mu) ** 2 for x in vals) / float(n - 1)
    return mu, math.sqrt(max(var, 0.0))


def _compounded_ret(rets: list[float]) -> float:
    eq = 1.0
    for r in rets:
        eq *= max(0.0, 1.0 + max(-0.999999, float(r)))
        if not math.isfinite(eq) or eq > 1e15:
            return 1e15
    return eq - 1.0


def _moments(rets: list[float]) -> tuple[float, float]:
    n = len(rets)
    if n < 3:
        return 0.0, 0.0
    mu, sd = _mean_std(rets)
    if sd <= 1e-12:
        return 0.0, 0.0
    skew = sum(((x - mu) / sd) ** 3 for x in rets) / float(n)
    kurt_ex = sum(((x - mu) / sd) ** 4 for x in rets) / float(n) - 3.0
    return max(-10.0, min(10.0, skew)), max(-3.0, min(30.0, kurt_ex))


def _period_stats(rets: list[float], periods_per_year: float = 12.0) -> dict[str, float]:
    n = len(rets)
    if n == 0:
        return {
            "n": 0.0,
            "total_ret_pct": 0.0,
            "cagr_pct": 0.0,
            "vol_pct": 0.0,
            "sharpe": 0.0,
            "sortino": 0.0,
            "calmar": 0.0,
            "max_dd_pct": 0.0,
            "ulcer_index": 0.0,
            "upi": 0.0,
            "pf": 0.0,
            "win_rate_pct": 0.0,
            "skew": 0.0,
            "kurt_ex": 0.0,
        }
    eq = 1.0
    pk = 1.0
    mdd = 0.0
    dd_sq = 0.0
    for r in rets:
        eq = max(0.0, eq * (1.0 + max(-0.999999, float(r))))
        if eq > pk:
            pk = eq
        dd = max(-1.0, (eq / pk - 1.0)) if pk > 0 else -1.0
        if dd < mdd:
            mdd = dd
        dd_sq += (dd * 100.0) ** 2
    yrs = max(n / max(periods_per_year, 1.0), 1.0 / 12.0)
    cagr = ((max(eq, 1e-6) ** (1.0 / yrs)) - 1.0) * 100.0 if eq > 0 else -100.0
    cagr = max(-100.0, min(5000.0, cagr))
    mu, sd = _mean_std(rets)
    vol_pct = sd * math.sqrt(periods_per_year) * 100.0
    sr = (mu / sd) * math.sqrt(periods_per_year) if sd > 1e-10 else 0.0
    down_sq = sum(min(x, 0.0) ** 2 for x in rets) / float(n)
    down_sd = math.sqrt(max(down_sq, 1e-16))
    sortino = (mu / down_sd) * math.sqrt(periods_per_year) if down_sd > 1e-10 else 0.0
    mdd_pct = mdd * 100.0
    calmar = (cagr / abs(mdd_pct)) if mdd_pct < -0.1 else (cagr / 0.1 if cagr > 0 else 0.0)
    ulcer = math.sqrt(dd_sq / float(n))
    upi = (cagr / ulcer) if ulcer > 0.05 else 0.0
    gp = sum(x for x in rets if x > 0)
    gl = abs(sum(x for x in rets if x < 0))
    pf = (gp / gl) if gl > 1e-12 else (10.0 if gp > 0 else 0.0)
    wr = sum(1 for x in rets if x > 0) / float(n) * 100.0
    sk, ku = _moments(rets)
    return {
        "n": float(n),
        "total_ret_pct": (eq - 1.0) * 100.0,
        "cagr_pct": cagr,
        "vol_pct": vol_pct,
        "sharpe": max(-10.0, min(15.0, sr)),
        "sortino": max(-10.0, min(20.0, sortino)),
        "calmar": max(-10.0, min(30.0, calmar)),
        "max_dd_pct": max(-100.0, mdd_pct),
        "ulcer_index": ulcer,
        "upi": max(-10.0, min(30.0, upi)),
        "pf": min(10.0, pf),
        "win_rate_pct": wr,
        "skew": sk,
        "kurt_ex": ku,
    }


def _avg_ranks(vals: list[float]) -> list[float]:
    n = len(vals)
    order = sorted(range(n), key=lambda i: vals[i])
    ranks = [0.0] * n
    i = 0
    while i < n:
        j = i
        while j + 1 < n and abs(vals[order[j + 1]] - vals[order[i]]) <= 1e-12:
            j += 1
        avg_r = (i + j) * 0.5 + 1.0
        for k in range(i, j + 1):
            ranks[order[k]] = avg_r
        i = j + 1
    return ranks


def _spearman_rank_corr(xs: list[float], ys: list[float]) -> float:
    if len(xs) < 3 or len(xs) != len(ys):
        return 0.0
    return mra._pearson_corr(_avg_ranks(xs), _avg_ranks(ys))


def _score_objective(st: dict[str, float], objective: str) -> float:
    obj = str(objective or "sharpe_dd").lower()
    if obj == "sharpe":
        return float(st["sharpe"])
    if obj == "calmar":
        return float(st["calmar"])
    if obj == "pf":
        return float(st["pf"])
    if obj == "upi":
        return float(st["upi"])
    # Default: sharpe_dd (penalizes deep drawdown)
    dd_pen = max(0.0, abs(float(st["max_dd_pct"])) - 15.0) * 0.03
    return float(st["sharpe"]) - dd_pen


# ---------------------------------------------------------------------------
# Engine A: Anytime-Valid Sequential E-Values (Safe t-Test + ONS Martingale)
# ---------------------------------------------------------------------------
def _safe_t_evalue_point(n: int, s_sum: float, v_sum: float, delta_1: float) -> float:
    if n < 2 or v_sum <= 1e-24:
        return 1.0
    z_n = s_sum / math.sqrt(v_sum)
    b = delta_1 * z_n
    disc = b * b + 4.0 * (n - 1.0)
    u_star = 0.5 * (b + math.sqrt(max(disc, 0.0)))
    if u_star <= 1e-9:
        return 1.0
    sig_u = 1.0 / math.sqrt((n - 1.0) / (u_star * u_star) + 1.0)
    lo = max(1e-9, u_star - 8.0 * sig_u)
    hi = u_star + 8.0 * sig_u
    n_pts = 32
    du = (hi - lo) / float(n_pts)
    log_terms: list[float] = []
    for k in range(n_pts):
        u = lo + (k + 0.5) * du
        log_h = (n - 1.0) * math.log(u) - 0.5 * u * u + b * u
        log_terms.append(log_h)
    log_int = _logsumexp(log_terms) + math.log(max(du, 1e-300))
    log_denom = (n * 0.5 - 1.0) * math.log(2.0) + math.lgamma(n * 0.5)
    log_e = -0.5 * n * delta_1 * delta_1 + log_int - log_denom
    if not math.isfinite(log_e):
        return 1.0
    return math.exp(max(-700.0, min(50.0, log_e)))


def _compute_evalue_process(
    rets: list[float],
    dates: list[str],
    periods_per_year: float = 252.0,
    sr_targets: tuple[float, ...] = (0.5, 1.0, 1.5),
    bound_b: float = 0.0,
) -> dict[str, Any]:
    n = len(rets)
    if n < 3:
        return {
            "e_safe_t": 1.0,
            "e_safe_t_sup": 1.0,
            "p_any": 1.0,
            "e_ons": 1.0,
            "e_ons_sup": 1.0,
            "verdict": "INCONCLUSIVE",
            "dates": dates,
            "e_safe_t_curve": [1.0] * n,
            "e_ons_curve": [1.0] * n,
        }
    deltas = [sr / math.sqrt(max(periods_per_year, 1.0)) for sr in sr_targets]
    if bound_b <= 0:
        abs_min = abs(min(rets))
        _, sd_r = _mean_std(rets)
        bound_b = max(abs_min * 1.25, sd_r * 6.0, 0.05)

    s_sum = 0.0
    v_sum = 0.0
    e_ons = 1.0
    lam_ons = 0.0
    a_ons = 1.0
    c_ons = 2.0 / (2.0 - math.log(3.0))
    sup_safe = 1.0
    sup_ons = 1.0
    last_safe = 1.0
    e_safe_curve: list[float] = []
    e_ons_curve: list[float] = []
    step_rec = max(1, n // 160)
    out_dates: list[str] = []

    for i, r in enumerate(rets):
        rf = float(r)
        s_sum += rf
        v_sum += rf * rf
        z_ons = max(-0.999999, rf / bound_b)
        e_ons = min(1e12, max(1e-12, e_ons * (1.0 + lam_ons * z_ons)))
        g_t = z_ons / max(1.0 + lam_ons * z_ons, 1e-6)
        a_ons += g_t * g_t
        lam_ons = max(0.0, min(0.5, lam_ons + c_ons * (g_t / max(a_ons, 1e-6))))
        if e_ons > sup_ons:
            sup_ons = e_ons

        if i >= 1 and ((i + 1) % step_rec == 0 or i == n - 1):
            es = [_safe_t_evalue_point(i + 1, s_sum, v_sum, d1) for d1 in deltas]
            e_mix = sum(es) / float(len(es))
            if e_mix > sup_safe:
                sup_safe = e_mix
            last_safe = e_mix
            out_dates.append(dates[i] if i < len(dates) else str(i + 1))
            e_safe_curve.append(round(min(e_mix, 1e9), 4))
            e_ons_curve.append(round(min(e_ons, 1e9), 4))

    p_any = min(1.0, 1.0 / max(sup_safe, 1.0))
    if sup_safe >= 20.0 and last_safe >= 5.0:
        verdict = "EDGE_CONFIRMED"
    elif last_safe < 0.50:
        verdict = "DECAY_ALERT"
    else:
        verdict = "INCONCLUSIVE"
    return {
        "e_safe_t": round(min(last_safe, 1e9), 3),
        "e_safe_t_sup": round(min(sup_safe, 1e9), 3),
        "p_any": round(p_any, 4),
        "e_ons": round(min(e_ons, 1e9), 3),
        "e_ons_sup": round(min(sup_ons, 1e9), 3),
        "verdict": verdict,
        "dates": out_dates,
        "e_safe_t_curve": e_safe_curve,
        "e_ons_curve": e_ons_curve,
    }


# ---------------------------------------------------------------------------
# Engine B: Outlier-Robust Log-Space Daily BOCPD (Altamirano et al. 2023 IMQ)
# ---------------------------------------------------------------------------
def _compute_bocpd_robust(
    rets: list[float],
    dates: list[str],
    hazard_len: int = 80,
    outlier_c: float = 4.0,
    cap: int = 120,
) -> dict[str, Any]:
    n = len(rets)
    if n < 12:
        return {
            "expected_run_length": float(n),
            "cp_prob_le5": 0.0,
            "max_cp_prob": 0.0,
            "confirmed_breaks": [],
            "status": "INSUFFICIENT_DATA",
            "dates": dates,
            "expected_run_length_curve": [float(i + 1) for i in range(n)],
            "cp_prob_le5_curve": [0.0] * n,
        }
    # Downsample very long series into <= 220 bins so runtime stays < 25ms
    if n > 220:
        step = max(1, math.ceil(n / 200.0))
        agg_r: list[float] = []
        agg_d: list[str] = []
        for s in range(0, n, step):
            chunk = rets[s : s + step]
            agg_r.append(_compounded_ret(chunk))
            agg_d.append(dates[min(s + len(chunk) - 1, len(dates) - 1)])
        rets_u, dates_u = agg_r, agg_d
    else:
        rets_u, dates_u = list(rets), list(dates)

    t_len = len(rets_u)
    w_warm = min(20, max(6, t_len // 5))
    mu0, sd0 = _mean_std(rets_u[:w_warm])
    var0 = max(1e-7, min(0.05, sd0 * sd0))
    kappa0 = 1.0
    alpha0 = 2.0
    beta0 = max(var0 * alpha0, 1e-7)

    haz = 1.0 / max(10.0, float(hazard_len))
    log_h = math.log(haz)
    log_1mh = math.log(1.0 - haz)
    c_sq = max(1.5, float(outlier_c)) ** 2

    log_R = [0.0]
    kappas = [kappa0]
    mus = [mu0]
    alphas = [alpha0]
    betas = [beta0]

    erl_curve: list[float] = []
    cp_curve: list[float] = []
    confirmed_breaks: list[dict[str, Any]] = []
    prev_alert = False

    for t in range(t_len):
        x = float(rets_u[t])
        m = len(log_R)
        log_joint = [0.0] * m
        for r in range(m):
            nu = 2.0 * alphas[r]
            s2 = max(betas[r] * (kappas[r] + 1.0) / max(alphas[r] * kappas[r], 1e-12), 1e-9)
            diff = x - mus[r]
            # IMQ generalized-Bayes outlier damping (prevents 1-day flash spike false alarm)
            imq_w = 1.0 / math.sqrt(1.0 + (diff * diff) / max(c_sq * s2, 1e-9))
            d_eff = diff * imq_w
            log_pi = (
                math.lgamma(0.5 * (nu + 1.0))
                - math.lgamma(0.5 * nu)
                - 0.5 * math.log(math.pi * nu * s2)
                - 0.5 * (nu + 1.0) * math.log1p((d_eff * d_eff) / max(nu * s2, 1e-9))
            )
            log_joint[r] = log_R[r] + log_pi

        log_ev = _logsumexp(log_joint)
        log_cp = log_ev + log_h
        new_log_R = [log_cp] + [lj + log_1mh for lj in log_joint]
        if len(new_log_R) > cap:
            tail = _logsumexp(new_log_R[cap - 1 :])
            new_log_R = new_log_R[: cap - 1] + [tail]
        log_norm = _logsumexp(new_log_R)
        log_R = [v - log_norm for v in new_log_R]

        # Parameter updates with IMQ-damped innovation
        new_k = [kappa0]
        new_m = [mu0]
        new_a = [alpha0]
        new_b = [beta0]
        lim = min(m, cap - 1)
        for r in range(lim):
            s2 = max(betas[r] * (kappas[r] + 1.0) / max(alphas[r] * kappas[r], 1e-12), 1e-9)
            diff = x - mus[r]
            w_r = 1.0 / math.sqrt(1.0 + (diff * diff) / max(c_sq * s2, 1e-9))
            x_eff = mus[r] + w_r * diff
            kr = kappas[r]
            new_k.append(kr + w_r)
            new_m.append((kr * mus[r] + w_r * x_eff) / (kr + w_r))
            new_a.append(alphas[r] + 0.5 * w_r)
            new_b.append(betas[r] + (kr * w_r * (x_eff - mus[r]) ** 2) / (2.0 * (kr + w_r)))
        kappas, mus, alphas, betas = new_k, new_m, new_a, new_b

        probs = [math.exp(max(-700.0, v)) for v in log_R]
        erl = sum(r * probs[r] for r in range(len(probs)))
        cp_le5 = sum(probs[: min(6, len(probs))])
        erl_curve.append(round(erl, 2))
        cp_curve.append(round(min(1.0, cp_le5), 4))

        # 2-step confirmation to kill isolated flash spikes
        is_alert = t >= w_warm and cp_le5 >= 0.35
        if is_alert and prev_alert:
            if not confirmed_breaks or (t - confirmed_breaks[-1]["_idx"]) >= 6:
                confirmed_breaks.append({
                    "_idx": t,
                    "date": dates_u[t],
                    "cp_prob_le5": round(cp_le5, 3),
                    "ret_pct": round(x * 100.0, 2),
                })
        prev_alert = is_alert

    for cb in confirmed_breaks:
        cb.pop("_idx", None)
    last_cp = cp_curve[-1] if cp_curve else 0.0
    max_cp = max(cp_curve) if cp_curve else 0.0
    status = "SHIFT_ALERT" if last_cp >= 0.35 else ("WATCH" if last_cp >= 0.20 else "STABLE")
    return {
        "expected_run_length": erl_curve[-1] if erl_curve else 0.0,
        "cp_prob_le5": last_cp,
        "max_cp_prob": round(max_cp, 4),
        "confirmed_breaks": confirmed_breaks[-10:],
        "status": status,
        "dates": dates_u,
        "expected_run_length_curve": erl_curve,
        "cp_prob_le5_curve": cp_curve,
    }


# ---------------------------------------------------------------------------
# Overfitting & Robustness Engines (CSCV PBO, DSR, Paired Block-Bootstrap)
# ---------------------------------------------------------------------------
def _compute_cscv_pbo(cand_rets_eval: list[list[float]], max_blocks: int = 8) -> tuple[float, float, int]:
    """Exact Bailey et al. (2015) CSCV Probability of Backtest Overfitting."""
    k_cands = len(cand_rets_eval)
    if k_cands < 2:
        return 0.0, 0.0, 0
    t_len = min(len(r) for r in cand_rets_eval)
    s_blocks = 8 if t_len >= 24 else (6 if t_len >= 12 else (4 if t_len >= 8 else 0))
    if s_blocks == 0:
        return 50.0, 0.0, 0
    s_blocks = min(s_blocks, max_blocks)
    if s_blocks % 2 == 1:
        s_blocks -= 1
    b_len = t_len // s_blocks
    # Precompute block sums and sums-of-squares for fast exact C(S, S/2) evaluation
    b_sum = [[0.0] * s_blocks for _ in range(k_cands)]
    b_ssq = [[0.0] * s_blocks for _ in range(k_cands)]
    for k in range(k_cands):
        row = cand_rets_eval[k]
        for b in range(s_blocks):
            seg = row[b * b_len : (b + 1) * b_len]
            b_sum[k][b] = sum(seg)
            b_ssq[k][b] = sum(x * x for x in seg)

    half = s_blocks // 2
    n_is = half * b_len
    n_oos = (s_blocks - half) * b_len
    all_b = set(range(s_blocks))
    below_med = 0
    logits: list[float] = []
    splits = list(itertools.combinations(range(s_blocks), half))

    for is_tup in splits:
        oos_tup = tuple(sorted(all_b.difference(is_tup)))
        is_srs = []
        oos_srs = []
        for k in range(k_cands):
            sm_i = sum(b_sum[k][b] for b in is_tup)
            sq_i = sum(b_ssq[k][b] for b in is_tup)
            mu_i = sm_i / float(n_is)
            var_i = max(0.0, (sq_i - n_is * mu_i * mu_i) / max(n_is - 1, 1))
            is_srs.append(mu_i / math.sqrt(var_i) if var_i > 1e-16 else 0.0)

            sm_o = sum(b_sum[k][b] for b in oos_tup)
            sq_o = sum(b_ssq[k][b] for b in oos_tup)
            mu_o = sm_o / float(n_oos)
            var_o = max(0.0, (sq_o - n_oos * mu_o * mu_o) / max(n_oos - 1, 1))
            oos_srs.append(mu_o / math.sqrt(var_o) if var_o > 1e-16 else 0.0)

        best_k = max(range(k_cands), key=lambda k: is_srs[k])
        oos_best = oos_srs[best_k]
        # Relative rank w in (0, 1): fraction of candidates strictly worse than best_k in OOS
        n_less = sum(1 for k in range(k_cands) if oos_srs[k] < oos_best)
        n_eq = sum(1 for k in range(k_cands) if abs(oos_srs[k] - oos_best) <= 1e-12)
        w = (n_less + 0.5 * n_eq) / float(k_cands + 1)
        w = max(0.01, min(0.99, w))
        if w < 0.5:
            below_med += 1
        logits.append(math.log(w / (1.0 - w)))

    n_sp = len(splits)
    pbo = (below_med / float(n_sp)) * 100.0 if n_sp > 0 else 50.0
    med_logit = statistics.median(logits) if logits else 0.0
    return round(pbo, 1), round(med_logit, 3), n_sp


def _compute_dsr_period(
    sr_ann: float,
    n_obs: int,
    skew: float,
    kurt_ex: float,
    n_eff_trials: float,
    periods_per_year: float = 12.0,
) -> tuple[float, float, float]:
    trials = max(1.0, float(n_eff_trials))
    sr_bar = sr_ann / math.sqrt(max(periods_per_year, 1.0))
    yrs = max(n_obs / max(periods_per_year, 1.0), 0.25)
    euler_g = 0.5772156649
    if trials > 1.0:
        sr0_ann = math.sqrt(1.0 / yrs) * (
            (1.0 - euler_g) * mra._norm_ppf(1.0 - 1.0 / trials)
            + euler_g * mra._norm_ppf(1.0 - 1.0 / (trials * math.e))
        )
    else:
        sr0_ann = 0.0
    sr0_bar = sr0_ann / math.sqrt(max(periods_per_year, 1.0))
    denom = math.sqrt(max(1.0 - skew * sr_bar + ((kurt_ex + 3.0) - 1.0) / 4.0 * (sr_bar ** 2), 1e-6))
    z = ((sr_bar - sr0_bar) * math.sqrt(max(n_obs - 1, 1))) / denom
    dsr = mra._norm_cdf(z) * 100.0
    return round(dsr, 1), round(100.0 - dsr, 1), round(sr0_ann, 2)


def _paired_block_bootstrap(
    cad_rets: list[float],
    static_rets: list[float],
    periods_per_year: float = 12.0,
    n_boot: int = 300,
    is_static: bool = False,
    seed: int = 42,
) -> dict[str, float]:
    n = min(len(cad_rets), len(static_rets))
    if n < 4 or is_static:
        return {
            "boot_p_beat_static_pct": 50.0 if is_static else 0.0,
            "boot_p_val": 1.0 if is_static else 0.5,
            "boot_p5_delta_sr": 0.0,
            "boot_p50_delta_sr": 0.0,
        }
    blk = max(2, min(6, n // 2))
    n_blks = max(1, math.ceil(n / float(blk)))
    rng = random.Random(seed)
    deltas: list[float] = []
    beats = 0
    ann_sq = math.sqrt(max(periods_per_year, 1.0))
    for _ in range(max(100, min(600, int(n_boot)))):
        sc: list[float] = []
        ss: list[float] = []
        for _ in range(n_blks):
            st_i = rng.randrange(0, max(1, n - blk + 1))
            sc.extend(cad_rets[st_i : st_i + blk])
            ss.extend(static_rets[st_i : st_i + blk])
        sc = sc[:n]
        ss = ss[:n]
        mc, sdc = _mean_std(sc)
        ms, sds = _mean_std(ss)
        src = (mc / sdc * ann_sq) if sdc > 1e-10 else 0.0
        srs = (ms / sds * ann_sq) if sds > 1e-10 else 0.0
        d = src - srs
        deltas.append(d)
        if d > 0:
            beats += 1
    deltas.sort()
    p_beat = beats / float(len(deltas)) * 100.0
    p_val = 1.0 - (beats / float(len(deltas)))
    return {
        "boot_p_beat_static_pct": round(p_beat, 1),
        "boot_p_val": round(p_val, 4),
        "boot_p5_delta_sr": round(mra._quantile(deltas, 0.05), 2),
        "boot_p50_delta_sr": round(mra._quantile(deltas, 0.50), 2),
    }


def _regime_consistency(rets: list[float]) -> tuple[float, int, int]:
    n = len(rets)
    if n < 4:
        return (100.0, 1, 1) if sum(rets) > 0 else (0.0, 0, 1)
    n_seg = min(4, max(2, n // 4))
    seg_len = n // n_seg
    pos = 0
    for i in range(n_seg):
        seg = rets[i * seg_len : (n if i == n_seg - 1 else (i + 1) * seg_len)]
        if sum(seg) > 0:
            pos += 1
    return round(pos / float(n_seg) * 100.0, 1), pos, n_seg


def _score_wf_robustness(row: dict[str, Any], is_static: bool) -> tuple[float, str, str, dict[str, float]]:
    wfe = float(row.get("wfe_pct") or 0.0)
    emp_pbo = float(row.get("emp_pbo_pct") if row.get("emp_pbo_pct") is not None else 25.0)
    cscv_pbo = float(row.get("cscv_pbo_pct") if row.get("cscv_pbo_pct") is not None else 35.0)
    pbo_blend = 0.55 * emp_pbo + 0.45 * cscv_pbo if not is_static else cscv_pbo * 0.65
    dsr = float(row.get("dsr_pct") or 0.0)
    e_sup = float(row.get("e_val_sup") or 1.0)
    boot_p = float(row.get("boot_p_beat_static_pct") or 50.0)
    d_sr = float(row.get("delta_sharpe") or 0.0)
    sr_base = float(row.get("sharpe") or 0.0)
    sr_2x = float(row.get("cost_stress_2x_sr") or 0.0)
    reg_pct = float(row.get("regime_pos_pct") or 0.0)

    # Pillar 1: WFE (25)
    if wfe >= 70.0:
        p1 = 25.0
    elif wfe >= 50.0:
        p1 = 19.0 + (wfe - 50.0) / 20.0 * 6.0
    elif wfe >= 30.0:
        p1 = 11.0 + (wfe - 30.0) / 20.0 * 8.0
    else:
        p1 = max(0.0, wfe / 30.0 * 11.0)

    # Pillar 2: PBO / Overfit (25)
    if pbo_blend <= 20.0:
        p2 = 25.0
    elif pbo_blend <= 35.0:
        p2 = 18.0 + (35.0 - pbo_blend) / 15.0 * 7.0
    elif pbo_blend <= 50.0:
        p2 = 10.0 + (50.0 - pbo_blend) / 15.0 * 8.0
    else:
        p2 = max(0.0, (70.0 - pbo_blend) / 20.0 * 10.0)

    # Pillar 3: Statistical Edge (20) = DSR + E-Value
    p3_dsr = min(12.0, max(0.0, dsr / 80.0 * 12.0))
    p3_ev = 8.0 if e_sup >= 20.0 else (6.0 if e_sup >= 10.0 else (4.0 if e_sup >= 4.0 else (2.0 if e_sup >= 1.5 else 0.0)))
    p3 = p3_dsr + p3_ev

    # Pillar 4: Synergy vs Static (15)
    if is_static:
        p4 = min(15.0, max(0.0, sr_base / 1.5 * 10.0 + (wfe / 100.0) * 5.0))
    else:
        p4_b = min(9.0, max(0.0, (boot_p - 30.0) / 50.0 * 9.0))
        p4_d = min(6.0, max(0.0, (d_sr + 0.15) / 0.50 * 6.0))
        p4 = p4_b + p4_d

    # Pillar 5: Cost Stress & Regime Consistency (15)
    cost_ret = (sr_2x / max(sr_base, 0.10)) if sr_base > 0.10 else (1.0 if sr_2x > 0 else 0.0)
    p5_c = min(8.0, max(0.0, cost_ret * 8.0))
    p5_r = min(7.0, max(0.0, reg_pct / 100.0 * 7.0))
    p5 = p5_c + p5_r

    total = round(min(100.0, max(0.0, p1 + p2 + p3 + p4 + p5)), 1)
    grade = "A+" if total >= 88 else ("A" if total >= 80 else ("B+" if total >= 72 else ("B" if total >= 62 else ("C" if total >= 50 else ("D" if total >= 38 else "F")))))
    if pbo_blend > 55.0 or (not is_static and wfe < 25.0):
        verdict = "OVERFIT_RISK"
    elif pbo_blend > 40.0 or wfe < 45.0:
        verdict = "WATCH_OVERFIT"
    elif total >= 70.0:
        verdict = "ROBUST"
    else:
        verdict = "ACCEPTABLE"
    return total, grade, verdict, {
        "wfe": round(p1, 1),
        "pbo": round(p2, 1),
        "edge": round(p3, 1),
        "synergy": round(p4, 1),
        "cost_regime": round(p5, 1),
    }


# ---------------------------------------------------------------------------
# Root-Cause Failure Forensics
# ---------------------------------------------------------------------------
def _build_forensics(
    trades: list[dict[str, Any]],
    trade_rets: list[float],
    is_sr: float,
    oos_sr: float,
    recent_sr: float,
    cusum_cur: float,
    max_cl: int,
    runs_z: float,
    worst_loss_eq_pct: float,
    max_dd_pct: float,
    e_res: dict[str, Any],
    bocpd_res: dict[str, Any],
) -> tuple[list[dict[str, Any]], list[int]]:
    forensics: list[dict[str, Any]] = []
    # 1. Toxic Hours
    hr_rets: dict[int, list[float]] = defaultdict(list)
    for t, r in zip(trades, trade_rets):
        hr_rets[t["close_dt"].hour].append(r)
    toxic_hours: list[int] = []
    for hr in sorted(hr_rets.keys()):
        rs = hr_rets[hr]
        if len(rs) >= 8:
            gp = sum(x for x in rs if x > 0)
            gl = abs(sum(x for x in rs if x < 0))
            pf_h = (gp / gl) if gl > 1e-12 else 10.0
            if pf_h < 0.85 and sum(rs) < 0:
                toxic_hours.append(hr)
    if toxic_hours:
        drag_pct = sum(sum(hr_rets[h]) for h in toxic_hours) * 100.0
        forensics.append({
            "type": "TOXIC_HOURS",
            "severity": "HIGH" if len(toxic_hours) >= 3 else "MED",
            "title": f"Toxic Close Hours: {', '.join(f'{h:02d}h' for h in toxic_hours[:6])}",
            "detail": f"{len(toxic_hours)} ช่วงชั่วโมง (>= 8 ไม้) มี PF < 0.85 รวมผลตอบแทนสุทธิ {drag_pct:+.1f}% Eq",
        })

    # 2. Side Asymmetry
    for side in ("BUY", "SELL"):
        srs = [r for t, r in zip(trades, trade_rets) if t["side"] == side]
        if len(srs) >= 15:
            gp = sum(x for x in srs if x > 0)
            gl = abs(sum(x for x in srs if x < 0))
            pf_s = (gp / gl) if gl > 1e-12 else 10.0
            if pf_s < 0.95:
                forensics.append({
                    "type": "SIDE_DRAG",
                    "severity": "HIGH" if pf_s < 0.80 else "MED",
                    "title": f"{side} Side Underperforming (PF {pf_s:.2f})",
                    "detail": f"ฝั่ง {side} ({len(srs)} ไม้) ขาดทุนสะสม {sum(srs)*100:+.1f}% Eq เทียบกับอีกฝั่ง",
                })

    # 3. Loss Streak / Clustering
    if max_cl >= 7 or runs_z < -1.96:
        forensics.append({
            "type": "LOSS_CLUSTERING",
            "severity": "HIGH" if max_cl >= 10 else "MED",
            "title": f"Loss-Streak Clustering (Max {max_cl}L, z={runs_z:+.2f})",
            "detail": "การแพ้กระจุกตัวเป็นรอบยาว ควรพิจารณา Loss-Streak Throttle หรือ Equity-Curve De-Risking",
        })

    # 4. Left-Tail / Drawdown
    if worst_loss_eq_pct > 5.0 or abs(max_dd_pct) > 25.0:
        forensics.append({
            "type": "TAIL_RISK",
            "severity": "HIGH" if abs(max_dd_pct) > 35.0 else "MED",
            "title": f"Tail Loss / Drawdown Pressure (-{worst_loss_eq_pct:.1f}% / MDD {max_dd_pct:.1f}%)",
            "detail": "ขนาดความเสี่ยงต่อไม้หรือช่วงติดดอยเกินเกณฑ์สถาบัน ควรใช้ Volatility-Targeting หรือ Cap Risk/Trade",
        })

    # 5. Regime Decay / E-Value / BOCPD
    if is_sr > 0.3 and recent_sr < is_sr * 0.55:
        forensics.append({
            "type": "ALPHA_DECAY",
            "severity": "HIGH" if recent_sr < 0 else "MED",
            "title": f"Recent Alpha Decay (IS {is_sr:.2f} -> Recent {recent_sr:.2f})",
            "detail": f"CUSUM ล่าสุด {cusum_cur:.2f} • E-Value verdict: {e_res['verdict']} (p_any={e_res['p_any']:.3f})",
        })
    if len(bocpd_res.get("confirmed_breaks") or []) >= 1:
        bks = bocpd_res["confirmed_breaks"]
        forensics.append({
            "type": "STRUCTURAL_BREAK",
            "severity": "MED",
            "title": f"BOCPD Confirmed Breaks: {len(bks)}",
            "detail": f"ตรวจพบจุดเปลี่ยนโครงสร้างล่าสุด {bks[-1]['date']} (P(r<=5)={bks[-1]['cp_prob_le5']:.2f})",
        })

    if not forensics:
        forensics.append({
            "type": "HEALTHY",
            "severity": "LOW",
            "title": "No Critical Decay Pattern Detected",
            "detail": f"กลยุทธ์ยังไม่พบสัญญาณพังรุนแรง (OOS SR {oos_sr:.2f}, CUSUM {cusum_cur:.2f})",
        })
    return forensics, toxic_hours


# ---------------------------------------------------------------------------
# Causal Recovery Overlay Generators (Zero Look-Ahead)
# ---------------------------------------------------------------------------
def _apply_overlay_multipliers(
    trades: list[dict[str, Any]],
    base_rets: list[float],
    policy_id: str,
) -> tuple[list[float], float, str]:
    """Strictly causal trade-by-trade risk multiplier overlay using ONLY prior trades (< i)."""
    n = len(base_rets)
    mults: list[float] = [1.0] * n
    eq = 1.0
    eq_hist: list[float] = [1.0]
    ema20 = 1.0
    pk = 1.0
    loss_streak = 0
    hr_gp: dict[int, float] = defaultdict(float)
    hr_gl: dict[int, float] = defaultdict(float)
    hr_cnt: dict[int, int] = defaultdict(int)
    side_hist: dict[str, list[float]] = {"BUY": [], "SELL": []}
    ret_hist: list[float] = []
    # Causal rolling baseline vol (initialized after 30 trades)
    vol_med = 0.0

    for i, (t, r) in enumerate(zip(trades, base_rets)):
        m = 1.0
        if policy_id == "ec_ma_half":
            if i >= 25:
                sma25 = sum(eq_hist[-25:]) / 25.0
                if eq < sma25:
                    m = 0.50
        elif policy_id == "ec_pause":
            if i >= 20:
                sma20 = sum(eq_hist[-20:]) / 20.0
                dd_cur = (eq / pk - 1.0) if pk > 0 else 0.0
                if eq < sma20 or dd_cur <= -0.10:
                    m = 0.15 if eq < ema20 else 0.50
        elif policy_id == "streak_brake":
            if loss_streak >= 5:
                m = 0.25
            elif loss_streak >= 3:
                m = 0.50
        elif policy_id == "session_filter":
            hr = t["close_dt"].hour
            if i >= 40 and hr_cnt[hr] >= 10:
                pf_h = hr_gp[hr] / max(hr_gl[hr], 1e-12)
                if pf_h < 0.85:
                    m = 0.10
        elif policy_id == "side_gate":
            sh = side_hist[t["side"]]
            if len(sh) >= 30:
                sub = sh[-60:]
                gp_s = sum(x for x in sub if x > 0)
                gl_s = abs(sum(x for x in sub if x < 0))
                pf_s = gp_s / max(gl_s, 1e-12)
                if pf_s < 0.90:
                    m = 0.25
        elif policy_id == "vol_target":
            if len(ret_hist) >= 30:
                _, sd_w = _mean_std(ret_hist[-30:])
                if vol_med <= 1e-9:
                    vol_med = max(sd_w, 1e-4)
                else:
                    vol_med = 0.98 * vol_med + 0.02 * max(sd_w, 1e-4)
                m = max(0.40, min(1.40, vol_med / max(sd_w, 1e-4)))
        elif policy_id == "hybrid_guard":
            m_ec = 0.50 if (i >= 25 and eq < sum(eq_hist[-25:]) / 25.0) else 1.0
            m_st = 0.35 if loss_streak >= 5 else (0.60 if loss_streak >= 3 else 1.0)
            m_vt = 1.0
            if len(ret_hist) >= 30:
                _, sd_w = _mean_std(ret_hist[-30:])
                if vol_med <= 1e-9:
                    vol_med = max(sd_w, 1e-4)
                else:
                    vol_med = 0.98 * vol_med + 0.02 * max(sd_w, 1e-4)
                m_vt = max(0.55, min(1.30, vol_med / max(sd_w, 1e-4)))
            m = max(0.20, min(1.35, m_ec * m_st * m_vt))

        mults[i] = m
        r_eff = max(-0.9999, r * m)
        eq = max(0.0, eq * (1.0 + r_eff))
        if eq > pk:
            pk = eq
        ema20 = (2.0 / 21.0) * eq + (19.0 / 21.0) * ema20
        eq_hist.append(eq)
        ret_hist.append(r)
        if r < 0:
            loss_streak += 1
        elif r > 0:
            loss_streak = 0
        hr = t["close_dt"].hour
        hr_cnt[hr] += 1
        if r > 0:
            hr_gp[hr] += r
        elif r < 0:
            hr_gl[hr] += abs(r)
        side_hist[t["side"]].append(r)

    avg_m = sum(mults) / max(n, 1)
    # Normalize pure sizing policies slightly if > 1.05x so gains come from timing, not hidden leverage!
    if policy_id in ("vol_target", "hybrid_guard") and avg_m > 1.03:
        scale = 1.0 / avg_m
        mults = [m * scale for m in mults]
        avg_m = 1.0
    out_rets = [max(-0.9999, r * m) for r, m in zip(base_rets, mults)]
    active_pct = sum(1 for m in mults if m >= 0.45) / max(n, 1) * 100.0
    rule_map = {
        "static": "No overlay (raw EA sizing)",
        "ec_ma_half": "if (Equity < SMA_25_Trades) lotMult = 0.50;",
        "ec_pause": "if (Equity < SMA_20_Trades || DD <= -10%) lotMult = 0.15;",
        "streak_brake": "if (lossStreak >= 5) lotMult = 0.25; else if (lossStreak >= 3) lotMult = 0.50;",
        "session_filter": "if (hourTrades >= 10 && trailingPF(hour) < 0.85) lotMult = 0.10;",
        "side_gate": "if (sideTrades >= 30 && trailingPF(side,60) < 0.90) lotMult = 0.25;",
        "vol_target": "lotMult = clamp(medianVol / rollingVol30, 0.40, 1.40);",
        "hybrid_guard": "lotMult = clamp(ecMaMult * streakMult * volMult, 0.20, 1.35);",
    }
    return out_rets, round(active_pct, 1), rule_map.get(policy_id, "")


def _aggregate_periods(
    dates: list[str],
    rets: list[float],
    use_blocks: bool,
    n_blocks: int = 12,
) -> tuple[list[str], list[list[float]], float]:
    n = len(rets)
    if not use_blocks:
        p_keys = sorted({d[:7] for d in dates})
        k_idx = {k: i for i, k in enumerate(p_keys)}
        buckets: list[list[float]] = [[] for _ in p_keys]
        for d, r in zip(dates, rets):
            buckets[k_idx[d[:7]]].append(r)
        return p_keys, buckets, 12.0
    nb = max(4, min(n_blocks, n // 5))
    b_size = max(1, math.ceil(n / float(nb)))
    p_keys = []
    buckets = []
    for s in range(0, n, b_size):
        seg = rets[s : s + b_size]
        if not seg:
            continue
        p_keys.append(f"B{len(p_keys)+1:02d}")
        buckets.append(seg)
    return p_keys, buckets, float(len(p_keys))


def _buckets_to_period_rets(buckets: list[list[float]]) -> list[float]:
    return [_compounded_ret(b) for b in buckets]


# ---------------------------------------------------------------------------
# Multi-Asset Portfolio Causal Candidates (Monthly/Block Return Matrix)
# ---------------------------------------------------------------------------
def _build_multi_asset_candidates(
    period_keys: list[str],
    asset_symbols: list[str],
    asset_period_rets: list[list[float]],
) -> tuple[list[dict[str, Any]], list[list[float]]]:
    m_assets = len(asset_symbols)
    t_len = len(period_keys)

    def _w_row(w: list[float], t: int) -> float:
        return sum(w[a] * asset_period_rets[a][t] for a in range(m_assets))

    # C0: Static Equal Weight
    eq_w = [1.0 / m_assets] * m_assets
    c0 = [_w_row(eq_w, t) for t in range(t_len)]

    # C1: Causal Trailing Inverse-Volatility
    c1: list[float] = []
    # C2: Causal Trailing ERC Risk-Parity
    c2: list[float] = []
    # C3: Causal Trailing Positive-Sharpe Tilt
    c3: list[float] = []
    # C4: Causal Top N-1 Subset (drop worst trailing asset)
    c4: list[float] = []
    # C5: ERC + Equity-Curve MA Half-Risk
    c5: list[float] = []
    # C6: ERC + Causal Volatility-Target
    c6: list[float] = []

    eq_c5 = 1.0
    hist_c5: list[float] = [1.0]
    erc_hist: list[float] = []
    vol_med = 0.0

    for t in range(t_len):
        w_start = max(0, t - 12)
        if t < 3:
            w_iv = list(eq_w)
            w_erc = list(eq_w)
            w_sr = list(eq_w)
            w_top = list(eq_w)
        else:
            vols = []
            srs = []
            r_win = [asset_period_rets[a][w_start:t] for a in range(m_assets)]
            for a in range(m_assets):
                mu_a, sd_a = _mean_std(r_win[a])
                vols.append(max(sd_a, 1e-4))
                srs.append((mu_a / sd_a) if sd_a > 1e-6 else 0.0)
            iv = [1.0 / v for v in vols]
            siv = sum(iv) or 1.0
            w_iv = [x / siv for x in iv]

            # Build trailing covariance matrix for ERC
            means = [sum(r_win[a]) / len(r_win[a]) for a in range(m_assets)]
            cov = [[0.0] * m_assets for _ in range(m_assets)]
            dn = max(len(r_win[0]) - 1, 1)
            for i in range(m_assets):
                for j in range(i, m_assets):
                    cv = sum((r_win[i][k] - means[i]) * (r_win[j][k] - means[j]) for k in range(len(r_win[0]))) / float(dn)
                    cov[i][j] = cov[j][i] = cv
            w_erc = mra._solve_erc_weights(cov)

            # Positive-Sharpe tilt (floored at 0.10)
            pos = [max(0.10, s + 0.15) for s in srs]
            sp = sum(pos) or 1.0
            w_sr = [x / sp for x in pos]

            # Drop single worst trailing asset
            n_keep = max(1, m_assets - 1)
            keep_idx = set(sorted(range(m_assets), key=lambda a: srs[a], reverse=True)[:n_keep])
            w_top = [(1.0 / n_keep if a in keep_idx else 0.0) for a in range(m_assets)]

        r_iv = _w_row(w_iv, t)
        r_erc = _w_row(w_erc, t)
        r_sr = _w_row(w_sr, t)
        r_top = _w_row(w_top, t)
        c1.append(r_iv)
        c2.append(r_erc)
        c3.append(r_sr)
        c4.append(r_top)

        m_ec = 0.50 if (len(hist_c5) >= 6 and eq_c5 < sum(hist_c5[-6:]) / 6.0) else 1.0
        r_c5 = max(-0.999, r_erc * m_ec)
        c5.append(r_c5)
        eq_c5 = max(0.0, eq_c5 * (1.0 + r_c5))
        hist_c5.append(eq_c5)

        if len(erc_hist) >= 6:
            _, sd_p = _mean_std(erc_hist[-6:])
            if vol_med <= 1e-9:
                vol_med = max(sd_p, 1e-4)
            else:
                vol_med = 0.95 * vol_med + 0.05 * max(sd_p, 1e-4)
            m_vt = max(0.45, min(1.30, vol_med / max(sd_p, 1e-4)))
        else:
            m_vt = 1.0
        c6.append(max(-0.999, r_erc * m_vt))
        erc_hist.append(r_erc)

    specs = [
        {"id": "static_equal", "label": "Static Equal Weight (1/N)", "rule": "Equal sleeve allocation across all enabled bots", "active_pct": 100.0},
        {"id": "inv_vol", "label": "Causal Inverse-Vol", "rule": "w_i proportional to 1 / trailing_12m_vol(i)", "active_pct": 100.0},
        {"id": "erc_rp", "label": "Causal Risk-Parity (ERC)", "rule": "Spinu ERC weights on trailing 12m covariance", "active_pct": 100.0},
        {"id": "sharpe_tilt", "label": "Causal Sharpe-Tilt", "rule": "Tilt weights toward positive trailing 12m Sharpe", "active_pct": 100.0},
        {"id": "best_subset", "label": "Drop-Worst-Bot (Top N-1)", "rule": "Pause lowest trailing Sharpe asset each period", "active_pct": round((m_assets - 1) / float(m_assets) * 100.0, 1)},
        {"id": "ec_ma_port", "label": "ERC + Equity-Curve MA Half", "rule": "ERC + lotMult=0.50 when Port Eq < 6M SMA", "active_pct": 100.0},
        {"id": "vol_target_port", "label": "ERC + Vol-Target Scaling", "rule": "ERC + clamp(medianVol/rollVol6m, 0.45, 1.30)", "active_pct": 100.0},
    ]
    return specs, [c0, c1, c2, c3, c4, c5, c6]


# ---------------------------------------------------------------------------
# Walk-Forward Cadence Engine (Static vs 1M / 3M / 6M / 1Y / 3Y / 5Y)
# ---------------------------------------------------------------------------
def _run_cadence_comparison(
    period_keys: list[str],
    cand_specs: list[dict[str, Any]],
    cand_period_rets: list[list[float]],
    periods_per_year: float,
    train_months: int,
    objective: str,
    hysteresis: float,
    switch_cost_bps: float,
    n_boot: int,
) -> dict[str, Any]:
    n_p = len(period_keys)
    k_cands = len(cand_period_rets)
    if train_months <= 0:
        eff_train = 0
        eval_idx = min(6, max(3, n_p // 3))
    else:
        eff_train = min(int(train_months), max(3, n_p // 3))
        eval_idx = max(eff_train, min(6, max(3, n_p // 3)))
    if n_p - eval_idx < 4:
        eval_idx = max(2, n_p - 4)
    eval_dates = period_keys[eval_idx:]
    n_eval = len(eval_dates)
    sw_cost = max(0.0, float(switch_cost_bps or 0.0)) / 10000.0
    hyst = max(0.0, float(hysteresis if hysteresis is not None else 0.08))

    # Candidate evaluation matrix over eval window for CSCV PBO
    cand_eval_mat = [r[eval_idx:] for r in cand_period_rets]
    cscv_pbo_pct, cscv_logit_med, cscv_splits = _compute_cscv_pbo(cand_eval_mat, max_blocks=8)

    static_eval = cand_eval_mat[0]
    static_st = _period_stats(static_eval, periods_per_year)
    static_is = _period_stats(cand_period_rets[0][:eval_idx], periods_per_year) if eval_idx >= 3 else static_st

    # Candidate leaderboard (strictly over eval window for fair comparison vs WF)
    cand_board = []
    for k, sp in enumerate(cand_specs):
        st_k = _period_stats(cand_eval_mat[k], periods_per_year)
        dsr_k, _, _ = _compute_dsr_period(st_k["sharpe"], n_eval, st_k["skew"], st_k["kurt_ex"], k_cands, periods_per_year)
        cand_board.append({
            "id": sp["id"],
            "label": sp["label"],
            "rule": sp["rule"],
            "active_pct": sp["active_pct"],
            "total_ret_pct": round(st_k["total_ret_pct"], 2),
            "cagr_pct": round(st_k["cagr_pct"], 2),
            "sharpe": round(st_k["sharpe"], 2),
            "sortino": round(st_k["sortino"], 2),
            "calmar": round(st_k["calmar"], 2),
            "max_dd_pct": round(st_k["max_dd_pct"], 2),
            "pf": round(st_k["pf"], 2),
            "dsr_pct": dsr_k,
            "delta_sharpe": round(st_k["sharpe"] - static_st["sharpe"], 2),
        })
    cand_board.sort(key=lambda r: (r["sharpe"], -abs(r["max_dd_pct"])), reverse=True)

    rows: list[dict[str, Any]] = []
    nav_curves: dict[str, list[float]] = {}
    dd_curves: dict[str, list[float]] = {}
    windows_by_cad: dict[str, list[dict[str, Any]]] = {}

    for cid, step_m, label in _CADENCE_SPECS:
        if step_m == 0:
            eq = 100.0
            pk = 100.0
            navs, dds = [], []
            for rv in static_eval:
                eq = max(0.0, eq * (1.0 + max(-0.999, rv)))
                if eq > pk:
                    pk = eq
                navs.append(round(eq, 2))
                dds.append(round(max(-100.0, (eq / pk - 1.0) * 100.0) if pk > 0 else -100.0, 2))
            nav_curves[cid] = navs
            dd_curves[cid] = dds
            wfe = round(max(-100.0, min(200.0, (static_st["sharpe"] / max(static_is["sharpe"], 0.15)) * 100.0)), 1)
            dsr, luck, sr0 = _compute_dsr_period(static_st["sharpe"], n_eval, static_st["skew"], static_st["kurt_ex"], k_cands, periods_per_year)
            ev = _compute_evalue_process(static_eval, eval_dates, periods_per_year=periods_per_year)
            reg_pct, reg_pos, reg_tot = _regime_consistency(static_eval)
            row: dict[str, Any] = {
                "id": cid,
                "label": label,
                "step_periods": 0,
                "status": "ACTIVE",
                "cagr_pct": round(static_st["cagr_pct"], 2),
                "total_ret_pct": round(static_st["total_ret_pct"], 2),
                "vol_pct": round(static_st["vol_pct"], 2),
                "sharpe": round(static_st["sharpe"], 2),
                "delta_sharpe": 0.0,
                "sortino": round(static_st["sortino"], 2),
                "calmar": round(static_st["calmar"], 2),
                "max_dd_pct": round(static_st["max_dd_pct"], 2),
                "delta_mdd_pct": 0.0,
                "upi": round(static_st["upi"], 2),
                "pf": round(static_st["pf"], 2),
                "n_reopts": 0,
                "n_switches": 0,
                "beat_static_pct": None,
                "train_sr_avg": round(static_is["sharpe"], 2),
                "fwd_sr_realized": round(static_st["sharpe"], 2),
                "wfe_pct": wfe,
                "emp_pbo_pct": None,
                "cscv_pbo_pct": cscv_pbo_pct,
                "cscv_logit_med": cscv_logit_med,
                "is_oos_rank_corr": None,
                "dsr_pct": dsr,
                "luck_risk_pct": luck,
                "sr0_ann": sr0,
                "e_val_sup": ev["e_safe_t_sup"],
                "p_any": ev["p_any"],
                "n_eff_trials": k_cands,
                "cost_stress_2x_sr": round(static_st["sharpe"], 2),
                "fee_drag_pct": 0.0,
                "regime_pos_pct": reg_pct,
                "regime_blocks": f"{reg_pos}/{reg_tot}",
                "boot_p_beat_static_pct": 50.0,
                "boot_p_val": 1.0,
                "boot_p5_delta_sr": 0.0,
                "boot_p50_delta_sr": 0.0,
            }
            sc, gr, ov, pillars = _score_wf_robustness(row, is_static=True)
            row["wf_rob_score"] = sc
            row["wf_rob_grade"] = gr
            row["overfit_verdict"] = ov
            row["pillars"] = pillars
            rows.append(row)
            windows_by_cad[cid] = []
            continue

        if step_m > n_eval:
            rows.append({
                "id": cid,
                "label": label,
                "step_periods": step_m,
                "status": "INSUFFICIENT_SPAN",
                "n_reopts": 0,
                "n_switches": 0,
                "wf_rob_score": 0.0,
                "wf_rob_grade": "-",
                "overfit_verdict": "INSUFFICIENT_SPAN",
            })
            continue

        cur_k = 0
        cad_eval: list[float] = []
        cad_eval_2x: list[float] = []
        wins: list[dict[str, Any]] = []
        n_reopts = 0
        n_switches = 0
        sw_beat = 0
        all_beat = 0
        pbo_fail = 0
        rank_corrs: list[float] = []
        train_srs: list[float] = []

        for t in range(eval_idx, n_p, step_m):
            t_end = min(n_p, t + step_m)
            t_start = 0 if eff_train <= 0 else max(0, t - eff_train)
            scores = []
            tr_srs = []
            for k in range(k_cands):
                ks = _period_stats(cand_period_rets[k][t_start:t], periods_per_year)
                scores.append(_score_objective(ks, objective))
                tr_srs.append(ks["sharpe"])
            best_k = max(range(k_cands), key=lambda k: scores[k])
            switched = False
            prev_k = cur_k
            if best_k != cur_k and scores[best_k] >= scores[cur_k] + hyst:
                cur_k = best_k
                switched = True
                n_switches += 1
            n_reopts += 1
            train_srs.append(tr_srs[cur_k])

            # Forward outcomes for ALL candidates to measure empirical PBO & Spearman rank persistence
            all_fwd = [_compounded_ret(cand_period_rets[k][t:t_end]) for k in range(k_cands)]
            if k_cands >= 3:
                rank_corrs.append(_spearman_rank_corr(scores, all_fwd))
                rank_best_is = 1 + sum(1 for k in range(k_cands) if all_fwd[k] > all_fwd[best_k])
                if rank_best_is > (k_cands * 0.5):
                    pbo_fail += 1

            f_rs = []
            f_st = []
            for i in range(t, t_end):
                raw_v = cand_period_rets[cur_k][i]
                f_rs.append(max(-0.999, raw_v - (sw_cost if (i == t and switched) else 0.0)))
                f_st.append(cand_period_rets[0][i])
                cad_eval.append(f_rs[-1])
                cad_eval_2x.append(max(-0.999, raw_v - (2.0 * sw_cost if (i == t and switched) else 0.0)))
            fwd_pct = _compounded_ret(f_rs) * 100.0
            st_pct = _compounded_ret(f_st) * 100.0
            alpha_pct = fwd_pct - st_pct
            beat = alpha_pct > 0.01
            if beat:
                all_beat += 1
            if switched and beat:
                sw_beat += 1
            wins.append({
                "reopt_date": period_keys[t],
                "fwd_end_date": period_keys[t_end - 1],
                "periods": t_end - t,
                "switched": switched,
                "from_cand": cand_specs[prev_k]["id"],
                "to_cand": cand_specs[cur_k]["id"],
                "to_label": cand_specs[cur_k]["label"],
                "train_sr": round(tr_srs[cur_k], 2),
                "fwd_ret_pct": round(fwd_pct, 2),
                "static_ret_pct": round(st_pct, 2),
                "alpha_pct": round(alpha_pct, 2),
                "beat_static": beat,
            })

        eq = 100.0
        pk = 100.0
        navs, dds = [], []
        for rv in cad_eval:
            eq = max(0.0, eq * (1.0 + max(-0.999, rv)))
            if eq > pk:
                pk = eq
            navs.append(round(eq, 2))
            dds.append(round(max(-100.0, (eq / pk - 1.0) * 100.0) if pk > 0 else -100.0, 2))
        nav_curves[cid] = navs
        dd_curves[cid] = dds

        st_c = _period_stats(cad_eval, periods_per_year)
        st_2x = _period_stats(cad_eval_2x, periods_per_year)
        avg_tr_sr = sum(train_srs) / max(len(train_srs), 1)
        wfe = round(max(-100.0, min(200.0, (st_c["sharpe"] / max(avg_tr_sr, 0.15)) * 100.0)), 1)
        emp_pbo = round((pbo_fail / float(n_reopts)) * 100.0, 1) if (n_reopts > 0 and k_cands >= 3) else 0.0
        mean_rc = round(sum(rank_corrs) / len(rank_corrs), 3) if rank_corrs else 0.0
        n_eff = round(k_cands * (1.0 + 0.35 * n_reopts), 1)
        dsr, luck, sr0 = _compute_dsr_period(st_c["sharpe"], n_eval, st_c["skew"], st_c["kurt_ex"], n_eff, periods_per_year)
        ev = _compute_evalue_process(cad_eval, eval_dates, periods_per_year=periods_per_year)
        boot = _paired_block_bootstrap(cad_eval, static_eval, periods_per_year=periods_per_year, n_boot=n_boot, is_static=False)
        reg_pct, reg_pos, reg_tot = _regime_consistency(cad_eval)
        fee_drag = round(n_switches * sw_cost * 100.0, 2)

        row = {
            "id": cid,
            "label": label,
            "step_periods": step_m,
            "status": "ACTIVE",
            "cagr_pct": round(st_c["cagr_pct"], 2),
            "total_ret_pct": round(st_c["total_ret_pct"], 2),
            "vol_pct": round(st_c["vol_pct"], 2),
            "sharpe": round(st_c["sharpe"], 2),
            "delta_sharpe": round(st_c["sharpe"] - static_st["sharpe"], 2),
            "sortino": round(st_c["sortino"], 2),
            "calmar": round(st_c["calmar"], 2),
            "max_dd_pct": round(st_c["max_dd_pct"], 2),
            "delta_mdd_pct": round(abs(static_st["max_dd_pct"]) - abs(st_c["max_dd_pct"]), 2),
            "upi": round(st_c["upi"], 2),
            "pf": round(st_c["pf"], 2),
            "n_reopts": n_reopts,
            "n_switches": n_switches,
            "beat_static_pct": round((sw_beat / float(n_switches) * 100.0) if n_switches > 0 else (all_beat / float(max(n_reopts, 1)) * 100.0), 1),
            "train_sr_avg": round(avg_tr_sr, 2),
            "fwd_sr_realized": round(st_c["sharpe"], 2),
            "wfe_pct": wfe,
            "emp_pbo_pct": emp_pbo,
            "cscv_pbo_pct": cscv_pbo_pct,
            "cscv_logit_med": cscv_logit_med,
            "is_oos_rank_corr": mean_rc,
            "dsr_pct": dsr,
            "luck_risk_pct": luck,
            "sr0_ann": sr0,
            "e_val_sup": ev["e_safe_t_sup"],
            "p_any": ev["p_any"],
            "n_eff_trials": n_eff,
            "cost_stress_2x_sr": round(st_2x["sharpe"], 2),
            "fee_drag_pct": fee_drag,
            "regime_pos_pct": reg_pct,
            "regime_blocks": f"{reg_pos}/{reg_tot}",
            **boot,
        }
        sc, gr, ov, pillars = _score_wf_robustness(row, is_static=False)
        row["wf_rob_score"] = sc
        row["wf_rob_grade"] = gr
        row["overfit_verdict"] = ov
        row["pillars"] = pillars
        rows.append(row)
        windows_by_cad[cid] = wins

    return {
        "eval_dates": eval_dates,
        "eval_idx": eval_idx,
        "eff_train_periods": eff_train,
        "n_eval_periods": n_eval,
        "cscv_pbo_pct": cscv_pbo_pct,
        "cscv_logit_med": cscv_logit_med,
        "cscv_splits": cscv_splits,
        "cadence_rows": rows,
        "nav_curves": nav_curves,
        "dd_curves": dd_curves,
        "windows_by_cadence": windows_by_cad,
        "candidates_board": cand_board,
    }


# ---------------------------------------------------------------------------
# Public Entry Point (Single MT5 Report OR Multi-Asset Basket)
# ---------------------------------------------------------------------------
def _make_mql5_guardrail_snippet(action: str, rec_label: str, toxic_hours: list[int], best_policy_id: str) -> str:
    hrs_str = ",".join(str(h) for h in toxic_hours[:8]) if toxic_hours else ""
    lines = [
        f"// AlphaVault Recovery Recipe — {action} ({rec_label})",
        "input bool   InpUseEcMaHalf    = " + ("true;" if best_policy_id in ("ec_ma_half", "hybrid_guard", "ec_ma_port") else "false;"),
        "input int    InpMaxLossStreak  = " + ("3;" if best_policy_id in ("streak_brake", "hybrid_guard") else "5;"),
        "input double InpStreakLotMult  = 0.50;",
        "input bool   InpUseVolTarget   = " + ("true;" if best_policy_id in ("vol_target", "hybrid_guard", "vol_target_port") else "false;"),
        f"input string InpSkipHours      = \"{hrs_str}\"; // server close hours PF<0.85",
        "",
        "double CalcLotMult(double eq, double eqSma25, int lossStreak, double volRatio) {",
        "   double m = 1.0;",
        "   if (InpUseEcMaHalf && eq < eqSma25) m *= 0.50;",
        "   if (lossStreak >= InpMaxLossStreak) m *= InpStreakLotMult;",
        "   if (InpUseVolTarget) m *= MathMax(0.45, MathMin(1.30, volRatio));",
        "   return MathMax(0.20, MathMin(1.35, m));",
        "}",
    ]
    return "\n".join(lines)


def run_mt5_alpha_recovery_lab(
    raw_bytes: bytes | None = None,
    filename: str = "report.xlsx",
    demo: bool = False,
    demo_multi: bool = False,
    assets: list[dict[str, Any]] | None = None,
    shared_capital: float = 10000.0,
    combine_mode: str = "auto",
    weight_scheme: str = "custom",
    overlap_only: bool = False,
    leverage: float = 200.0,
    train_months: int = 24,
    objective: str = "sharpe_dd",
    hysteresis: float = 0.08,
    switch_cost_bps: float = 10.0,
    n_boot: int = 300,
    extra_cost_per_lot: float = 0.0,
) -> dict[str, Any]:
    """Run complete MT5 Alpha Recovery Center & Walk-Forward Cadence Lab."""
    xcost = float(extra_cost_per_lot or 0.0)
    is_multi = bool(demo_multi or (assets and len([a for a in assets if a.get("enabled", True) is not False and (a.get("trades") or [])]) >= 2))

    if is_multi:
        use_assets = assets if assets else mra.build_demo_multi_asset_entries()
        enabled = [a for a in use_assets if a.get("enabled", True) is not False and (a.get("trades") or [])][:10]
        if len(enabled) < 2:
            raise ValueError("โหมดพอร์ตรวมต้องมีอย่างน้อย 2 สินทรัพย์")
        port_res = mra.analyze_multi_asset_portfolio(
            assets=enabled,
            shared_capital=shared_capital,
            combine_mode=combine_mode,
            weight_scheme=weight_scheme,
            overlap_only=overlap_only,
            leverage=leverage,
            n_trials=20,
            mc_paths=400,
            extra_cost_per_lot=xcost,
            is_demo=bool(demo_multi),
        )
        # Reconstruct combined chronological trades & asset period returns
        all_dates_set: set[str] = set()
        asset_syms = [str(a.get("symbol") or f"A{i+1}").upper() for i, a in enumerate(enabled)]
        asset_daily_maps: list[dict[str, float]] = []
        for a in enabled:
            dm: dict[str, float] = defaultdict(float)
            for tr in a.get("trades") or []:
                ds = str(tr.get("c") or "")[:10]
                if ds:
                    all_dates_set.add(ds)
                    dm[ds] += max(-0.99, float(tr.get("r") or 0.0))
            asset_daily_maps.append(dict(dm))
        all_dates = sorted(all_dates_set)
        all_months = sorted({d[:7] for d in all_dates})
        use_blocks = len(all_months) < 6
        if use_blocks:
            nb = max(4, min(12, len(all_dates) // 5))
            b_sz = max(1, math.ceil(len(all_dates) / float(nb)))
            period_keys = [f"B{i+1:02d}" for i in range(0, len(all_dates), b_sz)]
            periods_per_year = float(len(period_keys))
            asset_period_rets = []
            for dm in asset_daily_maps:
                pr = [_compounded_ret([dm.get(d, 0.0) for d in all_dates[i : i + b_sz]]) for i in range(0, len(all_dates), b_sz)]
                asset_period_rets.append(pr)
        else:
            period_keys = all_months
            periods_per_year = 12.0
            asset_period_rets = []
            for dm in asset_daily_maps:
                by_m: dict[str, list[float]] = defaultdict(list)
                for d in all_dates:
                    by_m[d[:7]].append(dm.get(d, 0.0))
                asset_period_rets.append([_compounded_ret(by_m[mk]) for mk in period_keys])

        cand_specs, cand_period_rets = _build_multi_asset_candidates(period_keys, asset_syms, asset_period_rets)
        base_rets_series = cand_period_rets[0]
        base_dates_series = period_keys
        trades_for_forensics = []
        base_trade_rets = base_rets_series
        for i, mk in enumerate(period_keys):
            trades_for_forensics.append({
                "close_dt": datetime(int(mk[:4]), int(mk[5:7]), 1, 12, 0) if not use_blocks else datetime(2025, 1, 1 + min(i, 27), 12, 0),
                "side": "BUY",
                "close_time": mk,
            })
        is_compounding = True
        mode_label = f"MULTI_ASSET ({len(enabled)} bots)"
        target_name = f"Multi-Asset Portfolio ({' + '.join(asset_syms)})"
        max_dd_base = float(port_res["metrics"]["max_dd_pct"])
        max_cl = int(port_res["metrics"]["max_consec_losses"])
        runs_z = float(port_res["metrics"]["runs_z"])
        worst_loss_eq_pct = float(port_res["metrics"].get("largest_loss_equity_pct") or abs(min(base_rets_series)) * 100.0)
        cadence_unit = "blocks" if use_blocks else "months"
        ann_for_decay = periods_per_year
    else:
        if demo:
            raw_b = mra.build_demo_mt5_xlsx_bytes(thai=False)
            fname = "AlphaVault_Demo_XAUUSD_H2.xlsx"
        else:
            if not raw_bytes:
                raise ValueError("กรุณาอัปโหลดไฟล์รายงาน MT5 หรือเลือกโหมดตัวอย่างก่อนครับ")
            raw_b = raw_bytes
            fname = filename
        rows, _ = mra._parse_any_rows(raw_b, fname)
        meta = mra._extract_metadata(rows)
        trades, init_dep, _ = mra._extract_trades(rows, meta)
        n_tr = len(trades)
        adj_pnls = [t["net_pnl"] - xcost * t["volume"] for t in trades]
        bals = [init_dep]
        cb = init_dep
        pk = init_dep
        max_dd_base = 0.0
        for p in adj_pnls:
            cb += p
            bals.append(cb)
            if cb > pk:
                pk = cb
            elif pk > 0:
                d = max(-100.0, (cb / pk - 1.0) * 100.0)
                if d < max_dd_base:
                    max_dd_base = d
        vols = sorted([t["volume"] for t in trades if t["volume"] > 0]) or [0.0]
        lot_ratio = (vols[-1] / vols[0]) if vols[0] > 0 else 1.0
        lot_bal_corr = mra._pearson_corr([t["volume"] for t in trades], bals[:-1])
        is_compounding = (lot_ratio >= 2.0 and lot_bal_corr >= 0.45) or (lot_ratio >= 2.0) or (bals[-1] / max(init_dep, 1.0) >= 3.0)
        trade_rets = [
            max(-0.9999, adj_pnls[i] / max(bals[i], 1.0)) if is_compounding else max(-0.9999, adj_pnls[i] / max(init_dep, 1.0))
            for i in range(n_tr)
        ]
        t_dates = [t["close_dt"].strftime("%Y-%m-%d") for t in trades]
        n_months_raw = len({d[:7] for d in t_dates})
        use_blocks = n_months_raw < 6
        cadence_unit = "blocks" if use_blocks else "months"

        overlay_defs = [
            ("static", "Static Raw EA (Baseline)"),
            ("ec_ma_half", "Equity-Curve MA (0.5×)"),
            ("ec_pause", "Equity-Curve Circuit Breaker"),
            ("streak_brake", "Loss-Streak Anti-Tilt Brake"),
            ("session_filter", "Causal Toxic-Hour Filter"),
            ("side_gate", "Causal Long/Short Gate"),
            ("vol_target", "Causal Vol-Target Sizing"),
            ("hybrid_guard", "Hybrid Guardrail (EC+St+VT)"),
        ]
        cand_specs = []
        cand_period_rets = []
        period_keys: list[str] = []
        periods_per_year = 12.0
        for pid, plabel in overlay_defs:
            o_rets, act_pct, rule = _apply_overlay_multipliers(trades, trade_rets, pid)
            pk_list, buckets, ppy = _aggregate_periods(t_dates, o_rets, use_blocks=use_blocks, n_blocks=12)
            if not period_keys:
                period_keys = pk_list
                periods_per_year = ppy
            cand_specs.append({"id": pid, "label": plabel, "rule": rule, "active_pct": act_pct})
            cand_period_rets.append(_buckets_to_period_rets(buckets))

        base_rets_series = trade_rets
        base_dates_series = t_dates
        trades_for_forensics = trades
        base_trade_rets = trade_rets
        max_cl = 0
        cl = 0
        for r in trade_rets:
            if r < 0:
                cl += 1
                if cl > max_cl:
                    max_cl = cl
            elif r > 0:
                cl = 0
        signs = [1 if r > 0 else 0 for r in trade_rets if r != 0]
        n1 = sum(signs)
        n0 = len(signs) - n1
        if n1 > 0 and n0 > 0 and len(signs) >= 6:
            runs = 1 + sum(1 for i in range(1, len(signs)) if signs[i] != signs[i - 1])
            mu_r = (2.0 * n1 * n0) / len(signs) + 1.0
            var_r = (2.0 * n1 * n0 * (2.0 * n1 * n0 - len(signs))) / ((len(signs) ** 2) * (len(signs) - 1.0))
            runs_z = (runs - mu_r) / math.sqrt(max(var_r, 1e-9))
        else:
            runs_z = 0.0
        worst_loss_eq_pct = min(100.0, abs(min(min(trade_rets), 0.0)) * 100.0)
        mode_label = "SINGLE_EA"
        target_name = f"{meta.get('symbol') or 'UNKNOWN'} • {meta.get('expert') or fname}"
        cal_days = max((trades[-1]["close_dt"] - trades[0]["close_dt"]).days, 1)
        ann_for_decay = max(1.0, min(365.0, n_tr / (cal_days / 365.25)))

    # Alpha Decay, CUSUM, E-Value, BOCPD on baseline return stream
    n_b = len(base_rets_series)
    mid_b = max(2, n_b // 2)
    q3_b = max(2, int(n_b * 0.75))
    st_is = _period_stats(base_rets_series[:mid_b], ann_for_decay)
    st_oos = _period_stats(base_rets_series[mid_b:], ann_for_decay)
    st_rec = _period_stats(base_rets_series[q3_b:], ann_for_decay)
    mu_is, sd_is = _mean_std(base_rets_series[:mid_b])
    sd_is = max(sd_is, 1e-5)
    cusum_curve = []
    cs_val = 0.0
    for r in base_rets_series:
        z = (r - mu_is) / sd_is
        cs_val = max(0.0, cs_val - (z + 0.25))
        cusum_curve.append(round(cs_val, 3))
    step_c = max(1, n_b // 160)
    cs_dates_ds = [base_dates_series[i] for i in range(0, n_b, step_c)]
    cs_vals_ds = [cusum_curve[i] for i in range(0, n_b, step_c)]

    e_res = _compute_evalue_process(base_rets_series, base_dates_series, periods_per_year=ann_for_decay)
    bocpd_res = _compute_bocpd_robust(base_rets_series, base_dates_series, hazard_len=max(20, min(100, n_b // 3)), outlier_c=4.0)

    n_breaks = len(bocpd_res.get("confirmed_breaks") or [])
    if st_oos["sharpe"] < 0.20 or st_rec["sharpe"] < 0.0 or cs_val >= 6.0 or e_res["verdict"] == "DECAY_ALERT":
        decay_tier = "RED"
    elif st_oos["sharpe"] < 0.60 * max(st_is["sharpe"], 0.20) or cs_val >= 3.5 or n_breaks >= 2:
        decay_tier = "YELLOW"
    else:
        decay_tier = "GREEN"

    forensics, toxic_hours = _build_forensics(
        trades=trades_for_forensics if not is_multi else [],
        trade_rets=base_trade_rets if not is_multi else [],
        is_sr=st_is["sharpe"],
        oos_sr=st_oos["sharpe"],
        recent_sr=st_rec["sharpe"],
        cusum_cur=cs_val,
        max_cl=max_cl,
        runs_z=runs_z,
        worst_loss_eq_pct=worst_loss_eq_pct,
        max_dd_pct=max_dd_base,
        e_res=e_res,
        bocpd_res=bocpd_res,
    )

    wf = _run_cadence_comparison(
        period_keys=period_keys,
        cand_specs=cand_specs,
        cand_period_rets=cand_period_rets,
        periods_per_year=periods_per_year,
        train_months=train_months,
        objective=objective,
        hysteresis=hysteresis,
        switch_cost_bps=switch_cost_bps,
        n_boot=n_boot,
    )

    # Honest Primary Recommendation (compare Static vs best active WF cadence)
    active_cads = [r for r in wf["cadence_rows"] if r.get("status") == "ACTIVE"]
    static_row = next((r for r in active_cads if r["id"] == "static"), active_cads[0])
    non_static = [r for r in active_cads if r["id"] != "static"]
    qualified = [
        r for r in non_static
        if float(r.get("wf_rob_score") or 0) >= 60.0
        and float(r.get("emp_pbo_pct") or 100) <= 45.0
        and float(r.get("wfe_pct") or 0) >= 45.0
        and float(r.get("delta_sharpe") or -9) > 0.03
        and float(r.get("boot_p_beat_static_pct") or 0) >= 55.0
    ]
    qualified.sort(key=lambda r: (r["wf_rob_score"], r["delta_sharpe"]), reverse=True)
    best_cand = wf["candidates_board"][0] if wf["candidates_board"] else cand_specs[0]

    if qualified:
        win_cad = qualified[0]
        rec_action = "ADOPT_WF_RECOVERY"
        rec_headline = f"แนะนำใช้รอบปรับค่า {win_cad['label']} — ΔSharpe {win_cad['delta_sharpe']:+.2f}, Rob {win_cad['wf_rob_score']}/100 ({win_cad['wf_rob_grade']}), PBO {win_cad['emp_pbo_pct']:.1f}%"
        rec_reason = (
            f"รอบ {win_cad['label']} ผ่านเกณฑ์ต้าน Overfit ครบ (WFE {win_cad['wfe_pct']:.1f}%, "
            f"Emp PBO {win_cad['emp_pbo_pct']:.1f}%, Boot P(Beat Static) {win_cad['boot_p_beat_static_pct']:.1f}%, "
            f"2× Cost SR {win_cad['cost_stress_2x_sr']:.2f}) และลด MaxDD ได้ {win_cad['delta_mdd_pct']:+.1f}%"
        )
        rec_cad_id = win_cad["id"]
    else:
        best_ns = max(non_static, key=lambda r: r.get("wf_rob_score", 0), default=None)
        rec_action = "KEEP_STATIC"
        rec_cad_id = "static"
        if best_cand["id"] != "static" and best_cand["id"] != "static_equal" and best_cand["delta_sharpe"] > 0.05:
            rec_headline = f"ไม่แนะนำสลับค่ารายรอบ — คงระบบ Static แต่พิจารณา Overlay เดี่ยว: {best_cand['label']} (ΔSR {best_cand['delta_sharpe']:+.2f})"
        else:
            rec_headline = "คงพารามิเตอร์เดิม (Static Baseline) — การปรับค่าซ้ำบ่อยยังไม่ชนะอย่างมีนัยสำคัญ"
        if best_ns:
            rec_reason = (
                f"รอบ WF ที่ดีสุดคือ {best_ns['label']} (Rob {best_ns['wf_rob_score']}/100, ΔSR {best_ns['delta_sharpe']:+.2f}, "
                f"Emp PBO {best_ns['emp_pbo_pct']:.1f}%, Boot P={best_ns['boot_p_beat_static_pct']:.1f}%) "
                f"ยังไม่ผ่านเกณฑ์ความปลอดภัยครบทุกข้อ (CSCV PBO ทั้งชุด = {wf['cscv_pbo_pct']:.1f}%)"
            )
        else:
            rec_reason = "ช่วงข้อมูลสั้นเกินไปสำหรับการทดสอบหลายรอบสลับพารามิเตอร์"

    snippet = _make_mql5_guardrail_snippet(rec_action, best_cand["label"], toxic_hours, best_cand["id"])

    return mra._sanitize({
        "mode": mode_label,
        "target_name": target_name,
        "is_compounding": bool(is_compounding),
        "cadence_unit": cadence_unit,
        "n_periods": len(period_keys),
        "period_range": f"{period_keys[0]} -> {period_keys[-1]}" if period_keys else "-",
        "params": {
            "train_months": int(train_months),
            "eff_train_periods": wf["eff_train_periods"],
            "objective": objective,
            "hysteresis": round(float(hysteresis), 3),
            "switch_cost_bps": round(float(switch_cost_bps), 1),
            "n_boot": int(n_boot),
        },
        "decay": {
            "tier": decay_tier,
            "is_sharpe": round(st_is["sharpe"], 2),
            "oos_sharpe": round(st_oos["sharpe"], 2),
            "recent_sharpe": round(st_rec["sharpe"], 2),
            "cusum_current": round(cs_val, 2),
            "cusum_dates": cs_dates_ds,
            "cusum_curve": cs_vals_ds,
            "e_value": e_res,
            "bocpd": bocpd_res,
            "toxic_hours": toxic_hours,
            "forensics": forensics,
        },
        "recommendation": {
            "action": rec_action,
            "recommended_cadence": rec_cad_id,
            "best_candidate": best_cand["id"],
            "best_candidate_label": best_cand["label"],
            "headline": rec_headline,
            "reason": rec_reason,
            "mql5_snippet": snippet,
            "static_rob_score": static_row["wf_rob_score"],
            "static_rob_grade": static_row["wf_rob_grade"],
        },
        "wf_lab": wf,
    })
