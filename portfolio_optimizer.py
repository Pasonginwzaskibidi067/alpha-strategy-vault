"""Multi-Strategy Portfolio Optimizer: López de Prado HRP, Fractional Kelly & Carver IDM."""

import math
from typing import Any, Optional

import numpy as np
import pandas as pd
from scipy.cluster.hierarchy import leaves_list, linkage
from scipy.spatial.distance import squareform

import database as db
from config import BENCHMARK_TICKER, DEFAULT_COST_BPS, DEFAULT_EVAL_START, DEFAULT_OOS_START, RISK_FREE_TICKER
from external_feeds import compute_factor_attribution
from metrics import (
    TRADING_DAYS,
    compute_equity_and_drawdown,
    compute_monthly_matrix,
    compute_period_metrics,
    sanitize_json,
)
import risk_overlays
from strategies import STRATEGIES, _month_end_mask, run_custom_template


def _clean_corr_and_cov(returns_df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Compute sanitized correlation and annualized covariance matrices."""
    clean = returns_df.dropna(how="all").fillna(0.0)
    cols = list(clean.columns)
    cov = clean.cov(ddof=1).fillna(0.0) * TRADING_DAYS
    # Ensure positive diagonal variance floor so inverse-variance never divides by zero
    for c in cols:
        if cov.loc[c, c] <= 1e-10 or not np.isfinite(cov.loc[c, c]):
            cov.loc[c, c] = 1e-6

    corr = clean.corr().fillna(0.0)
    corr_vals = np.clip(corr.values.astype(float), -1.0, 1.0)
    corr_vals = 0.5 * (corr_vals + corr_vals.T)
    np.fill_diagonal(corr_vals, 1.0)
    corr = pd.DataFrame(corr_vals, index=cols, columns=cols)
    return corr, cov


def _get_cluster_var(cov: pd.DataFrame, cluster_items: list[str]) -> float:
    """Inverse-variance portfolio variance of a cluster (López de Prado 2016)."""
    sub_cov = cov.loc[cluster_items, cluster_items].values.astype(float)
    diag = np.maximum(np.diag(sub_cov), 1e-12)
    ivp = 1.0 / diag
    ivp_sum = float(ivp.sum())
    ivp = ivp / ivp_sum if ivp_sum > 0.0 else np.full(len(cluster_items), 1.0 / len(cluster_items))
    return float(max(ivp @ sub_cov @ ivp, 1e-14))


def compute_hrp_weights(returns_df: pd.DataFrame, linkage_method: str = "single") -> dict[str, Any]:
    """Exact López de Prado (2016) Hierarchical Risk Parity (HRP).

    Steps:
      1. Correlation distance matrix: d_ij = sqrt((1 - rho_ij) / 2)
      2. Hierarchical clustering via scipy.cluster.hierarchy.linkage
      3. Quasi-diagonalization via leaves_list
      4. Recursive bisection using inverse-variance cluster allocation:
         alpha = 1 - V_left / (V_left + V_right)
    """
    if returns_df is None or returns_df.empty or len(returns_df.columns) == 0:
        raise ValueError("returns_df must have at least one strategy column")

    cols = list(returns_df.columns)
    k = len(cols)
    if k == 1:
        return sanitize_json(
            {
                "weights": {cols[0]: 1.0},
                "order": [cols[0]],
                "corr_matrix": [[1.0]],
            }
        )

    corr, cov = _clean_corr_and_cov(returns_df)

    # 1. Correlation distance matrix
    dist = np.sqrt(np.clip((1.0 - corr.values) / 2.0, 0.0, 1.0))
    dist = 0.5 * (dist + dist.T)
    np.fill_diagonal(dist, 0.0)

    # 2 & 3. Hierarchical clustering & Quasi-Diagonalization leaf ordering
    if k == 2:
        order = list(cols)
    else:
        condensed = squareform(dist, checks=False)
        link = linkage(condensed, method=linkage_method)
        leaf_indices = leaves_list(link)
        order = [cols[int(idx)] for idx in leaf_indices]

    # 4. Recursive Bisection using Inverse-Variance Cluster Variance
    weights = pd.Series(1.0, index=order, dtype=float)
    clusters: list[list[str]] = [order]

    while clusters:
        next_clusters: list[list[str]] = []
        for cluster in clusters:
            if len(cluster) <= 1:
                continue
            mid = len(cluster) // 2
            left = cluster[:mid]
            right = cluster[mid:]

            v_left = _get_cluster_var(cov, left)
            v_right = _get_cluster_var(cov, right)
            denom = v_left + v_right
            alpha = 1.0 - (v_left / denom) if denom > 1e-18 else 0.5

            weights[left] *= alpha
            weights[right] *= (1.0 - alpha)

            if len(left) > 1:
                next_clusters.append(left)
            if len(right) > 1:
                next_clusters.append(right)
        clusters = next_clusters

    weights = weights.clip(lower=0.0)
    w_sum = float(weights.sum())
    if w_sum > 0.0:
        weights = weights / w_sum
    else:
        weights[:] = 1.0 / k

    corr_ordered = corr.loc[order, order]
    corr_matrix = [
        [round(float(corr_ordered.iloc[r, c]), 4) for c in range(k)]
        for r in range(k)
    ]

    return sanitize_json(
        {
            "weights": {c: round(float(weights[c]), 6) for c in order},
            "order": order,
            "corr_matrix": corr_matrix,
        }
    )


def compute_diversification_multiplier(
    returns_df: pd.DataFrame,
    weights: dict[str, float],
    cap: float = 2.5,
) -> float:
    """Robert Carver Instrument/Strategy Diversification Multiplier: IDM = 1 / sqrt(w^T R w)."""
    cols = [c for c in returns_df.columns if c in weights]
    if len(cols) <= 1:
        return 1.0

    corr, _ = _clean_corr_and_cov(returns_df[cols])
    w_vec = np.array([max(float(weights[c]), 0.0) for c in cols], dtype=float)
    w_sum = float(w_vec.sum())
    if w_sum <= 1e-12:
        return 1.0
    w_vec = w_vec / w_sum

    quad = float(w_vec @ corr.values @ w_vec)
    if quad <= 1e-12 or not np.isfinite(quad):
        return 1.0
    idm = 1.0 / math.sqrt(quad)
    return float(np.clip(idm, 1.0, cap))


def compute_fractional_kelly(
    daily_ret: pd.Series,
    rf_ret: Optional[pd.Series] = None,
    target_vol_cap: float = 0.20,
    diversification_multiplier: float = 1.0,
) -> dict[str, Any]:
    """Compute Full/Half/Quarter Kelly leverage, higher-moment risk diagnostics & Carver IDM."""
    ret = daily_ret.dropna().astype(float)
    idm = float(np.clip(diversification_multiplier, 1.0, 2.5))

    if len(ret) < 20:
        return sanitize_json(
            {
                "full_kelly": 0.0,
                "half_kelly": 0.0,
                "quarter_kelly": 0.0,
                "skewness": 0.0,
                "excess_kurtosis": 0.0,
                "recommended_kelly_fraction": 0.25,
                "recommended_leverage": 0.0,
                "recommended_target_vol_pct": 0.0,
                "target_vol_cap_pct": round(target_vol_cap * 100.0, 2),
                "diversification_multiplier": round(idm, 3),
                "ann_excess_return_pct": 0.0,
                "ann_vol_pct": 0.0,
                "recommendation_th": "ข้อมูลไม่เพียงพอสำหรับคำนวณ Fractional Kelly",
            }
        )

    if rf_ret is not None:
        rf_aligned = rf_ret.reindex(ret.index).fillna(0.0).astype(float)
    else:
        rf_aligned = pd.Series(0.0, index=ret.index)

    excess = ret - rf_aligned
    mu_ex = float(excess.mean() * TRADING_DAYS)
    var = float(ret.var(ddof=1) * TRADING_DAYS)
    ann_vol = math.sqrt(max(var, 0.0))

    full_kelly = float(mu_ex / var) if var > 1e-10 else 0.0
    half_kelly = 0.5 * full_kelly
    quarter_kelly = 0.25 * full_kelly

    skewness = float(excess.skew()) if len(excess) >= 3 else 0.0
    excess_kurtosis = float(excess.kurt()) if len(excess) >= 4 else 0.0
    if not np.isfinite(skewness):
        skewness = 0.0
    if not np.isfinite(excess_kurtosis):
        excess_kurtosis = 0.0

    # Negative skewness demands Quarter-Kelly to defend against left-tail crash risk
    rec_fraction = 0.25 if skewness < -0.5 else 0.50
    rec_leverage = max(0.0, rec_fraction * full_kelly)
    # Kelly-implied target volatility: f_rec * sigma = rec_fraction * Sharpe (capped at target_vol_cap)
    rec_target_vol = min(float(target_vol_cap), max(0.0, rec_leverage * ann_vol))

    if skewness < -0.5:
        rec_th = (
            f"พอร์ตมีความเบ้ซ้าย (Skewness {skewness:.2f} < -0.50) "
            f"แนะนำ Quarter-Kelly (0.25x) เป้าหมายความผันผวน ~{rec_target_vol * 100.0:.1f}% ต่อปี"
        )
    else:
        rec_th = (
            f"การกระจายผลตอบแทนสมดุล (Skewness {skewness:.2f}) "
            f"แนะนำ Half-Kelly (0.50x) เป้าหมายความผันผวน ~{rec_target_vol * 100.0:.1f}% ต่อปี"
        )

    return sanitize_json(
        {
            "full_kelly": round(full_kelly, 3),
            "half_kelly": round(half_kelly, 3),
            "quarter_kelly": round(quarter_kelly, 3),
            "skewness": round(skewness, 3),
            "excess_kurtosis": round(excess_kurtosis, 3),
            "recommended_kelly_fraction": rec_fraction,
            "recommended_leverage": round(rec_leverage, 3),
            "recommended_target_vol_pct": round(rec_target_vol * 100.0, 2),
            "target_vol_cap_pct": round(float(target_vol_cap) * 100.0, 2),
            "diversification_multiplier": round(idm, 3),
            "ann_excess_return_pct": round(mu_ex * 100.0, 2),
            "ann_vol_pct": round(ann_vol * 100.0, 2),
            "recommendation_th": rec_th,
        }
    )


def _compute_strategy_daily_net_return(
    strategy_id: str,
    prices: pd.DataFrame,
    cost_bps: float,
) -> tuple[pd.Series, str]:
    """Run one built-in or custom strategy with strict T+1 shift & risky-asset turnover cost."""
    if strategy_id in STRATEGIES:
        meta = STRATEGIES[strategy_id]
        target_w = meta["fn"](prices, dict(meta["default_params"]))
        label = meta["name_en"]
    else:
        spec = db.get_custom_strategy(strategy_id)
        if spec is None:
            raise KeyError(f"Unknown strategy_id: {strategy_id}")
        target_w = run_custom_template(spec["template_id"], prices, spec["tickers"], dict(spec["params"]))
        label = spec["name_en"]

    exec_w = target_w.shift(1).fillna(0.0)
    asset_rets = prices[exec_w.columns].pct_change(fill_method=None).fillna(0.0)

    risky_cols = [c for c in exec_w.columns if c != RISK_FREE_TICKER]
    if risky_cols:
        traded = exec_w[risky_cols].diff().abs().sum(axis=1).fillna(0.0)
    else:
        traded = pd.Series(0.0, index=exec_w.index)

    gross_ret = (exec_w * asset_rets).sum(axis=1)
    net_ret = (gross_ret - traded * (float(cost_bps) / 10000.0)).rename(strategy_id)
    return net_ret, label


def _compute_base_weights(hist_rets: pd.DataFrame, method: str) -> dict[str, float]:
    """Compute non-negative strategy weights summing to 1.0 using strictly historical returns."""
    cols = list(hist_rets.columns)
    k = len(cols)
    if k == 1:
        return {cols[0]: 1.0}

    m = method.lower().strip()
    if m == "equal":
        return {c: 1.0 / k for c in cols}
    if m == "inverse_vol":
        vols = hist_rets.std(ddof=1).fillna(0.0).clip(lower=1e-4)
        inv_v = 1.0 / vols
        w_s = inv_v / float(inv_v.sum())
        return {c: float(w_s[c]) for c in cols}
    # Default: HRP
    hrp = compute_hrp_weights(hist_rets)
    return {c: float(hrp["weights"].get(c, 0.0)) for c in cols}


def _downsample_portfolio_equity(
    port_ret: pd.Series,
    equal_ret: pd.Series,
    bench_ret: pd.Series,
    max_points: int = 380,
) -> dict[str, Any]:
    """Downsample combined portfolio, equal-weight benchmark, and SPY equity/drawdown series."""
    port_eq, port_dd = compute_equity_and_drawdown(port_ret)
    eq_eq, eq_dd = compute_equity_and_drawdown(equal_ret.reindex(port_ret.index).fillna(0.0))
    bench_eq, bench_dd = compute_equity_and_drawdown(bench_ret.reindex(port_ret.index).fillna(0.0))

    n = len(port_eq)
    if n <= max_points:
        idx = np.arange(n)
    else:
        step = max(1, n // max_points)
        idx_set = set(range(0, n, step))
        idx_set.add(0)
        idx_set.add(n - 1)
        idx_set.add(int(np.argmin(port_dd.values)))
        idx_set.add(int(np.argmax(port_eq.values)))
        idx_set.add(int(np.argmin(bench_dd.values)))
        idx_set.add(int(np.argmin(eq_dd.values)))
        idx = np.array(sorted(idx_set))

    dates = [d.strftime("%Y-%m-%d") for d in port_eq.index[idx]]
    return sanitize_json(
        {
            "dates": dates,
            "portfolio_equity": [round(float(v), 2) for v in port_eq.iloc[idx].values],
            "equal_equity": [round(float(v), 2) for v in eq_eq.iloc[idx].values],
            "benchmark_equity": [round(float(v), 2) for v in bench_eq.iloc[idx].values],
            "portfolio_dd": [round(float(v), 2) for v in port_dd.iloc[idx].values],
            "equal_dd": [round(float(v), 2) for v in eq_dd.iloc[idx].values],
            "benchmark_dd": [round(float(v), 2) for v in bench_dd.iloc[idx].values],
        }
    )


def build_multi_strategy_portfolio(
    strategy_ids: list[str],
    prices: pd.DataFrame,
    method: str = "hrp",
    target_vol: float = 0.12,
    kelly_fraction: float = 0.50,
    inertia_buffer: float = 0.10,
    cost_bps: float = DEFAULT_COST_BPS,
    eval_start: str = DEFAULT_EVAL_START,
    oos_start: str = DEFAULT_OOS_START,
) -> dict[str, Any]:
    """Build a strictly causal multi-strategy portfolio with HRP / Inverse-Vol / Equal Weight,
    Volatility Targeting, Fractional Kelly Cap, Carver Diversification Multiplier, and Inertia Buffer.
    """
    clean_ids = list(dict.fromkeys(str(s).strip() for s in strategy_ids if str(s).strip()))
    if not clean_ids:
        raise ValueError("strategy_ids must contain at least one strategy")

    method_norm = str(method or "hrp").lower().strip()
    if method_norm not in {"hrp", "inverse_vol", "equal"}:
        method_norm = "hrp"

    target_vol = float(np.clip(target_vol, 0.03, 0.35))
    kelly_fraction = float(np.clip(kelly_fraction, 0.10, 1.00))
    inertia_buffer = float(np.clip(inertia_buffer, 0.0, 0.50))
    cost_bps = float(max(cost_bps, 0.0))

    # 1. Compute causal daily net return stream for every selected strategy
    series_map: dict[str, pd.Series] = {}
    name_map: dict[str, str] = {}
    for sid in clean_ids:
        s_ret, s_name = _compute_strategy_daily_net_return(sid, prices, cost_bps=cost_bps)
        series_map[sid] = s_ret
        name_map[sid] = s_name

    strat_rets_full = pd.DataFrame(series_map).dropna()
    if len(strat_rets_full) < 60:
        raise ValueError("Insufficient aligned history across selected strategies")

    eval_ts = pd.Timestamp(eval_start)
    valid_eval_dates = strat_rets_full.index[strat_rets_full.index >= eval_ts]
    if len(valid_eval_dates) < 30:
        raise ValueError(f"Insufficient aligned data on or after eval_start={eval_start}")
    eval_ts = valid_eval_dates[0]

    rf_full = prices[RISK_FREE_TICKER].pct_change().reindex(strat_rets_full.index).fillna(0.0)
    bench_full = prices[BENCHMARK_TICKER].pct_change().reindex(strat_rets_full.index).fillna(0.0)

    # 2. Strictly causal monthly expanding allocation (zero look-ahead)
    # Signal computed on close of day i using data <= i executes on day i+1 via shift(1).
    rebal_mask = _month_end_mask(strat_rets_full.index)
    n_total = len(strat_rets_full)
    eval_start_pos = int(strat_rets_full.index.get_loc(eval_ts))
    # Initialize on the day strictly before eval_ts so day 0 of evaluation is already allocated causally
    init_pos = max(60, eval_start_pos - 1)

    alloc_arr = np.zeros((n_total, len(clean_ids)), dtype=float)
    cur_alloc = np.zeros(len(clean_ids), dtype=float)
    latest_base_w = {s: 1.0 / len(clean_ids) for s in clean_ids}
    latest_idm = 1.0
    latest_lev = 1.0
    initialized = False

    for i in range(n_total):
        if i >= init_pos and (not initialized or rebal_mask[i]):
            hist = strat_rets_full.iloc[: i + 1]
            # Use post-warmup strategy history (skip initial 252-day indicator warmup if plenty of data)
            hist_fit = hist.iloc[252:] if len(hist) > 380 else hist

            base_w = _compute_base_weights(hist_fit, method_norm)
            idm_t = compute_diversification_multiplier(hist_fit, base_w, cap=2.5)

            w_vec = np.array([base_w[s] for s in clean_ids], dtype=float)
            base_port_hist = pd.Series(hist_fit.values @ w_vec, index=hist_fit.index)

            # Trailing 60-day realized annualized vol for responsive volatility targeting
            recent_60 = base_port_hist.tail(60)
            vol_60 = float(recent_60.std(ddof=1) * math.sqrt(TRADING_DAYS)) if len(recent_60) >= 20 else target_vol
            vol_60 = max(vol_60, 0.02)

            # Causal expanding Fractional Kelly leverage cap
            rf_hist = rf_full.reindex(base_port_hist.index).fillna(0.0)
            ex_hist = base_port_hist - rf_hist
            mu_ex_t = float(ex_hist.mean() * TRADING_DAYS)
            var_t = float(base_port_hist.var(ddof=1) * TRADING_DAYS)
            if len(base_port_hist) >= 126 and var_t > 1e-8 and mu_ex_t > 0.0:
                full_k_t = mu_ex_t / var_t
                kelly_cap_t = max(0.25, kelly_fraction * full_k_t)
            else:
                kelly_cap_t = 1.0

            # Scale vol target with Kelly posture (Half-Kelly 0.50 -> 1.0x target_vol, Quarter-Kelly 0.25 -> 0.5x)
            kelly_posture = float(np.clip(kelly_fraction / 0.50, 0.25, 1.50))
            vol_target_lev = (target_vol * kelly_posture) / vol_60
            max_lev_cap = min(2.5, max(1.0, idm_t))
            lev_t = float(np.clip(min(vol_target_lev, kelly_cap_t), 0.20, max_lev_cap))

            new_alloc = w_vec * lev_t
            if not initialized:
                cur_alloc = new_alloc.copy()
                initialized = True
            else:
                # Apply inertia buffer on strategy-level allocation changes
                for j in range(len(clean_ids)):
                    tw = float(new_alloc[j])
                    cw = float(cur_alloc[j])
                    if abs(tw - cw) > inertia_buffer * max(abs(tw), 0.05):
                        cur_alloc[j] = tw

            latest_base_w = base_w
            latest_idm = idm_t
            latest_lev = float(cur_alloc.sum())

        alloc_arr[i] = cur_alloc

    target_alloc = pd.DataFrame(alloc_arr, index=strat_rets_full.index, columns=clean_ids)

    # 3. Strictly causal T+1 execution on evaluation window
    exec_alloc = target_alloc.shift(1).fillna(0.0).loc[eval_ts:]
    rets_eval = strat_rets_full.loc[eval_ts:]
    rf_eval = rf_full.loc[eval_ts:]
    bench_eval = bench_full.loc[eval_ts:]

    port_turnover = exec_alloc.diff().abs().sum(axis=1).fillna(0.0)
    cash_residual = 1.0 - exec_alloc.sum(axis=1)
    port_gross_ret = (exec_alloc * rets_eval).sum(axis=1) + cash_residual * rf_eval
    port_net_ret = port_gross_ret - port_turnover * (cost_bps / 10000.0)

    # Equal-weight benchmark across the selected strategies
    equal_ret = rets_eval.mean(axis=1)

    # 4. Compute full & OOS institutional analytics
    oos_ts = pd.Timestamp(oos_start)
    port_oos = port_net_ret.loc[port_net_ret.index >= oos_ts]
    bench_oos = bench_eval.loc[port_oos.index]
    rf_oos = rf_eval.loc[port_oos.index]
    to_oos = port_turnover.loc[port_oos.index]

    portfolio_metrics_full = compute_period_metrics(
        port_net_ret, bench_eval, rf_ret=rf_eval, turnover=port_turnover
    )
    portfolio_metrics_oos = compute_period_metrics(
        port_oos, bench_oos, rf_ret=rf_oos, turnover=to_oos
    )
    equal_weight_metrics = compute_period_metrics(equal_ret, bench_eval, rf_ret=rf_eval)
    spy_metrics = compute_period_metrics(bench_eval, bench_eval, rf_ret=rf_eval)
    factor_attribution = compute_factor_attribution(port_net_ret)
    monthly_matrix = compute_monthly_matrix(port_net_ret)
    equity_payload = _downsample_portfolio_equity(port_net_ret, equal_ret, bench_eval, max_points=380)

    # 5. Quasi-diagonalized correlation matrix & final non-negative weights (summing to 1.0)
    hrp_display = compute_hrp_weights(rets_eval)
    corr_labels = list(hrp_display["order"])
    corr_matrix = hrp_display["corr_matrix"]

    # Normalize final causal weights cleanly (summing to 1.0, ordered by corr_labels)
    w_raw = {s: max(float(latest_base_w.get(s, 0.0)), 0.0) for s in corr_labels}
    w_tot = sum(w_raw.values())
    if w_tot > 0.0:
        final_weights = {s: round(w_raw[s] / w_tot, 6) for s in corr_labels}
    else:
        final_weights = {s: round(1.0 / len(corr_labels), 6) for s in corr_labels}

    final_idm = compute_diversification_multiplier(rets_eval, final_weights, cap=2.5)
    kelly_diag = compute_fractional_kelly(
        port_net_ret,
        rf_ret=rf_eval,
        target_vol_cap=max(0.20, target_vol),
        diversification_multiplier=final_idm,
    )

    tail_corr = risk_overlays.compute_tail_correlation_analysis(
        rets_eval,
        order=corr_labels,
        tail_quantile=0.05,
        labels_map=name_map,
    )
    default_overlay = risk_overlays.simulate_equity_overlays(
        port_net_ret,
        rf_ret=rf_eval,
        bench_ret=bench_eval,
        initial_capital=100000.0,
        sweep_trigger_pct=15.0,
        skim_ratio_pct=50.0,
        park_asset="SHY",
        max_active_cap_usd=0.0,
        ec_ma_days=100,
        derisk_mult=0.50,
        dd_hard_stop_pct=0.0,
    )

    return sanitize_json(
        {
            "method": method_norm,
            "strategy_ids": clean_ids,
            "strategy_names": name_map,
            "weights": final_weights,
            "diversification_multiplier": round(final_idm, 3),
            "effective_leverage": round(latest_lev, 3),
            "kelly": kelly_diag,
            "corr_matrix": corr_matrix,
            "corr_labels": corr_labels,
            "tail_correlation": tail_corr,
            "risk_overlay": default_overlay,
            "eval_start": eval_ts.strftime("%Y-%m-%d"),
            "eval_end": port_net_ret.index[-1].strftime("%Y-%m-%d"),
            "oos_start": oos_start,
            "portfolio_metrics_full": portfolio_metrics_full,
            "portfolio_metrics_oos": portfolio_metrics_oos,
            "equal_weight_metrics": equal_weight_metrics,
            "spy_metrics": spy_metrics,
            "factor_attribution": factor_attribution,
            "equity": equity_payload,
            "monthly_matrix": monthly_matrix,
        }
    )
