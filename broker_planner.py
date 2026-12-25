"""100% US Stock & ETF Broker Converter and Initial / Monthly DCA Portfolio Allocator."""

from __future__ import annotations

import math
from typing import Any, Optional

import pandas as pd

from config import BROKER_ETF_PROXY_MAP, RISK_FREE_TICKER
from metrics import sanitize_json
from rebalance_tracker import classify_asset_bucket

DEFAULT_FX_THB_USD = 34.50

SUPPORTED_PLANNER_STRATEGIES: list[dict[str, str]] = [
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


def _normalize_to_100_cash(weights_pct: dict[str, float]) -> tuple[dict[str, float], bool]:
    """Scale levered or under-100% risky+SHY portfolio so cash-only weights sum cleanly to 100.0%."""
    cleaned = {k: max(0.0, float(v)) for k, v in weights_pct.items() if float(v) > 0.01}
    if not cleaned:
        return {RISK_FREE_TICKER: 100.0}, False

    risky_sum = sum(v for k, v in cleaned.items() if k != RISK_FREE_TICKER)
    shy_val = cleaned.get(RISK_FREE_TICKER, 0.0)
    was_levered = float(weights_pct.get(RISK_FREE_TICKER, 0.0)) < -0.5 or risky_sum > 100.5

    if was_levered and risky_sum > 0.0:
        scaled = {k: (v / risky_sum) * 100.0 for k, v in cleaned.items() if k != RISK_FREE_TICKER}
        return scaled, True

    total = sum(cleaned.values())
    if total <= 0.0:
        return {RISK_FREE_TICKER: 100.0}, was_levered
    if abs(total - 100.0) > 0.05:
        return {k: (v / total) * 100.0 for k, v in cleaned.items()}, was_levered
    return cleaned, was_levered


def convert_weights_to_broker_etf(
    weights_pct: dict[str, float],
    btc_mode: str = "ibit",
) -> tuple[dict[str, float], list[dict[str, Any]], dict[str, list[str]]]:
    """Convert raw asset weights (possibly with Forex/Commodity/BTCUSD) into US Stock & ETF weights."""
    mode = str(btc_mode or "ibit").strip().lower()
    if mode not in ("ibit", "mstr", "none"):
        mode = "ibit"

    cash_weights, _ = _normalize_to_100_cash(weights_pct)
    mapped: dict[str, float] = {}
    orig_sources: dict[str, list[str]] = {}
    notes: list[dict[str, Any]] = []
    seen_notes: set[tuple[str, str]] = set()
    removed_btc_wt = 0.0

    for raw_sym, wt in cash_weights.items():
        sym = str(raw_sym).strip().upper()
        if wt <= 0.01:
            continue
        if sym == "BTCUSD":
            if mode == "none":
                removed_btc_wt += wt
                if (sym, "REDISTRIBUTED") not in seen_notes:
                    seen_notes.add((sym, "REDISTRIBUTED"))
                    notes.append(
                        {
                            "from_ticker": "BTCUSD",
                            "to_ticker": "หุ้น/ETF ที่เหลือ",
                            "type": "ตัดออกและเกลี่ยน้ำหนัก",
                            "note_th": "โหมดไม่ถือ Crypto: เกลี่ยสัดส่วน BTC ไปใส่หุ้น/ETF อื่นตามสัดส่วน",
                        }
                    )
                continue
            target = "IBIT" if mode == "ibit" else "MSTR"
            meta = BROKER_ETF_PROXY_MAP["BTCUSD"]
            note_msg = (
                "iShares Bitcoin Trust Spot ETF (แทน Spot BTC)"
                if target == "IBIT"
                else "หุ้น Strategy (MSTR) ตัวแทน Bitcoin บนตลาด Nasdaq"
            )
            if (sym, target) not in seen_notes:
                seen_notes.add((sym, target))
                notes.append(
                    {
                        "from_ticker": sym,
                        "to_ticker": target,
                        "type": meta["asset_type"],
                        "note_th": note_msg,
                    }
                )
        elif sym in BROKER_ETF_PROXY_MAP:
            meta = BROKER_ETF_PROXY_MAP[sym]
            target = meta["etf"]
            if (sym, target) not in seen_notes and target != sym:
                seen_notes.add((sym, target))
                notes.append(
                    {
                        "from_ticker": sym,
                        "to_ticker": target,
                        "type": meta["asset_type"],
                        "note_th": meta["name_th"],
                    }
                )
        else:
            target = sym

        mapped[target] = mapped.get(target, 0.0) + float(wt)
        orig_sources.setdefault(target, [])
        if sym not in orig_sources[target]:
            orig_sources[target].append(sym)

    if removed_btc_wt > 0.0:
        cur_sum = sum(mapped.values())
        if cur_sum > 0.0:
            factor = 100.0 / cur_sum
            mapped = {k: v * factor for k, v in mapped.items()}
        else:
            mapped = {RISK_FREE_TICKER: 100.0}
            orig_sources[RISK_FREE_TICKER] = [RISK_FREE_TICKER]

    # Renormalize cleanly to 100.0%
    tot = sum(mapped.values())
    if tot > 0.0:
        mapped = {k: (v / tot) * 100.0 for k, v in mapped.items() if v > 0.01}

    return mapped, notes, orig_sources


def _latest_valid_price(prices: pd.DataFrame, ticker: str) -> float:
    """Return latest positive finite price for ticker, or 0.0 if absent."""
    sym = str(ticker).strip().upper()
    if prices is None or sym not in prices.columns:
        return 0.0
    s = pd.to_numeric(prices[sym], errors="coerce").dropna()
    s = s[s > 0.0]
    return round(float(s.iloc[-1]), 2) if len(s) else 0.0


def get_proxy_directory(prices: pd.DataFrame) -> list[dict[str, Any]]:
    """Return full US Stock/ETF substitution directory enriched with live prices."""
    rows: list[dict[str, Any]] = []
    for raw_sym, meta in BROKER_ETF_PROXY_MAP.items():
        etf_sym = meta["etf"]
        rows.append(
            {
                "from_ticker": raw_sym,
                "to_etf": etf_sym,
                "alt_tickers": meta["alt"],
                "asset_type": meta["asset_type"],
                "name_th": meta["name_th"],
                "etf_price_usd": _latest_valid_price(prices, etf_sym),
            }
        )
    return rows


def _extract_ledger_weights(ledger_row: dict[str, Any]) -> dict[str, float]:
    out = {
        str(h["ticker"]).upper(): float(h["weight_pct"])
        for h in (ledger_row.get("active_holdings") or [])
        if float(h.get("weight_pct", 0.0)) > 0.01
    }
    if not out:
        out[RISK_FREE_TICKER] = 100.0
    return out


def _adjust_rounding(items: list[dict[str, Any]], key: str, target_total: float, digits: int = 2) -> None:
    """Adjust the largest row by the tiny rounding residual so column sums match exactly."""
    if not items or target_total <= 0.0:
        return
    cur_sum = sum(float(r[key]) for r in items)
    diff = round(target_total - cur_sum, digits)
    if abs(diff) >= 0.01:
        max_row = max(items, key=lambda r: float(r[key]))
        max_row[key] = round(max(0.0, float(max_row[key]) + diff), digits)


def calculate_broker_allocation_plan(
    prices: pd.DataFrame,
    tracker_tracks: dict[str, Any],
    all_weather_rep: Optional[dict[str, Any]] = None,
    kelly_rep: Optional[dict[str, Any]] = None,
    req: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """Build 100% Stock/ETF portfolio allocation for initial capital and monthly DCA additions."""
    cfg = req or {}
    strategy_key = str(cfg.get("strategy_key", "kelly_etf_1x")).strip()
    if strategy_key not in {s["id"] for s in SUPPORTED_PLANNER_STRATEGIES}:
        strategy_key = "kelly_etf_1x"

    basis_mode = str(cfg.get("basis_mode", "last_active")).strip().lower()
    if basis_mode not in ("last_active", "live", "avg_12m"):
        basis_mode = "last_active"

    btc_mode = str(cfg.get("btc_mode", "ibit")).strip().lower()
    if btc_mode not in ("ibit", "mstr", "none"):
        btc_mode = "ibit"

    currency = str(cfg.get("currency", "THB")).strip().upper()
    if currency not in ("THB", "USD"):
        currency = "THB"

    fx_rate = max(float(cfg.get("fx_rate", DEFAULT_FX_THB_USD) or DEFAULT_FX_THB_USD), 1.0)
    raw_initial = max(float(cfg.get("initial_capital", 100000.0 if currency == "THB" else 10000.0) or 0.0), 0.0)
    raw_monthly = max(float(cfg.get("monthly_dca", 10000.0 if currency == "THB" else 500.0) or 0.0), 0.0)
    allow_fractional = bool(cfg.get("allow_fractional", True))
    dca_mode = str(cfg.get("dca_mode", "smart_rebalance")).strip().lower()
    if dca_mode not in ("smart_rebalance", "proportional"):
        dca_mode = "smart_rebalance"

    initial_usd = raw_initial / fx_rate if currency == "THB" else raw_initial
    initial_thb = raw_initial if currency == "THB" else raw_initial * fx_rate
    monthly_usd = raw_monthly / fx_rate if currency == "THB" else raw_monthly
    monthly_thb = raw_monthly if currency == "THB" else raw_monthly * fx_rate

    raw_weights: dict[str, float] = {}
    prev_raw_weights: dict[str, float] = {}
    live_signal_weights: dict[str, float] = {}
    snapshot_label = ""
    snapshot_date = str(prices.index[-1].strftime("%Y-%m-%d")) if len(prices) else ""
    hist_cagr = 12.0
    hist_sharpe = 0.90
    hist_dd = -18.0
    strategy_title = ""

    if strategy_key == "all_weather":
        aw = all_weather_rep or {}
        allocs = aw.get("allocations", [])
        raw_weights = {
            str(a["ticker"]).upper(): float(a.get("dynamic_cash_pct", 0.0))
            for a in allocs
            if float(a.get("dynamic_cash_pct", 0.0)) > 0.01
        }
        if not raw_weights:
            raw_weights = {"SPY": 30.0, "TLT": 40.0, "IEF": 15.0, "GLD": 7.5, "DBC": 7.5}
        live_signal_weights = dict(raw_weights)
        prev_raw_weights = dict(raw_weights)
        snapshot_date = str(aw.get("as_of_date") or snapshot_date)
        snapshot_label = f"สัญญาณ Dynamic Risk Parity ล่าสุด ({snapshot_date})"
        strategy_title = "⚖️ Ray Dalio All Weather Dynamic (ETF ล้วน 100%)"
        dyn_bt = next(
            (b for b in aw.get("backtest_comparison", []) if b.get("id") == "dalio_all_weather_dynamic"),
            {},
        )
        hist_cagr = float(dyn_bt.get("cagr_pct", 7.8) or 7.8)
        hist_sharpe = float(dyn_bt.get("sharpe", 0.87) or 0.87)
        hist_dd = float(dyn_bt.get("max_drawdown_pct", -11.5) or -11.5)
    else:
        tr = tracker_tracks.get(strategy_key) or tracker_tracks.get("kelly_etf_1x") or {}
        strategy_title = str(tr.get("title_th") or strategy_key)
        hist_cagr = float(tr.get("cagr_pct") or 20.0)
        hist_sharpe = float(tr.get("sharpe") or 1.1)
        hist_dd = float(tr.get("max_drawdown_pct") or -22.0)
        ledger = tr.get("monthly_tracker", {}).get("monthly_ledger") or []

        if ledger:
            live_row = ledger[0]
            live_signal_weights = _extract_ledger_weights(live_row)
            if basis_mode == "live":
                raw_weights = dict(live_signal_weights)
                prev_raw_weights = _extract_ledger_weights(ledger[1]) if len(ledger) > 1 else dict(raw_weights)
                snapshot_date = str(live_row.get("date") or snapshot_date)
                snapshot_label = f"สัดส่วนสัญญาณจริงล่าสุด ณ {live_row.get('month')} ({snapshot_date})"
            elif basis_mode == "avg_12m":
                sample = ledger[:12]
                acc: dict[str, float] = {}
                for row in sample:
                    w_m, _ = _normalize_to_100_cash(_extract_ledger_weights(row))
                    for tk, wt in w_m.items():
                        acc[tk] = acc.get(tk, 0.0) + wt / len(sample)
                raw_weights = acc
                prev_raw_weights = dict(acc)
                snapshot_date = str(live_row.get("date") or snapshot_date)
                snapshot_label = f"ค่าเฉลี่ยพอร์ต {len(sample)} เดือนล่าสุด (เหมาะวางแผน DCA ระยะยาว)"
            else:
                active_idx = next(
                    (idx_r for idx_r, r in enumerate(ledger) if float(r.get("gross_risky_pct", 0.0)) >= 20.0),
                    0,
                )
                target_row = ledger[active_idx]
                raw_weights = _extract_ledger_weights(target_row)
                prev_raw_weights = (
                    _extract_ledger_weights(ledger[active_idx + 1]) if active_idx + 1 < len(ledger) else dict(raw_weights)
                )
                snapshot_date = str(target_row.get("date") or snapshot_date)
                if active_idx == 0:
                    snapshot_label = f"สัดส่วน Risk-On ล่าสุด ณ {target_row.get('month')} ({snapshot_date})"
                else:
                    snapshot_label = (
                        f"แผนจัดสรรโหมดลงทุนล่าสุด ณ {target_row.get('month')} ({snapshot_date}) "
                        f"• หมายเหตุ: ล่าสุด {live_row.get('month')} พักเงินใน SHY {live_row.get('shy_pct', 100):.0f}%"
                    )
        else:
            raw_weights = {RISK_FREE_TICKER: 100.0}
            prev_raw_weights = {RISK_FREE_TICKER: 100.0}
            live_signal_weights = {RISK_FREE_TICKER: 100.0}

    _, was_levered_scaled = _normalize_to_100_cash(raw_weights)
    target_map, conversion_notes, orig_sources = convert_weights_to_broker_etf(raw_weights, btc_mode=btc_mode)
    prev_map, _, _ = convert_weights_to_broker_etf(prev_raw_weights, btc_mode=btc_mode)

    live_cash_norm, _ = _normalize_to_100_cash(live_signal_weights)
    live_shy_pct = round(float(live_cash_norm.get(RISK_FREE_TICKER, 0.0)), 1)
    if live_shy_pct >= 80.0:
        live_regime_note_th = (
            f"สัญญาณระบบ ณ ปัจจุบัน ({prices.index[-1].strftime('%Y-%m-%d') if len(prices) else '-'}) กำลังอยู่ในโหมดป้องกันความเสี่ยง "
            f"(ถือ SHY พันธบัตรสั้น {live_shy_pct:.0f}%): หากยึดตามสัญญาณจริงวันนี้ ให้พักเงินไว้ที่ SHY เพื่อรอจังหวะตลาดกลับเป็นขาขึ้น หรือใช้ 'แผนโหมดลงทุนล่าสุด / ค่าเฉลี่ย 12 เดือน' ด้านล่างเพื่อเตรียมตัว"
        )
    else:
        live_regime_note_th = (
            f"สัญญาณระบบ ณ ปัจจุบันกำลังเปิดรับความเสี่ยงปกติ (ถือ SHY เพียง {live_shy_pct:.0f}%): สามารถจัดพอร์ตตามสัดส่วนหุ้น & ETF ด้านล่างได้ทันที"
        )

    # Compute Initial Allocation rows
    sorted_tickers = sorted(target_map.items(), key=lambda z: z[1], reverse=True)
    initial_rows: list[dict[str, Any]] = []
    for sym, wt_pct in sorted_tickers:
        b_id, b_lbl, b_col = classify_asset_bucket(sym)
        px = _latest_valid_price(prices, sym)
        amt_usd = round(initial_usd * (wt_pct / 100.0), 2)
        amt_thb = round(initial_thb * (wt_pct / 100.0), 2)
        exact_sh = round(amt_usd / px, 4) if px > 0.0 else 0.0
        whole_sh = int(math.floor(amt_usd / px)) if px > 0.0 else 0
        whole_cost_usd = round(whole_sh * px, 2)
        whole_cost_thb = round(whole_cost_usd * fx_rate, 2)
        leftover_usd = round(max(0.0, amt_usd - whole_cost_usd), 2)
        srcs = orig_sources.get(sym, [sym])
        was_conv = any(s != sym for s in srcs)
        initial_rows.append(
            {
                "broker_ticker": sym,
                "orig_tickers": srcs,
                "was_converted": was_conv,
                "bucket": b_id,
                "bucket_label_th": b_lbl,
                "color": b_col,
                "weight_pct": round(wt_pct, 1),
                "price_usd": px,
                "amount_usd": amt_usd,
                "amount_thb": amt_thb,
                "exact_shares": exact_sh,
                "whole_shares": whole_sh,
                "whole_cost_usd": whole_cost_usd,
                "whole_cost_thb": whole_cost_thb,
                "leftover_usd": leftover_usd,
            }
        )

    _adjust_rounding(initial_rows, "amount_usd", initial_usd, digits=2)
    _adjust_rounding(initial_rows, "amount_thb", initial_thb, digits=2)

    # Compute Monthly DCA rows (both Proportional and Smart Drift-Fill Rebalance)
    total_after_dca_usd = initial_usd + monthly_usd
    raw_gaps: dict[str, float] = {}
    for sym, wt_pct in sorted_tickers:
        prev_usd = initial_usd * (float(prev_map.get(sym, 0.0)) / 100.0)
        target_usd = total_after_dca_usd * (wt_pct / 100.0)
        raw_gaps[sym] = target_usd - prev_usd

    pos_gap_sum = sum(g for g in raw_gaps.values() if g > 0.0)
    monthly_rows: list[dict[str, Any]] = []
    for r in initial_rows:
        sym = r["broker_ticker"]
        wt_pct = r["weight_pct"]
        px = r["price_usd"]
        prop_usd = round(monthly_usd * (wt_pct / 100.0), 2)
        prop_thb = round(monthly_thb * (wt_pct / 100.0), 2)

        gap = raw_gaps.get(sym, 0.0)
        if monthly_usd <= 0.0:
            smart_usd = 0.0
            smart_thb = 0.0
            drift_msg = "ไม่มีงบเติมรายเดือน"
        elif pos_gap_sum > 1e-6 and gap > 0.0:
            share_f = gap / pos_gap_sum
            smart_usd = round(monthly_usd * share_f, 2)
            smart_thb = round(monthly_thb * share_f, 2)
            prev_wt = prev_map.get(sym, 0.0)
            if prev_wt < 0.1:
                drift_msg = "🟢 เข้าใหม่ — เติมนำเพื่อเปิดตำแหน่ง"
            else:
                drift_msg = f"เติมเพิ่มน้ำหนัก ({prev_wt:.1f}% → {wt_pct:.1f}%)"
        elif pos_gap_sum > 1e-6:
            smart_usd = 0.0
            smart_thb = 0.0
            drift_msg = "⏸️ ชะลอเติมเดือนนี้ (น้ำหนักเดิมเกิน/เท่าเป้าแล้ว)"
        else:
            smart_usd = prop_usd
            smart_thb = prop_thb
            drift_msg = "กระจายเติมตามเป้า (พอร์ตสมดุลอยู่แล้ว)"

        prop_exact = round(prop_usd / px, 4) if px > 0.0 else 0.0
        prop_whole = int(math.floor(prop_usd / px)) if px > 0.0 else 0
        smart_exact = round(smart_usd / px, 4) if px > 0.0 else 0.0
        smart_whole = int(math.floor(smart_usd / px)) if px > 0.0 else 0

        monthly_rows.append(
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
                "prop_exact_shares": prop_exact,
                "prop_whole_shares": prop_whole,
                "smart_usd": smart_usd,
                "smart_thb": smart_thb,
                "smart_exact_shares": smart_exact,
                "smart_whole_shares": smart_whole,
                "drift_action_th": drift_msg,
            }
        )

    _adjust_rounding(monthly_rows, "prop_usd", monthly_usd, digits=2)
    _adjust_rounding(monthly_rows, "prop_thb", monthly_thb, digits=2)
    _adjust_rounding(monthly_rows, "smart_usd", monthly_usd, digits=2)
    _adjust_rounding(monthly_rows, "smart_thb", monthly_thb, digits=2)

    # Recompute exact_shares after residual adjustment so shares stay consistent
    for r in initial_rows:
        if r["price_usd"] > 0.0:
            r["exact_shares"] = round(r["amount_usd"] / r["price_usd"], 4)
            r["whole_shares"] = int(math.floor(r["amount_usd"] / r["price_usd"]))
            r["whole_cost_usd"] = round(r["whole_shares"] * r["price_usd"], 2)
            r["whole_cost_thb"] = round(r["whole_cost_usd"] * fx_rate, 2)
            r["leftover_usd"] = round(max(0.0, r["amount_usd"] - r["whole_cost_usd"]), 2)
    for r in monthly_rows:
        if r["price_usd"] > 0.0:
            r["prop_exact_shares"] = round(r["prop_usd"] / r["price_usd"], 4)
            r["prop_whole_shares"] = int(math.floor(r["prop_usd"] / r["price_usd"]))
            r["smart_exact_shares"] = round(r["smart_usd"] / r["price_usd"], 4)
            r["smart_whole_shares"] = int(math.floor(r["smart_usd"] / r["price_usd"]))

    # Bucket Summary
    bucket_agg: dict[str, dict[str, Any]] = {}
    for ir, mr in zip(initial_rows, monthly_rows):
        b_id = ir["bucket"]
        if b_id not in bucket_agg:
            bucket_agg[b_id] = {
                "bucket": b_id,
                "label_th": ir["bucket_label_th"],
                "color": ir["color"],
                "weight_pct": 0.0,
                "initial_usd": 0.0,
                "initial_thb": 0.0,
                "monthly_usd": 0.0,
                "monthly_thb": 0.0,
            }
        bucket_agg[b_id]["weight_pct"] = round(bucket_agg[b_id]["weight_pct"] + ir["weight_pct"], 1)
        bucket_agg[b_id]["initial_usd"] = round(bucket_agg[b_id]["initial_usd"] + ir["amount_usd"], 2)
        bucket_agg[b_id]["initial_thb"] = round(bucket_agg[b_id]["initial_thb"] + ir["amount_thb"], 2)
        m_u = mr["smart_usd"] if dca_mode == "smart_rebalance" else mr["prop_usd"]
        m_t = mr["smart_thb"] if dca_mode == "smart_rebalance" else mr["prop_thb"]
        bucket_agg[b_id]["monthly_usd"] = round(bucket_agg[b_id]["monthly_usd"] + m_u, 2)
        bucket_agg[b_id]["monthly_thb"] = round(bucket_agg[b_id]["monthly_thb"] + m_t, 2)

    bucket_summary = sorted(bucket_agg.values(), key=lambda z: z["weight_pct"], reverse=True)

    # Compound DCA Projections (1Y, 3Y, 5Y)
    cons_rate = min(max(hist_cagr * 0.65, 5.0), 18.0) / 100.0
    hist_rate = min(max(hist_cagr, 6.0), 30.0) / 100.0

    def _fv_monthly(init_v: float, dca_v: float, ann_r: float, years: int) -> float:
        r_m = (1.0 + ann_r) ** (1.0 / 12.0) - 1.0
        n_m = years * 12
        if r_m <= 1e-9:
            return init_v + dca_v * n_m
        return init_v * ((1.0 + r_m) ** n_m) + dca_v * (((1.0 + r_m) ** n_m - 1.0) / r_m)

    projections = [
        {
            "years": yr,
            "contributed_usd": round(initial_usd + monthly_usd * 12 * yr, 0),
            "contributed_thb": round(initial_thb + monthly_thb * 12 * yr, 0),
            "conservative_rate_pct": round(cons_rate * 100.0, 1),
            "conservative_usd": round(_fv_monthly(initial_usd, monthly_usd, cons_rate, yr), 0),
            "conservative_thb": round(_fv_monthly(initial_thb, monthly_thb, cons_rate, yr), 0),
            "historical_rate_pct": round(hist_rate * 100.0, 1),
            "historical_usd": round(_fv_monthly(initial_usd, monthly_usd, hist_rate, yr), 0),
            "historical_thb": round(_fv_monthly(initial_thb, monthly_thb, hist_rate, yr), 0),
        }
        for yr in (1, 3, 5)
    ]

    # Backtest comparison (1.0x ETF-Only vs 1.0x FX/Commodity)
    etf_comparison = None
    if kelly_rep and kelly_rep.get("etf_only_1x") and kelly_rep.get("cash_1x"):
        e1 = kelly_rep["etf_only_1x"]
        c1 = kelly_rep["cash_1x"]
        etf_comparison = {
            "etf_only_1x": e1,
            "cash_1x": c1,
        }

    whole_leftover_usd = round(sum(r["leftover_usd"] for r in initial_rows), 2)
    return sanitize_json(
        {
            "strategy_key": strategy_key,
            "strategy_title_th": strategy_title,
            "basis_mode": basis_mode,
            "btc_mode": btc_mode,
            "dca_mode": dca_mode,
            "allow_fractional": allow_fractional,
            "currency": currency,
            "fx_rate": round(fx_rate, 2),
            "initial_capital": round(raw_initial, 2),
            "monthly_dca": round(raw_monthly, 2),
            "initial_usd": round(initial_usd, 2),
            "initial_thb": round(initial_thb, 2),
            "monthly_usd": round(monthly_usd, 2),
            "monthly_thb": round(monthly_thb, 2),
            "snapshot_date": snapshot_date,
            "snapshot_label_th": snapshot_label,
            "live_regime_note_th": live_regime_note_th,
            "was_levered_scaled": was_levered_scaled,
            "cash_scaled_note_th": (
                "กลยุทธ์ที่เลือกมี Leverage > 100%: ระบบปรับสเกลพอร์ตเป็นเงินสด 100% (No Margin) เพื่อใช้กับโบรคหุ้น/ETF ทั่วไป"
                if was_levered_scaled
                else ""
            ),
            "stats": {
                "cagr_pct": round(hist_cagr, 2),
                "sharpe": round(hist_sharpe, 2),
                "max_drawdown_pct": round(hist_dd, 2),
                "asset_count": len(initial_rows),
                "whole_leftover_usd": whole_leftover_usd,
            },
            "conversion_notes": conversion_notes,
            "initial_rows": initial_rows,
            "monthly_rows": monthly_rows,
            "bucket_summary": bucket_summary,
            "projections": projections,
            "etf_comparison": etf_comparison,
            "proxy_directory": get_proxy_directory(prices),
        }
    )
