"""Historical Crisis Replay & Thai Investor USD/THB FX + Tax Reality Lab."""

from __future__ import annotations

import math
from pathlib import Path
import time
from typing import Any, Optional

import numpy as np
import pandas as pd

import cockpit_pure
from config import DATA_DIR
from metrics import sanitize_json

USDTHB_HIST_CACHE_PATH = DATA_DIR / "usdthb_history_cache.csv"
_CACHE_TTL_SEC = 12 * 3600

# All 6 crises fall strictly inside 2012-2026 strategy evaluation curves (100% coverage)
CRISIS_EPISODES: list[dict[str, str]] = [
    {
        "id": "covid_2020",
        "name_en": "2020 COVID-19 Flash Crash",
        "name_th": "วิกฤตโควิด-19 (ก.พ. – ส.ค. 2020)",
        "start": "2020-02-12",
        "end": "2020-09-30",
        "desc_th": "หุ้นโลกดิ่ง -34% ใน 33 วันก่อนฟื้นตัวรูปตัว V จาก QE มหาศาล",
    },
    {
        "id": "inflation_2022",
        "name_en": "2022 Inflation & Rate-Hike Bear",
        "name_th": "ตลาดหมีเงินเฟ้อ & ดอกเบี้ยพุ่ง (2022)",
        "start": "2022-01-03",
        "end": "2023-06-30",
        "desc_th": "หุ้นและพันธบัตร (60/40) ร่วงหนักพร้อมกันในรอบหลายทศวรรษ",
    },
    {
        "id": "yen_carry_2024",
        "name_en": "2024 Yen Carry Unwind Shock",
        "name_th": "ช็อก Yen Carry Trade (ก.ค. – ต.ค. 2024)",
        "start": "2024-07-10",
        "end": "2024-11-15",
        "desc_th": "BOJ ขึ้นดอกเบี้ยกระทันหัน กด VIX พุ่งทะลุ 60 ชั่วคราว",
    },
    {
        "id": "q4_2018",
        "name_en": "2018 Q4 Fed Tightening & Volmageddon",
        "name_th": "เฟดขึ้นดอกเบี้ยปลายปี 2018 (Q4 2018)",
        "start": "2018-09-20",
        "end": "2019-06-30",
        "desc_th": "S&P 500 ปรับฐานเกือบ -20% จาก QT และสงครามการค้า",
    },
    {
        "id": "china_2015",
        "name_en": "2015–2016 China Deval & Oil Shock",
        "name_th": "วิกฤตลดค่าเงินหยวน & น้ำมันร่วง (2015–16)",
        "start": "2015-05-20",
        "end": "2016-08-31",
        "desc_th": "ตลาดไซด์เวย์-ปรับฐานยาวกว่า 1 ปีจากเศรษฐกิจจีนและน้ำมันดิบ",
    },
    {
        "id": "crypto_2022",
        "name_en": "2021–2023 Crypto Winter & FTX",
        "name_th": "ฤดูหนาวคริปโต & วิกฤต FTX (2021–23)",
        "start": "2021-11-08",
        "end": "2023-12-29",
        "desc_th": "BTC ร่วงกว่า -75% ทดสอบกลยุทธ์ที่ถือ Crypto/Tech ร่วมด้วย",
    },
]

REPLAY_PORTFOLIOS: list[tuple[str, str, str]] = [
    ("apex_velocity_surge_1x", "Velocity Surge 1.0x", "#f97316"),
    ("apex_kelly_etf_1x", "Apex Kelly ETF 1.0x", "#10b981"),
    ("quant_vi_quality_compounder", "Quant VI 1.0x", "#a855f7"),
    ("dalio_all_weather_dynamic", "All Weather Dynamic", "#06b6d4"),
    ("ext_haa_balanced", "HAA-Balanced (Ext)", "#eab308"),
    ("ext_yt_btc_gold_tech_trend", "BTC-Gold-Tech (Ext)", "#ec4899"),
    ("omni_all_regime_meta", "Omni Meta 5-in-1", "#818cf8"),
    ("SPY", "S&P 500 (SPY)", "#94a3b8"),
]

