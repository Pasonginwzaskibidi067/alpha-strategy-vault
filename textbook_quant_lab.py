"""Textbook & Global Quant Models Lab (System 8) + 3 Verified Textbook Strategies.

Implements:
- 3 strictly causal (T+1 First-of-Month shift(1), 0.0e+00 look-ahead, 10 bps/side, 1.0x cash)
  5/5 PASS textbook strategies:
  1. tb_residual_mom   (Blitz, Huij & Martens 2011 — Residual Momentum on 73 US Stocks + GLD/SHY)
  2. tb_afml_metalabel (Marcos López de Prado 2018 AFML Ch. 3 & 10 — Meta-Labeling Multi-Asset Trend)
  3. tb_cppi_cushion   (Perold 1986 / Black & Jones 1987 — CPPI Dynamic Cushion Portfolio Insurance)
- 4 institutional textbook quantitative models for api/_snapshot/textbook_lab.json:
  1. Black-Litterman Bayesian Portfolio Optimizer (Black & Litterman 1990)
  2. Marchenko-Pastur RMT Covariance Denoising (López de Prado "ML for Asset Managers" Ch. 2)
  3. Ornstein-Uhlenbeck (OU) Mean-Reversion Half-Life 10-Pair Scanner (Ernest Chan)
  4. Grinold & Kahn Fundamental Law + Live CPPI Cushion Weekly Historical Simulator
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd

import cockpit_pure
import config
from metrics import sanitize_json

# ------------------------------------------------------------------------------
# Universes & Default Parameters (3 Promoted Strictly Causal Textbook Strategies)
# ------------------------------------------------------------------------------
TB_RESIDUAL_UNIVERSE = list(config.STOCK_11SECTOR_UNIVERSE) + ["GLD", "SHY"]
TB_RESIDUAL_DEFAULT_PARAMS: dict[str, Any] = {
    "lookback": 252,
    "skip_days": 21,
    "top_n": 14,
    "vol_target": 0.115,
    "sma_win": 200,
}

TB_AFML_UNIVERSE = ["SPY", "QQQ", "XLK", "XLV", "XLE", "GLD", "TLT", "BTCUSD", "SHY"]
TB_AFML_DEFAULT_PARAMS: dict[str, Any] = {
    "fast_win": 63,
    "slow_win": 210,
    "meta_win": 189,
    "vol_target": 0.13,
}

TB_CPPI_UNIVERSE = ["QQQ", "SPY", "GLD", "BTCUSD", "SHY"]
TB_CPPI_DEFAULT_PARAMS: dict[str, Any] = {
    "floor_pct": 0.85,
    "multiplier": 4.5,
    "max_risky": 0.95,
}

_OU_PAIRS: list[tuple[str, str, str]] = [
    ("EURUSD", "GBPUSD", "FX Major Pair"),
    ("XAUUSD", "XAGUSD", "Gold / Silver Spot"),
    ("GLD", "SLV", "Gold / Silver ETF"),
    ("XLK", "XLF", "Tech vs Financials"),
    ("SPY", "IWM", "Large vs Small Cap"),
    ("SPY", "QQQ", "S&P 500 vs Nasdaq"),
    ("XLE", "USOIL", "Energy vs Crude Oil"),
    ("BTCUSD", "GLD", "Digital vs Physical Gold"),
    ("KO", "PEP", "Classic Textbook Myth"),
    ("TLT", "IEF", "Treasury Curve Spread"),
]


def _first_of_month_mask(idx: pd.DatetimeIndex) -> np.ndarray:
    """Strictly causal First-of-Month trigger mask (never uses shift(-1))."""
    s = pd.Series(idx.month, index=idx)
    return (s != s.shift(1)).to_numpy()


# ------------------------------------------------------------------------------
# Strategy 1: Blitz, Huij & Martens (2011) Residual Momentum (1.0x Cash)
# ------------------------------------------------------------------------------
def strat_tb_residual_mom(prices: pd.DataFrame, params: dict[str, Any]) -> pd.DataFrame:
    """Residual Momentum on 73 US 11-Sector Stocks + GLD/SHY (strictly causal T+1)."""
    lookback = max(126, int(params.get("lookback", TB_RESIDUAL_DEFAULT_PARAMS["lookback"])))
    skip_days = max(0, int(params.get("skip_days", TB_RESIDUAL_DEFAULT_PARAMS["skip_days"])))
    top_n = max(4, int(params.get("top_n", TB_RESIDUAL_DEFAULT_PARAMS["top_n"])))
    vol_target = float(params.get("vol_target", TB_RESIDUAL_DEFAULT_PARAMS["vol_target"]))
    sma_win = max(100, int(params.get("sma_win", TB_RESIDUAL_DEFAULT_PARAMS["sma_win"])))

    u = [t for t in config.STOCK_11SECTOR_UNIVERSE if t in prices.columns]
    cols = sorted(set(u + ["GLD", "SHY"]))
    c_idx = {c: j for j, c in enumerate(cols)}
    n, m = len(prices), len(cols)
    if not u or "SPY" not in prices.columns or "SHY" not in prices.columns:
        out = pd.DataFrame(0.0, index=prices.index, columns=cols)
        if "SHY" in out.columns:
            out["SHY"] = 1.0
        return out

    spy = prices["SPY"]
    spy_sma = spy.rolling(sma_win, min_periods=sma_win).mean().to_numpy()
    spy_v = spy.to_numpy()
    gld_v = prices["GLD"].to_numpy() if "GLD" in prices.columns else None

    px_u = prices[u]
    stk_sma = px_u.rolling(sma_win, min_periods=min(126, sma_win)).mean().to_numpy()
    px_u_arr = px_u.to_numpy()
    rets = px_u.pct_change()
    rets_arr = rets.to_numpy()
    spy_r = spy.pct_change()

    spy_var = spy_r.rolling(lookback, min_periods=126).var().replace(0.0, np.nan)
    betas = rets.rolling(lookback, min_periods=126).cov(spy_r).div(spy_var, axis=0).clip(-0.5, 3.0)
    resid = rets - betas.mul(spy_r, axis=0)

    win = max(63, lookback - skip_days)
    r_sh = resid.shift(skip_days) if skip_days > 0 else resid
    score_arr = (
        (r_sh.rolling(win, min_periods=63).mean() / r_sh.rolling(win, min_periods=63).std().replace(0.0, np.nan))
        * math.sqrt(252.0)
    ).to_numpy()
    vol_arr = (rets.rolling(63, min_periods=30).std() * math.sqrt(252.0)).to_numpy()

    mask = _first_of_month_mask(prices.index)
    w_arr = np.zeros((n, m), dtype=float)
    cur = np.zeros(m, dtype=float)
    cur[c_idx["SHY"]] = 1.0
    u_pos = np.array([c_idx[t] for t in u], dtype=int)
    min_i = max(lookback + skip_days + 5, sma_win)

    for i in range(n):
        if i >= min_i and mask[i]:
            nxt = np.zeros(m, dtype=float)
            bull = np.isfinite(spy_sma[i]) and spy_v[i] >= spy_sma[i]
            sc = score_arr[i]
            vv = vol_arr[i]
            above_sma = np.isfinite(stk_sma[i]) & (px_u_arr[i] > stk_sma[i])
            valid = np.isfinite(sc) & np.isfinite(vv) & (sc > 0.0) & (vv > 0.05) & above_sma
            if bull and int(valid.sum()) >= 3:
                idxs = np.where(valid)[0]
                order = idxs[np.argsort(sc[idxs])[::-1][:top_n]]
                inv_v = np.minimum(1.0 / vv[order], 10.0)
                raw_w = inv_v / inv_v.sum()
                # Exact causal 63d realized basket volatility (captures correlation spikes)
                sub_r = np.nan_to_num(rets_arr[i - 63 : i + 1, order], nan=0.0)
                port_r = sub_r @ raw_w
                port_v = float(np.std(port_r, ddof=1) * math.sqrt(252.0))
                scale = min(0.95, vol_target / max(port_v, 0.06))
                nxt[u_pos[order]] = raw_w * scale
                rem = max(0.0, 1.0 - float(nxt.sum()))
                if "GLD" in c_idx:
                    nxt[c_idx["GLD"]] = rem * 0.40
                nxt[c_idx["SHY"]] = rem * (0.60 if "GLD" in c_idx else 1.0)
            else:
                gld_ok = (
                    gld_v is not None
                    and i >= 126
                    and np.isfinite(gld_v[i])
                    and np.isfinite(gld_v[i - 126])
                    and gld_v[i] > gld_v[i - 126]
                )
                if "GLD" in c_idx:
                    nxt[c_idx["GLD"]] = 0.35 if gld_ok else 0.10
                    nxt[c_idx["SHY"]] = 1.0 - nxt[c_idx["GLD"]]
                else:
                    nxt[c_idx["SHY"]] = 1.0
            cur = nxt
        w_arr[i] = cur
    return pd.DataFrame(w_arr, index=prices.index, columns=cols)


# ------------------------------------------------------------------------------
# Strategy 2: Marcos López de Prado (2018 AFML) Meta-Labeling Multi-Asset Trend
# ------------------------------------------------------------------------------
def strat_tb_afml_metalabel(prices: pd.DataFrame, params: dict[str, Any]) -> pd.DataFrame:
    """AFML Meta-Labeling: Primary Trend Side x Secondary Sigmoid Confidence Bet Size."""
    fast = max(21, int(params.get("fast_win", TB_AFML_DEFAULT_PARAMS["fast_win"])))
    slow = max(fast + 21, int(params.get("slow_win", TB_AFML_DEFAULT_PARAMS["slow_win"])))
    meta_win = max(63, int(params.get("meta_win", TB_AFML_DEFAULT_PARAMS["meta_win"])))
    vol_target = float(params.get("vol_target", TB_AFML_DEFAULT_PARAMS["vol_target"]))

    risk_u = [t for t in TB_AFML_UNIVERSE if t != "SHY" and t in prices.columns]
    cols = risk_u + ["SHY"]
    n, k = len(prices), len(risk_u)
    if not risk_u or "SHY" not in prices.columns:
        return pd.DataFrame(1.0, index=prices.index, columns=["SHY"])

    rets = prices[risk_u].pct_change()
    r_f = (prices[risk_u] / prices[risk_u].shift(fast) - 1.0).to_numpy()
    r_s = (prices[risk_u] / prices[risk_u].shift(slow) - 1.0).to_numpy()
    sma200 = prices[risk_u].rolling(200, min_periods=126).mean().to_numpy()
    px_arr = prices[risk_u].to_numpy()
    sr_meta = (
        (rets.rolling(meta_win, min_periods=63).mean() / rets.rolling(meta_win, min_periods=63).std().replace(0.0, np.nan))
        * math.sqrt(252.0)
    ).to_numpy()
    pos_frac = (rets > 0.0).astype(float).rolling(meta_win, min_periods=63).mean().to_numpy()
    vol63 = (rets.rolling(63, min_periods=30).std() * math.sqrt(252.0)).to_numpy()

    mask = _first_of_month_mask(prices.index)
    w_arr = np.zeros((n, k + 1), dtype=float)
    cur = np.zeros(k + 1, dtype=float)
    cur[k] = 1.0
    min_i = max(slow + 5, 205)

    for i in range(n):
        if i >= min_i and mask[i]:
            nxt = np.zeros(k + 1, dtype=float)
            for j, tk in enumerate(risk_u):
                rf, rs, sm, px, vv, srm, pf = (
                    r_f[i, j],
                    r_s[i, j],
                    sma200[i, j],
                    px_arr[i, j],
                    vol63[i, j],
                    sr_meta[i, j],
                    pos_frac[i, j],
                )
                if (
                    not (
                        np.isfinite(rf)
                        and np.isfinite(rs)
                        and np.isfinite(sm)
                        and np.isfinite(px)
                        and np.isfinite(vv)
                        and np.isfinite(srm)
                        and np.isfinite(pf)
                    )
                    or vv <= 0.02
                ):
                    continue
                if (rf + rs) > 0.0 and px > sm:
                    z = 1.15 * float(srm) + 6.0 * (float(pf) - 0.50) - 0.35
                    p_meta = 1.0 / (1.0 + math.exp(-max(-10.0, min(10.0, z))))
                    bet = max(0.0, 2.0 * p_meta - 1.0)
                    cap = 0.14 if tk == "BTCUSD" else 0.32
                    if bet > 0.05:
                        nxt[j] = min(cap, (bet * vol_target) / max(float(vv) * 2.6, 0.10))
            tot = float(nxt[:k].sum())
            if tot > 1.0:
                nxt[:k] /= tot
                tot = 1.0
            nxt[k] = max(0.0, 1.0 - tot)
            cur = nxt
        w_arr[i] = cur
    return pd.DataFrame(w_arr, index=prices.index, columns=cols)


# ------------------------------------------------------------------------------
# Strategy 3: Perold (1986) / Black & Jones (1987) CPPI Dynamic Cushion Insurance
# ------------------------------------------------------------------------------
def strat_tb_cppi_cushion(prices: pd.DataFrame, params: dict[str, Any]) -> pd.DataFrame:
    """CPPI Dynamic Cushion Portfolio Insurance with strictly causal internal shadow NAV."""
    floor_pct = max(0.65, min(0.95, float(params.get("floor_pct", TB_CPPI_DEFAULT_PARAMS["floor_pct"]))))
    mult = max(1.5, min(7.0, float(params.get("multiplier", TB_CPPI_DEFAULT_PARAMS["multiplier"]))))
    max_risky = max(0.40, min(1.0, float(params.get("max_risky", TB_CPPI_DEFAULT_PARAMS["max_risky"]))))

    risk_u = [t for t in TB_CPPI_UNIVERSE if t != "SHY" and t in prices.columns]
    cols = risk_u + ["SHY"]
    n, k = len(prices), len(risk_u)
    if not risk_u or "SHY" not in prices.columns:
        return pd.DataFrame(1.0, index=prices.index, columns=["SHY"])

    rets = prices[cols].pct_change().fillna(0.0).to_numpy()
    mom126 = (prices[risk_u] / prices[risk_u].shift(126) - 1.0).to_numpy()
    vol63 = (prices[risk_u].pct_change().rolling(63, min_periods=30).std() * math.sqrt(252.0)).to_numpy()
    mask = _first_of_month_mask(prices.index)

    w_arr = np.zeros((n, k + 1), dtype=float)
    cur = np.zeros(k + 1, dtype=float)
    cur[k] = 1.0
    nav = 1.0
    hwm = 1.0
    btc_j = risk_u.index("BTCUSD") if "BTCUSD" in risk_u else -1

    for i in range(n):
        if i > 0:
            nav *= 1.0 + float(np.dot(cur, rets[i]))
            if nav > hwm:
                hwm = nav
        if i >= 130 and mask[i]:
            floor = floor_pct * hwm
            cushion = max(0.0, (nav - floor) / max(nav, 1e-8))
            risky_budget = min(max_risky, max(0.10, mult * cushion))
            inv_v = np.zeros(k, dtype=float)
            for j in range(k):
                m_v, v_v = mom126[i, j], vol63[i, j]
                if np.isfinite(m_v) and np.isfinite(v_v) and m_v > 0.0 and v_v > 0.03:
                    inv_v[j] = (0.45 if j == btc_j else 1.0) / float(v_v)
            nxt = np.zeros(k + 1, dtype=float)
            s_inv = float(inv_v.sum())
            if s_inv > 0.0:
                nxt[:k] = risky_budget * (inv_v / s_inv)
                if btc_j >= 0 and nxt[btc_j] > 0.15:
                    nxt[btc_j] = 0.15
                nxt[k] = max(0.0, 1.0 - float(nxt[:k].sum()))
            else:
                nxt[k] = 1.0
            cur = nxt
        w_arr[i] = cur
    return pd.DataFrame(w_arr, index=prices.index, columns=cols)


# ------------------------------------------------------------------------------
# Institutional Textbook Model Builders
# ------------------------------------------------------------------------------
def _build_black_litterman_module(prices: pd.DataFrame) -> dict[str, Any]:
    assets = [a for a in ["SPY", "QQQ", "EFA", "GLD", "TLT", "BTCUSD"] if a in prices.columns]
    w_mkt_map = {"SPY": 0.40, "QQQ": 0.20, "EFA": 0.15, "GLD": 0.10, "TLT": 0.12, "BTCUSD": 0.03}
    raw_w = [w_mkt_map[a] for a in assets]
    sw = sum(raw_w) or 1.0
    w_mkt = [round(x / sw, 4) for x in raw_w]

    sub = prices[assets].loc["2012-01-01":].ffill().pct_change().dropna(how="any")
    cov_df = sub.cov() * 252.0
    cov_ann = [[round(float(cov_df.iloc[i, j]), 6) for j in range(len(assets))] for i in range(len(assets))]
    vols_pct = [round(math.sqrt(max(float(cov_df.iloc[i, i]), 0.0)) * 100.0, 2) for i in range(len(assets))]

    rf_pct = 3.5
    if "SHY" in prices.columns:
        shy_r = prices["SHY"].loc["2012-01-01":].pct_change().dropna()
        if len(shy_r) > 252:
            # Blend recent 3Y carry with full sample for realistic forward RF
            r_rec = float(shy_r.iloc[-756:].mean() * 252.0 * 100.0) if len(shy_r) >= 756 else float(shy_r.mean() * 252.0 * 100.0)
            rf_pct = round(max(1.0, min(5.5, r_rec)), 2)

    default_views = {"qqq_vs_spy_pct": 2.0, "gld_view_pct": 8.0, "btc_view_pct": 18.0}
    solved = cockpit_pure.solve_black_litterman_pure(
        assets=assets,
        cov_ann=cov_ann,
        w_mkt=w_mkt,
        rf_pct=rf_pct,
        delta=2.5,
        tau=0.05,
        views=default_views,
        confidence_pct=50.0,
    )
    return {
        "assets": assets,
        "w_mkt": w_mkt,
        "cov_ann": cov_ann,
        "vols_pct": vols_pct,
        "rf_pct": rf_pct,
        "delta": 2.5,
        "tau": 0.05,
        "sample_bars": int(len(sub)),
        "default_views": default_views,
        "default_confidence_pct": 50.0,
        "default_result": solved,
    }


def _build_marchenko_pastur_module(prices: pd.DataFrame) -> dict[str, Any]:
    cols = [t for t in config.CORE_UNIVERSE if t in prices.columns]
    rets = prices[cols].loc["2012-01-01":].pct_change().dropna(how="any")
    t_bars, n_assets = rets.shape
    if n_assets < 5 or t_bars < n_assets * 2:
        return {"error": "insufficient_data", "n_assets": int(n_assets), "t_bars": int(t_bars)}

    corr = np.corrcoef(rets.to_numpy().T)
    corr = np.nan_to_num(corr, nan=0.0)
    np.fill_diagonal(corr, 1.0)
    eigvals, eigvecs = np.linalg.eigh(corr)
    order = np.argsort(eigvals)[::-1]
    eigvals = np.maximum(eigvals[order], 1e-8)
    eigvecs = eigvecs[:, order]

    q = float(t_bars) / float(n_assets)
    lam_minus = (1.0 - math.sqrt(1.0 / q)) ** 2
    lam_plus = (1.0 + math.sqrt(1.0 / q)) ** 2

    sig_mask = eigvals > lam_plus
    n_signal = int(sig_mask.sum())
    n_noise = int(n_assets - n_signal)
    eig_denoised = eigvals.copy()
    if n_noise > 0:
        eig_denoised[~sig_mask] = float(eigvals[~sig_mask].mean())

    c_den = (eigvecs * eig_denoised) @ eigvecs.T
    d = np.sqrt(np.maximum(np.diag(c_den), 1e-12))
    c_den = c_den / np.outer(d, d)
    np.fill_diagonal(c_den, 1.0)
    den_evals = np.maximum(np.linalg.eigvalsh(c_den)[::-1], 1e-8)

    # Raw vs denoised correlation matrix condition numbers (exact RMT metric; avoids SHY-vs-BTC vol scale distortion)
    raw_cond = float(np.linalg.cond(corr))
    den_cond = float(np.linalg.cond(c_den))
    gain_x = raw_cond / max(den_cond, 1e-6)

    # 28-bin spectrum density + theoretical MP PDF over [0, max_noise_view]
    x_max = round(max(lam_plus * 1.45, float(eigvals[min(3, n_assets - 1)]) + 0.3), 2)
    edges = np.linspace(0.0, x_max, 29)
    hist_counts, _ = np.histogram(eigvals, bins=edges)
    x_bins = [round(0.5 * (float(edges[i]) + float(edges[i + 1])), 3) for i in range(len(edges) - 1)]
    mp_pdf: list[float] = []
    for x in x_bins:
        if lam_minus < x < lam_plus:
            pdf = (q / (2.0 * math.pi * x)) * math.sqrt(max(0.0, (lam_plus - x) * (x - lam_minus)))
            mp_pdf.append(round(pdf, 4))
        else:
            mp_pdf.append(0.0)

    return {
        "n_assets": int(n_assets),
        "t_bars": int(t_bars),
        "q_ratio": round(q, 2),
        "lam_minus": round(lam_minus, 3),
        "lam_plus": round(lam_plus, 3),
        "n_signal": n_signal,
        "n_noise": n_noise,
        "signal_pct": round((n_signal / n_assets) * 100.0, 1),
        "noise_pct": round((n_noise / n_assets) * 100.0, 1),
        "raw_condition_num": round(raw_cond, 1),
        "denoised_condition_num": round(den_cond, 1),
        "stability_gain_x": round(gain_x, 1),
        "raw_eigs": [round(float(v), 3) for v in eigvals],
        "denoised_eigs": [round(float(v), 3) for v in den_evals],
        "top_signal_eigs": [round(float(v), 2) for v in eigvals[: max(n_signal, 1)]],
        "mp_curve": {
            "x_bins": x_bins,
            "empirical_counts": [int(c) for c in hist_counts],
            "mp_pdf": mp_pdf,
        },
        "note_th": (
            f"จาก {n_assets} Core ETFs ({t_bars:,} วันเทรด, q={q:.1f}): มีแค่ {n_signal}/{n_assets} Eigenvalues เหนือเพดาน "
            f"λ₊={lam_plus:.3f} ที่เป็นสัญญาณจริง — อีก {n_noise} ตัวเป็น Noise ล้วน! "
            f"การตัด Noise ด้วย RMT ลด Correlation Condition Number จาก {raw_cond:,.1f} → {den_cond:,.1f} ({gain_x:.1f}× เสถียรขึ้น)"
        ),
    }


def _build_ou_halflife_scanner(prices: pd.DataFrame) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for a, b, label in _OU_PAIRS:
        if a not in prices.columns or b not in prices.columns:
            continue
        df = prices[[a, b]].loc["2018-01-01":].dropna()
        df = df[(df[a] > 0.0) & (df[b] > 0.0)]
        if len(df) < 252:
            continue
        la = np.log(df[a].to_numpy(dtype=float))
        lb = np.log(df[b].to_numpy(dtype=float))
        X = np.column_stack([np.ones(len(lb)), lb])
        alpha, beta = np.linalg.lstsq(X, la, rcond=None)[0]
        spread = la - (alpha + beta * lb)

        # Discrete OU regression: ds_t = mu + lam * s_{t-1} + eps_t
        y = np.diff(spread)
        x_lag = spread[:-1]
        X_ou = np.column_stack([np.ones(len(x_lag)), x_lag])
        coef = np.linalg.lstsq(X_ou, y, rcond=None)[0]
        mu, lam = float(coef[0]), float(coef[1])
        resid = y - (X_ou @ coef)
        dof = max(len(y) - 2, 1)
        s2 = float(np.sum(resid ** 2) / dof)
        xtx_inv = np.linalg.inv(X_ou.T @ X_ou + np.eye(2) * 1e-12)
        se_lam = math.sqrt(max(s2 * float(xtx_inv[1, 1]), 1e-18))
        t_stat = lam / se_lam

        hl = (-math.log(2.0) / lam) if lam < -1e-4 else 999.0
        hl_capped = min(999.0, max(1.0, hl))

        win = min(126, len(spread))
        s_win = spread[-win:]
        sd = float(np.std(s_win, ddof=1))
        z_cur = (float(spread[-1]) - float(np.mean(s_win))) / sd if sd > 1e-8 else 0.0

        if hl_capped <= 120.0 and t_stat <= -2.0:
            verdict = "MEAN_REV"
            note = "เหมาะเทรด Pairs / Grid Reversion"
        elif hl_capped <= 200.0 and t_stat <= -1.5:
            verdict = "SLOW"
            note = "ดึงกลับช้า ใช้เป็น Hedge ระยะกลางได้"
        else:
            verdict = "NON_STATIONARY"
            note = "Spread หลุดกรอบ ไม่ควรเทรดสวนกลับ"

        rows.append(
            {
                "pair": f"{a}/{b}",
                "asset_a": a,
                "asset_b": b,
                "category": label,
                "bars": int(len(df)),
                "hedge_beta": round(float(beta), 2),
                "half_life_d": round(hl_capped, 1),
                "t_stat": round(float(t_stat), 2),
                "z_score_126d": round(float(z_cur), 2),
                "verdict": verdict,
                "note_th": note,
            }
        )
    rows.sort(key=lambda r: r["half_life_d"])
    return rows


def _build_cppi_lab_module(prices: pd.DataFrame) -> dict[str, Any]:
    cols = [c for c in ["QQQ", "SPY", "SHY"] if c in prices.columns]
    wk_px = prices[cols].loc["2012-01-01":].resample("W-FRI").last().dropna(how="any")
    wk_rets = wk_px.pct_change().dropna()
    dates = [d.strftime("%Y-%m-%d") for d in wk_rets.index]
    rets_map = {c: [round(float(v), 5) for v in wk_rets[c].to_numpy()] for c in cols}
    rf_rets = rets_map.get("SHY", [0.0006] * len(dates))
    default_asset = "QQQ" if "QQQ" in rets_map else (cols[0] if cols else "SPY")
    default_sim = cockpit_pure.simulate_cppi_pure(
        dates=dates,
        risky_rets=rets_map.get(default_asset, []),
        rf_rets=rf_rets,
        floor_pct=85.0,
        multiplier=4.0,
        asset_label=default_asset,
    )
    return {
        "assets": [c for c in ["QQQ", "SPY"] if c in rets_map],
        "weekly_dates": dates,
        "weekly_rets": rets_map,
        "default_asset": default_asset,
        "default_floor_pct": 85.0,
        "default_multiplier": 4.0,
        "default_sim": default_sim,
    }


def _summarize_promoted(saved_backtests: dict[str, Any]) -> list[dict[str, Any]]:
    meta_specs = [
        ("tb_residual_mom", "Residual Momentum 73 Stocks", "Blitz, Huij & Martens (2011)"),
        ("tb_afml_metalabel", "AFML Meta-Labeling Trend", "López de Prado (2018)"),
        ("tb_cppi_cushion", "CPPI Dynamic Cushion Insurance", "Perold (1986) / Black & Jones (1987)"),
    ]
    out: list[dict[str, Any]] = []
    for sid, label, ref in meta_specs:
        bt = saved_backtests.get(sid) or {}
        m = bt.get("metrics") or {}
        f = m.get("full") or {}
        o = m.get("out_of_sample") or {}
        ev = m.get("evaluation") or {}
        out.append(
            {
                "id": sid,
                "label": label,
                "citation": ref,
                "passed": bool(bt.get("passed", False)),
                "grade": str(ev.get("grade") or "-"),
                "cagr_pct": round(float(f.get("cagr_pct") or 0.0), 2),
                "oos_cagr_pct": round(float(o.get("cagr_pct") or 0.0), 2),
                "sharpe": round(float(f.get("sharpe") or 0.0), 2),
                "oos_sharpe": round(float(o.get("sharpe") or 0.0), 2),
                "max_dd_pct": round(float(f.get("max_drawdown_pct") or 0.0), 2),
            }
        )
    return out


def build_textbook_lab_report(
    prices: pd.DataFrame,
    saved_backtests: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build complete System 8 Textbook & Global Quant Models Lab snapshot payload."""
    saved = saved_backtests or {}
    as_of = prices.index[-1].strftime("%Y-%m-%d") if len(prices) else ""
    payload = {
        "as_of_date": as_of,
        "promoted_strategies": _summarize_promoted(saved),
        "black_litterman": _build_black_litterman_module(prices),
        "marchenko_pastur": _build_marchenko_pastur_module(prices),
        "ou_halflife_scanner": _build_ou_halflife_scanner(prices),
        "fundamental_law_default": cockpit_pure.compute_fundamental_law_pure(
            ic=0.05, breadth=100, tc=0.80, active_vol_pct=12.0
        ),
        "cppi_lab": _build_cppi_lab_module(prices),
    }
    return sanitize_json(payload)
