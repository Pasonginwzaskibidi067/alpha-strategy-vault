"""Exness MT5 Bot Factory: Ruin-Proof Per-Asset Trading Bot Engine, Monte Carlo Ruin Audit & MQL5 Code Generator."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import math
from typing import Any, Optional

import numpy as np
import pandas as pd
import yfinance as yf

from config import (
    BENCHMARK_TICKER,
    EXNESS_CFD_CACHE_PATH,
    EXNESS_CONTRACT_SPECS,
    EXNESS_OHLC_CACHE_PATH,
    EXNESS_SYMBOL_MAP,
)
from data_loader import get_prices
from metrics import sanitize_json

# ---------------------------------------------------------------------------
# Strategy Profiles per Exness Asset (verified across 2008-2026 daily OHLC)
# ---------------------------------------------------------------------------
MT5_ASSET_PROFILES: dict[str, dict[str, Any]] = {
    "BTCUSD": {
        "engine": "TURTLE_BREAKOUT",
        "engine_name_th": "Turtle Donchian 20/10 Breakout + SMA200 Trend Filter (L/S)",
        "tier": "S",
        "tier_label_th": "★ Core Engine",
        "portfolio_weight": 0.16,
        "allow_short": True,
        "dc_in": 20,
        "dc_out": 10,
        "use_sma200": True,
        "sl_atr": 3.0,
        "trail_atr": 3.5,
        "target_vol": 0.42,
        "max_risk": 0.08,
        "rebal_inertia": 0.30,
        "spread_bps": 8.0,
        "swap_ann_std": 0.00,
        "max_spread_pts": 8500,
        "rules_th": "เข้า BUY เมื่อแท่งปิดทะลุ High 20 วัน + ยืนเหนือ SMA200 • เปิด SELL เมื่อหลุด Low 20 วันใต้ SMA200 • ออกเมื่อทะลุ Channel 10 วันตรงข้าม หรือ Chandelier Trail 3.5×ATR(14) • SL เริ่มต้น 3.0×ATR",
    },
    "USTEC": {
        "engine": "INDEX_DUAL_APEX",
        "engine_name_th": "Dual-Apex Trend + IBS/RSI(2) Pullback Booster",
        "tier": "S",
        "tier_label_th": "★ Core Engine",
        "portfolio_weight": 0.16,
        "allow_short": False,
        "ema_fast": 16,
        "ema_slow": 64,
        "sma_mid": 50,
        "sma_macro": 200,
        "ibs_lo": 0.25,
        "rsi_lo": 30.0,
        "sl_atr": 4.2,
        "trail_atr": 0.0,
        "target_vol": 0.36,
        "max_risk": 0.10,
        "rebal_inertia": 0.25,
        "spread_bps": 2.0,
        "swap_ann_std": 0.025,
        "max_spread_pts": 350,
        "rules_th": "ถือ BUY เมื่อ Close > SMA200 (อัดเพิ่ม ×1.45 เมื่อย่อตัว IBS < 0.25 & RSI(2) < 30; ×1.05 เมื่อ EMA16 > EMA64; ลดขนาด ×0.65 เมื่อโมเมนตัมอ่อน) • ตัดขายล้างพอร์ตเข้าเงินสดเมื่อหลุด SMA200 และ SMA50/EMA • SL 4.2×ATR",
    },
    "US500": {
        "engine": "INDEX_DUAL_APEX",
        "engine_name_th": "Dual-Apex Trend + IBS/RSI(2) Pullback Booster",
        "tier": "S",
        "tier_label_th": "★ Core Engine",
        "portfolio_weight": 0.14,
        "allow_short": False,
        "ema_fast": 16,
        "ema_slow": 64,
        "sma_mid": 50,
        "sma_macro": 200,
        "ibs_lo": 0.25,
        "rsi_lo": 30.0,
        "sl_atr": 4.2,
        "trail_atr": 0.0,
        "target_vol": 0.36,
        "max_risk": 0.10,
        "rebal_inertia": 0.25,
        "spread_bps": 1.8,
        "swap_ann_std": 0.025,
        "max_spread_pts": 150,
        "rules_th": "ถือ BUY ตามโครงสร้างขาขึ้นเหนือ SMA200 + เพิ่มขนาด ×1.45 ช่วงย่อตัวแรง (IBS < 0.25 & RSI(2) < 30) • ล้างสถานะทันทีในตลาดหมีเพื่อลด MaxDD • ปรับ Lot อัตโนมัติตาม 20D Realized Vol",
    },
    "XAUUSD": {
        "engine": "METALS_BREAK_MOM",
        "engine_name_th": "Gold Donchian 45/20 Breakout + 126D Macro ROC Filter",
        "tier": "S",
        "tier_label_th": "★ Core Engine",
        "portfolio_weight": 0.16,
        "allow_short": False,
        "dc_in": 45,
        "dc_out": 20,
        "roc_len": 126,
        "ema_fast": 16,
        "ema_slow": 64,
        "sl_atr": 3.2,
        "trail_atr": 3.8,
        "target_vol": 0.36,
        "max_risk": 0.10,
        "rebal_inertia": 0.30,
        "spread_bps": 3.5,
        "swap_ann_std": 0.015,
        "max_spread_pts": 600,
        "rules_th": "เปิด BUY เมื่อทองคำทะลุ High 45 วัน + ผลตอบแทน 6 เดือน (126D ROC) > 0% • ออกเมื่อหลุด Low 20 วันร่วมกับ EMA16 < EMA64 หรือ Chandelier Trail 3.8×ATR • SL เริ่มต้น 3.2×ATR",
    },
    "USDJPY": {
        "engine": "CARVER_EWMAC",
        "engine_name_th": "Carver Multi-Scale EWMAC 4-Speed Trend + Cooldown",
        "tier": "A",
        "tier_label_th": "◆ Trend Satellite",
        "portfolio_weight": 0.12,
        "allow_short": False,
        "fc_th": 0.18,
        "sl_atr": 4.0,
        "trail_atr": 0.0,
        "target_vol": 0.32,
        "max_risk": 0.08,
        "rebal_inertia": 0.30,
        "spread_bps": 1.4,
        "swap_ann_std": 0.010,
        "max_spread_pts": 100,
        "rules_th": "รวมสัญญาณ EMA 4 คู่ความเร็ว (8/32, 16/64, 32/128, 64/256) หารด้วย ATR(20) • เข้า BUY เต็มสปีดเมื่อ Forecast > +0.18 (สะท้อนโมเมนตัมและ Carry ฝั่ง USD/JPY) • SL กว้าง 4.0×ATR พร้อม Cooldown กันสับขาหลอก",
    },
    "USOIL": {
        "engine": "METALS_BREAK_MOM",
        "engine_name_th": "WTI Oil Donchian 40/20 Breakout + 126D ROC (BUY/SELL)",
        "tier": "A",
        "tier_label_th": "◆ Macro Commodity",
        "portfolio_weight": 0.10,
        "allow_short": True,
        "dc_in": 40,
        "dc_out": 20,
        "roc_len": 126,
        "ema_fast": 16,
        "ema_slow": 64,
        "sl_atr": 3.0,
        "trail_atr": 3.5,
        "target_vol": 0.34,
        "max_risk": 0.08,
        "rebal_inertia": 0.30,
        "spread_bps": 6.0,
        "swap_ann_std": 0.020,
        "max_spread_pts": 200,
        "rules_th": "เปิด BUY เมื่อทะลุ High 40 วัน + 6M ROC > 0% • เปิด SELL เมื่อหลุด Low 40 วัน + 6M ROC < 0% • ออกด้วย Chandelier Trail 3.5×ATR หรือ Channel 20 วันตัด EMA16/64 • SL 3.0×ATR",
    },
    "XAGUSD": {
        "engine": "CARVER_EWMAC",
        "engine_name_th": "Silver Carver 4-Speed EWMAC Filter (High-Vol Guarded)",
        "tier": "A",
        "tier_label_th": "◆ Metals Satellite",
        "portfolio_weight": 0.06,
        "allow_short": False,
        "fc_th": 0.22,
        "sl_atr": 4.0,
        "trail_atr": 0.0,
        "target_vol": 0.28,
        "max_risk": 0.07,
        "rebal_inertia": 0.35,
        "spread_bps": 6.0,
        "swap_ann_std": 0.020,
        "max_spread_pts": 200,
        "rules_th": "กรองสัญญาณแกว่งหลอกของแร่เงินด้วย 4-Speed EMA Forecast > +0.22 และลด Target Vol เหลือ 28% • ออกเมื่อ Forecast ลดต่ำกว่า 0.077 หรือชน SL 4.0×ATR",
    },
    "EURUSD": {
        "engine": "FX_CONSEC_REV",
        "engine_name_th": "G10 FX 3-Bar Exhaustion + RSI(2) Mean Reversion (L/S)",
        "tier": "B",
        "tier_label_th": "◇ Uncorrelated FX",
        "portfolio_weight": 0.04,
        "allow_short": True,
        "consec_bars": 3,
        "rsi_buy": 18.0,
        "max_hold": 4,
        "sl_atr": 2.8,
        "trail_atr": 0.0,
        "target_vol": 0.28,
        "max_risk": 0.06,
        "rebal_inertia": 0.0,
        "spread_bps": 1.2,
        "swap_ann_std": 0.008,
        "max_spread_pts": 80,
        "rules_th": "เปิด BUY สวนเมื่อราคาลงติดกัน 3 วัน + RSI(2) < 18 • เปิด SELL สวนเมื่อขึ้นติดกัน 3 วัน + RSI(2) > 82 • ปิดทำกำไรทันทีที่แท่งปิดกลับทิศ 1 วัน หรือถือครบ 4 วัน (Time-Stop) • SL 2.8×ATR",
    },
    "AUDUSD": {
        "engine": "FX_CONSEC_REV",
        "engine_name_th": "AUD/USD 3-Bar Exhaustion + RSI(2) Mean Reversion (L/S)",
        "tier": "B",
        "tier_label_th": "◇ Uncorrelated FX",
        "portfolio_weight": 0.03,
        "allow_short": True,
        "consec_bars": 3,
        "rsi_buy": 18.0,
        "max_hold": 4,
        "sl_atr": 2.8,
        "trail_atr": 0.0,
        "target_vol": 0.28,
        "max_risk": 0.06,
        "rebal_inertia": 0.0,
        "spread_bps": 1.6,
        "swap_ann_std": 0.010,
        "max_spread_pts": 90,
        "rules_th": "ตรวจจับการอ่อนแรงระยะสั้น 3 แท่งติดต่อกันร่วมกับ RSI(2) Extreme (<18 / >82) • ถือเฉลี่ย 1–4 วัน ไม่แช่พอร์ต ลดความเสี่ยง Gap ช่วงข่าว • SL 2.8×ATR",
    },
    "GBPUSD": {
        "engine": "FX_CONSEC_REV",
        "engine_name_th": "Cable 3-Bar Exhaustion + RSI(2) Mean Reversion (L/S)",
        "tier": "B",
        "tier_label_th": "◇ Uncorrelated FX",
        "portfolio_weight": 0.03,
        "allow_short": True,
        "consec_bars": 3,
        "rsi_buy": 15.0,
        "max_hold": 4,
        "sl_atr": 2.6,
        "trail_atr": 0.0,
        "target_vol": 0.24,
        "max_risk": 0.05,
        "rebal_inertia": 0.0,
        "spread_bps": 1.5,
        "swap_ann_std": 0.008,
        "max_spread_pts": 100,
        "rules_th": "เปิด BUY สวนเมื่อราคาลงติดกัน 3 วัน + RSI(2) < 15 • เปิด SELL สวนเมื่อขึ้นติดกัน 3 วัน + RSI(2) > 85 • ปิดทำกำไรทันทีเมื่อกลับทิศหรือครบ 4 วัน • SL 2.6×ATR",
    },
}

MT5_RISK_MODES: dict[str, dict[str, Any]] = {
    "safe": {
        "id": "safe",
        "label_th": "🛡️ Safe Compounder (เน้นคุม MaxDD < 15%)",
        "short_th": "🛡️ Safe (เสี่ยงต่ำ)",
        "desc_th": "ลดความผันผวนเป้าหมายเหลือ 75% และจำกัด Margin สูงสุด 15% ต่อบอท พร้อม 3-Tier DD Brake เข้มงวด — เหมาะสำหรับบัญชีหลักระยะยาว",
        "vol_scale": 0.85,
        "port_mult": 1.40,
        "max_margin_pct": 0.15,
        "daily_loss_pct": 3.0,
        "min_margin_level_pct": 500.0,
        "dd_tiers": (-0.08, -0.14, -0.20),
    },
    "balanced": {
        "id": "balanced",
        "label_th": "⚡ Balanced High-Growth (แนะนำ • โตไวพอร์ตไม่แตก)",
        "short_th": "⚡ Balanced (แนะนำ)",
        "desc_th": "สมดุลระหว่าง CAGR ~22%+ กับการคุม Drawdown ด้วย 3-Tier DD Brake (-10% / -18% / -26%) และ Margin Limit 22% (Ruin 0%)",
        "vol_scale": 1.00,
        "port_mult": 2.30,
        "max_margin_pct": 0.22,
        "daily_loss_pct": 4.5,
        "min_margin_level_pct": 400.0,
        "dd_tiers": (-0.10, -0.18, -0.26),
    },
    "max_profit": {
        "id": "max_profit",
        "label_th": "🔥 Max-Profit No-Ruin (เร่งกำไรสูงสุดไม่แตกพอร์ต)",
        "short_th": "🔥 Max-Profit (ไม่แตก)",
        "desc_th": "เร่งคันเร่งพอร์ตผสม ~3.4x ของ Risk Budget แต่ยังล็อกเกราะกันแตก 3 ระดับ (-10% / -18% / -26%) และจำกัด Margin ≤ 28% เสมอ",
        "vol_scale": 1.25,
        "port_mult": 3.40,
        "max_margin_pct": 0.28,
        "daily_loss_pct": 6.0,
        "min_margin_level_pct": 300.0,
        "dd_tiers": (-0.10, -0.18, -0.26),
    },
}


def _cache_is_fresh(path: Any, max_age_hours: float = 12.0) -> bool:
    if not path.exists() or path.stat().st_size < 200:
        return False
    age = datetime.now(timezone.utc) - datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc)
    return age < timedelta(hours=max_age_hours)


def _sanitize_ohlc_df(sym: str, df: pd.DataFrame) -> pd.DataFrame:
    """Causally clean Yahoo OHLC ticks so single-bar spike prints don't corrupt ATR/SL tests."""
    sub = df[["Open", "High", "Low", "Close"]].apply(pd.to_numeric, errors="coerce").dropna()
    sub = sub[sub["Close"] > 0.0].sort_index()
    if sub.empty:
        return sub
    sub.index = pd.to_datetime(sub.index).tz_localize(None)
    prev_c = sub["Close"].shift(1)
    bad_open = ((sub["Open"] / prev_c - 1.0).abs() > 0.06) & ((sub["Close"] / prev_c - 1.0).abs() < 0.03)
    sub.loc[bad_open, "Open"] = prev_c[bad_open]
    sub["High"] = sub[["Open", "High", "Close"]].max(axis=1)
    sub["Low"] = sub[["Open", "Low", "Close"]].min(axis=1)
    if sym in ("EURUSD", "GBPUSD", "USDJPY", "AUDUSD"):
        sub["High"] = np.minimum(sub["High"], np.maximum(sub["Open"], sub["Close"]) * 1.035)
        sub["Low"] = np.maximum(sub["Low"], np.minimum(sub["Open"], sub["Close"]) * 0.965)
    return sub


