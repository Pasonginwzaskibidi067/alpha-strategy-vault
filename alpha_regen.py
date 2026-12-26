"""Alpha Regeneration & Self-Healing Replacement Engine.

Extends AlphaVault's 4-Pillar Alpha Decay Governance (Page's CUSUM, Wald SPRT, BOCPD, Cost-Drag)
with a 3-Stage Recovery Pipeline & Causal Self-Healing Rotation Proof:
1. Walk-Forward Parameter Re-Calibration (anti-overfit OOS + Recent 2Y + WFER + CUSUM scoring)
2. Drop-In Healthy Replacement Matching (same-branch upgrade & uncorrelated shield)
3. Next-Gen Architecture Challenger Synthesis (Adaptive Trend-Shield, TSMOM, Dual-Mom, Risk Parity)
4. Strictly Causal Self-Healing Auto-Replace Portfolio Simulation (RED/decaying slots -> healthy top peer)
"""

from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import datetime, timezone
import json
import math
import multiprocessing
import os
from pathlib import Path
import time
from typing import Any, Optional

import numpy as np
import pandas as pd

import alpha_decay
import backtester
import cockpit_pure
from config import (
    BENCHMARK_TICKER,
    BRANCH_MAP,
    DATA_DIR,
    DEFAULT_COST_BPS,
    DEFAULT_EVAL_START,
    DEFAULT_OOS_START,
    EXNESS_ALL_UNIVERSE,
    RISK_FREE_TICKER,
)
from data_loader import get_prices
import database as db
from metrics import compute_equity_and_drawdown, compute_period_metrics, sanitize_json
import robustness_lab
from strategies import CUSTOM_TEMPLATES, STRATEGIES, run_custom_template

_TIER_RANK = {"GREEN": 3, "YELLOW": 2, "RED": 1}
_EXNESS_SET = set(EXNESS_ALL_UNIVERSE)
ALPHA_REGEN_CACHE_PATH = DATA_DIR / "alpha_regen_cache.json"
ALPHA_REGEN_CADENCE_CACHE_PATH = DATA_DIR / "alpha_regen_cadence_cache.json"
CADENCE_BENCHMARK_STRATEGIES: tuple[str, ...] = (
    "sector_momentum",
    "vol_target_trend",
    "ai_hybrid_canary_mom",
    "tsmom",
    "adaptive_aa",
    "credit_trend_canary",
    "qf_ito_vol_drag_optimal",
    "qp_shannon_rebal_premium",
)
_CADENCE_GRID_CACHE: dict[str, dict[str, Any]] = {}


def load_cached_overview() -> Optional[dict[str, Any]]:
    if not ALPHA_REGEN_CACHE_PATH.exists():
        return None
    try:
        data = json.loads(ALPHA_REGEN_CACHE_PATH.read_text(encoding="utf-8"))
        if isinstance(data, dict) and data.get("plans") and data.get("self_healing"):
            # Merge live overrides & history from SQLite so UI never shows stale audit logs
            overrides = db.get_all_strategy_param_overrides()
            history = db.list_alpha_regen_history(limit=30)
            data["overrides"] = overrides
            data["history"] = history
            sm = data.setdefault("summary", {})
            sm["active_overrides_count"] = len(overrides)
            sm["history_count"] = len(history)
            for sid, plan in (data.get("plans") or {}).items():
                rec = overrides.get(sid)
                plan["has_override"] = bool(rec)
                plan["override"] = rec
            return data
    except Exception:
        return None
    return None


