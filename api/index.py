"""Vercel Free Pure-Python Stdlib Serverless Handler for AlphaVault Quant Lab (Zero Heavy Dependencies)."""

from __future__ import annotations

import base64
from datetime import datetime, timedelta, timezone
import gzip
import hashlib
from http.server import BaseHTTPRequestHandler
import json
import math
import os
from pathlib import Path
import re
import time
from typing import Any
import urllib.error
from urllib.parse import parse_qs, quote_plus, unquote, urlparse
import urllib.request
import xml.etree.ElementTree as ET

import cockpit_pure
import internet_frontier_desk
import mt5_report_analyzer
import mt5_alpha_recovery
import mt5_internet_lab
import news_sentiment
import webhook_alerts

BASE_DIR = Path(__file__).resolve().parent.parent
SNAP_DIR = Path(__file__).resolve().parent / "_snapshot"
STRAT_DIR = SNAP_DIR / "strategies"
STATIC_DIR = BASE_DIR / "static"

_CACHE: dict[str, Any] = {}
_RAW_CACHE: dict[str, bytes] = {}
_GZ_CACHE: dict[str, bytes] = {}

_MIME_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".png": "image/png",
    ".svg": "image/svg+xml",
    ".ico": "image/x-icon",
}

_BUCKET_META: dict[str, tuple[str, str]] = {
    "stocks": ("หุ้นรายตัว (11 กลุ่ม)", "#10b981"),
    "indices": ("ดัชนีหุ้น (Indices)", "#38bdf8"),
    "btc": ("Bitcoin (BTC)", "#f97316"),
    "bonds": ("พันธบัตร (Bonds)", "#818cf8"),
    "gold_comm": ("ทองคำ/โภคภัณฑ์", "#eab308"),
    "reit_fx": ("อสังหาฯ/FX", "#ec4899"),
    "shy": ("SHY / เงินสด & Margin", "#94a3b8"),
}
_INDEX_SET = {"SPY", "QQQ", "DIA", "IWM", "EFA", "EEM"}
_BOND_SET = {"TLT", "IEF", "TIP", "LQD", "HYG", "AGG"}
_GOLD_COMM_SET = {"GLD", "SLV", "DBC", "USOIL", "COPPER", "USO", "CPER", "COPX", "UNG", "DBA", "AGRI"}
_REIT_FX_SET = {"VNQ", "USDJPY", "EURUSD", "GBPUSD", "AUDUSD", "UUP", "DXJ", "FXE", "FXB", "FXA"}
_BTC_SET = {"BTCUSD", "IBIT", "BITO", "MSTR", "COIN"}

_PLANNER_STRATEGIES = [
    {"id": "kelly_etf_1x", "label_th": "🏦 1.0x Stock & ETF-Only (No Forex/Futures • แนะนำสำหรับโบรคหุ้น/ETF)"},
    {"id": "velocity_surge_1x", "label_th": "⚡ Velocity Surge 1.0x (หุ้น & ETF พุ่งแรง สับเปลี่ยนรายวัน • สายเร่งโต)"},
    {"id": "kelly_cash_1x", "label_th": "💵 1.0x Cash Compounder (แปลงเทียบ ETF ให้อัตโนมัติ)"},
    {"id": "quant_vi", "label_th": "💎 Quant VI Financial-Statement Compounder (หุ้นสหรัฐฯ งบแกร่ง + GLD/SHY 100%)"},
    {"id": "global_btc", "label_th": "🌍 Global Multi-Asset + BTC (แปลง BTC เป็น ETF)"},
    {"id": "clenow_11sec", "label_th": "🚀 Clenow 2.0 11-Sector (หุ้นสหรัฐฯ + GLD + SHY 100%)"},
    {"id": "all_weather", "label_th": "⚖️ Ray Dalio All Weather Dynamic (ETF ล้วน 100%)"},
    {"id": "kelly_safe", "label_th": "🛡️ Kelly Safe-Pass 1.5x (ปรับสเกลเป็นเงินสด 100%)"},
    {"id": "kelly_hyper", "label_th": "🔥 Apex Kelly 2.0x (ปรับสเกลเป็นเงินสด 100%)"},
]

_SNAPSHOT_ROUTES = {
    "/api/overview": "overview.json",
    "/api/risk-tiers": "risk_tiers.json",
    "/api/governance/summary": "governance_summary.json",
    "/api/robustness/leaderboard": "robustness_leaderboard.json",
    "/api/meta-strategy/report": "meta_strategy.json",
    "/api/all-weather/report": "all_weather.json",
    "/api/exness-nexus/report": "exness_nexus.json",
    "/api/clenow-adaptive/report": "clenow_adaptive.json",
    "/api/global-rotation/report": "global_rotation.json",
    "/api/kelly-compounder/report": "kelly_compounder.json",
    "/api/velocity-surge/report": "velocity_surge.json",
    "/api/external-scout/gauntlet": "external_gauntlet.json",
    "/api/cockpit/overview": "cockpit_overview.json",
    "/api/cockpit/forward-test": "forward_test.json",
    "/api/cockpit/event-risk": "event_risk_guard.json",
    "/api/cockpit/crisis-replay": "crisis_replay.json",
    "/api/cockpit/thai-reality": "thai_reality.json",
    "/api/dsl-builder/presets": "dsl_presets.json",
    "/api/cockpit/qf-lab": "qf_lab.json",
    "/api/cockpit/textbook-lab": "textbook_lab.json",
    "/api/factory/blender": "strategy_blender.json",
    "/api/cockpit/factor-lab": "factor_lab.json",
    "/api/cockpit/intraday-funding": "intraday_funding.json",
    "/api/cockpit/survivorship-digest": "survivorship_digest.json",
    "/api/cockpit/ai-desk": "ai_trading_desk.json",
    "/api/cockpit/medsoopa-lab": "medsoopa_lab.json",
    "/api/quantpedia/screener": "quantpedia_screener.json",
    "/api/quant-academy": "quant_academy.json",
    "/api/quant-vi/report": "quant_vi.json",
    "/api/rebalance-tracker": "rebalance_tracker.json",
    "/api/broker-planner/meta": "broker_planner_meta.json",
    "/api/exness-planner/meta": "exness_planner_meta.json",
    "/api/mt5-bots/report": "mt5_bots.json",
    "/api/mt5-internet-lab/report": "mt5_internet_lab.json",
    "/api/portfolio-prices": "latest_prices.json",
    "/api/market-pulse": "market_pulse.json",
    "/api/alpha-regen/overview": "alpha_regen.json",
    "/api/alpha-regen/cadence-study": "alpha_regen_cadence.json",
    "/api/sources": "sources.json",
    "/api/criteria": "criteria.json",
    "/api/papers/saved": "papers_saved.json",
}


def _load_snap(filename: str) -> Any:
    if filename not in _CACHE:
        p = SNAP_DIR / filename
        if not p.exists():
            return None
        _CACHE[filename] = json.loads(p.read_text(encoding="utf-8"))
    return _CACHE[filename]


def _load_snap_bytes(filename: str) -> tuple[bytes | None, bytes | None]:
    if filename not in _RAW_CACHE:
        p = SNAP_DIR / filename
        if not p.exists():
            return None, None
        raw = p.read_bytes()
        _RAW_CACHE[filename] = raw
        _GZ_CACHE[filename] = gzip.compress(raw, compresslevel=6) if len(raw) >= 1024 else raw
    return _RAW_CACHE[filename], _GZ_CACHE[filename]


def _next_cloud_sync_eta() -> tuple[str, int]:
    """Compute next GitHub Actions 4h sync slot (UTC 02:30, 06:30, 10:30, 14:30, 18:30, 22:30)."""
    now = datetime.now(timezone.utc)
    slot_hours = (2, 6, 10, 14, 18, 22)
    candidates: list[datetime] = []
    for day_offset in (0, 1):
        base = (now + timedelta(days=day_offset)).replace(minute=30, second=0, microsecond=0)
        for hr in slot_hours:
            cand = base.replace(hour=hr)
            if cand > now:
                candidates.append(cand)
    nxt = min(candidates)
    return nxt.isoformat(timespec="seconds"), max(1, int((nxt - now).total_seconds()))


def _classify_bucket(ticker: str, stock_set: set[str]) -> tuple[str, str, str]:
    sym = str(ticker or "").strip().upper()
    if sym in _BTC_SET:
        bid = "btc"
    elif sym == "SHY":
        bid = "shy"
    elif sym in _INDEX_SET:
        bid = "indices"
    elif sym in _BOND_SET:
        bid = "bonds"
    elif sym in _GOLD_COMM_SET:
        bid = "gold_comm"
    elif sym in _REIT_FX_SET:
        bid = "reit_fx"
    elif sym in stock_set:
        bid = "stocks"
    else:
        bid = "stocks"
    lbl, col = _BUCKET_META[bid]
    return bid, lbl, col


def _normalize_to_100_cash(weights_pct: dict[str, float]) -> tuple[dict[str, float], bool]:
    cleaned = {k: max(0.0, float(v)) for k, v in weights_pct.items() if float(v) > 0.01}
    if not cleaned:
        return {"SHY": 100.0}, False
    risky_sum = sum(v for k, v in cleaned.items() if k != "SHY")
    was_levered = float(weights_pct.get("SHY", 0.0)) < -0.5 or risky_sum > 100.5
    if was_levered and risky_sum > 0.0:
        return {k: (v / risky_sum) * 100.0 for k, v in cleaned.items() if k != "SHY"}, True
    total = sum(cleaned.values())
    if total <= 0.0:
        return {"SHY": 100.0}, was_levered
    if abs(total - 100.0) > 0.05:
        return {k: (v / total) * 100.0 for k, v in cleaned.items()}, was_levered
    return cleaned, was_levered


def _convert_to_etf(
    weights_pct: dict[str, float],
    proxy_map: dict[str, dict[str, str]],
    btc_mode: str,
) -> tuple[dict[str, float], list[dict[str, Any]], dict[str, list[str]]]:
    mode = btc_mode if btc_mode in ("ibit", "mstr", "none") else "ibit"
    cash_w, _ = _normalize_to_100_cash(weights_pct)
    mapped: dict[str, float] = {}
    orig_sources: dict[str, list[str]] = {}
    notes: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    removed_btc = 0.0

    for raw_sym, wt in cash_w.items():
        sym = str(raw_sym).strip().upper()
        if wt <= 0.01:
            continue
        if sym == "BTCUSD":
            if mode == "none":
                removed_btc += wt
                if (sym, "REDISTRIBUTED") not in seen:
                    seen.add((sym, "REDISTRIBUTED"))
                    notes.append({"from_ticker": "BTCUSD", "to_ticker": "หุ้น/ETF ที่เหลือ", "type": "เกลี่ยน้ำหนัก", "note_th": "โหมดไม่ถือ Crypto"})
                continue
            target = "IBIT" if mode == "ibit" else "MSTR"
            if (sym, target) not in seen:
                seen.add((sym, target))
                notes.append({"from_ticker": sym, "to_ticker": target, "type": "Spot Crypto → ETF/Stock", "note_th": "ตัวแทน Bitcoin บนตลาดหุ้นสหรัฐฯ"})
        elif sym in proxy_map:
            meta = proxy_map[sym]
            target = meta["etf"]
            if (sym, target) not in seen and target != sym:
                seen.add((sym, target))
                notes.append({"from_ticker": sym, "to_ticker": target, "type": meta["asset_type"], "note_th": meta["name_th"]})
        else:
            target = sym
        mapped[target] = mapped.get(target, 0.0) + float(wt)
        orig_sources.setdefault(target, [])
        if sym not in orig_sources[target]:
            orig_sources[target].append(sym)

    if removed_btc > 0.0:
        cur_sum = sum(mapped.values())
        if cur_sum > 0.0:
            factor = 100.0 / cur_sum
            mapped = {k: v * factor for k, v in mapped.items()}
        else:
            mapped = {"SHY": 100.0}
            orig_sources["SHY"] = ["SHY"]
    tot = sum(mapped.values())
    if tot > 0.0:
        mapped = {k: (v / tot) * 100.0 for k, v in mapped.items() if v > 0.01}
    return mapped, notes, orig_sources


def _adjust_rounding(items: list[dict[str, Any]], key: str, target_total: float) -> None:
    if not items or target_total <= 0.0:
        return
    cur_sum = sum(float(r[key]) for r in items)
    diff = round(target_total - cur_sum, 2)
    if abs(diff) >= 0.01:
        max_row = max(items, key=lambda r: float(r[key]))
        max_row[key] = round(max(0.0, float(max_row[key]) + diff), 2)


