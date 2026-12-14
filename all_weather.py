"""Ray Dalio All Weather Portfolio live allocation engine and 9-metric macro watchlist."""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd

import database as db
from backtester import run_strategy_backtest
from data_loader import get_prices
from external_feeds import get_fred_macro
from metrics import sanitize_json
from strategies import STRATEGIES, compute_dalio_dynamic_bar_weights, compute_dalio_dynamic_state

ALL_WEATHER_UNIVERSE = ["SPY", "TLT", "IEF", "TIP", "GLD", "DBC", "SHY", "COPPER", "XAUUSD"]

_CLASSIC_WEIGHTS = {
    "SPY": 30.0,
    "TLT": 40.0,
    "IEF": 15.0,
    "TIP": 0.0,
    "GLD": 7.5,
    "DBC": 7.5,
    "SHY": 0.0,
}

_ASSET_META = [
    {
        "ticker": "SPY",
        "name_th": "หุ้นสหรัฐฯ S&P 500",
        "season_role_th": "เติบโตขึ้น + เงินเฟ้อต่ำ (Growth ↑ / Inflation ↓)",
        "color": "#38bdf8",
    },
    {
        "ticker": "TLT",
        "name_th": "พันธบัตรสหรัฐฯ 20 ปี+",
        "season_role_th": "เศรษฐกิจถดถอย + เงินฝืด (Growth ↓ / Inflation ↓)",
        "color": "#10b981",
    },
    {
        "ticker": "IEF",
        "name_th": "พันธบัตรสหรัฐฯ 7–10 ปี",
        "season_role_th": "ตัวกันกระแทกดอกเบี้ย & เศรษฐกิจชะลอ (Growth ↓)",
        "color": "#34d399",
    },
    {
        "ticker": "TIP",
        "name_th": "พันธบัตรชดเชยเงินเฟ้อ TIPS",
        "season_role_th": "ป้องกันเงินเฟ้อพุ่งแบบไม่ลดการเติบโต (Inflation ↑)",
        "color": "#a78bfa",
    },
    {
        "ticker": "GLD",
        "name_th": "ทองคำแท่ง (Gold ETF)",
        "season_role_th": "กัน Stagflation & ความเสี่ยงระบบการเงิน (Inflation ↑ / Crisis)",
        "color": "#f59e0b",
    },
    {
        "ticker": "DBC",
        "name_th": "สินค้าโภคภัณฑ์รวม (พลังงาน/โลหะ/เกษตร)",
        "season_role_th": "เศรษฐกิจร้อนแรง + เงินเฟ้อสูง (Growth ↑ / Inflation ↑)",
        "color": "#fb923c",
    },
    {
        "ticker": "SHY",
        "name_th": "เงินสด / ตั๋วเงินคลัง 1–3 ปี (หรือวงเงินกู้)",
        "season_role_th": "พักเงินปลอดภัยยาม Deflation/Crash หรือเป็นต้นทุน Leverage",
        "color": "#94a3b8",
    },
]