def save_cached_overview(payload: dict[str, Any]) -> None:
    try:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        tmp = ALPHA_REGEN_CACHE_PATH.with_suffix(".tmp")
        tmp.write_text(json.dumps(sanitize_json(payload), ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        tmp.replace(ALPHA_REGEN_CACHE_PATH)
    except Exception:
        pass


def _snap_param(val: float, p_min: float, p_max: float, p_step: float, p_type: str) -> Any:
    clamped = max(p_min, min(p_max, float(val)))
    if p_step > 0:
        steps = round((clamped - p_min) / p_step)
        snapped = p_min + steps * p_step
        clamped = max(p_min, min(p_max, snapped))
    if p_type == "int":
        return int(round(clamped))
    return round(float(clamped), 4)


def _unwrap_rob(
    rob_map: Optional[dict[str, dict[str, Any]]],
    strategy_id: str,
    bt: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    if rob_map:
        raw = rob_map.get(strategy_id)
        if isinstance(raw, dict) and isinstance(raw.get("payload"), dict):
            return raw["payload"]
        if isinstance(raw, dict) and raw:
            return raw
    if bt:
        return (bt.get("metrics") or {}).get("robustness") or {}
    return {}


def _align_equity_returns(
    dates_a: list[str],
    eq_a: list[float],
    dates_b: list[str],
    eq_b: list[float],
) -> tuple[np.ndarray, np.ndarray]:
    if not dates_a or not dates_b or len(dates_a) != len(eq_a) or len(dates_b) != len(eq_b):
        return np.array([], dtype=float), np.array([], dtype=float)
    map_a = {d: float(v) for d, v in zip(dates_a, eq_a) if v is not None and float(v) > 0.0}
    map_b = {d: float(v) for d, v in zip(dates_b, eq_b) if v is not None and float(v) > 0.0}
    common = sorted(set(map_a.keys()) & set(map_b.keys()))
    if len(common) < 20:
        return np.array([], dtype=float), np.array([], dtype=float)
    arr_a = np.array([map_a[d] for d in common], dtype=np.float64)
    arr_b = np.array([map_b[d] for d in common], dtype=np.float64)
    ra = arr_a[1:] / arr_a[:-1] - 1.0
    rb = arr_b[1:] / arr_b[:-1] - 1.0
    mask = np.isfinite(ra) & np.isfinite(rb)
    return ra[mask], rb[mask]


def _pairwise_corr_from_bt(bt_a: dict[str, Any], bt_b: dict[str, Any]) -> float:
    eq_a = bt_a.get("equity") or {}
    eq_b = bt_b.get("equity") or {}
    ra, rb = _align_equity_returns(
        eq_a.get("dates") or [],
        eq_a.get("strategy_equity") or [],
        eq_b.get("dates") or [],
        eq_b.get("strategy_equity") or [],
    )
    if len(ra) < 20 or np.std(ra) < 1e-10 or np.std(rb) < 1e-10:
        return 0.0
    c = float(np.corrcoef(ra, rb)[0, 1])
    return round(c, 3) if math.isfinite(c) else 0.0


def _downsample_pair(
    index: pd.Index,
    eq_a: pd.Series,
    eq_b: pd.Series,
    max_points: int = 120,
) -> dict[str, list[Any]]:
    n = len(index)
    if n == 0:
        return {"dates": [], "before_eq": [], "after_eq": []}
    if n > max_points:
        step = max(1, n // max_points)
        idx = list(range(0, n, step))
        if idx[-1] != n - 1:
            idx.append(n - 1)
    else:
        idx = list(range(n))
    return {
        "dates": [index[i].strftime("%Y-%m-%d") for i in idx],
        "before_eq": [round(float(eq_a.iloc[i]), 2) for i in idx],
        "after_eq": [round(float(eq_b.iloc[i]), 2) for i in idx],
    }


def _generate_regen_candidates(
    base_params: dict[str, Any],
    param_schema: list[dict[str, Any]],
    max_candidates: int = 12,
    seed: int = 2026,
) -> list[dict[str, Any]]:
    num_specs = [
        s
        for s in (param_schema or [])
        if s.get("type") in ("int", "float")
        and s.get("key") in base_params
        and s.get("min") is not None
        and s.get("max") is not None
    ]
    if not num_specs:
        return []

    seen: set[tuple[tuple[str, Any], ...]] = {tuple(sorted((str(k), v) for k, v in base_params.items()))}
    out: list[dict[str, Any]] = []

    def _try(cfg: dict[str, Any]) -> bool:
        if not robustness_lab._is_valid_param_combo(cfg):
            return False
        if "fast_days" in cfg and "slow_days" in cfg and float(cfg["fast_days"]) >= float(cfg["slow_days"]):
            return False
        sig = tuple(sorted((str(k), v) for k, v in cfg.items()))
        if sig in seen:
            return False
        seen.add(sig)
        out.append(cfg)
        return True

    # Systematic axial shifts covering full parameter range
    for s in num_specs:
        k = s["key"]
        p_type = str(s.get("type", "float"))
        p_min, p_max = float(s["min"]), float(s["max"])
        p_step = float(s.get("step", 1 if p_type == "int" else 0.01))
        d_val = float(base_params[k])
        for target_v in (p_min, p_max, d_val - 0.35 * (p_max - p_min), d_val + 0.35 * (p_max - p_min)):
            cfg = dict(base_params)
            cfg[k] = _snap_param(target_v, p_min, p_max, p_step, p_type)
            _try(cfg)
            if len(out) >= max_candidates:
                return out[:max_candidates]

    # Joint random sampling across entire schema space (deterministic seed)
    rng = np.random.default_rng(seed)
    attempts = 0
    while len(out) < max_candidates and attempts < max_candidates * 10:
        attempts += 1
        cfg = dict(base_params)
        for s in num_specs:
            k = s["key"]
            p_type = str(s.get("type", "float"))
            p_min, p_max = float(s["min"]), float(s["max"])
            p_step = float(s.get("step", 1 if p_type == "int" else 0.01))
            cfg[k] = _snap_param(float(rng.uniform(p_min, p_max)), p_min, p_max, p_step, p_type)
        _try(cfg)

    return out[:max_candidates]


def _eval_candidate_series(
    strategy_id: str,
    meta: dict[str, Any],
    prices: pd.DataFrame,
    params: dict[str, Any],
    cost_bps: float,
    eval_ts: pd.Timestamp,
    oos_ts: pd.Timestamp,
) -> Optional[dict[str, Any]]:
    try:
        if strategy_id in STRATEGIES:
            target_w = STRATEGIES[strategy_id]["fn"](prices, params)
        else:
            c_spec = db.get_custom_strategy(strategy_id)
            if not c_spec:
                return None
            target_w = run_custom_template(c_spec["template_id"], prices, c_spec["tickers"], params)
        net_ret, traded = robustness_lab._causal_net_returns(target_w, prices, cost_bps=cost_bps, eval_ts=eval_ts, lag=1)
        if len(net_ret) < 60:
            return None
        gross_ret = net_ret + traded * (float(cost_bps) / 10000.0)
        bench_ret = prices[BENCHMARK_TICKER].pct_change(fill_method=None).reindex(net_ret.index).fillna(0.0)
        rf_ret = prices[RISK_FREE_TICKER].pct_change(fill_method=None).reindex(net_ret.index).fillna(0.0)

        is_ret = net_ret.loc[net_ret.index < oos_ts]
        oos_ret = net_ret.loc[net_ret.index >= oos_ts]
        rec_ret = net_ret.iloc[-min(504, len(net_ret)) :]

        m_full = compute_period_metrics(net_ret, bench_ret, rf_ret=rf_ret, turnover=traded)
        m_is = compute_period_metrics(is_ret, bench_ret.loc[is_ret.index], rf_ret=rf_ret.loc[is_ret.index])
        m_oos = compute_period_metrics(oos_ret, bench_ret.loc[oos_ret.index], rf_ret=rf_ret.loc[oos_ret.index])
        m_rec = compute_period_metrics(rec_ret, bench_ret.loc[rec_ret.index], rf_ret=rf_ret.loc[rec_ret.index])

        cusum_info = alpha_decay.compute_page_cusum(net_ret, rf_ret=rf_ret)
        cur_cusum = float(cusum_info.get("current_cusum", 0.0) or 0.0)
        is_sr = float(m_is.get("sharpe") or 0.0)
        oos_sr = float(m_oos.get("sharpe") or 0.0)
        rec_sr = float(m_rec.get("sharpe") or 0.0)
        wfer = oos_sr / max(is_sr, 0.10) if is_sr > 0.0 else (1.0 if oos_sr > 0.0 else 0.0)
        wfer = float(np.clip(wfer, -2.0, 3.0))
        mdd_abs = abs(float(m_full.get("max_drawdown_pct") or 0.0))

        # Anti-Overfitting Regeneration Objective (prioritize OOS, Recent 2Y, WFER, low CUSUM)
        obj = (
            45.0 * oos_sr
            + 20.0 * rec_sr
            + 12.0 * min(wfer, 1.5)
            - 2.2 * cur_cusum
            - 0.35 * max(0.0, mdd_abs - 25.0)
        )
        return {
            "params": params,
            "net_ret": net_ret,
            "gross_ret": gross_ret,
            "traded": traded,
            "rf_ret": rf_ret,
            "full": m_full,
            "is": m_is,
            "oos": m_oos,
            "recent_2y_sharpe": round(rec_sr, 3),
            "wfer": round(wfer, 3),
            "current_cusum": round(cur_cusum, 3),
            "regen_score": round(obj, 2),
        }
    except Exception:
        return None


# ==============================================================================
# Stage 1: Walk-Forward Parameter Re-Calibration
# ==============================================================================
def run_walk_forward_recalibration(
    strategy_id: str,
    prices: pd.DataFrame,
    saved_bt: dict[str, Any],
    cost_bps: float = DEFAULT_COST_BPS,
    eval_start: str = DEFAULT_EVAL_START,
    oos_start: str = DEFAULT_OOS_START,
    max_candidates: int = 12,
    record_trials: bool = True,
) -> dict[str, Any]:
    """Search parameter neighborhood strictly scored on OOS, Recent 2Y, WFER & CUSUM."""
    meta = backtester.get_strategy_metadata(strategy_id)
    if not meta:
        return sanitize_json({"status": "PARAM_EXHAUSTED", "candidates_tested": 0, "verdict_th": "ไม่พบกลยุทธ์ในระบบ"})

    base_params = dict(saved_bt.get("params") or meta.get("default_params") or {})
    schema = meta.get("param_schema") or []
    eval_ts = pd.Timestamp(eval_start)
    oos_ts = pd.Timestamp(oos_start)

    base_eval = _eval_candidate_series(strategy_id, meta, prices, base_params, cost_bps, eval_ts, oos_ts)
    if base_eval is None:
        return sanitize_json({"status": "PARAM_EXHAUSTED", "candidates_tested": 0, "verdict_th": "ไม่สามารถรันข้อมูลอ้างอิงเพื่อจูนพารามิเตอร์ได้"})

    base_dec = (saved_bt.get("metrics") or {}).get("alpha_decay") or alpha_decay.evaluate_alpha_decay(
        base_eval["net_ret"],
        rf_ret=base_eval["rf_ret"],
        gross_ret=base_eval["gross_ret"],
        traded_notional=base_eval["traded"],
        is_mdd_pct=float(base_eval["is"].get("max_drawdown_pct") or -15.0),
        oos_start=oos_start,
    )
    base_tier = str(base_dec.get("tier") or "YELLOW").upper()

    candidates_cfg = _generate_regen_candidates(base_params, schema, max_candidates=max_candidates)
    if not candidates_cfg:
        return sanitize_json(
            {
                "status": "PARAM_EXHAUSTED",
                "candidates_tested": 0,
                "best_params": base_params,
                "verdict_th": "กลยุทธ์นี้ไม่มีพารามิเตอร์เชิงตัวเลขให้จูนต่อ แนะนำเปลี่ยนระบบทดแทน (Stage 2 หรือ 3)",
            }
        )

    evaluated: list[dict[str, Any]] = []
    for cfg in candidates_cfg:
        ev = _eval_candidate_series(strategy_id, meta, prices, cfg, cost_bps, eval_ts, oos_ts)
        if ev is None:
            continue
        if record_trials:
            try:
                db.record_trial(
                    strategy_id=strategy_id,
                    params=cfg,
                    sharpe=ev["full"]["sharpe"],
                    oos_sharpe=ev["oos"]["sharpe"],
                    cagr_pct=ev["full"]["cagr_pct"],
                    max_drawdown_pct=ev["full"]["max_drawdown_pct"],
                    source="alpha_regen",
                )
            except Exception:
                pass
        evaluated.append(ev)

    if not evaluated:
        return sanitize_json(
            {
                "status": "PARAM_EXHAUSTED",
                "candidates_tested": 0,
                "verdict_th": "ไม่พบชุดพารามิเตอร์ใหม่ที่ให้ผลลัพธ์สมบูรณ์ แนะนำเปลี่ยนระบบทดแทน",
            }
        )

    evaluated.sort(key=lambda x: x["regen_score"], reverse=True)
    best = evaluated[0]

    best_dec = alpha_decay.evaluate_alpha_decay(
        best["net_ret"],
        rf_ret=best["rf_ret"],
        gross_ret=best["gross_ret"],
        traded_notional=best["traded"],
        is_mdd_pct=float(best["is"].get("max_drawdown_pct") or -15.0),
        oos_start=oos_start,
    )
    after_tier = str(best_dec.get("tier") or "YELLOW").upper()

    base_oos_sr = float(base_eval["oos"].get("sharpe") or 0.0)
    best_oos_sr = float(best["oos"].get("sharpe") or 0.0)
    delta_oos = best_oos_sr - base_oos_sr
    delta_full_sr = float(best["full"].get("sharpe") or 0.0) - float(base_eval["full"].get("sharpe") or 0.0)
    delta_cagr = float(best["full"].get("cagr_pct") or 0.0) - float(base_eval["full"].get("cagr_pct") or 0.0)
    delta_cusum = float(best_dec.get("cusum", {}).get("current_cusum") or 0.0) - float(
        base_dec.get("cusum", {}).get("current_cusum") or 0.0
    )
    median_cand_oos = float(np.median([float(x["oos"].get("sharpe") or 0.0) for x in evaluated]))

    tier_upgraded = _TIER_RANK.get(after_tier, 1) > _TIER_RANK.get(base_tier, 1)
    recalibrate_ok = bool(
        best_oos_sr >= 0.35
        and best["wfer"] >= 0.40
        and (delta_oos >= 0.05 or (tier_upgraded and delta_oos >= -0.05))
    )
    status = "RECALIBRATE_OK" if recalibrate_ok else "PARAM_EXHAUSTED"

    if recalibrate_ok:
        verdict_th = (
            f"พบชุดพารามิเตอร์ใหม่ที่ฟื้นฟู Alpha ได้: OOS Sharpe {base_oos_sr:.2f} → {best_oos_sr:.2f} "
            f"({delta_oos:+.2f}), Tier {base_tier} → {after_tier}, WFER {best['wfer']:.2f} "
            f"(Median ผู้ท้าชิง {median_cand_oos:.2f} ช่วยกัน Overfit)"
        )
    else:
        verdict_th = (
            f"การจูนพารามิเตอร์ ({len(evaluated)} ชุด) ไม่สามารถฟื้นฟู Edge ให้แข็งแกร่งพอ "
            f"(ดีสุด OOS SR {best_oos_sr:.2f}, Tier {after_tier}, ΔOOS {delta_oos:+.2f}) — "
            "แนะนำเปลี่ยนโครงสร้างกลยุทธ์ใน Stage 2 หรือ Stage 3 แทน"
        )

    base_eq, _ = compute_equity_and_drawdown(base_eval["net_ret"])
    after_eq, _ = compute_equity_and_drawdown(best["net_ret"])
    eq_cmp = _downsample_pair(base_eq.index, base_eq, after_eq, max_points=110)

    top_cands = [
        {
            "params": c["params"],
            "sharpe": c["full"].get("sharpe"),
            "oos_sharpe": c["oos"].get("sharpe"),
            "recent_2y_sharpe": c["recent_2y_sharpe"],
            "cagr_pct": c["full"].get("cagr_pct"),
            "max_dd_pct": c["full"].get("max_drawdown_pct"),
            "wfer": c["wfer"],
            "cusum": c["current_cusum"],
            "regen_score": c["regen_score"],
        }
        for c in evaluated[:5]
    ]

    return sanitize_json(
        {
            "status": status,
            "candidates_tested": len(evaluated),
            "median_candidate_oos_sharpe": round(median_cand_oos, 3),
            "before_params": base_params,
            "best_params": best["params"],
            "before_metrics": {
                "sharpe": base_eval["full"].get("sharpe"),
                "oos_sharpe": base_eval["oos"].get("sharpe"),
                "recent_2y_sharpe": base_eval["recent_2y_sharpe"],
                "cagr_pct": base_eval["full"].get("cagr_pct"),
                "max_dd_pct": base_eval["full"].get("max_drawdown_pct"),
                "wfer": base_eval["wfer"],
                "cusum": (base_dec.get("cusum") or {}).get("current_cusum"),
                "tier": base_tier,
            },
            "after_metrics": {
                "sharpe": best["full"].get("sharpe"),
                "oos_sharpe": best["oos"].get("sharpe"),
                "recent_2y_sharpe": best["recent_2y_sharpe"],
                "cagr_pct": best["full"].get("cagr_pct"),
                "max_dd_pct": best["full"].get("max_drawdown_pct"),
                "wfer": best["wfer"],
                "cusum": (best_dec.get("cusum") or {}).get("current_cusum"),
                "tier": after_tier,
            },
            "deltas": {
                "sharpe": round(delta_full_sr, 3),
                "oos_sharpe": round(delta_oos, 3),
                "cagr_pct": round(delta_cagr, 2),
                "cusum": round(delta_cusum, 3),
                "tier_upgraded": tier_upgraded,
            },
            "top_candidates": top_cands,
            "equity_comparison": eq_cmp,
            "verdict_th": verdict_th,
        }
    )


# ==============================================================================
# Stage 2: Drop-In Healthy Replacement Matcher
# ==============================================================================
def find_dropin_replacements(
    strategy_id: str,
    saved_backtests: dict[str, dict[str, Any]],
    rob_map: Optional[dict[str, dict[str, Any]]] = None,
    top_n: int = 4,
) -> list[dict[str, Any]]:
    """Rank healthy replacement strategies balancing OOS alpha, Robustness, Branch fit & low Correlation."""
    base_bt = saved_backtests.get(strategy_id)
    base_meta = backtester.get_strategy_metadata(strategy_id)
    if not base_bt or not base_meta:
        return []

    base_metrics = base_bt.get("metrics") or {}
    base_full = base_metrics.get("full") or {}
    base_oos = base_metrics.get("out_of_sample") or {}
    base_branch = str(base_meta.get("branch_id") or "")
    base_oos_sr = float(base_oos.get("sharpe") or 0.0)
    base_cagr = float(base_full.get("cagr_pct") or 0.0)
    base_mdd = float(base_full.get("max_drawdown_pct") or 0.0)

    candidates: list[dict[str, Any]] = []
    for cand_id, cand_bt in saved_backtests.items():
        if cand_id == strategy_id:
            continue
        cand_meta = backtester.get_strategy_metadata(cand_id)
        if not cand_meta:
            continue
        cm = cand_bt.get("metrics") or {}
        c_dec = cm.get("alpha_decay") or {}
        c_tier = str(c_dec.get("tier") or "GREEN").upper()
        if c_tier == "RED":
            continue
        c_full = cm.get("full") or {}
        c_oos = cm.get("out_of_sample") or {}
        c_oos_sr = float(c_oos.get("sharpe") or 0.0)
        c_cusum = float((c_dec.get("cusum") or {}).get("current_cusum") or 0.0)
        if c_oos_sr < 0.35:
            continue

        rob = _unwrap_rob(rob_map, cand_id, cand_bt)
        rob_sm = rob.get("summary") or {}
        rob_score = float(rob_sm.get("score") or 50.0)
        rob_grade = str(rob_sm.get("grade") or "-")

        corr = _pairwise_corr_from_bt(base_bt, cand_bt)
        same_branch = str(cand_meta.get("branch_id") or "") == base_branch

        rank_score = (
            0.35 * rob_score
            + 22.0 * max(c_oos_sr, 0.0)
            + 12.0 * (1.0 - abs(corr))
            + (10.0 if same_branch else 0.0)
            + (8.0 if c_tier == "GREEN" else 0.0)
            - 1.5 * min(c_cusum, 10.0)
        )

        match_type = "SAME_BRANCH_UPGRADE" if same_branch else "UNCORRELATED_SHIELD"
        c_cagr = float(c_full.get("cagr_pct") or 0.0)
        c_mdd = float(c_full.get("max_drawdown_pct") or 0.0)
        delta_oos = c_oos_sr - base_oos_sr
        reason_th = (
            f"{'อัปเกรดแขนงเดียวกัน' if same_branch else 'กระจายความเสี่ยงข้ามแขนง'} • "
            f"OOS SR {delta_oos:+.2f} • Corr {corr:+.2f} • Rob {rob_grade} ({rob_score:.0f}/100)"
        )

        candidates.append(
            {
                "id": cand_id,
                "name_en": cand_meta["name_en"],
                "name_th": cand_meta["name_th"],
                "branch_id": cand_meta["branch_id"],
                "branch_name_th": BRANCH_MAP.get(cand_meta["branch_id"], {}).get("name_th", ""),
                "passed": bool(cand_bt.get("passed")),
                "tier": c_tier,
                "rob_grade": rob_grade,
                "rob_score": round(rob_score, 1),
                "sharpe": c_full.get("sharpe"),
                "oos_sharpe": c_oos.get("sharpe"),
                "cagr_pct": c_full.get("cagr_pct"),
                "max_dd_pct": c_full.get("max_drawdown_pct"),
                "current_cusum": round(c_cusum, 2),
                "corr_with_old": corr,
                "delta_oos_sharpe": round(delta_oos, 2),
                "delta_cagr_pct": round(c_cagr - base_cagr, 2),
                "delta_dd_pct": round(c_mdd - base_mdd, 2),
                "match_type": match_type,
                "reason_th": reason_th,
                "_rank_score": rank_score,
            }
        )

    candidates.sort(key=lambda x: x["_rank_score"], reverse=True)
    out = candidates[:top_n]
    for r in out:
        r.pop("_rank_score", None)
    return sanitize_json(out)


# ==============================================================================
# Stage 3: Next-Gen Architecture Challenger Synthesis
# ==============================================================================
def synthesize_nextgen_challengers(
    strategy_id: str,
    prices: pd.DataFrame,
    saved_bt: dict[str, Any],
    cost_bps: float = DEFAULT_COST_BPS,
    eval_start: str = DEFAULT_EVAL_START,
    oos_start: str = DEFAULT_OOS_START,
    record_trials: bool = True,
) -> list[dict[str, Any]]:
    """Generate and backtest Next-Gen strategy architectures on the decaying strategy's exact universe."""
    meta = backtester.get_strategy_metadata(strategy_id)
    if not meta:
        return []

    raw_univ = [str(t).strip().upper() for t in (meta.get("universe") or [])]
    risky_tickers = [t for t in raw_univ if t != RISK_FREE_TICKER and t in prices.columns]
    if not risky_tickers:
        risky_tickers = ["SPY", "QQQ", "EFA", "TLT", "GLD"]
    if len(risky_tickers) > 12:
        risky_tickers = risky_tickers[:12]

    is_exness = any(t in _EXNESS_SET for t in risky_tickers) and len(risky_tickers) >= 2
    tpl_map = {t["id"]: t for t in CUSTOM_TEMPLATES}
    blueprint_ids = ["adaptive_regen_shield", "tsmom_template", "dual_mom_template", "risk_parity_template"]
    if is_exness:
        blueprint_ids = ["tsmom_ls_template", "adaptive_regen_shield", "tsmom_template", "risk_parity_template"]

    base_metrics = saved_bt.get("metrics") or {}
    base_oos_sr = float((base_metrics.get("out_of_sample") or {}).get("sharpe") or 0.0)
    base_cusum = float(((base_metrics.get("alpha_decay") or {}).get("cusum") or {}).get("current_cusum") or 0.0)
    base_short = meta["name_en"].split("(")[0].strip()[:24]

    challengers: list[dict[str, Any]] = []
    for tid in blueprint_ids:
        tpl = tpl_map.get(tid)
        if not tpl:
            continue
        params = dict(tpl["default_params"])
        # Clamp top_k safely inside universe length
        if "top_k" in params:
            params["top_k"] = max(1, min(int(params["top_k"]), len(risky_tickers)))
        cid = f"regen_{strategy_id}_{tid.replace('_template', '')}"[:52]
        label_en = f"{base_short} — Regen {tid.replace('_template', '').replace('_', ' ').title()}"
        spec = {
            "strategy_id": cid,
            "name_en": label_en,
            "name_th": f"ผู้ท้าชิงรุ่นใหม่แทน {meta['name_th']} ({tpl['name_th']})",
            "branch_id": tpl["branch_id"],
            "template_id": tid,
            "tickers": risky_tickers,
            "params": params,
            "paper_title": f"AlphaVault Auto-Synthesized Challenger ({tid})",
            "paper_authors": "AlphaVault Regeneration Engine",
            "paper_year": datetime.now(timezone.utc).year,
            "paper_url": "",
            "summary_th": f"สถาปัตยกรรมใหม่ ({tpl['name_th']}) ที่สร้างขึ้นอัตโนมัติบนสินทรัพย์ชุดเดียวกับ {meta['name_en']}",
        }
        try:
            target_w = run_custom_template(tid, prices, risky_tickers, params)
            eval_ts = pd.Timestamp(eval_start)
            oos_ts = pd.Timestamp(oos_start)
            net_ret, traded = robustness_lab._causal_net_returns(
                target_w, prices, cost_bps=cost_bps, eval_ts=eval_ts, lag=1
            )
            if len(net_ret) < 60:
                continue
            bench_ret = prices[BENCHMARK_TICKER].pct_change(fill_method=None).reindex(net_ret.index).fillna(0.0)
            rf_ret = prices[RISK_FREE_TICKER].pct_change(fill_method=None).reindex(net_ret.index).fillna(0.0)
            oos_ret = net_ret.loc[net_ret.index >= oos_ts]
            r_full = compute_period_metrics(net_ret, bench_ret, rf_ret=rf_ret, turnover=traded)
            r_oos = compute_period_metrics(oos_ret, bench_ret.loc[oos_ret.index], rf_ret=rf_ret.loc[oos_ret.index])
            r_ev = backtester.evaluate_criteria(r_full, r_oos, db.get_criteria())
            cusum_obj = alpha_decay.compute_page_cusum(net_ret, rf_ret=rf_ret)
            sprt_obj = alpha_decay.compute_wald_sprt(net_ret, rf_ret=rf_ret, oos_start=oos_start)
            r_cusum = float(cusum_obj.get("current_cusum", 0.0) or 0.0)
            sprt_st = str(sprt_obj.get("status", "MONITORING"))
            if sprt_st == "DECAY_CONFIRMED" or bool(cusum_obj.get("breach_kill")):
                r_tier = "RED"
            elif bool(cusum_obj.get("breach_warn")) or float(sprt_obj.get("current_llr") or 0.0) > 0.65 * float(sprt_obj.get("upper_bound_B") or 3.0):
                r_tier = "YELLOW"
            else:
                r_tier = "GREEN"
            if record_trials:
                try:
                    db.record_trial(
                        strategy_id=cid,
                        params=params,
                        sharpe=r_full.get("sharpe"),
                        oos_sharpe=r_oos.get("sharpe"),
                        cagr_pct=r_full.get("cagr_pct"),
                        max_drawdown_pct=r_full.get("max_drawdown_pct"),
                        source="alpha_regen_synth",
                    )
                except Exception:
                    pass
        except Exception:
            continue

        r_oos_sr = float(r_oos.get("sharpe") or 0.0)
        delta_oos = r_oos_sr - base_oos_sr
        beats = bool(r_oos_sr > base_oos_sr + 0.05 and (r_tier != "RED" or r_cusum < base_cusum))

        challengers.append(
            {
                "challenger_id": cid,
                "template_id": tid,
                "name_en": label_en,
                "name_th": spec["name_th"],
                "branch_id": tpl["branch_id"],
                "tickers": risky_tickers,
                "params": params,
                "passed": bool(r_ev.get("passed")),
                "grade": r_ev.get("grade"),
                "sharpe": r_full.get("sharpe"),
                "oos_sharpe": r_oos.get("sharpe"),
                "cagr_pct": r_full.get("cagr_pct"),
                "max_dd_pct": r_full.get("max_drawdown_pct"),
                "tier": r_tier,
                "current_cusum": round(r_cusum, 2),
                "sprt_status": sprt_st,
                "beats_baseline": beats,
                "delta_oos_sharpe": round(delta_oos, 2),
                "summary_th": (
                    f"{'ชนะตัวเดิมชัดเจน' if beats else 'ผลยังไม่ทิ้งห่าง'} • "
                    f"OOS SR {r_oos_sr:.2f} ({delta_oos:+.2f}) • Tier {r_tier} • DD {float(r_full.get('max_drawdown_pct') or 0):.1f}%"
                ),
            }
        )

    challengers.sort(key=lambda x: (x["beats_baseline"], _TIER_RANK.get(x["tier"], 1), float(x["oos_sharpe"] or 0.0)), reverse=True)
    return sanitize_json(challengers)


# ==============================================================================
# Stage 4: Strictly Causal Self-Healing Auto-Replace Portfolio Simulation
# ==============================================================================
def simulate_self_healing_portfolio(
    saved_backtests: dict[str, dict[str, Any]],
    rob_map: Optional[dict[str, dict[str, Any]]] = None,
    cost_bps: float = DEFAULT_COST_BPS,
) -> dict[str, Any]:
    """Backtest static decaying RED basket vs strictly causal Self-Healing Auto-Replace rotation."""
    red_ids = [
        sid
        for sid, bt in saved_backtests.items()
        if str(((bt.get("metrics") or {}).get("alpha_decay") or {}).get("tier", "GREEN")).upper() == "RED"
    ]
    if not red_ids:
        # Fallback to bottom 6 by OOS Sharpe if zero RED strategies exist
        ordered = sorted(
            saved_backtests.keys(),
            key=lambda s: float(((saved_backtests[s].get("metrics") or {}).get("out_of_sample") or {}).get("sharpe") or 0.0),
        )
        red_ids = ordered[:6]

    pool_ids = list(saved_backtests.keys())
    if not red_ids or len(pool_ids) < 3:
        return sanitize_json({"computed": False, "n_slots": 0})

    # Build aligned common date grid from longest equity curve (approx bi-weekly / 10 trading-day bars)
    ref_dates: list[str] = []
    spy_map: dict[str, float] = {}
    for sid in pool_ids:
        eq = saved_backtests[sid].get("equity") or {}
        ds = eq.get("dates") or []
        bs = eq.get("benchmark_equity") or []
        if len(ds) > len(ref_dates):
            ref_dates = list(ds)
        if len(ds) == len(bs) and len(ds) >= len(spy_map):
            spy_map = {d: float(v) for d, v in zip(ds, bs) if v is not None and float(v) > 0.0}

    if len(ref_dates) < 40:
        return sanitize_json({"computed": False, "n_slots": 0})

    # Period-by-period forward-filled equity matrix (dates x strategies)
    eq_dict: dict[str, list[float]] = {}
    for sid in pool_ids:
        eq = saved_backtests[sid].get("equity") or {}
        ds = eq.get("dates") or []
        vs = eq.get("strategy_equity") or []
        if not ds or len(ds) != len(vs):
            continue
        series_vals: list[float] = []
        j = 0
        m = len(ds)
        last_v = float(vs[0]) if vs[0] else 100.0
        for gd in ref_dates:
            if gd < ds[0]:
                series_vals.append(np.nan)
                continue
            while j + 1 < m and ds[j + 1] <= gd:
                j += 1
            last_v = float(vs[j])
            series_vals.append(last_v)
        eq_dict[sid] = series_vals

    eq_df = pd.DataFrame(eq_dict, index=pd.to_datetime(ref_dates))
    rets_df = eq_df.pct_change(fill_method=None)
    red_slots = [sid for sid in red_ids if sid in eq_df.columns]
    if not red_slots:
        return sanitize_json({"computed": False, "n_slots": 0})

    spy_series = pd.Series([spy_map.get(d, np.nan) for d in ref_dates], index=eq_df.index).ffill().bfill()
    spy_rets = spy_series.pct_change(fill_method=None).fillna(0.0)

    n_bars = len(eq_df)
    years_span = max((eq_df.index[-1] - eq_df.index[0]).days / 365.25, 1.0)
    bars_per_year = max(12.0, float(n_bars) / years_span)
    lookback_1y = max(10, int(round(bars_per_year)))
    cooldown_bars = max(4, int(round(bars_per_year * 0.50)))
    switch_cost = float(cost_bps) / 10000.0

    # Strictly causal rolling 1Y Sharpe & rolling peak DD per strategy (evaluated ONLY on data <= t)
    roll_mean = rets_df.rolling(lookback_1y, min_periods=max(6, lookback_1y // 2)).mean()
    roll_std = rets_df.rolling(lookback_1y, min_periods=max(6, lookback_1y // 2)).std(ddof=1)
    roll_sr = (roll_mean / roll_std.replace(0.0, np.nan)) * math.sqrt(bars_per_year)
    run_peak = eq_df.cummax()
    dd_df = (eq_df / run_peak - 1.0) * 100.0

    n_slots = len(red_slots)
    active = list(red_slots)
    last_switch = [-cooldown_bars] * n_slots
    static_rets = np.zeros(n_bars, dtype=np.float64)
    heal_rets = np.zeros(n_bars, dtype=np.float64)
    switch_events: list[dict[str, Any]] = []

    for t in range(1, n_bars):
        # Period return t uses holdings decided at t-1 (strictly causal T+1)
        st_row = [float(rets_df[sid].iloc[t]) if pd.notna(rets_df[sid].iloc[t]) else 0.0 for sid in red_slots]
        hl_row = [float(rets_df[sid].iloc[t]) if pd.notna(rets_df[sid].iloc[t]) else 0.0 for sid in active]
        static_rets[t] = float(np.mean(st_row))
        step_cost = 0.0

        # Check causal decay trigger at close of bar t for next bar's holding
        if t >= lookback_1y:
            sr_t = roll_sr.iloc[t]
            dd_t = dd_df.iloc[t]
            for s_idx in range(n_slots):
                if t - last_switch[s_idx] < cooldown_bars:
                    continue
                cur_sid = active[s_idx]
                c_sr = float(sr_t.get(cur_sid, np.nan))
                c_dd = float(dd_t.get(cur_sid, 0.0))
                if np.isfinite(c_sr) and c_sr < 0.0 and c_dd <= -12.0:
                    # Pick healthiest replacement strictly from data <= t (not currently breaching decay)
                    held_set = set(active)
                    cands: list[tuple[float, str]] = []
                    for cand_sid in eq_df.columns:
                        if cand_sid in held_set or cand_sid == cur_sid:
                            continue
                        csr = float(sr_t.get(cand_sid, np.nan))
                        cdd = float(dd_t.get(cand_sid, -99.0))
                        if np.isfinite(csr) and csr >= 0.45 and cdd > -12.0:
                            cands.append((csr, cand_sid))
                    if cands:
                        cands.sort(key=lambda x: x[0], reverse=True)
                        new_sr, new_sid = cands[0]
                        old_meta = backtester.get_strategy_metadata(cur_sid) or {"name_en": cur_sid}
                        new_meta = backtester.get_strategy_metadata(new_sid) or {"name_en": new_sid}
                        active[s_idx] = new_sid
                        last_switch[s_idx] = t
                        step_cost += switch_cost / n_slots
                        switch_events.append(
                            {
                                "date": ref_dates[t],
                                "slot": s_idx + 1,
                                "old_id": cur_sid,
                                "old_name": old_meta["name_en"],
                                "new_id": new_sid,
                                "new_name": new_meta["name_en"],
                                "old_1y_sharpe": round(c_sr, 2),
                                "old_dd_pct": round(c_dd, 1),
                                "new_1y_sharpe": round(new_sr, 2),
                            }
                        )

        heal_rets[t] = float(np.mean(hl_row)) - step_cost

    def _stats_from_period(arr: np.ndarray) -> dict[str, float]:
        eq = np.cumprod(np.maximum(1.0 + arr, 1e-6))
        yrs = max(len(arr) / bars_per_year, 1e-6)
        cagr = (float(eq[-1]) ** (1.0 / yrs) - 1.0) * 100.0 if eq[-1] > 0 else -100.0
        sd = float(np.std(arr, ddof=1))
        sr = (float(np.mean(arr)) / sd * math.sqrt(bars_per_year)) if sd > 1e-10 else 0.0
        pk = np.maximum.accumulate(eq)
        mdd = float(np.min(eq / pk - 1.0) * 100.0)
        cal = cagr / abs(mdd) if abs(mdd) > 0.1 else 0.0
        return {
            "cagr_pct": round(cagr, 2),
            "sharpe": round(sr, 2),
            "max_dd_pct": round(mdd, 2),
            "calmar": round(cal, 2),
        }

    oos_mask = eq_df.index >= pd.Timestamp(DEFAULT_OOS_START)
    st_full = _stats_from_period(static_rets)
    hl_full = _stats_from_period(heal_rets)
    spy_full = _stats_from_period(spy_rets.to_numpy(dtype=np.float64))
    st_oos = _stats_from_period(static_rets[oos_mask]) if int(oos_mask.sum()) >= 12 else st_full
    hl_oos = _stats_from_period(heal_rets[oos_mask]) if int(oos_mask.sum()) >= 12 else hl_full

    st_eq = np.cumprod(np.maximum(1.0 + static_rets, 1e-6)) * 100.0
    hl_eq = np.cumprod(np.maximum(1.0 + heal_rets, 1e-6)) * 100.0
    sp_eq = np.cumprod(np.maximum(1.0 + spy_rets.to_numpy(dtype=np.float64), 1e-6)) * 100.0
    st_dd = (st_eq / np.maximum.accumulate(st_eq) - 1.0) * 100.0
    hl_dd = (hl_eq / np.maximum.accumulate(hl_eq) - 1.0) * 100.0

    # Downsample curves to ~140 points for compact snapshot size
    if n_bars > 140:
        step = max(1, n_bars // 140)
        idxs = list(range(0, n_bars, step))
        if idxs[-1] != n_bars - 1:
            idxs.append(n_bars - 1)
    else:
        idxs = list(range(n_bars))

    return sanitize_json(
        {
            "computed": True,
            "n_slots": n_slots,
            "initial_red_ids": red_slots,
            "current_active_ids": active,
            "static_basket": {"full": st_full, "oos": st_oos},
            "self_healing": {"full": hl_full, "oos": hl_oos},
            "spy_benchmark": {"full": spy_full},
            "alpha_preserved": {
                "cagr_gain_pct": round(hl_full["cagr_pct"] - st_full["cagr_pct"], 2),
                "oos_cagr_gain_pct": round(hl_oos["cagr_pct"] - st_oos["cagr_pct"], 2),
                "sharpe_gain": round(hl_full["sharpe"] - st_full["sharpe"], 2),
                "oos_sharpe_gain": round(hl_oos["sharpe"] - st_oos["sharpe"], 2),
                "dd_saved_pct": round(hl_full["max_dd_pct"] - st_full["max_dd_pct"], 2),
                "n_switches": len(switch_events),
            },
            "switch_events": list(reversed(switch_events[-25:])),
            "curves": {
                "dates": [ref_dates[i] for i in idxs],
                "static_eq": [round(float(st_eq[i]), 2) for i in idxs],
                "healing_eq": [round(float(hl_eq[i]), 2) for i in idxs],
                "spy_eq": [round(float(sp_eq[i]), 2) for i in idxs],
                "static_dd": [round(float(st_dd[i]), 2) for i in idxs],
                "healing_dd": [round(float(hl_dd[i]), 2) for i in idxs],
            },
        }
    )


# ==============================================================================
# Master Diagnosis & System Overview Builders
# ==============================================================================
_WORKER_PRICES: Optional[pd.DataFrame] = None
_WORKER_SAVED_BT: Optional[dict[str, dict[str, Any]]] = None
_WORKER_ROB_MAP: Optional[dict[str, dict[str, Any]]] = None


def _init_regen_worker() -> None:
    global _WORKER_PRICES, _WORKER_SAVED_BT, _WORKER_ROB_MAP
    _WORKER_PRICES = get_prices()
    _WORKER_SAVED_BT = db.get_all_backtest_results()
    _WORKER_ROB_MAP = db.get_all_robustness_results()


def _worker_diagnose_red(args: tuple[str, float, str, int]) -> tuple[str, dict[str, Any]]:
    """ProcessPool worker to run deep 3-Stage regeneration scan for one RED strategy."""
    sid, cost_bps, eval_start, max_cands = args
    meta = backtester.get_strategy_metadata(sid)
    if not meta:
        return sid, {}
    saved = _WORKER_SAVED_BT if _WORKER_SAVED_BT is not None else db.get_all_backtest_results()
    robs = _WORKER_ROB_MAP if _WORKER_ROB_MAP is not None else db.get_all_robustness_results()
    req = list(dict.fromkeys(list(meta["universe"]) + [BENCHMARK_TICKER, RISK_FREE_TICKER]))
    if _WORKER_PRICES is not None and all(t in _WORKER_PRICES.columns for t in req):
        px = _WORKER_PRICES[req]
    else:
        px = get_prices(req)
    plan = diagnose_strategy_regen(
        sid,
        prices=px,
        saved_backtests=saved,
        rob_map=robs,
        deep=True,
        cost_bps=cost_bps,
        eval_start=eval_start,
        max_candidates=max_cands,
        record_trials=False,
    )
    return sid, plan


def diagnose_strategy_regen(
    strategy_id: str,
    prices: Optional[pd.DataFrame] = None,
    saved_backtests: Optional[dict[str, dict[str, Any]]] = None,
    rob_map: Optional[dict[str, dict[str, Any]]] = None,
    deep: bool = True,
    cost_bps: float = DEFAULT_COST_BPS,
    eval_start: str = DEFAULT_EVAL_START,
    max_candidates: int = 12,
    record_trials: bool = True,
) -> dict[str, Any]:
    """Run complete 3-Stage Alpha Regeneration diagnosis for a single strategy."""
    saved = saved_backtests if saved_backtests is not None else db.get_all_backtest_results()
    robs = rob_map if rob_map is not None else db.get_all_robustness_results()
    bt = saved.get(strategy_id)
    meta = backtester.get_strategy_metadata(strategy_id)
    if not bt or not meta:
        raise ValueError(f"Strategy '{strategy_id}' not found")

    px = prices
    if deep:
        req = list(dict.fromkeys(list(meta["universe"]) + [BENCHMARK_TICKER, RISK_FREE_TICKER]))
        if px is None:
            px = get_prices(req)
        else:
            avail = [c for c in req if c in px.columns]
            if avail:
                px = px[avail]

    m = bt.get("metrics") or {}
    dec = m.get("alpha_decay") or {}
    tier = str(dec.get("tier") or "GREEN").upper()
    full = m.get("full") or {}
    oos = m.get("out_of_sample") or {}
    override_rec = db.get_strategy_param_override(strategy_id)

    stage2 = find_dropin_replacements(strategy_id, saved, robs, top_n=4)
    if deep and px is not None:
        stage1 = run_walk_forward_recalibration(
            strategy_id,
            px,
            bt,
            cost_bps=cost_bps,
            eval_start=eval_start,
            max_candidates=max_candidates,
            record_trials=record_trials,
        )
        stage3 = synthesize_nextgen_challengers(
            strategy_id,
            px,
            bt,
            cost_bps=cost_bps,
            eval_start=eval_start,
            record_trials=record_trials,
        )
    else:
        stage1 = {
            "status": "PENDING_DEEP_SCAN",
            "candidates_tested": 0,
            "verdict_th": "กดปุ่ม 'สแกน 3 ขั้นตอนสด' เพื่อค้นหาชุดพารามิเตอร์ใหม่และสังเคราะห์ระบบรุ่นใหม่บนข้อมูลจริง",
        }
        stage3 = []

    best_synth = stage3[0] if stage3 else None
    best_rep = stage2[0] if stage2 else None

    if tier == "GREEN" and float(oos.get("sharpe") or 0.0) >= 0.70:
        primary_action = "KEEP"
        headline_th = "กลยุทธ์ยังอยู่ในโซน GREEN — คงพารามิเตอร์เดิมไว้ได้"
    elif stage1.get("status") == "RECALIBRATE_OK":
        primary_action = "RECALIBRATE"
        headline_th = f"แนะนำ Stage 1: ปรับพารามิเตอร์ใหม่ (OOS SR → {stage1['after_metrics']['oos_sharpe']:.2f}, Tier → {stage1['after_metrics']['tier']})"
    elif best_synth and best_synth.get("beats_baseline"):
        primary_action = "SYNTHESIZE"
        headline_th = f"แนะนำ Stage 3: บรรจุระบบรุ่นใหม่ {best_synth['name_en']} แทนตัวเดิม (OOS SR {best_synth['oos_sharpe']:.2f})"
    elif best_rep:
        primary_action = "REPLACE"
        headline_th = f"แนะนำ Stage 2: สลับไปใช้ {best_rep['name_en']} (OOS SR {best_rep['oos_sharpe']:.2f}, Rob {best_rep['rob_grade']})"
    else:
        primary_action = "KEEP"
        headline_th = "ยังไม่พบตัวแทนที่ดีกว่าตัวเดิมอย่างมีนัยสำคัญ — แนะนำติดตามใน Shadow Mode"

    return sanitize_json(
        {
            "strategy_id": strategy_id,
            "name_en": meta["name_en"],
            "name_th": meta["name_th"],
            "branch_id": meta["branch_id"],
            "tier": tier,
            "deep_scanned": bool(deep),
            "current_metrics": {
                "sharpe": full.get("sharpe"),
                "oos_sharpe": oos.get("sharpe"),
                "cagr_pct": full.get("cagr_pct"),
                "max_dd_pct": full.get("max_drawdown_pct"),
                "cusum": (dec.get("cusum") or {}).get("current_cusum"),
                "sprt_status": (dec.get("sprt") or {}).get("status", "MONITORING"),
                "params": bt.get("params") or meta.get("default_params") or {},
            },
            "has_override": bool(override_rec),
            "override": override_rec,
            "primary_action": primary_action,
            "primary_headline_th": headline_th,
            "stage1_recalibration": stage1,
            "stage2_replacements": stage2,
            "stage3_challengers": stage3,
        }
    )


def build_alpha_regen_overview(
    prices: Optional[pd.DataFrame] = None,
    saved_backtests: Optional[dict[str, dict[str, Any]]] = None,
    rob_map: Optional[dict[str, dict[str, Any]]] = None,
    time_budget_sec: float = 90.0,
    use_parallel: bool = True,
    batch_max_candidates: int = 6,
    max_workers: int = 4,
) -> dict[str, Any]:
    """Build complete Alpha Regeneration hub payload: RED deep plans, YELLOW matches, Self-Healing proof & log."""
    t0 = time.time()
    saved = saved_backtests if saved_backtests is not None else db.get_all_backtest_results()
    robs = rob_map if rob_map is not None else db.get_all_robustness_results()
    px = prices if prices is not None else get_prices()

    red_ids: list[str] = []
    yellow_ids: list[str] = []
    green_ids: list[str] = []
    for sid, bt in saved.items():
        tier = str(((bt.get("metrics") or {}).get("alpha_decay") or {}).get("tier", "GREEN")).upper()
        if tier == "RED":
            red_ids.append(sid)
        elif tier == "YELLOW":
            yellow_ids.append(sid)
        else:
            green_ids.append(sid)

    plans: dict[str, dict[str, Any]] = {}
    recal_ok_cnt = 0
    synth_win_cnt = 0

    if use_parallel and len(red_ids) > 1:
        tasks = [
            (sid, DEFAULT_COST_BPS, DEFAULT_EVAL_START, int(batch_max_candidates))
            for sid in red_ids
            if sid in saved
        ]
        workers = min(int(max_workers), max(1, os.cpu_count() or 2), len(tasks))
        try:
            mp_ctx = multiprocessing.get_context("spawn")
            with ProcessPoolExecutor(max_workers=workers, mp_context=mp_ctx, initializer=_init_regen_worker) as pool:
                fut_map = {pool.submit(_worker_diagnose_red, t): t[0] for t in tasks}
                for fut in as_completed(fut_map):
                    sid_key = fut_map[fut]
                    try:
                        sid, plan = fut.result()
                        if not plan:
                            continue
                        plans[sid] = plan
                        if plan["stage1_recalibration"].get("status") == "RECALIBRATE_OK":
                            recal_ok_cnt += 1
                        if any(c.get("beats_baseline") for c in plan.get("stage3_challengers") or []):
                            synth_win_cnt += 1
                        print(
                            f"[AlphaRegen] [{len(plans)}/{len(tasks)}] {sid} -> {plan.get('primary_action')} ({time.time() - t0:.1f}s)",
                            flush=True,
                        )
                    except Exception as exc:
                        print(f"[AlphaRegen] Worker failed for {sid_key}: {exc}", flush=True)
        except Exception:
            # Fallback to sequential scan if multiprocessing is unavailable
            plans.clear()
            recal_ok_cnt = 0
            synth_win_cnt = 0

    if len(plans) < len(red_ids):
        for sid in red_ids:
            if sid in plans:
                continue
            deep_flag = (time.time() - t0) < time_budget_sec
            try:
                plan = diagnose_strategy_regen(
                    sid,
                    prices=px,
                    saved_backtests=saved,
                    rob_map=robs,
                    deep=deep_flag,
                    max_candidates=int(batch_max_candidates),
                )
                plans[sid] = plan
                if plan["stage1_recalibration"].get("status") == "RECALIBRATE_OK":
                    recal_ok_cnt += 1
                if any(c.get("beats_baseline") for c in plan.get("stage3_challengers") or []):
                    synth_win_cnt += 1
            except Exception:
                continue

    # Fast Stage 2 drop-in replacements for YELLOW strategies (and top healthy GREEN refs)
    for sid in yellow_ids:
        try:
            plans[sid] = diagnose_strategy_regen(
                sid,
                prices=px,
                saved_backtests=saved,
                rob_map=robs,
                deep=False,
            )
        except Exception:
            continue

    self_healing = simulate_self_healing_portfolio(saved, rob_map=robs, cost_bps=DEFAULT_COST_BPS)
    overrides = db.get_all_strategy_param_overrides()
    history = db.list_alpha_regen_history(limit=30)

    result = sanitize_json(
        {
            "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "duration_sec": round(time.time() - t0, 2),
            "summary": {
                "red_count": len(red_ids),
                "yellow_count": len(yellow_ids),
                "green_count": len(green_ids),
                "deep_plans_built": sum(1 for p in plans.values() if p.get("deep_scanned")),
                "recalibrate_ok_count": recal_ok_cnt,
                "challenger_win_count": synth_win_cnt,
                "active_overrides_count": len(overrides),
                "history_count": len(history),
            },
            "red_ids": red_ids,
            "yellow_ids": yellow_ids,
            "self_healing": self_healing,
            "plans": plans,
            "overrides": overrides,
            "history": history,
        }
    )
    save_cached_overview(result)
    return result


# ==============================================================================
# Walk-Forward Re-Optimization Cadence Lab (Static vs 1M / 3M / 1Y / 3Y / 5Y)
# ==============================================================================
def load_cached_cadence_overview() -> Optional[dict[str, Any]]:
    if not ALPHA_REGEN_CADENCE_CACHE_PATH.exists():
        return None
    try:
        data = json.loads(ALPHA_REGEN_CADENCE_CACHE_PATH.read_text(encoding="utf-8"))
        if isinstance(data, dict) and data.get("grids") and data.get("default_aggregate"):
            return data
    except Exception:
        return None
    return None


def _save_cached_cadence_overview(payload: dict[str, Any]) -> None:
    try:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        tmp = ALPHA_REGEN_CADENCE_CACHE_PATH.with_suffix(".tmp")
        tmp.write_text(json.dumps(sanitize_json(payload), ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        tmp.replace(ALPHA_REGEN_CADENCE_CACHE_PATH)
    except Exception:
        pass


def extract_strategy_candidate_monthly_grid(
    strategy_id: str,
    prices: pd.DataFrame,
    saved_bt: Optional[dict[str, Any]] = None,
    max_candidates: int = 7,
    cost_bps: float = DEFAULT_COST_BPS,
    month_keys: Optional[list[str]] = None,
) -> dict[str, Any]:
    """Compute strictly causal T+1 daily -> monthly returns for default + K parameter candidates."""
    meta = backtester.get_strategy_metadata(strategy_id)
    if not meta:
        raise ValueError(f"Strategy '{strategy_id}' not found")
    bt = saved_bt or {}
    base_params = dict(meta.get("default_params") or bt.get("params") or {})
    schema = meta.get("param_schema") or []
    cands = [base_params] + _generate_regen_candidates(base_params, schema, max_candidates=max_candidates, seed=2026)

    req = list(dict.fromkeys(list(meta["universe"]) + [BENCHMARK_TICKER, RISK_FREE_TICKER]))
    avail = [c for c in req if c in prices.columns]
    px = prices[avail] if avail else prices
    eval_ts = px.index[0]
    tier = str(((bt.get("metrics") or {}).get("alpha_decay") or {}).get("tier") or "YELLOW").upper()

    series_maps: list[dict[str, float]] = []
    all_keys: set[str] = set()
    kept_params: list[dict[str, Any]] = []
    for cfg in cands:
        try:
            if strategy_id in STRATEGIES:
                target_w = STRATEGIES[strategy_id]["fn"](px, cfg)
            else:
                c_spec = db.get_custom_strategy(strategy_id)
                if not c_spec:
                    continue
                target_w = run_custom_template(c_spec["template_id"], px, c_spec["tickers"], cfg)
            net_ret, _ = robustness_lab._causal_net_returns(target_w, px, cost_bps=cost_bps, eval_ts=eval_ts, lag=1)
            if len(net_ret) < 60:
                continue
            m_ret = net_ret.resample("ME").apply(lambda x: float((1.0 + x).prod() - 1.0))
            mp = {dt.strftime("%Y-%m"): float(v) for dt, v in m_ret.items() if math.isfinite(float(v))}
            if mp:
                series_maps.append(mp)
                kept_params.append(cfg)
                all_keys.update(mp.keys())
        except Exception:
            continue

    if not series_maps:
        raise ValueError(f"No valid candidate series built for '{strategy_id}'")

    use_keys = month_keys if month_keys else sorted(k for k in all_keys if k >= "2008-01")
    cand_monthly_rets = [[round(mp.get(k, 0.0), 5) for k in use_keys] for mp in series_maps]
    return {
        "strategy_id": strategy_id,
        "name_en": str(meta.get("name_en") or strategy_id),
        "tier": tier,
        "monthly_dates": use_keys,
        "cand_params": kept_params,
        "cand_monthly_rets": cand_monthly_rets,
    }


def _worker_cadence_grid(args: tuple[str, float, int, list[str]]) -> tuple[str, Optional[dict[str, Any]]]:
    sid, cost_bps, max_cands, mkeys = args
    saved = _WORKER_SAVED_BT if _WORKER_SAVED_BT is not None else db.get_all_backtest_results()
    meta = backtester.get_strategy_metadata(sid)
    if not meta:
        return sid, None
    req = list(dict.fromkeys(list(meta["universe"]) + [BENCHMARK_TICKER, RISK_FREE_TICKER]))
    if _WORKER_PRICES is not None and all(t in _WORKER_PRICES.columns for t in req):
        px = _WORKER_PRICES[req]
    else:
        px = get_prices(req)
    try:
        grid = extract_strategy_candidate_monthly_grid(
            sid,
            px,
            saved_bt=saved.get(sid),
            max_candidates=max_cands,
            cost_bps=cost_bps,
            month_keys=mkeys,
        )
        return sid, grid
    except Exception as exc:
        print(f"[CadenceLab] Worker failed for {sid}: {exc}", flush=True)
        return sid, None


def run_reopt_cadence_study(
    strategy_id: str,
    prices: Optional[pd.DataFrame] = None,
    saved_backtests: Optional[dict[str, dict[str, Any]]] = None,
    train_months: int = 36,
    objective: str = "sharpe_dd",
    hysteresis: float = 0.05,
    switch_cost_bps: float = 15.0,
    max_candidates: int = 7,
    cost_bps: float = DEFAULT_COST_BPS,
) -> dict[str, Any]:
    """Run (and grid-cache) walk-forward cadence study for any strategy in the vault."""
    saved = saved_backtests if saved_backtests is not None else db.get_all_backtest_results()
    px = prices if prices is not None else get_prices()
    if strategy_id not in _CADENCE_GRID_CACHE:
        _CADENCE_GRID_CACHE[strategy_id] = extract_strategy_candidate_monthly_grid(
            strategy_id, px, saved_bt=saved.get(strategy_id), max_candidates=max_candidates, cost_bps=cost_bps
        )
    grid = _CADENCE_GRID_CACHE[strategy_id]
    mkeys = grid["monthly_dates"]
    spy_m = pd.to_numeric(px[BENCHMARK_TICKER], errors="coerce").dropna().resample("ME").last().pct_change().dropna()
    shy_m = pd.to_numeric(px[RISK_FREE_TICKER], errors="coerce").dropna().resample("ME").last().pct_change().dropna()
    spy_map = {dt.strftime("%Y-%m"): float(v) for dt, v in spy_m.items() if math.isfinite(float(v))}
    shy_map = {dt.strftime("%Y-%m"): float(v) for dt, v in shy_m.items() if math.isfinite(float(v))}
    spy_rets = [round(spy_map.get(k, 0.0), 5) for k in mkeys]
    shy_rets = [round(shy_map.get(k, 0.002), 5) for k in mkeys]
    return sanitize_json(
        cockpit_pure.simulate_param_cadence_pure(
            strategy_id=grid["strategy_id"],
            strategy_name=grid["name_en"],
            tier=grid["tier"],
            monthly_dates=mkeys,
            cand_params=grid["cand_params"],
            cand_monthly_rets=grid["cand_monthly_rets"],
            spy_rets=spy_rets,
            shy_rets=shy_rets,
            eval_start="2012-01",
            oos_start=DEFAULT_OOS_START[:7],
            train_months=train_months,
            objective=objective,
            hysteresis=hysteresis,
            switch_cost_bps=switch_cost_bps,
        )
    )


def build_cadence_study_snapshot(
    prices: Optional[pd.DataFrame] = None,
    saved_backtests: Optional[dict[str, dict[str, Any]]] = None,
    max_candidates: int = 7,
    cost_bps: float = DEFAULT_COST_BPS,
    max_workers: int = 4,
) -> dict[str, Any]:
    """Build compact alpha_regen_cadence.json covering 8 diverse strategies + strategy-swap mode."""
    t0 = time.time()
    saved = saved_backtests if saved_backtests is not None else db.get_all_backtest_results()
    px = prices if prices is not None else get_prices()

    spy_m = pd.to_numeric(px[BENCHMARK_TICKER], errors="coerce").dropna().resample("ME").last().pct_change().dropna()
    shy_m = pd.to_numeric(px[RISK_FREE_TICKER], errors="coerce").dropna().resample("ME").last().pct_change().dropna()
    month_keys = sorted(k for k in (dt.strftime("%Y-%m") for dt in spy_m.index) if k >= "2008-01")
    spy_map = {dt.strftime("%Y-%m"): float(v) for dt, v in spy_m.items() if math.isfinite(float(v))}
    shy_map = {dt.strftime("%Y-%m"): float(v) for dt, v in shy_m.items() if math.isfinite(float(v))}
    spy_rets = [round(spy_map.get(k, 0.0), 5) for k in month_keys]
    shy_rets = [round(shy_map.get(k, 0.002), 5) for k in month_keys]

    bench_ids = [sid for sid in CADENCE_BENCHMARK_STRATEGIES if sid in STRATEGIES]
    raw_grids: dict[str, dict[str, Any]] = {}

    if len(bench_ids) > 1:
        tasks = [(sid, float(cost_bps), int(max_candidates), month_keys) for sid in bench_ids]
        workers = min(int(max_workers), max(1, os.cpu_count() or 2), len(tasks))
        try:
            mp_ctx = multiprocessing.get_context("spawn")
            with ProcessPoolExecutor(max_workers=workers, mp_context=mp_ctx, initializer=_init_regen_worker) as pool:
                fut_map = {pool.submit(_worker_cadence_grid, t): t[0] for t in tasks}
                for fut in as_completed(fut_map):
                    sid_k, grid = fut.result()
                    if grid:
                        raw_grids[sid_k] = grid
                        print(f"[CadenceLab] [{len(raw_grids)}/{len(tasks)}] {sid_k} grid built ({time.time() - t0:.1f}s)", flush=True)
        except Exception:
            raw_grids.clear()

    if len(raw_grids) < len(bench_ids):
        for sid in bench_ids:
            if sid in raw_grids:
                continue
            try:
                raw_grids[sid] = extract_strategy_candidate_monthly_grid(
                    sid, px, saved_bt=saved.get(sid), max_candidates=max_candidates, cost_bps=cost_bps, month_keys=month_keys
                )
            except Exception as exc:
                print(f"[CadenceLab] Sequential fallback failed for {sid}: {exc}", flush=True)

    ordered_ids = [sid for sid in bench_ids if sid in raw_grids]
    compact_grids: dict[str, dict[str, Any]] = {}
    default_studies: dict[str, dict[str, Any]] = {}
    studies_list: list[dict[str, Any]] = []
    for sid in ordered_ids:
        g = raw_grids[sid]
        compact_grids[sid] = {
            "name_en": g["name_en"],
            "tier": g["tier"],
            "cand_params": g["cand_params"],
            "cand_monthly_rets": g["cand_monthly_rets"],
        }
        _CADENCE_GRID_CACHE[sid] = g
        study = cockpit_pure.simulate_param_cadence_pure(
            strategy_id=sid,
            strategy_name=g["name_en"],
            tier=g["tier"],
            monthly_dates=month_keys,
            cand_params=g["cand_params"],
            cand_monthly_rets=g["cand_monthly_rets"],
            spy_rets=spy_rets,
            shy_rets=shy_rets,
            eval_start="2012-01",
            oos_start=DEFAULT_OOS_START[:7],
            train_months=36,
            objective="sharpe_dd",
            hysteresis=0.05,
            switch_cost_bps=15.0,
        )
        default_studies[sid] = study
        studies_list.append(study)

    default_agg = cockpit_pure.aggregate_cadence_studies_pure(studies_list)

    # Mode 2: Strategy-Swap Rotation Cadence across passed strategies with full 2012+ history
    swap_rets: dict[str, list[float]] = {}
    swap_meta: dict[str, dict[str, Any]] = {}
    for sid, bt in saved.items():
        if not bt.get("passed") or sid not in STRATEGIES:
            continue
        mm = ((bt.get("metrics") or {}).get("monthly_matrix")) or []
        rmap: dict[str, float] = {}
        for row in mm:
            yr = row.get("year")
            ms = row.get("months") or []
            if yr is None or not isinstance(ms, list):
                continue
            for idx, val in enumerate(ms[:12], start=1):
                if val is not None and not (isinstance(val, float) and math.isnan(val)):
                    rmap[f"{int(yr):04d}-{idx:02d}"] = float(val) / 100.0
        if len(rmap) >= 60:
            swap_rets[sid] = [round(rmap.get(k, 0.0), 5) for k in month_keys]
            swap_meta[sid] = {"short_name": str(STRATEGIES[sid].get("name_en") or sid).split("(")[0].strip()[:26]}

    default_swap = cockpit_pure.simulate_strategy_swap_cadence_pure(
        monthly_dates=month_keys,
        strat_monthly_rets=swap_rets,
        spy_rets=spy_rets,
        shy_rets=shy_rets,
        strat_meta=swap_meta,
        top_k=4,
        eval_start="2015-01",
        oos_start=DEFAULT_OOS_START[:7],
        train_months=36,
        objective="sharpe_dd",
        hysteresis=0.05,
        switch_cost_bps=15.0,
    )

    payload = sanitize_json(
        {
            "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "duration_sec": round(time.time() - t0, 2),
            "monthly_dates": month_keys,
            "spy_rets": spy_rets,
            "shy_rets": shy_rets,
            "benchmark_ids": ordered_ids,
            "grids": compact_grids,
            "default_aggregate": default_agg,
            "default_studies": default_studies,
            "default_strategy_swap": default_swap,
        }
    )
    _save_cached_cadence_overview(payload)
    return payload
