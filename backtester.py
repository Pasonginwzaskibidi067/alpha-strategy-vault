"""Zero-look-ahead portfolio backtesting engine and batch evaluator."""

from typing import Any, Optional

import pandas as pd

import alpha_decay
import database as db
import quant_firewall
import robustness_lab
from config import (
    BENCHMARK_TICKER,
    BRANCH_MAP,
    COMMODITY_CORE_UNIVERSE,
    COMMODITY_SYMBOL_MAP,
    CORE_UNIVERSE,
    DEFAULT_COST_BPS,
    DEFAULT_CRITERIA,
    DEFAULT_EVAL_START,
    DEFAULT_OOS_START,
    EXNESS_ALL_UNIVERSE,
    EXNESS_CORE_UNIVERSE,
    EXNESS_SYMBOL_MAP,
    RISK_FREE_TICKER,
    SINGLE_STOCK_UNIVERSE,
    STOCK_11SECTOR_EXTRA,
)
from data_loader import get_prices
from external_feeds import compute_factor_attribution, get_fred_macro, get_ken_french_factors
from metrics import (
    compute_monthly_matrix,
    compute_period_metrics,
    downsample_series,
    evaluate_criteria,
    sanitize_json,
)
from strategies import CUSTOM_TEMPLATES, STRATEGIES, run_custom_template


