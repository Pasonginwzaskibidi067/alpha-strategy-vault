"""Safe Rule-Graph DSL Execution Engine (Zero eval/exec • Strictly Causal T+1)."""

from __future__ import annotations

import math
from typing import Any, Optional

import numpy as np
import pandas as pd

import backtester
import cockpit_pure
from config import BENCHMARK_TICKER, DEFAULT_COST_BPS, DEFAULT_EVAL_START, RISK_FREE_TICKER
from metrics import sanitize_json


def _wilder_rsi(s: pd.Series, window: int = 2) -> pd.Series:
    w = max(2, int(window))
    d = s.diff()
    gain = d.clip(lower=0.0).ewm(alpha=1.0 / w, min_periods=w, adjust=False).mean()
    loss = (-d.clip(upper=0.0)).ewm(alpha=1.0 / w, min_periods=w, adjust=False).mean()
    rs = gain / loss.replace(0.0, np.nan)
    return (100.0 - 100.0 / (1.0 + rs)).fillna(50.0)


def _eval_indicator(df: pd.DataFrame, ind: str, window: int) -> pd.DataFrame:
    name = str(ind or "MOM").upper()
    win = max(2, min(300, int(window or 60)))
    if name == "RSI":
        return df.apply(lambda col: _wilder_rsi(col, win))
    if name == "PRICE_VS_SMA":
        ma = df.rolling(win, min_periods=max(2, win // 2)).mean()
        return (df / ma.replace(0.0, np.nan)) - 1.0
    if name == "PRICE_VS_EMA":
        em = df.ewm(span=win, adjust=False).mean()
        return (df / em.replace(0.0, np.nan)) - 1.0
    if name == "PTH52":
        hi = df.rolling(win, min_periods=max(20, win // 2)).max()
        return df / hi.replace(0.0, np.nan)
    if name == "VOL":
        return df.pct_change(fill_method=None).rolling(win, min_periods=max(10, win // 2)).std() * math.sqrt(252.0)
    # Default MOM / ROC
    return df / df.shift(win) - 1.0


def _apply_op(values: pd.DataFrame, op: str, threshold: float) -> pd.DataFrame:
    o = str(op or ">").strip()
    thr = float(threshold or 0.0)
    if o == "<":
        return values < thr
    if o == "<=":
        return values <= thr
    if o == ">=":
        return values >= thr
    return values > thr


def _rebalance_mask(idx: pd.DatetimeIndex, freq: str) -> np.ndarray:
    f = str(freq or "monthly").lower()
    if f == "daily":
        return np.ones(len(idx), dtype=bool)
    if f == "weekly":
        m = np.zeros(len(idx), dtype=bool)
        for i in range(len(idx)):
            if i % 5 == 0:
                m[i] = True
        return m
    # Monthly
    s = pd.Series(idx.month, index=idx)
    return (s != s.shift(-1)).fillna(True).to_numpy()


def run_dsl_rule_graph(prices: pd.DataFrame, tickers: list[str], params: dict[str, Any]) -> pd.DataFrame:
    """Strictly causal typed Rule-Graph evaluator (NO eval/exec)."""
    p = params or {}
    def_asset = str(p.get("defensive_asset") or "SHY").strip().upper()
    if def_asset not in prices.columns:
        def_asset = "SHY" if "SHY" in prices.columns else prices.columns[0]

    clean = [t.strip().upper() for t in (tickers or []) if t.strip().upper() in prices.columns and t.strip().upper() != def_asset]
    clean = list(dict.fromkeys(clean))
    if not clean:
        clean = [c for c in ["SPY"] if c in prices.columns and c != def_asset] or [def_asset]

    mode = str(p.get("mode") or "indicator_gate").lower()
    rebal = str(p.get("rebalance") or "monthly").lower()
    weighting = str(p.get("weighting") or "equal").lower()
    top_k = max(1, min(len(clean), int(p.get("top_k") or len(clean))))
    vol_target = max(0.0, min(0.50, float(p.get("vol_target") or 0.0)))
    rules = p.get("rules") if isinstance(p.get("rules"), list) else [{"indicator": "MOM", "window": 126, "op": ">", "threshold": 0.0}]

    cols = list(dict.fromkeys(clean + [def_asset, RISK_FREE_TICKER]))
    cols = [c for c in cols if c in prices.columns]
    p_df = prices[clean]
    idx = prices.index

    # Combine typed predicate masks with logical AND (all strictly causal <= t)
    gate = pd.DataFrame(True, index=idx, columns=clean)
    max_win = 30
    for rule in rules:
        if not isinstance(rule, dict):
            continue
        ind = str(rule.get("indicator") or "MOM")
        win = int(rule.get("window") or 60)
        max_win = max(max_win, win)
        vals = _eval_indicator(p_df, ind, win)
        gate = gate & _apply_op(vals, str(rule.get("op") or ">"), float(rule.get("threshold") or 0.0)).fillna(False)

    rank_ind = str(p.get("rank_indicator") or "MOM")
    rank_win = int(p.get("rank_window") or 126)
    max_win = max(max_win, rank_win if mode == "momentum_rank" else 0)
    rank_scores = _eval_indicator(p_df, rank_ind, rank_win) if mode == "momentum_rank" else None

    rets = p_df.pct_change(fill_method=None)
    vol60 = rets.rolling(60, min_periods=20).std() * math.sqrt(252.0)
    mask = _rebalance_mask(idx, rebal)

    w = pd.DataFrame(0.0, index=idx, columns=cols)
    cur = pd.Series(0.0, index=cols)
    cur[def_asset] = 1.0
    start = min(max_win + 5, max(len(idx) - 1, 1))

    for i in range(len(idx)):
        if i >= start and mask[i]:
            cur = pd.Series(0.0, index=cols)
            elig = [c for c in clean if bool(gate.iloc[i][c])]
            if mode == "momentum_rank" and rank_scores is not None and elig:
                sc = rank_scores.iloc[i][elig].dropna().sort_values(ascending=False)
                picks = list(sc.index[:top_k])
            else:
                picks = elig[:top_k] if len(elig) > top_k else elig

            if picks:
                if weighting == "inv_vol":
                    iv = (1.0 / vol60.iloc[i][picks].clip(lower=0.06)).fillna(1.0)
                    alloc = iv / iv.sum()
                else:
                    alloc = pd.Series(1.0 / len(picks), index=picks)

                if vol_target > 0.0 and len(picks) > 0:
                    hist = rets[picks].iloc[max(0, i - 60) : i].dropna()
                    if len(hist) >= 20:
                        pvol = float((hist @ alloc.to_numpy()).std() * math.sqrt(252.0))
                        scale = min(1.0, vol_target / max(pvol, 0.04))
                        alloc = alloc * scale

                for c, wt in alloc.items():
                    cur[c] += float(wt)
                rem = max(0.0, 1.0 - float(alloc.sum()))
                if rem > 1e-6:
                    cur[def_asset] += rem
            else:
                cur[def_asset] = 1.0
        w.iloc[i] = cur
    return w


def test_dsl_strategy(
    prices: pd.DataFrame,
    dsl_spec: dict[str, Any],
    cost_bps: float = DEFAULT_COST_BPS,
    eval_start: str = DEFAULT_EVAL_START,
) -> dict[str, Any]:
    """Backtest a typed DSL spec at T+1 and verify zero look-ahead leakage."""
    tickers = [str(t).strip().upper() for t in (dsl_spec.get("tickers") or ["QQQ", "SPY"])]
    def_asset = str(dsl_spec.get("defensive_asset") or "SHY").strip().upper()
    req = list(dict.fromkeys(tickers + [def_asset, BENCHMARK_TICKER, RISK_FREE_TICKER]))
    pr = prices[[c for c in req if c in prices.columns]]

    spec = {
        "template_id": "dsl_rule_graph",
        "tickers": tickers,
        "params": dict(dsl_spec),
    }

    # Zero-look-ahead test
    cutoff = pd.Timestamp("2022-06-30")
    pert = pr.copy()
    pert.loc[pert.index > cutoff, :] = pert.loc[pert.index > cutoff, :] * 1.45 + 12.0
    w_orig = run_dsl_rule_graph(pr, tickers, dsl_spec)
    w_pert = run_dsl_rule_graph(pert, tickers, dsl_spec)
    leak = float((w_orig.loc[:cutoff] - w_pert.loc[:cutoff]).abs().max().max())

    res = backtester.run_strategy_backtest(
        "dsl_preview",
        pr,
        params=dict(dsl_spec),
        cost_bps=float(cost_bps),
        eval_start=eval_start,
        custom_spec=spec,
        trial_source="dsl_builder_test",
    )
    eq = res.get("equity") or {}
    dates = eq.get("dates") or []
    s_eq = eq.get("strategy_equity") or eq.get("strategy") or []
    b_eq = eq.get("benchmark_equity") or eq.get("benchmark") or []
    step = max(len(dates) // 160, 1)
    idxs = list(range(0, len(dates), step))
    if idxs and idxs[-1] != len(dates) - 1:
        idxs.append(len(dates) - 1)

    return sanitize_json(
        {
            "dsl_spec": dsl_spec,
            "lookahead_leak": round(leak, 12),
            "zero_lookahead_pass": leak <= 1e-10,
            "evaluation": res["evaluation"],
            "full": res["metrics"]["full"],
            "out_of_sample": res["metrics"]["out_of_sample"],
            "equity_chart": {
                "dates": [dates[k] for k in idxs],
                "strategy": [round(float(s_eq[k]), 2) for k in idxs if k < len(s_eq)],
                "benchmark": [round(float(b_eq[k]), 2) for k in idxs if k < len(b_eq)],
            },
            "python_preview": cockpit_pure._render_python_preview(dsl_spec),
        }
    )


def build_dsl_presets_snapshot(prices: pd.DataFrame) -> dict[str, Any]:
    """Pre-evaluate all 4 DSL presets with T+1 backtest & zero look-ahead check."""
    presets_out: list[dict[str, Any]] = []
    for item in cockpit_pure.DSL_PRESET_PROMPTS:
        tested = test_dsl_strategy(prices, item["dsl_spec"])
        presets_out.append(
            {
                "id": item["id"],
                "label_th": item["label_th"],
                "prompt": item["prompt"],
                "result": tested,
            }
        )
    return sanitize_json(
        {
            "as_of_date": prices.index[-1].strftime("%Y-%m-%d") if len(prices) else "",
            "presets": presets_out,
        }
    )
