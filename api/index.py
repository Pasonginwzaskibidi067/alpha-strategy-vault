"""Vercel Free Pure-Python Stdlib Serverless Handler for AlphaVault Quant Lab (Zero Heavy Dependencies)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import gzip
from http.server import BaseHTTPRequestHandler
import json
import math
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, quote_plus, unquote, urlparse
import urllib.request
import xml.etree.ElementTree as ET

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
    {"id": "kelly_cash_1x", "label_th": "💵 1.0x Cash Compounder (แปลงเทียบ ETF ให้อัตโนมัติ)"},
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
    "/api/meta-strategy/report": "meta_strategy.json",
    "/api/all-weather/report": "all_weather.json",
    "/api/exness-nexus/report": "exness_nexus.json",
    "/api/clenow-adaptive/report": "clenow_adaptive.json",
    "/api/global-rotation/report": "global_rotation.json",
    "/api/kelly-compounder/report": "kelly_compounder.json",
    "/api/rebalance-tracker": "rebalance_tracker.json",
    "/api/broker-planner/meta": "broker_planner_meta.json",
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


def _search_papers_stdlib(q: str, source: str, limit: int) -> dict[str, Any]:
    results: list[dict[str, Any]] = []
    if source in ("all", "arxiv"):
        try:
            url = f"https://export.arxiv.org/api/query?search_query=all:{quote_plus(q)}&start=0&max_results={min(limit, 10)}"
            req = urllib.request.Request(url, headers={"User-Agent": "AlphaVaultQuantLab/1.2"})
            with urllib.request.urlopen(req, timeout=8) as resp:
                root = ET.fromstring(resp.read())
            ns = {"atom": "http://www.w3.org/2005/Atom"}
            for entry in root.findall("atom:entry", ns):
                title = (entry.findtext("atom:title", "", ns) or "").strip().replace("\n", " ")
                url_id = (entry.findtext("atom:id", "", ns) or "").strip()
                pub = (entry.findtext("atom:published", "", ns) or "")[:4]
                authors = ", ".join((a.findtext("atom:name", "", ns) or "").strip() for a in entry.findall("atom:author", ns)[:3])
                if title:
                    results.append({"paper_id": url_id.split("/")[-1], "title": title, "authors": authors or "arXiv", "year": pub, "source": "arXiv q-fin", "url": url_id, "oa_url": url_id, "abstract": (entry.findtext("atom:summary", "", ns) or "").strip().replace("\n", " ")[:320]})
        except Exception:
            pass

    if not results:
        cat = _load_snap("papers_catalog.json") or {}
        ql = q.strip().lower()
        for p in cat.get("papers") or []:
            hay = f"{p.get('title','')} {p.get('abstract','')} {p.get('authors','')}".lower()
            if not ql or ql in hay:
                results.append(p)
            if len(results) >= limit:
                break
    return {"query": q, "count": len(results), "papers": results[:limit]}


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
        raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        self._send_bytes(raw, "application/json; charset=utf-8", status=status)

    def _read_json_body(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0") or 0)
        if length <= 0:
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
            html = html.replace('href="/static/styles.css"', f'href="/static/styles.css?v={ver}"')
            html = html.replace('src="/static/app.js"', f'src="/static/app.js?v={js_ver}"')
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
                if source != "all" and p.get("source") != source:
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

        if path == "/api/sources/schedule":
            st = dict(_load_snap("auto_sync_status.json") or {})
            self._send_json({"sync_settings": body, "auto_sync_status": st, "cloud_note": "Managed daily by GitHub Actions"})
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
