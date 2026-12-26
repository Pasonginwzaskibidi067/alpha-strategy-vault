"""Pure-Stdlib Webhook Alert Engine (Telegram Bot API & Discord Webhooks).

Monitors:
1. Stale data feeds (age > stale_feed_hours or offline/error status)
2. Portfolio drawdown approaching or breaching configured max_dd_alert_pct
3. Macro / Market Regime shifts (prev_regime_id != current_regime_id)

Zero third-party dependencies so it works identically on Local, GitHub Actions, and Vercel.
"""

from __future__ import annotations

from datetime import datetime, timezone
import json
import os
from typing import Any, Callable, Optional
import urllib.error
import urllib.request

DEFAULT_ALERT_SETTINGS: dict[str, Any] = {
    "enabled": False,
    "telegram_bot_token": "",
    "telegram_chat_id": "",
    "discord_webhook_url": "",
    "stale_feed_hours": 36,
    "max_dd_alert_pct": -10.0,
    "notify_on_regime_shift": True,
    "notify_on_feed_stale": True,
    "notify_on_dd_breach": True,
    "cooldown_minutes": 180,
    "last_regime_id": "",
    "last_alerts_sent": {},
}

_TIMEOUT_SEC = 10


def mask_secret(value: str) -> str:
    """Return a masked preview of a token or webhook URL without exposing secrets."""
    s = str(value or "").strip()
    if not s:
        return ""
    if len(s) <= 8:
        return "••••"
    return f"••••{s[-4:]}"


def merge_with_defaults(raw: Optional[dict[str, Any]]) -> dict[str, Any]:
    out = dict(DEFAULT_ALERT_SETTINGS)
    if isinstance(raw, dict):
        for k, v in raw.items():
            if k in out:
                out[k] = v
    out["enabled"] = bool(out.get("enabled", False))
    out["notify_on_regime_shift"] = bool(out.get("notify_on_regime_shift", True))
    out["notify_on_feed_stale"] = bool(out.get("notify_on_feed_stale", True))
    out["notify_on_dd_breach"] = bool(out.get("notify_on_dd_breach", True))
    out["stale_feed_hours"] = max(1, min(int(out.get("stale_feed_hours") or 36), 336))
    dd_raw = float(out.get("max_dd_alert_pct") if out.get("max_dd_alert_pct") is not None else -10.0)
    out["max_dd_alert_pct"] = -abs(dd_raw) if abs(dd_raw) >= 0.5 else -10.0
    out["cooldown_minutes"] = max(5, min(int(out.get("cooldown_minutes") or 180), 10080))
    if not isinstance(out.get("last_alerts_sent"), dict):
        out["last_alerts_sent"] = {}
    return out


def resolve_effective_settings(db_settings: Optional[dict[str, Any]] = None) -> dict[str, Any]:
    """Merge DB settings with optional environment variables (used by GitHub Actions)."""
    s = merge_with_defaults(db_settings)
    env_tg_tok = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    env_tg_chat = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    env_disc = os.environ.get("DISCORD_WEBHOOK_URL", "").strip()
    if not s["telegram_bot_token"] and env_tg_tok:
        s["telegram_bot_token"] = env_tg_tok
    if not s["telegram_chat_id"] and env_tg_chat:
        s["telegram_chat_id"] = env_tg_chat
    if not s["discord_webhook_url"] and env_disc:
        s["discord_webhook_url"] = env_disc
    if (env_tg_tok and env_tg_chat) or env_disc:
        if db_settings is None or "enabled" not in db_settings:
            s["enabled"] = True
    return s


def sanitize_settings_for_ui(raw_settings: Optional[dict[str, Any]]) -> dict[str, Any]:
    """Return UI-safe settings payload without exposing raw tokens or webhook URLs."""
    raw = merge_with_defaults(raw_settings)
    eff = resolve_effective_settings(raw_settings)
    env_tg = bool(os.environ.get("TELEGRAM_BOT_TOKEN", "").strip() and os.environ.get("TELEGRAM_CHAT_ID", "").strip())
    env_disc = bool(os.environ.get("DISCORD_WEBHOOK_URL", "").strip())
    return {
        "enabled": raw["enabled"],
        "telegram_configured": bool(eff["telegram_bot_token"] and eff["telegram_chat_id"]),
        "telegram_token_masked": mask_secret(eff["telegram_bot_token"]),
        "telegram_chat_id": eff["telegram_chat_id"],
        "discord_configured": bool(eff["discord_webhook_url"]),
        "discord_webhook_masked": mask_secret(eff["discord_webhook_url"]),
        "env_telegram_active": env_tg and not bool(raw["telegram_bot_token"]),
        "env_discord_active": env_disc and not bool(raw["discord_webhook_url"]),
        "stale_feed_hours": raw["stale_feed_hours"],
        "max_dd_alert_pct": raw["max_dd_alert_pct"],
        "notify_on_regime_shift": raw["notify_on_regime_shift"],
        "notify_on_feed_stale": raw["notify_on_feed_stale"],
        "notify_on_dd_breach": raw["notify_on_dd_breach"],
        "cooldown_minutes": raw["cooldown_minutes"],
        "last_regime_id": raw["last_regime_id"],
    }


