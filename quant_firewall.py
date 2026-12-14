"""Institutional Anti-Overfitting Firewall for AlphaVault Quant Lab.

Implements Retail Quant Handbook statistical validation protocols:
1. Deflated Sharpe Ratio (DSR) — Bailey & López de Prado (2014)
2. Stationary Block Bootstrap — Politis & Romano (1994)
3. Walk-Forward Efficiency Ratio (Rolling & Anchored WFER) — Pardo (1992)
4. Combinatorial Purged Cross-Validation (CPCV) & Probability of Backtest
   Overfitting (PBO) + Parameter Plateau Audit — Bailey et al. (2014, 2017)
   & López de Prado (2018)
"""

from __future__ import annotations

import itertools
import math
from typing import Any, Optional

import numpy as np
import pandas as pd
from scipy.stats import kurtosis, norm, rankdata, skew

import database as db
from config import DEFAULT_COST_BPS, DEFAULT_EVAL_START, RISK_FREE_TICKER
from metrics import TRADING_DAYS, compute_equity_and_drawdown, sanitize_json
from strategies import CUSTOM_TEMPLATES, STRATEGIES, run_custom_template

EULER_MASCHERONI = 0.5772156649
SQRT_252 = math.sqrt(TRADING_DAYS)


def _align_excess_returns(
    daily_ret: pd.Series, rf_ret: Optional[pd.Series] = None
) -> tuple[pd.Series, pd.Series]:
    ret = daily_ret.dropna().astype(float)
    if rf_ret is not None and len(ret) > 0:
        rf = rf_ret.reindex(ret.index).fillna(0.0).astype(float)
    else:
        rf = pd.Series(0.0, index=ret.index, dtype=float)
    return ret, ret - rf


def _annualized_sharpe(ret_slice: pd.Series, rf_slice: pd.Series) -> float:
    if len(ret_slice) < 10:
        return 0.0
    ex = ret_slice - rf_slice
    sd = float(ex.std(ddof=1))
    if not math.isfinite(sd) or sd <= 1e-12:
        return 0.0
    val = float(ex.mean() / sd * SQRT_252)
    return val if math.isfinite(val) else 0.0


# ==============================================================================
# 1. Deflated Sharpe Ratio (Bailey & López de Prado, 2014)
# ==============================================================================
def compute_deflated_sharpe_ratio(
    daily_ret: pd.Series,
    rf_ret: Optional[pd.Series] = None,
    n_trials: int = 20,
    sharpe_var: Optional[float] = None,
) -> dict[str, Any]:
    """Compute exact Bailey & López de Prado (2014) Deflated Sharpe Ratio on daily excess returns."""
    _, excess = _align_excess_returns(daily_ret, rf_ret)
    t_len = len(excess)
    n_eff = max(int(n_trials), 1)

    if t_len < 20:
        return sanitize_json(
            {
                "dsr": 0.0,
                "sr_ann": 0.0,
                "sr0_ann": 0.0,
                "skewness": 0.0,
                "kurtosis": 3.0,
                "n_trials": n_eff,
                "passed_dsr": False,
                "verdict_th": "ข้อมูลผลตอบแทนสั้นเกินไป (< 20 วัน) ไม่สามารถคำนวณ Deflated Sharpe Ratio ได้",
            }
        )

    vals = excess.to_numpy(dtype=float)
    sigma = float(np.std(vals, ddof=1))
    if not math.isfinite(sigma) or sigma <= 1e-12:
        return sanitize_json(
            {
                "dsr": 0.0,
                "sr_ann": 0.0,
                "sr0_ann": 0.0,
                "skewness": 0.0,
                "kurtosis": 3.0,
                "n_trials": n_eff,
                "passed_dsr": False,
                "verdict_th": "ความผันผวนของผลตอบแทนส่วนเกินใกล้ศูนย์ ไม่สามารถประเมิน DSR ได้",
            }
        )

    sr_hat = float(np.mean(vals) / sigma)

    gamma3_raw = float(skew(vals, bias=False))
    gamma3 = gamma3_raw if math.isfinite(gamma3_raw) else 0.0

    # Pearson kurtosis (Fisher + 3, so Normal distribution = 3.0)
    gamma4_raw = float(kurtosis(vals, fisher=False, bias=False))
    gamma4 = gamma4_raw if math.isfinite(gamma4_raw) else 3.0

    # Cross-trial daily Sharpe variance with realistic floor (0.35 ann std / sqrt(252))^2
    min_daily_var = (0.35 / SQRT_252) ** 2
    provided_var = (
        float(sharpe_var)
        if sharpe_var is not None and math.isfinite(float(sharpe_var)) and float(sharpe_var) > 0.0
        else 0.0
    )
    var_sr = max(provided_var, min_daily_var)

    if n_eff <= 1:
        sr0 = 0.0
    else:
        p1 = 1.0 - 1.0 / float(n_eff)
        p2 = 1.0 - 1.0 / (float(n_eff) * math.e)
        z1 = float(norm.ppf(p1))
        z2 = float(norm.ppf(p2))
        sr0 = math.sqrt(var_sr) * ((1.0 - EULER_MASCHERONI) * z1 + EULER_MASCHERONI * z2)

    denom_sq = max(1e-9, 1.0 - gamma3 * sr_hat + ((gamma4 - 1.0) / 4.0) * (sr_hat ** 2))
    z_stat = ((sr_hat - sr0) * math.sqrt(max(t_len - 1, 1))) / math.sqrt(denom_sq)
    dsr = float(norm.cdf(z_stat))

    sr_ann = sr_hat * SQRT_252
    sr0_ann = sr0 * SQRT_252
    passed_dsr = bool(dsr >= 0.95)

    if passed_dsr:
        verdict_th = (
            f"ผ่านด่าน DSR ({dsr * 100.0:.1f}% >= 95%): Sharpe รายปี {sr_ann:.2f} "
            f"สูงกว่าเกณฑ์สุ่มจาก {n_eff} การทดลอง (SR0 = {sr0_ann:.2f}) อย่างมีนัยสำคัญทางสถิติ"
        )
    elif dsr >= 0.75:
        verdict_th = (
            f"ระดับเฝ้าระวัง ({dsr * 100.0:.1f}%): Sharpe รายปี {sr_ann:.2f} "
            f"สูงกว่าเกณฑ์สุ่ม (SR0 = {sr0_ann:.2f}) แต่ยังไม่ถึงระดับความเชื่อมั่น 95% หลังปรับ N={n_eff} การทดลอง"
        )
    else:
        verdict_th = (
            f"ไม่ผ่านด่าน DSR ({dsr * 100.0:.1f}% < 95%): มีความเสี่ยงจาก Selection Bias / Multiple Testing "
            f"(Sharpe {sr_ann:.2f} เทียบเกณฑ์สุ่ม SR0 = {sr0_ann:.2f} ที่ N={n_eff})"
        )

    return sanitize_json(
        {
            "dsr": round(dsr, 4),
            "sr_ann": round(sr_ann, 3),
            "sr0_ann": round(sr0_ann, 3),
            "skewness": round(gamma3, 3),
            "kurtosis": round(gamma4, 3),
            "n_trials": n_eff,
            "passed_dsr": passed_dsr,
            "verdict_th": verdict_th,
        }
    )


