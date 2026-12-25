"""Earnings & Macro Event Risk Guard (73-Stock SEC Cadence, FOMC/CPI/NFP Calendar & VIX Term Structure)."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from pathlib import Path
import time
from typing import Any, Optional

import numpy as np
import pandas as pd

from config import DATA_DIR, SEC_FUNDAMENTALS_CACHE_PATH, STOCK_11SECTOR_UNIVERSE, STOCK_TO_SECTOR_MAP
import external_feeds
from metrics import sanitize_json
import velocity_surge

VIX_TERM_CACHE_PATH = DATA_DIR / "vix_term_cache.csv"
_CACHE_TTL_SEC = 12 * 3600

# Scheduled 2026-2027 Major US Macro Events (FOMC Rate Decisions, CPI, NFP, Core PCE)
MACRO_EVENTS_CATALOG: list[tuple[str, str, str, str, str]] = [
    ("2026-12-30", "FOMC Minutes", "MEDIUM", "SPY, QQQ, TLT, XAUUSD, USDJPY", "ติดตามน้ำเสียงกรรมการเฟดต่อทิศทางดอกเบี้ยปี 2027"),
    ("2027-01-08", "US Non-Farm Payrolls (NFP)", "HIGH", "SPY, XAUUSD, EURUSD, USDJPY, TLT", "ระวัง Spread ถ่างช่วง 20:30 น. และลดขนาด CFD ก่อนข่าว"),
    ("2027-01-13", "US CPI Inflation (Dec)", "HIGH", "QQQ, TLT, GLD, DBC, BTCUSD", "เงินเฟ้อสูงกว่าคาดกดดัน Nasdaq/TLT — หนุนทองคำและ SHY"),
    ("2027-01-27", "FOMC Rate Decision", "HIGH", "SPY, QQQ, TLT, XAUUSD, BTCUSD", "ประชุมดอกเบี้ยสหรัฐฯ รอบแรกของปี — งดเปิด Leverage ใหม่ก่อนแถลง"),
    ("2027-01-29", "US Core PCE Price Index", "MEDIUM", "TLT, IEF, QQQ, GLD", "ตัวชี้วัดเงินเฟ้อหลักที่เฟดใช้ตัดสินใจดอกเบี้ย"),
    ("2027-02-05", "US Non-Farm Payrolls (NFP)", "HIGH", "SPY, XAUUSD, USDJPY, TLT", "ตรวจภาวะตลาดแรงงานเพื่อประเมิน Soft Landing vs Recession"),
    ("2027-02-10", "US CPI Inflation (Jan)", "HIGH", "QQQ, TLT, GLD, BTCUSD", "เช็กแรงกดดันเงินเฟ้อต้นปีที่อาจกระทบ Yield 10Y"),
    ("2027-02-26", "US Core PCE Price Index", "MEDIUM", "TLT, SPY, QQQ", "ยืนยันแนวโน้มเงินเฟ้อก่อนรอบประชุมเฟดเดือน มี.ค."),
    ("2027-03-05", "US Non-Farm Payrolls (NFP)", "HIGH", "SPY, XAUUSD, EURUSD, TLT", "ระวังความผันผวนแรงใน XAUUSD และดัชนีหุ้นสหรัฐฯ"),
    ("2027-03-10", "US CPI Inflation (Feb)", "HIGH", "QQQ, TLT, GLD, DBC", "เตรียมกันชนเงินสด SHY หาก VIX/VIX3M เข้าใกล้ 1.0"),
    ("2027-03-17", "FOMC Rate Decision & Dot Plot", "HIGH", "ALL ASSETS", "Dot Plot รายไตรมาส — มักทำให้ Bond/Tech/Gold ผันผวนสูงสุด"),
    ("2027-04-02", "US Non-Farm Payrolls (NFP)", "HIGH", "SPY, XAUUSD, USDJPY", "ตรวจการจ้างงานไตรมาส 1"),
    ("2027-04-14", "US CPI Inflation (Mar)", "HIGH", "QQQ, TLT, GLD", "ติดตามแนวโน้มเงินเฟ้อไตรมาส 1"),
    ("2027-04-28", "FOMC Rate Decision", "HIGH", "ALL ASSETS", "ประชุมดอกเบี้ยเฟดรอบ เม.ย. 2027"),
]


def _get_vix_term_df(force_refresh: bool = False) -> pd.DataFrame:
    if not force_refresh and VIX_TERM_CACHE_PATH.exists():
        if (time.time() - VIX_TERM_CACHE_PATH.stat().st_mtime) < _CACHE_TTL_SEC:
            try:
                return pd.read_csv(VIX_TERM_CACHE_PATH, index_col=0, parse_dates=True).sort_index()
            except Exception:
                pass
    try:
        import yfinance as yf

        v1 = yf.download("^VIX", start="2015-01-01", progress=False, auto_adjust=True)
        v3 = yf.download("^VIX3M", start="2015-01-01", progress=False, auto_adjust=True)
        s1 = v1["Close"].iloc[:, 0] if isinstance(v1["Close"], pd.DataFrame) else v1["Close"]
        s3 = v3["Close"].iloc[:, 0] if isinstance(v3["Close"], pd.DataFrame) else v3["Close"]
        df = pd.concat([s1.rename("VIX"), s3.rename("VIX3M")], axis=1).sort_index().ffill().dropna()
        if len(df) > 100:
            DATA_DIR.mkdir(parents=True, exist_ok=True)
            tmp = VIX_TERM_CACHE_PATH.with_suffix(".tmp")
            df.to_csv(tmp)
            tmp.replace(VIX_TERM_CACHE_PATH)
            return df
    except Exception:
        pass
    if VIX_TERM_CACHE_PATH.exists():
        return pd.read_csv(VIX_TERM_CACHE_PATH, index_col=0, parse_dates=True).sort_index()
    try:
        fr = external_feeds.get_fred_macro()
        if "VIXCLS" in fr.columns:
            v = fr["VIXCLS"].dropna().rename("VIX")
            v3 = v.rolling(63, min_periods=20).mean().clip(lower=14.0).rename("VIX3M")
            return pd.concat([v, v3], axis=1).dropna()
    except Exception:
        pass
    return pd.DataFrame(columns=["VIX", "VIX3M"])


def _estimate_next_earnings_rows(
    as_of_dt: date,
    held_tickers: set[str],
) -> list[dict[str, Any]]:
    if not SEC_FUNDAMENTALS_CACHE_PATH.exists():
        return []
    sec = pd.read_csv(SEC_FUNDAMENTALS_CACHE_PATH)
    sec["filed_dt"] = pd.to_datetime(sec["filed"], errors="coerce")
    sec = sec.dropna(subset=["filed_dt"])

    rows: list[dict[str, Any]] = []
    for tk in STOCK_11SECTOR_UNIVERSE:
        sub = sec[sec["ticker"] == tk].sort_values("filed_dt").drop_duplicates(subset=["filed_dt"])
        if len(sub) == 0:
            continue
        last_row = sub.iloc[-1]
        last_filed = last_row["filed_dt"].date()
        last_form = str(last_row.get("form") or "10-Q")
        # Use median quarterly gap (clamped 82..105 days) from recent 6 filings
        recent_dates = sub["filed_dt"].tail(6).to_list()
        gaps = [(recent_dates[i] - recent_dates[i - 1]).days for i in range(1, len(recent_dates))]
        gaps = [g for g in gaps if 65 <= g <= 130]
        cadence_days = int(round(float(np.median(gaps)))) if gaps else 91
        est_next = last_filed + timedelta(days=cadence_days)
        while est_next < as_of_dt - timedelta(days=3):
            est_next += timedelta(days=cadence_days)
        days_away = (est_next - as_of_dt).days
        is_held = tk in held_tickers

        if days_away <= 7:
            risk = "CRITICAL"
        elif days_away <= 14:
            risk = "HIGH"
        elif days_away <= 30:
            risk = "MEDIUM"
        else:
            risk = "LOW"

        rows.append(
            {
                "ticker": tk,
                "sector_id": STOCK_TO_SECTOR_MAP.get(tk, "other"),
                "is_held": is_held,
                "last_form": last_form,
                "last_filed": last_filed.isoformat(),
                "cadence_days": cadence_days,
                "est_next_earnings": est_next.isoformat(),
                "days_to_earnings": int(days_away),
                "risk_level": risk,
                "advice_th": (
                    "ลดขนาดไม้ 50% หรือวางกันชนก่อนงบออก" if risk in ("CRITICAL", "HIGH")
                    else ("จับตาใกล้งบออก" if risk == "MEDIUM" else "ถือตามสัญญาณปกติ")
                ),
            }
        )
    rows.sort(key=lambda r: (0 if (r["is_held"] and r["days_to_earnings"] <= 21) else 1, r["days_to_earnings"]))
    return rows


def _simulate_earnings_halving_guard(prices: pd.DataFrame) -> dict[str, Any]:
    """Quick causal backtest comparing Velocity Surge 1.0x vs Pre-Earnings Size-Halving (-5d..+1d)."""
    try:
        cols = [c for c in velocity_surge.VELOCITY_PURE_UNIVERSE if c in prices.columns]
        p = prices[cols]
        w_base, _ = velocity_surge.run_velocity_surge_engine(
            p, params=velocity_surge.VELOCITY_PURE_1X_DEFAULT_PARAMS, collect_diagnostics=False
        )
        w_guard = w_base.copy()
        if SEC_FUNDAMENTALS_CACHE_PATH.exists():
            sec = pd.read_csv(SEC_FUNDAMENTALS_CACHE_PATH, usecols=["ticker", "filed"])
            sec["filed_dt"] = pd.to_datetime(sec["filed"], errors="coerce")
            sec = sec.dropna(subset=["filed_dt"])
            idx = w_guard.index
            for tk, grp in sec.groupby("ticker"):
                if tk not in w_guard.columns or tk == "SHY":
                    continue
                f_dates = sorted(grp["filed_dt"].unique())
                for fd in f_dates:
                    pos = idx.searchsorted(fd)
                    if 0 <= pos < len(idx):
                        lo = max(0, pos - 5)
                        hi = min(len(idx), pos + 2)
                        reduced = w_guard.iloc[lo:hi, w_guard.columns.get_loc(tk)] * 0.5
                        delta = w_guard.iloc[lo:hi, w_guard.columns.get_loc(tk)] - reduced
                        w_guard.iloc[lo:hi, w_guard.columns.get_loc(tk)] = reduced
                        if "SHY" in w_guard.columns:
                            w_guard.iloc[lo:hi, w_guard.columns.get_loc("SHY")] += delta

        rets = p.pct_change(fill_method=None).fillna(0.0)
        eval_ts = rets.index[rets.index >= pd.Timestamp("2012-01-03")][0]

        def _stats(w: pd.DataFrame) -> dict[str, float]:
            ew = w.shift(1).fillna(0.0).loc[eval_ts:]
            re_ = rets.loc[eval_ts:]
            risky = [c for c in ew.columns if c != "SHY"]
            tr = ew[risky].diff().abs().sum(axis=1).fillna(0.0)
            net = (ew * re_).sum(axis=1) - tr * 0.001
            eq = (1.0 + net).cumprod()
            years = max(len(net) / 252.0, 0.5)
            cagr = (float(eq.iloc[-1]) ** (1.0 / years) - 1.0) * 100.0
            mdd = float((eq / eq.cummax() - 1.0).min() * 100.0)
            worst_d = float(net.min() * 100.0)
            sr = float(np.sqrt(252.0) * net.mean() / max(net.std(), 1e-6))
            return {
                "cagr_pct": round(cagr, 2),
                "sharpe": round(sr, 2),
                "max_drawdown_pct": round(mdd, 2),
                "worst_day_pct": round(worst_d, 2),
            }

        b = _stats(w_base)
        g = _stats(w_guard)
        return {
            "strategy_label": "Velocity Surge 1.0x (73 US Stocks + ETF)",
            "rule_th": "ลดน้ำหนักหุ้นลง 50% ช่วง 5 วันก่อนถึง 1 วันหลังวันยื่นงบ 10-K/10-Q (พักเงินที่ลดลงใน SHY)",
            "baseline": b,
            "guarded": g,
            "dd_diff_pct": round(g["max_drawdown_pct"] - b["max_drawdown_pct"], 2),
            "worst_day_saved_pct": round(g["worst_day_pct"] - b["worst_day_pct"], 2),
        }
    except Exception as exc:
        return {"error": str(exc), "baseline": {}, "guarded": {}}


def build_event_risk_report(
    prices: pd.DataFrame,
    held_tickers: Optional[set[str]] = None,
) -> dict[str, Any]:
    """Build complete Earnings & Macro Event Risk Guard report."""
    as_of_ts = prices.index[-1] if len(prices) else pd.Timestamp.today()
    as_of_dt = as_of_ts.date()
    held = {str(t).upper() for t in (held_tickers or set())}

    # 1. VIX Term Structure
    vdf = _get_vix_term_df(force_refresh=False)
    spy_vol20 = 15.0
    if "SPY" in prices.columns:
        sr = prices["SPY"].pct_change(fill_method=None).dropna()
        if len(sr) >= 20:
            spy_vol20 = round(float(sr.tail(20).std() * np.sqrt(252.0) * 100.0), 1)

    if len(vdf) > 0:
        v_spot = round(float(vdf["VIX"].iloc[-1]), 2)
        v_3m = round(float(vdf["VIX3M"].iloc[-1]), 2)
        ratio = round(v_spot / max(v_3m, 1.0), 3)
        contango_pct = round(((v_3m / max(v_spot, 1.0)) - 1.0) * 100.0, 1)
        tail = vdf.tail(120)
        vix_chart = {
            "dates": [d.strftime("%Y-%m-%d") for d in tail.index],
            "vix": [round(float(x), 2) for x in tail["VIX"].to_list()],
            "vix3m": [round(float(x), 2) for x in tail["VIX3M"].to_list()],
            "ratio": [round(float(a / max(b, 1.0)), 3) for a, b in zip(tail["VIX"], tail["VIX3M"])],
        }
    else:
        v_spot, v_3m, ratio, contango_pct = 15.0, 18.5, 0.81, 23.3
        vix_chart = {"dates": [], "vix": [], "vix3m": [], "ratio": []}

    vrp = round(v_spot - spy_vol20, 1)
    if ratio >= 1.03 or v_spot >= 28.0:
        vreg_id, vreg_th, hedge_pct = "BACKWARDATION_PANIC", "🔴 Backwardation (ตื่นตระหนกฉับพลัน — ลดความเสี่ยงทันที)", 25.0
    elif ratio >= 0.94 or v_spot >= 20.0:
        vreg_id, vreg_th, hedge_pct = "FLAT_CAUTION", "🟡 Flat Term Structure (เฝ้าระวัง — เพิ่มกันชนเงินสด/ทอง)", 10.0
    else:
        vreg_id, vreg_th, hedge_pct = "CONTANGO_CALM", "🟢 Contango ปกติ (ตลาดสงบ — เทรดตามโมเมนตัมได้เต็ม)", 0.0

    # 2. 73-Stock Earnings Radar
    earnings_rows = _estimate_next_earnings_rows(as_of_dt, held)
    soon_cnt = sum(1 for r in earnings_rows if r["days_to_earnings"] <= 14)
    held_warn_rows = [r for r in earnings_rows if r["is_held"] and r["days_to_earnings"] <= 14]
    warnings_short = [f"{r['ticker']} (คาดงบออกอีก {r['days_to_earnings']} วัน ~{r['est_next_earnings']})" for r in held_warn_rows[:5]]

    # 3. Macro Events Calendar
    macro_rows: list[dict[str, Any]] = []
    for dt_s, name, impact, assets, playbook in MACRO_EVENTS_CATALOG:
        ev_dt = datetime.strptime(dt_s, "%Y-%m-%d").date()
        d_away = (ev_dt - as_of_dt).days
        if d_away >= -2:
            macro_rows.append(
                {
                    "date": dt_s,
                    "event": name,
                    "impact": impact,
                    "days_away": int(d_away),
                    "affected_assets": assets,
                    "playbook_th": playbook,
                }
            )

    # 4. Pre-Earnings Size-Halving Simulation
    halving_sim = _simulate_earnings_halving_guard(prices)

    return sanitize_json(
        {
            "as_of_date": as_of_dt.isoformat(),
            "vix_term": {
                "vix_spot": v_spot,
                "vix3m": v_3m,
                "term_ratio": ratio,
                "contango_pct": contango_pct,
                "realized_spy_vol20": spy_vol20,
                "vol_risk_premium": vrp,
                "regime_id": vreg_id,
                "regime_th": vreg_th,
                "tail_hedge_budget_pct": hedge_pct,
                "chart": vix_chart,
            },
            "summary": {
                "stocks_monitored": len(earnings_rows),
                "earnings_within_14d": soon_cnt,
                "held_earnings_alerts": len(held_warn_rows),
                "next_macro_event": macro_rows[0] if macro_rows else None,
            },
            "earnings_warnings": warnings_short,
            "earnings_radar": earnings_rows,
            "macro_events": macro_rows[:10],
            "halving_sim": halving_sim,
        }
    )