def _parse_iso_dt(value: Any) -> Optional[datetime]:
    txt = str(value or "").strip()
    if not txt:
        return None
    try:
        dt = datetime.fromisoformat(txt.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except Exception:
        return None


def evaluate_system_alerts(
    *,
    auto_sync_status: Optional[dict[str, Any]] = None,
    feed_statuses: Optional[list[dict[str, Any]]] = None,
    market_pulse: Optional[dict[str, Any]] = None,
    portfolio_dd_pct: Optional[float] = None,
    settings: Optional[dict[str, Any]] = None,
    now_utc: Optional[datetime] = None,
) -> dict[str, Any]:
    """Evaluate stale feeds, drawdown limit proximity/breach, and regime shifts."""
    now = now_utc or datetime.now(timezone.utc)
    s = resolve_effective_settings(settings)
    stale_hours = float(s["stale_feed_hours"])
    max_dd = float(s["max_dd_alert_pct"])  # negative e.g. -10.0

    alerts: list[dict[str, Any]] = []

    # 1. Stale / offline data feeds check
    if s["notify_on_feed_stale"]:
        feeds = list(feed_statuses or [])
        stale_list: list[str] = []
        offline_list: list[str] = []
        for f in feeds:
            fid = str(f.get("id") or f.get("name") or "feed")
            st = str(f.get("status") or "").lower()
            if st and st != "online":
                offline_list.append(f"{fid} ({st})")
                continue
            upd_dt = _parse_iso_dt(f.get("updated_at"))
            if upd_dt is not None:
                age_h = (now - upd_dt).total_seconds() / 3600.0
                if age_h > stale_hours:
                    stale_list.append(f"{fid} ({age_h:.0f}h ago)")

        if offline_list:
            alerts.append(
                {
                    "key": "feed_offline",
                    "type": "FEED_STALE",
                    "severity": "CRITICAL",
                    "title": f"Data Feed Offline ({len(offline_list)})",
                    "message_th": f"พบแหล่งข้อมูลไม่พร้อมใช้งาน: {', '.join(offline_list[:5])}",
                }
            )
        elif stale_list:
            alerts.append(
                {
                    "key": "feed_stale",
                    "type": "FEED_STALE",
                    "severity": "WARNING",
                    "title": f"Data Feed ค้างเกิน {int(stale_hours)} ชม. ({len(stale_list)})",
                    "message_th": f"ฟีดไม่ได้ซิงค์เกินกำหนด {int(stale_hours)} ชม.: {', '.join(stale_list[:5])}",
                }
            )

        sync_dt = _parse_iso_dt((auto_sync_status or {}).get("last_sync_at"))
        if sync_dt is not None:
            sync_age_h = (now - sync_dt).total_seconds() / 3600.0
            if sync_age_h > stale_hours:
                alerts.append(
                    {
                        "key": "auto_sync_stale",
                        "type": "FEED_STALE",
                        "severity": "WARNING",
                        "title": f"Auto-Sync ค้าง {sync_age_h:.1f} ชม.",
                        "message_th": f"ระบบ Auto-Sync อัปเดตล่าสุดเมื่อ {sync_dt.strftime('%Y-%m-%d %H:%M UTC')} (เกิน {int(stale_hours)} ชม.)",
                    }
                )

    # 2. Portfolio drawdown approaching / breaching limit
    if s["notify_on_dd_breach"] and portfolio_dd_pct is not None:
        dd_val = float(portfolio_dd_pct)
        warn_level = 0.80 * max_dd  # e.g. -8.0% when limit is -10.0%
        if dd_val <= max_dd:
            alerts.append(
                {
                    "key": "dd_breach",
                    "type": "DRAWDOWN",
                    "severity": "CRITICAL",
                    "title": f"Portfolio Drawdown ทะลุลิมิต ({dd_val:.2f}%)",
                    "message_th": f"Drawdown ปัจจุบันอยู่ที่ {dd_val:.2f}% ทะลุเกณฑ์ที่ตั้งไว้ {max_dd:.1f}% — แนะนำลด Risk Multiplier หรือพักเพิ่ม Risk",
                }
            )
        elif dd_val <= warn_level:
            alerts.append(
                {
                    "key": "dd_approaching",
                    "type": "DRAWDOWN",
                    "severity": "WARNING",
                    "title": f"Drawdown เข้าใกล้ลิมิต ({dd_val:.2f}%)",
                    "message_th": f"Drawdown ปัจจุบัน {dd_val:.2f}% (เกิน 80% ของขีดจำกัด {max_dd:.1f}%) — เฝ้าระวัง Circuit Breaker",
                }
            )

    # 3. Regime shift detection
    mp = market_pulse or {}
    reg_alloc = mp.get("regime_allocation") or {}
    macro_reg = mp.get("macro_regime") or {}
    cur_regime = str(reg_alloc.get("current_regime_id") or macro_reg.get("regime_id") or "").strip()
    cur_label = str(reg_alloc.get("current_regime_label") or macro_reg.get("regime_label") or cur_regime)
    prev_regime = str(s.get("last_regime_id") or "").strip()

    if s["notify_on_regime_shift"] and cur_regime and prev_regime and cur_regime != prev_regime:
        alerts.append(
            {
                "key": f"regime_shift_{prev_regime}_to_{cur_regime}",
                "type": "REGIME_SHIFT",
                "severity": "INFO",
                "title": f"Regime Shift: {prev_regime} → {cur_regime}",
                "message_th": f"สภาวะตลาดเปลี่ยนจาก {prev_regime} เป็น {cur_label} ({cur_regime}) — ตรวจสอบ Target Weights ใหม่ในหน้า Market Pulse",
            }
        )

    return {
        "checked_at": now.isoformat(timespec="seconds"),
        "ok": len(alerts) == 0,
        "alert_count": len(alerts),
        "current_regime_id": cur_regime,
        "current_regime_label": cur_label,
        "previous_regime_id": prev_regime,
        "portfolio_dd_pct": round(float(portfolio_dd_pct), 2) if portfolio_dd_pct is not None else None,
        "alerts": alerts,
    }


def _format_alert_text(alert: dict[str, Any], header: str = "AlphaVault Quant Lab") -> str:
    sev = str(alert.get("severity") or "INFO").upper()
    icon = "🚨" if sev == "CRITICAL" else ("⚠️" if sev == "WARNING" else "🔄")
    return f"{icon} [{header}] {alert.get('title', 'Alert')}\n{alert.get('message_th', '')}"


def send_telegram_message(bot_token: str, chat_id: str, text: str) -> dict[str, Any]:
    token = str(bot_token or "").strip()
    cid = str(chat_id or "").strip()
    if not token or not cid:
        return {"ok": False, "channel": "telegram", "error": "Missing Telegram bot_token or chat_id"}
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    payload = json.dumps({"chat_id": cid, "text": text, "disable_web_page_preview": True}).encode("utf-8")
    req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=_TIMEOUT_SEC) as resp:
            code = getattr(resp, "status", 200)
            return {"ok": 200 <= int(code) < 300, "channel": "telegram", "status": int(code)}
    except urllib.error.HTTPError as exc:
        return {"ok": False, "channel": "telegram", "error": f"HTTP {exc.code}"}
    except Exception as exc:
        return {"ok": False, "channel": "telegram", "error": str(exc)}


