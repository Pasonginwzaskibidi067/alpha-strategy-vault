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
