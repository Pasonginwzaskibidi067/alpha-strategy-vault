"""Continuous Auto-Sync Coordinator across all 13 Free Data & Research Sources."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import hashlib
from pathlib import Path
import threading
import time
from typing import Any, Callable, Optional

import backtester
from config import (
    BINANCE_CACHE_PATH,
    COMMODITIES_CACHE_PATH,
    CORE_UNIVERSE,
    ECB_FX_CACHE_PATH,
    ETF_PROXIES_CACHE_PATH,
    EXNESS_CFD_CACHE_PATH,
    FRED_CACHE_PATH,
    KEN_FRENCH_CACHE_PATH,
    PAPER_SOURCES,
    PRICE_CACHE_PATH,
    SEC_FUNDAMENTALS_CACHE_PATH,
    STOCKS_11SECTOR_CACHE_PATH,
    STOCKS_CACHE_PATH,
    USDTHB_CACHE_PATH,
)
import database as db
import sec_fundamentals
from data_loader import (
    get_11sector_stock_prices,
    get_commodity_prices,
    get_etf_proxy_prices,
    get_exness_cfd_prices,
    get_live_usdthb_rate,
    get_prices,
    get_single_stock_prices,
)
from external_feeds import (
    get_binance_crypto,
    get_ecb_fx,
    get_feed_statuses,
    get_fred_macro,
    get_ken_french_factors,
    get_macro_telemetry,
)
from metrics import sanitize_json
from paper_harvester import harvest_continuous_batch
import webhook_alerts

_SYNC_LOCK = threading.Lock()
_STATE_LOCK = threading.Lock()
_POST_SYNC_CALLBACKS: list[Callable[[], None]] = []

_RUNTIME_STATE: dict[str, Any] = {
    "is_syncing": False,
    "stage": "idle",
    "stage_th": "พร้อมทำงาน • Auto-Sync เปิดอยู่",
    "started_at": None,
    "last_error": None,
    "last_result": None,
}

_ALL_FEED_CACHES: list[tuple[str, Path]] = [
    ("prices", PRICE_CACHE_PATH),
    ("fred", FRED_CACHE_PATH),
    ("ken_french", KEN_FRENCH_CACHE_PATH),
    ("binance", BINANCE_CACHE_PATH),
    ("ecb", ECB_FX_CACHE_PATH),
    ("exness_cfd", EXNESS_CFD_CACHE_PATH),
    ("commodities", COMMODITIES_CACHE_PATH),
    ("stocks", STOCKS_CACHE_PATH),
    ("stocks_11sector", STOCKS_11SECTOR_CACHE_PATH),
    ("etf_proxies", ETF_PROXIES_CACHE_PATH),
    ("usdthb", USDTHB_CACHE_PATH),
    ("sec_edgar_fundamentals", SEC_FUNDAMENTALS_CACHE_PATH),
]

_BACKTEST_FEED_NAMES = {"prices", "fred", "ken_french", "exness_cfd", "commodities", "stocks", "stocks_11sector", "etf_proxies", "sec_edgar_fundamentals"}


def register_post_sync_callback(fn: Callable[[], None]) -> None:
    """Register an in-process cache invalidation hook run whenever data or backtests refresh."""
    if fn not in _POST_SYNC_CALLBACKS:
        _POST_SYNC_CALLBACKS.append(fn)


def _notify_post_sync() -> None:
    for fn in list(_POST_SYNC_CALLBACKS):
        try:
            fn()
        except Exception:
            pass


def _set_runtime(
    *,
    is_syncing: Optional[bool] = None,
    stage: Optional[str] = None,
    stage_th: Optional[str] = None,
    started_at: Optional[str] = None,
    clear_started_at: bool = False,
    last_error: Optional[str] = None,
    clear_error: bool = False,
    last_result: Optional[dict[str, Any]] = None,
) -> None:
    with _STATE_LOCK:
        if is_syncing is not None:
            _RUNTIME_STATE["is_syncing"] = bool(is_syncing)
        if stage is not None:
            _RUNTIME_STATE["stage"] = stage
        if stage_th is not None:
            _RUNTIME_STATE["stage_th"] = stage_th
        if clear_started_at:
            _RUNTIME_STATE["started_at"] = None
        elif started_at is not None:
            _RUNTIME_STATE["started_at"] = started_at
        if clear_error:
            _RUNTIME_STATE["last_error"] = None
        elif last_error is not None:
            _RUNTIME_STATE["last_error"] = last_error
        if last_result is not None:
            _RUNTIME_STATE["last_result"] = last_result


def bump_data_version(mark_backtest: bool = False) -> int:
    """Atomically increment data_version in SQLite, invalidate caches, and return new version."""
    settings = db.get_sync_settings()
    new_ver = int(settings.get("data_version") or 1) + 1
    patch: dict[str, Any] = {"data_version": new_ver}
    if mark_backtest:
        patch["last_backtest_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
        _, bt_fp = compute_data_fingerprints()
        patch["last_backtest_fingerprint"] = bt_fp
    db.save_sync_settings(patch)
    _notify_post_sync()
    return new_ver


def _tail_digest(path: Path) -> str:
    """Read file byte size + last 2 lines in O(1) to fingerprint market/macro CSVs cleanly."""
    if not path.exists():
        return "missing"
    try:
        size = path.stat().st_size
        with path.open("rb") as fh:
            if size > 512:
                fh.seek(-512, 2)
            tail_bytes = fh.read()
        lines = [ln.strip() for ln in tail_bytes.decode("utf-8", errors="ignore").splitlines() if ln.strip()]
        tail_str = "|".join(lines[-2:]) if lines else ""
        return f"{size}:{tail_str}"
    except Exception:
        return "err"


def compute_data_fingerprints() -> tuple[str, str]:
    """Return (all_feeds_fingerprint, backtest_feeds_fingerprint) as 16-char SHA-256 hex digests."""
    custom_uses_crypto = False
    try:
        for c in db.list_custom_strategies():
            if any(str(t).upper().startswith("CRYPTO:") or str(t).upper() == "BTCUSD" for t in c.get("tickers", [])):
                custom_uses_crypto = True
                break
    except Exception:
        pass

    h_all = hashlib.sha256()
    h_bt = hashlib.sha256()
    for name, path in _ALL_FEED_CACHES:
        token = f"{name}={_tail_digest(path)};".encode("utf-8")
        h_all.update(token)
        if name in _BACKTEST_FEED_NAMES or (name == "binance" and custom_uses_crypto):
            h_bt.update(token)
    return h_all.hexdigest()[:16], h_bt.hexdigest()[:16]


def run_full_sync(
    sync_type: str = "manual",
    refresh_market: bool = True,
    harvest_papers: Optional[bool] = None,
    rerun_backtests: Optional[bool] = None,
    force_refresh_market: bool = True,
) -> dict[str, Any]:
    """Pull latest market/macro/factor/crypto feeds in parallel + harvest OA papers + smart auto-backtest."""
    with _SYNC_LOCK:
        t0 = time.time()
        started_iso = datetime.now(timezone.utc).isoformat(timespec="seconds")
        settings = db.get_sync_settings()
        enabled_data = set(settings.get("enabled_data_sources", []))
        enabled_papers = list(settings.get("enabled_paper_sources", []))

        do_harvest = bool(settings.get("auto_harvest_papers", True)) if harvest_papers is None else bool(harvest_papers)
        all_fp_before, bt_fp_before = compute_data_fingerprints()

        _set_runtime(
            is_syncing=True,
            stage="refreshing_feeds" if refresh_market else "harvesting_papers",
            stage_th="กำลังอัปเดตข้อมูลตลาด มหภาค 10 แหล่ง และอัตราแลกเปลี่ยน USD/THB..." if refresh_market else "กำลังซิงค์ข้อมูล...",
            started_at=started_iso,
            clear_error=True,
        )

        feed_results: dict[str, str] = {}
        try:
            if refresh_market:
                http_tasks: dict[str, Callable[[], Any]] = {}
                if "fred" in enabled_data:
                    http_tasks["fred"] = lambda: get_fred_macro(force_refresh=force_refresh_market)
                if "ken_french" in enabled_data:
                    http_tasks["ken_french"] = lambda: get_ken_french_factors(force_refresh=force_refresh_market)
                if "binance" in enabled_data:
                    http_tasks["binance"] = lambda: get_binance_crypto(force_refresh=force_refresh_market)
                if "ecb" in enabled_data:
                    http_tasks["ecb"] = lambda: get_ecb_fx(force_refresh=force_refresh_market)

                yahoo_steps: list[tuple[str, Callable[[], Any]]] = []
                if "yfinance" in enabled_data:
                    yahoo_steps.append(("yfinance", lambda: get_prices(CORE_UNIVERSE, force_refresh=force_refresh_market)))
                if "exness_cfd" in enabled_data or "yfinance" in enabled_data:
                    yahoo_steps.append(("exness_cfd", lambda: get_exness_cfd_prices(force_refresh=force_refresh_market)))
                    def _sync_mt5_ohlc() -> Any:
                        import exness_mt5_bots
                        return exness_mt5_bots.get_exness_ohlc(force_refresh=force_refresh_market)
                    yahoo_steps.append(("exness_mt5_ohlc", _sync_mt5_ohlc))
                if "commodities_feed" in enabled_data or "yfinance" in enabled_data:
                    yahoo_steps.append(("commodities_feed", lambda: get_commodity_prices(force_refresh=force_refresh_market)))
                if "single_stocks_feed" in enabled_data or "yfinance" in enabled_data:
                    yahoo_steps.append(("single_stocks_feed", lambda: get_single_stock_prices(force_refresh=force_refresh_market)))
                if (
                    "stocks_11sector_feed" in enabled_data
                    or "single_stocks_feed" in enabled_data
                    or "yfinance" in enabled_data
                ):
                    yahoo_steps.append(("stocks_11sector_feed", lambda: get_11sector_stock_prices(force_refresh=force_refresh_market)))
                if "etf_proxies_feed" in enabled_data or "yfinance" in enabled_data:
                    yahoo_steps.append(("etf_proxies_feed", lambda: get_etf_proxy_prices(force_refresh=force_refresh_market)))
                if "yfinance" in enabled_data or "ecb" in enabled_data:
                    yahoo_steps.append(("usdthb_fx", lambda: get_live_usdthb_rate(force_refresh=force_refresh_market)))
                    def _sync_usdthb_hist() -> Any:
                        import crisis_and_thai_lab
                        return crisis_and_thai_lab.get_usdthb_history_df(force_refresh=force_refresh_market)
                    yahoo_steps.append(("usdthb_history", _sync_usdthb_hist))
                    def _sync_vix_term() -> Any:
                        import event_risk_guard
                        return event_risk_guard._get_vix_term_df(force_refresh=force_refresh_market)
                    yahoo_steps.append(("vix_term", _sync_vix_term))
                if (
                    "sec_edgar_fundamentals" in enabled_data
                    or "stocks_11sector_feed" in enabled_data
                    or "yfinance" in enabled_data
                ):
                    def _sync_unadj_11sec() -> Any:
                        return sec_fundamentals.fetch_unadj_close_and_splits(force_refresh=force_refresh_market)
                    yahoo_steps.append(("unadj_11sec", _sync_unadj_11sec))
                    http_tasks["sec_edgar_fundamentals"] = lambda: sec_fundamentals.fetch_sec_fundamentals(force_refresh=False)

                def _run_yahoo_group() -> dict[str, str]:
                    out: dict[str, str] = {}
                    for yname, yfn in yahoo_steps:
                        try:
                            yfn()
                            out[yname] = "ok"
                        except Exception as exc:
                            out[yname] = f"err:{exc}"
                    return out

                with ThreadPoolExecutor(max_workers=5) as pool:
                    http_futs = {name: pool.submit(fn) for name, fn in http_tasks.items()}
                    yf_fut = pool.submit(_run_yahoo_group) if yahoo_steps else None
                    for name, fut in http_futs.items():
                        try:
                            fut.result(timeout=180 if name == "sec_edgar_fundamentals" else 45)
                            feed_results[name] = "ok"
                        except Exception as exc:
                            feed_results[name] = f"err:{exc}"
                    if yf_fut is not None:
                        try:
                            feed_results.update(yf_fut.result(timeout=120))
                        except Exception as exc:
                            for yname, _ in yahoo_steps:
                                feed_results.setdefault(yname, f"err:{exc}")

            paper_summary = {
                "fetched": 0,
                "added": 0,
                "total": db.get_discovered_paper_stats()["total"],
                "by_source": {},
            }
            if do_harvest:
                _set_runtime(
                    stage="harvesting_papers",
                    stage_th="กำลังเก็บงานวิจัยเปิดฟรีจาก 5 แหล่ง...",
                )
                try:
                    paper_summary = harvest_continuous_batch(enabled_sources=enabled_papers)
                except Exception as exc:
                    feed_results["paper_harvester"] = f"err:{exc}"

            all_fp_after, bt_fp_after = compute_data_fingerprints()
            data_changed = (all_fp_after != all_fp_before) or (
                all_fp_after != settings.get("last_data_fingerprint")
            )
            bt_data_changed = (
                (bt_fp_after != bt_fp_before)
                or (bt_fp_after != settings.get("last_backtest_fingerprint"))
                or (not settings.get("last_backtest_at"))
            )

            if rerun_backtests is True:
                should_rerun_bt = True
            elif rerun_backtests is False:
                should_rerun_bt = False
            else:
                should_rerun_bt = bool(settings.get("auto_rerun_backtests", True)) and bt_data_changed

            if should_rerun_bt:
                _set_runtime(
                    stage="running_backtests",
                    stage_th="กำลังคำนวณ Python Backtest ครบทุกกลยุทธ์อัตโนมัติ...",
                )
                backtester.run_all_backtests(force_refresh_data=False)

            duration = round(time.time() - t0, 2)
            now_iso = datetime.now(timezone.utc).isoformat(timespec="seconds")
            new_ver = int(settings.get("data_version") or 1) + 1
            settings_patch: dict[str, Any] = {
                "last_sync_at": now_iso,
                "last_data_fingerprint": all_fp_after,
                "data_version": new_ver,
            }
            if should_rerun_bt:
                settings_patch["last_backtest_at"] = now_iso
                settings_patch["last_backtest_fingerprint"] = bt_fp_after
            db.save_sync_settings(settings_patch)

            sources_summary = {
                "feeds": feed_results,
                "papers": paper_summary.get("by_source", {}),
                "backtests_rerun": should_rerun_bt,
                "data_changed": data_changed,
                "data_version": new_ver,
            }
            db.record_sync_log(
                sync_type=sync_type,
                status="success",
                added_papers=int(paper_summary.get("added", 0)),
                total_papers=int(paper_summary.get("total", 0)),
                sources_summary=sources_summary,
                duration_sec=duration,
            )

            _notify_post_sync()

            alert_summary: dict[str, Any] = {"dispatched_count": 0, "ok": True}
            try:
                alert_cfg = db.get_alert_settings()
                eff_cfg = webhook_alerts.resolve_effective_settings(alert_cfg)
                if eff_cfg.get("enabled") and (
                    (eff_cfg.get("telegram_bot_token") and eff_cfg.get("telegram_chat_id"))
                    or eff_cfg.get("discord_webhook_url")
                ):
                    import market_pulse as _mp_mod
                    mp_quick = _mp_mod.build_market_pulse_snapshot(include_news=False)
                    alert_summary = webhook_alerts.evaluate_and_dispatch_alerts(
                        auto_sync_status=get_auto_sync_status(),
                        feed_statuses=get_feed_statuses(),
                        market_pulse=mp_quick,
                        portfolio_dd_pct=None,
                        settings=alert_cfg,
                        save_settings_fn=db.save_alert_settings,
                        record_history_fn=db.record_alert_history,
                    )
            except Exception as _al_exc:
                alert_summary = {"error": str(_al_exc), "dispatched_count": 0}

            result = sanitize_json(
                {
                    "sync_type": sync_type,
                    "duration_sec": duration,
                    "last_sync_at": now_iso,
                    "data_version": new_ver,
                    "data_changed": data_changed,
                    "backtests_rerun": should_rerun_bt,
                    "feeds": feed_results,
                    "papers": paper_summary,
                    "alerts": {"dispatched_count": alert_summary.get("dispatched_count", 0), "ok": alert_summary.get("ok", True)},
                }
            )
            _set_runtime(last_result=result)
            return result
        except Exception as exc:
            _set_runtime(last_error=str(exc))
            raise
        finally:
            cur_enabled = bool(db.get_sync_settings().get("enabled", True))
            _set_runtime(
                is_syncing=False,
                stage="idle",
                stage_th="พร้อมทำงาน • Auto-Sync เปิดอยู่" if cur_enabled else "หยุดชั่วคราว • Auto-Sync ปิดอยู่",
                clear_started_at=True,
            )


def get_auto_sync_status() -> dict[str, Any]:
    """Return lightweight live Auto-Sync status, countdown, data_version, and feed summary."""
    settings = db.get_sync_settings()
    enabled = bool(settings.get("enabled", True))
    interval_hours = max(float(settings.get("interval_hours", 1.0)), 0.25)
    last_iso = settings.get("last_sync_at")

    next_sync_at: Optional[str] = None
    next_sync_in_sec: Optional[int] = None
    if enabled:
        if not last_iso:
            next_sync_in_sec = 0
            next_sync_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
        else:
            try:
                last_dt = datetime.fromisoformat(last_iso)
                if last_dt.tzinfo is None:
                    last_dt = last_dt.replace(tzinfo=timezone.utc)
                target_dt = last_dt + timedelta(seconds=interval_hours * 3600.0)
                rem = int(round((target_dt - datetime.now(timezone.utc)).total_seconds()))
                next_sync_in_sec = max(0, rem)
                next_sync_at = target_dt.isoformat(timespec="seconds")
            except Exception:
                next_sync_in_sec = 0

    statuses = get_feed_statuses()
    online_cnt = sum(1 for s in statuses if s.get("status") == "online")
    latest_dates = [s.get("end_date") for s in statuses if s.get("end_date")]
    latest_market_date = max(latest_dates) if latest_dates else None
    paper_stats = db.get_discovered_paper_stats()

    with _STATE_LOCK:
        rt = dict(_RUNTIME_STATE)

    idle_msg = "พร้อมทำงาน • Auto-Sync เปิดอยู่" if enabled else "หยุดชั่วคราว • Auto-Sync ปิดอยู่"
    return sanitize_json(
        {
            "enabled": enabled,
            "interval_hours": interval_hours,
            "auto_rerun_backtests": bool(settings.get("auto_rerun_backtests", True)),
            "auto_harvest_papers": bool(settings.get("auto_harvest_papers", True)),
            "is_syncing": bool(rt["is_syncing"]),
            "stage": rt["stage"],
            "stage_th": rt["stage_th"] if rt["is_syncing"] else idle_msg,
            "started_at": rt["started_at"],
            "last_error": rt["last_error"],
            "last_sync_at": last_iso,
            "last_backtest_at": settings.get("last_backtest_at"),
            "next_sync_at": next_sync_at,
            "next_sync_in_sec": next_sync_in_sec,
            "data_version": int(settings.get("data_version") or 1),
            "feeds_online_count": online_cnt,
            "feeds_total_count": len(statuses),
            "latest_market_date": latest_market_date,
            "catalog_papers_total": int(paper_stats.get("total", 0)),
            "last_result": rt["last_result"],
        }
    )


def ensure_initial_feeds_and_catalog() -> None:
    """Populate external feeds and discovered_papers on first boot if missing."""
    db.init_db()
    statuses = {s["id"]: s["status"] for s in get_feed_statuses()}
    stats = db.get_discovered_paper_stats()

    need_market = any(
        statuses.get(k) != "online"
        for k in ["fred", "ken_french", "binance", "ecb", "exness_cfd", "commodities_feed", "single_stocks_feed", "stocks_11sector_feed", "etf_proxies_feed", "sec_edgar_fundamentals"]
    )
    need_papers = stats["total"] == 0

    if not USDTHB_CACHE_PATH.exists():
        get_live_usdthb_rate(force_refresh=False)

    if need_market or need_papers:
        run_full_sync(
            sync_type="initial_boot",
            refresh_market=need_market,
            harvest_papers=need_papers,
            rerun_backtests=False,
            force_refresh_market=False,
        )


def get_sources_overview() -> dict[str, Any]:
    return sanitize_json(
        {
            "paper_sources": PAPER_SOURCES,
            "data_sources": get_feed_statuses(),
            "telemetry": get_macro_telemetry(),
            "sync_settings": db.get_sync_settings(),
            "sync_logs": db.list_sync_logs(limit=12),
            "catalog_stats": db.get_discovered_paper_stats(),
            "auto_sync_status": get_auto_sync_status(),
        }
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="AlphaVault Auto-Sync CLI")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--once", action="store_true", help="Run one full sync pass cleanly and exit")
    group.add_argument("--daemon", action="store_true", help="Run continuous background sync loop")
    parser.add_argument("--force-backtest", action="store_true", help="Force re-running all backtests")
    parser.add_argument("--interval-hours", type=float, default=1.0, help="Daemon sleep interval in hours")
    args = parser.parse_args()

    db.init_db()
    if args.once:
        res = run_full_sync(
            sync_type="cli_once",
            refresh_market=True,
            harvest_papers=None,
            rerun_backtests=True if args.force_backtest else None,
            force_refresh_market=True,
        )
        print(
            f"[AlphaVault Auto-Sync CLI] Done in {res['duration_sec']}s | "
            f"data_v={res['data_version']} | bt_rerun={res['backtests_rerun']} | "
            f"papers=+{res['papers'].get('added', 0)} | feeds={res['feeds']}"
        )
        return

    sleep_sec = max(float(args.interval_hours) * 3600.0, 900.0)
    print(f"[AlphaVault Auto-Sync Daemon] Started (interval={args.interval_hours}h)")
    while True:
        try:
            res = run_full_sync(
                sync_type="cli_daemon",
                refresh_market=True,
                harvest_papers=None,
                rerun_backtests=True if args.force_backtest else None,
                force_refresh_market=True,
            )
            print(
                f"[AlphaVault Auto-Sync Daemon] Synced in {res['duration_sec']}s | "
                f"data_v={res['data_version']} | bt_rerun={res['backtests_rerun']}"
            )
        except Exception as exc:
            print(f"[AlphaVault Auto-Sync Daemon] Error: {exc}")
        time.sleep(sleep_sec)


if __name__ == "__main__":
    main()