def send_discord_message(webhook_url: str, text: str) -> dict[str, Any]:
    url = str(webhook_url or "").strip()
    if not url or not (url.startswith("https://discord.com/api/webhooks/") or url.startswith("https://discordapp.com/api/webhooks/") or url.startswith("https://canary.discord.com/api/webhooks/") or url.startswith("https://ptb.discord.com/api/webhooks/")):
        return {"ok": False, "channel": "discord", "error": "Invalid Discord webhook URL (must start with https://discord.com/api/webhooks/)"}
    payload = json.dumps({"content": text, "username": "AlphaVault Quant Lab"}).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=payload,
        headers={"Content-Type": "application/json", "User-Agent": "AlphaVaultQuantLab/1.4"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=_TIMEOUT_SEC) as resp:
            code = getattr(resp, "status", 204)
            return {"ok": 200 <= int(code) < 300, "channel": "discord", "status": int(code)}
    except urllib.error.HTTPError as exc:
        return {"ok": False, "channel": "discord", "error": f"HTTP {exc.code}"}
    except Exception as exc:
        return {"ok": False, "channel": "discord", "error": str(exc)}


def dispatch_test_alert(settings: Optional[dict[str, Any]] = None, custom_text: str = "") -> dict[str, Any]:
    """Send a test notification to every configured Telegram/Discord channel."""
    s = resolve_effective_settings(settings)
    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    text = custom_text.strip() or (
        f"✅ [AlphaVault Quant Lab] ทดสอบการแจ้งเตือน Webhook สำเร็จ\n"
        f"เวลา: {now_str}\n"
        f"กฎเฝ้าระวัง: Feed ค้าง > {s['stale_feed_hours']} ชม. • DD Limit {s['max_dd_alert_pct']:.1f}% • Regime Shift: {'ON' if s['notify_on_regime_shift'] else 'OFF'}"
    )
    results: list[dict[str, Any]] = []
    if s["telegram_bot_token"] and s["telegram_chat_id"]:
        results.append(send_telegram_message(s["telegram_bot_token"], s["telegram_chat_id"], text))
    if s["discord_webhook_url"]:
        results.append(send_discord_message(s["discord_webhook_url"], text))
    if not results:
        return {"sent": False, "error": "ยังไม่ได้ตั้งค่า Telegram Bot Token/Chat ID หรือ Discord Webhook URL", "results": []}
    return {"sent": any(r.get("ok") for r in results), "results": results, "message": text}