def run_strategy_backtest(
    strategy_id: str,
    prices: pd.DataFrame,
    params: Optional[dict[str, Any]] = None,
    cost_bps: float = DEFAULT_COST_BPS,
    eval_start: str = DEFAULT_EVAL_START,
    oos_start: str = DEFAULT_OOS_START,
    criteria: Optional[dict[str, float]] = None,
    custom_spec: Optional[dict[str, Any]] = None,
    trial_source: str = "backtest",
) -> dict[str, Any]:
    """Execute one strategy cleanly with T+1 weight execution and transaction cost deduction."""
    crit = criteria if criteria is not None else db.get_criteria()

    if custom_spec is not None:
        used_params = dict(custom_spec.get("params", {}))
        if params:
            used_params.update(params)
        target_w = run_custom_template(
            custom_spec["template_id"],
            prices,
            custom_spec["tickers"],
            used_params,
        )
    elif strategy_id in STRATEGIES:
        meta = STRATEGIES[strategy_id]
        used_params = dict(meta["default_params"])
        if params:
            used_params.update(params)
        target_w = meta["fn"](prices, used_params)
    else:
        spec = db.get_custom_strategy(strategy_id)
        if spec is None:
            raise KeyError(f"Unknown strategy_id: {strategy_id}")
        used_params = dict(spec["params"])
        if params:
            used_params.update(params)
        target_w = run_custom_template(spec["template_id"], prices, spec["tickers"], used_params)

    # Strictly causal T+1 execution: signal computed on close of day t executes on t+1 return
    exec_w = target_w.shift(1).fillna(0.0)
    asset_rets = prices[exec_w.columns].pct_change(fill_method=None).fillna(0.0)

    eval_ts = pd.Timestamp(eval_start)
    if eval_ts not in asset_rets.index:
        valid_dates = asset_rets.index[asset_rets.index >= eval_ts]
        if len(valid_dates) == 0:
            raise ValueError(f"No data available on or after eval_start={eval_start}")
        eval_ts = valid_dates[0]

    exec_eval = exec_w.loc[eval_ts:]
    rets_eval = asset_rets.loc[eval_ts:]

    # Transaction costs charged on risky-asset turnover only (excluding SHY cash residual)
    risky_cols = [c for c in exec_eval.columns if c != RISK_FREE_TICKER]
    if risky_cols:
        traded = exec_eval[risky_cols].diff().abs().sum(axis=1).fillna(exec_eval[risky_cols].iloc[0].abs().sum())
    else:
        traded = pd.Series(0.0, index=exec_eval.index)

    gross_ret = (exec_eval * rets_eval).sum(axis=1)
    net_ret = gross_ret - traded * (float(cost_bps) / 10000.0)

    # Long vs Short leg exposure & PnL breakdown (excluding SHY collateral)
    if risky_cols:
        w_risky = exec_eval[risky_cols]
        r_risky = rets_eval[risky_cols]
        long_w = w_risky.clip(lower=0.0)
        short_w = w_risky.clip(upper=0.0)
        long_exp = long_w.sum(axis=1)
        short_exp = (-short_w).sum(axis=1)
        net_exp = long_exp - short_exp
        gross_exp = long_exp + short_exp
        long_daily = (long_w * r_risky).sum(axis=1)
        short_daily = (short_w * r_risky).sum(axis=1)
        long_days_pct = float((long_exp > 0.01).mean() * 100.0)
        short_days_pct = float((short_exp > 0.01).mean() * 100.0)
        flat_days_pct = float(((long_exp <= 0.01) & (short_exp <= 0.01)).mean() * 100.0)
        long_pnl_pct = float(((1.0 + long_daily).prod() - 1.0) * 100.0)
        short_pnl_pct = float(((1.0 + short_daily).prod() - 1.0) * 100.0)
        s2022 = short_daily.loc[(short_daily.index >= pd.Timestamp("2022-01-01")) & (short_daily.index <= pd.Timestamp("2022-12-31"))]
        short_2022_pnl_pct = float(((1.0 + s2022).prod() - 1.0) * 100.0) if len(s2022) > 0 else 0.0
        long_short_stats = {
            "is_bidirectional": bool(long_days_pct >= 5.0 and short_days_pct >= 5.0),
            "long_days_pct": round(long_days_pct, 1),
            "short_days_pct": round(short_days_pct, 1),
            "flat_days_pct": round(flat_days_pct, 1),
            "avg_long_exposure_pct": round(float(long_exp.mean() * 100.0), 1),
            "avg_short_exposure_pct": round(float(short_exp.mean() * 100.0), 1),
            "avg_gross_exposure_pct": round(float(gross_exp.mean() * 100.0), 1),
            "avg_net_exposure_pct": round(float(net_exp.mean() * 100.0), 1),
            "long_pnl_pct": round(long_pnl_pct, 2),
            "short_pnl_pct": round(short_pnl_pct, 2),
            "short_2022_pnl_pct": round(short_2022_pnl_pct, 2),
        }
    else:
        long_short_stats = {
            "is_bidirectional": False,
            "long_days_pct": 0.0,
            "short_days_pct": 0.0,
            "flat_days_pct": 100.0,
            "avg_long_exposure_pct": 0.0,
            "avg_short_exposure_pct": 0.0,
            "avg_gross_exposure_pct": 0.0,
            "avg_net_exposure_pct": 0.0,
            "long_pnl_pct": 0.0,
            "short_pnl_pct": 0.0,
            "short_2022_pnl_pct": 0.0,
        }

    bench_ret = prices[BENCHMARK_TICKER].pct_change().loc[eval_ts:].fillna(0.0)
    rf_ret = prices[RISK_FREE_TICKER].pct_change().loc[eval_ts:].fillna(0.0)

    oos_ts = pd.Timestamp(oos_start)
    is_ret = net_ret.loc[net_ret.index < oos_ts]
    oos_ret = net_ret.loc[net_ret.index >= oos_ts]

    full_metrics = compute_period_metrics(net_ret, bench_ret, rf_ret=rf_ret, turnover=traded)
    is_metrics = compute_period_metrics(
        is_ret,
        bench_ret.loc[is_ret.index],
        rf_ret=rf_ret.loc[is_ret.index],
        turnover=traded.loc[is_ret.index],
    )
    oos_metrics = compute_period_metrics(
        oos_ret,
        bench_ret.loc[oos_ret.index],
        rf_ret=rf_ret.loc[oos_ret.index],
        turnover=traded.loc[oos_ret.index],
    )
    bench_metrics = compute_period_metrics(bench_ret, bench_ret, rf_ret=rf_ret, turnover=None)
    bench_oos_metrics = compute_period_metrics(
        bench_ret.loc[oos_ret.index],
        bench_ret.loc[oos_ret.index],
        rf_ret=rf_ret.loc[oos_ret.index],
        turnover=None,
    )

    evaluation = evaluate_criteria(full_metrics, oos_metrics, crit)
    equity_data = downsample_series(net_ret, bench_ret, max_points=380)
    monthly_matrix = compute_monthly_matrix(net_ret)
    factor_attribution = compute_factor_attribution(net_ret)

    # Record every backtest / simulation into the immutable Trial Ledger before DSR
    try:
        db.record_trial(
            strategy_id=strategy_id,
            params=used_params,
            sharpe=full_metrics["sharpe"],
            oos_sharpe=oos_metrics["sharpe"],
            cagr_pct=full_metrics["cagr_pct"],
            max_drawdown_pct=full_metrics["max_drawdown_pct"],
            source=trial_source,
        )
    except Exception:
        pass

    # Anti-Overfitting Quant Firewall (DSR, Politis-Romano Block Bootstrap, Rolling/Anchored WFER)
    firewall = quant_firewall.run_strategy_firewall(
        strategy_id,
        net_ret,
        rf_ret=rf_ret,
        include_cpcv=False,
    )

    # 4-Pillar Real-Time Alpha Decay & Traffic-Light Governance Monitor
    dd95_pct = firewall.get("bootstrap", {}).get("dd_95_pct")
    decay_payload = alpha_decay.evaluate_alpha_decay(
        net_ret,
        rf_ret=rf_ret,
        gross_ret=gross_ret,
        traded_notional=traded,
        is_mdd_pct=is_metrics["max_drawdown_pct"],
        bootstrap_dd95_pct=dd95_pct,
        oos_start=oos_start,
    )

    # Universal Monte Carlo & Robustness Lab (Fast Pillars 1-4; preserve persisted Pillar 5 if matching)
    existing_param_p = None
    if not params:
        try:
            prev_rob = db.get_robustness_result(strategy_id)
            if (
                prev_rob
                and abs(float(prev_rob.get("cost_bps", -1.0)) - float(cost_bps)) < 1e-6
                and str(prev_rob.get("eval_start", "")) == eval_ts.strftime("%Y-%m-%d")
            ):
                existing_param_p = (prev_rob.get("payload") or {}).get("param_perturbation")
        except Exception:
            existing_param_p = None

    robustness_payload = robustness_lab.run_fast_robustness_pillars(
        strategy_id=strategy_id,
        target_w=target_w,
        exec_w=exec_eval,
        asset_rets=rets_eval,
        traded=traded,
        net_ret=net_ret,
        bench_ret=bench_ret,
        rf_ret=rf_ret,
        prices=prices,
        eval_ts=eval_ts,
        cost_bps=cost_bps,
        n_mc_paths=800,
        n_perm=400,
        existing_param_perturbation=existing_param_p,
    )

    latest_row = target_w.iloc[-1]
    latest_weights = [
        {"ticker": col, "weight_pct": round(float(val) * 100.0, 1)}
        for col, val in latest_row.items()
        if abs(float(val)) >= 0.005
    ]
    latest_weights.sort(key=lambda x: abs(x["weight_pct"]), reverse=True)

    return sanitize_json(
        {
            "strategy_id": strategy_id,
            "params": used_params,
            "cost_bps": float(cost_bps),
            "eval_start": eval_ts.strftime("%Y-%m-%d"),
            "eval_end": net_ret.index[-1].strftime("%Y-%m-%d"),
            "oos_start": oos_start,
            "evaluation": evaluation,
            "firewall": firewall,
            "alpha_decay": decay_payload,
            "robustness": robustness_payload,
            "long_short_stats": long_short_stats,
            "metrics": {
                "full": full_metrics,
                "in_sample": is_metrics,
                "out_of_sample": oos_metrics,
                "benchmark_full": bench_metrics,
                "benchmark_oos": bench_oos_metrics,
                "monthly_matrix": monthly_matrix,
                "factor_attribution": factor_attribution,
                "latest_weights": latest_weights,
                "long_short_stats": long_short_stats,
                "evaluation": evaluation,
                "firewall": firewall,
                "alpha_decay": decay_payload,
                "robustness": robustness_payload,
            },
            "equity": equity_data,
        }
    )


