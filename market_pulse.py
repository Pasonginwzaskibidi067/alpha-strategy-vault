"""Market Pulse, Macro Regime Compass, Multi-Asset Heatmap, Consensus & Strategy Arena."""

from __future__ import annotations

from datetime import datetime, timezone
import math
from typing import Any, Optional

import numpy as np
import pandas as pd

from config import BENCHMARK_TICKER, GICS_11_SECTORS
from data_loader import get_prices
import database as db
import external_feeds
from metrics import sanitize_json
import news_sentiment
import risk_overlays
from strategies import STRATEGIES

_INDICES_BONDS_SPEC = [
    ("SPY", "S&P 500 ETF", "US Equity"),
    ("QQQ", "Nasdaq-100 ETF", "US Tech"),
    ("DIA", "Dow Jones 30 ETF", "US Blue-Chip"),
    ("IWM", "Russell 2000 ETF", "US Small-Cap"),
    ("EFA", "Developed ex-US ETF", "Global DM"),
    ("EEM", "Emerging Markets ETF", "Global EM"),
    ("TLT", "US 20Y+ Treasury ETF", "Long Bond"),
    ("IEF", "US 7-10Y Treasury ETF", "Mid Bond"),
    ("LQD", "Investment Grade Credit", "IG Credit"),
    ("HYG", "High Yield Credit ETF", "HY Credit"),
    ("SHY", "US 1-3Y Treasury / Cash", "Cash / T-Bill"),
]

_COMM_FX_CRYPTO_SPEC = [
    ("XAUUSD", "Gold Spot (XAU/USD)", "Precious Metal"),
    ("XAGUSD", "Silver Spot (XAG/USD)", "Precious Metal"),
    ("USOIL", "WTI Crude Oil", "Energy"),
    ("COPPER", "Copper Futures", "Industrial"),
    ("NATGAS", "Natural Gas", "Energy"),
    ("AGRI", "Agriculture Basket (DBA)", "Agriculture"),
    ("EURUSD", "EUR / USD", "Forex Major"),
    ("GBPUSD", "GBP / USD", "Forex Major"),
    ("USDJPY", "USD / JPY", "Forex Major"),
    ("AUDUSD", "AUD / USD", "Forex Commodity"),
    ("BTCUSD", "Bitcoin Spot (24/7)", "Crypto Spot"),
    ("IBIT", "BlackRock Bitcoin ETF", "Crypto ETF"),
    ("MSTR", "MicroStrategy", "Crypto Equity"),
]


def _interp_score(val: Optional[float], x_points: list[float], y_points: list[float], default: float = 50.0) -> float:
    if val is None or not math.isfinite(float(val)):
        return default
    return float(np.interp(float(val), x_points, y_points))


def _compute_rsi14(series: pd.Series) -> float:
    if len(series) < 20:
        return 50.0
    delta = series.diff().dropna()
    if len(delta) < 14:
        return 50.0
    gain = delta.clip(lower=0.0)
    loss = (-delta).clip(lower=0.0)
    avg_gain = gain.ewm(alpha=1.0 / 14.0, adjust=False).mean().iloc[-1]
    avg_loss = loss.ewm(alpha=1.0 / 14.0, adjust=False).mean().iloc[-1]
    if avg_loss <= 1e-12:
        return 100.0 if avg_gain > 0.0 else 50.0
    rs = avg_gain / avg_loss
    return float(np.clip(100.0 - (100.0 / (1.0 + rs)), 0.0, 100.0))


