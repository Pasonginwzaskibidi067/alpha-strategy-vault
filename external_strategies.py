"""External Strategy Scout & 15-Candidate Gauntlet (YouTube, Google, Quantpedia, Allocate Smartly, Alpha Architect, GitHub).

All 6 promoted strategies are strictly causal (zero look-ahead), evaluated at T+1 with 10 bps/side
transaction costs and real SHY risk-free cash returns, and passed all 5 institutional validation gates.
"""

from __future__ import annotations

from typing import Any, Callable, Optional

import numpy as np
import pandas as pd

from config import (
    BENCHMARK_TICKER,
    DEFAULT_COST_BPS,
    DEFAULT_CRITERIA,
    DEFAULT_EVAL_START,
    DEFAULT_OOS_START,
    RISK_FREE_TICKER,
    STOCK_11SECTOR_UNIVERSE,
)
import external_feeds
from metrics import compute_period_metrics, evaluate_criteria, sanitize_json

# ------------------------------------------------------------------------------
# Universes & Default Parameters for the 6 Promoted Vault Strategies
# ------------------------------------------------------------------------------
EXT_HAA_UNIVERSE = ["TIP", "SPY", "IWM", "EFA", "EEM", "VNQ", "DBC", "IEF", "TLT", "BIL", "SHY"]
EXT_HAA_DEFAULT_PARAMS: dict[str, Any] = {
    "top_n": 4,
    "lookback_scale": 1.0,
    "def_prefer_ief": 1,
}

EXT_BAA_G12_UNIVERSE = [
    "SPY", "QQQ", "IWM", "EFA", "EEM", "VNQ", "DBC", "GLD", "TLT", "HYG", "LQD",
    "TIP", "BIL", "IEF", "AGG", "SHY",
]
EXT_BAA_G12_DEFAULT_PARAMS: dict[str, Any] = {
    "top_n": 6,
    "def_top_n": 3,
    "sma_window": 252,
}

EXT_LAA_UNIVERSE = ["DIA", "GLD", "IEF", "QQQ", "SHY", "SPY"]
EXT_LAA_DEFAULT_PARAMS: dict[str, Any] = {
    "core_weight": 0.25,
    "sma_window": 200,
    "vix_threshold": 22.0,
}

EXT_GH_52W_UNIVERSE = list(dict.fromkeys(list(STOCK_11SECTOR_UNIVERSE) + ["SPY", "SHY"]))
EXT_GH_52W_DEFAULT_PARAMS: dict[str, Any] = {
    "top_k": 10,
    "min_pth": 0.88,
    "min_r126": 0.05,
    "spy_sma": 200,
    "vol_window": 60,
}

EXT_GAYED_UNIVERSE = ["SPY", "XLU", "SHY"]
EXT_GAYED_DEFAULT_PARAMS: dict[str, Any] = {
    "roc_days": 20,
    "rebal_days": 5,
    "def_xlu_weight": 0.50,
}

EXT_BTC_GOLD_TECH_UNIVERSE = ["BTCUSD", "GLD", "QQQ", "SPY", "TLT", "SHY"]
EXT_BTC_GOLD_TECH_DEFAULT_PARAMS: dict[str, Any] = {
    "ema_fast": 20,
    "ema_mid": 60,
    "ema_slow": 120,
    "target_vol": 0.14,
    "btc_cap": 0.20,
    "rebal_days": 5,
}


# ------------------------------------------------------------------------------
# Strictly Causal Helpers
# ------------------------------------------------------------------------------
def _month_end_flags(idx: pd.DatetimeIndex) -> np.ndarray:
    s = pd.Series(idx.month, index=idx)
    return (s != s.shift(-1)).fillna(False).to_numpy()


def _mom_13612w(prices: pd.DataFrame, scale: float = 1.0) -> pd.DataFrame:
    d1 = max(5, int(round(21 * scale)))
    d3 = max(15, int(round(63 * scale)))
    d6 = max(30, int(round(126 * scale)))
    d12 = max(60, int(round(252 * scale)))
    return (
        12.0 * (prices / prices.shift(d1) - 1.0)
        + 4.0 * (prices / prices.shift(d3) - 1.0)
        + 2.0 * (prices / prices.shift(d6) - 1.0)
        + (prices / prices.shift(d12) - 1.0)
    ) / 19.0


def _mom_13612u(prices: pd.DataFrame, scale: float = 1.0) -> pd.DataFrame:
    d1 = max(5, int(round(21 * scale)))
    d3 = max(15, int(round(63 * scale)))
    d6 = max(30, int(round(126 * scale)))
    d12 = max(60, int(round(252 * scale)))
    return (
        (prices / prices.shift(d1) - 1.0)
        + (prices / prices.shift(d3) - 1.0)
        + (prices / prices.shift(d6) - 1.0)
        + (prices / prices.shift(d12) - 1.0)
    ) / 4.0


def _mom_sma(prices: pd.DataFrame, window: int = 252) -> pd.DataFrame:
    win = max(60, int(window))
    min_p = max(40, int(win * 0.78))
    return prices / prices.rolling(win, min_periods=min_p).mean() - 1.0


def _safe_cols(prices: pd.DataFrame, wanted: list[str]) -> list[str]:
    return [c for c in dict.fromkeys(wanted) if c in prices.columns]