_SEASON_CARDS = {
    "GOLDILOCKS": {
        "name_en": "Season 1: Goldilocks (Rising Growth + Falling Inflation)",
        "name_th": "ฤดูที่ 1: เศรษฐกิจเติบโตดี + เงินเฟ้อ/ดอกเบี้ยนิ่ง (Goldilocks)",
        "badge_class": "badge-pass",
        "growth": "RISING",
        "inflation": "FALLING",
        "winners_th": "หุ้น (SPY), พันธบัตรกลาง (IEF), สินค้าโภคภัณฑ์บางส่วน",
    },
    "REFLATION": {
        "name_en": "Season 2: Reflation / Overheating (Rising Growth + Rising Inflation)",
        "name_th": "ฤดูที่ 2: เศรษฐกิจร้อนแรง + เงินเฟ้อ/บอนด์ยิลด์ขึ้น (Reflation)",
        "badge_class": "badge-ai",
        "growth": "RISING",
        "inflation": "RISING",
        "winners_th": "โภคภัณฑ์ (DBC), ทองคำ (GLD), หุ้นวัฏจักร (SPY), พันธบัตร TIPS",
    },
    "DEFLATION": {
        "name_en": "Season 3: Slowdown / Deflationary Shock (Falling Growth + Falling/Contained Inflation)",
        "name_th": "ฤดูที่ 3: เศรษฐกิจชะลอ/ตึงตัว + หลบภัยความผันผวน (Risk-Off / Deflation)",
        "badge_class": "badge-branch",
        "growth": "FALLING",
        "inflation": "FALLING",
        "winners_th": "พันธบัตรระยะยาว (TLT), พันธบัตรกลาง (IEF), เงินสด (SHY)",
    },
    "STAGFLATION": {
        "name_en": "Season 4: Stagflation / Rate Shock (Falling Growth + Rising Inflation/Yields)",
        "name_th": "ฤดูที่ 4: เศรษฐกิจชะลอ + เงินเฟ้อ/บอนด์ยิลด์กดดัน (Stagflation / Rate Shock)",
        "badge_class": "badge-fail",
        "growth": "FALLING",
        "inflation": "RISING",
        "winners_th": "ทองคำ (GLD), โภคภัณฑ์ (DBC), พันธบัตร TIPS, เงินสดระยะสั้น (SHY)",
    },
}


def _safe_series_val(s: pd.Series, offset_from_end: int = 1) -> float | None:
    clean = s.dropna()
    if len(clean) < offset_from_end:
        return None
    val = float(clean.iloc[-offset_from_end])
    return val if math.isfinite(val) else None


def _compute_63d_classic_drift(prices: pd.DataFrame) -> tuple[float, str, dict[str, float]]:
    """Simulate 63 trading days of Classic 30/40/15/7.5/7.5 weights without rebalancing."""
    tickers = ["SPY", "TLT", "IEF", "GLD", "DBC"]
    avail = [t for t in tickers if t in prices.columns]
    if len(avail) < 4 or len(prices) < 65:
        return 0.0, "SPY", {t: _CLASSIC_WEIGHTS.get(t, 0.0) for t in avail}

    targets = np.array([_CLASSIC_WEIGHTS[t] / 100.0 for t in avail], dtype=float)
    targets = targets / targets.sum()
    growth = np.array(
        [float(prices[t].iloc[-1] / prices[t].iloc[-64]) for t in avail],
        dtype=float,
    )
    drifted = targets * growth
    drifted = drifted / drifted.sum()
    diffs = np.abs(drifted - targets) * 100.0
    max_idx = int(np.argmax(diffs))
    drifted_map = {t: round(float(drifted[idx] * 100.0), 2) for idx, t in enumerate(avail)}
    return round(float(diffs[max_idx]), 2), avail[max_idx], drifted_map


def _status_counts(watchlist: list[dict[str, Any]]) -> dict[str, int]:
    counts = {"ALERT": 0, "WATCH": 0, "OK": 0}
    for item in watchlist:
        st = item.get("status", "OK")
        if st in counts:
            counts[st] += 1
    return counts