# ==============================================================================
# 2. Politis-Romano (1994) Stationary Block Bootstrap
# ==============================================================================
def politis_romano_block_bootstrap(
    daily_ret: pd.Series,
    n_boot: int = 400,
    avg_block_len: int = 10,
    seed: int = 42,
) -> dict[str, Any]:
    """Stationary Block Bootstrap (geometric block lengths, circular wrap-around)."""
    ret = daily_ret.dropna().to_numpy(dtype=float)
    t_len = len(ret)
    n_paths = max(int(n_boot), 10)
    block_len = max(int(avg_block_len), 1)

    if t_len < 20:
        return sanitize_json(
            {
                "actual_mdd_pct": 0.0,
                "dd_median_pct": 0.0,
                "dd_95_pct": 0.0,
                "dd_99_pct": 0.0,
                "dd_prob_worse_than_actual": 0.0,
                "prob_positive_cagr": 0.0,
                "hist_bins": [],
                "hist_counts": [],
                "n_boot": n_paths,
                "avg_block_len": block_len,
            }
        )

    # Historical actual Max Drawdown (%)
    eq_actual = np.cumprod(1.0 + ret)
    peak_actual = np.maximum.accumulate(eq_actual)
    actual_mdd_pct = float(np.min(eq_actual / peak_actual - 1.0) * 100.0)

    # Exact Politis & Romano (1994) vectorized stationary bootstrap:
    # Each step starts a new random block with probability p = 1 / avg_block_len,
    # otherwise continues circularly (i_{t-1} + 1) mod T.
    rng = np.random.default_rng(int(seed))
    p_new = 1.0 / float(block_len)

    new_block = rng.random((n_paths, t_len)) < p_new
    new_block[:, 0] = True
    rand_starts = rng.integers(0, t_len, size=(n_paths, t_len))

    pos = np.arange(t_len, dtype=np.int64)[None, :]
    start_pos = np.where(new_block, pos, 0)
    last_start_pos = np.maximum.accumulate(start_pos, axis=1)

    row_idx = np.arange(n_paths, dtype=np.int64)[:, None]
    boot_indices = (rand_starts[row_idx, last_start_pos] + (pos - last_start_pos)) % t_len
    boot_rets = ret[boot_indices]

    # Compute pathwise equity, max drawdown, and terminal CAGR
    boot_eq = np.cumprod(1.0 + boot_rets, axis=1)
    boot_peak = np.maximum.accumulate(boot_eq, axis=1)
    boot_mdd = np.min(boot_eq / boot_peak - 1.0, axis=1) * 100.0  # negative percentages

    years = t_len / TRADING_DAYS
    terminal = boot_eq[:, -1]
    boot_cagr = np.where(terminal > 0.0, terminal ** (1.0 / max(years, 1e-6)) - 1.0, -1.0)

    # Negative-percentage quantiles: 5th percentile = 95% worst-case tail DD
    dd_median_pct = float(np.percentile(boot_mdd, 50))
    dd_95_pct = float(np.percentile(boot_mdd, 5))
    dd_99_pct = float(np.percentile(boot_mdd, 1))
    dd_prob_worse = float(np.mean(boot_mdd < actual_mdd_pct))
    prob_pos_cagr = float(np.mean(boot_cagr > 0.0))

    n_bins = 16
    if float(np.ptp(boot_mdd)) <= 1e-9:
        hist_bins = [round(dd_median_pct, 2)]
        hist_counts = [int(n_paths)]
    else:
        counts, edges = np.histogram(boot_mdd, bins=n_bins)
        hist_bins = [round(float(0.5 * (edges[i] + edges[i + 1])), 2) for i in range(len(counts))]
        hist_counts = [int(c) for c in counts]

    return sanitize_json(
        {
            "actual_mdd_pct": round(actual_mdd_pct, 2),
            "dd_median_pct": round(dd_median_pct, 2),
            "dd_95_pct": round(dd_95_pct, 2),
            "dd_99_pct": round(dd_99_pct, 2),
            "dd_prob_worse_than_actual": round(dd_prob_worse, 4),
            "prob_positive_cagr": round(prob_pos_cagr, 4),
            "hist_bins": hist_bins,
            "hist_counts": hist_counts,
            "n_boot": n_paths,
            "avg_block_len": block_len,
        }
    )