def evaluate_and_dispatch_alerts(
    *,
    auto_sync_status: Optional[dict[str, Any]] = None,
    feed_statuses: Optional[list[dict[str, Any]]] = None,
    market_pulse: Optional[dict[str, Any]] = None,
    portfolio_dd_pct: Optional[float] = None,
    settings: Optional[dict[str, Any]] = None,
    save_settings_fn: Optional[Callable[[dict[str, Any]], Any]] = None,
    record_history_fn: Optional[Callable[[dict[str, Any]], Any]] = None,
    force_send: bool = False,
) -> dict[str, Any]:
    """Evaluate alerts and dispatch to configured channels respecting cooldown windows."""
    s = resolve_effective_settings(settings)
    eval_res = evaluate_system_alerts(
        auto_sync_status=auto_sync_status,
        feed_statuses=feed_statuses,
        market_pulse=market_pulse,
        portfolio_dd_pct=portfolio_dd_pct,
        settings=s,
    )
    now = datetime.now(timezone.utc)
    cooldown_sec = float(s["cooldown_minutes"]) * 60.0
    last_sent = dict(s.get("last_alerts_sent") or {})
    has_channel = bool((s["telegram_bot_token"] and s["telegram_chat_id"]) or s["discord_webhook_url"])

    dispatched: list[dict[str, Any]] = []
    if (s["enabled"] or force_send) and has_channel and eval_res["alerts"]:
        for alert in eval_res["alerts"]:
            akey = str(alert["key"])
            prev_dt = _parse_iso_dt(last_sent.get(akey))
            if not force_send and prev_dt is not None and (now - prev_dt).total_seconds() < cooldown_sec:
                continue
            text = _format_alert_text(alert)
            ch_results: list[dict[str, Any]] = []
            if s["telegram_bot_token"] and s["telegram_chat_id"]:
                ch_results.append(send_telegram_message(s["telegram_bot_token"], s["telegram_chat_id"], text))
            if s["discord_webhook_url"]:
                ch_results.append(send_discord_message(s["discord_webhook_url"], text))
            sent_ok = any(r.get("ok") for r in ch_results)
            if sent_ok:
                last_sent[akey] = now.isoformat(timespec="seconds")
            rec = {
                "alert_type": alert["type"],
                "severity": alert["severity"],
                "channel": ",".join(r["channel"] for r in ch_results),
                "message": f"{alert['title']} | {alert['message_th']}",
                "status": "sent" if sent_ok else "failed",
            }
            dispatched.append({**rec, "results": ch_results})
            if record_history_fn is not None:
                try:
                    record_history_fn(rec)
                except Exception:
                    pass

    # Persist latest observed regime_id & cooldown timestamps
    if save_settings_fn is not None:
        patch: dict[str, Any] = {}
        cur_reg = eval_res.get("current_regime_id") or ""
        if cur_reg and cur_reg != s.get("last_regime_id"):
            patch["last_regime_id"] = cur_reg
        if dispatched:
            patch["last_alerts_sent"] = last_sent
        if patch:
            try:
                save_settings_fn(patch)
            except Exception:
                pass

    return {
        **eval_res,
        "enabled": bool(s["enabled"]),
        "channels_configured": has_channel,
        "dispatched_count": len(dispatched),
        "dispatched": dispatched,
    }