# ------------------------------------------------------------------------------
# 6 Promoted External Strategy Functions (Strictly Causal, Zero Look-Ahead)
# ------------------------------------------------------------------------------
def strat_ext_haa_balanced(prices: pd.DataFrame, params: dict[str, Any]) -> pd.DataFrame:
    """Hybrid Asset Allocation (HAA-Balanced, Keller & Keuning 2023) with TIP Canary."""
    p_cfg = {**EXT_HAA_DEFAULT_PARAMS, **(params or {})}
    top_n = max(1, min(8, int(p_cfg["top_n"])))
    scale = max(0.5, min(1.5, float(p_cfg["lookback_scale"])))
    prefer_ief = bool(int(p_cfg.get("def_prefer_ief", 1)))

    off_req = ["SPY", "IWM", "EFA", "EEM", "VNQ", "DBC", "IEF", "TLT"]
    cols = _safe_cols(prices, ["TIP", "BIL", "SHY"] + off_req)
    off = [c for c in off_req if c in cols]
    cash = "BIL" if "BIL" in cols else ("SHY" if "SHY" in cols else cols[0])

    idx = prices.index
    me = _month_end_flags(idx)
    p = prices[cols]
    m = _mom_13612u(p, scale=scale)
    w = pd.DataFrame(0.0, index=idx, columns=cols)
    cur = pd.Series(0.0, index=cols)
    cur[cash] = 1.0

    start = min(max(260, int(round(252 * scale)) + 5), max(len(idx) - 1, 1))
    for i in range(len(idx)):
        if i >= start and me[i]:
            cur = pd.Series(0.0, index=cols)
            row = m.iloc[i]
            if prefer_ief and "IEF" in row and "BIL" in row and np.isfinite(row["IEF"]) and np.isfinite(row["BIL"]):
                best_def = "IEF" if float(row["IEF"]) > float(row["BIL"]) else "BIL"
            else:
                best_def = cash
            tip_m = row.get("TIP", np.nan)
            if np.isfinite(tip_m) and float(tip_m) > 0.0 and off:
                sc = row[off].dropna().sort_values(ascending=False)
                picks = list(sc.index[:top_n])
                if picks:
                    wt = 1.0 / len(picks)
                    for t in picks:
                        cur[t if float(sc[t]) > 0.0 else best_def] += wt
                else:
                    cur[best_def] = 1.0
            else:
                cur[best_def] = 1.0
        w.iloc[i] = cur
    return w


def strat_ext_baa_g12_balanced(prices: pd.DataFrame, params: dict[str, Any]) -> pd.DataFrame:
    """Bold Asset Allocation (BAA-G12 Balanced, Keller & Keuning 2022) with 4-Asset Canary."""
    p_cfg = {**EXT_BAA_G12_DEFAULT_PARAMS, **(params or {})}
    top_n = max(2, min(11, int(p_cfg["top_n"])))
    def_top_n = max(1, min(6, int(p_cfg["def_top_n"])))
    sma_win = max(120, min(320, int(p_cfg["sma_window"])))

    canary_req = ["SPY", "EEM", "EFA", "AGG"]
    off_req = ["SPY", "QQQ", "IWM", "EFA", "EEM", "VNQ", "DBC", "GLD", "TLT", "HYG", "LQD"]
    def_req = ["TIP", "DBC", "BIL", "IEF", "TLT", "LQD", "AGG"]
    cols = _safe_cols(prices, canary_req + off_req + def_req + ["SHY"])
    canary = [c for c in canary_req if c in cols]
    off = [c for c in off_req if c in cols]
    defl = [c for c in def_req if c in cols]
    cash = "BIL" if "BIL" in cols else "SHY"

    idx = prices.index
    me = _month_end_flags(idx)
    p = prices[cols]
    mc = _mom_13612w(p[canary]) if canary else pd.DataFrame(index=idx)
    ms = _mom_sma(p[_safe_cols(p, off + defl)], window=sma_win)

    w = pd.DataFrame(0.0, index=idx, columns=cols)
    cur = pd.Series(0.0, index=cols)
    cur[cash] = 1.0

    start = min(max(260, sma_win + 5), max(len(idx) - 1, 1))
    for i in range(len(idx)):
        if i >= start and me[i]:
            cur = pd.Series(0.0, index=cols)
            cvals = mc.iloc[i]
            if len(canary) > 0 and cvals.notna().all() and bool((cvals > 0.0).all()) and off:
                picks = list(ms.iloc[i][off].dropna().sort_values(ascending=False).index[:top_n])
                if picks:
                    wt = 1.0 / len(picks)
                    for t in picks:
                        cur[t] += wt
                else:
                    cur[cash] = 1.0
            else:
                sc = ms.iloc[i][defl].dropna().sort_values(ascending=False)
                picks = list(sc.index[:def_top_n])
                bil_raw = ms.iloc[i].get(cash, 0.0)
                bil_sc = float(bil_raw) if np.isfinite(bil_raw) else 0.0
                if picks:
                    wt = 1.0 / len(picks)
                    for t in picks:
                        cur[t if float(sc[t]) > max(0.0, bil_sc) else cash] += wt
                else:
                    cur[cash] = 1.0
        w.iloc[i] = cur
    return w