def _compute_broker_plan_stdlib(req: dict[str, Any]) -> dict[str, Any]:
    px_snap = _load_snap("latest_prices.json") or {}
    trk_snap = _load_snap("rebalance_tracker.json") or {}
    aw_snap = _load_snap("all_weather.json") or {}
    kel_snap = _load_snap("kelly_compounder.json") or {}

    prices_map: dict[str, float] = {k.upper(): float(v) for k, v in (px_snap.get("prices") or {}).items()}
    proxy_map: dict[str, dict[str, str]] = px_snap.get("proxy_map") or {}
    stock_set = set(px_snap.get("stock_11sector_universe") or [])
    tracks = trk_snap.get("tracks") or {}

    strategy_key = str(req.get("strategy_key", "kelly_etf_1x")).strip()
    if strategy_key not in {s["id"] for s in _PLANNER_STRATEGIES}:
        strategy_key = "kelly_etf_1x"
    basis_mode = str(req.get("basis_mode", "last_active")).strip().lower()
    if basis_mode not in ("last_active", "live", "avg_12m"):
        basis_mode = "last_active"
    btc_mode = str(req.get("btc_mode", "ibit")).strip().lower()
    if btc_mode not in ("ibit", "mstr", "none"):
        btc_mode = "ibit"
    currency = str(req.get("currency", "THB")).strip().upper()
    if currency not in ("THB", "USD"):
        currency = "THB"

    default_fx = float(px_snap.get("fx_usdthb") or 34.5)
    fx_rate = max(float(req.get("fx_rate") or default_fx), 1.0)
    raw_init = max(float(req.get("initial_capital", 100000.0 if currency == "THB" else 10000.0) or 0.0), 0.0)
    raw_mon = max(float(req.get("monthly_dca", 10000.0 if currency == "THB" else 500.0) or 0.0), 0.0)
    allow_frac = bool(req.get("allow_fractional", True))
    dca_mode = str(req.get("dca_mode", "smart_rebalance")).strip().lower()
    if dca_mode not in ("smart_rebalance", "proportional"):
        dca_mode = "smart_rebalance"

    init_usd = raw_init / fx_rate if currency == "THB" else raw_init
    init_thb = raw_init if currency == "THB" else raw_init * fx_rate
    mon_usd = raw_mon / fx_rate if currency == "THB" else raw_mon
    mon_thb = raw_mon if currency == "THB" else raw_mon * fx_rate

    snapshot_date = str(px_snap.get("as_of_date") or "")
    raw_weights: dict[str, float] = {}
    prev_raw: dict[str, float] = {}
    live_signal: dict[str, float] = {}
    snap_label = ""

    if strategy_key == "all_weather":
        allocs = aw_snap.get("allocations") or []
        raw_weights = {str(a["ticker"]).upper(): float(a.get("dynamic_cash_pct", 0.0)) for a in allocs if float(a.get("dynamic_cash_pct", 0.0)) > 0.01}
        if not raw_weights:
            raw_weights = {"SPY": 30.0, "TLT": 40.0, "IEF": 15.0, "GLD": 7.5, "DBC": 7.5}
        live_signal = dict(raw_weights)
        prev_raw = dict(raw_weights)
        snapshot_date = str(aw_snap.get("as_of_date") or snapshot_date)
        snap_label = f"สัญญาณ Dynamic Risk Parity ล่าสุด ({snapshot_date})"
        title_th = "⚖️ Ray Dalio All Weather Dynamic (ETF ล้วน 100%)"
        dyn_bt = next((b for b in (aw_snap.get("backtest_comparison") or []) if b.get("id") == "dalio_all_weather_dynamic"), {})
        cagr = float(dyn_bt.get("cagr_pct") or 7.8)
        sharpe = float(dyn_bt.get("sharpe") or 0.87)
        mdd = float(dyn_bt.get("max_drawdown_pct") or -11.5)
    else:
        tr = tracks.get(strategy_key) or tracks.get("kelly_etf_1x") or {}
        title_th = str(tr.get("title_th") or strategy_key)
        cagr = float(tr.get("cagr_pct") or 20.0)
        sharpe = float(tr.get("sharpe") or 1.1)
        mdd = float(tr.get("max_drawdown_pct") or -22.0)
        ledger = (tr.get("monthly_tracker") or {}).get("monthly_ledger") or []
        if ledger:
            live_row = ledger[0]
            live_signal = {str(h["ticker"]).upper(): float(h["weight_pct"]) for h in (live_row.get("active_holdings") or []) if float(h.get("weight_pct", 0)) > 0.01} or {"SHY": 100.0}
            if basis_mode == "live":
                raw_weights = dict(live_signal)
                prev_raw = ({str(h["ticker"]).upper(): float(h["weight_pct"]) for h in (ledger[1].get("active_holdings") or [])} if len(ledger) > 1 else dict(raw_weights))
                snapshot_date = str(live_row.get("date") or snapshot_date)
                snap_label = f"สัดส่วนสัญญาณจริงล่าสุด ณ {live_row.get('month')} ({snapshot_date})"
            elif basis_mode == "avg_12m":
                sample = ledger[:12]
                acc: dict[str, float] = {}
                for row in sample:
                    hw = {str(h["ticker"]).upper(): float(h["weight_pct"]) for h in (row.get("active_holdings") or [])}
                    wm, _ = _normalize_to_100_cash(hw)
                    for tk, wt in wm.items():
                        acc[tk] = acc.get(tk, 0.0) + wt / len(sample)
                raw_weights = acc
                prev_raw = dict(acc)
                snapshot_date = str(live_row.get("date") or snapshot_date)
                snap_label = f"ค่าเฉลี่ยพอร์ต {len(sample)} เดือนล่าสุด (เหมาะวางแผน DCA ระยะยาว)"
            else:
                a_idx = next((idx_r for idx_r, r in enumerate(ledger) if float(r.get("gross_risky_pct", 0.0)) >= 20.0), 0)
                trow = ledger[a_idx]
                raw_weights = {str(h["ticker"]).upper(): float(h["weight_pct"]) for h in (trow.get("active_holdings") or []) if float(h.get("weight_pct", 0)) > 0.01} or {"SHY": 100.0}
                prev_raw = ({str(h["ticker"]).upper(): float(h["weight_pct"]) for h in (ledger[a_idx + 1].get("active_holdings") or [])} if a_idx + 1 < len(ledger) else dict(raw_weights))
                snapshot_date = str(trow.get("date") or snapshot_date)
                snap_label = (
                    f"สัดส่วน Risk-On ล่าสุด ณ {trow.get('month')} ({snapshot_date})"
                    if a_idx == 0
                    else f"แผนจัดสรรโหมดลงทุนล่าสุด ณ {trow.get('month')} ({snapshot_date}) • หมายเหตุ: ล่าสุด {live_row.get('month')} พักเงินใน SHY {live_row.get('shy_pct', 100):.0f}%"
                )
        else:
            raw_weights = {"SHY": 100.0}
            prev_raw = {"SHY": 100.0}
            live_signal = {"SHY": 100.0}

    _, was_lev = _normalize_to_100_cash(raw_weights)
    target_map, notes, orig_sources = _convert_to_etf(raw_weights, proxy_map, btc_mode)
    prev_map, _, _ = _convert_to_etf(prev_raw, proxy_map, btc_mode)
    live_norm, _ = _normalize_to_100_cash(live_signal)
    live_shy = round(float(live_norm.get("SHY", 0.0)), 1)
    live_regime_note = (
        f"สัญญาณระบบ ณ ปัจจุบัน ({px_snap.get('as_of_date', '-')}) กำลังอยู่ในโหมดป้องกันความเสี่ยง (ถือ SHY {live_shy:.0f}%): หากยึดตามสัญญาณจริงวันนี้ ให้พักเงินไว้ที่ SHY เพื่อรอจังหวะตลาดกลับเป็นขาขึ้น หรือดูแผนโหมดลงทุนล่าสุดด้านล่าง"
        if live_shy >= 80.0
        else f"สัญญาณระบบ ณ ปัจจุบันเปิดรับความเสี่ยงปกติ (ถือ SHY {live_shy:.0f}%): จัดพอร์ตตามสัดส่วนหุ้น & ETF ด้านล่างได้ทันที"
    )

    sorted_tk = sorted(target_map.items(), key=lambda z: z[1], reverse=True)
    init_rows: list[dict[str, Any]] = []
    for sym, wt_pct in sorted_tk:
        bid, blbl, bcol = _classify_bucket(sym, stock_set)
        px = round(float(prices_map.get(sym, 0.0)), 2)
        amt_usd = round(init_usd * (wt_pct / 100.0), 2)
        amt_thb = round(init_thb * (wt_pct / 100.0), 2)
        srcs = orig_sources.get(sym, [sym])
        init_rows.append(
            {
                "broker_ticker": sym,
                "orig_tickers": srcs,
                "was_converted": any(s != sym for s in srcs),
                "bucket": bid,
                "bucket_label_th": blbl,
                "color": bcol,
                "weight_pct": round(wt_pct, 1),
                "price_usd": px,
                "amount_usd": amt_usd,
                "amount_thb": amt_thb,
                "exact_shares": round(amt_usd / px, 4) if px > 0 else 0.0,
                "whole_shares": int(math.floor(amt_usd / px)) if px > 0 else 0,
                "whole_cost_usd": 0.0,
                "whole_cost_thb": 0.0,
                "leftover_usd": 0.0,
            }
        )
    _adjust_rounding(init_rows, "amount_usd", init_usd)
    _adjust_rounding(init_rows, "amount_thb", init_thb)

    tot_after = init_usd + mon_usd
    raw_gaps = {sym: tot_after * (wt_pct / 100.0) - init_usd * (float(prev_map.get(sym, 0.0)) / 100.0) for sym, wt_pct in sorted_tk}
    pos_gap = sum(g for g in raw_gaps.values() if g > 0.0)

    mon_rows: list[dict[str, Any]] = []
    for r in init_rows:
        sym = r["broker_ticker"]
        wt_pct = r["weight_pct"]
        px = r["price_usd"]
        prop_usd = round(mon_usd * (wt_pct / 100.0), 2)
        prop_thb = round(mon_thb * (wt_pct / 100.0), 2)
        gap = raw_gaps.get(sym, 0.0)
        if mon_usd <= 0.0:
            smart_usd, smart_thb, dmsg = 0.0, 0.0, "ไม่มีงบเติมรายเดือน"
        elif pos_gap > 1e-6 and gap > 0.0:
            sf = gap / pos_gap
            smart_usd, smart_thb = round(mon_usd * sf, 2), round(mon_thb * sf, 2)
            pw = prev_map.get(sym, 0.0)
            dmsg = "🟢 เข้าใหม่ — เติมนำเพื่อเปิดตำแหน่ง" if pw < 0.1 else f"เติมเพิ่มน้ำหนัก ({pw:.1f}% → {wt_pct:.1f}%)"
        elif pos_gap > 1e-6:
            smart_usd, smart_thb, dmsg = 0.0, 0.0, "⏸️ ชะลอเติมเดือนนี้ (น้ำหนักเดิมเกิน/เท่าเป้าแล้ว)"
        else:
            smart_usd, smart_thb, dmsg = prop_usd, prop_thb, "กระจายเติมตามเป้า (พอร์ตสมดุลอยู่แล้ว)"

        mon_rows.append(
            {
                "broker_ticker": sym,
                "orig_tickers": r["orig_tickers"],
                "was_converted": r["was_converted"],
                "bucket": r["bucket"],
                "bucket_label_th": r["bucket_label_th"],
                "color": r["color"],
                "weight_pct": wt_pct,
                "price_usd": px,
                "prop_usd": prop_usd,
                "prop_thb": prop_thb,
                "prop_exact_shares": 0.0,
                "prop_whole_shares": 0,
                "smart_usd": smart_usd,
                "smart_thb": smart_thb,
                "smart_exact_shares": 0.0,
                "smart_whole_shares": 0,
                "drift_action_th": dmsg,
            }
        )
    _adjust_rounding(mon_rows, "prop_usd", mon_usd)
    _adjust_rounding(mon_rows, "prop_thb", mon_thb)
    _adjust_rounding(mon_rows, "smart_usd", mon_usd)
    _adjust_rounding(mon_rows, "smart_thb", mon_thb)

    for r in init_rows:
        px = r["price_usd"]
        if px > 0.0:
            r["exact_shares"] = round(r["amount_usd"] / px, 4)
            r["whole_shares"] = int(math.floor(r["amount_usd"] / px))
            r["whole_cost_usd"] = round(r["whole_shares"] * px, 2)
            r["whole_cost_thb"] = round(r["whole_cost_usd"] * fx_rate, 2)
            r["leftover_usd"] = round(max(0.0, r["amount_usd"] - r["whole_cost_usd"]), 2)
    for r in mon_rows:
        px = r["price_usd"]
        if px > 0.0:
            r["prop_exact_shares"] = round(r["prop_usd"] / px, 4)
            r["prop_whole_shares"] = int(math.floor(r["prop_usd"] / px))
            r["smart_exact_shares"] = round(r["smart_usd"] / px, 4)
            r["smart_whole_shares"] = int(math.floor(r["smart_usd"] / px))

    b_agg: dict[str, dict[str, Any]] = {}
    for ir, mr in zip(init_rows, mon_rows):
        bid = ir["bucket"]
        if bid not in b_agg:
            b_agg[bid] = {"bucket": bid, "label_th": ir["bucket_label_th"], "color": ir["color"], "weight_pct": 0.0, "initial_usd": 0.0, "initial_thb": 0.0, "monthly_usd": 0.0, "monthly_thb": 0.0}
        b_agg[bid]["weight_pct"] = round(b_agg[bid]["weight_pct"] + ir["weight_pct"], 1)
        b_agg[bid]["initial_usd"] = round(b_agg[bid]["initial_usd"] + ir["amount_usd"], 2)
        b_agg[bid]["initial_thb"] = round(b_agg[bid]["initial_thb"] + ir["amount_thb"], 2)
        b_agg[bid]["monthly_usd"] = round(b_agg[bid]["monthly_usd"] + (mr["smart_usd"] if dca_mode == "smart_rebalance" else mr["prop_usd"]), 2)
        b_agg[bid]["monthly_thb"] = round(b_agg[bid]["monthly_thb"] + (mr["smart_thb"] if dca_mode == "smart_rebalance" else mr["prop_thb"]), 2)

    cons_r = min(max(cagr * 0.65, 5.0), 18.0) / 100.0
    hist_r = min(max(cagr, 6.0), 30.0) / 100.0

    def _fv(iv: float, dv: float, ar: float, yrs: int) -> float:
        rm = (1.0 + ar) ** (1.0 / 12.0) - 1.0
        nm = yrs * 12
        return iv + dv * nm if rm <= 1e-9 else iv * ((1.0 + rm) ** nm) + dv * (((1.0 + rm) ** nm - 1.0) / rm)

    projections = [
        {
            "years": yr,
            "contributed_usd": round(init_usd + mon_usd * 12 * yr, 0),
            "contributed_thb": round(init_thb + mon_thb * 12 * yr, 0),
            "conservative_rate_pct": round(cons_r * 100.0, 1),
            "conservative_usd": round(_fv(init_usd, mon_usd, cons_r, yr), 0),
            "conservative_thb": round(_fv(init_thb, mon_thb, cons_r, yr), 0),
            "historical_rate_pct": round(hist_r * 100.0, 1),
            "historical_usd": round(_fv(init_usd, mon_usd, hist_r, yr), 0),
            "historical_thb": round(_fv(init_thb, mon_thb, hist_r, yr), 0),
        }
        for yr in (1, 3, 5)
    ]

    proxy_dir = [
        {
            "from_ticker": rsym,
            "to_etf": meta["etf"],
            "alt_tickers": meta["alt"],
            "asset_type": meta["asset_type"],
            "name_th": meta["name_th"],
            "etf_price_usd": round(float(prices_map.get(meta["etf"], 0.0)), 2),
        }
        for rsym, meta in proxy_map.items()
    ]

    etf_cmp = {"etf_only_1x": kel_snap["etf_only_1x"], "cash_1x": kel_snap["cash_1x"]} if (kel_snap.get("etf_only_1x") and kel_snap.get("cash_1x")) else None

    return {
        "strategy_key": strategy_key,
        "strategy_title_th": title_th,
        "basis_mode": basis_mode,
        "btc_mode": btc_mode,
        "dca_mode": dca_mode,
        "allow_fractional": allow_frac,
        "currency": currency,
        "fx_rate": round(fx_rate, 2),
        "initial_capital": round(raw_init, 2),
        "monthly_dca": round(raw_mon, 2),
        "initial_usd": round(init_usd, 2),
        "initial_thb": round(init_thb, 2),
        "monthly_usd": round(mon_usd, 2),
        "monthly_thb": round(mon_thb, 2),
        "snapshot_date": snapshot_date,
        "snapshot_label_th": snap_label,
        "live_regime_note_th": live_regime_note,
        "was_levered_scaled": was_lev,
        "cash_scaled_note_th": ("กลยุทธ์ที่เลือกมี Leverage > 100%: ระบบปรับสเกลพอร์ตเป็นเงินสด 100% (No Margin) เพื่อใช้กับโบรคหุ้น/ETF ทั่วไป" if was_lev else ""),
        "stats": {
            "cagr_pct": round(cagr, 2),
            "sharpe": round(sharpe, 2),
            "max_drawdown_pct": round(mdd, 2),
            "asset_count": len(init_rows),
            "whole_leftover_usd": round(sum(r["leftover_usd"] for r in init_rows), 2),
        },
        "conversion_notes": notes,
        "initial_rows": init_rows,
        "monthly_rows": mon_rows,
        "bucket_summary": sorted(b_agg.values(), key=lambda z: z["weight_pct"], reverse=True),
        "projections": projections,
        "etf_comparison": etf_cmp,
        "proxy_directory": proxy_dir,
    }


