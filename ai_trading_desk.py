"""System 12: AI Trading Desk — 5-in-1 Synthesis from @wavaai.feeds 16-Repo Stack.

Combines the 5 highest-value non-overlapping institutional capabilities on REAL data:
1. 4-Agent Quant Committee Debate (Bull Analyst, Bear Analyst, Vol-Forecast Risk Officer, Verdict)
2. ICT Smart Money Concepts (Causal Swing BOS/CHoCH, Active FVGs, Order Blocks, Liquidity Sweeps)
3. 0-100 AI Setup Scorer & Risk-Managed Trade Ticket (Entry / Stop / T1 1.5R / T2 3.0R / Vol Size)
4. 1,000-Path Price Forecast & Pre-Trade Replay (via cockpit_pure.simulate_kronos_forecast_replay_pure)
5. Live Public Binance Order Flow (Order Book Imbalance, Bid/Ask Liquidity Walls, 48h Taker Delta, CVD, OI)
"""

from __future__ import annotations

from datetime import datetime, timezone
import json
import math
from pathlib import Path
from typing import Any, Optional
import urllib.request

import numpy as np
import pandas as pd

import cockpit_pure
from config import DATA_DIR
from metrics import sanitize_json

OHLC_CACHE_PATH = DATA_DIR / "exness_ohlc_cache.csv"
AI_DESK_CACHE_PATH = DATA_DIR / "ai_trading_desk_cache.json"

DESK_ASSETS: tuple[tuple[str, str, str], ...] = (
    ("XAUUSD", "Gold Spot (XAU/USD)", "Commodity"),
    ("BTCUSD", "Bitcoin (BTC/USD)", "Crypto"),
    ("US500", "S&P 500 (US500)", "US Equity"),
    ("USTEC", "Nasdaq-100 (USTEC)", "US Tech"),
    ("USOIL", "WTI Crude (USOIL)", "Energy"),
    ("EURUSD", "EUR/USD FX", "Forex"),
)

ORDER_FLOW_SYMBOLS: tuple[str, ...] = ("BTCUSDT", "ETHUSDT", "SOLUSDT", "PAXGUSDT")


def _px_decimals(px: float) -> int:
    if px < 5.0:
        return 4
    if px < 500.0:
        return 2
    if px < 5000.0:
        return 2
    return 1


def _load_asset_ohlc(symbol: str, prices: Optional[pd.DataFrame] = None) -> Optional[pd.DataFrame]:
    """Load real OHLC dataframe for symbol from exness_ohlc_cache.csv with safe fallback."""
    if OHLC_CACHE_PATH.exists():
        try:
            df = pd.read_csv(OHLC_CACHE_PATH, index_col=0, parse_dates=True)
            cols = [f"{symbol}__{k}" for k in ("Open", "High", "Low", "Close")]
            if all(c in df.columns for c in cols):
                sub = df[cols].copy()
                sub.columns = ["Open", "High", "Low", "Close"]
                sub = sub.apply(pd.to_numeric, errors="coerce").dropna()
                if len(sub) >= 120:
                    return sub.tail(650)
        except Exception:
            pass
    if prices is not None and symbol in prices.columns:
        s = pd.to_numeric(prices[symbol], errors="coerce").dropna()
        if len(s) >= 120:
            s = s.tail(650)
            return pd.DataFrame({"Open": s.shift(1).fillna(s), "High": s, "Low": s, "Close": s}, index=s.index)
    return None