def dispatch_custom_brief(
    settings: Optional[dict[str, Any]],
    title: str,
    message_text: str,
    record_history_fn: Optional[Callable[[dict[str, Any]], Any]] = None,
) -> dict[str, Any]:
    """Send a Morning Brief or custom execution summary to configured Telegram/Discord webhooks."""
    s = resolve_effective_settings(settings)
    has_tg = bool(s["telegram_bot_token"] and s["telegram_chat_id"])
    has_dc = bool(s["discord_webhook_url"])
    if not has_tg and not has_dc:
        return {
            "dispatched": False,
            "channels": [],
            "reason": "ยังไม่ได้ตั้งค่า Telegram Bot หรือ Discord Webhook (ตั้งค่าได้ที่แท็บ Data Hub)",
        }
    body = f"{title}\n{message_text}".strip()
    results: list[dict[str, Any]] = []
    if has_tg:
        results.append(send_telegram_message(s["telegram_bot_token"], s["telegram_chat_id"], body))
    if has_dc:
        results.append(send_discord_message(s["discord_webhook_url"], body))
    ok = any(r.get("ok") for r in results)
    if record_history_fn is not None:
        try:
            record_history_fn(
                {
                    "alert_type": "MORNING_BRIEF",
                    "severity": "INFO",
                    "channel": ",".join(r["channel"] for r in results),
                    "message": f"{title} ({len(message_text)} chars)",
                    "status": "sent" if ok else "failed",
                }
            )
        except Exception:
            pass
    return {
        "dispatched": ok,
        "channels": results,
        "reason": "" if ok else "ส่งแจ้งเตือนไม่สำเร็จ กรุณาตรวจสอบ Token/Webhook URL",
    }