def _compute_exness_plan_stdlib(req: dict[str, Any]) -> dict[str, Any]:
    snap = _load_snap("exness_tracker.json") or {}
    px_snap = _load_snap("latest_prices.json") or {}
    specs = snap.get("contract_specs") or {}
    technicals = snap.get("symbol_technicals") or {}
    tracks = snap.get("tracks") or {}

    strategy_id = str(req.get("strategy_id") or "ai_exness_uncorr_nexus_ls").strip()
    if strategy_id not in tracks:
        strategy_id = next(iter(tracks.keys()), "ai_exness_uncorr_nexus_ls")
    track = tracks.get(strategy_id) or {}

    basis_mode = str(req.get("basis_mode") or "live").strip().lower()
    if basis_mode not in ("live", "last_active"):
        basis_mode = "live"
    currency = str(req.get("currency") or "THB").strip().upper()
    if currency not in ("THB", "USD"):
        currency = "THB"

    default_fx = float(snap.get("fx_usdthb") or px_snap.get("fx_usdthb") or 34.5)
    fx_rate = max(float(req.get("fx_rate") or default_fx), 1.0)
    raw_cap = max(float(req.get("capital", 100000.0 if currency == "THB" else 3000.0) or 0.0), 1.0)
    equity_usd = raw_cap / fx_rate if currency == "THB" else raw_cap
    equity_thb = raw_cap if currency == "THB" else raw_cap * fx_rate

    account_type = str(req.get("account_type") or "standard").strip().lower()
    if account_type not in ("standard", "cent"):
        account_type = "standard"
    lot_mult = 0.01 if account_type == "cent" else 1.0

    broker_lev = int(min(max(int(float(req.get("broker_leverage") or 200)), 10), 2000))
    sizing_mode = str(req.get("sizing_mode") or "portfolio_weight").strip().lower()
    if sizing_mode not in ("portfolio_weight", "risk_per_trade"):
        sizing_mode = "portfolio_weight"
    exposure_mult = min(max(float(req.get("exposure_mult") or 1.0), 0.1), 10.0)
    max_risk_pct = min(max(float(req.get("max_risk_pct") or 5.0), 0.5), 25.0)
    sl_atr_mult = min(max(float(req.get("sl_atr_mult") or 2.0), 1.0), 4.0)

    live_pos = track.get("latest_positions") or []
    active_fallback = track.get("last_active_positions") or []
    using_fallback = False
    if basis_mode == "live" and live_pos:
        chosen_pos = live_pos
        signal_date = track.get("latest_date") or snap.get("as_of_date") or ""
    elif active_fallback:
        chosen_pos = active_fallback
        signal_date = track.get("last_active_date") or track.get("latest_date") or ""
        using_fallback = len(live_pos) == 0
    else:
        chosen_pos = []
        signal_date = track.get("latest_date") or snap.get("as_of_date") or ""

    gross_w_pct = sum(abs(float(p.get("weight_pct") or 0.0)) for p in chosen_pos)
    orders: list[dict[str, Any]] = []
    skipped_below_min = 0

    for p in chosen_pos:
        sym = str(p.get("ticker") or "").upper()
        spec = specs.get(sym)
        tech = technicals.get(sym)
        if not spec or not tech:
            continue

        wt_pct = float(p.get("weight_pct") or 0.0)
        abs_wt = abs(wt_pct)
        direction = "BUY" if wt_pct > 0.0 else "SELL"
        dec = int(spec["decimals"])
        px = float(tech["close"])
        atr = max(float(tech["atr_20"]), float(spec["pip_size"]))
        sma50 = float(tech.get("sma_50") or px)
        hi20 = float(tech.get("donchian_hi_20") or px + atr)
        lo20 = float(tech.get("donchian_lo_20") or px - atr)

        sl_dist = sl_atr_mult * atr
        if direction == "BUY":
            if px > lo20 and (1.2 * atr) <= (px - lo20) <= (3.5 * atr):
                sl_dist = 0.5 * (sl_atr_mult * atr) + 0.5 * (px - lo20)
            sl_dist = min(max(sl_dist, 1.0 * atr), 4.5 * atr)
            entry_px = round(px, dec)
            pullback_px = round(max(lo20, px - 0.5 * atr), dec)
            sl_px = round(entry_px - sl_dist, dec)
            if sl_px >= entry_px:
                sl_px = round(entry_px - float(spec["pip_size"]), dec)
            tp1_px = round(entry_px + 2.0 * sl_dist, dec)
            tp2_px = round(entry_px + 3.5 * sl_dist, dec)
            trailing_px = round(sma50 if sma50 < entry_px and sma50 > sl_px else lo20, dec)
            trailing_note = "ออกถ้าปิดต่ำกว่า SMA50 / หลุด Low 20D"
        else:
            if hi20 > px and (1.2 * atr) <= (hi20 - px) <= (3.5 * atr):
                sl_dist = 0.5 * (sl_atr_mult * atr) + 0.5 * (hi20 - px)
            sl_dist = min(max(sl_dist, 1.0 * atr), 4.5 * atr)
            entry_px = round(px, dec)
            pullback_px = round(min(hi20, px + 0.5 * atr), dec)
            sl_px = round(entry_px + sl_dist, dec)
            if sl_px <= entry_px:
                sl_px = round(entry_px + float(spec["pip_size"]), dec)
            tp1_px = round(entry_px - 2.0 * sl_dist, dec)
            tp2_px = round(entry_px - 3.5 * sl_dist, dec)
            trailing_px = round(sma50 if sma50 > entry_px and sma50 < sl_px else hi20, dec)
            trailing_note = "ออกถ้าปิดเหนือ SMA50 / ทะลุ High 20D"

        contract_eff = float(spec["contract_size"]) * lot_mult
        if spec["quote_mode"] == "usd_base":
            notional_1lot = contract_eff
            usd_per_1pt = contract_eff / max(px, 1e-6)
        else:
            notional_1lot = contract_eff * px
            usd_per_1pt = contract_eff

        pip_value_1lot = usd_per_1pt * float(spec["pip_size"])
        effective_lev = min(broker_lev, int(spec["max_leverage"]))

        if sizing_mode == "risk_per_trade" and gross_w_pct > 0.0:
            leg_risk_usd = (equity_usd * (max_risk_pct / 100.0)) * (abs_wt / gross_w_pct)
            exact_lots = leg_risk_usd / max(sl_dist * usd_per_1pt, 1e-6)
        else:
            target_notional_usd = equity_usd * (abs_wt / 100.0) * exposure_mult
            exact_lots = target_notional_usd / max(notional_1lot, 1e-6)

        rec_lots = round(math.floor(exact_lots / 0.01 + 1e-9) * 0.01, 2)
        below_min = exact_lots > 0.0 and rec_lots < 0.01
        if below_min:
            skipped_below_min += 1

        actual_notional_usd = rec_lots * notional_1lot
        margin_usd = actual_notional_usd / effective_lev
        margin_thb = margin_usd * fx_rate
        sl_risk_usd = rec_lots * abs(entry_px - sl_px) * usd_per_1pt
        sl_risk_thb = sl_risk_usd * fx_rate
        sl_risk_pct = (sl_risk_usd / equity_usd) * 100.0
        tp1_usd = rec_lots * abs(tp1_px - entry_px) * usd_per_1pt
        tp2_usd = rec_lots * abs(tp2_px - entry_px) * usd_per_1pt
        pip_val_order = rec_lots * pip_value_1lot

        orders.append(
            {
                "ticker": sym,
                "name_th": spec["name_th"],
                "asset_class_th": spec["asset_class_th"],
                "direction": direction,
                "weight_pct": round(wt_pct, 1),
                "abs_weight_pct": round(abs_wt, 1),
                "decimals": dec,
                "current_px": entry_px,
                "entry_limit_px": pullback_px,
                "stop_loss_px": sl_px,
                "tp1_px": tp1_px,
                "tp2_px": tp2_px,
                "trailing_exit_px": trailing_px,
                "trailing_note_th": trailing_note,
                "atr_20": tech["atr_20"],
                "atr_pct": tech["atr_pct"],
                "rsi_14": tech["rsi_14"],
                "since_date": p.get("since_date") or signal_date,
                "signal_entry_px": p.get("signal_entry_px") or entry_px,
                "holding_days": int(p.get("holding_days") or 1),
                "unrealized_pnl_pct": float(p.get("unrealized_pnl_pct") or 0.0),
                "contract_size_eff": round(contract_eff, 4),
                "effective_leverage": effective_lev,
                "lev_capped": broker_lev > int(spec["max_leverage"]),
                "exact_lots": round(exact_lots, 4),
                "recommended_lots": rec_lots,
                "below_min_lot": below_min,
                "cent_equiv_lots": round(exact_lots * 100.0, 2) if account_type == "standard" else rec_lots,
                "min_lot_notional_usd": round(0.01 * notional_1lot, 2),
                "actual_notional_usd": round(actual_notional_usd, 2),
                "actual_notional_thb": round(actual_notional_usd * fx_rate, 0),
                "margin_usd": round(margin_usd, 2),
                "margin_thb": round(margin_thb, 0),
                "sl_risk_usd": round(sl_risk_usd, 2),
                "sl_risk_thb": round(sl_risk_thb, 0),
                "sl_risk_pct": round(sl_risk_pct, 2),
                "tp1_profit_usd": round(tp1_usd, 2),
                "tp2_profit_usd": round(tp2_usd, 2),
                "pip_value_usd": round(pip_val_order, 3),
                "usd_per_1pt": round(usd_per_1pt, 4),
            }
        )

    long_notional_usd = round(sum(o["actual_notional_usd"] for o in orders if o["direction"] == "BUY"), 2)
    short_notional_usd = round(sum(o["actual_notional_usd"] for o in orders if o["direction"] == "SELL"), 2)
    total_notional_usd = round(long_notional_usd + short_notional_usd, 2)
    total_margin_usd = round(sum(o["margin_usd"] for o in orders), 2)
    total_margin_thb = round(total_margin_usd * fx_rate, 0)
    free_margin_usd = round(max(0.0, equity_usd - total_margin_usd), 2)
    free_margin_thb = round(free_margin_usd * fx_rate, 0)
    margin_level_pct = round((equity_usd / total_margin_usd) * 100.0, 1) if total_margin_usd > 0.0 else None
    effective_port_lev = round(total_notional_usd / equity_usd, 2)
    total_sl_risk_usd = round(sum(o["sl_risk_usd"] for o in orders), 2)
    total_sl_risk_thb = round(total_sl_risk_usd * fx_rate, 0)
    total_sl_risk_pct = round((total_sl_risk_usd / equity_usd) * 100.0, 2)
    total_lots = round(sum(o["recommended_lots"] for o in orders), 2)
    active_orders_count = sum(1 for o in orders if o["recommended_lots"] >= 0.01)

    if len(orders) == 0:
        safety_level = "flat"
        safety_label_th = "พักเงินสด (Flat — ไม่มีสถานะเปิด)"
    elif total_sl_risk_pct <= 8.0 and effective_port_lev <= 2.5 and (margin_level_pct is None or margin_level_pct >= 500.0):
        safety_level = "safe"
        safety_label_th = "ปลอดภัย (Institutional Safe)"
    elif total_sl_risk_pct <= 18.0 and effective_port_lev <= 5.0 and (margin_level_pct is None or margin_level_pct >= 200.0):
        safety_level = "moderate"
        safety_label_th = "ความเสี่ยงปานกลาง (Moderate)"
    else:
        safety_level = "high_risk"
        safety_label_th = "ความเสี่ยงสูง (Over-Leveraged — แนะนำลดตัวคูณ/ความเสี่ยง)"

    if account_type == "standard" and equity_usd < 1000.0 and skipped_below_min > 0:
        suggest_cent = True
        notice_th = (
            f"บัญชี Standard ใช้ขั้นต่ำ 0.01 Lot (~$1,000+ ต่อขา FX) จึงมี {skipped_below_min} สินทรัพย์ที่ Lot คำนวณได้ต่ำกว่า 0.01 "
            "— แนะนำกดสลับเป็นบัญชี Standard Cent (1 Lot = 1/100) เพื่อเปิดตามสัดส่วนได้ครบทุกขา!"
        )
    elif skipped_below_min > 0:
        suggest_cent = account_type == "standard"
        notice_th = (
            f"มี {skipped_below_min} สินทรัพย์ที่ขนาด Lot คำนวณได้เล็กกว่า 0.01 Lot "
            "(สามารถเพิ่มเงินทุน, เพิ่ม Exposure, หรือใช้บัญชี Standard Cent เพื่อเปิดครบทุกตัว)"
        )
    elif using_fallback:
        suggest_cent = False
        notice_th = f"สัญญาณล่าสุด ({track.get('latest_date')}) ระบบสั่งพักพอร์ต (Flat 0%) — ด้านล่างแสดงชุดสัญญาณ Active ล่าสุด ณ {signal_date} เพื่อดูตัวอย่าง Lot"
    else:
        suggest_cent = False
        notice_th = (
            f"พร้อมส่งคำสั่งบน Exness ({'Standard / Raw / Pro' if account_type == 'standard' else 'Standard Cent'}) "
            f"• Effective Leverage จริงของพอร์ต {effective_port_lev:.2f}x (ใช้ Margin แค่ {((total_margin_usd / equity_usd) * 100.0):.1f}% ของพอร์ต)"
        )

    stop_out_pct = min(max(float(req.get("stop_out_pct") if req.get("stop_out_pct") is not None else 0.0), 0.0), 100.0)
    margin_call_pct = min(max(float(req.get("margin_call_pct") if req.get("margin_call_pct") is not None else 60.0), 10.0), 200.0)
    margin_stress = _simulate_margin_stress_stdlib(
        orders=orders,
        equity_usd=equity_usd,
        total_margin_usd=total_margin_usd,
        fx_rate=fx_rate,
        specs=specs,
        stop_out_pct=stop_out_pct,
        margin_call_pct=margin_call_pct,
    )
    contract_specs_list = [{"ticker": k, **v} for k, v in specs.items()]

    return {
        "strategy_id": strategy_id,
        "strategy_label_th": track.get("label_th", strategy_id),
        "strategy_name_en": track.get("name_en", strategy_id),
        "exit_rule_th": track.get("exit_rule_th", ""),
        "rebalance_freq_th": track.get("rebalance_freq_th", ""),
        "stats": track.get("stats") or {},
        "as_of_date": snap.get("as_of_date") or signal_date,
        "signal_date": signal_date,
        "using_fallback_active": using_fallback,
        "currency": currency,
        "fx_rate": round(fx_rate, 2),
        "capital": round(raw_cap, 2),
        "equity_usd": round(equity_usd, 2),
        "equity_thb": round(equity_thb, 0),
        "account_type": account_type,
        "broker_leverage": broker_lev,
        "sizing_mode": sizing_mode,
        "exposure_mult": round(exposure_mult, 2),
        "max_risk_pct": round(max_risk_pct, 2),
        "sl_atr_mult": round(sl_atr_mult, 2),
        "basis_mode": basis_mode,
        "stop_out_pct": round(stop_out_pct, 1),
        "margin_call_pct": round(margin_call_pct, 1),
        "summary": {
            "active_orders_count": active_orders_count,
            "signal_legs_count": len(orders),
            "skipped_below_min": skipped_below_min,
            "total_lots": total_lots,
            "long_notional_usd": long_notional_usd,
            "short_notional_usd": short_notional_usd,
            "total_notional_usd": total_notional_usd,
            "effective_portfolio_leverage": effective_port_lev,
            "total_margin_usd": total_margin_usd,
            "total_margin_thb": total_margin_thb,
            "free_margin_usd": free_margin_usd,
            "free_margin_thb": free_margin_thb,
            "margin_level_pct": margin_level_pct,
            "total_sl_risk_usd": total_sl_risk_usd,
            "total_sl_risk_thb": total_sl_risk_thb,
            "total_sl_risk_pct": total_sl_risk_pct,
            "safety_level": safety_level,
            "safety_label_th": safety_label_th,
            "suggest_cent_account": suggest_cent,
            "notice_th": notice_th,
        },
        "margin_stress": margin_stress,
        "orders": orders,
        "monthly_ledger": track.get("monthly_ledger") or [],
        "timeline_chart": track.get("timeline_chart") or {},
        "contract_specs_list": contract_specs_list,
    }


def _simulate_margin_stress_stdlib(
    orders: list[dict[str, Any]],
    equity_usd: float,
    total_margin_usd: float,
    fx_rate: float = 34.5,
    specs: dict[str, Any] | None = None,
    stop_out_pct: float = 0.0,
    margin_call_pct: float = 60.0,
) -> dict[str, Any]:
    eq0 = max(float(equity_usd or 0.0), 1.0)
    m0 = max(float(total_margin_usd or 0.0), 0.0)
    fx = max(float(fx_rate or 34.5), 1.0)
    so_lvl = max(0.0, float(stop_out_pct or 0.0))
    mc_lvl = max(so_lvl, float(margin_call_pct or 60.0))
    if not orders or m0 <= 0.0:
        return {"stop_out_pct": round(so_lvl, 1), "margin_call_pct": round(mc_lvl, 1), "base_margin_level_pct": None, "max_safe_exposure_mult": 10.0, "worst_status": "SAFE", "scenarios": []}
    atr1_loss = 0.0
    all_sl_loss = 0.0
    for o in orders:
        lots = float(o.get("recommended_lots") or 0.0)
        if lots <= 0.0:
            continue
        atr = float(o.get("atr_20") or 0.0)
        px = max(float(o.get("current_px") or 1.0), 1e-6)
        all_sl_loss += float(o.get("sl_risk_usd") or 0.0)
        if o.get("usd_per_1pt"):
            u_pt = float(o["usd_per_1pt"])
        else:
            c_eff = float(o.get("contract_size_eff") or 1.0)
            spec = (specs or {}).get(str(o.get("ticker") or "").upper()) or {}
            u_pt = (c_eff / px) if spec.get("quote_mode") == "usd_base" else c_eff
        atr1_loss += lots * atr * u_pt
    raw_sc = [
        ("all_sl", "ทุกขาโดน SL พร้อมกัน", "All Legs Hit Stop-Loss", all_sl_loss, 1.0),
        ("swing_15", "แกว่งสวน 1.5 ATR (Corr +1)", "Broad 1.5-ATR Adverse Swing", 1.5 * atr1_loss, 1.0),
        ("spike_3atr", "Spike 3 ATR พร้อมกัน (Corr +1)", "3-ATR Liquidity Shock", 3.0 * atr1_loss, 1.0),
        ("hmr_vol2x", "ข่าวแรง HMR Margin ×2 + สวน 2 ATR", "News Vol ×2 Margin Call", 2.0 * atr1_loss, 2.0),
        ("flash_5atr", "Black Swan 5 ATR Flash Crash", "5-ATR Liquidation Crash", 5.0 * atr1_loss, 1.0),
    ]
    rank_map = {"SAFE": 0, "WARNING": 1, "MARGIN_CALL": 2, "STOP_OUT": 3}
    worst_rank = 0
    scenarios = []
    for sid, lbl_th, lbl_en, loss_usd, m_mult in raw_sc:
        lu = max(0.0, float(loss_usd))
        rem_eq = eq0 - lu
        eff_m = m0 * m_mult
        ml = (max(0.0, rem_eq) / eff_m) * 100.0 if eff_m > 0.0 else 9999.0
        so_hit = bool(rem_eq <= eff_m * (so_lvl / 100.0) or rem_eq <= 0.0)
        mc_hit = bool(ml <= mc_lvl or so_hit)
        st = "STOP_OUT" if so_hit else ("MARGIN_CALL" if mc_hit else ("WARNING" if (ml <= 200.0 or lu / eq0 >= 0.35) else "SAFE"))
        worst_rank = max(worst_rank, rank_map[st])
        scenarios.append({"id": sid, "label_th": lbl_th, "label_en": lbl_en, "margin_mult": m_mult, "shock_loss_usd": round(lu, 2), "shock_loss_thb": round(lu * fx, 0), "loss_pct_equity": round((lu / eq0) * 100.0, 1), "remaining_equity_usd": round(max(0.0, rem_eq), 2), "effective_margin_usd": round(eff_m, 2), "margin_level_pct": round(min(ml, 99999.0), 1), "margin_call_triggered": mc_hit, "stop_out_triggered": so_hit, "buffer_to_stop_out_usd": round(max(0.0, rem_eq - eff_m * (so_lvl / 100.0)), 2), "status": st})
    denom_5 = (5.0 * atr1_loss) + m0 * (so_lvl / 100.0)
    max_safe = round(min(10.0, eq0 / denom_5), 2) if denom_5 > 1e-6 else 10.0
    inv_r = {v: k for k, v in rank_map.items()}
    return {"stop_out_pct": round(so_lvl, 1), "margin_call_pct": round(mc_lvl, 1), "base_margin_level_pct": round((eq0 / m0) * 100.0, 1), "atr1_total_usd": round(atr1_loss, 2), "max_safe_exposure_mult": max_safe, "worst_status": inv_r[worst_rank], "scenarios": scenarios}


def _compute_multi_exness_stress_stdlib(body: dict[str, Any]) -> dict[str, Any]:
    snap = _load_snap("exness_tracker.json") or {}
    tracks = snap.get("tracks") or {}
    specs = snap.get("contract_specs") or {}
    raw_ids = body.get("strategy_ids") or ["ai_exness_uncorr_nexus_ls", "ai_exness_apex_macro_ls", "ai_exness_gold_barbell_ls"]
    clean_ids = [str(s).strip() for s in raw_ids if str(s).strip() in tracks]
    if not clean_ids:
        clean_ids = [next(iter(tracks.keys()), "ai_exness_uncorr_nexus_ls")]
    currency = str(body.get("currency") or "THB").strip().upper()
    fx_rate = max(float(body.get("fx_rate") or snap.get("fx_usdthb") or 34.5), 1.0)
    raw_cap = max(float(body.get("capital", 100000.0 if currency == "THB" else 3000.0) or 0.0), 1.0)
    total_eq_usd = raw_cap / fx_rate if currency == "THB" else raw_cap
    per_cap = raw_cap / float(len(clean_ids))
    comb_orders = []
    eng_rows = []
    tot_m = 0.0
    tot_sl = 0.0
    tot_not = 0.0
    for sid in clean_ids:
        plan = _compute_exness_plan_stdlib({**body, "strategy_id": sid, "capital": per_cap})
        sm = plan.get("summary") or {}
        tot_m += float(sm.get("total_margin_usd") or 0.0)
        tot_sl += float(sm.get("total_sl_risk_usd") or 0.0)
        tot_not += float(sm.get("total_notional_usd") or 0.0)
        for o in plan.get("orders") or []:
            if float(o.get("recommended_lots") or 0.0) > 0.0:
                comb_orders.append({**o, "engine_id": sid})
        eng_rows.append({"strategy_id": sid, "name_en": plan.get("strategy_name_en", sid), "allocated_usd": round(total_eq_usd / len(clean_ids), 2), "active_legs": sm.get("active_orders_count", 0), "margin_usd": round(float(sm.get("total_margin_usd") or 0.0), 2), "sl_risk_usd": round(float(sm.get("total_sl_risk_usd") or 0.0), 2)})
    stress = _simulate_margin_stress_stdlib(comb_orders, total_eq_usd, tot_m, fx_rate, specs, float(body.get("stop_out_pct") or 0.0), float(body.get("margin_call_pct") or 60.0))
    return {"strategy_ids": clean_ids, "engine_count": len(clean_ids), "equity_usd": round(total_eq_usd, 2), "equity_thb": round(total_eq_usd * fx_rate, 0), "total_notional_usd": round(tot_not, 2), "effective_leverage": round(tot_not / max(total_eq_usd, 1.0), 2), "total_margin_usd": round(tot_m, 2), "total_sl_risk_usd": round(tot_sl, 2), "total_sl_risk_pct": round((tot_sl / max(total_eq_usd, 1.0)) * 100.0, 2), "active_orders_count": len(comb_orders), "engines": eng_rows, "margin_stress": stress}


