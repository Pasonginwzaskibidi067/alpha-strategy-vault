"""Pure-Stdlib Live Trading Cockpit Calculation Engine (Zero Heavy Dependencies).

Shared identically by Local Tornado (`app.py`) and Vercel Serverless (`api/index.py`).
Covers:
1. Daily Execution Trade Diff Ticket + CSV Export + Morning Brief Generator
2. Custom Macro Shock Simulator (Bucket sensitivities + USD/THB offset + Hedge prescription)
3. Thai Investor Tax, WHT, Irish UCITS & USD/THB FX Reality Simulator
4. Safe Natural-Language & YouTube oEmbed Rule-to-DSL Parser (ZERO eval/exec)
"""

from __future__ import annotations

from datetime import datetime, timezone
import json
import math
import random
import re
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
) -> dict[str, Any]:
    """Blend 2-5 strategies with deduplicated ticker holdings & crisis stats (pure stdlib)."""
    pairs = []
    for sid, wt in zip(strategy_ids or [], weights_pct or []):
        s = str(sid or "").strip()
        w = max(0.0, float(wt or 0.0))
        if s and w > 0.0 and s in strat_monthly_rets:
            pairs.append((s, w))
    pairs = pairs[:5]
    if len(pairs) < 2:
        # Fallback cleanly to single or error note
        if not pairs:
            return {"error": "select_at_least_2_strategies"}
    w_tot = sum(w for _, w in pairs) or 1.0
    norm_pairs = [(s, w / w_tot) for s, w in pairs]
    n = len(monthly_dates or [])
    if n < 12:
        return {"error": "insufficient_monthly_data"}

    fee_drag_m = max(0.0, float(rebal_fee_bps or 0.0)) / 10000.0 * 0.06  # ~6% avg monthly drift rebal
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
        r_spy = float(spy_rets[i]) if i < len(spy_rets) else 0.0
        blend_r.append(r_m)
        b_nav *= (1.0 + r_m)
        s_nav *= (1.0 + r_spy)
        if b_nav > b_pk:
            b_pk = b_nav
        b_nav_s.append(round(b_nav, 2))
        s_nav_s.append(round(s_nav, 2))
        b_dd_s.append(round((b_nav / b_pk - 1.0) * 100.0, 2))

    def _mstats(rs: list[float], navs: list[float]) -> dict[str, float]:
        k = len(rs)
        yrs = max(k / 12.0, 0.25)
        cagr = ((navs[-1] / 100.0) ** (1.0 / yrs) - 1.0) * 100.0
        mu = sum(rs) / k
        sd = math.sqrt(sum((x - mu) ** 2 for x in rs) / max(k - 1, 1))
        vol = sd * math.sqrt(12.0) * 100.0
        rf_list = [float(shy_rets[i]) if i < len(shy_rets) else 0.002 for i in range(k)]
        exc = [rs[i] - rf_list[i] for i in range(k)]
        mu_e = sum(exc) / k
        sd_e = math.sqrt(sum((x - mu_e) ** 2 for x in exc) / max(k - 1, 1))
        sr = (mu_e / sd_e) * math.sqrt(12.0) if sd_e > 1e-9 else 0.0
        down = [min(0.0, x) for x in exc]
        dd_sd = math.sqrt(sum(x * x for x in down) / k)
        sortino = (mu_e / dd_sd) * math.sqrt(12.0) if dd_sd > 1e-9 else 0.0
        pk = 100.0
        mdd = 0.0
        for v in navs:
            if v > pk:
                pk = v
            dd = (v / pk - 1.0) * 100.0
            if dd < mdd:
                mdd = dd
        calmar = cagr / abs(mdd) if abs(mdd) > 0.1 else 0.0
        return {
            "cagr_pct": round(cagr, 2),
            "vol_pct": round(vol, 2),
            "sharpe": round(sr, 2),
            "sortino": round(sortino, 2),
            "max_dd_pct": round(mdd, 2),
            "calmar": round(calmar, 2),
        }

    st_b = _mstats(blend_r, b_nav_s)
    st_s = _mstats([float(spy_rets[i]) if i < len(spy_rets) else 0.0 for i in range(n)], s_nav_s)

    def _window_ret(prefix_list: tuple[str, ...]) -> float:
        acc = 1.0
        cnt = 0
        for d, r in zip(monthly_dates, blend_r):
            if any(str(d).startswith(pf) for pf in prefix_list):
                acc *= (1.0 + r)
                cnt += 1
        return round((acc - 1.0) * 100.0, 2) if cnt else 0.0

    r_2022 = _window_ret(("2022-",))
    r_covid = _window_ret(("2020-02", "2020-03"))

    # Pairwise correlations & diversification benefit
    def _corr(a: list[float], b: list[float]) -> float:
        k = min(len(a), len(b))
        if k < 6:
            return 0.0
        ma = sum(a[:k]) / k
        mb = sum(b[:k]) / k
        num = sum((a[i] - ma) * (b[i] - mb) for i in range(k))
        da = math.sqrt(sum((a[i] - ma) ** 2 for i in range(k)))
        db = math.sqrt(sum((b[i] - mb) ** 2 for i in range(k)))
        return num / (da * db) if (da * db) > 1e-12 else 0.0

    pair_corrs = []
    for i in range(len(norm_pairs)):
        for j in range(i + 1, len(norm_pairs)):
            pair_corrs.append(_corr(strat_monthly_rets[norm_pairs[i][0]], strat_monthly_rets[norm_pairs[j][0]]))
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
        "summary_th": (
            f"พอร์ตผสม {len(norm_pairs)} กลยุทธ์: CAGR {st_b['cagr_pct']:.2f}% (SPY {st_s['cagr_pct']:.2f}%) | "
            f"Sharpe {st_b['sharpe']:.2f} | MaxDD {st_b['max_dd_pct']:.1f}% | ปี 2022 {r_2022:+.1f}% | "
            f"Avg Corr {avg_corr:.2f} ลดความผันผวนได้ {max(0.0, div_benefit_pct):.1f}% จากการกระจายกลยุทธ์"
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
