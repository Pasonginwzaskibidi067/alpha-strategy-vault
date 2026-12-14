"""AI Quant Researcher Gauntlet: Zero-Look-Ahead, 5-Gate, CPCV/PBO, Decay & HRP Portfolio Audit."""

import json
import time
from pathlib import Path
from typing import Any

import pandas as pd

import backtester
import database as db
from config import DATA_DIR, DEFAULT_COST_BPS, DEFAULT_EVAL_START
from data_loader import get_prices
from metrics import sanitize_json
import portfolio_optimizer
import quant_firewall
from strategies import STRATEGIES

AI_STRATEGY_IDS = [
    "ai_rate_aware_macro",
    "ai_hybrid_canary_mom",
    "ai_vol_scaled_trend_mom",
    "ai_relaxed_risk_parity",
    "ai_combo_mr_mom",
    "ai_cross_asset_relval",
]

BASELINE_PASSED_IDS = ["vol_managed", "hmm_regime", "credit_trend_canary"]


def check_zero_lookahead(prices: pd.DataFrame, strategy_ids: list[str]) -> dict[str, float]:
    cutoff = pd.Timestamp("2022-06-30")
    perturbed = prices.copy()
    mask = perturbed.index > cutoff
    perturbed.loc[mask, :] = perturbed.loc[mask, :] * 1.45 + 12.0

    diffs: dict[str, float] = {}
    for sid in strategy_ids:
        meta = STRATEGIES[sid]
        w_orig = meta["fn"](prices, meta["default_params"])
        w_pert = meta["fn"](perturbed, meta["default_params"])
        max_diff = float((w_orig.loc[:cutoff] - w_pert.loc[:cutoff]).abs().max().max())
        diffs[sid] = max_diff
        if max_diff > 1e-10:
            raise AssertionError(f"LOOK-AHEAD LEAKAGE in {sid}: max_diff={max_diff}")
    return diffs


