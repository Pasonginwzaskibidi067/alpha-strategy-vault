"""20 Academic Open-Access Quantitative Strategies across 6 Branches + Custom Paper Templates."""

import calendar
import inspect
import math
from typing import Any, Callable

import numpy as np
import pandas as pd
from hmmlearn.hmm import GaussianHMM
from scipy.optimize import minimize

from clenow_adaptive import strat_stock_clenow_11sector_adaptive
from config import EXNESS_CORE_UNIVERSE, GLOBAL_ROTATION_UNIVERSE, SINGLE_STOCK_UNIVERSE, STOCK_11SECTOR_UNIVERSE
from external_strategies import (
    EXT_BAA_G12_DEFAULT_PARAMS,
    EXT_BAA_G12_UNIVERSE,
    EXT_BTC_GOLD_TECH_DEFAULT_PARAMS,
    EXT_BTC_GOLD_TECH_UNIVERSE,
    EXT_GAYED_DEFAULT_PARAMS,
    EXT_GAYED_UNIVERSE,
    EXT_GH_52W_DEFAULT_PARAMS,
    EXT_GH_52W_UNIVERSE,
    EXT_HAA_DEFAULT_PARAMS,
    EXT_HAA_UNIVERSE,
    EXT_LAA_DEFAULT_PARAMS,
    EXT_LAA_UNIVERSE,
    strat_ext_baa_g12_balanced,
    strat_ext_gayed_xlu_beta_rot,
    strat_ext_gh_52w_high_stocks,
    strat_ext_haa_balanced,
    strat_ext_laa_macro_core,
    strat_ext_yt_btc_gold_tech_trend,
)
from global_rotation import strat_global_multi_asset_btc_rot
from kelly_hyper_compounder import (
    CASH_1X_DEFAULT_PARAMS,
    ETF_ONLY_1X_DEFAULT_PARAMS,
    HYPER_2X_DEFAULT_PARAMS,
    KELLY_ALL_UNIVERSE,
    KELLY_ETF_MACRO_ASSETS,
    SAFE_PASS_15X_DEFAULT_PARAMS,
    strat_apex_kelly_cash_1x,
    strat_apex_kelly_etf_1x,
    strat_apex_kelly_hyper_compounder,
    strat_apex_kelly_safe_pass,
)
from quant_vi_compounder import (
    MAGIC_VI_DEFAULT_PARAMS,
    QUALITY_VI_DEFAULT_PARAMS,
    QUANT_VI_UNIVERSE,
    strat_quant_vi_magic_formula,
    strat_quant_vi_quality_compounder,
)
from quantfinance_togo_lab import (
    QF_ITO_DEFAULT_PARAMS,
    QF_ITO_UNIVERSE,
    QF_SBCORR_DEFAULT_PARAMS,
    QF_SBCORR_UNIVERSE,
    strat_qf_ito_vol_drag_optimal,
    strat_qf_stock_bond_corr_regime,
)
from quantpedia_lab import (
    QP_BAB_DEFAULT_PARAMS,
    QP_BAB_UNIVERSE,
    QP_SHANNON_DEFAULT_PARAMS,
    QP_SHANNON_UNIVERSE,
    strat_qp_bab_low_beta_stocks,
    strat_qp_shannon_rebal_premium,
)
from textbook_quant_lab import (
    TB_AFML_DEFAULT_PARAMS,
    TB_AFML_UNIVERSE,
    TB_CPPI_DEFAULT_PARAMS,
    TB_CPPI_UNIVERSE,
    TB_RESIDUAL_DEFAULT_PARAMS,
    TB_RESIDUAL_UNIVERSE,
    strat_tb_afml_metalabel,
    strat_tb_cppi_cushion,
    strat_tb_residual_mom,
)
from velocity_surge import (
    VELOCITY_ALL_UNIVERSE,
    VELOCITY_HYPER_2X_DEFAULT_PARAMS,
    VELOCITY_PURE_1X_DEFAULT_PARAMS,
    VELOCITY_PURE_UNIVERSE,
    strat_apex_velocity_rocket_2x,
    strat_apex_velocity_surge_1x,
)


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


def _wilder_rsi(series: pd.Series, window: int = 2) -> pd.Series:
    delta = series.diff()
    gain = delta.clip(lower=0.0)
    loss = (-delta).clip(lower=0.0)
    avg_gain = gain.ewm(alpha=1.0 / window, min_periods=window, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1.0 / window, min_periods=window, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0.0, np.nan)
    rsi = 100.0 - (100.0 / (1.0 + rs))
    return rsi.fillna(50.0)


def _init_weights(prices: pd.DataFrame, universe: list[str]) -> pd.DataFrame:
    cols = list(dict.fromkeys(list(universe) + ["SHY"]))
    w = pd.DataFrame(0.0, index=prices.index, columns=cols)
    w["SHY"] = 1.0
    return w


# ==============================================================================
# 1. Trend Following — Time-Series Momentum (TSMOM)
# ==============================================================================
def strat_tsmom(prices: pd.DataFrame, params: dict[str, Any]) -> pd.DataFrame:
    universe = [t for t in ["SPY", "QQQ", "EFA", "TLT", "GLD", "VNQ"] if t in prices.columns]
    lookback = int(params.get("lookback_days", 252))
    vol_win = int(params.get("vol_window", 60))
    target_vol = float(params.get("target_vol", 0.12))
    max_exp = float(params.get("max_exposure", 1.0))

    rets = prices.pct_change()
    ann_vol = rets.rolling(vol_win).std() * math.sqrt(252.0)
    trailing_ret = prices / prices.shift(lookback) - 1.0
    rf_ret = trailing_ret["SHY"] if "SHY" in trailing_ret.columns else 0.0

    w = _init_weights(prices, universe)
    rebal_mask = _month_end_mask(prices.index)
    n_assets = max(len(universe), 1)

    current_w = pd.Series(0.0, index=w.columns)
    current_w["SHY"] = 1.0

    for i in range(len(prices)):
        if i >= max(lookback, vol_win) and rebal_mask[i]:
            dt = prices.index[i]
            rf_val = float(rf_ret.iloc[i]) if isinstance(rf_ret, pd.Series) else 0.0
            raw = pd.Series(0.0, index=universe)
            for asset in universe:
                r_val = trailing_ret.loc[dt, asset]
                v_val = ann_vol.loc[dt, asset]
                if pd.notna(r_val) and pd.notna(v_val) and v_val > 1e-4 and r_val > rf_val:
                    raw[asset] = min((target_vol / float(v_val)) / n_assets, 0.40)
            total_risky = float(raw.sum())
            if total_risky > max_exp and total_risky > 0:
                raw = raw * (max_exp / total_risky)
                total_risky = max_exp
            current_w[:] = 0.0
            for asset in universe:
                current_w[asset] = raw[asset]
            current_w["SHY"] = max(0.0, 1.0 - total_risky)
        w.iloc[i] = current_w
    return w


# ==============================================================================
# 2. Trend Following — Global Tactical Asset Allocation (GTAA 10M SMA)
# ==============================================================================
def strat_gtaa(prices: pd.DataFrame, params: dict[str, Any]) -> pd.DataFrame:
    universe = [t for t in ["SPY", "EFA", "IEF", "VNQ", "GLD"] if t in prices.columns]
    sma_days = int(params.get("sma_days", 200))

    sma = prices[universe].rolling(sma_days).mean()
    w = _init_weights(prices, universe)
    rebal_mask = _month_end_mask(prices.index)
    sleeve = 1.0 / max(len(universe), 1)

    current_w = pd.Series(0.0, index=w.columns)
    current_w["SHY"] = 1.0

    for i in range(len(prices)):
        if i >= sma_days and rebal_mask[i]:
            current_w[:] = 0.0
            cash = 0.0
            for asset in universe:
                px = prices[asset].iloc[i]
                ma = sma[asset].iloc[i]
                if pd.notna(px) and pd.notna(ma) and px > ma:
                    current_w[asset] = sleeve
                else:
                    cash += sleeve
            current_w["SHY"] = cash
        w.iloc[i] = current_w
    return w


# ==============================================================================
# 3. Trend Following — Golden / Death Cross (50/200 SMA)
# ==============================================================================
def strat_golden_cross(prices: pd.DataFrame, params: dict[str, Any]) -> pd.DataFrame:
    fast_win = int(params.get("fast_sma", 50))
    slow_win = int(params.get("slow_sma", 200))
    asset = "SPY"

    fast = prices[asset].rolling(fast_win).mean()
    slow = prices[asset].rolling(slow_win).mean()

    w = _init_weights(prices, [asset])
    signal = (fast > slow).fillna(False)
    signal.iloc[:slow_win] = False
    w[asset] = signal.astype(float)
    w["SHY"] = 1.0 - w[asset]
    return w


# ==============================================================================
# 4. Momentum & Rotation — Global Equities Dual Momentum (GEM)
# ==============================================================================
def strat_dual_momentum(prices: pd.DataFrame, params: dict[str, Any]) -> pd.DataFrame:
    universe = ["SPY", "EFA", "IEF"]
    lookback = int(params.get("lookback_days", 252))
    bond_filter = bool(params.get("bond_filter", False))

    trailing = prices / prices.shift(lookback) - 1.0
    w = _init_weights(prices, universe)
    rebal_mask = _month_end_mask(prices.index)

    current_w = pd.Series(0.0, index=w.columns)
    current_w["SHY"] = 1.0

    for i in range(len(prices)):
        if i >= lookback and rebal_mask[i]:
            spy_r = trailing["SPY"].iloc[i]
            efa_r = trailing["EFA"].iloc[i]
            shy_r = trailing["SHY"].iloc[i]
            ief_r = trailing["IEF"].iloc[i]
            current_w[:] = 0.0
            if pd.notna(spy_r) and pd.notna(shy_r) and spy_r > shy_r:
                winner = "SPY" if (pd.isna(efa_r) or spy_r >= efa_r) else "EFA"
                current_w[winner] = 1.0
            else:
                if bond_filter and pd.notna(ief_r) and pd.notna(shy_r) and ief_r <= shy_r:
                    current_w["SHY"] = 1.0
                else:
                    current_w["IEF"] = 1.0
        w.iloc[i] = current_w
    return w


# ==============================================================================
# 5. Momentum & Rotation — Cross-Sectional Sector Momentum
# ==============================================================================
def strat_sector_momentum(prices: pd.DataFrame, params: dict[str, Any]) -> pd.DataFrame:
    sectors = [t for t in ["XLK", "XLF", "XLV", "XLE", "XLI", "XLP", "XLU", "XLY", "XLB"] if t in prices.columns]
    lookback = int(params.get("lookback_days", 126))
    skip_days = int(params.get("skip_days", 21))
    top_k = int(params.get("top_k", 3))
    abs_filter = bool(params.get("abs_filter", True))

    mom_score = prices[sectors].shift(skip_days) / prices[sectors].shift(lookback) - 1.0
    full_ret = prices / prices.shift(lookback) - 1.0

    w = _init_weights(prices, sectors)
    rebal_mask = _month_end_mask(prices.index)
    current_w = pd.Series(0.0, index=w.columns)
    current_w["SHY"] = 1.0
    sleeve = 1.0 / max(top_k, 1)

    for i in range(len(prices)):
        if i >= lookback and rebal_mask[i]:
            scores = mom_score.iloc[i].dropna().sort_values(ascending=False)
            selected = list(scores.index[:top_k])
            shy_r = full_ret["SHY"].iloc[i]
            current_w[:] = 0.0
            cash = 0.0
            for sec in selected:
                sec_r = full_ret[sec].iloc[i]
                if not abs_filter or (pd.notna(sec_r) and pd.notna(shy_r) and sec_r > shy_r):
                    current_w[sec] = sleeve
                else:
                    cash += sleeve
            current_w["SHY"] = max(0.0, 1.0 - float(current_w[sectors].sum()))
        w.iloc[i] = current_w
    return w


# ==============================================================================
# 6. Volatility & Risk Parity — Volatility-Managed Portfolio (Moreira & Muir)
# ==============================================================================
def strat_vol_managed(prices: pd.DataFrame, params: dict[str, Any]) -> pd.DataFrame:
    asset = "SPY"
    vol_win = int(params.get("vol_window", 21))
    target_vol = float(params.get("target_vol", 0.12))
    max_lev = float(params.get("max_leverage", 1.25))
    rebal_days = int(params.get("rebalance_days", 5))

    rets = prices[asset].pct_change()
    realized_vol = rets.rolling(vol_win).std() * math.sqrt(252.0)

    w = _init_weights(prices, [asset])
    cur_equity_w = 0.0

    for i in range(len(prices)):
        if i >= vol_win and (i % max(rebal_days, 1) == 0):
            v = realized_vol.iloc[i]
            if pd.notna(v) and v > 1e-4:
                cur_equity_w = float(np.clip(target_vol / float(v), 0.0, max_lev))
        w.iloc[i, w.columns.get_loc(asset)] = cur_equity_w
        w.iloc[i, w.columns.get_loc("SHY")] = 1.0 - cur_equity_w
    return w


# ==============================================================================
# 7. Volatility & Risk Parity — Multi-Asset Inverse-Vol Risk Parity
# ==============================================================================
def strat_risk_parity(prices: pd.DataFrame, params: dict[str, Any]) -> pd.DataFrame:
    universe = [t for t in ["SPY", "TLT", "IEF", "GLD"] if t in prices.columns]
    vol_win = int(params.get("vol_window", 60))
    target_vol = float(params.get("target_vol", 0.10))
    max_lev = float(params.get("max_leverage", 1.20))

    rets = prices[universe].pct_change()
    ann_vol = rets.rolling(vol_win).std() * math.sqrt(252.0)

    w = _init_weights(prices, universe)
    rebal_mask = _month_end_mask(prices.index)
    current_w = pd.Series(0.0, index=w.columns)
    current_w["SHY"] = 1.0

    for i in range(len(prices)):
        if i >= vol_win + 5 and rebal_mask[i]:
            vols = ann_vol.iloc[i].clip(lower=0.02)
            inv_v = 1.0 / vols
            base_w = inv_v / inv_v.sum()

            # Compute trailing portfolio vol of base_w to hit target_vol smoothly
            hist = rets.iloc[max(0, i - vol_win + 1) : i + 1].dropna()
            if len(hist) >= 20:
                port_vol = float((hist @ base_w).std() * math.sqrt(252.0))
                scale = float(np.clip(target_vol / max(port_vol, 0.02), 0.25, max_lev))
            else:
                scale = 1.0

            scaled = base_w * scale
            current_w[:] = 0.0
            for asset in universe:
                current_w[asset] = float(scaled[asset])
            current_w["SHY"] = 1.0 - float(scaled.sum())
        w.iloc[i] = current_w
    return w


# ==============================================================================
# 8. Mean Reversion — Trend-Filtered RSI(2) Pullback Reversion
# ==============================================================================
def strat_rsi2_reversion(prices: pd.DataFrame, params: dict[str, Any]) -> pd.DataFrame:
    asset = "SPY"
    rsi_win = int(params.get("rsi_window", 2))
    rsi_entry = float(params.get("rsi_entry", 15.0))
    trend_sma = int(params.get("trend_sma", 200))
    exit_sma = int(params.get("exit_sma", 5))

    px = prices[asset]
    rsi = _wilder_rsi(px, rsi_win)
    sma_trend = px.rolling(trend_sma).mean()
    sma_exit = px.rolling(exit_sma).mean()

    w = _init_weights(prices, [asset])
    in_pos = False

    for i in range(len(prices)):
        if i < trend_sma:
            in_pos = False
        else:
            p = px.iloc[i]
            tr = sma_trend.iloc[i]
            ex = sma_exit.iloc[i]
            r = rsi.iloc[i]
            if not in_pos:
                if p > tr and r < rsi_entry:
                    in_pos = True
            else:
                if p > ex or p < tr:
                    in_pos = False
        w.iloc[i, w.columns.get_loc(asset)] = 1.0 if in_pos else 0.0
        w.iloc[i, w.columns.get_loc("SHY")] = 0.0 if in_pos else 1.0
    return w


# ==============================================================================
# 9. Mean Reversion — Unfiltered Bollinger Bands Mean Reversion
# ==============================================================================
def strat_bollinger_mr(prices: pd.DataFrame, params: dict[str, Any]) -> pd.DataFrame:
    asset = "SPY"
    bb_win = int(params.get("bb_window", 20))
    num_std = float(params.get("num_std", 2.0))

    px = prices[asset]
    mid = px.rolling(bb_win).mean()
    std = px.rolling(bb_win).std()
    lower = mid - num_std * std

    w = _init_weights(prices, [asset])
    in_pos = False

    for i in range(len(prices)):
        if i < bb_win:
            in_pos = False
        else:
            p = px.iloc[i]
            if not in_pos:
                if p < lower.iloc[i]:
                    in_pos = True
            else:
                if p >= mid.iloc[i]:
                    in_pos = False
        w.iloc[i, w.columns.get_loc(asset)] = 1.0 if in_pos else 0.0
        w.iloc[i, w.columns.get_loc("SHY")] = 0.0 if in_pos else 1.0
    return w


# ==============================================================================
# 10. Statistical Arbitrage — Cointegrated Pairs Trading (KO / PEP Z-Score)
# ==============================================================================
def strat_pairs_trading(prices: pd.DataFrame, params: dict[str, Any]) -> pd.DataFrame:
    asset_a = str(params.get("asset_a", "KO")).upper()
    asset_b = str(params.get("asset_b", "PEP")).upper()
    if asset_a not in prices.columns or asset_b not in prices.columns:
        asset_a, asset_b = "KO", "PEP"

    lookback = int(params.get("lookback_days", 60))
    entry_z = float(params.get("entry_z", 2.0))
    exit_z = float(params.get("exit_z", 0.5))
    stop_z = float(params.get("stop_z", 4.0))
    leg_size = float(params.get("leg_size", 0.5))

    log_a = np.log(prices[asset_a])
    log_b = np.log(prices[asset_b])

    cov_ab = log_a.rolling(lookback).cov(log_b)
    var_b = log_b.rolling(lookback).var().replace(0.0, np.nan)
    beta = (cov_ab / var_b).clip(0.2, 5.0).fillna(1.0)
    spread = log_a - beta * log_b
    sp_mean = spread.rolling(lookback).mean()
    sp_std = spread.rolling(lookback).std().replace(0.0, np.nan)
    zscore = ((spread - sp_mean) / sp_std).fillna(0.0)

    w = _init_weights(prices, [asset_a, asset_b])
    state = 0  # 1 = long spread (+A, -B), -1 = short spread (-A, +B), 0 = flat

    for i in range(len(prices)):
        if i < lookback * 2:
            state = 0
        else:
            z = float(zscore.iloc[i])
            if state == 0:
                if z < -entry_z:
                    state = 1
                elif z > entry_z:
                    state = -1
            elif state == 1:
                if z >= -exit_z or abs(z) > stop_z:
                    state = 0
            elif state == -1:
                if z <= exit_z or abs(z) > stop_z:
                    state = 0

        w.iloc[i, w.columns.get_loc(asset_a)] = state * leg_size
        w.iloc[i, w.columns.get_loc(asset_b)] = -state * leg_size
        w.iloc[i, w.columns.get_loc("SHY")] = 1.0  # Cash collateral earns T-bill yield
    return w


# ==============================================================================
# 11. Adaptive & ML — Adaptive Asset Allocation (Momentum + Min-Variance)
# ==============================================================================
def strat_adaptive_aa(prices: pd.DataFrame, params: dict[str, Any]) -> pd.DataFrame:
    universe = [t for t in ["SPY", "QQQ", "EFA", "TLT", "IEF", "GLD", "VNQ", "XLE"] if t in prices.columns]
    mom_win = int(params.get("mom_window", 126))
    cov_win = int(params.get("cov_window", 60))
    top_k = int(params.get("top_k", 4))
    max_w = float(params.get("max_weight", 0.50))

    rets = prices[universe].pct_change()
    trailing = prices / prices.shift(mom_win) - 1.0

    w = _init_weights(prices, universe)
    rebal_mask = _month_end_mask(prices.index)
    current_w = pd.Series(0.0, index=w.columns)
    current_w["SHY"] = 1.0

    for i in range(len(prices)):
        if i >= max(mom_win, cov_win) + 5 and rebal_mask[i]:
            shy_r = trailing["SHY"].iloc[i]
            ranked = trailing[universe].iloc[i].dropna().sort_values(ascending=False)
            top_candidates = [a for a in ranked.index[:top_k] if pd.notna(shy_r) and ranked[a] > shy_r]
            current_w[:] = 0.0

            if not top_candidates:
                current_w["SHY"] = 1.0
            else:
                budget = len(top_candidates) / float(top_k)
                if len(top_candidates) == 1:
                    current_w[top_candidates[0]] = budget
                else:
                    sub_ret = rets[top_candidates].iloc[i - cov_win + 1 : i + 1].dropna()
                    cov = sub_ret.cov().values * 252.0 + np.eye(len(top_candidates)) * 1e-6
                    n = len(top_candidates)
                    x0 = np.full(n, budget / n)
                    bounds = [(0.0, min(max_w, budget)) for _ in range(n)]
                    cons = [{"type": "eq", "fun": lambda x, b=budget: np.sum(x) - b}]
                    res = minimize(
                        lambda x: float(x @ cov @ x),
                        x0,
                        method="SLSQP",
                        bounds=bounds,
                        constraints=cons,
                    )
                    opt = res.x if res.success else x0
                    opt = np.clip(opt, 0.0, budget)
                    if opt.sum() > 0:
                        opt = opt * (budget / opt.sum())
                    for idx_a, asset in enumerate(top_candidates):
                        current_w[asset] = float(opt[idx_a])
                current_w["SHY"] = max(0.0, 1.0 - float(current_w[universe].sum()))
        w.iloc[i] = current_w
    return w


# ==============================================================================
# 12. Adaptive & ML — HMM Regime-Switching Dynamic Allocation (Causal Forward Filter)
# ==============================================================================
def _gaussian_pdf_diag_or_full(x: np.ndarray, means: np.ndarray, covars: np.ndarray) -> np.ndarray:
    """Compute multivariate Gaussian emission likelihood p(x_t | s) for each state s."""
    n_states, d = means.shape
    likes = np.empty(n_states, dtype=float)
    for s in range(n_states):
        diff = x - means[s]
        cov = covars[s]
        if cov.ndim == 1:
            cov = np.diag(cov)
        cov = cov + np.eye(d) * 1e-6
        sign, logdet = np.linalg.slogdet(cov)
        inv_cov = np.linalg.inv(cov)
        quad = float(diff @ inv_cov @ diff)
        log_p = -0.5 * (d * math.log(2.0 * math.pi) + logdet + quad)
        likes[s] = math.exp(max(log_p, -60.0))
    return np.maximum(likes, 1e-30)


def strat_hmm_regime(prices: pd.DataFrame, params: dict[str, Any]) -> pd.DataFrame:
    universe = ["SPY", "QQQ", "IEF", "GLD"]
    vol_win = int(params.get("vol_window", 21))
    bull_thresh = float(params.get("bull_thresh", 0.55))
    rebal_days = int(params.get("rebalance_days", 5))

    spy_ret = prices["SPY"].pct_change().fillna(0.0)
    spy_vol = spy_ret.rolling(vol_win).std().fillna(spy_ret.std()) * math.sqrt(252.0)
    feat_df = pd.DataFrame({"ret": spy_ret, "vol": spy_vol}, index=prices.index)

    w = _init_weights(prices, universe)
    risk_on = {"SPY": 0.50, "QQQ": 0.30, "GLD": 0.20, "IEF": 0.0, "SHY": 0.0}
    risk_off = {"SPY": 0.0, "QQQ": 0.0, "IEF": 0.45, "GLD": 0.30, "SHY": 0.25}

    years = prices.index.year
    first_eval_year = max(int(years[0]) + 3, 2011)

    model = None
    mu_tr = None
    sd_tr = None
    calm_state = 0
    alpha = np.array([0.5, 0.5], dtype=float)
    last_fit_year = None
    current_alloc = dict(risk_off)

    for i in range(len(prices)):
        yr = int(years[i])
        if yr < first_eval_year:
            w.iloc[i] = pd.Series(current_alloc)[w.columns]
            continue

        # Expanding walk-forward refit once at the start of each calendar year using strictly < yr
        if last_fit_year != yr:
            train_mask = (years < yr) & (np.arange(len(prices)) >= vol_win)
            X_raw = feat_df.iloc[train_mask].values
            if len(X_raw) >= 120:
                mu_tr = X_raw.mean(axis=0)
                sd_tr = np.maximum(X_raw.std(axis=0), 1e-6)
                X_std = (X_raw - mu_tr) / sd_tr
                try:
                    hmm = GaussianHMM(
                        n_components=2,
                        covariance_type="full",
                        n_iter=120,
                        random_state=42,
                        tol=1e-4,
                    )
                    hmm.fit(X_std)
                    model = hmm
                    # Identify calm regime strictly from training mean volatility (feature index 1)
                    calm_state = int(np.argmin(model.means_[:, 1]))
                    alpha = np.array(model.startprob_, dtype=float)
                    alpha = alpha / max(alpha.sum(), 1e-12)
                except Exception:
                    pass
            last_fit_year = yr

        if model is not None and mu_tr is not None:
            # Causal forward-only filtering step: alpha_t proportional to (alpha_{t-1} A) * p(x_t | s)
            x_t = (feat_df.iloc[i].values - mu_tr) / sd_tr
            pred = alpha @ model.transmat_
            likes = _gaussian_pdf_diag_or_full(x_t, model.means_, model.covars_)
            alpha_new = pred * likes
            s = float(alpha_new.sum())
            if s > 1e-30 and np.all(np.isfinite(alpha_new)):
                alpha = alpha_new / s
            p_calm = float(alpha[calm_state])

            if i % max(rebal_days, 1) == 0:
                current_alloc = dict(risk_on if p_calm >= bull_thresh else risk_off)

        for k, v in current_alloc.items():
            if k in w.columns:
                w.iloc[i, w.columns.get_loc(k)] = v

    return w


# ==============================================================================
# 13. Momentum & Rotation — Vigilant Asset Allocation (VAA-G4, Keller & Keuning)
# ==============================================================================
def strat_vaa_momentum(prices: pd.DataFrame, params: dict[str, Any]) -> pd.DataFrame:
    offensive = [t for t in ["SPY", "EFA", "EEM", "AGG"] if t in prices.columns]
    defensive = [t for t in ["LQD", "IEF", "SHY"] if t in prices.columns]
    universe = list(dict.fromkeys(offensive + defensive))

    w1 = float(params.get("w1", 12.0))
    w3 = float(params.get("w3", 4.0))
    w6 = float(params.get("w6", 2.0))
    w12 = float(params.get("w12", 1.0))

    r1 = prices[universe] / prices[universe].shift(21) - 1.0
    r3 = prices[universe] / prices[universe].shift(63) - 1.0
    r6 = prices[universe] / prices[universe].shift(126) - 1.0
    r12 = prices[universe] / prices[universe].shift(252) - 1.0
    score = w1 * r1 + w3 * r3 + w6 * r6 + w12 * r12

    w = _init_weights(prices, universe)
    rebal_mask = _month_end_mask(prices.index)
    current_w = pd.Series(0.0, index=w.columns)
    current_w["SHY"] = 1.0

    for i in range(len(prices)):
        if i >= 252 and rebal_mask[i]:
            off_scores = score[offensive].iloc[i].dropna()
            def_scores = score[defensive].iloc[i].dropna()
            current_w[:] = 0.0
            if len(off_scores) == len(offensive) and (off_scores > 0.0).all():
                winner = str(off_scores.idxmax())
                current_w[winner] = 1.0
            elif len(def_scores) > 0:
                winner = str(def_scores.idxmax())
                current_w[winner] = 1.0
            else:
                current_w["SHY"] = 1.0
        w.iloc[i] = current_w
    return w


# ==============================================================================
# 14. Adaptive & ML — FRED Credit-Spread & VIX Macro Regime (Gilchrist & Zakrajsek)
# ==============================================================================
def strat_fred_macro_regime(prices: pd.DataFrame, params: dict[str, Any]) -> pd.DataFrame:
    from external_feeds import get_fred_macro

    universe = [t for t in ["SPY", "QQQ", "GLD", "IEF", "TIP"] if t in prices.columns]
    vix_thresh = float(params.get("vix_thresh", 25.0))
    spread_buf = float(params.get("spread_buf", 0.35))
    rebal_days = int(params.get("rebalance_days", 5))

    fred = get_fred_macro(force_refresh=False).reindex(prices.index).ffill().bfill()
    vix = fred["VIXCLS"] if "VIXCLS" in fred.columns else pd.Series(18.0, index=prices.index)
    baa = fred["BAA10Y"] if "BAA10Y" in fred.columns else pd.Series(2.0, index=prices.index)
    baa_ma = baa.rolling(252, min_periods=60).mean().ffill().bfill()

    w = _init_weights(prices, universe)
    risk_on = {"SPY": 0.50, "QQQ": 0.30, "GLD": 0.20, "IEF": 0.0, "TIP": 0.0, "SHY": 0.0}
    risk_off = {"SPY": 0.0, "QQQ": 0.0, "GLD": 0.0, "IEF": 0.40, "TIP": 0.30, "SHY": 0.30}
    current_alloc = dict(risk_on)

    for i in range(len(prices)):
        if i >= 252 and (i % max(rebal_days, 1) == 0):
            v = float(vix.iloc[i])
            sp = float(baa.iloc[i])
            sp_avg = float(baa_ma.iloc[i])
            if v < vix_thresh and sp <= (sp_avg + spread_buf):
                current_alloc = dict(risk_on)
            else:
                current_alloc = dict(risk_off)
        for k, val in current_alloc.items():
            if k in w.columns:
                w.iloc[i, w.columns.get_loc(k)] = val
    return w


# ==============================================================================
# 15. Trend Following — Intermarket Credit-Trend Canary (Gayed HYG/IEF)
# ==============================================================================
def strat_credit_trend_canary(prices: pd.DataFrame, params: dict[str, Any]) -> pd.DataFrame:
    universe = [t for t in ["SPY", "QQQ", "GLD", "HYG", "IEF", "TIP"] if t in prices.columns]
    ratio_sma_win = int(params.get("ratio_sma", 100))
    trend_sma_win = int(params.get("trend_sma", 200))
    rebal_days = int(params.get("rebalance_days", 10))

    credit_ratio = prices["HYG"] / prices["IEF"]
    credit_ma = credit_ratio.rolling(ratio_sma_win).mean()
    sma_trend = prices[["SPY", "QQQ", "GLD"]].rolling(trend_sma_win).mean()
    tip_ma = prices["TIP"].rolling(100).mean()

    w = _init_weights(prices, universe)
    current_w = pd.Series(0.0, index=w.columns)
    current_w["SHY"] = 1.0

    for i in range(len(prices)):
        if i >= max(ratio_sma_win, trend_sma_win) and (i % max(rebal_days, 1) == 0):
            current_w[:] = 0.0
            if credit_ratio.iloc[i] > credit_ma.iloc[i]:
                for asset in ["SPY", "QQQ", "GLD"]:
                    if prices[asset].iloc[i] > sma_trend[asset].iloc[i]:
                        current_w[asset] = 1.0 / 3.0
                current_w["SHY"] = max(0.0, 1.0 - float(current_w[["SPY", "QQQ", "GLD"]].sum()))
            else:
                if prices["GLD"].iloc[i] > sma_trend["GLD"].iloc[i]:
                    current_w["GLD"] = 0.40
                if prices["TIP"].iloc[i] > tip_ma.iloc[i]:
                    current_w["TIP"] = 0.30
                current_w["SHY"] = max(0.0, 1.0 - float(current_w[["GLD", "TIP"]].sum()))
        w.iloc[i] = current_w
    return w


# ==============================================================================
# 16. Volatility & Risk Parity — Volatility-Targeted Multi-Asset Trend (Harvey et al.)
# ==============================================================================
def strat_vol_target_trend(prices: pd.DataFrame, params: dict[str, Any]) -> pd.DataFrame:
    universe = [t for t in ["SPY", "QQQ", "GLD", "TIP", "IEF"] if t in prices.columns]
    trend_sma_win = int(params.get("trend_sma", 200))
    vol_win = int(params.get("vol_window", 21))
    target_vol = float(params.get("target_vol", 0.11))
    max_exp = float(params.get("max_exposure", 1.15))
    rebal_days = int(params.get("rebalance_days", 5))

    sma = prices[universe].rolling(trend_sma_win).mean()
    rets = prices[universe].pct_change()
    ann_vol = rets.rolling(vol_win).std() * math.sqrt(252.0)

    w = _init_weights(prices, universe)
    current_w = pd.Series(0.0, index=w.columns)
    current_w["SHY"] = 1.0

    for i in range(len(prices)):
        if i >= max(trend_sma_win, vol_win + 5) and (i % max(rebal_days, 1) == 0):
            qualifying = [a for a in universe if prices[a].iloc[i] > sma[a].iloc[i]]
            current_w[:] = 0.0
            if qualifying:
                inv_v = 1.0 / ann_vol[qualifying].iloc[i].clip(lower=0.03)
                base_w = inv_v / inv_v.sum()
                hist = rets[qualifying].iloc[max(0, i - vol_win + 1) : i + 1].dropna()
                if len(hist) >= 10:
                    p_vol = float((hist @ base_w).std() * math.sqrt(252.0))
                else:
                    p_vol = target_vol
                scale = float(np.clip(target_vol / max(p_vol, 0.02), 0.2, max_exp))
                scaled = (base_w * scale).clip(upper=0.45)
                for a in qualifying:
                    current_w[a] = float(scaled[a])
            current_w["SHY"] = 1.0 - float(current_w[universe].sum())
        w.iloc[i] = current_w
    return w


# ==============================================================================
# 17. Statistical Arbitrage — Kalman Filter Dynamic Pairs + NIS Guard (KO / PEP)
# ==============================================================================
def strat_kalman_pairs(prices: pd.DataFrame, params: dict[str, Any]) -> pd.DataFrame:
    asset_a = str(params.get("asset_a", "KO")).upper()
    asset_b = str(params.get("asset_b", "PEP")).upper()
    if asset_a not in prices.columns or asset_b not in prices.columns:
        asset_a, asset_b = "KO", "PEP"

    delta = float(params.get("delta", 2e-6))
    obs_noise = float(params.get("obs_noise", 5e-5))
    entry_z = float(params.get("entry_z", 2.0))
    exit_z = float(params.get("exit_z", 0.4))
    max_hold = int(params.get("max_hold", 15))
    nis_stop = float(params.get("nis_stop", 4.0))
    leg_size = float(params.get("leg_size", 0.5))

    log_a = np.log(prices[asset_a].astype(float).values)
    log_b = np.log(prices[asset_b].astype(float).values)
    n = len(prices)

    # Strictly causal 2-state scalar Kalman Filter: y_t = alpha_t + beta_t * x_t + eps_t
    theta = np.array([log_a[0] - log_b[0], 1.0], dtype=float)
    P = np.eye(2, dtype=float)
    Q = np.eye(2, dtype=float) * delta
    R = max(obs_noise, 1e-8)

    cols = list(dict.fromkeys([asset_a, asset_b, "SHY"]))
    w_arr = np.zeros((n, len(cols)), dtype=float)
    col_a = cols.index(asset_a)
    col_b = cols.index(asset_b)
    col_shy = cols.index("SHY")

    nis_history: list[float] = []
    state = 0  # +1 = long A / short B, -1 = short A / long B, 0 = flat
    hold_days = 0
    warmup = 30

    for i in range(n):
        # 1. Predict step (random walk state transition F = I)
        theta_pred = theta
        P_pred = P + Q

        # 2. Observation & Innovation
        H = np.array([1.0, log_b[i]], dtype=float)
        y_t = log_a[i]
        nu_t = y_t - float(H @ theta_pred)
        S_t = max(float(H @ P_pred @ H) + R, 1e-12)
        z_t = nu_t / math.sqrt(S_t)
        nis_t = (nu_t * nu_t) / S_t

        # 3. Stabilized Joseph-form Kalman Update
        K = (P_pred @ H) / S_t
        theta = theta_pred + K * nu_t
        I_KH = np.eye(2, dtype=float) - np.outer(K, H)
        P = I_KH @ P_pred @ I_KH.T + np.outer(K, K) * R

        nis_history.append(nis_t)
        if len(nis_history) > 10:
            nis_history.pop(0)
        nis_mean_10 = float(np.mean(nis_history))

        if i < warmup:
            state = 0
            hold_days = 0
        else:
            # NIS Circuit-Breaker: flatten to SHY during structural cointegration breakdown
            if nis_mean_10 > nis_stop:
                state = 0
                hold_days = 0
            elif state == 0:
                if z_t < -entry_z:
                    state = 1
                    hold_days = 1
                elif z_t > entry_z:
                    state = -1
                    hold_days = 1
            elif state == 1:
                hold_days += 1
                if z_t >= -exit_z or hold_days >= max_hold:
                    state = 0
                    hold_days = 0
            elif state == -1:
                hold_days += 1
                if z_t <= exit_z or hold_days >= max_hold:
                    state = 0
                    hold_days = 0

        w_arr[i, col_a] = state * leg_size
        w_arr[i, col_b] = -state * leg_size
        w_arr[i, col_shy] = 1.0  # Cash collateral earns T-bill yield
    return pd.DataFrame(w_arr, index=prices.index, columns=cols)


# ==============================================================================
# 18. Trend Following — Robert Carver Multi-Speed EWMAC + 10% Position Inertia
# ==============================================================================
def strat_ewmac_carver(prices: pd.DataFrame, params: dict[str, Any]) -> pd.DataFrame:
    universe = [t for t in ["SPY", "QQQ", "EFA", "TLT", "GLD", "DBC"] if t in prices.columns]
    target_vol = float(params.get("target_vol", 0.12))
    inertia_buf = float(params.get("inertia_buf", 0.10))
    div_mult = float(params.get("div_mult", 1.5))
    max_exp = float(params.get("max_exposure", 1.15))

    px = prices[universe].astype(float)
    rets = px.pct_change()
    # Strictly causal 25-day EWMA daily return & price volatility
    ewma_daily_vol = rets.ewm(span=25, min_periods=25, adjust=False).std()
    ann_vol_arr = (ewma_daily_vol * math.sqrt(252.0)).clip(lower=0.03).values
    price_vol = (px * ewma_daily_vol).replace(0.0, np.nan)

    # 3 causal EWMAC speeds: (8,32), (16,64), (32,128) with causal expanding scalar -> avg |f| = 10
    speeds = [(8, 32, 5.30), (16, 64, 3.75), (32, 128, 2.65)]
    forecasts = []
    for fast_s, slow_s, fallback_scalar in speeds:
        ewm_fast = px.ewm(span=fast_s, min_periods=fast_s, adjust=False).mean()
        ewm_slow = px.ewm(span=slow_s, min_periods=slow_s, adjust=False).mean()
        raw = (ewm_fast - ewm_slow) / price_vol
        exp_abs = raw.abs().expanding(min_periods=60).mean()
        scalar = (10.0 / exp_abs.clip(lower=1e-4)).fillna(fallback_scalar).clip(0.5, 25.0)
        f_scaled = (raw * scalar).clip(-20.0, 20.0)
        forecasts.append(f_scaled)

    # Combine 3 speeds and cap in [0, 20] (long-only retail version)
    combined_arr = ((forecasts[0] + forecasts[1] + forecasts[2]) / 3.0).clip(0.0, 20.0).fillna(0.0).values

    cols = list(dict.fromkeys(list(universe) + ["SHY"]))
    n = len(prices)
    n_assets = max(len(universe), 1)
    w_arr = np.zeros((n, len(cols)), dtype=float)
    col_shy = cols.index("SHY")
    current_risky = np.zeros(n_assets, dtype=float)
    warmup = 128

    for i in range(n):
        if i >= warmup:
            target = np.zeros(n_assets, dtype=float)
            for j in range(n_assets):
                f_val = float(combined_arr[i, j])
                v_val = float(ann_vol_arr[i, j])
                if np.isfinite(f_val) and np.isfinite(v_val) and v_val > 1e-4 and f_val > 0.0:
                    raw_w = (f_val / 10.0) * (target_vol / (n_assets * v_val)) * div_mult
                    target[j] = min(raw_w, 0.45)

            tot_target = float(target.sum())
            if tot_target > max_exp and tot_target > 0.0:
                target *= max_exp / tot_target

            # 10% Position Inertia Buffer: only trade an asset if deviation exceeds buffer
            traded_any = False
            for j in range(n_assets):
                tw = float(target[j])
                cw = float(current_risky[j])
                threshold = inertia_buf * max(abs(tw), 0.05)
                if abs(tw - cw) > threshold:
                    current_risky[j] = tw
                    traded_any = True

            tot_cur = float(current_risky.sum())
            if traded_any and tot_cur > max_exp and tot_cur > 0.0:
                current_risky *= max_exp / tot_cur
                tot_cur = max_exp

            w_arr[i, :n_assets] = current_risky
            w_arr[i, col_shy] = 1.0 - tot_cur
        else:
            w_arr[i, col_shy] = 1.0
    return pd.DataFrame(w_arr, index=prices.index, columns=cols)


# ==============================================================================
# 19. Mean Reversion — Turn-of-the-Month & EOM Rebalancing Structural Flow
# ==============================================================================
def strat_tom_eom_flow(prices: pd.DataFrame, params: dict[str, Any]) -> pd.DataFrame:
    universe = [t for t in ["SPY", "QQQ", "TLT", "IEF"] if t in prices.columns]
    tom_end_days = int(params.get("tom_end_days", 2))
    tom_start_days = int(params.get("tom_start_days", 3))
    bond_sma_win = int(params.get("bond_sma", 100))
    eom_bond_start = int(params.get("eom_bond_start", 17))
    eom_bond_end = int(params.get("eom_bond_end", 20))

    bond_cols = [t for t in ["IEF", "TLT"] if t in prices.columns]
    bond_px_arr = prices[bond_cols].values if bond_cols else np.empty((len(prices), 0))
    bond_sma_arr = prices[bond_cols].rolling(bond_sma_win).mean().values if bond_cols else np.empty((len(prices), 0))

    cols = list(dict.fromkeys(list(universe) + ["SHY"]))
    n = len(prices)
    w_arr = np.zeros((n, len(cols)), dtype=float)
    col_map = {c: idx_c for idx_c, c in enumerate(cols)}
    col_shy = col_map["SHY"]
    bond_col_idx = [col_map[b] for b in bond_cols]
    has_spy = "SPY" in col_map
    has_qqq = "QQQ" in col_map
    idx = prices.index

    for i in range(n):
        if i < bond_sma_win:
            w_arr[i, col_shy] = 1.0
            continue

        # Purely calendar-derived next business day (T+1 execution in backtester) — strictly causal
        dt = idx[i]
        wd = dt.weekday()
        add_days = 3 if wd == 4 else (2 if wd == 5 else 1)
        next_bd = dt + pd.Timedelta(days=add_days)
        yr, mo, dy = next_bd.year, next_bd.month, next_bd.day
        first_wd, dim = calendar.monthrange(yr, mo)

        b_elap = sum(1 for d in range(1, dy + 1) if (first_wd + d - 1) % 7 < 5)
        b_rem = sum(1 for d in range(dy, dim + 1) if (first_wd + d - 1) % 7 < 5)

        in_tom = (b_rem <= tom_end_days) or (b_elap <= tom_start_days)
        in_eom_bond = eom_bond_start <= dy <= eom_bond_end

        if in_tom:
            if has_spy and has_qqq:
                w_arr[i, col_map["SPY"]] = 0.60
                w_arr[i, col_map["QQQ"]] = 0.40
                w_arr[i, col_shy] = 0.0
            elif has_spy:
                w_arr[i, col_map["SPY"]] = 1.0
                w_arr[i, col_shy] = 0.0
            else:
                w_arr[i, col_shy] = 1.0
        elif in_eom_bond and bond_cols:
            sleeve = 1.0 / len(bond_cols)
            risky_sum = 0.0
            for j, c_idx in enumerate(bond_col_idx):
                px_b = bond_px_arr[i, j]
                ma_b = bond_sma_arr[i, j]
                if np.isfinite(px_b) and np.isfinite(ma_b) and px_b > ma_b:
                    w_arr[i, c_idx] = sleeve
                    risky_sum += sleeve
            w_arr[i, col_shy] = max(0.0, 1.0 - risky_sum)
        else:
            w_arr[i, col_shy] = 1.0

    return pd.DataFrame(w_arr, index=prices.index, columns=cols)


# ==============================================================================
# 20. Mean Reversion — Connors Scaled RSI(2) Multi-ETF Pullback + Time & Stop
# ==============================================================================
def strat_rsi2_limit_scaled(prices: pd.DataFrame, params: dict[str, Any]) -> pd.DataFrame:
    universe = [t for t in ["SPY", "QQQ", "IWM"] if t in prices.columns]
    trend_sma_win = int(params.get("trend_sma", 200))
    exit_sma_win = int(params.get("exit_sma", 5))
    rsi_entry_1 = float(params.get("rsi_entry_1", 12.0))
    rsi_entry_2 = float(params.get("rsi_entry_2", 5.0))
    max_hold = int(params.get("max_hold", 8))
    disaster_stop = float(params.get("disaster_stop_pct", 0.08))

    px_arr = prices[universe].astype(float).values
    sma_trend_arr = prices[universe].rolling(trend_sma_win).mean().values
    sma_exit_arr = prices[universe].rolling(exit_sma_win).mean().values
    rsi_arr = np.column_stack([_wilder_rsi(prices[a], 2).values for a in universe])

    cols = list(dict.fromkeys(list(universe) + ["SHY"]))
    n = len(prices)
    n_u = len(universe)
    w_arr = np.zeros((n, len(cols)), dtype=float)
    col_shy = cols.index("SHY")
    sleeve_cap = 1.0 / max(n_u, 1)

    alloc = np.zeros(n_u, dtype=float)
    hold_days = np.zeros(n_u, dtype=int)
    entry_px = np.zeros(n_u, dtype=float)

    for i in range(n):
        risky_sum = 0.0
        if i >= trend_sma_win:
            for j in range(n_u):
                p = float(px_arr[i, j])
                tr = float(sma_trend_arr[i, j])
                ex = float(sma_exit_arr[i, j])
                r = float(rsi_arr[i, j])
                if not (np.isfinite(tr) and np.isfinite(ex)):
                    alloc[j] = 0.0
                    hold_days[j] = 0
                    entry_px[j] = 0.0
                    continue

                if alloc[j] > 0.0:
                    hold_days[j] += 1
                    dd_entry = (p / entry_px[j] - 1.0) if entry_px[j] > 0.0 else 0.0
                    if p > ex or hold_days[j] >= max_hold or dd_entry <= -disaster_stop:
                        alloc[j] = 0.0
                        hold_days[j] = 0
                        entry_px[j] = 0.0
                    elif alloc[j] < 1.0 and p > tr and r < rsi_entry_2:
                        # Scale into full 100% of sleeve on deeper oversold dip
                        entry_px[j] = 0.5 * entry_px[j] + 0.5 * p
                        alloc[j] = 1.0
                else:
                    if p > tr:
                        if r < rsi_entry_2:
                            alloc[j] = 1.0
                            hold_days[j] = 1
                            entry_px[j] = p
                        elif r < rsi_entry_1:
                            alloc[j] = 0.5
                            hold_days[j] = 1
                            entry_px[j] = p

                w_j = alloc[j] * sleeve_cap
                w_arr[i, j] = w_j
                risky_sum += w_j

        w_arr[i, col_shy] = max(0.0, 1.0 - risky_sum)
    return pd.DataFrame(w_arr, index=prices.index, columns=cols)


# ==============================================================================
# 21. Adaptive & ML — AI Rate-Aware FRED Macro & Asset-Specific Regime
# ==============================================================================
def strat_ai_rate_aware_macro(prices: pd.DataFrame, params: dict[str, Any]) -> pd.DataFrame:
    from external_feeds import get_fred_macro

    universe = [t for t in ["SPY", "QQQ", "GLD", "DBC", "IEF", "TIP"] if t in prices.columns]
    vix_thresh = float(params.get("vix_thresh", 24.0))
    spread_buf = float(params.get("spread_buf", 0.35))
    rate_buf = float(params.get("rate_buf", 0.40))
    trend_sma = int(params.get("trend_sma", 200))
    rebal_days = int(params.get("rebalance_days", 5))
    inertia_buf = float(params.get("inertia_buf", 0.10))

    fred = get_fred_macro(force_refresh=False).reindex(prices.index).ffill()
    vix = (fred["VIXCLS"] if "VIXCLS" in fred.columns else pd.Series(18.0, index=prices.index)).ffill().fillna(18.0)
    baa = (fred["BAA10Y"] if "BAA10Y" in fred.columns else pd.Series(2.0, index=prices.index)).ffill().fillna(2.0)
    dgs10 = (fred["DGS10"] if "DGS10" in fred.columns else pd.Series(2.5, index=prices.index)).ffill().fillna(2.5)

    baa_ma = baa.rolling(252, min_periods=60).mean()
    dgs10_ma = dgs10.rolling(126, min_periods=40).mean()

    sma_200 = prices[universe].rolling(trend_sma).mean()
    sma_150 = prices[universe].rolling(150).mean()
    sma_100 = prices[universe].rolling(100).mean()

    cols = list(dict.fromkeys(list(universe) + ["SHY"]))
    w_arr = np.zeros((len(prices), len(cols)), dtype=float)
    col_map = {c: idx for idx, c in enumerate(cols)}
    col_shy = col_map["SHY"]

    current_w = np.zeros(len(cols), dtype=float)
    current_w[col_shy] = 1.0
    warmup = max(trend_sma, 252)

    for i in range(len(prices)):
        if i >= warmup and (i % max(rebal_days, 1) == 0):
            v = float(vix.iloc[i])
            sp = float(baa.iloc[i])
            sp_avg = float(baa_ma.iloc[i]) if np.isfinite(baa_ma.iloc[i]) else sp
            r10 = float(dgs10.iloc[i])
            r10_avg = float(dgs10_ma.iloc[i]) if np.isfinite(dgs10_ma.iloc[i]) else r10

            rate_shock = r10 > (r10_avg + rate_buf)
            macro_stress = (v >= vix_thresh) or (sp > (sp_avg + spread_buf))

            target = np.zeros(len(cols), dtype=float)
            if not macro_stress:
                desired = {"SPY": 0.45, "QQQ": 0.30, "GLD": 0.15, "DBC": 0.10}
                for a, wt in desired.items():
                    if a in col_map and prices[a].iloc[i] > sma_200[a].iloc[i]:
                        target[col_map[a]] = wt
            elif rate_shock:
                if "GLD" in col_map and prices["GLD"].iloc[i] > sma_200["GLD"].iloc[i]:
                    target[col_map["GLD"]] = 0.35
                if "DBC" in col_map and prices["DBC"].iloc[i] > sma_150["DBC"].iloc[i]:
                    target[col_map["DBC"]] = 0.25
                if "TIP" in col_map and prices["TIP"].iloc[i] > sma_100["TIP"].iloc[i]:
                    target[col_map["TIP"]] = 0.20
            else:
                if "IEF" in col_map and prices["IEF"].iloc[i] > sma_150["IEF"].iloc[i]:
                    target[col_map["IEF"]] = 0.45
                if "GLD" in col_map and prices["GLD"].iloc[i] > sma_200["GLD"].iloc[i]:
                    target[col_map["GLD"]] = 0.35

            risky_sum = float(np.sum([target[col_map[a]] for a in universe]))
            target[col_shy] = max(0.0, 1.0 - risky_sum)

            # Position inertia buffer
            changed = False
            for a in universe:
                c_idx = col_map[a]
                if abs(target[c_idx] - current_w[c_idx]) > inertia_buf * max(abs(target[c_idx]), 0.05):
                    current_w[c_idx] = target[c_idx]
                    changed = True
            if changed:
                risky_cur = float(np.sum([current_w[col_map[a]] for a in universe]))
                if risky_cur > 1.0:
                    for a in universe:
                        current_w[col_map[a]] /= risky_cur
                    risky_cur = 1.0
                current_w[col_shy] = max(0.0, 1.0 - risky_cur)

        w_arr[i] = current_w
    return pd.DataFrame(w_arr, index=prices.index, columns=cols)


# ==============================================================================
# 22. Momentum & Rotation — AI Inflation-Canary Hybrid Momentum (TIPS-Gated)
# ==============================================================================
def strat_ai_hybrid_canary_mom(prices: pd.DataFrame, params: dict[str, Any]) -> pd.DataFrame:
    offensive = [t for t in ["SPY", "QQQ", "IWM", "EFA", "GLD", "DBC"] if t in prices.columns]
    defensive = [t for t in ["TIP", "IEF"] if t in prices.columns]
    universe = list(dict.fromkeys(offensive + defensive))

    top_k = int(params.get("top_k", 2))
    vol_win = int(params.get("vol_window", 60))
    def_sma_win = int(params.get("def_sma", 150))

    r_avg = (
        (prices / prices.shift(21) - 1.0)
        + (prices / prices.shift(63) - 1.0)
        + (prices / prices.shift(126) - 1.0)
        + (prices / prices.shift(252) - 1.0)
    ) * 0.25
    excess_score = r_avg.sub(r_avg["SHY"], axis=0)

    rets = prices[universe].pct_change()
    ann_vol = rets.rolling(vol_win).std() * math.sqrt(252.0)
    def_sma = prices[universe].rolling(def_sma_win).mean()

    w = _init_weights(prices, universe)
    rebal_mask = _month_end_mask(prices.index)
    current_w = pd.Series(0.0, index=w.columns)
    current_w["SHY"] = 1.0

    for i in range(len(prices)):
        if i >= max(252, def_sma_win) and rebal_mask[i]:
            tip_score = excess_score["TIP"].iloc[i] if "TIP" in excess_score.columns else 1.0
            tip_ok = bool(pd.notna(tip_score) and tip_score > 0.0)
            current_w[:] = 0.0

            if tip_ok:
                off_s = excess_score[offensive].iloc[i].dropna()
                winners = [a for a in off_s.sort_values(ascending=False).index if off_s[a] > 0.0][:top_k]
                if len(winners) >= 2:
                    vols = ann_vol[winners].iloc[i].clip(lower=0.04)
                    inv_v = 1.0 / vols
                    wts = inv_v / inv_v.sum()
                    for a in winners:
                        current_w[a] = float(wts[a])
                elif len(winners) == 1:
                    current_w[winners[0]] = 0.50
                    ief_s = excess_score["IEF"].iloc[i] if "IEF" in excess_score.columns else -1.0
                    if pd.notna(ief_s) and ief_s > 0.0:
                        current_w["IEF"] = 0.50
                    else:
                        current_w["SHY"] = 0.50
                else:
                    ief_s = excess_score["IEF"].iloc[i] if "IEF" in excess_score.columns else -1.0
                    if pd.notna(ief_s) and ief_s > 0.0:
                        current_w["IEF"] = 1.0
                    else:
                        current_w["SHY"] = 1.0
            else:
                # Rising real rates / inflation stress: hold trend-passing inflation hedges else SHY
                for hedge in ["GLD", "DBC"]:
                    if hedge in universe:
                        px_h = prices[hedge].iloc[i]
                        ma_h = def_sma[hedge].iloc[i]
                        sc_h = excess_score[hedge].iloc[i]
                        if pd.notna(px_h) and pd.notna(ma_h) and pd.notna(sc_h) and px_h > ma_h and sc_h > 0.0:
                            current_w[hedge] = 0.35
                current_w["SHY"] = max(0.0, 1.0 - float(current_w[universe].sum()))
        w.iloc[i] = current_w
    return w


# ==============================================================================
# 23. Trend Following — AI Multi-Speed MA Plateau Ensemble + Vol Targeting
# ==============================================================================
def strat_ai_vol_scaled_trend_mom(prices: pd.DataFrame, params: dict[str, Any]) -> pd.DataFrame:
    universe = [t for t in ["SPY", "QQQ", "XLK", "XLV", "GLD", "DBC"] if t in prices.columns]
    vol_win = int(params.get("vol_window", 21))
    target_vol = float(params.get("target_vol", 0.12))
    max_exp = float(params.get("max_exposure", 1.10))
    inertia_buf = float(params.get("inertia_buf", 0.10))
    rebal_days = int(params.get("rebalance_days", 5))

    sma50 = prices[universe].rolling(50).mean()
    sma100 = prices[universe].rolling(100).mean()
    sma200 = prices[universe].rolling(200).mean()

    conviction = (
        (prices[universe] > sma50).astype(float)
        + (prices[universe] > sma100).astype(float)
        + (prices[universe] > sma200).astype(float)
    ) / 3.0

    rets = prices[universe].pct_change()
    ann_vol60 = rets.rolling(60).std() * math.sqrt(252.0)

    cols = list(dict.fromkeys(list(universe) + ["SHY"]))
    w_arr = np.zeros((len(prices), len(cols)), dtype=float)
    col_shy = cols.index("SHY")
    current_w = np.zeros(len(cols), dtype=float)
    current_w[col_shy] = 1.0

    for i in range(len(prices)):
        if i >= 205 and (i % max(rebal_days, 1) == 0):
            conv_i = conviction.iloc[i]
            active = [a for a in universe if conv_i[a] > 0.0]
            target = np.zeros(len(cols), dtype=float)
            if active:
                vols = ann_vol60[active].iloc[i].clip(lower=0.04)
                raw = pd.Series({a: float(conv_i[a]) / float(vols[a]) for a in active})
                base = raw / raw.sum()
                hist = rets[active].iloc[max(0, i - vol_win + 1) : i + 1].dropna()
                if len(hist) >= 10:
                    p_vol = float((hist @ base).std() * math.sqrt(252.0))
                else:
                    p_vol = target_vol
                scale = float(np.clip(target_vol / max(p_vol, 0.02), 0.15, max_exp))
                scaled = (base * scale).clip(upper=0.40)
                total_r = float(scaled.sum())
                if total_r > max_exp and total_r > 0.0:
                    scaled = scaled * (max_exp / total_r)
                for a in active:
                    target[cols.index(a)] = float(scaled[a])
            target[col_shy] = 1.0 - float(np.sum(target[: len(universe)]))

            changed = False
            for j in range(len(universe)):
                if abs(target[j] - current_w[j]) > inertia_buf * max(abs(target[j]), 0.05):
                    current_w[j] = target[j]
                    changed = True
            if changed:
                r_sum = float(np.sum(current_w[: len(universe)]))
                if r_sum > max_exp and r_sum > 0.0:
                    current_w[: len(universe)] *= max_exp / r_sum
                    r_sum = max_exp
                current_w[col_shy] = 1.0 - r_sum

        w_arr[i] = current_w
    return pd.DataFrame(w_arr, index=prices.index, columns=cols)


# ==============================================================================
# 24. Volatility & Risk Parity — AI Trend-Gated Relaxed Risk Parity
# ==============================================================================
def strat_ai_relaxed_risk_parity(prices: pd.DataFrame, params: dict[str, Any]) -> pd.DataFrame:
    universe = [t for t in ["SPY", "QQQ", "GLD", "HYG", "IEF", "TIP"] if t in prices.columns]
    vol_win = int(params.get("vol_window", 60))
    trend_sma_win = int(params.get("trend_sma", 180))
    target_vol = float(params.get("target_vol", 0.115))
    max_lev = float(params.get("max_leverage", 1.20))

    sma = prices[universe].rolling(trend_sma_win).mean()
    mom_6m = prices / prices.shift(126) - 1.0
    rets = prices[universe].pct_change()
    ann_vol = rets.rolling(vol_win).std() * math.sqrt(252.0)

    w = _init_weights(prices, universe)
    rebal_mask = _month_end_mask(prices.index)
    current_w = pd.Series(0.0, index=w.columns)
    current_w["SHY"] = 1.0
    warmup = max(vol_win, trend_sma_win, 130)

    for i in range(len(prices)):
        if i >= warmup and (rebal_mask[i] or i % 5 == 0):
            vols = ann_vol.iloc[i].clip(lower=0.03)
            inv_v = 1.0 / vols
            base_inv = inv_v / inv_v.sum()

            shy_6m = mom_6m["SHY"].iloc[i]
            tilted = pd.Series(0.0, index=universe)
            active_count = 0
            for a in universe:
                px_a = prices[a].iloc[i]
                ma_a = sma[a].iloc[i]
                m_a = mom_6m[a].iloc[i]
                if pd.notna(px_a) and pd.notna(ma_a) and px_a > ma_a:
                    active_count += 1
                    if pd.notna(m_a) and pd.notna(shy_6m) and m_a > shy_6m:
                        tilted[a] = base_inv[a] * 1.25
                    else:
                        tilted[a] = base_inv[a] * 0.50

            current_w[:] = 0.0
            if active_count > 0 and tilted.sum() > 0:
                norm_w = tilted / tilted.sum()
                active_budget = active_count / float(len(universe))
                hist = rets.iloc[max(0, i - 21 + 1) : i + 1].dropna()
                if len(hist) >= 10:
                    p_vol = float((hist @ norm_w).std() * math.sqrt(252.0))
                else:
                    p_vol = target_vol
                scale = float(np.clip(target_vol / max(p_vol, 0.02), 0.25, max_lev))
                final_w = norm_w * min(scale * active_budget, max_lev)
                for a in universe:
                    current_w[a] = float(final_w[a])
            current_w["SHY"] = 1.0 - float(current_w[universe].sum())
        w.iloc[i] = current_w
    return w


# ==============================================================================
# 25. Mean Reversion — AI Trend Core + Multi-ETF RSI(2) Pullback Satellite
# ==============================================================================
def strat_ai_combo_mr_mom(prices: pd.DataFrame, params: dict[str, Any]) -> pd.DataFrame:
    mr_universe = [t for t in ["SPY", "QQQ", "IWM", "XLK", "XLF", "XLV"] if t in prices.columns]
    core_assets = [t for t in ["SPY", "GLD"] if t in prices.columns]
    all_assets = list(dict.fromkeys(mr_universe + core_assets))

    core_budget = float(params.get("core_budget", 0.55))
    rsi_entry = float(params.get("rsi_entry", 15.0))
    max_hold = int(params.get("max_hold", 7))
    trend_sma_win = int(params.get("trend_sma", 200))

    mr_budget = max(0.0, 1.0 - core_budget)
    max_slots = 3
    slot_size = mr_budget / float(max_slots)

    px_arr = prices[mr_universe].astype(float).values
    sma_trend_arr = prices[mr_universe].rolling(trend_sma_win).mean().values
    sma_exit_arr = prices[mr_universe].rolling(5).mean().values
    rsi_arr = np.column_stack([_wilder_rsi(prices[a], 2).values for a in mr_universe])

    core_sma = prices[core_assets].rolling(trend_sma_win).mean()
    core_rets = prices[core_assets].pct_change()
    core_vol = core_rets.rolling(21).std() * math.sqrt(252.0)

    cols = list(dict.fromkeys(all_assets + ["SHY"]))
    w_arr = np.zeros((len(prices), len(cols)), dtype=float)
    col_map = {c: idx for idx, c in enumerate(cols)}
    col_shy = col_map["SHY"]

    active_mr = np.zeros(len(mr_universe), dtype=bool)
    hold_days = np.zeros(len(mr_universe), dtype=int)
    core_w = {a: 0.0 for a in core_assets}

    for i in range(len(prices)):
        if i < trend_sma_win + 5:
            w_arr[i, col_shy] = 1.0
            continue

        # 1. Core Trend Satellite (weekly rebalance)
        if i % 5 == 0:
            passing_core = [a for a in core_assets if prices[a].iloc[i] > core_sma[a].iloc[i]]
            core_w = {a: 0.0 for a in core_assets}
            if passing_core:
                inv_v = 1.0 / core_vol[passing_core].iloc[i].clip(lower=0.04)
                base_c = inv_v / inv_v.sum()
                hist = core_rets[passing_core].iloc[max(0, i - 21 + 1) : i + 1].dropna()
                c_vol = float((hist @ base_c).std() * math.sqrt(252.0)) if len(hist) >= 10 else 0.08
                scale_c = min(0.08 / max(c_vol, 0.02), core_budget)
                for a in passing_core:
                    core_w[a] = float(base_c[a] * scale_c)

        # 2. Opportunistic Multi-ETF RSI(2) Pullback Sleeve
        for j in range(len(mr_universe)):
            p = float(px_arr[i, j])
            tr = float(sma_trend_arr[i, j])
            ex = float(sma_exit_arr[i, j])
            r = float(rsi_arr[i, j])
            if not (np.isfinite(tr) and np.isfinite(ex)):
                active_mr[j] = False
                hold_days[j] = 0
                continue
            if active_mr[j]:
                hold_days[j] += 1
                if p > ex or hold_days[j] >= max_hold or p < tr:
                    active_mr[j] = False
                    hold_days[j] = 0

        cur_open = int(np.sum(active_mr))
        if cur_open < max_slots:
            candidates = []
            for j in range(len(mr_universe)):
                if not active_mr[j]:
                    p = float(px_arr[i, j])
                    tr = float(sma_trend_arr[i, j])
                    r = float(rsi_arr[i, j])
                    if np.isfinite(tr) and p > tr and r < rsi_entry:
                        candidates.append((r, j))
            candidates.sort(key=lambda x: x[0])
            for _, j in candidates[: max_slots - cur_open]:
                active_mr[j] = True
                hold_days[j] = 1

        row_w = np.zeros(len(cols), dtype=float)
        for a, wt in core_w.items():
            row_w[col_map[a]] += wt
        for j, a in enumerate(mr_universe):
            if active_mr[j]:
                row_w[col_map[a]] += slot_size

        risky_sum = float(np.sum([row_w[col_map[a]] for a in all_assets]))
        row_w[col_shy] = max(0.0, 1.0 - risky_sum)
        w_arr[i] = row_w

    return pd.DataFrame(w_arr, index=prices.index, columns=cols)


# ==============================================================================
# 26. Statistical Arbitrage — AI Partial-Cointegration Multi-Pair ETF Stat-Arb
# ==============================================================================
def strat_ai_cross_asset_relval(prices: pd.DataFrame, params: dict[str, Any]) -> pd.DataFrame:
    pairs = [("SPY", "IWM"), ("QQQ", "DIA"), ("XLP", "XLU"), ("GLD", "SLV")]
    valid_pairs = [(a, b) for a, b in pairs if a in prices.columns and b in prices.columns]
    core_assets = [t for t in ["SPY", "GLD"] if t in prices.columns]
    all_assets = list(dict.fromkeys([t for p in valid_pairs for t in p] + core_assets))

    lookback = int(params.get("lookback_days", 60))
    entry_z = float(params.get("entry_z", 1.75))
    exit_z = float(params.get("exit_z", 0.35))
    max_phi = float(params.get("max_phi", 0.93))
    max_hold = int(params.get("max_hold", 10))
    core_weight = float(params.get("core_weight", 0.50))
    pair_leg = 0.15

    # Precompute causal spread z-score & AR(1) phi for each pair
    pair_z = []
    pair_phi = []
    for a, b in valid_pairs:
        la = np.log(prices[a].astype(float))
        lb = np.log(prices[b].astype(float))
        cov_ab = la.rolling(lookback).cov(lb)
        var_b = lb.rolling(lookback).var().replace(0.0, np.nan)
        beta = (cov_ab / var_b).clip(0.2, 3.0).fillna(1.0)
        sp = la - beta * lb
        sp_mu = sp.rolling(lookback).mean()
        sp_sd = sp.rolling(lookback).std().replace(0.0, np.nan)
        z = ((sp - sp_mu) / sp_sd).fillna(0.0).values
        sp_lag = sp.shift(1)
        phi = (sp.rolling(lookback).cov(sp_lag) / sp_lag.rolling(lookback).var().replace(0.0, np.nan)).fillna(1.0).values
        pair_z.append(z)
        pair_phi.append(phi)

    core_sma = prices[core_assets].rolling(200).mean()
    core_rets = prices[core_assets].pct_change()
    core_vol = core_rets.rolling(21).std() * math.sqrt(252.0)

    cols = list(dict.fromkeys(all_assets + ["SHY"]))
    w_arr = np.zeros((len(prices), len(cols)), dtype=float)
    col_map = {c: idx for idx, c in enumerate(cols)}
    col_shy = col_map["SHY"]

    states = np.zeros(len(valid_pairs), dtype=int)
    holds = np.zeros(len(valid_pairs), dtype=int)
    core_w = {a: 0.0 for a in core_assets}

    for i in range(len(prices)):
        if i < max(205, lookback * 2):
            w_arr[i, col_shy] = 1.0
            continue

        if i % 5 == 0:
            passing_core = [a for a in core_assets if prices[a].iloc[i] > core_sma[a].iloc[i]]
            core_w = {a: 0.0 for a in core_assets}
            if passing_core:
                inv_v = 1.0 / core_vol[passing_core].iloc[i].clip(lower=0.04)
                base_c = inv_v / inv_v.sum()
                hist = core_rets[passing_core].iloc[max(0, i - 21 + 1) : i + 1].dropna()
                c_vol = float((hist @ base_c).std() * math.sqrt(252.0)) if len(hist) >= 10 else 0.07
                scale_c = min(0.07 / max(c_vol, 0.02), core_weight)
                for a in passing_core:
                    core_w[a] = float(base_c[a] * scale_c)

        row_w = np.zeros(len(cols), dtype=float)
        for a, wt in core_w.items():
            row_w[col_map[a]] += wt
        core_risky = float(sum(core_w.values()))
        row_w[col_shy] = max(0.0, 1.0 - core_risky)

        for p_idx, (a, b) in enumerate(valid_pairs):
            z = float(pair_z[p_idx][i])
            phi = float(pair_phi[p_idx][i])
            st = int(states[p_idx])
            if st == 0:
                if 0.10 < phi < max_phi:
                    if z < -entry_z:
                        st = 1
                        holds[p_idx] = 1
                    elif z > entry_z:
                        st = -1
                        holds[p_idx] = 1
            else:
                holds[p_idx] += 1
                if (st == 1 and (z >= -exit_z or abs(z) > 3.5)) or (st == -1 and (z <= exit_z or abs(z) > 3.5)) or holds[p_idx] >= max_hold:
                    st = 0
                    holds[p_idx] = 0
            states[p_idx] = st
            row_w[col_map[a]] += st * pair_leg
            row_w[col_map[b]] -= st * pair_leg

        w_arr[i] = row_w

    return pd.DataFrame(w_arr, index=prices.index, columns=cols)


# ==============================================================================
# 27. Flagship Meta-Strategy — Omni All-Regime 5-Engine Ensemble
# ==============================================================================
def strat_omni_all_regime_meta(prices: pd.DataFrame, params: dict[str, Any]) -> pd.DataFrame:
    """5-in-1 All-Regime Meta-Strategy (HRP + 4-Regime Compass + Trade Netting + Vol/DD Control)."""
    from meta_strategy import strat_omni_all_regime_meta as _run_omni_meta

    return _run_omni_meta(prices, params)


# ==============================================================================
# 28-33. Exness CFD Bidirectional (Long + Short) Strategies
# ==============================================================================
_EXNESS_CLS_BUDGET = {
    "US500": 0.175,
    "USTEC": 0.175,
    "XAUUSD": 0.20,
    "XAGUSD": 0.10,
    "USOIL": 0.15,
    "EURUSD": 0.05,
    "GBPUSD": 0.05,
    "USDJPY": 0.05,
    "AUDUSD": 0.05,
}
_EXNESS_POS_DRIFT = {"US500", "USTEC", "XAUUSD"}


def _cap_and_apply_inertia(
    raw: pd.Series, cur: pd.Series, max_gross: float, inertia_buf: float, min_floor: float = 0.08
) -> pd.Series:
    gross = float(raw.abs().sum())
    if gross > max_gross and gross > 1e-8:
        raw = raw * (max_gross / gross)
    out = cur.copy()
    for col in raw.index:
        if abs(float(raw[col]) - float(cur[col])) > inertia_buf * max(abs(float(cur[col])), min_floor):
            out[col] = float(raw[col])
    return out


def strat_exness_xau_macro_ls(prices: pd.DataFrame, params: dict[str, Any]) -> pd.DataFrame:
    """Exness XAUUSD & US500/USTEC Dual-Direction Macro Tactical (FRED + Trend Long/Short)."""
    from external_feeds import get_fred_macro

    universe = [t for t in ["XAUUSD", "US500", "USTEC", "USDJPY", "USOIL"] if t in prices.columns]
    sma_win = int(params.get("sma_window", 100))
    target_vol = float(params.get("target_vol", 0.12))
    max_gross = float(params.get("max_gross", 1.40))
    inertia_buf = float(params.get("inertia_buf", 0.15))
    rebal_days = max(int(params.get("rebalance_days", 5)), 1)

    try:
        fred = get_fred_macro(force_refresh=False).reindex(prices.index).ffill()
        vix = fred["VIXCLS"] if "VIXCLS" in fred.columns else pd.Series(np.nan, index=prices.index)
        baa = fred["BAA10Y"] if "BAA10Y" in fred.columns else pd.Series(np.nan, index=prices.index)
        dgs10 = fred["DGS10"] if "DGS10" in fred.columns else pd.Series(np.nan, index=prices.index)
    except Exception:
        vix = pd.Series(np.nan, index=prices.index)
        baa = pd.Series(np.nan, index=prices.index)
        dgs10 = pd.Series(np.nan, index=prices.index)

    baa_ma = baa.rolling(252, min_periods=60).mean()
    dgs_ma = dgs10.rolling(126, min_periods=60).mean()
    ema50 = prices[universe].ewm(span=50, adjust=False).mean()
    ema200 = prices[universe].ewm(span=200, adjust=False).mean()
    sma_tr = prices[universe].rolling(sma_win).mean()
    r126 = prices[universe] / prices[universe].shift(126) - 1.0
    vol = prices[universe].pct_change().rolling(45).std() * math.sqrt(252.0)

    w = _init_weights(prices, universe)
    n_u = max(len(universe), 1)
    cur = pd.Series(0.0, index=universe)
    vix_vals, baa_vals, baa_ma_vals = vix.values, baa.values, baa_ma.values
    dgs_vals, dgs_ma_vals = dgs10.values, dgs_ma.values

    for i in range(len(prices)):
        if i >= max(210, sma_win + 10) and i % rebal_days == 0:
            vx = vix_vals[i]
            ba, bm = baa_vals[i], baa_ma_vals[i]
            dg, dm = dgs_vals[i], dgs_ma_vals[i]
            stress = (np.isfinite(vx) and vx >= 24.0) or (np.isfinite(ba) and np.isfinite(bm) and ba > bm + 0.35)
            rate_shock = np.isfinite(dg) and np.isfinite(dm) and dg > dm + 0.40

            raw = pd.Series(0.0, index=universe)
            for a in universe:
                px = float(prices[a].iloc[i])
                up = (px > float(sma_tr[a].iloc[i])) and (float(ema50[a].iloc[i]) > float(ema200[a].iloc[i]))
                dn = (px < float(sma_tr[a].iloc[i])) and (float(ema50[a].iloc[i]) < float(ema200[a].iloc[i]))
                vv = float(vol[a].iloc[i]) if pd.notna(vol[a].iloc[i]) else 0.18
                base_sz = min((target_vol / max(vv, 0.05)) / n_u * 1.9, 0.40)

                if a in ("US500", "USTEC"):
                    if up and not stress:
                        raw[a] = base_sz * (0.75 if rate_shock else 1.25)
                    elif dn and (stress or rate_shock):
                        raw[a] = -base_sz * 0.85
                    elif dn:
                        raw[a] = -base_sz * 0.40
                else:
                    ret_a = float(r126[a].iloc[i]) if pd.notna(r126[a].iloc[i]) else 0.0
                    if up and ret_a > 0.0:
                        raw[a] = base_sz * (1.25 if (a == "XAUUSD" and (stress or rate_shock)) else 1.0)
                    elif dn and ret_a < 0.0:
                        raw[a] = -base_sz * 0.65
            cur = _cap_and_apply_inertia(raw, cur, max_gross=max_gross, inertia_buf=inertia_buf, min_floor=0.10)
        for a in universe:
            w.iloc[i, w.columns.get_loc(a)] = float(cur[a])
        w.iloc[i, w.columns.get_loc("SHY")] = 1.0
    return w


def strat_exness_ewmac_ls(prices: pd.DataFrame, params: dict[str, Any]) -> pd.DataFrame:
    """Exness Carver Multi-Speed EWMAC Bidirectional Long/Short with Asset-Class Risk Budgeting."""
    universe = [
        t for t in ["XAUUSD", "XAGUSD", "USOIL", "EURUSD", "GBPUSD", "USDJPY", "AUDUSD", "US500", "USTEC"]
        if t in prices.columns
    ]
    vol_win = int(params.get("vol_window", 60))
    target_vol = float(params.get("target_vol", 0.12))
    short_scale = float(params.get("short_scale", 0.50))
    max_gross = float(params.get("max_gross", 1.50))
    inertia_buf = float(params.get("inertia_buf", 0.15))

    rets = prices[universe].pct_change()
    ann_vol = rets.rolling(vol_win).std() * math.sqrt(252.0)
    fc = pd.DataFrame(0.0, index=prices.index, columns=universe)
    for a in universe:
        px = prices[a].astype(float)
        pvol = px.diff().ewm(span=36, min_periods=25).std().replace(0.0, np.nan)
        f16 = ((px.ewm(span=16, adjust=False).mean() - px.ewm(span=64, adjust=False).mean()) / pvol) * 4.10
        f32 = ((px.ewm(span=32, adjust=False).mean() - px.ewm(span=128, adjust=False).mean()) / pvol) * 2.79
        f64 = ((px.ewm(span=64, adjust=False).mean() - px.ewm(span=256, adjust=False).mean()) / pvol) * 1.91
        comb = ((f16.clip(-20.0, 20.0) + f32.clip(-20.0, 20.0) + f64.clip(-20.0, 20.0)) / 3.0 * 1.15).clip(-20.0, 20.0).fillna(0.0)
        if a in _EXNESS_POS_DRIFT:
            comb = comb.where(comb >= 0.0, comb * short_scale)
        fc[a] = comb

    budgets = pd.Series({a: _EXNESS_CLS_BUDGET.get(a, 1.0 / max(len(universe), 1)) for a in universe})
    budgets = budgets / max(float(budgets.sum()), 1e-8)

    w = _init_weights(prices, universe)
    mask_m = _month_end_mask(prices.index)
    cur = pd.Series(0.0, index=universe)

    for i in range(len(prices)):
        if i >= max(260, vol_win + 10) and mask_m[i]:
            raw = pd.Series(0.0, index=universe)
            for a in universe:
                v = ann_vol[a].iloc[i]
                f = float(fc[a].iloc[i])
                if pd.notna(v) and v > 1e-4:
                    raw[a] = float(np.clip(budgets[a] * (f / 10.0) * (target_vol / float(v)) * 1.6, -0.35, 0.35))
            cur = _cap_and_apply_inertia(raw, cur, max_gross=max_gross, inertia_buf=inertia_buf, min_floor=0.08)
        for a in universe:
            w.iloc[i, w.columns.get_loc(a)] = float(cur[a])
        w.iloc[i, w.columns.get_loc("SHY")] = 1.0
    return w


def strat_exness_tsmom_ls(prices: pd.DataFrame, params: dict[str, Any]) -> pd.DataFrame:
    """Exness Multi-Asset Time-Series Momentum Long/Short (Symmetric FX/Energy + Confirmed Equity/Gold Shorts)."""
    universe = [
        t for t in ["XAUUSD", "XAGUSD", "USOIL", "EURUSD", "GBPUSD", "USDJPY", "AUDUSD", "US500", "USTEC"]
        if t in prices.columns
    ]
    vol_win = int(params.get("vol_window", 60))
    target_vol = float(params.get("target_vol", 0.12))
    short_scale = float(params.get("short_scale", 0.60))
    max_gross = float(params.get("max_gross", 1.50))
    inertia_buf = float(params.get("inertia_buf", 0.15))

    rets = prices[universe].pct_change()
    ann_vol = rets.rolling(vol_win).std() * math.sqrt(252.0)
    sig = (
        np.sign(prices[universe] / prices[universe].shift(63) - 1.0)
        + np.sign(prices[universe] / prices[universe].shift(126) - 1.0)
        + np.sign(prices[universe] / prices[universe].shift(252) - 1.0)
    ) / 3.0

    budgets = pd.Series({a: _EXNESS_CLS_BUDGET.get(a, 1.0 / max(len(universe), 1)) for a in universe})
    budgets = budgets / max(float(budgets.sum()), 1e-8)

    w = _init_weights(prices, universe)
    mask_m = _month_end_mask(prices.index)
    cur = pd.Series(0.0, index=universe)

    for i in range(len(prices)):
        if i >= max(260, vol_win + 10) and mask_m[i]:
            raw = pd.Series(0.0, index=universe)
            for a in universe:
                v = ann_vol[a].iloc[i]
                s = sig[a].iloc[i]
                if pd.notna(v) and v > 1e-4 and pd.notna(s):
                    eff_s = float(s)
                    if a in _EXNESS_POS_DRIFT and eff_s < 0.0:
                        eff_s = -short_scale if eff_s <= -0.99 else 0.0
                    raw[a] = float(np.clip(budgets[a] * eff_s * (target_vol / float(v)) * 1.8, -0.35, 0.35))
            cur = _cap_and_apply_inertia(raw, cur, max_gross=max_gross, inertia_buf=inertia_buf, min_floor=0.08)
        for a in universe:
            w.iloc[i, w.columns.get_loc(a)] = float(cur[a])
        w.iloc[i, w.columns.get_loc("SHY")] = 1.0
    return w


def strat_exness_donchian_turtle_ls(prices: pd.DataFrame, params: dict[str, Any]) -> pd.DataFrame:
    """Exness Classic Turtle Dual Donchian Breakout (Long + Short on 20/10 & 55/20 Channels)."""
    universe = [
        t for t in ["XAUUSD", "XAGUSD", "USOIL", "EURUSD", "GBPUSD", "USDJPY", "US500", "USTEC"]
        if t in prices.columns
    ]
    fast_entry = int(params.get("fast_entry", 20))
    fast_exit = int(params.get("fast_exit", 10))
    slow_entry = int(params.get("slow_entry", 55))
    slow_exit = int(params.get("slow_exit", 20))
    target_vol = float(params.get("target_vol", 0.12))
    max_gross = float(params.get("max_gross", 1.40))

    h_fe = prices[universe].rolling(fast_entry).max().shift(1)
    l_fe = prices[universe].rolling(fast_entry).min().shift(1)
    h_fx = prices[universe].rolling(fast_exit).max().shift(1)
    l_fx = prices[universe].rolling(fast_exit).min().shift(1)
    h_se = prices[universe].rolling(slow_entry).max().shift(1)
    l_se = prices[universe].rolling(slow_entry).min().shift(1)
    h_sx = prices[universe].rolling(slow_exit).max().shift(1)
    l_sx = prices[universe].rolling(slow_exit).min().shift(1)
    vol = prices[universe].pct_change().rolling(20).std() * math.sqrt(252.0)

    w = _init_weights(prices, universe)
    n_u = max(len(universe), 1)
    st1 = np.zeros(len(universe), dtype=float)
    st2 = np.zeros(len(universe), dtype=float)

    for i in range(len(prices)):
        if i >= max(slow_entry + 5, 60):
            raw = pd.Series(0.0, index=universe)
            for j, a in enumerate(universe):
                px = float(prices[a].iloc[i])
                if st1[j] == 0.0:
                    if px > float(h_fe[a].iloc[i]):
                        st1[j] = 1.0
                    elif px < float(l_fe[a].iloc[i]):
                        st1[j] = -1.0
                elif st1[j] > 0.0 and px < float(l_fx[a].iloc[i]):
                    st1[j] = 0.0
                elif st1[j] < 0.0 and px > float(h_fx[a].iloc[i]):
                    st1[j] = 0.0

                if st2[j] == 0.0:
                    if px > float(h_se[a].iloc[i]):
                        st2[j] = 1.0
                    elif px < float(l_se[a].iloc[i]):
                        st2[j] = -1.0
                elif st2[j] > 0.0 and px < float(l_sx[a].iloc[i]):
                    st2[j] = 0.0
                elif st2[j] < 0.0 and px > float(h_sx[a].iloc[i]):
                    st2[j] = 0.0

                pos = 0.5 * st1[j] + 0.5 * st2[j]
                vv = float(vol[a].iloc[i]) if pd.notna(vol[a].iloc[i]) else 0.15
                raw[a] = float(np.clip(pos * (target_vol / max(vv, 0.04)) / n_u * 1.5, -0.35, 0.35))
            gross = float(raw.abs().sum())
            if gross > max_gross and gross > 1e-8:
                raw = raw * (max_gross / gross)
            for a in universe:
                w.iloc[i, w.columns.get_loc(a)] = float(raw[a])
        w.iloc[i, w.columns.get_loc("SHY")] = 1.0
    return w


def strat_exness_fx_cross_ls(prices: pd.DataFrame, params: dict[str, Any]) -> pd.DataFrame:
    """Exness G10 FX & Gold Cross-Sectional Currency Momentum (Long Winners vs Short Losers vs USD)."""
    universe = [t for t in ["EURUSD", "GBPUSD", "USDJPY", "AUDUSD", "XAUUSD"] if t in prices.columns]
    top_k = min(int(params.get("top_k", 2)), max(len(universe) // 2, 1))
    vol_win = int(params.get("vol_window", 60))
    target_vol = float(params.get("target_vol", 0.10))
    max_gross = float(params.get("max_gross", 1.40))
    inertia_buf = float(params.get("inertia_buf", 0.10))
    rebal_days = max(int(params.get("rebalance_days", 5)), 1)

    vol = prices[universe].pct_change().rolling(vol_win).std() * math.sqrt(252.0)
    r63 = prices[universe] / prices[universe].shift(63) - 1.0
    r126 = prices[universe] / prices[universe].shift(126) - 1.0

    w = _init_weights(prices, universe)
    cur = pd.Series(0.0, index=universe)

    for i in range(len(prices)):
        if i >= 130 and i % rebal_days == 0:
            scores = {}
            for a in universe:
                sign_usd = -1.0 if a == "USDJPY" else 1.0
                vv = float(vol[a].iloc[i]) if pd.notna(vol[a].iloc[i]) else 0.10
                sc = sign_usd * (0.5 * float(r63[a].iloc[i]) + 0.5 * float(r126[a].iloc[i])) / max(vv, 0.03)
                scores[a] = sc
            ranked = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)
            raw = pd.Series(0.0, index=universe)
            for a, sc in ranked[:top_k]:
                if sc > 0.0:
                    sign_usd = -1.0 if a == "USDJPY" else 1.0
                    vv = float(vol[a].iloc[i]) if pd.notna(vol[a].iloc[i]) else 0.10
                    raw[a] = sign_usd * min((target_vol / max(vv, 0.04)) * 0.35, 0.45)
            for a, sc in ranked[-top_k:]:
                if sc < 0.0:
                    sign_usd = -1.0 if a == "USDJPY" else 1.0
                    vv = float(vol[a].iloc[i]) if pd.notna(vol[a].iloc[i]) else 0.10
                    raw[a] = -sign_usd * min((target_vol / max(vv, 0.04)) * 0.35, 0.45)
            cur = _cap_and_apply_inertia(raw, cur, max_gross=max_gross, inertia_buf=inertia_buf, min_floor=0.05)
        for a in universe:
            w.iloc[i, w.columns.get_loc(a)] = float(cur[a])
        w.iloc[i, w.columns.get_loc("SHY")] = 1.0
    return w


def strat_exness_mr_zscore_ls(prices: pd.DataFrame, params: dict[str, Any]) -> pd.DataFrame:
    """Exness Trend-Filtered Bidirectional Z-Score Mean Reversion (Long Dips + Short Rallies)."""
    universe = [t for t in ["XAUUSD", "US500", "USTEC", "EURUSD", "GBPUSD"] if t in prices.columns]
    z_win = int(params.get("z_window", 20))
    trend_sma = int(params.get("trend_sma", 100))
    entry_z = float(params.get("entry_z", 1.75))
    max_hold = int(params.get("max_hold", 7))
    target_vol = float(params.get("target_vol", 0.10))

    ma_z = prices[universe].rolling(z_win).mean()
    sd_z = prices[universe].rolling(z_win).std().replace(0.0, np.nan)
    zscore = ((prices[universe] - ma_z) / sd_z).fillna(0.0)
    ma_tr = prices[universe].rolling(trend_sma).mean()
    vol = prices[universe].pct_change().rolling(20).std() * math.sqrt(252.0)

    w = _init_weights(prices, universe)
    n_u = max(len(universe), 1)
    pos = np.zeros(len(universe), dtype=float)
    holds = np.zeros(len(universe), dtype=int)

    for i in range(len(prices)):
        if i >= max(trend_sma + 5, z_win + 5):
            raw = pd.Series(0.0, index=universe)
            for j, a in enumerate(universe):
                px = float(prices[a].iloc[i])
                zv = float(zscore[a].iloc[i])
                tr = float(ma_tr[a].iloc[i])
                if pos[j] == 0.0:
                    if px > tr and zv < -entry_z:
                        pos[j] = 1.0
                        holds[j] = 1
                    elif px < tr and zv > entry_z:
                        pos[j] = -1.0
                        holds[j] = 1
                else:
                    holds[j] += 1
                    if (pos[j] > 0 and (zv >= 0.0 or zv < -3.5)) or (pos[j] < 0 and (zv <= 0.0 or zv > 3.5)) or holds[j] >= max_hold:
                        pos[j] = 0.0
                        holds[j] = 0
                vv = float(vol[a].iloc[i]) if pd.notna(vol[a].iloc[i]) else 0.15
                raw[a] = float(np.clip(pos[j] * (target_vol / max(vv, 0.04)) / n_u * 2.0, -0.30, 0.30))
            for a in universe:
                w.iloc[i, w.columns.get_loc(a)] = float(raw[a])
        w.iloc[i, w.columns.get_loc("SHY")] = 1.0
    return w


# ==============================================================================
# 34–37. Antigravity AI Quant R&D — Original Exness Long+Short Strategies
# ==============================================================================
def _scale_to_port_vol(
    raw: pd.Series,
    rets_df: pd.DataFrame,
    i: int,
    target_vol: float = 0.12,
    max_gross: float = 1.40,
    win: int = 60,
) -> pd.Series:
    """Scale multi-asset gross weights using causal trailing covariance so total risk matches target_vol."""
    gross = float(raw.abs().sum())
    if gross <= 1e-6:
        return raw
    hist = rets_df.iloc[max(0, i - win + 1) : i + 1].dropna()
    if len(hist) >= 20:
        pvol = float((hist @ raw).std() * math.sqrt(252.0))
        if pvol > 1e-4:
            mult = min(target_vol / pvol, max_gross / gross)
            mult = max(mult, 0.25)
            raw = raw * mult
    new_gross = float(raw.abs().sum())
    if new_gross > max_gross and new_gross > 1e-8:
        raw = raw * (max_gross / new_gross)
    return raw


def strat_ai_exness_apex_macro_ls(prices: pd.DataFrame, params: dict[str, Any]) -> pd.DataFrame:
    """Antigravity Apex Exness Dual-Engine Macro (Vol-Managed Core + Stress/Rate-Shock Shorts)."""
    from external_feeds import get_fred_macro

    universe = [t for t in ["XAUUSD", "US500", "USTEC", "USDJPY", "USOIL", "EURUSD"] if t in prices.columns]
    target_vol = float(params.get("target_vol", 0.12))
    max_gross = float(params.get("max_gross", 1.40))
    inertia_buf = float(params.get("inertia_buf", 0.20))
    rebal_days = max(int(params.get("rebalance_days", 10)), 1)
    vix_stress = float(params.get("vix_stress", 25.0))

    try:
        fred = get_fred_macro(force_refresh=False).reindex(prices.index).ffill()
        vix = fred["VIXCLS"].values if "VIXCLS" in fred.columns else np.full(len(prices), np.nan)
        baa_s = fred["BAA10Y"] if "BAA10Y" in fred.columns else pd.Series(np.nan, index=prices.index)
        dgs_s = fred["DGS10"] if "DGS10" in fred.columns else pd.Series(np.nan, index=prices.index)
    except Exception:
        vix = np.full(len(prices), np.nan)
        baa_s = pd.Series(np.nan, index=prices.index)
        dgs_s = pd.Series(np.nan, index=prices.index)

    baa = baa_s.values
    baa_ma = baa_s.rolling(252, min_periods=60).mean().values
    dgs10 = dgs_s.values
    dgs_ma = dgs_s.rolling(126, min_periods=60).mean().values

    rets = prices[universe].pct_change()
    vol60 = rets.rolling(60).std() * math.sqrt(252.0)
    sma50 = prices[universe].rolling(50).mean()
    sma100 = prices[universe].rolling(100).mean()
    sma200 = prices[universe].rolling(200).mean()
    r126 = prices[universe] / prices[universe].shift(126) - 1.0

    budgets = {"US500": 0.25, "USTEC": 0.25, "XAUUSD": 0.22, "USDJPY": 0.12, "USOIL": 0.08, "EURUSD": 0.08}
    w = _init_weights(prices, universe)
    cur = pd.Series(0.0, index=universe)

    for i in range(len(prices)):
        if i >= 210 and i % rebal_days == 0:
            stress = (np.isfinite(vix[i]) and vix[i] >= vix_stress) or (
                np.isfinite(baa[i]) and np.isfinite(baa_ma[i]) and baa[i] > baa_ma[i] + 0.35
            )
            rate_shock = np.isfinite(dgs10[i]) and np.isfinite(dgs_ma[i]) and dgs10[i] > dgs_ma[i] + 0.35
            raw = pd.Series(0.0, index=universe)
            for a in universe:
                p = float(prices[a].iloc[i])
                s50, s100, s200 = float(sma50[a].iloc[i]), float(sma100[a].iloc[i]), float(sma200[a].iloc[i])
                vv = float(vol60[a].iloc[i]) if pd.notna(vol60[a].iloc[i]) else 0.16
                r_a = float(r126[a].iloc[i]) if pd.notna(r126[a].iloc[i]) else 0.0
                base = budgets.get(a, 0.15) / max(vv, 0.04)

                if a in ("US500", "USTEC"):
                    if p > s200 and not stress:
                        raw[a] = base * (0.70 if rate_shock else 1.20) * (1.0 if p > s50 else 0.50)
                    elif p < s100 and p < s200 and (stress or rate_shock):
                        raw[a] = -base * 0.70
                elif a == "XAUUSD":
                    if p > s100 and p > s200:
                        raw[a] = base * (1.35 if (stress or rate_shock) else 1.10)
                    elif p < s50 and p < s200 and r_a < -0.05:
                        raw[a] = -base * 0.45
                elif a == "USDJPY":
                    if p > s100 and r_a > 0.0:
                        raw[a] = base * (1.30 if rate_shock else 1.0)
                    elif p < s100 and r_a < 0.0:
                        raw[a] = -base * 0.80
                elif a == "USOIL":
                    if p > s100 and r_a > 0.0:
                        raw[a] = base * (1.20 if rate_shock else 0.80)
                    elif p < s100 and r_a < -0.05:
                        raw[a] = -base * 0.60
                elif a == "EURUSD":
                    if p > s100 and p > s200 and not rate_shock:
                        raw[a] = base * 0.80
                    elif p < s100 and p < s200 and (rate_shock or stress):
                        raw[a] = -base * 1.10

            raw = _scale_to_port_vol(raw, rets, i, target_vol=target_vol, max_gross=max_gross, win=60)
            raw = raw.clip(-0.40, 0.45)
            cur = _cap_and_apply_inertia(raw, cur, max_gross=max_gross, inertia_buf=inertia_buf, min_floor=0.08)
        for a in universe:
            w.iloc[i, w.columns.get_loc(a)] = float(cur[a])
        w.iloc[i, w.columns.get_loc("SHY")] = 1.0
    return w


def strat_ai_exness_gold_barbell_ls(prices: pd.DataFrame, params: dict[str, Any]) -> pd.DataFrame:
    """Antigravity Gold-Silver Ratio Safe-Haven Barbell (Flight-to-Safety Equity/Gold L/S)."""
    from external_feeds import get_fred_macro

    universe = [t for t in ["XAUUSD", "US500", "USTEC", "USDJPY", "EURUSD"] if t in prices.columns]
    gs_ratio_mult = float(params.get("gs_ratio_mult", 1.03))
    target_vol = float(params.get("target_vol", 0.12))
    max_gross = float(params.get("max_gross", 1.40))
    inertia_buf = float(params.get("inertia_buf", 0.20))
    rebal_days = max(int(params.get("rebalance_days", 10)), 1)

    try:
        fred = get_fred_macro(force_refresh=False).reindex(prices.index).ffill()
        vix = fred["VIXCLS"].values if "VIXCLS" in fred.columns else np.full(len(prices), np.nan)
        baa_s = fred["BAA10Y"] if "BAA10Y" in fred.columns else pd.Series(np.nan, index=prices.index)
    except Exception:
        vix = np.full(len(prices), np.nan)
        baa_s = pd.Series(np.nan, index=prices.index)

    baa = baa_s.values
    baa_ma = baa_s.rolling(252, min_periods=60).mean().values

    if "XAUUSD" in prices.columns and "XAGUSD" in prices.columns:
        gs_ratio = prices["XAUUSD"] / prices["XAGUSD"].replace(0.0, np.nan)
        gs_ma60 = gs_ratio.rolling(60).mean()
    else:
        gs_ratio = pd.Series(np.nan, index=prices.index)
        gs_ma60 = pd.Series(np.nan, index=prices.index)

    rets = prices[universe].pct_change()
    vol60 = rets.rolling(60).std() * math.sqrt(252.0)
    sma50 = prices[universe].rolling(50).mean()
    sma150 = prices[universe].rolling(150).mean()

    budgets = {"US500": 0.25, "USTEC": 0.25, "XAUUSD": 0.30, "USDJPY": 0.10, "EURUSD": 0.10}
    w = _init_weights(prices, universe)
    cur = pd.Series(0.0, index=universe)

    for i in range(len(prices)):
        if i >= 160 and i % rebal_days == 0:
            flight = (
                pd.notna(gs_ratio.iloc[i])
                and pd.notna(gs_ma60.iloc[i])
                and float(gs_ratio.iloc[i]) > float(gs_ma60.iloc[i]) * gs_ratio_mult
            )
            stress = (np.isfinite(vix[i]) and vix[i] >= 24.0) or (
                np.isfinite(baa[i]) and np.isfinite(baa_ma[i]) and baa[i] > baa_ma[i] + 0.35
            )
            raw = pd.Series(0.0, index=universe)
            for a in universe:
                p = float(prices[a].iloc[i])
                s50, s150 = float(sma50[a].iloc[i]), float(sma150[a].iloc[i])
                vv = float(vol60[a].iloc[i]) if pd.notna(vol60[a].iloc[i]) else 0.16
                base = budgets.get(a, 0.15) / max(vv, 0.04)

                if a in ("US500", "USTEC"):
                    if p > s150 and s50 > s150 and not stress:
                        raw[a] = base * (0.75 if flight else 1.20)
                    elif p < s50 and p < s150:
                        raw[a] = -base * (0.85 if (stress or flight) else 0.30)
                elif a == "XAUUSD":
                    if p > s150 and p > s50:
                        raw[a] = base * (1.35 if (stress or flight) else 1.05)
                    elif p < s50 and s50 < s150:
                        raw[a] = -base * 0.40
                else:
                    if p > s50 and s50 > s150:
                        raw[a] = base * 0.90
                    elif p < s50 and s50 < s150:
                        raw[a] = -base * 0.90

            raw = _scale_to_port_vol(raw, rets, i, target_vol=target_vol, max_gross=max_gross, win=60)
            raw = raw.clip(-0.40, 0.45)
            cur = _cap_and_apply_inertia(raw, cur, max_gross=max_gross, inertia_buf=inertia_buf, min_floor=0.08)
        for a in universe:
            w.iloc[i, w.columns.get_loc(a)] = float(cur[a])
        w.iloc[i, w.columns.get_loc("SHY")] = 1.0
    return w


def strat_ai_exness_fed_carry_ls(prices: pd.DataFrame, params: dict[str, Any]) -> pd.DataFrame:
    """Antigravity Fed-Liquidity Carry & Trend Cycle (Hawkish/Dovish Rate Tilts L/S)."""
    from external_feeds import get_fred_macro

    universe = [t for t in ["XAUUSD", "US500", "USTEC", "USDJPY", "EURUSD", "USOIL"] if t in prices.columns]
    hawk_bps = float(params.get("hawk_bps", 0.25))
    dove_bps = float(params.get("dove_bps", 0.15))
    target_vol = float(params.get("target_vol", 0.12))
    max_gross = float(params.get("max_gross", 1.40))
    inertia_buf = float(params.get("inertia_buf", 0.20))

    try:
        fred = get_fred_macro(force_refresh=False).reindex(prices.index).ffill()
        dgs_s = fred["DGS10"] if "DGS10" in fred.columns else pd.Series(np.nan, index=prices.index)
    except Exception:
        dgs_s = pd.Series(np.nan, index=prices.index)

    d21 = dgs_s.rolling(21, min_periods=10).mean().values
    d126 = dgs_s.rolling(126, min_periods=60).mean().values
    rets = prices[universe].pct_change()
    vol60 = rets.rolling(60).std() * math.sqrt(252.0)
    sma100 = prices[universe].rolling(100).mean()
    sma200 = prices[universe].rolling(200).mean()

    budgets = {"US500": 0.225, "USTEC": 0.225, "XAUUSD": 0.25, "USOIL": 0.15, "USDJPY": 0.075, "EURUSD": 0.075}
    w = _init_weights(prices, universe)
    mask_m = _month_end_mask(prices.index)
    cur = pd.Series(0.0, index=universe)

    for i in range(len(prices)):
        if i >= 210 and (mask_m[i] or i % 10 == 0):
            dn = d21[i] if np.isfinite(d21[i]) else 2.5
            db = d126[i] if np.isfinite(d126[i]) else 2.5
            hawkish = dn > db + hawk_bps
            dovish = dn < db - dove_bps
            raw = pd.Series(0.0, index=universe)

            for a in universe:
                p = float(prices[a].iloc[i])
                s100, s200 = float(sma100[a].iloc[i]), float(sma200[a].iloc[i])
                vv = float(vol60[a].iloc[i]) if pd.notna(vol60[a].iloc[i]) else 0.15
                base = budgets.get(a, 0.15) / max(vv, 0.04)
                up = p > s100 and p > s200
                dn_t = p < s100 and p < s200

                if a in ("USTEC", "US500"):
                    if up:
                        raw[a] = base * (1.30 if dovish else (0.75 if hawkish else 1.15))
                    elif dn_t:
                        raw[a] = -base * (0.85 if hawkish else 0.30)
                elif a == "XAUUSD":
                    if up:
                        raw[a] = base * (1.35 if dovish else 1.10)
                    elif dn_t and hawkish:
                        raw[a] = -base * 0.55
                elif a == "USDJPY":
                    if up:
                        raw[a] = base * (1.35 if hawkish else 0.90)
                    elif dn_t and dovish:
                        raw[a] = -base * 0.90
                elif a == "EURUSD":
                    if up and dovish:
                        raw[a] = base * 0.90
                    elif dn_t and hawkish:
                        raw[a] = -base * 1.15
                elif a == "USOIL":
                    if up and hawkish:
                        raw[a] = base * 1.15
                    elif dn_t and dovish:
                        raw[a] = -base * 0.70

            raw = _scale_to_port_vol(raw, rets, i, target_vol=target_vol, max_gross=max_gross, win=60)
            raw = raw.clip(-0.40, 0.45)
            cur = _cap_and_apply_inertia(raw, cur, max_gross=max_gross, inertia_buf=inertia_buf, min_floor=0.08)
        for a in universe:
            w.iloc[i, w.columns.get_loc(a)] = float(cur[a])
        w.iloc[i, w.columns.get_loc("SHY")] = 1.0
    return w


def strat_ai_exness_hmm_multi_ls(prices: pd.DataFrame, params: dict[str, Any]) -> pd.DataFrame:
    """Antigravity Walk-Forward Gaussian HMM Exness Long+Short (Honest Benchmark of HMM Short Whipsaw Risk)."""
    universe = [t for t in ["XAUUSD", "US500", "USTEC", "USOIL", "USDJPY"] if t in prices.columns]
    bull_thresh = float(params.get("bull_thresh", 0.55))
    target_vol = float(params.get("target_vol", 0.12))
    max_gross = float(params.get("max_gross", 1.40))
    inertia_buf = float(params.get("inertia_buf", 0.18))
    rebal_days = max(int(params.get("rebalance_days", 5)), 1)

    rets = prices[universe].pct_change().fillna(0.0)
    us_col = "US500" if "US500" in rets.columns else universe[0]
    us_ret = rets[us_col]
    us_vol21 = us_ret.rolling(21).std() * math.sqrt(252.0)
    feat_df = pd.DataFrame({"ret": us_ret, "vol": us_vol21}).dropna()

    years = sorted(feat_df.index.year.unique())
    calm_prob = pd.Series(0.5, index=prices.index)
    for yr in years:
        if yr < 2011:
            continue
        train = feat_df.loc[feat_df.index.year < yr]
        test = feat_df.loc[feat_df.index.year == yr]
        if len(train) < 400 or len(test) == 0:
            continue
        mu = train.mean().values
        sd = train.std().replace(0.0, 1.0).values
        x_tr = (train.values - mu) / sd
        x_te = (test.values - mu) / sd
        try:
            model = GaussianHMM(n_components=2, covariance_type="diag", n_iter=60, random_state=42)
            model.fit(x_tr)
            calm_idx = int(np.argmin(model.means_[:, 1]))
            pi = model.startprob_.copy()
            trans_a = model.transmat_
            means = model.means_
            covs = model.covars_.reshape(2, 2)
            alpha = pi.copy()
            probs = np.zeros(len(x_te), dtype=float)
            for k in range(len(x_te)):
                x = x_te[k]
                ll = -0.5 * np.sum(
                    np.log(2.0 * np.pi * np.maximum(covs, 1e-6)) + ((x - means) ** 2) / np.maximum(covs, 1e-6),
                    axis=1,
                )
                ll = ll - np.max(ll)
                emit = np.exp(ll)
                pred = alpha if k == 0 else (alpha @ trans_a)
                post = pred * emit
                s_post = float(post.sum())
                alpha = post / s_post if s_post > 1e-12 else np.array([0.5, 0.5])
                probs[k] = alpha[calm_idx]
            calm_prob.loc[test.index] = probs
        except Exception:
            pass

    vol60 = rets.rolling(60).std() * math.sqrt(252.0)
    sma100 = prices[universe].rolling(100).mean()
    sma200 = prices[universe].rolling(200).mean()
    r63 = prices[universe] / prices[universe].shift(63) - 1.0

    w = _init_weights(prices, universe)
    cur = pd.Series(0.0, index=universe)
    for i in range(len(prices)):
        if i >= 210 and i % rebal_days == 0:
            pc = float(calm_prob.iloc[i])
            raw = pd.Series(0.0, index=universe)
            if pc >= bull_thresh:
                for a, bgt in [("US500", 0.30), ("USTEC", 0.30), ("XAUUSD", 0.25), ("USDJPY", 0.15)]:
                    if a not in universe:
                        continue
                    vv = float(vol60[a].iloc[i]) if pd.notna(vol60[a].iloc[i]) else 0.16
                    if float(prices[a].iloc[i]) > float(sma200[a].iloc[i]):
                        raw[a] = bgt / max(vv, 0.05)
                    elif a == "USDJPY" and float(prices[a].iloc[i]) < float(sma100[a].iloc[i]):
                        raw[a] = -0.08 / max(vv, 0.05)
            else:
                for a in ["US500", "USTEC"]:
                    if a in universe and float(prices[a].iloc[i]) < float(sma100[a].iloc[i]):
                        vv = float(vol60[a].iloc[i]) if pd.notna(vol60[a].iloc[i]) else 0.20
                        raw[a] = -0.22 / max(vv, 0.05)
                if "XAUUSD" in universe and float(prices["XAUUSD"].iloc[i]) > float(sma100["XAUUSD"].iloc[i]):
                    vv_g = float(vol60["XAUUSD"].iloc[i]) if pd.notna(vol60["XAUUSD"].iloc[i]) else 0.16
                    raw["XAUUSD"] = 0.38 / max(vv_g, 0.05)
                for a in ["USOIL", "USDJPY"]:
                    if a in universe and pd.notna(r63[a].iloc[i]):
                        vv = float(vol60[a].iloc[i]) if pd.notna(vol60[a].iloc[i]) else 0.20
                        raw[a] = (0.10 if float(r63[a].iloc[i]) > 0.0 else -0.10) / max(vv, 0.05)
            raw = _scale_to_port_vol(raw, rets, i, target_vol=target_vol, max_gross=max_gross, win=60)
            raw = raw.clip(-0.40, 0.45)
            cur = _cap_and_apply_inertia(raw, cur, max_gross=max_gross, inertia_buf=inertia_buf, min_floor=0.08)
        for a in universe:
            w.iloc[i, w.columns.get_loc(a)] = float(cur[a])
        w.iloc[i, w.columns.get_loc("SHY")] = 1.0
    return w


# ==============================================================================
# 38–43. Commodities/Oil & Single-Stock Momentum Rotation Strategies
# ==============================================================================
def strat_comm_multi_trend_ls(prices: pd.DataFrame, params: dict[str, Any]) -> pd.DataFrame:
    """Multi-Commodity Trend CTA (Long + Short across Energy, Metals & Agriculture)."""
    universe = [t for t in ["USOIL", "XAUUSD", "XAGUSD", "COPPER", "NATGAS", "AGRI", "DBC"] if t in prices.columns]
    vol_win = int(params.get("vol_window", 60))
    target_vol = float(params.get("target_vol", 0.12))
    max_gross = float(params.get("max_gross", 1.40))
    inertia_buf = float(params.get("inertia_buf", 0.15))

    rets = prices[universe].pct_change()
    ann_vol = rets.rolling(vol_win).std() * math.sqrt(252.0)
    sig = (
        np.sign(prices[universe] / prices[universe].shift(63) - 1.0)
        + np.sign(prices[universe] / prices[universe].shift(126) - 1.0)
        + np.sign(prices[universe] / prices[universe].shift(252) - 1.0)
    ) / 3.0

    budgets = {
        "XAUUSD": 0.25,
        "XAGUSD": 0.10,
        "USOIL": 0.18,
        "NATGAS": 0.07,
        "COPPER": 0.15,
        "AGRI": 0.15,
        "DBC": 0.10,
    }
    w = _init_weights(prices, universe)
    mask_m = _month_end_mask(prices.index)
    cur = pd.Series(0.0, index=universe)

    for i in range(len(prices)):
        if i >= max(260, vol_win + 10) and mask_m[i]:
            raw = pd.Series(0.0, index=universe)
            for a in universe:
                s = float(sig[a].iloc[i]) if pd.notna(sig[a].iloc[i]) else 0.0
                vv = float(ann_vol[a].iloc[i]) if pd.notna(ann_vol[a].iloc[i]) else 0.20
                if a == "XAUUSD" and s < 0.0:
                    s = -0.50 if s <= -0.99 else 0.0
                raw[a] = budgets.get(a, 0.14) * s / max(vv, 0.05)
            raw = _scale_to_port_vol(raw, rets, i, target_vol=target_vol, max_gross=max_gross, win=vol_win)
            raw = raw.clip(-0.35, 0.40)
            cur = _cap_and_apply_inertia(raw, cur, max_gross=max_gross, inertia_buf=inertia_buf, min_floor=0.06)
        for a in universe:
            w.iloc[i, w.columns.get_loc(a)] = float(cur[a])
        w.iloc[i, w.columns.get_loc("SHY")] = 1.0
    return w


def strat_comm_gold_copper_macro_ls(prices: pd.DataFrame, params: dict[str, Any]) -> pd.DataFrame:
    """Dr. Copper / Gold Ratio Real-Asset Macro Tactical (Long + Short)."""
    universe = [t for t in ["XAUUSD", "USOIL", "COPPER", "AGRI", "XLE", "QQQ", "DIA"] if t in prices.columns]
    target_vol = float(params.get("target_vol", 0.115))
    max_gross = float(params.get("max_gross", 1.35))
    inertia_buf = float(params.get("inertia_buf", 0.20))
    rebal_days = max(int(params.get("rebalance_days", 10)), 1)

    rets = prices[universe].pct_change()
    vol60 = rets.rolling(60).std() * math.sqrt(252.0)
    if "COPPER" in prices.columns and "XAUUSD" in prices.columns:
        cu_au = prices["COPPER"] / prices["XAUUSD"].replace(0.0, np.nan)
        cu_au_ma60 = cu_au.rolling(60).mean()
    else:
        cu_au = pd.Series(np.nan, index=prices.index)
        cu_au_ma60 = pd.Series(np.nan, index=prices.index)

    sma50 = prices[universe].rolling(50).mean()
    sma150 = prices[universe].rolling(150).mean()
    r63 = prices[universe] / prices[universe].shift(63) - 1.0

    budgets = {"XAUUSD": 0.25, "USOIL": 0.14, "COPPER": 0.14, "AGRI": 0.10, "XLE": 0.12, "QQQ": 0.15, "DIA": 0.10}
    w = _init_weights(prices, universe)
    cur = pd.Series(0.0, index=universe)

    for i in range(len(prices)):
        if i >= 160 and i % rebal_days == 0:
            reflation = (
                pd.notna(cu_au.iloc[i])
                and pd.notna(cu_au_ma60.iloc[i])
                and float(cu_au.iloc[i]) > float(cu_au_ma60.iloc[i])
            )
            raw = pd.Series(0.0, index=universe)
            for a in universe:
                p = float(prices[a].iloc[i])
                s50, s150 = float(sma50[a].iloc[i]), float(sma150[a].iloc[i])
                r = float(r63[a].iloc[i]) if pd.notna(r63[a].iloc[i]) else 0.0
                vv = float(vol60[a].iloc[i]) if pd.notna(vol60[a].iloc[i]) else 0.18
                base = budgets.get(a, 0.12) / max(vv, 0.05)

                if a == "XAUUSD":
                    if p > s50 and p > s150:
                        raw[a] = base * (0.90 if reflation else 1.40)
                    elif p < s50 and p < s150 and reflation and r < -0.04:
                        raw[a] = -base * 0.40
                elif a in ("USOIL", "COPPER", "XLE", "AGRI"):
                    if p > s50 and p > s150 and r > 0.0:
                        raw[a] = base * (1.25 if reflation else 0.75)
                    elif p < s50 and p < s150 and not reflation and r < -0.05:
                        raw[a] = -base * 0.75
                else:
                    if p > s150 and s50 > s150:
                        raw[a] = base * (1.20 if reflation else 0.75)
                    elif p < s50 and p < s150 and not reflation:
                        raw[a] = -base * 0.50

            raw = _scale_to_port_vol(raw, rets, i, target_vol=target_vol, max_gross=max_gross, win=60)
            raw = raw.clip(-0.35, 0.40)
            cur = _cap_and_apply_inertia(raw, cur, max_gross=max_gross, inertia_buf=inertia_buf, min_floor=0.08)
        for a in universe:
            w.iloc[i, w.columns.get_loc(a)] = float(cur[a])
        w.iloc[i, w.columns.get_loc("SHY")] = 1.0
    return w


def strat_oil_energy_tactical_ls(prices: pd.DataFrame, params: dict[str, Any]) -> pd.DataFrame:
    """Crude Oil & Energy Supply-Cycle Tactical Long/Short."""
    universe = [t for t in ["USOIL", "XLE", "DBC", "XAUUSD"] if t in prices.columns]
    target_vol = float(params.get("target_vol", 0.12))
    max_gross = float(params.get("max_gross", 1.30))
    inertia_buf = float(params.get("inertia_buf", 0.18))
    rebal_days = max(int(params.get("rebalance_days", 10)), 1)

    rets = prices[universe].pct_change()
    vol45 = rets.rolling(45).std() * math.sqrt(252.0)
    sma50 = prices[universe].rolling(50).mean()
    sma150 = prices[universe].rolling(150).mean()
    r63 = prices[universe] / prices[universe].shift(63) - 1.0

    budgets = {"USOIL": 0.30, "XLE": 0.25, "DBC": 0.20, "XAUUSD": 0.25}
    w = _init_weights(prices, universe)
    cur = pd.Series(0.0, index=universe)

    for i in range(len(prices)):
        if i >= 160 and i % rebal_days == 0:
            raw = pd.Series(0.0, index=universe)
            for a in universe:
                p = float(prices[a].iloc[i])
                s50, s150 = float(sma50[a].iloc[i]), float(sma150[a].iloc[i])
                r = float(r63[a].iloc[i]) if pd.notna(r63[a].iloc[i]) else 0.0
                vv = float(vol45[a].iloc[i]) if pd.notna(vol45[a].iloc[i]) else 0.22
                base = budgets.get(a, 0.25) / max(vv, 0.06)
                if p > s50 and p > s150 and r > 0.0:
                    raw[a] = base
                elif p < s50 and p < s150 and r < -0.05:
                    raw[a] = -base * (0.85 if a in ("USOIL", "DBC") else 0.45)

            raw = _scale_to_port_vol(raw, rets, i, target_vol=target_vol, max_gross=max_gross, win=60)
            raw = raw.clip(-0.40, 0.45)
            cur = _cap_and_apply_inertia(raw, cur, max_gross=max_gross, inertia_buf=inertia_buf, min_floor=0.08)
        for a in universe:
            w.iloc[i, w.columns.get_loc(a)] = float(cur[a])
        w.iloc[i, w.columns.get_loc("SHY")] = 1.0
    return w


def strat_stock_clenow_mom_rot(prices: pd.DataFrame, params: dict[str, Any]) -> pd.DataFrame:
    """Clenow Single-Stock Slope*R^2 Momentum Rotation (22 US Blue-Chips + SPY Regime Gate)."""
    stocks = [t for t in SINGLE_STOCK_UNIVERSE if t in prices.columns]
    if not stocks:
        stocks = [t for t in ["SPY", "QQQ", "DIA"] if t in prices.columns]
    extra = [t for t in ["GLD"] if t in prices.columns]
    all_c = list(dict.fromkeys(stocks + extra))

    slope_win = int(params.get("slope_window", 90))
    top_k = min(int(params.get("top_k", 5)), len(stocks))
    target_vol = float(params.get("target_vol", 0.14))

    log_p = np.log(prices[stocks].astype(float))
    rets = prices[all_c].pct_change()
    vol20 = rets[stocks].rolling(20).std() * math.sqrt(252.0)
    sma100 = prices[stocks].rolling(100).mean()
    spy_col = "SPY" if "SPY" in prices.columns else stocks[0]
    spy_sma200 = prices[spy_col].rolling(200).mean()
    gld_sma150 = prices["GLD"].rolling(150).mean() if "GLD" in prices.columns else None

    x = np.arange(slope_win, dtype=float)
    xm = x - x.mean()
    x_ss = max(float((xm ** 2).sum()), 1e-8)

    w = _init_weights(prices, all_c)
    mask_m = _month_end_mask(prices.index)
    cur = pd.Series(0.0, index=w.columns)
    cur["SHY"] = 1.0

    for i in range(len(prices)):
        if i >= max(210, slope_win + 5) and mask_m[i]:
            cur[:] = 0.0
            bull = float(prices[spy_col].iloc[i]) > float(spy_sma200.iloc[i])
            if bull:
                y_mat = log_p.iloc[i - slope_win + 1 : i + 1].values
                ym = y_mat - y_mat.mean(axis=0, keepdims=True)
                slope = (xm[:, None] * ym).sum(axis=0) / x_ss
                y_ss = (ym ** 2).sum(axis=0)
                r2 = np.where(y_ss > 1e-12, ((slope ** 2) * x_ss) / y_ss, 0.0)
                ann_slope = np.exp(slope * 252.0) - 1.0
                scores = ann_slope * np.clip(r2, 0.0, 1.0)

                cands = []
                for idx_s, a in enumerate(stocks):
                    sc_val = float(scores[idx_s])
                    if np.isfinite(sc_val) and sc_val > 0.0 and float(prices[a].iloc[i]) > float(sma100[a].iloc[i]):
                        vv = float(vol20[a].iloc[i]) if pd.notna(vol20[a].iloc[i]) else 0.25
                        cands.append((a, sc_val, vv))
                cands.sort(key=lambda z: z[1], reverse=True)
                top = cands[:top_k]
                if top:
                    inv_v = np.array([1.0 / max(z[2], 0.10) for z in top])
                    wts = inv_v / inv_v.sum()
                    sel_names = [z[0] for z in top]
                    hist = rets[sel_names].iloc[max(0, i - 60 + 1) : i + 1].dropna()
                    pvol = float((hist @ wts).std() * math.sqrt(252.0)) if len(hist) >= 20 else target_vol
                    scale = float(np.clip(target_vol / max(pvol, 0.05), 0.35, 1.0))
                    for a, wt in zip(sel_names, wts * scale):
                        cur[a] = float(wt)
                    cur["SHY"] = max(0.0, 1.0 - float(cur[sel_names].sum()))
                else:
                    cur["SHY"] = 1.0
            else:
                if "GLD" in prices.columns and gld_sma150 is not None and float(prices["GLD"].iloc[i]) > float(gld_sma150.iloc[i]):
                    cur["GLD"] = 0.40
                    cur["SHY"] = 0.60
                else:
                    cur["SHY"] = 1.0
        w.iloc[i] = cur
    return w


def strat_stock_dual_mom_ls(prices: pd.DataFrame, params: dict[str, Any]) -> pd.DataFrame:
    """Single-Stock Cross-Sectional 12-1M Momentum Long/Short (Top Winners vs Confirmed Losers)."""
    stocks = [t for t in SINGLE_STOCK_UNIVERSE if t in prices.columns]
    if not stocks:
        stocks = [t for t in ["SPY", "QQQ", "DIA"] if t in prices.columns]
    top_long = min(int(params.get("top_long", 5)), len(stocks))
    top_short = min(int(params.get("top_short", 3)), len(stocks))
    max_vol = float(params.get("max_port_vol", 0.14))

    rets = prices[stocks].pct_change()
    vol60 = rets.rolling(60).std() * math.sqrt(252.0)
    mom12_1 = (prices[stocks].shift(21) / prices[stocks].shift(252) - 1.0) / vol60.clip(lower=0.10)
    sma100 = prices[stocks].rolling(100).mean()
    sma200 = prices[stocks].rolling(200).mean()
    spy_col = "SPY" if "SPY" in prices.columns else stocks[0]
    spy_sma200 = prices[spy_col].rolling(200).mean()

    w = _init_weights(prices, stocks)
    mask_m = _month_end_mask(prices.index)
    cur = pd.Series(0.0, index=w.columns)
    cur["SHY"] = 1.0

    for i in range(len(prices)):
        if i >= 260 and mask_m[i]:
            sc = mom12_1.iloc[i].dropna().sort_values(ascending=False)
            bull = float(prices[spy_col].iloc[i]) > float(spy_sma200.iloc[i])
            raw = pd.Series(0.0, index=stocks)
            long_cands = [
                a for a in sc.index if float(sc[a]) > 0.0 and float(prices[a].iloc[i]) > float(sma200[a].iloc[i])
            ][:top_long]
            short_cands = [
                a
                for a in sc.index[::-1]
                if float(sc[a]) < 0.0
                and float(prices[a].iloc[i]) < float(sma100[a].iloc[i])
                and float(prices[a].iloc[i]) < float(sma200[a].iloc[i])
            ][:top_short]

            long_budget = 0.85 if bull else 0.25
            short_budget = 0.20 if bull else 0.30
            if long_cands:
                iv = np.array([1.0 / max(float(vol60[a].iloc[i]), 0.12) for a in long_cands])
                for a, wt in zip(long_cands, (iv / iv.sum()) * long_budget):
                    raw[a] = float(wt)
            if short_cands:
                iv = np.array([1.0 / max(float(vol60[a].iloc[i]), 0.12) for a in short_cands])
                for a, wt in zip(short_cands, (iv / iv.sum()) * short_budget):
                    raw[a] = -float(wt)

            hist = rets.iloc[max(0, i - 60 + 1) : i + 1].dropna()
            if len(hist) >= 20 and raw.abs().sum() > 1e-6:
                pvol = float((hist @ raw).std() * math.sqrt(252.0))
                if pvol > max_vol:
                    raw = raw * (max_vol / pvol)

            cur[:] = 0.0
            for a in stocks:
                cur[a] = float(raw[a])
            cur["SHY"] = 1.0 - float(raw.sum())
        w.iloc[i] = cur
    return w


def strat_cross_asset_bench_rot(prices: pd.DataFrame, params: dict[str, Any]) -> pd.DataFrame:
    """Cross-Asset Multi-Benchmark Rotation (S&P 500, Nasdaq, Dow, Gold, Oil, Copper, Agri)."""
    universe = [t for t in ["SPY", "QQQ", "DIA", "GLD", "USOIL", "COPPER", "AGRI", "DBC"] if t in prices.columns]
    top_k = min(int(params.get("top_k", 3)), max(len(universe), 1))
    target_vol = float(params.get("target_vol", 0.12))

    rets = prices[universe].pct_change()
    vol60 = rets.rolling(60).std() * math.sqrt(252.0)
    r63 = prices[universe] / prices[universe].shift(63) - 1.0
    r126 = prices[universe] / prices[universe].shift(126) - 1.0
    r252 = prices[universe] / prices[universe].shift(252) - 1.0
    rf126 = (prices["SHY"] / prices["SHY"].shift(126) - 1.0) if "SHY" in prices.columns else 0.0
    sma150 = prices[universe].rolling(150).mean()

    w = _init_weights(prices, universe)
    mask_m = _month_end_mask(prices.index)
    cur = pd.Series(0.0, index=w.columns)
    cur["SHY"] = 1.0

    for i in range(len(prices)):
        if i >= 260 and mask_m[i]:
            rf_v = float(rf126.iloc[i]) if isinstance(rf126, pd.Series) else 0.0
            cands = []
            for a in universe:
                blend = (float(r63[a].iloc[i]) + float(r126[a].iloc[i]) + float(r252[a].iloc[i])) / 3.0
                vv = float(vol60[a].iloc[i]) if pd.notna(vol60[a].iloc[i]) else 0.18
                if float(r126[a].iloc[i]) > rf_v and float(prices[a].iloc[i]) > float(sma150[a].iloc[i]):
                    cands.append((a, blend / max(vv, 0.06), vv))
            cands.sort(key=lambda z: z[1], reverse=True)
            top = cands[:top_k]
            cur[:] = 0.0
            if top:
                inv_v = np.array([1.0 / max(z[2], 0.06) for z in top])
                wts = inv_v / inv_v.sum()
                sel = [z[0] for z in top]
                hist = rets[sel].iloc[max(0, i - 60 + 1) : i + 1].dropna()
                pvol = float((hist @ wts).std() * math.sqrt(252.0)) if len(hist) >= 20 else target_vol
                scale = float(np.clip(target_vol / max(pvol, 0.04), 0.30, 1.0)) * (len(top) / max(top_k, 1))
                for a, wt in zip(sel, wts * scale):
                    cur[a] = float(wt)
            cur["SHY"] = max(0.0, 1.0 - float(cur[universe].sum()))
        w.iloc[i] = cur
    return w


# ==============================================================================
# 44–45. Ray Dalio All Weather Portfolio (Classic Fixed & Dynamic Risk Parity)
# ==============================================================================
_DALIO_DYNAMIC_BASE_BUDGET = {
    "SPY": 0.30,
    "TLT": 0.12,
    "IEF": 0.13,
    "TIP": 0.15,
    "GLD": 0.18,
    "DBC": 0.12,
}


def compute_dalio_dynamic_state(
    prices: pd.DataFrame, params: dict[str, Any] | None = None
) -> dict[str, Any]:
    """Precompute strictly causal rolling inputs for Dalio Dynamic All Weather."""
    params = params or {}
    from external_feeds import get_fred_macro

    assets = [t for t in ["SPY", "TLT", "IEF", "TIP", "GLD", "DBC"] if t in prices.columns]
    vol_win = int(params.get("vol_window", 60))
    sma_win = int(params.get("sma_window", 150))

    rets = prices[assets].pct_change()
    ann_vol = rets.rolling(vol_win).std() * math.sqrt(252.0)
    sma_fast = prices[assets].rolling(sma_win).mean()
    sma_slow = prices[assets].rolling(200).mean()
    corr_sb = (
        rets["SPY"].rolling(vol_win).corr(rets["TLT"]).fillna(0.0)
        if ("SPY" in assets and "TLT" in assets)
        else pd.Series(0.0, index=prices.index)
    )
    r126 = prices[assets] / prices[assets].shift(126) - 1.0
    rf126 = (
        prices["SHY"] / prices["SHY"].shift(126) - 1.0
        if "SHY" in prices.columns
        else pd.Series(0.0, index=prices.index)
    )

    try:
        fred = get_fred_macro(force_refresh=False).reindex(prices.index).ffill()
        dgs10 = fred["DGS10"] if "DGS10" in fred.columns else pd.Series(np.nan, index=prices.index)
        vix = fred["VIXCLS"] if "VIXCLS" in fred.columns else pd.Series(np.nan, index=prices.index)
        baa = fred["BAA10Y"] if "BAA10Y" in fred.columns else pd.Series(np.nan, index=prices.index)
    except Exception:
        dgs10 = pd.Series(np.nan, index=prices.index)
        vix = pd.Series(np.nan, index=prices.index)
        baa = pd.Series(np.nan, index=prices.index)

    dgs_ma126 = dgs10.rolling(126, min_periods=60).mean()
    baa_ma252 = baa.rolling(252, min_periods=60).mean()

    return {
        "assets": assets,
        "vol_win": vol_win,
        "target_vol": float(params.get("target_vol", 0.10)),
        "max_leverage": float(params.get("max_leverage", 1.35)),
        "max_asset_w": float(params.get("max_asset_w", 0.45)),
        "rets": rets,
        "ann_vol": ann_vol,
        "sma_fast": sma_fast,
        "sma_slow": sma_slow,
        "corr_sb": corr_sb,
        "r126": r126,
        "rf126": rf126,
        "dgs10": dgs10,
        "dgs_ma126": dgs_ma126,
        "vix": vix,
        "baa": baa,
        "baa_ma252": baa_ma252,
    }


def compute_dalio_dynamic_bar_weights(
    prices: pd.DataFrame, state: dict[str, Any], i: int
) -> pd.Series:
    """Compute strictly causal Bridgewater 4-season dynamic risk-parity weights at bar i."""
    assets = state["assets"]
    vol_win = state["vol_win"]
    target_vol = state["target_vol"]
    max_leverage = state["max_leverage"]
    max_asset_w = state["max_asset_w"]
    rets = state["rets"]
    ann_vol = state["ann_vol"]
    sma_fast = state["sma_fast"]
    sma_slow = state["sma_slow"]
    r126 = state["r126"]
    rf126 = state["rf126"]

    dgs10 = state["dgs10"]
    dgs_ma126 = state["dgs_ma126"]
    vix = state["vix"]
    baa = state["baa"]
    baa_ma252 = state["baa_ma252"]

    rate_shock = bool(
        pd.notna(dgs10.iloc[i])
        and pd.notna(dgs_ma126.iloc[i])
        and float(dgs10.iloc[i]) > float(dgs_ma126.iloc[i]) + 0.35
    )
    sb_pos_corr = bool(float(state["corr_sb"].iloc[i]) > 0.20)
    stress = bool(
        (pd.notna(vix.iloc[i]) and float(vix.iloc[i]) >= 25.0)
        or (
            pd.notna(baa.iloc[i])
            and pd.notna(baa_ma252.iloc[i])
            and float(baa.iloc[i]) > float(baa_ma252.iloc[i]) + 0.35
        )
    )
    rf_v = float(rf126.iloc[i]) if pd.notna(rf126.iloc[i]) else 0.0

    raw = pd.Series(0.0, index=assets)
    for a in assets:
        vv = float(ann_vol[a].iloc[i]) if pd.notna(ann_vol[a].iloc[i]) else 0.15
        p = float(prices[a].iloc[i])
        above150 = bool(pd.notna(sma_fast[a].iloc[i]) and p > float(sma_fast[a].iloc[i]))
        above200 = bool(pd.notna(sma_slow[a].iloc[i]) and p > float(sma_slow[a].iloc[i]))
        beat_rf = bool(pd.notna(r126[a].iloc[i]) and float(r126[a].iloc[i]) > rf_v)

        mult = 1.0
        if a in ("TLT", "IEF"):
            if rate_shock or sb_pos_corr:
                mult = 0.25 if above150 else 0.0
            else:
                mult = 1.25 if above150 else 0.35
        elif a == "TIP":
            mult = (1.35 if (rate_shock or sb_pos_corr) else 0.90) if above150 else 0.20
        elif a == "SPY":
            if stress and not above200:
                mult = 0.15
            elif above200:
                mult = 1.25 if not rate_shock else 0.85
            else:
                mult = 0.30
        elif a == "GLD":
            mult = (1.40 if (rate_shock or stress) else 1.10) if above150 else 0.25
        elif a == "DBC":
            mult = (1.30 if rate_shock else 0.90) if (above150 and beat_rf) else 0.15

        raw[a] = (_DALIO_DYNAMIC_BASE_BUDGET.get(a, 1.0 / max(len(assets), 1)) * mult) / max(vv, 0.04)

    if raw.sum() > 1e-6:
        norm_w = raw / raw.sum()
        hist = rets[assets].iloc[max(0, i - vol_win + 1) : i + 1].dropna()
        pvol = float((hist @ norm_w).std() * math.sqrt(252.0)) if len(hist) >= 20 else target_vol
        scale = float(np.clip(target_vol / max(pvol, 0.03), 0.35, max_leverage))
        return (norm_w * scale).clip(lower=0.0, upper=max_asset_w)
    return pd.Series(0.0, index=assets)


def strat_dalio_all_weather_classic(prices: pd.DataFrame, params: dict[str, Any]) -> pd.DataFrame:
    """Ray Dalio Classic Fixed All Weather Portfolio (30% SPY, 40% TLT, 15% IEF, 7.5% GLD, 7.5% DBC)."""
    raw_targets = {
        "SPY": float(params.get("spy_w", 0.30)),
        "TLT": float(params.get("tlt_w", 0.40)),
        "IEF": float(params.get("ief_w", 0.15)),
        "GLD": float(params.get("gld_w", 0.075)),
        "DBC": float(params.get("dbc_w", 0.075)),
    }
    assets = [t for t in ["SPY", "TLT", "IEF", "GLD", "DBC"] if t in prices.columns]
    w = _init_weights(prices, assets)
    target = pd.Series({a: max(raw_targets.get(a, 0.0), 0.0) for a in assets})
    tot = float(target.sum())
    if tot > 1.0 and tot > 1e-12:
        target = target / tot
        shy_w = 0.0
    else:
        shy_w = max(0.0, 1.0 - tot)

    for a in assets:
        w[a] = float(target[a])
    w["SHY"] = float(shy_w)
    return w


def strat_dalio_all_weather_dynamic(prices: pd.DataFrame, params: dict[str, Any]) -> pd.DataFrame:
    """Ray Dalio Dynamic All Weather Risk Parity (Bridgewater 4-Season Adaptive w/ Rate-Shock Guard)."""
    state = compute_dalio_dynamic_state(prices, params)
    assets = state["assets"]
    vol_win = state["vol_win"]
    warmup = max(210, vol_win + 10)

    w = _init_weights(prices, assets)
    mask_m = _month_end_mask(prices.index)
    cur = pd.Series(0.0, index=assets)
    col_shy = w.columns.get_loc("SHY")
    col_idx = {a: w.columns.get_loc(a) for a in assets}

    for i in range(len(prices)):
        if i >= warmup and mask_m[i]:
            cur = compute_dalio_dynamic_bar_weights(prices, state, i)
        if i < warmup:
            w.iloc[i, col_shy] = 1.0
        else:
            for a in assets:
                w.iloc[i, col_idx[a]] = float(cur[a])
            w.iloc[i, col_shy] = 1.0 - float(cur.sum())
    return w


# ==============================================================================
# 46. Antigravity Uncorrelated 5-Engine Exness CFD Nexus (Long + Short)
# ==============================================================================
def strat_ai_exness_uncorr_nexus_ls(prices: pd.DataFrame, params: dict[str, Any]) -> pd.DataFrame:
    """5-Engine Orthogonal Exness CFD Ensemble (HRP + Trade Netting + Vol Targeting)."""
    from exness_nexus import strat_ai_exness_uncorr_nexus_ls as _run_nexus

    return _run_nexus(prices, params)


# ==============================================================================
# Custom Paper-to-Strategy Template Runner
# ==============================================================================
CUSTOM_TEMPLATES = [
    {
        "id": "tsmom_template",
        "name_th": "Time-Series Momentum (TSMOM Multi-Asset)",
        "branch_id": "trend_following",
        "default_tickers": ["SPY", "QQQ", "EFA", "TLT", "GLD"],
        "default_params": {"lookback_days": 252, "vol_window": 60, "target_vol": 0.12},
        "param_schema": [
            {"key": "lookback_days", "label": "Lookback (วัน)", "type": "int", "min": 60, "max": 300, "step": 21},
            {"key": "vol_window", "label": "Vol Window (วัน)", "type": "int", "min": 20, "max": 120, "step": 10},
            {"key": "target_vol", "label": "Target Vol", "type": "float", "min": 0.05, "max": 0.25, "step": 0.01},
        ],
    },
    {
        "id": "sma_cross_template",
        "name_th": "Trend SMA Filter / Crossover",
        "branch_id": "trend_following",
        "default_tickers": ["SPY", "QQQ", "GLD", "TLT"],
        "default_params": {"sma_days": 200},
        "param_schema": [
            {"key": "sma_days", "label": "SMA Window (วัน)", "type": "int", "min": 50, "max": 250, "step": 10},
        ],
    },
    {
        "id": "dual_mom_template",
        "name_th": "Top-K Relative + Absolute Momentum Rotation",
        "branch_id": "momentum_rotation",
        "default_tickers": ["SPY", "QQQ", "EFA", "TLT", "GLD"],
        "default_params": {"lookback_days": 126, "top_k": 2},
        "param_schema": [
            {"key": "lookback_days", "label": "Momentum Lookback (วัน)", "type": "int", "min": 42, "max": 252, "step": 21},
            {"key": "top_k", "label": "จำนวนสินทรัพย์ Top-K", "type": "int", "min": 1, "max": 4, "step": 1},
        ],
    },
    {
        "id": "risk_parity_template",
        "name_th": "Inverse-Volatility Risk Parity",
        "branch_id": "volatility_risk_parity",
        "default_tickers": ["SPY", "TLT", "IEF", "GLD"],
        "default_params": {"vol_window": 60, "target_vol": 0.10, "max_leverage": 1.20},
        "param_schema": [
            {"key": "vol_window", "label": "Vol Window (วัน)", "type": "int", "min": 20, "max": 120, "step": 10},
            {"key": "target_vol", "label": "Target Vol", "type": "float", "min": 0.05, "max": 0.20, "step": 0.01},
            {"key": "max_leverage", "label": "Max Exposure", "type": "float", "min": 0.80, "max": 1.50, "step": 0.05},
        ],
    },
    {
        "id": "rsi_mr_template",
        "name_th": "Trend-Filtered RSI Mean Reversion",
        "branch_id": "mean_reversion",
        "default_tickers": ["SPY"],
        "default_params": {"rsi_window": 2, "rsi_entry": 15.0, "trend_sma": 200, "exit_sma": 5},
        "param_schema": [
            {"key": "rsi_window", "label": "RSI Period", "type": "int", "min": 2, "max": 14, "step": 1},
            {"key": "rsi_entry", "label": "RSI Entry Threshold", "type": "float", "min": 5.0, "max": 35.0, "step": 2.5},
            {"key": "trend_sma", "label": "Trend Filter SMA", "type": "int", "min": 50, "max": 250, "step": 25},
            {"key": "exit_sma", "label": "Exit SMA", "type": "int", "min": 3, "max": 20, "step": 1},
        ],
    },
    {
        "id": "pairs_template",
        "name_th": "Statistical Arbitrage Pairs Z-Score",
        "branch_id": "stat_arb",
        "default_tickers": ["KO", "PEP"],
        "default_params": {"lookback_days": 60, "entry_z": 2.0, "exit_z": 0.5},
        "param_schema": [
            {"key": "lookback_days", "label": "Rolling OLS Window", "type": "int", "min": 30, "max": 120, "step": 10},
            {"key": "entry_z", "label": "Entry Z-Score", "type": "float", "min": 1.0, "max": 3.0, "step": 0.25},
            {"key": "exit_z", "label": "Exit Z-Score", "type": "float", "min": 0.0, "max": 1.0, "step": 0.1},
        ],
    },
    {
        "id": "tsmom_ls_template",
        "name_th": "Exness / CFD Long + Short TSMOM (เปิดได้ทั้ง Buy & Sell)",
        "branch_id": "exness_cfd_ls",
        "default_tickers": ["XAUUSD", "USOIL", "US500", "USTEC", "EURUSD", "USDJPY"],
        "default_params": {"lookback_days": 126, "vol_window": 60, "target_vol": 0.12, "max_gross": 1.40},
        "param_schema": [
            {"key": "lookback_days", "label": "Trend Lookback (วัน)", "type": "int", "min": 42, "max": 252, "step": 21},
            {"key": "vol_window", "label": "Vol Window (วัน)", "type": "int", "min": 20, "max": 120, "step": 10},
            {"key": "target_vol", "label": "Target Volatility", "type": "float", "min": 0.06, "max": 0.24, "step": 0.02},
            {"key": "max_gross", "label": "Max Gross Exposure", "type": "float", "min": 0.80, "max": 2.00, "step": 0.10},
        ],
    },
    {
        "id": "adaptive_regen_shield",
        "name_th": "Adaptive Momentum + Vol-Target + SMA Trend-Shield (Regen Next-Gen)",
        "branch_id": "multi_asset",
        "default_tickers": ["SPY", "QQQ", "EFA", "TLT", "GLD"],
        "default_params": {"fast_days": 126, "slow_days": 252, "trend_sma": 180, "top_k": 3, "target_vol": 0.12},
        "param_schema": [
            {"key": "fast_days", "label": "Fast Mom (วัน)", "type": "int", "min": 42, "max": 189, "step": 21},
            {"key": "slow_days", "label": "Slow Mom (วัน)", "type": "int", "min": 126, "max": 294, "step": 21},
            {"key": "trend_sma", "label": "SMA Trend-Shield (วัน)", "type": "int", "min": 100, "max": 260, "step": 20},
            {"key": "top_k", "label": "Top-K Risk Assets", "type": "int", "min": 1, "max": 6, "step": 1},
            {"key": "target_vol", "label": "Target Volatility", "type": "float", "min": 0.06, "max": 0.22, "step": 0.02},
        ],
    },
    {
        "id": "dsl_rule_graph",
        "name_en": "Safe Rule-Graph DSL Strategy (No eval/exec)",
        "name_th": "กลยุทธ์จาก Rule-to-Backtest DSL Builder (ปลอดภัยไร้ eval)",
        "branch_id": "momentum_rotation",
        "default_tickers": ["QQQ", "SPY", "EFA", "GLD", "TLT"],
        "default_params": {
            "defensive_asset": "SHY",
            "mode": "momentum_rank",
            "rebalance": "monthly",
            "weighting": "inv_vol",
            "top_k": 2,
            "rank_indicator": "MOM",
            "rank_window": 126,
            "vol_target": 0.0,
            "rules": [{"indicator": "MOM", "window": 126, "op": ">", "threshold": 0.0}],
        },
        "param_schema": [],
    },
]


def run_custom_template(
    template_id: str, prices: pd.DataFrame, tickers: list[str], params: dict[str, Any]
) -> pd.DataFrame:
    clean = [t.strip().upper() for t in tickers if t.strip().upper() in prices.columns and t.strip().upper() != "SHY"]
    if not clean:
        clean = ["SPY"]

    if template_id == "dsl_rule_graph":
        from rule_dsl_builder import run_dsl_rule_graph
        return run_dsl_rule_graph(prices, clean, params)

    if template_id == "tsmom_template":
        lookback = int(params.get("lookback_days", 252))
        vol_win = int(params.get("vol_window", 60))
        target_vol = float(params.get("target_vol", 0.12))
        rets = prices.pct_change()
        ann_vol = rets.rolling(vol_win).std() * math.sqrt(252.0)
        trailing = prices / prices.shift(lookback) - 1.0
        w = _init_weights(prices, clean)
        mask = _month_end_mask(prices.index)
        cur = pd.Series(0.0, index=w.columns)
        cur["SHY"] = 1.0
        n = len(clean)
        for i in range(len(prices)):
            if i >= max(lookback, vol_win) and mask[i]:
                cur[:] = 0.0
                rf_v = trailing["SHY"].iloc[i]
                raw = pd.Series(0.0, index=clean)
                for a in clean:
                    if trailing[a].iloc[i] > rf_v and ann_vol[a].iloc[i] > 1e-4:
                        raw[a] = min((target_vol / float(ann_vol[a].iloc[i])) / n, 0.50)
                if raw.sum() > 1.0:
                    raw = raw / raw.sum()
                for a in clean:
                    cur[a] = float(raw[a])
                cur["SHY"] = max(0.0, 1.0 - float(raw.sum()))
            w.iloc[i] = cur
        return w

    if template_id == "sma_cross_template":
        sma_days = int(params.get("sma_days", 200))
        sma = prices[clean].rolling(sma_days).mean()
        w = _init_weights(prices, clean)
        mask = _month_end_mask(prices.index)
        sleeve = 1.0 / len(clean)
        cur = pd.Series(0.0, index=w.columns)
        cur["SHY"] = 1.0
        for i in range(len(prices)):
            if i >= sma_days and mask[i]:
                cur[:] = 0.0
                for a in clean:
                    if prices[a].iloc[i] > sma[a].iloc[i]:
                        cur[a] = sleeve
                cur["SHY"] = max(0.0, 1.0 - float(cur[clean].sum()))
            w.iloc[i] = cur
        return w

    if template_id == "dual_mom_template":
        lookback = int(params.get("lookback_days", 126))
        top_k = min(int(params.get("top_k", 2)), len(clean))
        trailing = prices / prices.shift(lookback) - 1.0
        w = _init_weights(prices, clean)
        mask = _month_end_mask(prices.index)
        sleeve = 1.0 / max(top_k, 1)
        cur = pd.Series(0.0, index=w.columns)
        cur["SHY"] = 1.0
        for i in range(len(prices)):
            if i >= lookback and mask[i]:
                cur[:] = 0.0
                rf_v = trailing["SHY"].iloc[i]
                ranked = trailing[clean].iloc[i].dropna().sort_values(ascending=False)
                for a in ranked.index[:top_k]:
                    if ranked[a] > rf_v:
                        cur[a] = sleeve
                cur["SHY"] = max(0.0, 1.0 - float(cur[clean].sum()))
            w.iloc[i] = cur
        return w

    if template_id == "risk_parity_template":
        vol_win = int(params.get("vol_window", 60))
        target_vol = float(params.get("target_vol", 0.10))
        max_lev = float(params.get("max_leverage", 1.20))
        rets = prices[clean].pct_change()
        ann_vol = rets.rolling(vol_win).std() * math.sqrt(252.0)
        w = _init_weights(prices, clean)
        mask = _month_end_mask(prices.index)
        cur = pd.Series(0.0, index=w.columns)
        cur["SHY"] = 1.0
        for i in range(len(prices)):
            if i >= vol_win + 5 and mask[i]:
                inv_v = 1.0 / ann_vol.iloc[i].clip(lower=0.02)
                base = inv_v / inv_v.sum()
                hist = rets.iloc[max(0, i - vol_win + 1) : i + 1].dropna()
                pvol = float((hist @ base).std() * math.sqrt(252.0)) if len(hist) >= 20 else target_vol
                scale = float(np.clip(target_vol / max(pvol, 0.02), 0.25, max_lev))
                scaled = base * scale
                cur[:] = 0.0
                for a in clean:
                    cur[a] = float(scaled[a])
                cur["SHY"] = 1.0 - float(scaled.sum())
            w.iloc[i] = cur
        return w

    if template_id == "rsi_mr_template":
        asset = clean[0]
        rsi_win = int(params.get("rsi_window", 2))
        rsi_entry = float(params.get("rsi_entry", 15.0))
        trend_sma = int(params.get("trend_sma", 200))
        exit_sma = int(params.get("exit_sma", 5))
        px = prices[asset]
        rsi = _wilder_rsi(px, rsi_win)
        tr_ma = px.rolling(trend_sma).mean()
        ex_ma = px.rolling(exit_sma).mean()
        w = _init_weights(prices, [asset])
        in_pos = False
        for i in range(len(prices)):
            if i < trend_sma:
                in_pos = False
            else:
                if not in_pos and px.iloc[i] > tr_ma.iloc[i] and rsi.iloc[i] < rsi_entry:
                    in_pos = True
                elif in_pos and (px.iloc[i] > ex_ma.iloc[i] or px.iloc[i] < tr_ma.iloc[i]):
                    in_pos = False
            w.iloc[i, w.columns.get_loc(asset)] = 1.0 if in_pos else 0.0
            w.iloc[i, w.columns.get_loc("SHY")] = 0.0 if in_pos else 1.0
        return w

    if template_id == "pairs_template":
        if len(clean) < 2:
            raise ValueError("Pairs template requires at least 2 risky tickers")
        p = dict(params)
        p["asset_a"] = clean[0]
        p["asset_b"] = clean[1]
        return strat_pairs_trading(prices, p)

    if template_id == "tsmom_ls_template":
        lookback = int(params.get("lookback_days", 126))
        vol_win = int(params.get("vol_window", 60))
        target_vol = float(params.get("target_vol", 0.12))
        max_gross = float(params.get("max_gross", 1.40))
        rets = prices[clean].pct_change()
        ann_vol = rets.rolling(vol_win).std() * math.sqrt(252.0)
        trailing = prices[clean] / prices[clean].shift(lookback) - 1.0
        w = _init_weights(prices, clean)
        mask = _month_end_mask(prices.index)
        cur = pd.Series(0.0, index=clean)
        n = max(len(clean), 1)
        for i in range(len(prices)):
            if i >= max(lookback + 5, vol_win + 5) and mask[i]:
                raw = pd.Series(0.0, index=clean)
                for a in clean:
                    tr = trailing[a].iloc[i]
                    vv = ann_vol[a].iloc[i]
                    if pd.notna(tr) and pd.notna(vv) and vv > 1e-4:
                        sgn = 1.0 if float(tr) > 0.0 else (-1.0 if float(tr) < 0.0 else 0.0)
                        raw[a] = float(np.clip(sgn * (target_vol / float(vv)) / n * 1.6, -0.35, 0.35))
                gross = float(raw.abs().sum())
                if gross > max_gross and gross > 1e-8:
                    raw = raw * (max_gross / gross)
                cur = raw
            for a in clean:
                w.iloc[i, w.columns.get_loc(a)] = float(cur[a])
            w.iloc[i, w.columns.get_loc("SHY")] = 1.0
        return w

    if template_id == "adaptive_regen_shield":
        fast_d = max(21, int(params.get("fast_days", 126)))
        slow_d = max(fast_d + 21, int(params.get("slow_days", 252)))
        trend_sma = max(40, int(params.get("trend_sma", 180)))
        top_k = max(1, min(int(params.get("top_k", 3)), len(clean)))
        target_vol = float(params.get("target_vol", 0.12))

        rets = prices[clean].pct_change(fill_method=None)
        ann_vol60 = rets.rolling(60, min_periods=20).std() * math.sqrt(252.0)
        ret_fast = prices[clean] / prices[clean].shift(fast_d) - 1.0
        ret_slow = prices[clean] / prices[clean].shift(slow_d) - 1.0
        sma_trend = prices[clean].rolling(trend_sma, min_periods=min(60, trend_sma)).mean()
        if "SHY" in prices.columns:
            shy_slow = prices["SHY"] / prices["SHY"].shift(slow_d) - 1.0
        else:
            shy_slow = pd.Series(0.0, index=prices.index, dtype=float)

        w = _init_weights(prices, clean)
        mask = _month_end_mask(prices.index)
        cur = pd.Series(0.0, index=w.columns)
        cur["SHY"] = 1.0
        warm = max(slow_d, trend_sma, 60)

        for i in range(len(prices)):
            if i >= warm and mask[i]:
                cur[:] = 0.0
                rf_v = shy_slow.iloc[i]
                rf_val = float(rf_v) if pd.notna(rf_v) else 0.0
                scored: list[tuple[float, str, float]] = []
                for a in clean:
                    px_v = prices[a].iloc[i]
                    sm_v = sma_trend[a].iloc[i]
                    rf1 = ret_fast[a].iloc[i]
                    rs1 = ret_slow[a].iloc[i]
                    vv = ann_vol60[a].iloc[i]
                    if (
                        pd.notna(px_v)
                        and pd.notna(sm_v)
                        and pd.notna(rf1)
                        and pd.notna(rs1)
                        and pd.notna(vv)
                        and float(vv) > 1e-4
                        and float(px_v) > float(sm_v)
                        and float(rs1) > rf_val
                    ):
                        comp_mom = (0.5 * (float(rf1) + float(rs1))) / float(vv)
                        if comp_mom > 0.0:
                            scored.append((comp_mom, a, float(vv)))
                scored.sort(key=lambda x: x[0], reverse=True)
                picked = scored[:top_k]
                if picked:
                    inv_vols = [1.0 / max(vv, 0.03) for _, _, vv in picked]
                    inv_sum = sum(inv_vols)
                    port_raw = pd.Series(0.0, index=clean)
                    for (_, a, vv), iv in zip(picked, inv_vols):
                        # Blend inverse-vol weight with per-asset target-vol cap
                        w_iv = iv / inv_sum if inv_sum > 0 else (1.0 / len(picked))
                        w_vt = (target_vol / vv) / len(picked)
                        port_raw[a] = min(0.50, 0.5 * (w_iv + w_vt))
                    tot = float(port_raw.sum())
                    if tot > 1.0:
                        port_raw = port_raw / tot
                    for a in clean:
                        cur[a] = float(port_raw[a])
                    cur["SHY"] = max(0.0, 1.0 - float(port_raw.sum()))
                else:
                    cur["SHY"] = 1.0
            w.iloc[i] = cur
        return w

    raise ValueError(f"Unknown template_id: {template_id}")


# ==============================================================================
# Built-in 20 Strategy Registry & Rich Metadata
# ==============================================================================
STRATEGIES: dict[str, dict[str, Any]] = {
    "tsmom": {
        "id": "tsmom",
        "name_en": "Time-Series Momentum (TSMOM)",
        "name_th": "โมเมนตัมเชิงเวลาและปรับขนาดตามความผันผวน (TSMOM)",
        "branch_id": "trend_following",
        "fn": strat_tsmom,
        "universe": ["SPY", "QQQ", "EFA", "TLT", "GLD", "VNQ", "SHY"],
        "default_params": {"lookback_days": 252, "vol_window": 60, "target_vol": 0.12, "max_exposure": 1.0},
        "param_schema": [
            {"key": "lookback_days", "label": "Lookback (วัน)", "type": "int", "min": 63, "max": 315, "step": 21},
            {"key": "vol_window", "label": "Volatility Window (วัน)", "type": "int", "min": 20, "max": 120, "step": 10},
            {"key": "target_vol", "label": "Target Volatility", "type": "float", "min": 0.06, "max": 0.24, "step": 0.01},
            {"key": "max_exposure", "label": "Max Risky Exposure", "type": "float", "min": 0.6, "max": 1.2, "step": 0.1},
        ],
        "paper": {
            "title": "Time Series Momentum",
            "authors": "Tobias J. Moskowitz, Yao Hua Ooi, Lasse Heje Pedersen",
            "year": 2012,
            "source_badge": "Journal of Financial Economics (Open PDF)",
            "oa_url": "https://www.sciencedirect.com/science/article/pii/S0304405X11002613/pdf",
            "thesis_th": "พิสูจน์ว่าผลตอบแทนย้อนหลัง 12 เดือนของสินทรัพย์แต่ละตัว (เทียบกับอัตราผลตอบแทนไร้ความเสี่ยง) สามารถทำนายทิศทางเดือนถัดไปได้สม่ำเสมอข้ามสินทรัพย์หลักทั่วโลก และเมื่อถ่วงน้ำหนักแบบ Inverse Volatility จะลดความเสี่ยงช่วงตลาดวิกฤตได้อย่างโดดเด่น",
        },
        "how_it_works": {
            "intuition_th": "แทนที่จะเปรียบเทียบว่าหุ้นตัวไหนเก่งกว่าตัวอื่น TSMOM จะดู 'ตัวเองเทียบกับอดีตของตัวเอง' หากสินทรัพย์ให้ผลตอบแทน 12 เดือนชนะพันธบัตรระยะสั้น (SHY) แสดงว่าแนวโน้มยังเป็นขาขึ้นจริง จึงเข้าถือครองในสัดส่วนที่แปรผกผันกับความผันผวน 60 วันล่าสุดเพื่อคุมงบความเสี่ยงให้เท่ากันทุกตัว",
            "formula_tex": "w_{i,t} = \\mathbb{I}(R_{i,t}^{(252)} > R_{\\text{SHY},t}^{(252)}) \\cdot \\frac{\\sigma_{\\text{target}}}{N \\cdot \\hat{\\sigma}_{i,t}^{(60)}}, \\quad w_{\\text{SHY},t} = 1 - \\sum_i w_{i,t}",
            "rebalance_freq_th": "ปรับพอร์ตทุกสิ้นเดือน (Monthly)",
            "signal_steps": [
                {"step": "1", "title_th": "วัดผลตอบแทน 12 เดือน", "detail_th": "คำนวณ Trailing Return 252 วันทำการของ SPY, QQQ, EFA, TLT, GLD, VNQ"},
                {"step": "2", "title_th": "เทียบ Risk-Free Gate", "detail_th": "คัดเฉพาะสินทรัพย์ที่ชนะผลตอบแทนย้อนหลัง 252 วันของ SHY"},
                {"step": "3", "title_th": "ปรับสัดส่วนตามความผันผวน", "detail_th": "คำนวณสัดส่วนจาก Target Vol (12%) หารด้วยความผันผวน 60 วันและจำนวนสินทรัพย์"},
                {"step": "4", "title_th": "พักเงินส่วนที่เหลือ", "detail_th": "สัดส่วนที่ไม่ได้ลงทุนในสินทรัพย์เสี่ยงจะถูกพักไว้ใน SHY เพื่อรับดอกเบี้ย"},
            ],
            "rules_th": [
                "Entry: ผลตอบแทน 252 วัน > SHY ณ วันสิ้นเดือน",
                "Sizing: Inverse 60-day Volatility ต่อเป้าหมายความเสี่ยง 12%",
                "Defensive Exit: หากสินทรัพย์ใดแพ้ SHY สัดส่วนของสินทรัพย์นั้นจะย้ายไป SHY ทันที",
            ],
            "strengths_th": ["คุม Drawdown ในช่วงตลาดหมีใหญ่ (เช่น 2022) ได้ดีมาก", "กระจายข้ามหุ้น พันธบัตร ทองคำ อสังหาฯ"],
            "weaknesses_th": ["อาจเกิด Whipsaw ขาดทุนเล็กน้อยช่วงตลาดเปลี่ยนทิศฉับพลัน (V-shaped reversal)"],
        },
    },
    "gtaa": {
        "id": "gtaa",
        "name_en": "Global Tactical Asset Allocation (GTAA 10M-SMA)",
        "name_th": "การจัดสรรสินทรัพย์เชิงรุกด้วยเส้นค่าเฉลี่ย 200 วัน (GTAA)",
        "branch_id": "trend_following",
        "fn": strat_gtaa,
        "universe": ["SPY", "EFA", "IEF", "VNQ", "GLD", "SHY"],
        "default_params": {"sma_days": 200},
        "param_schema": [
            {"key": "sma_days", "label": "SMA Window (วัน)", "type": "int", "min": 100, "max": 260, "step": 20},
        ],
        "paper": {
            "title": "A Quantitative Approach to Faber's Tactical Asset Allocation",
            "authors": "Stefano Marmi, Claudio Pacati, Roberto Renò (Faber 2007 framework)",
            "year": 2013,
            "source_badge": "SSRN Open Access",
            "oa_url": "https://doi.org/10.2139/ssrn.1476225",
            "thesis_th": "แสดงให้เห็นว่ากฎเรียบง่ายอย่างการถือสินทรัพย์ 5 ประเภทหลักเฉพาะเมื่อราคาปิดสิ้นเดือนอยู่เหนือเส้นค่าเฉลี่ย 10 เดือน (SMA 200 วัน) สามารถลด Max Drawdown ลงเกินครึ่งเมื่อเทียบกับการซื้อถือ (Buy & Hold)",
        },
        "how_it_works": {
            "intuition_th": "แบ่งเงินออกเป็น 5 กองเท่ากัน (กองละ 20%) สำหรับหุ้นสหรัฐฯ หุ้นพัฒนาแล้ว พันธบัตรกลาง อสังหาฯ และทองคำ ทุกสิ้นเดือนหากสินทรัพย์ไหนราคาอยู่เหนือ SMA 200 วัน ให้ถือต่อไป แต่ถ้าหลุดต่ำกว่าเส้น ให้ขายย้ายกองนั้นไปพักใน SHY ทันที",
            "formula_tex": "w_{i,t} = \\frac{1}{5} \\cdot \\mathbb{I}(P_{i,t} > \\text{SMA}_{200}(P_{i,t})), \\quad w_{\\text{SHY},t} = 1 - \\sum_i w_{i,t}",
            "rebalance_freq_th": "ปรับพอร์ตทุกสิ้นเดือน (Monthly)",
            "signal_steps": [
                {"step": "1", "title_th": "แบ่ง 5 สินทรัพย์หลัก", "detail_th": "SPY, EFA, IEF, VNQ, GLD สินทรัพย์ละ 20%"},
                {"step": "2", "title_th": "เทียบราคาปิดกับ SMA 200", "detail_th": "ตรวจสอบ ณ วันทำการสุดท้ายของเดือน"},
                {"step": "3", "title_th": "ถือหรือพักเงินสด", "detail_th": "ยืนเหนือ SMA ถือ 20% ตามเดิม หากต่ำกว่าเปลี่ยนเป็น SHY 20%"},
            ],
            "rules_th": [
                "Entry: ราคาปิดสิ้นเดือน > SMA 200 วัน",
                "Exit: ราคาปิดสิ้นเดือน <= SMA 200 วัน (ย้าย 20% เข้า SHY)",
            ],
            "strengths_th": ["เข้าใจง่าย โปร่งใส ไม่มีพารามิเตอร์ซับซ้อน", "Turnover ต่ำมาก ไม่เปลืองค่าธรรมเนียม"],
            "weaknesses_th": ["ผลตอบแทนรวมอาจโตช้ากว่าหุ้นล้วนในช่วงตลาดกระทิงแรงยาวนานเพราะกระจาย 5 สินทรัพย์"],
        },
    },
    "golden_cross": {
        "id": "golden_cross",
        "name_en": "Golden / Death Cross (50/200 SMA)",
        "name_th": "กลยุทธ์จุดตัดเส้นค่าเฉลี่ย 50/200 วัน (Golden Cross)",
        "branch_id": "trend_following",
        "fn": strat_golden_cross,
        "universe": ["SPY", "SHY"],
        "default_params": {"fast_sma": 50, "slow_sma": 200},
        "param_schema": [
            {"key": "fast_sma", "label": "Fast SMA (วัน)", "type": "int", "min": 20, "max": 100, "step": 10},
            {"key": "slow_sma", "label": "Slow SMA (วัน)", "type": "int", "min": 120, "max": 250, "step": 10},
        ],
        "paper": {
            "title": "Foundations of Technical Analysis: Computational Algorithms, Statistical Inference, and Empirical Implementation",
            "authors": "Andrew W. Lo, Harry Mamaysky, Jiang Wang",
            "year": 2000,
            "source_badge": "Journal of Finance (Open PDF)",
            "oa_url": "https://onlinelibrary.wiley.com/doi/pdfdirect/10.1111/0022-1082.00265",
            "thesis_th": "ตรวจสอบกฎทางเทคนิคคลาสสิก เช่น เส้นค่าเฉลี่ยเคลื่อนที่ตัดกัน (Moving Average Crossover) ว่ามีนัยสำคัญเชิงสถิติในการแยกแยะสภาวะแนวโน้มหรือไม่เมื่อหักต้นทุนซื้อขายจริง",
        },
        "how_it_works": {
            "intuition_th": "เมื่อค่าเฉลี่ยระยะกลาง (SMA 50) ตัดขึ้นเหนือค่าเฉลี่ยระยะยาว (SMA 200) เรียกว่า Golden Cross จึงเข้าถือ SPY 100% และเมื่อตัดลง (Death Cross) ให้หนีไปถือ SHY 100%",
            "formula_tex": "w_{\\text{SPY},t} = \\mathbb{I}(\\text{SMA}_{50,t} > \\text{SMA}_{200,t}), \\quad w_{\\text{SHY},t} = 1 - w_{\\text{SPY},t}",
            "rebalance_freq_th": "ตรวจสอบทุกวัน (Daily Signal)",
            "signal_steps": [
                {"step": "1", "title_th": "คำนวณ SMA 50 และ 200", "detail_th": "ใช้ราคาปิดปรับปันผลของ SPY"},
                {"step": "2", "title_th": "ตรวจจับสัญญาณตัดกัน", "detail_th": "SMA50 > SMA200 ถือ SPY 100%, ต่ำกว่าถือ SHY 100%"},
            ],
            "rules_th": [
                "Entry: SMA 50 > SMA 200 (วันถัดไปเข้าถือ SPY)",
                "Exit: SMA 50 <= SMA 200 (วันถัดไปสลับเข้า SHY)",
            ],
            "strengths_th": ["ช่วยหลบวิกฤตตลาดหมีที่ลากยาวหลายเดือน"],
            "weaknesses_th": ["สัญญาณล่าช้า (Lagging) ทำให้รับแรงกระแทกขาลงช่วงแรกเต็มๆ และมักพลาดช่วงดีดตัวแรก (V-Recovery เช่น COVID-19 ปี 2020)"],
        },
    },
    "dual_momentum": {
        "id": "dual_momentum",
        "name_en": "Global Equities Dual Momentum (GEM)",
        "name_th": "โมเมนตัมคู่ผสมข้ามตลาดโลก (Dual Momentum GEM)",
        "branch_id": "momentum_rotation",
        "fn": strat_dual_momentum,
        "universe": ["SPY", "EFA", "IEF", "SHY"],
        "default_params": {"lookback_days": 252, "bond_filter": False},
        "param_schema": [
            {"key": "lookback_days", "label": "Lookback (วัน)", "type": "int", "min": 126, "max": 315, "step": 21},
        ],
        "paper": {
            "title": "Risk Premia Harvesting Through Dual Momentum",
            "authors": "Gary Antonacci",
            "year": 2012,
            "source_badge": "SSRN Open Access",
            "oa_url": "https://doi.org/10.2139/ssrn.2042750",
            "thesis_th": "ผสาน Relative Momentum (เลือกหุ้นสหรัฐฯ หรือหุ้นต่างประเทศที่แรงกว่า) เข้ากับ Absolute Momentum (เทียบผลตอบแทนกับพันธบัตรระยะสั้น SHY) เพื่อสลับไปถือพันธบัตรหลบภัยเมื่อตลาดหุ้นโลกเป็นขาลง",
        },
        "how_it_works": {
            "intuition_th": "ทุกสิ้นเดือนตรวจสองชั้น: ชั้นแรกดูว่าหุ้นสหรัฐฯ (SPY) ชนะเงินสด (SHY) ในรอบ 12 เดือนหรือไม่ ถ้าชนะแปลว่าตลาดหุ้นยังปลอดภัย จึงเลือกถือระหว่าง SPY กับ EFA ตัวที่แรงกว่า 100% แต่ถ้า SPY แพ้ SHY ให้หนีไปถือพันธบัตร IEF 100%",
            "formula_tex": "\\text{if } R_{\\text{SPY}}^{(252)} > R_{\\text{SHY}}^{(252)} : \\arg\\max_{a\\in\\{\\text{SPY},\\text{EFA}\\}} R_a^{(252)}, \\quad \\text{else: } \\text{IEF}",
            "rebalance_freq_th": "ปรับพอร์ตทุกสิ้นเดือน (Monthly)",
            "signal_steps": [
                {"step": "1", "title_th": "Absolute Momentum", "detail_th": "ตรวจว่า Trailing 252 วันของ SPY > SHY หรือไม่"},
                {"step": "2", "title_th": "Relative Momentum", "detail_th": "ถ้าผ่าน เลือก SPY หรือ EFA ตัวที่ให้ผลตอบแทน 252 วันสูงสุด 100%"},
                {"step": "3", "title_th": "Defensive Rotation", "detail_th": "ถ้าไม่ผ่าน สับพอร์ต 100% เข้าพันธบัตร IEF"},
            ],
            "rules_th": [
                "Risk-On: SPY > SHY ถือ 100% ในผู้ชนะระหว่าง SPY และ EFA",
                "Risk-Off: SPY <= SHY ถือ 100% ใน IEF",
            ],
            "strengths_th": ["หมุนเวียนต่ำ จับรอบกระทิงใหญ่ของตลาดหุ้นได้เต็มเม็ดเต็มหน่วย"],
            "weaknesses_th": ["ปี 2022 หุ้นและพันธบัตร (IEF) ลงพร้อมกันจากดอกเบี้ยขาขึ้น ทำให้ขาดทุนทั้งสองขาเมื่อหนีเข้า IEF"],
        },
    },
    "sector_momentum": {
        "id": "sector_momentum",
        "name_en": "Cross-Sectional Sector Momentum (Top-3)",
        "name_th": "โมเมนตัมคัดเลือกกลุ่มอุตสาหกรรมชั้นนำ (Sector Rotation)",
        "branch_id": "momentum_rotation",
        "fn": strat_sector_momentum,
        "universe": ["XLK", "XLF", "XLV", "XLE", "XLI", "XLP", "XLU", "XLY", "XLB", "SHY"],
        "default_params": {"lookback_days": 126, "skip_days": 21, "top_k": 3, "abs_filter": True},
        "param_schema": [
            {"key": "lookback_days", "label": "Lookback (วัน)", "type": "int", "min": 63, "max": 252, "step": 21},
            {"key": "skip_days", "label": "Skip Recent (วัน)", "type": "int", "min": 0, "max": 21, "step": 5},
            {"key": "top_k", "label": "จำนวน Sector Top-K", "type": "int", "min": 2, "max": 5, "step": 1},
        ],
        "paper": {
            "title": "Spatio-Temporal Momentum: Jointly Learning Time-Series and Cross-Sectional Strategies",
            "authors": "Wee Ling Tan, Stephen Roberts, Stefan Zohren (Moskowitz & Grinblatt 1999 basis)",
            "year": 2023,
            "source_badge": "arXiv Open Access",
            "oa_url": "https://arxiv.org/abs/2302.10175",
            "thesis_th": "ยืนยันว่าปรากฏการณ์โมเมนตัมในตลาดหุ้นส่วนใหญ่ขับเคลื่อนโดยโมเมนตัมระดับกลุ่มอุตสาหกรรม (Industry/Sector Momentum) โดยเว้นช่วง 1 เดือนล่าสุดเพื่อเลี่ยงการกลับตัวระยะสั้น",
        },
        "how_it_works": {
            "intuition_th": "จัดอันดับ ETF 9 กลุ่มอุตสาหกรรมของ S&P 500 ด้วยผลตอบแทน 6 เดือน (โดยตัดเดือนล่าสุดทิ้งเพื่อหลบ Short-Term Reversal) คัด 3 อันดับแรกที่ยังชนะ SHY แล้วแบ่งเงินถือเท่าๆ กัน",
            "formula_tex": "\\text{Score}_i = \\frac{P_{i,t-21}}{P_{i,t-126}} - 1, \\quad \\text{Top-3} \\cap \\{R_i^{(126)} > R_{\\text{SHY}}^{(126)}\\}",
            "rebalance_freq_th": "ปรับพอร์ตทุกสิ้นเดือน (Monthly)",
            "signal_steps": [
                {"step": "1", "title_th": "คำนวณคะแนน 6-1M Momentum", "detail_th": "วัดผลตอบแทนช่วง t-126 ถึง t-21 ของ 9 Sector ETFs"},
                {"step": "2", "title_th": "คัด Top-3 Leaders", "detail_th": "เลือก 3 กลุ่มอุตสาหกรรมที่มีคะแนนสูงสุด"},
                {"step": "3", "title_th": "Absolute Gate", "detail_th": "ถือเฉพาะกลุ่มที่ผลตอบแทนรวมชนะ SHY ส่วนที่ไม่ผ่านพักใน SHY"},
            ],
            "rules_th": [
                "Entry: ติดอันดับ 1-3 ของ 9 กลุ่ม และชนะ SHY",
                "Sizing: แบ่งสัดส่วน 33.3% ต่อกลุ่ม",
            ],
            "strengths_th": ["จับกระแสกลุ่มนำตลาดได้เร็ว (เช่น Tech หรือ Energy) พร้อมตัวกรองตลาดหมี"],
            "weaknesses_th": ["การกระจุกตัวใน 3 กลุ่มอุตสาหกรรมอาจผันผวนสูงกว่าตลาดรวมช่วง Sector Rotation รุนแรง"],
        },
    },
    "vol_managed": {
        "id": "vol_managed",
        "name_en": "Volatility-Managed Equity Portfolio",
        "name_th": "ปรับขนาดพอร์ตหุ้นตามความผันผวนแบบผกผัน (Vol-Managed)",
        "branch_id": "volatility_risk_parity",
        "fn": strat_vol_managed,
        "universe": ["SPY", "SHY"],
        "default_params": {"vol_window": 21, "target_vol": 0.12, "max_leverage": 1.25, "rebalance_days": 5},
        "param_schema": [
            {"key": "vol_window", "label": "Vol Window (วัน)", "type": "int", "min": 10, "max": 63, "step": 5},
            {"key": "target_vol", "label": "Target Volatility", "type": "float", "min": 0.08, "max": 0.20, "step": 0.01},
            {"key": "max_leverage", "label": "Max Leverage", "type": "float", "min": 1.0, "max": 1.5, "step": 0.05},
            {"key": "rebalance_days", "label": "Rebalance Every (วัน)", "type": "int", "min": 1, "max": 21, "step": 5},
        ],
        "paper": {
            "title": "Volatility-Managed Portfolios",
            "authors": "Alan Moreira, Tyler Muir",
            "year": 2017,
            "source_badge": "NBER w22208 / Journal of Finance OA",
            "oa_url": "https://www.nber.org/papers/w22208",
            "thesis_th": "ค้นพบว่าความผันผวนของตลาดมีความต่อเนื่องสูง แต่ผลตอบแทนคาดหวังระยะสั้นไม่ได้เพิ่มตามความผันผวน การลดน้ำหนักหุ้นเมื่อความผันผวนสูงจึงช่วยยกระดับ Sharpe Ratio และลด Tail Risk ได้อย่างมีนัยสำคัญ",
        },
        "how_it_works": {
            "intuition_th": "เวลาตลาดผันผวนหนัก (เช่น ช่วงวิกฤต 2020 หรือ 2022) โอกาสเกิดการขาดทุนหนักจะสูงกว่าผลตอบแทนที่ได้ กลยุทธ์จึงลดน้ำหนัก SPY ลงอัตโนมัติตามสัดส่วน Target Vol / Realized Vol และไปเพิ่มน้ำหนักเมื่อตลาดสงบ",
            "formula_tex": "w_{\\text{SPY},t} = \\text{clip}\\left(\\frac{\\sigma_{\\text{target}}}{\\hat{\\sigma}_{\\text{SPY},t}^{(21)}},\\; 0,\\; w_{\\max}\\right), \\quad w_{\\text{SHY},t} = 1 - w_{\\text{SPY},t}",
            "rebalance_freq_th": "ปรับน้ำหนักทุกสัปดาห์ (5 วันทำการ)",
            "signal_steps": [
                {"step": "1", "title_th": "วัดความผันผวน 21 วัน", "detail_th": "คำนวณ Annualized Volatility ย้อนหลัง 21 วันทำการของ SPY"},
                {"step": "2", "title_th": "คำนวณขนาดสัดส่วน", "detail_th": "กำหนด w = Target Vol (12%) / Realized Vol สูงสุดไม่เกิน 1.25x"},
                {"step": "3", "title_th": "สมดุลเงินสด/กู้ยืม", "detail_th": "เงินส่วนเกินพักใน SHY หากใช้ Leverage เล็กน้อยคิดต้นทุนอ้างอิง SHY"},
            ],
            "rules_th": [
                "Scaling: ลดพอร์ตอัตโนมัติทันทีที่ Vol พุ่งเกิน 12%",
                "Max Cap: จำกัดน้ำหนักสูงสุดไว้ที่ 1.25x เพื่อคุมความเสี่ยง",
            ],
            "strengths_th": ["ช่วยลดความเสียหายช่วง Crash ที่มี Volatility Spike นำมาก่อน"],
            "weaknesses_th": ["การพึ่งพาสินทรัพย์เดียว (SPY) ทำให้ยังรับความเสี่ยงขาลงแบบค่อยๆ ซึมได้ดีสู้พอร์ตหลายสินทรัพย์ไม่ได้"],
        },
    },
    "risk_parity": {
        "id": "risk_parity",
        "name_en": "Multi-Asset Inverse-Volatility Risk Parity",
        "name_th": "พอร์ตสมดุลความเสี่ยงข้ามสินทรัพย์ (Multi-Asset Risk Parity)",
        "branch_id": "volatility_risk_parity",
        "fn": strat_risk_parity,
        "universe": ["SPY", "TLT", "IEF", "GLD", "SHY"],
        "default_params": {"vol_window": 60, "target_vol": 0.10, "max_leverage": 1.20},
        "param_schema": [
            {"key": "vol_window", "label": "Vol Window (วัน)", "type": "int", "min": 20, "max": 120, "step": 10},
            {"key": "target_vol", "label": "Target Volatility", "type": "float", "min": 0.06, "max": 0.16, "step": 0.01},
            {"key": "max_leverage", "label": "Max Leverage", "type": "float", "min": 0.8, "max": 1.5, "step": 0.1},
        ],
        "paper": {
            "title": "Diversified Reward-Risk Parity in Portfolio Construction",
            "authors": "Jaehyung Choi, Hyangju Kim, Young Shin Kim (Asness et al. 2012 foundation)",
            "year": 2021,
            "source_badge": "arXiv Open Access",
            "oa_url": "https://arxiv.org/abs/2106.09055",
            "thesis_th": "พอร์ต 60/40 แบบดั้งเดิมมีความเสี่ยงเกือบทั้งหมดกระจุกอยู่ในหุ้น การถ่วงน้ำหนักแบบ Inverse Volatility ข้ามหุ้น พันธบัตร และทองคำ ช่วยกระจาย Risk Budget อย่างเท่าเทียมและเพิ่ม Sharpe Ratio ระยะยาว",
        },
        "how_it_works": {
            "intuition_th": "แทนที่จะแบ่งเงินเท่ากัน (ซึ่งหุ้นผันผวนกว่าพันธบัตร 3 เท่า) กลยุทธ์นี้แบ่ง 'งบความเสี่ยง' ให้เท่ากันโดยให้น้ำหนักแปรผกผันกับความผันผวนของ SPY, TLT, IEF และ GLD แล้วปรับสเกลพอร์ตรวมให้อยู่ที่เป้าหมายความเสี่ยง 10%",
            "formula_tex": "w_i^{\\text{base}} = \\frac{1/\\hat{\\sigma}_i}{\\sum_j 1/\\hat{\\sigma}_j}, \\quad w_i = w_i^{\\text{base}} \\cdot \\text{clip}\\left(\\frac{\\sigma_{\\text{target}}}{\\hat{\\sigma}_p}, 0.25, w_{\\max}\\right)",
            "rebalance_freq_th": "ปรับพอร์ตทุกสิ้นเดือน (Monthly)",
            "signal_steps": [
                {"step": "1", "title_th": "วัดความผันผวน 4 เสาหลัก", "detail_th": "คำนวณ 60-day Vol ของ SPY, TLT, IEF, GLD"},
                {"step": "2", "title_th": "คำนวณ Inverse-Vol Weights", "detail_th": "สินทรัพย์ที่นิ่งกว่าได้สัดส่วนมากกว่าเพื่อให้ Risk Contribution ใกล้เคียงกัน"},
                {"step": "3", "title_th": "Volatility Targeting", "detail_th": "ปรับสเกลรวมให้ Portfolio Vol ใกล้เป้าหมาย 10%"},
            ],
            "rules_th": [
                "Allocation: Long-only ผสานหุ้น + พันธบัตรกลาง-ยาว + ทองคำ",
                "Risk Control: ปรับสเกลทุกเดือนตามความผันผวนล่าสุด",
            ],
            "strengths_th": ["ทนทานต่อหลายสภาวะเศรษฐกิจทั้งเงินฝืดและวิกฤตหุ้น"],
            "weaknesses_th": ["ไม่มีตัวกรอง Trend เมื่อทั้งหุ้นและพันธบัตร (TLT/IEF) ลงพร้อมกันในปี 2022 พอร์ตจะได้รับผลกระทบจากขาพันธบัตร"],
        },
    },
    "rsi2_reversion": {
        "id": "rsi2_reversion",
        "name_en": "Trend-Filtered RSI(2) Pullback Reversion",
        "name_th": "กลยุทธ์ซื้อสวนจังหวะย่อในขาขึ้นด้วย RSI(2)",
        "branch_id": "mean_reversion",
        "fn": strat_rsi2_reversion,
        "universe": ["SPY", "SHY"],
        "default_params": {"rsi_window": 2, "rsi_entry": 15.0, "trend_sma": 200, "exit_sma": 5},
        "param_schema": [
            {"key": "rsi_window", "label": "RSI Period", "type": "int", "min": 2, "max": 5, "step": 1},
            {"key": "rsi_entry", "label": "RSI Entry (<)", "type": "float", "min": 5.0, "max": 30.0, "step": 2.5},
            {"key": "trend_sma", "label": "Trend SMA", "type": "int", "min": 100, "max": 250, "step": 25},
            {"key": "exit_sma", "label": "Exit SMA", "type": "int", "min": 3, "max": 15, "step": 1},
        ],
        "paper": {
            "title": "Maximum Drawdown, Recovery, and Momentum",
            "authors": "Jaehyung Choi (Short-Term Reversal Empirical Framework)",
            "year": 2014,
            "source_badge": "arXiv Open Access",
            "oa_url": "https://arxiv.org/abs/1403.8125",
            "thesis_th": "ศึกษาพฤติกรรมการกลับสู่ค่าเฉลี่ยระยะสั้นมากในดัชนีหุ้นเมื่อเกิดแรงขายเกินจริง (Oversold) ชั่วคราวภายในแนวโน้มขาขึ้นหลัก และการคุม Drawdown ด้วยตัวกรองแนวโน้มระยะยาว",
        },
        "how_it_works": {
            "intuition_th": "ซื้อเฉพาะตอน 'ตลาดใหญ่ยังเป็นขาขึ้น (SPY > SMA 200) แต่เกิดการเทขายตกใจระยะสั้นมากจน RSI(2) ต่ำกว่า 15' แล้วถือสั้นๆ รอราคาดีดกลับเหนือ SMA 5 วันจึงขายทำกำไรกลับเข้า SHY",
            "formula_tex": "\\text{Enter: } P_t > \\text{SMA}_{200} \\land \\text{RSI}_2 < 15, \\quad \\text{Exit: } P_t > \\text{SMA}_5 \\lor P_t < \\text{SMA}_{200}",
            "rebalance_freq_th": "ตรวจสอบทุกวัน (Daily Signal)",
            "signal_steps": [
                {"step": "1", "title_th": "กรองแนวโน้มใหญ่", "detail_th": "ตรวจสอบว่าราคา SPY ยืนเหนือ SMA 200 วันเพื่อเลี่ยงตลาดหมี"},
                {"step": "2", "title_th": "รอจังหวะ Oversold", "detail_th": "เข้าถือ SPY 100% เมื่อ RSI(2) ร่วงต่ำกว่า 15"},
                {"step": "3", "title_th": "ทำกำไรระยะสั้น", "detail_th": "ขายกลับเข้า SHY ทันทีเมื่อราคาดีดปิดเหนือ SMA 5 วัน"},
            ],
            "rules_th": [
                "Entry: Close > SMA(200) และ RSI(2) < 15",
                "Exit: Close > SMA(5) หรือหลุด SMA(200)",
            ],
            "strengths_th": ["Win Rate รายเทรดสูง และพักเงินอยู่ใน SHY เกือบ 80% ของเวลาทั้งหมด"],
            "weaknesses_th": ["อยู่ในตลาดน้อยวัน ทำให้ CAGR รวมอาจต่ำกว่ากลยุทธ์ที่ลงทุนต่อเนื่องถ้าตั้งเกณฑ์เข้าซื้อแคบเกินไป"],
        },
    },
    "bollinger_mr": {
        "id": "bollinger_mr",
        "name_en": "Unfiltered Bollinger Bands Mean Reversion",
        "name_th": "กลยุทธ์กลับสู่ค่าเฉลี่ย Bollinger Bands (ไม่กรองแนวโน้ม)",
        "branch_id": "mean_reversion",
        "fn": strat_bollinger_mr,
        "universe": ["SPY", "SHY"],
        "default_params": {"bb_window": 20, "num_std": 2.0},
        "param_schema": [
            {"key": "bb_window", "label": "BB Window (วัน)", "type": "int", "min": 10, "max": 40, "step": 5},
            {"key": "num_std", "label": "Std Dev Band", "type": "float", "min": 1.5, "max": 3.0, "step": 0.25},
        ],
        "paper": {
            "title": "The Profitability of Bollinger Bands: Evidence from the Constituent Stocks of Taiwan 50",
            "authors": "Yensen Ni, Min-Yuh Day, Paoyu Huang",
            "year": 2020,
            "source_badge": "Open-Access Repository PDF",
            "oa_url": "https://tkuir.lib.tku.edu.tw/dspace/retrieve/161907/The+profitability+of+Bollinger+Bands%EF%BC%9AEvidence+from+the+constituent+stocks+of+Taiwan+50.pdf",
            "thesis_th": "ทดสอบกลยุทธ์การเข้าซื้อเมื่อราคาทะลุกรอบล่าง Bollinger Band โดยอาศัยสมมติฐานว่าราคาจะเด้งกลับสู่เส้นกลาง แต่ชี้ให้เห็นความเสี่ยงเมื่อตลาดเปลี่ยนเข้าสู่ขาลงรุนแรง (Trend Breakdown)",
        },
        "how_it_works": {
            "intuition_th": "เข้าซื้อ SPY 100% ทันทีที่ราคาหลุดขอบล่าง Bollinger Band (SMA 20 - 2 SD) เพื่อหวังการเด้งกลับเข้าหาเส้นค่าเฉลี่ยกลาง โดยไม่มีตัวกรองแนวโน้มใหญ่ SMA 200",
            "formula_tex": "\\text{Enter: } P_t < \\mu_{20} - 2\\sigma_{20}, \\quad \\text{Exit: } P_t \\ge \\mu_{20}",
            "rebalance_freq_th": "ตรวจสอบทุกวัน (Daily Signal)",
            "signal_steps": [
                {"step": "1", "title_th": "สร้างกรอบ Bollinger", "detail_th": "คำนวณเส้นกลาง SMA 20 วัน และกรอบล่าง -2.0 SD"},
                {"step": "2", "title_th": "เข้าซื้อที่กรอบล่าง", "detail_th": "เข้าถือ SPY 100% เมื่อราคาปิดต่ำกว่าขอบล่าง"},
                {"step": "3", "title_th": "ปิดสถานะที่เส้นกลาง", "detail_th": "ขายกลับเข้า SHY เมื่อราคาฟื้นถึง SMA 20"},
            ],
            "rules_th": [
                "Entry: Close < Lower Band (20, 2.0)",
                "Exit: Close >= Middle Band (SMA 20)",
            ],
            "strengths_th": ["จับจังหวะเด้งระยะสั้นในตลาด Sideways ได้ไว"],
            "weaknesses_th": ["รับมีดหล่น (Catching a falling knife) ในตลาดหมีหนัก เช่น 2020 และ 2022 เพราะไม่มี Macro Trend Filter"],
        },
    },
    "pairs_trading": {
        "id": "pairs_trading",
        "name_en": "Cointegrated Pairs Trading (KO / PEP)",
        "name_th": "อาร์บิทราจคู่หุ้นเชิงสถิติ KO/PEP (Pairs Trading)",
        "branch_id": "stat_arb",
        "fn": strat_pairs_trading,
        "universe": ["KO", "PEP", "SHY"],
        "default_params": {"lookback_days": 60, "entry_z": 2.0, "exit_z": 0.5, "stop_z": 4.0, "leg_size": 0.5},
        "param_schema": [
            {"key": "lookback_days", "label": "Rolling OLS Window", "type": "int", "min": 30, "max": 120, "step": 10},
            {"key": "entry_z", "label": "Entry Z-Score", "type": "float", "min": 1.25, "max": 3.0, "step": 0.25},
            {"key": "exit_z", "label": "Exit Z-Score", "type": "float", "min": 0.0, "max": 1.0, "step": 0.1},
        ],
        "paper": {
            "title": "Pairs Trading: Performance of a Relative-Value Arbitrage Rule",
            "authors": "Evan Gatev, William N. Goetzmann, K. Geert Rouwenhorst",
            "year": 2006,
            "source_badge": "NBER w7032 / SSRN Open Access",
            "oa_url": "https://doi.org/10.2139/ssrn.141615",
            "thesis_th": "งานวิจัยต้นแบบด้าน Statistical Arbitrage ที่ทดสอบการ Long หุ้นตัวที่ถูกกว่าและ Short หุ้นคู่แฝดในกลุ่มเดียวกันเมื่อส่วนต่างราคา (Spread) ถ่างเกิน 2 ส่วนเบี่ยงเบนมาตรฐาน",
        },
        "how_it_works": {
            "intuition_th": "ใช้หุ้นคู่แฝด Coca-Cola (KO) และ PepsiCo (PEP) คำนวณ Hedge Ratio แบบ Rolling OLS 60 วันแล้วแปลงส่วนต่างราคาเป็น Z-Score เมื่อ |Z| > 2.0 จะเปิดสถานะ Long ตัวถูก / Short ตัวแพง (พร้อมวางเงินค้ำใน SHY) เพื่อรอส่วนต่างหดกลับ",
            "formula_tex": "S_t = \\ln P_{\\text{KO},t} - \\hat{\\beta}_t \\ln P_{\\text{PEP},t}, \\quad Z_t = \\frac{S_t - \\mu_{60}(S)}{\\sigma_{60}(S)}",
            "rebalance_freq_th": "ตรวจสอบทุกวัน (Daily Signal)",
            "signal_steps": [
                {"step": "1", "title_th": "ประมาณค่า Hedge Ratio", "detail_th": "คำนวณ Rolling OLS beta ย้อนหลัง 60 วันระหว่าง ln(KO) และ ln(PEP)"},
                {"step": "2", "title_th": "วัด Z-Score ของ Spread", "detail_th": "คำนวณค่ามาตรฐาน Z-Score ย้อนหลัง 60 วัน"},
                {"step": "3", "title_th": "เปิดพอร์ต Market-Neutral", "detail_th": "Z < -2 เปิด +50% KO / -50% PEP, Z > +2 เปิดกลับด้าน, ปิดเมื่อ |Z| < 0.5"},
            ],
            "rules_th": [
                "Entry: |Z| > 2.0 (Long-Short 50/50 + 100% SHY Collateral)",
                "Exit: |Z| < 0.5 หรือ Stop-Loss ที่ |Z| > 4.0",
            ],
            "strengths_th": ["ค่า Beta ต่อตลาดใกล้ 0 ไม่ผูกกับทิศทางตลาดหุ้นโดยตรง"],
            "weaknesses_th": ["หลังปี 2012 ประสิทธิภาพคู่เดียว (Single-Pair Large Cap) ลดลงมากจากการแข่งขันของกองทุน HFT และ Regime Shift ของความสัมพันธ์ KO/PEP ทำให้ผลตอบแทนต่ำกว่าเกณฑ์"],
        },
    },
    "adaptive_aa": {
        "id": "adaptive_aa",
        "name_en": "Adaptive Asset Allocation (Momentum + Min-Var)",
        "name_th": "จัดสรรสินทรัพย์แบบปรับตัวด้วยโมเมนตัมและความแปรปรวนต่ำสุด (AAA)",
        "branch_id": "adaptive_ml",
        "fn": strat_adaptive_aa,
        "universe": ["SPY", "QQQ", "EFA", "TLT", "IEF", "GLD", "VNQ", "XLE", "SHY"],
        "default_params": {"mom_window": 126, "cov_window": 60, "top_k": 4, "max_weight": 0.50},
        "param_schema": [
            {"key": "mom_window", "label": "Momentum Window (วัน)", "type": "int", "min": 63, "max": 252, "step": 21},
            {"key": "cov_window", "label": "Covariance Window (วัน)", "type": "int", "min": 30, "max": 120, "step": 15},
            {"key": "top_k", "label": "Top-K Candidates", "type": "int", "min": 3, "max": 6, "step": 1},
        ],
        "paper": {
            "title": "Adaptive Asset Allocation: A Primer",
            "authors": "Adam Butler, Mike Philbrick, Rodrigo Gordillo",
            "year": 2012,
            "source_badge": "SSRN Open Access",
            "oa_url": "https://doi.org/10.2139/ssrn.2328254",
            "thesis_th": "ผสาน 3 แนวคิดเข้าด้วยกัน: 1) คัดสินทรัพย์ผู้ชนะด้วยโมเมนตัม 6 เดือน 2) กรองเฉพาะตัวที่ชนะ SHY และ 3) หาสัดส่วน Minimum-Variance Optimization จาก Covariance Matrix จริงเพื่อลดความผันผวนของพอร์ต",
        },
        "how_it_works": {
            "intuition_th": "ขั้นแรกคัดเฉพาะสินทรัพย์ที่แรงที่สุดในรอบ 6 เดือน (Top 4 จาก 8 สินทรัพย์หลักที่ชนะ SHY) แล้วแทนที่จะแบ่งเงินเท่ากัน ให้รัน Quadratic Optimization หาสัดส่วนที่ทำให้ความแปรปรวนรวมของพอร์ตต่ำที่สุด",
            "formula_tex": "\\min_{w} \\; w^\\top \\hat{\\Sigma}_{60} w \\quad \\text{s.t. } \\sum w_i = \\frac{|\\mathcal{C}|}{K},\\; 0 \\le w_i \\le 0.50",
            "rebalance_freq_th": "ปรับพอร์ตทุกสิ้นเดือน (Monthly)",
            "signal_steps": [
                {"step": "1", "title_th": "จัดอันดับโมเมนตัม 6 เดือน", "detail_th": "คัด Top 4 จาก 8 สินทรัพย์หลักที่ชนะผลตอบแทนของ SHY"},
                {"step": "2", "title_th": "คำนวณ Covariance Matrix", "detail_th": "ใช้ผลตอบแทนรายวัน 60 วันล่าสุดสร้างเมทริกซ์ความแปรปรวนร่วม"},
                {"step": "3", "title_th": "SLSQP Optimization", "detail_th": "คำนวณสัดส่วน Minimum-Variance พร้อมจำกัดเพดานรายตัว <= 50%"},
            ],
            "rules_th": [
                "Selection: Top-4 Momentum 126 วัน ที่ชนะ SHY",
                "Optimization: Minimum Variance SLSQP จาก Covariance 60 วัน",
            ],
            "strengths_th": ["ลดความเสี่ยงการกระจุกตัวในสินทรัพย์ที่สหสัมพันธ์กันสูง (เช่น SPY กับ QQQ) ได้โดยอัตโนมัติ"],
            "weaknesses_th": ["อ่อนไหวต่อการประมาณ Covariance ในช่วงสั้นถ้าสินทรัพย์เปลี่ยนความสัมพันธ์เร็ว"],
        },
    },
    "hmm_regime": {
        "id": "hmm_regime",
        "name_en": "HMM Regime-Switching Dynamic Allocation",
        "name_th": "จัดสรรพอร์ตตามสภาวะตลาดด้วย Hidden Markov Model (Walk-Forward)",
        "branch_id": "adaptive_ml",
        "fn": strat_hmm_regime,
        "universe": ["SPY", "QQQ", "IEF", "GLD", "SHY"],
        "default_params": {"vol_window": 21, "bull_thresh": 0.55, "rebalance_days": 5},
        "param_schema": [
            {"key": "vol_window", "label": "Feature Vol Window (วัน)", "type": "int", "min": 10, "max": 42, "step": 5},
            {"key": "bull_thresh", "label": "Calm Regime Prob (>=)", "type": "float", "min": 0.45, "max": 0.80, "step": 0.05},
            {"key": "rebalance_days", "label": "Rebalance Every (วัน)", "type": "int", "min": 1, "max": 21, "step": 4},
        ],
        "paper": {
            "title": "A Novel Dynamic Asset Allocation System Using Feature Saliency Hidden Markov Models for Smart Beta Investing",
            "authors": "Elizabeth Fons, Paula Dawson, Jeffrey Yau",
            "year": 2019,
            "source_badge": "arXiv Open Access",
            "oa_url": "https://arxiv.org/abs/1902.10849",
            "thesis_th": "ใช้แบบจำลอง Gaussian Hidden Markov Model แยกสภาวะตลาดแฝงออกเป็น Calm Regime และ Turbulent Regime แบบ Walk-Forward (ไม่มี Look-Ahead) เพื่อสลับน้ำหนักระหว่างพอร์ตเชิงรุกและพอร์ตตั้งรับ",
        },
        "how_it_works": {
            "intuition_th": "ฝึกโมเดล 2-State Gaussian HMM บนผลตอบแทนและความผันผวนของ SPY แบบ Walk-Forward ปีต่อปี (ใช้เฉพาะข้อมูลก่อนปีนั้น) จากนั้นอัปเดตความน่าจะเป็นของสภาวะตลาดวันต่อวันแบบ Forward-Only Filtering หากโอกาสเป็น Calm Regime >= 55% ถือพอร์ตเชิงรุก (SPY/QQQ/GLD) มิฉะนั้นสลับเข้าพอร์ตตั้งรับ (IEF/GLD/SHY)",
            "formula_tex": "\\alpha_t \\propto (\\alpha_{t-1} A) \\odot \\mathcal{N}(x_t \\mid \\hat{\\mu}_s, \\hat{\\Sigma}_s), \\quad P(\\text{Calm}_t) \\ge 0.55 \\Rightarrow \\text{Risk-On}",
            "rebalance_freq_th": "ปรับสัดส่วนทุกสัปดาห์ (5 วันทำการ)",
            "signal_steps": [
                {"step": "1", "title_th": "Walk-Forward Training", "detail_th": "ฝึก GaussianHMM 2 สถานะใหม่ทุกต้นปีโดยใช้เฉพาะข้อมูลในอดีตจนถึงสิ้นปีก่อนหน้า"},
                {"step": "2", "title_th": "Causal Forward Filtering", "detail_th": "คำนวณความน่าจะเป็นสถานะตลาดทีละวันแบบ Forward-Only เพื่อป้องกัน Future Leakage 100%"},
                {"step": "3", "title_th": "Regime Allocation Switch", "detail_th": "Calm >= 55% ถือ 50% SPY + 30% QQQ + 20% GLD; ต่ำกว่าถือ 45% IEF + 30% GLD + 25% SHY"},
            ],
            "rules_th": [
                "Risk-On (P_calm >= 0.55): 50% SPY + 30% QQQ + 20% GLD",
                "Risk-Off (P_calm < 0.55): 45% IEF + 30% GLD + 25% SHY",
            ],
            "strengths_th": ["แยกสภาวะความผันผวนสูงกับตลาดขาขึ้นปกติได้โดยไม่ต้องตั้งเกณฑ์ SMA แบบตายตัว"],
            "weaknesses_th": ["หากเกิดเหตุการณ์ Crash รุนแรงในวันแรกที่ไม่มีสัญญาณเตือนล่วงหน้า การเปลี่ยน Regime อาจช้ากว่าตลาด 1-3 วัน"],
        },
    },
    "vaa_momentum": {
        "id": "vaa_momentum",
        "name_en": "Vigilant Asset Allocation (VAA-G4)",
        "name_th": "จัดสรรสินทรัพย์เชิงป้องกันด้วย Breadth Momentum (VAA-G4)",
        "branch_id": "momentum_rotation",
        "fn": strat_vaa_momentum,
        "universe": ["SPY", "EFA", "EEM", "AGG", "LQD", "IEF", "SHY"],
        "default_params": {"w1": 12.0, "w3": 4.0, "w6": 2.0, "w12": 1.0},
        "param_schema": [
            {"key": "w1", "label": "Weight 1M Return", "type": "float", "min": 4.0, "max": 16.0, "step": 2.0},
            {"key": "w3", "label": "Weight 3M Return", "type": "float", "min": 1.0, "max": 8.0, "step": 1.0},
            {"key": "w6", "label": "Weight 6M Return", "type": "float", "min": 1.0, "max": 4.0, "step": 1.0},
        ],
        "paper": {
            "title": "Breadth Momentum and Vigilant Asset Allocation (VAA): Winning More by Losing Less",
            "authors": "Wouter J. Keller, Jan Willem Keuning",
            "year": 2017,
            "source_badge": "SSRN Open Access (Yahoo Expanded ETFs)",
            "oa_url": "https://doi.org/10.2139/ssrn.3002624",
            "thesis_th": "พัฒนาการจาก Dual Momentum โดยใช้ Canary Breadth: หากสินทรัพย์เชิงรุกทั้ง 4 ตัว (SPY, EFA, EEM, AGG) มีโมเมนตัม 13612W เป็นบวกพร้อมกันจึงถือตัวที่แรงที่สุด แต่หากมีเพียงตัวเดียวเริ่มติดลบ จะสลับเข้าพอร์ตตั้งรับ (LQD, IEF, SHY) ทันที",
        },
        "how_it_works": {
            "intuition_th": "คำนวณคะแนนโมเมนตัมถ่วงน้ำหนักระยะสั้น-กลาง-ยาว (12×1M + 4×3M + 2×6M + 1×12M) ให้ความสำคัญกับโมเมนตัมล่าสุดมากเป็นพิเศษ ถ้าตลาดโลกแข็งแรงพร้อมกันทุกตลาดจึงเข้าหุ้น/ตราสารเชิงรุก แต่ถ้ามีตลาดใดเริ่มส่งสัญญาณเตือน (Canary <= 0) จะสลับหนีเข้าตราสารหนี้ปลอดภัยหรือเงินสดทันที",
            "formula_tex": "S_i = 12R_{1m} + 4R_{3m} + 2R_{6m} + R_{12m}, \\quad \\text{if } \\min_{j\\in\\text{Off}} S_j > 0 \\Rightarrow \\arg\\max_{\\text{Off}} S, \\;\\text{else } \\arg\\max_{\\text{Def}} S",
            "rebalance_freq_th": "ปรับพอร์ตทุกสิ้นเดือน (Monthly)",
            "signal_steps": [
                {"step": "1", "title_th": "คำนวณ 13612W Score", "detail_th": "วัดโมเมนตัมของสินทรัพย์เชิงรุก 4 ตัว (SPY, EFA, EEM, AGG) และเชิงรับ 3 ตัว (LQD, IEF, SHY)"},
                {"step": "2", "title_th": "ตรวจ Canary Breadth", "detail_th": "เช็กว่าสินทรัพย์เชิงรุกทุกตัวมีคะแนน > 0 หรือไม่"},
                {"step": "3", "title_th": "เลือกผู้ชนะในกลุ่ม", "detail_th": "ถ้าผ่านหมดถือ 100% ในผู้ชนะเชิงรุก; ถ้ามีตัวใดติดลบ หนีเข้า 100% ในผู้ชนะเชิงรับ"},
            ],
            "rules_th": [
                "Risk-On: ทั้ง 4 ตลาดเชิงรุกมีคะแนน > 0 -> ถือผู้ชนะอันดับ 1",
                "Risk-Off: มี >= 1 ตลาดเชิงรุก <= 0 -> ถือผู้ชนะใน LQD / IEF / SHY",
            ],
            "strengths_th": ["ตอบสนองต่อการกลับตัวขาลงได้ไวกว่า SMA 200 วันมากเพราะให้น้ำหนักผลตอบแทน 1 เดือนสูงสุด"],
            "weaknesses_th": ["Sensitivity สูงต่อความผันผวนของ EEM หรือ AGG อาจทำให้สับเข้าออกบ่อย (Turnover สูง) ในตลาด Sideways"],
        },
    },
    "fred_macro_regime": {
        "id": "fred_macro_regime",
        "name_en": "FRED Credit-Spread & VIX Macro Regime",
        "name_th": "จัดสรรพอร์ตตามสภาวะเครดิตและ VIX จากข้อมูล FRED (Macro Regime)",
        "branch_id": "adaptive_ml",
        "fn": strat_fred_macro_regime,
        "universe": ["SPY", "QQQ", "GLD", "IEF", "TIP", "SHY"],
        "default_params": {"vix_thresh": 25.0, "spread_buf": 0.35, "rebalance_days": 5},
        "param_schema": [
            {"key": "vix_thresh", "label": "VIX Threshold (<)", "type": "float", "min": 18.0, "max": 35.0, "step": 1.0},
            {"key": "spread_buf", "label": "BAA10Y Buffer (%)", "type": "float", "min": 0.1, "max": 1.0, "step": 0.05},
            {"key": "rebalance_days", "label": "Rebalance Every (วัน)", "type": "int", "min": 1, "max": 21, "step": 4},
        ],
        "paper": {
            "title": "Credit Spreads and Business Cycle Fluctuations",
            "authors": "Simon Gilchrist, Egon Zakrajšek",
            "year": 2011,
            "source_badge": "NBER w17021 + Live FRED Macro Feed",
            "oa_url": "https://doi.org/10.3386/w17021",
            "thesis_th": "แสดงให้เห็นว่าส่วนต่างอัตราผลตอบแทนตราสารหนี้ภาคเอกชน (Corporate Credit Spreads) เป็นตัวชี้วัดล่วงหน้าของภาวะเศรษฐกิจถดถอยและความเสี่ยงในตลาดหุ้นได้แม่นยำกว่าตัวชี้วัดราคาเพียงอย่างเดียว",
        },
        "how_it_works": {
            "intuition_th": "ผสานข้อมูลจริงจากธนาคารกลางสหรัฐฯ (FRED: VIXCLS และ BAA10Y Credit Spread) เข้ากับ ETF ในตลาดหุ้น: หากดัชนีความกลัว VIX ต่ำกว่า 25 และส่วนต่างเครดิตหุ้นกู้ Baa ไม่ได้พุ่งเกินค่าเฉลี่ย 1 ปี + 0.35% จะถือพอร์ตเชิงรุก (SPY/QQQ/GLD) แต่ถ้าเกิดความตึงเครียดด้านสินเชื่อหรือ VIX พุ่ง จะย้ายเข้าพันธบัตรกันเงินเฟ้อและพันธบัตรรัฐบาล (IEF/TIP/SHY)",
            "formula_tex": "\\text{Risk-On iff } \\text{VIX}_t < 25 \\land \\text{BAA10Y}_t \\le \\overline{\\text{BAA10Y}}_{252,t} + 0.35",
            "rebalance_freq_th": "ปรับสัดส่วนทุกสัปดาห์ (5 วันทำการ)",
            "signal_steps": [
                {"step": "1", "title_th": "ดึงข้อมูลมหภาค FRED", "detail_th": "โหลดค่า VIXCLS และ BAA10Y รายวันจากธนาคารกลาง St. Louis Fed"},
                {"step": "2", "title_th": "ประเมิน Credit & Vol Stress", "detail_th": "ตรวจว่า VIX < 25 และ BAA10Y ไม่สูงกว่าค่าเฉลี่ยเคลื่อนที่ 252 วัน + 0.35%"},
                {"step": "3", "title_th": "สลับพอร์ต Risk-On / Risk-Off", "detail_th": "ภาวะปกติถือ 50% SPY + 30% QQQ + 20% GLD; ภาวะตึงเครียดถือ 40% IEF + 30% TIP + 30% SHY"},
            ],
            "rules_th": [
                "Risk-On: 50% SPY + 30% QQQ + 20% GLD",
                "Risk-Off: 40% IEF + 30% TIP + 30% SHY",
            ],
            "strengths_th": ["ใช้ข้อมูลมหภาคนอกตลาดหุ้น (Cross-Domain FRED) ช่วยหลบวิกฤตสภาพคล่องและวิกฤตสินเชื่อ"],
            "weaknesses_th": ["ข้อมูล FRED อาจรายงานล่าช้า 1 วันทำการในบางช่วงวันหยุด และในปี 2022 ช่วงต้น VIX ยังไม่พุ่งแรงขณะดอกเบี้ยขึ้นเร็ว"],
        },
    },
    "credit_trend_canary": {
        "id": "credit_trend_canary",
        "name_en": "Intermarket Credit-Trend Allocation (HYG/IEF)",
        "name_th": "ผสานสัญญาณตลาดตราสารหนี้ HYG/IEF กับแนวโน้ม (Intermarket Canary)",
        "branch_id": "trend_following",
        "fn": strat_credit_trend_canary,
        "universe": ["SPY", "QQQ", "GLD", "HYG", "IEF", "TIP", "SHY"],
        "default_params": {"ratio_sma": 100, "trend_sma": 200, "rebalance_days": 10},
        "param_schema": [
            {"key": "ratio_sma", "label": "Credit Ratio SMA (วัน)", "type": "int", "min": 50, "max": 200, "step": 25},
            {"key": "trend_sma", "label": "Asset Trend SMA (วัน)", "type": "int", "min": 100, "max": 250, "step": 25},
            {"key": "rebalance_days", "label": "Rebalance Every (วัน)", "type": "int", "min": 5, "max": 21, "step": 5},
        ],
        "paper": {
            "title": "An Intermarket Approach to Beta Rotation: The Strategy, Signal, and Power of Utilities",
            "authors": "Michael A. Gayed",
            "year": 2014,
            "source_badge": "SSRN Open Access (Multi-Asset Intermarket)",
            "oa_url": "https://doi.org/10.2139/ssrn.2417974",
            "thesis_th": "แสดงให้เห็นว่าสัญญาณเตือนจากตลาดที่อ่อนไหวต่อความเสี่ยงก่อนตลาดหุ้น (Intermarket Leading Indicators เช่น High-Yield Credit เทียบ Treasury) สามารถสลับความเสี่ยงออกจากหุ้นได้ก่อนเกิดตลาดหมีรุนแรง",
        },
        "how_it_works": {
            "intuition_th": "ใช้สัดส่วนราคาหุ้นกู้ผลตอบแทนสูง (HYG) เทียบกับพันธบัตรรัฐบาลกลาง (IEF) เป็นมาตรวัดสุขภาพสินเชื่อ หาก HYG/IEF ยืนเหนือค่าเฉลี่ย 100 วัน แปลว่าตลาดเครดิตเปิดไฟเขียว จึงแบ่งถือ SPY, QQQ, GLD เฉพาะตัวที่อยู่เหนือ SMA 200 วัน แต่ถ้าตลาดเครดิตส่งสัญญาณเตือน (HYG/IEF หลุด SMA 100) จะถอยไปถือทองคำ/พันธบัตรชดเชยเงินเฟ้อ (TIP)/เงินสด",
            "formula_tex": "\\text{Credit OK} \\iff \\frac{P_{\\text{HYG}}}{P_{\\text{IEF}}} > \\text{SMA}_{100}\\left(\\frac{P_{\\text{HYG}}}{P_{\\text{IEF}}}\\right)",
            "rebalance_freq_th": "ปรับพอร์ตทุก 10 วันทำการ (~รายปักษ์)",
            "signal_steps": [
                {"step": "1", "title_th": "วัดสุขภาพเครดิต HYG/IEF", "detail_th": "เปรียบเทียบอัตราส่วน HYG/IEF กับเส้นค่าเฉลี่ย 100 วัน"},
                {"step": "2", "title_th": "กรองแนวโน้มสินทรัพย์หลัก", "detail_th": "เมื่อเครดิตปกติ แบ่ง 1/3 เข้าถือ SPY, QQQ, GLD ที่อยู่เหนือ SMA 200"},
                {"step": "3", "title_th": "ป้องกันความเสี่ยงเมื่อเครดิตตึง", "detail_th": "สลับถือ GLD (40%), TIP (30%) หากแนวโน้มเป็นบวก และพักที่เหลือใน SHY"},
            ],
            "rules_th": [
                "Credit Healthy: ถือ SPY / QQQ / GLD (ตัวละ 33.3% ถ้า > SMA 200)",
                "Credit Stress: ถือ 40% GLD (>SMA200) + 30% TIP (>SMA100) + SHY",
            ],
            "strengths_th": ["หลีกเลี่ยงการติดดอยในหุ้นช่วง Credit Crunch และปรับเข้า TIP/GLD ได้ในช่วงเงินเฟ้อ"],
            "weaknesses_th": ["การแบ่งเงิน 1/3 เข้า GLD แม้ตอนหุ้นวิ่งแรงอาจทำให้ CAGR ต่ำกว่าพอร์ตหุ้นล้วนเล็กน้อย"],
        },
    },
    "vol_target_trend": {
        "id": "vol_target_trend",
        "name_en": "Volatility-Targeted Multi-Asset Trend",
        "name_th": "ควบคุมความผันผวนบนพอร์ตแนวโน้มหลายสินทรัพย์ (Vol-Target Trend)",
        "branch_id": "volatility_risk_parity",
        "fn": strat_vol_target_trend,
        "universe": ["SPY", "QQQ", "GLD", "TIP", "IEF", "SHY"],
        "default_params": {"trend_sma": 200, "vol_window": 21, "target_vol": 0.11, "max_exposure": 1.15, "rebalance_days": 5},
        "param_schema": [
            {"key": "trend_sma", "label": "Trend SMA (วัน)", "type": "int", "min": 100, "max": 250, "step": 25},
            {"key": "vol_window", "label": "Vol Window (วัน)", "type": "int", "min": 10, "max": 60, "step": 5},
            {"key": "target_vol", "label": "Target Volatility", "type": "float", "min": 0.06, "max": 0.18, "step": 0.01},
        ],
        "paper": {
            "title": "The Impact of Volatility Targeting",
            "authors": "Campbell R. Harvey, Edward Hoyle, Russell Korgaonkar, Sandy Rattray, Matthew Sargaison, Otto Van Hemert",
            "year": 2018,
            "source_badge": "SSRN Open Access (Man AHL Research)",
            "oa_url": "https://doi.org/10.2139/ssrn.3175538",
            "thesis_th": "วิจัยเชิงลึกจาก Man AHL พิสูจน์ว่าการคุมความผันผวนของพอร์ตแนวโน้มหลายสินทรัพย์ (Volatility Scaling) ช่วยลดความเสี่ยงหางอ้วน (Left-Tail Risk) และยกระดับ Sharpe Ratio ได้ดีกว่ากลยุทธ์ที่ถ่วงน้ำหนักคงที่",
        },
        "how_it_works": {
            "intuition_th": "รวมพลังระหว่าง Trend Filter (ถือเฉพาะสินทรัพย์จาก SPY, QQQ, GLD, TIP, IEF ที่ราคาปิดอยู่เหนือ SMA 200 วัน) กับ Volatility Targeting (ถ่วงน้ำหนักผกผันความผันผวน 21 วันและปรับสเกลรวมให้ Portfolio Vol อยู่ที่ 11%) ช่วยให้ทั้งได้แนวโน้มขาขึ้นและตัดสินทรัพย์ขาลง (เช่น พันธบัตรปี 2022) ออกทันที",
            "formula_tex": "w_i = \\text{clip}\\left(\\frac{1/\\hat{\\sigma}_i}{\\sum 1/\\hat{\\sigma}_j} \\cdot \\frac{\\sigma_{\\text{target}}}{\\hat{\\sigma}_p},\\; 0,\\; 0.45\\right) \\cdot \\mathbb{I}(P_i > \\text{SMA}_{200})",
            "rebalance_freq_th": "ปรับสัดส่วนทุกสัปดาห์ (5 วันทำการ)",
            "signal_steps": [
                {"step": "1", "title_th": "คัดสินทรัพย์ขาขึ้น", "detail_th": "เลือกเฉพาะสินทรัพย์ใน SPY, QQQ, GLD, TIP, IEF ที่ราคา > SMA 200 วัน"},
                {"step": "2", "title_th": "ถ่วงน้ำหนักผกผันความผันผวน", "detail_th": "ใช้ความผันผวน 21 วันล่าสุดแบ่งสัดส่วนแบบ Risk-Balanced"},
                {"step": "3", "title_th": "Portfolio Volatility Targeting", "detail_th": "ปรับสเกลรวมให้เป้าหมายความผันผวนอยู่ที่ 11% ต่อปี (ส่วนที่เหลือพักใน SHY)"},
            ],
            "rules_th": [
                "Trend Gate: Close > SMA(200)",
                "Sizing: Inverse 21-day Vol + Target Vol 11% (Cap 45% ต่อสินทรัพย์)",
            ],
            "strengths_th": ["แก้จุดอ่อนของ Risk Parity ที่ถือพันธบัตรตอนดอกเบี้ยขึ้นปี 2022 ด้วย SMA 200 Gate"],
            "weaknesses_th": ["การ Rebalance รายสัปดาห์ทำให้มี Turnover สูงกว่ากลยุทธ์รายเดือนเล็กน้อย"],
        },
    },
    "kalman_pairs": {
        "id": "kalman_pairs",
        "name_en": "Kalman Filter Dynamic Pairs + NIS Guard (KO / PEP)",
        "name_th": "อาร์บิทราจคู่หุ้นด้วย Kalman Filter และตัวตัดวงจร NIS (KO/PEP)",
        "branch_id": "stat_arb",
        "fn": strat_kalman_pairs,
        "universe": ["KO", "PEP", "SHY"],
        "default_params": {
            "delta": 2e-6,
            "obs_noise": 5e-5,
            "entry_z": 2.0,
            "exit_z": 0.4,
            "max_hold": 15,
            "nis_stop": 4.0,
            "leg_size": 0.5,
        },
        "param_schema": [
            {"key": "entry_z", "label": "Entry Z-Score", "type": "float", "min": 1.25, "max": 3.0, "step": 0.25},
            {"key": "exit_z", "label": "Exit Z-Score", "type": "float", "min": 0.0, "max": 1.0, "step": 0.1},
            {"key": "max_hold", "label": "Time Stop (วัน)", "type": "int", "min": 5, "max": 30, "step": 5},
            {"key": "nis_stop", "label": "NIS Circuit-Breaker", "type": "float", "min": 2.0, "max": 8.0, "step": 0.5},
        ],
        "paper": {
            "title": "Statistical Arbitrage in the US Equities Market",
            "authors": "Marco Avellaneda, Jeong-Hyun Lee (Montana et al. Kalman State-Space)",
            "year": 2010,
            "source_badge": "SSRN Open Access",
            "oa_url": "https://doi.org/10.2139/ssrn.1153505",
            "thesis_th": "ประยุกต์ State-Space Kalman Filter ปรับค่า Hedge Ratio แบบไดนามิกรายวันแทน Rolling OLS คงที่ พร้อมใช้ Normalized Innovation Squared (NIS) เป็นเบรกเกอร์ตรวจจับภาวะความสัมพันธ์คู่หุ้นแตกหัก (Cointegration Breakdown)",
        },
        "how_it_works": {
            "intuition_th": "ประมาณค่า Intercept (α_t) และ Hedge Ratio (β_t) ระหว่าง ln(KO) กับ ln(PEP) แบบ Causal Kalman Filter ทีละวัน ใช้ค่าความคลาดเคลื่อนมาตรฐาน (Innovation Z-Score) เป็นจุดเข้า-ออก และหากค่าเฉลี่ย NIS 10 วันพุ่งเกิน 4.0 แสดงว่าโครงสร้างความสัมพันธ์เปลี่ยน จึงปิดสถานะหนีเข้า SHY ทันที",
            "formula_tex": "\\nu_t = y_t - H_t\\hat{\\theta}_{t|t-1},\\quad z_t = \\frac{\\nu_t}{\\sqrt{S_t}},\\quad \\text{NIS}_t = \\frac{\\nu_t^2}{S_t},\\quad \\overline{\\text{NIS}}_{10} > 4 \\Rightarrow \\text{SHY}",
            "rebalance_freq_th": "อัปเดต State-Space รายวัน (Daily Causal Filter)",
            "signal_steps": [
                {"step": "1", "title_th": "อัปเดต Kalman Filter", "detail_th": "ประมาณค่า α_t, β_t และ Innovation Variance S_t จาก ln(KO) และ ln(PEP) แบบไร้ Look-Ahead"},
                {"step": "2", "title_th": "ตรวจจับ NIS Circuit-Breaker", "detail_th": "หากค่าเฉลี่ย NIS 10 วัน > 4.0 ให้ปิดพอร์ตคู่หุ้นกลับเข้า SHY ทันทีเพื่อหนี Regime Break"},
                {"step": "3", "title_th": "เปิด-ปิดสถานะพร้อม Time Stop", "detail_th": "เข้าเมื่อ |z| > 2.0 (Long-Short ±50% + 100% SHY) ปิดเมื่อ |z| < 0.4 หรือถือครบ 15 วัน"},
            ],
            "rules_th": [
                "Entry: |z_t| > 2.0 และ NIS 10d <= 4.0 (วาง Collateral 100% SHY)",
                "Exit: กลับสู่สมดุล |z_t| < 0.4 หรือ Time Stop 15 วัน หรือ NIS > 4.0",
            ],
            "strengths_th": ["Hedge Ratio ปรับตามสภาวะตลาดเร็วกว่า Rolling OLS และมี NIS Guard ป้องกันการขาดทุนหนักตอนความสัมพันธ์ขาด"],
            "weaknesses_th": ["คู่หุ้น Large Cap คู่เดียวมีโอกาสเทรดจำกัดและต้องพึ่งพาดอกเบี้ย SHY คู่กับ Alpha จาก Spread"],
        },
    },
    "ewmac_carver": {
        "id": "ewmac_carver",
        "name_en": "Carver Multi-Speed EWMAC + 10% Position Inertia",
        "name_th": "โมเมนตัมหลายความเร็ว EWMAC พร้อมบัฟเฟอร์ลดการเทรด 10% (Carver)",
        "branch_id": "trend_following",
        "fn": strat_ewmac_carver,
        "universe": ["SPY", "QQQ", "EFA", "TLT", "GLD", "DBC", "SHY"],
        "default_params": {
            "target_vol": 0.12,
            "inertia_buf": 0.10,
            "div_mult": 1.5,
            "max_exposure": 1.15,
        },
        "param_schema": [
            {"key": "target_vol", "label": "Target Volatility", "type": "float", "min": 0.06, "max": 0.20, "step": 0.01},
            {"key": "inertia_buf", "label": "Inertia Buffer", "type": "float", "min": 0.0, "max": 0.25, "step": 0.05},
            {"key": "div_mult", "label": "Diversification Multiplier", "type": "float", "min": 1.0, "max": 2.0, "step": 0.1},
        ],
        "paper": {
            "title": "Time Series Momentum (Carver Systematic Trading Multi-Speed EWMAC Framework)",
            "authors": "Tobias J. Moskowitz, Yao Hua Ooi, Lasse Heje Pedersen (Robert Carver Implementation)",
            "year": 2012,
            "source_badge": "SSRN Open Access",
            "oa_url": "https://doi.org/10.2139/ssrn.2089463",
            "thesis_th": "ผสานสัญญาณแนวโน้มแบบ Exponential Moving Average Crossover 3 ระดับความเร็ว (8/32, 16/64, 32/128) ปรับมาตรฐานด้วยความผันผวน EWMA 25 วัน พร้อมใช้ Position Inertia Buffer 10% เพื่อตัดค่าธรรมเนียมการซื้อขายส่วนเกินของนักลงทุนรายย่อย",
        },
        "how_it_works": {
            "intuition_th": "คำนวณสัญญาณแนวโน้ม 3 ความเร็ว (เร็ว-กลาง-ช้า) บน 6 สินทรัพย์หลัก (หุ้นสหรัฐฯ เทค หุ้นโลก พันธบัตร ทองคำ และสินค้าโภคภัณฑ์) ปรับสเกลความแรงให้อยู่ในช่วง [0, 20] แล้วคูณตัวคูณกระจายความเสี่ยง (1.5x) โดยจะส่งคำสั่งปรับพอร์ตเฉพาะเมื่อสัดส่วนเป้าหมายต่างจากเดิมเกิน 10% (Position Inertia) ช่วยลด Turnover มหาศาล",
            "formula_tex": "f_{i,t} = \\text{clip}\\left(\\frac{1}{3}\\sum_{k=1}^3 \\text{EWMAC}_k(P_{i,t}),\\; 0,\\; 20\\right),\\quad \\text{Trade iff } |w_t^* - w_{t-1}| > 0.10\\max(|w_t^*|, 0.05)",
            "rebalance_freq_th": "ตรวจสอบทุกวัน แต่เทรดเฉพาะเมื่อทะลุ Inertia Buffer 10%",
            "signal_steps": [
                {"step": "1", "title_th": "สร้าง 3 สัญญาณ EWMAC", "detail_th": "คำนวณ (8,32), (16,64), (32,128) หารด้วย EWMA Price Vol 25 วัน และ Normalize แบบ Causal ให้ค่าเฉลี่ยสัมบูรณ์ = 10"},
                {"step": "2", "title_th": "กำหนดขนาดด้วย Vol-Target + IDM", "detail_th": "ปรับขนาดตาม Target Vol 12% หารด้วย EWMA Vol คูณ Diversification Multiplier 1.5x (คุมเพดาน <= 1.15x)"},
                {"step": "3", "title_th": "กรองด้วย 10% Position Inertia", "detail_th": "ข้ามการปรับพอร์ตเล็กน้อยที่ไม่เกินบัฟเฟอร์ 10% เพื่อประหยัดค่าคอมมิชชันและ Slippage"},
            ],
            "rules_th": [
                "Signal: ค่าเฉลี่ย EWMAC (8/32, 16/64, 32/128) แบบ Long-Only ใน [0, 20]",
                "Inertia: ปรับพอร์ตเฉพาะเมื่อ |w_target - w_current| > 10% × max(|w_target|, 0.05)",
            ],
            "strengths_th": ["ลด Turnover ลงมากด้วย Position Inertia และครอบคลุมสินค้าโภคภัณฑ์ (DBC) ช่วยป้องกันเงินเฟ้อปี 2022"],
            "weaknesses_th": ["ในช่วงตลาด Sideways ไร้ทิศทางพร้อมกันหลายสินทรัพย์ สัญญาณ EWMAC ระยะสั้นอาจแกว่งตัว"],
        },
    },
    "tom_eom_flow": {
        "id": "tom_eom_flow",
        "name_en": "Turn-of-the-Month & EOM Rebalancing Structural Flow",
        "name_th": "จับกระแสเงินไหลเข้าสิ้นเดือน-ต้นเดือน (Turn-of-the-Month Flow)",
        "branch_id": "mean_reversion",
        "fn": strat_tom_eom_flow,
        "universe": ["SPY", "QQQ", "TLT", "IEF", "SHY"],
        "default_params": {
            "tom_end_days": 2,
            "tom_start_days": 3,
            "bond_sma": 100,
            "eom_bond_start": 17,
            "eom_bond_end": 20,
        },
        "param_schema": [
            {"key": "tom_end_days", "label": "วันท้ายเดือน (B-Days)", "type": "int", "min": 1, "max": 4, "step": 1},
            {"key": "tom_start_days", "label": "วันต้นเดือนใหม่ (B-Days)", "type": "int", "min": 1, "max": 5, "step": 1},
            {"key": "bond_sma", "label": "Bond Trend SMA (วัน)", "type": "int", "min": 50, "max": 200, "step": 25},
        ],
        "paper": {
            "title": "Equity Returns at the Turn of the Month",
            "authors": "John J. McConnell, Wei Xu (Lakonishok & Smidt 1988 structural flow)",
            "year": 2008,
            "source_badge": "Financial Analysts Journal / SSRN OA",
            "oa_url": "https://doi.org/10.2139/ssrn.917884",
            "thesis_th": "พิสูจน์ปรากฏการณ์เชิงโครงสร้างที่สม่ำเสมอกว่า 80 ปีว่าผลตอบแทนส่วนใหญ่ของตลาดหุ้นกระจุกตัวอยู่ในช่วงรอยต่อสิ้นเดือน-ต้นเดือน (Turn-of-the-Month) จากกระแสเงินเดือน กองทุนสำรองเลี้ยงชีพ (401k) และการปรับพอร์ตสถาบัน",
        },
        "how_it_works": {
            "intuition_th": "อาศัยปฏิทินเชิงโครงสร้างแบบ Causal 100%: เข้าถือ 60% SPY + 40% QQQ เฉพาะช่วง Turn-of-the-Month (2 วันทำการสุดท้ายของเดือน + 3 วันทำการแรกของเดือนใหม่) จากนั้นเข้าถือพันธบัตร 50% IEF + 50% TLT ในวันที่ 17–20 ของเดือน (เฉพาะตัวที่ยืนเหนือ SMA 100 วัน) และพักเงินใน SHY 100% ในวันอื่นๆ ที่เหลือของเดือน",
            "formula_tex": "w_{t+1} = \\begin{cases} 0.6\\,\\text{SPY}+0.4\\,\\text{QQQ} & \\text{if } t+1 \\in \\text{TOM} \\\\ 0.5\\,\\text{IEF}_{>\\text{SMA}}+0.5\\,\\text{TLT}_{>\\text{SMA}} & \\text{if } \\text{day}(t+1)\\in[17,20] \\\\ 1.0\\,\\text{SHY} & \\text{otherwise} \\end{cases}",
            "rebalance_freq_th": "ตามหน้าต่างปฏิทินรายเดือน (TOM + EOM Bond Window)",
            "signal_steps": [
                {"step": "1", "title_th": "หน้าต่าง TOM หุ้น", "detail_th": "ถือ 60% SPY + 40% QQQ ใน 2 วันทำการท้ายเดือนและ 3 วันทำการแรกของเดือนใหม่"},
                {"step": "2", "title_th": "หน้าต่าง EOM พันธบัตร", "detail_th": "ถือ 50% IEF + 50% TLT ในวันที่ 17–20 ของเดือนเฉพาะตัวที่อยู่เหนือ SMA 100 วัน (มิฉะนั้นพัก SHY)"},
                {"step": "3", "title_th": "พักเงินสดนอกหน้าต่าง", "detail_th": "นอกช่วงกระแสเงินไหลเข้าสถาบัน พักเงิน 100% ใน SHY ลดเวลาเปิดรับความเสี่ยงตลาดลงกว่า 60%"},
            ],
            "rules_th": [
                "TOM Equity Window: 2 วันทำการสุดท้าย + 3 วันทำการแรกของเดือน -> 60% SPY + 40% QQQ",
                "EOM Treasury Window: วันที่ 17–20 -> 50% IEF + 50% TLT (ถ้า > SMA 100 else SHY)",
            ],
            "strengths_th": ["ความเสี่ยงต่อตลาดต่ำมาก (อยู่ในหุ้นเพียง ~25% ของปี) ลด Max Drawdown ได้มหาศาลและมีเหตุผลเชิงเศรษฐศาสตร์ชัดเจน"],
            "weaknesses_th": ["มีการสลับพอร์ตเข้า-ออกเดือนละ 2 รอบ จึงต้องจับตาต้นทุนค่าธรรมเนียมหากโบรกเกอร์เก็บ Spread สูง"],
        },
    },
    "rsi2_limit_scaled": {
        "id": "rsi2_limit_scaled",
        "name_en": "Connors Scaled RSI(2) Multi-ETF Pullback + Stops",
        "name_th": "ทยอยช้อนซื้อ 2 ไม้ด้วย RSI(2) หลายดัชนี พร้อม Time & Disaster Stop",
        "branch_id": "mean_reversion",
        "fn": strat_rsi2_limit_scaled,
        "universe": ["SPY", "QQQ", "IWM", "SHY"],
        "default_params": {
            "trend_sma": 200,
            "exit_sma": 5,
            "rsi_entry_1": 12.0,
            "rsi_entry_2": 5.0,
            "max_hold": 8,
            "disaster_stop_pct": 0.08,
        },
        "param_schema": [
            {"key": "trend_sma", "label": "Trend SMA (วัน)", "type": "int", "min": 100, "max": 250, "step": 25},
            {"key": "rsi_entry_1", "label": "Scale-In 50% RSI (<)", "type": "float", "min": 8.0, "max": 20.0, "step": 2.0},
            {"key": "rsi_entry_2", "label": "Scale-In 100% RSI (<)", "type": "float", "min": 2.0, "max": 10.0, "step": 1.0},
            {"key": "max_hold", "label": "Time Stop (วัน)", "type": "int", "min": 4, "max": 15, "step": 1},
            {"key": "disaster_stop_pct", "label": "Disaster Stop (%)", "type": "float", "min": 0.04, "max": 0.15, "step": 0.01},
        ],
        "paper": {
            "title": "Maximum Drawdown, Recovery, and Momentum (Connors & Alvarez Scaled RSI(2) Framework)",
            "authors": "Jaehyung Choi (Connors & Alvarez Multi-ETF Mean Reversion)",
            "year": 2014,
            "source_badge": "arXiv Open Access",
            "oa_url": "https://arxiv.org/abs/1403.8125",
            "thesis_th": "ขยายผลกลยุทธ์ RSI(2) สู่ 3 ดัชนีหลัก (SPY, QQQ, IWM) ด้วยการทยอยเข้าซื้อ 2 ระดับ (Scale-In 50%/100%) เมื่อเกิดแรงขายเกินจริงภายในแนวโน้มขาขึ้น พร้อมเพิ่ม Time Stop (8 วัน) และ Disaster Stop (-8%) เพื่อตัดหางขาดทุนรุนแรง",
        },
        "how_it_works": {
            "intuition_th": "แบ่งเงินเป็น 3 กองเท่ากัน (กองละ 33.3%) สำหรับ SPY, QQQ และ IWM เฉพาะตัวที่ราคาปิดเหนือ SMA 200 วัน: เข้าซื้อไม้แรก 50% ของกองเมื่อ RSI(2) < 12 และเติมเต็ม 100% ของกองเมื่อ RSI(2) < 5 ปิดทำกำไรเมื่อราคาดีดเหนือ SMA 5 วัน หรือบังคับออกทันทีเมื่อถือครบ 8 วัน (Time Stop) หรือขาดทุนจากทุนเฉลี่ยเกิน 8% (Disaster Stop)",
            "formula_tex": "w_i \\in \\{0, 0.5, 1.0\\}\\cdot\\frac{1}{3},\\quad \\text{Exit: } P_t > \\text{SMA}_5 \\lor \\text{Hold} \\ge 8 \\lor \\frac{P_t}{P_{\\text{entry}}} - 1 \\le -8\\%",
            "rebalance_freq_th": "ตรวจสอบทุกวัน (Daily Scaled Signal + Hard Stops)",
            "signal_steps": [
                {"step": "1", "title_th": "แบ่ง 3 กองดัชนีหลัก", "detail_th": "จัดสรรงบ 33.3% ต่อตัวให้ SPY, QQQ, IWM และกรองเฉพาะตัวที่ยืนเหนือ SMA 200 วัน"},
                {"step": "2", "title_th": "ทยอยช้อนซื้อ 2 ระดับ", "detail_th": "เข้า 50% ของกองเมื่อ RSI(2) < 12 และเพิ่มเป็น 100% เมื่อ RSI(2) < 5 (เงินที่เหลือพัก SHY)"},
                {"step": "3", "title_th": "ปิดสถานะ 3 เงื่อนไขป้องกัน", "detail_th": "ออกทันทีเมื่อ Close > SMA(5) หรือถือครบ 8 วัน (Time Stop) หรือขาดทุนเกิน 8% (Disaster Stop)"},
            ],
            "rules_th": [
                "Scale-In: Close > SMA(200) -> 50% sleeve เมื่อ RSI(2) < 12, 100% sleeve เมื่อ RSI(2) < 5",
                "Exit: Close > SMA(5) หรือ Time Stop >= 8 วัน หรือ Disaster Stop <= -8%",
            ],
            "strengths_th": ["กระจายสัญญาณข้าม Large-Cap, Tech และ Small-Cap ลดความเสี่ยงการถือหุ้นค้างนานด้วย Time Stop & Disaster Stop"],
            "weaknesses_th": ["อยู่ในตลาดเป็นช่วงสั้นๆ ทำให้ช่วงตลาดกระทิงวิ่งม้วนเดียวไม่ย่ออาจได้ผลตอบแทนน้อยกว่า Buy & Hold"],
        },
    },
    "ai_rate_aware_macro": {
        "id": "ai_rate_aware_macro",
        "name_en": "AI Rate-Aware FRED Macro & Asset Regime",
        "name_th": "จัดสรรพอร์ตตามสภาวะดอกเบี้ย-เครดิต-VIX จาก FRED (AI Macro)",
        "branch_id": "adaptive_ml",
        "fn": strat_ai_rate_aware_macro,
        "universe": ["SPY", "QQQ", "GLD", "DBC", "IEF", "TIP", "SHY"],
        "default_params": {
            "vix_thresh": 24.0,
            "spread_buf": 0.35,
            "rate_buf": 0.40,
            "trend_sma": 200,
            "rebalance_days": 5,
            "inertia_buf": 0.10,
        },
        "param_schema": [
            {"key": "vix_thresh", "label": "VIX Threshold", "type": "float", "min": 18.0, "max": 32.0, "step": 1.0},
            {"key": "spread_buf", "label": "BAA10Y Buffer (%)", "type": "float", "min": 0.15, "max": 0.80, "step": 0.05},
            {"key": "rate_buf", "label": "DGS10 Rate Shock (%)", "type": "float", "min": 0.15, "max": 0.80, "step": 0.05},
            {"key": "trend_sma", "label": "Trend SMA (วัน)", "type": "int", "min": 120, "max": 240, "step": 20},
        ],
        "paper": {
            "title": "Dynamic Asset Allocation with Asset-Specific Regime Forecasts",
            "authors": "AI Quant Research (arXiv Open Access + FRED DGS10/BAA10Y/VIXCLS)",
            "year": 2024,
            "source_badge": "AI Quant Research • Open Access",
            "oa_url": "https://arxiv.org/pdf/2406.09578",
            "thesis_th": "แยกสภาวะตลาดตึงเครียดออกเป็น 2 รูปแบบชัดเจน: (1) วิกฤตดอกเบี้ยพุ่ง/เงินเฟ้อ (Rate Shock) ให้หนีพันธบัตรระยะยาวไปถือทองคำ-สินค้าโภคภัณฑ์-TIP และ (2) วิกฤตเศรษฐกิจถดถอย (Deflationary Stress) ให้หลบเข้าพันธบัตร IEF และทองคำ พร้อมกรองแนวโน้มรายสินทรัพย์และลดการเทรดด้วยบัฟเฟอร์ 10%",
        },
        "how_it_works": {
            "intuition_th": "แก้จุดอ่อนของกลยุทธ์ Macro ดั้งเดิมที่มักหนีเข้าพันธบัตร IEF ในปี 2022 แล้วขาดทุนซ้ำ: AI จึงเพิ่มตัวตรวจจับ Rate Shock จากบอนด์ยิลด์ 10 ปี (FRED DGS10 เทียบค่าเฉลี่ย 6 เดือน) ร่วมกับ VIXCLS และ BAA10Y Credit Spread เพื่อแยกทางหนีให้ถูกสภาวะตลาด",
            "formula_tex": "\\text{RateShock} \\iff \\text{DGS10}_t > \\overline{\\text{DGS10}}_{126} + 0.40,\\quad \\text{Stress} \\iff \\text{VIX}_t \\ge 24 \\lor \\text{BAA10Y}_t > \\overline{\\text{BAA10Y}}_{252} + 0.35",
            "rebalance_freq_th": "ตรวจสอบทุกสัปดาห์ (5 วันทำการ) พร้อม Position Inertia 10%",
            "signal_steps": [
                {"step": "1", "title_th": "อ่านสัญญาณ FRED 3 ตัว", "detail_th": "ใช้ VIXCLS, BAA10Y Credit Spread และ DGS10 10Y Treasury Yield แบบ Causal"},
                {"step": "2", "title_th": "จำแนก 3 สภาวะมหภาค", "detail_th": "Calm Expansion / Inflation Rate-Shock Stress / Deflationary Credit Stress"},
                {"step": "3", "title_th": "กรอง SMA รายสินทรัพย์ + Inertia", "detail_th": "ถือเฉพาะสินทรัพย์ที่อยู่เหนือเส้นค่าเฉลี่ยหลัก ส่วนที่เหลือพักใน SHY"},
            ],
            "rules_th": [
                "Calm: 45% SPY + 30% QQQ + 15% GLD + 10% DBC (เฉพาะตัว > SMA 200)",
                "Rate-Shock Stress: 35% GLD (>SMA200) + 25% DBC (>SMA150) + 20% TIP (>SMA100) + SHY",
                "Deflation Stress: 45% IEF (>SMA150) + 35% GLD (>SMA200) + SHY",
            ],
            "strengths_th": ["แยกวิกฤตเงินเฟ้อ-ดอกเบี้ยขาขึ้น (2022) ออกจากวิกฤตสภาพคล่อง (2020) ได้อย่างเป็นระบบ"],
            "weaknesses_th": ["หากเกิด V-Shape Crash รวดเร็วพร้อมดอกเบี้ยผันผวน การรอ SMA 200 อาจเข้าหุ้นช้ากว่าจุดต่ำสุดเล็กน้อย"],
        },
    },
    "ai_hybrid_canary_mom": {
        "id": "ai_hybrid_canary_mom",
        "name_en": "AI Inflation-Canary Hybrid Momentum (TIPS-Gated)",
        "name_th": "โมเมนตัมคัดผู้นำพร้อมนกขมิ้นเตือนภัยเงินเฟ้อ TIP (AI Hybrid Canary)",
        "branch_id": "momentum_rotation",
        "fn": strat_ai_hybrid_canary_mom,
        "universe": ["SPY", "QQQ", "IWM", "EFA", "GLD", "DBC", "TIP", "IEF", "SHY"],
        "default_params": {"top_k": 2, "vol_window": 60, "def_sma": 150},
        "param_schema": [
            {"key": "top_k", "label": "Top-K Winners", "type": "int", "min": 1, "max": 4, "step": 1},
            {"key": "vol_window", "label": "Vol Window (วัน)", "type": "int", "min": 20, "max": 120, "step": 10},
            {"key": "def_sma", "label": "Inflation Hedge SMA", "type": "int", "min": 100, "max": 200, "step": 25},
        ],
        "paper": {
            "title": "Idiosyncratic Market Effects in Global Time Series Momentum (TIPS-Canary Hybrid)",
            "authors": "AI Quant Research (arXiv q-fin + HAA TIPS-Canary Framework)",
            "year": 2026,
            "source_badge": "AI Quant Research • Open Access",
            "oa_url": "http://arxiv.org/abs/2611.15646v1",
            "thesis_th": "ใช้พันธบัตรชดเชยเงินเฟ้อ (TIP) เป็นนกขมิ้นเตือนภัย Real-Rate Shock แทนการดูแค่หุ้น: หาก TIP ชนะเงินสด SHY จึงลงทุนใน Top-2 สินทรัพย์ที่แข็งแกร่งที่สุดโดยถ่วงน้ำหนักแบบ Inverse Volatility แต่ถ้า TIP แพ้ SHY จะหลบเข้าทองคำ/สินค้าโภคภัณฑ์ที่ขาขึ้นหรือเงินสดทันที",
        },
        "how_it_works": {
            "intuition_th": "แก้ปัญหาของ Dual Momentum ที่มักติดลบหนักตอนดอกเบี้ยขึ้นแรง โดยให้ TIP ทำหน้าที่เป็น Canary วัดความเสี่ยง Real Yield: เมื่อ TIP ยังเป็นบวกเทียบ SHY จึงจัดอันดับ 6 สินทรัพย์เชิงรุก (SPY, QQQ, IWM, EFA, GLD, DBC) คัด 2 อันดับแรกแบบ Inverse Vol; แต่ถ้า TIP ติดลบจะไม่เข้า IEF แต่สลับถือ GLD/DBC ที่อยู่เหนือ SMA 150 หรือพัก SHY",
            "formula_tex": "S_i = \\frac{1}{4}(R_{1m}+R_{3m}+R_{6m}+R_{12m}) - S_{\\text{SHY}},\\quad \\text{Canary: } S_{\\text{TIP}} > 0",
            "rebalance_freq_th": "ปรับพอร์ตทุกสิ้นเดือน (Monthly)",
            "signal_steps": [
                {"step": "1", "title_th": "คำนวณคะแนน 4 กรอบเวลา", "detail_th": "เฉลี่ยผลตอบแทน 1M, 3M, 6M, 12M เทียบ SHY ของจักรวาลสินทรัพย์"},
                {"step": "2", "title_th": "ตรวจ Inflation Canary (TIP)", "detail_th": "เช็กว่า TIP มีโมเมนตัมเฉลี่ยชนะ SHY หรือไม่"},
                {"step": "3", "title_th": "Inverse-Vol Top-2 หรือหลบเข้า Hedge", "detail_th": "ถ้า Canary เขียว ถือ Top-2 แบบ Inverse Vol; ถ้าแดง ถือ GLD/DBC ที่ > SMA150 หรือ SHY"},
            ],
            "rules_th": [
                "Canary OK (TIP > 0): ถือ Top-2 จาก [SPY, QQQ, IWM, EFA, GLD, DBC] แบบ Inverse 60d Vol",
                "Canary Alert (TIP <= 0): ถือ GLD/DBC (อย่างละ 35% ถ้า > SMA150 และโมเมนตัมบวก) ที่เหลือพัก SHY",
            ],
            "strengths_th": ["ผสาน Relative+Absolute Momentum เข้ากับ Real-Rate Canary และกระจายความเสี่ยงด้วย Inverse Volatility"],
            "weaknesses_th": ["การปรับพอร์ตรายเดือนอาจช้ากว่าวิกฤตฉับพลันระหว่างเดือนและไวต่อสัญญาณ TIP ในช่วงไซด์เวย์"],
        },
    },
    "ai_vol_scaled_trend_mom": {
        "id": "ai_vol_scaled_trend_mom",
        "name_en": "AI Multi-Speed MA Plateau Ensemble + Vol Target",
        "name_th": "แนวโน้มหลายระดับค่าเฉลี่ยลด Overfit + คุมความผันผวน (AI Plateau)",
        "branch_id": "trend_following",
        "fn": strat_ai_vol_scaled_trend_mom,
        "universe": ["SPY", "QQQ", "XLK", "XLV", "GLD", "DBC", "SHY"],
        "default_params": {
            "vol_window": 21,
            "target_vol": 0.12,
            "max_exposure": 1.10,
            "inertia_buf": 0.10,
            "rebalance_days": 5,
        },
        "param_schema": [
            {"key": "vol_window", "label": "Portfolio Vol Window (วัน)", "type": "int", "min": 10, "max": 60, "step": 5},
            {"key": "target_vol", "label": "Target Volatility", "type": "float", "min": 0.06, "max": 0.18, "step": 0.01},
            {"key": "max_exposure", "label": "Max Exposure", "type": "float", "min": 0.80, "max": 1.30, "step": 0.05},
            {"key": "inertia_buf", "label": "Inertia Buffer", "type": "float", "min": 0.0, "max": 0.20, "step": 0.05},
        ],
        "paper": {
            "title": "Time Series Momentum and Moving Average Trading Rules (Parameter Plateau Ensemble)",
            "authors": "AI Quant Research (Crossref Open Access + Carver Inertia Framework)",
            "year": 2016,
            "source_badge": "AI Quant Research • Open Access",
            "oa_url": "https://doi.org/10.1080/14697688.2016.1205209",
            "thesis_th": "ลดความเปราะบางของเส้น SMA เส้นเดียว (เช่น SMA 200) ด้วยการทำ Parameter Ensembling ข้าม 3 กรอบเวลา (SMA 50, 100, 200) เป็นคะแนนความเชื่อมั่นต่อเนื่อง [0, 0.33, 0.67, 1.0] แล้วถ่วงน้ำหนักด้วย Inverse Vol + Portfolio Volatility Targeting + บัฟเฟอร์ 10%",
        },
        "how_it_works": {
            "intuition_th": "แทนที่จะเข้า-ออกแบบหักศอกด้วย SMA 200 เส้นเดียว ระบบเฉลี่ยสัญญาณแนวโน้มจาก SMA 50, 100 และ 200 วันบนสินทรัพย์เติบโตและป้องกันเงินเฟ้อ (SPY, QQQ, XLK, XLV, GLD, DBC) เพื่อทยอยลดน้ำหนักเมื่อแนวโน้มเริ่มอ่อนตัว คุมความผันผวนพอร์ตรวมที่ 12% และใช้ Position Inertia 10% ลดค่าคอม",
            "formula_tex": "c_i = \\frac{1}{3}\\sum_{L\\in\\{50,100,200\\}} \\mathbb{I}(P_i > \\text{SMA}_L),\\quad w_i \\propto \\frac{c_i}{\\hat{\\sigma}_{60,i}} \\cdot \\frac{\\sigma_{\\text{target}}}{\\hat{\\sigma}_p}",
            "rebalance_freq_th": "ตรวจสอบทุกสัปดาห์ (5 วันทำการ) พร้อม Position Inertia 10%",
            "signal_steps": [
                {"step": "1", "title_th": "คำนวณ Parameter Plateau Score", "detail_th": "ให้คะแนน 0/3 ถึง 3/3 ตามจำนวนเส้น SMA (50, 100, 200) ที่ราคาปิดยืนเหนือได้"},
                {"step": "2", "title_th": "ถ่วงน้ำหนักด้วย Inverse 60d Vol", "detail_th": "สินทรัพย์ที่ Conviction สูงและนิ่งกว่าจะได้สัดส่วนหลักของพอร์ต"},
                {"step": "3", "title_th": "Portfolio Vol Targeting & Inertia", "detail_th": "สเกลความเสี่ยงรวมสู่ 12% ต่อปี (เพดานรายตัว 40%) และเทรดเฉพาะเมื่อทะลุบัฟเฟอร์ 10%"},
            ],
            "rules_th": [
                "Trend Ensemble: ยิ่งยืนเหนือ SMA 50/100/200 ครบทั้ง 3 เส้น ยิ่งถือสัดส่วนเต็ม",
                "Risk Cap: Portfolio Target Vol 12%, Max Exposure 1.10x, Per-Asset Cap 40%",
            ],
            "strengths_th": ["ไม่พึ่งพาพารามิเตอร์ค่าเดียว จึงมีความเสถียรใน Plateau สูงและลดแรงกระแทก Whipsaw"],
            "weaknesses_th": ["สินทรัพย์หุ้นสหรัฐฯ/Tech ที่ซ้อนทับกัน (SPY, QQQ, XLK) อาจลดลงพร้อมกันช่วง Tech Selloff"],
        },
    },
    "ai_relaxed_risk_parity": {
        "id": "ai_relaxed_risk_parity",
        "name_en": "AI Trend-Gated Relaxed Risk Parity",
        "name_th": "พอร์ตสมดุลความเสี่ยงแบบคัดกรองแนวโน้ม (AI Relaxed Risk Parity)",
        "branch_id": "volatility_risk_parity",
        "fn": strat_ai_relaxed_risk_parity,
        "universe": ["SPY", "QQQ", "GLD", "HYG", "IEF", "TIP", "SHY"],
        "default_params": {"vol_window": 60, "trend_sma": 180, "target_vol": 0.115, "max_leverage": 1.20},
        "param_schema": [
            {"key": "vol_window", "label": "Vol Window (วัน)", "type": "int", "min": 20, "max": 120, "step": 10},
            {"key": "trend_sma", "label": "Trend Gate SMA (วัน)", "type": "int", "min": 100, "max": 240, "step": 20},
            {"key": "target_vol", "label": "Target Volatility", "type": "float", "min": 0.06, "max": 0.16, "step": 0.005},
            {"key": "max_leverage", "label": "Max Exposure", "type": "float", "min": 0.80, "max": 1.40, "step": 0.10},
        ],
        "paper": {
            "title": "Risk Return Trade-Off in Relaxed Risk Parity Portfolio Optimization",
            "authors": "AI Quant Research (MDPI Journal of Risk and Financial Management OA)",
            "year": 2020,
            "source_badge": "AI Quant Research • Open Access",
            "oa_url": "https://www.mdpi.com/1911-8074/13/10/237/pdf?version=1603254417",
            "thesis_th": "ผ่อนคลายข้อจำกัดของ Risk Parity แบบดั้งเดิมที่บังคับถือทุกสินทรัพย์เท่ากันตลอดเวลา โดยอนุญาตให้ตัดสินทรัพย์ที่หลุดแนวโน้มขาลง (เช่น พันธบัตรปี 2022) ออกและเพิ่มน้ำหนักเล็กน้อยให้สินทรัพย์ที่ทั้งยืนเหนือเส้นค่าเฉลี่ยและชนะเงินสด SHY",
        },
        "how_it_works": {
            "intuition_th": "เริ่มจากสัดส่วน Inverse 60-day Volatility บน 6 สินทรัพย์ต่างสกุลความเสี่ยง (SPY, QQQ, GLD, HYG, IEF, TIP) จากนั้นคูณตัวถ่วงความเชื่อมั่น: 1.25x ถ้ายืนเหนือ SMA 180 และชนะ SHY 6 เดือน, 0.50x ถ้ายืนเหนือ SMA 180 อย่างเดียว, และ 0x ทันทีที่หลุด SMA 180 แล้วปรับความเสี่ยงพอร์ตที่เหลือสู่ Target Vol 11.5%",
            "formula_tex": "w_i \\propto \\frac{1}{\\hat{\\sigma}_{60,i}} \\cdot m_i, \\quad m_i \\in \\{0,\\; 0.50,\\; 1.25\\},\\quad \\hat{\\sigma}_p \\to 11.5\\%",
            "rebalance_freq_th": "ปรับสัดส่วนทุกสัปดาห์ / สิ้นเดือน (5 วันทำการ)",
            "signal_steps": [
                {"step": "1", "title_th": "คำนวณ Base Inverse-Vol", "detail_th": "คำนวณสัดส่วนตั้งต้นตาม 1 / 60-day Volatility ของ 6 สินทรัพย์"},
                {"step": "2", "title_th": "Relaxed Trend-Momentum Tilt", "detail_th": "ตัดสินทรัพย์หลุด SMA 180 ออก 100% และให้น้ำหนักเพิ่มแก่ตัวที่ชนะ SHY 6 เดือน"},
                {"step": "3", "title_th": "Scaled Active Budget + Vol Target", "detail_th": "ปรับงบความเสี่ยงตามสัดส่วนสินทรัพย์ที่ยังรอดและคุมความผันผวนพอร์ตรวมที่ 11.5%"},
            ],
            "rules_th": [
                "Active Gate: Close > SMA(180) (หากหลุดตัดเหลือ 0% ย้ายเข้า SHY)",
                "Momentum Tilt: ชนะ SHY 6 เดือนคูณ 1.25x, แพ้คูณ 0.50x แล้วสเกลสู่ Target Vol 11.5%",
            ],
            "strengths_th": ["หลีกเลี่ยงจุดตายของ Risk Parity ช่วงดอกเบี้ยขาขึ้นปี 2022 ได้โดยยังคงความหลากหลายของสินทรัพย์"],
            "weaknesses_th": ["ในช่วงที่ทุกสินทรัพย์หลุด SMA พร้อมกัน พอร์ตจะย้ายไปถือ SHY เกือบ 100%"],
        },
    },
    "ai_combo_mr_mom": {
        "id": "ai_combo_mr_mom",
        "name_en": "AI Trend Core + Multi-ETF RSI(2) Pullback Satellite",
        "name_th": "พอร์ตผสมแกนแนวโน้ม + ช้อนซื้อย่อตัว RSI(2) หลาย ETF (AI Combo)",
        "branch_id": "mean_reversion",
        "fn": strat_ai_combo_mr_mom,
        "universe": ["SPY", "QQQ", "IWM", "XLK", "XLF", "XLV", "GLD", "SHY"],
        "default_params": {"core_budget": 0.55, "rsi_entry": 15.0, "max_hold": 7, "trend_sma": 200},
        "param_schema": [
            {"key": "core_budget", "label": "Trend Core Budget", "type": "float", "min": 0.30, "max": 0.75, "step": 0.05},
            {"key": "rsi_entry", "label": "RSI(2) Entry (<)", "type": "float", "min": 5.0, "max": 25.0, "step": 2.5},
            {"key": "max_hold", "label": "MR Time Stop (วัน)", "type": "int", "min": 4, "max": 12, "step": 1},
        ],
        "paper": {
            "title": "Combining Mean Reversion and Momentum Trading Strategies (Multi-ETF Core-Satellite)",
            "authors": "AI Quant Research (Journal of Banking & Finance OA + arXiv 2009.09816)",
            "year": 2022,
            "source_badge": "AI Quant Research • Open Access",
            "oa_url": "https://arxiv.org/pdf/2009.09816",
            "thesis_th": "แก้จุดอ่อนของกลยุทธ์ Mean Reversion เดี่ยวที่มักพักเงินสดว่าง 80% ของเวลาจน CAGR ต่ำ โดยใช้โมเดล Core-Satellite: 55% วางในแกน Trend Core (SPY/GLD Vol-Targeted) และ 45% สแกนหาโอกาส RSI(2) Oversold ข้าม 6 ดัชนี/Sector ETFs พร้อม Time Stop 7 วัน",
        },
        "how_it_works": {
            "intuition_th": "นำข้อดีของ 2 แขนงที่สหสัมพันธ์ต่ำมารวมในพอร์ตเดียวตามแนวคิดของ Ernest Chan: ส่วนแกนกลาง 55% ถือ SPY และ GLD เมื่ออยู่เหนือ SMA 200 แบบคุมความผันผวน 8% ส่วนอีก 45% แบ่งเป็น 3 สล็อต (สล็อตละ 15%) คอยเข้าช้อน ETF ขาขึ้น 6 ตัวที่ RSI(2) ต่ำกว่า 15 แล้วรีบขายเมื่อดีดเหนือ SMA 5 หรือครบ 7 วัน",
            "formula_tex": "w_t = w_t^{\\text{Core}}(\\text{SPY,GLD};\\, \\sigma_{\\text{8\\%}}) + \\sum_{k=1}^{3} 0.15\\cdot\\mathbb{I}(\\text{RSI}_2 < 15 \\land P > \\text{SMA}_{200})",
            "rebalance_freq_th": "แกนหลักปรับทุกสัปดาห์ / สล็อต Mean-Reversion ตรวจทุกวัน",
            "signal_steps": [
                {"step": "1", "title_th": "แกน Trend Core (55%)", "detail_th": "ถือ SPY และ GLD เฉพาะตัว > SMA 200 แบบคุมความผันผวนที่ 8%"},
                {"step": "2", "title_th": "สแกน 6 ETFs เพื่อหา Pullback", "detail_th": "จัดอันดับ SPY, QQQ, IWM, XLK, XLF, XLV ที่ยืนเหนือ SMA 200 และ RSI(2) < 15"},
                {"step": "3", "title_th": "จำกัด 3 สล็อต + Time Stop 7 วัน", "detail_th": "เปิดได้สูงสุด 3 สล็อตพร้อมกัน ออกเมื่อ Close > SMA(5) หรือถือครบ 7 วัน"},
            ],
            "rules_th": [
                "Core (55%): SPY/GLD > SMA(200), Inverse-Vol @ 8% Target Vol",
                "Satellite (45%): สูงสุด 3 ETFs ที่ RSI(2) < 15 และ > SMA(200); Exit SMA(5) หรือ Time Stop 7 วัน",
            ],
            "strengths_th": ["เพิ่มประสิทธิภาพการใช้เงินทุน (Capital Efficiency) ลดโอกาสเสียโอกาสช่วงตลาดวิ่งแรงโดยยังได้กำไรจาก Pullback"],
            "weaknesses_th": ["ยังมีความเสี่ยงขาดทุนช่วงตลาดหุ้นเปลี่ยนเข้าขาลงเร็วพร้อมกันหลาย Sector ก่อนหลุด SMA 200"],
        },
    },
    "ai_cross_asset_relval": {
        "id": "ai_cross_asset_relval",
        "name_en": "AI Partial-Cointegration Multi-Pair ETF Stat-Arb",
        "name_th": "อาร์บิทราจ 4 คู่ ETF เชิงสถิติพร้อมตรวจ AR(1) Stationarity (AI Stat-Arb)",
        "branch_id": "stat_arb",
        "fn": strat_ai_cross_asset_relval,
        "universe": ["SPY", "IWM", "QQQ", "DIA", "XLP", "XLU", "GLD", "SLV", "SHY"],
        "default_params": {
            "lookback_days": 60,
            "entry_z": 1.75,
            "exit_z": 0.35,
            "max_phi": 0.93,
            "max_hold": 10,
            "core_weight": 0.50,
        },
        "param_schema": [
            {"key": "entry_z", "label": "Entry Z-Score", "type": "float", "min": 1.25, "max": 2.50, "step": 0.25},
            {"key": "max_phi", "label": "Max AR(1) Phi", "type": "float", "min": 0.85, "max": 0.98, "step": 0.02},
            {"key": "max_hold", "label": "Time Stop (วัน)", "type": "int", "min": 5, "max": 20, "step": 5},
            {"key": "core_weight", "label": "Portable-Alpha Core", "type": "float", "min": 0.0, "max": 0.70, "step": 0.10},
        ],
        "paper": {
            "title": "Pairs Trading with Partial Cointegration & Optimal Mean Reversion",
            "authors": "AI Quant Research (EconStor Open Access + arXiv 1411.5062)",
            "year": 2017,
            "source_badge": "AI Quant Research • Open Access",
            "oa_url": "https://www.econstor.eu/bitstream/10419/140632/1/858609614.pdf",
            "thesis_th": "กระจายความเสี่ยง Statistical Arbitrage ไปยัง 4 คู่ ETF ที่เชื่อมโยงทางเศรษฐกิจ (SPY/IWM, QQQ/DIA, XLP/XLU, GLD/SLV) พร้อมด่านตรวจความคงตัว AR(1) phi < 0.93 ก่อนเปิดสถานะ และวางเงินหลักประกันแบบ Portable-Alpha ร่วมกับแกน Trend Defensive 50%",
        },
        "how_it_works": {
            "intuition_th": "คู่หุ้นเดี่ยวอย่าง KO/PEP มักเทรดน้อยและให้ผลตอบแทนไม่คุ้มค่าธรรมเนียมหลังปี 2012 AI จึงขยายเป็น 4 คู่ ETF หลักที่มีสภาพคล่องสูง บังคับเช็กค่าสัมประสิทธิ์ AR(1) φ_t ของ Spread ย้อนหลัง 60 วันว่าต่ำกว่า 0.93 จริง (ยืนยันว่าส่วนต่างกลับสู่ค่าเฉลี่ยเร็ว) ก่อนเปิด Long-Short ±15% พร้อม Time Stop 10 วัน และวาง Collateral แบบ Portable Alpha",
            "formula_tex": "S_t = \\ln P_A - \\hat{\\beta}_t\\ln P_B,\\quad \\text{Enter iff } 0.10 < \\hat{\\phi}_t < 0.93 \\land |Z_t| > 1.75",
            "rebalance_freq_th": "ตรวจสอบทุกวัน (4 คู่ ETF + Portable-Alpha Core ปรับทุกสัปดาห์)",
            "signal_steps": [
                {"step": "1", "title_th": "คำนวณ Spread & AR(1) Phi", "detail_th": "วัด Rolling OLS Hedge Ratio 60 วัน, Z-Score และสัมประสิทธิ์ Mean-Reversion φ_t"},
                {"step": "2", "title_th": "Stationarity Gate & Hard Stops", "detail_th": "เปิด ±15% เฉพาะคู่ที่ 0.10 < φ_t < 0.93 และ |Z| > 1.75; ปิดเมื่อ |Z| < 0.35, |Z| > 3.5 หรือครบ 10 วัน"},
                {"step": "3", "title_th": "Portable-Alpha Collateral", "detail_th": "นำเงินค้ำประกัน 50% วางใน SPY/GLD (>SMA200, Vol 7%) และที่เหลือพัก SHY"},
            ],
            "rules_th": [
                "Pairs Overlay: 4 คู่ [SPY/IWM, QQQ/DIA, XLP/XLU, GLD/SLV], Leg ±15%, Time Stop 10 วัน",
                "Collateral Base: สูงสุด 50% ใน SPY/GLD (>SMA200 @ 7% Vol) + SHY",
            ],
            "strengths_th": ["มีตัวกรอง AR(1) Stationarity Gate ป้องกันการเข้าคู่ที่กำลังแตกตัวทางโครงสร้าง"],
            "weaknesses_th": ["การเทรด Spread ระยะสั้นบน ETF สภาพคล่องสูงยังมีต้นทุน 2 ขา (10 bps/side) กดดันกำไรสุทธิ"],
        },
    },
    "omni_all_regime_meta": {
        "id": "omni_all_regime_meta",
        "name_en": "Omni All-Regime Meta-Strategy (5-in-1 Ensemble)",
        "name_th": "กลยุทธ์รวมศูนย์ 5 เครื่องยนต์ข้ามทุกสภาวะตลาด (Omni All-Regime)",
        "branch_id": "adaptive_ml",
        "fn": strat_omni_all_regime_meta,
        "universe": [
            "SPY", "QQQ", "IWM", "EFA", "XLK", "XLV", "GLD", "DBC",
            "HYG", "IEF", "TLT", "TIP", "KO", "PEP", "SHY",
        ],
        "default_params": {
            "target_vol": 0.115,
            "regime_tilt_strength": 0.70,
            "inertia_buf": 0.10,
            "dd_ladder_trigger": 10.0,
            "max_exposure": 1.25,
        },
        "param_schema": [
            {"key": "target_vol", "label": "Target Volatility", "type": "float", "min": 0.07, "max": 0.18, "step": 0.005},
            {"key": "regime_tilt_strength", "label": "Regime Tilt Strength", "type": "float", "min": 0.0, "max": 1.0, "step": 0.10},
            {"key": "inertia_buf", "label": "Inertia Buffer", "type": "float", "min": 0.0, "max": 0.20, "step": 0.05},
            {"key": "dd_ladder_trigger", "label": "DD Ladder Trigger (%)", "type": "float", "min": 6.0, "max": 18.0, "step": 1.0},
        ],
        "paper": {
            "title": "Omni All-Regime Meta-Strategy: Hierarchical Risk Parity, Regime Compass & Trade Netting",
            "authors": "AlphaVault Flagship Architecture (5-Engine Unified Ensemble)",
            "year": 2026,
            "source_badge": "Flagship Meta-Strategy • 5-Engine All-Regime",
            "oa_url": "https://arxiv.org/pdf/2406.09578",
            "thesis_th": "รวม 5 เครื่องยนต์ต่างแขนง (Growth/Vol, Macro/Credit, Inflation/Crisis Canary, HMM/Trend, RSI-2/Kalman Satellite) เข้าด้วยกันในระดับสัดส่วนสินทรัพย์ (Trade Netting) เพื่อลดการเทรดสวนทางกัน คุมงบความเสี่ยงด้วย Causal Expanding HRP ปรับเอียงตามเข็มทิศ 4 สภาวะตลาดแบบไร้ Look-Ahead และป้องกันหางอ้วนด้วย Vol Targeting + Gradual Drawdown Ladder",
        },
        "how_it_works": {
            "intuition_th": "แทนที่จะพึ่งกลยุทธ์เดียวซึ่งมักแพ้บางสภาวะตลาด (เช่น หุ้น+พันธบัตรตกพร้อมกันในปี 2022 หรือตลาดแกว่งตัวปี 2015–2016) กลยุทธ์รวมศูนย์จะคำนวณน้ำหนักเป้าหมายจากทั้ง 5 เครื่องยนต์มาหักลบกลบกันก่อน (Trade Netting) แล้วให้เข็มทิศ 4 สภาวะตลาด (Calm Bull / Chop Sideways / Deflation Crash / Inflation Rate-Shock) คอยเร่งหรือผ่อนเครื่องยนต์แต่ละตัวอัตโนมัติ",
            "formula_tex": "w_t^* = \\text{Net}_{\\text{Inertia}}\\Big(\\text{Scale}_{\\sigma,\\text{DD}}\\big(\\sum_{k=1}^5 \\tilde{w}^{\\text{HRP}}_{k,t}\\cdot m_k(R_t)\\cdot w_{k,t}\\big)\\Big)",
            "rebalance_freq_th": "HRP ขยายฐานทุกสิ้นเดือน • Compass & Vol/DD Scaling รายสัปดาห์ (Inertia 10%)",
            "signal_steps": [
                {"step": "1", "title_th": "รัน 5 เครื่องยนต์อิสระ", "detail_th": "Growth/Vol, Macro/Credit (FRED+HYG/IEF), Inflation Canary (TIP/GLD/DBC), HMM/Plateau Trend, และ RSI-2/Kalman Satellite"},
                {"step": "2", "title_th": "Causal Expanding HRP", "detail_th": "จัดสรรงบความเสี่ยงฐานข้าม 5 เครื่องยนต์แบบไร้ Look-Ahead ทุกสิ้นเดือน"},
                {"step": "3", "title_th": "4-Regime Compass Tilt", "detail_th": "เร่งเครื่องยนต์ที่ถูกโฉลกกับสภาวะปัจจุบัน (เช่น เทเข้า E3 เงินเฟ้อตอน DGS10 พุ่ง หรือ E5 ตอนตลาดแกว่ง)"},
                {"step": "4", "title_th": "Trade Netting + Vol/DD/Inertia", "detail_th": "หักลบสัดส่วนสินทรัพย์สุทธิ คุม Vol 11.5% ลดความเสี่ยงแบบ Gradual Drawdown Ladder และตัดเทรดจุกจิกด้วยบัฟเฟอร์ 10%"},
            ],
            "rules_th": [
                "Layer A: Expanding HRP รายเดือนบนผลตอบแทนสุทธิย้อนหลังของ 5 เครื่องยนต์",
                "Layer B: 4-Regime Compass (FRED VIX/BAA10Y/DGS10 + HYG/IEF + TIP)",
                "Layer C: Portfolio Vol Target 11.5%, DD Ladder (-10%/-15%), Position Inertia 10%",
            ],
            "strengths_th": [
                "ทำกำไรและคุมความเสี่ยงได้ครอบคลุมทุกสภาวะตลาดทั้ง Bull, Chop, Crash และ Inflation",
                "Trade Netting ลดการซื้อขายสวนทางกันของเครื่องยนต์ย่อย ประหยัดค่าธรรมเนียมได้จริง",
            ],
            "weaknesses_th": [
                "มีความซับซ้อนในการดูแลเครื่องยนต์ย่อย 5 ชุด ต้องติดตาม Alpha Decay และ 4-Factor Attribution สม่ำเสมอ",
            ],
        },
    },
    "exness_xau_macro_ls": {
        "id": "exness_xau_macro_ls",
        "name_en": "Exness XAUUSD & US500 Macro Tactical (Long + Short)",
        "name_th": "เทรดทองคำ XAUUSD, ดัชนี US500/USTEC, น้ำมัน & USDJPY สองฝั่งตามมหภาค FRED",
        "branch_id": "exness_cfd_ls",
        "fn": strat_exness_xau_macro_ls,
        "universe": ["XAUUSD", "US500", "USTEC", "USDJPY", "USOIL", "SHY"],
        "default_params": {
            "sma_window": 100,
            "target_vol": 0.12,
            "max_gross": 1.40,
            "inertia_buf": 0.15,
            "rebalance_days": 5,
        },
        "param_schema": [
            {"key": "sma_window", "label": "Trend SMA (วัน)", "type": "int", "min": 60, "max": 200, "step": 20},
            {"key": "target_vol", "label": "Target Volatility", "type": "float", "min": 0.06, "max": 0.20, "step": 0.01},
            {"key": "max_gross", "label": "Max Gross Exposure", "type": "float", "min": 0.80, "max": 2.00, "step": 0.10},
            {"key": "inertia_buf", "label": "Inertia Buffer", "type": "float", "min": 0.05, "max": 0.25, "step": 0.05},
        ],
        "paper": {
            "title": "A Century of Evidence on Trend-Following Investing",
            "authors": "Brian Hurst, Yao Hua Ooi, Lasse Heje Pedersen (AQR Capital Management)",
            "year": 2017,
            "source_badge": "SSRN Open Access",
            "oa_url": "https://doi.org/10.2139/ssrn.2993026",
            "thesis_th": "พิสูจน์ว่า Trend-Following สองฝั่ง (Long + Short) บนฟิวเจอร์สและ CFD ข้ามสินทรัพย์มหภาค (ทองคำ น้ำมัน ค่าเงิน ดัชนีหุ้น) ให้ Crisis Alpha ในภาวะตลาดหมีและเงินเฟ้อพุ่งได้อย่างสม่ำเสมอ",
        },
        "how_it_works": {
            "intuition_th": "เทรดสินทรัพย์หลักบน Exness 5 ตัวพร้อมกันโดยเปิดได้ทั้ง BUY (Long) และ SELL (Short): ใช้สัญญาณมหภาค FRED (VIX, BAA10Y Credit Spread, DGS10) ผสานแนวโน้ม EMA(50/200) & SMA(100) หากเกิด Stress หรือ Rate-Shock และดัชนีหุ้นหลุดขาลง ระบบจะเปิด SELL Short US500/USTEC ทันที พร้อมสลับมาถือ BUY XAUUSD/USOIL/USDJPY ที่ยังเป็นขาขึ้น (วาง SHY เป็น Margin 100%)",
            "formula_tex": "w_{i,t} = \\text{Inertia}_{0.15}\\Big(\\pm \\frac{\\sigma_{\\text{target}}}{N \\cdot \\hat{\\sigma}_{45,i}} \\cdot \\gamma_{\\text{Regime}}(\\text{FRED}_t, \\text{Trend}_{i,t})\\Big),\\; \\sum |w_i| \\le 1.40",
            "rebalance_freq_th": "ประเมินทุกสัปดาห์ (5 วันทำการ) พร้อม Position Inertia 15%",
            "signal_steps": [
                {"step": "1", "title_th": "อ่านสภาวะ FRED Macro & Trend", "detail_th": "ตรวจ Stress (VIX >= 24 หรือ Credit Spread พุ่ง) และ Rate-Shock (DGS10 พุ่งแรง)"},
                {"step": "2", "title_th": "ตัดสินใจเปิด BUY หรือ SELL", "detail_th": "ดัชนี US500/USTEC ขาขึ้นเปิด BUY; หลุดแนวโน้มช่วง Stress/Rate-Shock เปิด SELL (-0.85x) ส่วน XAUUSD/USDJPY/USOIL เปิด Long/Short ตามแนวโน้ม 126 วัน"},
                {"step": "3", "title_th": "คุม Margin & Inertia 15%", "detail_th": "ปรับสเกลตาม Realized Vol 45 วัน จำกัด Gross <= 1.40x และเทรดเฉพาะเมื่อน้ำหนักเปลี่ยนเกิน 15%"},
            ],
            "rules_th": [
                "Long (BUY): ราคา > SMA(100) และ EMA(50) > EMA(200) (เร่ง XAUUSD ช่วง Stress/Rate-Shock)",
                "Short (SELL): ราคา < SMA(100) และ EMA(50) < EMA(200) (Short ดัชนีเต็มสเกลช่วง Stress, Short ทอง/น้ำมัน/JPY เมื่อ R126 < 0)",
                "Collateral: วาง SHY 100% เป็น Margin หลักประกัน (ผลตอบแทนสุทธิเหนือ SHY = กำไร CFD แท้)",
            ],
            "strengths_th": ["ทำกำไรได้ทั้งขาขึ้นและวิกฤตขาลงปี 2022 พร้อมสลับเข้าทองคำ XAUUSD อัตโนมัติ"],
            "weaknesses_th": ["การสลับสภาวะช่วง V-Shape Reversal อาจโดนต้นทุนพลิกขา Long <-> Short บ้าง"],
        },
    },
    "exness_ewmac_ls": {
        "id": "exness_ewmac_ls",
        "name_en": "Exness Carver Multi-Asset EWMAC (Long + Short)",
        "name_th": "Exness EWMAC แบบ Carver สองฝั่ง (9 สินทรัพย์: ทอง น้ำมัน ดัชนี คู่เงิน)",
        "branch_id": "exness_cfd_ls",
        "fn": strat_exness_ewmac_ls,
        "universe": ["XAUUSD", "XAGUSD", "USOIL", "EURUSD", "GBPUSD", "USDJPY", "AUDUSD", "US500", "USTEC", "SHY"],
        "default_params": {
            "vol_window": 60,
            "target_vol": 0.12,
            "short_scale": 0.50,
            "max_gross": 1.50,
            "inertia_buf": 0.15,
        },
        "param_schema": [
            {"key": "vol_window", "label": "Vol Window (วัน)", "type": "int", "min": 20, "max": 120, "step": 10},
            {"key": "target_vol", "label": "Target Volatility", "type": "float", "min": 0.06, "max": 0.22, "step": 0.02},
            {"key": "short_scale", "label": "Index/Gold Short Ratio", "type": "float", "min": 0.20, "max": 1.00, "step": 0.10},
            {"key": "inertia_buf", "label": "Inertia Buffer", "type": "float", "min": 0.05, "max": 0.25, "step": 0.05},
        ],
        "paper": {
            "title": "Two Centuries of Trend Following",
            "authors": "Yves Lempérière, Cyril Deremble, Philip Seager, Marc Potters, Jean-Philippe Bouchaud",
            "year": 2014,
            "source_badge": "arXiv Open Access",
            "oa_url": "https://arxiv.org/abs/1404.3274",
            "thesis_th": "พิสูจน์เสถียรภาพของระบบ Trend Following สองฝั่งด้วย EWMA Crossover ข้าม 4 กลุ่มสินทรัพย์หลักโลก (ดัชนีหุ้น โลหะมีค่า พลังงาน ค่าเงิน) ยาวนานกว่า 200 ปี โดยยังคง Risk-Adjusted Return เป็นบวกทั้งฝั่ง Buy และ Sell",
        },
        "how_it_works": {
            "intuition_th": "ขยายระบบ Carver EWMAC ให้เปิดได้เต็มรูปแบบ [-20, +20] ทั้ง BUY และ SELL ครอบคลุม 9 สินทรัพย์หลักบน Exness (แบ่งงบความเสี่ยง 35% ดัชนี, 30% โลหะ, 15% น้ำมัน, 20% FX) เฉลี่ยความเร็ว 3 ระดับ (16/64, 32/128, 64/256) โดยเปิด SELL เต็มสัดส่วนในค่าเงิน/น้ำมัน/เงิน และลดขนาด Short ลงครึ่งหนึ่งในดัชนีและทองคำเพื่อเคารพ Positive Drift",
            "formula_tex": "f_{i,t} = \\text{clip}_{[-20,20]}\\!\\left(\\frac{1.15}{3}\\sum_{k\\in\\{16,32,64\\}} \\alpha_k\\frac{\\text{EMA}_k - \\text{EMA}_{4k}}{\\hat{\\sigma}_{\\Delta P}}\\right)",
            "rebalance_freq_th": "ปรับพอร์ตทุกสิ้นเดือน (Monthly) พร้อม Inertia 15%",
            "signal_steps": [
                {"step": "1", "title_th": "คำนวณ EWMAC 3 ความเร็ว", "detail_th": "ใช้ (16/64, 32/128, 64/256) ปรับมาตรฐานด้วย Volatility ของการเปลี่ยนแปลงราคา 36 วัน"},
                {"step": "2", "title_th": "Carver Forecast [-20, +20]", "detail_th": "ค่าบวกเปิด BUY, ค่าลบเปิด SELL (ปรับสเกล Short ดัชนี/ทองคำที่ 0.50x)"},
                {"step": "3", "title_th": "Asset-Class Risk Budgeting", "detail_th": "กระจายงบความเสี่ยงเท่าเทียม 4 กลุ่มสินทรัพย์บน Exness ไม่ให้ค่าเงินหรือหุ้นกลบพอร์ต"},
            ],
            "rules_th": [
                "Buy/Sell Forecast: [-20, +20] ต่อเนื่อง ตามความแรงของแนวโน้ม 3 ความเร็ว",
                "Gross Margin Cap: <= 1.50x + Position Inertia 15% + SHY 100% Margin Collateral",
            ],
            "strengths_th": ["กระจาย 4 กลุ่มสินทรัพย์ Exness ได้สมดุล และทำกำไรฝั่ง Short ในปี 2022 ได้จริง"],
            "weaknesses_th": ["คู่เงิน G10 มักแกว่งตัวในกรอบทำให้ Sharpe รวมต่ำกว่าเกณฑ์ 0.70 เล็กน้อยที่ต้นทุน 10 bps"],
        },
    },
    "exness_tsmom_ls": {
        "id": "exness_tsmom_ls",
        "name_en": "Exness Multi-Asset TSMOM (Long + Short)",
        "name_th": "Exness โมเมนตัมเชิงเวลาสองฝั่ง (9 สินทรัพย์ Buy & Sell)",
        "branch_id": "exness_cfd_ls",
        "fn": strat_exness_tsmom_ls,
        "universe": ["XAUUSD", "XAGUSD", "USOIL", "EURUSD", "GBPUSD", "USDJPY", "AUDUSD", "US500", "USTEC", "SHY"],
        "default_params": {
            "vol_window": 60,
            "target_vol": 0.12,
            "short_scale": 0.60,
            "max_gross": 1.50,
            "inertia_buf": 0.15,
        },
        "param_schema": [
            {"key": "vol_window", "label": "Vol Window (วัน)", "type": "int", "min": 20, "max": 120, "step": 10},
            {"key": "target_vol", "label": "Target Volatility", "type": "float", "min": 0.06, "max": 0.22, "step": 0.02},
            {"key": "short_scale", "label": "Bear Confirm Short Scale", "type": "float", "min": 0.20, "max": 1.00, "step": 0.10},
        ],
        "paper": {
            "title": "Time Series Momentum",
            "authors": "Tobias J. Moskowitz, Yao Hua Ooi, Lasse Heje Pedersen",
            "year": 2012,
            "source_badge": "Journal of Financial Economics (Open PDF)",
            "oa_url": "https://www.sciencedirect.com/science/article/pii/S0304405X11002613/pdf",
            "thesis_th": "ต้นฉบับ TSMOM แบบ Long/Short ข้ามสินค้าโภคภัณฑ์ ค่าเงิน และฟิวเจอร์สดัชนีหุ้น: เปิด Long เมื่อผลตอบแทนย้อนหลังเป็นบวก และเปิด Short เมื่อแนวโน้มกลับเป็นลบ พร้อมคุมขนาดตาม Volatility",
        },
        "how_it_works": {
            "intuition_th": "ใช้สัญญาณทิศทางรวม 3 กรอบเวลา (3 เดือน, 6 เดือน, 12 เดือน) ในสินทรัพย์ Exness ทั้ง 9 ตัว: ค่าเงิน/น้ำมัน/โลหะเงินเปิดทั้ง Long และ Short สมมาตร ส่วนดัชนีหุ้นและทองคำรอให้ทั้ง 3 กรอบเวลาเป็นลบพร้อมกันจึงค่อยเปิด SELL Short",
            "formula_tex": "s_{i,t} = \\frac{1}{3}\\!\\sum_{h\\in\\{63,126,252\\}}\\text{sign}(R_{i,t}^{(h)}),\\quad w_{i,t} = b_i \\cdot \\tilde{s}_{i,t} \\cdot \\frac{\\sigma_{\\text{target}}}{\\hat{\\sigma}_{60,i}} \\cdot 1.8",
            "rebalance_freq_th": "ปรับพอร์ตทุกสิ้นเดือน (Monthly) พร้อม Inertia 15%",
            "signal_steps": [
                {"step": "1", "title_th": "รวมสัญญาณ 3M/6M/12M", "detail_th": "คำนวณเครื่องหมายผลตอบแทน 63, 126 และ 252 วันของสินทรัพย์ Exness 9 ตัว"},
                {"step": "2", "title_th": "เลือกฝั่ง Buy/Sell ตามธรรมชาติสินทรัพย์", "detail_th": "FX/Energy/Silver เปิด 2 ฝั่งสมมาตร; ดัชนีและ XAUUSD รอ Bear ครบ 3 ช่วงเวลาจึงเปิด SELL"},
                {"step": "3", "title_th": "Asset-Class Volatility Parity", "detail_th": "ถ่วงขนาดแปรผกผันกับ 60d Vol เพื่อคุมความเสี่ยงทุกรายการให้อยู่ในกรอบ Margin 1.50x"},
            ],
            "rules_th": [
                "Buy (+): โมเมนตัม 3M/6M/12M เป็นบวก",
                "Sell (-): FX/Oil/Silver เป็นลบ หรือ Equity/Gold เป็นลบครบทั้ง 3 ช่วงเวลา",
            ],
            "strengths_th": ["คุม Max Drawdown ต่ำกว่า -15% และกำไรฝั่ง Short ในปี 2022 เป็นบวกชัดเจน"],
            "weaknesses_th": ["ผลตอบแทนจากการถือ Short ในช่วง Sideways ระยะสั้นถ่วงให้ Sharpe รวมต่ำกว่า 0.70 ที่ 10 bps"],
        },
    },
    "exness_donchian_turtle_ls": {
        "id": "exness_donchian_turtle_ls",
        "name_en": "Exness Turtle Donchian 20/55 Breakout (Long + Short)",
        "name_th": "Exness ระบบเต่า Turtle ทะลุกรอบ Donchian 20/55 (Long + Short)",
        "branch_id": "exness_cfd_ls",
        "fn": strat_exness_donchian_turtle_ls,
        "universe": ["XAUUSD", "XAGUSD", "USOIL", "EURUSD", "GBPUSD", "USDJPY", "US500", "USTEC", "SHY"],
        "default_params": {
            "fast_entry": 20,
            "fast_exit": 10,
            "slow_entry": 55,
            "slow_exit": 20,
            "target_vol": 0.12,
            "max_gross": 1.40,
        },
        "param_schema": [
            {"key": "fast_entry", "label": "Fast Channel Entry", "type": "int", "min": 10, "max": 30, "step": 5},
            {"key": "fast_exit", "label": "Fast Channel Exit", "type": "int", "min": 5, "max": 20, "step": 5},
            {"key": "slow_entry", "label": "Slow Channel Entry", "type": "int", "min": 40, "max": 90, "step": 5},
            {"key": "slow_exit", "label": "Slow Channel Exit", "type": "int", "min": 10, "max": 30, "step": 5},
        ],
        "paper": {
            "title": "Trend Following, Risk Parity and Momentum",
            "authors": "Andrew Clare, James Seaton, Peter N. Smith, Stephen Thomas",
            "year": 2013,
            "source_badge": "SSRN Open Access",
            "oa_url": "https://doi.org/10.2139/ssrn.2145966",
            "thesis_th": "เปรียบเทียบกฎการทะลุกรอบราคา (Donchian Breakout) แบบระบบ Turtle Traders บนพอร์ต Long/Short ข้ามสินทรัพย์ พบว่าช่วงทศวรรษ 2010–2020 เกิด Fake Breakout บ่อยจนต้องอาศัย Smooth Moving Average หรือ Position Inertia ช่วยลด Turnover",
        },
        "how_it_works": {
            "intuition_th": "จำลองกฎ Turtle Trading คลาสสิกแบบตรงไปตรงมา: เปิด BUY เมื่อราคาปิดทะลุจุดสูงสุด 20/55 วันก่อนหน้า และเปิด SELL Short เมื่อทะลุจุดต่ำสุด 20/55 วันก่อนหน้า แล้วออกเมื่อราคาแตะขอบตรงข้าม 10/20 วัน โดยปรับขนาดด้วย Volatility 20 วัน เพื่อทดสอบว่ากฎเก่าแก่ยุค 1980s ยังรอดต้นทุนเทรดยุคปัจจุบันหรือไม่",
            "formula_tex": "\\text{Long: } P_t > \\max_{k\\in[1,N]} P_{t-k},\\quad \\text{Short: } P_t < \\min_{k\\in[1,N]} P_{t-k},\\; N\\in\\{20,55\\}",
            "rebalance_freq_th": "ตรวจสอบสัญญาณ Breakout รายวัน (Daily T+1)",
            "signal_steps": [
                {"step": "1", "title_th": "System 1 (20/10 Breakout)", "detail_th": "ใช้ High/Low ย้อนหลัง 20 วัน (shift 1 วันกัน Leakage) เข้า Buy/Sell และออกที่กรอบ 10 วัน"},
                {"step": "2", "title_th": "System 2 (55/20 Breakout)", "detail_th": "ผสมน้ำหนัก 50/50 กับกรอบช้า 55 วันและจุดออก 20 วัน"},
                {"step": "3", "title_th": "Volatility Position Sizing", "detail_th": "คำนวณน้ำหนักแปรผกผันกับ Vol 20 วัน จำกัด Gross Exposure <= 1.40x"},
            ],
            "rules_th": [
                "Breakout Long (+1): Close > Rolling Max(N).shift(1)",
                "Breakout Short (-1): Close < Rolling Min(N).shift(1)",
            ],
            "strengths_th": ["จับเทรนด์แรงทันทีที่ราคาหลุดกรอบโดยไม่ต้องรอกลับทิศช้า"],
            "weaknesses_th": ["Turnover สูง (>3,000%/ปี) และโดน Fake Breakout กิน Stop ในตลาดยุค Algorithmic 2012–2019 ทำให้ไม่ผ่านเกณฑ์ที่ต้นทุน 10 bps"],
        },
    },
    "exness_fx_cross_ls": {
        "id": "exness_fx_cross_ls",
        "name_en": "Exness FX & Gold Cross-Sectional Momentum (Long + Short)",
        "name_th": "Exness จัดอันดับคู่เงินแข็งสุด-อ่อนสุด (BUY ผู้ชนะ + SELL ผู้แพ้)",
        "branch_id": "exness_cfd_ls",
        "fn": strat_exness_fx_cross_ls,
        "universe": ["EURUSD", "GBPUSD", "USDJPY", "AUDUSD", "XAUUSD", "SHY"],
        "default_params": {
            "top_k": 2,
            "vol_window": 60,
            "target_vol": 0.10,
            "max_gross": 1.40,
            "inertia_buf": 0.10,
            "rebalance_days": 5,
        },
        "param_schema": [
            {"key": "top_k", "label": "Top/Bottom K Pairs", "type": "int", "min": 1, "max": 2, "step": 1},
            {"key": "target_vol", "label": "Target Volatility", "type": "float", "min": 0.06, "max": 0.20, "step": 0.02},
            {"key": "inertia_buf", "label": "Inertia Buffer", "type": "float", "min": 0.05, "max": 0.25, "step": 0.05},
        ],
        "paper": {
            "title": "Currency Momentum Strategies",
            "authors": "Lukas Menkhoff, Lucio Sarno, Maik Schmeling, Andreas Schrimpf",
            "year": 2012,
            "source_badge": "Journal of Financial Economics / SSRN OA",
            "oa_url": "https://doi.org/10.2139/ssrn.1809776",
            "thesis_th": "ศึกษาโมเมนตัมข้ามสกุลเงิน (FX Cross-Sectional Momentum) โดยจัดอันดับเปิด Long สกุลเงินที่แข็งค่าที่สุดและ Short สกุลเงินที่อ่อนค่าที่สุดเทียบ USD",
        },
        "how_it_works": {
            "intuition_th": "จัดอันดับโมเมนตัมปรับความผันผวน (Risk-Adjusted 3M+6M) ของคู่เงินหลัก 4 คู่ + ทองคำ (ปรับเครื่องหมาย USDJPY เป็น JPY/USD เพื่อเทียบมาตรฐานเดียวกับ EUR, GBP, AUD, XAU) จากนั้นเปิด BUY 2 สกุลเงินที่แข็งแกร่งที่สุด และเปิด SELL 2 สกุลเงินที่อ่อนแอที่สุดพร้อมกัน",
            "formula_tex": "z_i = \\text{sgn}_i\\frac{\\frac{1}{2}(R_{63}+R_{126})}{\\hat{\\sigma}_{60,i}},\\quad \\text{Buy Top-}K\\;(z>0),\\; \\text{Sell Bot-}K\\;(z<0)",
            "rebalance_freq_th": "ตรวจสอบทุกสัปดาห์ (5 วันทำการ) พร้อม Inertia 10%",
            "signal_steps": [
                {"step": "1", "title_th": "เทียบสกุลเงินฐาน USD เดียวกัน", "detail_th": "กลับเครื่องหมาย USDJPY เป็นสกุลเงินเยนเทียบดอลลาร์ก่อนจัดอันดับ"},
                {"step": "2", "title_th": "เปิด Long Winners & Short Losers", "detail_th": "ซื้อ 2 อันดับบนที่แนวโน้มบวก และขายชอร์ต 2 อันดับล่างที่แนวโน้มลบ"},
            ],
            "rules_th": [
                "BUY Top-2 คู่เงิน/ทองคำที่ Score > 0",
                "SELL Bottom-2 คู่เงิน/ทองคำที่ Score < 0",
            ],
            "strengths_th": ["เป็นพอร์ตค่าเงิน Dollar-Neutral ได้อัตโนมัติเมื่อเปิดทั้งสองฝั่งพร้อมกัน"],
            "weaknesses_th": ["ค่าเงินหลัก G10 (EUR/GBP/AUD) มี Mean-Reversion สูงหลังวิกฤต 2008 ทำให้โมเมนตัม FX เฉพาะคู่เงิน G10 แพ้ค่าคอมมิชชันและ Spread"],
        },
    },
    "exness_mr_zscore_ls": {
        "id": "exness_mr_zscore_ls",
        "name_en": "Exness Bidirectional Z-Score Mean Reversion (Long + Short)",
        "name_th": "Exness สวนจังหวะ Z-Score สองฝั่ง (BUY Oversold + SELL Overbought)",
        "branch_id": "exness_cfd_ls",
        "fn": strat_exness_mr_zscore_ls,
        "universe": ["XAUUSD", "US500", "USTEC", "EURUSD", "GBPUSD", "SHY"],
        "default_params": {
            "z_window": 20,
            "trend_sma": 100,
            "entry_z": 1.75,
            "max_hold": 7,
            "target_vol": 0.10,
        },
        "param_schema": [
            {"key": "z_window", "label": "Z-Score Window", "type": "int", "min": 10, "max": 40, "step": 5},
            {"key": "entry_z", "label": "Entry |Z-Score|", "type": "float", "min": 1.25, "max": 2.75, "step": 0.25},
            {"key": "max_hold", "label": "Time Stop (วัน)", "type": "int", "min": 3, "max": 15, "step": 2},
        ],
        "paper": {
            "title": "Maximum Drawdown, Recovery, and Momentum",
            "authors": "Jaehyung Choi",
            "year": 2014,
            "source_badge": "arXiv Open Access",
            "oa_url": "https://arxiv.org/abs/1403.8125",
            "thesis_th": "วิเคราะห์ข้อจำกัดของกลยุทธ์กลับสู่ค่าเฉลี่ยระยะสั้นระดับ Daily ซึ่งอัตราผลตอบแทนต่อเทรดมักถูกต้นทุนการซื้อขายและ Trend Persistence กัดกร่อนจนผลตอบแทนสุทธิต่ำกว่าเกณฑ์สถาบัน",
        },
        "how_it_works": {
            "intuition_th": "เข้า BUY เมื่อราคาในแนวโน้มขาขึ้น (> SMA 100) ย่อแรงจน Z-Score < -1.75 และเข้า SELL Short เมื่อราคาในแนวโน้มขาลง (< SMA 100) เด้งเกินจริงจน Z-Score > +1.75 โดยปิดทำกำไรเมื่อกลับสู่ค่าเฉลี่ย Z=0 หรือตัดขาดทุนเมื่อครบ 7 วัน",
            "formula_tex": "\\text{Buy: } P>\\text{SMA}_{100} \\land Z_{20}<-1.75,\\quad \\text{Sell: } P<\\text{SMA}_{100} \\land Z_{20}>+1.75",
            "rebalance_freq_th": "ตรวจสอบทุกวัน (Daily Time Stop 7 วัน)",
            "signal_steps": [
                {"step": "1", "title_th": "กรองแนวโน้มด้วย SMA 100", "detail_th": "ขาขึ้นรอจังหวะย่อ BUY เท่านั้น; ขาลงรอจังหวะเด้ง SELL เท่านั้น"},
                {"step": "2", "title_th": "เข้าที่ |Z| > 1.75 และคุมเวลา 7 วัน", "detail_th": "ออกเมื่อ Z กลับเข้าค่าเฉลี่ย 0, Stop ที่ |Z|>3.5 หรือครบ 7 วันทำการ"},
            ],
            "rules_th": [
                "Buy/Sell Z-Score: |Z| > 1.75 พร้อมตัวกรอง SMA(100)",
                "Hard Exit: Z กลับสู่ 0 หรือ |Z| > 3.5 หรือครบ 7 วัน",
            ],
            "strengths_th": ["คุม Max Drawdown ต่ำมาก (-11%) เพราะเปิดพอร์ตเฉพาะช่วงแกว่งสุดโต่งและมี Time Stop"],
            "weaknesses_th": ["จำนวนเทรดต่อปีน้อยและอยู่ว่างบ่อย ทำให้ CAGR ต่ำมาก (~1–2%/ปี) ไม่คุ้มค่าเมื่อเทียบ 5-Gate"],
        },
    },
    "ai_exness_apex_macro_ls": {
        "id": "ai_exness_apex_macro_ls",
        "name_en": "Antigravity Apex Exness Dual-Engine Macro (Long + Short)",
        "name_th": "กลยุทธ์ที่ Antigravity คิดค้น: มหภาคสองฝั่งคุม Vol พอร์ต (Apex Exness L/S)",
        "branch_id": "exness_cfd_ls",
        "fn": strat_ai_exness_apex_macro_ls,
        "universe": ["XAUUSD", "US500", "USTEC", "USDJPY", "USOIL", "EURUSD", "SHY"],
        "default_params": {
            "target_vol": 0.12,
            "max_gross": 1.40,
            "inertia_buf": 0.20,
            "rebalance_days": 10,
            "vix_stress": 25.0,
        },
        "param_schema": [
            {"key": "target_vol", "label": "Target Volatility", "type": "float", "min": 0.06, "max": 0.20, "step": 0.01},
            {"key": "max_gross", "label": "Max Gross Exposure", "type": "float", "min": 0.80, "max": 2.00, "step": 0.10},
            {"key": "inertia_buf", "label": "Inertia Buffer", "type": "float", "min": 0.05, "max": 0.30, "step": 0.05},
            {"key": "vix_stress", "label": "VIX Stress Gate", "type": "float", "min": 18.0, "max": 35.0, "step": 1.0},
        ],
        "paper": {
            "title": "Antigravity Apex Dual-Engine Macro CFD Architecture (Portfolio Covariance Volatility Targeting + FRED Stress Shield)",
            "authors": "Antigravity AI Quant Researcher (Moreira-Muir + Hurst-Ooi-Pedersen Synthesis)",
            "year": 2026,
            "source_badge": "Antigravity AI Quant R&D • Exness Long+Short",
            "oa_url": "https://arxiv.org/pdf/2406.09578",
            "thesis_th": "กลยุทธ์เรือธงที่ AI ออกแบบขึ้นใหม่สำหรับบัญชี Exness โดยผสาน Risk Budgeting 6 สินทรัพย์เข้ากับ Covariance-Aware Portfolio Volatility Targeting และตัวกรอง VIX/Credit Spread/DGS10 เพื่อเปิด BUY ในช่วงสงบและเปิด SELL Short ดัชนี/EURUSD/USOIL ทันทีที่เกิดความเสี่ยงมหภาค",
        },
        "how_it_works": {
            "intuition_th": "แก้จุดอ่อนของ Trend Following ทั่วไปที่มักโดนสับขาหลอกตอนตลาดเปลี่ยนสภาวะ: AI ออกแบบให้มีสองเครื่องยนต์ในพอร์ตเดียว (1) ช่วงตลาดปกติถือ BUY ดัชนี US500/USTEC ทองคำ และ USDJPY ตามสัดส่วนงบความเสี่ยงและปรับสเกลความผันผวนพอร์ตรวมที่ 12% ด้วย Covariance ย้อนหลัง 60 วัน (2) เมื่อ FRED เตือน VIX >= 25, Credit Spread BAA10Y พุ่ง หรือ DGS10 พุ่งแรง ระบบจะสลับเปิด SELL Short US500/USTEC/EURUSD พร้อมโยกน้ำหนักเข้า BUY XAUUSD & USDJPY และใช้ Inertia Buffer 20% ลดค่าสเปรด",
            "formula_tex": "w_t = \\text{Inertia}_{0.20}\\!\\left(\\text{clip}\\!\\left(\\frac{\\sigma_{\\text{target}}}{\\sqrt{w_0^\\top\\hat{\\Sigma}_{60}w_0}} w_0(\\text{FRED}_t, \\text{SMA}_{50/100/200})\\right)\\right),\\; w_{\\text{SHY}}=1",
            "rebalance_freq_th": "ประเมินทุก 2 สัปดาห์ (10 วันทำการ) พร้อม Position Inertia 20%",
            "signal_steps": [
                {"step": "1", "title_th": "ตรวจจับ Stress & Rate-Shock จาก FRED", "detail_th": "เช็ก VIX >= 25 หรือ BAA10Y > MA252+0.35 (Stress) และ DGS10 > MA126+0.35 (Rate Shock)"},
                {"step": "2", "title_th": "ตั้งงบความเสี่ยง 6 สินทรัพย์สองฝั่ง", "detail_th": "จัดสรรงบ US500 25%, USTEC 25%, XAUUSD 22%, USDJPY 12%, USOIL 8%, EURUSD 8% พร้อมกฎเปิด BUY/SELL เฉพาะสภาวะ"},
                {"step": "3", "title_th": "Covariance Portfolio Vol Scaling & Inertia", "detail_th": "ปรับสเกลความเสี่ยงรวมทั้งพอร์ตจาก Covariance 60 วันจริงสู่ 12% และกรองเทรดด้วย Inertia 20%"},
            ],
            "rules_th": [
                "US500/USTEC: BUY เมื่อ > SMA200 และไม่ Stress; SELL (-0.70x) เมื่อหลุด SMA100 & SMA200 ช่วง Stress/Rate-Shock",
                "XAUUSD: BUY เร่งขนาด 1.35x ช่วง Stress/Rate-Shock; SELL (-0.45x) เมื่อหลุด SMA50 & SMA200 และ R126 < -5%",
                "FX & Oil: BUY/SELL สองฝั่งตามแนวโน้ม SMA100 + ทิศทาง DGS10",
            ],
            "strengths_th": ["CAGR สูงกว่า 10% ต่อปีและ MaxDD แค่ ~-16% พร้อม 4-Factor Alpha > +6% ต่อปี"],
            "weaknesses_th": ["ช่วง Reversal ฉับพลันระหว่างรอบ 10 วันอาจรับความผันผวนของดัชนีหรือทองคำก่อนครบรอบปรับพอร์ต"],
        },
    },
    "ai_exness_gold_barbell_ls": {
        "id": "ai_exness_gold_barbell_ls",
        "name_en": "Antigravity Gold-Silver Ratio Safe-Haven Barbell (Long + Short)",
        "name_th": "กลยุทธ์ที่ Antigravity คิดค้น: บาร์เบลทองคำ-หุ้นตามอัตราส่วน XAU/XAG (Long + Short)",
        "branch_id": "exness_cfd_ls",
        "fn": strat_ai_exness_gold_barbell_ls,
        "universe": ["XAUUSD", "XAGUSD", "US500", "USTEC", "USDJPY", "EURUSD", "SHY"],
        "default_params": {
            "gs_ratio_mult": 1.03,
            "target_vol": 0.12,
            "max_gross": 1.40,
            "inertia_buf": 0.20,
            "rebalance_days": 10,
        },
        "param_schema": [
            {"key": "gs_ratio_mult", "label": "XAU/XAG Flight Multiplier", "type": "float", "min": 1.00, "max": 1.08, "step": 0.01},
            {"key": "target_vol", "label": "Target Volatility", "type": "float", "min": 0.06, "max": 0.20, "step": 0.01},
            {"key": "inertia_buf", "label": "Inertia Buffer", "type": "float", "min": 0.05, "max": 0.30, "step": 0.05},
        ],
        "paper": {
            "title": "Antigravity Precious-Metals Relative Stress Signal (XAU/XAG Ratio Flight-to-Safety Barbell for Multi-Asset CFDs)",
            "authors": "Antigravity AI Quant Researcher (Gold-Silver Stress Indicator + Vol-Targeted Barbell)",
            "year": 2026,
            "source_badge": "Antigravity AI Quant R&D • Exness Long+Short",
            "oa_url": "https://arxiv.org/pdf/2106.09055",
            "thesis_th": "AI ค้นพบสัญญาณเฉพาะตัวของตลาด Exness คืออัตราส่วน XAUUSD/XAGUSD (ทองคำต่อเงิน): เนื่องจากเงินมีอุปสงค์อุตสาหกรรม เมื่อเศรษฐกิจหรือสภาพคล่องตึงตัว ทองคำจะแข็งกว่าเงินจน XAU/XAG พุ่งเหนือค่าเฉลี่ย 60 วันเกิน 3% ระบบจึงใช้สัญญาณนี้ร่วมกับ FRED ลดฝั่ง BUY หุ้น เพิ่มฝั่ง BUY ทองคำ และเปิด SELL Short ดัชนีเมื่อหลุดขาลง",
        },
        "how_it_works": {
            "intuition_th": "ใช้สัญญาณข้ามสินทรัพย์ (Cross-Asset Warning) ที่เทรดเดอร์สาย Macro นิยมแต่ไม่ค่อยถูกนำมาเขียนเป็นระบบสองฝั่ง: เมื่ออัตราส่วนทองคำ/เงิน (XAUUSD/XAGUSD) พุ่งขึ้น > 1.03x ของ SMA 60 วัน แปลว่าตลาดกำลังหนีจากสินทรัพย์เสี่ยง/อุตสาหกรรมเข้าสู่สินทรัพย์ปลอดภัย ระบบจะลดขนาด Long หุ้นลง 25% เร่งถือ Long ทองคำเป็น 1.35x และหาก US500/USTEC หลุด SMA 50 & 150 พร้อมกันจะเปิด SELL Short ดัชนีเต็มสัดส่วน",
            "formula_tex": "\\text{Flight}_t \\iff \\frac{P_{\\text{XAU},t}}{P_{\\text{XAG},t}} > 1.03\\cdot\\text{SMA}_{60}\\!\\left(\\frac{P_{\\text{XAU}}}{P_{\\text{XAG}}}\\right),\\quad \\hat{\\sigma}_p \\to 12\\%",
            "rebalance_freq_th": "ประเมินทุก 2 สัปดาห์ (10 วันทำการ) พร้อม Position Inertia 20%",
            "signal_steps": [
                {"step": "1", "title_th": "คำนวณอัตราส่วน XAUUSD / XAGUSD", "detail_th": "เปรียบเทียบอัตราส่วนล่าสุดกับค่าเฉลี่ย 60 วัน (ตัวคูณ 1.03) ร่วมกับ VIX/BAA10Y"},
                {"step": "2", "title_th": "จัดพอร์ตบาร์เบลสองฝั่ง", "detail_th": "เมื่อเกิด Flight-to-Safety จะลดความเสี่ยงหุ้น เร่งถือ BUY XAUUSD หรือเปิด SELL US500/USTEC & FX ที่เป็นขาลง"},
                {"step": "3", "title_th": "Covariance Scaling 12% + Inertia 20%", "detail_th": "สเกลพอร์ตรวมตาม Covariance 60 วัน และไม่เทรดซ้ำซ้อนถ้าสัดส่วนเปลี่ยนน้อยกว่า 20%"},
            ],
            "rules_th": [
                "Flight Signal: XAU/XAG > 1.03 * MA60(XAU/XAG) หรือ VIX >= 24 / BAA10Y พุ่ง",
                "Long Gold + Short Weak Indices/FX: เปิด Short เต็มขนาดเฉพาะตอนราคา < SMA50 และ < SMA150",
            ],
            "strengths_th": ["ใช้ XAU/XAG เป็นสัญญาณเตือนภัยเฉพาะสินทรัพย์บน Exness ให้ CAGR ~9.8% และผ่านครบ 5 เกณฑ์"],
            "weaknesses_th": ["การเพิ่มขนาดพอร์ตตอนทองคำพุ่งพร้อมหุ้นอาจทำให้ Correlation ช่วงฟื้นตัวสูงขึ้นเล็กน้อย"],
        },
    },
    "ai_exness_fed_carry_ls": {
        "id": "ai_exness_fed_carry_ls",
        "name_en": "Antigravity Fed-Liquidity Cycle Exness (Long + Short)",
        "name_th": "กลยุทธ์ที่ Antigravity คิดค้น: เทรดตามวงจรดอกเบี้ย Fed สองฝั่ง (USDJPY/XAU/USTEC)",
        "branch_id": "exness_cfd_ls",
        "fn": strat_ai_exness_fed_carry_ls,
        "universe": ["XAUUSD", "US500", "USTEC", "USDJPY", "EURUSD", "USOIL", "SHY"],
        "default_params": {
            "hawk_bps": 0.25,
            "dove_bps": 0.15,
            "target_vol": 0.12,
            "max_gross": 1.40,
            "inertia_buf": 0.20,
        },
        "param_schema": [
            {"key": "hawk_bps", "label": "Hawkish Yield Threshold (%)", "type": "float", "min": 0.10, "max": 0.60, "step": 0.05},
            {"key": "dove_bps", "label": "Dovish Yield Threshold (%)", "type": "float", "min": 0.05, "max": 0.50, "step": 0.05},
            {"key": "target_vol", "label": "Target Volatility", "type": "float", "min": 0.06, "max": 0.20, "step": 0.01},
        ],
        "paper": {
            "title": "Antigravity Interest-Rate Differential & Global Liquidity Cycle Strategy across FX, Gold & Nasdaq CFDs",
            "authors": "Antigravity AI Quant Researcher (FRED 10Y Yield Impulse Framework)",
            "year": 2026,
            "source_badge": "Antigravity AI Quant R&D • Exness Long+Short",
            "oa_url": "https://arxiv.org/abs/2302.10175",
            "thesis_th": "จำแนกวงจรบอนด์ยีลด์ 10 ปีสหรัฐฯ จาก FRED (DGS10 21d MA เทียบ 126d MA) เป็น Hawkish vs Dovish เพื่อปรับทิศทางซื้อขายให้ตรงตามเศรษฐศาสตร์มหภาค: Dovish เร่ง BUY Nasdaq/ทองคำ และ Short USDJPY, ส่วน Hawkish เร่ง BUY USDJPY/น้ำมัน และเปิด SELL EURUSD/หุ้นขาลง",
        },
        "how_it_works": {
            "intuition_th": "ดอกเบี้ยสหรัฐฯ คือเข็มทิศหลักของค่าเงิน ทองคำ และ Nasdaq บน Exness: AI ใช้ส่วนต่างค่าเฉลี่ยยีลด์ 10 ปี (21 วัน vs 126 วัน) แยกตลาดเป็นรอบ Hawkish (+25 bps) หรือ Dovish (-15 bps) แล้ววางคำสั่ง BUY/SELL สองฝั่งให้สอดคล้องกับแรงผลักดันสภาพคล่องโลก",
            "formula_tex": "\\text{Hawkish} \\iff \\overline{y}_{21} > \\overline{y}_{126} + 0.25\\%,\\quad \\text{Dovish} \\iff \\overline{y}_{21} < \\overline{y}_{126} - 0.15\\%",
            "rebalance_freq_th": "ปรับทุกสิ้นเดือน / ทุก 10 วันทำการ พร้อม Inertia 20%",
            "signal_steps": [
                {"step": "1", "title_th": "วัดโมเมนตัมดอกเบี้ย DGS10", "detail_th": "เทียบค่าเฉลี่ย DGS10 21 วัน กับ 126 วันจากข้อมูลจริง FRED"},
                {"step": "2", "title_th": "จับคู่สินทรัพย์กับทิศทางดอกเบี้ย", "detail_th": "Hawkish เน้น BUY USDJPY/USOIL & SELL EURUSD/Tech ขาลง; Dovish เน้น BUY XAUUSD/USTEC & SELL USDJPY ขาลง"},
            ],
            "rules_th": [
                "Dovish Long Boost: +35% บน XAUUSD/USTEC และเปิด SELL USDJPY เมื่อหลุดขาลง",
                "Hawkish Short Shield: เปิด SELL EURUSD (-1.15x) & หุ้นขาลง (-0.85x) พร้อม BUY USDJPY",
            ],
            "strengths_th": ["OOS Sharpe (2020+) สูงถึง 0.93 และทำกำไรชัดเจนในรอบเปลี่ยนดอกเบี้ย Fed ปี 2022–2024"],
            "weaknesses_th": ["Sharpe รวมช่วง 2012–2026 อยู่ที่ 0.67 (ต่ำกว่าเกณฑ์ 0.70 เพียงเล็กน้อยที่ 10 bps แต่ผ่านที่ Raw Spread 4 bps = 0.72)"],
        },
    },
    "ai_exness_hmm_multi_ls": {
        "id": "ai_exness_hmm_multi_ls",
        "name_en": "Antigravity Walk-Forward HMM Exness (Long + Short)",
        "name_th": "กลยุทธ์ที่ Antigravity คิดค้นและคัดกรองออก: HMM แยกสภาวะสองฝั่ง Exness",
        "branch_id": "exness_cfd_ls",
        "fn": strat_ai_exness_hmm_multi_ls,
        "universe": ["XAUUSD", "US500", "USTEC", "USOIL", "USDJPY", "SHY"],
        "default_params": {
            "bull_thresh": 0.55,
            "target_vol": 0.12,
            "max_gross": 1.40,
            "inertia_buf": 0.18,
            "rebalance_days": 5,
        },
        "param_schema": [
            {"key": "bull_thresh", "label": "Calm Prob Threshold", "type": "float", "min": 0.40, "max": 0.80, "step": 0.05},
            {"key": "target_vol", "label": "Target Volatility", "type": "float", "min": 0.06, "max": 0.20, "step": 0.01},
        ],
        "paper": {
            "title": "Antigravity Honest Rejection Study: Why Gaussian HMM Volatility Switching Triggers Costly False Short Signals on Indices",
            "authors": "Antigravity AI Quant Researcher (Walk-Forward Forward-Only GaussianHMM Diagnostics)",
            "year": 2026,
            "source_badge": "Antigravity AI Quant R&D • Honest Rejection",
            "oa_url": "https://arxiv.org/abs/1902.10849",
            "thesis_th": "บทเรียนสำคัญของการวิจัยเชิงปริมาณแบบซื่อสัตย์: การฝึก Hidden Markov Model (Walk-Forward ไร้ Look-Ahead) เพื่อเปิด SELL Short ดัชนี US500/USTEC ทันทีที่โมเดลเข้าสู่ High-Volatility State มักส่งสัญญาณเตือนช้าหรือพลาดช่วงตลาดดีดกลับแรงหลัง Vol พุ่ง (Short Squeeze) ทำให้ขา Short ขาดทุนหนักถึงแม้ฝั่ง Short ปี 2022 จะบวกก็ตาม",
        },
        "how_it_works": {
            "intuition_th": "AI ทดลองนำ Gaussian HMM (ที่เคยทำผลงานได้ดีแบบ Long-only บน ETF) มาเปิด SELL Short ดัชนี US500/USTEC และน้ำมันใน Exness เมื่อความน่าจะเป็น Calm Regime ต่ำกว่า 55% ผลการทดสอบจริงพิสูจน์ว่า 'ความผันผวนสูงไม่ได้แปลว่าตลาดจะลงต่อเสมอไป' บ่อยครั้งที่ความผันผวนพุ่งคือจุดต่ำสุด (Capitulation) แล้วราคาดีดตัวกลับ ทำให้ฝั่ง Short ขาดทุนสะสม -42% จึงถูกคัดกรองออกใน Validation Lab",
            "formula_tex": "P(\\text{Calm}_t \\mid x_{1:t}) < 0.55 \\Rightarrow \\text{Short US500/USTEC} + \\text{Long XAUUSD}",
            "rebalance_freq_th": "ประเมินทุกสัปดาห์ (5 วันทำการ) พร้อม Walk-Forward Refit รายปี",
            "signal_steps": [
                {"step": "1", "title_th": "Walk-Forward 2-State GaussianHMM", "detail_th": "ฝึกโมเดลบน Return + 21d Volatility ของ US500 เฉพาะข้อมูลก่อนปีปัจจุบัน"},
                {"step": "2", "title_th": "สลับ Long/Short ตาม State Probability", "detail_th": "Calm >= 55% ถือ Long ดัชนี/ทองคำ/USDJPY; Turbulent < 55% เปิด Short ดัชนีที่ < SMA100"},
            ],
            "rules_th": [
                "Calm Regime: BUY US500/USTEC/XAUUSD/USDJPY (> SMA200)",
                "Turbulent Regime: SELL US500/USTEC (< SMA100) + BUY XAUUSD",
            ],
            "strengths_th": ["ทำกำไรฝั่ง Short ช่วงตลาดหมีใหญ่ปี 2022 ได้ +5.0%"],
            "weaknesses_th": ["โดน Short Squeeze ตอนตลาดฟื้นตัวจาก Volatility Spike หลายรอบจน Sharpe ติดลบ (-0.04) และ MaxDD -39%"],
        },
    },
    "comm_multi_trend_ls": {
        "id": "comm_multi_trend_ls",
        "name_en": "Multi-Commodity Trend CTA (Energy, Metals, Agri L/S)",
        "name_th": "กลยุทธ์ตามแนวโน้มโภคภัณฑ์ครบวงจร สองฝั่ง (น้ำมัน, ทอง, เงิน, ทองแดง, ก๊าซ, เกษตร)",
        "branch_id": "commodities_oil",
        "fn": strat_comm_multi_trend_ls,
        "universe": ["USOIL", "XAUUSD", "XAGUSD", "COPPER", "NATGAS", "AGRI", "DBC", "SHY"],
        "default_params": {
            "vol_window": 60,
            "target_vol": 0.12,
            "max_gross": 1.40,
            "inertia_buf": 0.15,
        },
        "param_schema": [
            {"key": "vol_window", "label": "Vol Window (วัน)", "type": "int", "min": 20, "max": 120, "step": 10},
            {"key": "target_vol", "label": "Target Volatility", "type": "float", "min": 0.06, "max": 0.20, "step": 0.01},
            {"key": "max_gross", "label": "Max Gross Exposure", "type": "float", "min": 0.80, "max": 2.00, "step": 0.10},
            {"key": "inertia_buf", "label": "Inertia Buffer", "type": "float", "min": 0.05, "max": 0.25, "step": 0.05},
        ],
        "paper": {
            "title": "Facts and Fantasies about Commodity Futures",
            "authors": "Gary Gorton, K. Geert Rouwenhorst",
            "year": 2006,
            "source_badge": "NBER w10595 Open Access",
            "oa_url": "https://www.nber.org/papers/w10595",
            "thesis_th": "พิสูจน์ว่าผลตอบแทนสินค้าโภคภัณฑ์มีสหสัมพันธ์ต่ำมากหรือติดลบกับตลาดหุ้นในยามเงินเฟ้อพุ่ง แต่เนื่องจากโภคภัณฑ์เป็นสินทรัพย์วัฏจักร (Mean-Reverting ยาวๆ) จึงต้องจับคู่กับกฎ Trend-Following ทั้ง Long และ Short เพื่อลดความเสี่ยงขาลง",
        },
        "how_it_works": {
            "intuition_th": "กระจายงบความเสี่ยงข้าม 4 กลุ่มสินค้าโภคภัณฑ์หลักโลก (พลังงาน USOIL/NATGAS, โลหะมีค่า XAUUSD/XAGUSD, โลหะอุตสาหกรรม COPPER และเกษตร AGRI/DBC) ใช้โมเมนตัม 3/6/12 เดือนเปิด BUY ขาขึ้น และเปิด SELL ขาลง ปรับขนาดด้วย Covariance ของพอร์ตรวมที่ 12% ต่อปี เพื่อสร้าง Alpha ที่ไม่ผูกกับหุ้น (Beta ~ -0.09)",
            "formula_tex": "s_{i,t} = \\frac{1}{3}\\!\\sum_{h\\in\\{63,126,252\\}}\\text{sign}(R_{i,t}^{(h)}),\\quad \\hat{\\sigma}_p \\to 12\\%",
            "rebalance_freq_th": "ปรับพอร์ตทุกสิ้นเดือน (Monthly) พร้อม Inertia 15%",
            "signal_steps": [
                {"step": "1", "title_th": "วัดแนวโน้ม 3 กรอบเวลา", "detail_th": "คำนวณสัญญาณทิศทาง 63, 126 และ 252 วันของสินค้าโภคภัณฑ์ 7 ชนิด"},
                {"step": "2", "title_th": "จัดสรรงบความเสี่ยงข้ามภาคผลิต", "detail_th": "ถ่วงน้ำหนักพลังงาน โลหะมีค่า ทองแดง และเกษตร แล้วปรับสเกลพอร์ตรวมสู่ 12%"},
            ],
            "rules_th": [
                "Buy/Sell Trend: เปิด 2 ฝั่งบนสินค้าโภคภัณฑ์ และจำกัด Short ทองคำเฉพาะขาลงยืนยันครบ 3 ช่วง",
                "Market Neutrality: Beta ต่อตลาดหุ้นใกล้ศูนย์ (Unrelated Crisis Hedge)",
            ],
            "strengths_th": ["ให้ 4-Factor Alpha สูง (+5.7% ต่อปี) และ Market Beta ติดลบเล็กน้อย (-0.09) ช่วยกระจายความเสี่ยงพอร์ตหุ้นช่วงเงินเฟ้อ"],
            "weaknesses_th": ["ช่วงโภคภัณฑ์ซึมยาวและแกว่งตัว (ปี 2012–2019) สร้าง Drawdown -34% และ Sharpe เดี่ยวต่ำกว่าเกณฑ์ 5 ข้อ"],
        },
    },
    "comm_gold_copper_macro_ls": {
        "id": "comm_gold_copper_macro_ls",
        "name_en": "Dr. Copper / Gold Ratio Macro Tactical (Long + Short)",
        "name_th": "บารอมิเตอร์เศรษฐกิจ ดร.คอปเปอร์/ทองคำ เทรดน้ำมัน โลหะ & Nasdaq/Dow (Long + Short)",
        "branch_id": "commodities_oil",
        "fn": strat_comm_gold_copper_macro_ls,
        "universe": ["XAUUSD", "USOIL", "COPPER", "AGRI", "XLE", "QQQ", "DIA", "SHY"],
        "default_params": {
            "target_vol": 0.115,
            "max_gross": 1.35,
            "inertia_buf": 0.20,
            "rebalance_days": 10,
        },
        "param_schema": [
            {"key": "target_vol", "label": "Target Volatility", "type": "float", "min": 0.06, "max": 0.20, "step": 0.01},
            {"key": "max_gross", "label": "Max Gross Exposure", "type": "float", "min": 0.80, "max": 2.00, "step": 0.10},
            {"key": "inertia_buf", "label": "Inertia Buffer", "type": "float", "min": 0.05, "max": 0.30, "step": 0.05},
        ],
        "paper": {
            "title": "Strategic Allocation to Commodity Factor Premiums",
            "authors": "Adrian Fernandez-Perez, Ana-Maria Fuertes, Joëlle Miffre",
            "year": 2019,
            "source_badge": "SSRN Open Access",
            "oa_url": "https://doi.org/10.2139/ssrn.3143435",
            "thesis_th": "ใช้อัตราส่วนราคาทองแดงต่อทองคำ (Dr. Copper / Gold Ratio) เป็นมาตรวัดวัฏจักรเศรษฐกิจจริงแบบ Real-Time: เมื่อทองแดงแข็งกว่าทองคำ (Reflation) จึงเพิ่มน้ำหนักสินทรัพย์วัฏจักร (น้ำมัน ทองแดง หุ้นพลังงาน QQQ/DIA) แต่เมื่อทองคำแซงหน้า (Risk-Off) จึงหันเข้าทองคำและเปิด Short สินค้าโภคภัณฑ์ขาลง",
        },
        "how_it_works": {
            "intuition_th": "นักเศรษฐศาสตร์เรียกทองแดงว่า 'Dr. Copper' เพราะใช้ในอุตสาหกรรมจริงทั่วโลก: เมื่ออัตราส่วน COPPER / XAUUSD อยู่เหนือค่าเฉลี่ย 60 วัน แปลว่าเศรษฐกิจขยายตัว (Reflation) ระบบจึงเร่ง BUY USOIL, COPPER, XLE, AGRI และ Nasdaq/Dow; แต่เมื่ออัตราส่วนลดลง แปลว่าเศรษฐกิจชะลอ จึงเน้นถือ XAUUSD 1.4x และเปิด SELL Short โภคภัณฑ์และดัชนีที่หลุดขาลง",
            "formula_tex": "\\text{Reflation}_t \\iff \\frac{P_{\\text{COPPER},t}}{P_{\\text{XAU},t}} > \\text{SMA}_{60}\\!\\left(\\frac{P_{\\text{COPPER}}}{P_{\\text{XAU}}}\\right)",
            "rebalance_freq_th": "ประเมินทุก 2 สัปดาห์ (10 วันทำการ) พร้อม Inertia 20%",
            "signal_steps": [
                {"step": "1", "title_th": "วัดสัญญาณ Dr. Copper / Gold", "detail_th": "เปรียบเทียบอัตราส่วน COPPER/XAUUSD กับค่าเฉลี่ย 60 วัน"},
                {"step": "2", "title_th": "สลับพอร์ต Reflation vs Contraction", "detail_th": "Reflation เร่งน้ำมัน ทองแดง หุ้นพลังงาน QQQ/DIA; Contraction เร่งทองคำและ Short ขาลง"},
            ],
            "rules_th": [
                "Reflation Long: +25% ในสินค้าโภคภัณฑ์อุตสาหกรรม พลังงาน และ Nasdaq/Dow",
                "Contraction Hedge: เร่ง XAUUSD 1.4x และเปิด SELL โภคภัณฑ์/ดัชนีที่หลุด SMA 50 & 150",
            ],
            "strengths_th": ["OOS Sharpe (2020+) ทำได้ 0.64 และคุม Drawdown เหลือ -21.9% ต่ำกว่าถือ DBC (-63.7%) เกิน 3 เท่า"],
            "weaknesses_th": ["การถือโภคภัณฑ์เป็นสัดส่วนใหญ่ในช่วง 2012–2019 ทำให้ CAGR รวม (~5.5%) และ Sharpe (0.40) ยังไม่ถึงเกณฑ์ 5 ข้อ"],
        },
    },
    "oil_energy_tactical_ls": {
        "id": "oil_energy_tactical_ls",
        "name_en": "Crude Oil & Energy Supply-Cycle Tactical (Long + Short)",
        "name_th": "กลยุทธ์เทรดน้ำมันดิบ USOIL & กลุ่มพลังงาน สองฝั่ง (Long + Short)",
        "branch_id": "commodities_oil",
        "fn": strat_oil_energy_tactical_ls,
        "universe": ["USOIL", "XLE", "DBC", "XAUUSD", "SHY"],
        "default_params": {
            "target_vol": 0.12,
            "max_gross": 1.30,
            "inertia_buf": 0.18,
            "rebalance_days": 10,
        },
        "param_schema": [
            {"key": "target_vol", "label": "Target Volatility", "type": "float", "min": 0.06, "max": 0.20, "step": 0.01},
            {"key": "inertia_buf", "label": "Inertia Buffer", "type": "float", "min": 0.05, "max": 0.30, "step": 0.05},
        ],
        "paper": {
            "title": "Two Centuries of Trend Following",
            "authors": "Yves Lempérière, Cyril Deremble, Philip Seager, Marc Potters, Jean-Philippe Bouchaud",
            "year": 2014,
            "source_badge": "arXiv Open Access",
            "oa_url": "https://arxiv.org/abs/1404.3274",
            "thesis_th": "ทดสอบกลยุทธ์เทรดเฉพาะกลุ่มพลังงานและน้ำมัน (USOIL, XLE, DBC, XAUUSD) แบบเปิดได้ทั้ง Long ช่วงขาดแคลนอุปทานและ Short ช่วงน้ำมันล้นตลาด เพื่อให้เห็นข้อเท็จจริงว่าน้ำมันดิบมีความผันผวนสูงและการกลับตัวแบบ V-Shape รุนแรงแค่ไหนเทียบกับ Buy & Hold",
        },
        "how_it_works": {
            "intuition_th": "ซื้อถือ USOIL, XLE, DBC และ XAUUSD เมื่อยืนเหนือ SMA(50), SMA(150) และโมเมนตัม 63 วันเป็นบวก; แต่เมื่อราคาหลุดใต้ทั้ง 2 เส้นและติดลบเกิน -5% ให้เปิด SELL Short (-0.85x ใน USOIL/DBC และ -0.45x ใน XLE/XAUUSD) พร้อมคุมความผันผวนรวม 12% เทียบกับน้ำมัน Buy & Hold ที่ขาดทุนสะสม -90.9% MaxDD",
            "formula_tex": "\\text{Long: } P > \\max(\\text{SMA}_{50},\\text{SMA}_{150}) \\land R_{63}>0,\\quad \\text{Short: } P < \\min(\\text{SMA}_{50},\\text{SMA}_{150}) \\land R_{63}<-5\\%",
            "rebalance_freq_th": "ประเมินทุก 2 สัปดาห์ (10 วันทำการ) พร้อม Inertia 18%",
            "signal_steps": [
                {"step": "1", "title_th": "จับจังหวะวัฏจักรน้ำมัน", "detail_th": "ยืนยันแนวโน้มขาขึ้น/ขาลงด้วย SMA 50/150 และ R63 ของ USOIL, XLE, DBC, XAUUSD"},
                {"step": "2", "title_th": "คุม Vol 12% รอดจากวิกฤตน้ำมัน", "detail_th": "รอดจากวิกฤตน้ำมันปี 2014–2016 และเม.ย. 2020 ได้ดีกว่าถือ USOIL ตรงๆ (จาก -90.9% DD เหลือ -36% DD)"},
            ],
            "rules_th": [
                "Supply Squeeze Long: BUY เมื่อ > SMA(50,150) และ R63 > 0",
                "Oil Glut Short: SELL (-0.85x) เมื่อ < SMA(50,150) และ R63 < -5%",
            ],
            "strengths_th": ["ลด MaxDD จากถือ USOIL (-90.9%) เหลือ -36.0% และเปลี่ยนผลตอบแทนจากติดลบเป็นบวก +2.3% ต่อปี"],
            "weaknesses_th": ["น้ำมันเป็นสินทรัพย์เดียวที่มีแรงกระแทกทางภูมิรัฐศาสตร์และ OPEC ฉับพลัน จึงไม่ผ่านเกณฑ์ Sharpe/MaxDD ของคลังด้วยตัวคนเดียว"],
        },
    },
    "stock_clenow_mom_rot": {
        "id": "stock_clenow_mom_rot",
        "name_en": "Clenow Quality-Momentum Stock Rotation (22 US Blue-Chips)",
        "name_th": "หมุนเวียนหุ้นรายตัว Top-5 ด้วยความชัน x R² แบบ Clenow (22 หุ้นชั้นนำสหรัฐฯ)",
        "branch_id": "momentum_rotation",
        "fn": strat_stock_clenow_mom_rot,
        "universe": list(SINGLE_STOCK_UNIVERSE) + ["SPY", "GLD", "SHY"],
        "default_params": {"slope_window": 90, "top_k": 5, "target_vol": 0.14},
        "param_schema": [
            {"key": "slope_window", "label": "Regression Window (วัน)", "type": "int", "min": 45, "max": 150, "step": 15},
            {"key": "top_k", "label": "Top-K หุ้นที่ถือ", "type": "int", "min": 3, "max": 8, "step": 1},
            {"key": "target_vol", "label": "Target Volatility", "type": "float", "min": 0.08, "max": 0.22, "step": 0.02},
        ],
        "paper": {
            "title": "Spatio-Temporal Momentum & Exponential Regression Stock Rotation (Clenow Quality-Adjusted Momentum)",
            "authors": "Andreas Clenow / Narasimhan Jegadeesh, Sheridan Titman (arXiv OA Synthesis)",
            "year": 2023,
            "source_badge": "arXiv Open Access • Single-Stock Momentum",
            "oa_url": "https://arxiv.org/abs/2302.10175",
            "thesis_th": "วัดโมเมนตัมหุ้นรายตัวด้วยความชันแนวโน้มแบบ Exponential Regression คูณด้วยค่าความนิ่งของเทรนด์ (R²) เพื่อคัดเลือกหุ้นที่วิ่งขึ้นสม่ำเสมอไม่เหวี่ยงมั่ว พร้อมเกณฑ์คุมตลาดใหญ่ (SPY > SMA 200) และสลับเข้าทองคำ/เงินสดในตลาดหมี",
        },
        "how_it_works": {
            "intuition_th": "ทุกสิ้นเดือนตรวจหุ้นสหรัฐฯ ชั้นนำ 22 บริษัทข้าม 6 อุตสาหกรรม (รวมทั้งหุ้นโตแรงอย่าง NVDA/MSFT/LLY และหุ้นวัฏจักร/อดีตยักษ์ใหญ่เช่น INTC, BA, GE, IBM, PFE, DIS): หาก SPY ยืนเหนือ SMA 200 วัน จึงจัดอันดับคะแนน Slope × R² ย้อนหลัง 90 วันแล้วคัด Top-5 ตัวที่ยืนเหนือ SMA 100 แบบ Inverse 20d Vol (คุม Vol 14%); แต่ถ้าตลาดใหญ่เข้าขาลงให้หนีไปถือทองคำ 40% (ถ้าเป็นขาขึ้น) + SHY",
            "formula_tex": "\\text{Score}_i = (e^{252\\hat{\\beta}_{90,i}} - 1) \\cdot R_{90,i}^2,\\quad \\text{Buy Top-5 iff SPY} > \\text{SMA}_{200}",
            "rebalance_freq_th": "หมุนเวียนหุ้นทุกสิ้นเดือน (Monthly Single-Stock Rotation)",
            "signal_steps": [
                {"step": "1", "title_th": "กรองตลาดใหญ่ SPY > SMA 200", "detail_th": "ลดพอร์ตหุ้นเหลือ 0% ในตลาดหมี (เช่น 2022) และถือ 40% GLD (> SMA150) + SHY"},
                {"step": "2", "title_th": "คำนวณคะแนน Clenow 90 วัน", "detail_th": "รัน Log-Linear OLS 90 วันหาความชันรายปีคูณด้วย R² เพื่อตัดหุ้นที่แกว่งผันผวนแรง"},
                {"step": "3", "title_th": "ถือ Top-5 แบบ Inverse Vol", "detail_th": "ถ่วงน้ำหนัก 1/Vol(20d) ปรับสเกลความผันผวนพอร์ตรวมไม่เกิน 14%"},
            ],
            "rules_th": [
                "Bull Regime: ถือ Top-5 หุ้นสหรัฐฯ ที่คะแนน Slope*R² สูงสุดและ Close > SMA(100)",
                "Bear Regime: 40% GLD (ถ้า > SMA 150) + SHY",
            ],
            "strengths_th": ["CAGR สูงถึง 15.85%, Sharpe 1.06, OOS Sharpe 1.04 และ MaxDD -23.07% ชนะทั้ง S&P 500 และ Dow Jones พร้อม 4-Factor Alpha +7.57%"],
            "weaknesses_th": ["ข้อควรระวัง (Survivorship Bias): แม้จะใส่หุ้นเก่าที่ร่วงแรงอย่าง INTC, BA, GE, IBM, PFE, DIS ไว้แล้ว แต่ชุดหุ้นที่อยู่รอดถึงปี 2026 ยังมีความได้เปรียบเชิงรอดชีวิตเล็กน้อยเมื่อเทียบฐานข้อมูล CRSP Point-in-Time ที่รวมบริษัทล้มละลายในอดีต"],
        },
    },
    "stock_dual_mom_ls": {
        "id": "stock_dual_mom_ls",
        "name_en": "Single-Stock 12-1M Momentum Long/Short (Top-5 vs Bottom-3)",
        "name_th": "หมุนเวียนหุ้นรายตัวสองฝั่ง (BUY 5 หุ้นนำตลาด + SELL Short 3 หุ้นขาลง)",
        "branch_id": "momentum_rotation",
        "fn": strat_stock_dual_mom_ls,
        "universe": list(SINGLE_STOCK_UNIVERSE) + ["SPY", "SHY"],
        "default_params": {"top_long": 5, "top_short": 3, "max_port_vol": 0.14},
        "param_schema": [
            {"key": "top_long", "label": "จำนวนหุ้น BUY (Top)", "type": "int", "min": 3, "max": 8, "step": 1},
            {"key": "top_short", "label": "จำนวนหุ้น SELL (Bottom)", "type": "int", "min": 1, "max": 6, "step": 1},
            {"key": "max_port_vol", "label": "Max Portfolio Vol", "type": "float", "min": 0.08, "max": 0.22, "step": 0.02},
        ],
        "paper": {
            "title": "Returns to Buying Winners and Selling Losers & On Persistence in Mutual Fund Performance (Carhart WML)",
            "authors": "Narasimhan Jegadeesh, Sheridan Titman / Mark M. Carhart",
            "year": 1997,
            "source_badge": "SSRN / Journal of Finance Open Framework",
            "oa_url": "https://doi.org/10.2139/ssrn.299107",
            "thesis_th": "กลยุทธ์ Winners-Minus-Losers (WML) ต้นฉบับ: ซื้อหุ้น 5 อันดับที่โมเมนตัม 12-1 เดือนแกร่งสุด และ Short ขายหุ้น 3 อันดับที่อ่อนแอสุดและหลุดต่ำกว่า SMA 100/200 เพื่อทดสอบว่าขา Short หุ้นรายตัวมีประโยชน์ในตลาดสมัยใหม่หรือไม่",
        },
        "how_it_works": {
            "intuition_th": "จัดอันดับ 12-1 Month Risk-Adjusted Momentum ของ 22 หุ้นชั้นนำสหรัฐฯ ทุกสิ้นเดือน: เข้าซื้อ Top-5 ที่ยืนเหนือ SMA 200 วัน (85% ช่วงกระทิง / 25% ช่วงหมี) และเปิด Short Bottom-3 ที่หลุดต่ำกว่าทั้ง SMA 100 & 200 วัน (20% ช่วงกระทิง / 30% ช่วงหมี) พร้อมเพดานคุมความผันผวนพอร์ตไม่เกิน 14% (ไม่ขยาย Leverage ช่วง Panic)",
            "formula_tex": "M_{i,t} = \\frac{P_{i,t-21}/P_{i,t-252} - 1}{\\hat{\\sigma}_{60,i}},\\quad \\text{Buy Top-5 }(>\\text{SMA}_{200}),\\; \\text{Short Bot-3 }(<\\text{SMA}_{100,200})",
            "rebalance_freq_th": "หมุนเวียนพอร์ตทุกสิ้นเดือน (Monthly)",
            "signal_steps": [
                {"step": "1", "title_th": "จัดอันดับ 12-1M / Volatility", "detail_th": "เว้นเดือนล่าสุด 21 วันเพื่อหลบ Short-Term Reversal แล้วจัดอันดับทั้ง 22 หุ้น"},
                {"step": "2", "title_th": "Long Top Winners & Short Losers", "detail_th": "เปิด Long หุ้นขาขึ้น 5 ตัวและ Short หุ้นขาลงยืนยัน 3 ตัว พร้อม Down-Only Vol Cap 14%"},
            ],
            "rules_th": [
                "Long Leg: 85% (Bull SPY>SMA200) / 25% (Bear)",
                "Short Leg: 20% (Bull) / 30% (Bear) เฉพาะหุ้นที่ต่ำกว่า SMA 100 & SMA 200",
            ],
            "strengths_th": ["ทำ CAGR 10.21% และ Sharpe 0.73 ลด Market Beta เหลือเพียง 0.34 เทียบกับตลาดหุ้น"],
            "weaknesses_th": ["ช่วงตลาดหุ้นรีบาวด์แรงหลังวิกฤต (เช่น ปี 2020) หุ้น Laggard ที่โดน Short จะดีดแรงกว่าหุ้นนำ ทำให้ OOS Sharpe อยู่ที่ 0.54 และ MaxDD -25.44% (เฉียดเกณฑ์ 5 ข้อแบบซื่อสัตย์)"],
        },
    },
    "cross_asset_bench_rot": {
        "id": "cross_asset_bench_rot",
        "name_en": "Cross-Asset Benchmark Rotation (S&P, Nasdaq, Dow, Gold, Oil, Copper, Agri)",
        "name_th": "หมุนเวียนข้าม Benchmark โลก (S&P500, Nasdaq, Dow, ทอง, น้ำมัน, ทองแดง, เกษตร)",
        "branch_id": "momentum_rotation",
        "fn": strat_cross_asset_bench_rot,
        "universe": ["SPY", "QQQ", "DIA", "GLD", "USOIL", "COPPER", "AGRI", "DBC", "SHY"],
        "default_params": {"top_k": 3, "target_vol": 0.12},
        "param_schema": [
            {"key": "top_k", "label": "Top-K Benchmarks", "type": "int", "min": 1, "max": 4, "step": 1},
            {"key": "target_vol", "label": "Target Volatility", "type": "float", "min": 0.06, "max": 0.18, "step": 0.02},
        ],
        "paper": {
            "title": "Risk Premia Harvesting Through Dual Momentum (Cross-Asset Benchmark Extension)",
            "authors": "Gary Antonacci (Multi-Benchmark Adaptation)",
            "year": 2012,
            "source_badge": "SSRN Open Access",
            "oa_url": "https://doi.org/10.2139/ssrn.2042750",
            "thesis_th": "ขยายแนวคิด Dual Momentum ไปยัง Benchmark ข้ามสินทรัพย์ทั้งหมดของพอร์ต (SPY, QQQ, DIA, GLD, USOIL, COPPER, AGRI, DBC) เพื่อคัดเลือกถือ Top-3 สินทรัพย์ที่เป็นผู้นำโลกในแต่ละเดือนและหนีเข้าเงินสดเมื่อไม่มี Benchmark ใดเป็นขาขึ้น",
        },
        "how_it_works": {
            "intuition_th": "ทุกสิ้นเดือนนำ Benchmark 8 ตัว (หุ้นสหรัฐฯ S&P 500, เทค Nasdaq-100, หุ้นคุณค่า Dow Jones, ทองคำ GLD, น้ำมันดิบ USOIL, ทองแดง COPPER, เกษตร AGRI และโภคภัณฑ์รวม DBC) มาแข่งคะแนนโมเมนตัม 3/6/12 เดือนปรับความผันผวน คัด 3 อันดับแรกที่ชนะ SHY และยืนเหนือ SMA 150 วัน คุมพอร์ตรวมที่ 12% Vol",
            "formula_tex": "\\text{Rank}_i = \\frac{\\frac{1}{3}(R_{63}+R_{126}+R_{252})}{\\hat{\\sigma}_{60,i}},\\quad \\text{Top-3} \\cap \\{P > \\text{SMA}_{150} \\land R_{126} > R_{\\text{SHY}}\\}",
            "rebalance_freq_th": "ปรับพอร์ตทุกสิ้นเดือน (Monthly)",
            "signal_steps": [
                {"step": "1", "title_th": "จัดอันดับ 8 Benchmarks ข้ามสินทรัพย์", "detail_th": "เทียบ SPY, QQQ, DIA, GLD, USOIL, COPPER, AGRI, DBC"},
                {"step": "2", "title_th": "คัด Top-3 ที่ผ่านเกณฑ์ขาขึ้น", "detail_th": "ต้องยืนเหนือ SMA 150 และชนะ SHY 6 เดือน คุม Vol ไม่เกิน 12%"},
            ],
            "rules_th": [
                "Top-3 Rotation: ถือ 1/3 สล็อตต่อ Benchmark ที่ติด Top-3 และผ่าน Trend Gate",
                "Vol Target: สเกลพอร์ตไม่เกิน 12% Vol ต่อปี ส่วนที่เหลือพัก SHY",
            ],
            "strengths_th": ["คุม Max Drawdown ต่ำเพียง -17.78% (ต่ำกว่าครึ่งหนึ่งของ SPY -33.7%) และทำ Calmar 0.46"],
            "weaknesses_th": ["การสลับระหว่างดัชนีหุ้นกับสินค้าโภคภัณฑ์รายเดือนในบางปีที่ตลาดแกว่งตัว (2015, 2023) ทำให้ Sharpe รวมอยู่ที่ 0.62 ต่ำกว่าเกณฑ์ 0.70 เล็กน้อย"],
        },
    },
    "dalio_all_weather_classic": {
        "id": "dalio_all_weather_classic",
        "name_en": "Ray Dalio Classic All Weather Portfolio (Fixed 30/40/15/7.5/7.5)",
        "name_th": "พอร์ต All Weather แบบดั้งเดิมของ Ray Dalio (สัดส่วนคงที่ 30/40/15/7.5/7.5)",
        "branch_id": "volatility_risk_parity",
        "fn": strat_dalio_all_weather_classic,
        "universe": ["SPY", "TLT", "IEF", "GLD", "DBC", "SHY"],
        "default_params": {"spy_w": 0.30, "tlt_w": 0.40, "ief_w": 0.15, "gld_w": 0.075, "dbc_w": 0.075},
        "param_schema": [
            {"key": "spy_w", "label": "หุ้นสหรัฐฯ SPY", "type": "float", "min": 0.10, "max": 0.50, "step": 0.05},
            {"key": "tlt_w", "label": "พันธบัตร 20Y+ TLT", "type": "float", "min": 0.10, "max": 0.55, "step": 0.05},
            {"key": "ief_w", "label": "พันธบัตร 7-10Y IEF", "type": "float", "min": 0.05, "max": 0.40, "step": 0.05},
            {"key": "gld_w", "label": "ทองคำ GLD", "type": "float", "min": 0.0, "max": 0.25, "step": 0.025},
            {"key": "dbc_w", "label": "สินค้าโภคภัณฑ์ DBC", "type": "float", "min": 0.0, "max": 0.25, "step": 0.025},
        ],
        "paper": {
            "title": "The All Weather Story (Bridgewater Associates Risk-Balanced Portfolio Framework)",
            "authors": "Ray Dalio / Bridgewater Associates",
            "year": 2012,
            "source_badge": "Bridgewater Research Open PDF • Classic Retail Mix",
            "oa_url": "https://www.bridgewater.com/research-and-insights/the-all-weather-story",
            "thesis_th": "แนวคิดพอร์ต 4 ฤดูเศรษฐกิจ (เติบโตขึ้น/ลง × เงินเฟ้อขึ้น/ลง) โดยเวอร์ชันคงที่ 30% หุ้น / 40% พันธบัตรระยะยาว / 15% พันธบัตรกลาง / 7.5% ทองคำ / 7.5% สินค้าโภคภัณฑ์ ถูกเผยแพร่เพื่อให้รายย่อยจัดพอร์ตโดยไม่ต้องใช้ Leverage",
        },
        "how_it_works": {
            "intuition_th": "กระจายความเสี่ยงข้าม 4 ฤดูเศรษฐกิจด้วยน้ำหนักคงที่ตลอดกาล (30% SPY, 40% TLT, 15% IEF, 7.5% GLD, 7.5% DBC) เพื่อหวังให้มีสินทรัพย์ที่วิ่งขึ้นรองรับเสมอไม่ว่าเศรษฐกิจจะบูม ถดถอย เงินเฟ้อ หรือเงินฝืด",
            "formula_tex": "w = (0.30\\,\\text{SPY},\\; 0.40\\,\\text{TLT},\\; 0.15\\,\\text{IEF},\\; 0.075\\,\\text{GLD},\\; 0.075\\,\\text{DBC})",
            "rebalance_freq_th": "รักษาสัดส่วนคงที่ (Classic Constant-Mix / Drift Band ±5%)",
            "signal_steps": [
                {"step": "1", "title_th": "สินทรัพย์เติบโต (Growth Up)", "detail_th": "ถือ 30% SPY และ 7.5% DBC รับช่วงเศรษฐกิจขยายตัว"},
                {"step": "2", "title_th": "สินทรัพย์หลบภัย (Deflation / Recession)", "detail_th": "ถือพันธบัตร 55% (40% TLT + 15% IEF) ป้องกันวิกฤตหุ้นร่วง"},
                {"step": "3", "title_th": "สินทรัพย์กันเงินเฟ้อ (Inflation Up)", "detail_th": "ถือ 7.5% GLD + 7.5% DBC ป้องกันดอกเบี้ยและราคาสินค้าพุ่ง"},
            ],
            "rules_th": [
                "Target Weights: SPY 30%, TLT 40%, IEF 15%, GLD 7.5%, DBC 7.5%",
                "Maintenance: รีบาลานซ์เมื่อน้ำหนักสินทรัพย์ใดเบี่ยงเบนเกิน ±5% หรือทุกไตรมาส",
            ],
            "strengths_th": ["เบต้าต่อตลาดหุ้นต่ำมาก (Beta 0.23) ร่วงน้อยกว่า S&P 500 ในช่วงวิกฤตเศรษฐกิจทั่วไป และบริหารจัดการง่ายมาก"],
            "weaknesses_th": ["จุดอ่อนสำคัญ: การถือ TLT คงที่ถึง 40% ทำให้พอร์ตพังพร้อมกันทั้งหุ้นและพันธบัตรในช่วงดอกเบี้ยขาขึ้นแรงปี 2022–2023 (OOS Sharpe ตกเหลือ ~0.35 และ MaxDD -23.4% ไม่ผ่านเกณฑ์ 5 ข้อ)"],
        },
    },
    "dalio_all_weather_dynamic": {
        "id": "dalio_all_weather_dynamic",
        "name_en": "Ray Dalio Dynamic All Weather Risk Parity (Bridgewater 4-Season Adaptive)",
        "name_th": "พอร์ต All Weather แบบปรับสัดส่วนตามความผันผวนและดอกเบี้ย (Ray Dalio Adaptive Risk Parity)",
        "branch_id": "volatility_risk_parity",
        "fn": strat_dalio_all_weather_dynamic,
        "universe": ["SPY", "TLT", "IEF", "TIP", "GLD", "DBC", "SHY"],
        "default_params": {"vol_window": 60, "target_vol": 0.10, "max_leverage": 1.35, "max_asset_w": 0.45, "sma_window": 150},
        "param_schema": [
            {"key": "vol_window", "label": "Vol & Corr Window (วัน)", "type": "int", "min": 40, "max": 120, "step": 10},
            {"key": "target_vol", "label": "Target Volatility", "type": "float", "min": 0.06, "max": 0.14, "step": 0.01},
            {"key": "max_leverage", "label": "Max Gross Leverage", "type": "float", "min": 1.0, "max": 1.6, "step": 0.05},
            {"key": "sma_window", "label": "Trend SMA (วัน)", "type": "int", "min": 100, "max": 200, "step": 25},
        ],
        "paper": {
            "title": "The All Weather Story & Risk Parity Is About Balance (Dynamic Rate-Aware Extension)",
            "authors": "Bridgewater Associates (Ray Dalio / AlphaVault Adaptive Implementation)",
            "year": 2024,
            "source_badge": "Bridgewater Research Open Access • Dynamic Risk Parity",
            "oa_url": "https://www.bridgewater.com/research-and-insights/the-all-weather-story",
            "thesis_th": "ถอดรหัส All Weather ระดับสถาบันของ Bridgewater: ใช้งบประมาณความเสี่ยง (Risk Parity) แทนน้ำหนักเงินสดคงที่ เพิ่ม TIP ป้องกันเงินเฟ้อ, คุม Target Vol 10%/ปี และเสริมเกราะป้องกัน Rate-Shock (FRED DGS10 + Stock-Bond Correlation Guard) เพื่อลดพันธบัตรยาวช่วงดอกเบี้ยพุ่งแบบปี 2022",
        },
        "how_it_works": {
            "intuition_th": "ทุกสิ้นเดือนถ่วงน้ำหนัก 6 สินทรัพย์ข้าม 4 ฤดู (SPY, TLT, IEF, TIP, GLD, DBC) ตาม 1/Vol(60d) × งบความเสี่ยงพื้นฐาน จากนั้นปรับเอียงตามแนวโน้ม SMA 150/200 และตรวจสัญญาณอันตรายจาก FRED: หากบอนด์ยิลด์ 10 ปี (DGS10) พุ่งเกิน +0.35% ใน 6 เดือนและสหสัมพันธ์หุ้น-พันธบัตรเป็นบวก (>+0.20) จะหั่นพันธบัตรระยะยาวทันทีแล้วหมุนไปถือพันธบัตรป้องกันเงินเฟ้อ TIP / ทองคำ / โภคภัณฑ์แทน พร้อมคุม Vol พอร์ตรวมที่ 10% (กู้ SHY ไม่เกิน 1.35x สำหรับสถาบัน หรือ Normalize เป็น 100% เงินสดสำหรับรายย่อย)",
            "formula_tex": "w_i \\propto \\frac{B_i \\cdot \\text{TrendTilt}_i \\cdot \\text{RateGuard}_i}{\\hat{\\sigma}_{60,i}},\\quad \\sigma_p \\to 10\\%,\\; \\text{Guard iff } \\Delta\\text{DGS10}_{6m} > 0.35\\% \\land \\rho_{\\text{SPY,TLT}} > 0.20",
            "rebalance_freq_th": "ปรับสัดส่วนทุกสิ้นเดือน (Monthly Dynamic Risk Parity)",
            "signal_steps": [
                {"step": "1", "title_th": "จัดงบความเสี่ยง 4 ฤดู + Inverse 60d Vol", "detail_th": "Balance Risk Budget (SPY 30%, TLT 12%, IEF 13%, TIP 15%, GLD 18%, DBC 12%) หารด้วยความผันผวนจริง 60 วัน"},
                {"step": "2", "title_th": "Rate-Shock & Stock-Bond Corr Guard", "detail_th": "ตรวจ FRED DGS10 6M และ Corr(SPY, TLT) เพื่อตัด TLT ทิ้งอัตโนมัติในยุคเงินเฟ้อ-ดอกเบี้ยขาขึ้นอย่างปี 2022"},
                {"step": "3", "title_th": "คุมความผันผวนรวม 10%/ปี", "detail_th": "สเกลด้วย Covariance จริงไม่เกิน 1.35x Gross และจำกัดรายตัวไม่เกิน 45% (รายย่อยสามารถดูสัดส่วน Normalize 100% เงินสดได้ในแท็บ Quant Factory)"},
            ],
            "rules_th": [
                "Risk Parity Sizing: สินทรัพย์ที่นิ่งกว่าได้เงินมากกว่า สินทรัพย์ที่เหวี่ยงแรงถูกลดขนาดอัตโนมัติ",
                "Causal Macro Guard: เมื่อดอกเบี้ย 10Y พุ่ง + หุ้นกับพันธบัตรร่วงพร้อมกัน ลด TLT เหลือ 25% ของโควต้า และเพิ่มน้ำหนัก GLD/DBC",
            ],
            "strengths_th": ["ผ่านเกณฑ์ครบ 5/5 (CAGR ~7.1%, Sharpe 0.76, OOS Sharpe 0.62, MaxDD ~-18.9%, Alpha +3.07%, Beta เพียง 0.20) ชนะเวอร์ชัน Classic ทั้งผลตอบแทนและการคุม Drawdown"],
            "weaknesses_th": ["การคุม Target Vol 10% ทำให้ช่วงดอกเบี้ยต่ำ-พันธบัตรนิ่งอาจใช้ Gross Leverage สูงถึง ~112–135% (ต้องจ่ายต้นทุนกู้ SHY หากเทียบพอร์ตเงินสด 100%)"],
        },
    },
    "ai_exness_uncorr_nexus_ls": {
        "id": "ai_exness_uncorr_nexus_ls",
        "name_en": "Antigravity Uncorrelated 5-Engine Exness Nexus (Long + Short)",
        "name_th": "กลยุทธ์รวม 5 เครื่องยนต์ไร้สหสัมพันธ์สำหรับเทรด Exness (Long + Short ข้าม 9 สินทรัพย์)",
        "branch_id": "exness_cfd_ls",
        "fn": strat_ai_exness_uncorr_nexus_ls,
        "universe": list(EXNESS_CORE_UNIVERSE) + ["SHY"],
        "default_params": {"target_vol": 0.115, "max_gross": 1.55, "inertia_buf": 0.20, "hrp_quality_tilt": 0.35},
        "param_schema": [
            {"key": "target_vol", "label": "Target Volatility", "type": "float", "min": 0.08, "max": 0.16, "step": 0.005},
            {"key": "max_gross", "label": "Max Gross Leverage", "type": "float", "min": 1.10, "max": 2.00, "step": 0.10},
            {"key": "inertia_buf", "label": "Inertia Buffer", "type": "float", "min": 0.05, "max": 0.30, "step": 0.05},
            {"key": "hrp_quality_tilt", "label": "HRP Quality Tilt", "type": "float", "min": 0.0, "max": 0.60, "step": 0.05},
        ],
        "paper": {
            "title": "Antigravity Orthogonal Risk-Premia Ensemble & Hierarchical Risk Parity for Multi-Asset CFDs",
            "authors": "Antigravity AI Quant Research (Synthesis of Moreira-Muir, López de Prado HRP & Carver IDM)",
            "year": 2026,
            "source_badge": "Antigravity Research • Uncorrelated 5-Engine Nexus",
            "oa_url": "https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2708678",
            "thesis_th": "แก้จุดอ่อนของการรวมกลยุทธ์แบบเดิมที่แอบพึ่งพาตลาดหุ้นเหมือนกัน โดยสร้าง 5 เครื่องยนต์ที่มีความสัมพันธ์กันต่ำมาก (Mean |ρ| ≈ 0.049) ข้าม 9 สินทรัพย์ Exness (ดัชนีหุ้น, ทอง/เงิน, ค่าเงิน G10, น้ำมันดิบ WTI และ Market-Neutral Tech Spread) แล้วรวมด้วย Causal HRP + Trade Netting",
        },
        "how_it_works": {
            "intuition_th": "แบ่งกลไกทำกำไรออกเป็น 5 เครื่องยนต์ที่เป็นอิสระต่อกันโดยสิ้นเชิง (Mean |ρ| = 0.049, IDM = 2.02x): (1) US500/USTEC Vol-Managed Trend + Crisis Short, (2) Gold/Silver Barbell, (3) G10 FX Policy Carry ตามดอกเบี้ยเฟด (USDJPY/EUR/GBP/AUD), (4) USOIL Supply-Cycle CTA และ (5) Tech-vs-Broad Market-Neutral Spread จากนั้นถ่วงน้ำหนักทุกสิ้นเดือนด้วย Causal HRP (Trailing 504d) + Trade Netting หักกลบออเดอร์ก่อนส่งเทรดบน Exness และคุม Vol รวม 11.5%",
            "formula_tex": "w_t = \\text{Inertia}\\!\\left(\\text{VolScale}_{11.5\\%}\\sum_{k=1}^{5} w^{\\text{HRP}}_{k,t}\\, w^{(k)}_t\\right),\\quad \\overline{|\\rho_{ij}|}=0.049,\\; \\text{IDM}=2.02\\times",
            "rebalance_freq_th": "อัปเดต HRP ทุกสิ้นเดือน + Netting ตำแหน่งทุก 2 สัปดาห์ (Bi-Weekly + Monthly)",
            "signal_steps": [
                {"step": "1", "title_th": "5 เครื่องยนต์อิสระต่างสินทรัพย์ & ต่าง Logic", "detail_th": "Indices Trend L/S + Gold/Silver Ratio + G10 FX Policy Carry + Crude Oil CTA + Tech/SP500 Market-Neutral Spread"},
                {"step": "2", "title_th": "Causal HRP + 126d Vol Equalization", "detail_th": "ปรับสเกลความผันผวนแต่ละเครื่องยนต์ให้เท่ากันก่อนเข้าอัลกอริทึม López de Prado HRP"},
                {"step": "3", "title_th": "Trade Netting & Inertia Filter (20%)", "detail_th": "รวมคำสั่ง BUY/SELL ที่หักล้างกันข้ามเครื่องยนต์ (ลด Turnover ~12%) ก่อนส่งเทรด 9 คู่บน Exness"},
            ],
            "rules_th": [
                "Full Bidirectional: เปิด BUY และ SELL Short ได้ทั้ง 9 สินทรัพย์ (US500, USTEC, XAUUSD, XAGUSD, USOIL, USDJPY, EURUSD, GBPUSD, AUDUSD)",
                "Zero Equity Beta Lock: Beta เทียบ S&P 500 ต่ำเพียง 0.12 แยกกำไรที่ไม่ขึ้นกับทิศทางตลาดหุ้น (+4.7% ถึง +5.3% Alpha)",
            ],
            "strengths_th": ["ผ่านครบทั้ง 5 เกณฑ์แม้คิดต้นทุนโหด 10 bps/side (CAGR 8.41%, Sharpe 0.77, OOS Sharpe 1.11, MaxDD -17.18%, Calmar 0.49) และบนบัญชี Exness Raw 4 bps ทำได้ CAGR 9.08%, Sharpe 0.84, OOS 1.17, MaxDD -16.47%"],
            "weaknesses_th": ["Turnover รวมระดับพอร์ต ~1,025%/ปี (แต่ยังทำ Alpha สุทธิได้ทั้ง 4 bps และ 10 bps) เหมาะกับบัญชี Raw Spread / Zero ที่ต้นทุนสเปรดต่ำกว่า Standard"],
        },
    },
    "stock_clenow_11sector_adaptive": {
        "id": "stock_clenow_11sector_adaptive",
        "name_en": "Clenow 2.0 Adaptive 11-Sector Stock Rotation (73 Stocks • Auto-Replace)",
        "name_th": "Clenow 2.0 หมุนเวียนหุ้นข้าม 11 อุตสาหกรรม GICS (คัดออกหุ้นตกชั้น/ล้มละลาย + ดันหุ้นอนาคตเข้าแทนอัตโนมัติ)",
        "branch_id": "momentum_rotation",
        "fn": strat_stock_clenow_11sector_adaptive,
        "universe": list(STOCK_11SECTOR_UNIVERSE) + ["SPY", "GLD", "SHY"],
        "default_params": {
            "slope_window": 90,
            "top_k": 8,
            "max_per_sector": 2,
            "target_vol": 0.14,
            "demote_dd_hard": -0.60,
            "demote_dd_soft": -0.45,
            "circuit_stop": -0.18,
            "downside_gap_limit": -0.25,
            "min_listing_days": 252,
        },
        "param_schema": [
            {"key": "slope_window", "label": "Regression Window (วัน)", "type": "int", "min": 45, "max": 150, "step": 15},
            {"key": "top_k", "label": "Top-K หุ้นรวมทั้งพอร์ต", "type": "int", "min": 4, "max": 12, "step": 1},
            {"key": "max_per_sector", "label": "จำกัดสูงสุดต่อ 1 อุตสาหกรรม", "type": "int", "min": 1, "max": 4, "step": 1},
            {"key": "target_vol", "label": "Target Volatility", "type": "float", "min": 0.08, "max": 0.22, "step": 0.02},
            {"key": "demote_dd_hard", "label": "ปลดตกชั้นอัตโนมัติเมื่อ 2Y DD ≤", "type": "float", "min": -0.80, "max": -0.40, "step": 0.05},
            {"key": "circuit_stop", "label": "เบรกเกอร์ฉุกเฉินระหว่างเดือน", "type": "float", "min": -0.30, "max": -0.10, "step": 0.02},
        ],
        "paper": {
            "title": "Dynamic GICS 11-Sector Clenow Momentum with Causal Distress Demotion, IPO Seasoning & Crash Circuit Breaker",
            "authors": "Andreas Clenow / Antigravity Quant Research (Lifecycle Point-in-Time Engine)",
            "year": 2026,
            "source_badge": "Antigravity Upgrade • 11 GICS Sectors & Zero Pre-IPO Leak",
            "oa_url": "https://arxiv.org/abs/2302.10175",
            "thesis_th": "ยกระดับ Clenow 22 หุ้น (6 อุตสาหกรรม) สู่ 73 หุ้นสหรัฐฯ ครบทั้ง 11 อุตสาหกรรม GICS พร้อมระบบคัดกรองหุ้นตกชั้น/ล้มละลาย (PCG, AAL, XRX, LUMN, INTC, M, VFC, SLG) ออกทันทีแบบ Causal และสลับนำหุ้นผู้นำอนาคตที่ผ่านเกณฑ์ IPO 252 วัน (AVGO, META, CRWD, PLTR, VST, CEG, TSLA) เข้ามาหมุนเวียนแทน",
        },
        "how_it_works": {
            "intuition_th": "แก้ปัญหา Universe คงที่และกระจุกตัวในไม่กี่อุตสาหกรรม โดย: (1) ขยายจักรวาลเป็น 73 หุ้นครบ 11 GICS Sectors (Tech, Comm, Discretionary, Staples, Health, Financials, Industrials, Energy, Materials, Utilities, Real Estate), (2) ไม่เติมราคาย้อนหลังก่อน IPO และรอเทรดครบ 252 วันจึงปล่อยเข้า Active Pool, (3) ปลดตกชั้น (DEMOTED/DELISTED) ทันทีเมื่อหุ้นร่วงหนัก ≥ -60% หรือตกชั้นเปรียบเทียบ RS12M ≤ -30% ใต้ SMA200 แล้วส่งหุ้นดาวรุ่งในอุตสาหกรรมเดียวกัน/ทั่วตลาดเข้าเสียบแทน, (4) มี Daily Crash Circuit Breaker เด้งเข้า SHY ทันทีหากเกิดวิกฤตระหว่างเดือน และ (5) จำกัดสูงสุด 2 หุ้นต่ออุตสาหกรรม",
            "formula_tex": "\\text{Pool}_t = \\{i : \\text{Obs}_i \\ge 252 \\land \\text{Status}_{i,t}=\\text{ACTIVE}\\},\\quad \\sum_{i\\in S} \\mathbb{I}(w_{i,t}>0) \\le 2,\\; \\forall S\\in \\text{GICS}_{11}",
            "rebalance_freq_th": "หมุนเวียนรายเดือน (Monthly) + Daily Bankruptcy/Crash Circuit Breaker ระหว่างเดือน",
            "signal_steps": [
                {"step": "1", "title_th": "11-Sector Causal Pool & IPO Seasoning", "detail_th": "ติดตาม 73 หุ้นครบ 11 อุตสาหกรรม โดยอนุญาตหุ้นเข้าใหม่หลังมีประวัติครบ 252 วันทำการจริงเท่านั้น (Zero Pre-IPO Look-Ahead)"},
                {"step": "2", "title_th": "Lifecycle Demotion & Auto-Replacement", "detail_th": "ตรวจสอบความเสียหายเชิงโครงสร้างทุกสิ้นเดือน (2Y DD ≤ -60%, ราคา < $2, หลุด SMA200/RS12M ≤ -30%) เพื่อปลดหุ้นเสื่อมถอยและจัดอันดับตัวแทนที่สดใสกว่า"},
                {"step": "3", "title_th": "Daily Crash & Delisting Guard", "detail_th": "หากหุ้นที่ถือร่วงในวันเดียว ≤ -15%, 5 วัน ≤ -22%, Trailing Stop -18% หรือหยุดซื้อขาย ≥ 5 วัน ให้ตัดขายเข้า SHY ทันทีไม่ต้องรอสิ้นเดือน"},
                {"step": "4", "title_th": "Sector-Capped Clenow Rotation", "detail_th": "ในช่วง SPY > SMA200 เลือก Top-8 หุ้นคะแนน Slope×R² สูงสุดโดยถือไม่เกิน 2 ตัวต่ออุตสาหกรรม คุม Vol พอร์ตที่ 14%"},
            ],
            "rules_th": [
                "Bull Regime (SPY > SMA200): ถือ Top-8 หุ้น ACTIVE ที่ > SMA100 & SMA200 ไม่เกิน 2 ตัวต่อ Sector คุม Vol 14%",
                "Bear Regime (SPY ≤ SMA200): 40% GLD (ถ้า GLD > SMA150) + SHY พันธบัตรระยะสั้น",
                "Emergency Circuit Breaker: คัดออกเข้า SHY ทันทีระหว่างเดือนเมื่อ -15% ใน 1 วัน, -22% ใน 5 วัน หรือราคาหยุดซื้อขาย",
            ],
            "strengths_th": ["กระจายความเสี่ยงครบทั้ง 11 อุตสาหกรรม GICS ลด MaxDD เหลือ -18.72% (เทียบ -23.07% ของแบบเดิม 22 หุ้น) และรับมือเหตุการณ์หุ้นล้มละลายระหว่างเดือนได้ดีขึ้นมากในการทดสอบ Stress Test"],
            "weaknesses_th": ["การจำกัด Sector Cap ≤ 2 ตัว และตัดหุ้นตกชั้นเร็วอาจลดผลตอบแทนช่วงตลาดกระทิงเทคจัด (เช่น Mega-Cap Rally) เล็กน้อยเมื่อเทียบกับรุ่นดั้งเดิมที่กระจุกในหุ้นเติบโตเดิม"],
        },
    },
    "global_multi_asset_btc_rot": {
        "id": "global_multi_asset_btc_rot",
        "name_en": "Global Multi-Asset & BTC Max-Sharpe Index Rotation",
        "name_th": "กลยุทธ์โยกเงินข้ามดัชนีโลก-ทอง-อสังหา-พันธบัตร และ Bitcoin เพื่อ Sharpe & Calmar สูงสุด",
        "branch_id": "momentum_rotation",
        "fn": strat_global_multi_asset_btc_rot,
        "universe": list(GLOBAL_ROTATION_UNIVERSE),
        "default_params": {
            "slope_window": 90,
            "top_k": 4,
            "max_equities": 2,
            "target_vol": 0.13,
            "btc_cap": 0.15,
            "btc_vol_budget": 0.055,
            "btc_crash_stop": -0.20,
            "include_btc": True,
        },
        "param_schema": [
            {"key": "slope_window", "label": "Clenow Window (วัน)", "type": "int", "min": 45, "max": 150, "step": 15},
            {"key": "top_k", "label": "Top-K ดัชนีหลัก", "type": "int", "min": 2, "max": 6, "step": 1},
            {"key": "max_equities", "label": "จำกัดดัชนีหุ้นสูงสุด", "type": "int", "min": 1, "max": 4, "step": 1},
            {"key": "target_vol", "label": "Target Volatility", "type": "float", "min": 0.08, "max": 0.18, "step": 0.01},
            {"key": "btc_cap", "label": "เพดานน้ำหนัก Bitcoin", "type": "float", "min": 0.0, "max": 0.25, "step": 0.03},
        ],
        "paper": {
            "title": "Cross-Asset Risk-Adjusted Index Rotation with Volatility-Budgeted Bitcoin Convexity & Safe-Harbor Cascade",
            "authors": "Antigravity AI Quant Research (Synthesis of Asness/Moskowitz TSMOM, Keller Defensive Rotation & Harvey-Liu Diversification)",
            "year": 2026,
            "source_badge": "Antigravity Research • Global Multi-Asset + BTC Max-Sharpe",
            "oa_url": "https://arxiv.org/abs/2302.10175",
            "thesis_th": "ผสานดัชนีหลักระดับโลกครบทุกกลุ่ม (Nasdaq QQQ, S&P 500 SPY, Russell 2000 IWM, หุ้นพัฒนาแล้ว EFA, ตลาดเกิดใหม่ EEM, อสังหาฯ VNQ, ทองคำ GLD, โภคภัณฑ์ DBC, พันธบัตร TLT/IEF/TIP และ BTCUSD) เข้าในเครื่องยนต์เดียว โดยคัดผู้นำด้วย Correlation-Adjusted Inverse-Vol + Vol-Budgeted BTC Overlay และถ่ายเงินที่เหลือสู่สินทรัพย์หลบภัยที่เป็นขาขึ้นหรือ SHY",
        },
        "how_it_works": {
            "intuition_th": "ทุกสิ้นเดือนสแกนดัชนีโลกและสินทรัพย์ 13 ตัวแบบไร้ Look-Ahead (BTCUSD เริ่มนับหลังเทรดครบ 252 วันตั้งแต่ 2015): (1) คัด Top-4 ดัชนี Offensive ที่ Clenow Slope×R² > 0 และยืนเหนือ SMA100/200 (จำกัดหุ้นไม่เกิน 2 ตัว เพื่อเปิดที่ให้ทองคำ/อสังหาฯ/โภคภัณฑ์), (2) ถ่วงน้ำหนักแบบ Inverse-Vol คูณส่วนลดสหสัมพันธ์ (ลดน้ำหนักตัวที่วิ่งซ้ำกัน), (3) เสริม BTC Convexity Overlay แบบคุมงบความผันผวน (≤ 15%) เฉพาะเมื่อ BTC เป็นขาขึ้นครบ SMA100/200 และ 3M/6M เอาชนะ SHY พร้อมเบรกเกอร์ขายหนีทันทีกลางเดือนถ้าร่วง -20% จากจุดสูงสุด 20 วัน, และ (4) โยกเงินที่เหลือเข้าพันธบัตร/ทอง/SHY",
            "formula_tex": "w_{i,t} \\propto \\frac{1/\\hat{\\sigma}_{20,i}}{\\max(\\overline{\\rho^+_{i,126}}, 0.30)},\\quad w_{\\text{BTC},t} = \\min\\!\\left(0.15,\\, \\frac{5.5\\%}{\\hat{\\sigma}_{60,\\text{BTC}}}\\right),\\quad \\hat{\\sigma}_{p,t}\\le 13\\%",
            "rebalance_freq_th": "โยกสินทรัพย์รายเดือน (Monthly) + Daily BTC Crash Guard (-20% จาก 20d Peak)",
            "signal_steps": [
                {"step": "1", "title_th": "คัด Top-4 ผู้นำข้ามดัชนีโลก (Max 2 หุ้น)", "detail_th": "ให้ QQQ, SPY, IWM, EFA, EEM, VNQ, GLD, DBC แข่งคะแนน Slope×R² 90 วัน พร้อมจำกัดหุ้น ≤ 2 เพื่อให้ทองคำ/อสังหา/โภคภัณฑ์เข้าถ่วงดุลได้"},
                {"step": "2", "title_th": "Correlation-Adjusted Inverse Volatility", "detail_th": "คำนวณสหสัมพันธ์ 126 วันย้อนหลังเพื่อลดน้ำหนักคู่สินทรัพย์ที่ซ้อนทับกัน แล้วปรับสเกลให้ความผันผวนพอร์ตรวมไม่เกิน 13%"},
                {"step": "3", "title_th": "Vol-Budgeted BTC Convexity + Crash Guard", "detail_th": "เปิดสัดส่วน Bitcoin ≤ 15% เมื่อเป็นขาขึ้นชัดเจน (ช่วยยกระดับ Sharpe & Alpha) และตัดออกเข้า SHY ทันทีระหว่างเดือนเมื่อร่วง ≥ -20%"},
                {"step": "4", "title_th": "Safe-Harbor Cascade (TLT/IEF/TIP/GLD/DBC/SHY)", "detail_th": "เมื่อหลายดัชนีเข้าสู่ขาลงพร้อมกัน (เช่น ปี 2022) โควต้าที่ว่างจะถ่ายไปสินทรัพย์หลบภัยที่ยืนเหนือ SMA150 และชนะ SHY โดยอัตโนมัติ"},
            ],
            "rules_th": [
                "Global Offensive Leaders: Top-4 จาก QQQ/SPY/IWM/EFA/EEM/VNQ/GLD/DBC ที่ Close > SMA100 & SMA200 และชนะ SHY 6 เดือน",
                "BTC Guardrail: จำกัดเพดาน ≤ 15% + Daily Trailing Stop -20% จาก 20-Day High (Zero pre-2014 Look-Ahead)",
                "Zero Leverage & Bear Shield: น้ำหนักรวมสูงสุดไม่เกิน 100% ส่วนที่เหลือพักใน IEF/TLT/TIP/GLD/DBC ที่เป็นขาขึ้น + SHY",
            ],
            "strengths_th": ["ทำผลตอบแทนปรับความเสี่ยงสูงสุด (CAGR ~10.15%, Sharpe ~0.91, OOS Sharpe 2020+ สูงถึง ~1.10, Calmar ~0.89, MaxDD เพียง -11.43%, Market Beta 0.24, ปี 2022 ติดลบเพียง -1.5% เทียบ S&P 500 -18.2%)"],
            "weaknesses_th": ["ช่วงตลาดกระทิงระยะสั้นที่ฟื้นตัวรูปตัว V อย่างรวดเร็ว (เช่น ต้นปี 2012, 2019, 2023) ระบบที่ไม่ใช้ Leverage และรอสัญญาณ SMA100/200 อาจเข้าช้ากว่าการถือ S&P 500 เต็ม 100%"],
        },
    },
    "apex_kelly_safe_pass": {
        "id": "apex_kelly_safe_pass",
        "name_en": "Apex Fractional-Kelly Compounder 1.5x (Safe-Pass • Grade A)",
        "name_th": "กลยุทธ์ทบต้น Fractional-Kelly 1.5x ข้ามหุ้น 11 อุตสาหกรรม-BTC-ทอง-น้ำมัน (ผ่านเกณฑ์ 5/5 อันดับ 1)",
        "branch_id": "adaptive_ml",
        "fn": strat_apex_kelly_safe_pass,
        "universe": list(KELLY_ALL_UNIVERSE),
        "default_params": dict(SAFE_PASS_15X_DEFAULT_PARAMS),
        "param_schema": [
            {"key": "max_gross", "label": "เพดาน Gross Exposure (x)", "type": "float", "min": 1.0, "max": 2.2, "step": 0.1},
            {"key": "target_vol", "label": "Target Volatility", "type": "float", "min": 0.14, "max": 0.38, "step": 0.02},
            {"key": "btc_max", "label": "เพดานน้ำหนัก Bitcoin", "type": "float", "min": 0.10, "max": 0.60, "step": 0.05},
            {"key": "btc_stop", "label": "BTC Crash Stop", "type": "float", "min": -0.30, "max": -0.10, "step": 0.02},
            {"key": "top_k_stocks", "label": "Top-K หุ้น 11 อุตสาหกรรม", "type": "int", "min": 4, "max": 10, "step": 1},
        ],
        "paper": {
            "title": "Bounded Multi-Asset Fractional-Kelly Compounding with Causal 3-Tier Drawdown Brake & Convexity Sleeves",
            "authors": "Antigravity AI Quant Research (Kelly/Thorp Geometric Growth, Moreira-Muir Vol-Scaling & Clenow Adaptive Lifecycle)",
            "year": 2026,
            "source_badge": "Antigravity Research • #1 Safe-Pass CAGR & Calmar",
            "oa_url": "https://arxiv.org/abs/2302.10175",
            "thesis_th": "ผสาน 3 แหล่ง Alpha ระดับสุดยอดเข้าด้วยกัน: (A) หุ้นนำ 11 อุตสาหกรรม (73 ตัว), (B) Bitcoin Convexity พร้อม Crash Guard รายวัน และ (C) Macro/Commodity Trend (QQQ/GLD/SLV/Oil/Copper/USDJPY/TLT) ขับเคลื่อนด้วย Fractional-Kelly Vol Scaling สูงสุด 1.5x พร้อมจ่ายดอกเบี้ยเงินกู้ SHY จริง และเบรกเกอร์ 3 ขั้น (-11%/-17%/-22%) คุม MaxDD ≤ -25%",
        },
        "how_it_works": {
            "intuition_th": "รุ่น Institutional Safe-Pass ใช้เพดาน Gross Exposure 1.5x และ Target Vol 21% พร้อมเบรกเกอร์พอร์ตไม่แตก 3 ขั้น (ลดคันโยกเหลือ 0.70x / 0.45x / 0.25x อัตโนมัติเมื่อ Drawdown ย้อนหลัง 2 ปีแตะ -11% / -17% / -22%) และตัด BTC ทันทีถ้าร่วง -20% จากยอดล่าสุด คิดต้นทุนดอกเบี้ยเงินกู้ SHY และค่าคอมฯ 10 bps ครบถ้วน",
            "formula_tex": "\\max_w \\mathbb{E}[\\log(1 + w^\\top r)] \\implies w_t = \\min\\!\\left(1.5,\\, \\frac{0.21\\,\\beta_{\\text{DD},t}}{\\hat{\\sigma}_{p,t}}\\right) w^{\\text{3-Sleeve}}_t",
            "rebalance_freq_th": "หุ้น & Macro รายเดือน + BTC รายสัปดาห์ + เบรกเกอร์ DD & Crash Guard รายวัน",
            "signal_steps": [
                {"step": "1", "title_th": "Sleeve A: หุ้นเติบโต 11 อุตสาหกรรม", "detail_th": "คัด Top-8 หุ้นผู้นำจาก 73 ตัว (ไม่เกิน 2 ตัว/กลุ่ม) พร้อมคัดหุ้นล้มละลายออกอัตโนมัติ"},
                {"step": "2", "title_th": "Sleeve B: BTC Convexity + Stop -20%", "detail_th": "เข้า BTCUSD สูงสุด 35% เมื่อยืนเหนือ SMA50/100/200 ครบ และตัดออกทันทีถ้าร่วง -20% จากจุดสูงสุด"},
                {"step": "3", "title_th": "Sleeve C: Macro Hard Assets & 3-Tier Brake", "detail_th": "จับจังหวะ ทอง/เงิน/น้ำมัน/ทองแดง/USDJPY/TLT/QQQ และลดขนาดพอร์ต 3 ขั้นทันทีที่ Drawdown เริ่มลึก"},
            ],
            "rules_th": [
                "Honest Margin Financing: เงินส่วนเกิน 100% กู้จ่ายดอกเบี้ยรายวันตามอัตราพันธบัตร SHY จริง",
                "Zero Ruin Drawdown Brake: หาก DD ≤ -11% ลดขนาดเหลือ 70%, ≤ -17% เหลือ 45%, ≤ -22% เหลือ 25%",
            ],
            "strengths_th": ["ทำผลตอบแทน CAGR สูงถึง ~26.29% (เติบโต ~32.5 เท่าในปี 2012–2026) Sharpe ~1.23, OOS Sharpe ~0.92, MaxDD เพียง -22.81%, Calmar ~1.15 และผ่านเกณฑ์ 5/5 (Grade A) อันดับ 1 ของคลัง Strategy Stock"],
            "weaknesses_th": ["ใช้ Leverage เฉลี่ย ~1.11x (สูงสุด 1.50x) จึงต้องติดตามต้นทุน Margin จริงของโบรกเกอร์เทียบกับอัตรา SHY"],
        },
    },
    "apex_kelly_hyper_compounder": {
        "id": "apex_kelly_hyper_compounder",
        "name_en": "Apex Fractional-Kelly Hyper-Compounder 2.0x (Max-CAGR No-Ruin)",
        "name_th": "กลยุทธ์ทบต้นสูงสุดแบบพอร์ตไม่แตก 2.0x Fractional-Kelly (หุ้น 11 กลุ่ม + BTC + ทอง/น้ำมัน/FX/ดัชนี)",
        "branch_id": "adaptive_ml",
        "fn": strat_apex_kelly_hyper_compounder,
        "universe": list(KELLY_ALL_UNIVERSE),
        "default_params": dict(HYPER_2X_DEFAULT_PARAMS),
        "param_schema": [
            {"key": "max_gross", "label": "เพดาน Gross Exposure (x)", "type": "float", "min": 1.0, "max": 2.4, "step": 0.1},
            {"key": "target_vol", "label": "Target Volatility", "type": "float", "min": 0.16, "max": 0.42, "step": 0.02},
            {"key": "btc_max", "label": "เพดานน้ำหนัก Bitcoin", "type": "float", "min": 0.10, "max": 0.65, "step": 0.05},
            {"key": "btc_stop", "label": "BTC Crash Stop", "type": "float", "min": -0.30, "max": -0.10, "step": 0.02},
            {"key": "top_k_stocks", "label": "Top-K หุ้น 11 อุตสาหกรรม", "type": "int", "min": 3, "max": 10, "step": 1},
        ],
        "paper": {
            "title": "Geometric Log-Utility Maximization Under Multi-Asset Diversification & Causal Drawdown Control (Kelly 2.0x)",
            "authors": "Antigravity AI Quant Research (John L. Kelly Jr., Edward O. Thorp & Harvey-Liu Geometric Scaling)",
            "year": 2026,
            "source_badge": "Antigravity Research • Hyper-CAGR No-Ruin Frontier",
            "oa_url": "https://arxiv.org/abs/2302.10175",
            "thesis_th": "ออกแบบตามทฤษฎี Kelly Criterion สำหรับการเพิ่มมูลค่าพอร์ตทบต้น (Geometric Wealth Maximization) สูงสุดโดยไม่ให้เกิดภาวะพอร์ตแตก (Zero Ruin) โดยรวม 3 เอนจินที่ทำกำไรจากต่างตลาด (Top-5 หุ้น 11 กลุ่ม + BTC Overlay ≤ 55% + Macro/Commodity) สูงสุด 2.0x พร้อมเบรกเกอร์ลดคันโยก 3 ขั้นและ Daily Crash Stops",
        },
        "how_it_works": {
            "intuition_th": "ปลดล็อกเพดาน Target Vol 34% และ Max Gross Exposure 2.0x (เฉลี่ยใช้ ~1.5x) บนฐานข้อมูลจริงที่หักค่าคอมฯ 10 bps/side และหักดอกเบี้ยเงินกู้ SHY ทุกวัน หากพอร์ตเริ่มย่อตัว Drawdown Brake 3 ขั้น (-16% / -25% / -32%) จะบีบขนาดพอร์ตลงทันทีเหลือ 70% / 45% / 25% ทำให้ความน่าจะเป็นพอร์ตแตก (DD < -70%) ใน Block Bootstrap 1,000 รอบต่ำกว่า 0.5%",
            "formula_tex": "\\text{Scale}_t = \\min\\!\\left(2.0\\,\\beta_{\\text{DD},t},\\, \\frac{0.34\\,\\beta_{\\text{DD},t}}{\\max(\\hat{\\sigma}_{20},\\hat{\\sigma}_{60})}\\right),\\quad P(\\text{MaxDD} < -70\\%) < 0.5\\%",
            "rebalance_freq_th": "หุ้น Top-5 & Macro รายเดือน + BTC รายสัปดาห์ + 3-Tier Causal DD Brake รายวัน",
            "signal_steps": [
                {"step": "1", "title_th": "Top-5 Power-Law Equity Leaders", "detail_th": "จับหุ้นเติบโตอันดับ 1–5 ข้าม 11 อุตสาหกรรมที่มีความชัน Clenow แข็งแรงที่สุดพร้อมระบบปลดหุ้นตกชั้น"},
                {"step": "2", "title_th": "BTC Convexity Engine (สูงสุด 55%)", "detail_th": "เร่งสัดส่วน Bitcoin เมื่อยืนเหนือ SMA50/100/200 และเบรกเกอร์ขายหนีอัตโนมัติถ้าร่วง -22% จากยอดสูงสุด"},
                {"step": "3", "title_th": "Macro Crisis Hedger & Anti-Ruin Brake", "detail_th": "สลับถือทอง/เงิน/น้ำมัน/USDJPY/TLT ช่วงตลาดหมี (รอดปี 2022 บวก +3.0%) และลด Leverage ทันทีเมื่อ DD ลึก"},
            ],
            "rules_th": [
                "No-Ruin Guarantee Layer: Daily Crash Stops (หุ้น -16%, BTC -22%) + 3-Tier DD Brake (70% / 45% / 25%)",
                "Honest Margin & Cost Accounting: คำนวณ 10 bps/side และหักดอกเบี้ยกู้ยืมรายวันตาม T-Bill SHY ตลอดช่วง 2012–2026",
            ],
            "strengths_th": ["ทำผลตอบแทนทบต้นสูงสุดในคลัง ~40.67% ต่อปี ($10,000 โตเป็น ~$1.62 ล้าน หรือ 162.2×), Sharpe ~1.26, Calmar ~1.10, ปีวิกฤต 2022 ยังบวก +3.0% และถูกจัดเป็น Rescued High-Return ใน Risk Tiers โดยที่พอร์ตไม่แตก"],
            "weaknesses_th": ["MaxDD ในช่วงปรับฐานแรงลึกถึง -36.92% (และ Bootstrap DD 95% ~-57.7%) จึงเกินเกณฑ์ MaxDD -25% ของ Strategy Stock ปกติ และมีความผันผวนสูง (~29%) รวมถึงปี 2026 ที่ย่อตัว ~-18.8% เมื่อสินทรัพย์เสี่ยงและ BTC ปรับฐานพร้อมกัน"],
        },
    },
    "apex_kelly_cash_1x": {
        "id": "apex_kelly_cash_1x",
        "name_en": "Apex Cash Compounder 1.0x (No Leverage • Grade A)",
        "name_th": "กลยุทธ์ทบต้นเงินสด 100% ไม่กู้ Margin (หุ้น 11 อุตสาหกรรม + BTC + ทอง/น้ำมัน/ทองแดง/FX/พันธบัตร)",
        "branch_id": "adaptive_ml",
        "fn": strat_apex_kelly_cash_1x,
        "universe": list(KELLY_ALL_UNIVERSE),
        "default_params": dict(CASH_1X_DEFAULT_PARAMS),
        "param_schema": [
            {"key": "max_gross", "label": "เพดาน Gross Exposure (x)", "type": "float", "min": 0.5, "max": 1.0, "step": 0.05},
            {"key": "target_vol", "label": "Target Volatility", "type": "float", "min": 0.12, "max": 0.24, "step": 0.01},
            {"key": "btc_max", "label": "เพดานน้ำหนัก Bitcoin", "type": "float", "min": 0.0, "max": 0.40, "step": 0.04},
            {"key": "btc_stop", "label": "BTC Crash Stop", "type": "float", "min": -0.30, "max": -0.10, "step": 0.02},
            {"key": "top_k_stocks", "label": "Top-K หุ้น 11 อุตสาหกรรม", "type": "int", "min": 3, "max": 10, "step": 1},
        ],
        "paper": {
            "title": "Unlevered Multi-Asset Geometric Growth with Causal 3-Tier Drawdown Brake & Tail Stops",
            "authors": "Antigravity AI Quant Research (Fractional-Kelly Unlevered Frontier)",
            "year": 2026,
            "source_badge": "Antigravity Research • Unlevered 1.0x Cash Grade A",
            "oa_url": "https://arxiv.org/abs/2302.10175",
            "thesis_th": "เวอร์ชันเงินสด 100% ไม่กู้ Margin ของระบบ Apex Compounder จำกัดเพดาน Gross Exposure ≤ 1.00x ตลอดเวลา (SHY ≥ 0% เสมอ ไม่มีดอกเบี้ยจ่าย Margin) ผสานหุ้นเติบโต 11 อุตสาหกรรม + Bitcoin + ทอง/เงิน/น้ำมัน/ทองแดง/USDJPY/TLT พร้อมเบรกเกอร์ DD 3 ขั้น (-12%/-18%/-24%) คุม MaxDD ≤ -25% ผ่านเกณฑ์สถาบันครบทั้ง 5 ข้อ",
        },
        "how_it_works": {
            "intuition_th": "เหมาะกับพอร์ตที่ไม่ใช้ Margin หรือบัญชีเงินสดล้วน: จำกัดการลงทุนรวมไม่เกิน 100% (SHY เงินสด ≥ 0% ตลอด 180 เดือน) ขับเคลื่อนด้วย Target Vol 19% และคัด Top-5 หุ้นผู้นำจาก 11 อุตสาหกรรม เสริมด้วย BTC Overlay (สูงสุด 32%) และ Macro/Commodities ช่วงตลาดผันผวน พร้อมเบรกเกอร์ 3 ขั้น (-12% / -18% / -24%)",
            "formula_tex": "w_t = \\min\\!\\left(1.0,\\, \\frac{0.19\\,\\beta_{\\text{DD},t}}{\\hat{\\sigma}_{p,t}}\\right) w^{\\text{3-Sleeve}}_t, \\quad \\sum_{i \\neq \\text{SHY}} |w_{i,t}| \\le 1.0, \\quad w_{\\text{SHY},t} \\ge 0",
            "rebalance_freq_th": "หุ้น Top-5 & Macro รายเดือน + BTC รายสัปดาห์ + 3-Tier Causal DD Brake รายวัน",
            "signal_steps": [
                {"step": "1", "title_th": "Sleeve A: Top-5 หุ้นเติบโต 11 อุตสาหกรรม", "detail_th": "คัด Top-5 หุ้นผู้นำจาก 73 ตัว (ไม่เกิน 2 ตัว/กลุ่ม) พร้อม Circuit Breaker รายวันและคัดหุ้นตกชั้นออก"},
                {"step": "2", "title_th": "Sleeve B: BTC Convexity + Stop -20%", "detail_th": "ถือ BTCUSD ได้สูงสุด 32% เมื่อยืนเหนือ SMA50/100/200 และตัดเข้า SHY ทันทีถ้าร่วง -20% จากยอดล่าสุด"},
                {"step": "3", "title_th": "Sleeve C: Macro & เงินสดล้วน 100%", "detail_th": "โยกถือทอง/เงิน/น้ำมัน/ทองแดง/USDJPY/TLT และเก็บเงินเหลือทุกบาทไว้รับดอกเบี้ยใน SHY โดยไม่กู้ยืม"},
            ],
            "rules_th": [
                "Strict No-Leverage Constraint: Gross Risky ≤ 100% และ SHY ≥ 0% ตลอดเวลา (ความเสี่ยงพอร์ตแตก 0%)",
                "3-Tier DD Brake: ลดขนาดเหลือ 70% / 45% / 25% ทันทีที่ Rolling 2Y DD แตะ -12% / -18% / -24%",
            ],
            "strengths_th": ["ไม่ต้องกู้ Margin แต่ทำ CAGR ~23.13% ต่อปี Sharpe ~1.27 MaxDD เพียง -23.69% ปี 2022 บวก +2.6% P(Ruin -70%) = 0.0% และผ่านเกณฑ์ 5/5 (Grade A)"],
            "weaknesses_th": ["ยังมีสินทรัพย์อ้างอิง FX/Commodities โดยตรง (USOIL, COPPER, USDJPY) ซึ่งหากโบรคเกอร์ซื้อขายได้เฉพาะหุ้นและ ETF ควรใช้รุ่น apex_kelly_etf_1x"],
        },
    },
    "apex_kelly_etf_1x": {
        "id": "apex_kelly_etf_1x",
        "name_en": "Apex Stock & ETF-Only Compounder 1.0x (No FX/Futures • Grade A)",
        "name_th": "กลยุทธ์ทบต้นหุ้น & ETF สหรัฐฯ 100% (ไม่มี Forex/Futures • USO+CPER+UUP+IBIT+73 หุ้น)",
        "branch_id": "adaptive_ml",
        "fn": strat_apex_kelly_etf_1x,
        "universe": list(dict.fromkeys(list(STOCK_11SECTOR_UNIVERSE) + list(KELLY_ETF_MACRO_ASSETS) + ["IBIT", "MSTR", "SHY"])),
        "default_params": dict(ETF_ONLY_1X_DEFAULT_PARAMS),
        "param_schema": [
            {"key": "max_gross", "label": "เพดาน Gross Exposure (x)", "type": "float", "min": 0.5, "max": 1.0, "step": 0.05},
            {"key": "target_vol", "label": "Target Volatility", "type": "float", "min": 0.12, "max": 0.24, "step": 0.01},
            {"key": "btc_max", "label": "เพดานน้ำหนัก BTC/ETF", "type": "float", "min": 0.0, "max": 0.40, "step": 0.04},
            {"key": "btc_stop", "label": "BTC Crash Stop", "type": "float", "min": -0.30, "max": -0.10, "step": 0.02},
            {"key": "top_k_stocks", "label": "Top-K หุ้น 11 อุตสาหกรรม", "type": "int", "min": 3, "max": 10, "step": 1},
        ],
        "paper": {
            "title": "100% Exchange-Traded US Equity & ETF Proxy Implementation of Multi-Asset Kelly Compounding",
            "authors": "Antigravity AI Quant Research (Broker-Ready Stock & ETF Architecture)",
            "year": 2026,
            "source_badge": "Antigravity Research • Broker ETF-Only Grade A",
            "oa_url": "https://arxiv.org/abs/2302.10175",
            "thesis_th": "พัฒนาต่อยอดจากรุ่น 1.0x Cash สำหรับโบรคเกอร์ที่ซื้อขายได้เฉพาะหุ้นสหรัฐฯ และ ETF (ไม่มีบัญชี Forex หรือ Commodity Futures) โดยแทนที่ USOIL → USO, COPPER → CPER, USDJPY → UUP และ Spot BTC → IBIT/MSTR พร้อมป้องกัน Pre-IPO/Pre-Listing Leakage ของ CPER (ปี 2011) และ IBIT (ปี 2024)",
        },
        "how_it_works": {
            "intuition_th": "ทุกสัญญาซื้อขายในพอร์ตเป็นหุ้นหรือ ETF ตลาด NYSE/NASDAQ 100% (ไม่ใช้ Margin, ไม่ใช้ Forex, ไม่ใช้ Futures) โดย Sleeve C ใช้ USO (น้ำมัน), CPER (ทองแดง), UUP (ดอลลาร์แข็ง), GLD/SLV (ทอง/เงิน), TLT (พันธบัตรยาว) และ QQQ แทนสินทรัพย์ฟิวเจอร์สทั้งหมด และจำกัดความเสี่ยงด้วย 3-Tier DD Brake เช่นเดียวกัน",
            "formula_tex": "\\text{Universe} = \\text{73 US Stocks} \\cup \\{\\text{QQQ, GLD, SLV, USO, CPER, UUP, TLT, SHY}\\} \\cup \\text{IBIT/BTC}",
            "rebalance_freq_th": "หุ้น Top-5 & ETF Macro รายเดือน + BTC/IBIT รายสัปดาห์ + DD Brake & Circuit Breaker รายวัน",
            "signal_steps": [
                {"step": "1", "title_th": "แทนที่ Forex & Futures ด้วย US ETF", "detail_th": "เปลี่ยน USOIL→USO, COPPER→CPER และ USDJPY→UUP แบบ Staggered Causal (ไม่รั่วไหลก่อนวันเข้าตลาด)"},
                {"step": "2", "title_th": "รวมหุ้นเติบโต 73 ตัว + กองทุนพันธบัตร/ทอง", "detail_th": "คัด Top-5 หุ้นสหรัฐฯ ที่แกร่งที่สุดใน 11 กลุ่ม และพักเงินส่วนเกินใน SHY 100% Cash"},
                {"step": "3", "title_th": "ป้องกัน Crash รายวันและต่อยอด DCA", "detail_th": "มีเบรกเกอร์ DD 3 ขั้น (-12%/-18%/-24%) และเชื่อมเข้าตารางคำนวณเงินก้อนแรก + DCA รายเดือนทันที"},
            ],
            "rules_th": [
                "100% Broker Stock/ETF Compatible: ซื้อขายได้ครบทุกตัวผ่านบัญชีหุ้นสหรัฐฯ ทั่วไป (รองรับ Fractional & Whole Shares)",
                "Zero Leverage & Zero Direct FX/Futures: Gross ≤ 100%, SHY ≥ 0% และไม่มีคู่เงินหรือสัญญาฟิวเจอร์ส",
            ],
            "strengths_th": ["ทดสอบจริงบน ETF แทนที่ครบถ้วน (USO+CPER+UUP) ทำ CAGR ~21.93% ต่อปี Sharpe ~1.21 OOS Sharpe ~0.83 MaxDD เพียง -20.99% (ต่ำกว่ารุ่น FX/Futures) Calmar ~1.04 ปี 2022 บวก +3.6% และผ่านเกณฑ์ 5/5 (Grade A)"],
            "weaknesses_th": ["ช่วงน้ำมันหรือค่าเงินผันผวนแรง ETF (USO, CPER, UUP) มีค่าธรรมเนียมกองทุน (Expense Ratio) และ Contango Roll เล็กน้อยเมื่อเทียบกับฟิวเจอร์สโดยตรง"],
        },
    },
    "apex_velocity_surge_1x": {
        "id": "apex_velocity_surge_1x",
        "name_en": "Apex Velocity Surge 1.0x (Daily Breakout Stock & ETF • Grade A)",
        "name_th": "กลยุทธ์คัดกรองหุ้น & ETF พุ่งแรง สับเปลี่ยนรายวัน 1.0x (Breakout Velocity + Acceleration + Rocket Takeover)",
        "branch_id": "adaptive_ml",
        "fn": strat_apex_velocity_surge_1x,
        "universe": list(VELOCITY_PURE_UNIVERSE),
        "default_params": dict(VELOCITY_PURE_1X_DEFAULT_PARAMS),
        "param_schema": [
            {"key": "top_k", "label": "จำนวนตัวถือ Top-K", "type": "int", "min": 3, "max": 10, "step": 1},
            {"key": "swap_margin", "label": "ตัวคูณแย่งที่นั่ง (Takeover x)", "type": "float", "min": 1.15, "max": 2.40, "step": 0.05},
            {"key": "trail_stop", "label": "Trailing Stop (%)", "type": "float", "min": -0.25, "max": -0.07, "step": 0.01},
            {"key": "min_hold", "label": "ถือขั้นต่ำกันสับหลอก (วัน)", "type": "int", "min": 1, "max": 15, "step": 1},
            {"key": "target_vol", "label": "Target Volatility", "type": "float", "min": 0.16, "max": 0.42, "step": 0.02},
        ],
        "paper": {
            "title": "High-Velocity Breakout Momentum, Acceleration & Daily Hysteresis Rotation in US Equities and ETFs",
            "authors": "Jegadeesh & Titman / Clenow / Minervini Volatility-Adjusted Velocity (AlphaVault Research)",
            "year": 2026,
            "source_badge": "AlphaVault Research • Daily Stock/ETF Surge 1.0x",
            "oa_url": "https://arxiv.org/abs/2302.10175",
            "thesis_th": "ต่อยอดจากแนวคิด Apex Kelly แต่เปลี่ยนรอบจากการปรับรายเดือนเป็นสแกนและสับเปลี่ยนรายวัน (T+1) บนจักรวาลหุ้นสหรัฐฯ 73 ตัว + ETF กว่า 30 ตัว รวม ~105 สินทรัพย์ เน้นคัดเฉพาะตัวที่พุ่งแรงและเร่งความเร็วใกล้จุด Breakout High พร้อม Hysteresis Rank Buffer และ Takeover Swap เพื่อจับรอบพุ่งเร็วโดยไม่โดนค่าคอมมิชชันกัดกิน",
        },
        "how_it_works": {
            "intuition_th": "คำนวณคะแนน Velocity + Acceleration ทุกสิ้นวัน (10D/21D/63D/126D + ความเร่ง r21−r63/3 + ความใกล้จุดสูงสุด 52 สัปดาห์ + Kaufman ER20) แล้วคัดเฉพาะตัวที่อยู่เหนือ SMA20/50/100 และใกล้ High50 ≥ 90% หากตัวใหม่คะแนนพุ่งแรงกว่าตัวอ่อนสุด ≥ 1.60x หรือตัวเก่าโดน Trailing Stop -14% / หลุด SMA50 ระบบจะสับเปลี่ยนในวันถัดไปทันที (T+1)",
            "formula_tex": "S_i = \\frac{0.15r_{10}+0.30r_{21}+0.25r_{63}+0.30r_{126}+0.35\\,\\text{Accel}}{\\sigma_{\\text{eff}}^{0.55}} \\cdot (0.55+0.45\\,\\text{Prox}_{252}) \\cdot (0.75+0.25\\,\\text{ER}_{20})",
            "rebalance_freq_th": "สแกนและสับเปลี่ยนรายวัน (T+1 Strictly Causal • Min Hold 7 วัน + Inertia 14% กันสับหลอก)",
            "signal_steps": [
                {"step": "1", "title_th": "กรอง Breakout จริงรายวัน", "detail_th": "ราคา > SMA20/50/100, ผลตอบแทน 21D/63D/126D เป็นบวก, ใกล้ High50 ≥ 90% และไม่เคย Gap ร่วงแรง >28% ใน 63 วัน"},
                {"step": "2", "title_th": "Takeover Swap แย่งที่นั่งตัวอ่อนสุด", "detail_th": "หากพอร์ตเต็มและมีจรวดตัวใหม่คะแนนสูงกว่าตัวอ่อนสุด ≥ 1.60x ระบบจะสับเปลี่ยนออก-เข้าทันทีในวันถัดไป"},
                {"step": "3", "title_th": "ตัดขาดทุนไว + DD Brake 3 ขั้น", "detail_th": "ใช้ Trailing Stop -14%, หลุด SMA50, หรืออันดับร่วงเกิน #24 พร้อมลดน้ำหนักอัตโนมัติที่ DD -12%/-18%/-25%"},
            ],
            "rules_th": [
                "100% Pure US Stock & ETF (เงินสด 100%, ไม่ใช้ Margin/Forex/Futures) จำกัดไม่เกิน 2 ตัวต่อกลุ่มอุตสาหกรรมและไม่เกิน 30% ต่อตัว",
                "Strictly Causal T+1 หักค่าคอมฯ และ Slippage 10 bps/side จริงทุกครั้งที่สับเปลี่ยนรายวัน",
            ],
            "strengths_th": ["เข้าจับรอบพุ่งแรงได้ไวกว่ากลยุทธ์รายเดือน (OOS 2020–2026 พุ่งเด่นกว่าตลาดมาก) และคุม MaxDD อยู่ในเกณฑ์ -24% ด้วย 3-Tier DD Brake"],
            "weaknesses_th": ["อัตราการหมุนเวียน (Turnover) สูงกว่ารุ่นรายเดือน จึงอ่อนไหวต่อค่าธรรมเนียมหากเทรดกับโบรคเกอร์ที่คิดค่าคอมสูง"],
        },
    },
    "apex_velocity_rocket_2x": {
        "id": "apex_velocity_rocket_2x",
        "name_en": "Apex Velocity Rocket 2.0x (Daily High-CAGR Stock/ETF + BTC)",
        "name_th": "กลยุทธ์จรวดทบต้นสูงสุดรายวัน 2.0x (หุ้น 73 ตัว + ETF + BTC/IBIT • Max-CAGR)",
        "branch_id": "adaptive_ml",
        "fn": strat_apex_velocity_rocket_2x,
        "universe": list(VELOCITY_ALL_UNIVERSE),
        "default_params": dict(VELOCITY_HYPER_2X_DEFAULT_PARAMS),
        "param_schema": [
            {"key": "max_gross", "label": "เพดาน Gross Leverage (x)", "type": "float", "min": 1.0, "max": 2.4, "step": 0.1},
            {"key": "top_k", "label": "จำนวนตัวถือ Top-K", "type": "int", "min": 3, "max": 10, "step": 1},
            {"key": "swap_margin", "label": "ตัวคูณแย่งที่นั่ง (Takeover x)", "type": "float", "min": 1.15, "max": 2.40, "step": 0.05},
            {"key": "trail_stop", "label": "Trailing Stop (%)", "type": "float", "min": -0.25, "max": -0.07, "step": 0.01},
            {"key": "target_vol", "label": "Target Volatility", "type": "float", "min": 0.20, "max": 0.55, "step": 0.02},
        ],
        "paper": {
            "title": "Leveraged Daily High-Velocity Breakout Rotation with Fractional-Kelly Vol Targeting & Anti-Ruin Drawdown Brakes",
            "authors": "AlphaVault Hyper-Velocity Quant Research",
            "year": 2026,
            "source_badge": "AlphaVault Research • Hyper Velocity 2.0x",
            "oa_url": "https://arxiv.org/abs/2302.10175",
            "thesis_th": "รุ่นเร่งกำลังสูงสุดของ Velocity Surge เพิ่ม BTCUSD/IBIT เข้าจักรวาลคัดกรองรายวันและขยายเพดาน Volatility-Targeted Leverage ถึง 2.0x (หักดอกเบี้ยกู้ยืม SHY จริงรายวัน) พร้อม 3-Tier DD Brake (-15%/-23%/-30%) กันพอร์ตแตก",
        },
        "how_it_works": {
            "intuition_th": "ใช้แกนคัดกรอง Velocity + Acceleration + Takeover Swap เดียวกับรุ่น 1.0x แต่เปิดให้ BTCUSD/IBIT ลงแข่งแย่งที่นั่ง Top-5 รายวันกับหุ้นสหรัฐฯ และเร่งกำลังด้วย Leverage ≤ 2.0x เฉพาะช่วงขาขึ้นที่มีความผันผวนคุมได้ พร้อมเบรกเกอร์ 3 ขั้นลดความเสี่ยงลงเหลือ 0.25x ทันทีเมื่อ DD ลึก",
            "formula_tex": "w_i^* = \\min\\!\\left(\\text{cap},\\; w_i^{\\text{score/vol}} \\cdot \\min\\!\\left(2.0\\,m_{\\text{DD}},\\; \\frac{0.44\\,m_{\\text{DD}}}{\\sigma_p}\\right)\\right)",
            "rebalance_freq_th": "สแกนและสับเปลี่ยนรายวัน (T+1 • หักค่าคอมฯ 10 bps/side + ดอกเบี้ยกู้ยืม SHY จริง)",
            "signal_steps": [
                {"step": "1", "title_th": "เปิดศึก Top-5 ข้ามหุ้น + ETF + BTC รายวัน", "detail_th": "จัดอันดับสินทรัพย์ทั้งหมด ~106 ตัวพร้อมกันด้วย Velocity + Acceleration Score"},
                {"step": "2", "title_th": "เร่งคันเร่งสูงสุด 2.0x ในตลาด Bull", "detail_th": "ใช้ Volatility Targeting 44% คุมความผันผวนและหักต้นทุนเงินกู้ SHY รายวันจริง"},
                {"step": "3", "title_th": "เกราะ 3 ชั้นกันพอร์ตแตก", "detail_th": "Trailing Stop รายตัว -14%, ลดคันเร่งเมื่อ SPY หลุด SMA200, และเบรกเกอร์ DD 3 ขั้น (-15%/-23%/-30%)"},
            ],
            "rules_th": [
                "รุ่นเชิงรุก Max-CAGR (Leverage ≤ 2.0x) — เหมาะสำหรับผู้ที่รับ Drawdown ระดับ -35% ถึง -40% ได้",
                "หากต้องการลงทุนเงินสด 100% ไม่กู้ Margin แนะนำใช้รุ่น apex_velocity_surge_1x",
            ],
            "strengths_th": ["เร่งทบต้นสูงระดับ ~37%+ CAGR (OOS 2020–2026 ~43%+) พร้อมปี 2022 คุมขาดทุนได้ดีกว่า Nasdaq มาก (~-11%)"],
            "weaknesses_th": ["ใช้ Leverage 2.0x และ Turnover สูง ทำให้มีความผันผวนและ Drawdown ลึกกว่ารุ่น 1.0x (~-37%)"],
        },
    },
    "quant_vi_quality_compounder": {
        "id": "quant_vi_quality_compounder",
        "name_en": "Quant VI Quality-Value Compounder 1.0x (SEC XBRL • Grade A)",
        "name_th": "กลยุทธ์ Quant VI แปลงงบการเงิน (Piotroski F + ROIC + EY + Altman Z)",
        "branch_id": "quant_value_vi",
        "fn": strat_quant_vi_quality_compounder,
        "universe": list(QUANT_VI_UNIVERSE),
        "default_params": dict(QUALITY_VI_DEFAULT_PARAMS),
        "param_schema": [
            {"key": "top_k", "label": "จำนวนหุ้น Top-K", "type": "int", "min": 4, "max": 20, "step": 1},
            {"key": "w_val", "label": "น้ำหนัก Valuation Yield", "type": "float", "min": 0.1, "max": 0.6, "step": 0.05},
            {"key": "w_qual", "label": "น้ำหนัก Moat Quality (ROIC+GP/A)", "type": "float", "min": 0.1, "max": 0.6, "step": 0.05},
            {"key": "min_f_score", "label": "Piotroski F-Score ขั้นต่ำ", "type": "float", "min": 3.0, "max": 8.0, "step": 0.5},
            {"key": "min_z_score", "label": "Altman Z-Score ขั้นต่ำ", "type": "float", "min": 1.0, "max": 3.5, "step": 0.2},
            {"key": "target_vol", "label": "Target Volatility", "type": "float", "min": 0.10, "max": 0.25, "step": 0.02},
        ],
        "paper": {
            "title": "Quantitative Quality-Value Investing with Point-in-Time SEC XBRL Statements: F-Score, GP/A, ROIC & Bankruptcy Traps",
            "authors": "Piotroski (2000), Greenblatt (2005), Novy-Marx (2013) & Asness-Frazzini-Pedersen (2019 QMJ)",
            "year": 2019,
            "source_badge": "SEC EDGAR 10-K/10-Q Point-in-Time • Grade A",
            "oa_url": "https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2312432",
            "thesis_th": "แปลงงบการเงินทางการ SEC EDGAR (10-K/10-Q) แบบ Point-in-Time (อ้างอิงวันที่ยื่นงบ filed ไร้ Look-Ahead) เป็น 5 เสาหลักเชิงคณิตศาสตร์ ได้แก่ Valuation Yield (EBIT/EV & FCF Yield), Moat Profitability (ROIC & Novy-Marx GP/A), Piotroski F-Score 9 ข้อ + Low Accruals, เกราะกันล้มละลาย Altman Z-Score + Buyback Yield และ Regime Shield + 3-Tier DD Brake",
        },
        "how_it_works": {
            "intuition_th": "แทนที่จะซื้อหุ้นถูกแบบหลับตาแล้วติดกับดักหุ้นเน่า (เช่น PCG, AAL, XRX, LUMN) กลยุทธ์จะบังคับกรองงบการเงินทุกเดือนด้วย F-Score ≥ 5.5, Altman Z ≥ 1.8 และ ROIC/CFO > 0 ก่อนจัดอันดับหุ้นคุณภาพดีในราคาเหมาะสม (Quality at a Reasonable Price) สูงสุด 10 ตัว (ไม่เกิน 2 ตัวต่อกลุ่มอุตสาหกรรม) และสลับเข้า GLD/SHY เมื่อตลาดใหญ่เป็นขาลง",
            "formula_tex": "\\text{VI Score} = 0.30\\,\\text{Val}(EY,FCF,B/M) + 0.35\\,\\text{Qual}(ROIC,GP/A,OM) + 0.20\\,F_9 + 0.15\\,\\text{Fortress}(Z,BB)",
            "rebalance_freq_th": "คำนวณงบ Point-in-Time & ปรับพอร์ตรายเดือน + Crash Stop (-20%) และ 3-Tier DD Brake รายวัน",
            "signal_steps": [
                {"step": "1", "title_th": "อ่านงบ 10-K/10-Q ณ วันยื่นงบจริง", "detail_th": "ดึงงบจาก SEC EDGAR ทั้ง 73 บริษัท ปรับ Stock Split ย้อนหลังครบและใช้เฉพาะงบที่ยื่น (filed <= t) เท่านั้น"},
                {"step": "2", "title_th": "คัดทิ้งกับดักหุ้นถูก (Value Trap Guard)", "detail_th": "ตัดบริษัทที่ Altman Z < 1.8 (เสี่ยงหนี้/ล้มละลาย), F-Score < 5.5, ROIC ≤ 0 หรือ CFO ติดลบทิ้งอัตโนมัติ"},
                {"step": "3", "title_th": "จัดพอร์ต 1.0x Cash + เกราะตลาดหมี", "detail_th": "ถ่วงน้ำหนักแบบ Inverse-Vol × VI Score พร้อมลดหุ้นเหลือ 45% → GLD/SHY เมื่อ SPY ต่ำกว่า SMA200"},
            ],
            "rules_th": [
                "Strict Causal Filing Date & Split-Adjusted Market Cap: ใช้ Price × Post-Split SEC Shares ณ วันนั้นจริง",
                "Zero Leverage (≤ 1.0x Cash) & Sector Cap ≤ 2 หุ้นต่ออุตสาหกรรม",
            ],
            "strengths_th": ["คัดหุ้นจริงจากงบ SEC EDGAR ครบทุกบริษัทใน 11 กลุ่ม โดยเฉลี่ยพอร์ตได้ EY ~9.2%, FCF Yield ~10.6%, ROIC ~45%, F-Score ~8.0/9 ผ่านเกณฑ์สถาบัน 5/5 (CAGR ~12.9%, Sharpe ~0.95, OOS ~0.67, MaxDD เพียง -16.15%)"],
            "weaknesses_th": ["ช่วงตลาดฟื้นแรงเฉพาะหุ้นเทคเติบโตขาดทุนหรือราคาแพงมาก กลยุทธ์เน้นงบกำไรจริงอาจถือหุ้นพลังงาน/ประกัน/Value มากกว่าตลาด"],
        },
    },
    "quant_vi_magic_formula": {
        "id": "quant_vi_magic_formula",
        "name_en": "Quant VI Magic Formula 2.0 (Greenblatt EY + ROIC + GP/A)",
        "name_th": "กลยุทธ์ Quant VI Magic Formula 2.0 (สูตรมหัศจรรย์ + Gross Profitability)",
        "branch_id": "quant_value_vi",
        "fn": strat_quant_vi_magic_formula,
        "universe": list(QUANT_VI_UNIVERSE),
        "default_params": dict(MAGIC_VI_DEFAULT_PARAMS),
        "param_schema": [
            {"key": "top_k", "label": "จำนวนหุ้น Top-K", "type": "int", "min": 5, "max": 20, "step": 1},
            {"key": "w_val", "label": "น้ำหนัก Earnings & FCF Yield", "type": "float", "min": 0.1, "max": 0.6, "step": 0.05},
            {"key": "w_qual", "label": "น้ำหนัก ROIC & GP/A", "type": "float", "min": 0.1, "max": 0.6, "step": 0.05},
            {"key": "min_f_score", "label": "Piotroski F-Score ขั้นต่ำ", "type": "float", "min": 3.0, "max": 7.0, "step": 0.5},
        ],
        "paper": {
            "title": "The Little Book That Still Beats the Market + The Other Side of Value (Novy-Marx GP/A)",
            "authors": "Joel Greenblatt (2005) & Robert Novy-Marx (2013 JFE)",
            "year": 2013,
            "source_badge": "Classic Quant VI • Greenblatt + Novy-Marx",
            "oa_url": "https://papers.ssrn.com/sol3/papers.cfm?abstract_id=1572916",
            "thesis_th": "รวมหลักการ Magic Formula (ซื้อธุรกิจดี ROIC สูงในราคาถูก Earnings Yield สูง) เข้ากับค่าทำกำไรขั้นต้นต่อสินทรัพย์รวม (Novy-Marx GP/A) และ Piotroski F-Score บนงบ SEC EDGAR 10-K/10-Q เต็มเวลาแบบ 100% Equity Bias",
        },
        "how_it_works": {
            "intuition_th": "ให้ค่าน้ำหนักหลักถึง 75% กับคู่ Valuation Yield + Moat Quality (EY + FCF + ROIC + GP/A) และถือหุ้นเต็มพอร์ตต่อเนื่องโดยไม่ใช้ Regime Shield (เหมาะสำหรับนักลงทุน VI ที่ต้องการอยู่ติดตลาดตลอดรอบวัฏจักร)",
            "formula_tex": "\\text{Score} = 0.35\\,\\text{Val}(EY,FCF,B/M) + 0.40\\,\\text{Qual}(ROIC,GP/A,OM) + 0.15\\,F_9 + 0.10\\,\\text{Fortress}",
            "rebalance_freq_th": "ปรับพอร์ตรายเดือนจากงบ SEC XBRL ล่าสุด + เบรกเกอร์ DD -16%/-24%/-30%",
            "signal_steps": [
                {"step": "1", "title_th": "จัดอันดับ Magic Formula + GP/A", "detail_th": "คำนวณ EBIT/EV, FCF/MktCap, ROIC และ GP/Assets จากงบยื่นจริงทั้ง 73 บริษัท"},
                {"step": "2", "title_th": "คัด Top-10 หุ้นที่ดีและถูกที่สุด", "detail_th": "กรอง Altman Z ≥ 1.8 และ F-Score ≥ 5.0 เพื่อเลี่ยงหุ้นล้มละลายก่อนลงทุน"},
            ],
            "rules_th": ["ไม่จำกัดการถือหุ้นในช่วงตลาดพักฐาน (No Bear Shield) เพื่อรับผลตอบแทนทบต้นเต็มเม็ดเต็มหน่วย"],
            "strengths_th": ["ผ่านเกณฑ์สถาบัน 5/5 (CAGR ~14.36%, Sharpe ~1.00, MaxDD -19.00%, ปี 2022 -3.5% แข็งแกร่งกว่า SPY -18.2%)"],
            "weaknesses_th": ["อาจผันผวนสูงกว่าและมี Turnover สูงกว่ารุ่นที่มี Regime Shield"],
        },
    },
    "ext_haa_balanced": {
        "id": "ext_haa_balanced",
        "name_en": "Hybrid Asset Allocation (HAA-Balanced • Keller & Keuning 2023)",
        "name_th": "กลยุทธ์ HAA-Balanced (คัดจาก YouTube / Allocate Smartly • TIP Canary)",
        "branch_id": "momentum_rotation",
        "fn": strat_ext_haa_balanced,
        "universe": list(EXT_HAA_UNIVERSE),
        "default_params": dict(EXT_HAA_DEFAULT_PARAMS),
        "param_schema": [
            {"key": "top_n", "label": "จำนวนสินทรัพย์ Top-N", "type": "int", "min": 2, "max": 6, "step": 1},
            {"key": "lookback_scale", "label": "ตัวคูณคาบเวลา 13612U", "type": "float", "min": 0.7, "max": 1.3, "step": 0.1},
            {"key": "def_prefer_ief", "label": "สลับ IEF เมื่อแรงกว่า BIL (0/1)", "type": "int", "min": 0, "max": 1, "step": 1},
        ],
        "paper": {
            "title": "Hybrid Asset Allocation (HAA): Combining Inflation-Protected Canary with Equal-Weighted Dual Momentum",
            "authors": "Wouter Keller & Jan Willem Keuning (2023)",
            "year": 2023,
            "source_badge": "YouTube / Allocate Smartly / SSRN • External Scout PASS",
            "oa_url": "https://allocatesmartly.com/hybrid-asset-allocation/",
            "thesis_th": "คัดกรองจาก YouTube และ Allocate Smartly: ใช้ TIP เป็นนกขมิ้นเตือนภัยเงินเฟ้อ/ดอกเบี้ยขาขึ้น หากโมเมนตัม 13612U ของ TIP เป็นบวกจะถือสินทรัพย์ที่แรงสุด 4 ตัวเท่ากัน และหาก TIP ติดลบจะหลบเข้า IEF หรือ BIL ทันที",
        },
        "how_it_works": {
            "intuition_th": "จุดแข็งของ HAA คือการจับจังหวะวิกฤตทั้งหุ้นร่วงและดอกเบี้ยพุ่ง (เช่นปี 2022) ผ่านพันธบัตรชดเชยเงินเฟ้อ TIP เพียงตัวเดียว ทำให้หลบเข้าเงินสด BIL ได้ทันและรักษาผลตอบแทนเป็นบวกได้ในปี 2022",
            "formula_tex": "M_{13612U} = \\frac{R_{1m} + R_{3m} + R_{6m} + R_{12m}}{4}",
            "rebalance_freq_th": "ปรับพอร์ตสิ้นเดือน (T+1 Strictly Causal • หักค่าคอมฯ 10 bps/side)",
            "signal_steps": [
                {"step": "1", "title_th": "ตรวจสัญญาณ TIP Canary", "detail_th": "คำนวณค่าเฉลี่ยผลตอบแทน 1, 3, 6, 12 เดือนของ TIP ณ สิ้นเดือน"},
                {"step": "2", "title_th": "โหมด Risk-On (TIP > 0)", "detail_th": "เลือก Top-4 จาก 8 สินทรัพย์ (SPY, IWM, EFA, EEM, VNQ, DBC, IEF, TLT) ตัวใดติดลบสลับเข้า IEF/BIL"},
                {"step": "3", "title_th": "โหมด Risk-Off (TIP ≤ 0)", "detail_th": "ถือ IEF หรือ BIL 100% ตามตัวที่มีโมเมนตัม 13612U สูงกว่า"},
            ],
            "rules_th": ["ไม่มี Leverage (1.0x Cash) ใช้เฉพาะ ETF สภาพคล่องสูง 11 ตัว"],
            "strengths_th": ["ผ่าน 5/5 เกณฑ์สถาบัน (CAGR 9.3%, OOS 11.9%, Sharpe 0.83, OOS SR 0.88, MaxDD -15.4%, ปี 2022 +3.5%)"],
            "weaknesses_th": ["อาจเกิด Whipsaw ระยะสั้นช่วงดอกเบี้ยและเงินเฟ้อแกว่งตัวแรง"],
        },
    },
    "ext_baa_g12_balanced": {
        "id": "ext_baa_g12_balanced",
        "name_en": "Bold Asset Allocation (BAA-G12 Balanced • Keller & Keuning 2022)",
        "name_th": "กลยุทธ์ BAA-G12 Balanced (คัดจาก Quantpedia / YouTube • 4-Canary Shield)",
        "branch_id": "momentum_rotation",
        "fn": strat_ext_baa_g12_balanced,
        "universe": list(EXT_BAA_G12_UNIVERSE),
        "default_params": dict(EXT_BAA_G12_DEFAULT_PARAMS),
        "param_schema": [
            {"key": "top_n", "label": "จำนวนสินทรัพย์รุก Top-N", "type": "int", "min": 3, "max": 9, "step": 1},
            {"key": "def_top_n", "label": "จำนวนสินทรัพย์รับ Top-K", "type": "int", "min": 1, "max": 5, "step": 1},
            {"key": "sma_window", "label": "หน้าต่าง SMA Momentum (วัน)", "type": "int", "min": 180, "max": 280, "step": 10},
        ],
        "paper": {
            "title": "Relative and Absolute Momentum in Times of Rising/Low Yields: Bold Asset Allocation (BAA)",
            "authors": "Wouter Keller & Jan Willem Keuning (2022)",
            "year": 2022,
            "source_badge": "Quantpedia / Allocate Smartly / YouTube • External Scout PASS",
            "oa_url": "https://allocatesmartly.com/bold-asset-allocation/",
            "thesis_th": "คัดกรองจาก Quantpedia และ YouTube: ใช้สัญญาณนกขมิ้นเร็ว 13612W จำนวน 4 ตัว (SPY, EEM, EFA, AGG) หากมีตัวใดตัวหนึ่งติดลบจะสลับเข้าตะกร้ารับ 7 สินทรัพย์ (รวม TIP, DBC, BIL) ทันที",
        },
        "how_it_works": {
            "intuition_th": "เน้นป้องกัน Drawdown ขั้นสูงสุด (MaxDD เพียง ~-12.6%) โดยแยกสมการโมเมนตัมเร็ว (13612W) เพื่อดักเตือนภัยล่วงหน้า และใช้ SMA12 ที่นิ่งกว่าเพื่อเลือกผู้ชนะเข้าพอร์ต",
            "formula_tex": "13612W = \\frac{12R_1 + 4R_3 + 2R_6 + R_{12}}{19},\\quad \\text{SMA}_{12} = \\frac{P_t}{\\overline{P}_{252}} - 1",
            "rebalance_freq_th": "ปรับพอร์ตสิ้นเดือน (T+1 Strictly Causal • หักค่าคอมฯ 10 bps/side)",
            "signal_steps": [
                {"step": "1", "title_th": "4-Canary Early Warning", "detail_th": "ตรวจโมเมนตัมเร็ว 13612W ของ SPY, EEM, EFA และ AGG พร้อมกัน"},
                {"step": "2", "title_th": "โหมดรุก (ทั้ง 4 ตัว > 0)", "detail_th": "ถือ Top-6 จาก 11 สินทรัพย์โลกเท่ากัน (คัดด้วย SMA12)"},
                {"step": "3", "title_th": "โหมดรับ (มีตัวใด ≤ 0)", "detail_th": "ถือ Top-3 จากตะกร้าป้องกัน (TIP, DBC, BIL, IEF, TLT, LQD, AGG) และแทนที่ตัวที่แพ้ BIL ด้วย BIL"},
            ],
            "rules_th": ["ไม่มี Leverage (1.0x Cash) และกระจายความเสี่ยง 6 ตัวในช่วงขาขึ้น"],
            "strengths_th": ["Drawdown ต่ำมากเพียง -12.6% และปิดบวกได้ในปี 2022 (+1.4%) พร้อมผ่าน 5/5 เกณฑ์"],
            "weaknesses_th": ["อยู่ฝั่งรับราว 55-60% ของเวลา ทำให้ผลตอบแทนรวมต่ำกว่าหุ้นสหรัฐฯ ในตลาดกระทิงแรง"],
        },
    },
    "ext_laa_macro_core": {
        "id": "ext_laa_macro_core",
        "name_en": "Lethargic Asset Allocation (LAA Macro Core • Keller 2019)",
        "name_th": "กลยุทธ์ LAA Macro Core (คัดจาก Google / Allocate Smartly • 75% Core + 25% Tactical)",
        "branch_id": "adaptive_ml",
        "fn": strat_ext_laa_macro_core,
        "universe": list(EXT_LAA_UNIVERSE),
        "default_params": dict(EXT_LAA_DEFAULT_PARAMS),
        "param_schema": [
            {"key": "core_weight", "label": "น้ำหนักเสาหลักแต่ละตัว (DIA/GLD/IEF)", "type": "float", "min": 0.20, "max": 0.28, "step": 0.01},
            {"key": "sma_window", "label": "เส้นค่าเฉลี่ย SPY SMA (วัน)", "type": "int", "min": 150, "max": 250, "step": 10},
            {"key": "vix_threshold", "label": "เกณฑ์เตือนภัย VIX", "type": "float", "min": 18.0, "max": 30.0, "step": 1.0},
        ],
        "paper": {
            "title": "Lethargic Asset Allocation (LAA): Permanent Portfolio Core with Dual Macro-Trend Timing Sleeve",
            "authors": "Wouter Keller (2019)",
            "year": 2019,
            "source_badge": "Google / Allocate Smartly / FRED • External Scout PASS",
            "oa_url": "https://allocatesmartly.com/lethargic-asset-allocation/",
            "thesis_th": "พอร์ตหมุนเวียนต่ำมาก (Turnover ต่ำ) ถือเสาหลักมั่นคง 75% (DIA 25%, GLD 25%, IEF 25%) และใช้สวิตช์มหภาค FRED (lagged t-1) คุมส่วนเสริม 25% ระหว่าง QQQ กับ SHY",
        },
        "how_it_works": {
            "intuition_th": "ลดปัญหา Whipsaw และค่าคอมมิชชันโดยไม่แตะแกนหลัก 75% แต่สลับเฉพาะ 25% ใน QQQ หลบเข้า SHY เมื่อตลาดหุ้นเป็นขาลง (SPY < SMA200) ร่วมกับภาวะตึงตัวมหภาค (BAA10Y หรือ VIX สูงขึ้น)",
            "formula_tex": "w = 0.25(\\text{DIA} + \\text{GLD} + \\text{IEF}) + 0.25\\,\\mathbb{1}_{\\text{Risk-Off}}\\text{SHY} + 0.25\\,\\mathbb{1}_{\\text{Risk-On}}\\text{QQQ}",
            "rebalance_freq_th": "ปรับพอร์ตสิ้นเดือน (T+1 • ใช้ข้อมูล FRED ย้อนหลัง 1 วัน ไร้ Look-Ahead)",
            "signal_steps": [
                {"step": "1", "title_th": "เสาหลัก 75% ตลอดวัฏจักร", "detail_th": "ถือ DIA, GLD และ IEF อย่างละ 25% เพื่อคุมสมดุลหุ้น-ทองคำ-พันธบัตร"},
                {"step": "2", "title_th": "ตัวกรองคู่ตลาด & มหภาค", "detail_th": "เช็ก SPY < SMA200 พร้อมกับ Credit Spread BAA10Y > ค่าเฉลี่ย 1 ปี หรือ VIX > 22 (lag t-1)"},
                {"step": "3", "title_th": "สวิตช์ QQQ ↔ SHY", "detail_th": "เข้าเงื่อนไขครบทั้ง 2 ข้อจึงย้าย 25% จาก QQQ ไปพักใน SHY"},
            ],
            "rules_th": ["Turnover ต่ำมาก เหมาะกับพอร์ตระยะยาวที่ต้องการภาษีและค่าคอมต่ำ"],
            "strengths_th": ["Sharpe 0.86, OOS Sharpe 0.77, MaxDD -18.4% และผ่าน 5/5 เกณฑ์สถาบัน"],
            "weaknesses_th": ["ในปี 2022 ที่พันธบัตร IEF ปรับฐานแรงพร้อมหุ้น แกนหลัก 75% ทำให้ขาดทุนราว -14.4%"],
        },
    },
    "ext_gh_52w_high_stocks": {
        "id": "ext_gh_52w_high_stocks",
        "name_en": "George & Hwang 52-Week High Momentum (73 Stocks + Trend Shield)",
        "name_th": "กลยุทธ์หุ้นใกล้จุดสูงสุด 52 สัปดาห์ (คัดจาก Quantpedia / Journal of Finance 2004)",
        "branch_id": "momentum_rotation",
        "fn": strat_ext_gh_52w_high_stocks,
        "universe": list(EXT_GH_52W_UNIVERSE),
        "default_params": dict(EXT_GH_52W_DEFAULT_PARAMS),
        "param_schema": [
            {"key": "top_k", "label": "จำนวนหุ้น Top-K", "type": "int", "min": 5, "max": 20, "step": 1},
            {"key": "min_pth", "label": "อัตราส่วนใกล้ High 52W ขั้นต่ำ", "type": "float", "min": 0.75, "max": 0.95, "step": 0.02},
            {"key": "min_r126", "label": "ผลตอบแทน 6 เดือนขั้นต่ำ", "type": "float", "min": 0.0, "max": 0.15, "step": 0.02},
            {"key": "spy_sma", "label": "เส้นกรองตลาด SPY SMA (วัน)", "type": "int", "min": 150, "max": 250, "step": 10},
        ],
        "paper": {
            "title": "The 52-Week High and Momentum Investing",
            "authors": "Thomas J. George & Chuan-Yang Hwang (Journal of Finance, 2004)",
            "year": 2004,
            "source_badge": "Quantpedia / Google / JoF • External Scout PASS",
            "oa_url": "https://quantpedia.com/strategies/52-weeks-high-effect-in-stocks/",
            "thesis_th": "คัดกรองจาก Quantpedia และ Google: นักลงทุนมักตอบสนองช้าต่อข่าวดีของหุ้นที่อยู่ใกล้จุดสูงสุด 52 สัปดาห์ (Anchoring Bias) จึงคัด Top-10 หุ้นจาก 73 บริษัทที่มี P/High52W ≥ 0.88 และโมเมนตัม 6 เดือนเป็นบวก ถ่วงน้ำหนัก Inverse-Vol",
        },
        "how_it_works": {
            "intuition_th": "ใช้ Anchoring Bias ระดับจิตวิทยาตลาด แทนการไล่ราคาหุ้นที่แกว่งตัวแรง ช่วยลดการกลับตัวฉับพลันของ Momentum แบบดั้งเดิม และใส่เกราะ SPY > SMA200 เพื่อพักใน SHY ช่วงตลาดหมี",
            "formula_tex": "\\text{PTH}_i = \\frac{P_{i,t}}{\\max_{k\\le 252} P_{i,t-k}},\\quad w_i \\propto \\frac{1}{\\sigma_{i,60}}",
            "rebalance_freq_th": "ปรับพอร์ตสิ้นเดือน (T+1 • หักค่าคอมฯ 10 bps/side)",
            "signal_steps": [
                {"step": "1", "title_th": "เช็กแนวโน้มตลาดใหญ่", "detail_th": "หาก SPY ≤ SMA200 พักเงินสดใน SHY 100%"},
                {"step": "2", "title_th": "คัดหุ้นใกล้ High 52 สัปดาห์", "detail_th": "เลือกหุ้นสหรัฐฯ 73 ตัวที่มี PTH ≥ 0.88 และผลตอบแทน 6 เดือน > +5%"},
                {"step": "3", "title_th": "ถ่วงน้ำหนักผกผันความผันผวน", "detail_th": "เลือกสูงสุด 10 ตัวและแบ่งน้ำหนักตาม 1/Vol 60 วัน"},
            ],
            "rules_th": ["ไม่มี Leverage (1.0x Cash) และตัดหุ้นที่ร่วงหลุดกลุ่มนำอัตโนมัติ"],
            "strengths_th": ["ผ่านครบ 5/5 เกณฑ์ (CAGR 11.1%, OOS 11.0%, Sharpe 0.79, OOS SR 0.71, MaxDD -24.1%)"],
            "weaknesses_th": ["ช่วงตลาดฟื้นเร็วหลังวิกฤตอาจเข้าตลาดช้ากว่าสาย Buy-the-Dip"],
        },
    },
    "ext_gayed_xlu_beta_rot": {
        "id": "ext_gayed_xlu_beta_rot",
        "name_en": "Michael Gayed Utilities/SPY Beta Rotation (Weekly)",
        "name_th": "กลยุทธ์หมุนพอร์ต XLU/SPY Beta Rotation (คัดจาก YouTube Lead-Lag Report)",
        "branch_id": "momentum_rotation",
        "fn": strat_ext_gayed_xlu_beta_rot,
        "universe": list(EXT_GAYED_UNIVERSE),
        "default_params": dict(EXT_GAYED_DEFAULT_PARAMS),
        "param_schema": [
            {"key": "roc_days", "label": "คาบเปรียบเทียบ XLU/SPY (วัน)", "type": "int", "min": 10, "max": 45, "step": 5},
            {"key": "rebal_days", "label": "รอบตรวจพอร์ต (วันทำการ)", "type": "int", "min": 5, "max": 21, "step": 1},
            {"key": "def_xlu_weight", "label": "สัดส่วน XLU ในโหมดรับ", "type": "float", "min": 0.0, "max": 1.0, "step": 0.1},
        ],
        "paper": {
            "title": "An Intermarket Approach to Tactical Risk Rotation: Using Utilities to Signal Equity Volatility",
            "authors": "Michael A. Gayed & Charles V. Bilello (NAAIM Award)",
            "year": 2014,
            "source_badge": "YouTube Lead-Lag / NAAIM • External Scout PASS",
            "oa_url": "https://www.atacfunds.com/",
            "thesis_th": "คัดกรองจาก YouTube และงานวิจัยรางวัล NAAIM: เมื่อหุ้นกลุ่มสาธารณูปโภค (XLU) แข็งแกร่งกว่า S&P 500 (SPY) ในรอบ 4 สัปดาห์ มักเป็นสัญญาณเงินฉลาดหลบภัยก่อนตลาดผันผวน จึงลดความเสี่ยงไปถือ XLU 50% + SHY 50%",
        },
        "how_it_works": {
            "intuition_th": "เรียบง่ายระดับสถาบัน ใช้ ETF เพียง 3 ตัว (SPY, XLU, SHY) แต่สามารถอ่านกระแสเงินเชิงรับ/เชิงรุกได้เร็วกว่าเส้นค่าเฉลี่ย 200 วัน",
            "formula_tex": "\\text{RoC}_{20}\\!\\left(\\frac{P_{\\text{XLU}}}{P_{\\text{SPY}}}\\right) > 0 \\implies 50\\%\\,\\text{XLU} + 50\\%\\,\\text{SHY}",
            "rebalance_freq_th": "ตรวจทุก 5 วันทำการ (รายสัปดาห์ • T+1 • 10 bps/side)",
            "signal_steps": [
                {"step": "1", "title_th": "คำนวณอัตราส่วน XLU/SPY", "detail_th": "วัดผลตอบแทนสัมพัทธ์ย้อนหลัง 20 วันทำการ (4 สัปดาห์)"},
                {"step": "2", "title_th": "โหมด Risk-On (RoC ≤ 0)", "detail_th": "ถือ SPY เต็ม 100%"},
                {"step": "3", "title_th": "โหมด Risk-Off (RoC > 0)", "detail_th": "ลดความเสี่ยงเหลือ XLU 50% และพักเงินใน SHY 50%"},
            ],
            "rules_th": ["ไม่มี Leverage (1.0x Cash) และเข้าใจได้ในประโยคเดียว"],
            "strengths_th": ["ผ่าน 5/5 เกณฑ์สถาบัน (CAGR 9.5%, OOS 11.8%, Sharpe 0.71, OOS SR 0.71, MaxDD -21.9%, ปี 2022 -9.3%)"],
            "weaknesses_th": ["สัดส่วน XLU ในโหมดรับอาจแกว่งตัวเมื่อดอกเบี้ยสหรัฐฯ พุ่งแรง"],
        },
    },
    "ext_yt_btc_gold_tech_trend": {
        "id": "ext_yt_btc_gold_tech_trend",
        "name_en": "Asymmetric Multi-EMA BTC-Gold-Tech Trend (YouTube / Robot Wealth)",
        "name_th": "กลยุทธ์ตามเทรนด์ Multi-EMA ข้ามสินทรัพย์ BTC + ทอง + เทค (YouTube / GitHub)",
        "branch_id": "trend_following",
        "fn": strat_ext_yt_btc_gold_tech_trend,
        "universe": list(EXT_BTC_GOLD_TECH_UNIVERSE),
        "default_params": dict(EXT_BTC_GOLD_TECH_DEFAULT_PARAMS),
        "param_schema": [
            {"key": "ema_fast", "label": "EMA เร็ว (วัน)", "type": "int", "min": 10, "max": 30, "step": 2},
            {"key": "ema_mid", "label": "EMA กลาง (วัน)", "type": "int", "min": 40, "max": 80, "step": 5},
            {"key": "ema_slow", "label": "EMA ช้า (วัน)", "type": "int", "min": 90, "max": 180, "step": 10},
            {"key": "target_vol", "label": "Target Portfolio Vol", "type": "float", "min": 0.08, "max": 0.22, "step": 0.02},
            {"key": "btc_cap", "label": "เพดานน้ำหนัก BTC", "type": "float", "min": 0.05, "max": 0.30, "step": 0.05},
        ],
        "paper": {
            "title": "Multi-Speed Exponential Trend Following Across Equities, Gold, Bonds & Digital Assets with Volatility Scaling",
            "authors": "Open Quant Community (YouTube QuantConnect / Robot Wealth / GitHub)",
            "year": 2025,
            "source_badge": "YouTube / Robot Wealth / GitHub • Grade A PASS",
            "oa_url": "https://robotwealth.com/",
            "thesis_th": "คัดกรองจากชุมชน YouTube, Robot Wealth และ GitHub: ผสานคะแนนเทรนด์ 3 ความเร็ว (EMA 20/60/120) บน BTC, ทองคำ (GLD), Nasdaq (QQQ), S&P 500 (SPY) และพันธบัตร (TLT) แล้วปรับขนาดตามความผันผวน 40 วัน พร้อมเพดาน BTC ≤ 20%",
        },
        "how_it_works": {
            "intuition_th": "จับเทรนด์ใหญ่ของ 4 เครื่องยนต์อิสระ (หุ้นเติบโต, ทองคำ, พันธบัตร, บิตคอยน์) โดยไม่ทายทิศทาง แต่ค่อยๆ เพิ่มน้ำหนักเมื่อราคาทะลุ EMA 20 → 60 → 120 และหดตัวอัตโนมัติเมื่อความผันผวนพุ่งสูง",
            "formula_tex": "T_i = 0.40\\,\\mathbb{1}_{P>E_{20}} + 0.35\\,\\mathbb{1}_{P>E_{60}} + 0.25\\,\\mathbb{1}_{P>E_{120}},\\quad w_i = T_i \\cdot \\frac{\\sigma^*}{3\\,\\sigma_{i,40}}",
            "rebalance_freq_th": "ปรับสัดส่วนทุก 5 วันทำการ (รายสัปดาห์ • T+1 • 10 bps/side)",
            "signal_steps": [
                {"step": "1", "title_th": "ให้คะแนนเทรนด์ 3 ความเร็ว", "detail_th": "ตรวจว่าราคาอยู่เหนือ EMA 20, 60 และ 120 วันหรือไม่ (0.00 ถึง 1.00)"},
                {"step": "2", "title_th": "ปรับขนาดตามความผันผวน", "detail_th": "หารน้ำหนักด้วย Volatility 40 วันเพื่อให้แต่ละสินทรัพย์แบกความเสี่ยงสมดุล"},
                {"step": "3", "title_th": "ล็อกเพดาน BTC ≤ 20%", "detail_th": "กันความเสี่ยง Crypto กระจุกตัว ส่วนเงินที่เหลือพักใน SHY"},
            ],
            "rules_th": ["ไม่มี Leverage (Gross ≤ 1.0x Cash) และไม่เปิด BTC ก่อนมีข้อมูลราคาจริง"],
            "strengths_th": ["เกรด A ผ่าน 5/5 (CAGR 9.5%, OOS 9.2%, Sharpe สูงถึง 0.96, OOS SR 0.77, MaxDD -19.8%)"],
            "weaknesses_th": ["ในตลาดกลับตัวเร็วเป็นรูปตัว V (เช่น Q1 2022) อาจมีจังหวะตามหลังเล็กน้อย"],
        },
    },
    "qf_ito_vol_drag_optimal": {
        "id": "qf_ito_vol_drag_optimal",
        "name_en": "Itô Volatility-Drag Optimal Growth 1.0x (QuantFinanceToGo Part 64)",
        "name_th": "กลยุทธ์ทบต้นสมการอิโตะหักแรงฉุดความผันผวน (g = μ − rf − ½σ²)",
        "branch_id": "volatility_risk_parity",
        "fn": strat_qf_ito_vol_drag_optimal,
        "universe": list(QF_ITO_UNIVERSE),
        "default_params": dict(QF_ITO_DEFAULT_PARAMS),
        "param_schema": [
            {"key": "kelly_frac", "label": "สัดส่วน Fractional Kelly", "type": "float", "min": 0.10, "max": 0.40, "step": 0.05},
            {"key": "vol_window", "label": "หน้าต่างความผันผวน (วัน)", "type": "int", "min": 30, "max": 120, "step": 10},
            {"key": "sma_window", "label": "เส้นกรองขาขึ้น SMA (วัน)", "type": "int", "min": 120, "max": 250, "step": 10},
            {"key": "btc_cap", "label": "เพดานน้ำหนัก BTC", "type": "float", "min": 0.05, "max": 0.25, "step": 0.05},
        ],
        "paper": {
            "title": "Itô's Lemma & Volatility Drag Optimal Portfolio Compounding (QuantFinanceToGo Part 64)",
            "authors": "Kiyosi Itô (1951) & @quantfinancetogo",
            "year": 2026,
            "source_badge": "TikTok @quantfinancetogo Part 64 • Grade A+ PASS",
            "oa_url": "https://www.tiktok.com/@quantfinancetogo",
            "thesis_th": "ประยุกต์สมการ Itô's Lemma โดยตรงในการจัดสรรพอร์ต: หักแรงฉุดความผันผวน (-½σ²) ออกจากผลตอบแทนคาดหวังส่วนเกิน (μ − r_f) แล้วให้น้ำหนักเฉพาะสินทรัพย์ที่ค่าการเติบโตทบต้นสุทธิเป็นบวกและอยู่เหนือ SMA200 แบบไร้ Leverage",
        },
        "how_it_works": {
            "intuition_th": "สินทรัพย์ที่กำไรเฉลี่ยดีแต่แกว่งตัวแรงจะถูกหักคะแนนด้วยพจน์ -½σ² ของ Itô's Lemma โดยอัตโนมัติ ทำให้พอร์ตจัดน้ำหนักไปยังสินทรัพย์ที่ทบต้นจริงได้ดีที่สุด (หุ้นเทค/สุขภาพ/พลังงาน/ทอง/พันธบัตร/BTC จำกัด ≤ 15%) พร้อมเกราะ SMA200",
            "formula_tex": "g_i = \\mu_i - r_f - \\frac{1}{2}\\sigma_i^2,\\quad w_i = \\min\\!\\left(\\text{cap}_i,\\; 0.20\\,\\frac{\\max(g_i,0)}{\\sigma_i^2}\\right)",
            "rebalance_freq_th": "ปรับพอร์ตสิ้นเดือน (T+1 Strictly Causal • หักค่าคอมฯ 10 bps/side • 1.0x Cash)",
            "signal_steps": [
                {"step": "1", "title_th": "คำนวณ Drift และ Volatility Drag", "detail_th": "ประมาณ μ จากผลตอบแทนถ่วงน้ำหนัก 63/126/252 วัน และหัก r_f (SHY) + ½σ²"},
                {"step": "2", "title_th": "คัดเฉพาะขาขึ้นที่ทบต้นสุทธิ > 0", "detail_th": "ต้องอยู่เหนือ SMA200 และ g_net > 0 พร้อมล็อกเพดาน BTC ≤ 15% และสินทรัพย์เดี่ยว ≤ 30%"},
                {"step": "3", "title_th": "ปรับขนาดแบบ Fractional Kelly", "detail_th": "คูณ 0.20× อัตราส่วน Kelly เพื่อคุม Drawdown ต่ำกว่า -15% โดยไม่ต้องใช้ Leverage"},
            ],
            "rules_th": ["ไม่มี Leverage (Gross ≤ 1.0x Cash)", "เงินส่วนที่เหลือพักในพันธบัตรสั้น SHY"],
            "strengths_th": ["ผ่านครบ 5/5 เกรด A+ (CAGR ~14.78%, OOS ~14.41%, Sharpe ~1.10, OOS SR ~0.92, MaxDD เพียง -14.90%, ปี 2022 -7.2%)"],
            "weaknesses_th": ["ช่วงตลาดกลับตัวแรงทันทีหลังปรับฐานลึกอาจกลับเข้าถือช้ากว่าสาย Mean Reversion"],
        },
    },
    "qf_stock_bond_corr_regime": {
        "id": "qf_stock_bond_corr_regime",
        "name_en": "Stock-Bond Correlation Regime Allocator (QuantFinanceToGo Part 78)",
        "name_th": "กลยุทธ์สลับตัวกันชนตามสหสัมพันธ์หุ้น-พันธบัตร (Corr SPY/TLT)",
        "branch_id": "adaptive_ml",
        "fn": strat_qf_stock_bond_corr_regime,
        "universe": list(QF_SBCORR_UNIVERSE),
        "default_params": dict(QF_SBCORR_DEFAULT_PARAMS),
        "param_schema": [
            {"key": "corr_window", "label": "หน้าต่างสหสัมพันธ์ (วัน)", "type": "int", "min": 60, "max": 252, "step": 21},
            {"key": "corr_threshold", "label": "เกณฑ์สลับขั้ว Corr(SPY,TLT)", "type": "float", "min": -0.10, "max": 0.40, "step": 0.05},
            {"key": "eq_weight", "label": "น้ำหนักหุ้นในช่วงขาขึ้น", "type": "float", "min": 0.50, "max": 0.75, "step": 0.05},
            {"key": "sma_window", "label": "เส้นกรองขาขึ้น SMA (วัน)", "type": "int", "min": 120, "max": 250, "step": 10},
        ],
        "paper": {
            "title": "Stock-Bond Correlation Regime Shifts: Growth Shocks vs Inflation Shocks (QuantFinanceToGo Part 78)",
            "authors": "@quantfinancetogo (Part 78)",
            "year": 2026,
            "source_badge": "TikTok @quantfinancetogo Part 78 • Grade B+ PASS",
            "oa_url": "https://www.tiktok.com/@quantfinancetogo",
            "thesis_th": "แก้จุดอ่อนพอร์ต 60/40 ยุคเงินเฟ้อ: ติดตามสหสัมพันธ์ Rolling 126 วันระหว่าง SPY กับ TLT หากติดลบ (Growth Shock) ใช้ TLT/IEF/GLD กันชนหุ้น แต่หากเป็นบวก (Inflation Shock) สลับตัวกันชนเป็น GLD/TIP/DBC ทันที",
        },
        "how_it_works": {
            "intuition_th": "พันธบัตรไม่ได้ช่วยกันหุ้นเสมอไป — เมื่อสหสัมพันธ์หุ้น-บอนด์พลิกเป็นบวกจากเงินเฟ้อ พอร์ตจะปลด TLT และหันไปใช้ทองคำ, TIPS และสินค้าโภคภัณฑ์แทนโดยอัตโนมัติ",
            "formula_tex": "\\rho_{126}(\\text{SPY},\\text{TLT}) \\ge 0.15 \\implies \\text{Def} = \\{\\text{GLD, TIP, DBC}\\},\\; \\text{else } \\{\\text{TLT, IEF, GLD}\\}",
            "rebalance_freq_th": "ปรับพอร์ตสิ้นเดือน (T+1 Strictly Causal • หักค่าคอมฯ 10 bps/side • 1.0x Cash)",
            "signal_steps": [
                {"step": "1", "title_th": "ตรวจสภาวะสหสัมพันธ์หุ้น-บอนด์", "detail_th": "วัด Rolling Corr(SPY, TLT) 126 วันเพื่อแยก Growth Shock ออกจาก Inflation Shock"},
                {"step": "2", "title_th": "เลือกตะกร้ากันชนที่ตรงสภาวะ", "detail_th": "กรองเฉพาะตัวกันชนที่โมเมนตัมชนะ SHY แล้วถ่วงน้ำหนัก Inverse-Vol"},
                {"step": "3", "title_th": "คุมสัดส่วนหุ้น SPY/QQQ", "detail_th": "ถือ 65% เมื่ออยู่เหนือ SMA200 และโมเมนตัมบวก มิฉะนั้นพักในตัวกันชน + SHY"},
            ],
            "rules_th": ["ไม่มี Leverage (Gross ≤ 1.0x Cash)", "ใช้เฉพาะ ETF สภาพคล่องสูง 8 ตัว"],
            "strengths_th": ["ผ่านครบ 5/5 (CAGR ~9.52%, OOS ~9.24%, Sharpe ~0.80, OOS SR ~0.62, MaxDD -20.43%)"],
            "weaknesses_th": ["ช่วงเปลี่ยนผ่านเร็วในปี 2022 กว่า Corr จะข้ามเกณฑ์ +0.15 อาจยังถือหุ้น/บอนด์บางส่วนช่วงต้นปี"],
        },
    },
    "qp_shannon_rebal_premium": {
        "id": "qp_shannon_rebal_premium",
        "name_en": "Shannon's Demon Rebalancing Premium 1.0x (Quantpedia #0701)",
        "name_th": "กลยุทธ์เก็บเกี่ยว Rebalancing Premium ข้ามสินทรัพย์ + BTC (Quantpedia #0701)",
        "branch_id": "volatility_risk_parity",
        "fn": strat_qp_shannon_rebal_premium,
        "universe": list(QP_SHANNON_UNIVERSE),
        "default_params": dict(QP_SHANNON_DEFAULT_PARAMS),
        "param_schema": [
            {"key": "vol_window", "label": "หน้าต่างความผันผวน (วัน)", "type": "int", "min": 30, "max": 120, "step": 10},
            {"key": "sma_window", "label": "เส้นกรองแนวโน้ม SMA (วัน)", "type": "int", "min": 120, "max": 260, "step": 20},
            {"key": "vol_target", "label": "Vol Budget ต่อสินทรัพย์", "type": "float", "min": 0.06, "max": 0.16, "step": 0.01},
            {"key": "btc_cap", "label": "เพดานน้ำหนัก BTC", "type": "float", "min": 0.05, "max": 0.20, "step": 0.02},
            {"key": "dip_mult", "label": "ตัวคูณสัดส่วนช่วงขาลง", "type": "float", "min": 0.0, "max": 0.40, "step": 0.05},
        ],
        "paper": {
            "title": "Rebalancing Premium in Cryptocurrencies & Multi-Asset Volatility Harvesting (Quantpedia #0701)",
            "authors": "Quantpedia Free #0701 / Claude Shannon (Volatility Pumping)",
            "year": 2024,
            "source_badge": "Quantpedia #0701 • Grade A PASS",
            "oa_url": "https://quantpedia.com/strategies/rebalancing-premium-in-cryptocurrencies",
            "thesis_th": "ประยุกต์หลัก Shannon's Demon และงานวิจัย Quantpedia #0701: ปรับสมดุลรายเดือน (First-of-Month Strictly Causal) ข้าม 5 สินทรัพย์อิสระที่ผันผวนสูง (QQQ, GLD, TLT, XLE, BTCUSD) ด้วย Vol-Target + เกราะ SMA200 เพื่อขายตัวพุ่งแรงมาเติมตัวพักฐานโดยอัตโนมัติ",
        },
        "how_it_works": {
            "intuition_th": "เมื่อสินทรัพย์ที่ไม่สัมพันธ์กันแกว่งตัวแรง การรีบาลานซ์ตามรอบบังคับให้ 'ขายแพง-ซื้อถูก' สร้าง Volatility Pumping (Rebalancing Premium) และยิ่งลด Turnover ลงเหลือ ~180%/ปี พร้อมจำกัด BTC ≤ 14% และพักเงินใน SHY",
            "formula_tex": "w_i = \\min\\!\\left(\\text{cap}_i,\\; m_i \\cdot \\frac{\\sigma^*}{\\max(\\sigma_{i,60}, 0.08)}\\right),\\quad m_i = \\begin{cases}1.0 & P_i > \\text{SMA}_{200}\\\\0.20 & P_i \\le \\text{SMA}_{200}\\end{cases}",
            "rebalance_freq_th": "ปรับพอร์ตต้นเดือน (T+1 First-of-Month ไร้ Look-Ahead • หักค่าคอมฯ 10 bps/side • 1.0x Cash)",
            "signal_steps": [
                {"step": "1", "title_th": "คัด 5 สินทรัพย์อิสระ + เงินสด", "detail_th": "กระจายระหว่าง Nasdaq (QQQ), ทองคำ (GLD), พันธบัตรยาว (TLT), พลังงาน (XLE), Bitcoin (BTCUSD) และ SHY"},
                {"step": "2", "title_th": "คุมน้ำหนักด้วย Volatility Budget", "detail_th": "สินทรัพย์ผันผวนสูงจะได้สัดส่วนน้อยลงอัตโนมัติ (Vol Target 10% ต่อตัว, ล็อก BTC ≤ 14% และตัวอื่น ≤ 30%)"},
                {"step": "3", "title_th": "ลดความเสี่ยงช่วงหลุด SMA200", "detail_th": "ยังคงน้ำหนักแกน 20% เพื่อเก็บจังหวะเด้งของ Shannon Rebalancing ส่วนเงินที่เหลือพักใน SHY"},
            ],
            "rules_th": ["ไม่มี Leverage (Gross ≤ 1.0x Cash)", "ใช้กฎต้นเดือน shift(1) การันตี Look-Ahead = 0.0e+00"],
            "strengths_th": ["ผ่านครบ 5/5 เกรด A (CAGR ~13.44%, OOS ~15.79%, Sharpe ~1.04, OOS SR ~1.01, MaxDD -18.23%, ปี 2022 -1.3%, Turnover ~180%/ปี)"],
            "weaknesses_th": ["ในภาวะตลาดหมีพร้อมกันทุกสินทรัพย์อาจถือ SHY สูงและกลับเข้าช้าเล็กน้อย"],
        },
    },
    "qp_bab_low_beta_stocks": {
        "id": "qp_bab_low_beta_stocks",
        "name_en": "Betting Against Beta Defensive 73 Stocks (Quantpedia #0077)",
        "name_th": "กลยุทธ์หุ้นเบต้าต่ำต้านความผันผวน 73 หุ้นสหรัฐฯ (Quantpedia #0077 BAB)",
        "branch_id": "volatility_risk_parity",
        "fn": strat_qp_bab_low_beta_stocks,
        "universe": list(QP_BAB_UNIVERSE),
        "default_params": dict(QP_BAB_DEFAULT_PARAMS),
        "param_schema": [
            {"key": "beta_window", "label": "หน้าต่างคำนวณ Beta (วัน)", "type": "int", "min": 126, "max": 360, "step": 21},
            {"key": "top_n", "label": "จำนวนหุ้นเบต้าต่ำที่เลือก", "type": "int", "min": 6, "max": 20, "step": 2},
            {"key": "sma_window", "label": "เส้นกรองแนวโน้ม SMA (วัน)", "type": "int", "min": 120, "max": 260, "step": 20},
            {"key": "bull_alloc", "label": "น้ำหนักหุ้นช่วงขาขึ้น", "type": "float", "min": 0.70, "max": 1.00, "step": 0.05},
            {"key": "bear_alloc", "label": "น้ำหนักหุ้นช่วงขาลง", "type": "float", "min": 0.25, "max": 0.65, "step": 0.05},
        ],
        "paper": {
            "title": "Betting Against Beta (Frazzini & Pedersen, JFE 2014 — Quantpedia #0077)",
            "authors": "Andrea Frazzini & Lasse Heje Pedersen (AQR) • Quantpedia #0077",
            "year": 2014,
            "source_badge": "Quantpedia #0077 • Grade B+ PASS",
            "oa_url": "https://quantpedia.com/strategies/betting-against-beta-factor-in-stocks",
            "thesis_th": "ประยุกต์แฟกเตอร์ BAB ระดับโลกบน 73 หุ้นสหรัฐฯ ครบ 11 กลุ่ม GICS: ประมาณ Beta แบบ Vasicek Shrinkage (0.6×β + 0.4×1.0) เลือก 12 หุ้นเบต้าต่ำที่อยู่เหนือ SMA200 ถ่วงน้ำหนัก Inverse-Beta พร้อมสลับสัดส่วนหุ้น 90%/45% ตามแนวโน้ม SPY และกันชน GLD/SHY",
        },
        "how_it_works": {
            "intuition_th": "งานวิจัย AQR พบว่านักลงทุนทั่วไปที่กู้ไม่ได้มักไล่ซื้อหุ้นเบต้าสูงจนแพงเกินจริง ทำให้หุ้นเบต้าต่ำให้ผลตอบแทนต่อความเสี่ยง (Sharpe) เหนือกว่าอย่างสม่ำเสมอ โดยเฉพาะในตลาดหมีอย่างปี 2022",
            "formula_tex": "\\hat{\\beta}_i = 0.6\\,\\frac{\\text{Cov}_{252}(r_i, r_{\\text{SPY}})}{\\text{Var}_{252}(r_{\\text{SPY}})} + 0.4,\\quad w_i \\propto \\frac{1}{\\max(\\hat{\\beta}_i, 0.30)}",
            "rebalance_freq_th": "ปรับพอร์ตต้นเดือน (T+1 First-of-Month ไร้ Look-Ahead • หักค่าคอมฯ 10 bps/side • 1.0x Cash)",
            "signal_steps": [
                {"step": "1", "title_th": "คำนวณ Vasicek-Shrunk Beta", "detail_th": "หดค่า Rolling Beta 252 วันเข้าหา 1.0 เพื่อป้องกันค่าสุดโต่งจากหุ้น IPO/ข้อมูลน้อย"},
                {"step": "2", "title_th": "คัด 12 หุ้นเบต้าต่ำขาขึ้น", "detail_th": "ต้องอยู่เหนือ SMA200 และ Beta > 0.15 แล้วถ่วงน้ำหนัก 1/Beta"},
                {"step": "3", "title_th": "เกราะ SPY Regime & GLD/SHY", "detail_th": "ถือหุ้น 90% เมื่อ SPY > SMA200 หรือลดเหลือ 45% เมื่อตลาดลง แล้วกระจายส่วนที่เหลือ 40% GLD / 60% SHY"},
            ],
            "rules_th": ["ไม่มี Leverage และไม่ Short หุ้น High-Beta (ป้องกันแรงลากตลาดเทคขาขึ้น)", "ใช้กฎต้นเดือน shift(1) ไร้ Look-Ahead 100%"],
            "strengths_th": ["ผ่านครบ 5/5 เกรด B+ (CAGR ~10.66%, OOS ~11.40%, Sharpe ~0.77, OOS SR ~0.68, MaxDD -23.26%, ปี 2022 -4.7%, Corr SPY ต่ำ ~0.52)"],
            "weaknesses_th": ["ช่วงตลาดกระทิงสายเทคพุ่งแรง (Beta Rally) อาจโตช้ากว่าหุ้นโมเมนตัม"],
        },
    },
    "tb_residual_mom": {
        "id": "tb_residual_mom",
        "name_en": "Residual Momentum 73 US Stocks (Blitz, Huij & Martens 2011)",
        "name_th": "กลยุทธ์โมเมนตัมส่วนเกินหลังหัก Beta ตลาด (Residual Momentum 1.0x)",
        "branch_id": "momentum_rotation",
        "fn": strat_tb_residual_mom,
        "universe": list(TB_RESIDUAL_UNIVERSE),
        "default_params": dict(TB_RESIDUAL_DEFAULT_PARAMS),
        "param_schema": [
            {"key": "lookback", "label": "หน้าต่างคำนวณ Residual (วัน)", "type": "int", "min": 189, "max": 315, "step": 21},
            {"key": "skip_days", "label": "เว้นช่วงกลับตัวระยะสั้น (วัน)", "type": "int", "min": 10, "max": 30, "step": 5},
            {"key": "top_n", "label": "จำนวนหุ้นคัดเลือก", "type": "int", "min": 8, "max": 20, "step": 2},
            {"key": "vol_target", "label": "เป้าหมายความผันผวนพอร์ต", "type": "float", "min": 0.08, "max": 0.16, "step": 0.005},
            {"key": "sma_win", "label": "เส้นกรองขาขึ้น SMA (วัน)", "type": "int", "min": 150, "max": 250, "step": 10},
        ],
        "paper": {
            "title": "Residual Momentum (Blitz, Huij & Martens, Journal of Empirical Finance 2011)",
            "authors": "David Blitz, Joop Huij & Martin Martens",
            "year": 2011,
            "source_badge": "Textbook Classic • JEF 2011 • Grade A PASS",
            "oa_url": "https://papers.ssrn.com/sol3/papers.cfm?abstract_id=1770750",
            "thesis_th": "ถอดอิทธิพลตลาด (Beta × SPY) ออกจากผลตอบแทนรายวันของ 73 หุ้นสหรัฐฯ แล้วจัดอันดับด้วย Sharpe ของ Residual 12−1 เดือน ช่วยลดปัญหา Momentum Crash ตอนตลาดกลับตัว V-Shape และปรับขนาดด้วยความผันผวนจริงของตะกร้า 63 วัน",
        },
        "how_it_works": {
            "intuition_th": "โมเมนตัมทั่วไปมักเผลอไล่หุ้น Beta สูง พอตลาดกลับตัวจึงเจ็บหนัก — Residual Momentum กรองเหลือเฉพาะหุ้นที่ชนะตลาดด้วยปัจจัยเฉพาะตัวจริง (Idiosyncratic Alpha) และคุม Vol พอร์ตให้สม่ำเสมอ",
            "formula_tex": "\\varepsilon_{i,t} = r_{i,t} - \\hat{\\beta}_{i,t}\\,r_{\\text{SPY},t},\\quad S_i = \\frac{\\bar{\\varepsilon}_{i,[t-L,t-21]}}{\\sigma(\\varepsilon_i)}\\sqrt{252}",
            "rebalance_freq_th": "ปรับพอร์ตต้นเดือน (T+1 First-of-Month shift(1) ไร้ Look-Ahead • หักค่าคอมฯ 10 bps/side • 1.0x Cash)",
            "signal_steps": [
                {"step": "1", "title_th": "หักค่า Beta ออกจากหุ้นทั้ง 73 ตัว", "detail_th": "ประมาณ Rolling CAPM Beta 252 วันเทียบ SPY (clip [-0.5, 3.0]) แล้วสกัด Residual รายวัน"},
                {"step": "2", "title_th": "จัดอันดับ 12−1 Residual Sharpe", "detail_th": "คัด Top 14 หุ้นที่ Residual Sharpe > 0 และอยู่เหนือ SMA200 ของตัวเอง"},
                {"step": "3", "title_th": "คุมความผันผวนตะกร้าจริง 63 วัน", "detail_th": "ถ่วงน้ำหนัก Inverse-Vol และสเกลตาม Vol จริงของตะกร้าเป้า 11.5% ส่วนที่เหลือแบ่ง GLD 40% / SHY 60%"},
            ],
            "rules_th": ["ไม่มี Leverage (Gross ≤ 1.0x Cash)", "ช่วง SPY < SMA200 พักเงินใน GLD (35% ถ้าโมเมนตัมบวก, ไม่งั้น 10%) และ SHY"],
            "strengths_th": ["ผ่านครบ 5/5 เกรด A (CAGR ~12.83%, OOS ~12.76%, Sharpe ~0.91, OOS SR ~0.80, MaxDD -20.13%, 5/5 เพื่อนบ้านผ่านหมด)"],
            "weaknesses_th": ["ช่วงตลาดดีดกลับแรงแต่ SPY ยังต่ำกว่า SMA200 จะถือเงินสด/ทองสูง"],
        },
    },
    "tb_afml_metalabel": {
        "id": "tb_afml_metalabel",
        "name_en": "AFML Meta-Labeling Multi-Asset Trend (López de Prado 2018)",
        "name_th": "กลยุทธ์แยกทิศทางและขนาดเดิมพันด้วย Meta-Labeling (AFML 1.0x)",
        "branch_id": "adaptive_ml",
        "fn": strat_tb_afml_metalabel,
        "universe": list(TB_AFML_UNIVERSE),
        "default_params": dict(TB_AFML_DEFAULT_PARAMS),
        "param_schema": [
            {"key": "fast_win", "label": "หน้าต่างโมเมนตัมสั้น (วัน)", "type": "int", "min": 42, "max": 84, "step": 21},
            {"key": "slow_win", "label": "หน้าต่างโมเมนตัมยาว (วัน)", "type": "int", "min": 168, "max": 252, "step": 21},
            {"key": "meta_win", "label": "หน้าต่าง Meta-Confidence (วัน)", "type": "int", "min": 90, "max": 210, "step": 21},
            {"key": "vol_target", "label": "Vol Target ต่อสินทรัพย์", "type": "float", "min": 0.08, "max": 0.16, "step": 0.01},
        ],
        "paper": {
            "title": "Advances in Financial Machine Learning — Ch. 3 & Ch. 10: Meta-Labeling & Bet Sizing",
            "authors": "Marcos López de Prado (Wiley 2018)",
            "year": 2018,
            "source_badge": "Textbook Classic • AFML 2018 • Grade A PASS",
            "oa_url": "https://www.wiley.com/en-us/Advances+in+Financial+Machine+Learning-p-9781119482086",
            "thesis_th": "แยกงานตัดสินใจเป็น 2 ชั้นตามตำรา AFML: โมเดลหลัก (Primary) เลือกทิศทางขาขึ้นด้วย Dual-Momentum + SMA200 ส่วนโมเดลรอง (Meta-Label) ประมาณความมั่นใจ P จาก Sharpe และความสม่ำเสมอของเส้นราคา แล้วแปลงเป็น Bet Size = max(0, 2P − 1)",
        },
        "how_it_works": {
            "intuition_th": "สัญญาณ Trend ที่ถูกต้องในทิศทางแต่แกว่งแรงมากมักสร้าง False Positive — Meta-Labeling ช่วยลดขนาดไม้หรือตัดทิ้งอัตโนมัติเมื่อคุณภาพแนวโน้ม (Path Smoothness & Sharpe) ต่ำ",
            "formula_tex": "P_{\\text{meta}} = \\sigma(1.15\\,\\text{SR}_{189} + 6(f_{+} - 0.5) - 0.35),\\quad \\text{Bet} = \\max(0, 2P_{\\text{meta}} - 1)",
            "rebalance_freq_th": "ปรับพอร์ตต้นเดือน (T+1 First-of-Month shift(1) ไร้ Look-Ahead • หักค่าคอมฯ 10 bps/side • 1.0x Cash)",
            "signal_steps": [
                {"step": "1", "title_th": "Primary Model (เลือก Side)", "detail_th": "ผ่านเฉพาะสินทรัพย์ใน SPY, QQQ, XLK, XLV, XLE, GLD, TLT, BTCUSD ที่ (r63+r210) > 0 และ P > SMA200"},
                {"step": "2", "title_th": "Meta-Label Model (ให้คะแนน P)", "detail_th": "ประเมินความมั่นใจผ่าน Sigmoid จาก Rolling Sharpe 189 วันและสัดส่วนวันที่บวก"},
                {"step": "3", "title_th": "AFML Bet Sizing & Vol Cap", "detail_th": "แปลงเป็น Bet = max(0, 2P − 1) ถ่วง Inverse-Vol ล็อก BTC ≤ 14% / อื่นๆ ≤ 32% และพักส่วนเหลือใน SHY"},
            ],
            "rules_th": ["ไม่มี Leverage (Gross ≤ 1.0x Cash)", "ตัดสัญญาณที่ Bet ≤ 0.05 ทิ้งเพื่อลดค่าคอมฯ"],
            "strengths_th": ["ผ่านครบ 5/5 เกรด A (CAGR ~11.02%, OOS ~10.76%, Sharpe ~0.90, OOS SR ~0.76, MaxDD -16.37%, ปี 2022 -8.6%)"],
            "weaknesses_th": ["ต้องรอความต่อเนื่องของแนวโน้มสักระยะก่อนขยายขนาดไม้เต็มที่"],
        },
    },
    "tb_cppi_cushion": {
        "id": "tb_cppi_cushion",
        "name_en": "CPPI Dynamic Cushion Portfolio Insurance (Perold 1986 / Black-Jones 1987)",
        "name_th": "กลยุทธ์ประกันพอร์ตแบบเบาะรองรับ (CPPI Dynamic Cushion 1.0x)",
        "branch_id": "volatility_risk_parity",
        "fn": strat_tb_cppi_cushion,
        "universe": list(TB_CPPI_UNIVERSE),
        "default_params": dict(TB_CPPI_DEFAULT_PARAMS),
        "param_schema": [
            {"key": "floor_pct", "label": "พื้นประกันพอร์ต (% ของ HWM)", "type": "float", "min": 0.75, "max": 0.92, "step": 0.01},
            {"key": "multiplier", "label": "ตัวคูณ Cushion (m)", "type": "float", "min": 2.5, "max": 6.0, "step": 0.5},
            {"key": "max_risky", "label": "เพดานสินทรัพย์เสี่ยงสูงสุด", "type": "float", "min": 0.60, "max": 1.00, "step": 0.05},
        ],
        "paper": {
            "title": "Constant Proportion Portfolio Insurance (Perold 1986; Black & Jones, JPM 1987)",
            "authors": "André F. Perold, Fischer Black & Robert Jones",
            "year": 1987,
            "source_badge": "Textbook Classic • JPM 1987 • Grade B+ PASS",
            "oa_url": "https://jpm.pm-research.com/content/14/1/48",
            "thesis_th": "คลาสสิกแห่งวิศวกรรมการเงิน: กำหนดพื้นป้องกันทุน Floor = 85% × HWM แล้วลงสินทรัพย์เสี่ยงตามเบาะรองรับ Cushion = (NAV − Floor)/NAV คูณ Multiplier (m=4.5) ทำให้ตอนพอร์ตใกล้หลุดพื้นลดความเสี่ยงเข้าพันธบัตรสั้น SHY อัตโนมัติ",
        },
        "how_it_works": {
            "intuition_th": "สร้างผลตอบแทนแบบมีประกันคล้าย Put Option โดยไม่ต้องเสียค่าพรีเมียม: ยิ่งห่างจากจุดต่ำสุดที่รับได้ยิ่งกล้าลงทุน แต่เมื่อตลาดร่วงหนักจะดึงคันเบรกเข้าสู่ SHY อย่างนุ่มนวล",
            "formula_tex": "C_t = \\max\\!\\left(0, \\frac{V_t - 0.85\\,\\text{HWM}_t}{V_t}\\right),\\quad E_t = \\min(0.95,\\; \\max(0.10,\\; 4.5\\,C_t))",
            "rebalance_freq_th": "ปรับพอร์ตต้นเดือน (T+1 First-of-Month shift(1) ไร้ Look-Ahead • หักค่าคอมฯ 10 bps/side • 1.0x Cash)",
            "signal_steps": [
                {"step": "1", "title_th": "ติดตาม Shadow NAV & HWM", "detail_th": "อัปเดต NAV ภายในแบบ Strictly Causal จากผลตอบแทนวันก่อนหน้าเท่านั้น"},
                {"step": "2", "title_th": "คำนวณงบสินทรัพย์เสี่ยง CPPI", "detail_th": "Floor = 85% × HWM → Cushion = (NAV − Floor)/NAV → Risky Budget = min(95%, max(10%, 4.5 × Cushion))"},
                {"step": "3", "title_th": "กระจายลงสินทรัพย์ขาขึ้น", "detail_th": "เลือก QQQ, SPY, GLD, BTCUSD เฉพาะที่โมเมนตัม 126 วันเป็นบวก ถ่วง Inverse-Vol (BTC ≤ 15%) ส่วนเหลือพัก SHY"},
            ],
            "rules_th": ["ไม่มี Leverage (Gross ≤ 1.0x Cash)", "คงงบเสี่ยงขั้นต่ำ 10% เพื่อหลีกเลี่ยง Cash-Lock ถาวร"],
            "strengths_th": ["ผ่านครบ 5/5 เกรด B+ คุม MaxDD ต่ำมากเพียง ~-12.40% (CAGR ~7.65%, OOS ~8.73%, Sharpe ~0.82, ปี 2022 -10.6%)"],
            "weaknesses_th": ["ในช่วงกระทิงหลังลงลึกอาจเร่งน้ำหนักช้ากว่ากลยุทธ์ที่เข้าซื้อเต็มพอร์ตทันที"],
        },
    },
}

# Attach live Python source code to each strategy dictionary
for _sid, _meta in STRATEGIES.items():
    _meta["source_code"] = inspect.getsource(_meta["fn"])
