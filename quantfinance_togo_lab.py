"""QuantFinanceToGo Lab (Inspired by @quantfinancetogo TikTok Series Parts 62–92).

Implements:
- 2 strictly causal (T+1, 0.0 look-ahead, 10 bps/side, 1.0x cash) 5/5 PASS strategies:
  1. qf_ito_vol_drag_optimal (Part 64 — Itô's Lemma Volatility-Drag Optimal Growth)
  2. qf_stock_bond_corr_regime (Part 78 — Stock-Bond Correlation Regime Allocator)
- 6 live quantitative diagnostics for System 7 (#cockpit-qf-panel):
  1. Part 78: Stock-Bond Correlation Regime (63d/126d/252d rolling curve)
  2. Part 86 + 71: Portfolio Beta Hedger & Pure Jensen's Alpha (via cockpit_pure)
  3. Part 66: Mandelbrot Hurst Exponent Radar (9 core assets)
  4. Part 64 + 68/69: Itô Leverage Curve & Merton Jump-Diffusion Fat-Tail Crash Audit
  5. Part 74/75/79/62/63: Fixed-Income Yield Curve, Fisher Real Rate, Credit PD & Bond Convexity
  6. Part 92: Santa Claus Rally Data-Snooping Audit (SPY & QQQ Full + OOS)
"""

from __future__ import annotations

import math
from typing import Any, Optional

import numpy as np
import pandas as pd

import cockpit_pure
import external_feeds
from metrics import sanitize_json

# ------------------------------------------------------------------------------
# Universes & Default Parameters (2 Promoted Strategies)
# ------------------------------------------------------------------------------
QF_ITO_UNIVERSE = ["SPY", "QQQ", "GLD", "TLT", "IEF", "XLK", "XLV", "XLE", "BTCUSD", "SHY"]
QF_ITO_DEFAULT_PARAMS: dict[str, Any] = {
    "kelly_frac": 0.20,
    "vol_window": 60,
    "sma_window": 200,
    "btc_cap": 0.15,
    "max_single_cap": 0.30,
}

QF_SBCORR_UNIVERSE = ["SPY", "QQQ", "TLT", "IEF", "GLD", "TIP", "DBC", "SHY"]
QF_SBCORR_DEFAULT_PARAMS: dict[str, Any] = {
    "corr_window": 126,
    "corr_threshold": 0.15,
    "eq_weight": 0.65,
    "sma_window": 200,
}


def _month_end_flags(idx: pd.DatetimeIndex) -> np.ndarray:
    s = pd.Series(idx.month, index=idx)
    return (s != s.shift(-1)).fillna(False).to_numpy()


def _safe_cols(prices: pd.DataFrame, wanted: list[str]) -> list[str]:
    return [c for c in dict.fromkeys(wanted) if c in prices.columns]


