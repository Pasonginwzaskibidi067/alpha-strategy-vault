"""Pure-Stdlib Live Trading Cockpit Calculation Engine (Zero Heavy Dependencies).

Shared identically by Local Tornado (`app.py`) and Vercel Serverless (`api/index.py`).
Covers:
1. Daily Execution Trade Diff Ticket + CSV Export + Morning Brief Generator
2. Custom Macro Shock Simulator (Bucket sensitivities + USD/THB offset + Hedge prescription)
3. Thai Investor Tax, WHT, Irish UCITS & USD/THB FX Reality Simulator
4. Safe Natural-Language & YouTube oEmbed Rule-to-DSL Parser (ZERO eval/exec)
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import itertools
import json
import math
import random
import re
import time
from typing import Any, Optional
import urllib.parse
import urllib.request

# ------------------------------------------------------------------------------
# Ticker Bucket Classification (for Shock Lab & Thai Reality)
# ------------------------------------------------------------------------------
_TECH_EQUITY = {"QQQ", "XLK", "NVDA", "AVGO", "CRWD", "PLTR", "MSFT", "AAPL", "META", "AMZN", "GOOGL", "TSLA", "NFLX", "MSTR"}
_BROAD_EQUITY = {"SPY", "DIA", "IWM", "EFA", "EEM", "XLF", "XLV", "XLI", "XLP", "XLU", "XLY", "XLB", "XLE"}
_BOND_LONG = {"TLT"}
_BOND_MID = {"IEF", "AGG", "LQD", "TIP", "BND"}
_BOND_SHORT = {"SHY", "BIL", "CASH"}
_GOLD_COMM = {"GLD", "SLV", "DBC", "USO", "CPER", "COPX", "UNG", "DBA", "AGRI", "XAUUSD", "XAGUSD", "USOIL", "COPPER"}
_CRYPTO = {"BTCUSD", "IBIT", "BITO", "CRYPTO:BTC", "CRYPTO:ETH", "CRYPTO:SOL"}
_REIT = {"VNQ", "EQIX", "DLR", "PLD", "WELL", "AMT", "SLG"}
_HY_BOND = {"HYG"}


def _bucket_and_sensitivity(ticker: str) -> tuple[str, dict[str, float]]:
    t = str(ticker or "").strip().upper()
    if t in _BOND_SHORT:
        return "cash_shy", {"eq": 0.0, "dur": 1.6, "gold": 0.0, "btc": 0.0}
    if t in _BOND_LONG:
        return "bond_long", {"eq": -0.05, "dur": 15.5, "gold": 0.05, "btc": 0.0}
    if t in _BOND_MID:
        return "bond_mid", {"eq": 0.02, "dur": 6.8, "gold": 0.02, "btc": 0.0}
    if t in _HY_BOND:
        return "bond_hy", {"eq": 0.38, "dur": 3.8, "gold": 0.0, "btc": 0.0}
    if t in _GOLD_COMM:
        if t in ("GLD", "XAUUSD"):
            return "gold_comm", {"eq": 0.0, "dur": 1.2, "gold": 1.0, "btc": 0.0}
        if t in ("SLV", "XAGUSD"):
            return "gold_comm", {"eq": 0.12, "dur": 0.8, "gold": 1.15, "btc": 0.0}
        return "gold_comm", {"eq": 0.30, "dur": 0.0, "gold": 0.45, "btc": 0.0}
    if t in _CRYPTO:
        return "crypto_btc", {"eq": 0.15, "dur": 0.0, "gold": 0.0, "btc": 1.0}
    if t in _REIT:
        return "reit", {"eq": 0.85, "dur": 4.5, "gold": 0.0, "btc": 0.0}
    if t in _TECH_EQUITY:
        beta = 1.35 if t in ("NVDA", "PLTR", "CRWD", "TSLA", "MSTR") else 1.18
        return "equity_tech", {"eq": beta, "dur": 0.6, "gold": 0.0, "btc": 0.12 if t == "MSTR" else 0.0}
    if t in _BROAD_EQUITY:
        beta = 0.72 if t in ("XLP", "XLU", "XLV") else (1.12 if t == "IWM" else 1.0)
        return "equity_broad", {"eq": beta, "dur": 0.2, "gold": 0.0, "btc": 0.0}
    # Default individual US stock
    return "equity_stock", {"eq": 1.08, "dur": 0.3, "gold": 0.0, "btc": 0.0}


# ------------------------------------------------------------------------------
# 1. Daily Execution Cockpit & Trade Diff Ticket
# ------------------------------------------------------------------------------
def compute_trade_diff_ticket(
    target_weights: dict[str, float],
    actual_positions: Optional[list[dict[str, Any]]] = None,
    latest_prices: Optional[dict[str, float]] = None,
    extra_cash_usd: float = 0.0,
    budget_usd: float = 0.0,
    fx_usdthb: float = 34.0,
    commission_bps: float = 10.0,
    min_trade_usd: float = 25.0,
    strategy_label: str = "Portfolio Model",
    as_of_date: str = "",
    regime_label: str = "",
    dd_brake_mult: float = 1.0,
    earnings_warnings: Optional[list[str]] = None,
) -> dict[str, Any]:
    """Compare actual holdings against target weights and produce executable BUY/SELL orders."""
    prices = {str(k).upper(): float(v) for k, v in (latest_prices or {}).items() if float(v or 0) > 0}
    targets_raw = {str(k).upper(): float(v) for k, v in (target_weights or {}).items() if abs(float(v or 0)) > 1e-4}
    t_sum = sum(max(v, 0.0) for v in targets_raw.values())
    if t_sum > 0:
        targets = {k: (max(v, 0.0) / t_sum) * 100.0 for k, v in targets_raw.items() if v > 0}
    else:
        targets = {"SHY": 100.0}

    actual_qty_map: dict[str, float] = {}
    actual_val_map: dict[str, float] = {}
    for pos in (actual_positions or []):
        tk = str(pos.get("ticker") or "").strip().upper()
        if not tk:
            continue
        qty = float(pos.get("qty") or 0.0)
        px = prices.get(tk) or float(pos.get("price") or pos.get("avg_cost") or 0.0)
        if qty != 0.0 and px > 0:
            actual_qty_map[tk] = actual_qty_map.get(tk, 0.0) + qty
            actual_val_map[tk] = actual_val_map.get(tk, 0.0) + qty * px
            if tk not in prices:
                prices[tk] = px

    holdings_val = sum(max(v, 0.0) for v in actual_val_map.values())
    cash_in = max(float(extra_cash_usd or 0.0), 0.0)
    total_equity_usd = holdings_val + cash_in
    if total_equity_usd <= 1.0:
        total_equity_usd = max(float(budget_usd or 3000.0), 100.0)

    fx = max(float(fx_usdthb or 34.0), 1.0)
    comm_rate = max(float(commission_bps or 0.0), 0.0) / 10000.0
    min_trd = max(float(min_trade_usd or 0.0), 0.0)

    all_tickers = sorted(set(targets.keys()) | set(actual_qty_map.keys()))
    rows: list[dict[str, Any]] = []
    l1_drift = 0.0
    buy_tot = 0.0
    sell_tot = 0.0
    fee_tot = 0.0

    for tk in all_tickers:
        px = prices.get(tk, 100.0 if tk == "SHY" else 0.0)
        a_qty = actual_qty_map.get(tk, 0.0)
        a_val = a_qty * px if px > 0 else actual_val_map.get(tk, 0.0)
        a_pct = (a_val / total_equity_usd) * 100.0 if total_equity_usd > 0 else 0.0
        t_pct = targets.get(tk, 0.0)
        drift = t_pct - a_pct
        l1_drift += abs(drift)

        t_val = (t_pct / 100.0) * total_equity_usd
        delta_usd = t_val - a_val
        t_qty = (t_val / px) if px > 0 else 0.0
        delta_qty = (delta_usd / px) if px > 0 else 0.0

        if abs(delta_usd) < min_trd or (abs(drift) < 0.35 and t_pct > 0 and a_pct > 0):
            action = "HOLD"
            reason = "ส่วนต่างต่ำกว่าเกณฑ์ขั้นต่ำ — ถือต่อลดค่าคอมฯ"
            est_fee = 0.0
        elif delta_usd > 0:
            action = "BUY"
            reason = "เปิดไม้ใหม่ตามสัญญาณ" if a_pct < 0.1 else f"เพิ่มน้ำหนักจาก {a_pct:.1f}% → {t_pct:.1f}%"
            est_fee = abs(delta_usd) * comm_rate
            buy_tot += delta_usd
            fee_tot += est_fee
        else:
            action = "SELL"
            reason = "ขายออกทั้งหมด (หลุดอันดับ/Stop)" if t_pct < 0.1 else f"ลดน้ำหนักจาก {a_pct:.1f}% → {t_pct:.1f}%"
            est_fee = abs(delta_usd) * comm_rate
            sell_tot += abs(delta_usd)
            fee_tot += est_fee

        rows.append(
            {
                "ticker": tk,
                "action": action,
                "actual_weight_pct": round(a_pct, 2),
                "target_weight_pct": round(t_pct, 2),
                "drift_pct": round(drift, 2),
                "price_usd": round(px, 2),
                "actual_qty": round(a_qty, 4),
                "target_qty": round(t_qty, 4),
                "delta_qty": round(delta_qty, 4),
                "delta_usd": round(delta_usd, 2),
                "delta_thb": round(delta_usd * fx, 0),
                "est_fee_usd": round(est_fee, 2),
                "reason_th": reason,
            }
        )

    order_pri = {"SELL": 0, "BUY": 1, "HOLD": 2}
    rows.sort(key=lambda r: (order_pri.get(r["action"], 9), -abs(r["delta_usd"])))

    trade_count = sum(1 for r in rows if r["action"] in ("BUY", "SELL"))
    csv_lines = ["Action,Ticker,DeltaQty,PriceUSD,DeltaUSD,DeltaTHB,TargetPct,ActualPct"]
    for r in rows:
        if r["action"] in ("BUY", "SELL"):
            csv_lines.append(
                f"{r['action']},{r['ticker']},{r['delta_qty']:.4f},{r['price_usd']:.2f},"
                f"{r['delta_usd']:.2f},{r['delta_thb']:.0f},{r['target_weight_pct']:.2f},{r['actual_weight_pct']:.2f}"
            )

    dt_lbl = as_of_date or datetime.now(timezone.utc).strftime("%Y-%m-%d")
    brief_lines = [
        f"📋 AlphaVault Morning Brief ({dt_lbl})",
        f"• กลยุทธ์อ้างอิง: {strategy_label}",
    ]
    if regime_label:
        brief_lines.append(f"• สภาวะตลาด: {regime_label} | DD Brake: {dd_brake_mult:.2f}x")
    brief_lines.append(
        f"• มูลค่าพอร์ต: ${total_equity_usd:,.0f} (฿{total_equity_usd * fx:,.0f} @ {fx:.2f}) | Drift รวม: {l1_drift * 0.5:.1f}%"
    )
    sells = [r for r in rows if r["action"] == "SELL"][:5]
    buys = [r for r in rows if r["action"] == "BUY"][:5]
    if sells:
        brief_lines.append("🔴 SELL / ลดสัดส่วน:")
        for r in sells:
            brief_lines.append(f"  - ขาย {r['ticker']} {abs(r['delta_qty']):.2f} หุ้น (${abs(r['delta_usd']):,.0f} / ฿{abs(r['delta_thb']):,.0f})")
    if buys:
        brief_lines.append("🟢 BUY / เพิ่มสัดส่วน:")
        for r in buys:
            brief_lines.append(f"  - ซื้อ {r['ticker']} {r['delta_qty']:.2f} หุ้น (${r['delta_usd']:,.0f} / ฿{r['delta_thb']:,.0f})")
    if not sells and not buys:
        brief_lines.append("✅ ไม่ต้องปรับพอร์ตวันนี้ (Drift ต่ำกว่าเกณฑ์ขั้นต่ำ)")
    if earnings_warnings:
        brief_lines.append("⚠️ เตือนงบออกใกล้ถึง:")
        for w in earnings_warnings[:4]:
            brief_lines.append(f"  - {w}")
    brief_lines.append(f"ค่าธรรมเนียมประมาณการ: ${fee_tot:.2f} (฿{fee_tot * fx:,.0f} @ {commission_bps:.0f} bps)")

    return {
        "strategy_label": strategy_label,
        "as_of_date": dt_lbl,
        "rows": rows,
        "summary": {
            "total_equity_usd": round(total_equity_usd, 2),
            "total_equity_thb": round(total_equity_usd * fx, 0),
            "holdings_usd": round(holdings_val, 2),
            "extra_cash_usd": round(cash_in, 2),
            "l1_drift_pct": round(l1_drift * 0.5, 2),
            "buy_total_usd": round(buy_tot, 2),
            "sell_total_usd": round(sell_tot, 2),
            "est_fee_usd": round(fee_tot, 2),
            "est_fee_thb": round(fee_tot * fx, 0),
            "trade_count": trade_count,
            "fx_usdthb": round(fx, 2),
        },
        "csv_text": "\n".join(csv_lines),
        "morning_brief_text": "\n".join(brief_lines),
    }


# ------------------------------------------------------------------------------
# 2. Custom Macro Shock Simulator
# ------------------------------------------------------------------------------
def simulate_custom_macro_shock(
    portfolio_weights: dict[str, float],
    capital_thb: float = 500000.0,
    fx_usdthb: float = 34.0,
    shocks: Optional[dict[str, float]] = None,
) -> dict[str, Any]:
    """Simulate instantaneous USD & THB portfolio P&L under custom macro shock sliders."""
    sk = shocks or {}
    eq_shock = float(sk.get("us_equity_pct", -20.0)) / 100.0
    dy = float(sk.get("bond_yield_bps", 100.0)) / 10000.0
    gold_shock = float(sk.get("gold_pct", 10.0)) / 100.0
    btc_shock = float(sk.get("btc_pct", -35.0)) / 100.0
    fx_shock = float(sk.get("usdthb_pct", 5.0)) / 100.0

    fx = max(float(fx_usdthb or 34.0), 1.0)
    cap_thb = max(float(capital_thb or 500000.0), 1000.0)
    cap_usd = cap_thb / fx

    w_raw = {str(k).upper(): max(float(v or 0.0), 0.0) for k, v in (portfolio_weights or {}).items() if float(v or 0.0) > 0}
    w_tot = sum(w_raw.values())
    weights = {k: (v / w_tot) for k, v in w_raw.items()} if w_tot > 0 else {"SPY": 0.6, "TLT": 0.3, "GLD": 0.1}

    bucket_totals: dict[str, dict[str, float]] = {}
    usd_ret = 0.0
    for tk, wt in weights.items():
        bname, sens = _bucket_and_sensitivity(tk)
        r_asset = (
            sens["eq"] * eq_shock
            - sens["dur"] * dy
            + sens["gold"] * gold_shock
            + sens["btc"] * btc_shock
        )
        r_asset = max(-0.92, min(1.50, r_asset))
        contrib = wt * r_asset
        usd_ret += contrib
        bt = bucket_totals.setdefault(bname, {"weight_pct": 0.0, "impact_pct": 0.0})
        bt["weight_pct"] += wt * 100.0
        bt["impact_pct"] += contrib * 100.0

    thb_ret = (1.0 + usd_ret) * (1.0 + fx_shock) - 1.0
    pnl_usd = cap_usd * usd_ret
    pnl_thb = cap_thb * thb_ret
    post_thb = cap_thb + pnl_thb

    # Compute exact shift to SHY/GLD needed to cap loss at -10% in USD terms
    loss_target = -0.10
    if usd_ret < loss_target:
        safe_ret = -1.6 * dy  # SHY approx return
        denom = max(safe_ret - usd_ret, 1e-4)
        shift_pct = min(90.0, max(5.0, ((loss_target - usd_ret) / denom) * 100.0))
        hedge_msg = f"ภายใต้ Shock นี้พอร์ตจะติดลบ {usd_ret * 100:.1f}% USD — หากต้องการจำกัดความเสียหายไม่เกิน -10% USD ควรลดสินทรัพย์เสี่ยงและย้ายราว {shift_pct:.0f}% ไปพักใน SHY/เงินสด (หรือ GLD เมื่อ Shock เกิดจากหุ้น+เงินเฟ้อ)"
    else:
        hedge_msg = f"พอร์ตทนต่อแรงกระแทกชุดนี้ได้ดี (USD {usd_ret * 100:+.1f}% / THB {thb_ret * 100:+.1f}%) ยังไม่ทะลุกรอบขาดทุน -10%"

    labels_th = {
        "equity_tech": "หุ้นเทคโนโลยี & AI",
        "equity_broad": "ดัชนีหุ้นตลาดกว้าง",
        "equity_stock": "หุ้นรายตัวสหรัฐฯ",
        "bond_long": "พันธบัตรยาว (TLT)",
        "bond_mid": "พันธบัตรกลาง/TIPS",
        "bond_hy": "หุ้นกู้ High Yield",
        "gold_comm": "ทองคำ & โภคภัณฑ์",
        "crypto_btc": "Bitcoin / Crypto",
        "reit": "อสังหาฯ REITs",
        "cash_shy": "เงินสด / SHY",
    }
    breakdown = [
        {
            "bucket": b,
            "label_th": labels_th.get(b, b),
            "weight_pct": round(v["weight_pct"], 1),
            "impact_usd_pct": round(v["impact_pct"], 2),
            "impact_thb": round((v["impact_pct"] / 100.0) * cap_thb, 0),
        }
        for b, v in sorted(bucket_totals.items(), key=lambda kv: -kv[1]["weight_pct"])
    ]

    return {
        "usd_impact_pct": round(usd_ret * 100.0, 2),
        "thb_impact_pct": round(thb_ret * 100.0, 2),
        "fx_offset_pct": round((thb_ret - usd_ret) * 100.0, 2),
        "capital_thb": round(cap_thb, 0),
        "pnl_usd": round(pnl_usd, 0),
        "pnl_thb": round(pnl_thb, 0),
        "post_value_thb": round(post_thb, 0),
        "shocks_applied": {
            "us_equity_pct": round(eq_shock * 100.0, 1),
            "bond_yield_bps": round(dy * 10000.0, 0),
            "gold_pct": round(gold_shock * 100.0, 1),
            "btc_pct": round(btc_shock * 100.0, 1),
            "usdthb_pct": round(fx_shock * 100.0, 1),
        },
        "bucket_breakdown": breakdown,
        "hedge_prescription_th": hedge_msg,
    }


# ------------------------------------------------------------------------------
# 3. Thai Investor Tax, WHT, UCITS & USD/THB FX Reality Simulator
# ------------------------------------------------------------------------------
def simulate_thai_investor_reality(
    strategy_stats: dict[str, Any],
    fx_stats: Optional[dict[str, Any]] = None,
    params: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """Deterministic multi-year THB wealth simulation with WHT, FX spread, FX drift & Thai tax."""
    p = params or {}
    fx = fx_stats or {}
    cagr_gross = float(strategy_stats.get("cagr_pct", 12.0)) / 100.0
    div_yield = max(0.0, min(0.10, float(strategy_stats.get("div_yield_pct", 1.5)) / 100.0))
    fx_cagr = float(fx.get("fx_cagr_pct", 0.5)) / 100.0
    cur_fx = max(float(fx.get("current_fx", 34.0)), 1.0)

    init_thb = max(float(p.get("initial_thb", 300000.0)), 1000.0)
    dca_thb = max(float(p.get("monthly_dca_thb", 15000.0)), 0.0)
    horizon = max(1, min(30, int(p.get("horizon_years", 10))))
    wrapper = str(p.get("wrapper", "US_ETF_WHT15")).upper()
    fx_mode = str(p.get("fx_mode", "UNHEDGED_THB")).upper()
    hedge_cost = max(0.0, min(0.08, float(p.get("fx_hedge_cost_pct", 2.2)) / 100.0))
    fx_spread = max(0.0, min(0.03, float(p.get("broker_fx_spread_pct", 0.25)) / 100.0))
    tax_mode = str(p.get("remittance_tax_mode", "DEFER_OVERSEAS")).upper()
    pit_rate = max(0.0, min(0.35, float(p.get("pit_bracket_pct", 15.0)) / 100.0))

    # Dividend WHT drag + Irish UCITS TER edge
    wht_rate = 0.30 if wrapper == "US_NO_W8BEN_30" else 0.15
    # Accumulating Irish UCITS (e.g. CSPX/VWRA) gets 15% US-Ireland treaty automatically + avoids US estate tax
    # Note: slight ongoing fee difference ~0.04% vs VOO/SPY
    ucits_ter_diff = 0.0004
    price_cagr_ex_div = cagr_gross - div_yield

    def _run_path(annual_ret: float, entry_spread: float, remit_rate_end: float, remit_annual_tax: float) -> tuple[list[float], float, float]:
        bal = init_thb * (1.0 - entry_spread)
        spread_paid = init_thb * entry_spread
        tax_paid_cum = 0.0
        contrib = init_thb
        series = [round(bal, 0)]
        r_m = (1.0 + annual_ret) ** (1.0 / 12.0) - 1.0
        for _yr in range(horizon):
            yr_start = bal
            for _m in range(12):
                bal = bal * (1.0 + r_m) + dca_thb * (1.0 - entry_spread)
                spread_paid += dca_thb * entry_spread
                contrib += dca_thb
            gain_yr = max(0.0, bal - yr_start - dca_thb * 12.0)
            if remit_annual_tax > 0.0 and gain_yr > 0.0:
                tx = gain_yr * remit_annual_tax
                bal -= tx
                tax_paid_cum += tx
            series.append(round(bal, 0))
        if remit_rate_end > 0.0:
            total_gain = max(0.0, bal - contrib)
            tx_end = total_gain * remit_rate_end
            bal -= tx_end
            tax_paid_cum += tx_end
            series[-1] = round(bal, 0)
        return series, spread_paid, tax_paid_cum

    r_gross_thb = (1.0 + cagr_gross) * (1.0 + fx_cagr) - 1.0
    r_unhedged_us = (1.0 + price_cagr_ex_div + div_yield * (1.0 - wht_rate)) * (1.0 + fx_cagr) - 1.0
    r_hedged_us = (price_cagr_ex_div + div_yield * (1.0 - wht_rate)) - hedge_cost
    r_ucits_unhedged = (1.0 + price_cagr_ex_div + div_yield * (1.0 - 0.15) - ucits_ter_diff) * (1.0 + fx_cagr) - 1.0

    remit_end = pit_rate if tax_mode == "REMIT_EFFECTIVE_15" else 0.0
    remit_ann = pit_rate if tax_mode == "REMIT_ANNUAL_PIT" else 0.0

    gross_s, _, _ = _run_path(r_gross_thb, 0.0, 0.0, 0.0)
    us_unh_s, us_sp, us_tx = _run_path(r_unhedged_us, fx_spread, remit_end, remit_ann)
    us_hdg_s, hdg_sp, hdg_tx = _run_path(r_hedged_us, fx_spread, remit_end, remit_ann)
    ucits_s, uc_sp, uc_tx = _run_path(r_ucits_unhedged, fx_spread, remit_end, remit_ann)

    # Active selected path
    if wrapper == "UCITS_IRELAND_15" and fx_mode == "UNHEDGED_THB":
        active_s, active_sp, active_tx, active_r = ucits_s, uc_sp, uc_tx, r_ucits_unhedged
    elif fx_mode == "FX_HEDGED":
        active_s, active_sp, active_tx, active_r = us_hdg_s, hdg_sp, hdg_tx, r_hedged_us
    else:
        active_s, active_sp, active_tx, active_r = us_unh_s, us_sp, us_tx, r_unhedged_us

    # Compute pure WHT drag vs zero-WHT unhedged
    no_wht_s, _, _ = _run_path((1.0 + cagr_gross) * (1.0 + fx_cagr) - 1.0, fx_spread, remit_end, remit_ann)
    wht_drag_thb = max(0.0, no_wht_s[-1] - (ucits_s[-1] if wrapper == "UCITS_IRELAND_15" else us_unh_s[-1]))

    # Compute pure FX effect (unhedged minus constant-FX zero-drift)
    zero_fx_s, _, _ = _run_path(price_cagr_ex_div + div_yield * (1.0 - wht_rate), fx_spread, remit_end, remit_ann)
    fx_effect_thb = active_s[-1] - zero_fx_s[-1]

    contrib_tot = init_thb + dca_thb * 12.0 * horizon
    final_net = active_s[-1]
    final_usd_equiv = final_net / max(cur_fx * ((1.0 + fx_cagr) ** horizon), 1.0)
    # Approximate money-weighted CAGR (fallback simple effective annualized if DCA heavy)
    net_cagr_pct = (((final_net / max(contrib_tot, 1.0)) ** (1.0 / horizon)) - 1.0) * 100.0 if dca_thb == 0 else (active_r * 100.0)

    estate_warn = (
        "หากถือหุ้น/ETF สหรัฐฯ (US-domiciled เช่น VOO, QQQ, หุ้นรายตัว) เกิน $60,000 (~฿"
        f"{int(60000 * cur_fx):,}) อาจมีความเสี่ยงภาษีมรดกสหรัฐฯ (US Estate Tax) สูงสุด 40% — "
        "กองทุน Irish UCITS (เช่น CSPX, VWRA) ไม่ติด US Estate Tax และได้สิทธิ WHT ปันผล 15% อัตโนมัติ"
    )

    return {
        "strategy_label": str(strategy_stats.get("label_th") or strategy_stats.get("id") or "Strategy"),
        "params": {
            "initial_thb": init_thb,
            "monthly_dca_thb": dca_thb,
            "horizon_years": horizon,
            "wrapper": wrapper,
            "fx_mode": fx_mode,
            "fx_hedge_cost_pct": round(hedge_cost * 100.0, 2),
            "broker_fx_spread_pct": round(fx_spread * 100.0, 2),
            "remittance_tax_mode": tax_mode,
            "pit_bracket_pct": round(pit_rate * 100.0, 1),
        },
        "summary": {
            "total_contributed_thb": round(contrib_tot, 0),
            "final_net_thb": round(final_net, 0),
            "final_usd_equiv": round(final_usd_equiv, 0),
            "gross_ref_thb": round(gross_s[-1], 0),
            "net_cagr_thb_pct": round(net_cagr_pct, 2),
            "wht_drag_thb": round(wht_drag_thb, 0),
            "fx_spread_cost_thb": round(active_sp, 0),
            "remittance_tax_thb": round(active_tx, 0),
            "fx_effect_thb": round(fx_effect_thb, 0),
            "ucits_final_thb": round(ucits_s[-1], 0),
            "us_wht15_final_thb": round(us_unh_s[-1], 0),
            "hedged_final_thb": round(us_hdg_s[-1], 0),
            "ucits_advantage_thb": round(ucits_s[-1] - us_unh_s[-1], 0),
        },
        "estate_tax_warning_th": estate_warn,
        "yearly_series": {
            "years": [f"ปี {i}" for i in range(horizon + 1)],
            "gross_usd_in_thb": gross_s,
            "unhedged_thb_net": us_unh_s,
            "hedged_thb_net": us_hdg_s,
            "ucits_ireland_net": ucits_s,
        },
    }


# ------------------------------------------------------------------------------
# 4. Safe Natural-Language & YouTube URL Rule-to-DSL Parser (ZERO eval/exec)
# ------------------------------------------------------------------------------
DSL_PRESET_PROMPTS: list[dict[str, Any]] = [
    {
        "id": "yt_rsi2_qqq_dip",
        "label_th": "📺 YouTube: QQQ RSI(2)<15 เหนือ SMA200",
        "prompt": "ซื้อ QQQ SPY เมื่อ RSI(2) ต่ำกว่า 15 และราคาเหนือ SMA(200) มิฉะนั้นพัก SHY ปรับรายวัน",
        "dsl_spec": {
            "name_en": "DSL YouTube RSI(2) Dip Buyer",
            "name_th": "ซื้อย่อ QQQ/SPY ด้วย RSI(2)<15 + เกราะ SMA200",
            "tickers": ["QQQ", "SPY"],
            "defensive_asset": "SHY",
            "mode": "indicator_gate",
            "rebalance": "daily",
            "weighting": "equal",
            "top_k": 2,
            "vol_target": 0.0,
            "rules": [
                {"indicator": "RSI", "window": 2, "op": "<", "threshold": 15.0},
                {"indicator": "PRICE_VS_SMA", "window": 200, "op": ">", "threshold": 0.0},
            ],
        },
    },
    {
        "id": "dual_mom_etf",
        "label_th": "⚡ Dual Momentum ETF Top-2 (126d)",
        "prompt": "คัด Top 2 จาก QQQ SPY EFA GLD TLT ที่โมเมนตัม MOM(126) สูงสุดและเป็นบวก ปรับรายเดือน มิฉะนั้นพัก SHY",
        "dsl_spec": {
            "name_en": "DSL Dual Momentum ETF Top-2",
            "name_th": "คัด Top-2 ETF โมเมนตัม 6 เดือน + เกราะเงินสด SHY",
            "tickers": ["QQQ", "SPY", "EFA", "GLD", "TLT"],
            "defensive_asset": "SHY",
            "mode": "momentum_rank",
            "rebalance": "monthly",
            "weighting": "inv_vol",
            "top_k": 2,
            "rank_indicator": "MOM",
            "rank_window": 126,
            "vol_target": 0.0,
            "rules": [{"indicator": "MOM", "window": 126, "op": ">", "threshold": 0.0}],
        },
    },
    {
        "id": "high52w_tech_rockets",
        "label_th": "🚀 52W-High Tech/AI Rockets Top-3",
        "prompt": "คัด Top 3 หุ้น AAPL MSFT NVDA AVGO META AMZN GOOGL ใกล้ High 52 สัปดาห์ PTH52 > 0.88 เหนือ SMA(150) ปรับรายเดือน ถ่วง inverse vol พัก SHY",
        "dsl_spec": {
            "name_en": "DSL 52W-High Tech/AI Rockets",
            "name_th": "คัดหุ้นเทค AI ใกล้จุดสูงสุด 52 สัปดาห์ Top-3",
            "tickers": ["AAPL", "MSFT", "NVDA", "AVGO", "META", "AMZN", "GOOGL"],
            "defensive_asset": "SHY",
            "mode": "momentum_rank",
            "rebalance": "monthly",
            "weighting": "inv_vol",
            "top_k": 3,
            "rank_indicator": "PTH52",
            "rank_window": 252,
            "vol_target": 0.18,
            "rules": [
                {"indicator": "PTH52", "window": 252, "op": ">", "threshold": 0.88},
                {"indicator": "PRICE_VS_SMA", "window": 150, "op": ">", "threshold": 0.0},
            ],
        },
    },
    {
        "id": "multi_ema_gold_btc_qqq",
        "label_th": "🟡 Weekly EMA Trend (BTC + GLD + QQQ + TLT)",
        "prompt": "ถือ BTCUSD GLD QQQ SPY TLT เมื่อราคาเหนือ EMA(60) และ MOM(63) > 0 ปรับรายสัปดาห์ ถ่วง inverse vol target vol 14% มิฉะนั้นพัก SHY",
        "dsl_spec": {
            "name_en": "DSL Weekly EMA Gold-BTC-Tech",
            "name_th": "ตามเทรนด์ EMA(60) รายสัปดาห์ (BTC + ทอง + เทค)",
            "tickers": ["BTCUSD", "GLD", "QQQ", "SPY", "TLT"],
            "defensive_asset": "SHY",
            "mode": "indicator_gate",
            "rebalance": "weekly",
            "weighting": "inv_vol",
            "top_k": 5,
            "vol_target": 0.14,
            "rules": [
                {"indicator": "PRICE_VS_EMA", "window": 60, "op": ">", "threshold": 0.0},
                {"indicator": "MOM", "window": 63, "op": ">", "threshold": 0.0},
            ],
        },
    },
]


def _fetch_youtube_oembed(url: str) -> Optional[dict[str, str]]:
    clean = str(url or "").strip()
    if not clean or ("youtube.com" not in clean and "youtu.be" not in clean):
        return None
    try:
        oembed_url = "https://www.youtube.com/oembed?url=" + urllib.parse.quote(clean, safe="") + "&format=json"
        req = urllib.request.Request(oembed_url, headers={"User-Agent": "AlphaVaultQuantLab/1.4"})
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return {
            "title": str(data.get("title") or "").strip(),
            "author_name": str(data.get("author_name") or "").strip(),
            "url": clean,
        }
    except Exception:
        return None


def _render_python_preview(spec: dict[str, Any]) -> str:
    lines = [
        f"# Auto-generated Safe DSL Strategy (Zero eval/exec • Strictly Causal T+1)",
        f"# Name: {spec.get('name_en')}",
        f"TICKERS = {spec.get('tickers')}",
        f"DEFENSIVE = '{spec.get('defensive_asset', 'SHY')}'",
        f"MODE = '{spec.get('mode', 'indicator_gate')}'  # rebalance='{spec.get('rebalance', 'monthly')}', weighting='{spec.get('weighting', 'equal')}'",
        f"TOP_K = {spec.get('top_k', 3)}",
        "RULES = [",
    ]
    for r in spec.get("rules") or []:
        lines.append(f"    {r},")
    lines.append("]")
    lines.append("# Executed strictly at T+1 close with 10 bps/side commission & SHY cash return")
    return "\n".join(lines)


def parse_strategy_prompt_pure(
    prompt: str,
    youtube_url: str = "",
    known_tickers: Optional[list[str]] = None,
) -> dict[str, Any]:
    """Safely parse Thai/English strategy rules or a YouTube URL into a typed DSL spec."""
    yt_meta = _fetch_youtube_oembed(youtube_url) if youtube_url else None
    combined = " ".join(x for x in [str(prompt or ""), (yt_meta or {}).get("title", "")] if x).strip()
    cl = combined.lower()
    cu = combined.upper()

    known_set = {t.upper() for t in (known_tickers or [])}
    if not known_set:
        known_set = {"SPY", "QQQ", "DIA", "IWM", "EFA", "EEM", "GLD", "SLV", "TLT", "IEF", "TIP", "SHY", "BIL", "VNQ", "DBC", "HYG", "LQD", "BTCUSD", "AAPL", "MSFT", "NVDA", "AVGO", "META", "AMZN", "GOOGL", "TSLA", "PLTR", "MRNA", "DIS", "V", "XLU", "XLK", "XLF", "XLV", "XLE"}

    tokens = re.findall(r"\b[A-Z]{1,6}(?:USD)?\b", cu)
    stop_words = {"SMA", "EMA", "RSI", "MOM", "ROC", "PTH", "ETF", "TOP", "VOL", "URL", "AND", "OR", "BUY", "THE", "FOR", "DAY", "USD", "THB", "MAX", "MIN", "NOT", "BTC", "ATH", "API", "AI", "DD", "MA", "W", "D"}
    found_tickers: list[str] = []
    for tok in tokens:
        if tok == "BTC" and "BTCUSD" in known_set and "BTCUSD" not in found_tickers:
            found_tickers.append("BTCUSD")
        elif tok in known_set and tok not in stop_words and tok not in found_tickers:
            found_tickers.append(tok)

    def_asset = "SHY"
    for cand_def in ("BIL", "SHY", "IEF", "TLT"):
        if re.search(rf"(พัก|safe|cash|defensive|ถือแทน|fallback)\s*{cand_def}", combined, flags=re.I):
            def_asset = cand_def
            break
    tickers = [t for t in found_tickers if t != def_asset]
    if not tickers:
        if "gold" in cl or "ทอง" in cl:
            tickers.extend(["GLD", "SPY"])
        if "btc" in cl or "bitcoin" in cl or "คริปโต" in cl:
            tickers.append("BTCUSD")
        if "nasdaq" in cl or "tech" in cl or "qqq" in cl:
            tickers.append("QQQ")
        if not tickers:
            tickers = ["QQQ", "SPY", "GLD", "TLT"]
    tickers = list(dict.fromkeys(tickers))[:12]

    # Rebalance cadence
    if any(k in cl for k in ("รายวัน", "daily", "ทุกวัน")):
        rebalance = "daily"
    elif any(k in cl for k in ("รายสัปดาห์", "weekly", "ทุกสัปดาห์", "5 day")):
        rebalance = "weekly"
    else:
        rebalance = "monthly"

    # Weighting
    weighting = "inv_vol" if any(k in cl for k in ("inverse", "inv_vol", "ผกผัน", "risk parity", "ตามความผันผวน")) else "equal"

    # Vol target
    vt_m = re.search(r"vol(?:atility)?\s*(?:target)?\s*(\d{1,2})\s*%?", cl)
    vol_target = (float(vt_m.group(1)) / 100.0) if vt_m and 5 <= int(vt_m.group(1)) <= 45 else 0.0

    # Top-K
    tk_m = re.search(r"top[\s\-]*(\d{1,2})", cl)
    top_k = max(1, min(len(tickers), int(tk_m.group(1)))) if tk_m else min(3, len(tickers))

    # Extract typed rules
    rules: list[dict[str, Any]] = []
    rsi_m = re.search(r"rsi\s*\(?\s*(\d{1,2})\s*\)?\s*(?:<|<=|ต่ำกว่า|under|below)\s*(\d{1,2})", cl)
    if rsi_m:
        rules.append({"indicator": "RSI", "window": max(2, int(rsi_m.group(1))), "op": "<", "threshold": float(rsi_m.group(2))})
    elif "rsi" in cl:
        rules.append({"indicator": "RSI", "window": 2, "op": "<", "threshold": 15.0})

    sma_m = re.search(r"sma\s*\(?\s*(\d{2,3})\s*\)?", cl)
    if sma_m:
        rules.append({"indicator": "PRICE_VS_SMA", "window": max(10, min(300, int(sma_m.group(1)))), "op": ">", "threshold": 0.0})

    ema_m = re.search(r"ema\s*\(?\s*(\d{1,3})\s*\)?", cl)
    if ema_m:
        rules.append({"indicator": "PRICE_VS_EMA", "window": max(5, min(250, int(ema_m.group(1)))), "op": ">", "threshold": 0.0})

    mom_m = re.search(r"(?:mom|momentum|roc)\s*\(?\s*(\d{2,3})\s*\)?", cl)
    if mom_m:
        mw = max(10, min(252, int(mom_m.group(1))))
        rules.append({"indicator": "MOM", "window": mw, "op": ">", "threshold": 0.0})

    pth_m = re.search(r"(?:pth52|52\s*(?:week|w)|high\s*52|ใกล้\s*high)", cl)
    if pth_m:
        thr_m = re.search(r"pth52\s*(?:>|>=)\s*(0\.\d{2})", cl)
        rules.append({"indicator": "PTH52", "window": 252, "op": ">", "threshold": float(thr_m.group(1)) if thr_m else 0.88})

    if not rules:
        if any(k in cl for k in ("pullback", "dip", "mean reversion", "ย่อ", "กลับตัว")):
            rules = [
                {"indicator": "RSI", "window": 2, "op": "<", "threshold": 20.0},
                {"indicator": "PRICE_VS_SMA", "window": 200, "op": ">", "threshold": 0.0},
            ]
        else:
            rules = [{"indicator": "MOM", "window": 126, "op": ">", "threshold": 0.0}]

    mode = "momentum_rank" if (tk_m or any(k in cl for k in ("คัด", "rank", "top", "แรงสุด", "dual momentum", "สูงสุด"))) else "indicator_gate"
    rank_ind = "PTH52" if pth_m else "MOM"
    rank_win = 252 if pth_m else (int(mom_m.group(1)) if mom_m else 126)

    title_base = (yt_meta or {}).get("title") or ("Custom DSL Strategy" if not combined else combined[:44])
    clean_name = re.sub(r"[^A-Za-z0-9\s\-\(\)]+", "", title_base).strip()[:48] or "Custom Rule DSL Strategy"

    dsl_spec: dict[str, Any] = {
        "name_en": f"DSL: {clean_name}",
        "name_th": f"กลยุทธ์ DSL: {title_base[:56]}",
        "tickers": tickers,
        "defensive_asset": def_asset,
        "mode": mode,
        "rebalance": rebalance,
        "weighting": weighting,
        "top_k": top_k,
        "rank_indicator": rank_ind,
        "rank_window": rank_win,
        "vol_target": vol_target,
        "rules": rules,
    }

    summary_parts = [
        f"จักรวาล: {', '.join(tickers)} (พักเงิน: {def_asset})",
        f"โหมด: {'จัดอันดับ Top-' + str(top_k) if mode == 'momentum_rank' else 'กรองเงื่อนไขถือ'}",
        f"ความถี่: {rebalance} • ถ่วงน้ำหนัก: {weighting}",
    ]
    if vol_target > 0:
        summary_parts.append(f"Vol Target: {vol_target * 100:.0f}%")

    warnings: list[str] = []
    if youtube_url and not yt_meta:
        warnings.append("ดึงชื่อวิดีโอจาก YouTube oEmbed ไม่ได้ ระบบจึงแปลงจากข้อความกติกาที่พิมพ์แทน")
    if not found_tickers:
        warnings.append(f"ไม่พบ Ticker ระบุชัดเจน จึงใช้ชุดเริ่มต้น {', '.join(tickers)} (แก้ไขได้ใน JSON)")

    return {
        "source_title": title_base,
        "youtube_meta": yt_meta,
        "dsl_spec": dsl_spec,
        "python_preview": _render_python_preview(dsl_spec),
        "rules_summary_th": " | ".join(summary_parts),
        "warnings": warnings,
    }


# ------------------------------------------------------------------------------
# 5. QuantFinanceToGo Pure-Stdlib Calculators (Part 86 Beta Hedge & Part 64 Itô Curve)
# ------------------------------------------------------------------------------
def simulate_beta_hedge_pure(
    portfolio_beta: float,
    portfolio_value_usd: float,
    target_beta: float = 0.0,
    spy_price: float = 580.0,
    us500_price: float = 5800.0,
    fx_usdthb: float = 34.0,
    strategy_label: str = "Portfolio",
) -> dict[str, Any]:
    """Compute exact index hedge (Short SPY / SH Inverse ETF / Exness US500 CFD) to hit target beta."""
    beta_cur = float(portfolio_beta if portfolio_beta is not None else 0.6)
    beta_tgt = max(-0.5, min(1.5, float(target_beta if target_beta is not None else 0.0)))
    val_usd = max(float(portfolio_value_usd or 10000.0), 100.0)
    spy_px = max(float(spy_price or 580.0), 1.0)
    us500_px = max(float(us500_price or (spy_px * 10.0)), 10.0)
    fx = max(float(fx_usdthb or 34.0), 1.0)

    delta_beta = beta_cur - beta_tgt
    hedge_notional_usd = delta_beta * val_usd  # positive = short market beta
    short_spy_shares = hedge_notional_usd / spy_px
    long_sh_usd = max(0.0, hedge_notional_usd)
    short_us500_lots = round(hedge_notional_usd / us500_px, 2)  # Exness US500 contract size = 1 index unit

    # Compare -20% SPY crash impact before vs after hedge
    spy_drop = -0.20
    unhedged_drop_usd = val_usd * beta_cur * spy_drop
    hedged_drop_usd = val_usd * beta_tgt * spy_drop
    saved_usd = hedged_drop_usd - unhedged_drop_usd

    if abs(delta_beta) < 0.02:
        note = f"Beta ปัจจุบัน ({beta_cur:.2f}) ใกล้เป้าหมาย ({beta_tgt:.2f}) แล้ว — ไม่จำเป็นต้องเปิด Hedge เพิ่ม"
    elif delta_beta > 0:
        note = (
            f"ลด Beta จาก {beta_cur:.2f} → {beta_tgt:.2f} ด้วย Hedge ${hedge_notional_usd:,.0f} "
            f"(Short SPY {short_spy_shares:.2f} หุ้น หรือซื้อ SH ${long_sh_usd:,.0f} หรือ Exness Short US500 {short_us500_lots:.2f} Lots) "
            f"— หาก SPY ร่วง -20% จะประหยัดขาดทุนได้ ฿{saved_usd * fx:,.0f}"
        )
    else:
        note = (
            f"เพิ่ม Beta จาก {beta_cur:.2f} → {beta_tgt:.2f} โดยเพิ่ม Long SPY ${abs(hedge_notional_usd):,.0f} "
            f"({abs(short_spy_shares):.2f} หุ้น หรือ Exness Long US500 {abs(short_us500_lots):.2f} Lots)"
        )

    return {
        "strategy_label": strategy_label,
        "portfolio_beta": round(beta_cur, 2),
        "target_beta": round(beta_tgt, 2),
        "delta_beta": round(delta_beta, 2),
        "portfolio_value_usd": round(val_usd, 2),
        "portfolio_value_thb": round(val_usd * fx, 0),
        "hedge_notional_usd": round(hedge_notional_usd, 2),
        "hedge_notional_thb": round(hedge_notional_usd * fx, 0),
        "short_spy_shares": round(short_spy_shares, 3),
        "long_sh_etf_usd": round(long_sh_usd, 2),
        "short_us500_lots": short_us500_lots,
        "unhedged_spy_drop20_usd": round(unhedged_drop_usd, 2),
        "hedged_spy_drop20_usd": round(hedged_drop_usd, 2),
        "crash_loss_saved_thb": round(saved_usd * fx, 0),
        "summary_th": note,
    }


def compute_ito_leverage_curve_pure(
    cagr_pct: float,
    vol_pct: float,
    rf_pct: float = 3.5,
    strategy_label: str = "Strategy",
) -> dict[str, Any]:
    """Itô's Lemma log-growth curve: g(L) = r_f + L*(mu - r_f) - 0.5 * L^2 * sigma^2."""
    g = float(cagr_pct or 10.0) / 100.0
    sig = max(float(vol_pct or 15.0) / 100.0, 0.02)
    rf = float(rf_pct if rf_pct is not None else 3.5) / 100.0

    var = sig * sig
    mu_arith = g + 0.5 * var
    excess = mu_arith - rf
    l_star = max(0.0, excess / var)
    half_kelly = 0.5 * l_star
    max_net_g = rf + l_star * excess - 0.5 * (l_star ** 2) * var

    levs: list[float] = []
    gross_arr: list[float] = []
    drag_arr: list[float] = []
    net_arr: list[float] = []
    for k in range(16):  # 0.0 .. 3.0 step 0.2
        L = round(k * 0.2, 1)
        gr = rf + L * excess
        dr = -0.5 * (L * L) * var
        nt = gr + dr
        levs.append(L)
        gross_arr.append(round(gr * 100.0, 2))
        drag_arr.append(round(dr * 100.0, 2))
        net_arr.append(round(nt * 100.0, 2))

    # Vol drag at 1.0x
    drag_1x_pct = -0.5 * var * 100.0
    note = (
        f"ตามกฎของ Itô ({strategy_label}): Volatility Drag ที่ 1.0x = {drag_1x_pct:.2f}%/ปี | "
        f"จุดทบต้นสูงสุด Full-Kelly L* = {l_star:.2f}x (คาด {max_net_g * 100:.1f}%/ปี) | "
        f"ระดับปลอดภัยสถาบัน Half-Kelly = {half_kelly:.2f}x (หากกู้เกิน 2L* = {2 * l_star:.2f}x พอร์ตจะเริ่มเสื่อมจากความผันผวน)"
    )

    return {
        "strategy_label": strategy_label,
        "cagr_pct": round(g * 100.0, 2),
        "vol_pct": round(sig * 100.0, 2),
        "rf_pct": round(rf * 100.0, 2),
        "mu_arith_pct": round(mu_arith * 100.0, 2),
        "vol_drag_1x_pct": round(drag_1x_pct, 2),
        "optimal_leverage_lstar": round(l_star, 2),
        "half_kelly_leverage": round(half_kelly, 2),
        "ruin_cliff_2lstar": round(2.0 * l_star, 2),
        "max_growth_pct": round(max_net_g * 100.0, 2),
        "curve": {
            "leverages": levs,
            "gross_drift_pct": gross_arr,
            "vol_drag_pct": drag_arr,
            "net_compound_pct": net_arr,
        },
        "explanation_th": note,
    }


def simulate_shannon_rebal_pure(
    weekly_dates: list[str],
    weekly_returns: list[list[float]],
    coin_labels: list[str],
    rebal_weeks: int = 1,
    cash_pct: float = 0.0,
    fee_bps: float = 10.0,
    cash_yield_ann_pct: float = 3.5,
) -> dict[str, Any]:
    """Pure-stdlib Quantpedia #0701 Shannon's Demon / Crypto Rebalancing Premium simulator."""
    rb_w = max(1, min(26, int(rebal_weeks or 1)))
    c_pct = max(0.0, min(50.0, float(cash_pct if cash_pct is not None else 0.0)))
    fee = max(0.0, min(50.0, float(fee_bps if fee_bps is not None else 10.0)))
    rf_ann = max(0.0, min(15.0, float(cash_yield_ann_pct if cash_yield_ann_pct is not None else 3.5)))

    n_weeks = len(weekly_returns)
    n_coins = len(coin_labels)
    if n_weeks == 0 or n_coins == 0:
        return {
            "rebal_cagr_pct": 0.0,
            "bh_cagr_pct": 0.0,
            "premium_pct": 0.0,
            "rebal_sharpe": 0.0,
            "bh_sharpe": 0.0,
            "rebal_mdd_pct": 0.0,
            "bh_mdd_pct": 0.0,
            "ann_turnover_pct": 0.0,
            "rebal_weeks": rb_w,
            "cash_pct": round(c_pct, 1),
            "fee_bps": round(fee, 1),
            "summary_th": "ไม่มีข้อมูลคริปโตเพียงพอสำหรับการจำลอง",
            "chart": {"dates": [], "rebal_eq": [], "bh_eq": []},
        }

    cash_frac = c_pct / 100.0
    risky_each = (1.0 - cash_frac) / float(n_coins)
    w_target = [risky_each] * n_coins + [cash_frac]
    rf_wk = (1.0 + rf_ann / 100.0) ** (1.0 / 52.0) - 1.0
    cost_rate = fee / 10000.0
    n_yr = max(n_weeks / 52.0, 1.0 / 52.0)

    w_bh = list(w_target)
    w_rb = list(w_target)
    eq_bh = 100.0
    eq_rb = 100.0
    peak_bh = 100.0
    peak_rb = 100.0
    mdd_bh = 0.0
    mdd_rb = 0.0
    rets_bh: list[float] = []
    rets_rb: list[float] = []
    eq_bh_hist: list[float] = [100.0]
    eq_rb_hist: list[float] = [100.0]
    dates_hist: list[str] = [str(weekly_dates[0]) if weekly_dates else "start"]
    tot_turnover = 0.0

    for k, row in enumerate(weekly_returns):
        r_vec = [float(row[j]) if j < len(row) else 0.0 for j in range(n_coins)] + [rf_wk]

        # Buy & Hold (drifting weights, never rebalanced)
        pr_bh = sum(w_bh[j] * r_vec[j] for j in range(n_coins + 1))
        denom_bh = max(1.0 + pr_bh, 1e-9)
        w_bh = [w_bh[j] * (1.0 + r_vec[j]) / denom_bh for j in range(n_coins + 1)]
        eq_bh *= 1.0 + pr_bh
        if eq_bh > peak_bh:
            peak_bh = eq_bh
        dd_bh = (eq_bh / peak_bh - 1.0) * 100.0
        if dd_bh < mdd_bh:
            mdd_bh = dd_bh
        rets_bh.append(pr_bh)
        eq_bh_hist.append(round(eq_bh, 2))

        # Periodic Rebalance (Shannon's Demon)
        pr_rb = sum(w_rb[j] * r_vec[j] for j in range(n_coins + 1))
        denom_rb = max(1.0 + pr_rb, 1e-9)
        w_rb = [w_rb[j] * (1.0 + r_vec[j]) / denom_rb for j in range(n_coins + 1)]
        net_rb = pr_rb
        if (k + 1) % rb_w == 0:
            # Exact one-way drift turnover across risky coins only (cash residual free)
            to_oneway = 0.5 * sum(abs(w_rb[j] - w_target[j]) for j in range(n_coins + 1))
            cost = to_oneway * cost_rate
            tot_turnover += to_oneway
            net_rb = pr_rb - cost
            w_rb = list(w_target)
        eq_rb *= 1.0 + net_rb
        if eq_rb > peak_rb:
            peak_rb = eq_rb
        dd_rb = (eq_rb / peak_rb - 1.0) * 100.0
        if dd_rb < mdd_rb:
            mdd_rb = dd_rb
        rets_rb.append(net_rb)
        eq_rb_hist.append(round(eq_rb, 2))

        dt_lbl = str(weekly_dates[k]) if k < len(weekly_dates) else f"W{k+1}"
        dates_hist.append(dt_lbl)

    def _stats(eq_end: float, r_list: list[float]) -> tuple[float, float]:
        cagr = ((max(eq_end, 1e-6) / 100.0) ** (1.0 / n_yr) - 1.0) * 100.0
        ex = [r - rf_wk for r in r_list]
        mean_ex = sum(ex) / len(ex)
        var_ex = sum((x - mean_ex) ** 2 for x in ex) / max(len(ex) - 1, 1)
        std_ex = math.sqrt(max(var_ex, 0.0))
        sharpe = (mean_ex / std_ex) * math.sqrt(52.0) if std_ex > 1e-9 else 0.0
        return cagr, sharpe

    bh_cagr, bh_sr = _stats(eq_bh, rets_bh)
    rb_cagr, rb_sr = _stats(eq_rb, rets_rb)
    prem = rb_cagr - bh_cagr
    ann_to = (tot_turnover / n_yr) * 100.0

    # Downsample chart to <= 140 points preserving endpoints
    n_pts = len(dates_hist)
    if n_pts > 140:
        step = (n_pts - 1) / 139.0
        idxs = sorted({min(n_pts - 1, int(round(i * step))) for i in range(140)})
    else:
        idxs = list(range(n_pts))

    freq_lbl = f"ทุก {rb_w} สัปดาห์" if rb_w > 1 else "รายสัปดาห์ (1w)"
    summary_th = (
        f"รีบาลานซ์ {freq_lbl} ({', '.join(c.replace('CRYPTO:', '') for c in coin_labels)}, เงินสด {c_pct:.0f}%, ค่าคอมฯ {fee:.0f} bps): "
        f"CAGR {rb_cagr:+.2f}% เทียบ Buy & Hold {bh_cagr:+.2f}% "
        f"(Rebalancing Premium {prem:+.2f}%/ปี | Sharpe {rb_sr:.2f} vs {bh_sr:.2f} | MaxDD {mdd_rb:.1f}% vs {mdd_bh:.1f}%)"
    )

    return {
        "rebal_cagr_pct": round(rb_cagr, 2),
        "bh_cagr_pct": round(bh_cagr, 2),
        "premium_pct": round(prem, 2),
        "rebal_sharpe": round(rb_sr, 2),
        "bh_sharpe": round(bh_sr, 2),
        "rebal_mdd_pct": round(mdd_rb, 2),
        "bh_mdd_pct": round(mdd_bh, 2),
        "ann_turnover_pct": round(ann_to, 1),
        "rebal_weeks": rb_w,
        "cash_pct": round(c_pct, 1),
        "fee_bps": round(fee, 1),
        "years_tested": round(n_yr, 2),
        "summary_th": summary_th,
        "chart": {
            "dates": [dates_hist[i] for i in idxs],
            "rebal_eq": [eq_rb_hist[i] for i in idxs],
            "bh_eq": [eq_bh_hist[i] for i in idxs],
        },
    }


def compute_drawdown_recovery_pure(
    drawdown_pct: float,
    expected_cagr_pct: float = 12.0,
    capital_usd: float = 10000.0,
    monthly_dca_usd: float = 0.0,
) -> dict[str, Any]:
    """Pure-stdlib Drawdown Recovery Asymmetry calculator (with optional monthly DCA)."""
    dd = max(-95.0, min(-1.0, -abs(float(drawdown_pct or 20.0))))
    cagr = max(1.0, min(60.0, float(expected_cagr_pct or 12.0)))
    cap = max(100.0, float(capital_usd or 10000.0))
    dca = max(0.0, float(monthly_dca_usd or 0.0))

    loss_frac = abs(dd) / 100.0
    remaining_usd = cap * (1.0 - loss_frac)
    gain_needed_pct = (1.0 / (1.0 - loss_frac) - 1.0) * 100.0
    years_no_dca = math.log(1.0 / (1.0 - loss_frac)) / math.log(1.0 + cagr / 100.0)
    months_no_dca = years_no_dca * 12.0

    months_with_dca = months_no_dca
    if dca > 0.0:
        r_m = (1.0 + cagr / 100.0) ** (1.0 / 12.0) - 1.0
        bal = remaining_usd
        m_cnt = 0
        while bal < cap and m_cnt < 360:
            bal = bal * (1.0 + r_m) + dca
            m_cnt += 1
        months_with_dca = float(m_cnt)

    years_with_dca = months_with_dca / 12.0
    months_saved = max(0, int(round(months_no_dca - months_with_dca)))

    if abs(dd) <= 15.0:
        sev = "🟢 ปกติ (ฟื้นตัวง่าย)"
    elif abs(dd) <= 25.0:
        sev = "🟡 ปานกลาง (กรอบสถาบัน)"
    elif abs(dd) <= 40.0:
        sev = "🟠 รุนแรง (ต้องใช้เวลาและวินัย)"
    else:
        sev = "🔴 อันตรายมาก (กับดักความไม่สมมาตร)"

    summary_th = (
        f"ขาดทุน {dd:.1f}% (เงิน ${cap:,.0f} → ${remaining_usd:,.0f}) ต้องทำกำไรคืน +{gain_needed_pct:.1f}% เพื่อกลับเท่าทุน "
        f"| ที่ผลตอบแทน {cagr:.1f}%/ปี ใช้เวลา {years_no_dca:.2f} ปี"
        + (f" (เติม DCA ${dca:,.0f}/เดือน ลดเหลือ {years_with_dca:.2f} ปี ประหยัด {months_saved} เดือน)" if dca > 0.0 else "")
    )
    return {
        "drawdown_pct": round(dd, 2),
        "expected_cagr_pct": round(cagr, 2),
        "capital_usd": round(cap, 2),
        "monthly_dca_usd": round(dca, 2),
        "remaining_usd": round(remaining_usd, 2),
        "gain_needed_pct": round(gain_needed_pct, 2),
        "years_no_dca": round(years_no_dca, 2),
        "years_with_dca": round(years_with_dca, 2),
        "months_saved": months_saved,
        "severity_th": sev,
        "summary_th": summary_th,
    }


def compute_risk_contribution_pure(
    weights_pct: dict[str, float],
    assets: list[str],
    cov_ann: list[list[float]],
    mean_ann_pct: list[float],
    rf_pct: float = 3.5,
) -> dict[str, Any]:
    """Pure-stdlib exact Volatility Contribution, MRC & Diversification Ratio calculator."""
    n = len(assets)
    if n == 0 or len(cov_ann) != n:
        return {
            "assets": [],
            "weights_pct": [],
            "risk_contrib_pct": [],
            "asset_vols_pct": [],
            "port_vol_pct": 0.0,
            "port_ret_pct": 0.0,
            "est_sharpe": 0.0,
            "diversification_ratio": 1.0,
            "equity_risk_share_pct": 0.0,
            "warning_th": "ข้อมูล Covariance ไม่สมบูรณ์",
        }

    raw_w = [max(0.0, float((weights_pct or {}).get(a, 0.0) or 0.0)) for a in assets]
    tot = sum(raw_w)
    w = [x / tot for x in raw_w] if tot > 1e-9 else [1.0 / n] * n

    # Sigma * w
    cw = [sum(float(cov_ann[i][j]) * w[j] for j in range(n)) for i in range(n)]
    port_var = max(sum(w[i] * cw[i] for i in range(n)), 1e-12)
    port_vol = math.sqrt(port_var)
    asset_vols = [math.sqrt(max(float(cov_ann[i][i]), 0.0)) for i in range(n)]

    mrc = [cw[i] / port_vol for i in range(n)]
    rc = [w[i] * mrc[i] for i in range(n)]
    rc_sum = max(sum(rc), 1e-12)
    rc_pct = [(r / rc_sum) * 100.0 for r in rc]

    w_avg_vol = sum(w[i] * asset_vols[i] for i in range(n))
    div_ratio = w_avg_vol / port_vol if port_vol > 1e-9 else 1.0

    port_ret = sum(w[i] * float(mean_ann_pct[i] if i < len(mean_ann_pct) else 0.0) for i in range(n))
    est_sharpe = (port_ret - float(rf_pct)) / (port_vol * 100.0) if port_vol > 1e-9 else 0.0

    eq_set = {"SPY", "EFA", "QQQ", "IWM", "EEM", "DIA"}
    eq_cap_pct = sum(w[i] * 100.0 for i, a in enumerate(assets) if a.upper() in eq_set)
    eq_risk_pct = sum(rc_pct[i] for i, a in enumerate(assets) if a.upper() in eq_set)

    if eq_risk_pct >= 80.0:
        warn = (
            f"⚠️ กับดักเงินทุน vs ความเสี่ยง: แม้ลงหุ้น {eq_cap_pct:.0f}% ของเงิน "
            f"แต่หุ้นครองความผันผวนของพอร์ตสูงถึง {eq_risk_pct:.1f}%! (DR = {div_ratio:.2f}x)"
        )
    elif eq_risk_pct >= 62.0:
        warn = (
            f"🟡 ความเสี่ยงเอียงไปฝั่งหุ้นค่อนข้างมาก ({eq_risk_pct:.1f}% จากเงินหุ้น {eq_cap_pct:.0f}%) "
            f"— Diversification Ratio = {div_ratio:.2f}x"
        )
    else:
        warn = (
            f"✅ กระจายความเสี่ยงสมดุลแบบสถาบัน: หุ้นถือสัดส่วนความเสี่ยง {eq_risk_pct:.1f}% "
            f"(เงินหุ้น {eq_cap_pct:.0f}%) • Diversification Ratio = {div_ratio:.2f}x"
        )

    return {
        "assets": assets,
        "weights_pct": [round(x * 100.0, 1) for x in w],
        "risk_contrib_pct": [round(x, 1) for x in rc_pct],
        "asset_vols_pct": [round(x * 100.0, 2) for x in asset_vols],
        "port_vol_pct": round(port_vol * 100.0, 2),
        "port_ret_pct": round(port_ret, 2),
        "est_sharpe": round(est_sharpe, 2),
        "diversification_ratio": round(div_ratio, 2),
        "equity_cap_share_pct": round(eq_cap_pct, 1),
        "equity_risk_share_pct": round(eq_risk_pct, 1),
        "warning_th": warn,
    }


def _norm_cdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def _norm_pdf(x: float) -> float:
    return math.exp(-0.5 * x * x) / math.sqrt(2.0 * math.pi)


def compute_black_scholes_pure(
    spot: float = 100.0,
    strike: float = 100.0,
    days_to_exp: int = 45,
    vol_pct: float = 20.0,
    rate_pct: float = 4.5,
    option_type: str = "call",
) -> dict[str, Any]:
    """Pure-stdlib Black-Scholes pricing, 5 Greeks, Put-Call Parity & payoff curve (Parts 30-35)."""
    S = max(1.0, float(spot or 100.0))
    K = max(1.0, float(strike or 100.0))
    dte = max(1, min(1825, int(days_to_exp or 45)))
    T = dte / 365.0
    sigma = max(0.02, min(2.50, float(vol_pct or 20.0) / 100.0))
    r = max(0.0, min(0.20, float(rate_pct if rate_pct is not None else 4.5) / 100.0))
    opt = "put" if str(option_type or "call").strip().lower() == "put" else "call"

    def _bs(s_val: float) -> tuple[float, float, float, float, float, float, float, float, float]:
        rt = math.sqrt(T)
        d1 = (math.log(s_val / K) + (r + 0.5 * sigma * sigma) * T) / (sigma * rt)
        d2 = d1 - sigma * rt
        disc_k = K * math.exp(-r * T)
        nd1 = _norm_cdf(d1)
        nd2 = _norm_cdf(d2)
        n_md1 = _norm_cdf(-d1)
        n_md2 = _norm_cdf(-d2)
        pdf1 = _norm_pdf(d1)

        c_px = s_val * nd1 - disc_k * nd2
        p_px = disc_k * n_md2 - s_val * n_md1
        d_c = nd1
        d_p = nd1 - 1.0
        gam = pdf1 / (s_val * sigma * rt)
        th_c = (-(s_val * pdf1 * sigma) / (2.0 * rt) - r * disc_k * nd2) / 365.0
        th_p = (-(s_val * pdf1 * sigma) / (2.0 * rt) + r * disc_k * n_md2) / 365.0
        veg = (s_val * pdf1 * rt) / 100.0
        rho_c = (disc_k * T * nd2) / 100.0
        rho_p = (-disc_k * T * n_md2) / 100.0
        return c_px, p_px, d_c, d_p, gam, th_c, th_p, veg, (rho_c if opt == "call" else rho_p)

    c_px, p_px, d_c, d_p, gam, th_c, th_p, veg, sel_rho = _bs(S)
    sel_px = c_px if opt == "call" else p_px
    sel_delta = d_c if opt == "call" else d_p
    sel_theta = th_c if opt == "call" else th_p
    parity_lhs = c_px - p_px
    parity_rhs = S - K * math.exp(-r * T)

    spots: list[float] = []
    val_now: list[float] = []
    int_exp: list[float] = []
    pnl_now: list[float] = []
    pnl_exp: list[float] = []
    delta_curve: list[float] = []
    for i in range(25):
        sg = round(S * (0.70 + 0.025 * i), 2)
        cg, pg, dcg, dpg, _, _, _, _, _ = _bs(sg)
        v_n = cg if opt == "call" else pg
        v_e = max(0.0, sg - K) if opt == "call" else max(0.0, K - sg)
        spots.append(sg)
        val_now.append(round(v_n, 2))
        int_exp.append(round(v_e, 2))
        pnl_now.append(round(v_n - sel_px, 2))
        pnl_exp.append(round(v_e - sel_px, 2))
        delta_curve.append(round(dcg if opt == "call" else dpg, 3))

    summary_th = (
        f"{opt.upper()} (S={S:.0f}, K={K:.0f}, {dte}d, σ={sigma*100:.0f}%): "
        f"ราคา ${sel_px:.2f} | Delta {sel_delta:+.3f}, Gamma {gam:.4f}, Theta {sel_theta:+.3f}/วัน, Vega {veg:.3f}/1%IV "
        f"— กฎ Market Maker (Part 35): ผู้ขาย Option รับค่าเสื่อม Theta (+${abs(sel_theta):.2f}/วัน) แลกกับความเสี่ยง Gamma เมื่อราคาขยับแรง"
    )
    return {
        "option_type": opt,
        "spot": round(S, 2),
        "strike": round(K, 2),
        "days_to_exp": dte,
        "vol_pct": round(sigma * 100.0, 1),
        "rate_pct": round(r * 100.0, 2),
        "call_price": round(c_px, 2),
        "put_price": round(p_px, 2),
        "selected_price": round(sel_px, 2),
        "delta": round(sel_delta, 3),
        "gamma": round(gam, 4),
        "theta_day": round(sel_theta, 3),
        "vega_1pct": round(veg, 3),
        "rho_1pct": round(sel_rho, 3),
        "parity_lhs": round(parity_lhs, 3),
        "parity_rhs": round(parity_rhs, 3),
        "summary_th": summary_th,
        "curve": {
            "spots": spots,
            "value_now": val_now,
            "intrinsic_exp": int_exp,
            "pnl_now": pnl_now,
            "pnl_exp": pnl_exp,
            "delta_curve": delta_curve,
        },
    }


# ------------------------------------------------------------------------------
# Textbook Quant Lab Pure-Stdlib Solvers (System 8 — Zero Heavy Dependencies)
# ------------------------------------------------------------------------------
def _mat_transpose(a: list[list[float]]) -> list[list[float]]:
    if not a:
        return []
    r, c = len(a), len(a[0])
    return [[a[i][j] for i in range(r)] for j in range(c)]


def _mat_mul(a: list[list[float]], b: list[list[float]]) -> list[list[float]]:
    r, k, c = len(a), len(a[0]), len(b[0])
    out = [[0.0] * c for _ in range(r)]
    for i in range(r):
        for t in range(k):
            aik = a[i][t]
            if aik == 0.0:
                continue
            for j in range(c):
                out[i][j] += aik * b[t][j]
    return out


def _mat_vec(a: list[list[float]], v: list[float]) -> list[float]:
    return [sum(a[i][j] * v[j] for j in range(len(v))) for i in range(len(a))]


def _mat_inv_gauss(mat: list[list[float]]) -> list[list[float]]:
    """Exact Gauss-Jordan matrix inversion with partial pivoting (pure stdlib)."""
    n = len(mat)
    aug = [
        [float(mat[i][j]) + (1e-9 if i == j else 0.0) for j in range(n)]
        + [1.0 if i == j else 0.0 for j in range(n)]
        for i in range(n)
    ]
    for col in range(n):
        piv = max(range(col, n), key=lambda r: abs(aug[r][col]))
        if abs(aug[piv][col]) < 1e-14:
            aug[col][col] += 1e-7
        else:
            aug[col], aug[piv] = aug[piv], aug[col]
        dv = aug[col][col]
        row_c = aug[col]
        for j in range(2 * n):
            row_c[j] /= dv
        for r in range(n):
            if r == col:
                continue
            f = aug[r][col]
            if f == 0.0:
                continue
            rr = aug[r]
            for j in range(2 * n):
                rr[j] -= f * row_c[j]
    return [aug[i][n:] for i in range(n)]


def solve_black_litterman_pure(
    assets: list[str],
    cov_ann: list[list[float]],
    w_mkt: list[float],
    rf_pct: float = 3.5,
    delta: float = 2.5,
    tau: float = 0.05,
    views: Optional[dict[str, float]] = None,
    confidence_pct: float = 50.0,
) -> dict[str, Any]:
    """Black-Litterman Bayesian Equilibrium + User Views Solver (100% pure stdlib)."""
    n = len(assets)
    if n == 0 or len(cov_ann) != n or len(w_mkt) != n:
        return {"error": "invalid_inputs", "assets": []}

    rf = float(rf_pct) / 100.0
    d_risk = max(0.5, float(delta))
    t_scale = max(0.005, float(tau))
    conf = max(5.0, min(95.0, float(confidence_pct)))
    vw = views or {}

    # Market equilibrium excess returns: Pi = delta * Sigma * w_mkt
    pi = _mat_vec([[d_risk * float(cov_ann[i][j]) for j in range(n)] for i in range(n)], w_mkt)
    idx_map = {a.upper(): i for i, a in enumerate(assets)}

    # Build up to 3 intuitive textbook views
    p_rows: list[list[float]] = []
    q_vals: list[float] = []
    view_labels: list[str] = []

    if "QQQ" in idx_map and "SPY" in idx_map and vw.get("qqq_vs_spy_pct") is not None:
        row = [0.0] * n
        row[idx_map["QQQ"]] = 1.0
        row[idx_map["SPY"]] = -1.0
        val = float(vw["qqq_vs_spy_pct"])
        p_rows.append(row)
        q_vals.append(val / 100.0)
        view_labels.append(f"QQQ ชนะ SPY {val:+.1f}%/ปี")

    if "GLD" in idx_map and vw.get("gld_view_pct") is not None:
        row = [0.0] * n
        row[idx_map["GLD"]] = 1.0
        val = float(vw["gld_view_pct"])
        p_rows.append(row)
        q_vals.append((val / 100.0) - rf)
        view_labels.append(f"GLD {val:+.1f}%/ปี")

    if "BTCUSD" in idx_map and vw.get("btc_view_pct") is not None:
        row = [0.0] * n
        row[idx_map["BTCUSD"]] = 1.0
        val = float(vw["btc_view_pct"])
        p_rows.append(row)
        q_vals.append((val / 100.0) - rf)
        view_labels.append(f"BTC {val:+.1f}%/ปี")

    tau_sigma = [[t_scale * float(cov_ann[i][j]) for j in range(n)] for i in range(n)]
    if p_rows:
        p_t = _mat_transpose(p_rows)
        pts = _mat_mul(_mat_mul(p_rows, tau_sigma), p_t)
        k = len(p_rows)
        om_scale = (100.0 - conf) / conf
        omega_inv = [[0.0] * k for _ in range(k)]
        for i in range(k):
            v_ii = max(abs(pts[i][i]) * om_scale, 1e-8)
            omega_inv[i][i] = 1.0 / v_ii
        ts_inv = _mat_inv_gauss(tau_sigma)
        pt_oinv = _mat_mul(p_t, omega_inv)
        pt_oinv_p = _mat_mul(pt_oinv, p_rows)
        m_mat = [[ts_inv[i][j] + pt_oinv_p[i][j] for j in range(n)] for i in range(n)]
        rhs_1 = _mat_vec(ts_inv, pi)
        rhs_2 = _mat_vec(pt_oinv, q_vals)
        mu_bl = _mat_vec(_mat_inv_gauss(m_mat), [rhs_1[i] + rhs_2[i] for i in range(n)])
    else:
        mu_bl = list(pi)

    # Optimal unconstrained weights -> project to long-only 100% cash
    d_sigma = [[d_risk * float(cov_ann[i][j]) for j in range(n)] for i in range(n)]
    w_raw = _mat_vec(_mat_inv_gauss(d_sigma), mu_bl)
    w_pos = [max(0.0, x) for x in w_raw]
    s_pos = sum(w_pos)
    w_post = [x / s_pos for x in w_pos] if s_pos > 1e-8 else list(w_mkt)

    def _port_stats(wt: list[float], mu_exc: list[float]) -> tuple[float, float, float]:
        exc = sum(wt[i] * mu_exc[i] for i in range(n))
        sw = _mat_vec(cov_ann, wt)
        vol = math.sqrt(max(sum(wt[i] * sw[i] for i in range(n)), 1e-12))
        return (exc + rf) * 100.0, vol * 100.0, (exc / vol if vol > 1e-9 else 0.0)

    pr_ret, pr_vol, pr_sr = _port_stats(w_mkt, pi)
    po_ret, po_vol, po_sr = _port_stats(w_post, mu_bl)

    rows = []
    for i, a in enumerate(assets):
        pw = w_mkt[i] * 100.0
        bw = w_post[i] * 100.0
        rows.append(
            {
                "asset": a,
                "prior_w_pct": round(pw, 1),
                "post_w_pct": round(bw, 1),
                "tilt_pct": round(bw - pw, 1),
                "prior_ret_pct": round((pi[i] + rf) * 100.0, 2),
                "post_ret_pct": round((mu_bl[i] + rf) * 100.0, 2),
            }
        )

    summary_th = (
        f"Prior Market Equilibrium: คาดหวัง {pr_ret:.1f}%/ปี (Vol {pr_vol:.1f}%, SR {pr_sr:.2f}) "
        f"→ BL Posterior (มั่นใจ {conf:.0f}%): {po_ret:.1f}%/ปี (Vol {po_vol:.1f}%, SR {po_sr:.2f}) "
        + ("| มุมมอง: " + ", ".join(view_labels) if view_labels else "")
    )
    return {
        "assets": assets,
        "confidence_pct": round(conf, 1),
        "rf_pct": round(rf * 100.0, 2),
        "prior_ret_pct": round(pr_ret, 2),
        "prior_vol_pct": round(pr_vol, 2),
        "prior_sharpe": round(pr_sr, 2),
        "post_ret_pct": round(po_ret, 2),
        "post_vol_pct": round(po_vol, 2),
        "post_sharpe": round(po_sr, 2),
        "rows": rows,
        "summary_th": summary_th,
    }


def compute_fundamental_law_pure(
    ic: float = 0.05,
    breadth: int = 100,
    tc: float = 0.80,
    active_vol_pct: float = 12.0,
) -> dict[str, Any]:
    """Grinold & Kahn Fundamental Law of Active Management: IR = IC * sqrt(BR) * TC."""
    ic_v = max(-0.20, min(0.30, float(ic)))
    br_v = max(1, min(2000, int(breadth)))
    tc_v = max(0.10, min(1.00, float(tc)))
    av_v = max(2.0, min(40.0, float(active_vol_pct)))

    ir = ic_v * math.sqrt(float(br_v)) * tc_v
    active_ret = ir * av_v
    hit_rate = (0.5 + 0.5 * ic_v) * 100.0

    if ir >= 0.75:
        rating = "ELITE (Top Decile)"
    elif ir >= 0.50:
        rating = "INSTITUTIONAL"
    elif ir >= 0.25:
        rating = "TRADABLE"
    else:
        rating = "WEAK EDGE"

    breadths = [4, 12, 24, 52, 100, 150, 250, 400, 500]
    ir_curve = [round(ic_v * math.sqrt(float(b)) * tc_v, 3) for b in breadths]
    ret_curve = [round(x * av_v, 2) for x in ir_curve]

    summary_th = (
        f"IC={ic_v:.2f} (Hit ~{hit_rate:.1f}%), Breadth={br_v} เดิมพันอิสระ/ปี, TC={tc_v:.2f} "
        f"→ Information Ratio = {ir:.2f} ({rating}) | Active Return คาดหวัง {active_ret:+.1f}%/ปี @ Vol {av_v:.0f}%"
    )
    return {
        "ic": round(ic_v, 3),
        "breadth": br_v,
        "tc": round(tc_v, 2),
        "active_vol_pct": round(av_v, 1),
        "ir": round(ir, 3),
        "active_return_pct": round(active_ret, 2),
        "hit_rate_pct": round(hit_rate, 1),
        "rating": rating,
        "breadths": breadths,
        "ir_curve": ir_curve,
        "ret_curve": ret_curve,
        "summary_th": summary_th,
    }


def simulate_cppi_pure(
    dates: list[str],
    risky_rets: list[float],
    rf_rets: list[float],
    floor_pct: float = 85.0,
    multiplier: float = 4.0,
    asset_label: str = "QQQ",
) -> dict[str, Any]:
    """Weekly trailing-HWM CPPI Dynamic Cushion Insurance vs 100% Buy & Hold (pure stdlib)."""
    n = min(len(dates), len(risky_rets), len(rf_rets))
    if n < 10:
        return {"error": "insufficient_series", "dates": []}

    fl_ratio = max(0.60, min(0.95, float(floor_pct) / 100.0))
    m_val = max(1.0, min(8.0, float(multiplier)))

    cppi_v = 100.0
    hwm = 100.0
    bh_v = 100.0
    cppi_nav: list[float] = []
    bh_nav: list[float] = []
    floor_nav: list[float] = []
    risky_ws: list[float] = []
    cppi_wr: list[float] = []
    bh_wr: list[float] = []
    rf_used: list[float] = []
    cash_lock_wks = 0

    for i in range(n):
        fl = fl_ratio * hwm
        cushion = max(0.0, (cppi_v - fl) / max(cppi_v, 1e-8))
        w_r = min(1.0, max(0.0, m_val * cushion))
        if w_r < 0.05:
            cash_lock_wks += 1
        rr = float(risky_rets[i])
        rf = float(rf_rets[i])
        pr = w_r * rr + (1.0 - w_r) * rf
        cppi_v *= 1.0 + pr
        bh_v *= 1.0 + rr
        if cppi_v > hwm:
            hwm = cppi_v
        cppi_nav.append(round(cppi_v, 2))
        bh_nav.append(round(bh_v, 2))
        floor_nav.append(round(fl_ratio * hwm, 2))
        risky_ws.append(round(w_r * 100.0, 1))
        cppi_wr.append(pr)
        bh_wr.append(rr)
        rf_used.append(rf)

    def _stats(nav_s: list[float], rets_s: list[float]) -> dict[str, float]:
        yrs = max(n / 52.0, 0.25)
        cagr = ((nav_s[-1] / 100.0) ** (1.0 / yrs) - 1.0) * 100.0
        exc = [rets_s[j] - rf_used[j] for j in range(n)]
        mean_e = sum(exc) / n
        std_r = math.sqrt(sum((rets_s[j] - sum(rets_s) / n) ** 2 for j in range(n)) / max(n - 1, 1))
        sr = (mean_e / std_r) * math.sqrt(52.0) if std_r > 1e-9 else 0.0
        pk = 100.0
        mdd = 0.0
        for v in nav_s:
            if v > pk:
                pk = v
            dd = (v / pk - 1.0) * 100.0
            if dd < mdd:
                mdd = dd
        return {
            "cagr_pct": round(cagr, 2),
            "vol_pct": round(std_r * math.sqrt(52.0) * 100.0, 2),
            "sharpe": round(sr, 2),
            "max_dd_pct": round(mdd, 2),
        }

    st_cppi = _stats(cppi_nav, cppi_wr)
    st_bh = _stats(bh_nav, bh_wr)
    avg_w = round(sum(risky_ws) / n, 1)

    step = max(1, n // 150)
    idx_keep = list(range(0, n, step))
    if idx_keep[-1] != n - 1:
        idx_keep.append(n - 1)

    summary_th = (
        f"CPPI {asset_label} (Floor {floor_pct:.0f}%, m={m_val:.1f}x): MaxDD {st_cppi['max_dd_pct']:.1f}% vs "
        f"Buy&Hold {st_bh['max_dd_pct']:.1f}% | CAGR {st_cppi['cagr_pct']:.1f}% vs {st_bh['cagr_pct']:.1f}% "
        f"| ถือสินทรัพย์เสี่ยงเฉลี่ย {avg_w:.0f}% (ติด Cash-Lock {cash_lock_wks} สัปดาห์)"
    )
    return {
        "asset": asset_label,
        "floor_pct": round(float(floor_pct), 1),
        "multiplier": round(m_val, 1),
        "cppi_stats": st_cppi,
        "bh_stats": st_bh,
        "avg_risky_pct": avg_w,
        "cash_lock_weeks": int(cash_lock_wks),
        "dates": [dates[i] for i in idx_keep],
        "cppi_nav": [cppi_nav[i] for i in idx_keep],
        "bh_nav": [bh_nav[i] for i in idx_keep],
        "floor_nav": [floor_nav[i] for i in idx_keep],
        "risky_w_pct": [risky_ws[i] for i in idx_keep],
        "summary_th": summary_th,
    }


# ------------------------------------------------------------------------------
# 5-System Quant Expansion Pure-Stdlib Solvers (Zero Heavy Dependencies)
# ------------------------------------------------------------------------------
_JOURNAL_TAG_META: dict[str, str] = {
    "follow_signal": "✅ Follow Signal",
    "dca_plan": "📅 DCA Plan",
    "fomo": "🔥 FOMO",
    "panic_cut": "😱 Panic Cut",
    "late_fill": "⏰ Late Fill",
    "manual_override": "🎛️ Manual Override",
}


def compute_portfolio_attribution_pure(
    trades: list[dict[str, Any]],
    holdings: list[dict[str, Any]],
    model_label: str,
    model_monthly_dates: list[str],
    model_monthly_rets: list[float],
    latest_prices: Optional[dict[str, float]] = None,
    fx_usdthb: float = 34.5,
) -> dict[str, Any]:
    """Real-vs-Model Performance Attribution, Slippage bps & Behavioral Trade Journal."""
    fx = max(1.0, float(fx_usdthb or 34.5))
    px_map = {str(k).upper(): float(v) for k, v in (latest_prices or {}).items() if float(v or 0) > 0}

    # Aggregate real portfolio cost & net P&L from holdings/trades
    tot_cost = 0.0
    tot_unr = 0.0
    tot_realized = 0.0
    for h in (holdings or []):
        tot_cost += max(0.0, float(h.get("cost_usd") or 0.0))
        tot_unr += float(h.get("net_unrealized_usd") or 0.0)
    if tot_cost <= 0.0 and trades:
        for t in trades:
            if str(t.get("action") or "").upper() in ("BUY", "SHORT"):
                tot_cost += max(0.0, float(t.get("amount_usd") or 0.0))
    for t in (trades or []):
        rl = t.get("realized_pnl_usd")
        if rl is not None:
            tot_realized += float(rl)
    tot_net_pnl = tot_unr + tot_realized
    real_ret_pct = (tot_net_pnl / tot_cost * 100.0) if tot_cost > 1e-6 else 0.0

    # Match model compounded return over the earliest trade month -> latest model month
    earliest_ym = ""
    if trades:
        valid_ds = sorted(str(t.get("trade_date") or "")[:7] for t in trades if str(t.get("trade_date") or "")[:7])
        if valid_ds:
            earliest_ym = valid_ds[0]
    model_cum = 1.0
    matched_months = 0
    for d_str, r_m in zip(model_monthly_dates or [], model_monthly_rets or []):
        ym = str(d_str)[:7]
        if earliest_ym and ym < earliest_ym:
            continue
        model_cum *= (1.0 + float(r_m))
        matched_months += 1
    if matched_months == 0 and model_monthly_rets:
        tail = model_monthly_rets[-min(12, len(model_monthly_rets)):]
        for r_m in tail:
            model_cum *= (1.0 + float(r_m))
            matched_months += 1
    model_ret_pct = (model_cum - 1.0) * 100.0
    behavioral_alpha_pct = real_ret_pct - model_ret_pct

    # Behavioral Tag & Slippage Analysis
    tag_buckets: dict[str, dict[str, Any]] = {
        k: {"tag": k, "label": v, "count": 0, "wins": 0, "scored": 0, "pnl_usd": 0.0, "slip_bps_list": []}
        for k, v in _JOURNAL_TAG_META.items()
    }
    slip_bps_all: list[float] = []
    slip_cost_usd = 0.0
    disc_good = 0
    disc_bad = 0

    for t in (trades or []):
        act = str(t.get("action") or "BUY").upper()
        if act == "SPLIT":
            continue
        tk = str(t.get("ticker") or "").upper()
        raw_tag = str(t.get("journal_tag") or "follow_signal").strip().lower()
        tag = raw_tag if raw_tag in tag_buckets else "follow_signal"
        b = tag_buckets[tag]
        b["count"] += 1
        if tag in ("follow_signal", "dca_plan"):
            disc_good += 1
        elif tag in ("fomo", "panic_cut"):
            disc_bad += 1

        px = float(t.get("price") or 0.0)
        qty = float(t.get("qty") or 0.0)
        fee = float(t.get("fee_usd") or 0.0)
        sig_px = float(t.get("signal_px") or 0.0)
        if sig_px > 0.0 and px > 0.0:
            raw_slip = ((px - sig_px) / sig_px) * 10000.0
            if act in ("SELL", "SHORT"):
                raw_slip = -raw_slip
            b["slip_bps_list"].append(raw_slip)
            slip_bps_all.append(raw_slip)
            slip_cost_usd += (raw_slip / 10000.0) * max(0.0, px * qty)

        # Attribute closed realized P&L, or open mark-to-market return proxy
        rl = t.get("realized_pnl_usd")
        if rl is not None:
            p_val = float(rl)
            b["pnl_usd"] += p_val
            b["scored"] += 1
            if p_val > 0.0:
                b["wins"] += 1
        elif act in ("BUY", "SHORT") and px > 0.0 and qty > 0.0 and tk in px_map:
            cur_p = px_map[tk]
            p_val = ((cur_p - px) * qty if act == "BUY" else (px - cur_p) * qty) - fee
            b["pnl_usd"] += p_val
            b["scored"] += 1
            if p_val > 0.0:
                b["wins"] += 1

    total_scored_trades = sum(b["count"] for b in tag_buckets.values())
    if total_scored_trades > 0:
        disc_raw = (disc_good / total_scored_trades) * 100.0 - (disc_bad / total_scored_trades) * 20.0
        discipline_score = max(0.0, min(100.0, disc_raw))
    else:
        discipline_score = 100.0

    avg_slip_bps = (sum(slip_bps_all) / len(slip_bps_all)) if slip_bps_all else 0.0
    tag_rows: list[dict[str, Any]] = []
    for k, b in tag_buckets.items():
        if b["count"] == 0:
            continue
        wr = (b["wins"] / b["scored"] * 100.0) if b["scored"] > 0 else 0.0
        avg_sb = (sum(b["slip_bps_list"]) / len(b["slip_bps_list"])) if b["slip_bps_list"] else 0.0
        tag_rows.append(
            {
                "tag": k,
                "label": b["label"],
                "count": b["count"],
                "win_rate_pct": round(wr, 1),
                "pnl_usd": round(b["pnl_usd"], 2),
                "pnl_thb": round(b["pnl_usd"] * fx, 0),
                "avg_slip_bps": round(avg_sb, 1),
            }
        )
    tag_rows.sort(key=lambda r: -r["count"])

    # Holding excursion summary (best / worst open positions)
    sorted_h = sorted(holdings or [], key=lambda h: float(h.get("net_pct") or 0.0), reverse=True)
    best_h = [{"ticker": str(h.get("ticker")), "net_pct": round(float(h.get("net_pct") or 0.0), 2), "pnl_usd": round(float(h.get("net_unrealized_usd") or 0.0), 2)} for h in sorted_h[:3]]
    worst_h = [{"ticker": str(h.get("ticker")), "net_pct": round(float(h.get("net_pct") or 0.0), 2), "pnl_usd": round(float(h.get("net_unrealized_usd") or 0.0), 2)} for h in sorted_h[-3:]][::-1]

    if total_scored_trades == 0:
        diag_th = "ยังไม่มีรายการเทรดในพอร์ต — เพิ่มรายการจริงหรือกด '✨ โหลดตัวอย่าง' เพื่อวิเคราะห์ Real-vs-Model Attribution และจับอารมณ์เทรด"
    elif behavioral_alpha_pct >= 0.5:
        diag_th = f"✅ พอร์ตจริงทำผลงานชนะโมเดล {model_label} อยู่ {behavioral_alpha_pct:+.2f}% (ช่วง {matched_months} เดือน) | คะแนนวินัย {discipline_score:.0f}/100"
    elif behavioral_alpha_pct <= -2.0 and disc_bad > 0:
        diag_th = f"⚠️ พอร์ตจริงตามหลังโมเดล {model_label} อยู่ {behavioral_alpha_pct:+.2f}% โดยพบไม้ FOMO/Panic {disc_bad} รายการ — แนะนำยึดสัญญาณ Rebalance ต้นเดือน"
    else:
        diag_th = f"📊 พอร์ตจริงใกล้เคียงโมเดล {model_label} ({real_ret_pct:+.2f}% vs {model_ret_pct:+.2f}%, ส่วนต่าง {behavioral_alpha_pct:+.2f}%) | Slippage เฉลี่ย {avg_slip_bps:+.1f} bps"

    return {
        "model_label": model_label,
        "matched_months": matched_months,
        "earliest_month": earliest_ym or "-",
        "total_trades": total_scored_trades,
        "total_cost_usd": round(tot_cost, 2),
        "total_net_pnl_usd": round(tot_net_pnl, 2),
        "real_return_pct": round(real_ret_pct, 2),
        "model_return_pct": round(model_ret_pct, 2),
        "behavioral_alpha_pct": round(behavioral_alpha_pct, 2),
        "discipline_score": round(discipline_score, 1),
        "slippage_sample_count": len(slip_bps_all),
        "avg_slippage_bps": round(avg_slip_bps, 1),
        "est_slippage_cost_usd": round(slip_cost_usd, 2),
        "tag_breakdown": tag_rows,
        "best_holdings": best_h,
        "worst_holdings": worst_h,
        "diagnosis_th": diag_th,
    }


def _pct_quantile(sorted_vals: list[float], q: float) -> float:
    k = len(sorted_vals)
    if k == 0:
        return 0.0
    pos = max(0.0, min(1.0, q)) * (k - 1)
    lo = int(math.floor(pos))
    hi = min(k - 1, lo + 1)
    frac = pos - lo
    return sorted_vals[lo] * (1.0 - frac) + sorted_vals[hi] * frac


def _pearson_corr_pure(a: list[float], b: list[float]) -> float:
    k = min(len(a), len(b))
    if k < 6:
        return 0.0
    ma = sum(a[:k]) / k
    mb = sum(b[:k]) / k
    num = sum((a[i] - ma) * (b[i] - mb) for i in range(k))
    da = math.sqrt(sum((a[i] - ma) ** 2 for i in range(k)))
    db = math.sqrt(sum((b[i] - mb) ** 2 for i in range(k)))
    return num / (da * db) if (da * db) > 1e-12 else 0.0


def _compute_monthly_quant_stats(
    rs: list[float],
    rf_list: list[float],
    spy_list: list[float],
    dates: list[str],
) -> dict[str, Any]:
    """Comprehensive pure-stdlib institutional monthly metrics."""
    k = len(rs)
    if k < 2:
        return {
            "months": k,
            "cagr_pct": 0.0,
            "total_return_pct": 0.0,
            "vol_pct": 0.0,
            "downside_vol_pct": 0.0,
            "sharpe": 0.0,
            "sortino": 0.0,
            "max_dd_pct": 0.0,
            "max_dd_months": 0,
            "calmar": 0.0,
            "omega": 0.0,
            "ulcer_index": 0.0,
            "upi": 0.0,
            "pain_index": 0.0,
            "pain_ratio": 0.0,
            "var95_pct": 0.0,
            "cvar95_pct": 0.0,
            "tail_ratio": 0.0,
            "skewness": 0.0,
            "excess_kurtosis": 0.0,
            "win_month_pct": 0.0,
            "profit_factor": 0.0,
            "best_month_pct": 0.0,
            "worst_month_pct": 0.0,
            "best_year_pct": 0.0,
            "worst_year_pct": 0.0,
            "pos_years_pct": 0.0,
            "corr_spy": 0.0,
            "beta_spy": 0.0,
            "alpha_ann_pct": 0.0,
            "tracking_error_pct": 0.0,
            "info_ratio": 0.0,
            "treynor": None,
            "upside_capture_pct": 0.0,
            "downside_capture_pct": 0.0,
            "win_vs_spy_pct": 0.0,
            "ret_covid_pct": None,
            "ret_2022_pct": None,
            "ret_2025_pct": None,
            "ret_2026_ytd_pct": None,
        }

    nav = 100.0
    pk = 100.0
    mdd = 0.0
    dd_vals: list[float] = []
    cur_uw = 0
    max_uw = 0
    rf_nav = 100.0
    for i, r in enumerate(rs):
        nav *= (1.0 + r)
        rf_nav *= (1.0 + rf_list[i])
        if nav >= pk:
            pk = nav
            cur_uw = 0
        else:
            cur_uw += 1
            if cur_uw > max_uw:
                max_uw = cur_uw
        dd = (nav / pk - 1.0) * 100.0
        dd_vals.append(dd)
        if dd < mdd:
            mdd = dd

    yrs = max(k / 12.0, 1.0 / 12.0)
    total_ret_pct = (nav / 100.0 - 1.0) * 100.0
    cagr = ((nav / 100.0) ** (1.0 / yrs) - 1.0) * 100.0
    rf_ann = ((rf_nav / 100.0) ** (1.0 / yrs) - 1.0) * 100.0

    mu = sum(rs) / k
    sd = math.sqrt(sum((x - mu) ** 2 for x in rs) / max(k - 1, 1))
    vol = sd * math.sqrt(12.0) * 100.0

    exc = [rs[i] - rf_list[i] for i in range(k)]
    mu_e = sum(exc) / k
    sd_e = math.sqrt(sum((x - mu_e) ** 2 for x in exc) / max(k - 1, 1))
    sr = (mu_e / sd_e) * math.sqrt(12.0) if sd_e > 1e-9 else 0.0

    down = [min(0.0, x) for x in exc]
    dd_sd = math.sqrt(sum(x * x for x in down) / k)
    down_vol = dd_sd * math.sqrt(12.0) * 100.0
    sortino = (mu_e / dd_sd) * math.sqrt(12.0) if dd_sd > 1e-9 else 0.0
    calmar = cagr / abs(mdd) if abs(mdd) > 0.1 else 0.0

    gain_ex = sum(max(0.0, x) for x in exc)
    loss_ex = sum(max(0.0, -x) for x in exc)
    omega = min(99.9, gain_ex / loss_ex) if loss_ex > 1e-9 else (99.9 if gain_ex > 0.0 else 0.0)

    ulcer = math.sqrt(sum(d * d for d in dd_vals) / k)
    upi = (cagr - rf_ann) / ulcer if ulcer > 0.05 else 0.0
    pain_idx = sum(abs(d) for d in dd_vals) / k
    pain_ratio = (cagr - rf_ann) / pain_idx if pain_idx > 0.05 else 0.0

    srs = sorted(rs)
    p05 = _pct_quantile(srs, 0.05)
    p95 = _pct_quantile(srs, 0.95)
    tail_n = max(1, int(math.ceil(0.05 * k)))
    cvar95 = (sum(srs[:tail_n]) / tail_n) * 100.0
    var95 = p05 * 100.0
    tail_ratio = min(99.9, abs(p95) / abs(p05)) if abs(p05) > 1e-6 else 0.0

    if k >= 6 and sd > 1e-9:
        skew = sum(((x - mu) / sd) ** 3 for x in rs) / k
        kurt = sum(((x - mu) / sd) ** 4 for x in rs) / k - 3.0
    else:
        skew, kurt = 0.0, 0.0

    pos_sum = sum(x for x in rs if x > 0.0)
    neg_sum = sum(-x for x in rs if x < 0.0)
    pf = min(99.9, pos_sum / neg_sum) if neg_sum > 1e-9 else (99.9 if pos_sum > 0.0 else 0.0)
    win_m = sum(1 for x in rs if x > 0.0) / k * 100.0

    # Calendar year aggregation
    by_yr: dict[str, list[float]] = {}
    for d, r in zip(dates, rs):
        by_yr.setdefault(str(d)[:4], []).append(r)
    yr_rets: list[float] = []
    yr_all: list[float] = []
    for yr_k in sorted(by_yr.keys()):
        acc = 1.0
        for r in by_yr[yr_k]:
            acc *= (1.0 + r)
        rv = (acc - 1.0) * 100.0
        yr_all.append(rv)
        if len(by_yr[yr_k]) >= 10:
            yr_rets.append(rv)
    yr_use = yr_rets if len(yr_rets) >= 2 else yr_all
    best_yr = max(yr_use) if yr_use else 0.0
    worst_yr = min(yr_use) if yr_use else 0.0
    pos_yrs = (sum(1 for v in yr_use if v > 0.0) / len(yr_use) * 100.0) if yr_use else 0.0

    # Relative metrics vs SPY
    spy_exc = [spy_list[i] - rf_list[i] for i in range(k)]
    corr_spy = _pearson_corr_pure(rs, spy_list)
    mu_se = sum(spy_exc) / k
    var_se = sum((x - mu_se) ** 2 for x in spy_exc) / max(k - 1, 1)
    cov_es = sum((exc[i] - mu_e) * (spy_exc[i] - mu_se) for i in range(k)) / max(k - 1, 1)
    beta_spy = (cov_es / var_se) if var_se > 1e-10 else 0.0
    alpha_ann = (mu_e - beta_spy * mu_se) * 12.0 * 100.0
    active = [rs[i] - spy_list[i] for i in range(k)]
    mu_act = sum(active) / k
    te_sd = math.sqrt(sum((x - mu_act) ** 2 for x in active) / max(k - 1, 1))
    te_pct = te_sd * math.sqrt(12.0) * 100.0
    info_ratio = ((mu_act * 12.0 * 100.0) / te_pct) if te_pct > 0.05 else 0.0
    treynor = round((cagr - rf_ann) / beta_spy, 2) if beta_spy > 0.05 else None

    up_s = [spy_list[i] for i in range(k) if spy_list[i] > 0.0]
    up_p = [rs[i] for i in range(k) if spy_list[i] > 0.0]
    dn_s = [spy_list[i] for i in range(k) if spy_list[i] < 0.0]
    dn_p = [rs[i] for i in range(k) if spy_list[i] < 0.0]
    up_cap = (sum(up_p) / sum(up_s) * 100.0) if (up_s and abs(sum(up_s)) > 1e-9) else 0.0
    dn_cap = (sum(dn_p) / sum(dn_s) * 100.0) if (dn_s and abs(sum(dn_s)) > 1e-9) else 0.0
    win_vs_spy = sum(1 for i in range(k) if rs[i] > spy_list[i]) / k * 100.0

    def _win_ret(prefix_list: tuple[str, ...]) -> Optional[float]:
        acc = 1.0
        cnt = 0
        for d, r in zip(dates, rs):
            if any(str(d).startswith(pf) for pf in prefix_list):
                acc *= (1.0 + r)
                cnt += 1
        return round((acc - 1.0) * 100.0, 2) if cnt else None

    return {
        "months": k,
        "cagr_pct": round(cagr, 2),
        "total_return_pct": round(total_ret_pct, 1),
        "vol_pct": round(vol, 2),
        "downside_vol_pct": round(down_vol, 2),
        "sharpe": round(sr, 2),
        "sortino": round(sortino, 2),
        "max_dd_pct": round(mdd, 2),
        "max_dd_months": max_uw,
        "calmar": round(calmar, 2),
        "omega": round(omega, 2),
        "ulcer_index": round(ulcer, 2),
        "upi": round(upi, 2),
        "pain_index": round(pain_idx, 2),
        "pain_ratio": round(pain_ratio, 2),
        "var95_pct": round(var95, 2),
        "cvar95_pct": round(cvar95, 2),
        "tail_ratio": round(tail_ratio, 2),
        "skewness": round(skew, 2),
        "excess_kurtosis": round(kurt, 2),
        "win_month_pct": round(win_m, 1),
        "profit_factor": round(pf, 2),
        "best_month_pct": round(srs[-1] * 100.0, 2),
        "worst_month_pct": round(srs[0] * 100.0, 2),
        "best_year_pct": round(best_yr, 2),
        "worst_year_pct": round(worst_yr, 2),
        "pos_years_pct": round(pos_yrs, 1),
        "corr_spy": round(corr_spy, 2),
        "beta_spy": round(beta_spy, 2),
        "alpha_ann_pct": round(alpha_ann, 2),
        "tracking_error_pct": round(te_pct, 2),
        "info_ratio": round(info_ratio, 2),
        "treynor": treynor,
        "upside_capture_pct": round(up_cap, 1),
        "downside_capture_pct": round(dn_cap, 1),
        "win_vs_spy_pct": round(win_vs_spy, 1),
        "ret_covid_pct": _win_ret(("2020-02", "2020-03")),
        "ret_2022_pct": _win_ret(("2022-",)),
        "ret_2025_pct": _win_ret(("2025-",)),
        "ret_2026_ytd_pct": _win_ret(("2026-",)),
    }


def simulate_strategy_blender_pure(
    strategy_ids: list[str],
    weights_pct: list[float],
    monthly_dates: list[str],
    strat_monthly_rets: dict[str, list[float]],
    spy_rets: list[float],
    shy_rets: list[float],
    latest_holdings: dict[str, dict[str, float]],
    strat_meta: dict[str, dict[str, Any]],
    rebal_fee_bps: float = 10.0,
    benchmark_monthly_rets: Optional[dict[str, list[Optional[float]]]] = None,
    benchmark_meta: Optional[list[dict[str, str]]] = None,
) -> dict[str, Any]:
    """Blend 2-5 strategies with full quant scorecard, 10-index comparison & deduplicated tickers."""
    pairs = []
    for sid, wt in zip(strategy_ids or [], weights_pct or []):
        s = str(sid or "").strip()
        w = max(0.0, float(wt or 0.0))
        if s and w > 0.0 and s in strat_monthly_rets:
            pairs.append((s, w))
    pairs = pairs[:5]
    if len(pairs) < 2 and not pairs:
        return {"error": "select_at_least_2_strategies"}
    w_tot = sum(w for _, w in pairs) or 1.0
    norm_pairs = [(s, w / w_tot) for s, w in pairs]
    n = len(monthly_dates or [])
    if n < 12:
        return {"error": "insufficient_monthly_data"}

    fee_drag_m = max(0.0, float(rebal_fee_bps or 0.0)) / 10000.0 * 0.06  # ~6% avg monthly drift rebal
    rf_all = [float(shy_rets[i]) if i < len(shy_rets) else 0.002 for i in range(n)]
    spy_all = [float(spy_rets[i]) if i < len(spy_rets) else 0.0 for i in range(n)]
    blend_r: list[float] = []
    b_nav = 100.0
    s_nav = 100.0
    b_pk = 100.0
    b_nav_s: list[float] = []
    s_nav_s: list[float] = []
    b_dd_s: list[float] = []

    for i in range(n):
        r_m = sum(w * float(strat_monthly_rets[s][i]) for s, w in norm_pairs if i < len(strat_monthly_rets[s]))
        r_m -= fee_drag_m
        r_spy = spy_all[i]
        blend_r.append(r_m)
        b_nav *= (1.0 + r_m)
        s_nav *= (1.0 + r_spy)
        if b_nav > b_pk:
            b_pk = b_nav
        b_nav_s.append(round(b_nav, 2))
        s_nav_s.append(round(s_nav, 2))
        b_dd_s.append(round((b_nav / b_pk - 1.0) * 100.0, 2))

    st_b = _compute_monthly_quant_stats(blend_r, rf_all, spy_all, monthly_dates)
    st_s = _compute_monthly_quant_stats(spy_all, rf_all, spy_all, monthly_dates)

    oos_idx = [i for i, d in enumerate(monthly_dates) if str(d) >= "2020-01"]
    st_b_oos = _compute_monthly_quant_stats(
        [blend_r[i] for i in oos_idx],
        [rf_all[i] for i in oos_idx],
        [spy_all[i] for i in oos_idx],
        [monthly_dates[i] for i in oos_idx],
    ) if len(oos_idx) >= 6 else st_b

    r_2022 = float(st_b["ret_2022_pct"] if st_b["ret_2022_pct"] is not None else 0.0)
    r_covid = float(st_b["ret_covid_pct"] if st_b["ret_covid_pct"] is not None else 0.0)

    # Multi-index benchmark comparison (honest partial-start slicing, e.g. BTCUSD 2014-10+)
    bench_rets_map = dict(benchmark_monthly_rets or {})
    bench_meta_list = list(benchmark_meta or [])
    if not bench_rets_map:
        bench_rets_map = {"SPY": spy_all}
        bench_meta_list = [{"id": "SPY", "label": "S&P 500 (SPY)", "category": "US Equity"}]

    full_cov = f"{str(monthly_dates[0])[:4]}–{str(monthly_dates[-1])[:4]}"
    benchmark_comparison: list[dict[str, Any]] = [
        {
            "id": "BLEND",
            "label": f"Blended Portfolio ({len(norm_pairs)} ตัว)",
            "category": "Portfolio",
            "coverage": full_cov,
            "is_portfolio": True,
            "cagr_pct": st_b["cagr_pct"],
            "total_return_pct": st_b["total_return_pct"],
            "vol_pct": st_b["vol_pct"],
            "sharpe": st_b["sharpe"],
            "sortino": st_b["sortino"],
            "calmar": st_b["calmar"],
            "omega": st_b["omega"],
            "upi": st_b["upi"],
            "max_dd_pct": st_b["max_dd_pct"],
            "max_dd_months": st_b["max_dd_months"],
            "cvar95_pct": st_b["cvar95_pct"],
            "win_month_pct": st_b["win_month_pct"],
            "oos_cagr_pct": st_b_oos["cagr_pct"],
            "oos_sharpe": st_b_oos["sharpe"],
            "oos_max_dd_pct": st_b_oos["max_dd_pct"],
            "corr_to_blend": 1.0,
            "ret_covid_pct": st_b["ret_covid_pct"],
            "ret_2022_pct": st_b["ret_2022_pct"],
            "ret_2026_ytd_pct": st_b["ret_2026_ytd_pct"],
        }
    ]
    benchmark_navs: dict[str, list[Optional[float]]] = {}
    benchmark_dds: dict[str, list[Optional[float]]] = {}
    annual_series_map: dict[str, dict[str, float]] = {"blend": {}}
    for d, r in zip(monthly_dates, blend_r):
        yr = str(d)[:4]
        annual_series_map["blend"][yr] = annual_series_map["blend"].get(yr, 1.0) * (1.0 + r)

    for bmeta in bench_meta_list:
        bid = str(bmeta.get("id") or "").strip()
        raw_ser = bench_rets_map.get(bid)
        if not bid or not isinstance(raw_ser, list) or not raw_ser:
            continue
        padded = [raw_ser[i] if i < len(raw_ser) else None for i in range(n)]
        first_valid = next((i for i, v in enumerate(padded) if v is not None), None)
        if first_valid is None or n - first_valid < 6:
            continue
        nav_arr: list[Optional[float]] = [None] * first_valid
        dd_arr: list[Optional[float]] = [None] * first_valid
        v_rs: list[float] = []
        v_rf: list[float] = []
        v_spy: list[float] = []
        v_dates: list[str] = []
        v_blend: list[float] = []
        cur_nav = 100.0
        cur_pk = 100.0
        for i in range(first_valid, n):
            rv = float(padded[i]) if padded[i] is not None else 0.0
            cur_nav *= (1.0 + rv)
            if cur_nav > cur_pk:
                cur_pk = cur_nav
            nav_arr.append(round(cur_nav, 2))
            dd_arr.append(round((cur_nav / cur_pk - 1.0) * 100.0, 2))
            v_rs.append(rv)
            v_rf.append(rf_all[i])
            v_spy.append(spy_all[i])
            v_dates.append(monthly_dates[i])
            v_blend.append(blend_r[i])

        bs = _compute_monthly_quant_stats(v_rs, v_rf, v_spy, v_dates)
        v_oos = [j for j, d in enumerate(v_dates) if str(d) >= "2020-01"]
        bs_oos = _compute_monthly_quant_stats(
            [v_rs[j] for j in v_oos],
            [v_rf[j] for j in v_oos],
            [v_spy[j] for j in v_oos],
            [v_dates[j] for j in v_oos],
        ) if len(v_oos) >= 6 else bs
        corr_bl = round(_pearson_corr_pure(v_blend, v_rs), 2)
        cov_lbl = f"{str(v_dates[0])[:4]}–{str(v_dates[-1])[:4]}"
        benchmark_comparison.append(
            {
                "id": bid,
                "label": str(bmeta.get("label") or bid),
                "category": str(bmeta.get("category") or "Index"),
                "coverage": cov_lbl,
                "is_portfolio": False,
                "cagr_pct": bs["cagr_pct"],
                "total_return_pct": bs["total_return_pct"],
                "vol_pct": bs["vol_pct"],
                "sharpe": bs["sharpe"],
                "sortino": bs["sortino"],
                "calmar": bs["calmar"],
                "omega": bs["omega"],
                "upi": bs["upi"],
                "max_dd_pct": bs["max_dd_pct"],
                "max_dd_months": bs["max_dd_months"],
                "cvar95_pct": bs["cvar95_pct"],
                "win_month_pct": bs["win_month_pct"],
                "oos_cagr_pct": bs_oos["cagr_pct"],
                "oos_sharpe": bs_oos["sharpe"],
                "oos_max_dd_pct": bs_oos["max_dd_pct"],
                "corr_to_blend": corr_bl,
                "ret_covid_pct": bs["ret_covid_pct"],
                "ret_2022_pct": bs["ret_2022_pct"],
                "ret_2026_ytd_pct": bs["ret_2026_ytd_pct"],
            }
        )
        benchmark_navs[bid] = nav_arr
        benchmark_dds[bid] = dd_arr
        if bid in ("SPY", "QQQ", "BAL_60_40", "GLD", "EEM"):
            ym: dict[str, float] = {}
            for d, rv in zip(v_dates, v_rs):
                yr = str(d)[:4]
                ym[yr] = ym.get(yr, 1.0) * (1.0 + rv)
            annual_series_map[bid] = ym

    all_years = sorted({str(d)[:4] for d in monthly_dates})
    annual_comparison: list[dict[str, Any]] = []
    for yr in all_years:
        row: dict[str, Any] = {
            "year": yr,
            "blend": round((annual_series_map["blend"].get(yr, 1.0) - 1.0) * 100.0, 2),
        }
        for bid in ("SPY", "QQQ", "BAL_60_40", "GLD", "EEM"):
            if bid in annual_series_map and yr in annual_series_map[bid]:
                row[bid] = round((annual_series_map[bid][yr] - 1.0) * 100.0, 2)
            else:
                row[bid] = None
        annual_comparison.append(row)

    # Pairwise correlations & diversification benefit
    pair_corrs = []
    for i in range(len(norm_pairs)):
        for j in range(i + 1, len(norm_pairs)):
            pair_corrs.append(_pearson_corr_pure(strat_monthly_rets[norm_pairs[i][0]], strat_monthly_rets[norm_pairs[j][0]]))
    avg_corr = (sum(pair_corrs) / len(pair_corrs)) if pair_corrs else 1.0

    indiv_vols = []
    for s, w in norm_pairs:
        rs = strat_monthly_rets[s]
        mu = sum(rs) / len(rs)
        sd = math.sqrt(sum((x - mu) ** 2 for x in rs) / max(len(rs) - 1, 1)) * math.sqrt(12.0) * 100.0
        indiv_vols.append((w, sd))
    w_avg_vol = sum(w * v for w, v in indiv_vols)
    div_benefit_pct = ((w_avg_vol - st_b["vol_pct"]) / w_avg_vol * 100.0) if w_avg_vol > 0.1 else 0.0

    # Deduplicated unified ticker holdings
    tk_tot: dict[str, float] = {}
    tk_src: dict[str, list[str]] = {}
    for s, w in norm_pairs:
        hmap = latest_holdings.get(s) or {"SHY": 100.0}
        hs = sum(max(0.0, float(v)) for v in hmap.values()) or 100.0
        short_nm = str((strat_meta.get(s) or {}).get("short_name") or s)[:16]
        for tk, wt_tk in hmap.items():
            v = max(0.0, float(wt_tk))
            if v <= 0.1:
                continue
            contrib = w * (v / hs) * 100.0
            tk_u = str(tk).upper()
            tk_tot[tk_u] = tk_tot.get(tk_u, 0.0) + contrib
            tk_src.setdefault(tk_u, [])
            if short_nm not in tk_src[tk_u]:
                tk_src[tk_u].append(short_nm)

    tot_tk = sum(tk_tot.values()) or 100.0
    unified_tickers = sorted(
        [
            {
                "ticker": tk,
                "weight_pct": round((wt / tot_tk) * 100.0, 2),
                "contributors": ", ".join(tk_src.get(tk, [])[:3]),
            }
            for tk, wt in tk_tot.items()
            if (wt / tot_tk) * 100.0 >= 0.4
        ],
        key=lambda x: -x["weight_pct"],
    )[:20]

    selected_summary = [
        {
            "id": s,
            "name": str((strat_meta.get(s) or {}).get("short_name") or s),
            "grade": str((strat_meta.get(s) or {}).get("grade") or "-"),
            "weight_pct": round(w * 100.0, 1),
        }
        for s, w in norm_pairs
    ]

    return {
        "selected": selected_summary,
        "blended_stats": st_b,
        "blended_oos_stats": st_b_oos,
        "spy_stats": st_s,
        "ret_2022_pct": r_2022,
        "ret_covid_pct": r_covid,
        "avg_pairwise_corr": round(avg_corr, 3),
        "weighted_avg_vol_pct": round(w_avg_vol, 2),
        "div_benefit_pct": round(max(0.0, div_benefit_pct), 1),
        "unified_tickers": unified_tickers,
        "blended_monthly_rets": [round(x, 5) for x in blend_r],
        "dates": monthly_dates,
        "blended_nav": b_nav_s,
        "spy_nav": s_nav_s,
        "blended_dd_pct": b_dd_s,
        "benchmark_comparison": benchmark_comparison,
        "benchmark_navs": benchmark_navs,
        "benchmark_dds": benchmark_dds,
        "annual_comparison": annual_comparison,
        "summary_th": (
            f"พอร์ตผสม {len(norm_pairs)} กลยุทธ์: CAGR {st_b['cagr_pct']:.2f}% (SPY {st_s['cagr_pct']:.2f}%) | "
            f"Sharpe {st_b['sharpe']:.2f} (OOS {st_b_oos['sharpe']:.2f}) | Sortino {st_b['sortino']:.2f} | "
            f"Calmar {st_b['calmar']:.2f} | MaxDD {st_b['max_dd_pct']:.1f}% | ปี 2022 {r_2022:+.1f}% | "
            f"Avg Corr {avg_corr:.2f} ลดความผันผวนได้ {max(0.0, div_benefit_pct):.1f}%"
        ),
    }


def simulate_fire_sequence_pure(
    monthly_dates: list[str],
    blended_monthly_rets: list[float],
    initial_thb: float = 500000.0,
    monthly_dca_thb: float = 15000.0,
    years_accum: int = 10,
    years_retire: int = 20,
    swr_pct: float = 4.0,
    inflation_pct: float = 2.5,
) -> dict[str, Any]:
    """200-path 12M-block-bootstrap FIRE Accumulation + Sequence-of-Returns Retirement Simulator."""
    rets = [float(x) for x in (blended_monthly_rets or [])]
    n = len(rets)
    if n < 24:
        return {"error": "insufficient_monthly_returns"}

    init_v = max(0.0, float(initial_thb or 0.0))
    dca_v = max(0.0, float(monthly_dca_thb or 0.0))
    y_acc = max(1, min(35, int(years_accum or 10)))
    y_ret = max(5, min(40, int(years_retire or 20)))
    swr = max(1.0, min(10.0, float(swr_pct or 4.0))) / 100.0
    infl = max(0.0, min(10.0, float(inflation_pct or 2.5))) / 100.0
    infl_m = (1.0 + infl) ** (1.0 / 12.0) - 1.0

    rng = random.Random(42)
    n_paths = 200
    m_acc = y_acc * 12
    m_ret = y_ret * 12
    block = 12
    max_start = max(1, n - block)

    def _sample_seq(length: int) -> list[float]:
        out: list[float] = []
        while len(out) < length:
            st = rng.randint(0, max_start - 1)
            out.extend(rets[st : st + block])
        return out[:length]

    # Phase 1: Accumulation
    acc_end_nom: list[float] = []
    acc_yearly: list[list[float]] = [[] for _ in range(y_acc + 1)]
    for _ in range(n_paths):
        seq = _sample_seq(m_acc)
        v = init_v
        acc_yearly[0].append(v)
        for m_i, r in enumerate(seq, start=1):
            v = v * (1.0 + r) + dca_v
            if m_i % 12 == 0:
                acc_yearly[m_i // 12].append(v)
        acc_end_nom.append(v)

    acc_end_nom.sort()
    p10_acc = acc_end_nom[int(0.10 * n_paths)]
    p50_acc = acc_end_nom[int(0.50 * n_paths)]
    p90_acc = acc_end_nom[int(0.90 * n_paths)]
    infl_fac_acc = (1.0 + infl) ** y_acc
    p50_acc_real = p50_acc / infl_fac_acc

    # Phase 2: Retirement Sequence-of-Returns Risk starting from P50 nominal accumulated wealth
    start_ret_w = max(p50_acc, init_v, 100000.0)
    base_wd_m = (start_ret_w * swr) / 12.0
    safe_monthly_real_thb = (p50_acc_real * swr) / 12.0

    survived = 0
    ret_yearly: list[list[float]] = [[] for _ in range(y_ret + 1)]
    for _ in range(n_paths):
        seq = _sample_seq(m_ret)
        v = start_ret_w
        wd = base_wd_m
        alive = True
        ret_yearly[0].append(v)
        for m_i, r in enumerate(seq, start=1):
            v = v * (1.0 + r) - wd
            wd *= (1.0 + infl_m)
            if v <= 0.0:
                v = 0.0
                alive = False
            if m_i % 12 == 0:
                ret_yearly[m_i // 12].append(v)
        if alive:
            survived += 1

    survival_pct = (survived / n_paths) * 100.0

    def _pct(arr: list[float], q: float) -> float:
        s_arr = sorted(arr)
        idx = min(len(s_arr) - 1, max(0, int(q * len(s_arr))))
        return round(s_arr[idx], 0)

    # Combine timeline (Accum + Retire)
    labels = [f"Y{y}" for y in range(0, y_acc + y_ret + 1)]
    p10_curve: list[float] = []
    p50_curve: list[float] = []
    p90_curve: list[float] = []
    for y in range(0, y_acc + 1):
        p10_curve.append(_pct(acc_yearly[y], 0.10))
        p50_curve.append(_pct(acc_yearly[y], 0.50))
        p90_curve.append(_pct(acc_yearly[y], 0.90))
    for y in range(1, y_ret + 1):
        p10_curve.append(_pct(ret_yearly[y], 0.10))
        p50_curve.append(_pct(ret_yearly[y], 0.50))
        p90_curve.append(_pct(ret_yearly[y], 0.90))

    verdict = "FIRE READY" if survival_pct >= 90.0 else ("MODERATE" if survival_pct >= 75.0 else "HIGH SEQUENCE RISK")
    summary_th = (
        f"สะสม {y_acc} ปี (เริ่ม ฿{init_v:,.0f} + DCA ฿{dca_v:,.0f}/ด.): มัธยฐาน ฿{p50_acc/1e6:.2f}M "
        f"(P10 โชคร้าย ฿{p10_acc/1e6:.2f}M | มูลค่าจริงวันนี้ ฿{p50_acc_real/1e6:.2f}M) → "
        f"เกษียณ {y_ret} ปี (SWR {swr_pct:.1f}%): โอกาสรอด {survival_pct:.0f}% • ถอนใช้ได้ ~฿{safe_monthly_real_thb:,.0f}/เดือน ({verdict})"
    )
    return {
        "initial_thb": round(init_v, 0),
        "monthly_dca_thb": round(dca_v, 0),
        "years_accum": y_acc,
        "years_retire": y_ret,
        "swr_pct": round(swr_pct, 1),
        "inflation_pct": round(inflation_pct, 1),
        "p10_accum_thb": round(p10_acc, 0),
        "p50_accum_thb": round(p50_acc, 0),
        "p90_accum_thb": round(p90_acc, 0),
        "p50_accum_real_thb": round(p50_acc_real, 0),
        "safe_monthly_real_thb": round(safe_monthly_real_thb, 0),
        "survival_rate_pct": round(survival_pct, 1),
        "verdict": verdict,
        "timeline_labels": labels,
        "p10_path": p10_curve,
        "p50_path": p50_curve,
        "p90_path": p90_curve,
        "summary_th": summary_th,
    }


def combine_factors_pure(
    weights_map: dict[str, float],
    factor_catalog: list[dict[str, Any]],
    ic_corr_matrix: list[list[float]],
    stock_zscores: dict[str, list[float]],
) -> dict[str, Any]:
    """Combine cross-sectional factors via IC covariance & rank all 73 US stocks (pure stdlib)."""
    ids = [str(f["id"]) for f in (factor_catalog or [])]
    n = len(ids)
    if n == 0:
        return {"error": "no_factors"}

    raw_w = [float((weights_map or {}).get(fid, 0.0) or 0.0) for fid in ids]
    s_abs = sum(abs(x) for x in raw_w)
    w = [x / s_abs for x in raw_w] if s_abs > 1e-9 else [1.0 / n] * n

    ics = [float(f.get("mean_ic") or 0.0) for f in factor_catalog]
    ic_stds = [max(0.01, float(f.get("ic_std") or 0.10)) for f in factor_catalog]

    comp_ic = sum(w[i] * ics[i] for i in range(n))
    comp_var = 0.0
    for i in range(n):
        for j in range(n):
            cij = float(ic_corr_matrix[i][j]) if (i < len(ic_corr_matrix) and j < len(ic_corr_matrix[i])) else (1.0 if i == j else 0.0)
            comp_var += w[i] * w[j] * ic_stds[i] * ic_stds[j] * cij
    comp_std = math.sqrt(max(comp_var, 1e-9))
    comp_ir = comp_ic / comp_std

    # Effective number of independent bets (1 / sum w_i^2 adjusted by avg corr)
    hhi = sum(x * x for x in w)
    enb = 1.0 / hhi if hhi > 1e-9 else 1.0

    # Score all stocks
    scored = []
    for tk, zvec in (stock_zscores or {}).items():
        if not zvec or len(zvec) < n:
            continue
        sc = sum(w[i] * float(zvec[i]) for i in range(n))
        scored.append((tk, sc))
    scored.sort(key=lambda x: -x[1])
    top10 = [{"rank": r_i + 1, "ticker": tk, "score": round(sc, 3)} for r_i, (tk, sc) in enumerate(scored[:10])]
    bot5 = [{"rank": len(scored) - 4 + r_i, "ticker": tk, "score": round(sc, 3)} for r_i, (tk, sc) in enumerate(scored[-5:])]

    return {
        "weights_norm": {ids[i]: round(w[i], 3) for i in range(n)},
        "composite_ic": round(comp_ic, 4),
        "composite_ic_std": round(comp_std, 4),
        "composite_ic_ir": round(comp_ir, 3),
        "effective_factors": round(enb, 2),
        "top10": top10,
        "bottom5": bot5,
        "summary_th": (
            f"Multi-Factor Composite: Mean Rank-IC {comp_ic:+.4f} | IC-IR {comp_ir:+.2f} | "
            f"Effective Factors {enb:.2f} | Top Pick: {top10[0]['ticker'] if top10 else '-'}"
        ),
    }


def simulate_funding_carry_pure(
    dates: list[str],
    coin_daily_funding_pct: dict[str, list[float]],
    selected_coins: list[str],
    capital_usd: float = 10000.0,
    leverage: float = 1.0,
    fee_bps_rt: float = 12.0,
    neg_stop_pct: float = -0.03,
) -> dict[str, Any]:
    """Delta-neutral Spot Long + Perp Short Funding Carry simulation (pure stdlib)."""
    coins = [c for c in (selected_coins or []) if c in (coin_daily_funding_pct or {})]
    if not coins:
        coins = list((coin_daily_funding_pct or {}).keys())[:2]
    n = len(dates or [])
    if not coins or n < 5:
        return {"error": "insufficient_funding_data", "dates": []}

    cap = max(100.0, float(capital_usd or 10000.0))
    lev = max(0.5, min(3.0, float(leverage or 1.0)))
    rt_fee = max(0.0, float(fee_bps_rt or 12.0)) / 10000.0
    neg_thr = float(neg_stop_pct if neg_stop_pct is not None else -0.03) / 100.0

    # Per-coin capital allocation (cash-and-carry uses 50% spot + 50% perp margin at 1x)
    exposure_mult = lev / (1.0 + lev) * 2.0 if lev >= 1.0 else lev
    active = False
    nav = cap
    pk = cap
    mdd = 0.0
    daily_rs: list[float] = []
    nav_s: list[float] = []
    cum_fund_s: list[float] = []
    cum_f = 0.0
    pos_days = 0
    fee_drag_tot = 0.0

    for i in range(n):
        prev_rate = sum(float(coin_daily_funding_pct[c][i - 1]) / 100.0 for c in coins if i > 0 and i - 1 < len(coin_daily_funding_pct[c])) / len(coins) if i > 0 else 0.0001
        want_active = prev_rate >= neg_thr
        cur_rate = sum(float(coin_daily_funding_pct[c][i]) / 100.0 for c in coins if i < len(coin_daily_funding_pct[c])) / len(coins)
        cost = 0.0
        if want_active != active:
            cost = rt_fee * 0.5 * exposure_mult
            active = want_active
            fee_drag_tot += cost * 100.0
        day_r = (cur_rate * exposure_mult if active else 0.0) - cost
        if day_r > 0.0:
            pos_days += 1
        cum_f += (cur_rate * exposure_mult * 100.0 if active else 0.0)
        nav *= (1.0 + day_r)
        if nav > pk:
            pk = nav
        dd = (nav / pk - 1.0) * 100.0
        if dd < mdd:
            mdd = dd
        daily_rs.append(day_r)
        nav_s.append(round(nav, 2))
        cum_fund_s.append(round(cum_f, 2))

    yrs = max(n / 365.0, 0.1)
    tot_ret_pct = (nav / cap - 1.0) * 100.0
    apy_pct = ((nav / cap) ** (1.0 / yrs) - 1.0) * 100.0
    mu = sum(daily_rs) / n
    sd = math.sqrt(sum((x - mu) ** 2 for x in daily_rs) / max(n - 1, 1))
    sr = (mu / sd) * math.sqrt(365.0) if sd > 1e-9 else 0.0
    avg_daily_pos = max(0.00005, (apy_pct / 100.0) / 365.0)
    breakeven_d = int(round((rt_fee * exposure_mult) / avg_daily_pos)) if avg_daily_pos > 0 else 999

    step = max(1, n // 120)
    idxs = list(range(0, n, step))
    if idxs[-1] != n - 1:
        idxs.append(n - 1)

    return {
        "coins": coins,
        "capital_usd": round(cap, 0),
        "leverage": round(lev, 1),
        "net_apy_pct": round(apy_pct, 2),
        "total_return_pct": round(tot_ret_pct, 2),
        "final_nav_usd": round(nav, 2),
        "sharpe": round(sr, 2),
        "max_dd_pct": round(mdd, 2),
        "pos_days_pct": round((pos_days / n) * 100.0, 1),
        "fee_drag_pct": round(fee_drag_tot, 2),
        "breakeven_days": min(999, breakeven_d),
        "dates": [dates[i] for i in idxs],
        "nav": [nav_s[i] for i in idxs],
        "cum_funding_pct": [cum_fund_s[i] for i in idxs],
        "summary_th": (
            f"Funding Carry ({'/'.join(c.replace('USDT','') for c in coins)}, {lev:.1f}x): Net APY {apy_pct:+.2f}% "
            f"(SR {sr:.2f}, MaxDD {mdd:.2f}%, Fee Drag {fee_drag_tot:.2f}%, คุ้มทุน ~{min(999, breakeven_d)} วัน)"
        ),
    }


def simulate_survivorship_stress_pure(
    strategy_stats: dict[str, Any],
    annual_bankruptcy_pct: float = 2.0,
    delist_loss_pct: float = -90.0,
    haircut_bps: float = 100.0,
    avg_holdings: int = 12,
) -> dict[str, Any]:
    """500-trial seeded delisting/bankruptcy & survivorship-bias haircut stress test (pure stdlib)."""
    base_cagr = float(strategy_stats.get("cagr_pct") or 12.0) / 100.0
    base_vol = max(0.04, float(strategy_stats.get("vol_pct") or 14.0) / 100.0)
    base_sr = float(strategy_stats.get("sharpe") or 0.90)
    base_mdd = float(strategy_stats.get("max_dd_pct") or -18.0)

    n_hold = max(1, min(100, int(avg_holdings or 12)))
    p_bank = max(0.0, min(0.25, float(annual_bankruptcy_pct or 2.0) / 100.0))
    d_loss = -abs(max(10.0, min(100.0, float(delist_loss_pct or -90.0)))) / 100.0
    hc = max(0.0, float(haircut_bps or 100.0)) / 10000.0

    rng = random.Random(101)
    years = 14
    n_trials = 500
    exp_rf = base_cagr - base_sr * base_vol

    st_cagrs: list[float] = []
    st_srs: list[float] = []
    st_mdds: list[float] = []

    for _ in range(n_trials):
        nav = 100.0
        pk = 100.0
        mdd = 0.0
        yr_rs: list[float] = []
        for _y in range(years):
            # Annual return draw matching base mean/vol, plus haircut + Bernoulli delisting hits across holdings
            r_y = rng.gauss(base_cagr, base_vol) - hc
            hits = sum(1 for _h in range(n_hold) if rng.random() < p_bank)
            if hits > 0:
                r_y += (hits / n_hold) * d_loss
            r_y = max(-0.95, r_y)
            nav *= (1.0 + r_y)
            if nav > pk:
                pk = nav
            dd = (nav / pk - 1.0) * 100.0
            if dd < mdd:
                mdd = dd
            yr_rs.append(r_y)
        cagr_t = ((nav / 100.0) ** (1.0 / years) - 1.0) * 100.0
        mu_t = sum(yr_rs) / years
        sd_t = math.sqrt(sum((x - mu_t) ** 2 for x in yr_rs) / max(years - 1, 1))
        sr_t = (mu_t - exp_rf) / sd_t if sd_t > 1e-6 else 0.0
        st_cagrs.append(cagr_t)
        st_srs.append(sr_t)
        st_mdds.append(mdd)

    st_cagrs.sort()
    st_srs.sort()
    st_mdds.sort()
    p50_cagr = st_cagrs[n_trials // 2]
    p5_cagr = st_cagrs[int(0.05 * n_trials)]
    p50_sr = st_srs[n_trials // 2]
    p50_mdd = st_mdds[n_trials // 2]
    p95_worst_mdd = st_mdds[int(0.05 * n_trials)]
    drag_pct = p50_cagr - base_cagr * 100.0

    # Check if strategy stays above institutional minimums (CAGR >= 7%, SR >= 0.55, MDD >= -32%)
    if p50_sr >= 0.65 and p50_cagr >= 7.5 and p50_mdd >= -30.0:
        verdict = "SURVIVES"
    elif p50_sr >= 0.45 and p50_cagr >= 5.0:
        verdict = "WATCH"
    else:
        verdict = "FRAGILE"

    return {
        "strategy_id": str(strategy_stats.get("id") or "-"),
        "base_cagr_pct": round(base_cagr * 100.0, 2),
        "base_sharpe": round(base_sr, 2),
        "base_mdd_pct": round(base_mdd, 2),
        "annual_bankruptcy_pct": round(p_bank * 100.0, 2),
        "delist_loss_pct": round(d_loss * 100.0, 1),
        "haircut_bps": round(hc * 10000.0, 0),
        "avg_holdings": n_hold,
        "stressed_cagr_p50_pct": round(p50_cagr, 2),
        "stressed_cagr_p5_pct": round(p5_cagr, 2),
        "stressed_sharpe_p50": round(p50_sr, 2),
        "stressed_mdd_p50_pct": round(p50_mdd, 2),
        "stressed_mdd_p95_pct": round(p95_worst_mdd, 2),
        "annual_drag_pct": round(drag_pct, 2),
        "verdict": verdict,
        "summary_th": (
            f"จำลอง 500 เส้นทาง (ล้มละลาย {p_bank*100:.1f}%/ปี, ร่วง {d_loss*100:.0f}%, Haircut {hc*10000:.0f} bps): "
            f"CAGR {base_cagr*100:.1f}% → {p50_cagr:.1f}% ({drag_pct:+.1f}%/ปี) | "
            f"SR {base_sr:.2f} → {p50_sr:.2f} | Worst MDD (P95) {p95_worst_mdd:.1f}% → {verdict}"
        ),
    }


# ==============================================================================
# Alpha Regeneration: Walk-Forward Re-Optimization Cadence Lab (Pure Stdlib)
# Compares Static vs 1M / 3M / 1Y / 3Y / 5Y parameter re-optimization & swaps
# ==============================================================================
_CADENCE_SPECS: tuple[tuple[str, int, str], ...] = (
    ("static", 0, "Static (ไม่เปลี่ยน)"),
    ("1M", 1, "ทุก 1 เดือน (1M)"),
    ("3M", 3, "ทุกไตรมาส (3M)"),
    ("1Y", 12, "ทุก 1 ปี (1Y)"),
    ("3Y", 36, "ทุก 3 ปี (3Y)"),
    ("5Y", 60, "ทุก 5 ปี (5Y)"),
)


def _format_param_diff(old_p: dict[str, Any], new_p: dict[str, Any]) -> str:
    diffs: list[str] = []
    keys = list(dict.fromkeys(list((old_p or {}).keys()) + list((new_p or {}).keys())))
    for k in keys:
        ov = (old_p or {}).get(k)
        nv = (new_p or {}).get(k)
        if ov != nv:
            diffs.append(f"{k} {ov}→{nv}")
    if not diffs:
        return "คงค่าเดิม"
    return ", ".join(diffs[:4]) + ("…" if len(diffs) > 4 else "")


def _score_window_objective(stats: dict[str, Any], objective: str) -> float:
    sr = float(stats.get("sharpe") or 0.0)
    mdd = abs(float(stats.get("max_dd_pct") or 0.0))
    cal = float(stats.get("calmar") or 0.0)
    obj = str(objective or "sharpe_dd").strip().lower()
    if obj == "sharpe":
        return sr
    if obj == "calmar":
        return cal
    return sr - 0.025 * max(0.0, mdd - 20.0)


def _build_nav_and_dd(rs: list[float]) -> tuple[list[float], list[float]]:
    nav = 100.0
    pk = 100.0
    navs: list[float] = []
    dds: list[float] = []
    for r in rs:
        nav *= max(1.0 + r, 1e-6)
        if nav > pk:
            pk = nav
        navs.append(round(nav, 2))
        dds.append(round((nav / pk - 1.0) * 100.0, 2))
    return navs, dds


def _compounded_pct(rs: list[float]) -> float:
    acc = 1.0
    for r in rs:
        acc *= max(1.0 + r, 1e-6)
    return round((acc - 1.0) * 100.0, 2)


def _norm_cdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def _norm_ppf(p: float) -> float:
    """Acklam rational inverse normal CDF (pure stdlib, ~1e-8 accuracy)."""
    p = max(1e-9, min(1.0 - 1e-9, float(p)))
    a = (-3.969683028665376e+01, 2.209460984245205e+02, -2.759285104469687e+02,
         1.383577518672690e+02, -3.066479806614716e+01, 2.506628277459239e+00)
    b = (-5.447609879822406e+01, 1.615858368580409e+02, -1.556989798598866e+02,
         6.680131188771972e+01, -1.328068155288572e+01)
    c = (-7.784894002430293e-03, -3.223964580411365e-01, -2.400758277161838e+00,
         -2.549732539343734e+00, 4.374664141464968e+00, 2.938163982698783e+00)
    d = (7.784695709041462e-03, 3.224671290700398e-01, 2.445134137142996e+00,
         3.754408661907416e+00)
    plow, phigh = 0.02425, 1.0 - 0.02425
    if p < plow:
        q = math.sqrt(-2.0 * math.log(p))
        return (((((c[0]*q + c[1])*q + c[2])*q + c[3])*q + c[4])*q + c[5]) / ((((d[0]*q + d[1])*q + d[2])*q + d[3])*q + 1.0)
    if p <= phigh:
        q = p - 0.5
        r = q * q
        return (((((a[0]*r + a[1])*r + a[2])*r + a[3])*r + a[4])*r + a[5])*q / (((((b[0]*r + b[1])*r + b[2])*r + b[3])*r + b[4])*r + 1.0)
    q = math.sqrt(-2.0 * math.log(1.0 - p))
    return -(((((c[0]*q + c[1])*q + c[2])*q + c[3])*q + c[4])*q + c[5]) / ((((d[0]*q + d[1])*q + d[2])*q + d[3])*q + 1.0)


def _compute_dsr_monthly(
    sr_ann: float,
    n_months: int,
    skew: float,
    ex_kurt: float,
    n_trials: int,
) -> tuple[float, float, float]:
    """Bailey & López de Prado (2014) Deflated Sharpe Ratio on monthly returns."""
    n_obs = max(12, int(n_months))
    sr_m = float(sr_ann) / math.sqrt(12.0)
    n_tr = max(1, int(n_trials))
    if n_tr <= 1:
        sr0_m = 0.0
    else:
        euler_g = 0.5772156649
        z_max = (1.0 - euler_g) * _norm_ppf(1.0 - 1.0 / n_tr) + euler_g * _norm_ppf(1.0 - 1.0 / (n_tr * math.e))
        sr0_m = z_max / math.sqrt(max(n_obs - 1, 1))
    sr0_ann = sr0_m * math.sqrt(12.0)
    # raw kurtosis = ex_kurt + 3.0 -> (kurt - 1)/4 = (ex_kurt + 2)/4
    denom_sq = max(1e-6, 1.0 - float(skew) * sr_m + ((float(ex_kurt) + 2.0) / 4.0) * (sr_m * sr_m))
    z_stat = (sr_m - sr0_m) * math.sqrt(max(n_obs - 1, 1)) / math.sqrt(denom_sq)
    dsr_pct = round(_norm_cdf(z_stat) * 100.0, 1)
    return dsr_pct, round(100.0 - dsr_pct, 1), round(sr0_ann, 2)


def _avg_ranks(vals: list[float]) -> list[float]:
    n = len(vals)
    order = sorted(range(n), key=lambda i: vals[i])
    ranks = [0.0] * n
    i = 0
    while i < n:
        j = i
        while j + 1 < n and vals[order[j + 1]] == vals[order[i]]:
            j += 1
        avg_r = (i + j) * 0.5 + 1.0
        for m in range(i, j + 1):
            ranks[order[m]] = avg_r
        i = j + 1
    return ranks


def _spearman_rank_corr_pure(xs: list[float], ys: list[float]) -> float:
    k = min(len(xs), len(ys))
    if k < 3:
        return 0.0
    rx = _avg_ranks(xs[:k])
    ry = _avg_ranks(ys[:k])
    mx = sum(rx) / k
    my = sum(ry) / k
    num = sum((rx[i] - mx) * (ry[i] - my) for i in range(k))
    dx = math.sqrt(sum((rx[i] - mx) ** 2 for i in range(k)))
    dy = math.sqrt(sum((ry[i] - my) ** 2 for i in range(k)))
    return num / (dx * dy) if (dx * dy) > 1e-12 else 0.0


def _paired_block_bootstrap_wf(
    cad_rs: list[float],
    static_rs: list[float],
    rf_rs: list[float],
    n_paths: int = 150,
    block: int = 12,
    seed: int = 42,
    is_static: bool = False,
) -> dict[str, float]:
    """Paired 12-month block bootstrap comparing cadence vs Static on identical blocks."""
    n = len(cad_rs)
    if n < 24 or n_paths < 10:
        return {
            "boot_sr_p05": 0.0,
            "boot_sr_p50": 0.0,
            "boot_pos_sr_pct": 0.0,
            "boot_mdd_p95_pct": 0.0,
            "boot_beat_static_pct": 50.0 if is_static else 0.0,
            "boot_pvalue": 1.0,
        }
    blk = min(block, max(3, n // 3))
    max_st = max(1, n - blk)
    rng = random.Random(seed)
    c_exc = [cad_rs[i] - rf_rs[i] for i in range(n)]
    s_exc = [static_rs[i] - rf_rs[i] for i in range(n)]
    sqrt12 = math.sqrt(12.0)

    sr_c_list: list[float] = []
    mdd_c_list: list[float] = []
    beat_cnt = 0
    for _ in range(n_paths):
        idx: list[int] = []
        while len(idx) < n:
            st = rng.randint(0, max_st - 1)
            idx.extend(range(st, st + blk))
        idx = idx[:n]

        # Cadence SR & MDD
        ec_sum = 0.0
        ec_sq = 0.0
        es_sum = 0.0
        es_sq = 0.0
        nav = 1.0
        pk = 1.0
        mdd = 0.0
        for ii in idx:
            ec = c_exc[ii]
            ec_sum += ec
            ec_sq += ec * ec
            es = s_exc[ii]
            es_sum += es
            es_sq += es * es
            nav *= max(1.0 + cad_rs[ii], 1e-6)
            if nav > pk:
                pk = nav
            dd = nav / pk - 1.0
            if dd < mdd:
                mdd = dd
        mc = ec_sum / n
        vc = max(0.0, (ec_sq / n) - mc * mc)
        src = (mc / math.sqrt(vc)) * sqrt12 if vc > 1e-12 else 0.0
        ms = es_sum / n
        vs = max(0.0, (es_sq / n) - ms * ms)
        srs = (ms / math.sqrt(vs)) * sqrt12 if vs > 1e-12 else 0.0
        sr_c_list.append(src)
        mdd_c_list.append(mdd * 100.0)
        if src > srs:
            beat_cnt += 1

    sr_c_list.sort()
    mdd_c_list.sort()
    p05_sr = _pct_quantile(sr_c_list, 0.05)
    p50_sr = _pct_quantile(sr_c_list, 0.50)
    p95_mdd = _pct_quantile(mdd_c_list, 0.05)  # worst 5% drawdown (most negative)
    pos_pct = sum(1 for v in sr_c_list if v > 0.0) / n_paths * 100.0
    beat_pct = 50.0 if is_static else (beat_cnt / n_paths * 100.0)
    pval = 1.0 if is_static else max(1.0 / n_paths, 1.0 - (beat_cnt / n_paths))
    return {
        "boot_sr_p05": round(p05_sr, 2),
        "boot_sr_p50": round(p50_sr, 2),
        "boot_pos_sr_pct": round(pos_pct, 1),
        "boot_mdd_p95_pct": round(p95_mdd, 1),
        "boot_beat_static_pct": round(beat_pct, 1),
        "boot_pvalue": round(pval, 3),
    }


def _compute_regime_consistency(
    rs: list[float],
    rf_rs: list[float],
    dates: list[str],
) -> tuple[float, int, int]:
    """Fraction of 3-year market regimes with positive annualized excess Sharpe."""
    blocks = ((2012, 2014), (2015, 2017), (2018, 2020), (2021, 2023), (2024, 2026))
    pos = 0
    tot = 0
    for y0, y1 in blocks:
        ex_vals = []
        for i, d in enumerate(dates):
            yr = int(str(d)[:4])
            if y0 <= yr <= y1:
                ex_vals.append(rs[i] - rf_rs[i])
        if len(ex_vals) >= 12:
            tot += 1
            if (sum(ex_vals) / len(ex_vals)) > 0.0:
                pos += 1
    if tot == 0:
        return 0.0, 0, 0
    return round((pos / tot) * 100.0, 1), pos, tot


def _score_wf_robustness(row: dict[str, Any]) -> tuple[float, str, str, dict[str, float]]:
    """5-Pillar composite Walk-Forward Robustness Score (0-100), Grade & Overfit Verdict."""
    is_stat = row.get("id") == "static"
    sr = float(row.get("sharpe") or 0.0)
    oos_sr = float(row.get("oos_sharpe") or 0.0)
    wfe = float(row.get("wfe_pct") if row.get("wfe_pct") is not None else 70.0)
    pbo = row.get("pbo_pct")
    rank_r = float(row.get("is_oos_rank_corr") or 0.0)
    dsr = float(row.get("dsr_pct") or 0.0)
    boot_p05 = float(row.get("boot_sr_p05") or 0.0)
    boot_mdd = abs(float(row.get("boot_mdd_p95_pct") or 25.0))
    cvar95 = abs(float(row.get("cvar95_pct") or 6.0))
    reg_pct = float(row.get("regime_pos_pct") or 0.0)
    stress_sr = float(row.get("cost_stress_2x_sr") or 0.0)
    r22 = float(row.get("ret_2022_pct") if row.get("ret_2022_pct") is not None else -10.0)
    oos_ret = float(row.get("oos_retention_pct") if row.get("oos_retention_pct") is not None else 80.0)
    decay = row.get("overfit_decay_sr")
    dsr_delta = float(row.get("delta_sharpe") or 0.0)

    # P1: OOS Edge (25 pts)
    p1 = min(25.0, max(0.0, (sr + oos_sr) * 10.5))
    # P2: Anti-Overfitting (25 pts)
    if is_stat:
        p2 = min(15.0, max(0.0, (oos_ret / 110.0) * 15.0)) + 10.0
    else:
        wfe_pts = min(10.0, max(0.0, (wfe / 100.0) * 10.0))
        pbo_val = float(pbo) if pbo is not None else 50.0
        pbo_pts = min(10.0, max(0.0, ((100.0 - pbo_val) / 80.0) * 10.0))
        rnk_pts = min(5.0, max(0.0, ((rank_r + 0.20) / 0.80) * 5.0))
        p2 = wfe_pts + pbo_pts + rnk_pts
    # P3: Multiple-Testing DSR (15 pts)
    p3 = min(15.0, max(0.0, (dsr / 100.0) * 15.0))
    # P4: Bootstrap & Tail Resilience (20 pts)
    p4_sr = min(10.0, max(0.0, ((boot_p05 + 0.30) / 1.10) * 10.0))
    p4_dd = min(6.0, max(0.0, ((35.0 - boot_mdd) / 25.0) * 6.0))
    p4_cv = min(4.0, max(0.0, ((12.0 - cvar95) / 9.0) * 4.0))
    p4 = p4_sr + p4_dd + p4_cv
    # P5: Regime & Cost Stability (15 pts)
    ret_cost = (stress_sr / max(sr, 0.10)) if sr > 0.0 else 0.0
    p5 = (reg_pct / 100.0) * 7.0 + min(5.0, max(0.0, ret_cost * 5.0)) + min(3.0, max(0.0, ((r22 + 20.0) / 25.0) * 3.0))

    total = round(min(100.0, max(0.0, p1 + p2 + p3 + p4 + p5)), 1)
    if total >= 85.0:
        grade = "A+"
    elif total >= 75.0:
        grade = "A"
    elif total >= 65.0:
        grade = "B+"
    elif total >= 55.0:
        grade = "B"
    elif total >= 45.0:
        grade = "C"
    else:
        grade = "D"

    if is_stat:
        if oos_ret < 30.0:
            verdict = "OVERFIT"
        elif dsr >= 50.0 and oos_ret >= 60.0:
            verdict = "GENUINE"
        else:
            verdict = "MODERATE"
    else:
        pbo_v = float(pbo) if pbo is not None else 50.0
        if pbo_v >= 60.0 or (decay is not None and float(decay) >= 0.48) or (wfe < 45.0 and dsr_delta < 0.0) or (dsr < 45.0 and dsr_delta < 0.0):
            verdict = "OVERFIT"
        elif pbo_v <= 42.0 and wfe >= 65.0 and dsr >= 60.0 and (decay is None or float(decay) <= 0.42):
            verdict = "GENUINE"
        else:
            verdict = "MODERATE"

    pillars = {
        "edge": round(p1, 1),
        "anti_overfit": round(p2, 1),
        "dsr": round(p3, 1),
        "bootstrap_tail": round(p4, 1),
        "regime_cost": round(p5, 1),
    }
    return total, grade, verdict, pillars


def _pack_full_quant(st_full: dict[str, Any], st_oos: dict[str, Any]) -> dict[str, Any]:
    out = dict(st_full)
    out.pop("months", None)
    out["oos_cagr_pct"] = st_oos.get("cagr_pct")
    out["oos_sharpe"] = st_oos.get("sharpe")
    out["oos_sortino"] = st_oos.get("sortino")
    out["oos_max_dd_pct"] = st_oos.get("max_dd_pct")
    return out


def simulate_param_cadence_pure(
    strategy_id: str,
    strategy_name: str,
    tier: str,
    monthly_dates: list[str],
    cand_params: list[dict[str, Any]],
    cand_monthly_rets: list[list[float]],
    spy_rets: list[float],
    shy_rets: list[float],
    eval_start: str = "2012-01",
    oos_start: str = "2020-01",
    train_months: int = 36,
    objective: str = "sharpe_dd",
    hysteresis: float = 0.05,
    switch_cost_bps: float = 15.0,
    n_boot: int = 150,
) -> dict[str, Any]:
    """Strictly causal walk-forward parameter re-optimization cadence comparison."""
    n = len(monthly_dates or [])
    k_cands = len(cand_monthly_rets or [])
    if n < 24 or k_cands < 1:
        return {"error": "insufficient_cadence_data", "strategy_id": strategy_id}

    eval_idx = next((i for i, d in enumerate(monthly_dates) if str(d) >= str(eval_start)), 0)
    if eval_idx < 12 and n >= 36:
        eval_idx = 12
    eval_dates = [str(d) for d in monthly_dates[eval_idx:]]
    n_eval = len(eval_dates)
    if n_eval < 12:
        return {"error": "insufficient_eval_window", "strategy_id": strategy_id}

    rf_full = [float(shy_rets[i]) if i < len(shy_rets) else 0.002 for i in range(n)]
    spy_full = [float(spy_rets[i]) if i < len(spy_rets) else 0.0 for i in range(n)]
    rf_eval = rf_full[eval_idx:]
    spy_eval = spy_full[eval_idx:]
    oos_idx_eval = [i for i, d in enumerate(eval_dates) if d >= str(oos_start)]
    eval_yrs = max(n_eval / 12.0, 0.25)

    sw_cost = max(0.0, float(switch_cost_bps or 0.0)) / 10000.0
    hyst = max(0.0, float(hysteresis if hysteresis is not None else 0.05))
    t_win = int(train_months if train_months is not None else 36)

    # Candidate 0 is ALWAYS the static default parameter set
    static_rs_full = [float(cand_monthly_rets[0][i]) if i < len(cand_monthly_rets[0]) else 0.0 for i in range(n)]
    static_rs_eval = static_rs_full[eval_idx:]
    static_stats = _compute_monthly_quant_stats(static_rs_eval, rf_eval, spy_eval, eval_dates)
    static_oos = _compute_monthly_quant_stats(
        [static_rs_eval[i] for i in oos_idx_eval],
        [rf_eval[i] for i in oos_idx_eval],
        [spy_eval[i] for i in oos_idx_eval],
        [eval_dates[i] for i in oos_idx_eval],
    ) if len(oos_idx_eval) >= 6 else static_stats

    comparison_rows: list[dict[str, Any]] = []
    navs_map: dict[str, list[float]] = {}
    dds_map: dict[str, list[float]] = {}
    windows_by_cadence: dict[str, list[dict[str, Any]]] = {}

    for cid, step_m, label in _CADENCE_SPECS:
        if step_m == 0:
            navs_s, dds_s = _build_nav_and_dd(static_rs_eval)
            navs_map[cid] = navs_s
            dds_map[cid] = dds_s
            is_idx_eval = [i for i, d in enumerate(eval_dates) if d < str(oos_start)]
            st_is_static = _compute_monthly_quant_stats(
                [static_rs_eval[i] for i in is_idx_eval],
                [rf_eval[i] for i in is_idx_eval],
                [spy_eval[i] for i in is_idx_eval],
                [eval_dates[i] for i in is_idx_eval],
            ) if len(is_idx_eval) >= 12 else static_stats
            oos_ret_pct = round(max(-100.0, min(200.0, (static_oos["sharpe"] / max(st_is_static["sharpe"], 0.10)) * 100.0)), 1)
            dsr_pct, luck_pct, sr0_ann = _compute_dsr_monthly(
                static_stats["sharpe"], len(static_rs_eval), static_stats["skewness"], static_stats["excess_kurtosis"], k_cands
            )
            boot = _paired_block_bootstrap_wf(static_rs_eval, static_rs_eval, rf_eval, n_paths=n_boot, block=12, seed=42, is_static=True)
            reg_pct, reg_pos, reg_tot = _compute_regime_consistency(static_rs_eval, rf_eval, eval_dates)
            row_st: dict[str, Any] = {
                "id": cid,
                "label": label,
                "step_months": 0,
                "cagr_pct": static_stats["cagr_pct"],
                "delta_cagr_pct": 0.0,
                "vol_pct": static_stats["vol_pct"],
                "sharpe": static_stats["sharpe"],
                "delta_sharpe": 0.0,
                "oos_cagr_pct": static_oos["cagr_pct"],
                "oos_sharpe": static_oos["sharpe"],
                "delta_oos_sharpe": 0.0,
                "sortino": static_stats["sortino"],
                "calmar": static_stats["calmar"],
                "max_dd_pct": static_stats["max_dd_pct"],
                "delta_mdd_pct": 0.0,
                "oos_max_dd_pct": static_oos["max_dd_pct"],
                "omega": static_stats["omega"],
                "upi": static_stats["upi"],
                "pain_ratio": static_stats["pain_ratio"],
                "cvar95_pct": static_stats["cvar95_pct"],
                "alpha_ann_pct": static_stats["alpha_ann_pct"],
                "beta_spy": static_stats["beta_spy"],
                "upside_capture_pct": static_stats["upside_capture_pct"],
                "downside_capture_pct": static_stats["downside_capture_pct"],
                "ret_2022_pct": static_stats["ret_2022_pct"],
                "n_reopts": 0,
                "n_switches": 0,
                "switch_rate_pct": 0.0,
                "post_change_beat_static_pct": None,
                "all_windows_beat_static_pct": None,
                "avg_post_change_ret_pct": None,
                "avg_post_change_alpha_pct": None,
                "avg_train_sr_picked": round(float(st_is_static["sharpe"]), 2),
                "avg_fwd_sr_realized": static_oos["sharpe"],
                "overfit_decay_sr": round(float(st_is_static["sharpe"] - static_oos["sharpe"]), 2),
                "est_extra_fee_drag_pct": 0.0,
                "wfe_pct": oos_ret_pct,
                "oos_retention_pct": oos_ret_pct,
                "pbo_pct": None,
                "is_oos_rank_corr": None,
                "dsr_pct": dsr_pct,
                "luck_risk_pct": luck_pct,
                "sr0_ann": sr0_ann,
                "n_eff_trials": k_cands,
                "cost_stress_2x_sr": static_stats["sharpe"],
                "regime_pos_pct": reg_pct,
                "regime_pos_blocks": f"{reg_pos}/{reg_tot}",
                **boot,
                "full_quant": _pack_full_quant(static_stats, static_oos),
            }
            sc_rob, gr_rob, ov_v, pillars = _score_wf_robustness(row_st)
            row_st["wf_rob_score"] = sc_rob
            row_st["wf_rob_grade"] = gr_rob
            row_st["overfit_verdict"] = ov_v
            row_st["wf_rob_pillars"] = pillars
            comparison_rows.append(row_st)
            continue

        cur_k = 0
        cad_rs_eval: list[float] = []
        cad_rs_2x_eval: list[float] = []
        all_wins: list[dict[str, Any]] = []
        n_reopts = 0
        n_switches = 0
        sw_beat_cnt = 0
        all_beat_cnt = 0
        pbo_below_med = 0
        rank_corrs: list[float] = []
        sw_fwd_rets: list[float] = []
        sw_alphas: list[float] = []
        train_srs: list[float] = []

        for t in range(eval_idx, n, step_m):
            t_end = min(n, t + step_m)
            t_start = 0 if t_win <= 0 else max(0, t - t_win)
            tr_dates = [str(d) for d in monthly_dates[t_start:t]]
            tr_rf = rf_full[t_start:t]
            tr_spy = spy_full[t_start:t]

            scores: list[float] = []
            tr_sr_list: list[float] = []
            for k in range(k_cands):
                kr = [float(cand_monthly_rets[k][i]) if i < len(cand_monthly_rets[k]) else 0.0 for i in range(t_start, t)]
                ks = _compute_monthly_quant_stats(kr, tr_rf, tr_spy, tr_dates)
                scores.append(_score_window_objective(ks, objective))
                tr_sr_list.append(float(ks["sharpe"]))

            best_k = max(range(k_cands), key=lambda idx: scores[idx])
            ref_k = cur_k
            switched = False
            if best_k != ref_k and scores[best_k] >= scores[ref_k] + hyst:
                chosen_k = best_k
                switched = True
                n_switches += 1
            else:
                chosen_k = ref_k

            n_reopts += 1
            prev_k = cur_k
            cur_k = chosen_k

            # Empirical PBO & IS->OOS Spearman rank persistence across all candidates in this window
            all_fwd_rets = [
                _compounded_pct([float(cand_monthly_rets[k][i]) if i < len(cand_monthly_rets[k]) else 0.0 for i in range(t, t_end)])
                for k in range(k_cands)
            ]
            if k_cands >= 3:
                rank_corrs.append(_spearman_rank_corr_pure(scores, all_fwd_rets))
                # 1 = best forward return, k_cands = worst
                fwd_rank_best_is = 1 + sum(1 for k in range(k_cands) if all_fwd_rets[k] > all_fwd_rets[best_k])
                if fwd_rank_best_is > (k_cands * 0.5):
                    pbo_below_med += 1

            # Apply strictly forward out-of-sample returns for [t, t_end)
            fwd_rs: list[float] = []
            fwd_st_rs: list[float] = []
            for i in range(t, t_end):
                rv_raw = float(cand_monthly_rets[chosen_k][i]) if i < len(cand_monthly_rets[chosen_k]) else 0.0
                rv = rv_raw - (sw_cost if (i == t and switched) else 0.0)
                rv2 = rv_raw - (2.0 * sw_cost if (i == t and switched) else 0.0)
                fwd_rs.append(rv)
                fwd_st_rs.append(static_rs_full[i])
                cad_rs_eval.append(rv)
                cad_rs_2x_eval.append(rv2)

            fwd_ret_pct = _compounded_pct(fwd_rs)
            fwd_st_pct = _compounded_pct(fwd_st_rs)
            fwd_delta_pct = round(fwd_ret_pct - fwd_st_pct, 2)
            beat = fwd_delta_pct > 0.005
            if beat:
                all_beat_cnt += 1
            if switched:
                sw_fwd_rets.append(fwd_ret_pct)
                sw_alphas.append(fwd_delta_pct)
                if beat:
                    sw_beat_cnt += 1

            train_srs.append(tr_sr_list[chosen_k])
            fwd_sr_val: Optional[float] = None
            if len(fwd_rs) >= 3:
                f_st = _compute_monthly_quant_stats(
                    fwd_rs, rf_full[t:t_end], spy_full[t:t_end], [str(d) for d in monthly_dates[t:t_end]]
                )
                fwd_sr_val = round(float(f_st["sharpe"]), 2)

            all_wins.append(
                {
                    "reopt_date": str(monthly_dates[t]),
                    "fwd_end_date": str(monthly_dates[t_end - 1]),
                    "months": t_end - t,
                    "switched": switched,
                    "from_idx": prev_k,
                    "to_idx": chosen_k,
                    "param_diff": _format_param_diff(cand_params[prev_k], cand_params[chosen_k]) if switched else "คงค่าเดิม",
                    "train_sr_new": round(tr_sr_list[chosen_k], 2),
                    "train_sr_static": round(tr_sr_list[0], 2),
                    "fwd_ret_pct": fwd_ret_pct,
                    "fwd_static_ret_pct": fwd_st_pct,
                    "fwd_delta_pct": fwd_delta_pct,
                    "fwd_sr": fwd_sr_val,
                    "beat_static": beat,
                }
            )

        st_c = _compute_monthly_quant_stats(cad_rs_eval, rf_eval, spy_eval, eval_dates)
        oos_c = _compute_monthly_quant_stats(
            [cad_rs_eval[i] for i in oos_idx_eval],
            [rf_eval[i] for i in oos_idx_eval],
            [spy_eval[i] for i in oos_idx_eval],
            [eval_dates[i] for i in oos_idx_eval],
        ) if len(oos_idx_eval) >= 6 else st_c

        navs_c, dds_c = _build_nav_and_dd(cad_rs_eval)
        navs_map[cid] = navs_c
        dds_map[cid] = dds_c
        # Keep lean payload: cap 1M ledger display to last 60 windows (stats above used ALL windows!)
        windows_by_cadence[cid] = all_wins[-60:] if cid == "1M" else all_wins

        avg_tr_sr = round(sum(train_srs) / len(train_srs), 2) if train_srs else None
        avg_fw_sr = round(float(st_c["sharpe"]), 2)
        ov_decay = round(avg_tr_sr - avg_fw_sr, 2) if avg_tr_sr is not None else None
        wfe_pct = round(max(-100.0, min(200.0, (avg_fw_sr / max(avg_tr_sr, 0.10)) * 100.0)), 1) if avg_tr_sr is not None else 0.0
        is_idx_eval = [i for i, d in enumerate(eval_dates) if d < str(oos_start)]
        is_c = _compute_monthly_quant_stats(
            [cad_rs_eval[i] for i in is_idx_eval],
            [rf_eval[i] for i in is_idx_eval],
            [spy_eval[i] for i in is_idx_eval],
            [eval_dates[i] for i in is_idx_eval],
        ) if len(is_idx_eval) >= 12 else st_c
        oos_ret_pct = round(max(-100.0, min(200.0, (oos_c["sharpe"] / max(is_c["sharpe"], 0.10)) * 100.0)), 1)
        pbo_pct = round((pbo_below_med / n_reopts) * 100.0, 1) if (n_reopts and k_cands >= 3) else None
        rank_corr_avg = round(sum(rank_corrs) / len(rank_corrs), 3) if rank_corrs else None
        n_eff_trials = int(k_cands * (1 + n_reopts))
        dsr_pct, luck_pct, sr0_ann = _compute_dsr_monthly(
            st_c["sharpe"], len(cad_rs_eval), st_c["skewness"], st_c["excess_kurtosis"], n_eff_trials
        )
        st_2x = _compute_monthly_quant_stats(cad_rs_2x_eval, rf_eval, spy_eval, eval_dates)
        boot = _paired_block_bootstrap_wf(cad_rs_eval, static_rs_eval, rf_eval, n_paths=n_boot, block=12, seed=42, is_static=False)
        reg_pct, reg_pos, reg_tot = _compute_regime_consistency(cad_rs_eval, rf_eval, eval_dates)

        row_c: dict[str, Any] = {
            "id": cid,
            "label": label,
            "step_months": step_m,
            "cagr_pct": st_c["cagr_pct"],
            "delta_cagr_pct": round(st_c["cagr_pct"] - static_stats["cagr_pct"], 2),
            "vol_pct": st_c["vol_pct"],
            "sharpe": st_c["sharpe"],
            "delta_sharpe": round(st_c["sharpe"] - static_stats["sharpe"], 2),
            "oos_cagr_pct": oos_c["cagr_pct"],
            "oos_sharpe": oos_c["sharpe"],
            "delta_oos_sharpe": round(oos_c["sharpe"] - static_oos["sharpe"], 2),
            "sortino": st_c["sortino"],
            "calmar": st_c["calmar"],
            "max_dd_pct": st_c["max_dd_pct"],
            "delta_mdd_pct": round(st_c["max_dd_pct"] - static_stats["max_dd_pct"], 2),
            "oos_max_dd_pct": oos_c["max_dd_pct"],
            "omega": st_c["omega"],
            "upi": st_c["upi"],
            "pain_ratio": st_c["pain_ratio"],
            "cvar95_pct": st_c["cvar95_pct"],
            "alpha_ann_pct": st_c["alpha_ann_pct"],
            "beta_spy": st_c["beta_spy"],
            "upside_capture_pct": st_c["upside_capture_pct"],
            "downside_capture_pct": st_c["downside_capture_pct"],
            "ret_2022_pct": st_c["ret_2022_pct"],
            "n_reopts": n_reopts,
            "n_switches": n_switches,
            "switch_rate_pct": round((n_switches / n_reopts) * 100.0, 1) if n_reopts else 0.0,
            "post_change_beat_static_pct": round((sw_beat_cnt / n_switches) * 100.0, 1) if n_switches else None,
            "all_windows_beat_static_pct": round((all_beat_cnt / n_reopts) * 100.0, 1) if n_reopts else None,
            "avg_post_change_ret_pct": round(sum(sw_fwd_rets) / len(sw_fwd_rets), 2) if sw_fwd_rets else None,
            "avg_post_change_alpha_pct": round(sum(sw_alphas) / len(sw_alphas), 2) if sw_alphas else None,
            "avg_train_sr_picked": avg_tr_sr,
            "avg_fwd_sr_realized": avg_fw_sr,
            "overfit_decay_sr": ov_decay,
            "est_extra_fee_drag_pct": round((n_switches * (switch_cost_bps / 100.0)) / eval_yrs, 2),
            "wfe_pct": wfe_pct,
            "oos_retention_pct": oos_ret_pct,
            "pbo_pct": pbo_pct,
            "is_oos_rank_corr": rank_corr_avg,
            "dsr_pct": dsr_pct,
            "luck_risk_pct": luck_pct,
            "sr0_ann": sr0_ann,
            "n_eff_trials": n_eff_trials,
            "cost_stress_2x_sr": st_2x["sharpe"],
            "regime_pos_pct": reg_pct,
            "regime_pos_blocks": f"{reg_pos}/{reg_tot}",
            **boot,
            "full_quant": _pack_full_quant(st_c, oos_c),
        }
        sc_rob, gr_rob, ov_v, pillars = _score_wf_robustness(row_c)
        row_c["wf_rob_score"] = sc_rob
        row_c["wf_rob_grade"] = gr_rob
        row_c["overfit_verdict"] = ov_v
        row_c["wf_rob_pillars"] = pillars
        comparison_rows.append(row_c)

    spy_navs, _ = _build_nav_and_dd(spy_eval)
    best_row = max(comparison_rows, key=lambda r: (r["sharpe"], r["cagr_pct"]))
    best_oos_row = max(comparison_rows, key=lambda r: (r["oos_sharpe"], r["oos_cagr_pct"]))
    best_rob_row = max(comparison_rows, key=lambda r: (r["wf_rob_score"], r["sharpe"]))
    best_cid = best_row["id"]
    best_oos_cid = best_oos_row["id"]
    best_rob_cid = best_rob_row["id"]

    if best_cid == "static":
        verdict = (
            f"ผลจริงของ {strategy_name}: คงค่าเดิม (Static) ชนะทุกความถี่การจูนใหม่ "
            f"(Full SR {best_row['sharpe']:.2f}, OOS SR {static_oos['sharpe']:.2f}) — "
            f"การเปลี่ยนพารามิเตอร์บ่อยเสี่ยง Overfit/Whipsaw โดย {best_oos_row['label']} ดีสุดช่วง OOS ({best_oos_row['oos_sharpe']:.2f})"
        )
    else:
        verdict = (
            f"ผลจริงของ {strategy_name}: ความถี่ชนะเลิศคือ {best_row['label']} "
            f"(SR {best_row['sharpe']:.2f}, ΔSR {best_row['delta_sharpe']:+.2f}, CAGR {best_row['cagr_pct']:.1f}% | "
            f"เปลี่ยนจริง {best_row['n_switches']} ครั้ง, ชนะ Static หลังเปลี่ยน {best_row['post_change_beat_static_pct'] or 0:.0f}%)"
        )

    return {
        "mode": "param",
        "strategy_id": strategy_id,
        "strategy_name": strategy_name,
        "tier": tier,
        "settings": {
            "train_months": t_win,
            "objective": objective,
            "hysteresis": hyst,
            "switch_cost_bps": switch_cost_bps,
            "eval_start": eval_dates[0],
            "eval_end": eval_dates[-1],
            "n_candidates": k_cands,
        },
        "candidates": [
            {"idx": idx, "label": ("Default" if idx == 0 else f"C{idx}"), "params": p}
            for idx, p in enumerate(cand_params)
        ],
        "best_cadence_id": best_cid,
        "best_oos_cadence_id": best_oos_cid,
        "best_rob_cadence_id": best_rob_cid,
        "verdict_th": verdict,
        "comparison_rows": comparison_rows,
        "curves": {
            "dates": eval_dates,
            "navs": navs_map,
            "dds": dds_map,
            "spy_nav": spy_navs,
        },
        "windows_by_cadence": windows_by_cadence,
    }


# ==============================================================================
def aggregate_cadence_studies_pure(studies: list[dict[str, Any]]) -> dict[str, Any]:
    """Cross-strategy aggregate proof comparing Static vs 1M/3M/1Y/3Y/5Y across N strategies."""
    valid = [s for s in (studies or []) if s and not s.get("error") and s.get("comparison_rows")]
    m = len(valid)
    if m == 0:
        return {"error": "no_valid_studies"}

    cad_ids = [c[0] for c in _CADENCE_SPECS]
    cad_meta = {c[0]: (c[1], c[2]) for c in _CADENCE_SPECS}
    comparison_rows: list[dict[str, Any]] = []
    win_counts = {cid: 0 for cid in cad_ids}
    oos_win_counts = {cid: 0 for cid in cad_ids}
    beat_sr_counts = {cid: 0 for cid in cad_ids}
    beat_oos_counts = {cid: 0 for cid in cad_ids}

    for st in valid:
        b_id = st.get("best_cadence_id")
        bo_id = st.get("best_oos_cadence_id")
        if b_id in win_counts:
            win_counts[b_id] += 1
        if bo_id in oos_win_counts:
            oos_win_counts[bo_id] += 1
        for row in st["comparison_rows"]:
            rcid = row["id"]
            if rcid != "static":
                if float(row.get("delta_sharpe") or 0.0) > 0.005:
                    beat_sr_counts[rcid] += 1
                if float(row.get("delta_oos_sharpe") or 0.0) > 0.005:
                    beat_oos_counts[rcid] += 1

    def _avg_field(cid: str, key: str) -> Optional[float]:
        vals = []
        for st in valid:
            r = next((x for x in st["comparison_rows"] if x["id"] == cid), None)
            if r is not None and r.get(key) is not None:
                vals.append(float(r[key]))
        return round(sum(vals) / len(vals), 2) if vals else None

    for cid in cad_ids:
        step_m, label = cad_meta[cid]
        # Aggregate all full_quant keys across the N strategies
        fq_keys: list[str] = []
        for st in valid:
            rr = next((x for x in st["comparison_rows"] if x["id"] == cid), None)
            if rr and isinstance(rr.get("full_quant"), dict):
                fq_keys = list(rr["full_quant"].keys())
                break
        agg_fq: dict[str, Any] = {}
        for fk in fq_keys:
            fvals = []
            for st in valid:
                rr = next((x for x in st["comparison_rows"] if x["id"] == cid), None)
                fv = (rr or {}).get("full_quant", {}).get(fk)
                if fv is not None:
                    fvals.append(float(fv))
            agg_fq[fk] = round(sum(fvals) / len(fvals), 2) if fvals else None

        row_agg: dict[str, Any] = {
            "id": cid,
            "label": label,
            "step_months": step_m,
            "cagr_pct": _avg_field(cid, "cagr_pct"),
            "delta_cagr_pct": _avg_field(cid, "delta_cagr_pct"),
            "vol_pct": _avg_field(cid, "vol_pct"),
            "sharpe": _avg_field(cid, "sharpe"),
            "delta_sharpe": _avg_field(cid, "delta_sharpe"),
            "oos_cagr_pct": _avg_field(cid, "oos_cagr_pct"),
            "oos_sharpe": _avg_field(cid, "oos_sharpe"),
            "delta_oos_sharpe": _avg_field(cid, "delta_oos_sharpe"),
            "sortino": _avg_field(cid, "sortino"),
            "calmar": _avg_field(cid, "calmar"),
            "max_dd_pct": _avg_field(cid, "max_dd_pct"),
            "delta_mdd_pct": _avg_field(cid, "delta_mdd_pct"),
            "oos_max_dd_pct": _avg_field(cid, "oos_max_dd_pct"),
            "omega": _avg_field(cid, "omega"),
            "upi": _avg_field(cid, "upi"),
            "pain_ratio": _avg_field(cid, "pain_ratio"),
            "cvar95_pct": _avg_field(cid, "cvar95_pct"),
            "alpha_ann_pct": _avg_field(cid, "alpha_ann_pct"),
            "beta_spy": _avg_field(cid, "beta_spy"),
            "upside_capture_pct": _avg_field(cid, "upside_capture_pct"),
            "downside_capture_pct": _avg_field(cid, "downside_capture_pct"),
            "ret_2022_pct": _avg_field(cid, "ret_2022_pct"),
            "n_reopts": _avg_field(cid, "n_reopts"),
            "n_switches": _avg_field(cid, "n_switches"),
            "switch_rate_pct": _avg_field(cid, "switch_rate_pct"),
            "post_change_beat_static_pct": _avg_field(cid, "post_change_beat_static_pct"),
            "all_windows_beat_static_pct": _avg_field(cid, "all_windows_beat_static_pct"),
            "avg_post_change_ret_pct": _avg_field(cid, "avg_post_change_ret_pct"),
            "avg_post_change_alpha_pct": _avg_field(cid, "avg_post_change_alpha_pct"),
            "avg_train_sr_picked": _avg_field(cid, "avg_train_sr_picked"),
            "avg_fwd_sr_realized": _avg_field(cid, "avg_fwd_sr_realized"),
            "overfit_decay_sr": _avg_field(cid, "overfit_decay_sr"),
            "est_extra_fee_drag_pct": _avg_field(cid, "est_extra_fee_drag_pct"),
            "wfe_pct": _avg_field(cid, "wfe_pct"),
            "oos_retention_pct": _avg_field(cid, "oos_retention_pct"),
            "pbo_pct": _avg_field(cid, "pbo_pct"),
            "is_oos_rank_corr": _avg_field(cid, "is_oos_rank_corr"),
            "dsr_pct": _avg_field(cid, "dsr_pct"),
            "luck_risk_pct": _avg_field(cid, "luck_risk_pct"),
            "sr0_ann": _avg_field(cid, "sr0_ann"),
            "n_eff_trials": round(_avg_field(cid, "n_eff_trials") or 0),
            "cost_stress_2x_sr": _avg_field(cid, "cost_stress_2x_sr"),
            "regime_pos_pct": _avg_field(cid, "regime_pos_pct"),
            "boot_sr_p05": _avg_field(cid, "boot_sr_p05"),
            "boot_sr_p50": _avg_field(cid, "boot_sr_p50"),
            "boot_pos_sr_pct": _avg_field(cid, "boot_pos_sr_pct"),
            "boot_mdd_p95_pct": _avg_field(cid, "boot_mdd_p95_pct"),
            "boot_beat_static_pct": _avg_field(cid, "boot_beat_static_pct"),
            "boot_pvalue": _avg_field(cid, "boot_pvalue"),
            "win_count": win_counts[cid],
            "oos_win_count": oos_win_counts[cid],
            "beat_static_strat_count": beat_sr_counts[cid],
            "beat_static_oos_count": beat_oos_counts[cid],
            "full_quant": agg_fq,
        }
        sc_rob, gr_rob, ov_v, pillars = _score_wf_robustness(row_agg)
        row_agg["wf_rob_score"] = sc_rob
        row_agg["wf_rob_grade"] = gr_rob
        row_agg["overfit_verdict"] = ov_v
        row_agg["wf_rob_pillars"] = pillars
        comparison_rows.append(row_agg)

    # Equal-weight average NAV & DD curves across the N strategies
    min_len = min(len((s.get("curves") or {}).get("dates") or []) for s in valid)
    dates = list(valid[0]["curves"]["dates"][-min_len:]) if min_len > 0 else []
    navs_map: dict[str, list[float]] = {}
    dds_map: dict[str, list[float]] = {}
    for cid in cad_ids:
        avg_nav: list[float] = []
        pk = 100.0
        avg_dd: list[float] = []
        for idx in range(min_len):
            vals = [float(s["curves"]["navs"][cid][-min_len + idx]) for s in valid if cid in (s.get("curves") or {}).get("navs", {})]
            v = sum(vals) / len(vals) if vals else 100.0
            if v > pk:
                pk = v
            avg_nav.append(round(v, 2))
            avg_dd.append(round((v / pk - 1.0) * 100.0, 2))
        navs_map[cid] = avg_nav
        dds_map[cid] = avg_dd
    spy_nav = list(valid[0]["curves"]["spy_nav"][-min_len:]) if min_len > 0 else []

    per_strategy = []
    for st in valid:
        row_map = {r["id"]: r for r in st["comparison_rows"]}
        best_r = row_map.get(st["best_cadence_id"], row_map["static"])
        per_strategy.append(
            {
                "strategy_id": st["strategy_id"],
                "strategy_name": st["strategy_name"],
                "tier": st.get("tier", "-"),
                "static_sr": row_map["static"]["sharpe"],
                "static_oos_sr": row_map["static"]["oos_sharpe"],
                "best_cadence_id": st["best_cadence_id"],
                "best_cadence_label": best_r["label"],
                "best_sr": best_r["sharpe"],
                "delta_sr": round(best_r["sharpe"] - row_map["static"]["sharpe"], 2),
                "sr_1m": row_map["1M"]["sharpe"],
                "sr_3m": row_map["3M"]["sharpe"],
                "sr_1y": row_map["1Y"]["sharpe"],
                "sr_3y": row_map["3Y"]["sharpe"],
                "sr_5y": row_map["5Y"]["sharpe"],
                "oos_best_id": st["best_oos_cadence_id"],
            }
        )

    # Aggregate windows for 1Y/3Y/5Y summary view (pick first study as sample? Better: empty + show per_strategy table!)
    best_row = max(comparison_rows, key=lambda r: (float(r["sharpe"] or 0.0), float(r["cagr_pct"] or 0.0)))
    best_oos_row = max(comparison_rows, key=lambda r: (float(r["oos_sharpe"] or 0.0), float(r["oos_cagr_pct"] or 0.0)))
    best_rob_row = max(comparison_rows, key=lambda r: (float(r["wf_rob_score"] or 0.0), float(r["sharpe"] or 0.0)))
    st_row = comparison_rows[0]
    r_1m = next((r for r in comparison_rows if r["id"] == "1M"), st_row)
    verdict = (
        f"สรุปเฉลี่ยข้าม {m} กลยุทธ์: อันดับ 1 Full Sharpe คือ {best_row['label']} (SR {best_row['sharpe']:.2f}, ΔSR {best_row['delta_sharpe']:+.2f}, CAGR {best_row['cagr_pct']:.1f}%) "
        f"| Robustness สูงสุดคือ {best_rob_row['label']} ({best_rob_row['wf_rob_score']:.1f}/100 Grade {best_rob_row['wf_rob_grade']}) "
        f"| อันดับ 1 OOS 2020+ คือ {best_oos_row['label']} (OOS SR {best_oos_row['oos_sharpe']:.2f}) "
        f"| การจูนถี่ทุกเดือน (1M) PBO {r_1m['pbo_pct'] or 0:.0f}% • Overfit Decay {r_1m['overfit_decay_sr'] or 0:+.2f} SR"
    )

    return {
        "mode": "aggregate",
        "strategy_id": "ALL",
        "strategy_name": f"Cross-Strategy Aggregate ({m} กลยุทธ์)",
        "tier": "ALL",
        "n_strategies": m,
        "settings": valid[0].get("settings") or {},
        "best_cadence_id": best_row["id"],
        "best_oos_cadence_id": best_oos_row["id"],
        "best_rob_cadence_id": best_rob_row["id"],
        "verdict_th": verdict,
        "comparison_rows": comparison_rows,
        "per_strategy": per_strategy,
        "curves": {
            "dates": dates,
            "navs": navs_map,
            "dds": dds_map,
            "spy_nav": spy_nav,
        },
        "windows_by_cadence": {},
    }


def simulate_strategy_swap_cadence_pure(
    monthly_dates: list[str],
    strat_monthly_rets: dict[str, list[float]],
    spy_rets: list[float],
    shy_rets: list[float],
    strat_meta: dict[str, dict[str, Any]],
    top_k: int = 4,
    eval_start: str = "2015-01",
    oos_start: str = "2020-01",
    train_months: int = 36,
    objective: str = "sharpe_dd",
    hysteresis: float = 0.05,
    switch_cost_bps: float = 15.0,
) -> dict[str, Any]:
    """Compare Static vs 1M/3M/1Y/3Y/5Y cadences for swapping top-K strategies causally."""
    pool_ids = sorted(k for k, v in (strat_monthly_rets or {}).items() if isinstance(v, list) and len(v) >= 24)
    n = len(monthly_dates or [])
    k_pick = max(2, min(8, int(top_k or 4), len(pool_ids)))
    if n < 36 or len(pool_ids) < k_pick:
        return {"error": "insufficient_strategy_pool"}

    eval_idx = next((i for i, d in enumerate(monthly_dates) if str(d) >= str(eval_start)), 0)
    if eval_idx < 24:
        eval_idx = min(36, n - 24)
    eval_dates = [str(d) for d in monthly_dates[eval_idx:]]
    n_eval = len(eval_dates)
    rf_full = [float(shy_rets[i]) if i < len(shy_rets) else 0.002 for i in range(n)]
    spy_full = [float(spy_rets[i]) if i < len(spy_rets) else 0.0 for i in range(n)]
    rf_eval = rf_full[eval_idx:]
    spy_eval = spy_full[eval_idx:]
    oos_idx_eval = [i for i, d in enumerate(eval_dates) if d >= str(oos_start)]
    eval_yrs = max(n_eval / 12.0, 0.25)

    sw_cost = max(0.0, float(switch_cost_bps or 0.0)) / 10000.0
    hyst = max(0.0, float(hysteresis if hysteresis is not None else 0.05))
    t_win = int(train_months if train_months is not None else 36)

    def _short(sid: str) -> str:
        return str((strat_meta.get(sid) or {}).get("short_name") or sid)[:16]

    def _score_all(t_start: int, t_end: int) -> tuple[dict[str, float], dict[str, float]]:
        tr_dates = [str(d) for d in monthly_dates[t_start:t_end]]
        tr_rf = rf_full[t_start:t_end]
        tr_spy = spy_full[t_start:t_end]
        sc: dict[str, float] = {}
        srs: dict[str, float] = {}
        for sid in pool_ids:
            rs = [float(strat_monthly_rets[sid][i]) if i < len(strat_monthly_rets[sid]) else 0.0 for i in range(t_start, t_end)]
            ks = _compute_monthly_quant_stats(rs, tr_rf, tr_spy, tr_dates)
            sc[sid] = _score_window_objective(ks, objective)
            srs[sid] = float(ks["sharpe"])
        return sc, srs

    # Causal initial Top-K locked for Static baseline
    init_start = 0 if t_win <= 0 else max(0, eval_idx - t_win)
    init_scores, _ = _score_all(init_start, eval_idx)
    static_held = sorted(pool_ids, key=lambda s: init_scores[s], reverse=True)[:k_pick]
    static_rs_full = [
        sum(float(strat_monthly_rets[s][i]) if i < len(strat_monthly_rets[s]) else 0.0 for s in static_held) / k_pick
        for i in range(n)
    ]
    static_rs_eval = static_rs_full[eval_idx:]
    static_stats = _compute_monthly_quant_stats(static_rs_eval, rf_eval, spy_eval, eval_dates)
    static_oos = _compute_monthly_quant_stats(
        [static_rs_eval[i] for i in oos_idx_eval],
        [rf_eval[i] for i in oos_idx_eval],
        [spy_eval[i] for i in oos_idx_eval],
        [eval_dates[i] for i in oos_idx_eval],
    ) if len(oos_idx_eval) >= 6 else static_stats

    comparison_rows: list[dict[str, Any]] = []
    navs_map: dict[str, list[float]] = {}
    dds_map: dict[str, list[float]] = {}
    windows_by_cadence: dict[str, list[dict[str, Any]]] = {}

    for cid, step_m, label in _CADENCE_SPECS:
        if step_m == 0:
            navs_s, dds_s = _build_nav_and_dd(static_rs_eval)
            navs_map[cid] = navs_s
            dds_map[cid] = dds_s
            is_idx_sw = [i for i, d in enumerate(eval_dates) if d < str(oos_start)]
            st_is_sw = _compute_monthly_quant_stats(
                [static_rs_eval[i] for i in is_idx_sw],
                [rf_eval[i] for i in is_idx_sw],
                [spy_eval[i] for i in is_idx_sw],
                [eval_dates[i] for i in is_idx_sw],
            ) if len(is_idx_sw) >= 12 else static_stats
            oos_ret_sw = round(max(-100.0, min(200.0, (static_oos["sharpe"] / max(st_is_sw["sharpe"], 0.10)) * 100.0)), 1)
            dsr_pct, luck_pct, sr0_ann = _compute_dsr_monthly(
                static_stats["sharpe"], len(static_rs_eval), static_stats["skewness"], static_stats["excess_kurtosis"], len(pool_ids)
            )
            boot_s = _paired_block_bootstrap_wf(static_rs_eval, static_rs_eval, rf_eval, n_paths=150, block=12, seed=42, is_static=True)
            reg_pct, reg_pos, reg_tot = _compute_regime_consistency(static_rs_eval, rf_eval, eval_dates)
            row_sw0: dict[str, Any] = {
                "id": cid,
                "label": f"Static Top-{k_pick} ({', '.join(_short(s) for s in static_held[:2])}…)",
                "step_months": 0,
                "cagr_pct": static_stats["cagr_pct"],
                "delta_cagr_pct": 0.0,
                "vol_pct": static_stats["vol_pct"],
                "sharpe": static_stats["sharpe"],
                "delta_sharpe": 0.0,
                "oos_cagr_pct": static_oos["cagr_pct"],
                "oos_sharpe": static_oos["sharpe"],
                "delta_oos_sharpe": 0.0,
                "sortino": static_stats["sortino"],
                "calmar": static_stats["calmar"],
                "max_dd_pct": static_stats["max_dd_pct"],
                "delta_mdd_pct": 0.0,
                "oos_max_dd_pct": static_oos["max_dd_pct"],
                "omega": static_stats["omega"],
                "upi": static_stats["upi"],
                "pain_ratio": static_stats["pain_ratio"],
                "cvar95_pct": static_stats["cvar95_pct"],
                "alpha_ann_pct": static_stats["alpha_ann_pct"],
                "beta_spy": static_stats["beta_spy"],
                "upside_capture_pct": static_stats["upside_capture_pct"],
                "downside_capture_pct": static_stats["downside_capture_pct"],
                "ret_2022_pct": static_stats["ret_2022_pct"],
                "n_reopts": 0,
                "n_switches": 0,
                "switch_rate_pct": 0.0,
                "post_change_beat_static_pct": None,
                "all_windows_beat_static_pct": None,
                "avg_post_change_ret_pct": None,
                "avg_post_change_alpha_pct": None,
                "avg_train_sr_picked": round(float(st_is_sw["sharpe"]), 2),
                "avg_fwd_sr_realized": static_oos["sharpe"],
                "overfit_decay_sr": round(float(st_is_sw["sharpe"] - static_oos["sharpe"]), 2),
                "est_extra_fee_drag_pct": 0.0,
                "wfe_pct": oos_ret_sw,
                "oos_retention_pct": oos_ret_sw,
                "pbo_pct": None,
                "is_oos_rank_corr": None,
                "dsr_pct": dsr_pct,
                "luck_risk_pct": luck_pct,
                "sr0_ann": sr0_ann,
                "n_eff_trials": len(pool_ids),
                "cost_stress_2x_sr": static_stats["sharpe"],
                "regime_pos_pct": reg_pct,
                "regime_pos_blocks": f"{reg_pos}/{reg_tot}",
                **boot_s,
                "full_quant": _pack_full_quant(static_stats, static_oos),
            }
            sc_rob, gr_rob, ov_v, pillars = _score_wf_robustness(row_sw0)
            row_sw0["wf_rob_score"] = sc_rob
            row_sw0["wf_rob_grade"] = gr_rob
            row_sw0["overfit_verdict"] = ov_v
            row_sw0["wf_rob_pillars"] = pillars
            comparison_rows.append(row_sw0)
            continue

        cur_held = list(static_held)
        cad_rs_eval: list[float] = []
        cad_rs_2x_eval: list[float] = []
        all_wins: list[dict[str, Any]] = []
        n_reopts = 0
        n_slot_switches = 0
        n_win_switched = 0
        sw_beat_cnt = 0
        all_beat_cnt = 0
        pbo_below_med = 0
        rank_corrs: list[float] = []
        sw_fwd_rets: list[float] = []
        sw_alphas: list[float] = []
        train_srs: list[float] = []

        for t in range(eval_idx, n, step_m):
            t_end = min(n, t + step_m)
            t_start = 0 if t_win <= 0 else max(0, t - t_win)
            sc, srs = _score_all(t_start, t)
            ranked = sorted(pool_ids, key=lambda s: sc[s], reverse=True)
            cand_pool = [s for s in ranked if s not in cur_held]

            # Per-slot hysteresis swap
            new_held = list(cur_held)
            diffs: list[str] = []
            sw_slots = 0
            # Try replacing weakest held slot with strongest non-held candidate
            held_sorted = sorted(range(k_pick), key=lambda j: sc[new_held[j]])
            ci = 0
            for j in held_sorted:
                if ci >= len(cand_pool):
                    break
                challenger = cand_pool[ci]
                incumbent = new_held[j]
                if sc[challenger] >= sc[incumbent] + hyst:
                    new_held[j] = challenger
                    diffs.append(f"{_short(incumbent)}→{_short(challenger)}")
                    sw_slots += 1
                    ci += 1
                else:
                    break

            switched = sw_slots > 0
            n_reopts += 1
            n_slot_switches += sw_slots
            if switched:
                n_win_switched += 1
            cur_held = new_held

            # Empirical PBO & IS->OOS Spearman rank persistence across the strategy pool
            pool_scores_vec = [sc[s] for s in pool_ids]
            pool_fwd_vec = [
                _compounded_pct([float(strat_monthly_rets[s][i]) if i < len(strat_monthly_rets[s]) else 0.0 for i in range(t, t_end)])
                for s in pool_ids
            ]
            if len(pool_ids) >= 4:
                rank_corrs.append(_spearman_rank_corr_pure(pool_scores_vec, pool_fwd_vec))
                held_fwd_avg = sum(pool_fwd_vec[pool_ids.index(s)] for s in cur_held) / k_pick
                med_fwd = _pct_quantile(sorted(pool_fwd_vec), 0.50)
                if held_fwd_avg < med_fwd:
                    pbo_below_med += 1

            slot_cost = (sw_slots / k_pick) * sw_cost
            fwd_rs: list[float] = []
            fwd_st_rs: list[float] = []
            for i in range(t, t_end):
                rv_raw = sum(float(strat_monthly_rets[s][i]) if i < len(strat_monthly_rets[s]) else 0.0 for s in cur_held) / k_pick
                rv = rv_raw - (slot_cost if (i == t and switched) else 0.0)
                rv2 = rv_raw - (2.0 * slot_cost if (i == t and switched) else 0.0)
                fwd_rs.append(rv)
                fwd_st_rs.append(static_rs_full[i])
                cad_rs_eval.append(rv)
                cad_rs_2x_eval.append(rv2)

            fwd_ret_pct = _compounded_pct(fwd_rs)
            fwd_st_pct = _compounded_pct(fwd_st_rs)
            fwd_delta_pct = round(fwd_ret_pct - fwd_st_pct, 2)
            beat = fwd_delta_pct > 0.005
            if beat:
                all_beat_cnt += 1
            if switched:
                sw_fwd_rets.append(fwd_ret_pct)
                sw_alphas.append(fwd_delta_pct)
                if beat:
                    sw_beat_cnt += 1

            avg_tr_pick = sum(srs[s] for s in cur_held) / k_pick
            avg_tr_stat = sum(srs[s] for s in static_held) / k_pick
            train_srs.append(avg_tr_pick)
            fwd_sr_val: Optional[float] = None
            if len(fwd_rs) >= 3:
                fst = _compute_monthly_quant_stats(
                    fwd_rs, rf_full[t:t_end], spy_full[t:t_end], [str(d) for d in monthly_dates[t:t_end]]
                )
                fwd_sr_val = round(float(fst["sharpe"]), 2)

            all_wins.append(
                {
                    "reopt_date": str(monthly_dates[t]),
                    "fwd_end_date": str(monthly_dates[t_end - 1]),
                    "months": t_end - t,
                    "switched": switched,
                    "param_diff": ", ".join(diffs[:2]) + ("…" if len(diffs) > 2 else "") if switched else "คงชุดเดิม",
                    "train_sr_new": round(avg_tr_pick, 2),
                    "train_sr_static": round(avg_tr_stat, 2),
                    "fwd_ret_pct": fwd_ret_pct,
                    "fwd_static_ret_pct": fwd_st_pct,
                    "fwd_delta_pct": fwd_delta_pct,
                    "fwd_sr": fwd_sr_val,
                    "beat_static": beat,
                }
            )

        st_c = _compute_monthly_quant_stats(cad_rs_eval, rf_eval, spy_eval, eval_dates)
        oos_c = _compute_monthly_quant_stats(
            [cad_rs_eval[i] for i in oos_idx_eval],
            [rf_eval[i] for i in oos_idx_eval],
            [spy_eval[i] for i in oos_idx_eval],
            [eval_dates[i] for i in oos_idx_eval],
        ) if len(oos_idx_eval) >= 6 else st_c
        navs_c, dds_c = _build_nav_and_dd(cad_rs_eval)
        navs_map[cid] = navs_c
        dds_map[cid] = dds_c
        windows_by_cadence[cid] = all_wins[-60:] if cid == "1M" else all_wins

        avg_tr_sr = round(sum(train_srs) / len(train_srs), 2) if train_srs else None
        avg_fw_sr = round(float(st_c["sharpe"]), 2)
        ov_decay = round(avg_tr_sr - avg_fw_sr, 2) if avg_tr_sr is not None else None
        wfe_pct = round(max(-100.0, min(200.0, (avg_fw_sr / max(avg_tr_sr, 0.10)) * 100.0)), 1) if avg_tr_sr is not None else 0.0
        is_idx_sw = [i for i, d in enumerate(eval_dates) if d < str(oos_start)]
        is_c = _compute_monthly_quant_stats(
            [cad_rs_eval[i] for i in is_idx_sw],
            [rf_eval[i] for i in is_idx_sw],
            [spy_eval[i] for i in is_idx_sw],
            [eval_dates[i] for i in is_idx_sw],
        ) if len(is_idx_sw) >= 12 else st_c
        oos_ret_sw = round(max(-100.0, min(200.0, (oos_c["sharpe"] / max(is_c["sharpe"], 0.10)) * 100.0)), 1)
        pbo_pct = round((pbo_below_med / n_reopts) * 100.0, 1) if (n_reopts and len(pool_ids) >= 4) else None
        rank_corr_avg = round(sum(rank_corrs) / len(rank_corrs), 3) if rank_corrs else None
        n_eff_trials = int(len(pool_ids) * (1 + n_reopts))
        dsr_pct, luck_pct, sr0_ann = _compute_dsr_monthly(
            st_c["sharpe"], len(cad_rs_eval), st_c["skewness"], st_c["excess_kurtosis"], n_eff_trials
        )
        st_2x = _compute_monthly_quant_stats(cad_rs_2x_eval, rf_eval, spy_eval, eval_dates)
        boot_c = _paired_block_bootstrap_wf(cad_rs_eval, static_rs_eval, rf_eval, n_paths=150, block=12, seed=42, is_static=False)
        reg_pct, reg_pos, reg_tot = _compute_regime_consistency(cad_rs_eval, rf_eval, eval_dates)

        row_sw: dict[str, Any] = {
            "id": cid,
            "label": label,
            "step_months": step_m,
            "cagr_pct": st_c["cagr_pct"],
            "delta_cagr_pct": round(st_c["cagr_pct"] - static_stats["cagr_pct"], 2),
            "vol_pct": st_c["vol_pct"],
            "sharpe": st_c["sharpe"],
            "delta_sharpe": round(st_c["sharpe"] - static_stats["sharpe"], 2),
            "oos_cagr_pct": oos_c["cagr_pct"],
            "oos_sharpe": oos_c["sharpe"],
            "delta_oos_sharpe": round(oos_c["sharpe"] - static_oos["sharpe"], 2),
            "sortino": st_c["sortino"],
            "calmar": st_c["calmar"],
            "max_dd_pct": st_c["max_dd_pct"],
            "delta_mdd_pct": round(st_c["max_dd_pct"] - static_stats["max_dd_pct"], 2),
            "oos_max_dd_pct": oos_c["max_dd_pct"],
            "omega": st_c["omega"],
            "upi": st_c["upi"],
            "pain_ratio": st_c["pain_ratio"],
            "cvar95_pct": st_c["cvar95_pct"],
            "alpha_ann_pct": st_c["alpha_ann_pct"],
            "beta_spy": st_c["beta_spy"],
            "upside_capture_pct": st_c["upside_capture_pct"],
            "downside_capture_pct": st_c["downside_capture_pct"],
            "ret_2022_pct": st_c["ret_2022_pct"],
            "n_reopts": n_reopts,
            "n_switches": n_slot_switches,
            "switch_rate_pct": round((n_win_switched / n_reopts) * 100.0, 1) if n_reopts else 0.0,
            "post_change_beat_static_pct": round((sw_beat_cnt / n_win_switched) * 100.0, 1) if n_win_switched else None,
            "all_windows_beat_static_pct": round((all_beat_cnt / n_reopts) * 100.0, 1) if n_reopts else None,
            "avg_post_change_ret_pct": round(sum(sw_fwd_rets) / len(sw_fwd_rets), 2) if sw_fwd_rets else None,
            "avg_post_change_alpha_pct": round(sum(sw_alphas) / len(sw_alphas), 2) if sw_alphas else None,
            "avg_train_sr_picked": avg_tr_sr,
            "avg_fwd_sr_realized": avg_fw_sr,
            "overfit_decay_sr": ov_decay,
            "est_extra_fee_drag_pct": round(((n_slot_switches / k_pick) * (switch_cost_bps / 100.0)) / eval_yrs, 2),
            "wfe_pct": wfe_pct,
            "oos_retention_pct": oos_ret_sw,
            "pbo_pct": pbo_pct,
            "is_oos_rank_corr": rank_corr_avg,
            "dsr_pct": dsr_pct,
            "luck_risk_pct": luck_pct,
            "sr0_ann": sr0_ann,
            "n_eff_trials": n_eff_trials,
            "cost_stress_2x_sr": st_2x["sharpe"],
            "regime_pos_pct": reg_pct,
            "regime_pos_blocks": f"{reg_pos}/{reg_tot}",
            **boot_c,
            "full_quant": _pack_full_quant(st_c, oos_c),
        }
        sc_rob, gr_rob, ov_v, pillars = _score_wf_robustness(row_sw)
        row_sw["wf_rob_score"] = sc_rob
        row_sw["wf_rob_grade"] = gr_rob
        row_sw["overfit_verdict"] = ov_v
        row_sw["wf_rob_pillars"] = pillars
        comparison_rows.append(row_sw)

    spy_navs, _ = _build_nav_and_dd(spy_eval)
    best_row = max(comparison_rows, key=lambda r: (r["sharpe"], r["cagr_pct"]))
    best_oos_row = max(comparison_rows, key=lambda r: (r["oos_sharpe"], r["oos_cagr_pct"]))
    best_rob_row = max(comparison_rows, key=lambda r: (r["wf_rob_score"], r["sharpe"]))
    verdict = (
        f"โหมดสลับตัวกลยุทธ์ Top-{k_pick} จาก {len(pool_ids)} ตัว ({eval_dates[0]}–{eval_dates[-1]}): "
        f"ดีสุดคือ {best_row['label']} (SR {best_row['sharpe']:.2f}, ΔSR {best_row['delta_sharpe']:+.2f}, CAGR {best_row['cagr_pct']:.1f}%) "
        f"| ดีสุดช่วง OOS 2020+ คือ {best_oos_row['label']} (OOS SR {best_oos_row['oos_sharpe']:.2f})"
    )

    return {
        "mode": "strategy_swap",
        "strategy_id": "SWAP_POOL",
        "strategy_name": f"Top-{k_pick} Strategy Swap Rotation ({len(pool_ids)} ตัว)",
        "tier": "ALL",
        "settings": {
            "top_k": k_pick,
            "train_months": t_win,
            "objective": objective,
            "hysteresis": hyst,
            "switch_cost_bps": switch_cost_bps,
            "eval_start": eval_dates[0],
            "eval_end": eval_dates[-1],
            "n_candidates": len(pool_ids),
        },
        "best_cadence_id": best_row["id"],
        "best_oos_cadence_id": best_oos_row["id"],
        "best_rob_cadence_id": best_rob_row["id"],
        "verdict_th": verdict,
        "comparison_rows": comparison_rows,
        "curves": {
            "dates": eval_dates,
            "navs": navs_map,
            "dds": dds_map,
            "spy_nav": spy_navs,
        },
        "windows_by_cadence": windows_by_cadence,
    }


# ==============================================================================
# System 12: AI Trading Desk — 1,000-Path Forecast & Pre-Trade Entry Replay
# Pure stdlib (runs in <40ms on both Local & Vercel Serverless)
# ==============================================================================
def simulate_kronos_forecast_replay_pure(
    symbol: str,
    last_price: float,
    recent_daily_rets: list[float],
    vol_scale: float = 1.0,
    horizon_days: int = 20,
    side: str = "LONG",
    entry_px: Optional[float] = None,
    stop_px: Optional[float] = None,
    t1_px: Optional[float] = None,
    t2_px: Optional[float] = None,
    n_paths: int = 1000,
    block_size: int = 5,
    seed: int = 42,
) -> dict[str, Any]:
    """Regime-conditioned 1,000-path block-bootstrap price forecast + pre-trade replay."""
    rets = [float(x) for x in (recent_daily_rets or []) if x is not None and math.isfinite(float(x))]
    px0 = max(1e-6, float(last_price or 1.0))
    if len(rets) < 30:
        return {"error": "insufficient_return_history", "symbol": symbol}

    h_days = max(5, min(45, int(horizon_days or 20)))
    paths_n = max(100, min(2000, int(n_paths or 1000)))
    vscale = max(0.70, min(1.60, float(vol_scale or 1.0)))
    blk = max(2, min(10, int(block_size or 5)))
    side_u = "SHORT" if str(side or "LONG").upper() == "SHORT" else "LONG"

    # Estimate daily volatility for realistic intrabar range proxy & default levels
    mu_r = sum(rets) / len(rets)
    var_r = sum((x - mu_r) ** 2 for x in rets) / max(len(rets) - 1, 1)
    daily_vol = max(0.002, math.sqrt(var_r) * vscale)

    ent = float(entry_px) if (entry_px is not None and float(entry_px) > 0) else px0
    if side_u == "LONG":
        stp = float(stop_px) if (stop_px is not None and float(stop_px) > 0 and float(stop_px) < ent) else ent * (1.0 - 2.0 * daily_vol)
        risk = max(ent - stp, ent * 0.001)
        tp1 = float(t1_px) if (t1_px is not None and float(t1_px) > ent) else ent + 1.5 * risk
        tp2 = float(t2_px) if (t2_px is not None and float(t2_px) > tp1) else ent + 3.0 * risk
        rr_t1 = (tp1 - ent) / risk
        rr_t2 = (tp2 - ent) / risk
    else:
        stp = float(stop_px) if (stop_px is not None and float(stop_px) > ent) else ent * (1.0 + 2.0 * daily_vol)
        risk = max(stp - ent, ent * 0.001)
        tp1 = float(t1_px) if (t1_px is not None and float(t1_px) > 0 and float(t1_px) < ent) else ent - 1.5 * risk
        tp2 = float(t2_px) if (t2_px is not None and float(t2_px) > 0 and float(t2_px) < tp1) else ent - 3.0 * risk
        rr_t1 = (ent - tp1) / risk
        rr_t2 = (ent - tp2) / risk

    # Price precision helper
    dec = 4 if px0 < 5.0 else (2 if px0 < 5000.0 else 1)
    r_px = lambda v: round(float(v), dec)

    # Generate 1,000 regime-conditioned block-bootstrap paths
    rng = random.Random(int(seed))
    max_st = max(1, len(rets) - blk)
    # Cross-sectional price buckets for each day d = 0..h_days
    day_cols: list[list[float]] = [[] for _ in range(h_days + 1)]
    sample_stride = max(1, paths_n // 14)
    sample_paths: list[list[float]] = []

    hit_stop_cnt = 0
    hit_t1_cnt = 0
    hit_t2_cnt = 0
    time_exit_cnt = 0
    win_cnt = 0
    up_end_cnt = 0
    r_outcomes: list[float] = []
    range_pad = 0.55 * daily_vol

    for p_idx in range(paths_n):
        cur = px0
        path_pts = [r_px(cur)] if (p_idx % sample_stride == 0 and len(sample_paths) < 14) else None
        day_cols[0].append(px0)

        t1_done = False
        outcome_r: Optional[float] = None
        active_stop = stp

        for d in range(1, h_days + 1):
            # Pull next daily return from random 5-day block
            if (d - 1) % blk == 0:
                st_i = rng.randint(0, max_st - 1)
            raw_r = rets[min(len(rets) - 1, st_i + ((d - 1) % blk))]
            # Volatility-scale around mean to preserve drift without blowing tails
            sim_r = max(-0.35, min(0.35, mu_r + (raw_r - mu_r) * vscale))
            nxt = max(1e-6, cur * (1.0 + sim_r))
            hi = max(cur, nxt) * (1.0 + range_pad)
            lo = min(cur, nxt) * max(0.01, 1.0 - range_pad)
            cur = nxt
            day_cols[d].append(cur)
            if path_pts is not None:
                path_pts.append(r_px(cur))

            # Conservative Stop-First Pre-Trade Replay (50% partial lock at T1 + BE runner)
            if outcome_r is None:
                if side_u == "LONG":
                    if lo <= active_stop:
                        outcome_r = 0.5 * rr_t1 if t1_done else -1.0
                        if not t1_done:
                            hit_stop_cnt += 1
                    else:
                        if not t1_done and hi >= tp1:
                            t1_done = True
                            hit_t1_cnt += 1
                            active_stop = ent
                        if t1_done and hi >= tp2:
                            hit_t2_cnt += 1
                            outcome_r = 0.5 * rr_t1 + 0.5 * rr_t2
                else:
                    if hi >= active_stop:
                        outcome_r = 0.5 * rr_t1 if t1_done else -1.0
                        if not t1_done:
                            hit_stop_cnt += 1
                    else:
                        if not t1_done and lo <= tp1:
                            t1_done = True
                            hit_t1_cnt += 1
                            active_stop = ent
                        if t1_done and lo <= tp2:
                            hit_t2_cnt += 1
                            outcome_r = 0.5 * rr_t1 + 0.5 * rr_t2

        if cur > px0:
            up_end_cnt += 1
        if outcome_r is None:
            time_exit_cnt += 1
            mtm_r = ((cur - ent) / risk) if side_u == "LONG" else ((ent - cur) / risk)
            outcome_r = (0.5 * rr_t1 + 0.5 * max(0.0, mtm_r)) if t1_done else mtm_r
        r_outcomes.append(outcome_r)
        if outcome_r > 0.0:
            win_cnt += 1
        if path_pts is not None:
            sample_paths.append(path_pts)

    # Compute forecast cone percentiles
    p10, p25, p50, p75, p90 = [], [], [], [], []
    for d in range(h_days + 1):
        col = sorted(day_cols[d])
        p10.append(r_px(_pct_quantile(col, 0.10)))
        p25.append(r_px(_pct_quantile(col, 0.25)))
        p50.append(r_px(_pct_quantile(col, 0.50)))
        p75.append(r_px(_pct_quantile(col, 0.75)))
        p90.append(r_px(_pct_quantile(col, 0.90)))

    p_up = round((up_end_cnt / paths_n) * 100.0, 1)
    p_dn = round(100.0 - p_up, 1)
    exp_r = round(sum(r_outcomes) / paths_n, 3)
    hit_t1_pct = round((hit_t1_cnt / paths_n) * 100.0, 1)
    hit_t2_pct = round((hit_t2_cnt / paths_n) * 100.0, 1)
    hit_stop_pct = round((hit_stop_cnt / paths_n) * 100.0, 1)
    time_exit_pct = round((time_exit_cnt / paths_n) * 100.0, 1)
    win_rate_pct = round((win_cnt / paths_n) * 100.0, 1)
    med_chg = round(((p50[-1] / px0) - 1.0) * 100.0, 2)

    if exp_r >= 0.15:
        verdict = "GREEN_LIGHT"
        v_th = "อนุมัติเข้าเทรด (ค่าคาดหวัง +EV ชัดเจน)"
    elif exp_r >= 0.0:
        verdict = "MARGINAL"
        v_th = "ก้ำกึ่ง (ลดขนาดไม้ลงหรือรอราคาย่อ)"
    else:
        verdict = "REJECT"
        v_th = "ชะลอ/ปฏิเสธไม้ (ค่าคาดหวังติดลบหลังจำลอง 1,000 เส้นทาง)"

    return {
        "symbol": str(symbol),
        "side": side_u,
        "horizon_days": h_days,
        "n_paths": paths_n,
        "vol_scale": round(vscale, 2),
        "last_price": r_px(px0),
        "entry_px": r_px(ent),
        "stop_px": r_px(stp),
        "t1_px": r_px(tp1),
        "t2_px": r_px(tp2),
        "rr_t1": round(rr_t1, 2),
        "rr_t2": round(rr_t2, 2),
        "labels": ["Now"] + [f"+{d}d" for d in range(1, h_days + 1)],
        "p10": p10,
        "p25": p25,
        "p50": p50,
        "p75": p75,
        "p90": p90,
        "sample_paths": sample_paths,
        "p_up_pct": p_up,
        "p_down_pct": p_dn,
        "median_end_px": p50[-1],
        "median_chg_pct": med_chg,
        "p10_end_px": p10[-1],
        "p90_end_px": p90[-1],
        "hit_t1_pct": hit_t1_pct,
        "hit_t2_pct": hit_t2_pct,
        "hit_stop_pct": hit_stop_pct,
        "time_exit_pct": time_exit_pct,
        "win_rate_pct": win_rate_pct,
        "expected_r": exp_r,
        "verdict": verdict,
        "summary_th": (
            f"จำลอง {paths_n} เส้นทาง ({h_days} วัน, {side_u}): "
            f"โอกาสขึ้น {p_up:.1f}% / ลง {p_dn:.1f}% (P50 {med_chg:+.2f}%) | "
            f"แตะ T1 {hit_t1_pct:.1f}% • T2 {hit_t2_pct:.1f}% • Stop {hit_stop_pct:.1f}% • E[R] {exp_r:+.2f}R → {v_th}"
        ),
    }


# ==============================================================================
# Deribit Public Options Surface & Risk Guard (Pure Python Stdlib)
# ==============================================================================
_DERIBIT_MONTHS: dict[str, int] = {
    "JAN": 1, "FEB": 2, "MAR": 3, "APR": 4, "MAY": 5, "JUN": 6,
    "JUL": 7, "AUG": 8, "SEP": 9, "OCT": 10, "NOV": 11, "DEC": 12,
}
_DERIBIT_INST_RE = re.compile(r"^(BTC|ETH)-(\d{1,2})([A-Z]{3})(\d{2})-(\d+)-(C|P)$")
_DERIBIT_MONEYNESS_GRID: list[float] = [
    0.75, 0.79, 0.83, 0.87, 0.91, 0.94, 0.97, 1.00,
    1.03, 1.06, 1.09, 1.13, 1.17, 1.21, 1.25,
]


def _bs_forward_delta(F: float, K: float, T: float, iv_dec: float, cp: str) -> Optional[float]:
    """Pure-stdlib Black-76 / forward delta (zero scipy/numpy)."""
    if F <= 0.0 or K <= 0.0 or T <= 1e-6 or iv_dec <= 1e-4:
        return None
    s = iv_dec * math.sqrt(T)
    if s <= 1e-8:
        return None
    d1 = (math.log(F / K) + 0.5 * s * s) / s
    nd1 = 0.5 * (1.0 + math.erf(d1 / math.sqrt(2.0)))
    return nd1 if cp == "C" else (nd1 - 1.0)


def _interp_1d_clamped(xs: list[float], ys: list[float], xq: float) -> float:
    """Linear interpolation with edge clamping on pre-sorted (xs, ys)."""
    if not xs:
        return 0.0
    if len(xs) == 1 or xq <= xs[0]:
        return float(ys[0])
    if xq >= xs[-1]:
        return float(ys[-1])
    for i in range(len(xs) - 1):
        x0, x1 = xs[i], xs[i + 1]
        if x0 <= xq <= x1:
            if abs(x1 - x0) <= 1e-12:
                return float(0.5 * (ys[i] + ys[i + 1]))
            t = (xq - x0) / (x1 - x0)
            return float(ys[i] + t * (ys[i + 1] - ys[i]))
    return float(ys[-1])


def _interp_iv_at_delta(pairs: list[tuple[float, float]], target_delta: float) -> Optional[float]:
    """Linearly interpolate IV to exact target delta (fallback to nearest)."""
    if not pairs:
        return None
    pts = sorted(pairs, key=lambda p: p[0])
    # Deduplicate identical delta values by averaging IV
    dedup: list[tuple[float, float]] = []
    for d, iv in pts:
        if dedup and abs(d - dedup[-1][0]) < 1e-6:
            prev_d, prev_iv = dedup[-1]
            dedup[-1] = (prev_d, 0.5 * (prev_iv + iv))
        else:
            dedup.append((d, iv))
    xs = [p[0] for p in dedup]
    ys = [p[1] for p in dedup]
    if xs[0] <= target_delta <= xs[-1]:
        return _interp_1d_clamped(xs, ys, target_delta)
    # Fallback to nearest delta if chain doesn't bracket target
    best = min(dedup, key=lambda p: abs(p[0] - target_delta))
    return float(best[1])


def _deribit_get_json(url: str, timeout: float) -> Any:
    req = urllib.request.Request(url, headers={"User-Agent": "AlphaVault/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _pick_key_expiry(
    exp_records: list[dict[str, Any]],
    target_dte: float,
    min_dte: float,
    max_dte: float,
) -> Optional[dict[str, Any]]:
    liquid = [e for e in exp_records if e["tot_oi"] >= 50.0 and e["dte"] >= 2.0]
    pool = liquid if liquid else [e for e in exp_records if e["dte"] >= 1.0] or exp_records
    if not pool:
        return None
    in_win = [e for e in pool if min_dte <= e["dte"] <= max_dte]
    cand = in_win if in_win else pool
    return min(cand, key=lambda e: abs(e["dte"] - target_dte))


def fetch_deribit_options_surface_pure(
    currencies: tuple[str, ...] = ("BTC", "ETH"),
    timeout: float = 10.0,
) -> dict[str, Any]:
    """Fetch zero-key Deribit BTC/ETH Options chain & build ATM IV, 25d Skew,
    Term Structure, VRP, Max Pain, 2D smiles & 3D IV surface σ(K,T) using stdlib only.
    """
    now = datetime.now(timezone.utc)
    ts_now = now.isoformat(timespec="seconds")
    out: dict[str, Any] = {}

    for raw_ccy in currencies:
        ccy = str(raw_ccy).upper().strip()
        try:
            books_resp = _deribit_get_json(
                f"https://www.deribit.com/api/v2/public/get_book_summary_by_currency?currency={ccy}&kind=option",
                timeout=timeout,
            )
            idx_resp = _deribit_get_json(
                f"https://www.deribit.com/api/v2/public/get_index_price?index_name={ccy.lower()}_usd",
                timeout=timeout,
            )
            hv_resp = _deribit_get_json(
                f"https://www.deribit.com/api/v2/public/get_historical_volatility?currency={ccy}",
                timeout=timeout,
            )
            books = books_resp.get("result") or []
            spot = float((idx_resp.get("result") or {}).get("index_price") or 0.0)
            hv_arr = hv_resp.get("result") or []
            rv_30d_pct = round(float(hv_arr[-1][1]), 2) if hv_arr else 0.0
            if not books or spot <= 0.0:
                out[ccy] = {"currency": ccy, "status": "OFFLINE", "error": "Empty Deribit response", "updated_at": ts_now}
                continue

            by_exp: dict[str, dict[str, Any]] = {}
            for b in books:
                m = _DERIBIT_INST_RE.match(str(b.get("instrument_name") or ""))
                if not m:
                    continue
                _, dd_s, mon_s, yy_s, strike_s, cp = m.groups()
                mon = _DERIBIT_MONTHS.get(mon_s)
                if not mon:
                    continue
                exp_dt = datetime(2000 + int(yy_s), mon, int(dd_s), 8, 0, 0, tzinfo=timezone.utc)
                dte = (exp_dt - now).total_seconds() / 86400.0
                if dte < 0.25:
                    continue
                exp_str = f"{int(dd_s)}{mon_s}{yy_s}"
                K = float(strike_s)
                iv = float(b.get("mark_iv") or 0.0)
                oi = float(b.get("open_interest") or 0.0)
                bid = float(b.get("bid_price") or 0.0)
                F = float(b.get("underlying_price") or spot)
                if F <= 0.0:
                    F = spot
                rec = by_exp.setdefault(exp_str, {"expiry": exp_str, "dte": dte, "F_sum": 0.0, "F_cnt": 0, "rows": []})
                rec["F_sum"] += F
                rec["F_cnt"] += 1
                rec["rows"].append({"K": K, "cp": cp, "iv": iv, "oi": oi, "bid": bid})

            exp_records: list[dict[str, Any]] = []
            for exp_str, info in sorted(by_exp.items(), key=lambda kv: kv[1]["dte"]):
                rows = info["rows"]
                dte = float(info["dte"])
                T = dte / 365.25
                F = info["F_sum"] / max(info["F_cnt"], 1)

                tot_oi = sum(r["oi"] for r in rows)
                call_oi = sum(r["oi"] for r in rows if r["cp"] == "C")
                put_oi = sum(r["oi"] for r in rows if r["cp"] == "P")
                pcr = round(put_oi / max(call_oi, 1e-6), 2) if call_oi > 0 else 0.0

                valid_all = [r for r in rows if 5.0 <= r["iv"] <= 250.0]
                if not valid_all:
                    continue
                valid_liq = [r for r in valid_all if r["oi"] > 0.0 or r["bid"] > 0.0]
                valid = valid_liq if len(valid_liq) >= 6 else valid_all

                # ATM IV (strike closest to forward F)
                atm_k = min({r["K"] for r in valid}, key=lambda k: abs(k - F))
                atm_ivs = [r["iv"] for r in valid if r["K"] == atm_k]
                atm_iv = round(sum(atm_ivs) / len(atm_ivs), 2)

                # 25-Delta Call & Put IV interpolation -> 25d Skew = IV(25C) - IV(25P)
                c_pairs: list[tuple[float, float]] = []
                p_pairs: list[tuple[float, float]] = []
                for r in valid:
                    dl = _bs_forward_delta(F, r["K"], T, r["iv"] / 100.0, r["cp"])
                    if dl is None:
                        continue
                    if r["cp"] == "C" and 0.03 <= dl <= 0.75:
                        c_pairs.append((dl, r["iv"]))
                    elif r["cp"] == "P" and -0.75 <= dl <= -0.03:
                        p_pairs.append((dl, r["iv"]))
                iv_25c = _interp_iv_at_delta(c_pairs, 0.25)
                iv_25p = _interp_iv_at_delta(p_pairs, -0.25)
                if iv_25c is not None and iv_25p is not None:
                    skew_25d = round(iv_25c - iv_25p, 2)
                else:
                    skew_25d = 0.0

                # OTM-only smile on fixed moneyness grid (clamped linear interp -> zero NaN)
                by_m: dict[float, list[float]] = {}
                for r in valid:
                    m_ratio = r["K"] / F
                    if m_ratio < 0.99 and r["cp"] != "P":
                        continue
                    if m_ratio > 1.01 and r["cp"] != "C":
                        continue
                    by_m.setdefault(round(m_ratio, 4), []).append(r["iv"])
                if len(by_m) < 3:
                    by_m = {}
                    for r in valid:
                        by_m.setdefault(round(r["K"] / F, 4), []).append(r["iv"])
                m_xs = sorted(by_m.keys())
                m_ys = [sum(by_m[x]) / len(by_m[x]) for x in m_xs]
                smile_ivs = [round(max(5.0, min(250.0, _interp_1d_clamped(m_xs, m_ys, mq))), 2) for mq in _DERIBIT_MONEYNESS_GRID]

                # Max Pain & OI walls per strike
                strike_call_oi: dict[float, float] = {}
                strike_put_oi: dict[float, float] = {}
                for r in rows:
                    if r["oi"] <= 0.0:
                        continue
                    if r["cp"] == "C":
                        strike_call_oi[r["K"]] = strike_call_oi.get(r["K"], 0.0) + r["oi"]
                    else:
                        strike_put_oi[r["K"]] = strike_put_oi.get(r["K"], 0.0) + r["oi"]
                oi_strikes = sorted(set(strike_call_oi.keys()) | set(strike_put_oi.keys()))
                max_pain: Optional[float] = None
                max_pain_dist_pct = 0.0
                top_call_wall: Optional[float] = None
                top_put_wall: Optional[float] = None
                strike_profile: list[dict[str, Any]] = []
                if oi_strikes:
                    pain_map: list[tuple[float, float]] = []
                    for s_k in oi_strikes:
                        payout = 0.0
                        for k_c, oi_c in strike_call_oi.items():
                            if s_k > k_c:
                                payout += oi_c * (s_k - k_c)
                        for k_p, oi_p in strike_put_oi.items():
                            if k_p > s_k:
                                payout += oi_p * (k_p - s_k)
                        pain_map.append((s_k, payout))
                    best_k = min(pain_map, key=lambda x: x[1])[0]
                    max_pain = round(best_k, 2) if best_k < 10000 else round(best_k, 0)
                    max_pain_dist_pct = round(((best_k / spot) - 1.0) * 100.0, 2)
                    if strike_call_oi:
                        top_call_wall = max(strike_call_oi.items(), key=lambda x: x[1])[0]
                    if strike_put_oi:
                        top_put_wall = max(strike_put_oi.items(), key=lambda x: x[1])[0]

                    # Trim strike profile to ~24 strikes closest to Spot for clean bar chart
                    keep_set = set(sorted(oi_strikes, key=lambda k: abs(k - spot))[:24])
                    if best_k in oi_strikes:
                        keep_set.add(best_k)
                    for s_k, payout in pain_map:
                        if s_k in keep_set:
                            strike_profile.append({
                                "k": int(s_k) if float(s_k).is_integer() else round(s_k, 1),
                                "call_oi": round(strike_call_oi.get(s_k, 0.0), 1),
                                "put_oi": round(strike_put_oi.get(s_k, 0.0), 1),
                                "pain_musd": round(payout / 1e6, 2),
                            })

                exp_records.append({
                    "expiry": exp_str,
                    "dte": round(dte, 1),
                    "F": round(F, 2),
                    "tot_oi": round(tot_oi, 1),
                    "call_oi": round(call_oi, 1),
                    "put_oi": round(put_oi, 1),
                    "pcr": pcr,
                    "atm_iv": atm_iv,
                    "skew_25d": skew_25d,
                    "max_pain": max_pain,
                    "dist_pct": max_pain_dist_pct,
                    "top_call_wall": int(top_call_wall) if (top_call_wall is not None and float(top_call_wall).is_integer()) else top_call_wall,
                    "top_put_wall": int(top_put_wall) if (top_put_wall is not None and float(top_put_wall).is_integer()) else top_put_wall,
                    "smile_ivs": smile_ivs,
                    "strike_profile": strike_profile,
                })

            if not exp_records:
                out[ccy] = {"currency": ccy, "status": "OFFLINE", "error": "No valid option expiries", "updated_at": ts_now}
                continue

            exp_1w = _pick_key_expiry(exp_records, 7.0, 3.0, 13.0) or exp_records[0]
            exp_1m = _pick_key_expiry(exp_records, 30.0, 18.0, 46.0) or exp_records[-1]
            exp_3m = _pick_key_expiry(exp_records, 90.0, 65.0, 130.0) or exp_records[-1]

            atm_iv_1w = float(exp_1w["atm_iv"])
            atm_iv_1m = float(exp_1m["atm_iv"])
            atm_iv_3m = float(exp_3m["atm_iv"])
            vrp_1m_pct = round(atm_iv_1m - rv_30d_pct, 2)
            skew_25d_1w = float(exp_1w["skew_25d"])
            skew_25d_1m = float(exp_1m["skew_25d"])
            skew_25d_3m = float(exp_3m["skew_25d"])
            term_1m_minus_1w = round(atm_iv_1m - atm_iv_1w, 2)
            term_3m_minus_1w = round(atm_iv_3m - atm_iv_1w, 2)

            if term_3m_minus_1w < -0.5 or term_1m_minus_1w < -0.8:
                term_regime = "BACKWARDATION"
            elif term_3m_minus_1w > 1.0:
                term_regime = "CONTANGO"
            else:
                term_regime = "FLAT"

            # Options Risk Filter (risk_guard)
            risk_mult = 1.00
            warnings_th: list[str] = []
            tags: list[str] = []
            if term_regime == "BACKWARDATION":
                risk_mult -= 0.15
                tags.append("BACKWARDATION")
                warnings_th.append(
                    f"Term Structure เกิด Backwardation (3M−1W = {term_3m_minus_1w:+.2f}%, 1M−1W = {term_1m_minus_1w:+.2f}%): "
                    "ตลาดตื่นตระหนกหรือรอข่าวใหญ่ระยะสั้น แนะนำลดขนาดไม้และขยาย Stop-Loss"
                )
            if skew_25d_1m <= -7.0:
                risk_mult -= 0.10
                tags.append("PUT_FEAR")
                warnings_th.append(
                    f"25d Skew 1M ติดลบหนัก ({skew_25d_1m:+.2f}%): รายใหญ่จ่ายแพงซื้อ Put กันร่วง — "
                    "ระวังไล่ LONG หรือจับตา Short-Squeeze หากแรงขายแออัดเกินไป"
                )
            elif skew_25d_1m >= 7.0:
                risk_mult -= 0.10
                tags.append("CALL_EUPHORIA")
                warnings_th.append(
                    f"25d Skew 1M เป็นบวกสูง ({skew_25d_1m:+.2f}%): ฝั่ง Call ร้อนแรงเกินปกติ เสี่ยงโดน Pullback ล้าง Leverage"
                )
            if vrp_1m_pct <= -2.0:
                risk_mult -= 0.10
                tags.append("NEG_VRP")
                warnings_th.append(
                    f"VRP ติดลบ ({vrp_1m_pct:+.2f}%): ความผันผวนจริง RV30 ({rv_30d_pct:.1f}%) สูงกว่า IV 1M ({atm_iv_1m:.1f}%) — "
                    "ราคาสวิงแรงกว่าที่ตลาดออปชันคิดไว้ ควรเผื่อระยะ SL กว้างขึ้น"
                )
            if float(exp_1w["pcr"]) >= 1.25:
                tags.append("HEAVY_PUT_OI")
                warnings_th.append(
                    f"สัปดาห์นี้ ({exp_1w['expiry']}) มี Put/Call OI สูง {exp_1w['pcr']:.2f} — "
                    f"จับตาแรงดึง Max Pain ที่ {exp_1w['max_pain']:,.0f} ({exp_1w['dist_pct']:+.2f}% จาก Spot)"
                    if exp_1w["max_pain"] is not None else
                    f"สัปดาห์นี้ ({exp_1w['expiry']}) มี Put/Call OI สูง {exp_1w['pcr']:.2f}"
                )

            risk_mult = round(max(0.50, min(1.00, risk_mult)), 2)
            if risk_mult <= 0.70:
                regime = "PANIC_BACKWARDATION"
            elif risk_mult <= 0.85:
                regime = "ELEVATED_FEAR"
            else:
                regime = "CALM_CONTANGO"

            w_mp_str = f"{exp_1w['max_pain']:,.0f} ({exp_1w['dist_pct']:+.1f}%)" if exp_1w["max_pain"] is not None else "-"
            m_mp_str = f"{exp_1m['max_pain']:,.0f} ({exp_1m['dist_pct']:+.1f}%)" if exp_1m["max_pain"] is not None else "-"
            summary_th = (
                f"{ccy} Options Regime: {regime} • แนะนำตัวคูณความเสี่ยง {risk_mult:.2f}× | "
                f"ATM IV 1M {atm_iv_1m:.1f}% vs RV30 {rv_30d_pct:.1f}% (VRP {vrp_1m_pct:+.1f}%) • "
                f"25d Skew 1M {skew_25d_1m:+.2f}% • Term {term_regime} ({term_3m_minus_1w:+.1f}%) | "
                f"Max Pain 1W ({exp_1w['expiry']}): {w_mp_str} • 1M ({exp_1m['expiry']}): {m_mp_str}"
            )

            # Smile curves (1W / 1M / 3M deduplicated if same expiry)
            smile_curves: list[dict[str, Any]] = []
            seen_exp: set[str] = set()
            for lbl, rec in (("1W", exp_1w), ("1M", exp_1m), ("3M", exp_3m)):
                if rec["expiry"] in seen_exp:
                    continue
                seen_exp.add(rec["expiry"])
                smile_curves.append({
                    "label": f"{lbl} ({rec['expiry']}, {rec['dte']:.0f}d)",
                    "expiry": rec["expiry"],
                    "dte": rec["dte"],
                    "moneyness": list(_DERIBIT_MONEYNESS_GRID),
                    "ivs": rec["smile_ivs"],
                })

            # Term structure across all expiries with OI > 0
            oi_exps = [e for e in exp_records if e["tot_oi"] > 0.0]
            if not oi_exps:
                oi_exps = exp_records
            term_curve = {
                "labels": [e["expiry"] for e in oi_exps],
                "dtes": [e["dte"] for e in oi_exps],
                "atm_ivs": [e["atm_iv"] for e in oi_exps],
                "skews_25d": [e["skew_25d"] for e in oi_exps],
                "rv_30d_pct": rv_30d_pct,
            }

            # 3D IV Surface σ(K,T): cap at 8 major liquid tenors (dte >= 2, tot_oi >= 50)
            s3_cand = [e for e in exp_records if e["dte"] >= 2.0 and e["tot_oi"] >= 50.0]
            if len(s3_cand) < 4:
                s3_cand = [e for e in exp_records if e["dte"] >= 1.0] or exp_records
            if len(s3_cand) > 8:
                # Pick evenly spaced indices preserving shortest and longest liquid tenor
                idxs = sorted({round(i * (len(s3_cand) - 1) / 7.0) for i in range(8)})
                s3_cand = [s3_cand[i] for i in idxs]
            z_iv = [e["smile_ivs"] for e in s3_cand]
            all_z = [v for row in z_iv for v in row if math.isfinite(v)]
            z_min = round(min(all_z), 1) if all_z else 20.0
            z_max = round(max(all_z), 1) if all_z else 90.0
            if z_max <= z_min + 1.0:
                z_max = z_min + 10.0

            surface_3d = {
                "moneyness": list(_DERIBIT_MONEYNESS_GRID),
                "tenors": [e["expiry"] for e in s3_cand],
                "dtes": [e["dte"] for e in s3_cand],
                "z_iv": z_iv,
                "z_min": z_min,
                "z_max": z_max,
                "atm_1m": atm_iv_1m,
                "skew_1m": skew_25d_1m,
                "term_3m_1w": term_3m_minus_1w,
            }

            # Max Pain profiles for top 4 major expiries (by OI among dte >= 2), sorted by DTE
            mp_pool = [e for e in exp_records if e["dte"] >= 2.0 and e["tot_oi"] > 0.0 and e["strike_profile"]]
            if not mp_pool:
                mp_pool = [e for e in exp_records if e["strike_profile"]]
            top_mp = sorted(sorted(mp_pool, key=lambda e: -e["tot_oi"])[:4], key=lambda e: e["dte"])
            max_pain_profiles = {
                e["expiry"]: {
                    "expiry": e["expiry"],
                    "dte": e["dte"],
                    "max_pain": e["max_pain"],
                    "dist_pct": e["dist_pct"],
                    "total_oi": e["tot_oi"],
                    "pcr": e["pcr"],
                    "top_call_wall": e["top_call_wall"],
                    "top_put_wall": e["top_put_wall"],
                    "strikes": e["strike_profile"],
                }
                for e in top_mp
            }

            expiry_table = [
                {
                    "expiry": e["expiry"],
                    "dte": e["dte"],
                    "atm_iv": e["atm_iv"],
                    "skew_25d": e["skew_25d"],
                    "max_pain": e["max_pain"],
                    "dist_pct": e["dist_pct"],
                    "tot_oi": e["tot_oi"],
                    "pcr": e["pcr"],
                    "top_call_wall": e["top_call_wall"],
                    "top_put_wall": e["top_put_wall"],
                }
                for e in oi_exps
            ]

            out[ccy] = {
                "currency": ccy,
                "status": "LIVE",
                "source": "Deribit Public Options API",
                "updated_at": ts_now,
                "spot": round(spot, 2),
                "rv_30d_pct": rv_30d_pct,
                "atm_iv_1w": atm_iv_1w,
                "atm_iv_1m": atm_iv_1m,
                "atm_iv_3m": atm_iv_3m,
                "vrp_1m_pct": vrp_1m_pct,
                "skew_25d_1w": skew_25d_1w,
                "skew_25d_1m": skew_25d_1m,
                "skew_25d_3m": skew_25d_3m,
                "term_1m_minus_1w": term_1m_minus_1w,
                "term_3m_minus_1w": term_3m_minus_1w,
                "term_regime": term_regime,
                "weekly_max_pain": exp_1w["max_pain"],
                "weekly_max_pain_exp": exp_1w["expiry"],
                "weekly_max_pain_dist_pct": exp_1w["dist_pct"],
                "weekly_pcr": exp_1w["pcr"],
                "monthly_max_pain": exp_1m["max_pain"],
                "monthly_max_pain_exp": exp_1m["expiry"],
                "monthly_max_pain_dist_pct": exp_1m["dist_pct"],
                "monthly_pcr": exp_1m["pcr"],
                "n_options_scanned": len(books),
                "n_expiries": len(oi_exps),
                "risk_guard": {
                    "regime": regime,
                    "risk_mult": risk_mult,
                    "tags": tags,
                    "warnings_th": warnings_th,
                    "summary_th": summary_th,
                },
                "smile_curves": smile_curves,
                "term_curve": term_curve,
                "surface_3d": surface_3d,
                "max_pain_order": [e["expiry"] for e in top_mp],
                "max_pain_profiles": max_pain_profiles,
                "expiry_table": expiry_table,
            }
        except Exception as exc:
            out[ccy] = {
                "currency": ccy,
                "status": "OFFLINE",
                "error": str(exc)[:160],
                "updated_at": ts_now,
            }

    return out


# ==============================================================================
# MedSoopa Quant Research Lab Calculators (Pure Python Stdlib)
# ==============================================================================
def simulate_bayesian_overfit_pure(
    prior_pct: float = 5.0,
    power_pct: float = 80.0,
    alpha_pct: float = 5.0,
    n_trials: int = 50,
) -> dict[str, Any]:
    """Bayesian Backtest Overfitting Filter & Multiple-Testing FDR (pure stdlib)."""
    p_h = max(0.001, min(0.95, float(prior_pct) / 100.0))
    pwr = max(0.05, min(0.999, float(power_pct) / 100.0))
    alp = max(0.0005, min(0.50, float(alpha_pct) / 100.0))
    m_trials = max(1, min(5000, int(n_trials or 1)))

    # Single-trial Bayes posterior P(H | D)
    single_denom = p_h * pwr + (1.0 - p_h) * alp
    single_post_pct = round((p_h * pwr / max(single_denom, 1e-12)) * 100.0, 2)

    def _adj_post(m: int) -> float:
        fw_fp = 1.0 - ((1.0 - alp) ** m)
        num = p_h * pwr
        den = num + (1.0 - p_h) * fw_fp
        return round((num / max(den, 1e-12)) * 100.0, 2)

    fw_fp_pct = round((1.0 - ((1.0 - alp) ** m_trials)) * 100.0, 2)
    exp_fp = round(m_trials * (1.0 - p_h) * alp, 2)
    exp_tp = round(max(1.0, m_trials * p_h) * pwr, 2)
    post_adj_pct = _adj_post(m_trials)
    fdr_pct = round(100.0 - post_adj_pct, 2)

    trial_counts = [1, 2, 5, 10, 20, 50, 100, 250, 500, 1000]
    post_curve_pct = [_adj_post(m) for m in trial_counts]
    fdr_curve_pct = [round(100.0 - v, 2) for v in post_curve_pct]

    if post_adj_pct >= 60.0:
        verdict = "GENUINE_SIGNAL"
        v_th = "สัญญาณมีน้ำหนักจริงสูง (รอดการทดสอบซ้ำได้)"
    elif post_adj_pct >= 30.0:
        verdict = "CAUTION_MULTIPLE_TESTING"
        v_th = "ความเสี่ยงปานกลาง — ต้องยืนยันด้วย OOS / Walk-Forward"
    else:
        verdict = "DATA_MINING_TRAP"
        v_th = "กับดัก Data Mining! โอกาสสูงมากที่กลยุทธ์ชนะเพราะดวงจากการสุ่มรันเยอะ"

    summary_th = (
        f"รันทดลอง {m_trials} ครั้ง (Prior Edge {p_h*100:.1f}%, α={alp*100:.1f}%, Power={pwr*100:.0f}%): "
        f"Posterior รอบเดียว {single_post_pct:.1f}% แต่เมื่อเลือกตัวชนะจาก {m_trials} รอบ โอกาสเก่งจริงลดเหลือ "
        f"{post_adj_pct:.1f}% (โอกาสหลอก FDR {fdr_pct:.1f}% | FWER {fw_fp_pct:.1f}%) → {v_th}"
    )

    return {
        "prior_pct": round(p_h * 100.0, 2),
        "power_pct": round(pwr * 100.0, 2),
        "alpha_pct": round(alp * 100.0, 2),
        "n_trials": m_trials,
        "single_post_pct": single_post_pct,
        "post_adj_pct": post_adj_pct,
        "fdr_pct": fdr_pct,
        "fwer_pct": fw_fp_pct,
        "exp_fp": exp_fp,
        "exp_tp": exp_tp,
        "trial_counts": trial_counts,
        "post_curve_pct": post_curve_pct,
        "fdr_curve_pct": fdr_curve_pct,
        "verdict": verdict,
        "summary_th": summary_th,
    }


def simulate_hwm_fee_drag_pure(
    dates: list[str],
    monthly_rets: list[float],
    asset_label: str = "SPY",
    mgmt_fee_pct: float = 2.0,
    perf_fee_pct: float = 20.0,
    capital_usd: float = 10000.0,
) -> dict[str, Any]:
    """Simulate Hedge Fund 2-and-20 High-Water Mark fee drag vs 0/0 self-run (pure stdlib)."""
    n = min(len(dates or []), len(monthly_rets or []))
    if n < 2:
        return {"error": "insufficient_return_series"}

    cap = max(100.0, float(capital_usd or 10000.0))
    m_fee = max(0.0, min(10.0, float(mgmt_fee_pct if mgmt_fee_pct is not None else 2.0))) / 100.0
    p_fee = max(0.0, min(50.0, float(perf_fee_pct if perf_fee_pct is not None else 20.0))) / 100.0
    m_monthly = m_fee / 12.0

    gross_nav = cap
    net_nav = cap
    hwm = cap
    gross_pk = cap
    net_pk = cap
    gross_mdd = 0.0
    net_mdd = 0.0
    total_mgmt = 0.0
    total_perf = 0.0

    out_dates: list[str] = [str(dates[0])]
    out_gross: list[float] = [round(cap, 2)]
    out_net: list[float] = [round(cap, 2)]

    for i in range(n):
        r = float(monthly_rets[i] or 0.0)
        d_str = str(dates[i])
        yr = d_str[:4]
        next_yr = str(dates[i + 1])[:4] if (i + 1 < n) else ""
        is_yr_end = (yr != next_yr) or (i == n - 1)

        gross_nav *= (1.0 + r)
        if gross_nav > gross_pk:
            gross_pk = gross_nav
        g_dd = (gross_nav / gross_pk - 1.0) * 100.0
        if g_dd < gross_mdd:
            gross_mdd = g_dd

        # Net: apply market return, deduct monthly management fee
        net_nav *= (1.0 + r)
        mf_amt = net_nav * m_monthly
        net_nav = max(0.01, net_nav - mf_amt)
        total_mgmt += mf_amt

        # Year-end crystallization of performance fee above High-Water Mark
        if is_yr_end and net_nav > hwm:
            profit_above = net_nav - hwm
            pf_amt = profit_above * p_fee
            net_nav = max(0.01, net_nav - pf_amt)
            total_perf += pf_amt
            hwm = max(hwm, net_nav)

        if net_nav > net_pk:
            net_pk = net_nav
        n_dd = (net_nav / net_pk - 1.0) * 100.0
        if n_dd < net_mdd:
            net_mdd = n_dd

        out_dates.append(d_str)
        out_gross.append(round(gross_nav, 2))
        out_net.append(round(net_nav, 2))

    # Downsample gracefully if > 160 points keeping endpoints
    if len(out_dates) > 160:
        idxs = sorted({round(k * (len(out_dates) - 1) / 159.0) for k in range(160)})
        out_dates = [out_dates[k] for k in idxs]
        out_gross = [out_gross[k] for k in idxs]
        out_net = [out_net[k] for k in idxs]

    yrs = max(n / 12.0, 0.25)
    gross_mult = gross_nav / cap
    net_mult = net_nav / cap
    gross_cagr = (gross_mult ** (1.0 / yrs) - 1.0) * 100.0
    net_cagr = (net_mult ** (1.0 / yrs) - 1.0) * 100.0
    total_fees_usd = max(0.0, gross_nav - net_nav)
    gross_profit = max(gross_nav - cap, 1e-6)
    mgr_share_pct = min(100.0, max(0.0, (total_fees_usd / gross_profit) * 100.0)) if gross_nav > cap else 0.0

    summary_th = (
        f"{asset_label} ({dates[0][:4]}–{dates[n-1][:4]}, ทุน ${cap:,.0f}): "
        f"ทำเอง 0/0 โตเป็น ${gross_nav:,.0f} ({gross_mult:.2f}×, CAGR {gross_cagr:.1f}%) "
        f"vs กองทุน {m_fee*100:.1f}%/{p_fee*100:.0f}% HWM เหลือ ${net_nav:,.0f} ({net_mult:.2f}×, CAGR {net_cagr:.1f}%) — "
        f"ค่าธรรมเนียมรวมโอกาสเสียไป ${total_fees_usd:,.0f} (กินกำไรไป {mgr_share_pct:.1f}%!)"
    )

    return {
        "asset_label": str(asset_label),
        "mgmt_fee_pct": round(m_fee * 100.0, 2),
        "perf_fee_pct": round(p_fee * 100.0, 2),
        "capital_usd": round(cap, 2),
        "years": round(yrs, 1),
        "final_gross_usd": round(gross_nav, 2),
        "final_net_usd": round(net_nav, 2),
        "gross_mult": round(gross_mult, 2),
        "net_mult": round(net_mult, 2),
        "gross_cagr_pct": round(gross_cagr, 2),
        "net_cagr_pct": round(net_cagr, 2),
        "total_fees_usd": round(total_fees_usd, 2),
        "direct_mgmt_usd": round(total_mgmt, 2),
        "direct_perf_usd": round(total_perf, 2),
        "manager_profit_share_pct": round(mgr_share_pct, 1),
        "gross_mdd_pct": round(gross_mdd, 2),
        "net_mdd_pct": round(net_mdd, 2),
        "dates": out_dates,
        "gross_nav": out_gross,
        "net_nav": out_net,
        "summary_th": summary_th,
    }


# ==============================================================================
# Global Free-Data Intel (6 Verified Zero-Key Institutional Public APIs, stdlib)
# ==============================================================================
_CFTC_MARKETS: list[tuple[str, str, str]] = [
    ("088691", "Gold (XAUUSD)", "Metal"),
    ("084691", "Silver (XAGUSD)", "Metal"),
    ("067651", "WTI Crude (USOIL)", "Energy"),
    ("13874A", "S&P 500 (US500)", "Equity"),
    ("209742", "Nasdaq-100 (USTEC)", "Equity"),
    ("043602", "US 10Y Note (TLT)", "Rates"),
    ("099741", "Euro FX (EURUSD)", "FX"),
    ("097741", "Japanese Yen (USDJPY)", "FX"),
    ("133741", "Bitcoin CME (BTCUSD)", "Crypto"),
]
_GI_CROWDING_SYMS: tuple[str, ...] = ("BTCUSDT", "ETHUSDT", "SOLUSDT", "PAXGUSDT")


def _gi_http_json(url: str, timeout: float = 10.0) -> Any:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "AlphaVaultQuantLab/2.0"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", errors="replace"))


def _gi_latest_le(sorted_pairs: list[tuple[str, float]], target_date: str) -> Optional[float]:
    """Return value at the latest date <= target_date from pre-sorted (YYYY-MM-DD, val)."""
    if not sorted_pairs:
        return None
    lo, hi = 0, len(sorted_pairs) - 1
    ans = -1
    while lo <= hi:
        mid = (lo + hi) // 2
        if sorted_pairs[mid][0] <= target_date:
            ans = mid
            lo = mid + 1
        else:
            hi = mid - 1
    return sorted_pairs[ans][1] if ans >= 0 else None


def fetch_global_free_intel_pure(
    timeout: float = 10.0,
    include_raw_histories: bool = False,
) -> dict[str, Any]:
    """Fetch 6 verified zero-API-key institutional global datasets in parallel (pure stdlib)."""
    from concurrent.futures import ThreadPoolExecutor

    t0 = datetime.now(timezone.utc)
    ts_now = t0.isoformat(timespec="seconds")

    # Helper fetchers
    def _fetch_liquidity() -> dict[str, Any]:
        tga_url = (
            "https://api.fiscaldata.treasury.gov/services/api/fiscal_service/v1/accounting/dts/"
            "operating_cash_balance?filter="
            + urllib.parse.quote("account_type:eq:Treasury General Account (TGA) Closing Balance,record_date:gte:2022-01-01")
            + "&sort=record_date&page[size]=2000"
        )
        debt_url = (
            "https://api.fiscaldata.treasury.gov/services/api/fiscal_service/v2/accounting/od/"
            "debt_to_penny?sort=-record_date&page[size]=5"
        )
        with ThreadPoolExecutor(max_workers=5) as sub:
            f_soma = sub.submit(_gi_http_json, "https://markets.newyorkfed.org/api/soma/summary.json", timeout)
            f_tga = sub.submit(_gi_http_json, tga_url, timeout)
            f_rrp = sub.submit(_gi_http_json, "https://markets.newyorkfed.org/api/rp/reverserepo/propositions/search.json?startDate=2022-01-01", timeout)
            f_rates = sub.submit(_gi_http_json, "https://markets.newyorkfed.org/api/rates/all/latest.json", timeout)
            f_debt = sub.submit(_gi_http_json, debt_url, timeout)

            soma_rows = (f_soma.result().get("soma") or {}).get("summary") or []
            tga_rows = f_tga.result().get("data") or []
            rrp_rows = (f_rrp.result().get("repo") or {}).get("operations") or []
            rate_rows = f_rates.result().get("refRates") or []
            debt_rows = f_debt.result().get("data") or []

        soma_pairs: list[tuple[str, float]] = sorted(
            (str(r["asOfDate"])[:10], float(r["total"]) / 1e12)
            for r in soma_rows
            if r.get("asOfDate") and r.get("total") not in (None, "") and str(r["asOfDate"])[:10] >= "2022-01-01"
        )
        tga_pairs: list[tuple[str, float]] = sorted(
            (str(r["record_date"])[:10], float(r["open_today_bal"]) / 1e6)
            for r in tga_rows
            if r.get("record_date") and r.get("open_today_bal") not in (None, "", "null")
        )
        rrp_by_dt: dict[str, float] = {}
        for r in rrp_rows:
            dt_s = str(r.get("operationDate") or "")[:10]
            if not dt_s:
                continue
            rrp_by_dt[dt_s] = rrp_by_dt.get(dt_s, 0.0) + float(r.get("totalAmtAccepted") or 0.0) / 1e12
        rrp_pairs = sorted(rrp_by_dt.items())

        aligned_dates: list[str] = []
        aligned_net: list[float] = []
        aligned_soma: list[float] = []
        aligned_tga_b: list[float] = []
        aligned_rrp_b: list[float] = []
        for dt_s, sm_t in soma_pairs:
            if dt_s < "2022-04-01":
                continue
            tg_t = _gi_latest_le(tga_pairs, dt_s)
            rp_t = _gi_latest_le(rrp_pairs, dt_s)
            if tg_t is None:
                continue
            rp_val = rp_t if rp_t is not None else 0.0
            nl_t = sm_t - tg_t - rp_val
            aligned_dates.append(dt_s)
            aligned_net.append(round(nl_t, 3))
            aligned_soma.append(round(sm_t, 3))
            aligned_tga_b.append(round(tg_t * 1000.0, 1))
            aligned_rrp_b.append(round(rp_val * 1000.0, 1))

        if not aligned_dates:
            raise RuntimeError("No aligned Net Liquidity observations")

        # Keep latest ~200 weekly observations for chart
        if len(aligned_dates) > 200:
            aligned_dates = aligned_dates[-200:]
            aligned_net = aligned_net[-200:]
            aligned_soma = aligned_soma[-200:]
            aligned_tga_b = aligned_tga_b[-200:]
            aligned_rrp_b = aligned_rrp_b[-200:]

        nl_now = aligned_net[-1]
        nl_30 = aligned_net[-5] if len(aligned_net) >= 5 else aligned_net[0]
        nl_90 = aligned_net[-13] if len(aligned_net) >= 13 else aligned_net[0]
        chg_30_b = round((nl_now - nl_30) * 1000.0, 1)
        chg_90_b = round((nl_now - nl_90) * 1000.0, 1)
        chg_90_pct = round(((nl_now / max(nl_90, 0.01)) - 1.0) * 100.0, 2)
        if chg_90_pct > 0.5:
            regime = "EXPANDING"
        elif chg_90_pct < -0.5:
            regime = "CONTRACTING"
        else:
            regime = "NEUTRAL"

        # Reference rates
        rates_map: dict[str, Optional[float]] = {}
        rate_dt = ""
        for rr in rate_rows:
            tp = str(rr.get("type") or "")
            if tp in ("SOFR", "EFFR", "TGCR", "OBFR") and rr.get("percentRate") is not None:
                rates_map[tp] = round(float(rr["percentRate"]), 2)
                rate_dt = str(rr.get("effectiveDate") or rate_dt)[:10]
        sofr = rates_map.get("SOFR")
        effr = rates_map.get("EFFR")
        spread_bps = round((sofr - effr) * 100.0, 1) if (sofr is not None and effr is not None) else 0.0

        # US Debt
        debt_public_t = None
        debt_total_t = None
        debt_dt = ""
        if debt_rows:
            d0 = debt_rows[0]
            debt_dt = str(d0.get("record_date") or "")[:10]
            if d0.get("debt_held_public_amt"):
                debt_public_t = round(float(d0["debt_held_public_amt"]) / 1e12, 2)
            if d0.get("tot_pub_debt_out_amt"):
                debt_total_t = round(float(d0["tot_pub_debt_out_amt"]) / 1e12, 2)

        return {
            "status": "LIVE",
            "source": "NY Fed Markets + US Treasury Fiscal Data",
            "updated_at": ts_now,
            "as_of_date": aligned_dates[-1],
            "net_liq_t": round(nl_now, 3),
            "soma_t": aligned_soma[-1],
            "tga_b": aligned_tga_b[-1],
            "rrp_b": aligned_rrp_b[-1],
            "chg_30d_b": chg_30_b,
            "chg_90d_b": chg_90_b,
            "chg_90d_pct": chg_90_pct,
            "regime": regime,
            "sofr_pct": sofr,
            "effr_pct": effr,
            "tgcr_pct": rates_map.get("TGCR"),
            "obfr_pct": rates_map.get("OBFR"),
            "sofr_effr_spread_bps": spread_bps,
            "rates_date": rate_dt,
            "debt_public_t": debt_public_t,
            "debt_total_t": debt_total_t,
            "debt_date": debt_dt,
            "chart": {
                "dates": aligned_dates,
                "net_liq_t": aligned_net,
                "soma_t": aligned_soma,
                "tga_b": aligned_tga_b,
                "rrp_b": aligned_rrp_b,
            },
        }

    def _fetch_cftc_cot() -> dict[str, Any]:
        codes_sql = ",".join(f"'{c[0]}'" for c in _CFTC_MARKETS)
        where_q = f"cftc_contract_market_code in ({codes_sql}) AND report_date_as_yyyy_mm_dd >= '2024-01-01'"
        url = (
            "https://publicreporting.cftc.gov/resource/6dca-aqww.json"
            f"?$where={urllib.parse.quote(where_q)}"
            f"&$order={urllib.parse.quote('report_date_as_yyyy_mm_dd ASC')}"
            "&$limit=2500"
        )
        rows = _gi_http_json(url, timeout=timeout + 4.0)
        by_code: dict[str, list[dict[str, Any]]] = {}
        for r in rows:
            code = str(r.get("cftc_contract_market_code") or "").strip()
            if not code:
                continue
            by_code.setdefault(code, []).append(r)

        markets_out: list[dict[str, Any]] = []
        latest_dt = ""
        for code, lbl, cat in _CFTC_MARKETS:
            series = by_code.get(code) or []
            if not series:
                continue
            nets: list[float] = []
            for s in series:
                n_l = float(s.get("noncomm_positions_long_all") or 0.0)
                n_s = float(s.get("noncomm_positions_short_all") or 0.0)
                nets.append(n_l - n_s)
            last = series[-1]
            prev_net = nets[-2] if len(nets) >= 2 else nets[-1]
            cur_net = nets[-1]
            comm_l = float(last.get("comm_positions_long_all") or 0.0)
            comm_s = float(last.get("comm_positions_short_all") or 0.0)
            comm_net = comm_l - comm_s
            oi = float(last.get("open_interest_all") or 0.0)
            dt_s = str(last.get("report_date_as_yyyy_mm_dd") or "")[:10]
            if dt_s > latest_dt:
                latest_dt = dt_s

            mn = min(nets)
            mx = max(nets)
            pct_idx = round(((cur_net - mn) / max(mx - mn, 1.0)) * 100.0, 1)
            if pct_idx >= 85.0:
                pos_status = "CROWDED_LONG"
            elif pct_idx <= 15.0:
                pos_status = "WASHED_OUT_SHORT"
            else:
                pos_status = "NEUTRAL"

            markets_out.append({
                "code": code,
                "label": lbl,
                "category": cat,
                "report_date": dt_s,
                "spec_net": int(round(cur_net)),
                "comm_net": int(round(comm_net)),
                "open_interest": int(round(oi)),
                "spec_net_pct_oi": round((cur_net / max(oi, 1.0)) * 100.0, 1),
                "wow_change": int(round(cur_net - prev_net)),
                "cot_index_3y": pct_idx,
                "status": pos_status,
                "weeks": len(series),
            })

        return {
            "status": "LIVE" if markets_out else "OFFLINE",
            "source": "CFTC Public Reporting Socrata API (Legacy Futures)",
            "updated_at": ts_now,
            "report_date": latest_dt,
            "n_markets": len(markets_out),
            "crowded_long_count": sum(1 for m in markets_out if m["status"] == "CROWDED_LONG"),
            "washed_out_count": sum(1 for m in markets_out if m["status"] == "WASHED_OUT_SHORT"),
            "markets": markets_out,
        }

    def _fetch_defillama() -> dict[str, Any]:
        with ThreadPoolExecutor(max_workers=2) as sub:
            f_st = sub.submit(_gi_http_json, "https://stablecoins.llama.fi/stablecoincharts/all", timeout)
            f_tvl = sub.submit(_gi_http_json, "https://api.llama.fi/v2/historicalChainTvl", timeout)
            st_rows = f_st.result() or []
            tvl_rows = f_tvl.result() or []

        daily_st: list[tuple[str, float]] = []
        for r in st_rows:
            usd_val = float((r.get("totalCirculatingUSD") or {}).get("peggedUSD") or 0.0) / 1e9
            if usd_val <= 0.0:
                continue
            dt_s = datetime.fromtimestamp(int(r["date"]), tz=timezone.utc).strftime("%Y-%m-%d")
            daily_st.append((dt_s, usd_val))
        daily_st.sort(key=lambda x: x[0])

        now_b = daily_st[-1][1]
        d30_b = daily_st[-31][1] if len(daily_st) >= 31 else daily_st[0][1]
        d90_b = daily_st[-91][1] if len(daily_st) >= 91 else daily_st[0][1]
        chg_30_b = round(now_b - d30_b, 2)
        chg_30_pct = round(((now_b / max(d30_b, 0.01)) - 1.0) * 100.0, 2)
        chg_90_b = round(now_b - d90_b, 2)
        chg_90_pct = round(((now_b / max(d90_b, 0.01)) - 1.0) * 100.0, 2)
        flow_regime = "MINTING" if chg_30_pct >= 1.0 else ("BURNING" if chg_30_pct <= -0.5 else "FLAT")

        # 3-year weekly chart (~156 pts)
        tail_st = daily_st[-1095:] if len(daily_st) > 1095 else daily_st
        chart_d: list[str] = []
        chart_b: list[float] = []
        chart_c30: list[float] = []
        for idx in range(0, len(tail_st), 7):
            dt_s, val = tail_st[idx]
            prev = tail_st[max(0, idx - 30)][1]
            chart_d.append(dt_s)
            chart_b.append(round(val, 2))
            chart_c30.append(round(((val / max(prev, 0.01)) - 1.0) * 100.0, 2))
        if chart_d and chart_d[-1] != tail_st[-1][0]:
            chart_d.append(tail_st[-1][0])
            chart_b.append(round(now_b, 2))
            chart_c30.append(chg_30_pct)

        tvl_b = 0.0
        tvl_chg_30 = 0.0
        if tvl_rows:
            tvl_b = round(float(tvl_rows[-1].get("tvl") or 0.0) / 1e9, 2)
            t30 = float(tvl_rows[-31].get("tvl") or tvl_b * 1e9) / 1e9 if len(tvl_rows) >= 31 else tvl_b
            tvl_chg_30 = round(((tvl_b / max(t30, 0.01)) - 1.0) * 100.0, 2)

        res: dict[str, Any] = {
            "status": "LIVE",
            "source": "DeFiLlama Stablecoins + DeFi TVL API",
            "updated_at": ts_now,
            "as_of_date": daily_st[-1][0],
            "total_usd_b": round(now_b, 2),
            "chg_30d_b": chg_30_b,
            "chg_30d_pct": chg_30_pct,
            "chg_90d_b": chg_90_b,
            "chg_90d_pct": chg_90_pct,
            "flow_regime": flow_regime,
            "tvl_b": tvl_b,
            "tvl_chg_30d_pct": tvl_chg_30,
            "chart": {"dates": chart_d, "supply_b": chart_b, "chg30_pct": chart_c30},
        }
        if include_raw_histories:
            res["_raw_daily"] = [(dt_s, round(v, 3)) for dt_s, v in daily_st[-2200:]]
        return res

    def _fetch_mempool() -> dict[str, Any]:
        with ThreadPoolExecutor(max_workers=2) as sub:
            f_hr = sub.submit(_gi_http_json, "https://mempool.space/api/v1/mining/hashrate/3y", timeout)
            f_da = sub.submit(_gi_http_json, "https://mempool.space/api/v1/difficulty-adjustment", timeout)
            hr_json = f_hr.result() or {}
            da_json = f_da.result() or {}

        rows = hr_json.get("hashrates") or []
        daily: list[tuple[str, float]] = []
        for r in rows:
            dt_s = datetime.fromtimestamp(int(r["timestamp"]), tz=timezone.utc).strftime("%Y-%m-%d")
            eh = float(r.get("avgHashrate") or 0.0) / 1e18
            if eh > 0:
                daily.append((dt_s, eh))
        daily.sort(key=lambda x: x[0])

        # Compute SMA30 / SMA60
        vals = [x[1] for x in daily]
        sma30_list: list[float] = []
        sma60_list: list[float] = []
        for i in range(len(vals)):
            s30 = sum(vals[max(0, i - 29) : i + 1]) / min(30, i + 1)
            s60 = sum(vals[max(0, i - 59) : i + 1]) / min(60, i + 1)
            sma30_list.append(s30)
            sma60_list.append(s60)

        in_cap_now = sma30_list[-1] < sma60_list[-1]
        was_cap_14 = any(sma30_list[i] < sma60_list[i] for i in range(max(0, len(sma30_list) - 15), len(sma30_list) - 1))
        if in_cap_now:
            hr_status = "MINER_CAPITULATION"
        elif was_cap_14:
            hr_status = "RECOVERY_BUY"
        else:
            hr_status = "HEALTHY_EXPANSION"

        # Count consecutive days in current state
        days_state = 1
        for i in range(len(sma30_list) - 2, -1, -1):
            if (sma30_list[i] < sma60_list[i]) == in_cap_now:
                days_state += 1
            else:
                break

        # Compact 365d chart (every 3 days)
        start_i = max(0, len(daily) - 365)
        idxs = list(range(start_i, len(daily), 3))
        if idxs[-1] != len(daily) - 1:
            idxs.append(len(daily) - 1)
        res: dict[str, Any] = {
            "status": "LIVE",
            "source": "Mempool.space Public Mining API",
            "updated_at": ts_now,
            "as_of_date": daily[-1][0],
            "current_eh": round(float(hr_json.get("currentHashrate") or vals[-1] * 1e18) / 1e18, 1),
            "sma30_eh": round(sma30_list[-1], 1),
            "sma60_eh": round(sma60_list[-1], 1),
            "spread_pct": round(((sma30_list[-1] / max(sma60_list[-1], 1.0)) - 1.0) * 100.0, 2),
            "ribbon_status": hr_status,
            "days_in_state": days_state,
            "difficulty_progress_pct": round(float(da_json.get("progressPercent") or 0.0), 1),
            "difficulty_change_pct": round(float(da_json.get("difficultyChange") or 0.0), 2),
            "previous_retarget_pct": round(float(da_json.get("previousRetarget") or 0.0), 2),
            "remaining_blocks": int(da_json.get("remainingBlocks") or 0),
            "chart": {
                "dates": [daily[i][0] for i in idxs],
                "hr_eh": [round(daily[i][1], 1) for i in idxs],
                "sma30": [round(sma30_list[i], 1) for i in idxs],
                "sma60": [round(sma60_list[i], 1) for i in idxs],
            },
        }
        if include_raw_histories:
            res["_raw_daily"] = [(daily[i][0], round(sma30_list[i], 2), round(sma60_list[i], 2)) for i in range(len(daily))]
        return res

    def _fetch_sentiment() -> dict[str, Any]:
        with ThreadPoolExecutor(max_workers=2) as sub:
            f_fng = sub.submit(_gi_http_json, "https://api.alternative.me/fng/?limit=2000", timeout)
            f_cg = sub.submit(_gi_http_json, "https://api.coingecko.com/api/v3/global", timeout)
            fng_rows = (f_fng.result().get("data") or [])
            cg_data = (f_cg.result().get("data") or {})

        parsed_fng: list[tuple[str, int, str]] = []
        for r in fng_rows:
            dt_s = datetime.fromtimestamp(int(r["timestamp"]), tz=timezone.utc).strftime("%Y-%m-%d")
            parsed_fng.append((dt_s, int(r["value"]), str(r.get("value_classification") or "")))
        parsed_fng.sort(key=lambda x: x[0])

        now_val = parsed_fng[-1][1]
        now_cls = parsed_fng[-1][2]
        avg_30 = round(sum(x[1] for x in parsed_fng[-30:]) / max(1, min(30, len(parsed_fng))), 1)
        tail_180 = parsed_fng[-180:]
        mcap_pct = cg_data.get("market_cap_percentage") or {}
        tot_mcap_usd = float((cg_data.get("total_market_cap") or {}).get("usd") or 0.0)

        res: dict[str, Any] = {
            "status": "LIVE",
            "source": "Alternative.me F&G + CoinGecko Global API",
            "updated_at": ts_now,
            "as_of_date": parsed_fng[-1][0],
            "fng_value": now_val,
            "fng_class": now_cls,
            "fng_avg_30d": avg_30,
            "btc_dom_pct": round(float(mcap_pct.get("btc") or 0.0), 2),
            "eth_dom_pct": round(float(mcap_pct.get("eth") or 0.0), 2),
            "mcap_24h_chg_pct": round(float(cg_data.get("market_cap_change_percentage_24h_usd") or 0.0), 2),
            "total_mcap_t": round(tot_mcap_usd / 1e12, 2) if tot_mcap_usd > 0 else None,
            "chart": {
                "dates": [x[0] for x in tail_180[::2]],
                "values": [x[1] for x in tail_180[::2]],
            },
        }
        if include_raw_histories:
            res["_raw_daily"] = [(x[0], x[1]) for x in parsed_fng]
        return res

    def _fetch_binance_crowding() -> dict[str, Any]:
        rows_out: list[dict[str, Any]] = []

        def _one(sym: str) -> Optional[dict[str, Any]]:
            try:
                top_r = _gi_http_json(
                    f"https://fapi.binance.com/futures/data/topLongShortPositionRatio?symbol={sym}&period=1d&limit=30",
                    timeout=timeout,
                )
                glb_r = _gi_http_json(
                    f"https://fapi.binance.com/futures/data/globalLongShortAccountRatio?symbol={sym}&period=1d&limit=30",
                    timeout=timeout,
                )
                if not top_r or not glb_r:
                    return None
                t_last = top_r[-1]
                g_last = glb_r[-1]
                top_long = round(float(t_last.get("longAccount") or 0.0) * 100.0, 1)
                ret_long = round(float(g_last.get("longAccount") or 0.0) * 100.0, 1)
                gap = round(top_long - ret_long, 1)
                if gap <= -7.0:
                    signal = "RETAIL_CROWDED_LONG"
                elif gap >= 7.0:
                    signal = "WHALES_ACCUMULATING"
                else:
                    signal = "BALANCED"
                return {
                    "symbol": sym,
                    "top_long_pct": top_long,
                    "top_ls_ratio": round(float(t_last.get("longShortRatio") or 1.0), 2),
                    "retail_long_pct": ret_long,
                    "retail_ls_ratio": round(float(g_last.get("longShortRatio") or 1.0), 2),
                    "smart_vs_retail_gap_pct": gap,
                    "signal": signal,
                }
            except Exception:
                return None

        with ThreadPoolExecutor(max_workers=4) as sub:
            for res in sub.map(_one, _GI_CROWDING_SYMS):
                if res is not None:
                    rows_out.append(res)

        return {
            "status": "LIVE" if rows_out else "OFFLINE",
            "source": "Binance Perp Futures Positioning API",
            "updated_at": ts_now,
            "rows": rows_out,
        }

    # Execute all 6 groups in parallel
    with ThreadPoolExecutor(max_workers=6) as pool:
        f_liq = pool.submit(_fetch_liquidity)
        f_cot = pool.submit(_fetch_cftc_cot)
        f_defi = pool.submit(_fetch_defillama)
        f_mp = pool.submit(_fetch_mempool)
        f_sent = pool.submit(_fetch_sentiment)
        f_crowd = pool.submit(_fetch_binance_crowding)

        def _safe(fut: Any, name: str) -> dict[str, Any]:
            try:
                return fut.result(timeout=timeout + 8.0)
            except Exception as exc:
                return {"status": "OFFLINE", "source": name, "error": str(exc)[:140], "updated_at": ts_now}

        usd_liq = _safe(f_liq, "NY Fed + US Treasury")
        cftc_cot = _safe(f_cot, "CFTC COT")
        defi = _safe(f_defi, "DeFiLlama")
        mempool = _safe(f_mp, "Mempool.space")
        sentiment = _safe(f_sent, "Alternative.me + CoinGecko")
        crowding = _safe(f_crowd, "Binance Positioning")

    # Compute deterministic Global Composite Risk-On Score (0-100)
    score = 50.0
    drivers: list[str] = []
    if usd_liq.get("status") == "LIVE":
        c90 = float(usd_liq.get("chg_90d_pct") or 0.0)
        if c90 > 0.5:
            score += 14.0
            drivers.append(f"USD Net Liq ขยายตัว ({c90:+.2f}% / 90d)")
        elif c90 < -0.5:
            score -= 14.0
            drivers.append(f"USD Net Liq หดตัว ({c90:+.2f}% / 90d)")
        sp = float(usd_liq.get("sofr_effr_spread_bps") or 0.0)
        if sp >= 10.0:
            score -= 8.0
            drivers.append(f"Funding ตึงตัว (SOFR−EFFR {sp:+.1f} bps)")
        else:
            score += 4.0

    if defi.get("status") == "LIVE":
        sc30 = float(defi.get("chg_30d_pct") or 0.0)
        if sc30 >= 1.0:
            score += 10.0
            drivers.append(f"Stablecoin Dry Powder ไหลเข้า ({sc30:+.2f}% / 30d)")
        elif sc30 <= -0.5:
            score -= 7.0
            drivers.append(f"Stablecoin หดตัว ({sc30:+.2f}% / 30d)")

    if mempool.get("status") == "LIVE":
        rs = mempool.get("ribbon_status")
        if rs == "HEALTHY_EXPANSION":
            score += 7.0
        elif rs == "RECOVERY_BUY":
            score += 10.0
            drivers.append("BTC Hash Ribbons เพิ่งฟื้นตัว (Recovery Buy)")
        else:
            score -= 6.0
            drivers.append(f"BTC Hash Ribbons: Miner Capitulation ({mempool.get('days_in_state', 0)}d)")

    if cftc_cot.get("status") == "LIVE":
        sp_m = next((m for m in (cftc_cot.get("markets") or []) if m["code"] == "13874A"), None)
        if sp_m:
            if sp_m["cot_index_3y"] >= 85:
                score -= 6.0
                drivers.append(f"CFTC S&P 500 Crowded Long ({sp_m['cot_index_3y']:.0f}%)")
            elif sp_m["cot_index_3y"] <= 15:
                score += 6.0
                drivers.append(f"CFTC S&P 500 Washed-Out Short ({sp_m['cot_index_3y']:.0f}%)")

    if sentiment.get("status") == "LIVE":
        fv = int(sentiment.get("fng_value") or 50)
        if fv <= 20:
            score -= 4.0
            drivers.append(f"Crypto Fear & Greed = {fv} (Extreme Fear)")
        elif fv >= 80:
            score -= 8.0
            drivers.append(f"Crypto Fear & Greed = {fv} (Extreme Greed — เสี่ยงปรับฐาน)")
        elif 45 <= fv <= 70:
            score += 6.0

    if crowding.get("status") == "LIVE":
        btc_c = next((r for r in (crowding.get("rows") or []) if r["symbol"] == "BTCUSDT"), None)
        if btc_c:
            gap = float(btc_c.get("smart_vs_retail_gap_pct") or 0.0)
            if gap <= -7.0:
                score -= 5.0
                drivers.append(f"BTC รายย่อย Long แน่นกว่ารายใหญ่ ({gap:+.1f}%)")
            elif gap >= 7.0:
                score += 6.0
                drivers.append(f"BTC รายใหญ่สะสม Long เหนือรายย่อย ({gap:+.1f}%)")

    comp_score = int(round(max(0.0, min(100.0, score))))
    if comp_score >= 62:
        comp_regime = "RISK_ON"
    elif comp_score <= 42:
        comp_regime = "DEFENSIVE_CAUTION"
    else:
        comp_regime = "MIXED_SELECTIVE"

    live_cnt = sum(1 for x in (usd_liq, cftc_cot, defi, mempool, sentiment, crowding) if x.get("status") == "LIVE")

    # Asset-class actionable guidance
    eq_sp = next((m for m in (cftc_cot.get("markets") or []) if m["code"] == "13874A"), {})
    au_m = next((m for m in (cftc_cot.get("markets") or []) if m["code"] == "088691"), {})
    btc_cr = next((r for r in (crowding.get("rows") or []) if r["symbol"] == "BTCUSDT"), {})
    guidance = [
        {
            "asset": "Equities (SPY / QQQ)",
            "bias": "SUPPORTIVE" if usd_liq.get("regime") == "EXPANDING" and (eq_sp.get("cot_index_3y", 50) < 85) else "SELECTIVE",
            "note_th": (
                f"USD Net Liquidity {usd_liq.get('chg_90d_pct', 0):+.2f}%/90d ({usd_liq.get('regime', '-')}) • "
                f"SOFR−EFFR {usd_liq.get('sofr_effr_spread_bps', 0):+.1f} bps • "
                f"CFTC S&P 500 3Y Index {eq_sp.get('cot_index_3y', '-')}% ({eq_sp.get('status', '-')})"
            ),
        },
        {
            "asset": "Gold (XAUUSD / GLD)",
            "bias": "CROWDED_WATCH" if au_m.get("status") == "CROWDED_LONG" else ("ACCUMULATE" if au_m.get("status") == "WASHED_OUT_SHORT" else "BALANCED"),
            "note_th": (
                f"CFTC Gold 3Y Index {au_m.get('cot_index_3y', '-')}% ({au_m.get('status', '-')}, "
                f"Net {au_m.get('spec_net', 0):+,} สัญญา) • หนี้สาธารณะสหรัฐฯ ${usd_liq.get('debt_total_t', '-')}T"
            ),
        },
        {
            "asset": "Crypto (BTCUSD)",
            "bias": "CAUTIOUS_DCA" if (mempool.get("ribbon_status") == "MINER_CAPITULATION" or defi.get("flow_regime") == "BURNING") else "CONSTRUCTIVE",
            "note_th": (
                f"Stablecoin 30d {defi.get('chg_30d_pct', 0):+.2f}% ({defi.get('flow_regime', '-')}) • "
                f"Hash Ribbons {mempool.get('ribbon_status', '-')} • F&G {sentiment.get('fng_value', '-')} ({sentiment.get('fng_class', '-')}) • "
                f"Whale vs Retail Gap {btc_cr.get('smart_vs_retail_gap_pct', 0):+.1f}%"
            ),
        },
    ]

    return {
        "generated_at": ts_now,
        "live_count": live_cnt,
        "total_sources": 6,
        "composite_score": comp_score,
        "composite_regime": comp_regime,
        "drivers_th": drivers,
        "asset_guidance": guidance,
        "usd_liquidity": usd_liq,
        "cftc_cot": cftc_cot,
        "defillama": defi,
        "mempool": mempool,
        "sentiment": sentiment,
        "crowding": crowding,
    }


def merge_global_intel_live_pure(base_snap: dict[str, Any], live_snap: dict[str, Any]) -> dict[str, Any]:
    """Merge freshly fetched live telemetry into cached snapshot preserving empirical proofs."""
    merged = dict(base_snap or {})
    for k in ("generated_at", "live_count", "total_sources", "composite_score", "composite_regime", "drivers_th", "asset_guidance"):
        if k in live_snap:
            merged[k] = live_snap[k]
    for grp in ("usd_liquidity", "cftc_cot", "defillama", "mempool", "sentiment", "crowding"):
        lv = live_snap.get(grp) or {}
        if lv.get("status") == "LIVE":
            if grp == "usd_liquidity":
                # Keep pre-aligned SPY/BTC normalized overlay if present and same length/recent
                old_ch = ((merged.get("usd_liquidity") or {}).get("chart")) or {}
                new_ch = dict(lv.get("chart") or {})
                if old_ch.get("spy_norm") and len(old_ch.get("dates") or []) == len(new_ch.get("dates") or []):
                    new_ch["spy_norm"] = old_ch["spy_norm"]
                    new_ch["btc_norm"] = old_ch.get("btc_norm")
                lv_copy = dict(lv)
                lv_copy["chart"] = new_ch
                merged[grp] = lv_copy
            else:
                merged[grp] = lv
    merged["refreshed_live"] = True
    return merged


# ==============================================================================
# System 15: Institutional & Government Flow Fast Live Feeds (Pure Stdlib)
# ==============================================================================
_CFTC_DISAGG_COMMODITIES: list[tuple[str, str, str]] = [
    ("088691", "Gold (XAUUSD)", "Precious Metal"),
    ("084691", "Silver (XAGUSD)", "Precious Metal"),
    ("067651", "WTI Crude (USOIL)", "Energy"),
    ("085692", "Copper (HG)", "Industrial Metal"),
    ("023651", "Natural Gas (NG)", "Energy"),
    ("002602", "Corn (ZC)", "Agriculture"),
    ("005602", "Soybeans (ZS)", "Agriculture"),
]


def _wf_http_text(url: str, timeout: float = 10.0) -> str:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "AlphaVaultQuantLab/2.0 (research@alphavault.local)"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="replace")


def _wf_http_json(url: str, timeout: float = 10.0) -> Any:
    return json.loads(_wf_http_text(url, timeout=timeout))


def fetch_whale_fast_feeds_pure(timeout: float = 10.0) -> dict[str, Any]:
    """Fetch fast-updating official zero-key feeds for Bonds (TIC + Fed SOMA),
    Commodities (CFTC Disaggregated + US Treasury Gold), and Crypto (CoinGecko Treasuries).
    """
    from concurrent.futures import ThreadPoolExecutor

    ts_now = datetime.now(timezone.utc).isoformat(timespec="seconds")

    def _fetch_tic() -> dict[str, Any]:
        txt = _wf_http_text(
            "https://ticdata.treasury.gov/resource-center/data-chart-center/tic/Documents/slt_table5.txt",
            timeout=timeout + 2.0,
        )
        lines = [ln for ln in txt.splitlines() if ln.strip()]
        hdr_idx = -1
        for i, ln in enumerate(lines):
            if ln.startswith("Country\t"):
                hdr_idx = i
                break
        if hdr_idx < 0:
            raise RuntimeError("TIC header not found")
        hdr = [h.strip() for h in lines[hdr_idx].split("\t")]
        dt_now = hdr[1] if len(hdr) > 1 else ""
        dt_1m = hdr[2] if len(hdr) > 2 else ""
        dt_3m = hdr[4] if len(hdr) > 4 else (hdr[-1] if len(hdr) > 1 else "")
        dt_12m = hdr[13] if len(hdr) > 13 else (hdr[-1] if len(hdr) > 1 else "")

        def _fval(parts: list[str], idx: int) -> Optional[float]:
            if idx >= len(parts):
                return None
            raw = parts[idx].strip().replace(",", "")
            if not raw or raw in ("-", "--", "n.a.", "*"):
                return None
            try:
                return float(raw)
            except ValueError:
                return None

        holders: list[dict[str, Any]] = []
        grand_total: Optional[dict[str, Any]] = None
        for ln in lines[hdr_idx + 1 :]:
            parts = ln.split("\t")
            country = parts[0].strip()
            if not country or country.lower().startswith(("note", "of which", "1/", "*")):
                continue
            cur = _fval(parts, 1)
            if cur is None:
                continue
            p1 = _fval(parts, 2)
            p3 = _fval(parts, 4)
            p12 = _fval(parts, 13)
            c1 = round(cur - p1, 1) if p1 is not None else 0.0
            c1_pct = round((c1 / max(p1, 0.1)) * 100.0, 2) if (p1 is not None and p1 > 0) else 0.0
            c3 = round(cur - p3, 1) if p3 is not None else 0.0
            c3_pct = round((c3 / max(p3, 0.1)) * 100.0, 2) if (p3 is not None and p3 > 0) else 0.0
            c12 = round(cur - p12, 1) if p12 is not None else 0.0
            c12_pct = round((c12 / max(p12, 0.1)) * 100.0, 2) if (p12 is not None and p12 > 0) else 0.0
            if c12_pct >= 5.0 or c3_pct >= 3.0:
                act = "ACCUMULATING"
            elif c12_pct <= -5.0 or c3_pct <= -3.0:
                act = "DISTRIBUTING"
            else:
                act = "HOLDING"
            rec = {
                "country": country,
                "cur_b": round(cur, 1),
                "chg_1m_b": c1,
                "chg_1m_pct": c1_pct,
                "chg_3m_b": c3,
                "chg_3m_pct": c3_pct,
                "chg_12m_b": c12,
                "chg_12m_pct": c12_pct,
                "action": act,
            }
            if country.lower().startswith("grand total"):
                grand_total = rec
            else:
                holders.append(rec)

        return {
            "status": "LIVE" if holders else "OFFLINE",
            "source": "US Treasury TIC (slt_table5.txt)",
            "updated_at": ts_now,
            "as_of_month": dt_now,
            "prev_1m_month": dt_1m,
            "prev_3m_month": dt_3m,
            "prev_12m_month": dt_12m,
            "grand_total": grand_total,
            "n_countries": len(holders),
            "holders": holders,
        }

    def _fetch_soma() -> dict[str, Any]:
        rows = (_wf_http_json("https://markets.newyorkfed.org/api/soma/summary.json", timeout=timeout).get("soma") or {}).get("summary") or []
        valid = [r for r in rows if r.get("asOfDate") and r.get("total")]
        valid.sort(key=lambda r: str(r["asOfDate"]))
        if not valid:
            raise RuntimeError("Empty Fed SOMA summary")
        cur = valid[-1]
        p30 = valid[-5] if len(valid) >= 5 else valid[0]
        p1y = valid[-53] if len(valid) >= 53 else valid[0]

        def _bv(row: dict[str, Any], key: str) -> float:
            raw = row.get(key)
            if raw in (None, ""):
                return 0.0
            try:
                return float(raw) / 1e9
            except ValueError:
                return 0.0

        classes = [
            ("notesbonds", "US Treasury Notes & Bonds"),
            ("mbs", "Agency MBS"),
            ("bills", "US Treasury Bills"),
            ("tips", "TIPS Inflation-Protected"),
            ("frn", "Floating Rate Notes (FRN)"),
            ("agencies", "Federal Agencies"),
            ("total", "Total SOMA Portfolio"),
        ]
        out_rows: list[dict[str, Any]] = []
        for k, lbl in classes:
            c_b = _bv(cur, k)
            m_b = _bv(p30, k)
            y_b = _bv(p1y, k)
            d30 = round(c_b - m_b, 1)
            d30_p = round((d30 / max(m_b, 0.1)) * 100.0, 2) if m_b > 0.1 else 0.0
            d1y = round(c_b - y_b, 1)
            d1y_p = round((d1y / max(y_b, 0.1)) * 100.0, 2) if y_b > 0.1 else 0.0
            act = "QE_BUYING" if d30_p >= 1.0 else ("QT_REDUCING" if d30_p <= -1.0 else "FLAT")
            out_rows.append({
                "key": k,
                "label": lbl,
                "cur_b": round(c_b, 1),
                "chg_30d_b": d30,
                "chg_30d_pct": d30_p,
                "chg_1y_b": d1y,
                "chg_1y_pct": d1y_p,
                "action": act,
            })
        return {
            "status": "LIVE",
            "source": "NY Fed SOMA Holdings Summary API",
            "updated_at": ts_now,
            "as_of_date": str(cur["asOfDate"])[:10],
            "prev_30d_date": str(p30["asOfDate"])[:10],
            "prev_1y_date": str(p1y["asOfDate"])[:10],
            "rows": out_rows,
        }

    def _fetch_cftc_disagg() -> dict[str, Any]:
        codes_sql = ",".join(f"'{c[0]}'" for c in _CFTC_DISAGG_COMMODITIES)
        where_q = f"cftc_contract_market_code in ({codes_sql}) AND report_date_as_yyyy_mm_dd >= '2026-06-01'"
        url = (
            "https://publicreporting.cftc.gov/resource/72hh-3qpy.json"
            f"?$where={urllib.parse.quote(where_q)}"
            f"&$order={urllib.parse.quote('report_date_as_yyyy_mm_dd ASC')}"
            "&$limit=1000"
        )
        raw_rows = _wf_http_json(url, timeout=timeout + 3.0)
        by_code: dict[str, list[dict[str, Any]]] = {}
        for r in raw_rows:
            code = str(r.get("cftc_contract_market_code") or "").strip()
            if code:
                by_code.setdefault(code, []).append(r)

        def _grp_stats(series: list[dict[str, Any]], l_key: str, s_key: str) -> dict[str, Any]:
            nets = [float(x.get(l_key) or 0.0) - float(x.get(s_key) or 0.0) for x in series]
            cur_n = nets[-1]
            p1_n = nets[-2] if len(nets) >= 2 else cur_n
            p4_n = nets[-5] if len(nets) >= 5 else nets[0]
            d1 = cur_n - p1_n
            d4 = cur_n - p4_n
            d1_p = round((d1 / max(abs(p1_n), 1.0)) * 100.0, 1)
            d4_p = round((d4 / max(abs(p4_n), 1.0)) * 100.0, 1)
            act = "BUYING" if d4 > 0 and abs(d4_p) >= 2.0 else ("SELLING" if d4 < 0 and abs(d4_p) >= 2.0 else "FLAT")
            return {
                "net_now": int(round(cur_n)),
                "chg_1w": int(round(d1)),
                "chg_1w_pct": d1_p,
                "chg_4w": int(round(d4)),
                "chg_4w_pct": d4_p,
                "action": act,
            }

        items: list[dict[str, Any]] = []
        latest_dt = ""
        for code, lbl, cat in _CFTC_DISAGG_COMMODITIES:
            ser = by_code.get(code) or []
            if not ser:
                continue
            dt_s = str(ser[-1].get("report_date_as_yyyy_mm_dd") or "")[:10]
            if dt_s > latest_dt:
                latest_dt = dt_s
            oi = int(round(float(ser[-1].get("open_interest_all") or 0.0)))
            items.append({
                "code": code,
                "label": lbl,
                "category": cat,
                "report_date": dt_s,
                "open_interest": oi,
                "managed_money": _grp_stats(ser, "m_money_positions_long_all", "m_money_positions_short_all"),
                "swap_dealers": _grp_stats(ser, "swap_positions_long_all", "swap__positions_short_all"),
                "producers": _grp_stats(ser, "prod_merc_positions_long", "prod_merc_positions_short"),
            })
        return {
            "status": "LIVE" if items else "OFFLINE",
            "source": "CFTC Disaggregated Futures (72hh-3qpy)",
            "updated_at": ts_now,
            "report_date": latest_dt,
            "n_commodities": len(items),
            "commodities": items,
        }

    def _fetch_us_gold() -> dict[str, Any]:
        d = _wf_http_json(
            "https://api.fiscaldata.treasury.gov/services/api/fiscal_service/v2/accounting/od/gold_reserve?sort=-record_date&page[size]=25",
            timeout=timeout,
        )
        rows = d.get("data") or []
        if not rows:
            raise RuntimeError("Empty US gold reserve data")
        latest_dt = str(rows[0].get("record_date") or "")[:10]
        by_loc: dict[str, dict[str, Any]] = {}
        tot_oz = 0.0
        tot_book_b = 0.0
        for r in rows:
            if str(r.get("record_date") or "")[:10] != latest_dt:
                continue
            loc = str(r.get("location_desc") or r.get("facility_desc") or "Unknown").strip()
            fac = str(r.get("facility_desc") or "").strip()
            oz = float(r.get("fine_troy_ounce_qty") or 0.0)
            bk = float(r.get("book_value_amt") or 0.0) / 1e9
            tot_oz += oz
            tot_book_b += bk
            ent = by_loc.setdefault(loc, {"location": loc, "facility": fac, "oz": 0.0, "book_b": 0.0})
            ent["oz"] += oz
            ent["book_b"] += bk
        locs = [
            {
                "location": v["location"],
                "facility": v["facility"],
                "fine_oz": round(v["oz"], 0),
                "tonnes": round(v["oz"] / 32150.7466, 1),
                "book_b": round(v["book_b"], 2),
            }
            for v in sorted(by_loc.values(), key=lambda x: -x["oz"])
        ]
        return {
            "status": "LIVE",
            "source": "US Treasury Gold Reserve API",
            "updated_at": ts_now,
            "record_date": latest_dt,
            "total_fine_oz": round(tot_oz, 0),
            "total_tonnes": round(tot_oz / 32150.7466, 1),
            "total_book_b": round(tot_book_b, 2),
            "vaults": locs,
        }

    def _fetch_cg_treasury(coin: str) -> dict[str, Any]:
        d = _wf_http_json(f"https://api.coingecko.com/api/v3/companies/public_treasury/{coin}", timeout=timeout)
        cos = d.get("companies") or []
        top_cos = []
        for c in cos[:15]:
            entry_v = float(c.get("total_entry_value_usd") or 0.0)
            cur_v = float(c.get("total_current_value_usd") or 0.0)
            pnl_p = round(((cur_v / entry_v) - 1.0) * 100.0, 1) if entry_v > 0 else None
            top_cos.append({
                "name": str(c.get("name") or ""),
                "symbol": str(c.get("symbol") or ""),
                "country": str(c.get("country") or ""),
                "holdings": round(float(c.get("total_holdings") or 0.0), 1),
                "entry_m": round(entry_v / 1e6, 1) if entry_v > 0 else None,
                "current_m": round(cur_v / 1e6, 1) if cur_v > 0 else None,
                "pnl_pct": pnl_p,
                "pct_of_supply": round(float(c.get("percentage_of_total_supply") or 0.0), 3),
            })
        return {
            "status": "LIVE",
            "source": f"CoinGecko Public Treasuries ({coin.upper()})",
            "updated_at": ts_now,
            "coin": coin,
            "total_holdings": round(float(d.get("total_holdings") or 0.0), 1),
            "total_value_b": round(float(d.get("total_value_usd") or 0.0) / 1e9, 2),
            "mcap_dominance_pct": round(float(d.get("market_cap_dominance") or 0.0), 2),
            "n_companies": len(cos),
            "companies": top_cos,
        }

    with ThreadPoolExecutor(max_workers=6) as pool:
        f_tic = pool.submit(_fetch_tic)
        f_soma = pool.submit(_fetch_soma)
        f_dis = pool.submit(_fetch_cftc_disagg)
        f_gold = pool.submit(_fetch_us_gold)
        f_btc = pool.submit(_fetch_cg_treasury, "bitcoin")
        f_eth = pool.submit(_fetch_cg_treasury, "ethereum")

        def _safe(fut: Any, label: str) -> dict[str, Any]:
            try:
                return fut.result(timeout=timeout + 8.0)
            except Exception as exc:
                return {"status": "OFFLINE", "source": label, "error": str(exc)[:140], "updated_at": ts_now}

        return {
            "updated_at": ts_now,
            "tic_bonds": _safe(f_tic, "US Treasury TIC"),
            "fed_soma": _safe(f_soma, "NY Fed SOMA"),
            "cftc_disagg": _safe(f_dis, "CFTC Disaggregated"),
            "us_gold": _safe(f_gold, "US Treasury Gold"),
            "crypto_treasuries": {
                "bitcoin": _safe(f_btc, "CoinGecko BTC"),
                "ethereum": _safe(f_eth, "CoinGecko ETH"),
            },
        }


def merge_whale_flows_live_pure(base_snap: dict[str, Any], fast_live: dict[str, Any]) -> dict[str, Any]:
    """Merge refreshed Bonds/Commodities/Crypto fast feeds into cached 13F whale snapshot."""
    merged = dict(base_snap or {})
    merged["fast_updated_at"] = fast_live.get("updated_at")
    for k in ("tic_bonds", "fed_soma", "cftc_disagg", "us_gold"):
        if (fast_live.get(k) or {}).get("status") == "LIVE":
            merged[k] = fast_live[k]
    ct_base = dict(merged.get("crypto_treasuries") or {})
    ct_live = fast_live.get("crypto_treasuries") or {}
    for coin in ("bitcoin", "ethereum"):
        if (ct_live.get(coin) or {}).get("status") == "LIVE":
            ct_base[coin] = ct_live[coin]
    merged["crypto_treasuries"] = ct_base
    merged["refreshed_live"] = True
    return merged


# ==============================================================================
# System 16: Frontier Quant Lab (Pure-Stdlib Engine, Live Feeds & Consensus)
# ==============================================================================
# Verified zero-API-key free feeds from Phase 1 empirical audit (#6):
#   1. CBOE Cross-Asset Implied Vol & Correlation Suite (13 CSV indices)
#   2. US Treasury Par + TIPS Real Yield Curves (Breakeven Inflation)
#   3. OFR Financial Stress Index + STFM Repo Monitor
#   4. Multi-Venue Crypto Basis, Perp DEX & Asia Premium Stack
#   5. NY Fed Primary Dealer FR 2004 (UST Inventory + Fails-to-Deliver)

_FQ_CBOE_SYMBOLS: tuple[str, ...] = (
    "VIX9D", "VIX", "VIX3M", "VIX6M", "VIX1Y",
    "VVIX", "SKEW", "COR1M", "OVX", "GVZ", "VXN", "RVX", "VIX1D",
)

CONSENSUS_WEIGHTS: dict[str, float] = {
    "macro_vix": 0.15,
    "ai_desk": 0.20,
    "medsoopa": 0.15,
    "global_intel": 0.15,
    "whale_flows": 0.15,
    "frontier_quant": 0.20,
}


def sanitize_finite_json_pure(obj: Any) -> Any:
    """Recursively replace NaN/Inf floats with None without losing valid float precision."""
    if obj is None or isinstance(obj, (bool, int, str)):
        return obj
    if isinstance(obj, float):
        return obj if math.isfinite(obj) else None
    if isinstance(obj, dict):
        return {str(k): sanitize_finite_json_pure(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [sanitize_finite_json_pure(v) for v in obj]
    return obj


def _fq_clamp(val: Any, lo: float, hi: float, default: float) -> float:
    try:
        x = float(val)
        if not math.isfinite(x):
            return default
        return lo if x < lo else (hi if x > hi else x)
    except Exception:
        return default


def _fq_safe_float(val: Any, default: Optional[float] = None) -> Optional[float]:
    if val is None:
        return default
    try:
        s = str(val).strip().replace(",", "").replace("$", "").replace("%", "")
        if not s or s.lower() in ("n/a", "na", "null", "none", "nan", ".", "-"):
            return default
        x = float(s)
        return x if math.isfinite(x) else default
    except Exception:
        return default


def _fq_mean(xs: list[float]) -> float:
    return sum(xs) / len(xs) if xs else 0.0


def _fq_var(xs: list[float], ddof: int = 1) -> float:
    n = len(xs)
    if n <= ddof:
        return 0.0
    m = sum(xs) / n
    return sum((v - m) ** 2 for v in xs) / (n - ddof)


def _fq_corr(xs: list[float], ys: list[float]) -> float:
    n = min(len(xs), len(ys))
    if n < 3:
        return 0.0
    mx = sum(xs[:n]) / n
    my = sum(ys[:n]) / n
    sxy = 0.0
    sxx = 0.0
    syy = 0.0
    for i in range(n):
        dx = xs[i] - mx
        dy = ys[i] - my
        sxy += dx * dy
        sxx += dx * dx
        syy += dy * dy
    denom = math.sqrt(sxx * syy)
    if denom <= 1e-18 or not math.isfinite(denom):
        return 0.0
    r = sxy / denom
    return max(-1.0, min(1.0, r)) if math.isfinite(r) else 0.0


def _fq_quantile_sorted(sorted_xs: list[float], q: float) -> float:
    n = len(sorted_xs)
    if n == 0:
        return 0.0
    qc = 0.0 if q < 0.0 else (1.0 if q > 1.0 else q)
    pos = qc * (n - 1)
    lo = int(math.floor(pos))
    hi = min(n - 1, lo + 1)
    frac = pos - lo
    return sorted_xs[lo] * (1.0 - frac) + sorted_xs[hi] * frac


def _fq_norm_ppf(p: float) -> float:
    """Acklam rational approximation to standard normal inverse CDF."""
    p = max(1e-9, min(1.0 - 1e-9, float(p)))
    a = (-3.969683028665376e01, 2.209460984245205e02, -2.759285104469687e02,
         1.383577518672690e02, -3.066479806614716e01, 2.506628277459239e00)
    b = (-5.447609879822406e01, 1.615858368580409e02, -1.556989798598866e02,
         6.680131188771972e01, -1.328068155288572e01)
    c = (-7.784894002430293e-03, -3.223964580411365e-01, -2.400758277161838e00,
         -2.549732539343734e00, 4.374664141464968e00, 2.938163982698783e00)
    d = (7.784695709041462e-03, 3.224671290700398e-01, 2.445134137142996e00,
         3.754408661907416e00)
    p_low = 0.02425
    p_high = 1.0 - p_low
    if p < p_low:
        q = math.sqrt(-2.0 * math.log(p))
        return (((((c[0]*q+c[1])*q+c[2])*q+c[3])*q+c[4])*q+c[5]) / ((((d[0]*q+d[1])*q+d[2])*q+d[3])*q+1.0)
    if p <= p_high:
        q = p - 0.5
        r = q * q
        return (((((a[0]*r+a[1])*r+a[2])*r+a[3])*r+a[4])*r+a[5])*q / (((((b[0]*r+b[1])*r+b[2])*r+b[3])*r+b[4])*r+1.0)
    q = math.sqrt(-2.0 * math.log(1.0 - p))
    return -(((((c[0]*q+c[1])*q+c[2])*q+c[3])*q+c[4])*q+c[5]) / ((((d[0]*q+d[1])*q+d[2])*q+d[3])*q+1.0)


def _fq_mat_inv(mat: list[list[float]]) -> list[list[float]]:
    """Pure-Python Gauss-Jordan matrix inversion with partial pivoting."""
    n = len(mat)
    aug = [list(mat[i]) + [1.0 if i == j else 0.0 for j in range(n)] for i in range(n)]
    for col in range(n):
        piv = col
        best = abs(aug[col][col])
        for r in range(col + 1, n):
            av = abs(aug[r][col])
            if av > best:
                best = av
                piv = r
        if best <= 1e-18:
            raise ValueError("Singular matrix in Gauss-Jordan inversion")
        if piv != col:
            aug[col], aug[piv] = aug[piv], aug[col]
        diag = aug[col][col]
        inv_d = 1.0 / diag
        row_c = aug[col]
        for j in range(2 * n):
            row_c[j] *= inv_d
        for r in range(n):
            if r == col:
                continue
            factor = aug[r][col]
            if factor == 0.0:
                continue
            row_r = aug[r]
            for j in range(col, 2 * n):
                row_r[j] -= factor * row_c[j]
    return [row[n:] for row in aug]


def _fq_adf_from_normal_eq(
    m: int,
    sy: float,
    sd1: float,
    sdy: float,
    syy: float,
    sd1d1: float,
    syd1: float,
    sydy: float,
    sd1dy: float,
    sdydy: float,
) -> Optional[float]:
    """Compute ADF beta t-stat for dy_t = a + b*y_{t-1} + psi*dy_{t-1} + e_t in O(1)."""
    if m < 8:
        return None
    xtx = [
        [float(m), sy, sd1],
        [sy, syy, syd1],
        [sd1, syd1, sd1d1],
    ]
    xty = [sdy, sydy, sd1dy]
    try:
        inv_xtx = _fq_mat_inv(xtx)
    except ValueError:
        return None
    beta = [sum(inv_xtx[i][j] * xty[j] for j in range(3)) for i in range(3)]
    rss = sdydy - (beta[0] * xty[0] + beta[1] * xty[1] + beta[2] * xty[2])
    if rss <= 1e-18 or not math.isfinite(rss):
        return None
    s2 = rss / max(1, m - 3)
    var_b = s2 * inv_xtx[1][1]
    if var_b <= 1e-24 or not math.isfinite(var_b):
        return None
    t_stat = beta[1] / math.sqrt(var_b)
    return t_stat if math.isfinite(t_stat) else None


def _fq_adf_tstat(series: list[float]) -> Optional[float]:
    """Pure-Python 1-lag ADF t-statistic with intercept."""
    n = len(series)
    if n < 12:
        return None
    m = 0
    sy = sd1 = sdy = syy = sd1d1 = syd1 = sydy = sd1dy = sdydy = 0.0
    for t in range(2, n):
        yl = series[t - 1]
        d1 = series[t - 1] - series[t - 2]
        dy = series[t] - series[t - 1]
        if not (math.isfinite(yl) and math.isfinite(d1) and math.isfinite(dy)):
            continue
        m += 1
        sy += yl
        sd1 += d1
        sdy += dy
        syy += yl * yl
        sd1d1 += d1 * d1
        syd1 += yl * d1
        sydy += yl * dy
        sd1dy += d1 * dy
        sdydy += dy * dy
    return _fq_adf_from_normal_eq(m, sy, sd1, sdy, syy, sd1d1, syd1, sydy, sd1dy, sdydy)


def _fq_downsample_indices(n: int, max_pts: int = 180) -> list[int]:
    if n <= max_pts:
        return list(range(n))
    step = (n - 1) / float(max_pts - 1)
    idxs = sorted({int(round(i * step)) for i in range(max_pts - 1)} | {n - 1})
    return idxs


def _fq_kupiec_pof(n: int, x: int, p0: float) -> tuple[float, float]:
    """Return (LR_pof, p_value) for Kupiec Proportion-of-Failures test."""
    if n <= 0 or p0 <= 0.0 or p0 >= 1.0:
        return 0.0, 1.0
    p_hat = x / float(n)
    if x == 0:
        lr = -2.0 * (n * math.log(1.0 - p0))
    elif x == n:
        lr = -2.0 * (n * math.log(p0))
    else:
        lr = -2.0 * (
            x * math.log(p0 / p_hat) + (n - x) * math.log((1.0 - p0) / (1.0 - p_hat))
        )
    lr = max(0.0, lr) if math.isfinite(lr) else 0.0
    p_val = math.erfc(math.sqrt(lr / 2.0))
    return lr, max(0.0, min(1.0, p_val))


def simulate_aci_conformal_pure(
    dates: list[str],
    returns: list[float],
    asset_label: str = "SPY",
    alpha: float = 0.05,
    gamma: float = 0.005,
    window: int = 250,
    lam: float = 0.94,
) -> dict[str, Any]:
    """Adaptive Conformal Inference (Gibbs & Candes 2021) vs Gaussian EWMA bands (pure stdlib)."""
    import bisect

    alpha = _fq_clamp(alpha, 0.01, 0.20, 0.05)
    gamma = _fq_clamp(gamma, 0.002, 0.05, 0.005)
    window = int(_fq_clamp(window, 100, 500, 250))
    lam = _fq_clamp(lam, 0.85, 0.99, 0.94)

    pairs = [
        (str(dates[i]), float(returns[i]))
        for i in range(min(len(dates), len(returns)))
        if returns[i] is not None and math.isfinite(float(returns[i]))
    ]
    n = len(pairs)
    if n < window + 30:
        window = max(60, min(window, n - 30))
    if n < 80:
        raise ValueError(f"Insufficient return observations for ACI ({n})")

    ds = [p[0] for p in pairs]
    rs = [p[1] for p in pairs]

    init_k = min(60, n)
    init_var = max(_fq_var(rs[:init_k], ddof=1), 1e-10)
    sigmas: list[float] = [math.sqrt(init_var)]
    scores: list[float] = [abs(rs[0]) / max(sigmas[0], 1e-6)]
    var_t = init_var
    for t in range(1, n):
        var_t = lam * var_t + (1.0 - lam) * (rs[t - 1] ** 2)
        sig = max(math.sqrt(max(var_t, 1e-12)), 1e-6)
        sigmas.append(sig)
        scores.append(abs(rs[t]) / sig)

    z_gauss = _fq_norm_ppf(1.0 - alpha / 2.0)
    alpha_t = alpha

    win_deque = list(scores[:window])
    win_sorted = sorted(win_deque)

    oos_dates: list[str] = []
    aci_bands_pct: list[float] = []
    gauss_bands_pct: list[float] = []
    abs_rets_pct: list[float] = []
    alpha_series: list[float] = []

    aci_hits = 0
    gauss_hits = 0
    covid_n = covid_aci = covid_g = 0
    bear22_n = bear22_aci = bear22_g = 0
    sum_aci_w = 0.0
    sum_g_w = 0.0

    for t in range(window, n):
        q_level = max(0.0, min(1.0, 1.0 - alpha_t))
        q_hat = _fq_quantile_sorted(win_sorted, q_level)
        sig = sigmas[t]
        aci_hw = q_hat * sig
        g_hw = z_gauss * sig
        abs_r = abs(rs[t])

        aci_err = 1.0 if abs_r > aci_hw else 0.0
        g_err = 1.0 if abs_r > g_hw else 0.0
        if aci_err == 0.0:
            aci_hits += 1
        if g_err == 0.0:
            gauss_hits += 1

        d_str = ds[t]
        if "2020-02-15" <= d_str <= "2020-05-15":
            covid_n += 1
            covid_aci += int(aci_err == 0.0)
            covid_g += int(g_err == 0.0)
        elif "2022-01-01" <= d_str <= "2022-12-31":
            bear22_n += 1
            bear22_aci += int(aci_err == 0.0)
            bear22_g += int(g_err == 0.0)

        sum_aci_w += aci_hw
        sum_g_w += g_hw

        oos_dates.append(d_str)
        aci_bands_pct.append(round(aci_hw * 100.0, 3))
        gauss_bands_pct.append(round(g_hw * 100.0, 3))
        abs_rets_pct.append(round(abs_r * 100.0, 3))
        alpha_series.append(round(alpha_t, 5))

        alpha_t = alpha_t + gamma * (alpha - aci_err)

        # Update rolling sorted window in O(log W + W shift)
        old_s = win_deque.pop(0)
        old_pos = bisect.bisect_left(win_sorted, old_s)
        win_sorted.pop(old_pos)
        new_s = scores[t]
        win_deque.append(new_s)
        bisect.insort(win_sorted, new_s)

    oos_n = n - window
    aci_miss = oos_n - aci_hits
    gauss_miss = oos_n - gauss_hits
    aci_lr, aci_p = _fq_kupiec_pof(oos_n, aci_miss, alpha)
    g_lr, g_p = _fq_kupiec_pof(oos_n, gauss_miss, alpha)

    next_var = lam * var_t + (1.0 - lam) * (rs[-1] ** 2)
    next_sig = max(math.sqrt(max(next_var, 1e-12)), 1e-6)
    next_q_level = max(0.0, min(1.0, 1.0 - alpha_t))
    next_q = _fq_quantile_sorted(win_sorted, next_q_level)
    next_aci_band_pct = next_q * next_sig * 100.0
    next_gauss_band_pct = z_gauss * next_sig * 100.0

    idxs = _fq_downsample_indices(oos_n, max_pts=200)
    return {
        "calc_type": "aci",
        "asset": str(asset_label).upper(),
        "nominal_coverage_pct": round((1.0 - alpha) * 100.0, 2),
        "alpha": round(alpha, 4),
        "gamma": round(gamma, 4),
        "window": window,
        "lam": round(lam, 3),
        "oos_days": oos_n,
        "start_date": oos_dates[0],
        "end_date": oos_dates[-1],
        "aci_coverage_pct": round(aci_hits / oos_n * 100.0, 2),
        "gauss_coverage_pct": round(gauss_hits / oos_n * 100.0, 2),
        "aci_kupiec_lr": round(aci_lr, 3),
        "aci_kupiec_p": round(aci_p, 4),
        "aci_pass": bool(aci_p >= 0.05),
        "gauss_kupiec_lr": round(g_lr, 3),
        "gauss_kupiec_p": round(g_p, 4),
        "gauss_pass": bool(g_p >= 0.05),
        "avg_aci_band_pct": round(sum_aci_w / oos_n * 100.0, 3),
        "avg_gauss_band_pct": round(sum_g_w / oos_n * 100.0, 3),
        "covid_2020_aci_pct": round(covid_aci / covid_n * 100.0, 1) if covid_n > 0 else None,
        "covid_2020_gauss_pct": round(covid_g / covid_n * 100.0, 1) if covid_n > 0 else None,
        "bear_2022_aci_pct": round(bear22_aci / bear22_n * 100.0, 1) if bear22_n > 0 else None,
        "bear_2022_gauss_pct": round(bear22_g / bear22_n * 100.0, 1) if bear22_n > 0 else None,
        "next_day_alpha_t": round(alpha_t, 5),
        "next_day_sigma_pct": round(next_sig * 100.0, 3),
        "next_day_q": round(next_q, 3),
        "next_day_band_pct": round(next_aci_band_pct, 3),
        "next_day_gauss_band_pct": round(next_gauss_band_pct, 3),
        "next_day_width_ratio": round(next_aci_band_pct / max(next_gauss_band_pct, 1e-6), 3),
        "series": {
            "dates": [oos_dates[i] for i in idxs],
            "aci_band_pct": [aci_bands_pct[i] for i in idxs],
            "gauss_band_pct": [gauss_bands_pct[i] for i in idxs],
            "abs_ret_pct": [abs_rets_pct[i] for i in idxs],
            "alpha_t": [alpha_series[i] for i in idxs],
        },
    }


def compute_psy_bsadf_pure(
    dates: list[str],
    prices: list[float],
    asset_label: str = "SPY",
    min_w: int = 26,
    max_w: int = 104,
    step: int = 4,
    cv: float = 0.584,
) -> dict[str, Any]:
    """PSY (2015/2020) recursive right-tailed BSADF/GSADF using O(1) prefix-sum OLS."""
    min_w = int(_fq_clamp(min_w, 16, 60, 26))
    max_w = int(_fq_clamp(max_w, max(min_w + 8, 32), 140, 104))
    step = int(_fq_clamp(step, 1, 12, 4))
    cv = _fq_clamp(cv, 0.10, 3.00, 0.584)

    pairs = [
        (str(dates[i]), float(prices[i]))
        for i in range(min(len(dates), len(prices)))
        if prices[i] is not None and math.isfinite(float(prices[i])) and float(prices[i]) > 0.0
    ]
    n = len(pairs)
    if n < min_w + 16:
        raise ValueError(f"Insufficient positive price bars for BSADF ({n})")

    ds = [p[0] for p in pairs]
    ps = [p[1] for p in pairs]
    ys = [math.log(p) for p in ps]

    # Build prefix sums aligned to index t >= 2 (each k in 0..m_tot-1 represents t=k+2)
    m_tot = n - 2
    p_y = [0.0] * (m_tot + 1)
    p_d1 = [0.0] * (m_tot + 1)
    p_dy = [0.0] * (m_tot + 1)
    p_yy = [0.0] * (m_tot + 1)
    p_d1d1 = [0.0] * (m_tot + 1)
    p_yd1 = [0.0] * (m_tot + 1)
    p_ydy = [0.0] * (m_tot + 1)
    p_d1dy = [0.0] * (m_tot + 1)
    p_dydy = [0.0] * (m_tot + 1)
    for k in range(m_tot):
        t = k + 2
        yl = ys[t - 1]
        d1 = ys[t - 1] - ys[t - 2]
        dy = ys[t] - ys[t - 1]
        p_y[k + 1] = p_y[k] + yl
        p_d1[k + 1] = p_d1[k] + d1
        p_dy[k + 1] = p_dy[k] + dy
        p_yy[k + 1] = p_yy[k] + yl * yl
        p_d1d1[k + 1] = p_d1d1[k] + d1 * d1
        p_yd1[k + 1] = p_yd1[k] + yl * d1
        p_ydy[k + 1] = p_ydy[k] + yl * dy
        p_d1dy[k + 1] = p_d1dy[k] + d1 * dy
        p_dydy[k + 1] = p_dydy[k] + dy * dy

    # Precompute 26-bar SMA
    p_px = [0.0] * (n + 1)
    for i in range(n):
        p_px[i + 1] = p_px[i] + ps[i]

    start_t = min(n - 1, min_w + 2)
    eval_idxs = list(range(start_t, n, step))
    if not eval_idxs or eval_idxs[-1] != n - 1:
        eval_idxs.append(n - 1)

    out_dates: list[str] = []
    out_prices: list[float] = []
    out_bsadf: list[float] = []
    out_ma26: list[float] = []
    out_regimes: list[str] = []

    gsadf = -999.0
    peak_date = ds[start_t]
    peak_bsadf = -999.0
    recent_bubble_bars: list[int] = []
    episodes = 0
    prev_explosive = False

    for t in eval_idxs:
        hi_k = t - 1  # exclusive index into prefix arrays (covers t=2..t)
        hi_w = min(max_w, t - 2)
        ws = list(range(min_w, hi_w + 1, step))
        if hi_w >= min_w and (not ws or ws[-1] != hi_w):
            ws.append(hi_w)
        best_t = -999.0
        for w in ws:
            lo_k = max(0, hi_k - w)
            m = hi_k - lo_k
            if m < 10:
                continue
            ts_val = _fq_adf_from_normal_eq(
                m,
                p_y[hi_k] - p_y[lo_k],
                p_d1[hi_k] - p_d1[lo_k],
                p_dy[hi_k] - p_dy[lo_k],
                p_yy[hi_k] - p_yy[lo_k],
                p_d1d1[hi_k] - p_d1d1[lo_k],
                p_yd1[hi_k] - p_yd1[lo_k],
                p_ydy[hi_k] - p_ydy[lo_k],
                p_d1dy[hi_k] - p_d1dy[lo_k],
                p_dydy[hi_k] - p_dydy[lo_k],
            )
            if ts_val is not None and ts_val > best_t:
                best_t = ts_val
        if best_t <= -900.0:
            best_t = 0.0

        w26_lo = max(0, t - 25)
        ma26 = (p_px[t + 1] - p_px[w26_lo]) / float(t + 1 - w26_lo)
        mom4 = (ps[t] / ps[max(0, t - 4)] - 1.0) if ps[max(0, t - 4)] > 0 else 0.0

        is_exp = best_t > cv
        if is_exp and not prev_explosive:
            episodes += 1
        prev_explosive = is_exp

        if is_exp and ps[t] >= ma26:
            reg = "EXPLOSIVE_BUBBLE"
            recent_bubble_bars.append(t)
        elif is_exp and ps[t] < ma26:
            reg = "EXPLOSIVE_CRASH"
        else:
            had_recent = any(0 < (t - tb) <= 12 for tb in recent_bubble_bars[-5:])
            reg = "BUBBLE_EXHAUSTION" if (had_recent and mom4 < 0.0) else "NORMAL"

        if best_t > gsadf:
            gsadf = best_t
        if best_t > peak_bsadf:
            peak_bsadf = best_t
            peak_date = ds[t]

        out_dates.append(ds[t])
        out_prices.append(round(ps[t], 4 if ps[t] < 20 else 2))
        out_bsadf.append(round(best_t, 3))
        out_ma26.append(round(ma26, 4 if ma26 < 20 else 2))
        out_regimes.append(reg)

    keep = _fq_downsample_indices(len(out_dates), max_pts=220)
    return {
        "calc_type": "bsadf",
        "asset": str(asset_label).upper(),
        "min_w": min_w,
        "max_w": max_w,
        "step": step,
        "cv": round(cv, 3),
        "cv_90": 0.238,
        "cv_95": 0.584,
        "cv_99": 1.207,
        "n_bars": n,
        "gsadf": round(gsadf if gsadf > -900.0 else 0.0, 3),
        "latest_bsadf": out_bsadf[-1],
        "latest_date": out_dates[-1],
        "latest_price": out_prices[-1],
        "regime": out_regimes[-1],
        "peak_date": peak_date,
        "bubble_episodes_count": episodes,
        "exceeds_95": bool(out_bsadf[-1] > 0.584),
        "exceeds_99": bool(out_bsadf[-1] > 1.207),
        "series": {
            "dates": [out_dates[i] for i in keep],
            "prices": [out_prices[i] for i in keep],
            "bsadf": [out_bsadf[i] for i in keep],
            "ma26": [out_ma26[i] for i in keep],
            "regimes": [out_regimes[i] for i in keep],
        },
    }


def compute_turbulence_cs_pure(
    dates: list[str],
    returns_matrix: Any,
    asset_names: Optional[list[str]] = None,
    cov_window: int = 252,
    ridge: float = 0.01,
) -> dict[str, Any]:
    """Kritzman-Li (2010) Mahalanobis Turbulence & Kinlaw-Turkington (2013) Correlation Surprise.

    Accepts `returns_matrix` either as dict `{asset: [rets]}` or 2D list `rows[t][j]`.
    Pure Python Gauss-Jordan matrix inversion (zero numpy/scipy).
    """
    cov_window = int(_fq_clamp(cov_window, 60, 504, 252))
    ridge = _fq_clamp(ridge, 0.0, 0.25, 0.01)

    if isinstance(returns_matrix, dict):
        names = list(asset_names) if asset_names else list(returns_matrix.keys())
        t_len = min(len(dates), *(len(returns_matrix[k]) for k in names))
        rows = [[_fq_clamp(returns_matrix[k][t], -0.99, 5.0, 0.0) for k in names] for t in range(t_len)]
    else:
        rows = [[_fq_clamp(v, -0.99, 5.0, 0.0) for v in r] for r in returns_matrix]
        t_len = min(len(dates), len(rows))
        rows = rows[:t_len]
        dim = len(rows[0]) if rows else 0
        names = list(asset_names) if asset_names else [f"A{i}" for i in range(dim)]

    n_assets = len(names)
    if t_len <= cov_window or n_assets < 2:
        raise ValueError(f"Insufficient observations for Turbulence (T={t_len}, W={cov_window}, N={n_assets})")

    ft_vals: list[float] = []
    ms_vals: list[float] = []
    cs_vals: list[float] = []
    out_dates: list[str] = []

    for t in range(cov_window, t_len):
        win = rows[t - cov_window : t]
        mu = [sum(win[k][j] for k in range(cov_window)) / cov_window for j in range(n_assets)]
        cov = [[0.0] * n_assets for _ in range(n_assets)]
        denom = float(cov_window - 1)
        for k in range(cov_window):
            rk = win[k]
            dvec = [rk[j] - mu[j] for j in range(n_assets)]
            for i in range(n_assets):
                di = dvec[i]
                ci = cov[i]
                for j in range(i, n_assets):
                    ci[j] += di * dvec[j]
        for i in range(n_assets):
            for j in range(i, n_assets):
                val = cov[i][j] / denom
                cov[i][j] = val
                cov[j][i] = val
        reg = [[0.0] * n_assets for _ in range(n_assets)]
        diag_v = [0.0] * n_assets
        for i in range(n_assets):
            diag_v[i] = max(cov[i][i], 1e-10)
            for j in range(n_assets):
                if i == j:
                    reg[i][j] = cov[i][j] + 1e-10
                else:
                    reg[i][j] = (1.0 - ridge) * cov[i][j]
        inv_reg = _fq_mat_inv(reg)
        diff = [rows[t][j] - mu[j] for j in range(n_assets)]
        quad = 0.0
        ms_sum = 0.0
        for i in range(n_assets):
            di = diff[i]
            ms_sum += (di * di) / diag_v[i]
            row_inv = inv_reg[i]
            quad += di * sum(row_inv[j] * diff[j] for j in range(n_assets))
        ft = max(0.0, quad / n_assets)
        ms = max(1e-10, ms_sum / n_assets)
        cs = ft / ms
        ft_vals.append(ft)
        ms_vals.append(ms)
        cs_vals.append(cs)
        out_dates.append(str(dates[t]))

    ft5_vals: list[float] = []
    cs5_vals: list[float] = []
    for i in range(len(ft_vals)):
        lo = max(0, i - 4)
        k = float(i - lo + 1)
        ft5_vals.append(sum(ft_vals[lo : i + 1]) / k)
        cs5_vals.append(sum(cs_vals[lo : i + 1]) / k)

    latest_ft5 = ft5_vals[-1]
    latest_cs5 = cs5_vals[-1]
    ft5_pct = sum(1 for v in ft5_vals if v <= latest_ft5) / float(len(ft5_vals)) * 100.0
    if ft5_pct > 80.0 and latest_cs5 <= 1.0:
        regime = "TURB_SYNC_PANIC"
    elif ft5_pct > 80.0 and latest_cs5 > 1.0:
        regime = "TURB_IDIO_SHOCK"
    elif latest_cs5 > 1.2:
        regime = "QUIET_DECOUPLED"
    else:
        regime = "QUIET_NORMAL"

    idxs = _fq_downsample_indices(len(out_dates), max_pts=200)
    return {
        "assets": names,
        "cov_window": cov_window,
        "ridge": ridge,
        "n_obs": len(out_dates),
        "latest_date": out_dates[-1],
        "latest_ft": round(ft_vals[-1], 4),
        "latest_ms": round(ms_vals[-1], 4),
        "latest_cs": round(cs_vals[-1], 4),
        "latest_ft5": round(latest_ft5, 4),
        "latest_cs5": round(latest_cs5, 4),
        "ft5_pct": round(ft5_pct, 1),
        "regime": regime,
        "series": {
            "dates": [out_dates[i] for i in idxs],
            "ft": [round(ft_vals[i], 4) for i in idxs],
            "ft5": [round(ft5_vals[i], 4) for i in idxs],
            "cs5": [round(cs5_vals[i], 4) for i in idxs],
        },
    }


def _fq_ac_phi(kappa: float, horizon: float, t_j: float) -> tuple[float, bool]:
    """Overflow-safe Almgren-Chriss remaining inventory fraction phi(kappa, T, t_j)."""
    u = kappa * horizon
    if u < 1e-4:
        return max(0.0, min(1.0, 1.0 - t_j / max(horizon, 1e-9))), False
    if u >= 30.0:
        # Overflow-safe form: exp(-k*t) * (1 - exp(-2*k*(T-t))) / (1 - exp(-2*k*T))
        term_t = math.exp(-kappa * t_j) if kappa * t_j < 700.0 else 0.0
        rem = 2.0 * kappa * (horizon - t_j)
        num = 1.0 - (math.exp(-rem) if rem < 700.0 else 0.0)
        den = 1.0 - (math.exp(-2.0 * u) if 2.0 * u < 700.0 else 0.0)
        phi = term_t * (num / max(den, 1e-18))
        return max(0.0, min(1.0, phi)), True
    return max(0.0, min(1.0, math.sinh(kappa * (horizon - t_j)) / math.sinh(u))), False


def _fq_ac_point(
    order_usd: float,
    adv_usd: float,
    horizon_days: float,
    n_slices: int,
    kappa_t: float,
    spread_bps: float,
    daily_vol_pct: float,
    eta_coef: float,
    gamma_coef: float,
) -> dict[str, Any]:
    sigma = daily_vol_pct / 100.0
    s = spread_bps / 10000.0
    gamma_p = gamma_coef * sigma / adv_usd
    eta_t = eta_coef * sigma / adv_usd
    tau = horizon_days / float(n_slices)
    kappa = kappa_t / max(horizon_days, 1e-9)

    xs: list[float] = []
    overflow_safe = False
    for j in range(n_slices + 1):
        phi, used_safe = _fq_ac_phi(kappa, horizon_days, j * tau)
        if used_safe:
            overflow_safe = True
        xs.append(order_usd * phi)
    xs[0] = order_usd
    xs[-1] = 0.0

    trades = [max(0.0, xs[k - 1] - xs[k]) for k in range(1, n_slices + 1)]
    half_spread = 0.5 * s
    perm_imp = 0.5 * gamma_p * order_usd
    temp_imp = (eta_t / max(tau * order_usd, 1e-12)) * sum(nk * nk for nk in trades)
    total_is = half_spread + perm_imp + temp_imp
    risk = (sigma / max(order_usd, 1e-12)) * math.sqrt(tau * sum(xj * xj for xj in xs[1:]))
    return {
        "half_spread_bps": half_spread * 10000.0,
        "perm_impact_bps": perm_imp * 10000.0,
        "temp_impact_bps": temp_imp * 10000.0,
        "total_is_bps": total_is * 10000.0,
        "total_is_usd": total_is * order_usd,
        "timing_risk_bps": risk * 10000.0,
        "timing_risk_usd": risk * order_usd,
        "xs": xs,
        "trades": trades,
        "tau": tau,
        "overflow_safe_branch": overflow_safe,
    }


def simulate_almgren_chriss_pure(
    instrument: str = "US500",
    order_usd: float = 1_000_000.0,
    adv_usd: float = 500_000_000.0,
    horizon_days: float = 1.0,
    n_slices: int = 10,
    kappa_t: float = 2.5,
    spread_bps: float = 2.0,
    daily_vol_pct: float = 1.0,
    eta_coef: float = 0.142,
    gamma_coef: float = 0.314,
) -> dict[str, Any]:
    """Almgren-Chriss (2000/2001) optimal execution trajectory with overflow-safe kappa*T >= 30 guard."""
    order_usd = _fq_clamp(order_usd, 1_000.0, 1e10, 1_000_000.0)
    adv_usd = _fq_clamp(adv_usd, 1e5, 1e12, 500_000_000.0)
    horizon_days = _fq_clamp(horizon_days, 0.05, 30.0, 1.0)
    n_slices = int(_fq_clamp(n_slices, 2, 50, 10))
    kappa_t = _fq_clamp(kappa_t, 0.01, 100.0, 2.5)
    spread_bps = _fq_clamp(spread_bps, 0.0, 200.0, 2.0)
    daily_vol_pct = _fq_clamp(daily_vol_pct, 0.05, 20.0, 1.0)
    eta_coef = _fq_clamp(eta_coef, 0.01, 2.0, 0.142)
    gamma_coef = _fq_clamp(gamma_coef, 0.01, 2.0, 0.314)

    cur = _fq_ac_point(order_usd, adv_usd, horizon_days, n_slices, kappa_t, spread_bps, daily_vol_pct, eta_coef, gamma_coef)
    twap = _fq_ac_point(order_usd, adv_usd, horizon_days, n_slices, 1e-6, spread_bps, daily_vol_pct, eta_coef, gamma_coef)

    grid = (0.05, 0.25, 0.5, 1.0, 1.5, 2.0, 3.0, 4.5, 6.0, 10.0, 15.0, 30.0, 50.0)
    frontier = []
    for kt in grid:
        pt = _fq_ac_point(order_usd, adv_usd, horizon_days, n_slices, kt, spread_bps, daily_vol_pct, eta_coef, gamma_coef)
        frontier.append({
            "kappa_t": kt,
            "is_bps": round(pt["total_is_bps"], 3),
            "risk_bps": round(pt["timing_risk_bps"], 3),
            "is_usd": round(pt["total_is_usd"], 2),
            "risk_usd": round(pt["timing_risk_usd"], 2),
        })

    schedule = []
    cum_exec = 0.0
    tau = cur["tau"]
    for k in range(n_slices):
        tr = cur["trades"][k]
        cum_exec += tr
        schedule.append({
            "slice": k + 1,
            "t_days": round((k + 1) * tau, 3),
            "trade_usd": round(tr, 2),
            "trade_pct": round(tr / order_usd * 100.0, 2),
            "remaining_pct": round(cur["xs"][k + 1] / order_usd * 100.0, 2),
            "cum_exec_pct": round(cum_exec / order_usd * 100.0, 2),
        })

    return {
        "calc_type": "almgren_chriss",
        "instrument": str(instrument).upper(),
        "order_usd": round(order_usd, 2),
        "adv_usd": round(adv_usd, 2),
        "participation_pct": round(order_usd / adv_usd * 100.0, 3),
        "horizon_days": round(horizon_days, 3),
        "n_slices": n_slices,
        "kappa_t": round(kappa_t, 3),
        "spread_bps": round(spread_bps, 3),
        "daily_vol_pct": round(daily_vol_pct, 3),
        "overflow_safe_branch": cur["overflow_safe_branch"],
        "half_spread_bps": round(cur["half_spread_bps"], 3),
        "perm_impact_bps": round(cur["perm_impact_bps"], 3),
        "temp_impact_bps": round(cur["temp_impact_bps"], 3),
        "total_is_bps": round(cur["total_is_bps"], 3),
        "total_is_usd": round(cur["total_is_usd"], 2),
        "timing_risk_bps": round(cur["timing_risk_bps"], 3),
        "timing_risk_usd": round(cur["timing_risk_usd"], 2),
        "twap_is_bps": round(twap["total_is_bps"], 3),
        "twap_risk_bps": round(twap["timing_risk_bps"], 3),
        "vs_twap_is_diff_bps": round(cur["total_is_bps"] - twap["total_is_bps"], 3),
        "vs_twap_risk_diff_bps": round(cur["timing_risk_bps"] - twap["timing_risk_bps"], 3),
        "schedule": schedule,
        "frontier": frontier,
    }


def _fq_ffd_weights(d: float, thresh: float = 1e-4, max_k: int = 400) -> list[float]:
    w = [1.0]
    k = 1
    while k < max_k:
        wk = -w[-1] * (d - k + 1.0) / float(k)
        if abs(wk) < thresh:
            break
        w.append(wk)
        k += 1
    return w


def _fq_apply_ffd(log_prices: list[float], d: float, thresh: float, max_k: int) -> tuple[list[float], list[float], int]:
    w = _fq_ffd_weights(d, thresh=thresh, max_k=max_k)
    width = len(w)
    out: list[float] = []
    n = len(log_prices)
    for t in range(width - 1, n):
        acc = 0.0
        for k in range(width):
            acc += w[k] * log_prices[t - k]
        out.append(acc)
    return out, w, width


def compute_ffd_dstar_pure(
    dates: list[str],
    prices: list[float],
    asset_label: str = "SPY",
    d: Optional[float] = None,
    thresh: float = 1e-4,
    scan_step: float = 0.05,
) -> dict[str, Any]:
    """Fixed-width window Fractional Differentiation (Lopez de Prado 2018 / Hosking 1981)."""
    thresh = _fq_clamp(thresh, 1e-5, 1e-2, 1e-4)
    scan_step = _fq_clamp(scan_step, 0.02, 0.20, 0.05)

    pairs = [
        (str(dates[i]), float(prices[i]))
        for i in range(min(len(dates), len(prices)))
        if prices[i] is not None and math.isfinite(float(prices[i])) and float(prices[i]) > 0.0
    ]
    n = len(pairs)
    if n < 120:
        raise ValueError(f"Insufficient price observations for FFD ({n})")

    ds = [p[0] for p in pairs]
    lps = [math.log(p[1]) for p in pairs]
    max_k = min(n // 2, 220)
    d1_rets = [lps[i] - lps[i - 1] for i in range(1, n)]
    d1_corr = _fq_corr(lps[1:], d1_rets)

    # Scan d grid to find minimum d* achieving ADF t-stat < -2.86
    cv_5pct = -2.86
    scan_curve: list[dict[str, float]] = []
    d_star: Optional[float] = None
    grid_vals: list[float] = []
    cur = 0.0
    while cur <= 1.0001:
        grid_vals.append(round(min(1.0, cur), 3))
        cur += scan_step
    if grid_vals[-1] < 1.0:
        grid_vals.append(1.0)

    for gd in grid_vals:
        vals, _, width = _fq_apply_ffd(lps, gd, thresh, max_k)
        if len(vals) < 40:
            continue
        adf_t = _fq_adf_tstat(vals)
        corr = _fq_corr(lps[width - 1 :], vals)
        adf_clean = adf_t if adf_t is not None else 0.0
        scan_curve.append({
            "d": gd,
            "adf_t": round(adf_clean, 3),
            "corr": round(corr, 4),
            "width": width,
        })
        if d_star is None and adf_t is not None and adf_t < cv_5pct:
            d_star = gd

    if d_star is None:
        d_star = 1.0

    selected_d = d_star if d is None else _fq_clamp(d, 0.0, 1.0, d_star)
    sel_vals, sel_w, sel_width = _fq_apply_ffd(lps, selected_d, thresh, max_k)
    sel_adf = _fq_adf_tstat(sel_vals)
    sel_adf_clean = sel_adf if sel_adf is not None else 0.0
    sel_corr = _fq_corr(lps[sel_width - 1 :], sel_vals)

    m_sel = _fq_mean(sel_vals)
    sd_sel = max(math.sqrt(_fq_var(sel_vals, ddof=1)), 1e-12)
    sel_dates = ds[sel_width - 1 :]
    sel_lps = lps[sel_width - 1 :]
    idxs = _fq_downsample_indices(len(sel_vals), max_pts=180)

    return {
        "calc_type": "ffd",
        "asset": str(asset_label).upper(),
        "selected_d": round(selected_d, 3),
        "d_star": round(d_star, 3),
        "thresh": thresh,
        "adf_cv_5pct": cv_5pct,
        "adf_t": round(sel_adf_clean, 3),
        "is_stationary": bool(sel_adf is not None and sel_adf < cv_5pct),
        "memory_corr": round(sel_corr, 4),
        "memory_corr_pct": round(sel_corr * 100.0, 2),
        "d1_corr": round(d1_corr, 4),
        "d1_corr_pct": round(d1_corr * 100.0, 2),
        "weight_count": len(sel_w),
        "weights_curve": [{"lag": i, "w": round(sel_w[i], 5)} for i in range(min(40, len(sel_w)))],
        "scan_curve": scan_curve,
        "series": {
            "dates": [sel_dates[i] for i in idxs],
            "log_price": [round(sel_lps[i], 4) for i in idxs],
            "ffd_val": [round(sel_vals[i], 5) for i in idxs],
            "zscore": [round((sel_vals[i] - m_sel) / sd_sel, 3) for i in idxs],
        },
    }


def _fq_http_get(url: str, timeout: float = 5.0, headers: Optional[dict[str, str]] = None) -> str:
    hdrs = {"User-Agent": "AlphaVaultQuantLab/3.0"}
    if headers:
        hdrs.update(headers)
    req = urllib.request.Request(url, headers=hdrs)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="replace")


def _fq_http_post_json(url: str, payload: dict[str, Any], timeout: float = 5.0) -> Any:
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        headers={
            "User-Agent": "AlphaVaultQuantLab/3.0",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", errors="replace"))


def _fq_parse_cboe_csv(text: str) -> Optional[dict[str, Any]]:
    import csv
    import io

    rows = list(csv.reader(io.StringIO(text.strip())))
    if len(rows) < 2:
        return None
    valid: list[tuple[str, float]] = []
    for r in rows[1:]:
        if len(r) < 2:
            continue
        dt_raw = r[0].strip()
        val = None
        for cell in reversed(r[1:]):
            cand = _fq_safe_float(cell)
            if cand is not None:
                val = cand
                break
        if dt_raw and val is not None:
            valid.append((dt_raw, val))
    if not valid:
        return None
    last_dt, last_v = valid[-1]
    prev_v = valid[-2][1] if len(valid) >= 2 else last_v
    v20 = valid[-21][1] if len(valid) >= 21 else valid[0][1]
    # Normalize MM/DD/YYYY -> YYYY-MM-DD when applicable
    if "/" in last_dt and len(last_dt.split("/")) == 3:
        mm, dd, yyyy = last_dt.split("/")
        if len(yyyy) == 4:
            last_dt = f"{yyyy}-{int(mm):02d}-{int(dd):02d}"
    return {
        "date": last_dt,
        "value": round(last_v, 3),
        "chg_1d": round(last_v - prev_v, 3),
        "chg_20d": round(last_v - v20, 3),
    }


def _fq_parse_ust_csv_latest(text: str) -> Optional[dict[str, Any]]:
    import csv
    import io

    rows = list(csv.DictReader(io.StringIO(text.strip().lstrip("\ufeff"))))
    if not rows:
        return None

    def _iso(s: str) -> str:
        s = (s or "").strip()
        if "/" in s and len(s.split("/")) == 3:
            mm, dd, yyyy = s.split("/")
            if len(yyyy) == 4:
                return f"{yyyy}-{int(mm):02d}-{int(dd):02d}"
        return s

    rows.sort(key=lambda r: _iso(r.get("Date") or ""))
    last = rows[-1]
    dt = _iso(last.get("Date") or "")
    out: dict[str, Any] = {"date": dt, "tenors": {}}
    for k, v in last.items():
        if not k or k.strip().lower() == "date":
            continue
        fv = _fq_safe_float(v)
        if fv is not None:
            out["tenors"][k.strip()] = round(fv, 3)
    return out if out["tenors"] else None


def fetch_frontier_live_feeds_pure(timeout: float = 5.0) -> dict[str, Any]:
    """Fetch top 5 verified zero-API-key macro/vol/plumbing/basis feeds in parallel (pure stdlib)."""
    from concurrent.futures import ThreadPoolExecutor
    from datetime import timedelta
    import csv
    import io
    import time

    now_utc = datetime.now(timezone.utc)
    ts_now = now_utc.isoformat(timespec="seconds")
    latencies_ms: dict[str, int] = {}

    def _fetch_cboe() -> dict[str, Any]:
        t0 = time.monotonic()
        def _one(sym: str) -> tuple[str, Optional[dict[str, Any]]]:
            url = f"https://cdn.cboe.com/api/global/us_indices/daily_prices/{sym}_History.csv"
            try:
                txt = _fq_http_get(url, timeout=timeout)
                return sym, _fq_parse_cboe_csv(txt)
            except Exception:
                return sym, None

        indices: dict[str, dict[str, Any]] = {}
        with ThreadPoolExecutor(max_workers=6) as sub:
            for sym, parsed in sub.map(_one, _FQ_CBOE_SYMBOLS):
                if parsed is not None:
                    indices[sym] = parsed
        latencies_ms["cboe_vol_suite"] = int((time.monotonic() - t0) * 1000)
        if not indices:
            return {"status": "OFFLINE", "source": "CBOE Cross-Asset Vol & Corr CSV", "updated_at": ts_now, "indices": {}}

        def _v(k: str) -> Optional[float]:
            row = indices.get(k)
            return float(row["value"]) if row else None

        vix, vix9d, vix3m, vix1y, vxn = _v("VIX"), _v("VIX9D"), _v("VIX3M"), _v("VIX1Y"), _v("VXN")
        ratios = {
            "vix_vix3m": round(vix / vix3m, 3) if (vix and vix3m and vix3m > 0) else None,
            "vix9d_vix": round(vix9d / vix, 3) if (vix9d and vix and vix > 0) else None,
            "vix3m_vix1y": round(vix3m / vix1y, 3) if (vix3m and vix1y and vix1y > 0) else None,
            "vxn_vix_spread": round(vxn - vix, 2) if (vxn is not None and vix is not None) else None,
        }
        latest_dt = max(r["date"] for r in indices.values())
        return {
            "status": "LIVE",
            "source": "CBOE Global Indices Daily CSV",
            "updated_at": ts_now,
            "as_of_date": latest_dt,
            "count": len(indices),
            "expected": len(_FQ_CBOE_SYMBOLS),
            "indices": indices,
            "ratios": ratios,
            "curve_tenors": [
                {"tenor": lbl, "symbol": sym, "value": _v(sym)}
                for lbl, sym in (("1D", "VIX1D"), ("9D", "VIX9D"), ("30D", "VIX"), ("3M", "VIX3M"), ("6M", "VIX6M"), ("1Y", "VIX1Y"))
                if _v(sym) is not None
            ],
        }

    def _fetch_treasury() -> dict[str, Any]:
        t0 = time.monotonic()
        par_res = None
        real_res = None
        for yr in (now_utc.year, now_utc.year - 1):
            if par_res is None:
                try:
                    u_par = f"https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/{yr}/all?type=daily_treasury_yield_curve&field_tdr_date_value={yr}&page&_format=csv"
                    par_res = _fq_parse_ust_csv_latest(_fq_http_get(u_par, timeout=timeout))
                except Exception:
                    pass
            if real_res is None:
                try:
                    u_real = f"https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/{yr}/all?type=daily_treasury_real_yield_curve&field_tdr_date_value={yr}&page&_format=csv"
                    real_res = _fq_parse_ust_csv_latest(_fq_http_get(u_real, timeout=timeout))
                except Exception:
                    pass
            if par_res and real_res:
                break
        latencies_ms["treasury_curves"] = int((time.monotonic() - t0) * 1000)
        if not par_res and not real_res:
            return {"status": "OFFLINE", "source": "US Treasury Par & TIPS Curves", "updated_at": ts_now}
        pt = (par_res or {}).get("tenors") or {}
        rt = (real_res or {}).get("tenors") or {}
        p3m = pt.get("3 Mo")
        p2y = pt.get("2 Yr")
        p5y = pt.get("5 Yr")
        p10y = pt.get("10 Yr")
        p30y = pt.get("30 Yr")
        r5y = rt.get("5 YR") or rt.get("5 Yr")
        r10y = rt.get("10 YR") or rt.get("10 Yr")
        r30y = rt.get("30 YR") or rt.get("30 Yr")
        return {
            "status": "LIVE",
            "source": "US Treasury Daily Par & Real Yield Curves CSV",
            "updated_at": ts_now,
            "as_of_date": (par_res or real_res or {}).get("date"),
            "par": {"3M": p3m, "2Y": p2y, "5Y": p5y, "10Y": p10y, "30Y": p30y},
            "real_tips": {"5Y": r5y, "10Y": r10y, "30Y": r30y},
            "breakeven": {
                "5Y": round(p5y - r5y, 3) if (p5y is not None and r5y is not None) else None,
                "10Y": round(p10y - r10y, 3) if (p10y is not None and r10y is not None) else None,
                "30Y": round(p30y - r30y, 3) if (p30y is not None and r30y is not None) else None,
            },
            "spread_10y_2y": round(p10y - p2y, 3) if (p10y is not None and p2y is not None) else None,
            "spread_10y_3m": round(p10y - p3m, 3) if (p10y is not None and p3m is not None) else None,
        }

    def _fetch_ofr() -> dict[str, Any]:
        t0 = time.monotonic()
        fsi_data: dict[str, Any] = {}
        repo_data: dict[str, Any] = {}
        try:
            txt = _fq_http_get("https://www.financialresearch.gov/financial-stress-index/data/fsi.csv", timeout=timeout)
            rows = list(csv.DictReader(io.StringIO(txt.strip())))
            if rows:
                last = rows[-1]
                prev = rows[-6] if len(rows) >= 6 else rows[0]
                fsi_cur = _fq_safe_float(last.get("OFR FSI"))
                fsi_prev = _fq_safe_float(prev.get("OFR FSI"))
                fsi_data = {
                    "date": (last.get("Date") or "").strip(),
                    "fsi": round(fsi_cur, 3) if fsi_cur is not None else None,
                    "chg_5d": round(fsi_cur - fsi_prev, 3) if (fsi_cur is not None and fsi_prev is not None) else None,
                    "credit": round(_fq_safe_float(last.get("Credit"), 0.0) or 0.0, 3),
                    "equity_val": round(_fq_safe_float(last.get("Equity valuation"), 0.0) or 0.0, 3),
                    "safe_assets": round(_fq_safe_float(last.get("Safe assets"), 0.0) or 0.0, 3),
                    "funding": round(_fq_safe_float(last.get("Funding"), 0.0) or 0.0, 3),
                    "volatility": round(_fq_safe_float(last.get("Volatility"), 0.0) or 0.0, 3),
                    "us": round(_fq_safe_float(last.get("United States"), 0.0) or 0.0, 3),
                    "em": round(_fq_safe_float(last.get("Emerging markets"), 0.0) or 0.0, 3),
                }
        except Exception:
            pass
        try:
            start_dt = (now_utc - timedelta(days=18)).strftime("%Y-%m-%d")
            u_repo = (
                "https://data.financialresearch.gov/v1/series/multifull"
                "?mnemonics=REPO-TRI_AR_OO-P,REPO-TRI_TV_OO-P,REPO-GCF_AR_OO-P,REPO-DVP_AR_OO-P"
                f"&start_date={start_dt}"
            )
            js = json.loads(_fq_http_get(u_repo, timeout=timeout))
            parsed_repo: dict[str, tuple[str, float]] = {}
            for key, block in (js or {}).items():
                ts = ((block or {}).get("timeseries") or {}).get("aggregation") or []
                valid_pts = [(str(p[0]), _fq_safe_float(p[1])) for p in ts if isinstance(p, (list, tuple)) and len(p) >= 2 and _fq_safe_float(p[1]) is not None]
                if valid_pts:
                    valid_pts.sort(key=lambda x: x[0])
                    parsed_repo[key] = (valid_pts[-1][0], float(valid_pts[-1][1]))  # type: ignore[arg-type]
            tri_r = parsed_repo.get("REPO-TRI_AR_OO-P")
            tri_v = parsed_repo.get("REPO-TRI_TV_OO-P")
            gcf_r = parsed_repo.get("REPO-GCF_AR_OO-P")
            dvp_r = parsed_repo.get("REPO-DVP_AR_OO-P")
            if parsed_repo:
                repo_data = {
                    "date": (tri_r or dvp_r or gcf_r or tri_v)[0],  # type: ignore[index]
                    "tri_party_rate": round(tri_r[1], 3) if tri_r else None,
                    "tri_party_vol_t": round(tri_v[1] / 1e12, 3) if tri_v and tri_v[1] > 1e6 else (round(tri_v[1], 3) if tri_v else None),
                    "gcf_rate": round(gcf_r[1], 3) if gcf_r else None,
                    "dvp_rate": round(dvp_r[1], 3) if dvp_r else None,
                    "dvp_tri_spread_bps": round((dvp_r[1] - tri_r[1]) * 100.0, 2) if (dvp_r and tri_r) else None,
                }
        except Exception:
            pass
        latencies_ms["ofr_stress_repo"] = int((time.monotonic() - t0) * 1000)
        if not fsi_data and not repo_data:
            return {"status": "OFFLINE", "source": "OFR FSI + Repo Monitor", "updated_at": ts_now}
        return {
            "status": "LIVE",
            "source": "OFR Financial Stress Index + STFM Repo Monitor",
            "updated_at": ts_now,
            "as_of_date": fsi_data.get("date") or repo_data.get("date"),
            "fsi": fsi_data,
            "repo": repo_data,
        }

    def _fetch_crypto_fx() -> dict[str, Any]:
        t0 = time.monotonic()

        def _get_json(u: str) -> Any:
            return json.loads(_fq_http_get(u, timeout=timeout))

        def _cb() -> dict[str, Any]:
            d = _get_json("https://api.exchange.coinbase.com/products/BTC-USD/ticker")
            return {"spot": _fq_safe_float(d.get("price"))}

        def _bybit() -> dict[str, Any]:
            d = _get_json("https://api.bybit.com/v5/market/tickers?category=linear&symbol=BTCUSDT")
            row = (((d or {}).get("result") or {}).get("list") or [{}])[0]
            return {
                "mark": _fq_safe_float(row.get("markPrice")),
                "index": _fq_safe_float(row.get("indexPrice")),
                "funding_8h": _fq_safe_float(row.get("fundingRate")),
                "oi_usd": _fq_safe_float(row.get("openInterestValue")),
            }

        def _okx() -> dict[str, Any]:
            fr = _get_json("https://www.okx.com/api/v5/public/funding-rate?instId=BTC-USDT-SWAP")
            oi = _get_json("https://www.okx.com/api/v5/public/open-interest?instId=BTC-USDT-SWAP")
            fr_row = ((fr or {}).get("data") or [{}])[0]
            oi_row = ((oi or {}).get("data") or [{}])[0]
            return {
                "funding_8h": _fq_safe_float(fr_row.get("fundingRate")),
                "oi_ccy": _fq_safe_float(oi_row.get("oiCcy")),
            }

        def _hl() -> dict[str, Any]:
            d = _fq_http_post_json("https://api.hyperliquid.xyz/info", {"type": "metaAndAssetCtxs"}, timeout=timeout)
            if not isinstance(d, list) or len(d) < 2:
                return {}
            univ = (d[0] or {}).get("universe") or []
            ctxs = d[1] or []
            btc_idx = next((i for i, u in enumerate(univ) if str(u.get("name") or "").upper() == "BTC"), -1)
            if btc_idx < 0 or btc_idx >= len(ctxs):
                return {"perp_count": len(univ)}
            c = ctxs[btc_idx] or {}
            mark = _fq_safe_float(c.get("markPx"))
            oi_coin = _fq_safe_float(c.get("openInterest"))
            fund_1h = _fq_safe_float(c.get("funding"))
            return {
                "perp_count": len(univ),
                "mark": mark,
                "oracle": _fq_safe_float(c.get("oraclePx")),
                "funding_1h": fund_1h,
                "funding_8h": (fund_1h * 8.0) if fund_1h is not None else None,
                "oi_btc": oi_coin,
                "oi_usd": (oi_coin * mark) if (oi_coin is not None and mark is not None) else None,
            }

        def _upbit() -> dict[str, Any]:
            d = _get_json("https://api.upbit.com/v1/ticker?markets=KRW-BTC")
            row = d[0] if isinstance(d, list) and d else {}
            return {"krw_btc": _fq_safe_float(row.get("trade_price"))}

        def _fx() -> dict[str, Any]:
            d = _get_json("https://open.er-api.com/v6/latest/USD")
            rates = (d or {}).get("rates") or {}
            return {
                "usd_thb": _fq_safe_float(rates.get("THB")),
                "usd_krw": _fq_safe_float(rates.get("KRW")),
                "usd_jpy": _fq_safe_float(rates.get("JPY")),
                "usd_eur": _fq_safe_float(rates.get("EUR")),
            }

        res_map: dict[str, dict[str, Any]] = {}
        tasks = [("coinbase", _cb), ("bybit", _bybit), ("okx", _okx), ("hyperliquid", _hl), ("upbit", _upbit), ("fx", _fx)]
        with ThreadPoolExecutor(max_workers=6) as sub:
            futs = {name: sub.submit(fn) for name, fn in tasks}
            for name, fut in futs.items():
                try:
                    res_map[name] = fut.result(timeout=timeout + 2.0)
                except Exception:
                    res_map[name] = {}

        latencies_ms["crypto_basis_fx"] = int((time.monotonic() - t0) * 1000)
        cb_spot = (res_map.get("coinbase") or {}).get("spot")
        byb = res_map.get("bybit") or {}
        okx = res_map.get("okx") or {}
        hl = res_map.get("hyperliquid") or {}
        upb = res_map.get("upbit") or {}
        fx = res_map.get("fx") or {}

        ok_cnt = sum(1 for v in res_map.values() if any(x is not None for x in v.values()))
        if ok_cnt == 0:
            return {"status": "OFFLINE", "source": "Multi-Venue Crypto Basis & FX", "updated_at": ts_now}

        usd_krw = fx.get("usd_krw")
        krw_btc = upb.get("krw_btc")
        kimchi_pct = None
        if cb_spot and usd_krw and krw_btc and cb_spot > 0 and usd_krw > 0:
            kimchi_pct = round(((krw_btc / usd_krw) / cb_spot - 1.0) * 100.0, 2)

        byb_basis_bps = None
        if cb_spot and byb.get("mark") and cb_spot > 0:
            byb_basis_bps = round((byb["mark"] / cb_spot - 1.0) * 10000.0, 2)

        hl_f8 = hl.get("funding_8h")
        cex_f8s = [x for x in (byb.get("funding_8h"), okx.get("funding_8h")) if x is not None]
        cex_avg_f8 = sum(cex_f8s) / len(cex_f8s) if cex_f8s else None
        hl_cex_diff_bps = round((hl_f8 - cex_avg_f8) * 10000.0, 3) if (hl_f8 is not None and cex_avg_f8 is not None) else None
        okx_oi_usd = (okx["oi_ccy"] * cb_spot) if (okx.get("oi_ccy") and cb_spot) else None

        return {
            "status": "LIVE",
            "source": "Coinbase + Bybit + OKX + Hyperliquid + Upbit + ER-API",
            "updated_at": ts_now,
            "venues_live": ok_cnt,
            "coinbase_spot": round(cb_spot, 2) if cb_spot else None,
            "bybit_mark": round(byb["mark"], 2) if byb.get("mark") else None,
            "bybit_basis_bps": byb_basis_bps,
            "bybit_funding_8h_bps": round(byb["funding_8h"] * 10000.0, 3) if byb.get("funding_8h") is not None else None,
            "bybit_oi_b": round(byb["oi_usd"] / 1e9, 2) if byb.get("oi_usd") else None,
            "okx_funding_8h_bps": round(okx["funding_8h"] * 10000.0, 3) if okx.get("funding_8h") is not None else None,
            "okx_oi_b": round(okx_oi_usd / 1e9, 2) if okx_oi_usd else None,
            "hl_perp_count": hl.get("perp_count"),
            "hl_mark": round(hl["mark"], 2) if hl.get("mark") else None,
            "hl_funding_8h_bps": round(hl_f8 * 10000.0, 3) if hl_f8 is not None else None,
            "hl_oi_b": round(hl["oi_usd"] / 1e9, 2) if hl.get("oi_usd") else None,
            "hl_cex_funding_diff_bps": hl_cex_diff_bps,
            "upbit_krw_btc": round(krw_btc, 0) if krw_btc else None,
            "kimchi_premium_pct": kimchi_pct,
            "fx": {
                "usd_thb": round(fx["usd_thb"], 3) if fx.get("usd_thb") else None,
                "usd_krw": round(usd_krw, 2) if usd_krw else None,
                "usd_jpy": round(fx["usd_jpy"], 2) if fx.get("usd_jpy") else None,
                "eur_usd": round(1.0 / fx["usd_eur"], 4) if fx.get("usd_eur") else None,
            },
        }

    def _fetch_nyfed_pd() -> dict[str, Any]:
        t0 = time.monotonic()

        def _parse_pd(url: str) -> Optional[dict[str, Any]]:
            d = json.loads(_fq_http_get(url, timeout=timeout))
            ts = ((d or {}).get("pd") or {}).get("timeseries") or []
            pts = []
            for row in ts:
                dt = str(row.get("asofdate") or "").strip()
                val = _fq_safe_float(row.get("value"))
                if dt and val is not None:
                    pts.append((dt, val))
            if not pts:
                return None
            pts.sort(key=lambda x: x[0])
            last_dt, last_v = pts[-1]
            v4w = pts[-5][1] if len(pts) >= 5 else pts[0][1]
            yr = [v for _, v in pts[-52:]]
            pct52 = sum(1 for v in yr if v <= last_v) / float(len(yr)) * 100.0
            return {
                "date": last_dt,
                "value_b": round(last_v / 1000.0, 2),  # NY Fed reports in $ millions
                "chg_4w_b": round((last_v - v4w) / 1000.0, 2),
                "pct_52w": round(pct52, 1),
                "n_weeks": len(pts),
            }

        inv = None
        fails = None
        try:
            inv = _parse_pd("https://markets.newyorkfed.org/api/pd/get/PDPOSGST-TOT.json")
        except Exception:
            pass
        try:
            fails = _parse_pd("https://markets.newyorkfed.org/api/pd/get/PDFTD-UST.json")
        except Exception:
            pass
        latencies_ms["nyfed_dealers"] = int((time.monotonic() - t0) * 1000)
        if not inv and not fails:
            return {"status": "OFFLINE", "source": "NY Fed Primary Dealer FR 2004", "updated_at": ts_now}
        return {
            "status": "LIVE",
            "source": "NY Fed Primary Dealer Statistics (FR 2004)",
            "updated_at": ts_now,
            "as_of_date": (inv or fails or {}).get("date"),
            "ust_inventory": inv,
            "ust_fails_to_deliver": fails,
        }

    with ThreadPoolExecutor(max_workers=5) as pool:
        f_cboe = pool.submit(_fetch_cboe)
        f_ust = pool.submit(_fetch_treasury)
        f_ofr = pool.submit(_fetch_ofr)
        f_cr = pool.submit(_fetch_crypto_fx)
        f_pd = pool.submit(_fetch_nyfed_pd)

        def _safe(fut: Any, label: str) -> dict[str, Any]:
            try:
                return fut.result(timeout=timeout + 4.0)
            except Exception as exc:
                return {"status": "OFFLINE", "source": label, "error": str(exc)[:120], "updated_at": ts_now}

        cboe = _safe(f_cboe, "CBOE Vol Suite")
        ust = _safe(f_ust, "US Treasury Curves")
        ofr = _safe(f_ofr, "OFR FSI + Repo")
        cr = _safe(f_cr, "Crypto Basis & FX")
        pd_rep = _safe(f_pd, "NY Fed Primary Dealers")

    groups = {
        "cboe_vol_suite": cboe,
        "treasury_curves": ust,
        "ofr_stress_repo": ofr,
        "crypto_basis_fx": cr,
        "nyfed_dealers": pd_rep,
    }
    live_count = sum(1 for v in groups.values() if v.get("status") == "LIVE")
    return {
        "updated_at": ts_now,
        "live_count": live_count,
        "total_groups": len(groups),
        "latencies_ms": latencies_ms,
        **groups,
    }


def merge_frontier_quant_live_pure(base_snap: dict[str, Any], live_feeds: dict[str, Any]) -> dict[str, Any]:
    """Merge refreshed live macro/vol/basis feeds into cached System 16 snapshot with graceful fallback."""
    merged = dict(base_snap or {})
    old_feeds = dict(merged.get("live_macro_feeds") or {})
    new_feeds = {
        "updated_at": live_feeds.get("updated_at") or old_feeds.get("updated_at"),
        "total_groups": 5,
        "latencies_ms": live_feeds.get("latencies_ms") or old_feeds.get("latencies_ms") or {},
    }
    for k in ("cboe_vol_suite", "treasury_curves", "ofr_stress_repo", "crypto_basis_fx", "nyfed_dealers"):
        lv = live_feeds.get(k) or {}
        if lv.get("status") == "LIVE":
            new_feeds[k] = lv
        elif old_feeds.get(k):
            cached = dict(old_feeds[k])
            cached["from_cache"] = True
            new_feeds[k] = cached
        else:
            new_feeds[k] = lv or {"status": "OFFLINE"}
    new_feeds["live_count"] = sum(
        1 for k in ("cboe_vol_suite", "treasury_curves", "ofr_stress_repo", "crypto_basis_fx", "nyfed_dealers")
        if (new_feeds.get(k) or {}).get("status") == "LIVE"
    )
    merged["live_macro_feeds"] = new_feeds
    merged["refreshed_live"] = True
    merged["last_refresh_at"] = live_feeds.get("updated_at")

    # Refresh overlay metrics in headline_kpis and consensus_preview
    hk = dict(merged.get("headline_kpis") or {})
    cboe_idx = ((new_feeds.get("cboe_vol_suite") or {}).get("indices")) or {}
    ofr_fsi = ((new_feeds.get("ofr_stress_repo") or {}).get("fsi")) or {}
    if cboe_idx.get("COR1M"):
        hk["live_cor1m"] = cboe_idx["COR1M"].get("value")
    if cboe_idx.get("SKEW"):
        hk["live_skew"] = cboe_idx["SKEW"].get("value")
    if cboe_idx.get("VVIX"):
        hk["live_vvix"] = cboe_idx["VVIX"].get("value")
    if ofr_fsi.get("fsi") is not None:
        hk["live_ofr_fsi"] = ofr_fsi.get("fsi")
    merged["headline_kpis"] = hk
    return merged


def run_frontier_calc_pure(snap: dict[str, Any], body: dict[str, Any]) -> dict[str, Any]:
    """Unified pure-stdlib interactive calculator router for POST /api/cockpit/frontier-calc."""
    calc_type = str((body or {}).get("calc_type") or "aci").strip().lower()
    presets = (snap or {}).get("calc_presets") or {}
    daily_dates = presets.get("daily_dates") or []
    daily_closes = presets.get("daily_closes") or {}
    weekly_dates = presets.get("weekly_dates") or []
    weekly_closes = presets.get("weekly_closes") or {}
    ac_presets = ((snap or {}).get("microstructure_ac") or {}).get("presets") or {}

    if calc_type == "aci":
        asset = str(body.get("asset") or "SPY").upper()
        closes = daily_closes.get(asset)
        if not closes:
            raise ValueError(f"Asset '{asset}' not available for ACI calculator")
        rets: list[float] = []
        rdates: list[str] = []
        for i in range(1, min(len(daily_dates), len(closes))):
            p0, p1 = closes[i - 1], closes[i]
            if p0 is not None and p1 is not None and p0 > 0 and p1 > 0:
                rets.append(p1 / p0 - 1.0)
                rdates.append(daily_dates[i])
        cov_pct = _fq_clamp(body.get("coverage_pct"), 80.0, 99.0, 95.0)
        alpha = float(body["alpha"]) if body.get("alpha") is not None else (1.0 - cov_pct / 100.0)
        return simulate_aci_conformal_pure(
            dates=rdates,
            returns=rets,
            asset_label=asset,
            alpha=alpha,
            gamma=_fq_clamp(body.get("gamma"), 0.002, 0.05, 0.005),
            window=int(_fq_clamp(body.get("window"), 100, 500, 250)),
            lam=_fq_clamp(body.get("lam"), 0.85, 0.99, 0.94),
        )

    if calc_type == "bsadf":
        asset = str(body.get("asset") or "SPY").upper()
        closes = weekly_closes.get(asset)
        if not closes:
            raise ValueError(f"Asset '{asset}' not available for BSADF calculator")
        return compute_psy_bsadf_pure(
            dates=weekly_dates,
            prices=closes,
            asset_label=asset,
            min_w=int(_fq_clamp(body.get("min_w"), 16, 60, 26)),
            max_w=int(_fq_clamp(body.get("max_w"), 32, 140, 104)),
            step=int(_fq_clamp(body.get("step"), 1, 12, 4)),
            cv=_fq_clamp(body.get("cv"), 0.10, 3.00, 0.584),
        )

    if calc_type == "almgren_chriss":
        inst = str(body.get("instrument") or "US500").upper()
        p = ac_presets.get(inst) or {}
        return simulate_almgren_chriss_pure(
            instrument=inst,
            order_usd=float(body.get("order_usd") if body.get("order_usd") is not None else (p.get("default_order_usd") or 1_000_000.0)),
            adv_usd=float(body.get("adv_usd") if body.get("adv_usd") is not None else (p.get("adv_usd") or 500_000_000.0)),
            horizon_days=float(body.get("horizon_days") if body.get("horizon_days") is not None else 1.0),
            n_slices=int(body.get("n_slices") if body.get("n_slices") is not None else 10),
            kappa_t=float(body.get("kappa_t") if body.get("kappa_t") is not None else 2.5),
            spread_bps=float(body.get("spread_bps") if body.get("spread_bps") is not None else (p.get("spread_bps") or 2.0)),
            daily_vol_pct=float(body.get("daily_vol_pct") if body.get("daily_vol_pct") is not None else (p.get("daily_vol_pct") or 1.0)),
        )

    if calc_type == "ffd":
        asset = str(body.get("asset") or "SPY").upper()
        closes = daily_closes.get(asset)
        if not closes:
            raise ValueError(f"Asset '{asset}' not available for FFD calculator")
        raw_d = body.get("d")
        sel_d = None if (raw_d is None or raw_d == "") else _fq_clamp(raw_d, 0.0, 1.0, 0.30)
        return compute_ffd_dstar_pure(
            dates=daily_dates,
            prices=closes,
            asset_label=asset,
            d=sel_d,
            thresh=_fq_clamp(body.get("thresh"), 1e-5, 1e-2, 1e-4),
            scan_step=_fq_clamp(body.get("scan_step"), 0.02, 0.20, 0.05),
        )

    raise ValueError(f"Unsupported calc_type '{calc_type}'. Expected one of: aci, bsadf, almgren_chriss, ffd")


def compute_cross_system_consensus_pure(
    event_risk: Optional[dict[str, Any]] = None,
    cockpit_overview: Optional[dict[str, Any]] = None,
    ai_desk: Optional[dict[str, Any]] = None,
    medsoopa: Optional[dict[str, Any]] = None,
    global_intel: Optional[dict[str, Any]] = None,
    whale_flows: Optional[dict[str, Any]] = None,
    frontier_quant: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """Unified 6-pillar cross-system consensus (0=Max Risk-Off, 50=Neutral, 100=Max Risk-On).

    Authoritative formula mirrored identically by frontend JS:
      Weights: macro_vix=0.15, ai_desk=0.20, medsoopa=0.15, global_intel=0.15,
               whale_flows=0.15, frontier_quant=0.20 (renormalized over available pillars).
      systemic_risk_score = 100 - consensus_score.
    """
    pillars: list[dict[str, Any]] = []

    def _sig(sc: float) -> str:
        return "BULLISH" if sc >= 60.0 else ("BEARISH" if sc <= 40.0 else "NEUTRAL")

    # Pillar 0: Macro / VIX Term (event_risk_guard / cockpit_overview)
    vt = (event_risk or {}).get("vix_term") or {}
    if vt:
        reg_id = str(vt.get("regime_id") or "").upper()
        vix_spot = _fq_safe_float(vt.get("vix_spot"))
        if reg_id == "CONTANGO_CALM":
            sc = 78.0
        elif reg_id == "FLAT_CAUTION":
            sc = 48.0
        elif reg_id == "BACKWARDATION_STRESS":
            sc = 22.0
        elif reg_id == "CRISIS_PANIC":
            sc = 10.0
        elif vix_spot is not None:
            sc = 78.0 if vix_spot <= 15 else (62.0 if vix_spot <= 22 else (38.0 if vix_spot <= 30 else 18.0))
        else:
            sc = 50.0
        hb = _fq_safe_float(vt.get("tail_hedge_budget_pct"), 0.0) or 0.0
        sc = _fq_clamp(sc - _fq_clamp(hb * 3.0, 0.0, 20.0, 0.0), 0.0, 100.0, 50.0)
        pillars.append({
            "id": "macro_vix",
            "label": "Macro / VIX Term",
            "system": "Sys 1–3",
            "weight": CONSENSUS_WEIGHTS["macro_vix"],
            "available": True,
            "score": round(sc, 1),
            "risk_score": round(100.0 - sc, 1),
            "signal": _sig(sc),
            "summary": f"{reg_id or 'UNKNOWN'} · VIX {vix_spot if vix_spot is not None else '—'} · Hedge {hb:.1f}%",
            "as_of": (event_risk or {}).get("as_of_date") or (cockpit_overview or {}).get("as_of_date"),
        })
    else:
        pillars.append({"id": "macro_vix", "label": "Macro / VIX Term", "system": "Sys 1–3", "weight": CONSENSUS_WEIGHTS["macro_vix"], "available": False, "score": None, "risk_score": None, "signal": "MISSING", "summary": "Awaiting snapshot", "as_of": None})

    # Pillar 1: Sys 12 AI Trading Desk
    assets = (ai_desk or {}).get("assets") or {}
    if assets:
        num = 0.0
        den = 0.0
        n_long = n_short = 0
        for a in assets.values():
            fv = ((a or {}).get("committee") or {}).get("final_verdict") or {}
            act = str(fv.get("action") or "").upper()
            w = _fq_clamp(fv.get("setup_score"), 0.0, 100.0, 50.0)
            if act == "LONG":
                num += w
                n_long += 1
            elif act == "SHORT":
                num -= w
                n_short += 1
            den += w
        wdir = num / max(den, 1.0)
        sc = _fq_clamp(50.0 + 50.0 * wdir, 0.0, 100.0, 50.0)
        pillars.append({
            "id": "ai_desk",
            "label": "AI Trading Desk",
            "system": "Sys 12",
            "weight": CONSENSUS_WEIGHTS["ai_desk"],
            "available": True,
            "score": round(sc, 1),
            "risk_score": round(100.0 - sc, 1),
            "signal": _sig(sc),
            "summary": f"{n_long} LONG vs {n_short} SHORT (score-weighted)",
            "as_of": (ai_desk or {}).get("generated_at") or (ai_desk or {}).get("as_of_date"),
        })
    else:
        pillars.append({"id": "ai_desk", "label": "AI Trading Desk", "system": "Sys 12", "weight": CONSENSUS_WEIGHTS["ai_desk"], "available": False, "score": None, "risk_score": None, "signal": "MISSING", "summary": "Awaiting snapshot", "as_of": None})

    # Pillar 2: Sys 13 MedSoopa Quant Lab
    ms_hk = (medsoopa or {}).get("headline_kpis") or {}
    if ms_hk:
        sc = 75.0
        cont = str(ms_hk.get("spy_contagion") or "").upper()
        if cont == "CONTAGION_ALERT":
            sc -= 35.0
        elif "ELEV" in cont or "WARN" in cont:
            sc -= 15.0
        br = _fq_safe_float(ms_hk.get("spy_hawkes_br"), 0.35) or 0.35
        ha = _fq_safe_float(ms_hk.get("spy_hill_alpha"), 3.2) or 3.2
        sc -= _fq_clamp((br - 0.35) * 40.0, 0.0, 25.0, 0.0)
        sc -= _fq_clamp((3.2 - ha) * 10.0, 0.0, 15.0, 0.0)
        sc = _fq_clamp(sc, 0.0, 100.0, 50.0)
        pillars.append({
            "id": "medsoopa",
            "label": "MedSoopa Risk Lab",
            "system": "Sys 13",
            "weight": CONSENSUS_WEIGHTS["medsoopa"],
            "available": True,
            "score": round(sc, 1),
            "risk_score": round(100.0 - sc, 1),
            "signal": _sig(sc),
            "summary": f"{cont or 'NORMAL'} · Hawkes BR {br:.2f} · Hill α {ha:.2f}",
            "as_of": (medsoopa or {}).get("generated_at") or (medsoopa or {}).get("as_of_date"),
        })
    else:
        pillars.append({"id": "medsoopa", "label": "MedSoopa Risk Lab", "system": "Sys 13", "weight": CONSENSUS_WEIGHTS["medsoopa"], "available": False, "score": None, "risk_score": None, "signal": "MISSING", "summary": "Awaiting snapshot", "as_of": None})

    # Pillar 3: Sys 14 Global Free-Data Intel
    gi_comp = _fq_safe_float((global_intel or {}).get("composite_score"))
    if gi_comp is not None:
        sc = gi_comp
        liq_reg = str(((global_intel or {}).get("usd_liquidity") or {}).get("regime") or "").upper()
        if liq_reg == "EXPANDING":
            sc += 8.0
        elif liq_reg == "CONTRACTING":
            sc -= 10.0
        rib = str(((global_intel or {}).get("mempool") or {}).get("ribbon_status") or "").upper()
        if rib == "MINER_CAPITULATION":
            sc -= 6.0
        elif rib in ("EXPANSION", "HEALTHY"):
            sc += 4.0
        sc = _fq_clamp(sc, 0.0, 100.0, 50.0)
        fng = ((global_intel or {}).get("sentiment") or {}).get("fng_value")
        pillars.append({
            "id": "global_intel",
            "label": "Global Free Intel",
            "system": "Sys 14",
            "weight": CONSENSUS_WEIGHTS["global_intel"],
            "available": True,
            "score": round(sc, 1),
            "risk_score": round(100.0 - sc, 1),
            "signal": _sig(sc),
            "summary": f"Score {gi_comp:.0f} · Liq {liq_reg or '—'} · F&G {fng if fng is not None else '—'}",
            "as_of": (global_intel or {}).get("generated_at"),
        })
    else:
        pillars.append({"id": "global_intel", "label": "Global Free Intel", "system": "Sys 14", "weight": CONSENSUS_WEIGHTS["global_intel"], "available": False, "score": None, "risk_score": None, "signal": "MISSING", "summary": "Awaiting snapshot", "as_of": None})

    # Pillar 4: Sys 15 Whale & Gov Flows
    tic_gt = ((whale_flows or {}).get("tic_bonds") or {}).get("grand_total") or {}
    soma_rows = ((whale_flows or {}).get("fed_soma") or {}).get("rows") or []
    if tic_gt or soma_rows:
        sc = 50.0
        tic_12m = _fq_safe_float(tic_gt.get("chg_12m_pct"), 0.0) or 0.0
        sc += _fq_clamp(tic_12m * 4.0, -15.0, 15.0, 0.0)
        tot_soma = next((r for r in soma_rows if str(r.get("key") or "").lower() == "total"), {})
        soma_act = str(tot_soma.get("action") or "FLAT").upper()
        if soma_act == "QE_BUYING":
            sc += 12.0
        elif "QT" in soma_act:
            sc -= 12.0
        buys = (whale_flows or {}).get("consensus_buys") or []
        sells = (whale_flows or {}).get("consensus_sells") or []
        buy_m = _fq_safe_float((buys[0] if buys else {}).get("net_flow_m"), 0.0) or 0.0
        sell_m = _fq_safe_float((sells[0] if sells else {}).get("net_flow_m"), 0.0) or 0.0
        if abs(buy_m) + abs(sell_m) > 0:
            sc += _fq_clamp((buy_m + sell_m) / (abs(buy_m) + abs(sell_m)) * 15.0, -15.0, 15.0, 0.0)
        sc = _fq_clamp(sc, 0.0, 100.0, 50.0)
        pillars.append({
            "id": "whale_flows",
            "label": "Whale & Gov Flows",
            "system": "Sys 15",
            "weight": CONSENSUS_WEIGHTS["whale_flows"],
            "available": True,
            "score": round(sc, 1),
            "risk_score": round(100.0 - sc, 1),
            "signal": _sig(sc),
            "summary": f"TIC {tic_12m:+.2f}% YoY · SOMA {soma_act}",
            "as_of": (whale_flows or {}).get("fast_updated_at") or (whale_flows or {}).get("generated_at"),
        })
    else:
        pillars.append({"id": "whale_flows", "label": "Whale & Gov Flows", "system": "Sys 15", "weight": CONSENSUS_WEIGHTS["whale_flows"], "available": False, "score": None, "risk_score": None, "signal": "MISSING", "summary": "Awaiting snapshot", "as_of": None})

    # Pillar 5: Sys 16 Frontier Quant Lab
    fq_hk = (frontier_quant or {}).get("headline_kpis") or {}
    if fq_hk:
        sc = 80.0
        ft5_pct = _fq_safe_float(fq_hk.get("ft5_pct"), 50.0) or 50.0
        cs5_val = _fq_safe_float(fq_hk.get("cs5_val"), 1.0) or 1.0
        if ft5_pct > 90.0:
            sc -= 30.0
        elif ft5_pct > 80.0:
            sc -= 18.0
        elif ft5_pct > 65.0:
            sc -= 8.0
        if ft5_pct > 80.0 and cs5_val <= 1.0:
            sc -= 15.0
        psy_cnt = int(_fq_clamp(fq_hk.get("psy_bubble_count"), 0, 20, 0))
        sc -= min(20.0, psy_cnt * 4.0)
        liq_assets = fq_hk.get("liquidity_stress_assets") or []
        liq_cnt = len(liq_assets) if isinstance(liq_assets, list) else int(_fq_clamp(liq_assets, 0, 10, 0))
        sc -= min(15.0, liq_cnt * 3.0)

        # Live feed overlay (CBOE + OFR)
        lmf = (frontier_quant or {}).get("live_macro_feeds") or {}
        ofr_fsi_v = _fq_safe_float(((lmf.get("ofr_stress_repo") or {}).get("fsi") or {}).get("fsi"))
        if ofr_fsi_v is not None:
            if ofr_fsi_v > 0.0:
                sc -= 10.0
            elif ofr_fsi_v < -1.0:
                sc += 5.0
        skew_v = _fq_safe_float((((lmf.get("cboe_vol_suite") or {}).get("indices") or {}).get("SKEW") or {}).get("value"))
        if skew_v is not None and skew_v > 145.0:
            sc -= 5.0
        v_ratio = _fq_safe_float(((lmf.get("cboe_vol_suite") or {}).get("ratios") or {}).get("vix_vix3m"))
        if v_ratio is not None and v_ratio > 1.0:
            sc -= 10.0
        sc = _fq_clamp(sc, 0.0, 100.0, 50.0)
        pillars.append({
            "id": "frontier_quant",
            "label": "Frontier Quant Lab",
            "system": "Sys 16",
            "weight": CONSENSUS_WEIGHTS["frontier_quant"],
            "available": True,
            "score": round(sc, 1),
            "risk_score": round(100.0 - sc, 1),
            "signal": _sig(sc),
            "summary": f"FT5 {ft5_pct:.0f}%ile · CS5 {cs5_val:.2f} · PSY {psy_cnt} · Stress {liq_cnt}",
            "as_of": (frontier_quant or {}).get("last_refresh_at") or (frontier_quant or {}).get("generated_at"),
        })
    else:
        pillars.append({"id": "frontier_quant", "label": "Frontier Quant Lab", "system": "Sys 16", "weight": CONSENSUS_WEIGHTS["frontier_quant"], "available": False, "score": None, "risk_score": None, "signal": "MISSING", "summary": "Awaiting snapshot", "as_of": None})

    avail = [p for p in pillars if p["available"] and p["score"] is not None]
    if avail:
        w_sum = sum(float(p["weight"]) for p in avail)
        consensus_score = sum(float(p["weight"]) * float(p["score"]) for p in avail) / w_sum
        scores = [float(p["score"]) for p in avail]
        spread = max(scores) - min(scores)
        bullish_n = sum(1 for s in scores if s >= 60.0)
        bearish_n = sum(1 for s in scores if s <= 40.0)
        neutral_n = len(scores) - bullish_n - bearish_n
    else:
        consensus_score = 50.0
        spread = 0.0
        bullish_n = bearish_n = neutral_n = 0

    systemic_risk = 100.0 - consensus_score
    if consensus_score >= 65.0:
        regime = "RISK_ON"
        budget = "85–100%"
    elif consensus_score >= 50.0:
        regime = "SELECTIVE_CONSTRUCTIVE"
        budget = "65–80%"
    elif consensus_score >= 35.0:
        regime = "MIXED_CAUTIOUS"
        budget = "40–60%"
    else:
        regime = "DEFENSIVE_RISK_OFF"
        budget = "15–35%"

    conflict_flag = bool(spread >= 35.0 or (bullish_n >= 1 and bearish_n >= 1))
    conflict_level = "HIGH" if (spread >= 45.0 or (bullish_n >= 2 and bearish_n >= 2)) else ("MODERATE" if conflict_flag else "LOW")

    fq_pillar = next((p for p in pillars if p["id"] == "frontier_quant"), {})
    return {
        "computed_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "consensus_score": round(consensus_score, 1),
        "conviction_score": round(consensus_score, 1),
        "systemic_risk_score": round(systemic_risk, 1),
        "frontier_risk_score": fq_pillar.get("risk_score"),
        "regime": regime,
        "risk_budget_pct": budget,
        "conflict_flag": conflict_flag,
        "conflict_level": conflict_level,
        "spread": round(spread, 1),
        "bullish_count": bullish_n,
        "bearish_count": bearish_n,
        "neutral_count": neutral_n,
        "available_count": len(avail),
        "total_pillars": len(pillars),
        "pillars": pillars,
        "formula": {
            "weights": dict(CONSENSUS_WEIGHTS),
            "scale": "0=Max Risk-Off, 50=Neutral, 100=Max Risk-On; systemic_risk_score = 100 - consensus_score",
            "thresholds": {"RISK_ON": 65, "SELECTIVE_CONSTRUCTIVE": 50, "MIXED_CAUTIOUS": 35, "DEFENSIVE_RISK_OFF": 0},
            "conflict_rule": "spread >= 35 OR (bullish >= 1 AND bearish >= 1); HIGH if spread >= 45 OR (bullish >= 2 AND bearish >= 2)",
        },
    }


# ===========================================================================
# System 17: QuantLeak Institutional Desk (Pure Python Stdlib, Zero Heavy Deps)
# Models: SqueezeMetrics DIX/GEX + CBOE BXM/PUT, Rough Volatility (H ~ 0.1 RFSV),
#         True CSCV PBO (Bailey-Borwein-Lopez de Prado 2014), Binance Volume-Clock VPIN,
#         Avellaneda-Stoikov (2008) / GLFT (2011) Quotes, Loss-Budget & 2x Cost Audit.
# ===========================================================================

_QL_UA = "AlphaVault-QuantLab/1.0 (+https://alpha-strategy-vault.vercel.app)"


def _ql_http_bytes(url: str, timeout: float = 6.0) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": _QL_UA})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def _ql_compute_vpin_from_klines(arr: list[Any], n_target_buckets: int = 100, vpin_win: int = 50) -> dict[str, Any]:
    vols: list[float] = []
    buys: list[float] = []
    closes: list[float] = []
    ts_list: list[int] = []
    for k in arr:
        try:
            v = float(k[5])
            b = float(k[9])
            c = float(k[4])
            if v >= 0.0 and c > 0.0:
                vols.append(v)
                buys.append(min(max(b, 0.0), v))
                closes.append(c)
                ts_list.append(int(k[0]))
        except Exception:
            continue
    total_v = sum(vols)
    if total_v <= 0.0 or len(vols) < 60:
        return {"ok": False, "error": "insufficient_klines"}
    V = total_v / float(n_target_buckets)
    buckets: list[tuple[float, float, float, int]] = []
    cur_v = 0.0
    cur_b = 0.0
    cur_s = 0.0
    for v, b, c, ts in zip(vols, buys, closes, ts_list):
        s_vol = max(v - b, 0.0)
        rem_v, rem_b, rem_s = v, b, s_vol
        while rem_v > 1e-12:
            need = V - cur_v
            if rem_v >= need:
                frac = need / rem_v
                cur_b += rem_b * frac
                cur_s += rem_s * frac
                buckets.append((abs(cur_b - cur_s) / V, (cur_b - cur_s) / V, c, ts))
                rem_v -= need
                rem_b *= (1.0 - frac)
                rem_s *= (1.0 - frac)
                cur_v = cur_b = cur_s = 0.0
            else:
                cur_v += rem_v
                cur_b += rem_b
                cur_s += rem_s
                break
    if len(buckets) < vpin_win:
        return {"ok": False, "error": "insufficient_buckets"}
    imbs = [b[0] for b in buckets]
    vpins: list[float] = []
    prices_out: list[float] = []
    times_out: list[str] = []
    for i in range(vpin_win, len(imbs) + 1):
        vpins.append(sum(imbs[i - vpin_win : i]) / float(vpin_win))
        prices_out.append(round(buckets[i - 1][2], 4))
        dt = datetime.fromtimestamp(buckets[i - 1][3] / 1000.0, tz=timezone.utc)
        times_out.append(dt.strftime("%m-%d %H:%M"))
    cur_vpin = vpins[-1]
    pct_rank = sum(1 for x in vpins if x <= cur_vpin) / float(len(vpins)) * 100.0
    tail10 = buckets[-10:]
    net_buy_10 = sum(b[1] for b in tail10) / float(len(tail10)) * 100.0
    if pct_rank >= 85.0:
        regime = "TOXIC_ALERT"
    elif pct_rank >= 65.0:
        regime = "ELEVATED"
    else:
        regime = "NORMAL"
    return {
        "ok": True,
        "buckets": len(buckets),
        "latest_price": round(closes[-1], 4),
        "latest_vpin": round(cur_vpin, 4),
        "pct_rank": round(pct_rank, 1),
        "min_vpin": round(min(vpins), 4),
        "max_vpin": round(max(vpins), 4),
        "net_buy_10bkt_pct": round(net_buy_10, 2),
        "toxicity_regime": regime,
        "series": {
            "times": times_out[-50:],
            "vpin": [round(x, 4) for x in vpins[-50:]],
            "price": prices_out[-50:],
        },
    }


def _ql_parse_cboe_close_csv(text: str) -> list[tuple[str, float]]:
    rows: list[tuple[str, float]] = []
    for i, raw in enumerate(text.splitlines()):
        ln = raw.strip()
        if not ln or i == 0:
            continue
        parts = ln.split(",")
        if len(parts) < 2:
            continue
        ds = parts[0].strip()
        try:
            if "/" in ds:
                m, d, y = ds.split("/")
                iso = f"{int(y):04d}-{int(m):02d}-{int(d):02d}"
            else:
                iso = ds[:10]
            val = float(parts[-1].strip())
            if math.isfinite(val) and val > 0:
                rows.append((iso, val))
        except Exception:
            continue
    rows.sort(key=lambda x: x[0])
    return rows


def _ql_cboe_stats(rows: list[tuple[str, float]]) -> dict[str, Any]:
    if len(rows) < 20:
        return {}
    last_date, last_val = rows[-1]
    prev_1y = rows[-253][1] if len(rows) >= 253 else rows[0][1]
    year = last_date[:4]
    ytd_base = next((v for d, v in rows if d[:4] == year), rows[0][1])
    ret_1y = (last_val / prev_1y - 1.0) * 100.0 if prev_1y > 0 else 0.0
    ret_ytd = (last_val / ytd_base - 1.0) * 100.0 if ytd_base > 0 else 0.0
    tail = rows[-253:]
    rets = [math.log(tail[i][1] / tail[i - 1][1]) for i in range(1, len(tail)) if tail[i - 1][1] > 0]
    mu = sum(rets) / len(rets) if rets else 0.0
    var = sum((r - mu) ** 2 for r in rets) / max(len(rets) - 1, 1)
    vol_ann = math.sqrt(max(var, 0.0)) * math.sqrt(252.0) * 100.0
    return {
        "as_of_date": last_date,
        "last": round(last_val, 2),
        "ret_1y_pct": round(ret_1y, 2),
        "ret_ytd_pct": round(ret_ytd, 2),
        "vol_1y_pct": round(vol_ann, 2),
    }


def _ql_dix_regime(dix_pct: float, gex_b: float) -> tuple[str, str]:
    if gex_b < 0.0:
        g_reg = "NEGATIVE_GAMMA_VOL_EXPANSION"
    elif gex_b >= 5.0:
        g_reg = "POSITIVE_GAMMA_PINNING"
    else:
        g_reg = "NEUTRAL_GAMMA"
    if dix_pct >= 45.0:
        d_reg = "DARK_POOL_ACCUM"
    elif dix_pct < 40.0:
        d_reg = "DISTRIBUTION"
    else:
        d_reg = "NEUTRAL"
    return g_reg, d_reg


def fetch_quantleak_live_feeds_pure(timeout: float = 6.0) -> dict[str, Any]:
    """Fetch 4 fast zero-key QuantLeak feeds in parallel using pure Python stdlib."""
    t_start = time.time()
    latencies: dict[str, int] = {}

    def _get_dix() -> dict[str, Any]:
        t0 = time.time()
        try:
            txt = _ql_http_bytes("https://squeezemetrics.com/monitor/static/DIX.csv", timeout=timeout).decode("utf-8", errors="replace")
            rows: list[tuple[str, float, float, float]] = []
            for i, ln in enumerate(txt.splitlines()):
                if i == 0 or not ln.strip():
                    continue
                p = ln.split(",")
                if len(p) < 4:
                    continue
                try:
                    dt = p[0].strip()
                    px = float(p[1])
                    dx = float(p[2]) * 100.0
                    gx = float(p[3]) / 1e9
                    if math.isfinite(px) and math.isfinite(dx) and math.isfinite(gx):
                        rows.append((dt, px, dx, gx))
                except Exception:
                    continue
            latencies["dix_gex"] = int((time.time() - t0) * 1000)
            if len(rows) < 60:
                return {"status": "OFFLINE", "error": "few_rows"}
            rows.sort(key=lambda x: x[0])
            last_dt, last_px, last_dx, last_gx = rows[-1]
            # 252d percentile + 20d z-score
            win252 = rows[-252:]
            dx_pctile = sum(1 for r in win252 if r[2] <= last_dx) / float(len(win252)) * 100.0
            gx_pctile = sum(1 for r in win252 if r[3] <= last_gx) / float(len(win252)) * 100.0
            win20 = rows[-20:]
            dx_m20 = sum(r[2] for r in win20) / float(len(win20))
            dx_sd20 = math.sqrt(max(sum((r[2] - dx_m20) ** 2 for r in win20) / float(len(win20)), 1e-9))
            dx_z20 = (last_dx - dx_m20) / dx_sd20
            gx_reg, dx_reg = _ql_dix_regime(last_dx, last_gx)
            # Downsample 2020..latest to ~350 points for lean JSON
            modern = [r for r in rows if r[0] >= "2020-01-01"]
            step = max(1, len(modern) // 350)
            sampled = modern[::step]
            if sampled[-1][0] != modern[-1][0]:
                sampled.append(modern[-1])
            return {
                "status": "LIVE",
                "as_of_date": last_dt,
                "n_rows": len(rows),
                "start_date": rows[0][0],
                "latest_price": round(last_px, 2),
                "dix_pct": round(last_dx, 2),
                "dix_pctile_1y": round(dx_pctile, 1),
                "dix_z20": round(dx_z20, 2),
                "dix_regime": dx_reg,
                "gex_b": round(last_gx, 2),
                "gex_pctile_1y": round(gx_pctile, 1),
                "gex_regime": gx_reg,
                "series": {
                    "dates": [r[0] for r in sampled],
                    "price": [round(r[1], 2) for r in sampled],
                    "dix_pct": [round(r[2], 2) for r in sampled],
                    "gex_b": [round(r[3], 2) for r in sampled],
                },
            }
        except Exception as exc:
            latencies["dix_gex"] = int((time.time() - t0) * 1000)
            return {"status": "OFFLINE", "error": str(exc)[:140]}

    def _get_cboe_vrp() -> dict[str, Any]:
        t0 = time.time()
        try:
            bxm_txt = _ql_http_bytes("https://cdn.cboe.com/api/global/us_indices/daily_prices/BXM_History.csv", timeout=timeout).decode("utf-8", errors="replace")
            put_txt = _ql_http_bytes("https://cdn.cboe.com/api/global/us_indices/daily_prices/PUT_History.csv", timeout=timeout).decode("utf-8", errors="replace")
            bxm = _ql_cboe_stats(_ql_parse_cboe_close_csv(bxm_txt))
            put = _ql_cboe_stats(_ql_parse_cboe_close_csv(put_txt))
            latencies["cboe_bxm_put"] = int((time.time() - t0) * 1000)
            if not bxm and not put:
                return {"status": "OFFLINE", "error": "empty_csv"}
            return {"status": "LIVE", "as_of_date": bxm.get("as_of_date") or put.get("as_of_date"), "bxm": bxm, "put": put}
        except Exception as exc:
            latencies["cboe_bxm_put"] = int((time.time() - t0) * 1000)
            return {"status": "OFFLINE", "error": str(exc)[:140]}

    def _get_vpin() -> dict[str, Any]:
        t0 = time.time()
        syms = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "PAXGUSDT"]
        assets: dict[str, Any] = {}
        ok_n = 0
        for sym in syms:
            try:
                raw = _ql_http_bytes(f"https://api.binance.com/api/v3/klines?symbol={sym}&interval=5m&limit=1000", timeout=timeout)
                arr = json.loads(raw.decode("utf-8"))
                parsed = _ql_compute_vpin_from_klines(arr)
                if parsed.get("ok"):
                    assets[sym] = parsed
                    ok_n += 1
                else:
                    assets[sym] = {"ok": False, "error": parsed.get("error", "parse_err")}
            except Exception as exc:
                assets[sym] = {"ok": False, "error": str(exc)[:100]}
        latencies["binance_vpin"] = int((time.time() - t0) * 1000)
        return {
            "status": "LIVE" if ok_n > 0 else "OFFLINE",
            "ok_count": ok_n,
            "total": len(syms),
            "as_of_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "assets": assets,
        }

    with ThreadPoolExecutor(max_workers=3) as ex:
        f_dix = ex.submit(_get_dix)
        f_vrp = ex.submit(_get_cboe_vrp)
        f_vpin = ex.submit(_get_vpin)
        dix_res = f_dix.result()
        vrp_res = f_vrp.result()
        vpin_res = f_vpin.result()

    live_count = sum(1 for r in (dix_res, vrp_res, vpin_res) if r.get("status") == "LIVE")
    return {
        "updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "live_count": live_count,
        "total_live_groups": 3,
        "total_ms": int((time.time() - t_start) * 1000),
        "latencies_ms": latencies,
        "dix_gex": dix_res,
        "cboe_vrp": vrp_res,
        "vpin": vpin_res,
    }


def merge_quantleak_desk_live_pure(base_snap: dict[str, Any], live_feeds: dict[str, Any]) -> dict[str, Any]:
    out = json.loads(json.dumps(base_snap, allow_nan=False))
    dix_live = live_feeds.get("dix_gex") or {}
    vrp_live = live_feeds.get("cboe_vrp") or {}
    vpin_live = live_feeds.get("vpin") or {}

    dg = out.setdefault("dix_gex_vrp", {})
    if dix_live.get("status") == "LIVE":
        for k in ("status", "as_of_date", "n_rows", "start_date", "latest_price", "dix_pct", "dix_pctile_1y", "dix_z20", "dix_regime", "gex_b", "gex_pctile_1y", "gex_regime", "series"):
            if k in dix_live:
                dg[k] = dix_live[k]
        dg["from_cache"] = False
    else:
        dg["from_cache"] = True

    if vrp_live.get("status") == "LIVE":
        dg["bxm"] = vrp_live.get("bxm") or dg.get("bxm") or {}
        dg["put"] = vrp_live.get("put") or dg.get("put") or {}
        dg["vrp_status"] = "LIVE"
    else:
        dg["vrp_status"] = "CACHED"

    vf = out.setdefault("vpin_flow", {})
    if vpin_live.get("status") == "LIVE":
        old_assets = vf.get("assets") or {}
        new_assets: dict[str, Any] = {}
        for sym, v in (vpin_live.get("assets") or {}).items():
            if v.get("ok"):
                new_assets[sym] = v
            elif sym in old_assets:
                new_assets[sym] = {**old_assets[sym], "from_cache": True}
        vf["assets"] = new_assets
        vf["status"] = "LIVE"
        vf["ok_count"] = vpin_live.get("ok_count", len(new_assets))
        vf["total"] = vpin_live.get("total", 4)
        vf["as_of_utc"] = vpin_live.get("as_of_utc")
        vf["from_cache"] = False
    else:
        vf["from_cache"] = True

    # Count live feeds across the 4 adopted sources (DIX, CBOE BXM/PUT, Binance VPIN, + cached Ken French FF5+MOM)
    ff_live = 1 if (out.get("ken_french_alpha") or {}).get("as_of_date") else 0
    live_n = (1 if dix_live.get("status") == "LIVE" else 0) + (1 if vrp_live.get("status") == "LIVE" else 0) + (1 if vpin_live.get("status") == "LIVE" else 0) + ff_live

    out["live_status"] = {
        "updated_at": live_feeds.get("updated_at"),
        "live_count": live_n,
        "total_feeds": 4,
        "dynamic_live_groups": live_feeds.get("live_count", 0),
        "dynamic_total_groups": 3,
        "latencies_ms": live_feeds.get("latencies_ms") or {},
        "total_ms": live_feeds.get("total_ms", 0),
        "dix_gex": dix_live.get("status", "OFFLINE"),
        "cboe_vrp": vrp_live.get("status", "OFFLINE"),
        "binance_vpin": vpin_live.get("status", "OFFLINE"),
        "ken_french_ff5": "SNAPSHOT" if ff_live else "OFFLINE",
    }

    # Refresh headline KPIs
    hk = out.setdefault("headline_kpis", {})
    hk["dix_pct"] = dg.get("dix_pct")
    hk["gex_b"] = dg.get("gex_b")
    hk["gex_regime"] = dg.get("gex_regime")
    hk["live_feed_count"] = live_n
    best_vpin_sym, best_vpin_pct, best_vpin_val = "", -1.0, 0.0
    for sym, av in (vf.get("assets") or {}).items():
        pr = float(av.get("pct_rank") or 0.0)
        if pr > best_vpin_pct:
            best_vpin_pct = pr
            best_vpin_sym = sym
            best_vpin_val = float(av.get("latest_vpin") or 0.0)
    if best_vpin_sym:
        hk["max_vpin_sym"] = best_vpin_sym
        hk["max_vpin_pct"] = round(best_vpin_pct, 1)
        hk["max_vpin_val"] = round(best_vpin_val, 4)
    out["updated_at"] = live_feeds.get("updated_at")
    return out


def simulate_avellaneda_stoikov_pure(
    mid: float = 100.0,
    sigma_pct: float = 2.0,
    gamma: float = 0.1,
    kappa: float = 1.5,
    horizon_hrs: float = 1.0,
    inventory_q: int = 0,
    n_steps: int = 60,
    n_paths: int = 120,
    seed: int = 42,
) -> dict[str, Any]:
    """Pure-stdlib Avellaneda-Stoikov (2008) & GLFT (2011) market-making simulator."""
    s0 = max(1.0, min(1_000_000.0, float(mid)))
    sig_rel = max(0.001, min(0.50, float(sigma_pct) / 100.0))
    sigma_abs = s0 * sig_rel
    gam = max(0.005, min(5.0, float(gamma)))
    kap = max(0.1, min(20.0, float(kappa)))
    T = max(0.05, min(24.0, float(horizon_hrs)))
    q0 = max(-20, min(20, int(inventory_q)))
    steps = max(20, min(120, int(n_steps)))
    paths = max(30, min(200, int(n_paths)))

    # Normalize risk-aversion scale so quote spreads stay meaningful regardless of asset price magnitude (e.g. BTC 50k vs $100)
    gam_eff = gam / max((sigma_abs / 2.0) ** 2, 1e-6)
    kap_eff = kap * (2.0 / max(sigma_abs, 1e-6))

    # Closed-form quotes at t=0 for q in [-5..+5]
    def _quotes_at(s: float, q: int, rem_t: float) -> tuple[float, float, float, float]:
        r_price = s - q * gam_eff * (sigma_abs ** 2) * rem_t
        opt_spread = gam_eff * (sigma_abs ** 2) * rem_t + (2.0 / gam_eff) * math.log(1.0 + gam_eff / kap_eff)
        half = max(opt_spread * 0.5, s0 * 0.0001)
        return r_price, r_price - half, r_price + half, half

    r0, bid0, ask0, half0 = _quotes_at(s0, q0, T)
    # GLFT (2011) infinite-horizon stationary spread approximation
    glft_half = (1.0 / gam_eff) * math.log(1.0 + gam_eff / kap_eff) + 0.5 * math.sqrt(max((sigma_abs ** 2) * gam_eff / (2.0 * kap_eff * 1.0) * (1.0 + gam_eff / kap_eff) ** (1.0 + kap_eff / gam_eff), 0.0))
    skew_curve = []
    for qq in range(-5, 6):
        rq, bq, aq, _ = _quotes_at(s0, qq, T)
        skew_curve.append({
            "q": qq,
            "reservation": round(rq, 4),
            "bid": round(bq, 4),
            "ask": round(aq, 4),
            "skew_bps": round((rq - s0) / s0 * 10000.0, 2),
        })

    # Seeded Monte Carlo comparing Avellaneda-Stoikov vs Naive Symmetric quoting
    rng = random.Random(int(seed))
    dt = T / float(steps)
    sd_step = sigma_abs * math.sqrt(dt)
    A = 14.0  # baseline arrival intensity per hour

    as_pnls: list[float] = []
    sym_pnls: list[float] = []
    as_max_inv: list[int] = []
    sym_max_inv: list[int] = []
    as_fills_tot = 0
    sym_fills_tot = 0

    sample_t: list[float] = []
    sample_mid: list[float] = []
    sample_as_bid: list[float] = []
    sample_as_ask: list[float] = []
    sample_as_inv: list[int] = []
    sample_sym_inv: list[int] = []

    sym_half = half0  # fair matched base spread for apples-to-apples comparison

    for p_idx in range(paths):
        s = s0
        q_as, cash_as, mx_as = q0, 0.0, abs(q0)
        q_sy, cash_sy, mx_sy = q0, 0.0, abs(q0)
        for st in range(steps):
            rem = T - st * dt
            # AS quotes
            _, b_as, a_as, _ = _quotes_at(s, q_as, rem)
            d_b_as = max(s - b_as, 0.0)
            d_a_as = max(a_as - s, 0.0)
            p_b_as = min(0.95, A * math.exp(-kap_eff * d_b_as) * dt)
            p_a_as = min(0.95, A * math.exp(-kap_eff * d_a_as) * dt)
            if rng.random() < p_b_as:
                q_as += 1; cash_as -= b_as; as_fills_tot += 1
            if rng.random() < p_a_as:
                q_as -= 1; cash_as += a_as; as_fills_tot += 1
            if abs(q_as) > mx_as: mx_as = abs(q_as)

            # Symmetric quotes
            b_sy, a_sy = s - sym_half, s + sym_half
            p_sy = min(0.95, A * math.exp(-kap_eff * sym_half) * dt)
            if rng.random() < p_sy:
                q_sy += 1; cash_sy -= b_sy; sym_fills_tot += 1
            if rng.random() < p_sy:
                q_sy -= 1; cash_sy += a_sy; sym_fills_tot += 1
            if abs(q_sy) > mx_sy: mx_sy = abs(q_sy)

            if p_idx == 0:
                sample_t.append(round(st * dt, 3))
                sample_mid.append(round(s, 4))
                sample_as_bid.append(round(b_as, 4))
                sample_as_ask.append(round(a_as, 4))
                sample_as_inv.append(q_as)
                sample_sym_inv.append(q_sy)

            s = max(s0 * 0.1, s + rng.gauss(0.0, sd_step))

        as_pnls.append(cash_as + q_as * s)
        sym_pnls.append(cash_sy + q_sy * s)
        as_max_inv.append(mx_as)
        sym_max_inv.append(mx_sy)

    def _stats(xs: list[float], mx: list[int], fills: int) -> dict[str, Any]:
        m = sum(xs) / float(len(xs))
        v = sum((x - m) ** 2 for x in xs) / max(len(xs) - 1, 1)
        sd = math.sqrt(max(v, 1e-12))
        return {
            "mean_pnl": round(m, 4),
            "std_pnl": round(sd, 4),
            "pnl_over_risk": round(m / sd, 3),
            "avg_max_abs_inv": round(sum(mx) / float(len(mx)), 2),
            "avg_fills": round(fills / float(paths), 1),
        }

    as_st = _stats(as_pnls, as_max_inv, as_fills_tot)
    sy_st = _stats(sym_pnls, sym_max_inv, sym_fills_tot)
    return {
        "calc_type": "avellaneda_stoikov",
        "params": {"mid": s0, "sigma_pct": round(sig_rel * 100.0, 2), "gamma": gam, "kappa": kap, "horizon_hrs": T, "inventory_q": q0, "n_paths": paths},
        "quotes_t0": {
            "reservation_price": round(r0, 4),
            "bid": round(bid0, 4),
            "ask": round(ask0, 4),
            "half_spread_bps": round(half0 / s0 * 10000.0, 2),
            "full_spread_bps": round(2.0 * half0 / s0 * 10000.0, 2),
            "skew_bps": round((r0 - s0) / s0 * 10000.0, 2),
            "glft_half_spread_bps": round(glft_half / s0 * 10000.0, 2),
        },
        "comparison": {"avellaneda_stoikov": as_st, "naive_symmetric": sy_st},
        "skew_curve": skew_curve,
        "sample_path": {
            "t_hrs": sample_t,
            "mid": sample_mid,
            "as_bid": sample_as_bid,
            "as_ask": sample_as_ask,
            "as_inv": sample_as_inv,
            "sym_inv": sample_sym_inv,
        },
    }


def compute_rough_vol_rfsv_pure(snap: dict[str, Any], asset: str = "US500", h_override: float | None = None, horizon_days: int = 5) -> dict[str, Any]:
    series_map = ((snap.get("calc_presets") or {}).get("rough_vol_series")) or {}
    sym = str(asset or "US500").upper()
    if sym not in series_map:
        sym = next(iter(series_map.keys()), "")
    if not sym:
        raise ValueError("rough_vol_series missing from snapshot")
    log_sig = [float(x) for x in (series_map[sym].get("log_sig") or [])]
    dates = list(series_map[sym].get("dates") or [])
    if len(log_sig) < 80:
        raise ValueError(f"Insufficient series for {sym}")
    # Variogram scaling H estimate
    deltas = [1, 2, 3, 5, 10, 20, 40]
    qs = [0.5, 1.0, 1.5, 2.0, 3.0]
    xs = [math.log(d) for d in deltas]
    x_mean = sum(xs) / len(xs)
    x_den = sum((x - x_mean) ** 2 for x in xs)
    zeta: list[float] = []
    m2_log: list[float] = []
    for q in qs:
        mq = []
        for d in deltas:
            diffs = [abs(log_sig[i] - log_sig[i - d]) ** q for i in range(d, len(log_sig))]
            val = max(sum(diffs) / float(len(diffs)), 1e-12)
            mq.append(math.log(val))
        if q == 2.0:
            m2_log = mq
        y_mean = sum(mq) / len(mq)
        slope = sum((x - x_mean) * (y - y_mean) for x, y in zip(xs, mq)) / max(x_den, 1e-12)
        zeta.append(slope)
    H_est = sum(q * z for q, z in zip(qs, zeta)) / max(sum(q * q for q in qs), 1e-12)
    H_use = max(0.02, min(0.49, float(h_override))) if h_override is not None else max(0.02, min(0.49, H_est))
    hor = max(1, min(30, int(horizon_days)))
    # Power-law RFSV predictor kernel (Gatheral-Jaisson-Rosenbaum 2018 Eq 5.1)
    K = min(60, len(log_sig) - 1)
    w_raw = [((k + 0.5) ** (-H_use - 0.5)) / (k + float(hor)) for k in range(K)]
    w_sum = sum(w_raw)
    w_rfsv = [w / w_sum for w in w_raw]
    rfsv_curve: list[float] = []
    for t in range(K, len(log_sig)):
        pred_ls = sum(w_rfsv[k] * log_sig[t - k] for k in range(K))
        rfsv_curve.append(round(math.exp(pred_ls) * math.sqrt(252.0) * 100.0, 2))
    realized_ann = [round(math.exp(log_sig[t]) * math.sqrt(252.0) * 100.0, 2) for t in range(K, len(log_sig))]
    dt_out = dates[K:] if len(dates) == len(log_sig) else [str(i) for i in range(len(rfsv_curve))]
    # Scaling line R^2 for q=2
    ym2 = sum(m2_log) / len(m2_log)
    s2 = sum((x - x_mean) * (y - ym2) for x, y in zip(xs, m2_log)) / max(x_den, 1e-12)
    b2 = ym2 - s2 * x_mean
    ss_res = sum((y - (s2 * x + b2)) ** 2 for x, y in zip(xs, m2_log))
    ss_tot = sum((y - ym2) ** 2 for y in m2_log)
    r2_scale = 1.0 - ss_res / max(ss_tot, 1e-12)
    return {
        "calc_type": "rough_vol",
        "asset": sym,
        "h_estimated": round(H_est, 4),
        "h_used": round(H_use, 4),
        "horizon_days": hor,
        "scaling_r2": round(r2_scale, 4),
        "latest_rv_ann_pct": realized_ann[-1],
        "forecast_ann_pct": rfsv_curve[-1],
        "variogram": {
            "log_delta": [round(x, 3) for x in xs],
            "deltas": deltas,
            "log_m2": [round(y, 4) for y in m2_log],
            "fit_line": [round(s2 * x + b2, 4) for x in xs],
            "zeta_q": [{"q": q, "zeta": round(z, 4)} for q, z in zip(qs, zeta)],
        },
        "forecast_series": {
            "dates": dt_out[-120:],
            "realized_vol_pct": realized_ann[-120:],
            "rfsv_vol_pct": rfsv_curve[-120:],
        },
    }


def compute_cscv_pbo_pure(snap: dict[str, Any], cohort: str = "passed", s_blocks: int = 12) -> dict[str, Any]:
    cb = ((snap.get("calc_presets") or {}).get("cscv_blocks")) or {}
    strats = cb.get("strategies") or []
    S_full = int(cb.get("s_blocks") or 12)
    blk_len = int(cb.get("blk_len") or 26)
    coh = str(cohort or "passed").strip().lower()
    if coh == "passed":
        sel = [x for x in strats if x.get("passed")]
    elif coh == "failed":
        sel = [x for x in strats if not x.get("passed")]
    elif coh == "all":
        sel = list(strats)
    else:
        sel = [x for x in strats if str(x.get("branch") or "").lower() == coh]
        if len(sel) < 3:
            sel = list(strats)
            coh = "all"
    N = len(sel)
    if N < 3:
        raise ValueError("Need at least 3 strategies for CSCV PBO")
    S_req = int(s_blocks or 12)
    if S_req not in (8, 10, 12):
        S_req = 12
    S_use = min(S_req, S_full)
    if S_use % 2 == 1:
        S_use -= 1
    b_sums = [[float(v) for v in st["sum"][:S_use]] for st in sel]
    b_sqs = [[float(v) for v in st["sq"][:S_use]] for st in sel]
    tot_sums = [sum(row) for row in b_sums]
    tot_sqs = [sum(row) for row in b_sqs]
    half_T = float((S_use // 2) * blk_len)
    ann_fac = math.sqrt(26.0)
    logits: list[float] = []
    is_srs: list[float] = []
    oos_srs: list[float] = []
    for combo in itertools.combinations(range(S_use), S_use // 2):
        best_i = 0
        best_is = -1e18
        oos_vals: list[float] = []
        for i in range(N):
            bs = b_sums[i]
            bq = b_sqs[i]
            is_s = sum(bs[k] for k in combo)
            is_q = sum(bq[k] for k in combo)
            oos_s = tot_sums[i] - is_s
            oos_q = tot_sqs[i] - is_q
            is_m = is_s / half_T
            is_v = max(is_q / half_T - is_m * is_m, 1e-12)
            sr_is = is_m / math.sqrt(is_v) * ann_fac
            if sr_is > best_is:
                best_is = sr_is
                best_i = i
            om = oos_s / half_T
            ov = max(oos_q / half_T - om * om, 1e-12)
            oos_vals.append(om / math.sqrt(ov) * ann_fac)
        winner_oos = oos_vals[best_i]
        rank = sum(1 for v in oos_vals if v <= winner_oos) / float(N + 1)
        rank = min(max(rank, 1e-4), 1.0 - 1e-4)
        logits.append(math.log(rank / (1.0 - rank)))
        is_srs.append(best_is)
        oos_srs.append(winner_oos)
    logits_sorted = sorted(logits)
    mid_n = len(logits_sorted)
    med_logit = logits_sorted[mid_n // 2] if mid_n % 2 == 1 else 0.5 * (logits_sorted[mid_n // 2 - 1] + logits_sorted[mid_n // 2])
    pbo_pct = sum(1 for x in logits if x <= 0.0) / float(mid_n) * 100.0
    prob_neg = sum(1 for x in oos_srs if x < 0.0) / float(mid_n) * 100.0
    # 12-bin histogram of logits in [-6, +6]
    lo, hi, nb = -6.0, 6.0, 12
    step = (hi - lo) / float(nb)
    counts = [0] * nb
    for x in logits:
        idx = int((max(lo, min(hi - 1e-9, x)) - lo) / step)
        counts[idx] += 1
    labels = [f"{lo + i*step:+.0f}..{lo + (i+1)*step:+.0f}" for i in range(nb)]
    return {
        "calc_type": "cscv_pbo",
        "cohort": coh,
        "n_strategies": N,
        "s_blocks": S_use,
        "n_splits": mid_n,
        "pbo_pct": round(pbo_pct, 1),
        "median_logit": round(med_logit, 3),
        "avg_is_sr": round(sum(is_srs) / float(mid_n), 2),
        "avg_oos_sr": round(sum(oos_srs) / float(mid_n), 2),
        "prob_oos_neg_pct": round(prob_neg, 1),
        "logit_hist": {"labels": labels, "counts": counts},
    }


def compute_quantleak_risk_audit_pure(
    equity_usd: float = 100000.0,
    risk_pct: float = 1.0,
    entry_price: float = 100.0,
    stop_price: float = 95.0,
    gap_mult: float = 1.5,
    base_sharpe: float = 1.10,
    ann_vol_pct: float = 14.0,
    annual_turnover: float = 4.0,
    base_cost_bps: float = 10.0,
    short_alloc_pct: float = 25.0,
    borrow_apr_pct: float = 3.0,
) -> dict[str, Any]:
    """QuantLeak /prompts Loss-Budget Position Sizer + 1x vs 2x Cost & Borrow Stress."""
    eq = max(100.0, min(1e9, float(equity_usd)))
    rp = max(0.05, min(20.0, float(risk_pct)))
    ep = max(0.0001, float(entry_price))
    sp = max(0.0001, float(stop_price))
    dist = abs(ep - sp)
    if dist < ep * 1e-6:
        raise ValueError("Stop price must differ from entry price")
    gm = max(1.0, min(10.0, float(gap_mult)))
    risk_usd = eq * (rp / 100.0)
    shares = risk_usd / dist
    notional = shares * ep
    leverage_implied = notional / eq
    gap_loss_usd = risk_usd * gm
    gap_loss_pct = (gap_loss_usd / eq) * 100.0
    direction = "LONG" if ep > sp else "SHORT"

    sr0 = max(-3.0, min(6.0, float(base_sharpe)))
    vol = max(1.0, min(150.0, float(ann_vol_pct)))
    turn = max(0.0, min(500.0, float(annual_turnover)))
    cbps = max(0.0, min(200.0, float(base_cost_bps)))
    sh_wt = max(0.0, min(200.0, float(short_alloc_pct))) / 100.0
    br_apr = max(0.0, min(50.0, float(borrow_apr_pct)))

    base_drag_pct = turn * 2.0 * (cbps / 100.0)  # round-trip bps -> %
    stress_2x_drag_pct = 2.0 * base_drag_pct
    borrow_drag_pct = sh_wt * br_apr
    # Incremental drag above 1x base cost when testing 2x + borrow
    extra_sr_drag_2x = (base_drag_pct + borrow_drag_pct) / vol
    net_sr_1x = sr0 - (base_drag_pct / vol)
    net_sr_2x_borrow = sr0 - extra_sr_drag_2x - (base_drag_pct / vol)
    survives = net_sr_2x_borrow >= 0.55 and gap_loss_pct <= 5.0

    return {
        "calc_type": "risk_audit",
        "position_sizing": {
            "direction": direction,
            "equity_usd": round(eq, 2),
            "risk_pct": round(rp, 2),
            "entry_price": round(ep, 4),
            "stop_price": round(sp, 4),
            "invalidation_dist_pct": round((dist / ep) * 100.0, 2),
            "stop_loss_usd": round(risk_usd, 2),
            "shares": round(shares, 4),
            "notional_usd": round(notional, 2),
            "implied_leverage": round(leverage_implied, 2),
            "gap_mult": round(gm, 2),
            "gap_stress_loss_usd": round(gap_loss_usd, 2),
            "gap_stress_pct": round(gap_loss_pct, 2),
        },
        "cost_borrow_stress": {
            "base_sharpe": round(sr0, 2),
            "ann_vol_pct": round(vol, 1),
            "annual_turnover": round(turn, 1),
            "base_cost_bps": round(cbps, 1),
            "base_drag_pct": round(base_drag_pct, 2),
            "stress_2x_drag_pct": round(stress_2x_drag_pct, 2),
            "borrow_drag_pct": round(borrow_drag_pct, 2),
            "total_stress_drag_pct": round(stress_2x_drag_pct + borrow_drag_pct, 2),
            "net_sharpe_1x": round(net_sr_1x, 2),
            "net_sharpe_2x_borrow": round(net_sr_2x_borrow, 2),
            "survives_kill_gate": survives,
            "kill_gate_note": "PASS (Net SR >= 0.55 & Gap Loss <= 5%)" if survives else "REVISE/KILL (Failed 2x Cost+Borrow or Gap Loss Gate)",
        },
    }


def run_quantleak_calc_pure(snap: dict[str, Any], payload: dict[str, Any]) -> dict[str, Any]:
    ct = str(payload.get("calc_type") or "avellaneda_stoikov").strip().lower()
    if ct == "avellaneda_stoikov":
        return simulate_avellaneda_stoikov_pure(
            mid=float(payload.get("mid", 100.0)),
            sigma_pct=float(payload.get("sigma_pct", 2.0)),
            gamma=float(payload.get("gamma", 0.1)),
            kappa=float(payload.get("kappa", 1.5)),
            horizon_hrs=float(payload.get("horizon_hrs", 1.0)),
            inventory_q=int(payload.get("inventory_q", 0)),
            n_steps=int(payload.get("n_steps", 60)),
            n_paths=int(payload.get("n_paths", 120)),
            seed=int(payload.get("seed", 42)),
        )
    if ct == "rough_vol":
        hv = payload.get("h_override")
        h_ov = None if hv in (None, "", "auto") else float(hv)
        return compute_rough_vol_rfsv_pure(
            snap,
            asset=str(payload.get("asset", "US500")),
            h_override=h_ov,
            horizon_days=int(payload.get("horizon_days", 5)),
        )
    if ct == "cscv_pbo":
        return compute_cscv_pbo_pure(
            snap,
            cohort=str(payload.get("cohort", "passed")),
            s_blocks=int(payload.get("s_blocks", 12)),
        )
    if ct == "risk_audit":
        return compute_quantleak_risk_audit_pure(
            equity_usd=float(payload.get("equity_usd", 100000.0)),
            risk_pct=float(payload.get("risk_pct", 1.0)),
            entry_price=float(payload.get("entry_price", 100.0)),
            stop_price=float(payload.get("stop_price", 95.0)),
            gap_mult=float(payload.get("gap_mult", 1.5)),
            base_sharpe=float(payload.get("base_sharpe", 1.10)),
            ann_vol_pct=float(payload.get("ann_vol_pct", 14.0)),
            annual_turnover=float(payload.get("annual_turnover", 4.0)),
            base_cost_bps=float(payload.get("base_cost_bps", 10.0)),
            short_alloc_pct=float(payload.get("short_alloc_pct", 25.0)),
            borrow_apr_pct=float(payload.get("borrow_apr_pct", 3.0)),
        )
    raise ValueError(f"Unsupported calc_type: {ct}")