def _asset_stats(series: pd.Series, ticker: str, name: str, group: str) -> Optional[dict[str, Any]]:
    s = pd.to_numeric(series, errors="coerce").dropna()
    s = s[s > 0.0]
    if len(s) < 5:
        return None

    last_px = float(s.iloc[-1])
    prev_px = float(s.iloc[-2]) if len(s) >= 2 else last_px
    chg_1d = ((last_px / prev_px) - 1.0) * 100.0 if prev_px > 0 else 0.0

    def _ret_back(bars: int) -> float:
        idx_pos = max(0, len(s) - 1 - bars)
        ref = float(s.iloc[idx_pos])
        return ((last_px / ref) - 1.0) * 100.0 if ref > 0 else 0.0

    chg_5d = _ret_back(5)
    chg_1m = _ret_back(21)
    chg_3m = _ret_back(63)

    cur_year = s.index[-1].year
    prev_year_s = s.loc[s.index.year < cur_year]
    if len(prev_year_s) > 0:
        ytd_ref = float(prev_year_s.iloc[-1])
    else:
        ytd_ref = float(s.iloc[0])
    chg_ytd = ((last_px / ytd_ref) - 1.0) * 100.0 if ytd_ref > 0 else 0.0

    win_252 = s.iloc[-min(252, len(s)) :]
    hi_52 = float(win_252.max())
    lo_52 = float(win_252.min())
    pos_52w = ((last_px - lo_52) / max(hi_52 - lo_52, 1e-9)) * 100.0

    sma50 = float(s.iloc[-min(50, len(s)) :].mean())
    sma200 = float(s.iloc[-min(200, len(s)) :].mean())
    dist_sma200 = ((last_px / sma200) - 1.0) * 100.0 if sma200 > 0 else 0.0

    decimals = 4 if (group.startswith("Forex") and "JPY" not in ticker and last_px < 10.0) else (3 if "JPY" in ticker else 2)
    return {
        "ticker": ticker,
        "name": name,
        "group": group,
        "price": round(last_px, decimals),
        "chg_1d": round(chg_1d, 2),
        "chg_5d": round(chg_5d, 2),
        "chg_1m": round(chg_1m, 2),
        "chg_3m": round(chg_3m, 2),
        "chg_ytd": round(chg_ytd, 2),
        "rsi14": round(_compute_rsi14(s), 1),
        "pos_52w_pct": round(float(np.clip(pos_52w, 0.0, 100.0)), 1),
        "above_sma50": bool(last_px >= sma50),
        "above_sma200": bool(last_px >= sma200),
        "dist_sma200_pct": round(dist_sma200, 2),
    }


def _extract_rob_fields(strat_id: str, bt: dict[str, Any], rob_map: dict[str, dict[str, Any]]) -> dict[str, Any]:
    raw_rob = rob_map.get(strat_id)
    if isinstance(raw_rob, dict) and isinstance(raw_rob.get("payload"), dict):
        rob = raw_rob["payload"]
    elif isinstance(raw_rob, dict) and raw_rob:
        rob = raw_rob
    else:
        rob = (bt.get("metrics") or {}).get("robustness") or {}
    sm = rob.get("summary") or {}
    mc = rob.get("mc_paths") or {}
    ed = rob.get("edge_test") or {}
    qm = rob.get("quant_metrics") or {}
    return {
        "rob_score": sm.get("score"),
        "rob_grade": sm.get("grade"),
        "smart_sharpe": ed.get("smart_sharpe"),
        "psr_0_pct": ed.get("psr_0_pct"),
        "sortino": qm.get("sortino"),
        "omega_ratio": qm.get("omega_ratio"),
        "cvar_95_daily_pct": qm.get("cvar_95_daily_pct"),
        "mc_dd_95_pct": mc.get("mdd_p95"),
        "half_kelly_x": qm.get("half_kelly_x"),
        "up_capture_pct": qm.get("up_capture_pct"),
        "down_capture_pct": qm.get("down_capture_pct"),
    }