# ------------------------------------------------------------------------------
# Promoted Strategy 1: Itô Volatility-Drag Optimal Growth (Part 64)
# ------------------------------------------------------------------------------
def strat_qf_ito_vol_drag_optimal(prices: pd.DataFrame, params: dict[str, Any]) -> pd.DataFrame:
    """Strictly causal fractional-Kelly allocator penalized by Itô's -0.5*sigma^2 volatility drag."""
    cfg = {**QF_ITO_DEFAULT_PARAMS, **(params or {})}
    k_frac = max(0.05, min(0.60, float(cfg["kelly_frac"])))
    vol_win = max(20, min(120, int(cfg["vol_window"])))
    sma_win = max(80, min(280, int(cfg["sma_window"])))
    btc_cap = max(0.0, min(0.30, float(cfg["btc_cap"])))
    max_cap = max(0.15, min(0.50, float(cfg["max_single_cap"])))

    assets_req = ["SPY", "QQQ", "GLD", "TLT", "IEF", "XLK", "XLV", "XLE", "BTCUSD"]
    cols = _safe_cols(prices, assets_req + ["SHY"])
    assets = [c for c in assets_req if c in cols]
    cash = "SHY" if "SHY" in cols else cols[0]

    idx = prices.index
    me = _month_end_flags(idx)
    p = prices[cols]
    rets = p[cols].pct_change(fill_method=None)

    mu = (
        (p[assets] / p[assets].shift(63) - 1.0) * 4.0
        + (p[assets] / p[assets].shift(126) - 1.0) * 2.0
        + (p[assets] / p[assets].shift(252) - 1.0)
    ) / 3.0
    rf = (p[cash] / p[cash].shift(126) - 1.0) * 2.0 if cash in p.columns else pd.Series(0.02, index=idx)
    var = (rets[assets].rolling(vol_win, min_periods=max(15, vol_win // 2)).var() * 252.0).clip(lower=0.008)
    sma = p[assets].rolling(sma_win, min_periods=max(50, sma_win // 2)).mean()

    w = pd.DataFrame(0.0, index=idx, columns=cols)
    cur = pd.Series(0.0, index=cols)
    cur[cash] = 1.0
    start = min(max(260, sma_win + 5), max(len(idx) - 1, 1))

    for i in range(len(idx)):
        if i >= start and me[i]:
            cur = pd.Series(0.0, index=cols)
            rf_v = rf.iloc[i] if isinstance(rf, pd.Series) else rf
            rf_i = float(rf_v) if np.isfinite(rf_v) else 0.02
            raw = pd.Series(0.0, index=assets)
            for a in assets:
                m_v = mu[a].iloc[i]
                v_v = var[a].iloc[i]
                s_v = sma[a].iloc[i]
                px_v = p[a].iloc[i]
                if np.isfinite(m_v) and np.isfinite(v_v) and np.isfinite(s_v) and np.isfinite(px_v) and px_v > s_v:
                    # Itô log-growth excess return: g_net = mu - rf - 0.5 * sigma^2
                    g_net = float(m_v) - rf_i - 0.5 * float(v_v)
                    if g_net > 0.0:
                        cap = btc_cap if a == "BTCUSD" else max_cap
                        raw[a] = min(cap, k_frac * (g_net / float(v_v)))
            tot = float(raw.sum())
            if tot > 1.0 and tot > 0.0:
                raw = raw / tot
                tot = 1.0
            for a in assets:
                cur[a] = float(raw[a])
            cur[cash] = max(0.0, 1.0 - tot)
        w.iloc[i] = cur
    return w


# ------------------------------------------------------------------------------
# Promoted Strategy 2: Stock-Bond Correlation Regime Allocator (Part 78)
# ------------------------------------------------------------------------------
def strat_qf_stock_bond_corr_regime(prices: pd.DataFrame, params: dict[str, Any]) -> pd.DataFrame:
    """Strictly causal allocator switching defensive sleeve by rolling Corr(SPY, TLT) regime."""
    cfg = {**QF_SBCORR_DEFAULT_PARAMS, **(params or {})}
    corr_win = max(40, min(252, int(cfg["corr_window"])))
    corr_thr = max(-0.30, min(0.50, float(cfg["corr_threshold"])))
    eq_wt = max(0.40, min(0.80, float(cfg["eq_weight"])))
    sma_win = max(100, min(280, int(cfg["sma_window"])))

    cols = _safe_cols(prices, ["SPY", "QQQ", "TLT", "IEF", "GLD", "TIP", "DBC", "SHY"])
    cash = "SHY" if "SHY" in cols else cols[0]
    idx = prices.index
    me = _month_end_flags(idx)
    p = prices[cols]
    rets = p.pct_change(fill_method=None)

    corr = rets["SPY"].rolling(corr_win, min_periods=max(30, corr_win // 2)).corr(rets["TLT"]) if ("SPY" in rets and "TLT" in rets) else pd.Series(0.0, index=idx)
    vol = rets.rolling(60, min_periods=30).std() * np.sqrt(252.0)
    mom = 0.5 * (p / p.shift(63) - 1.0) + 0.5 * (p / p.shift(189) - 1.0)
    sma = p.rolling(sma_win, min_periods=max(50, sma_win // 2)).mean()

    w = pd.DataFrame(0.0, index=idx, columns=cols)
    cur = pd.Series(0.0, index=cols)
    cur[cash] = 1.0
    start = min(max(260, sma_win + 5), max(len(idx) - 1, 1))

    for i in range(len(idx)):
        if i >= start and me[i]:
            cur = pd.Series(0.0, index=cols)
            c_val = float(corr.iloc[i]) if np.isfinite(corr.iloc[i]) else 0.0
            eq_pool = [a for a in ("SPY", "QQQ") if a in cols and np.isfinite(sma[a].iloc[i]) and p[a].iloc[i] > sma[a].iloc[i] and np.isfinite(mom[a].iloc[i]) and mom[a].iloc[i] > 0.0]
            def_cand = ("TLT", "IEF", "GLD") if c_val < corr_thr else ("GLD", "TIP", "DBC")
            shy_mom = float(mom[cash].iloc[i]) if (cash in mom and np.isfinite(mom[cash].iloc[i])) else 0.0
            def_ok = [a for a in def_cand if a in cols and np.isfinite(mom[a].iloc[i]) and float(mom[a].iloc[i]) > shy_mom]

            if eq_pool:
                iv_e = (1.0 / vol.iloc[i][eq_pool].clip(lower=0.08)).fillna(1.0)
                iv_e = iv_e / iv_e.sum()
                for a, wt in iv_e.items():
                    cur[a] += eq_wt * float(wt)
                rem = 1.0 - eq_wt
                if def_ok:
                    iv_d = (1.0 / vol.iloc[i][def_ok].clip(lower=0.06)).fillna(1.0)
                    iv_d = iv_d / iv_d.sum()
                    for a, wt in iv_d.items():
                        cur[a] += rem * float(wt)
                else:
                    cur[cash] += rem
            else:
                if def_ok:
                    iv_d = (1.0 / vol.iloc[i][def_ok].clip(lower=0.06)).fillna(1.0)
                    iv_d = iv_d / iv_d.sum()
                    for a, wt in iv_d.items():
                        cur[a] += 0.60 * float(wt)
                    cur[cash] += 0.40
                else:
                    cur[cash] = 1.0
        w.iloc[i] = cur
    return w


# ------------------------------------------------------------------------------
# Diagnostic Helpers for System 7 (#cockpit-qf-panel)
# ------------------------------------------------------------------------------
def _hurst_variance_ratio(log_series: pd.Series) -> float:
    arr = log_series.dropna().to_numpy(dtype=float)
    if len(arr) < 80:
        return 0.50
    lags = [2, 4, 8, 16]
    vars_ = [float(np.var(arr[L:] - arr[:-L])) for L in lags]
    if any(v <= 1e-14 or not np.isfinite(v) for v in vars_):
        return 0.50
    slope = float(np.polyfit(np.log(lags), np.log(vars_), 1)[0])
    return round(float(np.clip(slope / 2.0, 0.05, 0.95)), 3)


def _norm_cdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def _santa_rally_stats(ret_s: pd.Series, start_year: int) -> dict[str, Any]:
    s = ret_s.dropna()
    s = s.loc[s.index.year >= start_year]
    if len(s) < 100:
        return {"santa_avg_bps": 0.0, "other_avg_bps": 0.0, "t_stat": 0.0, "p_value": 1.0, "n_santa": 0, "significant_95": False}
    mask = pd.Series(False, index=s.index)
    for yr in sorted(set(s.index.year)):
        dec = s.loc[f"{yr}-12-01":f"{yr}-12-31"].index
        jan = s.loc[f"{yr + 1}-01-01":f"{yr + 1}-01-31"].index
        if len(dec) >= 5:
            mask.loc[dec[-5:]] = True
        if len(jan) >= 2:
            mask.loc[jan[:2]] = True
    sa = s[mask]
    ot = s[~mask]
    if len(sa) < 5 or len(ot) < 10:
        return {"santa_avg_bps": 0.0, "other_avg_bps": 0.0, "t_stat": 0.0, "p_value": 1.0, "n_santa": len(sa), "significant_95": False}
    se = math.sqrt(float(sa.var()) / len(sa) + float(ot.var()) / len(ot))
    t_val = (float(sa.mean()) - float(ot.mean())) / max(se, 1e-8)
    p_val = 2.0 * (1.0 - _norm_cdf(abs(t_val)))
    return {
        "santa_avg_bps": round(float(sa.mean()) * 10000.0, 2),
        "other_avg_bps": round(float(ot.mean()) * 10000.0, 2),
        "santa_cum_avg_pct": round(float(sa.mean()) * 7.0 * 100.0, 2),
        "n_santa": int(len(sa)),
        "t_stat": round(t_val, 2),
        "p_value": round(p_val, 3),
        "significant_95": bool(p_val < 0.05),
    }


def _merton_jump_audit_one(label: str, sid: str, ret_s: pd.Series, seed: int = 42) -> dict[str, Any]:
    r = ret_s.dropna().to_numpy(dtype=float)
    if len(r) < 120:
        return {"id": sid, "label": label, "lambda_yr": 0.0, "jump_mean_pct": 0.0, "jump_std_pct": 0.0, "gbm_var99_pct": 0.0, "merton_var99_pct": 0.0, "gbm_prob_dd25_pct": 0.0, "merton_prob_dd25_pct": 0.0}
    mu_d = float(np.mean(r))
    sig_d = float(np.std(r, ddof=1))
    j_mask = np.abs(r - mu_d) > (2.5 * sig_d)
    jumps = r[j_mask]
    diff_r = r[~j_mask]
    lam_yr = float(len(jumps)) / max(len(r) / 252.0, 0.5)
    j_mu = float(np.mean(jumps)) if len(jumps) else 0.0
    j_sig = float(np.std(jumps, ddof=1)) if len(jumps) > 1 else sig_d * 2.0
    d_mu = float(np.mean(diff_r)) if len(diff_r) > 10 else mu_d
    d_sig = float(np.std(diff_r, ddof=1)) if len(diff_r) > 10 else sig_d

    rng = np.random.default_rng(seed)
    n_paths = 1000
    n_days = 252
    # Pure Gaussian GBM paths (1 year)
    z_g = rng.normal(mu_d, sig_d, size=(n_paths, n_days))
    eq_g = np.cumprod(1.0 + np.clip(z_g, -0.9, 2.0), axis=1)
    ret_g = (eq_g[:, -1] - 1.0) * 100.0
    pk_g = np.maximum.accumulate(eq_g, axis=1)
    mdd_g = (eq_g / pk_g - 1.0).min(axis=1)

    # Merton Jump-Diffusion paths (Poisson jumps + continuous diffusion)
    z_c = rng.normal(d_mu, d_sig, size=(n_paths, n_days))
    n_j = rng.poisson(lam_yr / 252.0, size=(n_paths, n_days))
    j_sz = np.where(n_j > 0, rng.normal(j_mu, j_sig, size=(n_paths, n_days)) * n_j, 0.0)
    eq_m = np.cumprod(1.0 + np.clip(z_c + j_sz, -0.9, 2.0), axis=1)
    ret_m = (eq_m[:, -1] - 1.0) * 100.0
    pk_m = np.maximum.accumulate(eq_m, axis=1)
    mdd_m = (eq_m / pk_m - 1.0).min(axis=1)

    return {
        "id": sid,
        "label": label,
        "lambda_yr": round(lam_yr, 1),
        "jump_mean_pct": round(j_mu * 100.0, 2),
        "jump_std_pct": round(j_sig * 100.0, 2),
        "kurtosis": round(float(pd.Series(r).kurtosis() + 3.0), 1),
        "gbm_var99_pct": round(float(np.percentile(ret_g, 1)), 1),
        "merton_var99_pct": round(float(np.percentile(ret_m, 1)), 1),
        "gbm_prob_dd25_pct": round(float((mdd_g <= -0.25).mean() * 100.0), 1),
        "merton_prob_dd25_pct": round(float((mdd_m <= -0.25).mean() * 100.0), 1),
    }


def _returns_from_bt(sid: str, saved_backtests: dict[str, dict[str, Any]], prices: pd.DataFrame) -> pd.Series:
    if sid in prices.columns and sid not in saved_backtests:
        return pd.to_numeric(prices[sid], errors="coerce").pct_change(fill_method=None).dropna()
    bt = saved_backtests.get(sid) or {}
    eq = bt.get("equity") or {}
    dates = eq.get("dates") or []
    vals = eq.get("strategy_equity") or eq.get("strategy") or []
    if len(dates) >= 20 and len(dates) == len(vals):
        s = pd.Series([float(v) for v in vals], index=pd.to_datetime(dates)).sort_index()
        # Normalize sampled returns approximately to daily volatility scale only when needed
        dt_gap = float(np.median(np.diff(s.index.to_numpy(dtype="datetime64[D]").astype(float)))) if len(s) > 2 else 1.0
        r = s.pct_change().dropna()
        if dt_gap > 3.0:
            # Upsample linearly in log space to daily trading grid? Keep honest daily return via asset proxy note
            scale = math.sqrt(max(dt_gap * (252.0 / 365.25), 1.0))
            return (r / scale).rename(sid)
        return r
    return pd.Series(dtype=float)


def build_qf_lab_report(
    prices: pd.DataFrame,
    saved_backtests: dict[str, dict[str, Any]],
    fx_usdthb: float = 34.0,
) -> dict[str, Any]:
    """Build compact System 7 QuantFinanceToGo Lab JSON report (<= 80 KB)."""
    as_of = prices.index[-1].strftime("%Y-%m-%d") if len(prices) else ""

    # 1. Part 78: Stock-Bond Correlation Regime
    if "SPY" in prices.columns and "TLT" in prices.columns:
        rs = prices["SPY"].pct_change(fill_method=None)
        rt = prices["TLT"].pct_change(fill_method=None)
        c63 = float(rs.rolling(63).corr(rt).iloc[-1])
        c126_s = rs.rolling(126, min_periods=60).corr(rt).dropna()
        c126_s = c126_s.loc[c126_s.index >= pd.Timestamp("2012-01-03")]
        c126 = float(c126_s.iloc[-1]) if len(c126_s) else 0.0
        c252 = float(rs.rolling(252).corr(rt).iloc[-1])
        step = max(len(c126_s) // 115, 1)
        idxs = list(range(0, len(c126_s), step))
        if idxs and idxs[-1] != len(c126_s) - 1:
            idxs.append(len(c126_s) - 1)
        corr_chart = {
            "dates": [c126_s.index[k].strftime("%Y-%m-%d") for k in idxs],
            "corr_126d": [round(float(c126_s.iloc[k]), 3) for k in idxs],
        }
    else:
        c63, c126, c252 = 0.0, 0.0, 0.0
        corr_chart = {"dates": [], "corr_126d": []}

    if c126 >= 0.15:
        sb_id = "INFLATION_SHOCK"
        sb_th = "🔴 Positive Corr (Inflation-Shock Regime — พันธบัตรไม่ช่วยกันหุ้น!)"
        sb_play = "ใช้ทองคำ (GLD), TIPS และสินค้าโภคภัณฑ์ (DBC) + SHY แทน TLT เป็นตัวกันชนหลัก"
    elif c126 <= -0.15:
        sb_id = "GROWTH_SHOCK"
        sb_th = "🟢 Negative Corr (Growth-Shock Regime — พันธบัตรกันหุ้นทำงานปกติ)"
        sb_play = "TLT / IEF และทองคำ (GLD) กลับมาช่วยกระจายความเสี่ยงเมื่อหุ้นปรับฐานได้ดี"
    else:
        sb_id = "TRANSITION"
        sb_th = "🟡 Transitional / Mixed Regime (สหสัมพันธ์ใกล้ศูนย์)"
        sb_play = "ผสมสมดุลระหว่าง GLD, IEF และ SHY เพื่อลดความเสี่ยงการสลับขั้วของเงินเฟ้อ"

    # 2. Part 66: Mandelbrot Hurst Exponent Radar
    hurst_assets = ["SPY", "QQQ", "GLD", "TLT", "BTCUSD", "XAUUSD", "USOIL", "EURUSD", "USDJPY"]
    hurst_rows: list[dict[str, Any]] = []
    for tk in hurst_assets:
        if tk not in prices.columns:
            continue
        lp = np.log(pd.to_numeric(prices[tk], errors="coerce").replace(0.0, np.nan).dropna())
        h252 = _hurst_variance_ratio(lp.tail(252))
        h126 = _hurst_variance_ratio(lp.tail(126))
        if h252 > 0.54:
            reg, fit = "TREND", "เหมาะกับ Trend / Breakout / Momentum"
        elif h252 < 0.46:
            reg, fit = "MEAN_REV", "เหมาะกับ Mean Reversion / Pullback / Grid"
        else:
            reg, fit = "RANDOM_WALK", "ใกล้ Random Walk — เน้นคุมขนาดไม้ / Vol Target"
        hurst_rows.append({"ticker": tk, "hurst_252d": h252, "hurst_126d": h126, "regime": reg, "strategy_fit_th": fit})

    # 3. Part 68/69: Merton Jump-Diffusion Fat-Tail Crash Audit
    jump_rows: list[dict[str, Any]] = []
    for idx_s, (sid, lbl) in enumerate([
        ("apex_velocity_surge_1x", "Velocity Surge 1.0x"),
        ("apex_kelly_etf_1x", "Apex Kelly ETF 1.0x"),
        ("qf_ito_vol_drag_optimal", "Itô Vol-Drag 1.0x"),
        ("ext_haa_balanced", "HAA-Balanced (Ext)"),
        ("SPY", "S&P 500 (SPY)"),
        ("BTCUSD", "Bitcoin (BTC/USD)"),
    ]):
        rs_j = _returns_from_bt(sid, saved_backtests, prices)
        if len(rs_j) >= 120:
            jump_rows.append(_merton_jump_audit_one(lbl, sid, rs_j, seed=42 + idx_s))

    # 4. Part 64 + 86 + 71: Itô Leverage Profiles & Beta Hedger Defaults
    ito_profiles: list[dict[str, Any]] = []
    for sid, lbl in [
        ("qf_ito_vol_drag_optimal", "Itô Vol-Drag Optimal 1.0x"),
        ("apex_velocity_surge_1x", "Velocity Surge 1.0x"),
        ("apex_kelly_etf_1x", "Apex Kelly ETF 1.0x"),
        ("qf_stock_bond_corr_regime", "Stock-Bond Corr Regime"),
        ("quant_vi_quality_compounder", "Quant VI 1.0x"),
        ("ext_haa_balanced", "HAA-Balanced (Ext)"),
        ("ext_yt_btc_gold_tech_trend", "BTC-Gold-Tech (Ext)"),
        ("SPY", "S&P 500 (SPY)"),
    ]:
        bt = saved_backtests.get(sid) or {}
        fm = (bt.get("metrics") or {}).get("full") or {}
        if not fm and sid == "SPY" and "SPY" in prices.columns:
            sr = prices["SPY"].pct_change(fill_method=None).loc["2012-01-03":].dropna()
            eq = (1.0 + sr).cumprod()
            yrs = max(len(sr) / 252.0, 1.0)
            cagr = (float(eq.iloc[-1]) ** (1.0 / yrs) - 1.0) * 100.0
            vol = float(sr.std() * math.sqrt(252.0) * 100.0)
            beta, alpha = 1.0, 0.0
        elif fm:
            cagr = float(fm.get("cagr_pct") or 0.0)
            vol = max(float(fm.get("ann_vol_pct") or 12.0), 1.0)
            beta = float(fm.get("beta") if fm.get("beta") is not None else 0.6)
            alpha = float(fm.get("alpha_pct") or 0.0)
        else:
            continue
        sig = vol / 100.0
        mu_est = (cagr / 100.0) + 0.5 * sig * sig
        opt_l = max(0.0, (mu_est - 0.035) / max(sig * sig, 1e-4))
        ito_profiles.append(
            {
                "id": sid,
                "label_th": lbl,
                "cagr_pct": round(cagr, 2),
                "vol_pct": round(vol, 2),
                "vol_drag_pct": round(-0.5 * sig * sig * 100.0, 2),
                "optimal_leverage": round(opt_l, 2),
                "beta": round(beta, 2),
                "alpha_ann_pct": round(alpha, 2),
            }
        )

    spy_px = float(prices["SPY"].dropna().iloc[-1]) if "SPY" in prices.columns else 580.0
    us500_px = float(prices["US500"].dropna().iloc[-1]) if "US500" in prices.columns else spy_px * 10.0
    def_prof = ito_profiles[0] if ito_profiles else {"id": "SPY", "label_th": "SPY", "cagr_pct": 14.0, "vol_pct": 17.0, "beta": 1.0}
    default_ito_curve = cockpit_pure.compute_ito_leverage_curve_pure(def_prof["cagr_pct"], def_prof["vol_pct"], 3.5, def_prof["label_th"])
    default_beta_hedge = cockpit_pure.simulate_beta_hedge_pure(
        portfolio_beta=def_prof["beta"],
        portfolio_value_usd=10000.0,
        target_beta=0.2,
        spy_price=spy_px,
        us500_price=us500_px,
        fx_usdthb=fx_usdthb,
        strategy_label=def_prof["label_th"],
    )

    # 5. Part 74/75/79/62/63: Fixed-Income & Credit Math
    y10, y3m, t10y2y, fed_r, baa = 4.3, 4.5, 0.25, 4.25, 1.65
    try:
        fred = external_feeds.get_fred_macro()
        if "DGS10" in fred.columns and len(fred["DGS10"].dropna()): y10 = float(fred["DGS10"].dropna().iloc[-1])
        if "DGS3MO" in fred.columns and len(fred["DGS3MO"].dropna()): y3m = float(fred["DGS3MO"].dropna().iloc[-1])
        if "T10Y2Y" in fred.columns and len(fred["T10Y2Y"].dropna()): t10y2y = float(fred["T10Y2Y"].dropna().iloc[-1])
        if "FEDFUNDS" in fred.columns and len(fred["FEDFUNDS"].dropna()): fed_r = float(fred["FEDFUNDS"].dropna().iloc[-1])
        if "BAA10Y" in fred.columns and len(fred["BAA10Y"].dropna()): baa = float(fred["BAA10Y"].dropna().iloc[-1])
    except Exception:
        pass
    assumed_cpi = 2.7
    fisher_real = (((1.0 + y10 / 100.0) / (1.0 + assumed_cpi / 100.0)) - 1.0) * 100.0
    implied_pd = (baa / 0.60)  # Part 63: spread ≈ PD × LGD (60%)
    curve_status = "🔴 Inverted (เตือนชะลอตัวเศรษฐกิจ)" if t10y2y < 0 else ("🟡 Flat / Steepening" if t10y2y < 0.5 else "🟢 Normal Positive Slope")
    convexity_table = []
    for tk, mod_d, cvx in [("TLT", 15.6, 320.0), ("IEF", 7.1, 62.0), ("SHY", 1.8, 4.2), ("AGG", 6.0, 52.0)]:
        dy = 0.01
        lin_p = -mod_d * dy * 100.0
        cvx_p = (-mod_d * dy + 0.5 * cvx * dy * dy) * 100.0
        cvx_m = (mod_d * dy + 0.5 * cvx * dy * dy) * 100.0
        convexity_table.append(
            {
                "ticker": tk,
                "mod_dur": mod_d,
                "convexity": cvx,
                "shock_plus100_linear_pct": round(lin_p, 2),
                "shock_plus100_convex_pct": round(cvx_p, 2),
                "shock_minus100_convex_pct": round(cvx_m, 2),
            }
        )

    # 6. Part 92: Santa Claus Rally Data-Snooping Audit
    spy_r = prices["SPY"].pct_change(fill_method=None) if "SPY" in prices.columns else pd.Series(dtype=float)
    qqq_r = prices["QQQ"].pct_change(fill_method=None) if "QQQ" in prices.columns else pd.Series(dtype=float)
    santa_audit = {
        "rule_th": "7 วันทำการรอบปีใหม่ (5 วันสุดท้าย ธ.ค. + 2 วันแรก ม.ค.) เทียบวันทำการอื่นทั้งหมด",
        "spy_full": _santa_rally_stats(spy_r, 2008),
        "spy_oos": _santa_rally_stats(spy_r, 2020),
        "qqq_full": _santa_rally_stats(qqq_r, 2008),
        "qqq_oos": _santa_rally_stats(qqq_r, 2020),
    }

    return sanitize_json(
        {
            "as_of_date": as_of,
            "source_channel": {
                "handle": "@quantfinancetogo",
                "url": "https://www.tiktok.com/@quantfinancetogo",
                "parts_integrated": [
                    "Part 62–63 Credit PD",
                    "Part 64 Itô Vol Drag",
                    "Part 66 Mandelbrot Hurst",
                    "Part 68–69 Poisson & Merton Jump",
                    "Part 71 Jensen Alpha",
                    "Part 74–75–79 Yield Curve / Fisher / Convexity",
                    "Part 78 Stock-Bond Corr",
                    "Part 86 Beta Hedging",
                    "Part 92 Santa Rally Audit",
                ],
            },
            "stock_bond_corr": {
                "corr_63d": round(c63, 3),
                "corr_126d": round(c126, 3),
                "corr_252d": round(c252, 3),
                "regime_id": sb_id,
                "regime_th": sb_th,
                "hedge_playbook_th": sb_play,
                "chart": corr_chart,
            },
            "hurst_radar": hurst_rows,
            "merton_jumps": jump_rows,
            "ito_profiles": ito_profiles,
            "default_ito_curve": default_ito_curve,
            "default_beta_hedge": default_beta_hedge,
            "spy_price": round(spy_px, 2),
            "us500_price": round(us500_px, 2),
            "fx_usdthb": round(float(fx_usdthb), 2),
            "fixed_income_credit": {
                "yield_10y_pct": round(y10, 2),
                "yield_3m_pct": round(y3m, 2),
                "spread_10y2y_pct": round(t10y2y, 2),
                "fed_funds_pct": round(fed_r, 2),
                "curve_status_th": curve_status,
                "assumed_cpi_pct": assumed_cpi,
                "fisher_real_rate_pct": round(fisher_real, 2),
                "baa_spread_pct": round(baa, 2),
                "implied_default_pd_pct": round(implied_pd, 2),
                "convexity_table": convexity_table,
            },
            "santa_audit": santa_audit,
        }
    )
