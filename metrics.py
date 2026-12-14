"""Quantitative performance analytics, criteria gating, and JSON sanitization."""

import math
from typing import Any, Optional

import numpy as np
import pandas as pd

from config import RISK_TIER_MAP, RISK_TIER_THRESHOLDS

TRADING_DAYS = 252.0


def sanitize_json(obj: Any) -> Any:
    """Recursively convert numpy types and non-finite floats into JSON-safe Python values."""
    if obj is None:
        return None
    if isinstance(obj, dict):
        return {str(k): sanitize_json(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [sanitize_json(v) for v in obj]
    if isinstance(obj, (np.bool_, bool)):
        return bool(obj)
    if isinstance(obj, (np.integer, int)):
        return int(obj)
    if isinstance(obj, (np.floating, float)):
        val = float(obj)
        if math.isnan(val) or math.isinf(val):
            return None
        return round(val, 6)
    if isinstance(obj, pd.Timestamp):
        return obj.strftime("%Y-%m-%d")
    return obj


def compute_equity_and_drawdown(ret: pd.Series) -> tuple[pd.Series, pd.Series]:
    eq = (1.0 + ret.fillna(0.0)).cumprod() * 100.0
    peak = eq.cummax()
    dd = (eq / peak - 1.0) * 100.0
    return eq, dd


def compute_period_metrics(
    ret: pd.Series,
    bench_ret: pd.Series,
    rf_ret: Optional[pd.Series] = None,
    turnover: Optional[pd.Series] = None,
) -> dict[str, Any]:
    """Compute institutional portfolio statistics on daily net returns."""
    ret = ret.dropna()
    if len(ret) < 20:
        return {
            "days": int(len(ret)),
            "cagr_pct": 0.0,
            "total_return_pct": 0.0,
            "ann_vol_pct": 0.0,
            "sharpe": 0.0,
            "sortino": 0.0,
            "max_drawdown_pct": 0.0,
            "calmar": 0.0,
            "win_month_pct": 0.0,
            "profit_factor": 0.0,
            "ann_turnover_pct": 0.0,
            "beta": 0.0,
            "alpha_pct": 0.0,
            "best_year_pct": 0.0,
            "worst_year_pct": 0.0,
        }

    bench = bench_ret.reindex(ret.index).fillna(0.0)
    rf = rf_ret.reindex(ret.index).fillna(0.0) if rf_ret is not None else pd.Series(0.0, index=ret.index)

    eq, dd = compute_equity_and_drawdown(ret)
    total_ret = eq.iloc[-1] / 100.0 - 1.0
    years = len(ret) / TRADING_DAYS
    cagr = (1.0 + total_ret) ** (1.0 / max(years, 1e-6)) - 1.0 if total_ret > -1.0 else -1.0

    ann_vol = float(ret.std(ddof=1) * math.sqrt(TRADING_DAYS))
    excess = ret - rf
    sharpe = (
        float(excess.mean() / ret.std(ddof=1) * math.sqrt(TRADING_DAYS))
        if ret.std(ddof=1) > 1e-12
        else 0.0
    )

    downside = np.minimum(excess.values, 0.0)
    downside_dev = float(np.sqrt(np.mean(downside**2)) * math.sqrt(TRADING_DAYS))
    sortino = float((excess.mean() * TRADING_DAYS) / downside_dev) if downside_dev > 1e-12 else 0.0

    max_dd_pct = float(dd.min())
    calmar = float((cagr * 100.0) / abs(max_dd_pct)) if max_dd_pct < -1e-6 else 0.0

    # Monthly statistics
    monthly_ret = (1.0 + ret).resample("ME").prod() - 1.0
    win_month_pct = float((monthly_ret > 0).mean() * 100.0) if len(monthly_ret) else 0.0
    pos_m = float(monthly_ret[monthly_ret > 0].sum())
    neg_m = float(abs(monthly_ret[monthly_ret < 0].sum()))
    profit_factor = float(pos_m / neg_m) if neg_m > 1e-9 else (10.0 if pos_m > 0 else 0.0)

    # Annual best / worst
    yearly_ret = (1.0 + ret).resample("YE").prod() - 1.0
    best_year_pct = float(yearly_ret.max() * 100.0) if len(yearly_ret) else 0.0
    worst_year_pct = float(yearly_ret.min() * 100.0) if len(yearly_ret) else 0.0

    # CAPM Beta & Alpha vs benchmark (excess returns)
    bench_ex = bench - rf
    bench_var = float(np.var(bench_ex.values, ddof=1))
    if bench_var > 1e-12:
        cov = float(np.cov(excess.values, bench_ex.values, ddof=1)[0, 1])
        beta = cov / bench_var
        alpha_daily = float(excess.mean() - beta * bench_ex.mean())
        alpha_pct = alpha_daily * TRADING_DAYS * 100.0
    else:
        beta = 0.0
        alpha_pct = 0.0

    ann_turnover_pct = (
        float(turnover.reindex(ret.index).fillna(0.0).mean() * TRADING_DAYS * 100.0)
        if turnover is not None
        else 0.0
    )

    return sanitize_json(
        {
            "days": int(len(ret)),
            "cagr_pct": round(cagr * 100.0, 2),
            "total_return_pct": round(total_ret * 100.0, 2),
            "ann_vol_pct": round(ann_vol * 100.0, 2),
            "sharpe": round(sharpe, 2),
            "sortino": round(sortino, 2),
            "max_drawdown_pct": round(max_dd_pct, 2),
            "calmar": round(calmar, 2),
            "win_month_pct": round(win_month_pct, 1),
            "profit_factor": round(profit_factor, 2),
            "ann_turnover_pct": round(ann_turnover_pct, 1),
            "beta": round(beta, 2),
            "alpha_pct": round(alpha_pct, 2),
            "best_year_pct": round(best_year_pct, 2),
            "worst_year_pct": round(worst_year_pct, 2),
        }
    )


def compute_monthly_matrix(ret: pd.Series) -> list[dict[str, Any]]:
    """Build year-by-month return matrix (%) for calendar heatmap rendering."""
    monthly = (1.0 + ret.dropna()).resample("ME").prod() - 1.0
    if monthly.empty:
        return []

    years = sorted(monthly.index.year.unique())
    matrix = []
    for yr in years:
        sub = monthly[monthly.index.year == yr]
        months: list[Optional[float]] = [None] * 12
        compounded = 1.0
        for dt, val in sub.items():
            m_idx = dt.month - 1
            months[m_idx] = round(float(val) * 100.0, 2)
            compounded *= 1.0 + float(val)
        matrix.append(
            {
                "year": int(yr),
                "months": months,
                "ytd": round((compounded - 1.0) * 100.0, 2),
            }
        )
    return sanitize_json(matrix)


def downsample_series(
    ret: pd.Series,
    bench_ret: pd.Series,
    max_points: int = 380,
) -> dict[str, Any]:
    """Compute Equity (base 100) & Drawdown (%) and downsample cleanly while keeping extrema."""
    eq, dd = compute_equity_and_drawdown(ret)
    bench_eq, bench_dd = compute_equity_and_drawdown(bench_ret.reindex(ret.index).fillna(0.0))

    n = len(eq)
    if n <= max_points:
        idx = np.arange(n)
    else:
        step = max(1, n // max_points)
        idx_set = set(range(0, n, step))
        idx_set.add(0)
        idx_set.add(n - 1)
        idx_set.add(int(np.argmin(dd.values)))
        idx_set.add(int(np.argmax(eq.values)))
        idx_set.add(int(np.argmin(bench_dd.values)))
        idx = np.array(sorted(idx_set))

    dates = [d.strftime("%Y-%m-%d") for d in eq.index[idx]]
    return sanitize_json(
        {
            "dates": dates,
            "strategy_equity": [round(float(v), 2) for v in eq.iloc[idx].values],
            "benchmark_equity": [round(float(v), 2) for v in bench_eq.iloc[idx].values],
            "strategy_dd": [round(float(v), 2) for v in dd.iloc[idx].values],
            "benchmark_dd": [round(float(v), 2) for v in bench_dd.iloc[idx].values],
        }
    )


def evaluate_criteria(
    full_metrics: dict[str, Any],
    oos_metrics: dict[str, Any],
    criteria: dict[str, float],
) -> dict[str, Any]:
    """Evaluate 5 institutional pass/fail gates and assign letter grade + Thai diagnostics."""
    checks = [
        {
            "key": "sharpe",
            "label": "Sharpe Ratio (Full)",
            "actual": full_metrics.get("sharpe", 0.0),
            "threshold": criteria["min_sharpe"],
            "op": ">=",
            "unit": "",
            "passed": (full_metrics.get("sharpe") or 0.0) >= criteria["min_sharpe"],
        },
        {
            "key": "oos_sharpe",
            "label": "OOS Sharpe (2020+)",
            "actual": oos_metrics.get("sharpe", 0.0),
            "threshold": criteria["min_oos_sharpe"],
            "op": ">=",
            "unit": "",
            "passed": (oos_metrics.get("sharpe") or 0.0) >= criteria["min_oos_sharpe"],
        },
        {
            "key": "max_drawdown",
            "label": "Max Drawdown",
            "actual": full_metrics.get("max_drawdown_pct", -100.0),
            "threshold": criteria["max_drawdown_pct"],
            "op": ">=",
            "unit": "%",
            "passed": (full_metrics.get("max_drawdown_pct") or -100.0) >= criteria["max_drawdown_pct"],
        },
        {
            "key": "cagr",
            "label": "CAGR (Net)",
            "actual": full_metrics.get("cagr_pct", 0.0),
            "threshold": criteria["min_cagr_pct"],
            "op": ">=",
            "unit": "%",
            "passed": (full_metrics.get("cagr_pct") or 0.0) >= criteria["min_cagr_pct"],
        },
        {
            "key": "calmar",
            "label": "Calmar Ratio",
            "actual": full_metrics.get("calmar", 0.0),
            "threshold": criteria["min_calmar"],
            "op": ">=",
            "unit": "",
            "passed": (full_metrics.get("calmar") or 0.0) >= criteria["min_calmar"],
        },
    ]

    score = sum(1 for c in checks if c["passed"])
    passed = score == len(checks)
    sharpe = full_metrics.get("sharpe", 0.0) or 0.0
    mdd = full_metrics.get("max_drawdown_pct", -100.0) or -100.0

    if passed:
        if sharpe >= 1.10 and mdd >= -15.0:
            grade = "A+"
        elif sharpe >= 0.90:
            grade = "A"
        else:
            grade = "B+"
    elif score == 4:
        grade = "B"
    elif score >= 2:
        grade = "C"
    else:
        grade = "F"

    reasons_th = []
    for c in checks:
        if not c["passed"]:
            if c["key"] == "sharpe":
                reasons_th.append(f"Sharpe รวม ({c['actual']:.2f}) ต่ำกว่าเกณฑ์ {c['threshold']:.2f}")
            elif c["key"] == "oos_sharpe":
                reasons_th.append(f"OOS Sharpe 2020+ ({c['actual']:.2f}) ต่ำกว่าเกณฑ์ {c['threshold']:.2f}")
            elif c["key"] == "max_drawdown":
                reasons_th.append(f"Max Drawdown ({c['actual']:.1f}%) ลึกเกินขีดจำกัด {c['threshold']:.1f}%")
            elif c["key"] == "cagr":
                reasons_th.append(f"CAGR สุทธิ ({c['actual']:.2f}%) ต่ำกว่าเกณฑ์ {c['threshold']:.1f}%")
            elif c["key"] == "calmar":
                reasons_th.append(f"Calmar Ratio ({c['actual']:.2f}) ต่ำกว่าเกณฑ์ {c['threshold']:.2f}")

    return sanitize_json(
        {
            "passed": passed,
            "score": score,
            "max_score": len(checks),
            "grade": grade,
            "checks": checks,
            "failure_reasons_th": reasons_th,
        }
    )


def classify_risk_profile(
    full_metrics: dict[str, Any],
    oos_metrics: dict[str, Any],
    evaluation: dict[str, Any],
) -> dict[str, Any]:
    """Classify a strategy into one of 6 Risk x Drawdown tiers and flag high-return rejected rescues."""
    vol = float(full_metrics.get("ann_vol_pct") or 0.0)
    dd_abs = abs(float(full_metrics.get("max_drawdown_pct") or 0.0))
    cagr = float(full_metrics.get("cagr_pct") or 0.0)
    sharpe = float(full_metrics.get("sharpe") or 0.0)
    oos_sh = float(oos_metrics.get("sharpe") or 0.0)
    passed = bool(evaluation.get("passed", False))
    score = int(evaluation.get("score") or 0)

    vol_low = float(RISK_TIER_THRESHOLDS["vol_low_max"])
    vol_med = float(RISK_TIER_THRESHOLDS["vol_med_max"])
    dd_low = float(RISK_TIER_THRESHOLDS["dd_low_max"])
    strict_dd = float(RISK_TIER_THRESHOLDS["strict_dd_limit"])
    rescue_cagr = float(RISK_TIER_THRESHOLDS["rescue_min_cagr"])

    if vol >= vol_med:
        risk_level = "HIGH"
        risk_key = "high"
    elif vol >= vol_low:
        risk_level = "MEDIUM"
        risk_key = "med"
    else:
        risk_level = "LOW"
        risk_key = "low"

    if dd_abs > dd_low:
        dd_level = "HIGH"
        dd_key = "high"
    else:
        dd_level = "LOW"
        dd_key = "low"

    tier_id = f"{risk_key}_risk_{dd_key}_dd"
    meta = RISK_TIER_MAP[tier_id]

    if (not passed) and (cagr >= rescue_cagr) and (dd_abs > strict_dd or vol >= vol_med):
        is_rescued = True
        rescue_category = "HIGH_RETURN_DD_REJECT"
        rescue_label_th = "💎 กำไรดีแต่ถูกปัดตกเพราะผันผวน/DD สูง"
    elif (not passed) and (
        score >= 4 or (cagr >= rescue_cagr and sharpe >= 0.60) or (sharpe >= 0.70 and oos_sh >= 0.70)
    ):
        is_rescued = True
        rescue_category = "NEAR_MISS_QUALITY"
        rescue_label_th = "✨ คุณภาพสูง เฉียดเกณฑ์คัดกรอง (4/5)"
    else:
        is_rescued = False
        rescue_category = None
        rescue_label_th = ""

    suggested_sleeve_pct = (
        100
        if dd_abs <= dd_low
        else max(20, min(95, int(round((dd_low / max(dd_abs, 1.0)) * 100.0))))
    )

    return sanitize_json(
        {
            "tier_id": tier_id,
            "tier_name_en": meta["name_en"],
            "tier_name_th": meta["name_th"],
            "tier_color": meta["color"],
            "tier_icon": meta["icon"],
            "tier_rule": meta["rule"],
            "investor_fit_th": meta["investor_fit_th"],
            "risk_level": risk_level,
            "dd_level": dd_level,
            "is_rescued": is_rescued,
            "rescue_category": rescue_category,
            "rescue_label_th": rescue_label_th,
            "suggested_sleeve_pct": suggested_sleeve_pct,
        }
    )