def build_weekly_digest(
    overview: Optional[dict[str, Any]] = None,
    market_pulse: Optional[dict[str, Any]] = None,
    event_risk: Optional[dict[str, Any]] = None,
    alpha_regen: Optional[dict[str, Any]] = None,
    intraday_funding: Optional[dict[str, Any]] = None,
    sources: Optional[dict[str, Any]] = None,
    as_of_date: str = "",
) -> dict[str, Any]:
    """Build structured Weekly Quant Digest & Rebalance Watchdog (100% pure stdlib)."""
    from datetime import timedelta

    now = datetime.now(timezone.utc)
    dt_label = as_of_date or now.strftime("%Y-%m-%d")

    # Compute next First-of-Month weekday rebalance date
    yr = now.year + (1 if now.month == 12 else 0)
    mo = 1 if now.month == 12 else now.month + 1
    nxt_fom = datetime(yr, mo, 1, tzinfo=timezone.utc)
    if nxt_fom.weekday() == 5:
        nxt_fom += timedelta(days=2)
    elif nxt_fom.weekday() == 6:
        nxt_fom += timedelta(days=1)
    days_to_rebal = max(0, (nxt_fom.date() - now.date()).days)
    rebal_alert = days_to_rebal <= 4

    ov_strats = (overview or {}).get("strategies") or []
    total_n = len(ov_strats)
    passed_list = [s for s in ov_strats if s.get("passed")]
    passed_n = len(passed_list)
    def _get_full(s: dict[str, Any]) -> dict[str, Any]:
        return s.get("full") or ((s.get("metrics") or {}).get("full")) or {}

    passed_sorted = sorted(
        passed_list,
        key=lambda s: float(_get_full(s).get("sharpe") or 0.0),
        reverse=True,
    )
    top5 = [
        {
            "id": str(s.get("id")),
            "name": str(s.get("name_en") or s.get("id"))[:36],
            "grade": str(s.get("grade") or "-"),
            "cagr_pct": round(float(_get_full(s).get("cagr_pct") or 0.0), 2),
            "sharpe": round(float(_get_full(s).get("sharpe") or 0.0), 2),
        }
        for s in passed_sorted[:5]
    ]

    # Macro Regime
    mp = market_pulse or {}
    reg_obj = mp.get("macro_regime") or mp.get("regime") or {}
    regime_lbl = str(reg_obj.get("label_th") or reg_obj.get("name_th") or reg_obj.get("regime") or "Unknown")

    # Alpha Decay RED alerts
    ar = alpha_regen or {}
    ar_sum = ar.get("summary") or {}
    red_items = ar.get("red_strategies") or ar.get("strategies") or []
    red_count = int(ar_sum.get("red_count") or sum(1 for x in red_items if str(x.get("decay_status") or x.get("status") or "").upper() == "RED"))
    top_red = [str(x.get("strategy_id") or x.get("id") or "") for x in red_items[:3] if (x.get("strategy_id") or x.get("id"))]

    # Upcoming Earnings warnings
    ev = event_risk or {}
    earn_warns = [str(w) for w in (ev.get("earnings_warnings") or [])[:5]]

    # Crypto funding carry leader
    inf = intraday_funding or {}
    fc_rows = ((inf.get("funding_lab") or {}).get("coin_stats")) or []
    best_fund = max(fc_rows, key=lambda r: float(r.get("apy_pct") or -999.0)) if fc_rows else None

    # Data feeds health
    feeds = (sources or {}).get("data_sources") or []
    online_n = sum(1 for f in feeds if str(f.get("status") or "").lower() in ("online", "ok", "fresh"))
    feed_tot = len(feeds)

    lines = [
        f"📬 AlphaVault Weekly Quant Digest ({dt_label})",
        f"{'⚠️ เตือน Rebalance ใกล้ถึง!' if rebal_alert else '📅 รอบ Rebalance ถัดไป:'} {nxt_fom.strftime('%Y-%m-%d')} (อีก {days_to_rebal} วัน)",
        f"• สภาวะตลาดปัจจุบัน: {regime_lbl}",
        f"• สุขภาพคลังกลยุทธ์: ผ่านเกณฑ์ {passed_n} / {total_n} กลยุทธ์",
        f"• แจ้งเตือน Alpha Decay (RED): {red_count} ตัว" + (f" ({', '.join(top_red)})" if top_red else ""),
        f"• แหล่งข้อมูล Feed Online: {online_n} / {feed_tot}",
    ]
    if best_fund:
        lines.append(f"• Crypto Funding Carry เด่นสุด: {best_fund.get('symbol')} ~{float(best_fund.get('apy_pct') or 0):+.2f}% APY (SR {float(best_fund.get('sharpe') or 0):.2f})")
    if top5:
        lines.append("🏆 Top-5 กลยุทธ์ Sharpe สูงสุด:")
        for i, t in enumerate(top5, 1):
            lines.append(f"  {i}. {t['id']} ({t['grade']}) — CAGR {t['cagr_pct']:.1f}% | SR {t['sharpe']:.2f}")
    if earn_warns:
        lines.append("⚠️ หุ้นใกล้ประกาศงบ (Earnings Guard):")
        for w in earn_warns[:3]:
            lines.append(f"  - {w}")

    return {
        "as_of_date": dt_label,
        "next_rebalance_date": nxt_fom.strftime("%Y-%m-%d"),
        "days_to_rebalance": days_to_rebal,
        "rebalance_alert": rebal_alert,
        "regime_label": regime_lbl,
        "total_strategies": total_n,
        "passed_strategies": passed_n,
        "red_decay_count": red_count,
        "top_red_ids": top_red,
        "feeds_online": online_n,
        "feeds_total": feed_tot,
        "best_funding": best_fund,
        "earnings_warnings_count": len(earn_warns),
        "top5": top5,
        "digest_text": "\n".join(lines),
    }


def dispatch_weekly_digest(
    settings: Optional[dict[str, Any]],
    digest_text: str,
    record_history_fn: Optional[Callable[[dict[str, Any]], Any]] = None,
) -> dict[str, Any]:
    """Dispatch Weekly Quant Digest via configured Telegram/Discord webhooks."""
    return dispatch_custom_brief(
        settings=settings,
        title="📬 AlphaVault Weekly Quant Digest",
        message_text=str(digest_text or "").strip(),
        record_history_fn=record_history_fn,
    )