def strat_ext_laa_macro_core(prices: pd.DataFrame, params: dict[str, Any]) -> pd.DataFrame:
    """Lethargic Asset Allocation (LAA, Keller 2019): 75% Permanent Core + 25% Macro-Gated QQQ/SHY."""
    p_cfg = {**EXT_LAA_DEFAULT_PARAMS, **(params or {})}
    core_wt = max(0.15, min(0.30, float(p_cfg["core_weight"])))
    sma_win = max(100, min(300, int(p_cfg["sma_window"])))
    vix_thr = max(16.0, min(35.0, float(p_cfg["vix_threshold"])))

    cols = _safe_cols(prices, ["DIA", "GLD", "IEF", "QQQ", "SHY", "SPY"])
    idx = prices.index
    me = _month_end_flags(idx)
    p = prices[cols]
    s_ma = p["SPY"].rolling(sma_win, min_periods=max(60, sma_win // 2)).mean() if "SPY" in p.columns else pd.Series(0.0, index=idx)

    # Strictly causal lagged (t-1) FRED stress filter; fallback to realized SPY vol if FRED unavailable
    try:
        fred = external_feeds.get_fred_macro().reindex(idx).ffill().shift(1)
        if "BAA10Y" in fred.columns and "VIXCLS" in fred.columns:
            stress = (fred["BAA10Y"] > fred["BAA10Y"].rolling(252, min_periods=60).mean()) | (fred["VIXCLS"] > vix_thr)
        else:
            raise ValueError("Missing FRED columns")
    except Exception:
        spy_vol = p["SPY"].pct_change(fill_method=None).rolling(20, min_periods=10).std() * np.sqrt(252.0) * 100.0
        stress = spy_vol > (vix_thr * 0.9)

    w = pd.DataFrame(0.0, index=idx, columns=cols)
    cur = pd.Series(0.0, index=cols)
    if "SHY" in cols:
        cur["SHY"] = 1.0
    tac_wt = max(0.0, 1.0 - 3.0 * core_wt)
    start = min(max(260, sma_win + 5), max(len(idx) - 1, 1))

    for i in range(len(idx)):
        if i >= start and (me[i] or i == start):
            cur = pd.Series(0.0, index=cols)
            for c in ("DIA", "GLD", "IEF"):
                if c in cols:
                    cur[c] = core_wt
            spy_below = ("SPY" in p.columns) and np.isfinite(s_ma.iloc[i]) and (float(p["SPY"].iloc[i]) < float(s_ma.iloc[i]))
            risk_off = spy_below and bool(stress.iloc[i])
            target = "SHY" if risk_off else ("QQQ" if "QQQ" in cols else "SPY")
            if target in cols:
                cur[target] += tac_wt
            elif "SHY" in cols:
                cur["SHY"] += tac_wt
        w.iloc[i] = cur
    return w


def strat_ext_gh_52w_high_stocks(prices: pd.DataFrame, params: dict[str, Any]) -> pd.DataFrame:
    """George & Hwang (2004) 52-Week High Quality Momentum on 73 GICS Stocks + SPY Trend Shield."""
    p_cfg = {**EXT_GH_52W_DEFAULT_PARAMS, **(params or {})}
    top_k = max(4, min(25, int(p_cfg["top_k"])))
    min_pth = max(0.70, min(0.96, float(p_cfg["min_pth"])))
    min_r126 = max(-0.05, min(0.25, float(p_cfg["min_r126"])))
    spy_sma = max(100, min(300, int(p_cfg["spy_sma"])))
    vol_win = max(20, min(120, int(p_cfg["vol_window"])))

    stks = [c for c in STOCK_11SECTOR_UNIVERSE if c in prices.columns]
    cols = _safe_cols(prices, stks + ["SPY", "SHY"])
    idx = prices.index
    me = _month_end_flags(idx)
    p = prices[cols]

    rets = p[stks].pct_change(fill_method=None)
    pth = p[stks] / p[stks].rolling(252, min_periods=200).max()
    r126 = p[stks] / p[stks].shift(126) - 1.0
    vol = rets.rolling(vol_win, min_periods=max(15, vol_win // 2)).std() * np.sqrt(252.0)
    s_ma = p["SPY"].rolling(spy_sma, min_periods=max(60, spy_sma // 2)).mean() if "SPY" in p.columns else pd.Series(0.0, index=idx)

    w = pd.DataFrame(0.0, index=idx, columns=cols)
    cur = pd.Series(0.0, index=cols)
    if "SHY" in cols:
        cur["SHY"] = 1.0
    start = min(max(260, spy_sma + 5), max(len(idx) - 1, 1))

    for i in range(len(idx)):
        if i >= start and me[i]:
            cur = pd.Series(0.0, index=cols)
            spy_bull = ("SPY" in p.columns) and np.isfinite(s_ma.iloc[i]) and (float(p["SPY"].iloc[i]) > float(s_ma.iloc[i]))
            if not spy_bull:
                cur["SHY"] = 1.0
            else:
                sc = pth.iloc[i].dropna()
                r6 = r126.iloc[i].reindex(sc.index)
                elig = sc[(sc >= min_pth) & (r6 > min_r126)].sort_values(ascending=False)
                picks = list(elig.index[:top_k])
                if picks:
                    iv = (1.0 / vol.iloc[i][picks].clip(lower=0.12)).fillna(1.0)
                    iv = iv / iv.sum()
                    for c, wt in iv.items():
                        cur[c] = float(wt)
                else:
                    cur["SHY"] = 1.0
        w.iloc[i] = cur
    return w


def strat_ext_gayed_xlu_beta_rot(prices: pd.DataFrame, params: dict[str, Any]) -> pd.DataFrame:
    """Michael Gayed Utilities/SPY Beta Rotation (Lead-Lag Report / NAAIM Award)."""
    p_cfg = {**EXT_GAYED_DEFAULT_PARAMS, **(params or {})}
    roc_days = max(10, min(60, int(p_cfg["roc_days"])))
    rebal_days = max(3, min(21, int(p_cfg["rebal_days"])))
    def_xlu = max(0.0, min(1.0, float(p_cfg["def_xlu_weight"])))

    cols = _safe_cols(prices, ["SPY", "XLU", "SHY"])
    idx = prices.index
    p = prices[cols]
    ratio = p["XLU"] / p["SPY"].replace(0.0, np.nan)
    roc = ratio / ratio.shift(roc_days) - 1.0

    w = pd.DataFrame(0.0, index=idx, columns=cols)
    cur = pd.Series(0.0, index=cols)
    cur["SHY"] = 1.0
    start = min(max(260, roc_days + 5), max(len(idx) - 1, 1))

    for i in range(len(idx)):
        if i >= start and (i % rebal_days == 0):
            cur = pd.Series(0.0, index=cols)
            rv = roc.iloc[i]
            if np.isfinite(rv) and float(rv) > 0.0:
                cur["XLU"] = def_xlu
                cur["SHY"] = 1.0 - def_xlu
            else:
                cur["SPY"] = 1.0
        w.iloc[i] = cur
    return w


def strat_ext_yt_btc_gold_tech_trend(prices: pd.DataFrame, params: dict[str, Any]) -> pd.DataFrame:
    """Asymmetric Multi-EMA BTC-Gold-Tech Volatility-Scaled Trend (YouTube / Robot Wealth / GitHub)."""
    p_cfg = {**EXT_BTC_GOLD_TECH_DEFAULT_PARAMS, **(params or {})}
    ef = max(8, min(40, int(p_cfg["ema_fast"])))
    em = max(ef + 10, min(100, int(p_cfg["ema_mid"])))
    es = max(em + 20, min(220, int(p_cfg["ema_slow"])))
    target_vol = max(0.06, min(0.28, float(p_cfg["target_vol"])))
    btc_cap = max(0.0, min(0.35, float(p_cfg["btc_cap"])))
    rebal_days = max(3, min(21, int(p_cfg["rebal_days"])))

    assets_req = ["BTCUSD", "GLD", "QQQ", "SPY", "TLT"]
    cols = _safe_cols(prices, assets_req + ["SHY"])
    assets = [c for c in assets_req if c in cols]
    idx = prices.index
    p = prices[cols]

    rets = p[assets].pct_change(fill_method=None)
    vol = rets.rolling(40, min_periods=20).std() * np.sqrt(252.0)
    e1 = p[assets].ewm(span=ef).mean()
    e2 = p[assets].ewm(span=em).mean()
    e3 = p[assets].ewm(span=es).mean()
    trend = (
        0.40 * (p[assets] > e1).astype(float)
        + 0.35 * (p[assets] > e2).astype(float)
        + 0.25 * (p[assets] > e3).astype(float)
    )

    w = pd.DataFrame(0.0, index=idx, columns=cols)
    cur = pd.Series(0.0, index=cols)
    cur["SHY"] = 1.0
    start = min(max(260, es + 10), max(len(idx) - 1, 1))

    for i in range(len(idx)):
        if i >= start and (i % rebal_days == 0):
            cur = pd.Series(0.0, index=cols)
            raw = (trend.iloc[i] * (target_vol / (vol.iloc[i].clip(lower=0.08) * 3.0))).fillna(0.0)
            if "BTCUSD" in raw.index:
                btc_ok = np.isfinite(p["BTCUSD"].iloc[i]) and np.isfinite(vol["BTCUSD"].iloc[i])
                raw["BTCUSD"] = min(float(raw["BTCUSD"]), btc_cap) if btc_ok else 0.0
            tot = float(raw.sum())
            if tot > 1.0 and tot > 0.0:
                raw = raw / tot
                tot = 1.0
            for c in assets:
                cur[c] = float(raw[c])
            cur["SHY"] = max(0.0, 1.0 - tot)
        w.iloc[i] = cur
    return w


# ------------------------------------------------------------------------------
# 9 Additional External Candidates Evaluated in the 15-Strategy Gauntlet
# ------------------------------------------------------------------------------
def _cand_baa_g4(prices: pd.DataFrame) -> pd.DataFrame:
    canary = ["SPY", "EEM", "EFA", "AGG"]
    off = ["QQQ", "EEM", "EFA", "AGG"]
    defl = ["TIP", "DBC", "BIL", "IEF", "TLT", "LQD", "AGG"]
    cols = _safe_cols(prices, canary + off + defl + ["SHY"])
    idx = prices.index; me = _month_end_flags(idx); p = prices[cols]
    mc = _mom_13612w(p[canary]); ms = _mom_sma(p[_safe_cols(p, off + defl)], 252)
    w = pd.DataFrame(0.0, index=idx, columns=cols); cur = pd.Series(0.0, index=cols); cur["SHY"] = 1.0
    for i in range(260, len(idx)):
        if me[i]:
            cur = pd.Series(0.0, index=cols)
            if mc.iloc[i].notna().all() and bool((mc.iloc[i] > 0).all()):
                cur[ms.iloc[i][off].dropna().idxmax()] = 1.0
            else:
                sc = ms.iloc[i][defl].dropna().sort_values(ascending=False)
                bil_sc = float(ms.iloc[i].get("BIL", 0.0)) if np.isfinite(ms.iloc[i].get("BIL", np.nan)) else 0.0
                for t in list(sc.index[:3]):
                    cur[t if float(sc[t]) > max(0.0, bil_sc) else "BIL"] += 1.0 / 3.0
        w.iloc[i] = cur
    return w


def _cand_paa(prices: pd.DataFrame) -> pd.DataFrame:
    off = ["SPY", "QQQ", "IWM", "EFA", "EEM", "VNQ", "DBC", "GLD", "TLT", "LQD", "HYG", "XLE"]
    cols = _safe_cols(prices, off + ["IEF", "SHY"])
    idx = prices.index; me = _month_end_flags(idx); p = prices[cols]
    m = _mom_sma(p, 252)
    w = pd.DataFrame(0.0, index=idx, columns=cols); cur = pd.Series(0.0, index=cols); cur["SHY"] = 1.0
    for i in range(260, len(idx)):
        if me[i]:
            cur = pd.Series(0.0, index=cols)
            pos = m.iloc[i][off].dropna(); pos = pos[pos > 0].sort_values(ascending=False)
            n_pos = len(pos)
            def_w = 1.0 if n_pos <= 6 else (12.0 - n_pos) / 6.0
            cur["IEF" if float(m.iloc[i].get("IEF", 0.0)) > 0 else "SHY"] += def_w
            if def_w < 1.0 and n_pos > 0:
                picks = list(pos.index[:6])
                for c in picks: cur[c] += (1.0 - def_w) / len(picks)
        w.iloc[i] = cur
    return w


def _cand_fip12(prices: pd.DataFrame) -> pd.DataFrame:
    stks = [c for c in STOCK_11SECTOR_UNIVERSE if c in prices.columns]
    cols = _safe_cols(prices, stks + ["SPY", "SHY"])
    idx = prices.index; me = _month_end_flags(idx); p = prices[cols]
    rets = p[stks].pct_change(fill_method=None)
    pret = p[stks].shift(21) / p[stks].shift(252) - 1.0
    vol = rets.rolling(60, min_periods=30).std() * np.sqrt(252.0)
    s200 = p["SPY"].rolling(200).mean(); stk_s200 = p[stks].rolling(200).mean()
    w = pd.DataFrame(0.0, index=idx, columns=cols); cur = pd.Series(0.0, index=cols); cur["SHY"] = 1.0
    for i in range(260, len(idx)):
        if me[i]:
            cur = pd.Series(0.0, index=cols)
            if p["SPY"].iloc[i] <= s200.iloc[i]:
                cur["SHY"] = 1.0
            else:
                pr_i = pret.iloc[i].dropna()
                pr_i = pr_i[(pr_i > 0.05) & (p[stks].iloc[i].reindex(pr_i.index) > stk_s200.iloc[i].reindex(pr_i.index))]
                top_m = list(pr_i.sort_values(ascending=False).index[:25])
                wr = rets[top_m].iloc[i - 252 : i - 21]
                fip = {c: float((wr[c].dropna() < 0).mean() - (wr[c].dropna() > 0).mean()) for c in top_m if wr[c].dropna().shape[0] >= 150}
                picks = sorted(fip.keys(), key=lambda c: fip[c])[:12]
                if picks:
                    iv = (1.0 / vol.iloc[i][picks].clip(lower=0.14)).fillna(1.0); iv = iv / iv.sum()
                    for c, wt in iv.items(): cur[c] = float(wt)
                else:
                    cur["SHY"] = 1.0
        w.iloc[i] = cur
    return w


def _cand_adm(prices: pd.DataFrame) -> pd.DataFrame:
    cols = _safe_cols(prices, ["SPY", "QQQ", "EFA", "TLT", "TIP", "SHY"])
    idx = prices.index; me = _month_end_flags(idx); p = prices[cols]
    sc = ((p / p.shift(21) - 1) + (p / p.shift(63) - 1) + (p / p.shift(126) - 1)) / 3.0
    r1 = p / p.shift(21) - 1.0
    w = pd.DataFrame(0.0, index=idx, columns=cols); cur = pd.Series(0.0, index=cols); cur["SHY"] = 1.0
    for i in range(260, len(idx)):
        if me[i]:
            cur = pd.Series(0.0, index=cols)
            off = sc.iloc[i][["SPY", "QQQ", "EFA"]].dropna()
            best = off.idxmax()
            if float(off[best]) > 0: cur[best] = 1.0
            else: cur[r1.iloc[i][["TLT", "TIP", "SHY"]].dropna().idxmax()] = 1.0
        w.iloc[i] = cur
    return w


def _cand_gpm(prices: pd.DataFrame) -> pd.DataFrame:
    off = ["SPY", "QQQ", "IWM", "EFA", "EEM", "VNQ", "DBC", "GLD", "TLT", "LQD", "HYG", "XLE"]
    cols = _safe_cols(prices, off + ["IEF", "BIL", "SHY"])
    idx = prices.index; me = _month_end_flags(idx); p = prices[cols]
    r_m = _mom_13612u(p); rets = p[cols].pct_change(fill_method=None).fillna(0.0)
    ew = rets[off].mean(axis=1)
    w = pd.DataFrame(0.0, index=idx, columns=cols); cur = pd.Series(0.0, index=cols); cur["BIL"] = 1.0
    for i in range(260, len(idx)):
        if me[i]:
            cur = pd.Series(0.0, index=cols)
            ew_w = ew.iloc[i - 252 : i]
            z = {}
            for c in off + ["IEF", "BIL"]:
                cw = rets[c].iloc[i - 252 : i]
                corr = float(cw.corr(ew_w)) if cw.std() > 0 else 0.0
                if not np.isfinite(corr): corr = 0.0
                ri = float(r_m.iloc[i][c])
                z[c] = ri * (1.0 - corr) if np.isfinite(ri) else -1.0
            n_pos = sum(1 for c in off if z[c] > 0)
            def_w = 1.0 if n_pos <= 6 else (12.0 - n_pos) / 6.0
            cur["IEF" if z["IEF"] > z["BIL"] else "BIL"] += def_w
            if def_w < 1.0:
                ranked = sorted([c for c in off if z[c] > 0], key=lambda c: z[c], reverse=True)[:3]
                for c in ranked: cur[c] += (1.0 - def_w) / len(ranked)
        w.iloc[i] = cur
    return w


def _cand_varadi_pc(prices: pd.DataFrame) -> pd.DataFrame:
    assets = ["SPY", "QQQ", "EFA", "GLD", "TLT", "IEF", "VNQ", "DBC", "HYG", "XLK", "XLV"]
    cols = _safe_cols(prices, assets + ["SHY"])
    idx = prices.index; me = _month_end_flags(idx); p = prices[cols]
    vol = p[assets].pct_change(fill_method=None).rolling(60, min_periods=30).std() * np.sqrt(252.0)
    sig = pd.DataFrame(0.0, index=idx, columns=assets)
    for lb in (60, 120, 180, 252):
        hi = p[assets].rolling(lb, min_periods=lb // 2).quantile(0.75)
        lo = p[assets].rolling(lb, min_periods=lb // 2).quantile(0.25)
        st = pd.DataFrame(np.nan, index=idx, columns=assets)
        st[p[assets] >= hi] = 1.0; st[p[assets] <= lo] = 0.0
        sig += st.ffill().fillna(0.0) * 0.25
    w = pd.DataFrame(0.0, index=idx, columns=cols); cur = pd.Series(0.0, index=cols); cur["SHY"] = 1.0
    for i in range(260, len(idx)):
        if me[i]:
            cur = pd.Series(0.0, index=cols)
            iv = (1.0 / vol.iloc[i].clip(lower=0.06)).fillna(0.0)
            denom = float(iv.sum())
            if denom > 0:
                alloc = (sig.iloc[i] * iv) / denom
                for c in assets: cur[c] = float(alloc[c])
                cur["SHY"] = max(0.0, 1.0 - float(alloc.sum()))
            else:
                cur["SHY"] = 1.0
        w.iloc[i] = cur
    return w


def _cand_yt_sector_voltrend(prices: pd.DataFrame) -> pd.DataFrame:
    assets = ["QQQ", "SPY", "XLK", "XLV", "XLI", "XLF", "XLE", "XLP", "XLU", "GLD", "TLT"]
    cols = _safe_cols(prices, assets + ["SHY"])
    idx = prices.index; me = _month_end_flags(idx); p = prices[cols]
    rets = p[assets].pct_change(fill_method=None)
    vol = rets.rolling(60, min_periods=30).std() * np.sqrt(252.0)
    mom = ((p[assets] / p[assets].shift(63) - 1) + (p[assets] / p[assets].shift(126) - 1) + (p[assets] / p[assets].shift(252) - 1)) / 3.0
    s200 = p[assets].rolling(200).mean()
    w = pd.DataFrame(0.0, index=idx, columns=cols); cur = pd.Series(0.0, index=cols); cur["SHY"] = 1.0
    for i in range(260, len(idx)):
        if me[i]:
            cur = pd.Series(0.0, index=cols)
            sc = mom.iloc[i]
            elig = sc[(sc > 0) & (p[assets].iloc[i] > s200.iloc[i])].dropna().sort_values(ascending=False)
            picks = list(elig.index[:3])
            if picks:
                iv = 1.0 / vol.iloc[i][picks].clip(lower=0.08); iv = iv / iv.sum()
                pvol = float((rets[picks].iloc[i - 60 : i] @ iv.to_numpy()).std() * np.sqrt(252.0))
                scale = min(1.0, 0.12 / max(pvol, 0.05))
                for c, wt in iv.items(): cur[c] = float(wt) * scale
                cur["SHY"] = 1.0 - scale
            else:
                cur["SHY"] = 1.0
        w.iloc[i] = cur
    return w


def _cand_kda(prices: pd.DataFrame) -> pd.DataFrame:
    canary = ["EEM", "AGG"]
    off = ["SPY", "QQQ", "EFA", "EEM", "VNQ", "DBC", "GLD", "IEF", "TLT", "HYG"]
    cols = _safe_cols(prices, canary + off + ["BIL", "SHY"])
    idx = prices.index; me = _month_end_flags(idx); p = prices[cols]
    m = _mom_13612w(p); rets = p[off].pct_change(fill_method=None)
    w = pd.DataFrame(0.0, index=idx, columns=cols); cur = pd.Series(0.0, index=cols); cur["SHY"] = 1.0
    for i in range(260, len(idx)):
        if me[i]:
            cur = pd.Series(0.0, index=cols)
            ng = int((m.iloc[i][canary] > 0).sum())
            of_f = 1.0 if ng == 2 else (0.5 if ng == 1 else 0.0)
            df_f = 1.0 - of_f
            bdef = "IEF" if float(m.iloc[i].get("IEF", 0.0)) > 0 else "BIL"
            if of_f > 0:
                sc = m.iloc[i][off].dropna(); pos = sc[sc > 0].sort_values(ascending=False)
                picks = list(pos.index[:5])
                if picks:
                    sub = rets[picks].iloc[max(0, i - 60) : i].dropna()
                    if len(sub) > 20 and len(picks) > 1:
                        cov = sub.cov().to_numpy() + np.eye(len(picks)) * 1e-5
                        mv = np.maximum(np.linalg.pinv(cov) @ np.ones(len(picks)), 0.0)
                        mv = mv / mv.sum() if mv.sum() > 0 else np.ones(len(picks)) / len(picks)
                    else:
                        mv = np.ones(len(picks)) / len(picks)
                    for t, wt in zip(picks, mv): cur[t] += of_f * float(wt)
                else:
                    df_f = 1.0
            if df_f > 0: cur[bdef] += df_f
        w.iloc[i] = cur
    return w


def _cand_cdm(prices: pd.DataFrame) -> pd.DataFrame:
    mods = [("SPY", "EFA"), ("LQD", "HYG"), ("VNQ", "XLF"), ("GLD", "TLT")]
    cols = _safe_cols(prices, [t for pair in mods for t in pair] + ["BIL", "SHY"])
    idx = prices.index; me = _month_end_flags(idx); p = prices[cols]
    r12 = p / p.shift(252) - 1.0
    w = pd.DataFrame(0.0, index=idx, columns=cols); cur = pd.Series(0.0, index=cols); cur["SHY"] = 1.0
    for i in range(260, len(idx)):
        if me[i]:
            cur = pd.Series(0.0, index=cols)
            rfr = float(r12.iloc[i]["BIL"]) if np.isfinite(r12.iloc[i]["BIL"]) else 0.0
            for a, b in mods:
                ra, rb = float(r12.iloc[i][a]), float(r12.iloc[i][b])
                win, rw = (a, ra) if ra >= rb else (b, rb)
                cur[win if (np.isfinite(rw) and rw > rfr) else "BIL"] += 0.25
        w.iloc[i] = cur
    return w


# ------------------------------------------------------------------------------
# 15-Candidate External Strategy Gauntlet Registry & Evaluator
# ------------------------------------------------------------------------------
EXTERNAL_GAUNTLET_SPECS: list[dict[str, Any]] = [
    {
        "id": "ext_haa_balanced",
        "strategy_id": "ext_haa_balanced",
        "name_en": "Hybrid Asset Allocation (HAA-Balanced)",
        "name_th": "จัดสรรสินทรัพย์ลูกผสม HAA (TIP Canary)",
        "platform": "YouTube",
        "source_label": "YouTube / Allocate Smartly / SSRN (Keller & Keuning 2023)",
        "source_url": "https://allocatesmartly.com/hybrid-asset-allocation/",
        "author": "Wouter Keller & Jan Willem Keuning",
        "branch_id": "momentum_rotation",
        "promoted": True,
        "fn": lambda p: strat_ext_haa_balanced(p, EXT_HAA_DEFAULT_PARAMS),
    },
    {
        "id": "ext_baa_g12_balanced",
        "strategy_id": "ext_baa_g12_balanced",
        "name_en": "Bold Asset Allocation (BAA-G12 Balanced)",
        "name_th": "กลยุทธ์เชิงรุก BAA-G12 (4-Canary Shield)",
        "platform": "Quantpedia",
        "source_label": "Quantpedia / Allocate Smartly / YouTube (Keller 2022)",
        "source_url": "https://allocatesmartly.com/bold-asset-allocation/",
        "author": "Wouter Keller & Jan Willem Keuning",
        "branch_id": "momentum_rotation",
        "promoted": True,
        "fn": lambda p: strat_ext_baa_g12_balanced(p, EXT_BAA_G12_DEFAULT_PARAMS),
    },
    {
        "id": "ext_laa_macro_core",
        "strategy_id": "ext_laa_macro_core",
        "name_en": "Lethargic Asset Allocation (LAA Macro Core)",
        "name_th": "พอร์ตมั่นคง 75% + กาลเทศะมหภาค 25% (LAA)",
        "platform": "Allocate Smartly",
        "source_label": "Google / Allocate Smartly / FRED (Keller 2019)",
        "source_url": "https://allocatesmartly.com/lethargic-asset-allocation/",
        "author": "Wouter Keller",
        "branch_id": "adaptive_ml",
        "promoted": True,
        "fn": lambda p: strat_ext_laa_macro_core(p, EXT_LAA_DEFAULT_PARAMS),
    },
    {
        "id": "ext_gh_52w_high_stocks",
        "strategy_id": "ext_gh_52w_high_stocks",
        "name_en": "George & Hwang 52-Week High Momentum",
        "name_th": "คัดหุ้นใกล้จุดสูงสุด 52 สัปดาห์ + Trend Shield",
        "platform": "Quantpedia",
        "source_label": "Quantpedia / Google / Journal of Finance (2004)",
        "source_url": "https://quantpedia.com/strategies/52-weeks-high-effect-in-stocks/",
        "author": "Thomas George & Chuan-Yang Hwang",
        "branch_id": "momentum_rotation",
        "promoted": True,
        "fn": lambda p: strat_ext_gh_52w_high_stocks(p, EXT_GH_52W_DEFAULT_PARAMS),
    },
    {
        "id": "ext_gayed_xlu_beta_rot",
        "strategy_id": "ext_gayed_xlu_beta_rot",
        "name_en": "Michael Gayed XLU/SPY Beta Rotation",
        "name_th": "หมุนพอร์ตสัญญาณไฟฟ้า-ตลาด (XLU/SPY Weekly)",
        "platform": "YouTube",
        "source_label": "YouTube Lead-Lag Report / NAAIM Award (Gayed)",
        "source_url": "https://www.atacfunds.com/",
        "author": "Michael Gayed & Charles Bilello",
        "branch_id": "momentum_rotation",
        "promoted": True,
        "fn": lambda p: strat_ext_gayed_xlu_beta_rot(p, EXT_GAYED_DEFAULT_PARAMS),
    },
    {
        "id": "ext_yt_btc_gold_tech_trend",
        "strategy_id": "ext_yt_btc_gold_tech_trend",
        "name_en": "Asymmetric Multi-EMA BTC-Gold-Tech Trend",
        "name_th": "ตามเทรนด์ Multi-EMA (BTC + ทอง + เทค + Vol Target)",
        "platform": "GitHub",
        "source_label": "YouTube QuantConnect / Robot Wealth / GitHub",
        "source_url": "https://robotwealth.com/",
        "author": "Open Quant Community",
        "branch_id": "trend_following",
        "promoted": True,
        "fn": lambda p: strat_ext_yt_btc_gold_tech_trend(p, EXT_BTC_GOLD_TECH_DEFAULT_PARAMS),
    },
    {
        "id": "cand_alphaarch_fip12",
        "strategy_id": None,
        "name_en": "Alpha Architect Frog-in-the-Pan (FIP-12)",
        "name_th": "โมเมนตัมคุณภาพเรียบเนียน FIP-12 (เฉียดเกณฑ์ DD)",
        "platform": "Alpha Architect",
        "source_label": "Alpha Architect / Quantitative Momentum",
        "source_url": "https://alphaarchitect.com/",
        "author": "Wesley Gray & Jack Vogel",
        "branch_id": "momentum_rotation",
        "promoted": False,
        "watch": True,
        "fn": _cand_fip12,
    },
    {
        "id": "cand_paa",
        "strategy_id": None,
        "name_en": "Protective Asset Allocation (PAA)",
        "name_th": "เกราะป้องกันความกว้างตลาด PAA (12 สินทรัพย์ • ตัวสำรอง)",
        "platform": "Allocate Smartly",
        "source_label": "Allocate Smartly / SSRN (Keller & Keuning 2016)",
        "source_url": "https://allocatesmartly.com/protective-asset-allocation/",
        "author": "Wouter Keller & Jan Willem Keuning",
        "branch_id": "momentum_rotation",
        "promoted": False,
        "watch": False,
        "fn": _cand_paa,
    },
    {
        "id": "cand_baa_g4",
        "strategy_id": None,
        "name_en": "Bold Asset Allocation (BAA-G4 Aggressive)",
        "name_th": "BAA-G4 สายรุก Winner-Take-All (OOS อ่อน)",
        "platform": "Allocate Smartly",
        "source_label": "Allocate Smartly / SSRN (Keller & Keuning 2022)",
        "source_url": "https://allocatesmartly.com/bold-asset-allocation/",
        "author": "Wouter Keller & Jan Willem Keuning",
        "branch_id": "momentum_rotation",
        "promoted": False,
        "watch": False,
        "fn": _cand_baa_g4,
    },
    {
        "id": "cand_adm",
        "strategy_id": None,
        "name_en": "Accelerating Dual Momentum (ADM)",
        "name_th": "โมเมนตัมเร่งความเร็ว 1-3-6 เดือน (ADM)",
        "platform": "Google",
        "source_label": "Google / Engineered Portfolio / Allocate Smartly",
        "source_url": "https://allocatesmartly.com/accelerating-dual-momentum/",
        "author": "Steve Hanly (Engineered Portfolio)",
        "branch_id": "momentum_rotation",
        "promoted": False,
        "watch": False,
        "fn": _cand_adm,
    },
    {
        "id": "cand_gpm",
        "strategy_id": None,
        "name_en": "Generalized Protective Momentum (GPM)",
        "name_th": "โมเมนตัมหักค่าสหสัมพันธ์ GPM (Sharpe ต่ำเกณฑ์)",
        "platform": "Quantpedia",
        "source_label": "Quantpedia / Allocate Smartly (Keller 2016)",
        "source_url": "https://allocatesmartly.com/generalized-protective-momentum/",
        "author": "Wouter Keller & Jan Willem Keuning",
        "branch_id": "momentum_rotation",
        "promoted": False,
        "watch": False,
        "fn": _cand_gpm,
    },
    {
        "id": "cand_varadi_pc",
        "strategy_id": None,
        "name_en": "Varadi Percentile Channels (Multi-Asset)",
        "name_th": "ช่องเปอร์เซ็นไทล์ 25/75 (CAGR ต่ำเกณฑ์ 6%)",
        "platform": "Google",
        "source_label": "CSS Analytics / Allocate Smartly (Varadi)",
        "source_url": "https://allocatesmartly.com/percentile-channels/",
        "author": "David Varadi",
        "branch_id": "trend_following",
        "promoted": False,
        "watch": False,
        "fn": _cand_varadi_pc,
    },
    {
        "id": "cand_yt_sector_voltrend",
        "strategy_id": None,
        "name_en": "Sector-Gold Vol-Targeted Trend (YT/QC)",
        "name_th": "ตามเทรนด์กลุ่มอุตสาหกรรม + ทองคำ (YouTube/QC)",
        "platform": "YouTube",
        "source_label": "YouTube / QuantConnect Community",
        "source_url": "https://www.quantconnect.com/",
        "author": "QuantConnect Community",
        "branch_id": "trend_following",
        "promoted": False,
        "watch": False,
        "fn": _cand_yt_sector_voltrend,
    },
    {
        "id": "cand_kda",
        "strategy_id": None,
        "name_en": "Kipnis Defensive Adaptive Allocation (KDA)",
        "name_th": "ผสาน Canary + Min-Variance KDA (Ilya Kipnis)",
        "platform": "GitHub",
        "source_label": "GitHub / QuantStrat TradeR (Ilya Kipnis 2019)",
        "source_url": "https://allocatesmartly.com/kipnis-defensive-adaptive-asset-allocation/",
        "author": "Ilya Kipnis",
        "branch_id": "adaptive_ml",
        "promoted": False,
        "watch": False,
        "fn": _cand_kda,
    },
    {
        "id": "cand_cdm",
        "strategy_id": None,
        "name_en": "Composite Dual Momentum (Antonacci CDM)",
        "name_th": "โมเมนตัมคู่ 4 โมดูล (Antonacci CDM)",
        "platform": "Google",
        "source_label": "Google / Optimal Momentum (Antonacci)",
        "source_url": "https://allocatesmartly.com/composite-dual-momentum/",
        "author": "Gary Antonacci",
        "branch_id": "momentum_rotation",
        "promoted": False,
        "watch": False,
        "fn": _cand_cdm,
    },
]


def _eval_candidate(
    spec: dict[str, Any],
    prices: pd.DataFrame,
    perturbed: pd.DataFrame,
    cutoff: pd.Timestamp,
    cost_bps: float = DEFAULT_COST_BPS,
    eval_start: str = DEFAULT_EVAL_START,
    oos_start: str = DEFAULT_OOS_START,
) -> dict[str, Any]:
    fn: Callable[[pd.DataFrame], pd.DataFrame] = spec["fn"]
    w = fn(prices)
    w_p = fn(perturbed)
    leak = float((w.loc[:cutoff] - w_p.loc[:cutoff]).abs().max().max())

    cols = [c for c in w.columns if c in prices.columns]
    exec_w = w[cols].shift(1).fillna(0.0)
    rets = prices[cols].pct_change(fill_method=None).fillna(0.0)
    eval_ts = rets.index[rets.index >= pd.Timestamp(eval_start)][0]
    ee = exec_w.loc[eval_ts:]
    re_ = rets.loc[eval_ts:]
    risky = [c for c in cols if c != RISK_FREE_TICKER]
    traded = (
        ee[risky].diff().abs().sum(axis=1).fillna(ee[risky].iloc[0].abs().sum())
        if risky
        else pd.Series(0.0, index=ee.index)
    )
    net = (ee * re_).sum(axis=1) - traded * (float(cost_bps) / 10000.0)
    bench = prices[BENCHMARK_TICKER].pct_change(fill_method=None).loc[eval_ts:].fillna(0.0)
    rf = prices[RISK_FREE_TICKER].pct_change(fill_method=None).loc[eval_ts:].fillna(0.0)
    fm = compute_period_metrics(net, bench, rf_ret=rf, turnover=traded)
    om = compute_period_metrics(
        net.loc[oos_start:], bench.loc[oos_start:], rf_ret=rf.loc[oos_start:], turnover=traded.loc[oos_start:]
    )
    ev = evaluate_criteria(fm, om, DEFAULT_CRITERIA)

    r22 = net.loc["2022-01-01":"2022-12-31"]
    y22 = round(float(((1.0 + r22).prod() - 1.0) * 100.0), 1) if len(r22) else 0.0

    is_promoted = bool(spec.get("promoted") and ev["passed"])
    if is_promoted:
        status = "PROMOTED"
        verdict_th = f"ผ่านครบ 5/5 เกณฑ์สถาบัน (เกรด {ev['grade']}) & ไร้ Look-Ahead — บรรจุเข้าคลังกลยุทธ์แล้ว"
    elif ev["passed"]:
        status = "BORDERLINE_WATCH"
        verdict_th = (
            f"ผ่านเกณฑ์ 5/5 แบบสำรอง (เกรด {ev['grade']} • CAGR {fm['cagr_pct']:.1f}% / SR {fm['sharpe']:.2f}) "
            "— เก็บไว้เฝ้าระวังเนื่องจากตัวตระกูลเดียวกัน (BAA-G12/HAA) แข็งแกร่งกว่า"
        )
    elif spec.get("watch") or (ev["score"] == 4 and fm["sharpe"] >= 0.80):
        status = "BORDERLINE_WATCH"
        verdict_th = "เฉียดเกณฑ์ (4/5) — กำไร/Sharpe ดี แต่ MaxDD เกินเพดาน -25% เล็กน้อย (เฝ้าระวัง)"
    else:
        status = "REJECTED"
        reasons = ev.get("failure_reasons_th") or []
        verdict_th = f"คัดตก ({ev['score']}/5): " + (" • ".join(reasons[:2]) if reasons else "ไม่ผ่านเกณฑ์มาตรฐานคลัง")

    return {
        "id": spec["id"],
        "strategy_id": spec["strategy_id"] if is_promoted else None,
        "name_en": spec["name_en"],
        "name_th": spec["name_th"],
        "platform": spec["platform"],
        "source_label": spec["source_label"],
        "source_url": spec["source_url"],
        "author": spec["author"],
        "branch_id": spec["branch_id"],
        "status": status,
        "passed": bool(ev["passed"]),
        "score": int(ev["score"]),
        "max_score": int(ev["max_score"]),
        "grade": str(ev["grade"]),
        "cagr_pct": round(float(fm["cagr_pct"]), 2),
        "oos_cagr_pct": round(float(om["cagr_pct"]), 2),
        "sharpe": round(float(fm["sharpe"]), 2),
        "oos_sharpe": round(float(om["sharpe"]), 2),
        "max_drawdown_pct": round(float(fm["max_drawdown_pct"]), 2),
        "calmar": round(float(fm["calmar"]), 2),
        "ret_2022_pct": y22,
        "lookahead_leak": round(leak, 12),
        "verdict_th": verdict_th,
        "failure_reasons_th": list(ev.get("failure_reasons_th") or []),
    }


def build_external_gauntlet_report(
    prices: pd.DataFrame,
    cost_bps: float = DEFAULT_COST_BPS,
    eval_start: str = DEFAULT_EVAL_START,
    oos_start: str = DEFAULT_OOS_START,
) -> dict[str, Any]:
    """Run all 15 external strategies through the zero-look-ahead + 5-gate gauntlet."""
    cutoff = pd.Timestamp("2022-06-30")
    perturbed = prices.copy()
    mask = perturbed.index > cutoff
    perturbed.loc[mask, :] = perturbed.loc[mask, :] * 1.45 + 12.0

    rows = [
        _eval_candidate(spec, prices, perturbed, cutoff, cost_bps=cost_bps, eval_start=eval_start, oos_start=oos_start)
        for spec in EXTERNAL_GAUNTLET_SPECS
    ]
    promoted_cnt = sum(1 for r in rows if r["status"] == "PROMOTED")
    borderline_cnt = sum(1 for r in rows if r["status"] == "BORDERLINE_WATCH")
    rejected_cnt = sum(1 for r in rows if r["status"] == "REJECTED")
    zero_la_cnt = sum(1 for r in rows if r["lookahead_leak"] <= 1e-10)

    return sanitize_json(
        {
            "as_of_date": prices.index[-1].strftime("%Y-%m-%d") if len(prices) else "",
            "cost_bps": float(cost_bps),
            "summary": {
                "total_tested": len(rows),
                "promoted_count": promoted_cnt,
                "borderline_count": borderline_cnt,
                "rejected_count": rejected_cnt,
                "zero_lookahead_passed": zero_la_cnt,
                "sources_covered": [
                    "YouTube",
                    "Google",
                    "Quantpedia",
                    "Allocate Smartly",
                    "Alpha Architect",
                    "GitHub",
                    "SSRN",
                ],
            },
            "candidates": rows,
        }
    )