def main() -> None:
    t0 = time.time()
    print("=== AI Quant Researcher Gauntlet (Single-Pass Hypothesis-First) ===")
    prices = get_prices()

    print("1) Checking Zero Look-Ahead Bias on all 6 AI candidates...")
    diffs = check_zero_lookahead(prices, AI_STRATEGY_IDS)
    for sid, d in diffs.items():
        print(f"   - {sid:<26} max_diff_pre_cutoff = {d:.1e} (PASS)")

    print("\n2) Running full 26-strategy backtest + Trial Ledger + Firewall + Decay...")
    summary = backtester.run_all_backtests(
        cost_bps=DEFAULT_COST_BPS,
        eval_start=DEFAULT_EVAL_START,
        force_refresh_data=False,
    )
    saved = db.get_all_backtest_results()
    trial_stats = db.get_trial_stats()
    print(f"   Completed {summary['total']} strategies | PASSED={summary['passed']} | FAILED={summary['failed']} | Trial Ledger={trial_stats['total_trials']}")

    print("\n" + "-" * 124)
    print(
        f"{'AI Strategy ID':<26} {'Branch':<22} {'CAGR%':>6} {'Sh':>5} {'OOS':>5} {'MaxDD%':>7} "
        f"{'Cal':>5} {'DSR':>6} {'DD95%':>7} {'WFER':>5} {'4Fa%':>6} {'Tier':<6} {'Gate'}"
    )
    print("-" * 124)

    ai_reports: list[dict[str, Any]] = []
    ai_passed_ids: list[str] = []

    for sid in AI_STRATEGY_IDS:
        meta = STRATEGIES[sid]
        bt = saved[sid]
        m = bt["metrics"]
        f = m["full"]
        oos = m["out_of_sample"]
        fw = m.get("firewall", {})
        dc = m.get("alpha_decay", {})
        fa = m.get("factor_attribution", {})
        ev = m["evaluation"]

        dsr_val = fw.get("dsr", {}).get("dsr", 0.0)
        dd95 = fw.get("bootstrap", {}).get("dd_95_pct", 0.0)
        wfer = fw.get("wfer", {}).get("wfer", 0.0)
        fa_alpha = fa.get("alpha_ann_pct", 0.0)
        tier = dc.get("tier", "-")
        status_str = f"PASS({bt['score']}/5,{bt['grade']})" if bt["passed"] else f"FAIL({bt['score']}/5)"

        print(
            f"{sid:<26} {meta['branch_id']:<22} {f['cagr_pct']:>6.2f} {f['sharpe']:>5.2f} "
            f"{oos['sharpe']:>5.2f} {f['max_drawdown_pct']:>7.2f} {f['calmar']:>5.2f} "
            f"{dsr_val:>6.3f} {dd95:>7.2f} {wfer:>5.2f} {fa_alpha:>6.2f} {tier:<6} {status_str}"
        )

        cpcv_audit = None
        if bt["passed"]:
            ai_passed_ids.append(sid)
            cpcv_audit = quant_firewall.run_cpcv_pbo_audit(sid, prices, cost_bps=DEFAULT_COST_BPS)

        ai_reports.append(
            {
                "strategy_id": sid,
                "name_en": meta["name_en"],
                "branch_id": meta["branch_id"],
                "passed": bt["passed"],
                "score": bt["score"],
                "grade": bt["grade"],
                "full": f,
                "in_sample": m["in_sample"],
                "out_of_sample": oos,
                "failure_reasons_th": ev.get("failure_reasons_th", []),
                "dsr": fw.get("dsr", {}),
                "bootstrap": fw.get("bootstrap", {}),
                "wfer": fw.get("wfer", {}),
                "alpha_decay": {
                    "tier": tier,
                    "recommended_size_pct": dc.get("recommended_size_pct"),
                    "triggers_th": dc.get("triggers_th", []),
                    "cusum_cur": dc.get("cusum", {}).get("current_cusum"),
                    "sprt_status": dc.get("sprt", {}).get("status"),
                    "bocpd_recent": dc.get("bocpd", {}).get("recent_changepoint"),
                },
                "factor_attribution": fa,
                "cpcv_pbo": cpcv_audit,
            }
        )

    print("-" * 124)
    if ai_passed_ids:
        print("\n3) CPCV / PBO & Parameter Plateau Audit on AI Passing Winners:")
        for rep in ai_reports:
            if rep["cpcv_pbo"]:
                cp = rep["cpcv_pbo"]
                print(
                    f"   - {rep['strategy_id']:<26} PBO={cp['pbo_pct']:.1f}% ({cp['pbo_grade']}) "
                    f"| Plateau Ratio={cp['plateau_ratio']:.2f} | Configs={cp['n_configs']} | Splits={cp['n_splits']}"
                )

    print("\n4) Multi-Strategy HRP Portfolio Comparison (Before vs After AI Research):")
    all_passed_ids = [sid for sid, bt in saved.items() if bt["passed"]]
    before_port = portfolio_optimizer.build_multi_strategy_portfolio(
        BASELINE_PASSED_IDS, prices, method="hrp", target_vol=0.12, kelly_fraction=0.50
    )
    after_port = portfolio_optimizer.build_multi_strategy_portfolio(
        all_passed_ids, prices, method="hrp", target_vol=0.12, kelly_fraction=0.50
    )

    bf = before_port["portfolio_metrics_full"]
    bo = before_port["portfolio_metrics_oos"]
    af = after_port["portfolio_metrics_full"]
    ao = after_port["portfolio_metrics_oos"]
    print(
        f"   BEFORE ({len(BASELINE_PASSED_IDS)} strats: {BASELINE_PASSED_IDS}): "
        f"CAGR={bf['cagr_pct']:.2f}% | Sharpe={bf['sharpe']:.2f} | OOS={bo['sharpe']:.2f} | "
        f"MaxDD={bf['max_drawdown_pct']:.2f}% | Calmar={bf['calmar']:.2f} | DivMult={before_port['diversification_multiplier']:.3f}"
    )
    print(
        f"   AFTER  ({len(all_passed_ids)} strats: {all_passed_ids}): "
        f"CAGR={af['cagr_pct']:.2f}% | Sharpe={af['sharpe']:.2f} | OOS={ao['sharpe']:.2f} | "
        f"MaxDD={af['max_drawdown_pct']:.2f}% | Calmar={af['calmar']:.2f} | DivMult={after_port['diversification_multiplier']:.3f}"
    )
    print(f"   AFTER HRP Weights: {after_port['weights']}")

    report_payload = sanitize_json(
        {
            "total_strategies": summary["total"],
            "total_passed": summary["passed"],
            "ai_passed": ai_passed_ids,
            "ai_reports": ai_reports,
            "portfolio_before": {
                "strategy_ids": BASELINE_PASSED_IDS,
                "full": bf,
                "oos": bo,
                "div_mult": before_port["diversification_multiplier"],
                "weights": before_port["weights"],
                "factor_attribution": before_port["factor_attribution"],
            },
            "portfolio_after": {
                "strategy_ids": all_passed_ids,
                "full": af,
                "oos": ao,
                "div_mult": after_port["diversification_multiplier"],
                "weights": after_port["weights"],
                "factor_attribution": after_port["factor_attribution"],
            },
            "elapsed_sec": round(time.time() - t0, 2),
        }
    )

    out_path = Path(DATA_DIR) / "ai_research_report.json"
    out_path.write_text(json.dumps(report_payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nSaved full AI research report -> {out_path} in {report_payload['elapsed_sec']}s")


if __name__ == "__main__":
    main()