def _compute_indicators(df: pd.DataFrame) -> pd.DataFrame:
    c = df["Close"]
    h = df["High"]
    l = df["Low"]
    out = df.copy()
    out["ema50"] = c.ewm(span=50, adjust=False).mean()
    out["ema200"] = c.ewm(span=200, adjust=False).mean()

    prev_c = c.shift(1)
    tr = pd.concat([(h - l), (h - prev_c).abs(), (l - prev_c).abs()], axis=1).max(axis=1)
    out["atr14"] = tr.rolling(14, min_periods=5).mean().bfill()

    delta = c.diff()
    gain = delta.clip(lower=0.0).ewm(alpha=1.0 / 14.0, adjust=False).mean()
    loss = (-delta).clip(lower=0.0).ewm(alpha=1.0 / 14.0, adjust=False).mean()
    rs = gain / loss.replace(0.0, np.nan)
    out["rsi14"] = (100.0 - (100.0 / (1.0 + rs))).fillna(50.0)

    up_move = h.diff()
    dn_move = -l.diff()
    plus_dm = np.where((up_move > dn_move) & (up_move > 0), up_move, 0.0)
    minus_dm = np.where((dn_move > up_move) & (dn_move > 0), dn_move, 0.0)
    atr_s = tr.ewm(alpha=1.0 / 14.0, adjust=False).mean().replace(0.0, np.nan)
    plus_di = 100.0 * pd.Series(plus_dm, index=df.index).ewm(alpha=1.0 / 14.0, adjust=False).mean() / atr_s
    minus_di = 100.0 * pd.Series(minus_dm, index=df.index).ewm(alpha=1.0 / 14.0, adjust=False).mean() / atr_s
    dx = (100.0 * (plus_di - minus_di).abs() / (plus_di + minus_di).replace(0.0, np.nan)).fillna(0.0)
    out["adx14"] = dx.ewm(alpha=1.0 / 14.0, adjust=False).mean().fillna(20.0)
    return out