# ==============================================================================
# 3. Walk-Forward Efficiency Ratio — Rolling & Anchored (Pardo, 1992)
# ==============================================================================
def compute_walk_forward_efficiency(
    daily_ret: pd.Series,
    rf_ret: Optional[pd.Series] = None,
    n_folds: int = 5,
) -> dict[str, Any]:
    """Split history into Rolling & Anchored 3:1 IS:OOS folds and compute WFER."""
    ret, _ = _align_excess_returns(daily_ret, rf_ret)
    rf = (
        rf_ret.reindex(ret.index).fillna(0.0).astype(float)
        if rf_ret is not None and len(ret) > 0
        else pd.Series(0.0, index=ret.index, dtype=float)
    )
    t_len = len(ret)
    req_folds = max(int(n_folds), 2)

    # Ensure each OOS block has at least ~30 trading days
    max_feasible_folds = max(0, (t_len // 30) - 3)
    eff_folds = min(req_folds, max_feasible_folds)

    if eff_folds < 2 or t_len < 150:
        return sanitize_json(
            {
                "wfer": 0.0,
                "wfer_rolling": 0.0,
                "wfer_anchored": 0.0,
                "mean_is_sharpe_rolling": 0.0,
                "mean_oos_sharpe_rolling": 0.0,
                "mean_is_sharpe_anchored": 0.0,
                "mean_oos_sharpe_anchored": 0.0,
                "is_nonpositive_flag": True,
                "passed_wfer": False,
                "n_folds": 0,
                "folds": [],
                "anchored_folds": [],
                "regime_diagnosis_th": "ข้อมูลประวัติศาสตร์สั้นเกินไปสำหรับแบ่ง Walk-Forward 3:1",
            }
        )

    # Partition into (eff_folds + 3) blocks so each Rolling fold has 3 blocks IS : 1 block OOS
    block_len = t_len // (eff_folds + 3)
    rolling_folds: list[dict[str, Any]] = []
    anchored_folds: list[dict[str, Any]] = []

    for k in range(eff_folds):
        roll_is_start = k * block_len
        is_end = (k + 3) * block_len
        oos_start = is_end
        oos_end = t_len if k == eff_folds - 1 else (k + 4) * block_len

        r_is_ret = ret.iloc[roll_is_start:is_end]
        r_is_rf = rf.iloc[roll_is_start:is_end]
        a_is_ret = ret.iloc[0:is_end]
        a_is_rf = rf.iloc[0:is_end]
        oos_ret = ret.iloc[oos_start:oos_end]
        oos_rf = rf.iloc[oos_start:oos_end]

        r_is_sr = _annualized_sharpe(r_is_ret, r_is_rf)
        a_is_sr = _annualized_sharpe(a_is_ret, a_is_rf)
        oos_sr = _annualized_sharpe(oos_ret, oos_rf)

        r_is_range = f"{r_is_ret.index[0].strftime('%Y-%m-%d')} .. {r_is_ret.index[-1].strftime('%Y-%m-%d')}"
        a_is_range = f"{a_is_ret.index[0].strftime('%Y-%m-%d')} .. {a_is_ret.index[-1].strftime('%Y-%m-%d')}"
        oos_range = f"{oos_ret.index[0].strftime('%Y-%m-%d')} .. {oos_ret.index[-1].strftime('%Y-%m-%d')}"

        rolling_folds.append(
            {
                "fold": k + 1,
                "is_range": r_is_range,
                "oos_range": oos_range,
                "is_sharpe": round(r_is_sr, 3),
                "oos_sharpe": round(oos_sr, 3),
            }
        )
        anchored_folds.append(
            {
                "fold": k + 1,
                "is_range": a_is_range,
                "oos_range": oos_range,
                "is_sharpe": round(a_is_sr, 3),
                "oos_sharpe": round(oos_sr, 3),
            }
        )

    mean_is_roll = float(np.mean([f["is_sharpe"] for f in rolling_folds]))
    mean_oos_roll = float(np.mean([f["oos_sharpe"] for f in rolling_folds]))
    mean_is_anch = float(np.mean([f["is_sharpe"] for f in anchored_folds]))
    mean_oos_anch = float(np.mean([f["oos_sharpe"] for f in anchored_folds]))

    roll_is_nonpos = mean_is_roll <= 0.0
    anch_is_nonpos = mean_is_anch <= 0.0

    raw_wfer_roll = mean_oos_roll / max(abs(mean_is_roll), 0.15)
    raw_wfer_anch = mean_oos_anch / max(abs(mean_is_anch), 0.15)

    wfer_rolling = (
        float(np.clip(min(0.0, raw_wfer_roll), -2.0, 0.0))
        if roll_is_nonpos
        else float(np.clip(raw_wfer_roll, -2.0, 2.5))
    )
    wfer_anchored = (
        float(np.clip(min(0.0, raw_wfer_anch), -2.0, 0.0))
        if anch_is_nonpos
        else float(np.clip(raw_wfer_anch, -2.0, 2.5))
    )

    passed_wfer = bool(
        mean_oos_roll > 0.0
        and (
            (not roll_is_nonpos and wfer_rolling >= 0.50)
            or (not anch_is_nonpos and wfer_anchored >= 0.50)
        )
    )

    if roll_is_nonpos and anch_is_nonpos:
        regime_diagnosis_th = (
            "In-Sample Sharpe เฉลี่ยไม่เป็นบวก (<= 0): กลยุทธ์ไม่แสดงความได้เปรียบในช่วงฝึก "
            "จึงไม่สามารถยืนยัน Walk-Forward Efficiency ได้"
        )
    elif wfer_rolling >= 0.60 and wfer_anchored >= 0.60:
        if wfer_anchored >= wfer_rolling + 0.10:
            regime_diagnosis_th = (
                f"Edge มีเสถียรภาพเชิงโครงสร้างข้ามหลายวัฏจักร (Anchored WFER {wfer_anchored:.2f} > "
                f"Rolling {wfer_rolling:.2f}): ตามหลัก Pardo (1992) การสะสมข้อมูลระยะยาวช่วยให้ผล OOS แข็งแกร่งขึ้น"
            )
        elif wfer_rolling >= wfer_anchored + 0.10:
            regime_diagnosis_th = (
                f"ตรวจพบ Regime Shift แต่กลยุทธ์ปรับตัวตามสภาวะล่าสุดได้ดี (Rolling WFER {wfer_rolling:.2f} > "
                f"Anchored {wfer_anchored:.2f}): ตามหลัก Pardo (1992) หน้าต่างเคลื่อนที่สะท้อนสภาวะปัจจุบันได้ดีกว่า"
            )
        else:
            regime_diagnosis_th = (
                f"ผ่านเกณฑ์ Pardo (1992) แข็งแกร่งทั้ง Rolling ({wfer_rolling:.2f}) และ Anchored ({wfer_anchored:.2f}): "
                f"ประสิทธิภาพ Out-of-Sample รักษาระดับได้เกิน 60% ของ In-Sample อย่างสม่ำเสมอ"
            )
    elif max(wfer_rolling, wfer_anchored) >= 0.50 and mean_oos_roll > 0.0:
        regime_diagnosis_th = (
            f"ผ่านเกณฑ์ขั้นต่ำแบบระมัดระวัง (Rolling WFER {wfer_rolling:.2f}, Anchored {wfer_anchored:.2f}): "
            f"ประสิทธิภาพ OOS ชะลอลงบ้างจาก IS ควรจับตาการเปลี่ยนสภาวะตลาด"
        )
    else:
        regime_diagnosis_th = (
            f"WFER ต่ำกว่าเกณฑ์ 0.50 (Rolling {wfer_rolling:.2f}, Anchored {wfer_anchored:.2f}): "
            f"ผลตอบแทน Out-of-Sample ดรอปหนักจาก In-Sample บ่งชี้ความเสี่ยง Overfitting หรือ Regime เปลี่ยนแปลง"
        )

    return sanitize_json(
        {
            "wfer": round(wfer_rolling, 3),
            "wfer_rolling": round(wfer_rolling, 3),
            "wfer_anchored": round(wfer_anchored, 3),
            "mean_is_sharpe_rolling": round(mean_is_roll, 3),
            "mean_oos_sharpe_rolling": round(mean_oos_roll, 3),
            "mean_is_sharpe_anchored": round(mean_is_anch, 3),
            "mean_oos_sharpe_anchored": round(mean_oos_anch, 3),
            "is_nonpositive_flag": bool(roll_is_nonpos or anch_is_nonpos),
            "passed_wfer": passed_wfer,
            "n_folds": len(rolling_folds),
            "folds": rolling_folds,
            "anchored_folds": anchored_folds,
            "regime_diagnosis_th": regime_diagnosis_th,
        }
    )


# ==============================================================================
# 4. Combinatorial Purged Cross-Validation (CPCV) & PBO + Parameter Plateau
# ==============================================================================
def _snap_value(val: float, p_min: float, p_max: float, p_step: float, p_type: str) -> Any:
    clamped = min(max(val, p_min), p_max)
    if p_step > 0:
        snapped = p_min + round((clamped - p_min) / p_step) * p_step
        clamped = min(max(snapped, p_min), p_max)
    if p_type == "int":
        return int(round(clamped))
    return round(float(clamped), 4)


def _neighbor_values(spec: dict[str, Any], default_val: Any, target_count: int = 3) -> list[Any]:
    p_type = str(spec.get("type", "float"))
    p_min = float(spec.get("min", default_val))
    p_max = float(spec.get("max", default_val))
    p_step = float(spec.get("step", 1 if p_type == "int" else 0.05))
    d_val = float(default_val)

    if p_max <= p_min or p_step <= 0:
        return [int(round(d_val)) if p_type == "int" else round(d_val, 4)]

    if target_count <= 3:
        raw_delta = max(p_step, (p_max - p_min) / 5.0)
        delta = max(p_step, round(raw_delta / p_step) * p_step)
        mid = _snap_value(d_val, p_min, p_max, p_step, p_type)
        low = _snap_value(d_val - delta, p_min, p_max, p_step, p_type)
        high = _snap_value(d_val + delta, p_min, p_max, p_step, p_type)
        vals = [low, mid, high]
        if low == mid:
            vals.append(_snap_value(d_val + 2.0 * delta, p_min, p_max, p_step, p_type))
        if high == mid:
            vals.insert(0, _snap_value(d_val - 2.0 * delta, p_min, p_max, p_step, p_type))
        # Deduplicate while keeping sorted order and ensuring default is present
        uniq = sorted(set(vals))
        if mid not in uniq:
            uniq.append(mid)
            uniq.sort()
        return uniq[:3] if len(uniq) >= 3 else uniq

    # 1D grid (6-7 points spanning [min, max] and always including default)
    lin = np.linspace(p_min, p_max, target_count)
    snapped = [_snap_value(float(x), p_min, p_max, p_step, p_type) for x in lin]
    mid = _snap_value(d_val, p_min, p_max, p_step, p_type)
    snapped.append(mid)
    uniq = sorted(set(snapped))
    return uniq[:9]


def _is_valid_param_combo(params: dict[str, Any]) -> bool:
    if "fast_sma" in params and "slow_sma" in params:
        if float(params["fast_sma"]) >= float(params["slow_sma"]):
            return False
    if "exit_z" in params and "entry_z" in params:
        if float(params["exit_z"]) >= float(params["entry_z"]):
            return False
    if "skip_days" in params and "lookback_days" in params:
        if float(params["skip_days"]) >= float(params["lookback_days"]) * 0.5:
            return False
    if "exit_sma" in params and "trend_sma" in params:
        if float(params["exit_sma"]) >= float(params["trend_sma"]):
            return False
    return True


def _build_parameter_grid(
    default_params: dict[str, Any], param_schema: list[dict[str, Any]]
) -> tuple[list[dict[str, Any]], list[str]]:
    numeric_specs = [
        s
        for s in param_schema
        if s.get("type") in ("int", "float")
        and s.get("key") in default_params
        and s.get("min") is not None
        and s.get("max") is not None
    ]

    if not numeric_specs:
        return [dict(default_params)], []

    configs: list[dict[str, Any]] = []
    seen_keys: set[tuple[tuple[str, Any], ...]] = set()

    def _add_cfg(cfg: dict[str, Any]) -> None:
        if not _is_valid_param_combo(cfg):
            return
        sig = tuple(sorted(cfg.items()))
        if sig not in seen_keys:
            seen_keys.add(sig)
            configs.append(cfg)

    # Always include exact default params
    _add_cfg(dict(default_params))

    if len(numeric_specs) == 1:
        s0 = numeric_specs[0]
        k0 = s0["key"]
        varied_keys = [k0]
        for v0 in _neighbor_values(s0, default_params[k0], target_count=7):
            cfg = dict(default_params)
            cfg[k0] = v0
            _add_cfg(cfg)
    else:
        s0, s1 = numeric_specs[0], numeric_specs[1]
        k0, k1 = s0["key"], s1["key"]
        varied_keys = [k0, k1]
        v0_list = _neighbor_values(s0, default_params[k0], target_count=3)
        v1_list = _neighbor_values(s1, default_params[k1], target_count=3)
        # Symmetric 7-point 2D neighborhood around default (axial neighbors + diagonals)
        d0 = default_params[k0]
        d1 = default_params[k1]
        for v0 in v0_list:
            cfg = dict(default_params)
            cfg[k0] = v0
            _add_cfg(cfg)
        for v1 in v1_list:
            cfg = dict(default_params)
            cfg[k1] = v1
            _add_cfg(cfg)
        for v0, v1 in itertools.product(v0_list, v1_list):
            if v0 != d0 and v1 != d1:
                cfg = dict(default_params)
                cfg[k0] = v0
                cfg[k1] = v1
                _add_cfg(cfg)
                if len(configs) >= 7:
                    break

        # If constraints pruned too many configs (< 6), pad along a 3rd param or 1st param
        if len(configs) < 6 and len(numeric_specs) >= 3:
            s2 = numeric_specs[2]
            k2 = s2["key"]
            varied_keys.append(k2)
            for v2 in _neighbor_values(s2, default_params[k2], target_count=3):
                cfg = dict(default_params)
                cfg[k2] = v2
                _add_cfg(cfg)
        if len(configs) < 6:
            for v0 in _neighbor_values(s0, default_params[k0], target_count=7):
                cfg = dict(default_params)
                cfg[k0] = v0
                _add_cfg(cfg)

    return configs[:9], varied_keys


def _causal_net_returns(
    target_w: pd.DataFrame,
    prices: pd.DataFrame,
    cost_bps: float,
    eval_ts: pd.Timestamp,
) -> pd.Series:
    """Strictly causal T+1 weight execution with transaction costs on risky turnover."""
    exec_w = target_w.shift(1).fillna(0.0)
    asset_rets = prices[exec_w.columns].pct_change(fill_method=None).fillna(0.0)

    exec_eval = exec_w.loc[eval_ts:]
    rets_eval = asset_rets.loc[eval_ts:]

    risky_cols = [c for c in exec_eval.columns if c != RISK_FREE_TICKER]
    if risky_cols:
        traded = (
            exec_eval[risky_cols]
            .diff()
            .abs()
            .sum(axis=1)
            .fillna(exec_eval[risky_cols].iloc[0].abs().sum())
        )
    else:
        traded = pd.Series(0.0, index=exec_eval.index, dtype=float)

    gross_ret = (exec_eval * rets_eval).sum(axis=1)
    return gross_ret - traded * (float(cost_bps) / 10000.0)


def run_cpcv_pbo_audit(
    strategy_id: str,
    prices: pd.DataFrame,
    cost_bps: float = DEFAULT_COST_BPS,
    eval_start: str = DEFAULT_EVAL_START,
    n_blocks: int = 8,
    embargo_days: int = 10,
) -> dict[str, Any]:
    """Run Combinatorial Purged Cross-Validation (CPCV), Bailey PBO, and Parameter Plateau audit."""
    if strategy_id in STRATEGIES:
        meta = STRATEGIES[strategy_id]
        default_params = dict(meta["default_params"])
        param_schema = list(meta.get("param_schema", []))

        def _run_weights(cfg: dict[str, Any]) -> pd.DataFrame:
            return meta["fn"](prices, cfg)

    else:
        c_spec = db.get_custom_strategy(strategy_id)
        if c_spec is None:
            raise KeyError(f"Unknown strategy_id: {strategy_id}")
        tmpl = next(
            (t for t in CUSTOM_TEMPLATES if t["id"] == c_spec["template_id"]),
            CUSTOM_TEMPLATES[0],
        )
        default_params = dict(c_spec["params"])
        param_schema = list(tmpl.get("param_schema", []))

        def _run_weights(cfg: dict[str, Any]) -> pd.DataFrame:
            return run_custom_template(c_spec["template_id"], prices, c_spec["tickers"], cfg)

    eval_ts = pd.Timestamp(eval_start)
    if eval_ts not in prices.index:
        valid = prices.index[prices.index >= eval_ts]
        if len(valid) == 0:
            raise ValueError(f"No price data on or after eval_start={eval_start}")
        eval_ts = valid[0]

    grid_configs, varied_keys = _build_parameter_grid(default_params, param_schema)
    rf_series = (
        prices[RISK_FREE_TICKER].pct_change().loc[eval_ts:].fillna(0.0)
        if RISK_FREE_TICKER in prices.columns
        else pd.Series(0.0, index=prices.loc[eval_ts:].index, dtype=float)
    )

    ret_cols: list[np.ndarray] = []
    grid_results: list[dict[str, Any]] = []
    common_index: Optional[pd.DatetimeIndex] = None

    for cfg in grid_configs:
        target_w = _run_weights(cfg)
        net_ret = _causal_net_returns(target_w, prices, cost_bps=cost_bps, eval_ts=eval_ts)
        if common_index is None:
            common_index = net_ret.index
        else:
            net_ret = net_ret.reindex(common_index).fillna(0.0)

        rf_aligned = rf_series.reindex(net_ret.index).fillna(0.0)
        sr = _annualized_sharpe(net_ret, rf_aligned)
        eq, dd = compute_equity_and_drawdown(net_ret)
        total_ret = float(eq.iloc[-1] / 100.0 - 1.0) if len(eq) > 0 else 0.0
        years = max(len(net_ret) / TRADING_DAYS, 1e-6)
        cagr_pct = ((1.0 + total_ret) ** (1.0 / years) - 1.0) * 100.0 if total_ret > -1.0 else -100.0
        max_dd_pct = float(dd.min()) if len(dd) > 0 else 0.0

        is_default = cfg == default_params
        if varied_keys:
            label = ", ".join(f"{k}={cfg[k]}" for k in varied_keys if k in cfg)
        else:
            label = "Default"
        if is_default:
            label = f"{label} (Default)"

        ret_cols.append(net_ret.to_numpy(dtype=float))
        grid_results.append(
            {
                "label": label,
                "params": dict(cfg),
                "sharpe": round(sr, 3),
                "cagr_pct": round(cagr_pct, 2),
                "max_dd_pct": round(max_dd_pct, 2),
                "is_default": is_default,
            }
        )

    t_len = len(common_index) if common_index is not None else 0
    m_configs = len(ret_cols)

    # Parameter Plateau ratio: fraction of neighboring configs retaining >= 70% of peak Sharpe (and > 0)
    sharpes = [r["sharpe"] for r in grid_results]
    best_sharpe = max(sharpes) if sharpes else 0.0
    median_sharpe = float(np.median(sharpes)) if sharpes else 0.0
    default_sharpe = next((r["sharpe"] for r in grid_results if r["is_default"]), median_sharpe)
    if best_sharpe > 0.0 and sharpes:
        plateau_ratio = float(np.mean([s >= 0.70 * best_sharpe and s > 0.0 for s in sharpes]))
    else:
        plateau_ratio = 0.0

    # Ensure even number of CPCV blocks >= 4
    s_blocks = max(4, int(n_blocks))
    if s_blocks % 2 != 0:
        s_blocks += 1
    embargo = max(0, int(embargo_days))

    if m_configs < 2 or t_len < s_blocks * (embargo * 2 + 20):
        return sanitize_json(
            {
                "strategy_id": strategy_id,
                "pbo": 0.5,
                "pbo_pct": 50.0,
                "pbo_grade": "Caution",
                "passed_pbo": False,
                "n_splits": 0,
                "n_blocks": s_blocks,
                "embargo_days": embargo,
                "n_configs": m_configs,
                "median_logit": 0.0,
                "prob_oos_loss": 0.5,
                "is_winner_mean_sharpe": round(best_sharpe, 3),
                "oos_winner_mean_sharpe": round(median_sharpe, 3),
                "plateau_ratio": round(plateau_ratio, 3),
                "passed_plateau": bool(plateau_ratio >= 0.50),
                "default_sharpe": round(default_sharpe, 3),
                "best_sharpe": round(best_sharpe, 3),
                "median_grid_sharpe": round(median_sharpe, 3),
                "grid_results": grid_results,
                "verdict_th": "มีชุดพารามิเตอร์หรือจำนวนวันไม่เพียงพอสำหรับรัน CPCV/PBO",
            }
        )

    ret_mat = np.column_stack(ret_cols)  # shape (T, M)
    rf_vec = rf_series.reindex(common_index).fillna(0.0).to_numpy(dtype=float)
    excess_mat = ret_mat - rf_vec[:, None]

    block_indices = np.array_split(np.arange(t_len, dtype=np.int64), s_blocks)
    half = s_blocks // 2
    all_block_ids = set(range(s_blocks))

    logits: list[float] = []
    is_winner_srs: list[float] = []
    oos_winner_srs: list[float] = []

    for train_tuple in itertools.combinations(range(s_blocks), half):
        train_set = set(train_tuple)
        test_set = all_block_ids - train_set

        # Purging & Embargo at every boundary between train and test blocks
        train_parts: list[np.ndarray] = []
        for b in train_tuple:
            arr = block_indices[b]
            start_cut = embargo if (b - 1) in test_set else 0
            end_cut = len(arr) - embargo if (b + 1) in test_set else len(arr)
            if end_cut > start_cut:
                train_parts.append(arr[start_cut:end_cut])

        test_parts = [block_indices[b] for b in sorted(test_set)]
        if not train_parts or not test_parts:
            continue

        tr_idx = np.concatenate(train_parts)
        te_idx = np.concatenate(test_parts)
        if len(tr_idx) < 30 or len(te_idx) < 30:
            continue

        ex_tr = excess_mat[tr_idx]
        sd_tr = np.std(ex_tr, axis=0, ddof=1)
        sr_tr = np.where(sd_tr > 1e-12, np.mean(ex_tr, axis=0) / sd_tr * SQRT_252, -1e9)

        ex_te = excess_mat[te_idx]
        sd_te = np.std(ex_te, axis=0, ddof=1)
        sr_te = np.where(sd_te > 1e-12, np.mean(ex_te, axis=0) / sd_te * SQRT_252, -1e9)

        n_star = int(np.argmax(sr_tr))
        ranks_oos = rankdata(sr_te, method="average")  # 1 (worst) .. M (best)
        omega = float(ranks_oos[n_star]) / float(m_configs + 1)
        omega = min(max(omega, 1e-6), 1.0 - 1e-6)
        logit_val = math.log(omega / (1.0 - omega))

        logits.append(logit_val)
        is_winner_srs.append(float(sr_tr[n_star]))
        oos_winner_srs.append(float(sr_te[n_star]))

    logits_arr = np.asarray(logits, dtype=float)
    oos_arr = np.asarray(oos_winner_srs, dtype=float)
    is_arr = np.asarray(is_winner_srs, dtype=float)

    pbo = float(np.mean(logits_arr < 0.0)) if len(logits_arr) > 0 else 0.5
    median_logit = float(np.median(logits_arr)) if len(logits_arr) > 0 else 0.0
    prob_oos_loss = float(np.mean(oos_arr < 0.0)) if len(oos_arr) > 0 else 0.5
    is_mean_sr = float(np.mean(is_arr)) if len(is_arr) > 0 else 0.0
    oos_mean_sr = float(np.mean(oos_arr)) if len(oos_arr) > 0 else 0.0

    if pbo < 0.10:
        pbo_grade = "Robust"
        grade_th = "แข็งแกร่งมาก (Robust) — โอกาส Overfit ต่ำมาก พารามิเตอร์ที่ดีที่สุดในอดีตยังคงติดกลุ่มนำใน Out-of-Sample"
    elif pbo < 0.30:
        pbo_grade = "Good"
        grade_th = "ดี (Good) — ความเสี่ยง Overfit อยู่ในเกณฑ์ต่ำที่ระดับสถาบันยอมรับได้"
    elif pbo <= 0.50:
        pbo_grade = "Caution"
        grade_th = "ควรระมัดระวัง (Caution) — อันดับพารามิเตอร์แกว่งระหว่าง IS และ OOS ค่อนข้างมาก ควรใช้ค่ากลางของ Plateau"
    else:
        pbo_grade = "Overfit"
        grade_th = "เสี่ยง Overfit สูง (Overfit) — พารามิเตอร์ที่ชนะใน IS มักตกไปอยู่ครึ่งล่างใน OOS เกิน 50% ของการแบ่ง CPCV"

    plateau_pct = plateau_ratio * 100.0
    verdict_th = (
        f"CPCV {len(logits_arr)} เส้นทาง (Embargo {embargo} วัน, {m_configs} ชุดพารามิเตอร์): "
        f"PBO = {pbo * 100.0:.1f}% ({pbo_grade}) | Parameter Plateau = {plateau_pct:.0f}% "
        f"ของชุดข้างเคียงรักษา Sharpe ได้ >= 70% ของจุดสูงสุด — {grade_th}"
    )

    return sanitize_json(
        {
            "strategy_id": strategy_id,
            "pbo": round(pbo, 4),
            "pbo_pct": round(pbo * 100.0, 1),
            "pbo_grade": pbo_grade,
            "passed_pbo": bool(pbo < 0.30),
            "n_splits": int(len(logits_arr)),
            "n_blocks": s_blocks,
            "embargo_days": embargo,
            "n_configs": m_configs,
            "median_logit": round(median_logit, 3),
            "prob_oos_loss": round(prob_oos_loss, 4),
            "is_winner_mean_sharpe": round(is_mean_sr, 3),
            "oos_winner_mean_sharpe": round(oos_mean_sr, 3),
            "plateau_ratio": round(plateau_ratio, 3),
            "passed_plateau": bool(plateau_ratio >= 0.50),
            "default_sharpe": round(default_sharpe, 3),
            "best_sharpe": round(best_sharpe, 3),
            "median_grid_sharpe": round(median_sharpe, 3),
            "grid_results": grid_results,
            "verdict_th": verdict_th,
        }
    )


# ==============================================================================
# 5. Unified Strategy Anti-Overfitting Firewall
# ==============================================================================
def run_strategy_firewall(
    strategy_id: str,
    daily_ret: pd.Series,
    rf_ret: Optional[pd.Series] = None,
    prices: Optional[pd.DataFrame] = None,
    include_cpcv: bool = False,
) -> dict[str, Any]:
    """Combine DSR (with Trial Ledger), Block Bootstrap, WFER, and optional CPCV/PBO."""
    trial_stats = db.get_trial_stats(strategy_id=strategy_id)
    n_trials = max(int(trial_stats.get("total_trials", 0)), len(STRATEGIES))
    sharpe_var = trial_stats.get("sharpe_var") or None

    dsr_res = compute_deflated_sharpe_ratio(
        daily_ret=daily_ret,
        rf_ret=rf_ret,
        n_trials=n_trials,
        sharpe_var=sharpe_var,
    )
    boot_res = politis_romano_block_bootstrap(daily_ret=daily_ret, n_boot=400, avg_block_len=10, seed=42)
    wfer_res = compute_walk_forward_efficiency(daily_ret=daily_ret, rf_ret=rf_ret, n_folds=5)

    cpcv_res: Optional[dict[str, Any]] = None
    if include_cpcv and prices is not None:
        cpcv_res = run_cpcv_pbo_audit(strategy_id=strategy_id, prices=prices)

    if cpcv_res is not None:
        checks = [
            {
                "key": "dsr",
                "label": "Deflated Sharpe Ratio (>= 0.95)",
                "passed": bool(dsr_res["passed_dsr"]),
                "value": dsr_res["dsr"],
            },
            {
                "key": "bootstrap",
                "label": "Block Bootstrap Tail & Growth",
                "passed": bool(boot_res["prob_positive_cagr"] >= 0.90 and boot_res["dd_95_pct"] >= -30.0),
                "value": boot_res["dd_95_pct"],
            },
            {
                "key": "wfer",
                "label": "Walk-Forward Efficiency (>= 0.50)",
                "passed": bool(wfer_res["passed_wfer"]),
                "value": wfer_res["wfer_rolling"],
            },
            {
                "key": "cpcv_pbo",
                "label": "CPCV PBO (< 30%)",
                "passed": bool(cpcv_res["passed_pbo"]),
                "value": cpcv_res["pbo"],
            },
        ]
        firewall_score = sum(1 for c in checks if c["passed"])
        firewall_passed = bool(firewall_score >= 3 and cpcv_res["pbo"] < 0.50)
    else:
        checks = [
            {
                "key": "dsr",
                "label": "Deflated Sharpe Ratio (>= 0.95)",
                "passed": bool(dsr_res["passed_dsr"]),
                "value": dsr_res["dsr"],
            },
            {
                "key": "bootstrap_growth",
                "label": "Bootstrap Positive CAGR (>= 90%)",
                "passed": bool(boot_res["prob_positive_cagr"] >= 0.90),
                "value": boot_res["prob_positive_cagr"],
            },
            {
                "key": "bootstrap_tail",
                "label": "Bootstrap 95% Stress DD (>= -30%)",
                "passed": bool(boot_res["dd_95_pct"] >= -30.0),
                "value": boot_res["dd_95_pct"],
            },
            {
                "key": "wfer",
                "label": "Walk-Forward Efficiency (>= 0.50)",
                "passed": bool(wfer_res["passed_wfer"]),
                "value": wfer_res["wfer_rolling"],
            },
        ]
        firewall_score = sum(1 for c in checks if c["passed"])
        firewall_passed = bool(firewall_score >= 3)

    if firewall_score == 4:
        summary_th = "ผ่านด่าน Anti-Overfitting ครบทั้ง 4 มิติ — สัญญาณมีความแข็งแกร่งเชิงสถิติสูง"
    elif firewall_score == 3:
        summary_th = "ผ่านเกณฑ์ Anti-Overfitting ระดับมาตรฐาน (3/4) — แนะนำให้ตรวจสอบจุดอ่อนที่เหลือเพิ่มเติมด้วย CPCV/PBO"
    elif firewall_score == 2:
        summary_th = "ผ่านเพียงครึ่งหนึ่ง (2/4) — มีสัญญาณเปราะบางต่อการ Overfit หรือ Tail Drawdown ควรลดขนาดพอร์ต"
    else:
        summary_th = f"ไม่ผ่านด่าน Anti-Overfitting ({firewall_score}/4) — มีความเสี่ยงสูงว่าเป็น False Positive / Data-Mined Edge"

    return sanitize_json(
        {
            "strategy_id": strategy_id,
            "firewall_score": int(firewall_score),
            "firewall_max_score": 4,
            "firewall_passed": firewall_passed,
            "checks": checks,
            "dsr": dsr_res,
            "bootstrap": boot_res,
            "wfer": wfer_res,
            "cpcv": cpcv_res,
            "trial_ledger": {
                "total_trials": int(trial_stats["total_trials"]),
                "strategy_trials": int(trial_stats["strategy_trials"]),
                "effective_n_trials": n_trials,
                "sharpe_var": trial_stats["sharpe_var"],
            },
            "summary_th": summary_th,
        }
    )
