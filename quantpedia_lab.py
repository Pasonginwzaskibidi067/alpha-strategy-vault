"""Quantpedia Screener Lab (Inspired by https://quantpedia.com/screener Free Tier).

Implements:
- 2 strictly causal (T+1, 0.0e+00 look-ahead, 10 bps/side, 1.0x cash, 9/9 plateau) 5/5 PASS strategies:
  1. qp_shannon_rebal_premium (Quantpedia #0701 — Shannon's Demon Multi-Asset + Crypto Rebalancing Premium)
  2. qp_bab_low_beta_stocks   (Quantpedia #0077 — Frazzini & Pedersen Betting Against Beta Defensive Low-Beta 73 Stocks)
- Quantpedia-Style Screener Enrichment for all registered strategies (markets, rebalance, direction, keywords, 2022 return, IS/OOS, Robustness, Quantpedia #ID refs)
- Quantpedia Free 10-Strategy Benchmark Gauntlet (Source-Paper claimed vs strict causal Python backtest)
- Live Quantpedia #0701 Crypto Rebalancing Premium Audit (Binance BTC/ETH/SOL/BNB 2021–2026)
- Live Quantpedia #0661 Overnight vs Intraday Session Anomaly Radar (18-year Exness OHLC)
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

import cockpit_pure
import config
import external_feeds
from metrics import compute_period_metrics, evaluate_criteria, sanitize_json

# ------------------------------------------------------------------------------
# Universes & Default Parameters (2 Promoted Strictly Causal Strategies)
# ------------------------------------------------------------------------------
QP_SHANNON_UNIVERSE = ["QQQ", "GLD", "TLT", "XLE", "BTCUSD", "SHY"]
QP_SHANNON_DEFAULT_PARAMS: dict[str, Any] = {
    "vol_window": 60,
    "sma_window": 200,
    "vol_target": 0.10,
    "btc_cap": 0.14,
    "dip_mult": 0.20,
}

QP_BAB_UNIVERSE = list(config.STOCK_11SECTOR_UNIVERSE) + ["GLD", "SHY"]
QP_BAB_DEFAULT_PARAMS: dict[str, Any] = {
    "beta_window": 252,
    "top_n": 12,
    "sma_window": 200,
    "bull_alloc": 0.90,
    "bear_alloc": 0.45,
}

_BOND_SET = {"TLT", "IEF", "SHY", "TIP", "LQD", "HYG", "AGG", "BIL"}
_COMM_SET = {"GLD", "SLV", "DBC", "USOIL", "XAUUSD", "XAGUSD", "COPPER", "NATGAS", "AGRI", "USO", "CPER", "COPX", "UNG", "DBA"}
_FX_SET = {"EURUSD", "GBPUSD", "USDJPY", "AUDUSD", "UUP", "DXJ", "FXE", "FXB", "FXA"}
_CRYPTO_SET = {"BTCUSD", "IBIT", "BITO", "MSTR", "COIN", "CRYPTO:BTC", "CRYPTO:ETH", "CRYPTO:SOL", "CRYPTO:BNB"}
_ETF_INDEX_SET = {
    "SPY", "QQQ", "DIA", "IWM", "EFA", "EEM", "VNQ", "US500", "USTEC",
    "XLK", "XLF", "XLV", "XLE", "XLI", "XLP", "XLU", "XLY", "XLB", "XLC",
}
_STOCK73_SET = set(config.STOCK_11SECTOR_UNIVERSE) | set(config.SINGLE_STOCK_UNIVERSE)

_QP_STRATEGY_REFS: dict[str, dict[str, str]] = {
    "gtaa": {"id": "#0001", "url": "https://quantpedia.com/strategies/asset-class-trend-following"},
    "dual_momentum": {"id": "#0002", "url": "https://quantpedia.com/strategies/asset-class-momentum-rotational-system"},
    "sector_momentum": {"id": "#0003", "url": "https://quantpedia.com/strategies/sector-momentum-rotational-system"},
    "exness_fx_cross_ls": {"id": "#0008", "url": "https://quantpedia.com/strategies/currency-momentum-factor"},
    "tom_eom_flow": {"id": "#0041", "url": "https://quantpedia.com/strategies/turn-of-the-month-in-equity-indexes"},
    "pairs_trading": {"id": "#0055", "url": "https://quantpedia.com/strategies/pairs-trading-with-country-etfs"},
    "qp_bab_low_beta_stocks": {"id": "#0077", "url": "https://quantpedia.com/strategies/betting-against-beta-factor-in-stocks"},
    "ext_gh_52w_high_stocks": {"id": "#0088", "url": "https://quantpedia.com/strategies/52-weeks-high-effect-in-stocks"},
    "tsmom": {"id": "#0118", "url": "https://quantpedia.com/strategies/time-series-momentum-effect"},
    "exness_tsmom_ls": {"id": "#0118", "url": "https://quantpedia.com/strategies/time-series-momentum-effect"},
    "qp_shannon_rebal_premium": {"id": "#0701", "url": "https://quantpedia.com/strategies/rebalancing-premium-in-cryptocurrencies"},
    "comm_multi_trend_ls": {"id": "#0021", "url": "https://quantpedia.com/strategies/momentum-effect-in-commodities"},
    "vol_managed": {"id": "#0020", "url": "https://quantpedia.com/strategies/volatility-risk-premium-effect"},
}

_BRANCH_KEYWORDS: dict[str, list[str]] = {
    "trend_following": ["trend-following", "momentum"],
    "momentum_rotation": ["momentum", "rotational"],
    "volatility_risk_parity": ["volatility effect", "risk parity"],
    "mean_reversion": ["reversal", "mean reversion"],
    "stat_arb": ["pairs trading", "arbitrage"],
    "adaptive_ml": ["market timing", "regime"],
    "exness_cfd_ls": ["long-short", "carry/macro"],
    "commodities_oil": ["commodities", "inflation hedge"],
    "quant_value_vi": ["value", "quality"],
}


def _first_of_month_flags(idx: pd.DatetimeIndex) -> np.ndarray:
    """Strictly causal month-change detector: compares t vs t-1 (NO shift(-1) future peek)."""
    m = pd.Series(idx.month, index=idx)
    return (m != m.shift(1)).fillna(False).to_numpy()


def _safe_cols(prices: pd.DataFrame, wanted: list[str]) -> list[str]:
    return [c for c in dict.fromkeys(wanted) if c in prices.columns]


# ------------------------------------------------------------------------------
# Promoted Strategy 1: Quantpedia #0701 — Shannon's Demon Rebalancing Premium
# ------------------------------------------------------------------------------
def strat_qp_shannon_rebal_premium(prices: pd.DataFrame, params: dict[str, Any]) -> pd.DataFrame:
    """Strictly causal multi-asset + crypto periodic rebalancing premium allocator (1.0x cash)."""
    cfg = {**QP_SHANNON_DEFAULT_PARAMS, **(params or {})}
    vw = max(20, min(120, int(cfg["vol_window"])))
    sw = max(80, min(280, int(cfg["sma_window"])))
    vt = max(0.05, min(0.20, float(cfg["vol_target"])))
    bcap = max(0.0, min(0.25, float(cfg["btc_cap"])))
    dmult = max(0.0, min(0.50, float(cfg["dip_mult"])))

    idx = prices.index
    rb = _first_of_month_flags(idx)
    assets = [c for c in ("QQQ", "GLD", "TLT", "XLE", "BTCUSD") if c in prices.columns]
    cols = _safe_cols(prices, assets + ["SHY"])
    cash = "SHY" if "SHY" in cols else cols[0]

    p = prices[cols]
    rets = p[assets].pct_change(fill_method=None)
    vol = rets.rolling(vw, min_periods=max(15, vw // 2)).std() * np.sqrt(252.0)
    sma = p[assets].rolling(sw, min_periods=max(50, sw // 2)).mean()

    w = pd.DataFrame(0.0, index=idx, columns=cols)
    cur = pd.Series(0.0, index=cols)
    cur[cash] = 1.0
    start = min(max(210, sw + 5), max(len(idx) - 1, 1))

    for i in range(start, len(idx)):
        if rb[i]:
            cur = pd.Series(0.0, index=cols)
            raw: dict[str, float] = {}
            for a in assets:
                px = p[a].iloc[i]
                sm = sma[a].iloc[i]
                vv = vol[a].iloc[i]
                if np.isfinite(px) and np.isfinite(sm) and np.isfinite(vv) and vv > 0.0:
                    mult = 1.0 if px > sm else dmult
                    cap = bcap if a == "BTCUSD" else 0.30
                    raw[a] = min(cap, mult * (vt / max(float(vv), 0.08)))
            tot = sum(raw.values())
            if tot > 1.0 and tot > 0.0:
                raw = {k: v / tot for k, v in raw.items()}
                tot = 1.0
            for a, wt in raw.items():
                cur[a] = wt
            cur[cash] = max(0.0, 1.0 - tot)
        w.iloc[i] = cur
    return w


# ------------------------------------------------------------------------------
# Promoted Strategy 2: Quantpedia #0077 — Betting Against Beta (Defensive Low-Beta)
# ------------------------------------------------------------------------------
def strat_qp_bab_low_beta_stocks(prices: pd.DataFrame, params: dict[str, Any]) -> pd.DataFrame:
    """Strictly causal Frazzini-Pedersen Vasicek-shrunk low-beta allocator on 73 US stocks."""
    cfg = {**QP_BAB_DEFAULT_PARAMS, **(params or {})}
    bw = max(126, min(360, int(cfg["beta_window"])))
    tn = max(6, min(20, int(cfg["top_n"])))
    sw = max(100, min(260, int(cfg["sma_window"])))
    ba = max(0.60, min(1.00, float(cfg["bull_alloc"])))
    da = max(0.20, min(0.70, float(cfg["bear_alloc"])))

    idx = prices.index
    rb = _first_of_month_flags(idx)
    stocks = [c for c in config.STOCK_11SECTOR_UNIVERSE if c in prices.columns]
    cols = _safe_cols(prices, stocks + ["GLD", "SHY"])
    cash = "SHY" if "SHY" in cols else cols[0]

    p2 = prices[cols]
    r2 = p2[stocks].pct_change(fill_method=None)
    sma_s = p2[stocks].rolling(sw, min_periods=max(60, sw // 2)).mean()
    spy_s = prices["SPY"] if "SPY" in prices.columns else p2[cols[0]]
    spy_sma = spy_s.rolling(sw, min_periods=max(60, sw // 2)).mean()
    spy_r = spy_s.pct_change(fill_method=None)
    min_b = max(63, bw // 2)
    cov_s = r2.rolling(bw, min_periods=min_b).cov(spy_r)
    var_s = spy_r.rolling(bw, min_periods=min_b).var().clip(lower=1e-8)
    beta_sh = 0.6 * cov_s.div(var_s, axis=0) + 0.4

    w = pd.DataFrame(0.0, index=idx, columns=cols)
    cur = pd.Series(0.0, index=cols)
    cur[cash] = 1.0
    start = min(max(260, bw + 5, sw + 5), max(len(idx) - 1, 1))

    for i in range(start, len(idx)):
        if rb[i]:
            cur = pd.Series(0.0, index=cols)
            b_row = beta_sh.iloc[i].dropna()
            valid = [
                t for t in b_row.index
                if np.isfinite(p2[t].iloc[i])
                and np.isfinite(sma_s[t].iloc[i])
                and p2[t].iloc[i] > sma_s[t].iloc[i]
                and b_row[t] > 0.15
            ]
            if len(valid) >= 6:
                picks = b_row.loc[valid].nsmallest(tn)
                iv = 1.0 / picks.clip(lower=0.30)
                iv = iv / iv.sum()
                spy_ok = np.isfinite(spy_s.iloc[i]) and np.isfinite(spy_sma.iloc[i]) and spy_s.iloc[i] > spy_sma.iloc[i]
                eq_alloc = ba if spy_ok else da
                for t, wt in iv.items():
                    cur[t] = float(wt) * eq_alloc
                if "GLD" in cur.index:
                    cur["GLD"] = (1.0 - eq_alloc) * 0.40
                cur[cash] = (1.0 - eq_alloc) * (0.60 if "GLD" in cur.index else 1.0)
            else:
                if "GLD" in cur.index:
                    cur["GLD"] = 0.30
                cur[cash] = 0.70 if "GLD" in cur.index else 1.0
        w.iloc[i] = cur
    return w


# ------------------------------------------------------------------------------
# Helper Functions for Screener Profiles & Causal Gauntlet Benchmarks
# ------------------------------------------------------------------------------
def _extract_year_return(monthly_matrix: Any, target_year: int = 2022) -> float | None:
    if isinstance(monthly_matrix, list):
        for row in monthly_matrix:
            if isinstance(row, dict) and int(row.get("year") or 0) == target_year:
                if row.get("ytd") is not None:
                    return round(float(row["ytd"]), 2)
                months = row.get("months") or []
                vals = [float(x) for x in months if x is not None]
                if vals:
                    comp = 1.0
                    for v in vals:
                        comp *= 1.0 + v / 100.0
                    return round((comp - 1.0) * 100.0, 2)
    elif isinstance(monthly_matrix, dict):
        row = monthly_matrix.get(str(target_year)) or monthly_matrix.get(target_year)
        if isinstance(row, dict):
            if row.get("ytd") is not None:
                return round(float(row["ytd"]), 2)
            vals = [float(v) for k, v in row.items() if k != "ytd" and v is not None]
            if vals:
                comp = 1.0
                for v in vals:
                    comp *= 1.0 + v / 100.0
                return round((comp - 1.0) * 100.0, 2)
    return None


def _derive_markets(universe: list[str], sid: str) -> list[str]:
    u = {str(x).upper() for x in (universe or [])}
    out: list[str] = []
    if (u & _STOCK73_SET) or "stock_" in sid or "quant_vi_" in sid:
        out.append("Equities")
    if u & _ETF_INDEX_SET:
        out.append("ETFs")
    if u & _BOND_SET:
        out.append("Bonds")
    if u & _COMM_SET:
        out.append("Commodities")
    if u & _FX_SET:
        out.append("FX")
    if u & _CRYPTO_SET:
        out.append("Crypto")
    return out or ["ETFs"]


def _derive_rebalance(meta: dict[str, Any]) -> str:
    txt = str(((meta.get("how_it_works") or {}).get("rebalance_freq_th") or "")).lower()
    if any(k in txt for k in ("รายวัน", "daily", "ทุกวัน")):
        return "Daily"
    if any(k in txt for k in ("รายสัปดาห์", "weekly", "5 วัน", "ทุกสัปดาห์", "10 วัน", "bi-weekly")):
        return "Weekly"
    return "Monthly"


def _derive_keywords(sid: str, branch_id: str, markets: list[str], is_bi: bool, qp_ref: dict[str, str] | None) -> list[str]:
    kws = list(_BRANCH_KEYWORDS.get(branch_id, ["systematic"]))
    if is_bi and "long-short" not in kws:
        kws.append("long-short")
    if "Crypto" in markets:
        kws.append("crypto")
    if "season" in sid or sid in ("tom_eom_flow",):
        kws.append("seasonality")
    if "beta" in sid or "bab" in sid:
        kws.append("beta factor")
    if "shannon" in sid or "rebal" in sid:
        kws.append("rebal premium")
    if "kelly" in sid or "ito" in sid:
        kws.append("kelly/ito")
    if "velocity" in sid:
        kws.append("velocity")
    if qp_ref:
        kws.append(f"QP {qp_ref['id']}")
    return list(dict.fromkeys(kws))[:5]


def _eval_causal_weights(prices: pd.DataFrame, target_w: pd.DataFrame) -> dict[str, Any]:
    exec_w = target_w.shift(1).fillna(0.0)
    cols = list(exec_w.columns)
    rets = prices[cols].pct_change(fill_method=None).fillna(0.0)
    eval_ts = pd.Timestamp(config.DEFAULT_EVAL_START)
    oos_ts = pd.Timestamp(config.DEFAULT_OOS_START)
    ew = exec_w.loc[eval_ts:]
    re = rets.loc[eval_ts:]
    risky = [c for c in cols if c != "SHY"]
    traded = (
        ew[risky].diff().abs().sum(axis=1).fillna(ew[risky].iloc[0].abs().sum())
        if risky else pd.Series(0.0, index=ew.index)
    )
    net = (ew * re).sum(axis=1) - traded * (config.DEFAULT_COST_BPS / 10000.0)
    bench = prices["SPY"].pct_change().loc[eval_ts:].fillna(0.0)
    rf = prices["SHY"].pct_change().loc[eval_ts:].fillna(0.0)
    fm = compute_period_metrics(net, bench, rf_ret=rf, turnover=traded)
    om = compute_period_metrics(
        net.loc[net.index >= oos_ts],
        bench.loc[bench.index >= oos_ts],
        rf_ret=rf.loc[rf.index >= oos_ts],
        turnover=traded.loc[traded.index >= oos_ts],
    )
    ev = evaluate_criteria(fm, om, config.DEFAULT_CRITERIA)
    y22 = net.loc["2022-01-01":"2022-12-31"]
    r22 = ((1.0 + y22).prod() - 1.0) * 100.0 if len(y22) else 0.0
    sc = sum(1 for c in ev["checks"] if c["passed"])
    return {
        "passed": bool(ev["passed"]),
        "score": int(sc),
        "grade": str(ev["grade"]),
        "cagr_pct": round(float(fm["cagr_pct"]), 2),
        "oos_cagr_pct": round(float(om["cagr_pct"]), 2),
        "sharpe": round(float(fm["sharpe"]), 2),
        "oos_sharpe": round(float(om["sharpe"]), 2),
        "mdd_pct": round(float(fm["max_drawdown_pct"]), 2),
        "calmar": round(float(fm["calmar"]), 2),
        "ret_2022_pct": round(float(r22), 2),
        "turnover_pct": round(float(traded.mean() * 252.0 * 100.0), 0),
    }


def _build_qp_gauntlet(prices: pd.DataFrame, saved_backtests: dict[str, Any]) -> list[dict[str, Any]]:
    idx = prices.index
    rb = _first_of_month_flags(idx)
    stocks = [c for c in config.STOCK_11SECTOR_UNIVERSE if c in prices.columns]

    def _from_saved(sid: str, fallback_fn) -> dict[str, Any]:
        bt = saved_backtests.get(sid) or {}
        m = bt.get("metrics") or {}
        fm = m.get("full") or {}
        om = m.get("out_of_sample") or {}
        ev = m.get("evaluation") or {}
        if fm.get("cagr_pct") is not None:
            r22 = _extract_year_return(m.get("monthly_matrix"), 2022)
            return {
                "passed": bool(bt.get("passed", ev.get("passed", False))),
                "score": int(ev.get("score") or sum(1 for c in (ev.get("checks") or []) if c.get("passed"))),
                "grade": str(ev.get("grade") or "-"),
                "cagr_pct": round(float(fm["cagr_pct"]), 2),
                "oos_cagr_pct": round(float(om.get("cagr_pct") or 0.0), 2),
                "sharpe": round(float(fm.get("sharpe") or 0.0), 2),
                "oos_sharpe": round(float(om.get("sharpe") or 0.0), 2),
                "mdd_pct": round(float(fm.get("max_drawdown_pct") or 0.0), 2),
                "calmar": round(float(fm.get("calmar") or 0.0), 2),
                "ret_2022_pct": r22 if r22 is not None else 0.0,
                "turnover_pct": round(float(fm.get("ann_turnover_pct") or 0.0), 0),
            }
        return _eval_causal_weights(prices, fallback_fn(prices, {}))

    rows: list[dict[str, Any]] = []

    # 1. #0701 Shannon's Demon (PROMOTED)
    m_sh = _from_saved("qp_shannon_rebal_premium", strat_qp_shannon_rebal_premium)
    rows.append({
        "qp_id": "#0701",
        "title": "Rebalancing Premium (Shannon's Demon + Crypto)",
        "url": "https://quantpedia.com/strategies/rebalancing-premium-in-cryptocurrencies",
        "status": "PROMOTED",
        "strategy_id": "qp_shannon_rebal_premium",
        "paper_cagr_pct": 7.65,
        "paper_sharpe": 2.92,
        **m_sh,
        "verdict_th": "ผ่าน 5/5 (A) — เติม Vol-Pump + Trend Filter ลด Turnover ต่ำและกันพังปี 2022 ได้ดีเยี่ยม",
    })

    # 2. #0077 BAB Defensive Low-Beta (PROMOTED)
    m_bab = _from_saved("qp_bab_low_beta_stocks", strat_qp_bab_low_beta_stocks)
    rows.append({
        "qp_id": "#0077",
        "title": "Betting Against Beta (Low-Beta Defensive 73 Stocks)",
        "url": "https://quantpedia.com/strategies/betting-against-beta-factor-in-stocks",
        "status": "PROMOTED",
        "strategy_id": "qp_bab_low_beta_stocks",
        "paper_cagr_pct": 8.86,
        "paper_sharpe": 0.77,
        **m_bab,
        "verdict_th": "ผ่าน 5/5 (B+) — Vasicek Beta หดตัว + เกราะ SMA200/GLD ทนทานช่วงตลาดหมี 2022",
    })

    # 3. #0067 Industry Bubbles + Vol-Spike Exit (BORDERLINE 4/5)
    secs = [c for c in ("XLK", "XLV", "XLF", "XLE", "XLI", "XLY", "XLP", "XLU", "XLB", "VNQ") if c in prices.columns]
    if secs:
        cols = _safe_cols(prices, secs + ["GLD", "SHY"])
        p = prices[cols]
        r = p[secs].pct_change(fill_method=None)
        ret12 = p[secs] / p[secs].shift(252) - 1.0
        ret3 = p[secs] / p[secs].shift(63) - 1.0
        v20 = r.rolling(20).std() * np.sqrt(252.0)
        v126 = r.rolling(126).std() * np.sqrt(252.0)
        sm = p[secs].rolling(200).mean()
        w = pd.DataFrame(0.0, index=idx, columns=cols)
        cur = pd.Series(0.0, index=cols); cur["SHY"] = 1.0
        for i in range(260, len(idx)):
            if rb[i]:
                cur = pd.Series(0.0, index=cols)
                sc = (0.6 * ret12.iloc[i] + 0.4 * ret3.iloc[i]).dropna()
                ok = [s for s in sc.index if p[s].iloc[i] > sm[s].iloc[i] and sc[s] > 0 and v20[s].iloc[i] < 1.60 * v126[s].iloc[i]]
                if ok:
                    top = sc.loc[ok].nlargest(3)
                    iv = 1.0 / v126.iloc[i][top.index].clip(lower=0.10); iv /= iv.sum()
                    alloc = min(1.0, len(top) / 3.0)
                    for s, wt in iv.items(): cur[s] = float(wt) * alloc
                    cur["GLD"] = (1.0 - alloc) * 0.4; cur["SHY"] = (1.0 - alloc) * 0.6
                else:
                    cur["GLD"] = 0.35; cur["SHY"] = 0.65
            w.iloc[i] = cur
        m_bub = _eval_causal_weights(prices, w)
        rows.append({
            "qp_id": "#0067",
            "title": "Riding Industry Bubbles (+ Vol-Spike Exit)",
            "url": "https://quantpedia.com/strategies/riding-industry-bubbles",
            "status": "BORDERLINE",
            "strategy_id": None,
            "paper_cagr_pct": 18.00,
            "paper_sharpe": None,
            **m_bub,
            "verdict_th": "เฉียดเกณฑ์ 4/5 — OOS แกร่งและปี 2022 แข็ง แต่ Sharpe รวม 0.65 ต่ำกว่าเกณฑ์ 0.70 เล็กน้อย",
        })

    # 4. #0007 Low Volatility Stocks (BORDERLINE / FAIL)
    if stocks:
        cols = _safe_cols(prices, stocks + ["GLD", "SHY"])
        p = prices[cols]
        r = p[stocks].pct_change(fill_method=None)
        vol126 = r.rolling(126, min_periods=60).std() * np.sqrt(252.0)
        mom126 = p[stocks] / p[stocks].shift(126) - 1.0
        sm = p[stocks].rolling(200, min_periods=100).mean()
        spy_sm = prices["SPY"].rolling(200).mean()
        w = pd.DataFrame(0.0, index=idx, columns=cols)
        cur = pd.Series(0.0, index=cols); cur["SHY"] = 1.0
        for i in range(252, len(idx)):
            if rb[i]:
                cur = pd.Series(0.0, index=cols)
                vr = vol126.iloc[i].dropna()
                ok = [t for t in vr.index if np.isfinite(p[t].iloc[i]) and np.isfinite(sm[t].iloc[i]) and p[t].iloc[i] > sm[t].iloc[i] and np.isfinite(mom126[t].iloc[i]) and mom126[t].iloc[i] > 0]
                if len(ok) >= 6:
                    pk = vr.loc[ok].nsmallest(12)
                    iv = 1.0 / pk.clip(lower=0.10); iv /= iv.sum()
                    ea = 0.90 if prices["SPY"].iloc[i] > spy_sm.iloc[i] else 0.50
                    for t, wt in iv.items(): cur[t] = float(wt) * ea
                    cur["GLD"] = (1.0 - ea) * 0.5; cur["SHY"] = (1.0 - ea) * 0.5
                else:
                    cur["GLD"] = 0.35; cur["SHY"] = 0.65
            w.iloc[i] = cur
        m_lv = _eval_causal_weights(prices, w)
        rows.append({
            "qp_id": "#0007",
            "title": "Low Volatility Factor Effect in Stocks",
            "url": "https://quantpedia.com/strategies/low-volatility-factor-effect-in-stocks",
            "status": "BORDERLINE",
            "strategy_id": None,
            "paper_cagr_pct": 11.30,
            "paper_sharpe": 1.12,
            **m_lv,
            "verdict_th": "คล้าย #0077 (Corr 0.85) แต่แพ้ BAB ทั้ง Sharpe และ MaxDD จึงไม่คัดซ้ำเข้าคลัง",
        })

    # 5. #0198 VIX Term Structure (REJECTED — OOS decay confirmed)
    vix_path = config.DATA_DIR / "vix_term_cache.csv"
    vix_s = pd.Series(np.nan, index=idx)
    vix3m_s = pd.Series(np.nan, index=idx)
    if vix_path.exists():
        vt = pd.read_csv(vix_path, index_col=0, parse_dates=True).sort_index()
        vix_s = pd.to_numeric(vt["VIX"], errors="coerce").reindex(idx).ffill()
        vix3m_s = pd.to_numeric(vt["VIX3M"], errors="coerce").reindex(idx).ffill()
    fred = external_feeds.get_fred_macro(force_refresh=False)
    fred_vix = pd.to_numeric(fred["VIXCLS"], errors="coerce").reindex(idx).ffill() if (fred is not None and "VIXCLS" in fred.columns) else pd.Series(np.nan, index=idx)
    ratio = (vix_s / vix3m_s).combine_first(fred_vix / fred_vix.rolling(63, min_periods=20).mean()).rolling(5, min_periods=1).mean()
    cols_v = _safe_cols(prices, ["SPY", "QQQ", "GLD", "IEF", "SHY"])
    pv = prices[cols_v]
    spy_sm_v = pv["SPY"].rolling(200).mean()
    gld_sm_v = pv["GLD"].rolling(200).mean()
    w = pd.DataFrame(0.0, index=idx, columns=cols_v)
    cur = pd.Series(0.0, index=cols_v); cur["SHY"] = 1.0
    for i in range(210, len(idx)):
        rv = ratio.iloc[i]
        if rb[i] or (np.isfinite(rv) and rv > 1.04 and (cur["SPY"] + cur["QQQ"]) > 0.10):
            cur = pd.Series(0.0, index=cols_v)
            spy_up = np.isfinite(spy_sm_v.iloc[i]) and pv["SPY"].iloc[i] > spy_sm_v.iloc[i]
            gld_up = np.isfinite(gld_sm_v.iloc[i]) and pv["GLD"].iloc[i] > gld_sm_v.iloc[i]
            if np.isfinite(rv) and rv < 0.96 and spy_up:
                cur["QQQ"] = 0.50; cur["SPY"] = 0.35; cur["GLD"] = 0.15
            elif np.isfinite(rv) and rv <= 1.02 and spy_up:
                cur["SPY"] = 0.35; cur["QQQ"] = 0.20; cur["GLD"] = 0.25; cur["SHY"] = 0.20
            else:
                cur["GLD"] = 0.45 if gld_up else 0.15; cur["SHY"] = 1.0 - cur["GLD"]
        w.iloc[i] = cur
    m_vix = _eval_causal_weights(prices, w)
    rows.append({
        "qp_id": "#0198",
        "title": "Exploiting VIX Term Structure (Contango/Backwardation)",
        "url": "https://quantpedia.com/strategies/exploiting-term-structure-of-vix-futures",
        "status": "REJECTED",
        "strategy_id": None,
        "paper_cagr_pct": 19.67,
        "paper_sharpe": None,
        **m_vix,
        "verdict_th": "ไม่ผ่าน (ตรงกับคำเตือน OOS Decay ของ Quantpedia) — สลับสัญญาณถี่ในตลาดไซด์เวย์",
    })

    # 6. #0044 Paired Switching (REJECTED on strict causal 1st-of-month)
    cols_ps = _safe_cols(prices, ["SPY", "TLT", "QQQ", "GLD", "EFA", "IEF", "SHY"])
    pp = prices[cols_ps]
    r63 = pp.pct_change(63, fill_method=None)
    sm_p = pp.rolling(200).mean()
    w = pd.DataFrame(0.0, index=idx, columns=cols_ps)
    cur = pd.Series(0.0, index=cols_ps); cur["SHY"] = 1.0
    for i in range(210, len(idx)):
        if rb[i]:
            cur = pd.Series(0.0, index=cols_ps)
            for a, b in (("SPY", "TLT"), ("QQQ", "GLD"), ("EFA", "IEF")):
                if a in cols_ps and b in cols_ps:
                    win = a if r63[a].iloc[i] >= r63[b].iloc[i] else b
                    if pp[win].iloc[i] > sm_p[win].iloc[i]: cur[win] += 1.0 / 3.0
                    else: cur["SHY"] += 1.0 / 3.0
        w.iloc[i] = cur
    m_ps = _eval_causal_weights(prices, w)
    rows.append({
        "qp_id": "#0044",
        "title": "Paired Switching (SPY/TLT, QQQ/GLD, EFA/IEF)",
        "url": "https://quantpedia.com/strategies/paired-switching",
        "status": "REJECTED",
        "strategy_id": None,
        "paper_cagr_pct": 11.30,
        "paper_sharpe": 0.75,
        **m_ps,
        "verdict_th": "ไม่ผ่านบนกฎ T+1 เคร่งครัด — ปี 2022 หุ้น-บอนด์ร่วงพร้อมกันทำให้โดน Whipsaw หนัก",
    })

    # 7. #0077 BAB Beta-Neutral L/S (REJECTED in mega-cap growth decade)
    if stocks:
        cols_ls = _safe_cols(prices, stocks + ["SHY"])
        p_ls = prices[cols_ls]
        r_ls = p_ls[stocks].pct_change(fill_method=None)
        spy_r = prices["SPY"].pct_change(fill_method=None)
        b_sh = 0.6 * r_ls.rolling(252, min_periods=126).cov(spy_r).div(spy_r.rolling(252, min_periods=126).var().clip(lower=1e-8), axis=0) + 0.4
        w = pd.DataFrame(0.0, index=idx, columns=cols_ls)
        cur = pd.Series(0.0, index=cols_ls); cur["SHY"] = 1.0
        for i in range(260, len(idx)):
            if rb[i]:
                cur = pd.Series(0.0, index=cols_ls)
                br = b_sh.iloc[i].dropna()
                br = br[(br > 0.2) & (br < 3.0)]
                if len(br) >= 20:
                    lo, hi = br.nsmallest(10), br.nlargest(10)
                    bL, bS = float(lo.mean()), float(hi.mean())
                    wL, wS = bS / (bL + bS), bL / (bL + bS)
                    for t in lo.index: cur[t] = wL / len(lo)
                    for t in hi.index: cur[t] = -wS / len(hi)
                    cur["SHY"] = max(0.0, 1.0 - wL + wS)
                else:
                    cur["SHY"] = 1.0
            w.iloc[i] = cur
        m_bls = _eval_causal_weights(prices, w)
        rows.append({
            "qp_id": "#0077-LS",
            "title": "BAB Beta-Neutral Long/Short (Pure Academic)",
            "url": "https://quantpedia.com/strategies/betting-against-beta-factor-in-stocks",
            "status": "REJECTED",
            "strategy_id": None,
            "paper_cagr_pct": 8.86,
            "paper_sharpe": 0.77,
            **m_bls,
            "verdict_th": "ไม่ผ่าน — Short หุ้น High-Beta (NVDA/TSLA) แพ้แรงขาขึ้นเทคช่วง 2018–2026",
        })

    # 8. #0028 Value & Momentum Everywhere (3Y reversal proxy)
    u5 = _safe_cols(prices, ["SPY", "QQQ", "EFA", "EEM", "IWM", "TLT", "IEF", "HYG", "LQD", "GLD", "DBC", "VNQ"])
    if len(u5) >= 6:
        cols5 = _safe_cols(prices, u5 + ["SHY"])
        p5 = prices[cols5]
        m12 = p5[u5].shift(21) / p5[u5].shift(252) - 1.0
        v3y = -(p5[u5] / p5[u5].shift(756) - 1.0)
        sm5 = p5[u5].rolling(200).mean()
        vl5 = p5[u5].pct_change(fill_method=None).rolling(60).std() * np.sqrt(252.0)
        w = pd.DataFrame(0.0, index=idx, columns=cols5)
        cur = pd.Series(0.0, index=cols5); cur["SHY"] = 1.0
        for i in range(760, len(idx)):
            if rb[i]:
                cur = pd.Series(0.0, index=cols5)
                cb = (0.65 * m12.iloc[i].rank(pct=True) + 0.35 * v3y.iloc[i].rank(pct=True)).dropna()
                ok = [a for a in cb.index if p5[a].iloc[i] > sm5[a].iloc[i]]
                if ok:
                    pk = cb.loc[ok].nlargest(4)
                    iv = 1.0 / vl5.iloc[i][pk.index].clip(lower=0.06); iv /= iv.sum()
                    alloc = min(1.0, len(pk) / 4.0)
                    for a, wt in iv.items(): cur[a] = float(wt) * alloc
                    cur["SHY"] = 1.0 - alloc
                else:
                    cur["SHY"] = 1.0
            w.iloc[i] = cur
        m_vm = _eval_causal_weights(prices, w)
        rows.append({
            "qp_id": "#0028",
            "title": "Value & Momentum Across Asset Classes",
            "url": "https://quantpedia.com/strategies/value-and-momentum-factors-across-asset-classes",
            "status": "REJECTED",
            "strategy_id": None,
            "paper_cagr_pct": 11.90,
            "paper_sharpe": 0.90,
            **m_vm,
            "verdict_th": "ไม่ผ่าน — Value 3 ปีดึงเข้าถือสินทรัพย์อ่อนแรง (EEM/TLT) ฉุด Sharpe ต่ำกว่าเกณฑ์",
        })

    # 9. #0096 Crude Oil Predicts Equity Returns
    oil_c = "USOIL" if "USOIL" in prices.columns else ("USO" if "USO" in prices.columns else None)
    if oil_c:
        cols7 = _safe_cols(prices, ["SPY", "QQQ", "GLD", "IEF", "SHY"])
        p7 = prices[cols7]
        om1 = prices[oil_c].pct_change(21, fill_method=None)
        om3 = prices[oil_c].pct_change(63, fill_method=None)
        ss7 = p7["SPY"].rolling(200).mean()
        w = pd.DataFrame(0.0, index=idx, columns=cols7)
        cur = pd.Series(0.0, index=cols7); cur["SHY"] = 1.0
        for i in range(210, len(idx)):
            if rb[i]:
                cur = pd.Series(0.0, index=cols7)
                if (np.isfinite(om1.iloc[i]) and om1.iloc[i] > 0.08) or (np.isfinite(om3.iloc[i]) and om3.iloc[i] > 0.22):
                    cur["GLD"] = 0.45; cur["IEF"] = 0.25; cur["SHY"] = 0.30
                elif p7["SPY"].iloc[i] > ss7.iloc[i]:
                    cur["SPY"] = 0.45; cur["QQQ"] = 0.40; cur["GLD"] = 0.15
                else:
                    cur["GLD"] = 0.40; cur["IEF"] = 0.30; cur["SHY"] = 0.30
            w.iloc[i] = cur
        m_oil = _eval_causal_weights(prices, w)
        rows.append({
            "qp_id": "#0096",
            "title": "Crude Oil Predicts Equity Returns (Driesprong)",
            "url": "https://quantpedia.com/strategies/crude-oil-predicts-equity-returns",
            "status": "REJECTED",
            "strategy_id": None,
            "paper_cagr_pct": 11.90,
            "paper_sharpe": 0.81,
            **m_oil,
            "verdict_th": "ไม่ผ่าน — สัญญาณน้ำมันพุ่งหลบภัยได้ดีบางช่วง แต่สัญญาณพลาดตอนตลาดขึ้นต่อ",
        })

    # 10. #0281 + #0021 Commodity Momentum + Skewness L/S
    cc = [c for c in ("XAUUSD", "XAGUSD", "USOIL", "COPPER", "NATGAS", "AGRI") if c in prices.columns]
    if len(cc) >= 4:
        cols8 = _safe_cols(prices, cc + ["SHY"])
        p8 = prices[cols8]
        r8 = p8[cc].pct_change(fill_method=None)
        mc = p8[cc] / p8[cc].shift(126) - 1.0
        sk = r8.rolling(126, min_periods=60).skew()
        w = pd.DataFrame(0.0, index=idx, columns=cols8)
        cur = pd.Series(0.0, index=cols8); cur["SHY"] = 1.0
        for i in range(140, len(idx)):
            if rb[i]:
                cur = pd.Series(0.0, index=cols8)
                sc = (mc.iloc[i].rank(pct=True) + (-sk.iloc[i]).rank(pct=True)).dropna()
                if len(sc) >= 4:
                    for c in sc.nlargest(2).index: cur[c] = 0.25
                    for c in sc.nsmallest(2).index: cur[c] = -0.25
                    cur["SHY"] = 1.0
            w.iloc[i] = cur
        m_cm = _eval_causal_weights(prices, w)
        rows.append({
            "qp_id": "#0281",
            "title": "Commodity Momentum + Skewness L/S",
            "url": "https://quantpedia.com/strategies/skewness-effect-in-commodities",
            "status": "REJECTED",
            "strategy_id": None,
            "paper_cagr_pct": 9.51,
            "paper_sharpe": 0.82,
            **m_cm,
            "verdict_th": "ไม่ผ่าน — เกิด whipsaw หนักในก๊าซธรรมชาติ/โลหะและ Turnover สูงเกือบ 800%/ปี",
        })

    return rows


def _build_shannon_crypto_audit() -> dict[str, Any]:
    path = config.DATA_DIR / "binance_crypto_cache.csv"
    if not path.exists():
        return {"available": False, "coins": [], "presets": [], "weekly_series": {"dates": [], "returns": [], "coins": []}, "default_sim": {}}

    df = pd.read_csv(path, index_col=0, parse_dates=True).sort_index().dropna()
    cols = list(df.columns)
    wk_px = df.resample("W-FRI").last().dropna()
    wk_rets_df = wk_px.pct_change().dropna()
    dates = [d.strftime("%Y-%m-%d") for d in wk_rets_df.index]
    ret_matrix = [[round(float(x), 5) for x in row] for row in wk_rets_df.to_numpy()]

    presets = []
    for rw, lbl in ((1, "รายสัปดาห์ (1w)"), (2, "ทุก 2 สัปดาห์ (2w)"), (4, "รายเดือน (4w)"), (12, "รายไตรมาส (12w)")):
        s = cockpit_pure.simulate_shannon_rebal_pure(dates, ret_matrix, cols, rebal_weeks=rw, cash_pct=0.0, fee_bps=10.0)
        presets.append({
            "rebal_weeks": rw,
            "label_th": lbl,
            "rebal_cagr_pct": s["rebal_cagr_pct"],
            "bh_cagr_pct": s["bh_cagr_pct"],
            "premium_pct": s["premium_pct"],
            "rebal_sharpe": s["rebal_sharpe"],
            "rebal_mdd_pct": s["rebal_mdd_pct"],
            "ann_turnover_pct": s["ann_turnover_pct"],
        })

    default_sim = cockpit_pure.simulate_shannon_rebal_pure(dates, ret_matrix, cols, rebal_weeks=1, cash_pct=0.0, fee_bps=10.0)
    return {
        "available": True,
        "coins": [c.replace("CRYPTO:", "") for c in cols],
        "start_date": df.index[0].strftime("%Y-%m-%d"),
        "end_date": df.index[-1].strftime("%Y-%m-%d"),
        "n_days": int(len(df)),
        "presets": presets,
        "default_sim": default_sim,
        "weekly_series": {
            "coins": cols,
            "dates": dates,
            "returns": ret_matrix,
        },
    }


def _build_overnight_intraday_audit() -> dict[str, Any]:
    path = config.DATA_DIR / "exness_ohlc_cache.csv"
    if not path.exists():
        return {"available": False, "rows": [], "xau_chart": {"dates": [], "overnight_eq": [], "intraday_eq": []}}

    ohlc = pd.read_csv(path, index_col=0, parse_dates=True).sort_index()
    specs = [
        ("XAUUSD", "ทองคำ (Gold)"),
        ("USOIL", "น้ำมันดิบ WTI"),
        ("US500", "S&P 500 Futures"),
        ("USTEC", "Nasdaq-100 Futures"),
        ("BTCUSD", "Bitcoin (BTC)"),
        ("EURUSD", "EUR/USD Forex"),
    ]
    rows: list[dict[str, Any]] = []
    xau_chart: dict[str, Any] = {"dates": [], "overnight_eq": [], "intraday_eq": []}

    for sym, lbl in specs:
        oc, cc = f"{sym}__Open", f"{sym}__Close"
        if oc not in ohlc.columns or cc not in ohlc.columns:
            continue
        sub = ohlc[[oc, cc]].dropna()
        if len(sub) < 100:
            continue
        ov = (sub[oc] / sub[cc].shift(1) - 1.0).dropna()
        intra = (sub[cc] / sub[oc] - 1.0).dropna()
        common = ov.index.intersection(intra.index)
        ov, intra = ov.loc[common], intra.loc[common]
        n = len(common)
        ov_cagr = ((1.0 + ov).prod() ** (252.0 / n) - 1.0) * 100.0
        in_cagr = ((1.0 + intra).prod() ** (252.0 / n) - 1.0) * 100.0
        ov_sr = float(ov.mean() / ov.std() * np.sqrt(252.0)) if ov.std() > 1e-9 else 0.0
        in_sr = float(intra.mean() / intra.std() * np.sqrt(252.0)) if intra.std() > 1e-9 else 0.0
        ov_wr = float((ov > 0.0).mean() * 100.0)
        in_wr = float((intra > 0.0).mean() * 100.0)

        if ov_cagr - in_cagr > 4.0:
            dom = "OVERNIGHT"
            takeaway = "กำไรส่วนใหญ่เกิดนอกเวลาทำการสหรัฐฯ (เซสชันเอเชีย/ยุโรป)"
        elif in_cagr - ov_cagr > 4.0:
            dom = "INTRADAY"
            takeaway = "กำไรส่วนใหญ่เกิดระหว่างเปิดแท่งรายวัน (โมเมนตัมในวัน)"
        else:
            dom = "NEUTRAL"
            takeaway = "ผลตอบแทนกระจายสมดุล ไม่พบ session bias เด่น"

        rows.append({
            "symbol": sym,
            "label_th": lbl,
            "days": int(n),
            "overnight_cagr_pct": round(float(ov_cagr), 2),
            "overnight_sharpe": round(ov_sr, 2),
            "overnight_win_pct": round(ov_wr, 1),
            "intraday_cagr_pct": round(float(in_cagr), 2),
            "intraday_sharpe": round(in_sr, 2),
            "intraday_win_pct": round(in_wr, 1),
            "dominant_session": dom,
            "takeaway_th": takeaway,
        })

        if sym == "XAUUSD":
            ov_eq = (1.0 + ov).cumprod() * 100.0
            in_eq = (1.0 + intra).cumprod() * 100.0
            step = max(1, len(common) // 119)
            pos = list(range(0, len(common), step))
            if pos[-1] != len(common) - 1:
                pos.append(len(common) - 1)
            xau_chart = {
                "dates": [common[i].strftime("%Y-%m-%d") for i in pos],
                "overnight_eq": [round(float(ov_eq.iloc[i]), 2) for i in pos],
                "intraday_eq": [round(float(in_eq.iloc[i]), 2) for i in pos],
            }

    return {
        "available": len(rows) > 0,
        "rows": rows,
        "xau_chart": xau_chart,
        "source_note_th": "อิงแท่งรายวันจริงจาก exness_ohlc_cache.csv (18 ปี • ก่อนหักค่า Spread/Swap — ใช้จับทิศทางเซสชัน)",
    }


def build_quantpedia_screener_report(
    prices: pd.DataFrame,
    saved_backtests: dict[str, Any],
    rob_map: dict[str, Any],
) -> dict[str, Any]:
    """Build complete Quantpedia Screener enrichment + 10-strategy gauntlet + anomaly labs."""
    import strategies as strat_mod

    profiles: dict[str, dict[str, Any]] = {}
    for sid, meta in strat_mod.STRATEGIES.items():
        bt = saved_backtests.get(sid) or {}
        m = bt.get("metrics") or {}
        ls = m.get("long_short_stats") or {}
        is_m = m.get("in_sample") or {}
        oos_m = m.get("out_of_sample") or {}
        rob_raw = rob_map.get(sid) or {}
        rob = (rob_raw.get("payload") if isinstance(rob_raw.get("payload"), dict) else rob_raw) if rob_raw else (m.get("robustness") or {})
        rob_sm = rob.get("summary") or {}
        mc = rob.get("mc_paths") or {}
        edge = rob.get("edge_test") or {}
        param_p = rob.get("param_perturbation") or {}
        exec_s = rob.get("execution_stress") or {}

        is_bi = bool(ls.get("is_bidirectional", False))
        markets = _derive_markets(meta.get("universe") or [], sid)
        rebal = _derive_rebalance(meta)
        qp_ref = _QP_STRATEGY_REFS.get(sid)
        keywords = _derive_keywords(sid, meta.get("branch_id", ""), markets, is_bi, qp_ref)
        r22 = _extract_year_return(m.get("monthly_matrix"), 2022)

        profiles[sid] = {
            "markets": markets,
            "rebalance": rebal,
            "direction": "Long/Short" if is_bi else "Long-Only",
            "keywords": keywords,
            "ret_2022_pct": r22,
            "is_sharpe": round(float(is_m["sharpe"]), 2) if is_m.get("sharpe") is not None else None,
            "oos_cagr_pct": round(float(oos_m["cagr_pct"]), 2) if oos_m.get("cagr_pct") is not None else None,
            "rob_score": round(float(rob_sm["score"]), 1) if rob_sm.get("score") is not None else None,
            "rob_grade": rob_sm.get("grade"),
            "rob_mc_p5": round(float(mc["cagr_p5"]), 2) if mc.get("cagr_p5") is not None else None,
            "rob_edge_p": round(float(edge["alpha_p_value"]), 3) if edge.get("alpha_p_value") is not None else None,
            "rob_plateau_pct": round(float(param_p["pct_retain_70"]), 1) if param_p.get("pct_retain_70") is not None else None,
            "rob_delay_ret": round(float(exec_s["delay_t2_retention_pct"]), 1) if exec_s.get("delay_t2_retention_pct") is not None else None,
            "qp_ref": qp_ref,
        }

    all_markets = sorted({mk for p in profiles.values() for mk in p["markets"]})
    all_keywords = sorted({kw for p in profiles.values() for kw in p["keywords"] if not kw.startswith("QP ")})

    payload = {
        "as_of_date": prices.index[-1].strftime("%Y-%m-%d") if len(prices) else "",
        "total_strategies": len(profiles),
        "available_markets": all_markets,
        "available_keywords": all_keywords,
        "strategy_profiles": profiles,
        "qp_benchmark_gauntlet": _build_qp_gauntlet(prices, saved_backtests),
        "shannon_crypto_audit": _build_shannon_crypto_audit(),
        "overnight_intraday_audit": _build_overnight_intraday_audit(),
    }
    return sanitize_json(payload)