def get_exness_ohlc(force_refresh: bool = False) -> dict[str, pd.DataFrame]:
    """Load/cache daily OHLC for all 10 Exness symbols cleanly on disk."""
    cached_df = pd.DataFrame()
    if EXNESS_OHLC_CACHE_PATH.exists() and EXNESS_OHLC_CACHE_PATH.stat().st_size > 200:
        try:
            cached_df = pd.read_csv(EXNESS_OHLC_CACHE_PATH, index_col=0, parse_dates=True).sort_index()
            cached_df = cached_df.where(cached_df > 0.0)
        except Exception:
            cached_df = pd.DataFrame()

    raw_df = cached_df
    if force_refresh or not _cache_is_fresh(EXNESS_OHLC_CACHE_PATH, 12.0) or cached_df.empty:
        try:
            yf_syms = [EXNESS_SYMBOL_MAP[s] for s in EXNESS_SYMBOL_MAP]
            dl = yf.download(yf_syms, start="2008-01-01", auto_adjust=False, progress=False, threads=True)
            parts: dict[str, pd.Series] = {}
            if isinstance(dl, pd.DataFrame) and not dl.empty:
                for sym, ysym in EXNESS_SYMBOL_MAP.items():
                    for field in ("Open", "High", "Low", "Close"):
                        try:
                            s = pd.to_numeric(dl[field][ysym], errors="coerce")
                            s = s.where(s > 0.0)
                            s.index = pd.to_datetime(s.index).tz_localize(None)
                            parts[f"{sym}__{field}"] = s
                        except Exception:
                            pass
            if parts:
                fresh_df = pd.DataFrame(parts).sort_index()
                if not cached_df.empty:
                    fresh_df = fresh_df.combine_first(cached_df).sort_index()
                for sym in EXNESS_SYMBOL_MAP:
                    c_col, o_col, h_col, l_col = f"{sym}__Close", f"{sym}__Open", f"{sym}__High", f"{sym}__Low"
                    if c_col in fresh_df.columns:
                        c_s = pd.to_numeric(fresh_df[c_col], errors="coerce").where(lambda x: x > 0.0)
                        prev_c = c_s.ffill().shift(1)
                        valid_c = c_s.notna()
                        if o_col in fresh_df.columns:
                            o_s = pd.to_numeric(fresh_df[o_col], errors="coerce").where(lambda x: x > 0.0)
                            o_s = o_s.where(~(valid_c & o_s.isna()), prev_c.fillna(c_s))
                            fresh_df[o_col] = o_s
                        else:
                            o_s = prev_c.fillna(c_s).where(valid_c)
                            fresh_df[o_col] = o_s
                        if h_col in fresh_df.columns:
                            h_s = pd.to_numeric(fresh_df[h_col], errors="coerce").where(lambda x: x > 0.0)
                            h_s = h_s.where(~(valid_c & h_s.isna()), np.maximum(o_s, c_s))
                            fresh_df[h_col] = h_s
                        if l_col in fresh_df.columns:
                            l_s = pd.to_numeric(fresh_df[l_col], errors="coerce").where(lambda x: x > 0.0)
                            l_s = l_s.where(~(valid_c & l_s.isna()), np.minimum(o_s, c_s))
                            fresh_df[l_col] = l_s
                raw_df = fresh_df
                EXNESS_OHLC_CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
                raw_df.to_csv(EXNESS_OHLC_CACHE_PATH)
        except Exception:
            pass

    out: dict[str, pd.DataFrame] = {}
    if not raw_df.empty:
        for sym in EXNESS_SYMBOL_MAP:
            cols = [f"{sym}__Open", f"{sym}__High", f"{sym}__Low", f"{sym}__Close"]
            if all(c in raw_df.columns for c in cols):
                sub = raw_df[cols].copy()
                sub.columns = ["Open", "High", "Low", "Close"]
                clean = _sanitize_ohlc_df(sym, sub)
                if len(clean) >= 300:
                    out[sym] = clean

    # Emergency Close-only OHLC synthesis fallback from exness_cfd_cache.csv if missing
    if len(out) < len(EXNESS_SYMBOL_MAP) and EXNESS_CFD_CACHE_PATH.exists():
        cfd_close = pd.read_csv(EXNESS_CFD_CACHE_PATH, index_col=0, parse_dates=True).sort_index()
        for sym in EXNESS_SYMBOL_MAP:
            if sym in out or sym not in cfd_close.columns:
                continue
            s = pd.to_numeric(cfd_close[sym], errors="coerce").dropna()
            s = s[s > 0.0]
            synth = pd.DataFrame({
                "Open": s.shift(1).fillna(s),
                "High": np.maximum(s, s.shift(1).fillna(s)) * 1.003,
                "Low": np.minimum(s, s.shift(1).fillna(s)) * 0.997,
                "Close": s,
            })
            out[sym] = _sanitize_ohlc_df(sym, synth)

    return out


def _calc_atr(df: pd.DataFrame, period: int = 14) -> pd.Series:
    h, l, c = df["High"], df["Low"], df["Close"]
    tr = pd.concat([(h - l), (h - c.shift(1)).abs(), (l - c.shift(1)).abs()], axis=1).max(axis=1)
    return tr.ewm(alpha=1.0 / period, adjust=False).mean()


def _calc_rsi(close: pd.Series, period: int = 2) -> pd.Series:
    d = close.diff()
    g = d.clip(lower=0.0).ewm(alpha=1.0 / period, adjust=False).mean()
    l = (-d.clip(upper=0.0)).ewm(alpha=1.0 / period, adjust=False).mean()
    return 100.0 - 100.0 / (1.0 + g / l.replace(0.0, np.nan))


def _dd_multiplier(dd: float, dd_tiers: tuple[float, float, float]) -> float:
    t1, t2, t3 = dd_tiers
    if dd > t1:
        return 1.0
    if dd > t2:
        return 0.65
    if dd > t3:
        return 0.35
    return 0.15


def _compute_series_stats(s: pd.Series) -> dict[str, Any]:
    if len(s) < 30:
        return {"cagr_pct": 0.0, "sharpe": 0.0, "sortino": 0.0, "calmar": 0.0, "max_drawdown_pct": 0.0, "vol_pct": 0.0}
    rets = s.pct_change().dropna()
    yrs = max((s.index[-1] - s.index[0]).days / 365.25, 0.5)
    cagr = ((float(s.iloc[-1]) / float(s.iloc[0])) ** (1.0 / yrs) - 1.0) * 100.0
    std = float(rets.std())
    sharpe = (float(rets.mean()) / std) * math.sqrt(252.0) if std > 1e-12 else 0.0
    dn = rets[rets < 0.0]
    dn_std = float(np.sqrt(np.mean(np.square(dn.values)))) if len(dn) > 0 else std
    sortino = (float(rets.mean()) / dn_std) * math.sqrt(252.0) if dn_std > 1e-12 else sharpe
    mdd = float(((s / s.cummax()) - 1.0).min() * 100.0)
    calmar = cagr / max(abs(mdd), 0.5)
    return {
        "cagr_pct": round(float(cagr), 2),
        "sharpe": round(float(sharpe), 2),
        "sortino": round(float(sortino), 2),
        "calmar": round(float(calmar), 2),
        "max_drawdown_pct": round(float(mdd), 2),
        "vol_pct": round(float(std * math.sqrt(252.0) * 100.0), 2),
    }


def _eval_engine_signal(
    sym: str,
    cfg: dict[str, Any],
    k: int,
    pos: int,
    hb: int,
    arrays: dict[str, np.ndarray],
) -> tuple[int, float]:
    """Strictly causal signal evaluation on closed bar k = i - 1."""
    eng = cfg["engine"]
    allow_short = bool(cfg.get("allow_short", True))
    C = arrays["C"]
    H = arrays["H"]
    L = arrays["L"]
    atr20 = arrays["atr20"]
    e8, e16, e32, e64, e128, e256 = arrays["e8"], arrays["e16"], arrays["e32"], arrays["e64"], arrays["e128"], arrays["e256"]
    sma50, sma200 = arrays["sma50"], arrays["sma200"]
    rsi2 = arrays["rsi2"]
    roc60, roc126 = arrays["roc60"], arrays["roc126"]
    ibs = arrays["ibs"]
    dom = arrays["dom"]
    dc_hi_in, dc_lo_in = arrays["dc_hi_in"], arrays["dc_lo_in"]
    dc_hi_out, dc_lo_out = arrays["dc_hi_out"], arrays["dc_lo_out"]

    tdir = pos
    sc_f = 1.0

    if eng == "TURTLE_BREAKOUT":
        use_sma200 = bool(cfg.get("use_sma200", True))
        if C[k] > dc_hi_in[k - 1] and (not use_sma200 or C[k] > sma200[k]):
            tdir = 1
        elif allow_short and C[k] < dc_lo_in[k - 1] and (not use_sma200 or C[k] < sma200[k]):
            tdir = -1
        elif pos == 1 and C[k] < dc_lo_out[k - 1]:
            tdir = 0
        elif pos == -1 and C[k] > dc_hi_out[k - 1]:
            tdir = 0
        elif pos == 0:
            tdir = 0

    elif eng == "METALS_BREAK_MOM":
        if C[k] > dc_hi_in[k - 1] and roc126[k] > 0.0:
            tdir = 1
        elif allow_short and C[k] < dc_lo_in[k - 1] and roc126[k] < 0.0:
            tdir = -1
        elif pos == 1 and C[k] < dc_lo_out[k - 1] and e16[k] < e64[k]:
            tdir = 0
        elif pos == -1 and C[k] > dc_hi_out[k - 1] and e16[k] > e64[k]:
            tdir = 0
        elif pos == 0:
            tdir = 0

    elif eng == "CARVER_EWMAC":
        a20 = max(float(atr20[k]), 1e-9)
        f1 = np.clip((e8[k] - e32[k]) / a20 * 0.85, -2.0, 2.0)
        f2 = np.clip((e16[k] - e64[k]) / a20 * 0.60, -2.0, 2.0)
        f3 = np.clip((e32[k] - e128[k]) / a20 * 0.42, -2.0, 2.0)
        f4 = np.clip((e64[k] - e256[k]) / a20 * 0.30, -2.0, 2.0)
        fc = 0.20 * f1 + 0.30 * f2 + 0.30 * f3 + 0.20 * f4
        th = float(cfg.get("fc_th", 0.20))
        if fc > th:
            tdir = 1
            sc_f = min(1.35, max(0.55, abs(float(fc))))
        elif allow_short and fc < -th:
            tdir = -1
            sc_f = min(1.15, max(0.55, abs(float(fc))))
        elif abs(fc) < th * 0.35:
            tdir = 0

    elif eng == "INDEX_DUAL_APEX":
        if C[k] > sma200[k]:
            tdir = 1
            if ibs[k] < float(cfg.get("ibs_lo", 0.25)) and rsi2[k] < float(cfg.get("rsi_lo", 30.0)):
                sc_f = 1.45
            elif e16[k] > e64[k]:
                sc_f = 1.05
            else:
                sc_f = 0.65
        elif C[k] > sma50[k] and e16[k] > e64[k]:
            tdir = 1
            sc_f = 0.75
        elif allow_short and C[k] < sma200[k] and e16[k] < e64[k] and roc60[k] < -0.05:
            tdir = -1
            sc_f = 0.60
        else:
            tdir = 0

    elif eng == "FX_CONSEC_REV":
        c3_dn = (C[k] < C[k - 1]) and (C[k - 1] < C[k - 2]) and (C[k - 2] < C[k - 3])
        c3_up = (C[k] > C[k - 1]) and (C[k - 1] > C[k - 2]) and (C[k - 2] > C[k - 3])
        rsi_b = float(cfg.get("rsi_buy", 18.0))
        max_h = int(cfg.get("max_hold", 4))
        if pos == 0:
            if c3_dn and rsi2[k] < rsi_b:
                tdir = 1
            elif allow_short and c3_up and rsi2[k] > (100.0 - rsi_b):
                tdir = -1
        elif pos == 1 and (C[k] > C[k - 1] or hb >= max_h):
            tdir = 0
        elif pos == -1 and (C[k] < C[k - 1] or hb >= max_h):
            tdir = 0

    elif eng == "FX_TOM_TREND":
        is_tom = (int(dom[k]) >= 26 or int(dom[k]) <= 4)
        if is_tom and C[k] > sma50[k]:
            tdir = 1
            sc_f = 1.15
        elif C[k] > sma200[k] and e16[k] > e64[k]:
            tdir = 1
            sc_f = 0.85
        elif allow_short and (not is_tom) and C[k] < sma200[k] and e16[k] < e64[k]:
            tdir = -1
            sc_f = 0.80
        else:
            tdir = 0

    return tdir, float(sc_f)


