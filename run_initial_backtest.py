"""CLI script to sync all 10 free sources, run all built-in Python backtests + Quant Factory firewall/decay, and populate SQLite."""

import time

import database as db
from backtester import run_all_backtests
from config import DEFAULT_COST_BPS, DEFAULT_EVAL_START
from data_loader import get_data_info
from strategies import STRATEGIES
import sync_manager


def main() -> None:
    t0 = time.time()
    n_builtin = len(STRATEGIES)
    print(f"=== AlphaVault Quant Lab: Syncing Free Sources & Running {n_builtin} Python Backtests + Firewall/Decay ===")
    sync_summary = sync_manager.run_full_sync(
        sync_type="cli_init",
        refresh_market=True,
        harvest_papers=True,
        rerun_backtests=False,
        force_refresh_market=False,
    )
    print(
        f"External Sync ({sync_summary['duration_sec']}s) | Feeds: {sync_summary['feeds']} "
        f"| Catalog Papers: {sync_summary['papers']['total']} (+{sync_summary['papers']['added']} new)"
    )

    summary = run_all_backtests(
        cost_bps=DEFAULT_COST_BPS,
        eval_start=DEFAULT_EVAL_START,
        force_refresh_data=False,
    )
    info = get_data_info()
    print(
        f"Yahoo Universe: {info['rows']} bars | {info['start_date']} -> {info['end_date']} "
        f"| {len(info['tickers'])} tickers"
    )
    crit = summary["criteria"]
    print(
        f"Criteria Gate: Sharpe >= {crit['min_sharpe']}, OOS Sharpe >= {crit['min_oos_sharpe']}, "
        f"MaxDD >= {crit['max_drawdown_pct']}%, CAGR >= {crit['min_cagr_pct']}%, Calmar >= {crit['min_calmar']}"
    )
    print("-" * 130)
    print(
        f"{'ID':<20} {'Branch':<22} {'CAGR%':>7} {'Sharpe':>7} {'OOS_Sh':>7} "
        f"{'MaxDD%':>8} {'Calmar':>7} {'DSR':>6} {'DD95%':>7} {'Gov':<6} {'Score':>5} {'Status'}"
    )
    print("-" * 130)
    for row in summary["results"]:
        sid = row["strategy_id"]
        branch = STRATEGIES[sid]["branch_id"] if sid in STRATEGIES else "custom"
        status = "PASS" if row["passed"] else "FAIL"
        dsr_val = row.get("dsr")
        dd95_val = row.get("dd_95_pct")
        dsr_s = f"{dsr_val:6.2f}" if dsr_val is not None else "   -  "
        dd95_s = f"{dd95_val:7.1f}" if dd95_val is not None else "    -  "
        gov_s = str(row.get("decay_tier") or "GREEN")
        print(
            f"{sid:<20} {branch:<22} {row['cagr_pct']:>7.2f} {row['sharpe']:>7.2f} "
            f"{row['oos_sharpe']:>7.2f} {row['max_drawdown_pct']:>8.2f} {row['calmar']:>7.2f} "
            f"{dsr_s} {dd95_s} {gov_s:<6} {row['score']}/5   {status}"
        )
    print("-" * 130)
    trial_stats = db.get_trial_stats()
    print(
        f"Completed {summary['total']} strategies in {time.time() - t0:.2f}s | "
        f"PASSED: {summary['passed']} | FAILED: {summary['failed']} | "
        f"Trial Ledger Total: {trial_stats['total_trials']}"
    )


if __name__ == "__main__":
    main()