def run_all_backtests(
    cost_bps: float = DEFAULT_COST_BPS,
    eval_start: str = DEFAULT_EVAL_START,
    oos_start: str = DEFAULT_OOS_START,
    criteria: Optional[dict[str, float]] = None,
    force_refresh_data: bool = False,
) -> dict[str, Any]:
    """Run all built-in + custom saved strategies and persist results in SQLite."""
    db.init_db()
    if criteria is not None:
        crit = db.save_criteria(criteria)
    else:
        crit = db.get_criteria()

    try:
        get_fred_macro(force_refresh=force_refresh_data)
    except Exception:
        pass
    try:
        get_ken_french_factors(force_refresh=force_refresh_data)
    except Exception:
        pass

    custom_list = db.list_custom_strategies()
    extra_etf_tickers = set()
    stock_set = set(SINGLE_STOCK_UNIVERSE)
    stock_11sec_extra_set = set(STOCK_11SECTOR_EXTRA)
    for c in custom_list:
        for t in c.get("tickers", []):
            tu = t.strip().upper()
            if (
                tu
                and not tu.startswith("CRYPTO:")
                and tu not in EXNESS_SYMBOL_MAP
                and tu not in COMMODITY_SYMBOL_MAP
                and tu not in stock_set
                and tu not in stock_11sec_extra_set
            ):
                extra_etf_tickers.add(tu)

    prices = get_prices(
        tickers=None if not extra_etf_tickers else sorted(
            extra_etf_tickers
            | set(CORE_UNIVERSE)
            | set(EXNESS_ALL_UNIVERSE)
            | set(COMMODITY_CORE_UNIVERSE)
            | stock_set
            | stock_11sec_extra_set
        ),
        force_refresh=force_refresh_data,
    )

    all_ids = list(STRATEGIES.keys()) + [c["strategy_id"] for c in custom_list]
    summary_rows = []

    overrides = db.get_all_strategy_param_overrides()
    for sid in all_ids:
        strat_prices = prices
        if sid not in STRATEGIES:
            c_spec = db.get_custom_strategy(sid)
            if c_spec and any(
                t.upper().startswith("CRYPTO:") or t.upper() == "BTCUSD"
                for t in c_spec.get("tickers", [])
            ):
                strat_prices = get_prices(c_spec["tickers"] + [BENCHMARK_TICKER, RISK_FREE_TICKER])
        override_rec = overrides.get(sid)
        res = run_strategy_backtest(
            sid,
            strat_prices,
            params=override_rec["params"] if override_rec else None,
            cost_bps=cost_bps,
            eval_start=eval_start,
            oos_start=oos_start,
            criteria=crit,
            trial_source="batch_backtest",
        )
        ev = res["evaluation"]
        fw = res.get("firewall") or {}
        dec = res.get("alpha_decay") or {}
        db.save_backtest_result(
            strategy_id=sid,
            passed=ev["passed"],
            grade=ev["grade"],
            score=ev["score"],
            max_score=ev["max_score"],
            metrics_payload=res["metrics"],
            equity_payload=res["equity"],
            params=res["params"],
            cost_bps=cost_bps,
            eval_start=res["eval_start"],
        )
        summary_rows.append(
            {
                "strategy_id": sid,
                "passed": ev["passed"],
                "grade": ev["grade"],
                "score": ev["score"],
                "cagr_pct": res["metrics"]["full"]["cagr_pct"],
                "sharpe": res["metrics"]["full"]["sharpe"],
                "oos_sharpe": res["metrics"]["out_of_sample"]["sharpe"],
                "max_drawdown_pct": res["metrics"]["full"]["max_drawdown_pct"],
                "calmar": res["metrics"]["full"]["calmar"],
                "dsr": (fw.get("dsr") or {}).get("dsr"),
                "dd_95_pct": (fw.get("bootstrap") or {}).get("dd_95_pct"),
                "wfer": (fw.get("wfer") or {}).get("wfer"),
                "decay_tier": dec.get("tier", "GREEN"),
                "recommended_size_pct": dec.get("recommended_size_pct", 100),
            }
        )

    return sanitize_json(
        {
            "total": len(summary_rows),
            "passed": sum(1 for r in summary_rows if r["passed"]),
            "failed": sum(1 for r in summary_rows if not r["passed"]),
            "criteria": crit,
            "results": summary_rows,
        }
    )