def detect_smc_structure(df: pd.DataFrame, dec: int = 2) -> dict[str, Any]:
    """Strictly causal ICT Smart Money Concepts detection (BOS/CHoCH, FVG, OB, Sweeps)."""
    h = df["High"].values.astype(float)
    l = df["Low"].values.astype(float)
    o = df["Open"].values.astype(float)
    c = df["Close"].values.astype(float)
    atr = df["atr14"].values.astype(float)
    dates = [d.strftime("%Y-%m-%d") for d in df.index]
    n = len(df)
    w = 3  # fractal wing (confirmed only after w bars -> strictly causal)

    swing_highs: list[tuple[int, float]] = []
    swing_lows: list[tuple[int, float]] = []
    for i in range(w, n - w):
        if all(h[i] >= h[j] for j in range(i - w, i + w + 1) if j != i):
            swing_highs.append((i, float(h[i])))
        if all(l[i] <= l[j] for j in range(i - w, i + w + 1) if j != i):
            swing_lows.append((i, float(l[i])))

    # Causal BOS / CHoCH + Order Blocks
    last_sh_idx = -1
    last_sh_px = float("nan")
    last_sl_idx = -1
    last_sl_px = float("nan")
    sh_ptr = 0
    sl_ptr = 0
    trend = 0  # +1 bullish, -1 bearish
    events: list[dict[str, Any]] = []
    obs: list[dict[str, Any]] = []
    sweeps: list[dict[str, Any]] = []

    for i in range(w * 2, n):
        # Reveal swings confirmed at or before bar i (swing index + w <= i)
        while sh_ptr < len(swing_highs) and swing_highs[sh_ptr][0] + w <= i:
            last_sh_idx, last_sh_px = swing_highs[sh_ptr]
            sh_ptr += 1
        while sl_ptr < len(swing_lows) and swing_lows[sl_ptr][0] + w <= i:
            last_sl_idx, last_sl_px = swing_lows[sl_ptr]
            sl_ptr += 1

        # Liquidity sweeps
        if math.isfinite(last_sh_px) and h[i] > last_sh_px and c[i] < last_sh_px and (i - last_sh_idx) >= 4:
            sweeps.append({"type": "BSL Sweep", "dir": "BEAR", "date": dates[i], "level": round(last_sh_px, dec), "idx": i})
        if math.isfinite(last_sl_px) and l[i] < last_sl_px and c[i] > last_sl_px and (i - last_sl_idx) >= 4:
            sweeps.append({"type": "SSL Sweep", "dir": "BULL", "date": dates[i], "level": round(last_sl_px, dec), "idx": i})

        # BOS / CHoCH
        if math.isfinite(last_sh_px) and c[i] > last_sh_px and c[i - 1] <= last_sh_px:
            kind = "CHoCH" if trend == -1 else "BOS"
            trend = 1
            events.append({"kind": kind, "dir": "BULL", "date": dates[i], "level": round(last_sh_px, dec), "idx": i})
            # Nearest bearish candle before breakout = Demand Order Block
            for b in range(i - 1, max(0, i - 10), -1):
                if c[b] < o[b]:
                    obs.append({
                        "kind": "Demand OB", "dir": "BULL", "date": dates[b],
                        "low": round(l[b], dec), "high": round(h[b], dec), "idx": b,
                    })
                    break
            last_sh_px = float("nan")
        elif math.isfinite(last_sl_px) and c[i] < last_sl_px and c[i - 1] >= last_sl_px:
            kind = "CHoCH" if trend == 1 else "BOS"
            trend = -1
            events.append({"kind": kind, "dir": "BEAR", "date": dates[i], "level": round(last_sl_px, dec), "idx": i})
            for b in range(i - 1, max(0, i - 10), -1):
                if c[b] > o[b]:
                    obs.append({
                        "kind": "Supply OB", "dir": "BEAR", "date": dates[b],
                        "low": round(l[b], dec), "high": round(h[b], dec), "idx": b,
                    })
                    break
            last_sl_px = float("nan")

    # Active unmitigated FVGs (last 100 bars)
    fvgs: list[dict[str, Any]] = []
    start_fvg = max(2, n - 100)
    for i in range(start_fvg, n):
        min_gap = max(atr[i] * 0.20, c[i] * 0.0005)
        if l[i] > h[i - 2] + min_gap:
            g_lo, g_hi = float(h[i - 2]), float(l[i])
            mit = any(l[j] <= g_lo for j in range(i + 1, n))
            fvgs.append({"kind": "Bull FVG", "dir": "BULL", "date": dates[i], "low": round(g_lo, dec), "high": round(g_hi, dec), "mitigated": mit})
        elif h[i] < l[i - 2] - min_gap:
            g_lo, g_hi = float(h[i]), float(l[i - 2])
            mit = any(h[j] >= g_hi for j in range(i + 1, n))
            fvgs.append({"kind": "Bear FVG", "dir": "BEAR", "date": dates[i], "low": round(g_lo, dec), "high": round(g_hi, dec), "mitigated": mit})

    active_fvgs = [f for f in fvgs if not f["mitigated"]][-6:]
    demand_obs = [ob for ob in obs if ob["dir"] == "BULL" and ob["low"] <= c[-1] * 1.01][-2:]
    supply_obs = [ob for ob in obs if ob["dir"] == "BEAR" and ob["high"] >= c[-1] * 0.99][-2:]
    recent_events = events[-6:]
    recent_sweeps = sweeps[-4:]

    # Build unified recent SMC items table (most recent first)
    smc_rows: list[dict[str, Any]] = []
    for ev in reversed(recent_events[-4:]):
        smc_rows.append({"date": ev["date"], "type": f"{ev['dir']} {ev['kind']}", "dir": ev["dir"], "zone": f"{ev['level']:.{dec}f}", "status": "ACTIVE"})
    for ob in reversed(demand_obs[-1:] + supply_obs[-1:]):
        smc_rows.append({"date": ob["date"], "type": ob["kind"], "dir": ob["dir"], "zone": f"{ob['low']:.{dec}f} – {ob['high']:.{dec}f}", "status": "UNFILLED"})
    for f in reversed(active_fvgs[-4:]):
        smc_rows.append({"date": f["date"], "type": f["kind"], "dir": f["dir"], "zone": f"{f['low']:.{dec}f} – {f['high']:.{dec}f}", "status": "OPEN FVG"})
    for sw in reversed(recent_sweeps[-2:]):
        smc_rows.append({"date": sw["date"], "type": sw["type"], "dir": sw["dir"], "zone": f"{sw['level']:.{dec}f}", "status": "SWEPT"})

    bias = "BULL" if trend > 0 else ("BEAR" if trend < 0 else "NEUTRAL")
    return {
        "bias": bias,
        "last_event": recent_events[-1] if recent_events else None,
        "active_fvgs": active_fvgs,
        "demand_obs": demand_obs,
        "supply_obs": supply_obs,
        "events": recent_events,
        "sweeps": recent_sweeps,
        "table_rows": smc_rows[:10],
    }