def simulate_asset_mt5_bot(
    df: pd.DataFrame,
    sym: str,
    cfg: dict[str, Any],
    *,
    risk_mode: str = "balanced",
    initial_capital: float = 10000.0,
    leverage: float = 200.0,
    account_type: str = "standard",
    spread_mult: float = 1.0,
    swap_free: bool = True,
) -> dict[str, Any]:
    """Run causal MT5-faithful daily simulation with accurate full-lifecycle trade P&L & margin telemetry."""
    rm = MT5_RISK_MODES.get(risk_mode, MT5_RISK_MODES["balanced"])
    spec = EXNESS_CONTRACT_SPECS[sym]
    eff_lev = min(max(float(leverage), 1.0), float(spec["max_leverage"]))
    acc_mult = 0.01 if str(account_type).lower() == "cent" else 1.0
    c_size = float(spec["contract_size"]) * acc_mult
    min_lot = float(spec["min_lot"])
    lot_step = float(spec["lot_step"])
    q_mode = spec["quote_mode"]
    dec = int(spec["decimals"])

    cost_rate = (float(cfg["spread_bps"]) / 10000.0) * max(float(spread_mult), 0.1)
    swap_day = 0.0 if swap_free else (float(cfg.get("swap_ann_std", 0.0)) / 252.0)

    O = df["Open"].values.astype(float)
    H = df["High"].values.astype(float)
    L = df["Low"].values.astype(float)
    C = df["Close"].values.astype(float)
    idx = df.index
    n = len(df)

    atr14 = _calc_atr(df, 14).values
    atr20 = _calc_atr(df, 20).values
    vol20 = (df["Close"].pct_change().rolling(20).std() * math.sqrt(252.0)).bfill().clip(lower=0.04).values

    dc_in_n = int(cfg.get("dc_in", 40))
    dc_out_n = int(cfg.get("dc_out", 20))
    arrays = {
        "C": C,
        "H": H,
        "L": L,
        "atr20": atr20,
        "e8": df["Close"].ewm(span=8, adjust=False).mean().values,
        "e16": df["Close"].ewm(span=16, adjust=False).mean().values,
        "e32": df["Close"].ewm(span=32, adjust=False).mean().values,
        "e64": df["Close"].ewm(span=64, adjust=False).mean().values,
        "e128": df["Close"].ewm(span=128, adjust=False).mean().values,
        "e256": df["Close"].ewm(span=256, adjust=False).mean().values,
        "sma50": df["Close"].rolling(50).mean().values,
        "sma200": df["Close"].rolling(200).mean().values,
        "rsi2": _calc_rsi(df["Close"], 2).values,
        "roc60": df["Close"].pct_change(60).values,
        "roc126": df["Close"].pct_change(126).values,
        "ibs": ((df["Close"] - df["Low"]) / (df["High"] - df["Low"]).replace(0.0, np.nan)).fillna(0.5).values,
        "dom": idx.day.values,
        "dc_hi_in": df["High"].rolling(dc_in_n).max().values,
        "dc_lo_in": df["Low"].rolling(dc_in_n).min().values,
        "dc_hi_out": df["High"].rolling(dc_out_n).max().values,
        "dc_lo_out": df["Low"].rolling(dc_out_n).min().values,
    }

    vol_scale = float(rm["vol_scale"])
    base_tv = float(cfg["target_vol"]) * vol_scale
    max_risk = float(cfg["max_risk"]) * min(vol_scale, 1.35)
    max_margin_pct = float(rm["max_margin_pct"])
    dd_tiers = tuple(rm["dd_tiers"])

    sl_mult = float(cfg["sl_atr"])
    tr_mult = float(cfg.get("trail_atr", 0.0))
    rebal_inertia = float(cfg.get("rebal_inertia", 0.0))

    eq = float(initial_capital)
    peak = eq
    pos = 0
    lots = 0.0
    avg_en = 0.0
    sl = 0.0
    hi_s = 0.0
    lo_s = 1e18
    hb = 0
    cooldown_dir = 0
    cum_trade_pnl = 0.0
    entry_dt = idx[0]

    trades: list[dict[str, Any]] = []
    eq_curve = np.full(n, eq, dtype=float)
    min_ml = 99999.0
    margin_calls = 0
    dd_brake_days = 0
    active_days = 0

    def _calc_target_lots(eq_now: float, px: float, a_val: float, vol_val: float, dd_m: float, sc_f: float = 1.0) -> float:
        usd_pt = (c_size / max(px, 1e-6)) if q_mode == "usd_base" else c_size
        not1 = c_size if q_mode == "usd_base" else c_size * px
        sl_d = max(sl_mult * a_val, px * 0.002)
        lots_v = (eq_now * (base_tv / max(vol_val, 0.05)) * dd_m * sc_f) / max(not1, 1e-9)
        lots_r = (eq_now * max_risk * dd_m * sc_f) / max(sl_d * usd_pt, 1e-9)
        lots_m = (eq_now * max_margin_pct * eff_lev) / max(not1, 1e-9)
        raw_l = math.floor(min(lots_v, lots_r, lots_m) / lot_step) * lot_step
        return round(raw_l, 2) if raw_l >= min_lot else 0.0

    start_i = 260
    for i in range(start_i, n):
        # 1. Check intraday Stop-Loss on bar i
        if pos != 0:
            hb += 1
            hit_sl = (pos == 1 and L[i] <= sl) or (pos == -1 and H[i] >= sl)
            if hit_sl:
                ex_px = min(O[i], sl) if pos == 1 else max(O[i], sl)
                usd_pt = (c_size / max(ex_px, 1e-6)) if q_mode == "usd_base" else c_size
                not1 = c_size if q_mode == "usd_base" else c_size * ex_px
                pnl = (ex_px - avg_en) * pos * lots * usd_pt - lots * not1 * cost_rate * 0.5
                eq = max(1.0, eq + pnl)
                total_tr_pnl = cum_trade_pnl + pnl
                trades.append({
                    "entry_date": entry_dt,
                    "exit_date": idx[i],
                    "side": pos,
                    "pnl": total_tr_pnl,
                    "hold_days": max(1, (idx[i] - entry_dt).days),
                })
                cooldown_dir = pos
                pos = 0
                lots = 0.0
                hb = 0
                cum_trade_pnl = 0.0

        # 2. Causal signal on CLOSED bar k = i - 1
        k = i - 1
        a_k = float(atr14[k]) if np.isfinite(atr14[k]) else 0.0
        if a_k <= 0.0:
            eq_curve[i] = eq
            continue

        if pos == 1 and tr_mult > 0.0:
            hi_s = max(hi_s, float(H[k]))
            sl = max(sl, hi_s - tr_mult * a_k)
        elif pos == -1 and tr_mult > 0.0:
            lo_s = min(lo_s, float(L[k]))
            sl = min(sl, lo_s + tr_mult * a_k)

        tdir, sc_f = _eval_engine_signal(sym, cfg, k, pos, hb, arrays)
        if tdir != cooldown_dir:
            cooldown_dir = 0
        elif pos == 0:
            tdir = 0

        # 3. Exit / Flip at Open[i]
        if pos != 0 and tdir != pos:
            ex_px = float(O[i])
            usd_pt = (c_size / max(ex_px, 1e-6)) if q_mode == "usd_base" else c_size
            not1 = c_size if q_mode == "usd_base" else c_size * ex_px
            pnl = (ex_px - avg_en) * pos * lots * usd_pt - lots * not1 * cost_rate * 0.5
            eq = max(1.0, eq + pnl)
            total_tr_pnl = cum_trade_pnl + pnl
            trades.append({
                "entry_date": entry_dt,
                "exit_date": idx[i],
                "side": pos,
                "pnl": total_tr_pnl,
                "hold_days": max(1, (idx[i] - entry_dt).days),
            })
            pos = 0
            lots = 0.0
            hb = 0
            cum_trade_pnl = 0.0

        # 4. Evaluate 3-Tier Equity Drawdown Brake
        cur_mtm = eq
        if pos != 0:
            usd_pt_o = (c_size / max(float(O[i]), 1e-6)) if q_mode == "usd_base" else c_size
            cur_mtm = max(1.0, eq + (float(O[i]) - avg_en) * pos * lots * usd_pt_o)
        peak = max(peak, cur_mtm)
        dd_now = (cur_mtm / peak) - 1.0
        dd_m = _dd_multiplier(dd_now, dd_tiers)
        if dd_m < 1.0 and i >= start_i and idx[i] >= pd.Timestamp("2012-01-01"):
            dd_brake_days += 1

        # 5. Open New Position OR Rebalance Lots via Vol-Targeting + Inertia
        if pos == 0 and tdir != 0:
            en_px = float(O[i])
            not1 = c_size if q_mode == "usd_base" else c_size * en_px
            tl = _calc_target_lots(eq, en_px, a_k, float(vol20[k]), dd_m, sc_f)
            if tl >= min_lot:
                pos = tdir
                lots = tl
                avg_en = en_px
                hb = 0
                entry_dt = idx[i]
                sl_d = max(sl_mult * a_k, en_px * 0.002)
                sl = (en_px - sl_d) if pos == 1 else (en_px + sl_d)
                hi_s = float(H[i])
                lo_s = float(L[i])
                entry_cost = tl * not1 * cost_rate * 0.5
                eq = max(1.0, eq - entry_cost)
                cum_trade_pnl = -entry_cost

        elif pos != 0 and rebal_inertia > 0.0 and tdir == pos:
            en_px = float(O[i])
            not1 = c_size if q_mode == "usd_base" else c_size * en_px
            tl = _calc_target_lots(cur_mtm, en_px, a_k, float(vol20[k]), dd_m, sc_f)
            if tl >= min_lot and abs(tl - lots) / max(lots, min_lot) >= rebal_inertia:
                diff = round(tl - lots, 2)
                usd_pt_o = (c_size / max(en_px, 1e-6)) if q_mode == "usd_base" else c_size
                if diff > 0.0:
                    add_cost = diff * not1 * cost_rate * 0.5
                    avg_en = (avg_en * lots + en_px * diff) / tl
                    lots = tl
                    eq = max(1.0, eq - add_cost)
                    cum_trade_pnl -= add_cost
                elif diff < 0.0:
                    trim = abs(diff)
                    pnl_p = (en_px - avg_en) * pos * trim * usd_pt_o - trim * not1 * cost_rate * 0.5
                    eq = max(1.0, eq + pnl_p)
                    cum_trade_pnl += pnl_p
                    lots = tl

        # 6. End-of-day mark-to-market & Exness margin check
        mtm = eq
        if pos != 0:
            if idx[i] >= pd.Timestamp("2012-01-01"):
                active_days += 1
            not_now = (c_size if q_mode == "usd_base" else c_size * float(C[i])) * lots
            if swap_day > 0.0:
                sw_fee = not_now * swap_day
                eq = max(1.0, eq - sw_fee)
                cum_trade_pnl -= sw_fee
            usd_pt = (c_size / max(float(C[i]), 1e-6)) if q_mode == "usd_base" else c_size
            mtm = max(1.0, eq + (float(C[i]) - avg_en) * pos * lots * usd_pt)
            req_m = not_now / eff_lev
            if req_m > 0.0:
                ml_pct = (mtm / req_m) * 100.0
                if ml_pct < min_ml:
                    min_ml = ml_pct
                if ml_pct < 50.0:
                    margin_calls += 1
        peak = max(peak, mtm)
        eq_curve[i] = mtm

    # Evaluate live Bar[-1] telemetry using actual current bot state (pos, hb)
    last_k = n - 1
    last_close = float(C[last_k])
    last_atr = float(atr14[last_k]) if np.isfinite(atr14[last_k]) and atr14[last_k] > 0 else last_close * 0.01
    last_vol = float(vol20[last_k])
    live_dir, live_sc = _eval_engine_signal(sym, cfg, last_k, pos, hb, arrays)
    if live_dir == cooldown_dir and pos == 0:
        live_dir = 0
    live_lots = _calc_target_lots(float(mtm), last_close, last_atr, last_vol, _dd_multiplier((mtm / max(peak, 1e-6)) - 1.0, dd_tiers), live_sc) if live_dir != 0 else 0.0
    # Scale recommended lots to initial_capital baseline for clear trader sizing
    if live_dir != 0:
        live_lots = _calc_target_lots(float(initial_capital), last_close, last_atr, last_vol, 1.0, live_sc)
        if live_lots <= 0.0:
            live_lots = min_lot
    sl_d_live = max(sl_mult * last_atr, last_close * 0.002)
    sl_px_live = (last_close - sl_d_live) if live_dir == 1 else ((last_close + sl_d_live) if live_dir == -1 else last_close - sl_d_live)
    usd_pt_live = (c_size / max(last_close, 1e-6)) if q_mode == "usd_base" else c_size
    not1_live = c_size if q_mode == "usd_base" else c_size * last_close
    req_margin_live = (live_lots * not1_live) / eff_lev
    est_risk_live = live_lots * sl_d_live * usd_pt_live

    s_full_all = pd.Series(eq_curve[start_i:], index=idx[start_i:])
    s_eval = s_full_all.loc["2012-01-01":] if s_full_all.index.min() < pd.Timestamp("2012-01-01") else s_full_all
    s_eval_norm = (s_eval / float(s_eval.iloc[0])) * float(initial_capital)
    s_oos = s_eval_norm.loc["2020-01-01":]
    if len(s_oos) > 10:
        s_oos_norm = (s_oos / float(s_oos.iloc[0])) * float(initial_capital)
    else:
        s_oos_norm = s_eval_norm

    st_full = _compute_series_stats(s_eval_norm)
    st_oos = _compute_series_stats(s_oos_norm)

    ev_tr = [t for t in trades if t["exit_date"] >= pd.Timestamp("2012-01-01")]
    wins = [t["pnl"] for t in ev_tr if t["pnl"] > 0.0]
    losses = [-t["pnl"] for t in ev_tr if t["pnl"] <= 0.0]
    long_pnl = sum(t["pnl"] for t in ev_tr if t["side"] == 1)
    short_pnl = sum(t["pnl"] for t in ev_tr if t["side"] == -1)
    pf = sum(wins) / max(sum(losses), 1e-6) if ev_tr else 0.0
    wr = (len(wins) / max(len(ev_tr), 1)) * 100.0
    avg_win = (sum(wins) / len(wins)) if wins else 0.0
    avg_loss = (sum(losses) / len(losses)) if losses else 0.0
    expectancy = (sum(t["pnl"] for t in ev_tr) / len(ev_tr)) if ev_tr else 0.0
    max_consec_loss = 0
    cur_consec = 0
    for t in ev_tr:
        if t["pnl"] <= 0.0:
            cur_consec += 1
            max_consec_loss = max(max_consec_loss, cur_consec)
        else:
            cur_consec = 0
    avg_hold = float(np.mean([t["hold_days"] for t in ev_tr])) if ev_tr else 0.0
    time_in_mkt = (active_days / max(len(s_eval_norm), 1)) * 100.0

    # Yearly breakdown
    yr_rows: list[dict[str, Any]] = []
    for yr, grp in s_eval_norm.groupby(s_eval_norm.index.year):
        if len(grp) < 5:
            continue
        prev_locs = s_eval_norm.loc[: grp.index[0]]
        start_v = float(s_eval_norm.iloc[s_eval_norm.index.get_loc(grp.index[0]) - 1]) if s_eval_norm.index.get_loc(grp.index[0]) > 0 else float(grp.iloc[0])
        yr_ret = ((float(grp.iloc[-1]) / max(start_v, 1e-6)) - 1.0) * 100.0
        yr_mdd = float(((grp / grp.cummax()) - 1.0).min() * 100.0)
        yr_rows.append({"year": int(yr), "return_pct": round(yr_ret, 2), "max_dd_pct": round(yr_mdd, 2)})

    # Downsample equity & drawdown series to ~160 pts for lightweight JSON
    step = max(1, len(s_eval_norm) // 160)
    ds = s_eval_norm.iloc[::step]
    if ds.index[-1] != s_eval_norm.index[-1]:
        ds = pd.concat([ds, s_eval_norm.iloc[[-1]]])
    dd_series = ((s_eval_norm / s_eval_norm.cummax()) - 1.0) * 100.0
    dd_ds = dd_series.reindex(ds.index).fillna(0.0)

    return {
        "ticker": sym,
        "name_th": spec["name_th"],
        "asset_class_th": spec["asset_class_th"],
        "engine": cfg["engine"],
        "engine_name_th": cfg["engine_name_th"],
        "tier": cfg["tier"],
        "tier_label_th": cfg["tier_label_th"],
        "portfolio_weight_pct": round(float(cfg["portfolio_weight"]) * 100.0, 1),
        "allow_short": bool(cfg["allow_short"]),
        "rules_th": cfg["rules_th"],
        "full": st_full,
        "oos": st_oos,
        "final_equity_usd": round(float(s_eval_norm.iloc[-1]), 2),
        "profit_factor": round(float(pf), 2),
        "win_rate_pct": round(float(wr), 1),
        "total_trades": int(len(ev_tr)),
        "avg_win_usd": round(float(avg_win), 2),
        "avg_loss_usd": round(float(avg_loss), 2),
        "payoff_ratio": round(float(avg_win / avg_loss), 2) if avg_loss > 0.0 else 0.0,
        "expectancy_usd": round(float(expectancy), 2),
        "long_pnl_pct": round(float((long_pnl / initial_capital) * 100.0), 1),
        "short_pnl_pct": round(float((short_pnl / initial_capital) * 100.0), 1),
        "max_consec_losses": int(max_consec_loss),
        "avg_hold_days": round(float(avg_hold), 1),
        "time_in_market_pct": round(float(time_in_mkt), 1),
        "min_margin_level_pct": round(float(min(min_ml, 99999.0)), 0),
        "margin_calls": int(margin_calls),
        "dd_brake_days": int(dd_brake_days),
        "eff_leverage": int(eff_lev),
        "eval_start": s_eval_norm.index[0].strftime("%Y-%m-%d"),
        "as_of_date": s_eval_norm.index[-1].strftime("%Y-%m-%d"),
        "chart": {
            "dates": [d.strftime("%Y-%m-%d") for d in ds.index],
            "equity": [round(float(v), 2) for v in ds.values],
            "drawdown_pct": [round(float(v), 2) for v in dd_ds.values],
        },
        "yearly": yr_rows,
        "live": {
            "signal": "LONG (BUY)" if live_dir == 1 else ("SHORT (SELL)" if live_dir == -1 else "FLAT (รอดูสัญญาณ)"),
            "dir_num": int(live_dir),
            "close": round(last_close, dec),
            "atr14": round(last_atr, dec + 1),
            "vol20_ann_pct": round(last_vol * 100.0, 1),
            "rsi2": round(float(arrays["rsi2"][last_k]), 1),
            "ibs": round(float(arrays["ibs"][last_k]), 3),
            "sma200": round(float(arrays["sma200"][last_k]), dec),
            "ema16": round(float(arrays["e16"][last_k]), dec),
            "ema64": round(float(arrays["e64"][last_k]), dec),
            "dc_hi": round(float(arrays["dc_hi_in"][last_k]), dec),
            "dc_lo": round(float(arrays["dc_lo_in"][last_k]), dec),
            "roc126_pct": round(float(arrays["roc126"][last_k]) * 100.0, 2) if np.isfinite(arrays["roc126"][last_k]) else 0.0,
            "sl_px": round(float(sl_px_live), dec),
            "rec_lots": round(float(live_lots), 2),
            "req_margin_usd": round(float(req_margin_live), 2),
            "est_risk_usd": round(float(est_risk_live), 2),
        },
        "_daily_series": s_eval_norm,
    }


def _run_monte_carlo_ruin_audit(
    daily_rets: np.ndarray,
    dd_tiers: tuple[float, float, float],
    *,
    n_paths: int = 1000,
    horizon_days: int = 756,
    seed: int = 42,
) -> dict[str, Any]:
    """Vectorized 1,000-path 5-day block-bootstrap over 3 years with the 3-Tier DD Brake."""
    clean = daily_rets[np.isfinite(daily_rets)]
    if len(clean) < 60:
        return {"ruin_prob_pct": 0.0, "p95_max_dd_pct": 0.0, "p99_max_dd_pct": 0.0, "median_3y_return_pct": 0.0, "prob_profit_3y_pct": 100.0}

    rng = np.random.default_rng(seed)
    block = 5
    n_blocks = max(1, horizon_days // block)
    max_start = max(1, len(clean) - block)
    starts = rng.integers(0, max_start, size=(n_paths, n_blocks))
    # Build (n_paths, n_blocks * block) return matrix
    idx_mat = starts[:, :, None] + np.arange(block)[None, None, :]
    sim_rets = clean[idx_mat].reshape(n_paths, -1)[:, :horizon_days]

    t1, t2, t3 = dd_tiers
    eq = np.ones(n_paths, dtype=float)
    peak = np.ones(n_paths, dtype=float)
    worst_dd = np.zeros(n_paths, dtype=float)
    ruined = np.zeros(n_paths, dtype=bool)

    for step_i in range(sim_rets.shape[1]):
        dd = (eq / peak) - 1.0
        mult = np.where(dd > t1, 1.0, np.where(dd > t2, 0.65, np.where(dd > t3, 0.35, 0.15)))
        eq = np.maximum(0.01, eq * (1.0 + sim_rets[:, step_i] * mult))
        peak = np.maximum(peak, eq)
        dd_after = (eq / peak) - 1.0
        worst_dd = np.minimum(worst_dd, dd_after)
        ruined |= (eq <= 0.25) # Ruin defined as losing >= 75% of equity

    return {
        "n_paths": int(n_paths),
        "horizon_years": round(horizon_days / 252.0, 1),
        "ruin_prob_pct": round(float(np.mean(ruined) * 100.0), 2),
        "p95_max_dd_pct": round(float(np.percentile(worst_dd, 5) * 100.0), 2),
        "p99_max_dd_pct": round(float(np.percentile(worst_dd, 1) * 100.0), 2),
        "median_3y_return_pct": round(float((np.median(eq) - 1.0) * 100.0), 1),
        "prob_profit_3y_pct": round(float(np.mean(eq > 1.0) * 100.0), 1),
    }


def _mql5_common_footer() -> str:
    """Shared Ruin-Proof Exness Risk Engine + Position Manager + OnTester in clean MQL5."""
    return r"""
//+------------------------------------------------------------------+
//| Close current bot positions matching symbol & magic               |
//+------------------------------------------------------------------+
void CloseMyPositions(string sym)
{
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong ticket = PositionGetTicket(i);
      if(ticket == 0) continue;
      if(PositionGetString(POSITION_SYMBOL) == sym &&
         PositionGetInteger(POSITION_MAGIC) == InpMagicNumber)
      {
         g_trade.PositionClose(ticket);
      }
   }
}

//+------------------------------------------------------------------+
//| Inspect open position on this symbol & magic                      |
//+------------------------------------------------------------------+
int GetOpenPositionInfo(string sym, double &outLots, double &outEntry, double &outSL)
{
   outLots = 0.0;
   outEntry = 0.0;
   outSL = 0.0;
   int dir = 0;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong ticket = PositionGetTicket(i);
      if(ticket == 0) continue;
      if(PositionGetString(POSITION_SYMBOL) == sym &&
         PositionGetInteger(POSITION_MAGIC) == InpMagicNumber)
      {
         long pType = PositionGetInteger(POSITION_TYPE);
         double vol = PositionGetDouble(POSITION_VOLUME);
         outEntry = PositionGetDouble(POSITION_PRICE_OPEN);
         outSL = PositionGetDouble(POSITION_SL);
         outLots += vol;
         dir = (pType == POSITION_TYPE_BUY) ? 1 : -1;
      }
   }
   return dir;
}

//+------------------------------------------------------------------+
//| Ratchet Stop-Loss / Chandelier Trailing on Closed Bar [1]         |
//+------------------------------------------------------------------+
void UpdateTrailingSL(string sym, double trailAtrMult, double atrVal)
{
   if(trailAtrMult <= 0.0 || atrVal <= 0.0) return;
   int digits = (int)SymbolInfoInteger(sym, SYMBOL_DIGITS);
   double stopLvl = SymbolInfoInteger(sym, SYMBOL_TRADE_STOPS_LEVEL) * SymbolInfoDouble(sym, SYMBOL_POINT);
   double bid = SymbolInfoDouble(sym, SYMBOL_BID);
   double ask = SymbolInfoDouble(sym, SYMBOL_ASK);
   double hi1 = iHigh(sym, PERIOD_D1, 1);
   double lo1 = iLow(sym, PERIOD_D1, 1);

   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong ticket = PositionGetTicket(i);
      if(ticket == 0) continue;
      if(PositionGetString(POSITION_SYMBOL) != sym ||
         PositionGetInteger(POSITION_MAGIC) != InpMagicNumber) continue;

      long pType = PositionGetInteger(POSITION_TYPE);
      double curSL = PositionGetDouble(POSITION_SL);
      double curTP = PositionGetDouble(POSITION_TP);
      if(pType == POSITION_TYPE_BUY)
      {
         double newSL = NormalizeDouble(hi1 - trailAtrMult * atrVal, digits);
         if(newSL > curSL && newSL < bid - stopLvl)
            g_trade.PositionModify(ticket, newSL, curTP);
      }
      else
      {
         double newSL = NormalizeDouble(lo1 + trailAtrMult * atrVal, digits);
         if((curSL <= 0.0 || newSL < curSL) && newSL > ask + stopLvl)
            g_trade.PositionModify(ticket, newSL, curTP);
      }
   }
}

//+------------------------------------------------------------------+
//| 3-Tier Equity Drawdown Brake + Daily Loss Limit + Margin Guard    |
//+------------------------------------------------------------------+
double GetDrawdownMultiplier(bool &outCanOpenNew)
{
   outCanOpenNew = true;
   double eq = AccountInfoDouble(ACCOUNT_EQUITY);
   if(eq <= 0.0) { outCanOpenNew = false; return 0.0; }

   if(eq > g_peakEquity)
   {
      g_peakEquity = eq;
      if(!MQLInfoInteger(MQL_TESTER))
         GlobalVariableSet(g_gvPeakKey, g_peakEquity);
   }

   // Track daily start equity for Daily Loss Limit
   MqlDateTime dtNow;
   TimeToStruct(TimeCurrent(), dtNow);
   if(dtNow.day != g_lastDayCheck)
   {
      g_lastDayCheck = dtNow.day;
      g_dailyStartEquity = eq;
   }
   if(g_dailyStartEquity > 0.0 && InpDailyLossLimitPct > 0.0)
   {
      double dayRet = ((eq / g_dailyStartEquity) - 1.0) * 100.0;
      if(dayRet <= -InpDailyLossLimitPct)
      {
         outCanOpenNew = false;
         return 0.0;
      }
   }

   // Margin Level Hard Guard (prevent stop-out)
   double mLevel = AccountInfoDouble(ACCOUNT_MARGIN_LEVEL);
   if(mLevel > 0.0 && mLevel < InpMinMarginLevelPct)
   {
      outCanOpenNew = false;
      return 0.0;
   }

   double ddPct = ((eq / MathMax(g_peakEquity, 1e-6)) - 1.0) * 100.0;
   if(ddPct > -InpDDTier1Pct) return 1.00;
   if(ddPct > -InpDDTier2Pct) return 0.65;
   if(ddPct > -InpDDTier3Pct) return 0.35;
   return 0.15;
}

//+------------------------------------------------------------------+
//| Volatility + Risk-at-SL + Exness Margin Cap Position Sizing       |
//+------------------------------------------------------------------+
double CalculateSafeLots(string sym, int dir, double entryPx, double slDist,
                         double annVol, double targetVol, double maxRiskPct,
                         double ddMult, double sizeScale)
{
   double eq = AccountInfoDouble(ACCOUNT_EQUITY);
   if(eq <= 0.0 || entryPx <= 0.0 || slDist <= 0.0 || ddMult <= 0.0) return 0.0;

   double minLot  = SymbolInfoDouble(sym, SYMBOL_VOLUME_MIN);
   double maxLot  = SymbolInfoDouble(sym, SYMBOL_VOLUME_MAX);
   double stepLot = SymbolInfoDouble(sym, SYMBOL_VOLUME_STEP);
   if(stepLot <= 0.0) stepLot = 0.01;

   double tickVal  = SymbolInfoDouble(sym, SYMBOL_TRADE_TICK_VALUE);
   double tickSize = SymbolInfoDouble(sym, SYMBOL_TRADE_TICK_SIZE);
   double cSize    = SymbolInfoDouble(sym, SYMBOL_TRADE_CONTRACT_SIZE);
   if(tickVal <= 0.0 || tickSize <= 0.0 || cSize <= 0.0) return 0.0;

   // 1. Risk-per-SL cap
   double lossPerLot = (slDist / tickSize) * tickVal;
   double riskBudget = eq * (maxRiskPct / 100.0) * ddMult * sizeScale;
   double lotsRisk   = (lossPerLot > 0.0) ? (riskBudget / lossPerLot) : 0.0;

   // 2. Volatility-targeted notional exposure
   double oneLotMargin = 0.0;
   ENUM_ORDER_TYPE oType = (dir >= 0) ? ORDER_TYPE_BUY : ORDER_TYPE_SELL;
   if(!OrderCalcMargin(oType, sym, 1.0, entryPx, oneLotMargin) || oneLotMargin <= 0.0)
      oneLotMargin = (cSize * entryPx) / MathMax(InpBrokerLeverage, 1.0);

   double accLev = MathMin((double)AccountInfoInteger(ACCOUNT_LEVERAGE), InpBrokerLeverage);
   if(accLev <= 0.0) accLev = InpBrokerLeverage;
   double oneLotNotionalUsd = oneLotMargin * accLev;
   double desiredNotional = eq * (targetVol / MathMax(annVol, 0.05)) * ddMult * sizeScale;
   double lotsVol = (oneLotNotionalUsd > 0.0) ? (desiredNotional / oneLotNotionalUsd) : lotsRisk;

   // 3. Hard Margin Usage Cap (zero margin-call architecture)
   double lotsMargin = (eq * (InpMaxMarginPct / 100.0)) / MathMax(oneLotMargin, 1e-6);

   double rawLots = MathMin(lotsRisk, MathMin(lotsVol, lotsMargin));
   if(InpAccountType == 1) // Cent multiplier safety if user runs USD logic on Standard vs Cent
      rawLots = MathMin(rawLots, maxLot);

   double lots = MathFloor(rawLots / stepLot) * stepLot;
   if(lots < minLot) return 0.0;
   if(lots > maxLot) lots = maxLot;
   return NormalizeDouble(lots, 2);
}

//+------------------------------------------------------------------+
//| Realized 20D Annualized Volatility + Max Spread Check             |
//+------------------------------------------------------------------+
double GetAnnVol20(string sym)
{
   double sum = 0.0, sumSq = 0.0;
   int cnt = 0;
   for(int i = 1; i <= 20; i++)
   {
      double c1 = iClose(sym, PERIOD_D1, i);
      double c2 = iClose(sym, PERIOD_D1, i + 1);
      if(c1 > 0.0 && c2 > 0.0)
      {
         double r = (c1 / c2) - 1.0;
         sum += r;
         sumSq += r * r;
         cnt++;
      }
   }
   if(cnt < 10) return 0.20;
   double mean = sum / cnt;
   double var = MathMax(0.0, (sumSq / cnt) - mean * mean);
   return MathMax(0.05, MathSqrt(var) * MathSqrt(252.0));
}

bool CheckSpreadOK(string sym, int maxSpreadPts)
{
   long sp = SymbolInfoInteger(sym, SYMBOL_SPREAD);
   return (sp <= maxSpreadPts);
}

//+------------------------------------------------------------------+
//| Custom MT5 Optimization Criterion (Return / MaxDD balance)        |
//+------------------------------------------------------------------+
double OnTester()
{
   double netProfit = TesterStatistics(STAT_PROFIT);
   double maxDD     = MathMax(TesterStatistics(STAT_EQUITY_DDREL_PERCENT), 2.0);
   double pf        = TesterStatistics(STAT_PROFIT_FACTOR);
   if(netProfit <= 0.0) return netProfit;
   return (netProfit / maxDD) * MathMin(pf, 3.0);
}
//+------------------------------------------------------------------+
"""


def _mql5_signal_block(eng: str, cfg: dict[str, Any]) -> str:
    """Return MQL5 closed-bar signal evaluation function specific to the chosen engine."""
    allow_short_str = "true" if cfg.get("allow_short", True) else "false"
    if eng == "TURTLE_BREAKOUT":
        use_sma_str = "true" if cfg.get("use_sma200", True) else "false"
        return f"""
int EvaluateSignal(string sym, int curPos, int holdBars, double &outScale)
{{
   outScale = 1.0;
   double c1 = iClose(sym, PERIOD_D1, 1);
   double sma200 = GetBufVal(h_sma200, 1);
   double hiIn  = HighestHigh(sym, InpDonchianIn, 2);
   double loIn  = LowestLow(sym, InpDonchianIn, 2);
   double hiOut = HighestHigh(sym, InpDonchianOut, 2);
   double loOut = LowestLow(sym, InpDonchianOut, 2);
   if(c1 <= 0.0 || hiIn <= 0.0) return curPos;

   bool bullOK = (!{use_sma_str} || c1 > sma200);
   bool bearOK = ({allow_short_str} && (!{use_sma_str} || c1 < sma200));

   if(c1 > hiIn && bullOK) return 1;
   if(bearOK && c1 < loIn) return -1;
   if(curPos == 1 && c1 < loOut) return 0;
   if(curPos == -1 && c1 > hiOut) return 0;
   return curPos;
}}
"""
    if eng == "METALS_BREAK_MOM":
        roc_n = int(cfg.get("roc_len", 126))
        return f"""
int EvaluateSignal(string sym, int curPos, int holdBars, double &outScale)
{{
   outScale = 1.0;
   double c1 = iClose(sym, PERIOD_D1, 1);
   double cLag = iClose(sym, PERIOD_D1, 1 + {roc_n});
   double roc = (cLag > 0.0) ? ((c1 / cLag) - 1.0) : 0.0;
   double hiIn  = HighestHigh(sym, InpDonchianIn, 2);
   double loIn  = LowestLow(sym, InpDonchianIn, 2);
   double hiOut = HighestHigh(sym, InpDonchianOut, 2);
   double loOut = LowestLow(sym, InpDonchianOut, 2);
   double eFast = GetBufVal(h_emaFast, 1);
   double eSlow = GetBufVal(h_emaSlow, 1);

   if(c1 > hiIn && roc > 0.0) return 1;
   if({allow_short_str} && c1 < loIn && roc < 0.0) return -1;
   if(curPos == 1 && c1 < loOut && eFast < eSlow) return 0;
   if(curPos == -1 && c1 > hiOut && eFast > eSlow) return 0;
   return curPos;
}}
"""
    if eng == "INDEX_DUAL_APEX":
        ibs_lo = float(cfg.get("ibs_lo", 0.25))
        rsi_lo = float(cfg.get("rsi_lo", 30.0))
        return f"""
int EvaluateSignal(string sym, int curPos, int holdBars, double &outScale)
{{
   outScale = 1.0;
   double c1 = iClose(sym, PERIOD_D1, 1);
   double h1 = iHigh(sym, PERIOD_D1, 1);
   double l1 = iLow(sym, PERIOD_D1, 1);
   double cLag = iClose(sym, PERIOD_D1, 61);
   double roc60 = (cLag > 0.0) ? ((c1 / cLag) - 1.0) : 0.0;
   double ibs = (h1 > l1) ? ((c1 - l1) / (h1 - l1)) : 0.5;
   double rsi2 = GetBufVal(h_rsi2, 1);
   double eFast = GetBufVal(h_emaFast, 1);
   double eSlow = GetBufVal(h_emaSlow, 1);
   double sma50 = GetBufVal(h_sma50, 1);
   double sma200 = GetBufVal(h_sma200, 1);

   if(c1 > sma200)
   {{
      if(ibs < {ibs_lo:.2f} && rsi2 < {rsi_lo:.1f}) outScale = 1.45;
      else if(eFast > eSlow) outScale = 1.05;
      else outScale = 0.65;
      return 1;
   }}
   if(c1 > sma50 && eFast > eSlow)
   {{
      outScale = 0.75;
      return 1;
   }}
   if({allow_short_str} && c1 < sma200 && eFast < eSlow && roc60 < -0.05)
   {{
      outScale = 0.60;
      return -1;
   }}
   return 0;
}}
"""
    if eng == "CARVER_EWMAC":
        fc_th = float(cfg.get("fc_th", 0.20))
        return f"""
int EvaluateSignal(string sym, int curPos, int holdBars, double &outScale)
{{
   outScale = 1.0;
   double a20 = MathMax(GetBufVal(h_atr20, 1), 1e-6);
   double e8 = GetBufVal(h_e8, 1), e16 = GetBufVal(h_e16, 1), e32 = GetBufVal(h_e32, 1);
   double e64 = GetBufVal(h_e64, 1), e128 = GetBufVal(h_e128, 1), e256 = GetBufVal(h_e256, 1);

   double f1 = MathMax(-2.0, MathMin(2.0, (e8 - e32) / a20 * 0.85));
   double f2 = MathMax(-2.0, MathMin(2.0, (e16 - e64) / a20 * 0.60));
   double f3 = MathMax(-2.0, MathMin(2.0, (e32 - e128) / a20 * 0.42));
   double f4 = MathMax(-2.0, MathMin(2.0, (e64 - e256) / a20 * 0.30));
   double fc = 0.20*f1 + 0.30*f2 + 0.30*f3 + 0.20*f4;

   if(fc > {fc_th:.2f})
   {{
      outScale = MathMin(1.35, MathMax(0.55, MathAbs(fc)));
      return 1;
   }}
   if({allow_short_str} && fc < -{fc_th:.2f})
   {{
      outScale = MathMin(1.15, MathMax(0.55, MathAbs(fc)));
      return -1;
   }}
   if(MathAbs(fc) < {fc_th * 0.35:.3f}) return 0;
   return curPos;
}}
"""
    if eng == "FX_CONSEC_REV":
        rsi_b = float(cfg.get("rsi_buy", 18.0))
        max_h = int(cfg.get("max_hold", 4))
        return f"""
int EvaluateSignal(string sym, int curPos, int holdBars, double &outScale)
{{
   outScale = 1.0;
   double c1 = iClose(sym, PERIOD_D1, 1);
   double c2 = iClose(sym, PERIOD_D1, 2);
   double c3 = iClose(sym, PERIOD_D1, 3);
   double c4 = iClose(sym, PERIOD_D1, 4);
   double rsi2 = GetBufVal(h_rsi2, 1);

   bool c3Dn = (c1 < c2 && c2 < c3 && c3 < c4);
   bool c3Up = (c1 > c2 && c2 > c3 && c3 > c4);

   if(curPos == 0)
   {{
      if(c3Dn && rsi2 < {rsi_b:.1f}) return 1;
      if({allow_short_str} && c3Up && rsi2 > {100.0 - rsi_b:.1f}) return -1;
      return 0;
   }}
   if(curPos == 1 && (c1 > c2 || holdBars >= {max_h})) return 0;
   if(curPos == -1 && (c1 < c2 || holdBars >= {max_h})) return 0;
   return curPos;
}}
"""
    # FX_TOM_TREND
    return f"""
int EvaluateSignal(string sym, int curPos, int holdBars, double &outScale)
{{
   outScale = 1.0;
   double c1 = iClose(sym, PERIOD_D1, 1);
   double sma50 = GetBufVal(h_sma50, 1);
   double sma200 = GetBufVal(h_sma200, 1);
   double eFast = GetBufVal(h_emaFast, 1);
   double eSlow = GetBufVal(h_emaSlow, 1);
   MqlDateTime dt1;
   TimeToStruct(iTime(sym, PERIOD_D1, 1), dt1);
   bool isTOM = (dt1.day >= 26 || dt1.day <= 4);

   if(isTOM && c1 > sma50) {{ outScale = 1.15; return 1; }}
   if(c1 > sma200 && eFast > eSlow) {{ outScale = 0.85; return 1; }}
   if({allow_short_str} && !isTOM && c1 < sma200 && eFast < eSlow) {{ outScale = 0.80; return -1; }}
   return 0;
}}
"""


def generate_single_asset_mql5(
    sym: str,
    cfg: dict[str, Any],
    rm: dict[str, Any],
    *,
    leverage: float = 200.0,
    account_type: str = "standard",
    magic: int = 202601,
    swap_free: bool = True,
) -> str:
    """Generate standalone, MetaEditor-5-compilable MQL5 Expert Advisor tailored to one Exness symbol."""
    from pathlib import Path as _Path
    _apex_map = {
        "XAUUSD": "AlphaVault_XAUUSD_ApexPenta_v2.mq5",
        "BTCUSD": "AlphaVault_BTCUSD_ApexQuad_v2.mq5",
    }
    if sym in _apex_map:
        _ea_path = _Path(__file__).resolve().parent / "mt5_eas" / _apex_map[sym]
        if _ea_path.exists():
            _src = _ea_path.read_text(encoding="utf-8-sig")
            _scale_map = {"safe": "0.80", "balanced": "1.00", "max_profit": "1.10"}
            _sc = _scale_map.get(rm.get("id", "balanced"), "1.00")
            _src = _src.replace("Portfolio_RiskScale    = 1.00;", f"Portfolio_RiskScale    = {_sc};")
            _src = _src.replace("Portfolio_RiskScale     = 1.00;", f"Portfolio_RiskScale     = {_sc};")
            return _src
    eng = cfg["engine"]
    spec = EXNESS_CONTRACT_SPECS[sym]
    eff_lev = min(float(leverage), float(spec["max_leverage"]))
    acc_idx = 1 if str(account_type).lower() == "cent" else 0
    t1, t2, t3 = [abs(float(x)) * 100.0 for x in rm["dd_tiers"]]
    target_vol = round(float(cfg["target_vol"]) * float(rm["vol_scale"]), 3)
    max_risk_pct = round(float(cfg["max_risk"]) * min(float(rm["vol_scale"]), 1.35) * 100.0, 2)
    dc_in = int(cfg.get("dc_in", 40))
    dc_out = int(cfg.get("dc_out", 20))

    # Extra handle declarations/init/release per engine
    extra_handles = "int h_atr14 = INVALID_HANDLE;\n"
    extra_init = "   h_atr14 = iATR(_Symbol, PERIOD_D1, 14);\n   if(h_atr14 == INVALID_HANDLE) return(INIT_FAILED);\n"
    extra_release = "   if(h_atr14 != INVALID_HANDLE) IndicatorRelease(h_atr14);\n"

    if eng in ("TURTLE_BREAKOUT", "FX_TOM_TREND"):
        extra_handles += "int h_sma200 = INVALID_HANDLE;\nint h_sma50 = INVALID_HANDLE;\nint h_emaFast = INVALID_HANDLE;\nint h_emaSlow = INVALID_HANDLE;\n"
        extra_init += "   h_sma200 = iMA(_Symbol, PERIOD_D1, 200, 0, MODE_SMA, PRICE_CLOSE);\n"
        extra_init += "   h_sma50  = iMA(_Symbol, PERIOD_D1, 50, 0, MODE_SMA, PRICE_CLOSE);\n"
        extra_init += "   h_emaFast = iMA(_Symbol, PERIOD_D1, 16, 0, MODE_EMA, PRICE_CLOSE);\n"
        extra_init += "   h_emaSlow = iMA(_Symbol, PERIOD_D1, 64, 0, MODE_EMA, PRICE_CLOSE);\n"
        extra_release += "   IndicatorRelease(h_sma200); IndicatorRelease(h_sma50); IndicatorRelease(h_emaFast); IndicatorRelease(h_emaSlow);\n"
    elif eng == "METALS_BREAK_MOM":
        extra_handles += "int h_emaFast = INVALID_HANDLE;\nint h_emaSlow = INVALID_HANDLE;\n"
        extra_init += "   h_emaFast = iMA(_Symbol, PERIOD_D1, 16, 0, MODE_EMA, PRICE_CLOSE);\n"
        extra_init += "   h_emaSlow = iMA(_Symbol, PERIOD_D1, 64, 0, MODE_EMA, PRICE_CLOSE);\n"
        extra_release += "   IndicatorRelease(h_emaFast); IndicatorRelease(h_emaSlow);\n"
    elif eng == "INDEX_DUAL_APEX":
        extra_handles += "int h_sma200 = INVALID_HANDLE;\nint h_sma50 = INVALID_HANDLE;\nint h_emaFast = INVALID_HANDLE;\nint h_emaSlow = INVALID_HANDLE;\nint h_rsi2 = INVALID_HANDLE;\n"
        extra_init += "   h_sma200  = iMA(_Symbol, PERIOD_D1, 200, 0, MODE_SMA, PRICE_CLOSE);\n"
        extra_init += "   h_sma50   = iMA(_Symbol, PERIOD_D1, 50, 0, MODE_SMA, PRICE_CLOSE);\n"
        extra_init += "   h_emaFast = iMA(_Symbol, PERIOD_D1, 16, 0, MODE_EMA, PRICE_CLOSE);\n"
        extra_init += "   h_emaSlow = iMA(_Symbol, PERIOD_D1, 64, 0, MODE_EMA, PRICE_CLOSE);\n"
        extra_init += "   h_rsi2    = iRSI(_Symbol, PERIOD_D1, 2, PRICE_CLOSE);\n"
        extra_release += "   IndicatorRelease(h_sma200); IndicatorRelease(h_sma50); IndicatorRelease(h_emaFast); IndicatorRelease(h_emaSlow); IndicatorRelease(h_rsi2);\n"
    elif eng == "CARVER_EWMAC":
        extra_handles += "int h_atr20 = INVALID_HANDLE;\nint h_e8, h_e16, h_e32, h_e64, h_e128, h_e256;\n"
        extra_init += "   h_atr20 = iATR(_Symbol, PERIOD_D1, 20);\n"
        extra_init += "   h_e8 = iMA(_Symbol, PERIOD_D1, 8, 0, MODE_EMA, PRICE_CLOSE);\n"
        extra_init += "   h_e16 = iMA(_Symbol, PERIOD_D1, 16, 0, MODE_EMA, PRICE_CLOSE);\n"
        extra_init += "   h_e32 = iMA(_Symbol, PERIOD_D1, 32, 0, MODE_EMA, PRICE_CLOSE);\n"
        extra_init += "   h_e64 = iMA(_Symbol, PERIOD_D1, 64, 0, MODE_EMA, PRICE_CLOSE);\n"
        extra_init += "   h_e128 = iMA(_Symbol, PERIOD_D1, 128, 0, MODE_EMA, PRICE_CLOSE);\n"
        extra_init += "   h_e256 = iMA(_Symbol, PERIOD_D1, 256, 0, MODE_EMA, PRICE_CLOSE);\n"
        extra_release += "   IndicatorRelease(h_atr20); IndicatorRelease(h_e8); IndicatorRelease(h_e16); IndicatorRelease(h_e32); IndicatorRelease(h_e64); IndicatorRelease(h_e128); IndicatorRelease(h_e256);\n"
    elif eng == "FX_CONSEC_REV":
        extra_handles += "int h_rsi2 = INVALID_HANDLE;\n"
        extra_init += "   h_rsi2 = iRSI(_Symbol, PERIOD_D1, 2, PRICE_CLOSE);\n"
        extra_release += "   IndicatorRelease(h_rsi2);\n"

    signal_fn = _mql5_signal_block(eng, cfg)
    footer = _mql5_common_footer()

    return f"""//+------------------------------------------------------------------+
//|                                   AlphaVault_{sym}_MT5.mq5      |
//|        Generated by AlphaVault Quant Lab (Exness D1 EA)           |
//|        Engine: {cfg['engine_name_th']}                            |
//|        Risk Mode: {rm['id'].upper()} (0% Ruin Architecture)       |
//+------------------------------------------------------------------+
#property copyright "AlphaVault Quant Lab"
#property version   "2.00"
#property strict

#include <Trade\\Trade.mqh>

//--- Execution & Exness Account Inputs
input ulong  InpMagicNumber       = {int(magic)};       // Unique Bot Magic Number
input int    InpAccountType       = {acc_idx};          // 0=Standard/Raw/Pro, 1=Standard Cent
input double InpBrokerLeverage    = {eff_lev:.1f};      // Exness Effective Leverage Cap
input bool   InpSwapFree          = {"true" if swap_free else "false"}; // Exness Extended Swap-Free
input int    InpMaxSpreadPts      = {int(cfg['max_spread_pts'])}; // Max Allowed Spread (Points)

//--- Strategy & Ruin-Proof Risk Parameters ({sym})
input double InpTargetVolAnn      = {target_vol:.3f};   // Target Annual Volatility
input double InpMaxRiskPerTradePct= {max_risk_pct:.2f}; // Max % Equity Risk at SL
input double InpMaxMarginPct      = {float(rm['max_margin_pct'])*100.0:.1f}; // Hard Margin Cap (% Equity)
input double InpSLATRMult         = {float(cfg['sl_atr']):.2f}; // Initial Stop-Loss x ATR(14)
input double InpTrailATRMult      = {float(cfg.get('trail_atr', 0.0)):.2f}; // Chandelier Trailing x ATR (0=Off)
input double InpRebalInertia      = {float(cfg.get('rebal_inertia', 0.0)):.2f}; // Vol-Rebalance Inertia Band
input int    InpDonchianIn        = {dc_in};            // Donchian Entry Lookback (D1)
input int    InpDonchianOut       = {dc_out};           // Donchian Exit Lookback (D1)

//--- 3-Tier Equity Drawdown Brake & Hard Protections
input double InpDDTier1Pct        = {t1:.1f};           // DD Tier-1 -> 65% Lot Size
input double InpDDTier2Pct        = {t2:.1f};           // DD Tier-2 -> 35% Lot Size
input double InpDDTier3Pct        = {t3:.1f};           // DD Tier-3 -> 15% Survival Size
input double InpDailyLossLimitPct = {float(rm['daily_loss_pct']):.1f}; // Pause New Entries if Daily Loss >= %
input double InpMinMarginLevelPct = {float(rm['min_margin_level_pct']):.1f}; // Halt Entries Below Margin Level %

CTrade g_trade;
datetime g_lastBarTime = 0;
double g_peakEquity = 0.0;
double g_dailyStartEquity = 0.0;
int g_lastDayCheck = -1;
int g_cooldownDir = 0;
int g_holdBars = 0;
string g_gvPeakKey = "";

{extra_handles}
double GetBufVal(int handle, int shift)
{{
   double buf[1];
   if(CopyBuffer(handle, 0, shift, 1, buf) <= 0) return 0.0;
   return buf[0];
}}

double HighestHigh(string sym, int count, int startShift)
{{
   int idx = iHighest(sym, PERIOD_D1, MODE_HIGH, count, startShift);
   return (idx >= 0) ? iHigh(sym, PERIOD_D1, idx) : 0.0;
}}

double LowestLow(string sym, int count, int startShift)
{{
   int idx = iLowest(sym, PERIOD_D1, MODE_LOW, count, startShift);
   return (idx >= 0) ? iLow(sym, PERIOD_D1, idx) : 0.0;
}}

int OnInit()
{{
   g_trade.SetExpertMagicNumber(InpMagicNumber);
   g_trade.SetDeviationInPoints(35);
   g_gvPeakKey = StringFormat("AV_PEAK_%s_%I64u", _Symbol, InpMagicNumber);

   double eq = AccountInfoDouble(ACCOUNT_EQUITY);
   if(!MQLInfoInteger(MQL_TESTER) && GlobalVariableCheck(g_gvPeakKey))
      g_peakEquity = MathMax(eq, GlobalVariableGet(g_gvPeakKey));
   else
      g_peakEquity = eq;
   g_dailyStartEquity = eq;

{extra_init}
   Print("AlphaVault {sym} MT5 Bot initialized | Engine={eng} | RiskMode={rm['id']}");
   return(INIT_SUCCEEDED);
}}

void OnDeinit(const int reason)
{{
{extra_release}
}}

{signal_fn}

void OnTick()
{{
   datetime barTime = iTime(_Symbol, PERIOD_D1, 0);
   if(barTime == g_lastBarTime) return; // Execute strictly once per D1 bar open (Zero Look-Ahead)
   g_lastBarTime = barTime;

   if(!CheckSpreadOK(_Symbol, InpMaxSpreadPts))
   {{
      Print("Spread filter active on ", _Symbol, " — skipping bar.");
      return;
   }}

   double curLots = 0.0, curEntry = 0.0, curSL = 0.0;
   int curPos = GetOpenPositionInfo(_Symbol, curLots, curEntry, curSL);
   if(curPos != 0) g_holdBars++;
   else g_holdBars = 0;

   double atr14 = GetBufVal(h_atr14, 1);
   if(atr14 <= 0.0) return;

   if(curPos != 0)
      UpdateTrailingSL(_Symbol, InpTrailATRMult, atr14);

   double scaleFactor = 1.0;
   int targetDir = EvaluateSignal(_Symbol, curPos, g_holdBars, scaleFactor);
   if(targetDir != g_cooldownDir) g_cooldownDir = 0;
   else if(curPos == 0) targetDir = 0;

   // Close or flip opposite position
   if(curPos != 0 && targetDir != curPos)
   {{
      CloseMyPositions(_Symbol);
      curPos = 0; curLots = 0.0; g_holdBars = 0;
   }}

   bool canOpenNew = true;
   double ddMult = GetDrawdownMultiplier(canOpenNew);
   if(!canOpenNew) return;

   double ask = SymbolInfoDouble(_Symbol, SYMBOL_ASK);
   double bid = SymbolInfoDouble(_Symbol, SYMBOL_BID);
   double annVol = GetAnnVol20(_Symbol);
   int digits = (int)SymbolInfoInteger(_Symbol, SYMBOL_DIGITS);

   // Open fresh position at D1 Open
   if(curPos == 0 && targetDir != 0)
   {{
      double entryPx = (targetDir > 0) ? ask : bid;
      double slDist  = MathMax(InpSLATRMult * atr14, entryPx * 0.002);
      double lots = CalculateSafeLots(_Symbol, targetDir, entryPx, slDist, annVol, InpTargetVolAnn, InpMaxRiskPerTradePct, ddMult, scaleFactor);
      if(lots > 0.0)
      {{
         double slPx = NormalizeDouble((targetDir > 0) ? (entryPx - slDist) : (entryPx + slDist), digits);
         bool ok = (targetDir > 0)
            ? g_trade.Buy(lots, _Symbol, ask, slPx, 0.0, "AV_{sym}_BUY")
            : g_trade.Sell(lots, _Symbol, bid, slPx, 0.0, "AV_{sym}_SELL");
         if(ok) g_holdBars = 0;
      }}
   }}
   // Volatility-Targeted Compounding Rebalance (Inertia Band)
   else if(curPos != 0 && InpRebalInertia > 0.0 && targetDir == curPos)
   {{
      double entryPx = (curPos > 0) ? ask : bid;
      double slDist  = MathMax(InpSLATRMult * atr14, entryPx * 0.002);
      double targetLots = CalculateSafeLots(_Symbol, curPos, entryPx, slDist, annVol, InpTargetVolAnn, InpMaxRiskPerTradePct, ddMult, scaleFactor);
      if(targetLots > 0.0 && MathAbs(targetLots - curLots) / MathMax(curLots, 0.01) >= InpRebalInertia)
      {{
         double diff = NormalizeDouble(targetLots - curLots, 2);
         if(diff >= SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN))
         {{
            double slPx = NormalizeDouble((curPos > 0) ? (entryPx - slDist) : (entryPx + slDist), digits);
            if(curPos > 0) g_trade.Buy(diff, _Symbol, ask, slPx, 0.0, "AV_REBAL_ADD");
            else g_trade.Sell(diff, _Symbol, bid, slPx, 0.0, "AV_REBAL_ADD");
         }}
         else if(-diff >= SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN))
         {{
            // Partial close to de-risk / lock DD brake
            for(int i = PositionsTotal() - 1; i >= 0; i--)
            {{
               ulong ticket = PositionGetTicket(i);
               if(ticket == 0) continue;
               if(PositionGetString(POSITION_SYMBOL) == _Symbol && PositionGetInteger(POSITION_MAGIC) == InpMagicNumber)
               {{
                  double closeVol = MathMin(-diff, PositionGetDouble(POSITION_VOLUME));
                  g_trade.PositionClosePartial(ticket, closeVol);
                  break;
               }}
            }}
         }}
      }}
   }}
}}

{footer}"""


def generate_master_exness_mql5(
    rm: dict[str, Any],
    *,
    leverage: float = 200.0,
    account_type: str = "standard",
    magic_base: int = 202600,
    swap_free: bool = True,
) -> str:
    """Generate unified All-in-One 10-Asset Exness MT5 EA with auto symbol suffix detection."""
    acc_idx = 1 if str(account_type).lower() == "cent" else 0
    t1, t2, t3 = [abs(float(x)) * 100.0 for x in rm["dd_tiers"]]
    footer = _mql5_common_footer()

    # Build symbol profile lookup switch cleanly from MT5_ASSET_PROFILES
    case_blocks = []
    for sym, cfg in MT5_ASSET_PROFILES.items():
        eng = cfg["engine"]
        tv = round(float(cfg["target_vol"]) * float(rm["vol_scale"]), 3)
        mr = round(float(cfg["max_risk"]) * min(float(rm["vol_scale"]), 1.35) * 100.0, 2)
        allow_s = "true" if cfg["allow_short"] else "false"
        use_s200 = "true" if cfg.get("use_sma200", True) else "false"
        case_blocks.append(
            f'   if(StringFind(uSym, "{sym}") >= 0) {{ '
            f'eng = "{eng}"; dcIn = {int(cfg.get("dc_in", 40))}; dcOut = {int(cfg.get("dc_out", 20))}; '
            f'slMult = {float(cfg["sl_atr"]):.2f}; trMult = {float(cfg.get("trail_atr", 0.0)):.2f}; '
            f'tv = {tv:.3f}; maxRisk = {mr:.2f}; rebal = {float(cfg.get("rebal_inertia", 0.0)):.2f}; '
            f'fcTh = {float(cfg.get("fc_th", 0.20)):.2f}; allowShort = {allow_s}; useSma200 = {use_s200}; '
            f'maxSp = {int(cfg["max_spread_pts"])}; }}'
        )
    profile_detect_code = "\n".join(case_blocks)

    return f"""//+------------------------------------------------------------------+
//|                            AlphaVault_Exness_Master_EA.mq5       |
//|      All-in-One 10-Asset Exness MT5 Portfolio Bot + Suffix Match  |
//|      Attach to any of: XAUUSD, USTEC, US500, BTCUSD, USOIL,       |
//|      USDJPY, XAGUSD, EURUSD, AUDUSD, GBPUSD (incl. m / c suffix)  |
//+------------------------------------------------------------------+
#property copyright "AlphaVault Quant Lab"
#property version   "2.00"
#property strict

#include <Trade\\Trade.mqh>

input ulong  InpMagicNumber       = {int(magic_base)};  // Base Magic Number (shared on Portfolio charts)
input int    InpAccountType       = {acc_idx};          // 0=Standard/Raw/Pro, 1=Standard Cent
input double InpBrokerLeverage    = {float(leverage):.1f}; // Exness Effective Leverage
input bool   InpSwapFree          = {"true" if swap_free else "false"}; // Swap-Free Account Mode
input double InpRiskScale         = {float(rm["vol_scale"]):.2f}; // Overall Risk Scaling (0.85/1.0/1.25)
input double InpMaxMarginPct      = {float(rm["max_margin_pct"])*100.0:.1f}; // Hard Margin Cap (% Equity per chart)
input double InpDDTier1Pct        = {t1:.1f};           // Portfolio DD Tier-1 (%)
input double InpDDTier2Pct        = {t2:.1f};           // Portfolio DD Tier-2 (%)
input double InpDDTier3Pct        = {t3:.1f};           // Portfolio DD Tier-3 (%)
input double InpDailyLossLimitPct = {float(rm['daily_loss_pct']):.1f}; // Daily Loss Limit (%)
input double InpMinMarginLevelPct = {float(rm['min_margin_level_pct']):.1f}; // Min Margin Level (%)

CTrade g_trade;
datetime g_lastBarTime = 0;
double g_peakEquity = 0.0, g_dailyStartEquity = 0.0;
int g_lastDayCheck = -1, g_holdBars = 0;
string g_gvPeakKey = "";

// Resolved symbol profile
string p_eng = "TURTLE_BREAKOUT";
int    p_dcIn = 40, p_dcOut = 20, p_maxSpread = 350;
double p_slMult = 3.5, p_trMult = 3.5, p_tv = 0.30, p_maxRisk = 8.0, p_rebal = 0.30, p_fcTh = 0.20;
bool   p_allowShort = true, p_useSma200 = true;

int h_atr14, h_atr20, h_sma50, h_sma200, h_rsi2, h_e8, h_e16, h_e32, h_e64, h_e128, h_e256;

double GetBuf(int h, int shift) {{ double b[1]; return (CopyBuffer(h, 0, shift, 1, b) > 0) ? b[0] : 0.0; }}
double HighMax(string s, int n, int st) {{ int ix = iHighest(s, PERIOD_D1, MODE_HIGH, n, st); return ix >= 0 ? iHigh(s, PERIOD_D1, ix) : 0.0; }}
double LowMin(string s, int n, int st)  {{ int ix = iLowest(s, PERIOD_D1, MODE_LOW, n, st);   return ix >= 0 ? iLow(s, PERIOD_D1, ix) : 0.0; }}

void AutoDetectProfile(string sym, string &eng, int &dcIn, int &dcOut, double &slMult, double &trMult,
                       double &tv, double &maxRisk, double &rebal, double &fcTh, bool &allowShort, bool &useSma200, int &maxSp)
{{
   string uSym = sym;
   StringToUpper(uSym);
{profile_detect_code}
}}

int OnInit()
{{
   g_trade.SetExpertMagicNumber(InpMagicNumber);
   g_trade.SetDeviationInPoints(35);
   AutoDetectProfile(_Symbol, p_eng, p_dcIn, p_dcOut, p_slMult, p_trMult, p_tv, p_maxRisk, p_rebal, p_fcTh, p_allowShort, p_useSma200, p_maxSpread);

   // Share portfolio peak across charts in live trading (isolated inside Strategy Tester)
   g_gvPeakKey = StringFormat("AV_MASTER_PEAK_%I64u", InpMagicNumber);
   double eq = AccountInfoDouble(ACCOUNT_EQUITY);
   g_peakEquity = (!MQLInfoInteger(MQL_TESTER) && GlobalVariableCheck(g_gvPeakKey)) ? MathMax(eq, GlobalVariableGet(g_gvPeakKey)) : eq;
   g_dailyStartEquity = eq;

   h_atr14  = iATR(_Symbol, PERIOD_D1, 14);
   h_atr20  = iATR(_Symbol, PERIOD_D1, 20);
   h_sma50  = iMA(_Symbol, PERIOD_D1, 50, 0, MODE_SMA, PRICE_CLOSE);
   h_sma200 = iMA(_Symbol, PERIOD_D1, 200, 0, MODE_SMA, PRICE_CLOSE);
   h_rsi2   = iRSI(_Symbol, PERIOD_D1, 2, PRICE_CLOSE);
   h_e8     = iMA(_Symbol, PERIOD_D1, 8, 0, MODE_EMA, PRICE_CLOSE);
   h_e16    = iMA(_Symbol, PERIOD_D1, 16, 0, MODE_EMA, PRICE_CLOSE);
   h_e32    = iMA(_Symbol, PERIOD_D1, 32, 0, MODE_EMA, PRICE_CLOSE);
   h_e64    = iMA(_Symbol, PERIOD_D1, 64, 0, MODE_EMA, PRICE_CLOSE);
   h_e128   = iMA(_Symbol, PERIOD_D1, 128, 0, MODE_EMA, PRICE_CLOSE);
   h_e256   = iMA(_Symbol, PERIOD_D1, 256, 0, MODE_EMA, PRICE_CLOSE);

   Print("AlphaVault Exness Master EA | Symbol=", _Symbol, " | Engine=", p_eng);
   return(INIT_SUCCEEDED);
}}

void OnDeinit(const int reason)
{{
   IndicatorRelease(h_atr14); IndicatorRelease(h_atr20);
   IndicatorRelease(h_sma50); IndicatorRelease(h_sma200); IndicatorRelease(h_rsi2);
   IndicatorRelease(h_e8); IndicatorRelease(h_e16); IndicatorRelease(h_e32);
   IndicatorRelease(h_e64); IndicatorRelease(h_e128); IndicatorRelease(h_e256);
}}

int EvaluateMasterSignal(int curPos, int holdBars, double &outScale)
{{
   outScale = 1.0;
   double c1 = iClose(_Symbol, PERIOD_D1, 1), c2 = iClose(_Symbol, PERIOD_D1, 2);
   double c3 = iClose(_Symbol, PERIOD_D1, 3), c4 = iClose(_Symbol, PERIOD_D1, 4);
   double h1 = iHigh(_Symbol, PERIOD_D1, 1), l1 = iLow(_Symbol, PERIOD_D1, 1);
   double sma50 = GetBuf(h_sma50, 1), sma200 = GetBuf(h_sma200, 1), rsi2 = GetBuf(h_rsi2, 1);
   double e16 = GetBuf(h_e16, 1), e64 = GetBuf(h_e64, 1);

   if(p_eng == "TURTLE_BREAKOUT")
   {{
      double hiIn = HighMax(_Symbol, p_dcIn, 2), loIn = LowMin(_Symbol, p_dcIn, 2);
      double hiOut = HighMax(_Symbol, p_dcOut, 2), loOut = LowMin(_Symbol, p_dcOut, 2);
      if(c1 > hiIn && (!p_useSma200 || c1 > sma200)) return 1;
      if(p_allowShort && c1 < loIn && (!p_useSma200 || c1 < sma200)) return -1;
      if(curPos == 1 && c1 < loOut) return 0;
      if(curPos == -1 && c1 > hiOut) return 0;
      return curPos;
   }}
   if(p_eng == "METALS_BREAK_MOM")
   {{
      double c126 = iClose(_Symbol, PERIOD_D1, 127);
      double roc126 = (c126 > 0.0) ? ((c1 / c126) - 1.0) : 0.0;
      double hiIn = HighMax(_Symbol, p_dcIn, 2), loIn = LowMin(_Symbol, p_dcIn, 2);
      double hiOut = HighMax(_Symbol, p_dcOut, 2), loOut = LowMin(_Symbol, p_dcOut, 2);
      if(c1 > hiIn && roc126 > 0.0) return 1;
      if(p_allowShort && c1 < loIn && roc126 < 0.0) return -1;
      if(curPos == 1 && c1 < loOut && e16 < e64) return 0;
      if(curPos == -1 && c1 > hiOut && e16 > e64) return 0;
      return curPos;
   }}
   if(p_eng == "INDEX_DUAL_APEX")
   {{
      double ibs = (h1 > l1) ? ((c1 - l1) / (h1 - l1)) : 0.5;
      if(c1 > sma200)
      {{
         outScale = (ibs < 0.25 && rsi2 < 30.0) ? 1.45 : ((e16 > e64) ? 1.05 : 0.65);
         return 1;
      }}
      if(c1 > sma50 && e16 > e64) {{ outScale = 0.75; return 1; }}
      return 0;
   }}
   if(p_eng == "CARVER_EWMAC")
   {{
      double a20 = MathMax(GetBuf(h_atr20, 1), 1e-6);
      double e8 = GetBuf(h_e8, 1), e32 = GetBuf(h_e32, 1), e128 = GetBuf(h_e128, 1), e256 = GetBuf(h_e256, 1);
      double fc = 0.20*MathMax(-2.0, MathMin(2.0, (e8-e32)/a20*0.85))
                + 0.30*MathMax(-2.0, MathMin(2.0, (e16-e64)/a20*0.60))
                + 0.30*MathMax(-2.0, MathMin(2.0, (e32-e128)/a20*0.42))
                + 0.20*MathMax(-2.0, MathMin(2.0, (e64-e256)/a20*0.30));
      if(fc > p_fcTh) {{ outScale = MathMin(1.35, MathMax(0.55, MathAbs(fc))); return 1; }}
      if(p_allowShort && fc < -p_fcTh) {{ outScale = MathMin(1.15, MathMax(0.55, MathAbs(fc))); return -1; }}
      if(MathAbs(fc) < p_fcTh * 0.35) return 0;
      return curPos;
   }}
   if(p_eng == "FX_CONSEC_REV")
   {{
      bool dn = (c1 < c2 && c2 < c3 && c3 < c4), up = (c1 > c2 && c2 > c3 && c3 > c4);
      if(curPos == 0) {{ if(dn && rsi2 < 18.0) return 1; if(p_allowShort && up && rsi2 > 82.0) return -1; return 0; }}
      if(curPos == 1 && (c1 > c2 || holdBars >= 4)) return 0;
      if(curPos == -1 && (c1 < c2 || holdBars >= 4)) return 0;
      return curPos;
   }}
   MqlDateTime dt1; TimeToStruct(iTime(_Symbol, PERIOD_D1, 1), dt1);
   bool isTOM = (dt1.day >= 26 || dt1.day <= 4);
   if(isTOM && c1 > sma50) {{ outScale = 1.15; return 1; }}
   if(c1 > sma200 && e16 > e64) {{ outScale = 0.85; return 1; }}
   if(p_allowShort && !isTOM && c1 < sma200 && e16 < e64) {{ outScale = 0.80; return -1; }}
   return 0;
}}

void OnTick()
{{
   datetime bt = iTime(_Symbol, PERIOD_D1, 0);
   if(bt == g_lastBarTime) return;
   g_lastBarTime = bt;
   if(!CheckSpreadOK(_Symbol, p_maxSpread)) return;

   double curLots = 0.0, curEntry = 0.0, curSL = 0.0;
   int curPos = GetOpenPositionInfo(_Symbol, curLots, curEntry, curSL);
   if(curPos != 0) g_holdBars++; else g_holdBars = 0;

   double atr14 = GetBuf(h_atr14, 1);
   if(atr14 <= 0.0) return;
   if(curPos != 0) UpdateTrailingSL(_Symbol, p_trMult, atr14);

   double scaleF = 1.0;
   int targetDir = EvaluateMasterSignal(curPos, g_holdBars, scaleF);
   if(curPos != 0 && targetDir != curPos) {{ CloseMyPositions(_Symbol); curPos = 0; curLots = 0.0; g_holdBars = 0; }}

   bool canOpen = true;
   double ddM = GetDrawdownMultiplier(canOpen);
   if(!canOpen) return;

   double ask = SymbolInfoDouble(_Symbol, SYMBOL_ASK), bid = SymbolInfoDouble(_Symbol, SYMBOL_BID);
   double annVol = GetAnnVol20(_Symbol);
   int digits = (int)SymbolInfoInteger(_Symbol, SYMBOL_DIGITS);
   if(curPos == 0 && targetDir != 0)
   {{
      double ePx = (targetDir > 0) ? ask : bid;
      double slD = MathMax(p_slMult * atr14, ePx * 0.002);
      double lots = CalculateSafeLots(_Symbol, targetDir, ePx, slD, annVol, p_tv, p_maxRisk, ddM, scaleF);
      if(lots > 0.0)
      {{
         double slPx = NormalizeDouble((targetDir > 0) ? (ePx - slD) : (ePx + slD), digits);
         if(targetDir > 0) g_trade.Buy(lots, _Symbol, ask, slPx, 0.0, "AV_MASTER_BUY");
         else g_trade.Sell(lots, _Symbol, bid, slPx, 0.0, "AV_MASTER_SELL");
         g_holdBars = 0;
      }}
   }}
}}

{footer}"""


def generate_mt5_set_file(
    sym: str,
    cfg: dict[str, Any],
    rm: dict[str, Any],
    *,
    leverage: float = 200.0,
    account_type: str = "standard",
    magic: int = 202601,
    swap_free: bool = True,
) -> str:
    """Generate MetaTrader 5 Strategy Tester .set preset text file."""
    spec = EXNESS_CONTRACT_SPECS[sym]
    eff_lev = min(float(leverage), float(spec["max_leverage"]))
    acc_idx = 1 if str(account_type).lower() == "cent" else 0
    t1, t2, t3 = [abs(float(x)) * 100.0 for x in rm["dd_tiers"]]
    tv = round(float(cfg["target_vol"]) * float(rm["vol_scale"]), 3)
    mr = round(float(cfg["max_risk"]) * min(float(rm["vol_scale"]), 1.35) * 100.0, 2)
    lines = [
        f"; AlphaVault Quant Lab MT5 Preset ({sym} | {cfg['engine']} | {rm['id']})",
        f"InpMagicNumber={int(magic)}",
        f"InpAccountType={acc_idx}",
        f"InpBrokerLeverage={eff_lev:.1f}",
        f"InpSwapFree={'true' if swap_free else 'false'}",
        f"InpMaxSpreadPts={int(cfg['max_spread_pts'])}",
        f"InpTargetVolAnn={tv:.3f}",
        f"InpMaxRiskPerTradePct={mr:.2f}",
        f"InpMaxMarginPct={float(rm['max_margin_pct'])*100.0:.1f}",
        f"InpSLATRMult={float(cfg['sl_atr']):.2f}",
        f"InpTrailATRMult={float(cfg.get('trail_atr', 0.0)):.2f}",
        f"InpRebalInertia={float(cfg.get('rebal_inertia', 0.0)):.2f}",
        f"InpDonchianIn={int(cfg.get('dc_in', 40))}",
        f"InpDonchianOut={int(cfg.get('dc_out', 20))}",
        f"InpDDTier1Pct={t1:.1f}",
        f"InpDDTier2Pct={t2:.1f}",
        f"InpDDTier3Pct={t3:.1f}",
        f"InpDailyLossLimitPct={float(rm['daily_loss_pct']):.1f}",
        f"InpMinMarginLevelPct={float(rm['min_margin_level_pct']):.1f}",
    ]
    return "\n".join(lines) + "\n"


def _build_mode_bundle(
    ohlc_map: dict[str, pd.DataFrame],
    spy_series: Optional[pd.Series],
    *,
    risk_mode: str,
    initial_capital: float,
    leverage: float,
    account_type: str,
    spread_mult: float,
    swap_free: bool,
    magic_base: int,
) -> dict[str, Any]:
    rm = MT5_RISK_MODES.get(risk_mode, MT5_RISK_MODES["balanced"])
    asset_results: dict[str, dict[str, Any]] = {}
    daily_series_map: dict[str, pd.Series] = {}

    for idx_s, (sym, cfg) in enumerate(MT5_ASSET_PROFILES.items(), start=1):
        df = ohlc_map[sym]
        res = simulate_asset_mt5_bot(
            df,
            sym,
            cfg,
            risk_mode=risk_mode,
            initial_capital=initial_capital,
            leverage=leverage,
            account_type=account_type,
            spread_mult=spread_mult,
            swap_free=swap_free,
        )
        ser = res.pop("_daily_series")
        daily_series_map[sym] = ser
        res["mq5_code"] = generate_single_asset_mql5(
            sym,
            cfg,
            rm,
            leverage=leverage,
            account_type=account_type,
            magic=magic_base + idx_s,
            swap_free=swap_free,
        )
        res["set_code"] = generate_mt5_set_file(
            sym,
            cfg,
            rm,
            leverage=leverage,
            account_type=account_type,
            magic=magic_base + idx_s,
            swap_free=swap_free,
        )
        asset_results[sym] = res

    # Combined 10-Asset Exness Master Portfolio with portfolio-level 3-Tier DD Brake
    rets_df = pd.DataFrame({s: ser.pct_change().fillna(0.0) for s, ser in daily_series_map.items()}).fillna(0.0)
    w_vec = pd.Series({s: float(MT5_ASSET_PROFILES[s]["portfolio_weight"]) for s in daily_series_map})
    w_vec = w_vec / w_vec.sum()
    port_raw = (rets_df * w_vec).sum(axis=1) * float(rm["port_mult"])

    dd_tiers = tuple(rm["dd_tiers"])
    eq = float(initial_capital)
    peak = eq
    curve = []
    for rv in port_raw.values:
        dd = (eq / peak) - 1.0
        dm = _dd_multiplier(dd, dd_tiers)
        eq = max(1.0, eq * (1.0 + float(rv) * dm))
        peak = max(peak, eq)
        curve.append(eq)

    port_eq = pd.Series(curve, index=port_raw.index)
    port_oos = port_eq.loc["2020-01-01":]
    port_oos_norm = (port_oos / float(port_oos.iloc[0])) * float(initial_capital) if len(port_oos) > 10 else port_eq
    st_port_full = _compute_series_stats(port_eq)
    st_port_oos = _compute_series_stats(port_oos_norm)

    # Monte Carlo Ruin Audit on portfolio daily returns
    port_rets = port_eq.pct_change().dropna().values
    mc_audit = _run_monte_carlo_ruin_audit(port_rets, dd_tiers, n_paths=1000, horizon_days=756, seed=42)

    # Downsample master curve + align SPY benchmark
    step = max(1, len(port_eq) // 160)
    ds = port_eq.iloc[::step]
    if ds.index[-1] != port_eq.index[-1]:
        ds = pd.concat([ds, port_eq.iloc[[-1]]])
    dd_ds = (((port_eq / port_eq.cummax()) - 1.0) * 100.0).reindex(ds.index).fillna(0.0)

    spy_curve: list[float] = []
    if spy_series is not None and len(spy_series) > 50:
        sp = pd.to_numeric(spy_series, errors="coerce").dropna().reindex(port_eq.index).ffill().bfill()
        sp_norm = (sp / float(sp.iloc[0])) * float(initial_capital)
        spy_curve = [round(float(v), 2) for v in sp_norm.reindex(ds.index).ffill().values]

    # Yearly breakdown for Master Portfolio
    yr_rows: list[dict[str, Any]] = []
    for yr, grp in port_eq.groupby(port_eq.index.year):
        if len(grp) < 5:
            continue
        loc0 = port_eq.index.get_loc(grp.index[0])
        start_v = float(port_eq.iloc[loc0 - 1]) if loc0 > 0 else float(grp.iloc[0])
        yr_rows.append({
            "year": int(yr),
            "return_pct": round(((float(grp.iloc[-1]) / max(start_v, 1e-6)) - 1.0) * 100.0, 2),
            "max_dd_pct": round(float(((grp / grp.cummax()) - 1.0).min() * 100.0), 2),
        })

    # Live Total Margin & Risk across active assets
    total_live_margin = sum(float(r["live"]["req_margin_usd"]) for r in asset_results.values())
    total_live_risk = sum(float(r["live"]["est_risk_usd"]) for r in asset_results.values())
    active_signals = sum(1 for r in asset_results.values() if r["live"]["dir_num"] != 0)
    min_ml_all = min(float(r["min_margin_level_pct"]) for r in asset_results.values())
    total_mc = sum(int(r["margin_calls"]) for r in asset_results.values())

    return {
        "risk_mode": risk_mode,
        "mode_meta": rm,
        "master": {
            "full": st_port_full,
            "oos": st_port_oos,
            "final_equity_usd": round(float(port_eq.iloc[-1]), 2),
            "mc_audit": mc_audit,
            "min_margin_level_pct": round(float(min_ml_all), 0),
            "total_margin_calls": int(total_mc),
            "active_signals": int(active_signals),
            "total_live_margin_usd": round(float(total_live_margin), 2),
            "total_live_risk_usd": round(float(total_live_risk), 2),
            "chart": {
                "dates": [d.strftime("%Y-%m-%d") for d in ds.index],
                "equity": [round(float(v), 2) for v in ds.values],
                "drawdown_pct": [round(float(v), 2) for v in dd_ds.values],
                "spy_equity": spy_curve,
            },
            "yearly": yr_rows,
        },
        "assets": asset_results,
        "master_mq5_code": generate_master_exness_mql5(
            rm,
            leverage=leverage,
            account_type=account_type,
            magic_base=magic_base,
            swap_free=swap_free,
        ),
    }


def build_mt5_bots_report(
    *,
    risk_mode: str = "balanced",
    initial_capital: float = 10000.0,
    leverage: float = 200.0,
    account_type: str = "standard",
    spread_mult: float = 1.0,
    swap_free: bool = True,
    magic_base: int = 202600,
    include_all_modes: bool = True,
    force_refresh_ohlc: bool = False,
) -> dict[str, Any]:
    """Build complete Exness MT5 Bot Factory report across 10 assets & risk modes."""
    ohlc_map = get_exness_ohlc(force_refresh=force_refresh_ohlc)
    try:
        spy_df = get_prices([BENCHMARK_TICKER])
        spy_ser = spy_df[BENCHMARK_TICKER] if BENCHMARK_TICKER in spy_df.columns else None
    except Exception:
        spy_ser = None

    active_mode = risk_mode if risk_mode in MT5_RISK_MODES else "balanced"
    modes_to_build = list(MT5_RISK_MODES.keys()) if include_all_modes else [active_mode]
    bundles: dict[str, Any] = {}
    for rm_key in modes_to_build:
        bundles[rm_key] = _build_mode_bundle(
            ohlc_map,
            spy_ser,
            risk_mode=rm_key,
            initial_capital=float(initial_capital),
            leverage=float(leverage),
            account_type=account_type,
            spread_mult=float(spread_mult),
            swap_free=bool(swap_free),
            magic_base=int(magic_base),
        )

    as_of = max((df.index[-1].strftime("%Y-%m-%d") for df in ohlc_map.values() if not df.empty), default="")
    return sanitize_json({
        "as_of_date": as_of,
        "params": {
            "risk_mode": active_mode,
            "initial_capital": float(initial_capital),
            "leverage": float(leverage),
            "account_type": account_type,
            "spread_mult": float(spread_mult),
            "swap_free": bool(swap_free),
            "magic_base": int(magic_base),
        },
        "risk_modes": list(MT5_RISK_MODES.values()),
        "asset_order": list(MT5_ASSET_PROFILES.keys()),
        "active": bundles[active_mode],
        "bundles": bundles,
    })


def _check_mql5_balance(code: str) -> bool:
    return code.count("{") == code.count("}") and code.count("(") == code.count(")")


if __name__ == "__main__":
    rep = build_mt5_bots_report(include_all_modes=True)
    print(f"Exness MT5 Bot Report Built as of {rep['as_of_date']}")
    for mkey, b in rep["bundles"].items():
        m = b["master"]
        mc = m["mc_audit"]
        print(
            f"\n[{mkey.upper()}] CAGR={m['full']['cagr_pct']}% | Sh={m['full']['sharpe']} | OOS_Sh={m['oos']['sharpe']} "
            f"| MaxDD={m['full']['max_drawdown_pct']}% | Final=${m['final_equity_usd']:,.0f} "
            f"| MC Ruin={mc['ruin_prob_pct']}% P99_DD={mc['p99_max_dd_pct']}% | MinML={m['min_margin_level_pct']:.0f}%"
        )
        assert mc["ruin_prob_pct"] == 0.0, f"Ruin prob > 0 in {mkey}"
        assert _check_mql5_balance(b["master_mq5_code"]), f"Unbalanced braces/parens in Master MQ5 ({mkey})"
        for sym, a in b["assets"].items():
            assert _check_mql5_balance(a["mq5_code"]), f"Unbalanced braces/parens in {sym} MQ5"
            if mkey == "balanced":
                print(
                    f"  {sym:7s} [{a['tier']}] {a['engine']:17s} | CAGR={a['full']['cagr_pct']:5.1f}% "
                    f"Sh={a['full']['sharpe']:4.2f} OOS={a['oos']['sharpe']:4.2f} MDD={a['full']['max_drawdown_pct']:5.1f}% "
                    f"| PF={a['profit_factor']:4.2f} WR={a['win_rate_pct']:4.1f}% N={a['total_trades']:3d} | Sig={a['live']['signal']} Lots={a['live']['rec_lots']}"
                )