def _simulate_equity_overlays_stdlib(body: dict[str, Any]) -> dict[str, Any]:
    port = _load_snap("default_portfolio.json") or {}
    eq = port.get("equity") or {}
    dates = eq.get("dates") or []
    p_eq = [float(x) for x in (eq.get("portfolio_equity") or [])]
    b_eq = [float(x) for x in (eq.get("benchmark_equity") or [])]
    n = min(len(dates), len(p_eq))
    if n < 20:
        return {"overlay": port.get("risk_overlay") or {"computed": False}, "cloud_snapshot": True}
    # Approximate period returns from downsampled curve (exact daily runs on Local Python)
    r_arr = [0.0] + [((p_eq[i] / p_eq[i - 1]) - 1.0) if p_eq[i - 1] > 0 else 0.0 for i in range(1, n)]
    spy_arr = [0.0] + [((b_eq[i] / b_eq[i - 1]) - 1.0) if (i < len(b_eq) and b_eq[i - 1] > 0) else 0.0 for i in range(1, n)]
    try:
        span_days = max(30, (datetime.fromisoformat(dates[n - 1]) - datetime.fromisoformat(dates[0])).days)
    except Exception:
        span_days = n * 10
    years_tot = max(span_days / 365.25, 1.0)
    bars_per_yr = max(12.0, n / years_tot)
    rf_bar = 0.03 / bars_per_yr
    rf_arr = [rf_bar] * n

    cap0 = max(100.0, float(body.get("initial_capital") or 100000.0))
    trig = max(0.02, min(2.0, float(body.get("sweep_trigger_pct") or 15.0) / 100.0))
    skim = max(0.05, min(1.0, float(body.get("skim_ratio_pct") or 50.0) / 100.0))
    park_key = str(body.get("park_asset") or "SHY").upper()
    if park_key not in ("SHY", "SPY", "CASH"):
        park_key = "SHY"
    park_arr = rf_arr if park_key == "SHY" else (spy_arr if park_key == "SPY" else [0.0] * n)
    max_cap = float(body.get("max_active_cap_usd") or 0.0)
    ma_days = max(20, int(body.get("ec_ma_days") or 100))
    ma_bars = max(3, int(round((ma_days / 252.0) * bars_per_yr)))
    d_mult = max(0.0, min(1.0, float(body.get("derisk_mult") if body.get("derisk_mult") is not None else 0.50)))
    hard_dd = -abs(float(body.get("dd_hard_stop_pct") or 0.0)) if float(body.get("dd_hard_stop_pct") or 0.0) != 0.0 else 0.0

    raw_w = [cap0]
    for i in range(1, n):
        raw_w.append(max(1e-6, raw_w[-1] * (1.0 + r_arr[i])))
    mult = [1.0] * n
    switches = 0
    peak_raw = raw_w[0]
    for i in range(1, n):
        peak_raw = max(peak_raw, raw_w[i - 1])
        win = raw_w[max(0, i - ma_bars) : i]
        sma_prev = sum(win) / len(win) if win else raw_w[i - 1]
        m_i = d_mult if raw_w[i - 1] < sma_prev else 1.0
        dd_prev = ((raw_w[i - 1] / peak_raw) - 1.0) * 100.0 if peak_raw > 0 else 0.0
        if hard_dd < 0.0 and dd_prev <= hard_dd:
            m_i = min(m_i, min(d_mult, 0.25))
        mult[i] = m_i
        if i >= 2 and abs(mult[i] - mult[i - 1]) > 1e-6:
            switches += 1

    brk_r = [mult[i] * r_arr[i] + (1.0 - mult[i]) * rf_arr[i] for i in range(n)]
    brk_w = [cap0]
    for i in range(1, n):
        brk_w.append(max(1e-6, brk_w[-1] * (1.0 + brk_r[i])))

    def _run_sw(a_rets: list[float], rec: bool = False) -> tuple[list[float], list[float], list[float], list[dict[str, Any]]]:
        act = cap0
        vlt = 0.0
        hwm_ref = cap0
        aw = [act]
        vw = [vlt]
        tw = [act + vlt]
        ldg = []
        for i in range(1, n):
            act = max(1e-6, act * (1.0 + a_rets[i]))
            vlt = max(0.0, vlt * (1.0 + park_arr[i]))
            swept = 0.0
            reason = ""
            if max_cap > 0.0 and act > max_cap:
                swept = act - max_cap
                act = max_cap
                hwm_ref = act
                reason = f"CAP_LIMIT (${max_cap:,.0f})"
            elif act >= hwm_ref * (1.0 + trig):
                swept = (act - hwm_ref) * skim
                act -= swept
                hwm_ref = act
                reason = f"HWM +{trig * 100.0:.0f}%"
            if swept > 0.0:
                vlt += swept
                if rec:
                    ldg.append({"date": dates[i], "reason": reason, "swept_amount": round(swept, 2), "vault_total": round(vlt, 2), "active_after": round(act, 2), "total_wealth": round(act + vlt, 2), "park_asset": park_key})
            aw.append(act)
            vw.append(vlt)
            tw.append(act + vlt)
        return aw, vw, tw, ldg

    _, sw_v, sw_t, _ = _run_sw(r_arr, False)
    cb_a, cb_v, cb_t, cb_ldg = _run_sw(brk_r, True)

    def _summ(w: list[float], rr: list[float]) -> dict[str, float]:
        end_v = w[-1]
        cagr = ((max(end_v, 1e-9) / cap0) ** (1.0 / years_tot) - 1.0) * 100.0
        pk = w[0]
        mdd = 0.0
        for v in w:
            pk = max(pk, v)
            mdd = min(mdd, ((v / pk) - 1.0) * 100.0)
        ex = [rr[i] - rf_arr[i] for i in range(n)]
        mu = sum(ex) / n
        var = sum((x - mu) ** 2 for x in ex) / max(1, n - 1)
        sd = math.sqrt(max(var, 0.0))
        sr = (mu / sd * math.sqrt(bars_per_yr)) if sd > 1e-10 else 0.0
        return {"final_wealth": round(end_v, 2), "total_return_pct": round(((end_v / cap0) - 1.0) * 100.0, 2), "cagr_pct": round(cagr, 2), "sharpe": round(sr, 2), "max_dd_pct": round(mdd, 2), "calmar": round(cagr / abs(mdd), 2) if abs(mdd) > 0.1 else 0.0}

    sw_r = [0.0] + [((sw_t[i] / sw_t[i - 1]) - 1.0) if sw_t[i - 1] > 0 else 0.0 for i in range(1, n)]
    cb_r = [0.0] + [((cb_t[i] / cb_t[i - 1]) - 1.0) if cb_t[i - 1] > 0 else 0.0 for i in range(1, n)]
    m_raw = _summ(raw_w, r_arr)
    m_sw = _summ(sw_t, sw_r)
    m_brk = _summ(brk_w, brk_r)
    m_cb = _summ(cb_t, cb_r)
    derisk_pct = round(sum(1 for m in mult if m < 0.999) / n * 100.0, 1)
    step = max(1, n // 180)
    idxs = sorted(set(list(range(0, n, step)) + [0, n - 1]))
    return {
        "cloud_snapshot": True,
        "overlay": {
            "computed": True,
            "params": {"initial_capital": round(cap0, 2), "sweep_trigger_pct": round(trig * 100.0, 1), "skim_ratio_pct": round(skim * 100.0, 1), "park_asset": park_key, "max_active_cap_usd": round(max_cap, 2), "ec_ma_days": ma_days, "derisk_mult": round(d_mult, 2), "dd_hard_stop_pct": round(hard_dd, 1)},
            "metrics": {
                "raw": m_raw,
                "sweep_only": {**m_sw, "vault_final": round(sw_v[-1], 2)},
                "breaker_only": {**m_brk, "time_derisked_pct": derisk_pct, "n_switches": switches},
                "combined": {**m_cb, "active_final": round(cb_a[-1], 2), "vault_final": round(cb_v[-1], 2), "vault_pct_of_wealth": round(cb_v[-1] / max(cb_t[-1], 1e-9) * 100.0, 1), "total_swept": round(sum(x["swept_amount"] for x in cb_ldg), 2), "n_sweeps": len(cb_ldg), "time_derisked_pct": derisk_pct, "n_switches": switches, "dd_saved_pct": round(m_cb["max_dd_pct"] - m_raw["max_dd_pct"], 2), "sharpe_gain": round(m_cb["sharpe"] - m_raw["sharpe"], 2)},
            },
            "sweep_ledger": list(reversed(cb_ldg[-40:])),
            "curves": {"dates": [dates[i] for i in idxs], "raw": [round(raw_w[i], 2) for i in idxs], "sweep_only": [round(sw_t[i], 2) for i in idxs], "breaker_only": [round(brk_w[i], 2) for i in idxs], "combined": [round(cb_t[i], 2) for i in idxs], "combined_active": [round(cb_a[i], 2) for i in idxs], "combined_vault": [round(cb_v[i], 2) for i in idxs], "derisk_active": [1 if mult[i] < 0.999 else 0 for i in idxs]},
        },
    }


def _reevaluate_overview_stdlib(crit_in: dict[str, Any]) -> dict[str, Any]:
    ov = json.loads(json.dumps(_load_snap("overview.json") or {}))
    crit = dict(ov.get("criteria") or {})
    for k in ("min_sharpe", "min_oos_sharpe", "max_drawdown_pct", "min_cagr_pct", "min_calmar"):
        if k in crit_in and crit_in[k] is not None:
            crit[k] = float(crit_in[k])
    ov["criteria"] = crit

    passed_cnt = 0
    rescued_cnt = 0
    strats = ov.get("strategies") or []
    for s in strats:
        full = s.get("full") or {}
        oos = s.get("out_of_sample") or {}
        checks = [
            float(full.get("sharpe") or 0.0) >= crit["min_sharpe"],
            float(oos.get("sharpe") or 0.0) >= crit["min_oos_sharpe"],
            float(full.get("max_drawdown_pct") or -100.0) >= crit["max_drawdown_pct"],
            float(full.get("cagr_pct") or 0.0) >= crit["min_cagr_pct"],
            float(full.get("calmar") or 0.0) >= crit["min_calmar"],
        ]
        sc = sum(1 for c in checks if c)
        is_pass = sc == 5
        s["passed"] = is_pass
        s["score"] = sc
        s["grade"] = "A" if sc == 5 else ("B" if sc == 4 else ("C" if sc == 3 else "F"))
        if is_pass:
            passed_cnt += 1
        elif (s.get("risk_profile") or {}).get("is_rescued"):
            rescued_cnt += 1

    if isinstance(ov.get("summary"), dict):
        ov["summary"]["passed_count"] = passed_cnt
        ov["summary"]["failed_count"] = max(0, len(strats) - passed_cnt)
        ov["summary"]["rescued_count"] = rescued_cnt
    return ov


_YT_CHANNELS_STDLIB = [
    ("QuantifiedStrategies", "UCBP0QGCn6bKRHJRsEmh7Q5A"),
    ("PartTimeLarry", "UCY2ifv8iH1Dsgjrz-h3lWLQ"),
    ("QuantPy", "UClT4BTqePQDxFHsnrSWQ8Wg"),
    ("Algovibes", "UC87aeHqMrlR6ED0w2SVi5nw"),
    ("MoonDev", "UCN7D80fY9xMYu5mHhUhXEFw"),
    ("AlphaArchitect", "UCAAsCF_TbSpAjNBplgkPAfw"),
    ("QuantConnect", "UCAdFNuXoeO6zRYC39pyDA6g"),
    ("RaynerTeo", "UCFSn-h8wTnhpKJMteN76Abg"),
    ("QuantInsti", "UC8kXgHG13XdgsigIPRmrIyA"),
    ("DimitriBianco", "UCLHvJ1KNGE1s-A3ODiSgplw"),
]
_BLOG_FEEDS_STDLIB = [
    ("Quantpedia", "https://quantpedia.com/feed/"),
    ("Alpha Architect", "https://alphaarchitect.com/feed/"),
    ("Allocate Smartly", "https://allocatesmartly.com/feed/"),
    ("Robot Wealth", "https://robotwealth.com/feed/"),
]


def _clean_html_stdlib(raw: str, max_len: int = 320) -> str:
    txt = re.sub(r"<[^>]+>", " ", raw or "")
    txt = " ".join(txt.split())
    return (txt[: max_len - 3].rsplit(" ", 1)[0] + "...") if len(txt) > max_len else txt


def _search_papers_stdlib(q: str, source: str, limit: int) -> dict[str, Any]:
    src = (source or "all").lower().strip()
    ql = (q or "").strip().lower()
    tokens = [t for t in re.split(r"[^a-z0-9]+", ql) if len(t) >= 2]
    results: list[dict[str, Any]] = []
    ua = {"User-Agent": "Mozilla/5.0 AlphaVaultQuantLab/1.3"}

    def _tok_score(txt: str) -> int:
        tl = txt.lower()
        return sum(1 for tok in tokens if tok in tl) if tokens else 1

    # 1) YouTube Quant RSS Channels
    if src in ("all", "external", "youtube"):
        yt_rows: list[tuple[int, str, dict[str, Any]]] = []
        yt_ns = {"a": "http://www.w3.org/2005/Atom", "m": "http://search.yahoo.com/mrss/", "yt": "http://www.youtube.com/xml/schemas/2015"}
        cap_ch = _YT_CHANNELS_STDLIB if src == "youtube" else _YT_CHANNELS_STDLIB[:5]
        for label, cid in cap_ch:
            try:
                req = urllib.request.Request(f"https://www.youtube.com/feeds/videos.xml?channel_id={cid}", headers=ua)
                with urllib.request.urlopen(req, timeout=4) as resp:
                    root = ET.fromstring(resp.read())
                for entry in root.findall("a:entry", yt_ns)[:6]:
                    vid = (entry.findtext("yt:videoId", "", yt_ns) or "").strip()
                    title = _clean_html_stdlib(entry.findtext("a:title", "", yt_ns) or "", 200)
                    if not title:
                        continue
                    lel = entry.find("a:link", yt_ns)
                    link = (lel.attrib.get("href") if lel is not None else "") or f"https://www.youtube.com/watch?v={vid}"
                    pub = (entry.findtext("a:published", "", yt_ns) or "")
                    del_ = entry.find("m:group/m:description", yt_ns)
                    abst = _clean_html_stdlib(del_.text if del_ is not None else "", 300) or f"วิดีโอกลยุทธ์จากช่อง YouTube {label}"
                    yt_rows.append((_tok_score(f"{title} {abst}"), pub, {"paper_id": f"yt:{vid or abs(hash(title))%10**9}", "title": title, "authors": [label], "year": pub[:4], "source": "YouTube Quant", "oa_url": link, "url": link, "abstract": abst}))
            except Exception:
                continue
        yt_rows.sort(key=lambda r: (r[0], r[1]), reverse=True)
        take = limit if src == "youtube" else max(2, limit // 4)
        results.extend(r[2] for r in yt_rows[:take])

    # 2) Google News Strategy RSS
    if src in ("all", "external", "google"):
        try:
            url = f"https://news.google.com/rss/search?q={quote_plus((q or 'momentum') + ' trading strategy backtest')}&hl=en-US&gl=US&ceid=US:en"
            req = urllib.request.Request(url, headers=ua)
            with urllib.request.urlopen(req, timeout=5) as resp:
                root = ET.fromstring(resp.read())
            take = limit if src == "google" else max(2, limit // 4)
            for item in root.findall("./channel/item")[:take]:
                title = _clean_html_stdlib(item.findtext("title", "") or "", 220)
                link = (item.findtext("link", "") or "").strip()
                if not title or not link:
                    continue
                sel = item.find("source")
                pub_name = sel.text.strip() if sel is not None and sel.text else "Google Web"
                pub_d = item.findtext("pubDate", "") or ""
                yr_m = re.search(r"(20\d{2}|19\d{2})", pub_d)
                results.append({"paper_id": f"goog:{abs(hash(link))%10**10}", "title": title, "authors": [pub_name], "year": yr_m.group(1) if yr_m else "", "source": "Google Search", "oa_url": link, "url": link, "abstract": _clean_html_stdlib(item.findtext("description", "") or "", 280) or f"บทความกลยุทธ์จาก {pub_name}"})
        except Exception:
            pass

    # 3) Institutional Quant Blogs RSS
    if src in ("all", "external", "quant_blogs"):
        b_rows: list[tuple[int, dict[str, Any]]] = []
        for label, url in _BLOG_FEEDS_STDLIB:
            try:
                req = urllib.request.Request(url, headers=ua)
                with urllib.request.urlopen(req, timeout=4) as resp:
                    root = ET.fromstring(resp.read())
                for item in root.findall("./channel/item")[:6]:
                    title = _clean_html_stdlib(item.findtext("title", "") or "", 220)
                    link = (item.findtext("link", "") or "").strip()
                    if not title or not link:
                        continue
                    desc = _clean_html_stdlib(item.findtext("description", "") or "", 280) or f"บทความจาก {label}"
                    yr_m = re.search(r"(20\d{2}|19\d{2})", item.findtext("pubDate", "") or "")
                    b_rows.append((_tok_score(f"{title} {desc}"), {"paper_id": f"blog:{abs(hash(link))%10**10}", "title": title, "authors": [label], "year": yr_m.group(1) if yr_m else "", "source": "Quant Blogs", "oa_url": link, "url": link, "abstract": desc}))
            except Exception:
                continue
        b_rows.sort(key=lambda r: r[0], reverse=True)
        take = limit if src == "quant_blogs" else max(2, limit // 4)
        results.extend(r[1] for r in b_rows[:take])

    # 4) GitHub Quant Repositories
    if src in ("all", "external", "github"):
        try:
            take = limit if src == "github" else max(2, limit // 5)
            url = f"https://api.github.com/search/repositories?q={quote_plus((q or 'momentum') + ' trading strategy backtest')}&sort=stars&order=desc&per_page={take}"
            req = urllib.request.Request(url, headers={**ua, "Accept": "application/vnd.github+json"})
            with urllib.request.urlopen(req, timeout=5) as resp:
                data = json.loads(resp.read())
            for repo in data.get("items") or []:
                fn = str(repo.get("full_name") or "").strip()
                hu = str(repo.get("html_url") or "").strip()
                if fn and hu:
                    results.append({"paper_id": f"gh:{repo.get('id')}", "title": f"{fn} [{repo.get('language') or 'Code'}]", "authors": [(repo.get("owner") or {}).get("login") or fn.split("/")[0]], "year": str(repo.get("pushed_at") or "")[:4], "source": "GitHub Quant", "oa_url": hu, "url": hu, "citations": repo.get("stargazers_count"), "abstract": _clean_html_stdlib(repo.get("description") or "", 280)})
        except Exception:
            pass

    # 5) Hacker News Algolia API
    if src in ("all", "external", "hackernews"):
        try:
            take = limit if src == "hackernews" else max(2, limit // 5)
            url = f"https://hn.algolia.com/api/v1/search?query={quote_plus((q or 'momentum') + ' trading strategy')}&tags=story&hitsPerPage={take}"
            req = urllib.request.Request(url, headers=ua)
            with urllib.request.urlopen(req, timeout=5) as resp:
                data = json.loads(resp.read())
            for hit in data.get("hits") or []:
                title = _clean_html_stdlib(hit.get("title") or "", 220)
                oid = str(hit.get("objectID") or "").strip()
                if title and oid:
                    lk = (hit.get("url") or f"https://news.ycombinator.com/item?id={oid}").strip()
                    results.append({"paper_id": f"hn:{oid}", "title": title, "authors": [str(hit.get("author") or "HN")], "year": str(hit.get("created_at") or "")[:4], "source": "HackerNews", "oa_url": lk, "url": lk, "citations": hit.get("points"), "abstract": f"โพสต์ Hacker News ({hit.get('points', 0)} pts, {hit.get('num_comments', 0)} comments)"})
        except Exception:
            pass

    # 6) arXiv q-fin
    if src in ("all", "academic", "arxiv"):
        try:
            take = min(limit, 10) if src == "arxiv" else max(2, limit // 4)
            url = f"https://export.arxiv.org/api/query?search_query=all:{quote_plus(q)}&start=0&max_results={take}"
            req = urllib.request.Request(url, headers={"User-Agent": "AlphaVaultQuantLab/1.3"})
            with urllib.request.urlopen(req, timeout=6) as resp:
                root = ET.fromstring(resp.read())
            ns = {"atom": "http://www.w3.org/2005/Atom"}
            for entry in root.findall("atom:entry", ns):
                title = (entry.findtext("atom:title", "", ns) or "").strip().replace("\n", " ")
                url_id = (entry.findtext("atom:id", "", ns) or "").strip()
                pub = (entry.findtext("atom:published", "", ns) or "")[:4]
                authors = [(a.findtext("atom:name", "", ns) or "").strip() for a in entry.findall("atom:author", ns)[:3]]
                if title:
                    results.append({"paper_id": url_id.split("/")[-1], "title": title, "authors": authors or ["arXiv"], "year": pub, "source": "arXiv q-fin", "url": url_id, "oa_url": url_id, "abstract": (entry.findtext("atom:summary", "", ns) or "").strip().replace("\n", " ")[:320]})
        except Exception:
            pass

    if not results:
        cat = _load_snap("papers_catalog.json") or {}
        src_l = src if src not in ("all", "external", "academic") else ""
        src_l = src_l.replace("quant_blogs", "quant blog")
        for p in cat.get("papers") or []:
            psrc = str(p.get("source") or "").lower()
            if src_l and src_l not in psrc:
                continue
            hay = f"{p.get('title','')} {p.get('abstract','')} {p.get('authors','')}".lower()
            if not ql or ql in hay or any(t in hay for t in tokens):
                results.append(p)
            if len(results) >= limit:
                break
    return {"query": q, "source": src, "count": len(results[:limit]), "papers": results[:limit]}


_EXNESS_YF_MAP = {
    "XAUUSD": "GC=F",
    "XAGUSD": "SI=F",
    "USOIL": "CL=F",
    "EURUSD": "EURUSD=X",
    "GBPUSD": "GBPUSD=X",
    "USDJPY": "USDJPY=X",
    "AUDUSD": "AUDUSD=X",
    "US500": "ES=F",
    "USTEC": "NQ=F",
    "BTCUSD": "BTC-USD",
}


def _fetch_yahoo_splits_stdlib(yf_sym: str, min_date: str = "2015-01-01") -> list[list[Any]]:
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{quote_plus(yf_sym)}?range=10y&interval=3mo&events=split"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 AlphaVaultQuantLab/1.3"})
        with urllib.request.urlopen(req, timeout=4) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        res = (payload.get("chart") or {}).get("result") or []
        if not res:
            return []
        sp_map = (res[0].get("events") or {}).get("splits") or {}
        out: list[list[Any]] = []
        for ev in sp_map.values():
            ts = ev.get("date")
            num = float(ev.get("numerator") or 0.0)
            den = float(ev.get("denominator") or 0.0)
            if ts is None or den <= 0.0 or num <= 0.0:
                continue
            dt_str = datetime.fromtimestamp(int(ts), tz=timezone.utc).strftime("%Y-%m-%d")
            ratio = round(num / den, 6)
            if dt_str >= min_date and abs(ratio - 1.0) > 1e-4:
                out.append([dt_str, ratio])
        out.sort(key=lambda x: x[0])
        return out
    except Exception:
        return []


def _fetch_yahoo_quote_stdlib(ticker: str) -> dict[str, Any]:
    sym = str(ticker or "").strip().upper()
    if not sym:
        raise ValueError("ticker is required")
    yf_sym = _EXNESS_YF_MAP.get(sym, sym)
    px_snap = _load_snap("latest_prices.json") or {}
    known_splits = px_snap.get("splits") or {}
    known_universe = set(px_snap.get("stock_11sector_universe") or [])
    if sym in known_splits or sym in known_universe:
        splits_list = known_splits.get(sym, [])
    else:
        splits_list = _fetch_yahoo_splits_stdlib(yf_sym)

    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{quote_plus(yf_sym)}?range=5d&interval=1d"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 AlphaVaultQuantLab/1.3"})
        with urllib.request.urlopen(req, timeout=6) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        res = (payload.get("chart") or {}).get("result") or []
        if res:
            meta = res[0].get("meta") or {}
            closes = (((res[0].get("indicators") or {}).get("quote") or [{}])[0]).get("close") or []
            clean_c = [float(x) for x in closes if x is not None and float(x) > 0.0]
            px = float(meta.get("regularMarketPrice") or (clean_c[-1] if clean_c else 0.0))
            prev = float(meta.get("chartPreviousClose") or (clean_c[-2] if len(clean_c) >= 2 else px))
            if px > 0.0:
                chg = round(((px / prev) - 1.0) * 100.0, 2) if prev > 0.0 else 0.0
                return {
                    "ticker": sym,
                    "yf_symbol": yf_sym,
                    "price": round(px, 5),
                    "prev_close": round(prev, 5),
                    "day_chg_pct": chg,
                    "currency": str(meta.get("currency") or "USD"),
                    "source": "yahoo_live",
                    "splits": splits_list,
                }
    except Exception:
        pass

    prices = px_snap.get("prices") or {}
    prevs = px_snap.get("prev_prices") or {}
    chgs = px_snap.get("day_chg_pct") or {}
    if sym in prices:
        px = float(prices[sym])
        prev = float(prevs.get(sym) or px)
        chg = float(chgs.get(sym) or (round(((px / prev) - 1.0) * 100.0, 2) if prev > 0.0 else 0.0))
        return {
            "ticker": sym,
            "yf_symbol": yf_sym,
            "price": round(px, 5),
            "prev_close": round(prev, 5),
            "day_chg_pct": chg,
            "currency": "USD",
            "source": "snapshot",
            "splits": splits_list,
        }
    raise ValueError(f"ไม่พบราคาของ {sym} ในระบบหรือ Yahoo Finance")


def _mt5_patch_mql5_inputs(code: str, overrides: dict[str, Any]) -> str:
    """Pure-stdlib regex patcher for MQL5 `input ... = ...;` defaults."""
    out = str(code or "")
    for key, val in overrides.items():
        if isinstance(val, bool):
            rep_val = "true" if val else "false"
        elif isinstance(val, int):
            rep_val = str(val)
        elif isinstance(val, float):
            rep_val = f"{val:.1f}"
        else:
            rep_val = str(val)
        pat = re.compile(rf"(input\s+\w+\s+{re.escape(key)}\s*=\s*)([^;]+)(;)")
        out = pat.sub(rf"\g<1>{rep_val}\g<3>", out, count=1)
    return out


def _mt5_patch_set_inputs(set_text: str, overrides: dict[str, Any]) -> str:
    out = str(set_text or "")
    for key, val in overrides.items():
        rep_val = ("true" if val else "false") if isinstance(val, bool) else (f"{val:.1f}" if isinstance(val, float) else str(val))
        pat = re.compile(rf"^({re.escape(key)}=)(.*)$", flags=re.MULTILINE)
        out = pat.sub(rf"\g<1>{rep_val}", out, count=1)
    return out


def _compute_mt5_sim_stdlib(req: dict[str, Any]) -> dict[str, Any]:
    base_snap = _load_snap("mt5_bots.json")
    if not base_snap:
        raise ValueError("MT5 bots snapshot missing")
    snap = json.loads(json.dumps(base_snap))
    risk_mode = str(req.get("risk_mode") or "balanced").strip().lower()
    if risk_mode not in (snap.get("bundles") or {}):
        risk_mode = "balanced"
    initial_capital = max(float(req.get("initial_capital") or 10000.0), 10.0)
    leverage = max(float(req.get("leverage") or 200.0), 1.0)
    account_type = str(req.get("account_type") or "standard").strip().lower()
    if account_type not in ("standard", "cent"):
        account_type = "standard"
    swap_free = bool(req.get("swap_free", True))
    magic_base = int(req.get("magic_number") or 202600)

    base_params = snap.get("params") or {}
    base_cap = max(float(base_params.get("initial_capital") or 10000.0), 1.0)
    base_lev = max(float(base_params.get("leverage") or 200.0), 1.0)
    cap_scale = initial_capital / base_cap
    acc_idx = 1 if account_type == "cent" else 0
    acc_lot_scale = 100.0 if account_type == "cent" else 1.0
    px_snap = _load_snap("latest_prices.json") or {}
    specs = px_snap.get("contract_specs") or {}

    for bkey, bundle in (snap.get("bundles") or {}).items():
        m = bundle.get("master") or {}
        if m.get("final_equity_usd") is not None:
            m["final_equity_usd"] = round(float(m["final_equity_usd"]) * cap_scale, 2)
        if m.get("total_live_margin_usd") is not None:
            m["total_live_margin_usd"] = round(float(m["total_live_margin_usd"]) * cap_scale * (base_lev / leverage), 2)
        if m.get("total_live_risk_usd") is not None:
            m["total_live_risk_usd"] = round(float(m["total_live_risk_usd"]) * cap_scale, 2)
        ch = m.get("chart") or {}
        if ch.get("equity"):
            ch["equity"] = [round(float(v) * cap_scale, 2) for v in ch["equity"]]
        if ch.get("spy_equity"):
            ch["spy_equity"] = [round(float(v) * cap_scale, 2) for v in ch["spy_equity"]]
        bundle["master_mq5_code"] = _mt5_patch_mql5_inputs(
            bundle.get("master_mq5_code", ""),
            {
                "InpMagicNumber": magic_base,
                "InpAccountType": acc_idx,
                "InpBrokerLeverage": leverage,
                "InpSwapFree": swap_free,
            },
        )
        for idx_s, (sym, a) in enumerate((bundle.get("assets") or {}).items(), start=1):
            sp = specs.get(sym) or {}
            max_cap_lev = float(sp.get("max_leverage") or 2000.0)
            eff_lev = min(leverage, max_cap_lev)
            a["eff_leverage"] = int(eff_lev)
            if a.get("final_equity_usd") is not None:
                a["final_equity_usd"] = round(float(a["final_equity_usd"]) * cap_scale, 2)
            for kf in ("avg_win_usd", "avg_loss_usd", "expectancy_usd"):
                if a.get(kf) is not None:
                    a[kf] = round(float(a[kf]) * cap_scale, 2)
            ach = a.get("chart") or {}
            if ach.get("equity"):
                ach["equity"] = [round(float(v) * cap_scale, 2) for v in ach["equity"]]
            lv = a.get("live") or {}
            if lv.get("rec_lots"):
                lv["rec_lots"] = round(max(0.01, float(lv["rec_lots"]) * cap_scale * acc_lot_scale), 2)
            if lv.get("req_margin_usd"):
                lv["req_margin_usd"] = round(float(lv["req_margin_usd"]) * cap_scale * (min(base_lev, max_cap_lev) / max(eff_lev, 1.0)), 2)
            if lv.get("est_risk_usd"):
                lv["est_risk_usd"] = round(float(lv["est_risk_usd"]) * cap_scale, 2)
            ov = {
                "InpMagicNumber": magic_base + idx_s,
                "InpAccountType": acc_idx,
                "InpBrokerLeverage": eff_lev,
                "InpSwapFree": swap_free,
            }
            a["mq5_code"] = _mt5_patch_mql5_inputs(a.get("mq5_code", ""), ov)
            a["set_code"] = _mt5_patch_set_inputs(a.get("set_code", ""), ov)

    snap["params"] = {
        "risk_mode": risk_mode,
        "initial_capital": initial_capital,
        "leverage": leverage,
        "account_type": account_type,
        "spread_mult": float(req.get("spread_mult") or 1.0),
        "swap_free": swap_free,
        "magic_base": magic_base,
    }
    snap["active"] = snap["bundles"][risk_mode]
    return snap


_CLOUD_SYNC_MAX_BYTES = 512 * 1024
_BLOB_UPLOAD_BASE = "https://blob.vercel-storage.com"


def _normalize_sync_key(raw_key: Any) -> str:
    """Validate and normalize a user's cross-device sync key."""
    key = str(raw_key or "").strip()
    if len(key) < 6 or len(key) > 128:
        raise ValueError("รหัสเชื่อมเครื่องต้องยาว 6–128 ตัวอักษร")
    if not re.match(r"^[A-Za-z0-9._-]+$", key):
        raise ValueError("รหัสเชื่อมเครื่องใช้ได้เฉพาะ A-Z, 0-9, -, _, . เท่านั้น")
    return key.lower()


def _portfolio_vault_id(raw_key: Any) -> str:
    """Derive an unguessable SHA-256 vault ID from the user's sync key."""
    norm = _normalize_sync_key(raw_key)
    return hashlib.sha256(f"alphavault:portfolio:v1:{norm}".encode("utf-8")).hexdigest()[:40]


def _vercel_blob_config() -> tuple[str, str]:
    """Return (BLOB_READ_WRITE_TOKEN, lowercase_store_id) if configured."""
    token = str(os.environ.get("BLOB_READ_WRITE_TOKEN") or "").strip()
    store_id = str(os.environ.get("BLOB_STORE_ID") or "").strip().lower()
    if token.startswith("vercel_blob_rw_") and not store_id:
        parts = token.split("_")
        if len(parts) >= 5 and parts[3]:
            store_id = parts[3].lower()
    return token, store_id


def _sanitize_cloud_portfolio_doc(raw_data: Any) -> dict[str, Any]:
    """Normalize and bound portfolio sync payload before persisting to cloud storage."""
    if not isinstance(raw_data, dict):
        raise ValueError("รูปแบบข้อมูลพอร์ตไม่ถูกต้อง")
    portfolios = raw_data.get("portfolios")
    trades = raw_data.get("trades")
    if portfolios is None:
        portfolios = []
    if trades is None:
        trades = []
    if not isinstance(portfolios, list) or not isinstance(trades, list):
        raise ValueError("portfolios และ trades ต้องเป็น array")
    if len(portfolios) > 50:
        raise ValueError("รองรับสูงสุด 50 พอร์ตต่อหนึ่ง Sync Key")
    if len(trades) > 3000:
        raise ValueError("รองรับสูงสุด 3,000 รายการต่อหนึ่ง Sync Key")

    custom_prices = raw_data.get("custom_prices") if isinstance(raw_data.get("custom_prices"), dict) else {}
    dismissed_splits = raw_data.get("dismissed_splits") if isinstance(raw_data.get("dismissed_splits"), dict) else {}
    now_iso = datetime.now(timezone.utc).isoformat()
    updated_at = str(raw_data.get("updated_at") or now_iso).strip()[:64] or now_iso
    active_pf = str(raw_data.get("active_portfolio_id") or "pf_main").strip()[:64] or "pf_main"
    device_label = str(raw_data.get("device_label") or "").strip()[:80]

    doc = {
        "version": 2,
        "portfolios": portfolios,
        "active_portfolio_id": active_pf,
        "trades": trades,
        "custom_prices": custom_prices,
        "dismissed_splits": dismissed_splits,
        "updated_at": updated_at,
        "server_saved_at": now_iso,
        "device_label": device_label,
    }
    raw_bytes = json.dumps(doc, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    if len(raw_bytes) > _CLOUD_SYNC_MAX_BYTES:
        raise ValueError("ขนาดข้อมูลพอร์ตเกินขีดจำกัด 512 KB")
    return doc


def _blob_read_portfolio(vault_id: str) -> dict[str, Any] | None:
    """Fetch a private portfolio JSON object from Vercel Blob."""
    token, store_id = _vercel_blob_config()
    if not token or not store_id:
        raise RuntimeError("Cloud storage is not configured")
    pathname = f"portfolios/{vault_id}.json"
    url = f"https://{store_id}.private.blob.vercel-storage.com/{pathname}?_ts={int(time.time() * 1000)}"
    req = urllib.request.Request(
        url,
        headers={
            "Authorization": f"Bearer {token}",
            "Cache-Control": "no-cache",
            "User-Agent": "AlphaVaultQuantLab/1.4",
        },
        method="GET",
    )
    try:
        with urllib.request.urlopen(req, timeout=12) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return None
        detail = exc.read().decode("utf-8", errors="ignore")[:240]
        raise RuntimeError(f"Blob read error HTTP {exc.code}: {detail}") from exc


def _blob_write_portfolio(vault_id: str, doc: dict[str, Any]) -> dict[str, Any]:
    """Upload/overwrite a private portfolio JSON object in Vercel Blob."""
    token, store_id = _vercel_blob_config()
    if not token or not store_id:
        raise RuntimeError("Cloud storage is not configured")
    pathname = f"portfolios/{vault_id}.json"
    payload = json.dumps(doc, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    if len(payload) > _CLOUD_SYNC_MAX_BYTES:
        raise ValueError("ขนาดข้อมูลพอร์ตเกินขีดจำกัด 512 KB")
    url = f"{_BLOB_UPLOAD_BASE}/?pathname={quote_plus(pathname)}"
    req = urllib.request.Request(
        url,
        data=payload,
        headers={
            "Authorization": f"Bearer {token}",
            "x-api-version": "12",
            "x-vercel-blob-access": "private",
            "x-add-random-suffix": "0",
            "x-allow-overwrite": "1",
            "x-cache-control-max-age": "0",
            "x-content-type": "application/json; charset=utf-8",
            "User-Agent": "AlphaVaultQuantLab/1.4",
        },
        method="PUT",
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="ignore")[:240]
        raise RuntimeError(f"Blob write error HTTP {exc.code}: {detail}") from exc


class handler(BaseHTTPRequestHandler):
    """Vercel Python Serverless entrypoint + local stdlib HTTP compatibility handler."""

    def _send_bytes(
        self,
        body: bytes,
        content_type: str,
        status: int = 200,
        cache_ctrl: str = "no-store",
        gz_body: bytes | None = None,
    ) -> None:
        accept_enc = (self.headers.get("Accept-Encoding") or "").lower()
        use_gzip = "gzip" in accept_enc and len(body) >= 1024
        payload = (gz_body if gz_body is not None else gzip.compress(body, compresslevel=6)) if use_gzip else body
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Cache-Control", cache_ctrl)
        self.send_header("Vary", "Accept-Encoding")
        if use_gzip:
            self.send_header("Content-Encoding", "gzip")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, DELETE, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def _send_json(self, payload: Any, status: int = 200) -> None:
        clean = cockpit_pure.sanitize_finite_json_pure(payload)
        raw = json.dumps(clean, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode("utf-8")
        self._send_bytes(raw, "application/json; charset=utf-8", status=status)

    def _read_json_body(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0") or 0)
        if length <= 0 or length > 6 * 1024 * 1024:
            return {}
        raw = self.rfile.read(length)
        try:
            return json.loads(raw.decode("utf-8"))
        except Exception:
            return {}

    def do_OPTIONS(self) -> None:
        self._send_bytes(b"", "text/plain; charset=utf-8", status=204)

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path or "/"
        qs = parse_qs(parsed.query)

        if path == "/" or path == "/index.html":
            idx_path = STATIC_DIR / "index.html"
            html = idx_path.read_text(encoding="utf-8")
            ver = "vercel1"
            css_p = STATIC_DIR / "styles.css"
            js_p = STATIC_DIR / "app.js"
            if css_p.exists():
                ver = str(int(css_p.stat().st_mtime))
            js_ver = str(int(js_p.stat().st_mtime)) if js_p.exists() else ver
            gl_p = STATIC_DIR / "system_glossary.js"
            gl_ver = str(int(gl_p.stat().st_mtime)) if gl_p.exists() else js_ver
            sg_p = STATIC_DIR / "system_guide.js"
            sg_ver = str(int(sg_p.stat().st_mtime)) if sg_p.exists() else js_ver
            mil_p = STATIC_DIR / "mt5_internet_lab.js"
            mil_ver = str(int(mil_p.stat().st_mtime)) if mil_p.exists() else js_ver
            html = html.replace('href="/static/styles.css"', f'href="/static/styles.css?v={ver}"')
            html = html.replace('src="/static/app.js"', f'src="/static/app.js?v={js_ver}"')
            html = html.replace('src="/static/system_glossary.js"', f'src="/static/system_glossary.js?v={gl_ver}"')
            html = html.replace('src="/static/system_guide.js"', f'src="/static/system_guide.js?v={sg_ver}"')
            html = html.replace('src="/static/mt5_internet_lab.js"', f'src="/static/mt5_internet_lab.js?v={mil_ver}"')
            self._send_bytes(html.encode("utf-8"), "text/html; charset=utf-8")
            return

        if path == "/favicon.ico":
            self._send_bytes(b"", "image/x-icon", status=204, cache_ctrl="public, max-age=86400")
            return

        if path.startswith("/static/"):
            rel = path[len("/static/"):].lstrip("/")
            target = (STATIC_DIR / rel).resolve()
            if not str(target).startswith(str(STATIC_DIR.resolve())) or not target.is_file():
                self._send_json({"error": "Static file not found"}, status=404)
                return
            mime = _MIME_TYPES.get(target.suffix.lower(), "application/octet-stream")
            self._send_bytes(target.read_bytes(), mime, cache_ctrl="no-store, no-cache, must-revalidate, max-age=0")
            return

        if path == "/api/auto-sync/status":
            st = dict(_load_snap("auto_sync_status.json") or {})
            next_iso, next_sec = _next_cloud_sync_eta()
            st["cloud_mode"] = True
            st["interval_hours"] = 4.0
            st["next_sync_at"] = next_iso
            st["next_sync_in_sec"] = next_sec
            st["cloud_schedule_th"] = "ทุก 4 ชม. • จ–อา (รวม BTC 24/7)"
            st["stage_th"] = "Cloud Auto-Sync • อัปเดตทุก 4 ชม. จ–อา (GitHub Actions → Vercel)"
            self._send_json(st)
            return

        if path in _SNAPSHOT_ROUTES:
            raw, gz = _load_snap_bytes(_SNAPSHOT_ROUTES[path])
            if raw is None:
                self._send_json({"error": f"Snapshot missing for {path}"}, status=500)
                return
            self._send_bytes(raw, "application/json; charset=utf-8", gz_body=gz)
            return

        if path.startswith("/api/strategies/") and path.count("/") == 3:
            sid = unquote(path.split("/api/strategies/", 1)[1])
            sfile = STRAT_DIR / f"{sid}.json"
            if not sfile.is_file():
                self._send_json({"error": f"Strategy '{sid}' not found"}, status=404)
                return
            self._send_bytes(sfile.read_bytes(), "application/json; charset=utf-8")
            return

        if path == "/api/papers/catalog":
            cat = _load_snap("papers_catalog.json") or {"total": 0, "by_source": {}, "papers": []}
            branch = (qs.get("branch") or ["all"])[0]
            source = (qs.get("source") or ["all"])[0]
            q = (qs.get("q") or [""])[0].strip().lower()
            limit = int((qs.get("limit") or ["60"])[0])
            papers = cat.get("papers") or []
            filtered = []
            for p in papers:
                if branch != "all" and p.get("branch_id") != branch:
                    continue
                if source != "all" and source.lower() not in str(p.get("source", "")).lower():
                    continue
                if q and q not in f"{p.get('title','')} {p.get('abstract','')} {p.get('authors','')}".lower():
                    continue
                filtered.append(p)
                if len(filtered) >= limit:
                    break
            self._send_json({"total": cat.get("total", len(papers)), "by_source": cat.get("by_source", {}), "papers": filtered})
            return

        if path == "/api/papers/search":
            q = (qs.get("q") or ["momentum trading"])[0]
            source = (qs.get("source") or ["all"])[0]
            limit = int((qs.get("limit") or ["15"])[0])
            self._send_json(_search_papers_stdlib(q, source, limit))
            return

        if path == "/api/portfolio-prices/quote":
            ticker = (qs.get("ticker") or [""])[0]
            try:
                self._send_json(_fetch_yahoo_quote_stdlib(ticker))
            except Exception as exc:
                self._send_json({"error": str(exc)}, status=404)
            return

        if path == "/api/market-pulse/news":
            topic = (qs.get("topic") or ["market"])[0]
            q = (qs.get("q") or [""])[0]
            raw_tk = (qs.get("tickers") or [""])[0]
            tickers = [t.strip().upper() for t in raw_tk.split(",") if t.strip()]
            limit = int((qs.get("limit") or ["24"])[0] or 24)
            force = ((qs.get("refresh") or ["0"])[0] == "1")
            res = news_sentiment.fetch_market_news(
                topic=topic,
                query=q,
                tickers=tickers,
                limit=limit,
                force_refresh=force,
            )
            if not res.get("items") and topic == "market" and not q:
                snap_news = (_load_snap("market_pulse.json") or {}).get("news_snapshot")
                if snap_news:
                    res = {**snap_news, "snapshot_fallback": True}
            self._send_json(res)
            return

        if path == "/api/mt5-internet-lab/download":
            strat = ((qs.get("strategy") or ["hull_hma_btc"])[0]).strip()
            tier = ((qs.get("tier") or ["balanced"])[0]).strip().lower()
            capital = max(float((qs.get("capital") or ["1000"])[0] or 1000.0), 50.0)
            account_type = ((qs.get("account_type") or ["standard"])[0]).strip().lower()
            leverage = int(max(float((qs.get("leverage") or ["200"])[0] or 200.0), 10.0))
            swap_free = ((qs.get("swap_free") or ["1"])[0]).strip().lower() not in ("0", "false", "no")
            magic = int((qs.get("magic") or ["202700"])[0] or 202700)
            kind = ((qs.get("kind") or ["mq5"])[0]).strip().lower()
            if kind == "set":
                text, fname = mt5_internet_lab.generate_strategy_set(
                    strat, tier_id=tier, leverage=leverage, swap_free=swap_free, magic=magic
                )
            else:
                text, fname = mt5_internet_lab.generate_strategy_mql5(
                    strat, tier_id=tier, capital=capital, account_type=account_type,
                    leverage=leverage, swap_free=swap_free, magic=magic
                )
            raw_b = text.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Disposition", f'attachment; filename="{fname}"')
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(raw_b)))
            self.end_headers()
            self.wfile.write(raw_b)
            return

        if path == "/api/mt5-bots/download":
            sym = ((qs.get("symbol") or ["XAUUSD"])[0]).strip().upper()
            risk_mode = ((qs.get("risk_mode") or ["balanced"])[0]).strip().lower()
            fmt = ((qs.get("fmt") or ["mq5"])[0]).strip().lower()
            leverage = max(float((qs.get("leverage") or ["200"])[0] or 200.0), 1.0)
            account_type = ((qs.get("account_type") or ["standard"])[0]).strip().lower()
            swap_free = ((qs.get("swap_free") or ["1"])[0]).strip().lower() not in ("0", "false", "no")
            magic = int((qs.get("magic") or ["202600"])[0] or 202600)
            sim = _compute_mt5_sim_stdlib({
                "risk_mode": risk_mode,
                "leverage": leverage,
                "account_type": account_type,
                "swap_free": swap_free,
                "magic_number": magic,
            })
            bundle = sim["active"]
            if fmt == "master":
                text = bundle.get("master_mq5_code", "")
                fname = f"AlphaVault_Exness_Master_{risk_mode}.mq5"
            elif fmt == "set":
                a = (bundle.get("assets") or {}).get(sym) or next(iter((bundle.get("assets") or {}).values()))
                text = a.get("set_code", "")
                fname = f"AlphaVault_{sym}_{risk_mode}.set"
            else:
                a = (bundle.get("assets") or {}).get(sym) or next(iter((bundle.get("assets") or {}).values()))
                text = a.get("mq5_code", "")
                fname = f"AlphaVault_{sym}_MT5.mq5"
            raw_b = text.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Disposition", f'attachment; filename="{fname}"')
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(raw_b)))
            self.end_headers()
            self.wfile.write(raw_b)
            return

        if path == "/api/my-portfolio/cloud-sync/status":
            token, store_id = _vercel_blob_config()
            self._send_json(
                {
                    "configured": bool(token and store_id),
                    "provider": "vercel_blob_private",
                    "region": "sin1",
                }
            )
            return

        if path == "/api/my-portfolio/cloud-sync":
            token, store_id = _vercel_blob_config()
            if not token or not store_id:
                self._send_json({"configured": False, "error": "Cloud sync storage is not configured"}, status=503)
                return
            raw_key = (qs.get("key") or qs.get("sync_key") or [""])[0]
            try:
                vault_id = _portfolio_vault_id(raw_key)
                doc = _blob_read_portfolio(vault_id)
                self._send_json(
                    {
                        "configured": True,
                        "found": bool(doc),
                        "vault_hint": vault_id[:10],
                        "updated_at": doc.get("updated_at") if doc else None,
                        "server_saved_at": doc.get("server_saved_at") if doc else None,
                        "device_label": doc.get("device_label", "") if doc else "",
                        "data": doc,
                    }
                )
            except ValueError as exc:
                self._send_json({"error": str(exc)}, status=400)
            except Exception as exc:
                self._send_json({"error": f"ไม่สามารถอ่านข้อมูลจาก Cloud ได้: {exc}"}, status=502)
            return

        if path == "/api/my-portfolio/portfolios":
            self._send_json({"portfolios": [], "cloud_storage": "localStorage"})
            return

        if path == "/api/my-portfolio/trades":
            self._send_json({"trades": [], "portfolios": [], "cloud_storage": "localStorage"})
            return

        if path == "/api/cockpit/whale-flows":
            force = ((qs.get("refresh") or ["0"])[0]).strip() == "1"
            if not force:
                raw, gz = _load_snap_bytes("whale_flows.json")
                if raw is not None:
                    self._send_bytes(raw, "application/json; charset=utf-8", gz_body=gz)
                    return
            base = _load_snap("whale_flows.json") or {}
            fast = cockpit_pure.fetch_whale_fast_feeds_pure(timeout=8.0)
            if base.get("entities"):
                self._send_json(cockpit_pure.merge_whale_flows_live_pure(base, fast))
                return
            self._send_json(fast)
            return

        if path == "/api/cockpit/global-intel":
            force = ((qs.get("refresh") or ["0"])[0]).strip() == "1"
            if not force:
                raw, gz = _load_snap_bytes("global_intel.json")
                if raw is not None:
                    self._send_bytes(raw, "application/json; charset=utf-8", gz_body=gz)
                    return
            base = _load_snap("global_intel.json") or {}
            live = cockpit_pure.fetch_global_free_intel_pure(timeout=8.0, include_raw_histories=False)
            if live.get("live_count", 0) > 0:
                if base.get("source_audit_rows"):
                    self._send_json(cockpit_pure.merge_global_intel_live_pure(base, live))
                else:
                    self._send_json(live)
                return
            if base:
                self._send_json({**base, "fallback": True})
                return
            self._send_json({"error": "Global Free-Data Intel unavailable"}, status=503)
            return

        if path == "/api/cockpit/frontier-quant":
            force = ((qs.get("refresh") or ["0"])[0]).strip() == "1"
            if not force:
                raw, gz = _load_snap_bytes("frontier_quant.json")
                if raw is not None:
                    self._send_bytes(raw, "application/json; charset=utf-8", gz_body=gz)
                    return
            base = _load_snap("frontier_quant.json") or {}
            live = cockpit_pure.fetch_frontier_live_feeds_pure(timeout=5.0)
            if base.get("aci_conformal"):
                merged = cockpit_pure.merge_frontier_quant_live_pure(base, live)
                merged["consensus_preview"] = cockpit_pure.compute_cross_system_consensus_pure(
                    event_risk=_load_snap("event_risk_guard.json"),
                    cockpit_overview=_load_snap("cockpit_overview.json"),
                    ai_desk=_load_snap("ai_trading_desk.json"),
                    medsoopa=_load_snap("medsoopa_lab.json"),
                    global_intel=_load_snap("global_intel.json"),
                    whale_flows=_load_snap("whale_flows.json"),
                    frontier_quant=merged,
                )
                merged.setdefault("headline_kpis", {})["frontier_risk_score"] = merged["consensus_preview"].get("frontier_risk_score")
                self._send_json(merged)
                return
            if live.get("live_count", 0) > 0:
                self._send_json({"live_macro_feeds": live, "fallback": True})
                return
            self._send_json({"error": "Frontier Quant Lab snapshot unavailable"}, status=503)
            return

        if path == "/api/cockpit/quantleak-desk":
            force = ((qs.get("refresh") or ["0"])[0]).strip() == "1"
            if not force:
                raw, gz = _load_snap_bytes("quantleak_desk.json")
                if raw is not None:
                    self._send_bytes(raw, "application/json; charset=utf-8", gz_body=gz)
                    return
            base = _load_snap("quantleak_desk.json") or {}
            live = cockpit_pure.fetch_quantleak_live_feeds_pure(timeout=6.0)
            if base.get("dix_gex_vrp"):
                merged = cockpit_pure.merge_quantleak_desk_live_pure(base, live)
                self._send_json(merged)
                return
            if live.get("live_count", 0) > 0:
                self._send_json({"live_status": live, "fallback": True})
                return
            self._send_json({"error": "QuantLeak Institutional Desk snapshot unavailable"}, status=503)
            return

        if path == "/api/cockpit/sys19-desk":
            force = ((qs.get("refresh") or ["0"])[0]).strip() == "1"
            if not force:
                raw, gz = _load_snap_bytes("sys19_desk.json")
                if raw is not None:
                    self._send_bytes(raw, "application/json; charset=utf-8", gz_body=gz)
                    return
            base = _load_snap("sys19_desk.json") or {}
            live = internet_frontier_desk.fetch_all_live_feeds(timeout=6.0)
            if base.get("engines"):
                merged = internet_frontier_desk.merge_sys19_live_pure(base, live)
                self._send_json(merged)
                return
            if (live.get("live_status") or {}).get("live_count", 0) > 0:
                self._send_json({"live_status": live.get("live_status"), "fallback": True})
                return
            self._send_json({"error": "System 19 Global Frontier snapshot unavailable"}, status=503)
            return

        if path == "/api/cockpit/ai-desk/options":
            force = ((qs.get("refresh") or ["0"])[0]).strip() == "1"
            desk = _load_snap("ai_trading_desk.json") or {}
            cached_opts = desk.get("deribit_options") or {}
            if not force and any((v or {}).get("status") == "LIVE" for v in cached_opts.values()):
                self._send_json(
                    {
                        "generated_at": desk.get("generated_at"),
                        "currencies": [c for c in ("BTC", "ETH") if c in cached_opts],
                        "options": cached_opts,
                        "fallback": False,
                    }
                )
                return
            live = cockpit_pure.fetch_deribit_options_surface_pure(timeout=8.0)
            if any((v or {}).get("status") == "LIVE" for v in live.values()):
                self._send_json(
                    {
                        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                        "currencies": [c for c in ("BTC", "ETH") if c in live],
                        "options": live,
                        "fallback": False,
                    }
                )
                return
            self._send_json(
                {
                    "generated_at": desk.get("generated_at"),
                    "currencies": [c for c in ("BTC", "ETH") if c in cached_opts],
                    "options": cached_opts,
                    "fallback": True,
                }
            )
            return

        if path == "/api/alerts/settings":
            prev = _load_snap("alert_preview.json") or {"settings": webhook_alerts.sanitize_settings_for_ui({}), "history": [], "cloud_readonly": True}
            self._send_json(prev)
            return

        if path == "/api/alerts/history":
            self._send_json({"history": []})
            return

        self._send_json({"error": f"Not found: {path}"}, status=404)

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path or "/"
        body = self._read_json_body()

        if path == "/api/broker-planner/calculate":
            try:
                self._send_json(_compute_broker_plan_stdlib(body))
            except Exception as exc:
                self._send_json({"error": str(exc)}, status=400)
            return

        if path == "/api/exness-planner/calculate":
            try:
                self._send_json(_compute_exness_plan_stdlib(body))
            except Exception as exc:
                self._send_json({"error": str(exc)}, status=400)
            return

        if path == "/api/exness-planner/multi-stress":
            try:
                self._send_json(_compute_multi_exness_stress_stdlib(body))
            except Exception as exc:
                self._send_json({"error": str(exc)}, status=400)
            return

        if path == "/api/portfolio/overlay-simulate":
            try:
                self._send_json(_simulate_equity_overlays_stdlib(body))
            except Exception as exc:
                self._send_json({"error": str(exc)}, status=400)
            return

        if path == "/api/velocity-surge/simulate":
            rep = _load_snap("velocity_surge.json") or {}
            presets = rep.get("presets") or []
            req_mg = float(body.get("max_gross") or 2.0)
            req_btc = bool(body.get("include_btc", req_mg >= 1.1 or body.get("preset_id") != "surge_pure_1x"))
            matched = None
            pid = str(body.get("preset_id") or "").strip()
            if pid:
                matched = next((p for p in presets if p.get("id") == pid), None)
            if not matched and presets:
                matched = min(
                    presets,
                    key=lambda p: abs(float((p.get("params") or {}).get("max_gross", 1.0)) - req_mg)
                    + (0.4 if bool((p.get("params") or {}).get("include_btc", True)) != req_btc else 0.0),
                )
            out = dict(rep)
            if matched:
                out["active"] = {k: v for k, v in matched.items() if k not in ("id", "label_en", "label_th", "params")}
                out["params"] = matched.get("params") or rep.get("params")
            out["cloud_snapshot"] = True
            self._send_json(out)
            return

        if path == "/api/cockpit/trade-diff":
            ov = _load_snap("cockpit_overview.json") or {}
            lp = _load_snap("latest_prices.json") or {}
            mkey = str(body.get("strategy_key") or ov.get("default_strategy_key") or "velocity_surge_1x")
            model = (ov.get("models") or {}).get(mkey) or next(iter((ov.get("models") or {}).values()), {})
            fx = float(body.get("fx_usdthb") or ov.get("fx_usdthb") or lp.get("fx_usdthb") or 34.0)
            comm = float(body.get("commission_bps") if body.get("commission_bps") is not None else 10.0)
            min_trd = float(body.get("min_trade_usd") if body.get("min_trade_usd") is not None else 25.0)
            use_mp = bool(body.get("use_my_portfolio", True))
            actual_pos = body.get("actual_positions")
            if actual_pos is None:
                actual_pos = (ov.get("actual_positions") or []) if use_mp else []
            cap_thb = float(body.get("capital_thb") or 100000.0)
            extra_cash = float(body.get("extra_cash_usd") or 0.0)
            out = cockpit_pure.compute_trade_diff_ticket(
                target_weights=model.get("weights_pct") or {"SHY": 100.0},
                actual_positions=actual_pos,
                latest_prices=lp.get("prices") or {},
                extra_cash_usd=extra_cash,
                budget_usd=cap_thb / max(fx, 1.0),
                fx_usdthb=fx,
                commission_bps=comm,
                min_trade_usd=min_trd,
                strategy_label=model.get("label_th") or mkey,
                as_of_date=ov.get("as_of_date") or "",
                regime_label=ov.get("regime_label") or "",
                dd_brake_mult=float(model.get("dd_brake_mult") or 1.0),
                earnings_warnings=ov.get("earnings_warnings") or [],
            )
            self._send_json(out)
            return

        if path == "/api/cockpit/send-brief":
            res = webhook_alerts.dispatch_custom_brief(
                settings=body.get("settings") or {},
                title=str(body.get("title") or "📋 AlphaVault Morning Brief"),
                message_text=str(body.get("message") or ""),
            )
            self._send_json({**res, "cloud_stateless": True})
            return

        if path == "/api/cockpit/macro-shock":
            ov = _load_snap("cockpit_overview.json") or {}
            mkey = str(body.get("strategy_key") or "velocity_surge_1x")
            weights = body.get("weights") or ((ov.get("models") or {}).get(mkey) or {}).get("weights_pct") or {"SPY": 60, "TLT": 25, "GLD": 15}
            out = cockpit_pure.simulate_custom_macro_shock(
                portfolio_weights=weights,
                capital_thb=float(body.get("capital_thb") or 500000.0),
                fx_usdthb=float(body.get("fx_usdthb") or ov.get("fx_usdthb") or 34.0),
                shocks=body.get("shocks") or body,
            )
            self._send_json(out)
            return

        if path == "/api/cockpit/thai-reality/simulate":
            base = _load_snap("thai_reality.json") or {}
            sid = str(body.get("strategy_id") or base.get("default_strategy_id") or "SPY")
            st = next((x for x in (base.get("strategies") or []) if x.get("id") == sid), (base.get("strategies") or [{}])[0])
            out = cockpit_pure.simulate_thai_investor_reality(
                strategy_stats=st,
                fx_stats=base.get("fx_stats") or {},
                params=body,
            )
            self._send_json(out)
            return

        if path == "/api/dsl-builder/parse":
            lp = _load_snap("latest_prices.json") or {}
            known = list((lp.get("prices") or {}).keys())
            out = cockpit_pure.parse_strategy_prompt_pure(
                str(body.get("prompt") or ""),
                youtube_url=str(body.get("youtube_url") or ""),
                known_tickers=known,
            )
            self._send_json(out)
            return

        if path == "/api/dsl-builder/test":
            dp = _load_snap("dsl_presets.json") or {}
            presets = dp.get("presets") or []
            req_spec = body.get("dsl_spec") or body
            req_mode = str(req_spec.get("mode") or "").lower()
            matched = next(
                (p for p in presets if str(((p.get("result") or {}).get("dsl_spec") or {}).get("mode") or "").lower() == req_mode),
                presets[0] if presets else None,
            )
            if matched and isinstance(matched.get("result"), dict):
                self._send_json({**matched["result"], "cloud_snapshot": True, "matched_preset_label": matched.get("label_th", "")})
            else:
                self._send_json({"error": "No DSL preset snapshot found"}, status=404)
            return

        if path == "/api/cockpit/beta-hedge":
            qf = _load_snap("qf_lab.json") or {}
            profs = qf.get("ito_profiles") or []
            sid = str(body.get("strategy_id") or (profs[0]["id"] if profs else "SPY"))
            prof = next((p for p in profs if p.get("id") == sid), profs[0] if profs else {"beta": 1.0, "label_th": sid})
            out = cockpit_pure.simulate_beta_hedge_pure(
                portfolio_beta=float(body.get("portfolio_beta") if body.get("portfolio_beta") is not None else prof.get("beta", 0.6)),
                portfolio_value_usd=float(body.get("portfolio_value_usd") or 10000.0),
                target_beta=float(body.get("target_beta") if body.get("target_beta") is not None else 0.0),
                spy_price=float(qf.get("spy_price") or 580.0),
                us500_price=float(qf.get("us500_price") or 5800.0),
                fx_usdthb=float(qf.get("fx_usdthb") or 34.0),
                strategy_label=str(prof.get("label_th") or sid),
            )
            self._send_json(out)
            return

        if path == "/api/cockpit/ito-curve":
            qf = _load_snap("qf_lab.json") or {}
            profs = qf.get("ito_profiles") or []
            sid = str(body.get("strategy_id") or (profs[0]["id"] if profs else "SPY"))
            prof = next((p for p in profs if p.get("id") == sid), profs[0] if profs else {"cagr_pct": 14.0, "vol_pct": 17.0, "label_th": sid})
            out = cockpit_pure.compute_ito_leverage_curve_pure(
                cagr_pct=float(body.get("cagr_pct") if body.get("cagr_pct") is not None else prof.get("cagr_pct", 14.0)),
                vol_pct=float(body.get("vol_pct") if body.get("vol_pct") is not None else prof.get("vol_pct", 17.0)),
                rf_pct=float(body.get("rf_pct") if body.get("rf_pct") is not None else 3.5),
                strategy_label=str(prof.get("label_th") or sid),
            )
            self._send_json(out)
            return

        if path == "/api/cockpit/textbook-calc":
            tb = _load_snap("textbook_lab.json") or {}
            mode = str(body.get("mode") or "black_litterman").strip().lower()
            if mode == "fundamental_law":
                out = cockpit_pure.compute_fundamental_law_pure(
                    ic=float(body.get("ic") if body.get("ic") is not None else 0.05),
                    breadth=int(body.get("breadth") or 100),
                    tc=float(body.get("tc") if body.get("tc") is not None else 0.80),
                    active_vol_pct=float(body.get("active_vol_pct") if body.get("active_vol_pct") is not None else 12.0),
                )
            elif mode == "cppi":
                cl = tb.get("cppi_lab") or {}
                rets_map = cl.get("weekly_rets") or {}
                asset = str(body.get("asset") or cl.get("default_asset") or "QQQ").upper()
                if asset not in rets_map:
                    asset = str(cl.get("default_asset") or "QQQ")
                out = cockpit_pure.simulate_cppi_pure(
                    dates=cl.get("weekly_dates") or [],
                    risky_rets=rets_map.get(asset) or [],
                    rf_rets=rets_map.get("SHY") or [],
                    floor_pct=float(body.get("floor_pct") if body.get("floor_pct") is not None else 85.0),
                    multiplier=float(body.get("multiplier") if body.get("multiplier") is not None else 4.0),
                    asset_label=asset,
                )
            else:
                bl = tb.get("black_litterman") or {}
                views = {
                    "qqq_vs_spy_pct": float(body.get("qqq_vs_spy_pct") if body.get("qqq_vs_spy_pct") is not None else 2.0),
                    "gld_view_pct": float(body.get("gld_view_pct") if body.get("gld_view_pct") is not None else 8.0),
                    "btc_view_pct": float(body.get("btc_view_pct") if body.get("btc_view_pct") is not None else 18.0),
                }
                out = cockpit_pure.solve_black_litterman_pure(
                    assets=bl.get("assets") or [],
                    cov_ann=bl.get("cov_ann") or [],
                    w_mkt=bl.get("w_mkt") or [],
                    rf_pct=float(bl.get("rf_pct") if bl.get("rf_pct") is not None else 3.5),
                    delta=float(bl.get("delta") if bl.get("delta") is not None else 2.5),
                    tau=float(bl.get("tau") if bl.get("tau") is not None else 0.05),
                    views=views,
                    confidence_pct=float(body.get("confidence_pct") if body.get("confidence_pct") is not None else 50.0),
                )
            self._send_json(out)
            return

        if path == "/api/factory/blender/simulate":
            bl = _load_snap("strategy_blender.json") or {}
            meta_map = {s["id"]: s for s in (bl.get("strategies") or [])}
            mode = str(body.get("mode") or "blend").strip().lower()
            blend = cockpit_pure.simulate_strategy_blender_pure(
                strategy_ids=body.get("strategy_ids") or [],
                weights_pct=body.get("weights_pct") or [],
                monthly_dates=bl.get("monthly_dates") or [],
                strat_monthly_rets=bl.get("strat_monthly_rets") or {},
                spy_rets=bl.get("spy_rets") or [],
                shy_rets=bl.get("shy_rets") or [],
                latest_holdings=bl.get("latest_holdings") or {},
                strat_meta=meta_map,
                rebal_fee_bps=float(body.get("rebal_fee_bps") if body.get("rebal_fee_bps") is not None else 10.0),
                benchmark_monthly_rets=bl.get("benchmark_monthly_rets"),
                benchmark_meta=bl.get("benchmark_meta"),
            )
            if mode == "fire":
                out = cockpit_pure.simulate_fire_sequence_pure(
                    monthly_dates=bl.get("monthly_dates") or [],
                    blended_monthly_rets=blend.get("blended_monthly_rets") or [],
                    initial_thb=float(body.get("initial_thb") if body.get("initial_thb") is not None else 500000.0),
                    monthly_dca_thb=float(body.get("monthly_dca_thb") if body.get("monthly_dca_thb") is not None else 15000.0),
                    years_accum=int(body.get("years_accum") or 10),
                    years_retire=int(body.get("years_retire") or 20),
                    swr_pct=float(body.get("swr_pct") if body.get("swr_pct") is not None else 4.0),
                    inflation_pct=float(body.get("inflation_pct") if body.get("inflation_pct") is not None else 2.5),
                )
            else:
                out = {k: v for k, v in blend.items() if k != "blended_monthly_rets"}
            self._send_json(out)
            return

        if path == "/api/my-portfolio/attribution":
            bl = _load_snap("strategy_blender.json") or {}
            strat_rets = bl.get("strat_monthly_rets") or {}
            model_id = str(body.get("model_id") or "qf_ito_vol_drag_optimal").strip()
            if model_id not in strat_rets and strat_rets:
                model_id = next(iter(strat_rets.keys()))
            meta_map = {s["id"]: s for s in (bl.get("strategies") or [])}
            label = str((meta_map.get(model_id) or {}).get("short_name") or model_id)
            px_snap = _load_snap("latest_prices.json") or {}
            out = cockpit_pure.compute_portfolio_attribution_pure(
                trades=body.get("trades") or [],
                holdings=body.get("holdings") or [],
                model_label=label,
                model_monthly_dates=bl.get("monthly_dates") or [],
                model_monthly_rets=strat_rets.get(model_id) or [],
                latest_prices=body.get("latest_prices") or px_snap.get("prices") or {},
                fx_usdthb=float(body.get("fx_usdthb") or px_snap.get("fx_usdthb") or 34.5),
            )
            self._send_json(out)
            return

        if path == "/api/cockpit/ai-desk/replay":
            desk = _load_snap("ai_trading_desk.json") or {}
            sym = str(body.get("symbol") or "BTCUSD").upper()
            asset = (desk.get("assets") or {}).get(sym)
            if not asset:
                self._send_json({"error": f"Asset '{sym}' not found in snapshot"}, status=404)
                return
            fv = ((asset.get("committee") or {}).get("final_verdict")) or {}
            out = cockpit_pure.simulate_kronos_forecast_replay_pure(
                symbol=sym,
                last_price=float(asset.get("last_price") or 1.0),
                recent_daily_rets=asset.get("recent_daily_rets") or [],
                vol_scale=max(0.70, min(1.60, float(asset.get("vol_ratio") or 1.0))),
                horizon_days=int(body.get("horizon_days") or 20),
                side=str(body.get("side") or fv.get("pref_side") or "LONG"),
                entry_px=body.get("entry_px"),
                stop_px=body.get("stop_px"),
                t1_px=body.get("t1_px"),
                t2_px=body.get("t2_px"),
                n_paths=int(body.get("n_paths") or 1000),
            )
            self._send_json(out)
            return

        if path == "/api/cockpit/medsoopa-calc":
            mode = str(body.get("mode") or "bayesian").strip().lower()
            if mode == "fee_drag":
                ms = _load_snap("medsoopa_lab.json") or {}
                fds = ms.get("fee_drag_series") or {}
                asset = str(body.get("asset") or "SPY").upper()
                if asset == "BTCUSD" and fds.get("btc_dates"):
                    dates_arr = fds["btc_dates"]
                    rets_arr = fds["btc_rets"]
                else:
                    dates_arr = fds.get("dates") or []
                    m_map = fds.get("monthly_rets") or {}
                    rets_arr = m_map.get(asset) or m_map.get("SPY") or []
                    if asset not in m_map:
                        asset = "SPY"
                out = cockpit_pure.simulate_hwm_fee_drag_pure(
                    dates=dates_arr,
                    monthly_rets=rets_arr,
                    asset_label=asset,
                    mgmt_fee_pct=float(body.get("mgmt_fee_pct") if body.get("mgmt_fee_pct") is not None else 2.0),
                    perf_fee_pct=float(body.get("perf_fee_pct") if body.get("perf_fee_pct") is not None else 20.0),
                    capital_usd=float(body.get("capital_usd") or 10000.0),
                )
            else:
                out = cockpit_pure.simulate_bayesian_overfit_pure(
                    prior_pct=float(body.get("prior_pct") if body.get("prior_pct") is not None else 5.0),
                    power_pct=float(body.get("power_pct") if body.get("power_pct") is not None else 80.0),
                    alpha_pct=float(body.get("alpha_pct") if body.get("alpha_pct") is not None else 5.0),
                    n_trials=int(body.get("n_trials") or 50),
                )
            self._send_json(out)
            return

        if path == "/api/cockpit/frontier-calc":
            snap = _load_snap("frontier_quant.json") or {}
            if not snap.get("calc_presets"):
                self._send_json({"error": "Frontier Quant Lab snapshot unavailable"}, status=503)
                return
            try:
                out = cockpit_pure.run_frontier_calc_pure(snap, body)
                self._send_json(out)
            except Exception as exc:
                self._send_json({"error": str(exc)}, status=400)
            return

        if path == "/api/cockpit/quantleak-calc":
            snap = _load_snap("quantleak_desk.json") or {}
            if not snap.get("calc_presets"):
                self._send_json({"error": "QuantLeak Institutional Desk snapshot unavailable"}, status=503)
                return
            try:
                out = cockpit_pure.run_quantleak_calc_pure(snap, body)
                self._send_json(out)
            except Exception as exc:
                self._send_json({"error": str(exc)}, status=400)
            return

        if path == "/api/cockpit/sys19-calc":
            snap = _load_snap("sys19_desk.json") or {}
            if not snap.get("_calc_returns"):
                self._send_json({"error": "System 19 Global Frontier snapshot unavailable"}, status=503)
                return
            try:
                out = internet_frontier_desk.run_sys19_calc_pure(snap, body)
                self._send_json(out)
            except Exception as exc:
                self._send_json({"error": str(exc)}, status=400)
            return

        if path == "/api/mt5-analyzer/analyze":
            try:
                is_demo = bool(body.get("demo"))
                filename = str(body.get("filename") or ("AlphaVault_Demo_XAUUSD_H2.xlsx" if is_demo else "report.xlsx"))
                n_trials = int(body.get("n_trials") or 20)
                mc_paths = int(body.get("mc_paths") or 1000)
                extra_cost = float(body.get("extra_cost_per_lot") or 0.0)
                if is_demo:
                    raw_bytes = mt5_report_analyzer.build_demo_mt5_xlsx_bytes(thai=bool(body.get("thai_demo")))
                else:
                    b64 = str(body.get("file_b64") or "").strip()
                    if "," in b64 and b64.startswith("data:"):
                        b64 = b64.split(",", 1)[1]
                    if not b64:
                        raise ValueError("กรุณาอัปโหลดไฟล์รายงาน MT5 (.xlsx, .htm, .xml, .csv)")
                    raw_bytes = base64.b64decode(b64, validate=False)
                    if len(raw_bytes) > 4 * 1024 * 1024:
                        raise ValueError("ขนาดไฟล์เกิน 4 MB")
                out = mt5_report_analyzer.analyze_mt5_report_bytes(
                    raw_bytes,
                    filename=filename,
                    n_trials=n_trials,
                    mc_paths=mc_paths,
                    extra_cost_per_lot=extra_cost,
                    is_demo=is_demo,
                )
                self._send_json(out)
            except Exception as exc:
                self._send_json({"error": str(exc)}, status=400)
            return

        if path == "/api/mt5-analyzer/parse-asset":
            try:
                if body.get("demo_multi"):
                    self._send_json({"assets": mt5_report_analyzer.build_demo_multi_asset_entries()})
                    return
                filename = str(body.get("filename") or "report.xlsx")
                extra_cost = float(body.get("extra_cost_per_lot") or 0.0)
                if body.get("demo"):
                    raw_bytes = mt5_report_analyzer.build_demo_mt5_xlsx_bytes(thai=bool(body.get("thai_demo")))
                else:
                    b64 = str(body.get("file_b64") or "").strip()
                    if "," in b64 and b64.startswith("data:"):
                        b64 = b64.split(",", 1)[1]
                    if not b64:
                        raise ValueError("กรุณาอัปโหลดไฟล์รายงาน MT5 (.xlsx, .htm, .xml, .csv)")
                    raw_bytes = base64.b64decode(b64, validate=False)
                    if len(raw_bytes) > 4 * 1024 * 1024:
                        raise ValueError("ขนาดไฟล์เกิน 4 MB")
                out = {"asset": mt5_report_analyzer.parse_mt5_asset_bytes(raw_bytes, filename=filename, extra_cost_per_lot=extra_cost)}
                self._send_json(out)
            except Exception as exc:
                self._send_json({"error": str(exc)}, status=400)
            return

        if path == "/api/mt5-analyzer/portfolio":
            try:
                is_demo = bool(body.get("demo_multi"))
                assets = body.get("assets")
                if is_demo and not assets:
                    assets = mt5_report_analyzer.build_demo_multi_asset_entries()
                if not isinstance(assets, list) or not assets:
                    raise ValueError("กรุณาเพิ่มไฟล์รายงาน MT5 อย่างน้อย 1 ไฟล์ก่อนรันวัดผลพอร์ตรวม")
                out = mt5_report_analyzer.analyze_multi_asset_portfolio(
                    assets=assets,
                    shared_capital=float(body.get("shared_capital") or 10000.0),
                    combine_mode=str(body.get("combine_mode") or "auto"),
                    weight_scheme=str(body.get("weight_scheme") or "custom"),
                    overlap_only=bool(body.get("overlap_only")),
                    leverage=float(body.get("leverage") or 200.0),
                    n_trials=int(body.get("n_trials") or 20),
                    mc_paths=int(body.get("mc_paths") or 1000),
                    extra_cost_per_lot=float(body.get("extra_cost_per_lot") or 0.0),
                    is_demo=is_demo,
                )
                self._send_json(out)
            except Exception as exc:
                self._send_json({"error": str(exc)}, status=400)
            return

        if path == "/api/mt5-analyzer/alpha-lab":
            try:
                raw_bytes = None
                filename = str(body.get("filename") or "report.xlsx")
                is_demo = bool(body.get("demo"))
                is_demo_multi = bool(body.get("demo_multi"))
                assets = body.get("assets")
                if not is_demo and not is_demo_multi and not (isinstance(assets, list) and len(assets) >= 2):
                    b64 = str(body.get("file_b64") or "").strip()
                    if "," in b64 and b64.startswith("data:"):
                        b64 = b64.split(",", 1)[1]
                    if not b64:
                        raise ValueError("กรุณาอัปโหลดไฟล์รายงาน MT5 หรือโหลดตัวอย่างก่อนรัน Alpha Recovery Lab")
                    raw_bytes = base64.b64decode(b64, validate=False)
                    if len(raw_bytes) > 4 * 1024 * 1024:
                        raise ValueError("ขนาดไฟล์เกิน 4 MB")
                out = mt5_alpha_recovery.run_mt5_alpha_recovery_lab(
                    raw_bytes=raw_bytes,
                    filename=filename,
                    demo=is_demo,
                    demo_multi=is_demo_multi,
                    assets=assets if isinstance(assets, list) else None,
                    shared_capital=float(body.get("shared_capital") or 10000.0),
                    combine_mode=str(body.get("combine_mode") or "auto"),
                    weight_scheme=str(body.get("weight_scheme") or "custom"),
                    overlap_only=bool(body.get("overlap_only")),
                    leverage=float(body.get("leverage") or 200.0),
                    train_months=int(body.get("train_months") if body.get("train_months") is not None else 24),
                    objective=str(body.get("objective") or "sharpe_dd"),
                    hysteresis=float(body.get("hysteresis") if body.get("hysteresis") is not None else 0.08),
                    switch_cost_bps=float(body.get("switch_cost_bps") if body.get("switch_cost_bps") is not None else 10.0),
                    n_boot=int(body.get("n_boot") or 300),
                    extra_cost_per_lot=float(body.get("extra_cost_per_lot") or 0.0),
                )
                self._send_json(out)
            except Exception as exc:
                self._send_json({"error": str(exc)}, status=400)
            return

        if path == "/api/cockpit/expansion-calc":
            mode = str(body.get("mode") or "factor_combine").strip().lower()
            if mode == "funding_carry":
                inf = ((_load_snap("intraday_funding.json") or {}).get("funding_lab")) or {}
                out = cockpit_pure.simulate_funding_carry_pure(
                    dates=inf.get("dates") or [],
                    coin_daily_funding_pct=inf.get("coin_daily_pct") or {},
                    selected_coins=body.get("selected_coins") or list((inf.get("coin_daily_pct") or {}).keys()),
                    capital_usd=float(body.get("capital_usd") or 10000.0),
                    leverage=float(body.get("leverage") if body.get("leverage") is not None else 1.0),
                    fee_bps_rt=float(body.get("fee_bps_rt") if body.get("fee_bps_rt") is not None else 12.0),
                    neg_stop_pct=float(body.get("neg_stop_pct") if body.get("neg_stop_pct") is not None else -0.03),
                )
            elif mode == "survivorship":
                sd = ((_load_snap("survivorship_digest.json") or {}).get("survivorship_audit")) or {}
                rows = sd.get("rows") or []
                sid = str(body.get("strategy_id") or (rows[0]["id"] if rows else ""))
                r0 = next((r for r in rows if r["id"] == sid), rows[0] if rows else {"id": sid, "base_cagr_pct": 12.0, "base_vol_pct": 14.0, "base_sharpe": 0.9, "base_mdd_pct": -18.0, "avg_holdings": 12})
                out = cockpit_pure.simulate_survivorship_stress_pure(
                    {
                        "id": r0["id"],
                        "cagr_pct": r0["base_cagr_pct"],
                        "vol_pct": r0.get("base_vol_pct", 14.0),
                        "sharpe": r0["base_sharpe"],
                        "max_dd_pct": r0["base_mdd_pct"],
                    },
                    annual_bankruptcy_pct=float(body.get("annual_bankruptcy_pct") if body.get("annual_bankruptcy_pct") is not None else 2.0),
                    delist_loss_pct=float(body.get("delist_loss_pct") if body.get("delist_loss_pct") is not None else -90.0),
                    haircut_bps=float(body.get("haircut_bps") if body.get("haircut_bps") is not None else 100.0),
                    avg_holdings=int(body.get("avg_holdings") or r0.get("avg_holdings") or 12),
                )
            else:
                fl = _load_snap("factor_lab.json") or {}
                out = cockpit_pure.combine_factors_pure(
                    weights_map=body.get("weights_map") or fl.get("default_weights") or {},
                    factor_catalog=fl.get("factors") or [],
                    ic_corr_matrix=fl.get("ic_corr_matrix") or [],
                    stock_zscores=fl.get("stock_zscores") or {},
                )
            self._send_json(out)
            return

        if path == "/api/cockpit/weekly-digest/send":
            sd = _load_snap("survivorship_digest.json") or {}
            text = str(body.get("digest_text") or (sd.get("weekly_digest") or {}).get("digest_text") or "")
            res = webhook_alerts.dispatch_weekly_digest(body, text)
            self._send_json({**res, "cloud_stateless": True})
            return

        if path == "/api/quantpedia/shannon-sim":
            qp = _load_snap("quantpedia_screener.json") or {}
            wk = ((qp.get("shannon_crypto_audit") or {}).get("weekly_series")) or {}
            out = cockpit_pure.simulate_shannon_rebal_pure(
                weekly_dates=wk.get("dates") or [],
                weekly_returns=wk.get("returns") or [],
                coin_labels=wk.get("coins") or [],
                rebal_weeks=int(body.get("rebal_weeks") or 1),
                cash_pct=float(body.get("cash_pct") if body.get("cash_pct") is not None else 0.0),
                fee_bps=float(body.get("fee_bps") if body.get("fee_bps") is not None else 10.0),
            )
            self._send_json(out)
            return

        if path == "/api/quant-academy/calc":
            mode = str(body.get("mode") or "drawdown").strip().lower()
            if mode == "custom_rp":
                ac = _load_snap("quant_academy.json") or {}
                rp = ac.get("risk_parity_infographic") or {}
                out = cockpit_pure.compute_risk_contribution_pure(
                    weights_pct=body.get("weights_pct") or {},
                    assets=rp.get("assets") or ["SPY", "EFA", "GLD", "IEF"],
                    cov_ann=rp.get("cov_ann") or [],
                    mean_ann_pct=rp.get("mean_ann_pct") or [],
                )
            elif mode == "black_scholes":
                out = cockpit_pure.compute_black_scholes_pure(
                    spot=float(body.get("spot") or 100.0),
                    strike=float(body.get("strike") or 100.0),
                    days_to_exp=int(body.get("days_to_exp") or 45),
                    vol_pct=float(body.get("vol_pct") or 20.0),
                    rate_pct=float(body.get("rate_pct") if body.get("rate_pct") is not None else 4.5),
                    option_type=str(body.get("option_type") or "call"),
                )
            else:
                out = cockpit_pure.compute_drawdown_recovery_pure(
                    drawdown_pct=float(body.get("drawdown_pct") if body.get("drawdown_pct") is not None else -25.0),
                    expected_cagr_pct=float(body.get("expected_cagr_pct") if body.get("expected_cagr_pct") is not None else 12.0),
                    capital_usd=float(body.get("capital_usd") if body.get("capital_usd") is not None else 10000.0),
                    monthly_dca_usd=float(body.get("monthly_dca_usd") if body.get("monthly_dca_usd") is not None else 0.0),
                )
            self._send_json(out)
            return

        if path == "/api/dsl-builder/promote":
            self._send_json({
                "cloud_readonly": True,
                "message_th": "การบันทึกกลยุทธ์ DSL เข้าคลังถาวรต้องรันบนเครื่อง Local (python app.py) เพื่อบันทึกลง SQLite และรัน Python Backtest จริง",
            })
            return

        if path == "/api/alerts/evaluate":
            src = _load_snap("sources.json") or {}
            mp = _load_snap("market_pulse.json") or {}
            au = _load_snap("auto_sync_status.json") or {}
            dd_in = body.get("portfolio_dd_pct")
            port_dd = float(dd_in) if (dd_in is not None and str(dd_in).strip() != "") else None
            res = webhook_alerts.evaluate_system_alerts(
                auto_sync_status=au,
                feed_statuses=src.get("data_sources") or [],
                market_pulse=mp,
                portfolio_dd_pct=port_dd,
                settings=body if isinstance(body, dict) else {},
            )
            self._send_json({**res, "cloud_readonly": True, "history": []})
            return

        if path == "/api/alerts/test":
            res = webhook_alerts.dispatch_test_alert(body, custom_text=str(body.get("message") or ""))
            self._send_json({**res, "cloud_stateless": True, "history": []})
            return

        if path == "/api/alerts/settings":
            self._send_json(
                {
                    "error": "โหมด Cloud Free (Vercel) ไม่เก็บ Token/Webhook บนเซิร์ฟเวอร์ — สามารถกด 'ส่งทดสอบ' จากหน้านี้ได้ หรือบันทึกถาวรบน Local (python app.py) และตั้ง GitHub Secrets (TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID / DISCORD_WEBHOOK_URL) สำหรับแจ้งเตือนอัตโนมัติทุก 4 ชม.",
                    "cloud_readonly": True,
                },
                status=501,
            )
            return

        if path == "/api/mt5-bots/simulate":
            try:
                self._send_json(_compute_mt5_sim_stdlib(body))
            except Exception as exc:
                self._send_json({"error": str(exc)}, status=400)
            return

        if path == "/api/portfolio/build":
            port = _load_snap("default_portfolio.json")
            if port is None:
                self._send_json({"error": "Default HRP portfolio snapshot missing"}, status=500)
                return
            self._send_json(port)
            return

        if path == "/api/criteria":
            self._send_json(_reevaluate_overview_stdlib(body))
            return

        if path == "/api/papers/saved":
            self._send_json({"paper": body, "cloud_note": "Session preview (Cloud snapshot is read-only)"}, status=201)
            return

        if path == "/api/my-portfolio/cloud-sync":
            token, store_id = _vercel_blob_config()
            if not token or not store_id:
                self._send_json({"configured": False, "error": "Cloud sync storage is not configured"}, status=503)
                return
            try:
                vault_id = _portfolio_vault_id(body.get("sync_key") or body.get("key"))
                raw_data = body.get("data") if isinstance(body.get("data"), dict) else body
                doc = _sanitize_cloud_portfolio_doc(raw_data)
                _blob_write_portfolio(vault_id, doc)
                self._send_json(
                    {
                        "saved": True,
                        "configured": True,
                        "vault_hint": vault_id[:10],
                        "updated_at": doc["updated_at"],
                        "server_saved_at": doc["server_saved_at"],
                        "portfolios_count": len(doc["portfolios"]),
                        "trades_count": len(doc["trades"]),
                    }
                )
            except ValueError as exc:
                self._send_json({"error": str(exc)}, status=400)
            except Exception as exc:
                self._send_json({"error": f"ไม่สามารถบันทึกข้อมูลขึ้น Cloud ได้: {exc}"}, status=502)
            return

        if path == "/api/my-portfolio/portfolios":
            self._send_json({"portfolio": body, "saved": True, "cloud_storage": "localStorage"})
            return

        if path == "/api/my-portfolio/trades":
            self._send_json({"trade": body, "saved": True, "cloud_storage": "localStorage"})
            return

        if path == "/api/sources/schedule":
            st = dict(_load_snap("auto_sync_status.json") or {})
            self._send_json({"sync_settings": body, "auto_sync_status": st, "cloud_note": "Managed daily by GitHub Actions"})
            return

        if path == "/api/alpha-regen/cadence-study":
            snap = _load_snap("alpha_regen_cadence.json") or {}
            mode = str(body.get("mode") or "param").strip().lower()
            sid = str(body.get("strategy_id") or "ALL").strip()
            train_months = int(body.get("train_months") if body.get("train_months") is not None else 36)
            objective = str(body.get("objective") or "sharpe_dd").strip()
            hysteresis = float(body.get("hysteresis") if body.get("hysteresis") is not None else 0.05)
            switch_cost_bps = float(body.get("switch_cost_bps") if body.get("switch_cost_bps") is not None else 15.0)
            top_k = int(body.get("top_k") or 4)
            if mode == "strategy_swap":
                bl = _load_snap("strategy_blender.json") or {}
                meta_map = {s["id"]: s for s in (bl.get("strategies") or [])}
                out = cockpit_pure.simulate_strategy_swap_cadence_pure(
                    monthly_dates=bl.get("monthly_dates") or [],
                    strat_monthly_rets=bl.get("strat_monthly_rets") or {},
                    spy_rets=bl.get("spy_rets") or [],
                    shy_rets=bl.get("shy_rets") or [],
                    strat_meta=meta_map,
                    top_k=top_k,
                    eval_start="2015-01",
                    oos_start="2020-01",
                    train_months=train_months,
                    objective=objective,
                    hysteresis=hysteresis,
                    switch_cost_bps=switch_cost_bps,
                )
                self._send_json(out)
                return
            mkeys = snap.get("monthly_dates") or []
            spy_rets = snap.get("spy_rets") or []
            shy_rets = snap.get("shy_rets") or []
            grids = snap.get("grids") or {}
            if sid == "ALL" and grids:
                studies = [
                    cockpit_pure.simulate_param_cadence_pure(
                        strategy_id=gsid,
                        strategy_name=g["name_en"],
                        tier=g["tier"],
                        monthly_dates=mkeys,
                        cand_params=g["cand_params"],
                        cand_monthly_rets=g["cand_monthly_rets"],
                        spy_rets=spy_rets,
                        shy_rets=shy_rets,
                        eval_start="2012-01",
                        oos_start="2020-01",
                        train_months=train_months,
                        objective=objective,
                        hysteresis=hysteresis,
                        switch_cost_bps=switch_cost_bps,
                        n_boot=100,
                    )
                    for gsid, g in grids.items()
                ]
                self._send_json(cockpit_pure.aggregate_cadence_studies_pure(studies))
                return
            if sid in grids:
                g = grids[sid]
                self._send_json(
                    cockpit_pure.simulate_param_cadence_pure(
                        strategy_id=sid,
                        strategy_name=g["name_en"],
                        tier=g["tier"],
                        monthly_dates=mkeys,
                        cand_params=g["cand_params"],
                        cand_monthly_rets=g["cand_monthly_rets"],
                        spy_rets=spy_rets,
                        shy_rets=shy_rets,
                        eval_start="2012-01",
                        oos_start="2020-01",
                        train_months=train_months,
                        objective=objective,
                        hysteresis=hysteresis,
                        switch_cost_bps=switch_cost_bps,
                    )
                )
                return
            self._send_json(
                {
                    "cloud_fallback": True,
                    "message_th": "โหมด Cloud รองรับจำลองสด 8 กลยุทธ์หลัก + ภาพรวม + สลับตัวกลยุทธ์ทันที • สำหรับกลยุทธ์เฉพาะตัวอื่นๆ รัน python app.py บน Local ได้ครบทั้ง 69 ตัว",
                }
            )
            return

        if path.startswith("/api/alpha-regen/diagnose/"):
            sid = unquote(path[len("/api/alpha-regen/diagnose/") :].strip("/"))
            regen = _load_snap("alpha_regen.json") or {}
            plan = (regen.get("plans") or {}).get(sid)
            if plan:
                self._send_json({**plan, "cloud_snapshot": True})
                return
            gov = _load_snap("governance_summary.json") or {}
            row = next((r for r in (gov.get("strategies") or []) if r.get("id") == sid), None)
            if not row:
                self._send_json({"error": f"Strategy '{sid}' not found in snapshot"}, status=404)
                return
            self._send_json(
                {
                    "strategy_id": sid,
                    "name_en": row.get("name_en", sid),
                    "name_th": row.get("name_th", sid),
                    "branch_id": row.get("branch_id", ""),
                    "tier": row.get("tier", "GREEN"),
                    "deep_scanned": False,
                    "cloud_snapshot": True,
                    "current_metrics": {
                        "sharpe": row.get("sharpe"),
                        "oos_sharpe": row.get("oos_sharpe"),
                        "cagr_pct": row.get("cagr_pct"),
                        "max_dd_pct": row.get("max_drawdown_pct"),
                        "cusum": row.get("current_cusum"),
                        "sprt_status": row.get("sprt_status", "MONITORING"),
                        "params": {},
                    },
                    "primary_action": "KEEP",
                    "primary_headline_th": "โหมด Cloud Snapshot — รันสแกนจูนพารามิเตอร์สดได้บนเครื่อง Local (python app.py)",
                    "stage1_recalibration": {"status": "CLOUD_SNAPSHOT", "candidates_tested": 0, "verdict_th": "รันสแกนสดบนเครื่อง Local เพื่อจูนพารามิเตอร์ Walk-Forward"},
                    "stage2_replacements": [],
                    "stage3_challengers": [],
                }
            )
            return

        if path == "/api/alpha-regen/apply":
            self._send_json(
                {
                    "error": "โหมด Cloud Free (Vercel) แสดงผลแผนกู้คืน Alpha ล่าสุด • สามารถกดสลับกลยุทธ์ทดแทนเข้า HRP Factory ได้ทันที หรือรัน python app.py บน Local เพื่อบันทึกพารามิเตอร์ใหม่/สร้างกลยุทธ์ Challenger ถาวร",
                    "cloud_readonly": True,
                },
                status=501,
            )
            return

        if path.startswith("/api/strategies/") and path.endswith("/robustness"):
            sid = unquote(path[len("/api/strategies/") : -len("/robustness")].strip("/"))
            sfile = STRAT_DIR / f"{sid}.json"
            if not sfile.is_file():
                self._send_json({"error": f"Strategy '{sid}' not found"}, status=404)
                return
            try:
                strat_doc = json.loads(sfile.read_text(encoding="utf-8"))
                rob = ((strat_doc.get("backtest") or {}).get("metrics") or {}).get("robustness")
                if not rob:
                    self._send_json({"error": f"Robustness snapshot missing for '{sid}'"}, status=404)
                    return
                self._send_json({**rob, "cloud_snapshot": True})
            except Exception as exc:
                self._send_json({"error": str(exc)}, status=500)
            return

        self._send_json(
            {
                "error": "โหมด Cloud Free (Vercel) ใช้ดูผลล่าสุดและคำนวณ DCA สดเท่านั้น • หากต้องการรัน Python Backtest Simulate พารามิเตอร์ใหม่แบบสด กรุณารัน python app.py บนเครื่อง Local",
                "cloud_readonly": True,
            },
            status=501,
        )

    def do_DELETE(self) -> None:
        self._send_json({"deleted": True, "cloud_readonly": True})

    def log_message(self, format: str, *args: Any) -> None:
        pass