def evaluate_asset_committee(
    symbol: str,
    label: str,
    category: str,
    ohlc_df: pd.DataFrame,
) -> dict[str, Any]:
    """Run 4-Agent Committee + 0-100 Setup Scorer + 1,000-path default replay."""
    df = _compute_indicators(ohlc_df)
    last_px = float(df["Close"].iloc[-1])
    dec = _px_decimals(last_px)
    ema50 = float(df["ema50"].iloc[-1])
    ema200 = float(df["ema200"].iloc[-1])
    atr14 = float(max(df["atr14"].iloc[-1], last_px * 0.002))
    rsi14 = float(df["rsi14"].iloc[-1])
    adx14 = float(df["adx14"].iloc[-1])

    rets_s = df["Close"].pct_change().dropna()
    vol_20 = float(rets_s.tail(20).std(ddof=1) * math.sqrt(252) * 100.0) if len(rets_s) >= 20 else 15.0
    vol_60 = float(rets_s.tail(60).std(ddof=1) * math.sqrt(252) * 100.0) if len(rets_s) >= 60 else vol_20
    vol_ratio = vol_20 / max(vol_60, 1.0)
    size_mult = round(float(np.clip(1.0 / max(vol_ratio, 0.85), 0.50, 1.00)), 2)

    smc = detect_smc_structure(df, dec=dec)
    last_ev = smc.get("last_event")

    # 5-Factor Setup Scoring (0-100 for Long and Short)
    bull_pts = 0
    bear_pts = 0
    bull_reasons: list[str] = []
    bear_reasons: list[str] = []
    conf_bull = 0
    conf_bear = 0

    # 1. HTF Trend (EMA50 / EMA200) — 25 pts
    if last_px > ema50 and ema50 > ema200:
        bull_pts += 25
        conf_bull += 1
        bull_reasons.append(f"ราคาอยู่เหนือ EMA50 ({ema50:.{dec}f}) และ EMA200 ({ema200:.{dec}f}) — โครงสร้างขาขึ้น")
    elif last_px < ema50 and ema50 < ema200:
        bear_pts += 25
        conf_bear += 1
        bear_reasons.append(f"ราคาอยู่ต่ำกว่า EMA50 ({ema50:.{dec}f}) และ EMA200 ({ema200:.{dec}f}) — โครงสร้างขาลง")
    else:
        bull_pts += 10
        bear_pts += 10
        bull_reasons.append("เส้น EMA50/EMA200 ยังก้ำกึ่ง (Sideways/Transition)")
        bear_reasons.append("ยังไม่มีการเรียงตัวของ EMA ขาลงเต็มที่")

    # 2. SMC Structure (BOS/CHoCH) — 25 pts
    if smc["bias"] == "BULL":
        bull_pts += 25
        conf_bull += 1
        bull_reasons.append(f"SMC Bias = BULL ({last_ev['kind']} ที่ {last_ev['level']:.{dec}f})" if last_ev else "SMC Structure ยืนยันขาขึ้น")
    elif smc["bias"] == "BEAR":
        bear_pts += 25
        conf_bear += 1
        bear_reasons.append(f"SMC Bias = BEAR ({last_ev['kind']} ที่ {last_ev['level']:.{dec}f})" if last_ev else "SMC Structure ยืนยันขาลง")
    else:
        bull_pts += 8
        bear_pts += 8

    # 3. FVG / Order Block Confluence — 20 pts
    bull_fvgs = [f for f in smc["active_fvgs"] if f["dir"] == "BULL"]
    bear_fvgs = [f for f in smc["active_fvgs"] if f["dir"] == "BEAR"]
    if len(bull_fvgs) > len(bear_fvgs) or smc["demand_obs"]:
        bull_pts += 15 if len(bull_fvgs) > len(bear_fvgs) else 10
        if len(bull_fvgs) > len(bear_fvgs):
            conf_bull += 1
            bull_reasons.append(f"มี Bullish FVG เปิดรอรับ {len(bull_fvgs)} โซน และ Demand OB รองรับ")
    if len(bear_fvgs) > len(bull_fvgs) or smc["supply_obs"]:
        bear_pts += 15 if len(bear_fvgs) > len(bull_fvgs) else 10
        if len(bear_fvgs) > len(bull_fvgs):
            conf_bear += 1
            bear_reasons.append(f"มี Bearish FVG กดดัน {len(bear_fvgs)} โซน และ Supply OB ด้านบน")

    # 4. Momentum (RSI14 & ADX14) — 20 pts
    if 48 <= rsi14 <= 72 and adx14 >= 18:
        bull_pts += 20
        conf_bull += 1
        bull_reasons.append(f"โมเมนตัมขาขึ้นแข็งแรง (RSI {rsi14:.1f}, ADX {adx14:.1f})")
    elif rsi14 > 72:
        bull_pts += 8
        bear_pts += 12
        bear_reasons.append(f"RSI Overbought ({rsi14:.1f}) เสี่ยงพักตัว")
    elif 28 <= rsi14 <= 52 and adx14 >= 18:
        bear_pts += 20
        conf_bear += 1
        bear_reasons.append(f"โมเมนตัมขาลงชัด (RSI {rsi14:.1f}, ADX {adx14:.1f})")
    elif rsi14 < 28:
        bear_pts += 8
        bull_pts += 12
        bull_reasons.append(f"RSI Oversold ({rsi14:.1f}) มีโอกาสดีดกลับระยะสั้น")
    else:
        bull_pts += 6
        bear_pts += 6

    # 5. Volatility Regime — 10 pts
    if vol_ratio <= 1.25:
        bull_pts += 10
        bear_pts += 10
        conf_bull += 1
        conf_bear += 1
    else:
        bull_pts += 4
        bear_pts += 4
        bear_reasons.append(f"ความผันผวนเร่งตัว ({vol_ratio:.2f}× ค่าเฉลี่ย 60 วัน) — ต้องลดขนาดไม้")

    bull_score = min(100, bull_pts)
    bear_score = min(100, bear_pts)
    setup_score = max(bull_score, bear_score)
    pref_side = "LONG" if bull_score >= bear_score else "SHORT"
    conf_cnt = conf_bull if pref_side == "LONG" else conf_bear
    action = pref_side if setup_score >= 70 else "WAIT"

    # Risk-managed Entry / Stop / T1 (1.5R) / T2 (3.0R)
    risk = 1.5 * atr14
    if pref_side == "LONG":
        stop_px = last_px - risk
        t1_px = last_px + 1.5 * risk
        t2_px = last_px + 3.0 * risk
    else:
        stop_px = last_px + risk
        t1_px = last_px - 1.5 * risk
        t2_px = last_px - 3.0 * risk

    recent_rets_list = [round(float(x), 5) for x in rets_s.tail(420).tolist()]
    vol_scale = float(np.clip(vol_ratio, 0.70, 1.60))
    default_replay = cockpit_pure.simulate_kronos_forecast_replay_pure(
        symbol=symbol,
        last_price=last_px,
        recent_daily_rets=recent_rets_list,
        vol_scale=vol_scale,
        horizon_days=20,
        side=pref_side,
        entry_px=last_px,
        stop_px=stop_px,
        t1_px=t1_px,
        t2_px=t2_px,
        n_paths=1000,
        seed=42,
    )

    risk_th = (
        f"ความผันผวน 20 วันอยู่ที่ {vol_20:.1f}%/ปี ({vol_ratio:.2f}× เทียบ 60 วัน {vol_60:.1f}%) — "
        + (f"แนะนำลดขนาดไม้เหลือ {size_mult:.2f}×" if size_mult < 0.95 else "เข้าขนาดปกติ 1.00× ได้")
    )
    headline_th = (
        f"อนุมัติ {action} (Score {setup_score}/100, {conf_cnt}/5 ปัจจัยตรงกัน) • Size {size_mult:.2f}×"
        if action != "WAIT"
        else f"WAIT — คะแนน {setup_score}/100 ยังไม่ถึงเกณฑ์ 70 (เอียงไปทาง {pref_side})"
    )

    # Compact 100-bar OHLC payload for interactive candlestick + SMC chart
    tail = df.tail(100)
    tail_dates = [d.strftime("%Y-%m-%d") for d in tail.index]
    ohlc_arr = [
        [round(float(r.Open), dec), round(float(r.Close), dec), round(float(r.Low), dec), round(float(r.High), dec)]
        for r in tail.itertuples()
    ]
    ema50_arr = [round(float(x), dec) for x in tail["ema50"].tolist()]
    ema200_arr = [round(float(x), dec) for x in tail["ema200"].tolist()]

    return {
        "symbol": symbol,
        "label": label,
        "category": category,
        "decimals": dec,
        "as_of": tail_dates[-1],
        "last_price": round(last_px, dec),
        "chg_1d_pct": round(float(rets_s.iloc[-1] * 100.0), 2) if len(rets_s) else 0.0,
        "atr14": round(atr14, dec),
        "rsi14": round(rsi14, 1),
        "adx14": round(adx14, 1),
        "vol_20d_pct": round(vol_20, 1),
        "vol_60d_pct": round(vol_60, 1),
        "vol_ratio": round(vol_ratio, 2),
        "size_mult": size_mult,
        "smc": smc,
        "committee": {
            "bull_analyst": {"score": bull_score, "stance": "BULLISH" if bull_score >= 60 else "CAUTIOUS", "points_th": bull_reasons or ["ยังไม่มีสัญญาณหนุนฝั่งขึ้นชัดเจน"]},
            "bear_analyst": {"score": bear_score, "stance": "BEARISH" if bear_score >= 60 else "CAUTIOUS", "points_th": bear_reasons or ["แรงกดดันฝั่งลงยังจำกัด"]},
            "risk_officer": {"forecast_vol_pct": round(vol_20, 1), "vol_ratio": round(vol_ratio, 2), "size_mult": size_mult, "verdict_th": risk_th},
            "final_verdict": {
                "action": action,
                "pref_side": pref_side,
                "setup_score": setup_score,
                "confluence": conf_cnt,
                "entry": round(last_px, dec),
                "stop": round(stop_px, dec),
                "t1": round(t1_px, dec),
                "t2": round(t2_px, dec),
                "rr_t1": 1.5,
                "rr_t2": 3.0,
                "headline_th": headline_th,
            },
        },
        "chart": {
            "dates": tail_dates,
            "ohlc": ohlc_arr,
            "ema50": ema50_arr,
            "ema200": ema200_arr,
        },
        "recent_daily_rets": recent_rets_list,
        "default_replay": default_replay,
    }