THAI_STRAT_DIV_YIELD: dict[str, float] = {
    "apex_kelly_etf_1x": 1.1,
    "apex_velocity_surge_1x": 0.9,
    "quant_vi_quality_compounder": 2.1,
    "dalio_all_weather_dynamic": 2.6,
    "ext_haa_balanced": 2.3,
    "ext_yt_btc_gold_tech_trend": 1.0,
    "SPY": 1.5,
    "QQQ": 0.6,
}


def _series_from_backtest(sid: str, saved_backtests: dict[str, dict[str, Any]], prices: pd.DataFrame) -> Optional[pd.Series]:
    if sid in prices.columns and sid not in saved_backtests:
        s = pd.to_numeric(prices[sid], errors="coerce").dropna()
        return s.loc[s.index >= pd.Timestamp("2012-01-03")]
    bt = saved_backtests.get(sid)
    if not bt:
        return None
    eq = bt.get("equity") or {}
    dates = eq.get("dates") or []
    vals = eq.get("strategy_equity") or eq.get("strategy") or []
    if len(dates) < 30 or len(dates) != len(vals):
        return None
    idx = pd.to_datetime(dates)
    return pd.Series([float(v) for v in vals], index=idx).sort_index()


def build_crisis_replay_report(
    prices: pd.DataFrame,
    saved_backtests: dict[str, dict[str, Any]],
    default_weights: Optional[dict[str, float]] = None,
) -> dict[str, Any]:
    """Replay 8 flagship portfolios across 6 historical crises (base=100, exact MaxDD & recovery)."""
    series_map: dict[str, pd.Series] = {}
    for sid, _, _ in REPLAY_PORTFOLIOS:
        s = _series_from_backtest(sid, saved_backtests, prices)
        if s is not None and len(s) > 100:
            series_map[sid] = s

    episodes_out: list[dict[str, Any]] = []
    for ep in CRISIS_EPISODES:
        t0, t1 = pd.Timestamp(ep["start"]), pd.Timestamp(ep["end"])
        spy_s = series_map.get("SPY")
        spy_mdd = 0.0
        common_dates: list[str] = []
        if spy_s is not None:
            spy_win = spy_s.loc[(spy_s.index >= t0) & (spy_s.index <= t1)]
            if len(spy_win) >= 10:
                spy_norm = spy_win / float(spy_win.iloc[0])
                spy_mdd = float((spy_norm / spy_norm.cummax() - 1.0).min() * 100.0)
                step = max(len(spy_win) // 48, 1)
                idxs = list(range(0, len(spy_win), step))
                if idxs[-1] != len(spy_win) - 1:
                    idxs.append(len(spy_win) - 1)
                common_dates = [spy_win.index[k].strftime("%Y-%m-%d") for k in idxs]

        rows: list[dict[str, Any]] = []
        curves: list[dict[str, Any]] = []
        for sid, label, color in REPLAY_PORTFOLIOS:
            s = series_map.get(sid)
            if s is None:
                continue
            win = s.loc[(s.index >= t0) & (s.index <= t1)]
            if len(win) < 10:
                continue
            norm = (win / float(win.iloc[0])) * 100.0
            dd_s = (norm / norm.cummax() - 1.0) * 100.0
            mdd = float(dd_s.min())
            trough_dt = dd_s.idxmin()
            days_to_trough = int((trough_dt - win.index[0]).days)
            ret_pct = float(norm.iloc[-1] - 100.0)

            # Check recovery beyond initial peak (full history after trough)
            after_trough = s.loc[s.index > trough_dt]
            peak_before = float(s.loc[(s.index >= t0) & (s.index <= trough_dt)].max())
            rec_pts = after_trough[after_trough >= peak_before]
            rec_days = int((rec_pts.index[0] - trough_dt).days) if len(rec_pts) > 0 else None

            rows.append(
                {
                    "strategy_id": sid,
                    "label": label,
                    "color": color,
                    "return_pct": round(ret_pct, 2),
                    "max_dd_pct": round(mdd, 2),
                    "dd_saved_vs_spy_pct": round(mdd - spy_mdd, 2),
                    "days_to_trough": days_to_trough,
                    "recovery_days": rec_days,
                }
            )

            if common_dates:
                aligned = norm.reindex(pd.to_datetime(common_dates), method="ffill").bfill()
                curves.append(
                    {
                        "name": label,
                        "color": color,
                        "data": [round(float(x), 2) for x in aligned.to_list()],
                    }
                )

        rows.sort(key=lambda r: r["max_dd_pct"], reverse=True)
        episodes_out.append(
            {
                **ep,
                "spy_mdd_pct": round(spy_mdd, 2),
                "dates": common_dates,
                "rows": rows,
                "curves": curves,
            }
        )

    # 2008 GFC benchmark context (SPY/GLD/TLT raw prices start 2008-01-02)
    gfc_ctx = {}
    for sym in ("SPY", "GLD", "TLT"):
        if sym in prices.columns:
            sw = prices[sym].loc["2008-01-02":"2009-06-30"].dropna()
            if len(sw) > 20:
                sn = sw / float(sw.iloc[0])
                gfc_ctx[sym] = round(float((sn / sn.cummax() - 1.0).min() * 100.0), 1)

    default_shock = cockpit_pure.simulate_custom_macro_shock(
        portfolio_weights=default_weights or {"SPY": 40, "QQQ": 20, "GLD": 20, "TLT": 10, "SHY": 10},
        capital_thb=500000.0,
        fx_usdthb=34.0,
        shocks={"us_equity_pct": -25, "bond_yield_bps": 100, "gold_pct": 12, "btc_pct": -40, "usdthb_pct": 6},
    )

    return sanitize_json(
        {
            "as_of_date": prices.index[-1].strftime("%Y-%m-%d") if len(prices) else "",
            "episodes": episodes_out,
            "gfc_2008_context_mdd_pct": gfc_ctx,
            "default_shock": default_shock,
            "default_weights": default_weights or {"SPY": 40, "QQQ": 20, "GLD": 20, "TLT": 10, "SHY": 10},
        }
    )


def get_usdthb_history_df(force_refresh: bool = False) -> pd.Series:
    if not force_refresh and USDTHB_HIST_CACHE_PATH.exists():
        if (time.time() - USDTHB_HIST_CACHE_PATH.stat().st_mtime) < _CACHE_TTL_SEC:
            try:
                df = pd.read_csv(USDTHB_HIST_CACHE_PATH, index_col=0, parse_dates=True).sort_index()
                return df.iloc[:, 0].dropna()
            except Exception:
                pass
    try:
        import yfinance as yf

        df = yf.download("THB=X", start="2010-01-01", progress=False, auto_adjust=True)
        s = df["Close"].iloc[:, 0] if isinstance(df["Close"], pd.DataFrame) else df["Close"]
        s = s.dropna().rename("USDTHB")
        if len(s) > 200:
            DATA_DIR.mkdir(parents=True, exist_ok=True)
            tmp = USDTHB_HIST_CACHE_PATH.with_suffix(".tmp")
            s.to_frame().to_csv(tmp)
            tmp.replace(USDTHB_HIST_CACHE_PATH)
            return s
    except Exception:
        pass
    if USDTHB_HIST_CACHE_PATH.exists():
        return pd.read_csv(USDTHB_HIST_CACHE_PATH, index_col=0, parse_dates=True).iloc[:, 0].dropna()
    return pd.Series([34.0], index=[pd.Timestamp.today()], name="USDTHB")


def build_thai_reality_report(
    prices: pd.DataFrame,
    saved_backtests: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    """Compute real 2012-2026 USD vs Unhedged THB historical comparison + default simulator."""
    fx_s = get_usdthb_history_df(force_refresh=False).sort_index()
    fx_eval = fx_s.loc[fx_s.index >= pd.Timestamp("2012-01-03")]
    cur_fx = float(fx_eval.iloc[-1]) if len(fx_eval) else 34.0
    fx_years = max((fx_eval.index[-1] - fx_eval.index[0]).days / 365.25, 1.0) if len(fx_eval) >= 2 else 1.0
    fx_cagr = (((float(fx_eval.iloc[-1]) / float(fx_eval.iloc[0])) ** (1.0 / fx_years)) - 1.0) * 100.0 if len(fx_eval) >= 2 else 0.5
    fx_rets = fx_eval.pct_change().dropna()
    fx_vol = float(fx_rets.std() * np.sqrt(252.0) * 100.0) if len(fx_rets) > 10 else 6.5

    models: list[dict[str, Any]] = []
    for sid, label_th in [
        ("apex_kelly_etf_1x", "Apex Kelly ETF 1.0x"),
        ("apex_velocity_surge_1x", "Velocity Surge 1.0x"),
        ("quant_vi_quality_compounder", "Quant VI Quality 1.0x"),
        ("dalio_all_weather_dynamic", "All Weather Dynamic"),
        ("ext_haa_balanced", "HAA-Balanced (Ext)"),
        ("ext_yt_btc_gold_tech_trend", "BTC-Gold-Tech (Ext)"),
        ("SPY", "S&P 500 (SPY)"),
        ("QQQ", "Nasdaq-100 (QQQ)"),
    ]:
        s_usd = _series_from_backtest(sid, saved_backtests, prices)
        if s_usd is None or len(s_usd) < 100:
            continue
        fx_al = fx_eval.reindex(s_usd.index, method="ffill").bfill()
        s_thb = s_usd * (fx_al / float(fx_al.iloc[0]))
        yrs = max((s_usd.index[-1] - s_usd.index[0]).days / 365.25, 1.0)
        cagr_usd = (((float(s_usd.iloc[-1]) / float(s_usd.iloc[0])) ** (1.0 / yrs)) - 1.0) * 100.0
        cagr_thb = (((float(s_thb.iloc[-1]) / float(s_thb.iloc[0])) ** (1.0 / yrs)) - 1.0) * 100.0
        mdd_usd = float((s_usd / s_usd.cummax() - 1.0).min() * 100.0)
        mdd_thb = float((s_thb / s_thb.cummax() - 1.0).min() * 100.0)
        vol_usd = float(s_usd.pct_change().dropna().std() * np.sqrt(252.0) * 100.0)
        models.append(
            {
                "id": sid,
                "label_th": label_th,
                "cagr_pct": round(cagr_usd, 2),
                "cagr_thb_pct": round(cagr_thb, 2),
                "fx_tailwind_pct": round(cagr_thb - cagr_usd, 2),
                "max_dd_usd_pct": round(mdd_usd, 2),
                "max_dd_thb_pct": round(mdd_thb, 2),
                "ann_vol_pct": round(vol_usd, 2),
                "div_yield_pct": THAI_STRAT_DIV_YIELD.get(sid, 1.4),
            }
        )

    fx_stats = {
        "current_fx": round(cur_fx, 2),
        "fx_cagr_pct": round(fx_cagr, 2),
        "fx_vol_pct": round(fx_vol, 2),
        "fx_start_date": fx_eval.index[0].strftime("%Y-%m-%d") if len(fx_eval) else "",
        "fx_end_date": fx_eval.index[-1].strftime("%Y-%m-%d") if len(fx_eval) else "",
        "fx_start_val": round(float(fx_eval.iloc[0]), 2) if len(fx_eval) else cur_fx,
    }

    default_sim = cockpit_pure.simulate_thai_investor_reality(
        strategy_stats=models[0] if models else {"cagr_pct": 18.0, "div_yield_pct": 1.1, "label_th": "Apex Kelly ETF 1.0x"},
        fx_stats=fx_stats,
        params={
            "initial_thb": 300000,
            "monthly_dca_thb": 15000,
            "horizon_years": 10,
            "wrapper": "US_ETF_WHT15",
            "fx_mode": "UNHEDGED_THB",
            "fx_hedge_cost_pct": 2.2,
            "broker_fx_spread_pct": 0.25,
            "remittance_tax_mode": "DEFER_OVERSEAS",
            "pit_bracket_pct": 15.0,
        },
    )

    return sanitize_json(
        {
            "as_of_date": prices.index[-1].strftime("%Y-%m-%d") if len(prices) else "",
            "fx_stats": fx_stats,
            "strategies": models,
            "default_strategy_id": models[0]["id"] if models else "SPY",
            "default_simulation": default_sim,
        }
    )