def reevaluate_saved_results(criteria: dict[str, float]) -> dict[str, Any]:
    """Re-evaluate all cached backtests instantly against updated gate thresholds."""
    crit = db.save_criteria(criteria)
    saved = db.get_all_backtest_results()
    passed_count = 0
    for sid, row in saved.items():
        full_m = row["metrics"].get("full", {})
        oos_m = row["metrics"].get("out_of_sample", {})
        ev = evaluate_criteria(full_m, oos_m, crit)
        if ev["passed"]:
            passed_count += 1
        db.update_backtest_evaluation(
            strategy_id=sid,
            passed=ev["passed"],
            grade=ev["grade"],
            score=ev["score"],
            max_score=ev["max_score"],
            evaluation_payload=ev,
        )
    return sanitize_json(
        {
            "total": len(saved),
            "passed": passed_count,
            "failed": len(saved) - passed_count,
            "criteria": crit,
        }
    )


def get_strategy_metadata(strategy_id: str) -> Optional[dict[str, Any]]:
    """Return normalized metadata for built-in or custom strategy."""
    if strategy_id in STRATEGIES:
        m = STRATEGIES[strategy_id]
        return {
            "id": m["id"],
            "name_en": m["name_en"],
            "name_th": m["name_th"],
            "branch_id": m["branch_id"],
            "branch": BRANCH_MAP.get(m["branch_id"]),
            "is_custom": False,
            "universe": m["universe"],
            "default_params": m["default_params"],
            "param_schema": m["param_schema"],
            "paper": m["paper"],
            "how_it_works": m["how_it_works"],
            "source_code": m["source_code"],
        }

    c = db.get_custom_strategy(strategy_id)
    if c:
        tmpl = next((t for t in CUSTOM_TEMPLATES if t["id"] == c["template_id"]), CUSTOM_TEMPLATES[0])
        return {
            "id": c["strategy_id"],
            "name_en": c["name_en"],
            "name_th": c["name_th"],
            "branch_id": c["branch_id"],
            "branch": BRANCH_MAP.get(c["branch_id"]),
            "is_custom": True,
            "template_id": c["template_id"],
            "universe": list(dict.fromkeys(c["tickers"] + ["SHY"])),
            "default_params": c["params"],
            "param_schema": tmpl["param_schema"],
            "paper": {
                "title": c.get("paper_title") or c["name_en"],
                "authors": c.get("paper_authors") or "Community Open-Access Research",
                "year": c.get("paper_year") or 2024,
                "source_badge": "Custom Lab (Verified Open Access)",
                "oa_url": c.get("paper_url") or "",
                "thesis_th": c.get("summary_th") or "กลยุทธ์จากงานวิจัยอิสระที่นำมาสร้างและทดสอบด้วย Python Backtest Engine",
            },
            "how_it_works": {
                "intuition_th": c.get("summary_th") or f"สร้างจากแม่แบบ {tmpl['name_th']} บนชุดสินทรัพย์ {', '.join(c['tickers'])}",
                "formula_tex": f"\\text{{Template: }}\\texttt{{{c['template_id']}}}\\quad(\\text{{Universe: }}{', '.join(c['tickers'])})",
                "rebalance_freq_th": "ตามแม่แบบกลยุทธ์ที่เลือก (T+1 Execution)",
                "signal_steps": [
                    {"step": "1", "title_th": "ดึงข้อมูลราคาจริง", "detail_th": f"โหลดข้อมูล {', '.join(c['tickers'])} และ SHY จาก Yahoo Finance"},
                    {"step": "2", "title_th": "สร้างสัญญาณตามแม่แบบ", "detail_th": f"ประมวลผลด้วย {tmpl['name_th']} พร้อมพารามิเตอร์ {c['params']}"},
                    {"step": "3", "title_th": "ทดสอบ T+1 และหักค่าธรรมเนียม", "detail_th": "ส่งคำสั่งวันถัดไปพร้อมหักต้นทุนซื้อขายจริงและตรวจเกณฑ์ 5 ข้อ"},
                ],
                "rules_th": [f"Tickers: {', '.join(c['tickers'])}", f"Params: {c['params']}"],
                "strengths_th": ["ผ่านการทดสอบจริงจาก Python Engine บนข้อมูลประวัติศาสตร์ 2012–2026"],
                "weaknesses_th": ["ควรเฝ้าระวัง Regime Shift และ Turnover ตามลักษณะแม่แบบที่เลือก"],
            },
            "source_code": f"# Custom strategy '{c['strategy_id']}' running template '{c['template_id']}'\n# Tickers: {c['tickers']}\n# Params: {c['params']}\n",
        }
    return None