def _http_json(url: str, timeout: float = 6.0) -> Any:
    req = urllib.request.Request(url, headers={"User-Agent": "AlphaVault/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_binance_order_flow(symbols: tuple[str, ...] = ORDER_FLOW_SYMBOLS) -> dict[str, Any]:
    """Fetch public zero-key Binance Futures (or Spot fallback) L2 Order Book, Walls, OI & 48h CVD."""
    out: dict[str, Any] = {}
    ts_now = datetime.now(timezone.utc).isoformat(timespec="seconds")

    for sym in symbols:
        is_spot_fallback = False
        try:
            try:
                depth = _http_json(f"https://fapi.binance.com/fapi/v1/depth?symbol={sym}&limit=50")
                klines = _http_json(f"https://fapi.binance.com/fapi/v1/klines?symbol={sym}&interval=1h&limit=48")
                oi_raw = _http_json(f"https://fapi.binance.com/fapi/v1/openInterest?symbol={sym}")
                oi_coin = float(oi_raw.get("openInterest") or 0.0)
                source = "Binance Perp Futures"
            except Exception:
                depth = _http_json(f"https://api.binance.com/api/v3/depth?symbol={sym}&limit=50")
                klines = _http_json(f"https://api.binance.com/api/v3/klines?symbol={sym}&interval=1h&limit=48")
                oi_coin = None
                is_spot_fallback = True
                source = "Binance Spot (Fallback)"

            bids = [(float(p), float(q)) for p, q in (depth.get("bids") or []) if float(q) > 0]
            asks = [(float(p), float(q)) for p, q in (depth.get("asks") or []) if float(q) > 0]
            if not bids or not asks:
                continue
            best_bid = bids[0][0]
            best_ask = asks[0][0]
            mid = 0.5 * (best_bid + best_ask)
            dec = _px_decimals(mid)

            bid_usd = sum(p * q for p, q in bids)
            ask_usd = sum(p * q for p, q in asks)
            tot_usd = max(bid_usd + ask_usd, 1.0)
            imbalance_pct = round(((bid_usd - ask_usd) / tot_usd) * 100.0, 1)

            bid_walls = sorted(
                [{"side": "BID", "price": round(p, dec), "qty": round(q, 3), "usd": round(p * q, 0), "dist_pct": round((p / mid - 1.0) * 100.0, 3)} for p, q in bids],
                key=lambda x: -x["usd"],
            )[:5]
            ask_walls = sorted(
                [{"side": "ASK", "price": round(p, dec), "qty": round(q, 3), "usd": round(p * q, 0), "dist_pct": round((p / mid - 1.0) * 100.0, 3)} for p, q in asks],
                key=lambda x: -x["usd"],
            )[:5]

            # Compact depth bar profile (12 bid levels reversed + 12 ask levels)
            b_prof = [{"px": round(p, dec), "bid": round(p * q / 1000.0, 1), "ask": 0.0} for p, q in reversed(bids[:12])]
            a_prof = [{"px": round(p, dec), "bid": 0.0, "ask": round(p * q / 1000.0, 1)} for p, q in asks[:12]]
            depth_profile = b_prof + a_prof

            # 48h Taker Buy/Sell Delta & Cumulative Volume Delta (CVD)
            k_dates: list[str] = []
            k_deltas_k: list[float] = []
            k_cvd_k: list[float] = []
            cvd = 0.0
            delta_24h_usd = 0.0
            for idx, row in enumerate(klines):
                t_ms = int(row[0])
                dt_lbl = datetime.fromtimestamp(t_ms / 1000.0, tz=timezone.utc).strftime("%m-%d %H:%M")
                quote_vol = float(row[7])       # total quote USD volume
                taker_buy_q = float(row[10])    # taker buy quote USD volume
                taker_sell_q = max(0.0, quote_vol - taker_buy_q)
                d_usd = taker_buy_q - taker_sell_q
                cvd += d_usd
                if idx >= len(klines) - 24:
                    delta_24h_usd += d_usd
                k_dates.append(dt_lbl)
                k_deltas_k.append(round(d_usd / 1e6, 2))
                k_cvd_k.append(round(cvd / 1e6, 2))

            oi_usd = round(oi_coin * mid, 0) if (oi_coin is not None and not is_spot_fallback) else None
            if imbalance_pct >= 12.0 and delta_24h_usd > 0:
                flow_verdict = "BULLISH_FLOW"
            elif imbalance_pct <= -12.0 and delta_24h_usd < 0:
                flow_verdict = "BEARISH_FLOW"
            else:
                flow_verdict = "BALANCED"

            out[sym] = {
                "symbol": sym,
                "status": "LIVE",
                "source": source,
                "updated_at": ts_now,
                "mid_price": round(mid, dec),
                "bid_liq_usd": round(bid_usd, 0),
                "ask_liq_usd": round(ask_usd, 0),
                "imbalance_pct": imbalance_pct,
                "oi_coin": round(oi_coin, 1) if oi_coin is not None else None,
                "oi_usd": oi_usd,
                "delta_24h_musd": round(delta_24h_usd / 1e6, 2),
                "flow_verdict": flow_verdict,
                "top_bid_wall": bid_walls[0] if bid_walls else None,
                "top_ask_wall": ask_walls[0] if ask_walls else None,
                "walls": bid_walls[:4] + ask_walls[:4],
                "depth_profile": depth_profile,
                "klines_dates": k_dates,
                "delta_musd": k_deltas_k,
                "cvd_musd": k_cvd_k,
            }
        except Exception as exc:
            out[sym] = {"symbol": sym, "status": "OFFLINE", "error": str(exc)[:120], "updated_at": ts_now}

    return out


def load_cached_ai_desk() -> Optional[dict[str, Any]]:
    if not AI_DESK_CACHE_PATH.exists():
        return None
    try:
        data = json.loads(AI_DESK_CACHE_PATH.read_text(encoding="utf-8"))
        if isinstance(data, dict) and data.get("assets"):
            return data
    except Exception:
        return None
    return None


def build_ai_trading_desk_snapshot(
    prices: Optional[pd.DataFrame] = None,
    live_binance: bool = True,
    live_deribit: bool = True,
) -> dict[str, Any]:
    """Build complete System 12 AI Trading Desk snapshot."""
    assets: dict[str, dict[str, Any]] = {}
    asset_order: list[str] = []
    for sym, lbl, cat in DESK_ASSETS:
        ohlc = _load_asset_ohlc(sym, prices=prices)
        if ohlc is None:
            continue
        assets[sym] = evaluate_asset_committee(sym, lbl, cat, ohlc)
        asset_order.append(sym)

    order_flow = fetch_binance_order_flow() if live_binance else {}
    deribit_options = cockpit_pure.fetch_deribit_options_surface_pure() if live_deribit else {}

    # Integrate BTC Deribit Options Risk Guard into BTCUSD Committee & Risk Officer
    btc_opt = deribit_options.get("BTC") or {}
    if btc_opt.get("status") == "LIVE" and "BTCUSD" in assets:
        rg = btc_opt.get("risk_guard") or {}
        opt_mult = float(rg.get("risk_mult") or 1.0)
        base_mult = float(assets["BTCUSD"].get("size_mult") or 1.0)
        eff_mult = round(max(0.25, min(1.00, base_mult * opt_mult)), 2)
        guard_obj = {
            "currency": "BTC",
            "regime": rg.get("regime", "CALM_CONTANGO"),
            "options_size_mult": opt_mult,
            "effective_size_mult": eff_mult,
            "atm_iv_1m": btc_opt.get("atm_iv_1m"),
            "rv_30d_pct": btc_opt.get("rv_30d_pct"),
            "vrp_1m_pct": btc_opt.get("vrp_1m_pct"),
            "skew_25d_1m": btc_opt.get("skew_25d_1m"),
            "term_regime": btc_opt.get("term_regime"),
            "term_3m_minus_1w": btc_opt.get("term_3m_minus_1w"),
            "weekly_max_pain": btc_opt.get("weekly_max_pain"),
            "weekly_max_pain_exp": btc_opt.get("weekly_max_pain_exp"),
            "weekly_max_pain_dist_pct": btc_opt.get("weekly_max_pain_dist_pct"),
            "summary_th": rg.get("summary_th", ""),
            "warnings_th": rg.get("warnings_th") or [],
        }
        assets["BTCUSD"]["options_guard"] = guard_obj
        ro = assets["BTCUSD"]["committee"]["risk_officer"]
        ro["options_size_mult"] = opt_mult
        ro["effective_size_mult"] = eff_mult
        ro["verdict_th"] = (
            f"{ro.get('verdict_th', '')} | 🎯 Deribit Options Guard ({rg.get('regime', '-')}): "
            f"25d Skew {btc_opt.get('skew_25d_1m', 0):+.2f}% • Term {btc_opt.get('term_regime', '-')} → "
            f"Options Mult {opt_mult:.2f}× (Effective {eff_mult:.2f}×)"
        )

    as_of = assets[asset_order[0]]["as_of"] if asset_order else datetime.now(timezone.utc).strftime("%Y-%m-%d")
    payload = sanitize_json(
        {
            "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "as_of_date": as_of,
            "asset_order": asset_order,
            "assets": assets,
            "order_flow_symbols": [s for s in ORDER_FLOW_SYMBOLS if s in order_flow],
            "order_flow": order_flow,
            "deribit_options_currencies": [c for c in ("BTC", "ETH") if c in deribit_options],
            "deribit_options": deribit_options,
        }
    )
    try:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        tmp = AI_DESK_CACHE_PATH.with_suffix(".tmp")
        tmp.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        tmp.replace(AI_DESK_CACHE_PATH)
    except Exception:
        pass
    return payload