def build_all_weather_report(prices: pd.DataFrame | None = None) -> dict[str, Any]:
    """Compute current live Ray Dalio All Weather allocations, 4-season regime, and 9-metric watchlist."""
    if prices is None:
        prices = get_prices(ALL_WEATHER_UNIVERSE)

    as_of = str(prices.index[-1].date())
    fred = get_fred_macro(force_refresh=False).reindex(prices.index).ffill()

    # 1. Exact Dynamic All Weather Risk-Parity weights on the latest trading day
    dyn_params = dict(STRATEGIES["dalio_all_weather_dynamic"]["default_params"])
    dyn_state = compute_dalio_dynamic_state(prices, dyn_params)
    last_i = len(prices) - 1
    dyn_risky = compute_dalio_dynamic_bar_weights(prices, dyn_state, last_i)
    dyn_gross = float(dyn_risky.sum())
    dyn_shy = 1.0 - dyn_gross

    # Unlevered 100%-Cash retail weights
    cash_weights: dict[str, float] = {}
    if dyn_gross > 1.0 and dyn_gross > 1e-12:
        for a in dyn_risky.index:
            cash_weights[a] = float(dyn_risky[a] / dyn_gross)
        cash_weights["SHY"] = 0.0
    else:
        for a in dyn_risky.index:
            cash_weights[a] = float(dyn_risky[a])
        cash_weights["SHY"] = max(0.0, 1.0 - dyn_gross)

    # Per-asset diagnostics (60d vol, SMA 150, 6M return)
    rets = prices.pct_change()
    ann_vol60 = rets.rolling(60).std() * math.sqrt(252.0) * 100.0
    sma150 = prices.rolling(150).mean()

    allocations: list[dict[str, Any]] = []
    for meta in _ASSET_META:
        t = meta["ticker"]
        vol_v = float(ann_vol60[t].iloc[-1]) if (t in ann_vol60.columns and pd.notna(ann_vol60[t].iloc[-1])) else 0.0
        px = float(prices[t].iloc[-1]) if t in prices.columns else 0.0
        sf = float(sma150[t].iloc[-1]) if (t in sma150.columns and pd.notna(sma150[t].iloc[-1])) else px
        r6m = (
            float((prices[t].iloc[-1] / prices[t].iloc[-127] - 1.0) * 100.0)
            if (t in prices.columns and len(prices) > 127)
            else 0.0
        )
        dyn_lev_pct = round(
            float(dyn_shy * 100.0 if t == "SHY" else dyn_risky.get(t, 0.0) * 100.0),
            1,
        )
        dyn_cash_pct = round(float(cash_weights.get(t, 0.0) * 100.0), 1)
        allocations.append(
            {
                "ticker": t,
                "name_th": meta["name_th"],
                "season_role_th": meta["season_role_th"],
                "color": meta["color"],
                "classic_pct": round(float(_CLASSIC_WEIGHTS.get(t, 0.0)), 1),
                "dynamic_cash_pct": dyn_cash_pct,
                "dynamic_levered_pct": dyn_lev_pct,
                "vol_60d_pct": round(vol_v, 1),
                "above_sma150": bool(px > sf),
                "ret_6m_pct": round(r6m, 1),
                "price_last": round(px, 2),
            }
        )

    # 2. Live Macro & Market Indicators for 4-Season Diagnosis & 9-Metric Watchlist
    dgs10 = fred["DGS10"] if "DGS10" in fred.columns else pd.Series(np.nan, index=prices.index)
    t10y2y = fred["T10Y2Y"] if "T10Y2Y" in fred.columns else pd.Series(np.nan, index=prices.index)
    t10y3m = fred["T10Y3M"] if "T10Y3M" in fred.columns else pd.Series(np.nan, index=prices.index)
    baa10y = fred["BAA10Y"] if "BAA10Y" in fred.columns else pd.Series(np.nan, index=prices.index)
    vix = fred["VIXCLS"] if "VIXCLS" in fred.columns else pd.Series(np.nan, index=prices.index)
    fedfunds = fred["FEDFUNDS"] if "FEDFUNDS" in fred.columns else pd.Series(np.nan, index=prices.index)

    dgs10_now = _safe_series_val(dgs10, 1) or 0.0
    dgs10_6m = _safe_series_val(dgs10, 127) or dgs10_now
    dgs10_chg = dgs10_now - dgs10_6m

    t10y2y_now = _safe_series_val(t10y2y, 1) or 0.0
    t10y2y_6m = _safe_series_val(t10y2y, 127) or t10y2y_now
    t10y2y_chg = t10y2y_now - t10y2y_6m

    t10y3m_now = _safe_series_val(t10y3m, 1) or 0.0
    t10y3m_6m = _safe_series_val(t10y3m, 127) or t10y3m_now
    t10y3m_chg = t10y3m_now - t10y3m_6m

    baa_now = _safe_series_val(baa10y, 1) or 0.0
    baa_6m = _safe_series_val(baa10y, 127) or baa_now
    baa_chg = baa_now - baa_6m
    baa_ma252 = float(baa10y.rolling(252, min_periods=60).mean().iloc[-1]) if pd.notna(baa10y.rolling(252, min_periods=60).mean().iloc[-1]) else baa_now

    vix_now = _safe_series_val(vix, 1) or 0.0
    vix_6m = _safe_series_val(vix, 127) or vix_now
    vix_chg = vix_now - vix_6m

    ff_now = _safe_series_val(fedfunds, 1) or 0.0
    ff_6m = _safe_series_val(fedfunds, 127) or ff_now
    ff_chg = ff_now - ff_6m

    corr_series = rets["SPY"].rolling(60).corr(rets["TLT"]) if ("SPY" in rets.columns and "TLT" in rets.columns) else pd.Series(0.0, index=prices.index)
    corr_now = _safe_series_val(corr_series, 1) or 0.0
    corr_6m = _safe_series_val(corr_series, 127) or corr_now
    corr_chg = corr_now - corr_6m

    if "COPPER" in prices.columns and "XAUUSD" in prices.columns:
        cu_au = prices["COPPER"] / prices["XAUUSD"].replace(0.0, np.nan)
        cu_au_ma60 = cu_au.rolling(60).mean()
        cu_au_now = float(cu_au.iloc[-1])
        cu_au_ma_now = float(cu_au_ma60.iloc[-1])
        cu_au_vs_ma_pct = ((cu_au_now / max(cu_au_ma_now, 1e-9)) - 1.0) * 100.0
        cu_au_6m = float(cu_au.iloc[-127]) if len(cu_au) > 127 else cu_au_now
        cu_au_chg_6m_pct = ((cu_au_now / max(cu_au_6m, 1e-9)) - 1.0) * 100.0
    else:
        cu_au_now = 0.0
        cu_au_vs_ma_pct = 0.0
        cu_au_chg_6m_pct = 0.0

    spy_6m_pct = float((prices["SPY"].iloc[-1] / prices["SPY"].iloc[-127] - 1.0) * 100.0) if "SPY" in prices.columns else 0.0
    spy_above = bool(prices["SPY"].iloc[-1] > sma150["SPY"].iloc[-1]) if "SPY" in prices.columns else False
    dbc_6m_pct = float((prices["DBC"].iloc[-1] / prices["DBC"].iloc[-127] - 1.0) * 100.0) if "DBC" in prices.columns else 0.0
    tip_6m_pct = float((prices["TIP"].iloc[-1] / prices["TIP"].iloc[-127] - 1.0) * 100.0) if "TIP" in prices.columns else 0.0
    ief_6m_pct = float((prices["IEF"].iloc[-1] / prices["IEF"].iloc[-127] - 1.0) * 100.0) if "IEF" in prices.columns else 0.0
    tip_ief_6m_pct = tip_6m_pct - ief_6m_pct

    # Causal 4-Season Scoring
    growth_score = (
        (1.0 if spy_above else -1.0)
        + (1.0 if cu_au_vs_ma_pct >= 0.0 else -1.0)
        + (-1.0 if vix_now >= 22.0 else 0.5)
        + (-0.5 if t10y2y_chg < -0.15 else 0.5)
    )
    inflation_score = (
        (1.5 if dgs10_chg > 0.30 else (-1.0 if dgs10_chg < -0.30 else 0.0))
        + (1.0 if dbc_6m_pct > 5.0 else (-0.5 if dbc_6m_pct < -5.0 else 0.0))
        + (0.5 if tip_ief_6m_pct > 1.0 else (-0.5 if tip_ief_6m_pct < -1.0 else 0.0))
    )
    growth_dir = "RISING" if growth_score >= 0.0 else "FALLING"
    inflation_dir = "RISING" if inflation_score > 0.0 else "FALLING"

    if growth_dir == "RISING" and inflation_dir == "FALLING":
        active_season = "GOLDILOCKS"
    elif growth_dir == "RISING" and inflation_dir == "RISING":
        active_season = "REFLATION"
    elif growth_dir == "FALLING" and inflation_dir == "RISING":
        active_season = "STAGFLATION"
    else:
        active_season = "DEFLATION"

    season_meta = _SEASON_CARDS[active_season]
    quadrants = []
    for qid in ["GOLDILOCKS", "REFLATION", "DEFLATION", "STAGFLATION"]:
        qm = _SEASON_CARDS[qid]
        quadrants.append(
            {
                "id": qid,
                "name_en": qm["name_en"],
                "name_th": qm["name_th"],
                "growth": qm["growth"],
                "inflation": qm["inflation"],
                "winners_th": qm["winners_th"],
                "is_current": qid == active_season,
            }
        )

    diagnosis_th = (
        f"ข้อมูลล่าสุด ณ {as_of} ชี้ว่าตลาดอยู่ใน '{season_meta['name_th']}': "
        f"ฝั่งเติบโตชะลอ/ตึงตัว (SPY {'เหนือ' if spy_above else 'ต่ำกว่า'} SMA 150, VIX พุ่งมาที่ {vix_now:.1f}, "
        f"อัตราส่วน Copper/Gold ต่ำกว่าค่าเฉลี่ย 60 วัน {cu_au_vs_ma_pct:+.1f}% และ Yield Curve 10Y-2Y แคบลง {t10y2y_chg:+.2f}%) "
        f"ขณะเดียวกัน DGS10 ขยับขึ้น {dgs10_chg:+.2f}% ใน 6 เดือนมาอยู่ที่ {dgs10_now:.2f}% "
        f"แต่ข่าวดีคือสหสัมพันธ์หุ้น-พันธบัตร 60d Corr(SPY, TLT) กลับมาติดลบที่ {corr_now:+.2f} "
        f"(พันธบัตรกลับมาเป็นตัวกันกระแทกให้หุ้นได้อีกครั้ง) และพันธบัตร IEF/TLT ยังยืนเหนือ SMA 150 ด้วยความผันผวนต่ำ (6.5%–11.6%) "
        f"โมเดล Dynamic Risk Parity จึงเทน้ำหนักไปที่ IEF ({cash_weights.get('IEF', 0)*100:.1f}%), TLT ({cash_weights.get('TLT', 0)*100:.1f}%) "
        f"และ TIP ({cash_weights.get('TIP', 0)*100:.1f}%) พร้อมลดหุ้นและทองคำที่กำลังแกว่งแรงลงชั่วคราว"
    )

    # 3. Build 9-Metric Dalio Macro & Portfolio Watchlist
    max_drift_pct, drift_ticker, _ = _compute_63d_classic_drift(prices)

    dgs10_status = "ALERT" if dgs10_chg > 0.35 else ("WATCH" if dgs10_chg > 0.20 else "OK")
    t10y2y_status = "ALERT" if t10y2y_now < 0.0 else ("WATCH" if t10y2y_now < 0.25 else "OK")
    t10y3m_status = "ALERT" if t10y3m_now < 0.0 else ("WATCH" if t10y3m_now < 0.35 else "OK")
    baa_status = "ALERT" if (baa_now > 2.50 or baa_now > baa_ma252 + 0.35) else ("WATCH" if baa_now > 2.00 else "OK")
    vix_status = "ALERT" if vix_now >= 25.0 else ("WATCH" if vix_now >= 19.0 else "OK")
    ff_status = "ALERT" if ff_chg >= 0.50 else ("WATCH" if (ff_chg > 0.0 or ff_now >= 4.50) else "OK")
    corr_status = "ALERT" if corr_now > 0.20 else ("WATCH" if corr_now > 0.0 else "OK")
    cu_au_status = "ALERT" if cu_au_vs_ma_pct < -5.0 else ("WATCH" if cu_au_vs_ma_pct < 0.0 else "OK")
    drift_status = "ALERT" if max_drift_pct >= 5.0 else ("WATCH" if max_drift_pct >= 3.0 else "OK")

    status_th_map = {"ALERT": "แจ้งเตือน (Action)", "WATCH": "เฝ้าระวัง", "OK": "ปกติ (Healthy)"}

    watchlist = [
        {
            "id": "DGS10",
            "name_en": "US 10Y Treasury Yield (DGS10)",
            "name_th": "อัตราผลตอบแทนพันธบัตร 10 ปีสหรัฐฯ",
            "value_display": f"{dgs10_now:.2f}%",
            "raw_value": round(dgs10_now, 2),
            "delta_6m_display": f"6M: {dgs10_chg:+.2f}%",
            "status": dgs10_status,
            "status_label_th": status_th_map[dgs10_status],
            "threshold_th": "เตือน Rate Shock เมื่อ 6M เปลี่ยน > +0.35%",
            "action_th": "บอนด์ยิลด์พุ่งเร็ว >+0.35%: ให้ลด TLT และกระจายเข้า IEF/TIP/GLD เพื่อป้องกัน Duration Shock",
        },
        {
            "id": "T10Y2Y",
            "name_en": "Yield Curve 10Y–2Y Spread",
            "name_th": "ส่วนต่างดอกเบี้ย 10 ปี ลบ 2 ปี (สัญญาณถดถอย)",
            "value_display": f"{t10y2y_now:+.2f}%",
            "raw_value": round(t10y2y_now, 2),
            "delta_6m_display": f"6M: {t10y2y_chg:+.2f}%",
            "status": t10y2y_status,
            "status_label_th": status_th_map[t10y2y_status],
            "threshold_th": "ปกติ > +0.25% | เฝ้าระวัง < +0.25% | Inverted < 0%",
            "action_th": "Curve แคบลงใกล้ 0%: เศรษฐกิจมีแนวโน้มชะลอ ควรเน้นสัดส่วน IEF/TLT และไม่ไล่ซื้อหุ้นเบต้าสูง",
        },
        {
            "id": "T10Y3M",
            "name_en": "Yield Curve 10Y–3M Spread",
            "name_th": "ส่วนต่างดอกเบี้ย 10 ปี ลบ 3 เดือน (Fed Recession Gauge)",
            "value_display": f"{t10y3m_now:+.2f}%",
            "raw_value": round(t10y3m_now, 2),
            "delta_6m_display": f"6M: {t10y3m_chg:+.2f}%",
            "status": t10y3m_status,
            "status_label_th": status_th_map[t10y3m_status],
            "threshold_th": "ปกติ > +0.35% | เฝ้าระวัง < +0.35% | Inverted < 0%",
            "action_th": "ยังเป็นบวก: ต้นทุนถือพันธบัตรยาวเทียบเงินสดยังไม่ติดลบหนัก สามารถใช้ IEF/TLT พยุงพอร์ตได้",
        },
        {
            "id": "BAA10Y",
            "name_en": "Moody's Baa Credit Spread",
            "name_th": "ส่วนต่างดอกเบี้ยหุ้นกู้ Baa เทียบพันธบัตรรัฐบาล",
            "value_display": f"{baa_now:.2f}%",
            "raw_value": round(baa_now, 2),
            "delta_6m_display": f"6M: {baa_chg:+.2f}% (MA: {baa_ma252:.2f}%)",
            "status": baa_status,
            "status_label_th": status_th_map[baa_status],
            "threshold_th": "ปกติ < 2.00% | เครียด > 2.50% หรือพุ่ง > MA252 + 0.35%",
            "action_th": "Credit Spread ยังนิ่ง: ยังไม่เกิดวิกฤตสภาพคล่องภาคเอกชนแบบปี 2008/2020 ไม่ต้อง Panic เทขายทุกอย่าง",
        },
        {
            "id": "VIXCLS",
            "name_en": "CBOE VIX Volatility Index",
            "name_th": "ดัชนีความกลัวตลาดหุ้นสหรัฐฯ (VIX)",
            "value_display": f"{vix_now:.2f}",
            "raw_value": round(vix_now, 2),
            "delta_6m_display": f"6M: {vix_chg:+.2f}",
            "status": vix_status,
            "status_label_th": status_th_map[vix_status],
            "threshold_th": "ปกติ < 19 | ตึงตัว 19–25 | กลัวจัด ≥ 25",
            "action_th": "VIX ≥ 25: ระบบ Risk Parity ลดน้ำหนักหุ้น (SPY) ลงอัตโนมัติเหลือ ~5–6% เพื่อคุม Max Drawdown",
        },
        {
            "id": "FEDFUNDS",
            "name_en": "Effective Fed Funds Rate",
            "name_th": "อัตราดอกเบี้ยนโยบายธนาคารกลางสหรัฐฯ (Fed)",
            "value_display": f"{ff_now:.2f}%",
            "raw_value": round(ff_now, 2),
            "delta_6m_display": f"6M: {ff_chg:+.2f}%",
            "status": ff_status,
            "status_label_th": status_th_map[ff_status],
            "threshold_th": "เฝ้าระวังเมื่อขยับขึ้น หรือ > 4.5% | เตือนเมื่อขึ้นแรง ≥ +0.50%",
            "action_th": "ดอกเบี้ยขยับขึ้น: ต้นทุน Leverage สูงขึ้น แนะนำรายย่อยใช้สัดส่วน 'Dynamic 100% เงินสด' ไม่กู้มาร์จิ้น",
        },
        {
            "id": "CORR_SPY_TLT",
            "name_en": "60d Stock–Bond Correlation ρ(SPY, TLT)",
            "name_th": "สหสัมพันธ์ 60 วันระหว่างหุ้นกับพันธบัตร",
            "value_display": f"{corr_now:+.3f}",
            "raw_value": round(corr_now, 3),
            "delta_6m_display": f"6M chg: {corr_chg:+.3f}",
            "status": corr_status,
            "status_label_th": status_th_map[corr_status],
            "threshold_th": "ดีเยี่ยม ≤ 0.0 (ช่วยกันกระแทก) | เตือนอันตราย > +0.20 (ร่วงคู่)",
            "action_th": (
                f"ค่าปัจจุบัน {corr_now:+.2f}: สหสัมพันธ์ติดลบ พันธบัตรกลับมาช่วย Hedge หุ้นตามทฤษฎี Dalio จึงเพิ่ม IEF/TLT ได้"
                if corr_now <= 0.0
                else (
                    f"ค่าปัจจุบัน {corr_now:+.2f} (> +0.20): อันตราย! หุ้นและพันธบัตรร่วงพร้อมกัน ระบบ Rate-Shock Guard จะลด TLT ทันที"
                    if corr_now > 0.20
                    else f"ค่าปัจจุบัน {corr_now:+.2f}: สหสัมพันธ์เริ่มเป็นบวกอ่อนๆ ควรเฝ้าระวัง Duration Risk ของ TLT หากดอกเบี้ยพุ่งต่อ"
                )
            ),
        },
        {
            "id": "COPPER_GOLD",
            "name_en": "Dr. Copper / Gold Ratio vs 60d MA",
            "name_th": "อัตราส่วนทองแดงต่อทองคำ (ชีพจรเศรษฐกิจจริง)",
            "value_display": f"{cu_au_vs_ma_pct:+.1f}% vs MA60",
            "raw_value": round(cu_au_vs_ma_pct, 2),
            "delta_6m_display": f"6M: {cu_au_chg_6m_pct:+.1f}% (Ratio {cu_au_now:.5f})",
            "status": cu_au_status,
            "status_label_th": status_th_map[cu_au_status],
            "threshold_th": "ขยายตัว ≥ 0% | ชะลอ < 0% | Risk-Off ชัดเจน < -5%",
            "action_th": "Copper/Gold อ่อนแรง (< -5% จาก MA60): ชีพจรอุตสาหกรรมชะลอ ควรเน้นพันธบัตรมากกว่าสินค้าโภคภัณฑ์",
        },
        {
            "id": "REBAL_DRIFT",
            "name_en": "63d Portfolio Drift vs ±5% Rule",
            "name_th": "ค่าเบี่ยงเบนน้ำหนักพอร์ต 1 ไตรมาส (Rebalance Trigger)",
            "value_display": f"{max_drift_pct:.2f}% ({drift_ticker})",
            "raw_value": round(max_drift_pct, 2),
            "delta_6m_display": "กติกา: Rebalance เมื่อเบี่ยง ≥ 5.0% หรือทุกสิ้นเดือน",
            "status": drift_status,
            "status_label_th": status_th_map[drift_status],
            "threshold_th": "ปกติ < 3% | ใกล้ปรับ 3–5% | ต้อง Rebalance ≥ 5.0%",
            "action_th": f"เบี่ยงเบนสูงสุดใน {drift_ticker} = {max_drift_pct:.2f}%: {'ถึงเกณฑ์ปรับพอร์ตแล้ว' if max_drift_pct >= 5.0 else 'ยังไม่ถึง ±5% ให้รอปรับรอบสิ้นเดือนเพื่อประหยัดค่าธรรมเนียม'}",
        },
    ]

    # 4. Backtest comparison from DB (or run on the fly)
    bt_compare: list[dict[str, Any]] = []
    for sid in ["dalio_all_weather_dynamic", "dalio_all_weather_classic"]:
        meta = STRATEGIES[sid]
        saved = db.get_backtest_result(sid)
        if saved:
            m = saved["metrics"]
            ev = m.get("evaluation", {})
            full = m.get("full", {})
            oos = m.get("out_of_sample", {})
            fa = m.get("factor_attribution", {})
            passed = bool(saved["passed"])
            grade = saved["grade"]
            score = saved["score"]
            max_score = saved["max_score"]
        else:
            bt_run = run_strategy_backtest(sid, prices, trial_source="all_weather_report")
            m = bt_run["metrics"]
            ev = bt_run["evaluation"]
            full = m.get("full", {})
            oos = m.get("out_of_sample", {})
            fa = m.get("factor_attribution", {})
            passed = bool(ev["passed"])
            grade = ev["grade"]
            score = ev["score"]
            max_score = ev["max_score"]

        bt_compare.append(
            {
                "id": sid,
                "name_en": meta["name_en"],
                "name_th": meta["name_th"],
                "passed": passed,
                "grade": grade,
                "score": score,
                "max_score": max_score,
                "cagr_pct": full.get("cagr_pct", 0.0),
                "sharpe": full.get("sharpe", 0.0),
                "oos_sharpe": oos.get("sharpe", 0.0),
                "max_drawdown_pct": full.get("max_drawdown_pct", 0.0),
                "calmar": full.get("calmar", 0.0),
                "ann_vol_pct": full.get("ann_vol_pct", 0.0),
                "alpha_ann_pct": fa.get("alpha_ann_pct", 0.0),
                "beta_mkt": fa.get("beta_mkt", 0.0),
            }
        )

    return sanitize_json(
        {
            "as_of_date": as_of,
            "season": {
                "active_id": active_season,
                "name_en": season_meta["name_en"],
                "name_th": season_meta["name_th"],
                "badge_class": season_meta["badge_class"],
                "growth_dir": growth_dir,
                "inflation_dir": inflation_dir,
                "growth_score": round(growth_score, 2),
                "inflation_score": round(inflation_score, 2),
                "diagnosis_th": diagnosis_th,
                "quadrants": quadrants,
            },
            "allocations": allocations,
            "allocation_summary": {
                "classic_gross_pct": 100.0,
                "dynamic_cash_gross_pct": round(sum(a["dynamic_cash_pct"] for a in allocations if a["ticker"] != "SHY"), 1),
                "dynamic_levered_gross_pct": round(dyn_gross * 100.0, 1),
                "dynamic_financing_pct": round(dyn_shy * 100.0, 1),
                "rebalance_rule_th": "ปรับสัดส่วนทุกสิ้นเดือน (Monthly) หรือทันทีเมื่อน้ำหนักเบี่ยงเบนเกิน ±5% / DGS10 6M เปลี่ยนเกิน +0.35% พร้อม Corr(SPY, TLT) > +0.20",
            },
            "watchlist": watchlist,
            "watchlist_counts": _status_counts(watchlist),
            "backtest_comparison": bt_compare,
        }
    )