def compute_macro_regime(
    prices: pd.DataFrame,
    fred_df: Optional[pd.DataFrame],
    saved_backtests: dict[str, dict[str, Any]],
    rob_map: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    """Compute composite Macro Regime Compass, 73-stock Breadth, and Top-5 matched strategies."""

    def _latest_fred(col: str) -> Optional[float]:
        if fred_df is None or fred_df.empty or col not in fred_df.columns:
            return None
        s = pd.to_numeric(fred_df[col], errors="coerce").dropna()
        return round(float(s.iloc[-1]), 3) if len(s) else None

    vix = _latest_fred("VIXCLS")
    t10y2y = _latest_fred("T10Y2Y")
    t10y3m = _latest_fred("T10Y3M")
    baa10y = _latest_fred("BAA10Y")
    dgs10 = _latest_fred("DGS10")
    fedfunds = _latest_fred("FEDFUNDS")

    # SPY trend & 20d realized volatility
    spy_dist_200 = 0.0
    spy_vol20 = 0.0
    spy_tlt_corr60 = 0.0
    if BENCHMARK_TICKER in prices.columns:
        spy_s = pd.to_numeric(prices[BENCHMARK_TICKER], errors="coerce").dropna()
        if len(spy_s) >= 30:
            sma200 = float(spy_s.iloc[-min(200, len(spy_s)) :].mean())
            spy_dist_200 = ((float(spy_s.iloc[-1]) / sma200) - 1.0) * 100.0 if sma200 > 0 else 0.0
            spy_ret = spy_s.pct_change().dropna()
            if len(spy_ret) >= 20:
                spy_vol20 = float(spy_ret.iloc[-20:].std(ddof=1) * math.sqrt(252.0) * 100.0)
            if "TLT" in prices.columns:
                tlt_ret = pd.to_numeric(prices["TLT"], errors="coerce").pct_change().dropna()
                pair = pd.concat([spy_ret, tlt_ret], axis=1, join="inner").dropna().iloc[-60:]
                if len(pair) >= 20 and pair.iloc[:, 0].std() > 1e-9 and pair.iloc[:, 1].std() > 1e-9:
                    spy_tlt_corr60 = float(pair.iloc[:, 0].corr(pair.iloc[:, 1]))

    # 73-stock 11-GICS Market Breadth
    sma50_hits = 0
    sma200_hits = 0
    n_measured = 0
    for sec in GICS_11_SECTORS:
        for sym in sec["tickers"]:
            if sym not in prices.columns:
                continue
            s = pd.to_numeric(prices[sym], errors="coerce").dropna()
            s = s[s > 0.0]
            if len(s) < 60:
                continue
            n_measured += 1
            px = float(s.iloc[-1])
            if px >= float(s.iloc[-min(50, len(s)) :].mean()):
                sma50_hits += 1
            if px >= float(s.iloc[-min(200, len(s)) :].mean()):
                sma200_hits += 1

    breadth_50 = round((sma50_hits / n_measured) * 100.0, 1) if n_measured else 50.0
    breadth_200 = round((sma200_hits / n_measured) * 100.0, 1) if n_measured else 50.0

    # 6 sub-scores [0..100]
    s_vix = _interp_score(vix, [12.0, 16.0, 20.0, 25.0, 35.0], [92.0, 82.0, 65.0, 40.0, 10.0], 60.0)
    s_yc = _interp_score(t10y2y, [-0.8, -0.2, 0.0, 0.5, 1.2], [15.0, 40.0, 55.0, 80.0, 92.0], 60.0)
    s_cr = _interp_score(baa10y, [1.3, 1.8, 2.3, 3.2, 4.5], [92.0, 80.0, 65.0, 32.0, 10.0], 65.0)
    s_tr = _interp_score(spy_dist_200, [-12.0, -3.0, 0.0, 4.0, 10.0], [10.0, 35.0, 55.0, 82.0, 94.0], 55.0)
    s_br = float(np.clip(breadth_200, 5.0, 95.0))
    s_hg = _interp_score(spy_tlt_corr60, [-0.4, -0.1, 0.15, 0.45], [88.0, 75.0, 55.0, 28.0], 60.0)

    regime_score = round(
        0.22 * s_vix + 0.14 * s_yc + 0.18 * s_cr + 0.22 * s_tr + 0.16 * s_br + 0.08 * s_hg,
        1,
    )

    if regime_score >= 70.0:
        regime_id = "RISK_ON_EXPANSION"
        regime_label = "Risk-On Expansion"
        regime_color = "#10b981"
        verdict_th = (
            f"ภาวะตลาดเปิดรับความเสี่ยงเต็มตัว (Regime {regime_score:.0f}/100): ความผันผวน VIX อยู่ในระดับคุมได้, "
            f"SPY อยู่ห่าง SMA200 {spy_dist_200:+.1f}% และ Breadth หุ้นเหนือ SMA200 สูงถึง {breadth_200:.0f}% — "
            "เหมาะกับกลยุทธ์ Momentum, 11-Sector Rotation, Kelly 1.0x และ Quant VI"
        )
        preferred_branches = {"momentum", "sector_equity", "multi_asset", "quant_vi"}
    elif regime_score >= 52.0:
        regime_id = "GOLDILOCKS_NEUTRAL"
        regime_label = "Balanced / Selective"
        regime_color = "#38bdf8"
        verdict_th = (
            f"ภาวะตลาดสมดุลและเลือกตัวเล่น (Regime {regime_score:.0f}/100): ปัจจัยมหภาคและ Credit Spread ยังเสถียร "
            f"(Breadth SMA200 = {breadth_200:.0f}%, VIX = {vix if vix is not None else '-'}) — "
            "เหมาะกับกลยุทธ์ Multi-Asset Dynamic, All Weather, Balanced Compounder และ Stock Selection งบแกร่ง"
        )
        preferred_branches = {"multi_asset", "risk_parity", "quant_vi", "sector_equity"}
    elif regime_score >= 35.0:
        regime_id = "CAUTIOUS_LATE_CYCLE"
        regime_label = "Cautious / Late-Cycle"
        regime_color = "#f59e0b"
        verdict_th = (
            f"ภาวะตลาดระมัดระวังปลายวัฏจักร (Regime {regime_score:.0f}/100): เริ่มเห็นแรงกดดันจากความผันผวนหรือความกว้างของตลาดที่แคบลง — "
            "ควรลด Leverage เน้นกลยุทธ์ All Weather Dynamic, Gold Macro Hedge, Defensive Trend และ Long-Short"
        )
        preferred_branches = {"risk_parity", "commodities", "exness_cfd", "multi_asset"}
    else:
        regime_id = "DEFENSIVE_RISK_OFF"
        regime_label = "Defensive / Risk-Off"
        regime_color = "#f43f5e"
        verdict_th = (
            f"ภาวะตลาดหลีกเลี่ยงความเสี่ยง (Regime {regime_score:.0f}/100): สัญญาณมหภาคและ Breadth อ่อนตัวชัดเจน — "
            "ควรเน้นรักษาเงินต้นด้วย Treasury/Cash, ทองคำ และกลยุทธ์ Long-Short ที่ไม่ผูกติดตลาดขาขึ้น"
        )
        preferred_branches = {"exness_cfd", "risk_parity", "commodities", "volatility"}

    picks: list[dict[str, Any]] = []
    for sid, meta in STRATEGIES.items():
        bt = saved_backtests.get(sid)
        if not bt:
            continue
        m_full = (bt.get("metrics") or {}).get("full") or {}
        rf = _extract_rob_fields(sid, bt, rob_map)
        rob_sc = float(rf.get("rob_score") or 50.0)
        branch_bonus = 12.0 if meta.get("branch_id") in preferred_branches else 0.0
        pass_bonus = 8.0 if bt.get("passed") else 0.0
        affinity = rob_sc + branch_bonus + pass_bonus
        picks.append(
            {
                "id": sid,
                "name_en": meta["name_en"],
                "name_th": meta["name_th"],
                "branch_id": meta.get("branch_id"),
                "passed": bool(bt.get("passed")),
                "rob_score": rf.get("rob_score"),
                "rob_grade": rf.get("rob_grade"),
                "sharpe": m_full.get("sharpe"),
                "cagr_pct": m_full.get("cagr_pct"),
                "max_dd_pct": m_full.get("max_drawdown_pct"),
                "_affinity": affinity,
                "reason_th": f"ตรงสภาวะ {regime_label} • Robustness {rf.get('rob_grade') or '-'} ({rob_sc:.0f}/100)",
            }
        )
    picks.sort(key=lambda x: x["_affinity"], reverse=True)
    for p in picks:
        p.pop("_affinity", None)

    macro_cards = [
        {
            "id": "vix",
            "label": "CBOE VIX (FRED)",
            "value": f"{vix:.2f}" if vix is not None else "-",
            "sub": f"Sub-score {s_vix:.0f}/100 • Realized 20d {spy_vol20:.1f}%",
            "tone": "good" if (vix or 20) <= 18 else ("warn" if (vix or 20) <= 25 else "bad"),
        },
        {
            "id": "yield_curve",
            "label": "US Yield Curve (10Y-2Y)",
            "value": f"{t10y2y:+.2f}%" if t10y2y is not None else "-",
            "sub": f"10Y-3M: {t10y3m:+.2f}% • 10Y: {dgs10:.2f}%" if (t10y3m is not None and dgs10 is not None) else "FRED Treasury Curve",
            "tone": "good" if (t10y2y or 0) > 0.1 else ("warn" if (t10y2y or 0) > -0.2 else "bad"),
        },
        {
            "id": "credit",
            "label": "BAA Credit Spread",
            "value": f"{baa10y:.2f}%" if baa10y is not None else "-",
            "sub": f"Fed Funds: {fedfunds:.2f}%" if fedfunds is not None else "Moody's Baa - 10Y Treasury",
            "tone": "good" if (baa10y or 2.0) <= 2.1 else ("warn" if (baa10y or 2.0) <= 3.0 else "bad"),
        },
        {
            "id": "spy_trend",
            "label": "S&P 500 vs SMA200",
            "value": f"{spy_dist_200:+.2f}%",
            "sub": f"Trend Score {s_tr:.0f}/100",
            "tone": "good" if spy_dist_200 >= 2.0 else ("warn" if spy_dist_200 >= -2.0 else "bad"),
        },
        {
            "id": "breadth",
            "label": f"11-GICS Breadth ({n_measured} หุ้น)",
            "value": f"{breadth_200:.1f}%",
            "sub": f"เหนือ SMA50: {breadth_50:.1f}% ({sma50_hits}/{n_measured})",
            "tone": "good" if breadth_200 >= 60 else ("warn" if breadth_200 >= 40 else "bad"),
        },
        {
            "id": "hedge",
            "label": "SPY / TLT 60D Corr",
            "value": f"{spy_tlt_corr60:+.2f}",
            "sub": "ยิ่งติดลบ พันธบัตรยิ่งกันพอร์ตได้ดี",
            "tone": "good" if spy_tlt_corr60 <= -0.05 else ("warn" if spy_tlt_corr60 <= 0.25 else "bad"),
        },
    ]

    return {
        "regime_id": regime_id,
        "regime_label": regime_label,
        "regime_color": regime_color,
        "regime_score": regime_score,
        "verdict_th": verdict_th,
        "fred": {
            "vix": vix,
            "t10y2y": t10y2y,
            "t10y3m": t10y3m,
            "baa10y": baa10y,
            "dgs10": dgs10,
            "fedfunds": fedfunds,
        },
        "breadth": {
            "n_stocks": n_measured,
            "above_sma50_pct": breadth_50,
            "above_sma200_pct": breadth_200,
            "spy_dist_sma200_pct": round(spy_dist_200, 2),
            "spy_vol20_pct": round(spy_vol20, 2),
            "spy_tlt_corr60": round(spy_tlt_corr60, 3),
        },
        "macro_cards": macro_cards,
        "regime_picks": picks[:5],
    }


def compute_asset_heatmap_and_sectors(prices: pd.DataFrame) -> dict[str, Any]:
    """Compute Multi-Asset Heatmap tables, 11-GICS Sector Breadth, and Top Movers."""
    indices_bonds = [
        item
        for sym, nm, grp in _INDICES_BONDS_SPEC
        if sym in prices.columns
        for item in [_asset_stats(prices[sym], sym, nm, grp)]
        if item is not None
    ]
    commodities_fx_crypto = [
        item
        for sym, nm, grp in _COMM_FX_CRYPTO_SPEC
        if sym in prices.columns
        for item in [_asset_stats(prices[sym], sym, nm, grp)]
        if item is not None
    ]

    # 11 Official GICS Sectors computed directly across the 73-stock universe + sector ETF when cached
    sectors: list[dict[str, Any]] = []
    stock_rows: list[dict[str, Any]] = []
    for sec in GICS_11_SECTORS:
        member_stats: list[dict[str, Any]] = []
        for sym in sec["tickers"]:
            if sym in prices.columns:
                st = _asset_stats(prices[sym], sym, sym, sec["name_en"])
                if st is not None:
                    member_stats.append(st)
                    stock_rows.append(st)
        if not member_stats:
            continue
        etf_sym = sec["etf"]
        etf_st = _asset_stats(prices[etf_sym], etf_sym, sec["name_en"], "Sector ETF") if etf_sym in prices.columns else None
        ref_rows = member_stats
        chg_1d = round(float(np.mean([x["chg_1d"] for x in ref_rows])), 2)
        chg_1m = round(float(np.mean([x["chg_1m"] for x in ref_rows])), 2)
        chg_ytd = round(float(np.mean([x["chg_ytd"] for x in ref_rows])), 2)
        sma50_pct = round(sum(1 for x in member_stats if x["above_sma50"]) / len(member_stats) * 100.0, 1)
        sma200_pct = round(sum(1 for x in member_stats if x["above_sma200"]) / len(member_stats) * 100.0, 1)
        avg_rsi = round(float(np.mean([x["rsi14"] for x in member_stats])), 1)
        leader = max(member_stats, key=lambda x: x["chg_1m"])
        sectors.append(
            {
                "id": sec["id"],
                "name_en": sec["name_en"],
                "name_th": sec["name_th"],
                "etf": etf_sym,
                "color": sec["color"],
                "n_stocks": len(member_stats),
                "chg_1d": etf_st["chg_1d"] if etf_st else chg_1d,
                "chg_1m": etf_st["chg_1m"] if etf_st else chg_1m,
                "chg_ytd": etf_st["chg_ytd"] if etf_st else chg_ytd,
                "basket_chg_1m": chg_1m,
                "basket_chg_ytd": chg_ytd,
                "above_sma50_pct": sma50_pct,
                "above_sma200_pct": sma200_pct,
                "avg_rsi14": avg_rsi,
                "leader_ticker": leader["ticker"],
                "leader_1m": leader["chg_1m"],
            }
        )
    sectors.sort(key=lambda x: x["chg_1m"], reverse=True)

    # Deduplicated pool for Top Gainers / Losers Movers
    by_sym: dict[str, dict[str, Any]] = {}
    for row in indices_bonds + commodities_fx_crypto + stock_rows:
        if row["ticker"] not in by_sym:
            by_sym[row["ticker"]] = row
    pool = list(by_sym.values())

    def _movers(field: str, n: int = 8) -> dict[str, list[dict[str, Any]]]:
        ordered = sorted(pool, key=lambda x: float(x.get(field) or 0.0), reverse=True)
        return {
            "gainers": ordered[:n],
            "losers": list(reversed(ordered[-n:])),
        }

    return {
        "indices_bonds": indices_bonds,
        "commodities_fx_crypto": commodities_fx_crypto,
        "sectors": sectors,
        "movers": {
            "1d": _movers("chg_1d"),
            "1m": _movers("chg_1m"),
            "ytd": _movers("chg_ytd"),
        },
        "total_assets_tracked": len(pool),
    }


def compute_consensus_allocation(
    saved_backtests: dict[str, dict[str, Any]],
    rob_map: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    """Aggregate live latest_weights across top passed & Grade A+/A strategies."""
    candidates: list[tuple[float, str, dict[str, Any]]] = []
    for sid, meta in STRATEGIES.items():
        bt = saved_backtests.get(sid)
        if not bt:
            continue
        rf = _extract_rob_fields(sid, bt, rob_map)
        rob_sc = float(rf.get("rob_score") or 0.0)
        is_top = bool(bt.get("passed")) or str(rf.get("rob_grade") or "") in {"A+", "A"}
        if is_top:
            candidates.append((rob_sc, sid, bt))

    if len(candidates) < 8:
        candidates = []
        for sid in STRATEGIES:
            bt = saved_backtests.get(sid)
            if bt:
                rf = _extract_rob_fields(sid, bt, rob_map)
                candidates.append((float(rf.get("rob_score") or 0.0), sid, bt))
        candidates.sort(key=lambda x: x[0], reverse=True)
        candidates = candidates[:15]

    agg: dict[str, dict[str, Any]] = {}
    n_sampled = len(candidates)
    for _, sid, bt in candidates:
        lw = (bt.get("metrics") or {}).get("latest_weights") or []
        entries: list[tuple[str, float]] = []
        if isinstance(lw, list):
            for row in lw:
                if isinstance(row, dict) and row.get("ticker") is not None:
                    entries.append((str(row["ticker"]).strip().upper(), float(row.get("weight_pct") or 0.0)))
        elif isinstance(lw, dict):
            for tk, wv in lw.items():
                w_num = float(wv or 0.0)
                if abs(w_num) <= 2.0:
                    w_num *= 100.0
                entries.append((str(tk).strip().upper(), w_num))

        seen_in_strat: set[str] = set()
        for sym, wpct in entries:
            if not sym or abs(wpct) < 1.0 or sym in seen_in_strat:
                continue
            seen_in_strat.add(sym)
            rec = agg.setdefault(
                sym,
                {"ticker": sym, "weights": [], "long_count": 0, "short_count": 0, "holders": []},
            )
            rec["weights"].append(wpct)
            if wpct >= 0.0:
                rec["long_count"] += 1
            else:
                rec["short_count"] += 1
            rec["holders"].append({"id": sid, "name_en": STRATEGIES[sid]["name_en"], "weight_pct": round(wpct, 1)})

    rows: list[dict[str, Any]] = []
    for sym, rec in agg.items():
        ws = rec["weights"]
        cnt = len(ws)
        rec["holders"].sort(key=lambda h: abs(h["weight_pct"]), reverse=True)
        rows.append(
            {
                "ticker": sym,
                "strategy_count": cnt,
                "long_count": rec["long_count"],
                "short_count": rec["short_count"],
                "pct_of_top_strategies": round(cnt / max(n_sampled, 1) * 100.0, 1),
                "avg_weight_pct": round(float(np.mean(ws)), 1),
                "avg_abs_weight_pct": round(float(np.mean([abs(x) for x in ws])), 1),
                "max_weight_pct": round(float(max(ws, key=abs)), 1),
                "strategies": rec["holders"][:5],
            }
        )
    rows.sort(key=lambda r: (r["strategy_count"], r["avg_abs_weight_pct"]), reverse=True)

    return {
        "n_strategies_sampled": n_sampled,
        "top_holdings": rows[:15],
    }


def compute_arena_dataset(
    saved_backtests: dict[str, dict[str, Any]],
    rob_map: dict[str, dict[str, Any]],
    target_points: int = 210,
) -> dict[str, Any]:
    """Build common-date aligned equity/DD curves & Quant metrics across all 54 strategies."""
    all_dates_set: set[str] = set()
    ref_dates: list[str] = []
    for sid, bt in saved_backtests.items():
        d_list = (bt.get("equity") or {}).get("dates") or []
        if len(d_list) > len(ref_dates):
            ref_dates = list(d_list)
        all_dates_set.update(d_list)

    if not ref_dates:
        ref_dates = sorted(all_dates_set)
    if not ref_dates:
        return {"dates": [], "strategies": []}

    n_ref = len(ref_dates)
    if n_ref > target_points:
        step = max(1, n_ref // target_points)
        grid_dates = ref_dates[::step]
        if grid_dates[-1] != ref_dates[-1]:
            grid_dates.append(ref_dates[-1])
    else:
        grid_dates = ref_dates

    strats_out: list[dict[str, Any]] = []
    for sid, meta in STRATEGIES.items():
        bt = saved_backtests.get(sid)
        if not bt:
            continue
        eq_obj = bt.get("equity") or {}
        src_dates = eq_obj.get("dates") or []
        src_vals = eq_obj.get("strategy_equity") or []
        if not src_dates or len(src_dates) != len(src_vals):
            continue

        # Forward-fill align onto common grid_dates
        aligned: list[Optional[float]] = []
        j = 0
        m = len(src_dates)
        first_src_d = src_dates[0]
        base_val: Optional[float] = None
        peak_val = 0.0
        dd_aligned: list[Optional[float]] = []
        for gd in grid_dates:
            if gd < first_src_d:
                aligned.append(None)
                dd_aligned.append(None)
                continue
            while j + 1 < m and src_dates[j + 1] <= gd:
                j += 1
            raw_v = float(src_vals[j])
            if base_val is None:
                base_val = raw_v if abs(raw_v) > 1e-9 else 100.0
            norm_v = round((raw_v / base_val) * 100.0, 2)
            peak_val = max(peak_val, norm_v)
            dd_v = round(((norm_v / peak_val) - 1.0) * 100.0, 2) if peak_val > 0 else 0.0
            aligned.append(norm_v)
            dd_aligned.append(dd_v)

        m_full = (bt.get("metrics") or {}).get("full") or {}
        m_oos = (bt.get("metrics") or {}).get("out_of_sample") or {}
        rf = _extract_rob_fields(sid, bt, rob_map)
        strats_out.append(
            {
                "id": sid,
                "name_en": meta["name_en"],
                "name_th": meta["name_th"],
                "branch_id": meta.get("branch_id"),
                "passed": bool(bt.get("passed")),
                "grade": bt.get("grade"),
                "rob_score": rf.get("rob_score"),
                "rob_grade": rf.get("rob_grade"),
                "cagr_pct": m_full.get("cagr_pct"),
                "sharpe": m_full.get("sharpe"),
                "oos_sharpe": m_oos.get("sharpe"),
                "max_dd_pct": m_full.get("max_drawdown_pct"),
                "calmar": m_full.get("calmar"),
                "smart_sharpe": rf.get("smart_sharpe"),
                "psr_0_pct": rf.get("psr_0_pct"),
                "sortino": rf.get("sortino"),
                "omega_ratio": rf.get("omega_ratio"),
                "cvar_95_daily_pct": rf.get("cvar_95_daily_pct"),
                "mc_dd_95_pct": rf.get("mc_dd_95_pct"),
                "half_kelly_x": rf.get("half_kelly_x"),
                "up_capture_pct": rf.get("up_capture_pct"),
                "down_capture_pct": rf.get("down_capture_pct"),
                "equity": aligned,
                "dd": dd_aligned,
            }
        )

    strats_out.sort(key=lambda x: float(x.get("rob_score") or 0.0), reverse=True)
    return {"dates": grid_dates, "strategies": strats_out}


def build_market_pulse_snapshot(
    prices: Optional[pd.DataFrame] = None,
    fred_df: Optional[pd.DataFrame] = None,
    saved_backtests: Optional[dict[str, dict[str, Any]]] = None,
    rob_map: Optional[dict[str, dict[str, Any]]] = None,
    include_news: bool = True,
) -> dict[str, Any]:
    """Assemble full Market Pulse, Macro Regime, Heatmap, Consensus & Arena report."""
    px = prices if prices is not None else get_prices()
    if fred_df is None:
        try:
            fred_df = external_feeds.get_fred_macro(force_refresh=False)
        except Exception:
            fred_df = None
    saved = saved_backtests if saved_backtests is not None else db.get_all_backtest_results()
    robs = rob_map if rob_map is not None else db.get_all_robustness_results()

    as_of_date = px.index[-1].strftime("%Y-%m-%d") if len(px) else ""
    macro_regime = compute_macro_regime(px, fred_df, saved, robs)
    market_map = compute_asset_heatmap_and_sectors(px)
    consensus = compute_consensus_allocation(saved, robs)
    arena = compute_arena_dataset(saved, robs)
    news_snap = news_sentiment.fetch_market_news(topic="market", limit=20) if include_news else None
    regime_allocation = risk_overlays.compute_regime_allocation_map(px, fred_df, saved, robs)
    asset_tail_corr = risk_overlays.compute_cross_asset_tail_correlation(px, tail_quantile=0.08)

    return sanitize_json(
        {
            "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "as_of_date": as_of_date,
            "macro_regime": macro_regime,
            "regime_allocation": regime_allocation,
            "asset_tail_correlation": asset_tail_corr,
            "market_map": market_map,
            "consensus": consensus,
            "arena": arena,
            "news_snapshot": news_snap,
        }
    )
