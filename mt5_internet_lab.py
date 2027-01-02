"""Exness MT5 Internet Strategy Research & Multi-Tier Compounding Lab (Pure Python stdlib).

Discovers, verifies (strict T+1 zero-look-ahead on 2008-2026 real Exness OHLC cache),
audits across 4 selectable Drawdown / Compounding Tiers (0% Stop-Out Ruin target),
and generates compilable MQL5 (.mq5) + Strategy Tester (.set) code for MetaTrader 5.
"""

from __future__ import annotations

import csv
import datetime as dt
import json
import math
import pathlib
import random
import statistics
import urllib.parse
import urllib.request
from typing import Any

ROOT_DIR = pathlib.Path(__file__).resolve().parent
OHLC_CACHE_PATH = ROOT_DIR / "data" / "exness_ohlc_cache.csv"
MTF_CACHE_PATH = ROOT_DIR / "data" / "exness_mtf_ohlc_cache.csv"
EXTRA_OHLC_CACHE_PATH = ROOT_DIR / "data" / "exness_extra_ohlc_cache.csv"
SNAPSHOT_PATH = ROOT_DIR / "api" / "_snapshot" / "mt5_internet_lab.json"
EXNESS_PARITY_START = "2018-02-14"

TF_META: dict[str, dict[str, Any]] = {
    "M30": {"mt5_period": "PERIOD_M30", "bpy": 17520.0, "label_th": "30 นาที (M30)"},
    "H1": {"mt5_period": "PERIOD_H1", "bpy": 6000.0, "label_th": "1 ชั่วโมง (H1)"},
    "H2": {"mt5_period": "PERIOD_H2", "bpy": 4380.0, "label_th": "2 ชั่วโมง (H2)"},
    "H4": {"mt5_period": "PERIOD_H4", "bpy": 2190.0, "label_th": "4 ชั่วโมง (H4)"},
    "D1": {"mt5_period": "PERIOD_D1", "bpy": 252.0, "label_th": "รายวัน (D1)"},
    "W1": {"mt5_period": "PERIOD_W1", "bpy": 52.0, "label_th": "รายสัปดาห์ (W1)"},
    "MULTI": {"mt5_period": "PERIOD_D1", "bpy": 252.0, "label_th": "Multi-TF (H4+D1)"},
}

# Exness realistic spread assumptions (bps one-way) & nominal leverage margin caps
SPREAD_BPS = {
    "BTCUSD": 8.0,
    "ETHUSD": 9.0,
    "BNBUSD": 10.0,
    "SOLUSD": 11.0,
    "XRPUSD": 10.0,
    "XAUUSD": 3.5,
    "XAUAUD": 5.5,
    "XAUAUD_CME": 5.5,
    "USTEC": 2.0,
    "US500": 1.8,
    "EURUSD": 1.2,
    "USDJPY": 1.4,
    "USDJPY_CME": 1.4,
    "CHFJPY": 2.4,
    "CHFJPY_CME": 2.4,
    "USOIL": 6.0,
    "UKOIL": 6.0,
    "XNGUSD": 12.0,
    "NVDA": 4.0,
    "LLY": 3.5,
    "XPTUSD": 10.0,
    "MULTI": 4.5,
}

CONTRACT_NOTES = {
    "BTCUSD": "1.0 Lot = 1 BTC (Exness Crypto CFD)",
    "ETHUSD": "1.0 Lot = 1 ETH (Exness Crypto CFD)",
    "BNBUSD": "1.0 Lot = 1 BNB (Exness Crypto CFD, Swap-Free)",
    "SOLUSD": "1.0 Lot = 1 SOL (Exness Crypto CFD, Swap-Free)",
    "XRPUSD": "1.0 Lot = 100 XRP (Exness Crypto CFD)",
    "XAUUSD": "1.0 Lot = 100 oz (Exness Gold)",
    "XAUAUD_CME": "1.0 Lot = 100 oz Gold/AUD (CME GC/6A clean OHLC proxy for Exness XAUAUD)",
    "XPTUSD": "1.0 Lot = 100 oz (Exness Platinum Swap-Free)",
    "USTEC": "1.0 Lot = 1 Index Contract (Nasdaq 100)",
    "US500": "1.0 Lot = 1 Index Contract (S&P 500)",
    "EURUSD": "1.0 Lot = 100,000 EUR",
    "USDJPY": "1.0 Lot = 100,000 USD (Exness FX Major)",
    "USDJPY_CME": "1.0 Lot = 100,000 USD (CME 6J Futures inverted clean OHLC proxy for USDJPY)",
    "CHFJPY_CME": "1.0 Lot = 100,000 CHF (CME 6S/6J clean OHLC proxy for Exness CHFJPY)",
    "UKOIL": "1.0 Lot = 1,000 Barrels (Exness Brent Crude Oil CFD)",
    "XNGUSD": "1.0 Lot = 10,000 MMBtu (Exness Natural Gas CFD)",
    "NVDA": "1.0 Lot = 1 Share (Exness US Stock CFD)",
    "LLY": "1.0 Lot = 1 Share (Exness US Stock CFD)",
    "MULTI": "Single-Chart Multi-Symbol Master EA (ResolveBrokerSymbol auto-suffix)",
}

MAX_SPREAD_PTS = {
    "BTCUSD": 8500,
    "ETHUSD": 600,
    "BNBUSD": 400,
    "SOLUSD": 300,
    "XRPUSD": 250,
    "XAUUSD": 600,
    "XAUAUD": 900,
    "XAUAUD_CME": 900,
    "XPTUSD": 400,
    "USTEC": 350,
    "US500": 150,
    "EURUSD": 80,
    "USDJPY": 60,
    "USDJPY_CME": 60,
    "CHFJPY": 90,
    "CHFJPY_CME": 90,
    "UKOIL": 120,
    "XNGUSD": 150,
    "NVDA": 120,
    "LLY": 250,
    "MULTI": 8500,
}

# 6 Selectable Drawdown / Compounding Risk Tiers (10% DD Fortress up to 70% DD Apex Survival)
DD_TIERS: list[dict[str, Any]] = [
    {
        "id": "fortress",
        "label": "Tier 1: Fortress",
        "label_th": "ป้อมปราการ (DD ต่ำสุด)",
        "desc_th": "เน้นถนอมเงินต้นและกราฟนิ่งที่สุด เหมาะกับพอร์ตหลักระยะยาวหรือทุนก้อนใหญ่",
        "target_vol": 0.10,
        "dd_tiers": (-0.06, -0.10, -0.14),
        "dd_mults": (0.75, 0.50, 0.25),
        "max_lev": 1.20,
        "margin_cap_pct": 12.0,
        "max_trade_risk_pct": 8.0,
        "daily_loss_pct": 2.0,
        "min_margin_level_pct": 600.0,
        "use_fast_vol": False,
    },
    {
        "id": "balanced",
        "label": "Tier 2: Balanced",
        "label_th": "สมดุลแนะนำ (โตไวคุม DD)",
        "desc_th": "สมดุลระหว่างอัตราโตทบต้นกับ Drawdown ที่ถือสบายใจ ข้ามช่วงตลาดพักฐานได้",
        "target_vol": 0.20,
        "dd_tiers": (-0.10, -0.16, -0.24),
        "dd_mults": (0.75, 0.50, 0.25),
        "max_lev": 2.20,
        "margin_cap_pct": 20.0,
        "max_trade_risk_pct": 8.0,
        "daily_loss_pct": 3.5,
        "min_margin_level_pct": 450.0,
        "use_fast_vol": False,
    },
    {
        "id": "growth",
        "label": "Tier 3: Growth",
        "label_th": "เร่งทบต้น (รับ DD กลาง-สูง)",
        "desc_th": "เพิ่มเป้าหมายความผันผวนเป็น 28% เพื่อเร่ง CAGR ทบต้น พร้อมเบรก 3 ขั้นกันแตก",
        "target_vol": 0.28,
        "dd_tiers": (-0.13, -0.20, -0.29),
        "dd_mults": (0.72, 0.48, 0.20),
        "max_lev": 3.00,
        "margin_cap_pct": 25.0,
        "max_trade_risk_pct": 8.0,
        "daily_loss_pct": 4.5,
        "min_margin_level_pct": 380.0,
        "use_fast_vol": False,
    },
    {
        "id": "turbo",
        "label": "Tier 4: Turbo No-Ruin",
        "label_th": "เทอร์โบไม่แตก (Max Growth)",
        "desc_th": "คันเร่งสูงสุดพร้อมเกราะ 3 ขั้นและ Hard Margin Cap 26% (Static Ruin 0.00% ถึง 0.20%, Dynamic Blow-Up 0.00%)",
        "target_vol": 0.33,
        "dd_tiers": (-0.14, -0.22, -0.31),
        "dd_mults": (0.68, 0.44, 0.16),
        "max_lev": 3.40,
        "margin_cap_pct": 26.0,
        "max_trade_risk_pct": 8.0,
        "daily_loss_pct": 5.0,
        "min_margin_level_pct": 340.0,
        "use_fast_vol": False,
    },
    {
        "id": "hyper",
        "label": "Tier 5: Hyper-Kelly",
        "label_th": "เร่งทบต้นสูง (DD 45-60%)",
        "desc_th": "เร่งคันเร่งใกล้ Full-Kelly บน Fast Vol-Spike Shield และเบรก 3 ขั้น รองรับ DD 45-60% โดย Dynamic Blow-Up 0.00%",
        "target_vol": 0.50,
        "dd_tiers": (-0.25, -0.40, -0.54),
        "dd_mults": (0.68, 0.40, 0.16),
        "max_lev": 5.50,
        "margin_cap_pct": 36.0,
        "max_trade_risk_pct": 16.0,
        "daily_loss_pct": 7.0,
        "min_margin_level_pct": 250.0,
        "use_fast_vol": True,
    },
    {
        "id": "apex70",
        "label": "Tier 6: Apex Survival 70%",
        "label_th": "ทบต้นสุดขีด (DD 60-73% รอด 100%)",
        "desc_th": "โหมดทบต้นเต็มกำลังยอมรับ DD ทะลุ 60-70% แต่ล็อกโอกาสรอดด้วย Fast Vol Shield + เบรก 3 ขั้น (Dynamic Blow-Up 0.00%)",
        "target_vol": 0.68,
        "dd_tiers": (-0.34, -0.50, -0.64),
        "dd_mults": (0.65, 0.36, 0.14),
        "max_lev": 7.00,
        "margin_cap_pct": 42.0,
        "max_trade_risk_pct": 16.0,
        "daily_loss_pct": 9.0,
        "min_margin_level_pct": 200.0,
        "use_fast_vol": True,
    },
]

TIER_MAP = {t["id"]: t for t in DD_TIERS}

# v2.00 Discrete Multi-Ticket Tier Presets & Verified ALL-Server Exness Swap-Free Config
V2_SPREAD_BPS = {
    "XAUUSD": 3.5,
    "BTCUSD": 8.0,
    "ETHUSD": 10.0,
    "USTEC": 2.0,
}

V2_MAX_SPREAD_BPS = {
    "XAUUSD": 6.0,
    "BTCUSD": 15.0,
    "ETHUSD": 25.0,
    "USTEC": 6.0,
}

V2_HMR_LEV = {
    "XAUUSD": 100.0,
    "BTCUSD": 50.0,
    "ETHUSD": 50.0,
    "USTEC": 100.0,
}

V2_DISCRETE_TIERS: dict[str, dict[str, Any]] = {
    "fortress": {
        "id": "fortress", "risk_scale": 0.45, "max_port_risk_pct": 5.5, "max_sym_risk_pct": 3.5,
        "max_margin_pct": 12.0, "max_lev": 2.8,
        "dd_tiers": (-0.08, -0.14, -0.20), "dd_mults": (0.70, 0.45, 0.25),
    },
    "balanced": {
        "id": "balanced", "risk_scale": 0.78, "max_port_risk_pct": 9.5, "max_sym_risk_pct": 5.8,
        "max_margin_pct": 20.0, "max_lev": 5.0,
        "dd_tiers": (-0.14, -0.21, -0.29), "dd_mults": (0.68, 0.42, 0.22),
    },
    "growth": {
        "id": "growth", "risk_scale": 1.15, "max_port_risk_pct": 13.0, "max_sym_risk_pct": 7.8,
        "max_margin_pct": 27.0, "max_lev": 7.0,
        "dd_tiers": (-0.17, -0.26, -0.35), "dd_mults": (0.68, 0.42, 0.22),
    },
    "turbo": {
        "id": "turbo", "risk_scale": 1.50, "max_port_risk_pct": 16.0, "max_sym_risk_pct": 9.8,
        "max_margin_pct": 33.0, "max_lev": 9.5,
        "dd_tiers": (-0.20, -0.30, -0.40), "dd_mults": (0.65, 0.40, 0.20),
    },
    "hyper": {
        "id": "hyper", "risk_scale": 2.00, "max_port_risk_pct": 20.0, "max_sym_risk_pct": 12.0,
        "max_margin_pct": 40.0, "max_lev": 13.0,
        "dd_tiers": (-0.24, -0.36, -0.48), "dd_mults": (0.65, 0.40, 0.18),
    },
    "apex70": {
        "id": "apex70", "risk_scale": 2.55, "max_port_risk_pct": 24.0, "max_sym_risk_pct": 14.5,
        "max_margin_pct": 46.0, "max_lev": 16.0,
        "dd_tiers": (-0.28, -0.42, -0.56), "dd_mults": (0.62, 0.36, 0.16),
    },
}

# 10 Empirically Verified Internet-Sourced Strategies
MT5_INTERNET_STRATEGIES: list[dict[str, Any]] = [
    {
        "id": "hull_hma_btc",
        "name": "Hull HMA(55) Zero-Lag Trend",
        "name_th": "ฮัลล์ HMA(55) จับเทรนด์ไร้อาการหน่วง (L/S)",
        "symbol": "BTCUSD",
        "timeframe": "D1",
        "style": "Zero-Lag Trend",
        "source_ref": "Alan Hull (2005) Hull Moving Average + Yang-Zhang (2000) Vol Scaling",
        "allow_short": True,
        "use_yz": True,
        "sl_atr": 3.0,
        "trail_atr": 0.0,
        "params": {"hma_len": 55, "sma_len": 200},
        "summary_th": "ลดความหน่วงของเส้นค่าเฉลี่ยด้วย WMA 2 เท่าของครึ่งคาบ แล้วปรับขนาดไม้ตามความผันผวน Yang-Zhang ช่วยเกาะขาขึ้นใหญ่ของ BTC และ Short หนีขาลงได้",
        "rules_th": "BUY เมื่อความชัน HMA(55) เป็นบวกและ Close > SMA200 | SELL เมื่อความชัน HMA(55) เป็นลบและ Close < SMA200 | SL 3.0x ATR(14) | ออกเมื่อเงื่อนไขความชันพลิกกลับ",
        "strengths_th": "ตอบสนองไวกว่า SMA/EMA ในรอบเทรนด์ใหญ่ พร้อมคุมความผันผวนข้ามยุค BTC ด้วย Yang-Zhang",
        "risks_th": "เกิดสัญญาณสับขาหลอกช่วง BTC แกว่งไซด์เวย์แคบรอบเส้น SMA200",
        "infographic_steps": [
            {"stage": "1. Data", "title": "D1 OHLC ปิดแท่ง", "sub": "Shift 1 ไร้ Look-Ahead"},
            {"stage": "2. Signal", "title": "HMA(55) Slope", "sub": "+ SMA200 Filter"},
            {"stage": "3. Sizing", "title": "Yang-Zhang Vol", "sub": "Compound Risk%"},
            {"stage": "4. Guard", "title": "3-Stage DD Brake", "sub": "OrderCalcMargin Cap"},
        ],
    },
    {
        "id": "cppi_pyramid_btc",
        "name": "CPPI Floor Pyramiding Compounder",
        "name_th": "CPPI ซ้อนไม้ตามเทรนด์เบรกเอาต์ 50 วัน",
        "symbol": "BTCUSD",
        "timeframe": "D1",
        "style": "CPPI Pyramiding",
        "source_ref": "Black & Jones (1987) CPPI + Turtle 50D Breakout Scaling",
        "allow_short": False,
        "use_yz": True,
        "sl_atr": 3.0,
        "trail_atr": 3.5,
        "params": {"ema_fast": 20, "ema_slow": 60, "sma_len": 200, "bo_len": 50},
        "summary_th": "แบ่งน้ำหนักเป็น 3 ชั้นเฉพาะฝั่งชนะ: เริ่ม 0.80x เหนือ EMA60+SMA200, เพิ่มเป็น 1.05x เมื่อ EMA20>EMA60 และเร่งเป็น 1.35x เมื่อทะลุ High 50 วัน",
        "rules_th": "0.80x เมื่อ Close > EMA60 & SMA200 | 1.05x เมื่อ Close > EMA20 > EMA60 | 1.35x เมื่อทะลุ High 50 วัน (shift 1) | ลดขนาดทันทีตาม CPPI DD Brake เมื่อทุนร่วง",
        "strengths_th": "ทบต้นไวมากในช่วงขาขึ้นยาวโดยไม่ถัวเฉลี่ยขาลง (Anti-Martingale 100%)",
        "risks_th": "กรณีเบรกเอาต์ 50 วันหลอกแล้วดิ่งทันที อาจโดนย่อแรงก่อน DD Brake ทำงาน",
        "infographic_steps": [
            {"stage": "1. Filter", "title": "Macro Regime", "sub": "Close > EMA60 & SMA200"},
            {"stage": "2. Pyramid", "title": "3-Step Scale In", "sub": "0.80x / 1.05x / 1.35x"},
            {"stage": "3. Sizing", "title": "YZ Vol + Floor", "sub": "Anti-Martingale"},
            {"stage": "4. Guard", "title": "CPPI DD Brake", "sub": "SL 3.0x ATR + Margin Cap"},
        ],
    },
    {
        "id": "keltner_brk_btc",
        "name": "Keltner Channel Breakout + Chandelier",
        "name_th": "เบรกเอาต์กรอบ Keltner + ไหลตาม Chandelier",
        "symbol": "BTCUSD",
        "timeframe": "D1",
        "style": "Volatility Breakout",
        "source_ref": "Chester Keltner (1960) + Chuck LeBeau Chandelier Exit",
        "allow_short": False,
        "use_yz": True,
        "sl_atr": 3.2,
        "trail_atr": 3.5,
        "params": {"ema_len": 20, "atr_len": 20, "kc_mult": 1.8, "sma_len": 150, "mid_exit_mult": 1.0},
        "summary_th": "เข้าซื้อเมื่อราคาทะลุกรอบบน Keltner (EMA20 + 1.8x ATR20) เหนือ SMA150 แล้วปล่อยกำไรวิ่งตาม Chandelier Trail 3.5x ATR จึงเทรดน้อยแต่เก็บคำใหญ่",
        "rules_th": "BUY เมื่อ Close > EMA20 + 1.8x ATR(20) และ Close > SMA150 | ออกเมื่อหลุด Chandelier Trail 3.5x ATR หรือต่ำกว่า EMA20 - 1.0x ATR(20)",
        "strengths_th": "จำนวนไม้ต่ำมาก ลดต้นทุน Spread และจับคลื่นระเบิดความผันผวนของ BTC ได้เต็มรอบ",
        "risks_th": "อาจพลาดช่วงต้นรอบฟื้นตัวก่อนทะลุกรอบ และคืนกำไรบางส่วนตามระยะ Trail 3.5x ATR",
        "infographic_steps": [
            {"stage": "1. Channel", "title": "Keltner Upper", "sub": "EMA20 + 1.8x ATR20"},
            {"stage": "2. Gate", "title": "SMA150 Uptrend", "sub": "กรองเฉพาะเทรนด์ใหญ่"},
            {"stage": "3. Exit", "title": "Chandelier Trail", "sub": "3.5x ATR Trailing Stop"},
            {"stage": "4. Guard", "title": "Low-Freq Sizing", "sub": "YZ Vol + DD Brake"},
        ],
    },
    {
        "id": "kama_yz_trend",
        "name": "Kaufman KAMA + ER + Yang-Zhang",
        "name_th": "KAMA ปรับความไวตาม Efficiency Ratio (L/S)",
        "symbol": "BTCUSD",
        "timeframe": "D1",
        "style": "Adaptive Trend",
        "source_ref": "Perry Kaufman (1995) New Trading Systems + ER Noise Filter",
        "allow_short": True,
        "use_yz": True,
        "sl_atr": 3.0,
        "trail_atr": 0.0,
        "params": {"er_len": 20, "er_long": 0.22, "er_short": 0.28, "sma_len": 200},
        "summary_th": "กรองความสะอาดของเทรนด์ด้วย Kaufman Efficiency Ratio (ER) ให้เส้น KAMA นิ่งสนิทช่วงตลาดไซด์เวย์และเปิดเทรดเฉพาะเมื่อราคาวิ่งเป็นเส้นตรงมีประสิทธิภาพ",
        "rules_th": "BUY เมื่อ Close > KAMA(20), > SMA200 และ ER > 0.22 | SELL เมื่อ Close < KAMA(20), < SMA200 และ ER > 0.28 | ออกเมื่อ Close ตัด KAMA กลับฝั่ง",
        "strengths_th": "ตัดสัญญาณขยะช่วง Chop ได้ดีเยี่ยมและสมดุลทั้งฝั่ง Long และ Short",
        "risks_th": "อาจเข้าช้ากว่าเบรกเอาต์ในช่วงเปลี่ยนแนวโน้มรูปตัว V กะทันหัน",
        "infographic_steps": [
            {"stage": "1. Noise", "title": "Efficiency Ratio", "sub": "ER20 > 0.22 (Long) / 0.28"},
            {"stage": "2. Adaptive", "title": "KAMA(20) Line", "sub": "Fast=2 / Slow=30"},
            {"stage": "3. Sizing", "title": "Yang-Zhang Vol", "sub": "Short = 0.70x Scale"},
            {"stage": "4. Guard", "title": "DD Brake + SL", "sub": "3.0x ATR + Margin Cap"},
        ],
    },
    {
        "id": "ehlers_ss_btc",
        "name": "Ehlers 2-Pole SuperSmoother DSP",
        "name_th": "ตัวกรองดิจิทัล Ehlers SuperSmoother (L/S)",
        "symbol": "BTCUSD",
        "timeframe": "D1",
        "style": "DSP Low-Noise Trend",
        "source_ref": "John Ehlers (2013) Cycle Analytics for Traders (Butterworth Filter)",
        "allow_short": True,
        "use_yz": True,
        "sl_atr": 3.0,
        "trail_atr": 0.0,
        "params": {"ss_fast": 20, "ss_slow": 80, "roc_len": 126},
        "summary_th": "ใช้สมการฟิลเตอร์สัญญาณ Butterworth 2 ขั้วของ John Ehlers กรอง noise ความถี่สูงออกได้เนียนกว่า MA ปกติ แล้วยืนยันทิศทางด้วย 126D Macro ROC",
        "rules_th": "BUY เมื่อ SS(20) > SS(80), Close > SS(20) และ ROC(126) > 0 | SELL เมื่อกลับทิศทั้งหมด (ขนาด 0.65x) | SL 3.0x ATR(14)",
        "strengths_th": "เส้นสัญญาณเรียบมาก ช่วยคุม MaxDD ต่ำโดดเด่นเมื่อเทียบกับสายเทรนด์ทั่วไปบน BTC",
        "risks_th": "ความถี่ในการสลับสถานะสูงกว่า Keltner จึงควรรันบนโบรกเกอร์ Spread ต่ำ",
        "infographic_steps": [
            {"stage": "1. DSP", "title": "2-Pole Butterworth", "sub": "ตัด Noise ความถี่สูง"},
            {"stage": "2. Cross", "title": "SS(20) vs SS(80)", "sub": "+ 126D Macro ROC"},
            {"stage": "3. Sizing", "title": "Yang-Zhang Vol", "sub": "Long 1.0x / Short 0.65x"},
            {"stage": "4. Guard", "title": "3-Stage DD Brake", "sub": "Hard Margin Guard"},
        ],
    },
    {
        "id": "bk_yz_tsmom",
        "name": "Baltas-Kosowski Multi-Horizon TSMOM",
        "name_th": "CTA โมเมนตัมต่อเนื่อง 4 ระยะ (t-Stat Forecast)",
        "symbol": "BTCUSD",
        "timeframe": "D1",
        "style": "Continuous CTA",
        "source_ref": "Baltas & Kosowski (2020) Demystifying Time-Series Momentum + Rob Carver",
        "allow_short": True,
        "use_yz": True,
        "sl_atr": 3.2,
        "trail_atr": 0.0,
        "params": {"windows": [21, 63, 126, 252], "div": 1.5},
        "summary_th": "แทนที่จะเปิดปิดแบบ 0/1 ใช้ค่า t-statistic ของผลตอบแทนเฉลี่ย 4 ระยะเวลา (1M, 3M, 6M, 12M) รวมเป็น Forecast ต่อเนื่อง -1.0 ถึง +1.0 ตามแบบกองทุน CTA",
        "rules_th": "รวม t-stat(21, 63, 126, 252) เฉลี่ยแล้วหาร 1.5 (clip -1 ถึง +1) | ปรับขนาดพอร์ตด้วย Yang-Zhang Vol | SL ฉุกเฉิน 3.2x ATR",
        "strengths_th": "ปรับขนาดไม้ได้นุ่มนวลมาก ลดปัญหา whipsaw ของการเข้าออกเต็ม 100% แบบหักดิบ",
        "risks_th": "มีจังหวะปรับขนาด Lot ย่อยถี่กว่าสาย Breakout ต้องใช้ Inertia Buffer ใน MQL5",
        "infographic_steps": [
            {"stage": "1. Multi-TF", "title": "4-Horizon t-Stat", "sub": "21 / 63 / 126 / 252 วัน"},
            {"stage": "2. Blend", "title": "Continuous Score", "sub": "Forecast [-1.0, +1.0]"},
            {"stage": "3. Scale", "title": "Yang-Zhang Vol", "sub": "Inertia Buffer 0.25"},
            {"stage": "4. Guard", "title": "3-Stage DD Brake", "sub": "CTA Ruin-Proof Cap"},
        ],
    },
    {
        "id": "ibs_crsi2_ustec",
        "name": "Connors IBS + Cumulative RSI(2)",
        "name_th": "ช้อนย่อระยะสั้น IBS + RSI(2) บน Nasdaq-100",
        "symbol": "USTEC",
        "timeframe": "D1",
        "style": "Mean Reversion",
        "source_ref": "Larry Connors & Cesar Alvarez (2009) Short Term Trading Strategies",
        "allow_short": False,
        "use_yz": False,
        "sl_atr": 3.5,
        "trail_atr": 0.0,
        "params": {"ibs_lo": 0.22, "ibs_hi": 0.78, "crsi_lo": 22.0, "sma_len": 200},
        "summary_th": "ดักช้อนเฉพาะวันที่ Nasdaq-100 ยังอยู่ในแนวโน้มขาขึ้น (เหนือ SMA200) แต่ถูกเทขายระยะสั้นจนปิดต่ำติดพื้นแท่ง (IBS < 0.22) หรือค่าเฉลี่ย RSI(2) 2 วัน < 22",
        "rules_th": "BUY เมื่อ Close > SMA200 และ (IBS < 0.22 หรือ CumRSI2 < 22) | ปิดทันทีเมื่อ Close > High วานนี้ หรือ IBS > 0.78 | SL 3.5x ATR",
        "strengths_th": "ผลงาน OOS (2020-2026) แข็งแกร่งที่สุดตัวหนึ่งและถือครองตลาดน้อยจึงหลบช่วงพายุได้บ่อย",
        "risks_th": "อาจโดนขาดทุนหนักหากตลาดเปิดลงต่อกะทันหันจากข่าวใหญ่ก่อนปิดแท่งถัดไป",
        "infographic_steps": [
            {"stage": "1. Macro", "title": "Bull Regime Gate", "sub": "Close > SMA200"},
            {"stage": "2. Dip", "title": "Exhaustion Trigger", "sub": "IBS < 0.22 or CRSI2 < 22"},
            {"stage": "3. Snap", "title": "Fast Exit", "sub": "Close > High[-1] / IBS>0.78"},
            {"stage": "4. Guard", "title": "Vol Target + SL", "sub": "3.5x ATR + DD Brake"},
        ],
    },
    {
        "id": "xau_dual_tom_hyb",
        "name": "Gold Dual-Momentum + TOM + IBS",
        "name_th": "ทองคำผสม Dual Momentum + ต้นเดือน + ช้อนย่อ",
        "symbol": "XAUUSD",
        "timeframe": "D1",
        "style": "Macro + Calendar",
        "source_ref": "Antonacci (2014) Dual Mom + Lakonishok-Smidt (1988) Turn-of-Month + IBS",
        "allow_short": False,
        "use_yz": True,
        "sl_atr": 3.2,
        "trail_atr": 0.0,
        "params": {"roc_fast": 63, "roc_slow": 189, "sma_len": 200, "ibs_lo": 0.25},
        "summary_th": "ออกแบบเฉพาะพฤติกรรมทองคำ (XAUUSD) ผสานแรงหนุนเทรนด์ 3M/9M เข้ากับจังหวะเงินสถาบันไหลเข้าช่วงปลายเดือน-ต้นเดือน (วันที่ 27 ถึง 4) และเพิ่มขนาดเมื่อย่อตัวแรง",
        "rules_th": "ทำงานเมื่อ Close > SMA200 และ (ROC63>0 หรือ ROC189>0): ปกติ 0.85x, เทรนด์คู่บวก 1.15x, ช่วง IBS<0.25 1.30x, ช่วงปลาย/ต้นเดือน 1.40x",
        "strengths_th": "OOS Sharpe สูงโดดเด่นเหนือ 1.0 บนทองคำและช่วยกระจายความเสี่ยงออกจาก BTC และหุ้น",
        "risks_th": "ถือสถานะฝั่ง Long ค่อนข้างนานในช่วงทองคำพักฐานยาว (เช่น 2013-2015) แต่ DD Brake คุมไว้ได้",
        "infographic_steps": [
            {"stage": "1. Trend", "title": "Dual ROC 63/189", "sub": "+ SMA200 Gate"},
            {"stage": "2. Boost", "title": "TOM Calendar Flow", "sub": "Day >= 27 or <= 4 (1.40x)"},
            {"stage": "3. Dip", "title": "IBS Pullback Add", "sub": "IBS < 0.25 (1.30x)"},
            {"stage": "4. Guard", "title": "YZ Vol + DD Brake", "sub": "SL 3.2x ATR"},
        ],
    },
    {
        "id": "dual_er_switcher",
        "name": "Adaptive Dual-Regime ER Switcher",
        "name_th": "สลับโหมดอัตโนมัติ Trend/Mean-Rev ด้วย ER",
        "symbol": "USTEC",
        "timeframe": "D1",
        "style": "Dual-Regime Hybrid",
        "source_ref": "Kaufman Efficiency Ratio Regime Switching + KAMA + Connors IBS/RSI(2)",
        "allow_short": False,
        "use_yz": True,
        "sl_atr": 3.5,
        "trail_atr": 0.0,
        "params": {"er_len": 20, "er_split": 0.28, "ibs_lo": 0.25, "rsi_lo": 20.0, "sma_len": 200},
        "summary_th": "แก้จุดอ่อนของทุกกลยุทธ์ที่แพ้ตลาดคนละแบบ: เมื่อตลาดมีเทรนด์ชัด (ER >= 0.28) จะถือเกาะ KAMA และเมื่อตลาดไซด์เวย์ (ER < 0.28) จะเปลี่ยนเป็นช้อนย่อด้วย IBS/RSI(2)",
        "rules_th": "ER >= 0.28: ถือ 1.0x เมื่อ Close > KAMA(20) & SMA200 | ER < 0.28: ช้อน 1.2x เมื่อ IBS < 0.25 หรือ RSI2 < 20, ถือ 0.55x เมื่อเหนือ KAMA",
        "strengths_th": "ปรับตัวได้ครบทั้งตลาดเทรนด์แรงและตลาดพักฐาน สร้าง OOS Sharpe แข็งแรงมากบน USTEC",
        "risks_th": "มีเงื่อนไขมากกว่าระบบเดี่ยว จึงควรติดตามค่า WFE และ Double-Cost Stress อย่างสม่ำเสมอ",
        "infographic_steps": [
            {"stage": "1. Sense", "title": "ER(20) Detector", "sub": "แยกเทรนด์ vs ไซด์เวย์"},
            {"stage": "2. Branch", "title": "Trend / Dip Mode", "sub": "KAMA vs IBS+RSI(2)"},
            {"stage": "3. Sizing", "title": "Yang-Zhang Vol", "sub": "0.55x / 1.0x / 1.2x"},
            {"stage": "4. Guard", "title": "3-Stage DD Brake", "sub": "SL 3.5x ATR"},
        ],
    },
    {
        "id": "supertrend_roc",
        "name": "SuperTrend ATR(10,3) + 63D ROC Gate",
        "name_th": "SuperTrend ตามเทรนด์ + กรองโมเมนตัม 3 เดือน",
        "symbol": "USTEC",
        "timeframe": "D1",
        "style": "Volatility Band",
        "source_ref": "Olivier Seban SuperTrend + 63D Macro Momentum Gate",
        "allow_short": False,
        "use_yz": True,
        "sl_atr": 3.0,
        "trail_atr": 0.0,
        "params": {"atr_len": 10, "mult": 3.0, "roc_len": 63},
        "summary_th": "อัปเกรด SuperTrend ยอดฮิตบน TradingView โดยเพิ่มด่าน 63D Macro ROC เพื่อตัดจังหวะหลอกเวลาดัชนีฟื้นตัวชั่วคราวในตลาดหมี",
        "rules_th": "BUY เมื่อเส้น SuperTrend(10, 3.0) ชี้ขึ้นและผลตอบแทน 63 วัน > 0% | ออกเข้าเงินสดเมื่อเส้น SuperTrend พลิกเป็นลงหรือ ROC63 <= 0",
        "strengths_th": "กติกาเรียบง่ายมาก อธิบายง่าย เทรดน้อย และหลบตลาดหมีปี 2008 กับ 2022 ได้ชัดเจน",
        "risks_th": "คืนกำไรบางส่วนตอนจังหวะกลับตัวปลายรอบตามระยะแบนด์ 3.0x ATR",
        "infographic_steps": [
            {"stage": "1. Band", "title": "SuperTrend(10,3)", "sub": "ATR Trailing Ratchet"},
            {"stage": "2. Gate", "title": "63D Macro ROC", "sub": "กรอง Rebound ปลอม"},
            {"stage": "3. Sizing", "title": "Yang-Zhang Vol", "sub": "Compound Risk%"},
            {"stage": "4. Guard", "title": "3-Stage DD Brake", "sub": "SL 3.0x ATR"},
        ],
    },
    # 6 Original AlphaVault-Invented Bidirectional Long+Short Strategies
    {
        "id": "av_hma_squeeze_ls",
        "origin": "alphavault_original",
        "name": "Dual-Hull Volatility Squeeze L/S",
        "name_th": "ฮัลล์คู่บีบอัดความผันผวน (Long + Short)",
        "symbol": "BTCUSD",
        "timeframe": "D1",
        "style": "AlphaVault Original L/S",
        "source_ref": "AlphaVault Quant Lab Original (Dual HMA 34/89 + YZ10/YZ60 Squeeze)",
        "allow_short": True,
        "use_yz": True,
        "sl_atr": 3.0,
        "trail_atr": 0.0,
        "params": {"hma_fast": 34, "hma_slow": 89, "sma_mid": 150, "sma_long": 200},
        "summary_th": "คิดค้นขึ้นเองโดยผสานความชันเส้น Hull คู่ (34/89) เข้ากับอัตราส่วนบีบอัดความผันผวน YZ10/YZ60 เพื่อเร่งขนาดไม้ 1.35x ตอนราคากำลังออกจากจุดสงบ และลดลง 0.75x ตอนตลาดคลั่ง",
        "rules_th": "Long 1.15x*boost เมื่อ HMA34 ชี้ขึ้น, HMA34>HMA89 และ Close>SMA150 (หรือ 0.65x เมื่อ HMA34 ชี้ขึ้นเหนือ SMA200) | Short -0.95x*boost เมื่อกลับทิศทั้งหมด | boost=1.35x เมื่อ YZ10/YZ60<0.85 และ 0.75x เมื่อ >1.65",
        "strengths_th": "เก็บกำไรได้ทั้งขาขึ้นและขาลงด้วยความผันผวนที่คัดจังหวะระเบิด ทำให้ได้ CAGR และ Sharpe สูงสุดในโหมดทบต้นหนัก (Apex Survival 70%)",
        "risks_th": "ช่วง BTC สวิงกว้างรอบ SMA150 จะเกิดการพลิกสถานะถี่ แต่ Fast Vol Shield และเบรก 3 ขั้นคุมไม่ให้พอร์ตแตก",
        "infographic_steps": [
            {"stage": "1. Trend", "title": "Dual HMA 34/89", "sub": "Slope + SMA150/200"},
            {"stage": "2. Squeeze", "title": "YZ10 / YZ60 Ratio", "sub": "<0.85 Boost 1.35x"},
            {"stage": "3. L/S", "title": "Long + Short Auto", "sub": "Long 1.15x / Short -0.95x"},
            {"stage": "4. Shield", "title": "Fast Vol + DD Brake", "sub": "0% Dynamic Blow-Up"},
        ],
    },
    {
        "id": "av_asym_brk_ls",
        "origin": "alphavault_original",
        "name": "Asymmetric Twin-Chandelier Breakout L/S",
        "name_th": "เบรกเอาต์แชนเดอเลียร์อสมมาตร (Long + Short)",
        "symbol": "BTCUSD",
        "timeframe": "D1",
        "style": "AlphaVault Original L/S",
        "source_ref": "AlphaVault Quant Lab Original (20/55D Long vs 15/40D Fast-Short Ratchet)",
        "allow_short": True,
        "use_yz": True,
        "sl_atr": 3.2,
        "trail_atr": 3.2,
        "params": {"hi_fast": 20, "hi_slow": 55, "lo_fast": 15, "lo_slow": 40},
        "summary_th": "ออกแบบให้ฝั่งขึ้นและฝั่งลงมีจังหวะต่างกันตามธรรมชาติตลาดคริปโต: ขาขึ้นถือยาวปล่อยรัน (Hi20/55 + Trail 3.2x ATR) ส่วนขาลงเข้าเร็วและปิดไว (Lo15/40 + Trail 2.5x ATR หรือเหนือ EMA15)",
        "rules_th": "Long เมื่อ Close>Hi20 & >EMA50 (ซ้อนไม้ 0.75x/1.15x/1.45x เมื่อทะลุ Hi55+ROC63>0) | Short เมื่อ Close<Lo15 & <EMA50 & ROC21<0 & YZ10>=0.9*YZ20 (-0.85x ถึง -1.25x) | พลิกกลับทิศทันทีเมื่ออีกฝั่งเข้าเงื่อนไข",
        "strengths_th": "ไม่ถือ Short แช่จนโดนบีบชอร์ตช่วงรีบาวด์แรง และเกาะคลื่นขาขึ้นใหญ่ของ BTC ได้เต็มระยะ",
        "risks_th": "กลยุทธ์มี State Machine ซับซ้อนกว่าเส้นตัดกันทั่วไป ควรตรวจสอบไฟล์ .set และ Spread ก่อนรันจริง",
        "infographic_steps": [
            {"stage": "1. Long", "title": "Hi20 / Hi55 Run", "sub": "Trail 3.2x ATR (0.75-1.45x)"},
            {"stage": "2. Short", "title": "Lo15 / Lo40 Crash", "sub": "Trail 2.5x ATR / EMA15"},
            {"stage": "3. Flip", "title": "Instant Reversal", "sub": "L/S State Machine"},
            {"stage": "4. Shield", "title": "Fast Vol + DD Brake", "sub": "OrderCalcMargin Cap"},
        ],
    },
    {
        "id": "av_vel_accel_ls",
        "origin": "alphavault_original",
        "name": "Dual-Speed Momentum Velocity & Accel L/S",
        "name_th": "ความเร็วและความเร่งโมเมนตัม (Long + Short)",
        "symbol": "BTCUSD",
        "timeframe": "D1",
        "style": "AlphaVault Original L/S",
        "source_ref": "AlphaVault Quant Lab Original (EMA12/36 ATR-Z Velocity + 5D Acceleration)",
        "allow_short": True,
        "use_yz": True,
        "sl_atr": 3.0,
        "trail_atr": 0.0,
        "params": {"ema_fast": 12, "ema_slow": 36, "atr_len": 20, "sma_len": 100, "acc_lag": 5},
        "summary_th": "วัดความเร็วแนวโน้มแบบไร้หน่วยด้วย Z-Score = (EMA12 - EMA36) / ATR20 และวัดความเร่ง 5 วัน (z[t] - z[t-5]) เพื่ออัดขนาดไม้เฉพาะจังหวะเทรนด์กำลังออกตัวแรงทั้งขาขึ้นและขาลง",
        "rules_th": "เมื่อ z>0.20: Long 1.45x หากความเร่งเป็นบวกและเหนือ SMA100 (มิฉะนั้น 0.85x) | เมื่อ z<-0.25 และใต้ SMA100: Short -1.15x หากความเร่งติดลบ หรือ -0.55x หาก z<-1.0",
        "strengths_th": "ตอบสนองไวกว่าระบบ SMA200 ทบต้นได้เร็วมากในช่วง Early Trend Breakout และลดไซส์ทันทีเมื่อแรงเริ่มแผ่ว",
        "risks_th": " drawdown ลึกกว่า Dual-Hull เล็กน้อยในโหมดสุดขีด และช่วงไซด์เวย์ยาวอาจมีค่า Slippage จากการเปลี่ยนขนาดไม้",
        "infographic_steps": [
            {"stage": "1. Velocity", "title": "(EMA12-36)/ATR20", "sub": "Normalized Trend Z-Score"},
            {"stage": "2. Accel", "title": "5-Day ΔZ Slope", "sub": "เร่งเมื่อ Momentum ขยายตัว"},
            {"stage": "3. L/S", "title": "SMA100 Bias Gate", "sub": "Long 1.45x / Short -1.15x"},
            {"stage": "4. Shield", "title": "Fast Vol + DD Brake", "sub": "0% Dynamic Blow-Up"},
        ],
    },
    {
        "id": "av_nasdaq_convex_ls",
        "origin": "alphavault_original",
        "name": "Nasdaq Convex Bull-Pyramid + Bear Short L/S",
        "name_th": "ปิรามิดขาขึ้น + ดักชอร์ตรีบาวด์ USTEC (L/S)",
        "symbol": "USTEC",
        "timeframe": "D1",
        "style": "AlphaVault Original L/S",
        "source_ref": "AlphaVault Quant Lab Original (Low-Vol Pyramid + CumRSI2 Dip + Bear Rip Short)",
        "allow_short": True,
        "use_yz": True,
        "sl_atr": 3.2,
        "trail_atr": 0.0,
        "params": {"sma_len": 200, "ema_fast": 10, "ema_mid": 20, "ema_slow": 30, "roc_len": 21},
        "summary_th": "แก้ปัญหาสายหุ้นที่เสียโอกาสตอนตลาดหมีและถือไม่สุดตอนตลาดกระทิง: เหนือ SMA200 เร่งเมื่อผันผวนต่ำหรือช้อนย่อ IBS/CRSI2; ใต้ SMA200 ดัก Short จังหวะเด้งปลอม (Dead-Cat Bounce)",
        "rules_th": "เหนือ SMA200: 0.90x (เพิ่ม 1.15x เมื่อ YZ10<YZ60, 1.45x เมื่อ IBS<0.25 หรือ CRSI2<22) | ใต้ SMA200: Short -0.85x ถึง -1.15x เมื่อ EMA10<EMA30 & ROC21<0 (หรือเด้งสั้น 0.50x เมื่อ >EMA20 & IBS<0.20)",
        "strengths_th": "ให้ทั้ง CAGR และ OOS Sharpe เหนือกว่ากลยุทธ์ Long-Only บน USTEC ทุกตัวในห้องวิจัยโดยไม่ระเบิดพอร์ต",
        "risks_th": "จังหวะ V-Shape Reversal จากก้นตลาดหมีอาจโดนดีดฝั่ง Short ชั่วคราวก่อนราคาตัดขึ้นเหนือ SMA200",
        "infographic_steps": [
            {"stage": "1. Bull", "title": "Low-Vol + Dip 1.45x", "sub": "YZ10<YZ60 & IBS/CRSI2"},
            {"stage": "2. Bear", "title": "Dead-Cat Short", "sub": "EMA10<30 + IBS>0.72"},
            {"stage": "3. Snap", "title": "Capitulation Filter", "sub": "Skip Short if RSI2<=15"},
            {"stage": "4. Shield", "title": "Fast Vol + DD Brake", "sub": "SL 3.2x ATR"},
        ],
    },
    {
        "id": "av_gold_super_ls",
        "origin": "alphavault_original",
        "name": "Gold Macro-Flow + Bear Breakdown L/S",
        "name_th": "ทองคำมหภาค + ชอร์ตหลุดกรอบขาลง (L/S)",
        "symbol": "XAUUSD",
        "timeframe": "D1",
        "style": "AlphaVault Original L/S",
        "source_ref": "AlphaVault Quant Lab Original (Dual ROC + TOM + IBS + SuperTrend Crash Short)",
        "allow_short": True,
        "use_yz": True,
        "sl_atr": 3.2,
        "trail_atr": 0.0,
        "params": {"roc_fast": 63, "roc_slow": 189, "sma_len": 200, "lo_len": 40},
        "summary_th": "ต่อยอดสูตรทองคำยอดเยี่ยมเดิมด้วยการเพิ่มเครื่องยนต์ Short เมื่อทองคำหลุด SMA200 + SuperTrend(10,3) ขาลง + ROC63<-4% เพื่อเก็บกำไรรอบพักฐานใหญ่ปี 2013-2015 และ 2022",
        "rules_th": "Long เมื่อ Close>SMA200 & (ROC63>0 หรือ ROC189>0): 0.90x-1.45x ตาม Dual-ROC, IBS<0.25 และปลาย/ต้นเดือน | Short -0.80x (-1.10x เมื่อหลุด Lo40) เมื่อ <SMA200, SuperTrend=-1, ROC63<-4% และ <EMA20",
        "strengths_th": "รักษาจุดแข็ง OOS Sharpe สูงบนทองคำพร้อมลดการนั่งเฉยหรือขาดทุนในช่วงทองคำซึมขาลงยาว",
        "risks_th": "Drawdown บนโหมดสุดขีด Apex70 อยู่ราว 73% จากจังหวะทองคำผันผวนสูงปี 2013/2026 จึงควรคุมเงินทุนต่อไม้ให้ดี",
        "infographic_steps": [
            {"stage": "1. Bull", "title": "Dual ROC + TOM", "sub": "0.90x ถึง 1.45x Flow Boost"},
            {"stage": "2. Dip", "title": "IBS < 0.25 Add", "sub": "เพิ่มน้ำหนักตอนทองย่อแรง"},
            {"stage": "3. Bear", "title": "ST + Lo40 Short", "sub": "ROC63<-4% Breakdown"},
            {"stage": "4. Shield", "title": "Fast Vol + DD Brake", "sub": "0% Dynamic Blow-Up"},
        ],
    },
    # 6 Multi-Timeframe Bidirectional Long+Short Strategies (M30, H1, H2, H4, W1)
    {
        "id": "mtf_xau_m30_brk_ls",
        "origin": "alphavault_original",
        "name": "Gold M30 Wide Breakout + Chandelier L/S",
        "name_th": "ทองคำ M30 เบรกเอาต์กรอบกว้าง 4 วัน (Long + Short)",
        "symbol": "XAUUSD",
        "timeframe": "M30",
        "style": "MTF Breakout L/S",
        "source_ref": "AlphaVault MTF Lab (PAXGUSDT 30m Proxy, 4D/3D Wide Breakout + EMA480)",
        "allow_short": True,
        "use_yz": True,
        "use_inertia": True,
        "sl_atr": 7.0,
        "trail_atr": 7.0,
        "params": {"hi_len": 192, "lo_len": 144, "ema_gate": 480, "atr_len": 48, "trail_l": 7.0, "trail_s": 5.5},
        "summary_th": "ออกแบบให้เทรด M30 แบบคุมจำนวนไม้ด้วยกรอบกว้าง 4 วัน (192 แท่ง) / 3 วัน (144 แท่ง) และ Chandelier ATR(48) 7.0x/5.5x เพื่อไม่ให้ Spread 3.5 bps กินกำไรเหมือนบอท M30 ตัดเส้นทั่วไป",
        "rules_th": "Long +1.25x เมื่อ Close>Hi192 & >EMA480 (Trail 7.0x ATR48) | Short -0.90x เมื่อ Close<Lo144 & <EMA480 (Trail 5.5x ATR48) | ใช้ Inertia 25% ลดการปรับ Lot ถี่",
        "strengths_th": "รอด 2x Cost Stress บนไทม์เฟรม 30 นาทีและคุม Drawdown ต่ำมากแม้บนโหมด Apex70",
        "risks_th": "ใช้ข้อมูลจริง PAXGUSDT 30m ช่วง 2024-06 ถึง 2026-12 (2.6 ปี) ควรรัน Strategy Tester บน Exness Real Ticks ซ้ำก่อนใช้เงินจริง",
        "infographic_steps": [
            {"stage": "1. TF M30", "title": "4D/3D Wide Channel", "sub": "Hi192 / Lo144 Bars"},
            {"stage": "2. Gate", "title": "EMA(480) Regime", "sub": "10-Day Trend Filter"},
            {"stage": "3. Trail", "title": "ATR(48) Ratchet", "sub": "Long 7.0x / Short 5.5x"},
            {"stage": "4. Shield", "title": "Inertia 25% + Brake", "sub": "Anti-Spread Churn"},
        ],
    },
    {
        "id": "mtf_xau_h1_vel_ls",
        "origin": "alphavault_original",
        "name": "Gold H1 Momentum Velocity & Accel L/S",
        "name_th": "ทองคำ H1 ความเร็วและความเร่งโมเมนตัม (Long + Short)",
        "symbol": "XAUUSD",
        "timeframe": "H1",
        "style": "MTF Velocity L/S",
        "source_ref": "AlphaVault MTF Lab (COMEX GC=F 1h, EMA24/144 ATR-Z + 8-Bar Accel)",
        "allow_short": True,
        "use_yz": True,
        "use_inertia": True,
        "sl_atr": 3.5,
        "trail_atr": 0.0,
        "params": {"ema_fast": 24, "ema_slow": 144, "sma_gate": 300, "atr_len": 20, "acc_lag": 8},
        "summary_th": "จับคลื่นทองคำรายชั่วโมงด้วย Z-Score = (EMA24 - EMA144) / ATR20 คู่ความเร่ง 8 ชั่วโมงบนข้อมูลจริง COMEX GC=F 1H และกรองทิศทางใหญ่ด้วย SMA(300)",
        "rules_th": "z > 0.35 & Close > SMA300: Long +1.35x (เมื่อความเร่ง > 0) หรือ +0.80x | z < -0.35 & Close < SMA300: Short -1.10x (เมื่อความเร่ง < 0) หรือ -0.50x",
        "strengths_th": "ทำกำไรบวกได้ทั้งฝั่ง Long และ Short พร้อม Sharpe และ OOS แข็งแกร่งที่สุดในกลุ่ม Intraday บนทองคำ",
        "risks_th": "ข้อมูล GC=F 1H ย้อนหลัง 2.4 ปี (2024-08 ถึง 2026-12) ช่วงข่าว NFP/CPI ควรคุม Spread และ Slippage",
        "infographic_steps": [
            {"stage": "1. TF H1", "title": "(EMA24-144)/ATR20", "sub": "Normalized H1 Z-Score"},
            {"stage": "2. Accel", "title": "8-Hour ΔZ Slope", "sub": "เร่งเมื่อแรงส่งขยายตัว"},
            {"stage": "3. L/S", "title": "SMA(300) Gate", "sub": "Long 1.35x / Short -1.10x"},
            {"stage": "4. Shield", "title": "Inertia 25% + Brake", "sub": "0% Dynamic Blow-Up"},
        ],
    },
    {
        "id": "mtf_xau_h2_brk_ls",
        "origin": "alphavault_original",
        "name": "Gold H2 Asymmetric Chandelier L/S",
        "name_th": "ทองคำ H2 เบรกเอาต์อสมมาตร (Long + Short)",
        "symbol": "XAUUSD",
        "timeframe": "H2",
        "style": "MTF Breakout L/S",
        "source_ref": "AlphaVault MTF Lab (PAXGUSDT 2h Proxy, 5 Years 2022-2026)",
        "allow_short": True,
        "use_yz": True,
        "use_inertia": True,
        "sl_atr": 5.2,
        "trail_atr": 5.2,
        "params": {"hi_len": 90, "lo_len": 60, "ema_gate": 400, "atr_len": 20, "trail_l": 5.2, "trail_s": 4.0},
        "summary_th": "สมดุลระหว่างความไวกับต้นทุน Spread บนไทม์เฟรม 2 ชั่วโมง (ข้อมูลจริง 5 ปี 21,895 แท่ง) ใช้กรอบ Hi90/Lo60 และ EMA(400) พร้อมพลิกฝั่งอัตโนมัติ",
        "rules_th": "Long +1.25x เมื่อ Close>Hi90 & >EMA400 (Trail 5.2x ATR20) | Short -0.95x เมื่อ Close<Lo60 & <EMA400 (Trail 4.0x ATR20) | Flip ทันทีเมื่ออีกฝั่งเบรก",
        "strengths_th": "ผ่าน 2x Cost Stress สบาย และทำ OOS Sharpe ช่วงหลังเด่นมากบนรอบเทรนด์ทองคำปี 2024 ถึง 2026",
        "risks_th": "ช่วงทองคำแกว่งในกรอบแคบปี 2022-2023 ให้ผลตอบแทนต่ำกว่าช่วงเทรนด์แรง",
        "infographic_steps": [
            {"stage": "1. TF H2", "title": "Hi90 / Lo60 Channel", "sub": "7.5D Up / 5D Down"},
            {"stage": "2. Gate", "title": "EMA(400) Trend", "sub": "กรองทิศทางหลัก 1 เดือน"},
            {"stage": "3. Flip", "title": "Asymmetric Trail", "sub": "5.2x Long / 4.0x Short"},
            {"stage": "4. Shield", "title": "Inertia 25% + Brake", "sub": "5-Year Verified H2"},
        ],
    },
    {
        "id": "mtf_xau_h4_brk_ls",
        "origin": "alphavault_original",
        "name": "Gold H4 Multi-Cycle Breakout L/S",
        "name_th": "ทองคำ H4 ข้ามวัฏจักร 6.3 ปี (Long + Short)",
        "symbol": "XAUUSD",
        "timeframe": "H4",
        "style": "MTF Breakout L/S",
        "source_ref": "AlphaVault MTF Lab (PAXGUSDT 4h Proxy, 6.3 Years 2020-2026)",
        "allow_short": True,
        "use_yz": True,
        "use_inertia": True,
        "sl_atr": 5.0,
        "trail_atr": 5.0,
        "params": {"hi_len": 60, "lo_len": 45, "ema_gate": 300, "atr_len": 20, "trail_l": 5.0, "trail_s": 3.8},
        "summary_th": "ทดสอบข้ามทั้งตลาดหมีทองคำปี 2020-2022 และกระทิงปี 2023-2026 บนแท่ง H4 จริง 13,870 แท่ง เทรดน้อยแต่จับรอบใหญ่ได้ครบทั้งฝั่งขึ้นและลง",
        "rules_th": "Long +1.25x เมื่อ Close>Hi60 & >EMA300 (Trail 5.0x ATR20) | Short -0.95x เมื่อ Close<Lo45 & <EMA300 (Trail 3.8x ATR20) | Flip อัตโนมัติ",
        "strengths_th": "ทนค่า Spread 2 เท่าได้ดีเยี่ยม และทำกำไรบวกทั้งฝั่ง Long และ Short ข้าม 6.3 ปี",
        "risks_th": "ในโหมด Apex70 Drawdown ราว 57% ต้องคง Fast Vol Shield และเบรก 3 ขั้นไว้ตลอด",
        "infographic_steps": [
            {"stage": "1. TF H4", "title": "Hi60 / Lo45 Breakout", "sub": "10D High / 7.5D Low"},
            {"stage": "2. Gate", "title": "EMA(300) Macro", "sub": "50-Day H4 Filter"},
            {"stage": "3. Flip", "title": "ATR(20) Chandelier", "sub": "5.0x Long / 3.8x Short"},
            {"stage": "4. Shield", "title": "Inertia 25% + Brake", "sub": "6.3-Year Cross-Cycle"},
        ],
    },
    {
        "id": "mtf_btc_h4_hull_ls",
        "origin": "alphavault_original",
        "name": "BTC H4 Dual-Hull Momentum L/S",
        "name_th": "BTC H4 ฮัลล์คู่ข้ามวัฏจักร 9.4 ปี (Long + Short)",
        "symbol": "BTCUSD",
        "timeframe": "H4",
        "style": "MTF Hull Trend L/S",
        "source_ref": "AlphaVault MTF Lab (BTCUSDT 4h Binance, 9.4 Years 2017-2026)",
        "allow_short": True,
        "use_yz": True,
        "use_inertia": True,
        "sl_atr": 4.0,
        "trail_atr": 0.0,
        "params": {"hma_fast": 120, "hma_slow": 300, "sma_gate": 720, "roc_len": 360},
        "summary_th": "นำแนวคิด Dual-Hull มาปรับคาบเป็น H4 (HMA120 = 20 วัน, HMA300 = 50 วัน, SMA720 = 120 วัน) ทดสอบบนข้อมูล Binance 4H จริงกว่า 20,430 แท่งครอบคลุม 2 รอบ Halving",
        "rules_th": "Long +1.35x (+0.90x เมื่อ ROC360<=0) เมื่อ HMA120 ชี้ขึ้น, HMA120>HMA300 & >SMA720 | Core +0.65x เมื่อ HMA120 ชี้ขึ้นเหนือ SMA720 | Short -0.95x เมื่อกลับทิศทั้งหมด",
        "strengths_th": "เก็บกำไรบวกได้หนักทั้งฝั่ง Long และ Short ตลอด 9.4 ปี พร้อม DD ต่ำเพียง -44.6% บน Apex70",
        "risks_th": "คำนวณ HMA(300) ใน MQL5 ต้องมีประวัติอย่างน้อย 800 แท่ง H4 บนกราฟก่อนเปิดรัน",
        "infographic_steps": [
            {"stage": "1. TF H4", "title": "Dual HMA 120/300", "sub": "20D vs 50D Zero-Lag"},
            {"stage": "2. Gate", "title": "SMA(720) + ROC360", "sub": "120-Day Macro Bias"},
            {"stage": "3. L/S", "title": "Bidirectional Core", "sub": "Long 1.35x / Short -0.95x"},
            {"stage": "4. Shield", "title": "Inertia 25% + Brake", "sub": "9.4-Year H4 Verified"},
        ],
    },
    {
        "id": "mtf_btc_w1_hull_ls",
        "origin": "alphavault_original",
        "name": "BTC W1 Dual-Hull Vol-Squeeze L/S",
        "name_th": "BTC รายสัปดาห์ W1 ฮัลล์คู่บีบอัดความผันผวน (L/S)",
        "symbol": "BTCUSD",
        "timeframe": "W1",
        "style": "MTF Swing L/S",
        "source_ref": "AlphaVault MTF Lab (Exness W1 Resampled, 12.3 Years 2014-2026)",
        "allow_short": True,
        "use_yz": True,
        "use_inertia": True,
        "sl_atr": 2.8,
        "trail_atr": 0.0,
        "params": {"hma_fast": 8, "hma_slow": 21, "sma_gate": 52, "v_fast": 10, "v_slow": 30},
        "summary_th": "เวอร์ชันแท่งสัปดาห์ (W1) เทรดน้อยที่สุด (~56 ไม้ใน 12.3 ปี) แทบไม่เสียค่า Spread และกรอง Noise รายวันออกหมด เหมาะกับคนที่ไม่ต้องการเฝ้าพอร์ตหรือรันระยะยาวมาก",
        "rules_th": "Long +1.15x*boost เมื่อ HMA8 ชี้ขึ้น, HMA8>HMA21 & >SMA52 (Core +0.60x เหนือ SMA52) | Short -0.95x*boost เมื่อกลับทิศทั้งหมด | boost=1.30x เมื่อ YZ10/YZ30<0.85",
        "strengths_th": "2x Cost Sharpe แทบไม่ลดลง (1.19) และทำกำไรบวกชัดเจนทั้ง Long และ Short ข้าม 12.3 ปี โดย Apex70 โต ~1,929x",
        "risks_th": "สัญญาณตัดสินใจสัปดาห์ละ 1 ครั้ง จึงตอบสนองช้ากว่า D1/H4 เมื่อเกิดข่าวด่วนกลางสัปดาห์",
        "infographic_steps": [
            {"stage": "1. TF W1", "title": "Dual HMA 8 / 21", "sub": "SMA(52) 1-Year Gate"},
            {"stage": "2. Squeeze", "title": "YZ10 / YZ30 Ratio", "sub": "<0.85 Boost 1.30x"},
            {"stage": "3. L/S", "title": "Ultra Low-Churn", "sub": "~56 Trades in 12.3Y"},
            {"stage": "4. Shield", "title": "Fast Vol + DD Brake", "sub": "0% Dynamic Blow-Up"},
        ],
    },
    # 8 All-Regime Multi-Engine Suite Strategies (Audited Zero-Tick-VWAP, UK/US DST, Shadow HMR)
    {
        "id": "ar_trap_fade_btc_h4",
        "origin": "all_regime_swarm",
        "name": "BTC H4 Failed-Breakout Trap Fade (ENG-A3)",
        "name_th": "ดักกลับตัวเบรกเอาต์หลอก BTC H4 (ENG-A3)",
        "symbol": "BTCUSD",
        "timeframe": "H4",
        "style": "All-Regime Trap Fade",
        "source_ref": "All-Regime Swarm ENG-A3 (Donchian-24 Sweep Reclaim + ER/CHOP + Range<=2.2 ATR)",
        "allow_short": True,
        "use_yz": True,
        "use_inertia": True,
        "sl_atr": 3.8,
        "trail_atr": 3.5,
        "params": {"ch_len": 24, "er_max": 0.40, "chop_min": 46.0, "ema_macro": 200, "trail_l": 3.5, "trail_s": 3.0},
        "summary_th": "เครื่องยนต์จับกับดักเบรกเอาต์หลอกช่วงตลาดไซด์เวย์/พักตัว (CHOP>=46, ER<=0.40) เข้าฝั่งตรงข้ามทันทีเมื่อราคาสวีปหลุดกรอบ 24 แท่ง H4 แล้วดึงกลับปิดในกรอบโดยมีระยะวิ่งหาเส้นกลางอย่างน้อย 0.8 ATR",
        "rules_th": "กรองแท่งไม่เกิน 2.2x ATR14, ER(20)<=0.40, CHOP(14)>=46 | BUY +1.25x เมื่อ 1-2 แท่งก่อนหลุด Low24 แล้วปิดกลับเหนือ Low24 เป็นแท่งเขียวเหนือ EMA200 | SELL -0.95x เมื่อกลับทิศใต้ EMA200 | Trail 3.5x/3.0x ATR14 หรือตัด EMA200",
        "strengths_th": "ถือครองตลาดต่ำ (~19%) OOS Sharpe แกร่งมาก (1.17) ผ่าน 2x Cost Stress สบาย และทำกำไรบวกทั้งฝั่ง Long และ Short เหมาะเป็นตัวถ่วงดุลช่วงบอทเทรนด์โดนสับขาหลอก",
        "risks_th": "จำนวนไม้คัดเฉพาะจังหวะกับดักจริง (~90 ไม้ใน 9.3 ปี) และต้องใช้ Shadow HMR 1:50 บน BTCUSD ช่วงข่าวแรง",
        "infographic_steps": [
            {"stage": "1. Regime", "title": "CHOP>=46 & ER<=0.40", "sub": "คัดเฉพาะช่วงตลาดไซด์เวย์"},
            {"stage": "2. Trap", "title": "Donchian(24) Sweep", "sub": "Range<=2.2ATR & >=0.8R Room"},
            {"stage": "3. Macro", "title": "EMA(200) Align", "sub": "Long +1.25x / Short -0.95x"},
            {"stage": "4. Shield", "title": "3.5x/3.0x ATR Trail", "sub": "Shadow HMR 1:50 + Brake"},
        ],
    },
    {
        "id": "ar_crash_crisis_btc_h4",
        "origin": "all_regime_swarm",
        "name": "BTC H4 Crash Waterfall & V-Bottom Crisis (ENG-C1+C3)",
        "name_th": "ชอร์ตน้ำตกวิกฤต + ช้อนรีบาวด์ก้นเหว BTC H4 (ENG-C1+C3)",
        "symbol": "BTCUSD",
        "timeframe": "H4",
        "style": "All-Regime Crisis L/S",
        "source_ref": "All-Regime Swarm ENG-C1 Waterfall Short + ENG-C3 Capitulation V-Bottom Reclaim",
        "allow_short": True,
        "use_yz": True,
        "use_inertia": True,
        "sl_atr": 3.5,
        "trail_atr": 2.8,
        "params": {"vtr_min": 1.30, "drop3_min": 2.6, "lo_len": 18, "z_wash": -2.2, "rsi4_wash": 22.0, "trail_l": 5.0, "trail_s": 2.8},
        "summary_th": "เครื่องยนต์เฉพาะกิจรับมือช่วงตลาดแตกตื่น (Flash Crash & Forced Liquidation): ชอร์ตตามน้ำตกทันทีเมื่อ ATR5/ATR20>=1.30 และทิ้งตัว 3 แท่ง >=2.6 ATR แล้วพลิกรับคลื่น V-Bottom หลังแรงขายล้างพอร์ตจบ",
        "rules_th": "SHORT -1.05x (ENG-C1) เมื่อ ATR5/20>=1.30, 3-Bar Drop>=2.6 ATR14, Close<Lo18 (ยิงได้แม้เหนือ EMA ใหญ่) Trail 2.8x ATR | LONG +1.25x (ENG-C3) ภายใน 6 แท่งหลัง Washout (Z50<=-2.2 & RSI4<=22) เมื่อปิดเขียวทะลุ High แท่งก่อนหน้า Trail 5.0x ATR",
        "strengths_th": "ทำกำไรได้ทั้งขาทุบแรงและจังหวะดีดตัวหลังล้างพอร์ต (Long & Short บวกคู่) โตทบต้นข้ามวัฏจักร 2018-2026 พร้อม 0% Dynamic Blow-Up",
        "risks_th": "ช่วงวิกฤตจริง Spread/Slippage ของ BTCUSD อาจพุ่ง 2-3 เท่า ควรคง Spread Guard และ Shadow HMR 1:50 ไว้เสมอ",
        "infographic_steps": [
            {"stage": "1. Crash", "title": "ENG-C1 Waterfall", "sub": "VTR>=1.30 & Drop3>=2.6ATR"},
            {"stage": "2. Washout", "title": "ENG-C3 Capitulation", "sub": "Z50<=-2.2 & RSI(4)<=22"},
            {"stage": "3. Capture", "title": "Asymmetric Trail", "sub": "Short 2.8x / V-Bounce 5.0x"},
            {"stage": "4. Shield", "title": "HMR 1:50 + Split", "sub": "0% Dynamic Blow-Up"},
        ],
    },
    {
        "id": "ar_keltner_chop_xau_h2",
        "origin": "all_regime_swarm",
        "name": "Gold H2 Pure-Price Keltner Chop MR (ENG-A2 Fixed)",
        "name_th": "ทองคำ H2 เคลท์เนอร์ไซด์เวย์ราคาแท้ ไร้ Tick-VWAP (ENG-A2)",
        "symbol": "XAUUSD",
        "timeframe": "H2",
        "style": "All-Regime Chop MR",
        "source_ref": "All-Regime Swarm ENG-A2 Audited Fix (Pure-Price EMA48±1.6*ATR20 + CHOP/ADX Gate)",
        "allow_short": True,
        "use_yz": True,
        "use_inertia": True,
        "sl_atr": 4.5,
        "trail_atr": 4.5,
        "params": {"ema_mid": 48, "kc_mult": 1.6, "chop_min": 46.0, "adx_max": 30.0, "ema_macro": 360, "trail_l": 4.5, "trail_s": 3.2},
        "summary_th": "เวอร์ชันแก้จุดอ่อน Tick-VWAP ตามผลตรวจ Quant Audit: ใช้กรอบ Keltner ราคาแท้ล้วน (EMA48 ± 1.6x ATR20) ร่วมกับ CHOP(20)>=46 และ ADX<=30 เพื่อช้อนจังหวะย่อหลุดกรอบแล้วดึงกลับในทิศทาง EMA(360)",
        "rules_th": "กรอง CHOP(20)>=46 และ ADX(14)<=30 | BUY +1.25x เมื่อ Low[-2] หลุดขอบล่าง Keltner แล้ว Close[-1] ปิดเขียวกลับเข้ากรอบเหนือ EMA360 (Trail 4.5x ATR20) | SELL -0.95x เมื่อกลับทิศใต้ EMA360 (Trail 3.2x ATR20)",
        "strengths_th": "ปลอดปัญหา Tick-Volume เพี้ยน 100% สร้าง OOS Sharpe โดดเด่นมากบนทองคำ H2 (5 ปีจริง 2022-2026) และผ่าน 2x Cost Stress ขาดลอย",
        "risks_th": "หากทองคำเข้าตลาดหมีซึมยาวใต้ EMA360 ฝั่ง Short มีความผันผวนสูงกว่าฝั่ง Long จึงตั้ง Trail ฝั่ง Short กระชับกว่า (3.2x)",
        "infographic_steps": [
            {"stage": "1. Filter", "title": "CHOP>=46 & ADX<=30", "sub": "คัดตลาดพักฐาน H2"},
            {"stage": "2. Band", "title": "Pure Price Keltner", "sub": "EMA48 ± 1.6x ATR20 (No VWAP)"},
            {"stage": "3. Re-Entry", "title": "2-Bar Band Reclaim", "sub": "EMA(360) Macro Aligned"},
            {"stage": "4. Shield", "title": "HMR 1:100 + Split", "sub": "5-Year H2 Verified"},
        ],
    },
    {
        "id": "ar_session_raid_xau_h1",
        "origin": "all_regime_swarm",
        "name": "Gold H1 UK/US DST London Judas Raid & Session Impulse (ENG-B1)",
        "name_th": "ทองคำ H1 ลอนดอน Judas Raid ปรับ DST อัตโนมัติ (ENG-B1)",
        "symbol": "XAUUSD",
        "timeframe": "H1",
        "style": "All-Regime Session Edge",
        "source_ref": "All-Regime Swarm ENG-B1 Audited Fix (COMEX GC=F H1 + Deterministic UK/US DST)",
        "allow_short": True,
        "use_yz": True,
        "use_inertia": True,
        "sl_atr": 4.0,
        "trail_atr": 4.0,
        "params": {"box_atr_max": 2.5, "ema_macro": 240, "trail_l": 4.0, "trail_s": 3.2},
        "summary_th": "จับโครงสร้างสภาพคล่องรอบเปิดตลาดลอนดอน-นิวยอร์กบนทองคำ COMEX H1 พร้อมสูตรคำนวณ UK BST / US EDT อัตโนมัติ 100% (แก้ปัญหาเวลาคลาดเคลื่อน 50% ของปี) เข้าเมื่อสวีปกรอบเอเชีย (Judas Raid) หรือทะลุกรอบบีบอัดแล้วรันตามเทรนด์",
        "rules_th": "คำนวณ Asian Box ก่อน London Open (07:00 BST / 08:00 GMT) | เข้าเทรดช่วง London Open ถึง NY Open+2h เมื่อกรอบ <=2.5x ATR24: BUY +1.25x เมื่อ Judas Sweep Low หรือทะลุ High เหนือ EMA240 (Trail 4.0x ATR24) | SELL -0.95x กลับทิศใต้ EMA240 (Trail 3.2x ATR24)",
        "strengths_th": "ทำผลงาน OOS Sharpe สูงเท่า IS (WFE ~100%), กำไรบวกทั้ง Long และ Short และผ่าน 2x Cost Stress แข็งแกร่งมากบนบัญชี Exness Swap-Free",
        "risks_th": "ต้องรันบนบัญชี Exness Extended Swap-Free (เพราะปล่อยรันข้ามคืนแทนการปิดบังคับทุกเย็นซึ่งทดสอบแล้วแพ้ Spread Churn)",
        "infographic_steps": [
            {"stage": "1. Clock", "title": "Auto UK & US DST", "sub": "London 07/08 & NY 13/14 UTC"},
            {"stage": "2. Asian Box", "title": "Range <= 2.5x ATR24", "sub": "คัดวันสภาพคล่องบีบอัด"},
            {"stage": "3. Trigger", "title": "Judas Raid / Impulse", "sub": "EMA(240) + 1 Trade/Day Cap"},
            {"stage": "4. Trail", "title": "Swap-Free Chandelier", "sub": "4.0x Long / 3.2x Short"},
        ],
    },
    {
        "id": "ar_grind_rsi2_xau_h1",
        "origin": "all_regime_swarm",
        "name": "Gold H1 Low-Vol Grind RSI(2) Pullback Sniper (ENG-E1)",
        "name_th": "ทองคำ H1 ช้อนย่อเทรนด์นิ่ง RSI(2)+IBS (ENG-E1)",
        "symbol": "XAUUSD",
        "timeframe": "H1",
        "style": "All-Regime Pullback",
        "source_ref": "All-Regime Swarm ENG-E1 (Stacked EMA24/72/240 + Calm Vol + CumRSI2/IBS Pullback)",
        "allow_short": True,
        "use_yz": True,
        "use_inertia": True,
        "sl_atr": 4.5,
        "trail_atr": 4.5,
        "params": {"ema_f": 24, "ema_m": 72, "ema_s": 240, "adx_min": 14.0, "adx_max": 40.0, "trail_l": 4.5, "trail_s": 3.5},
        "summary_th": "ออกแบบมาเก็บกำไรช่วงทองคำซึมขึ้นแบบความผันผวนต่ำ (Low-Vol Grind) ที่บอท Breakout มักพลาดเข้าช้า: รอจังหวะริบบิ้น EMA24>72>240 เรียงสวย + ความผันผวนสงบ แล้วดักช้อนตอนย่อสั้นใต้ EMA24 ด้วย CumRSI(2)<=20 หรือ IBS<=0.20",
        "rules_th": "กรอง Calm Vol (ATR14<=1.25*ATR48) & ADX(14) 14-40 | BUY +1.25x เมื่อ EMA24>72>240, Close<EMA24 & (CumRSI2<=20 หรือ IBS<=0.20) Trail 4.5x ATR14 | SELL -0.90x กลับทิศเมื่อ EMA24<72<240 & (CumRSI2>=82 หรือ IBS>=0.82) Trail 3.5x ATR14",
        "strengths_th": "ได้ต้นทุนเข้าที่เหนือกว่าสาย Breakout มาก สร้าง Sharpe และ OOS แกร่งทั้งฝั่ง Long และ Short พร้อม Drawdown ต่ำมาก (~17% บน Balanced)",
        "risks_th": "ใช้ข้อมูลจริง COMEX GC=F 1H ย้อนหลัง 2.4 ปี ควรใช้คู่กับ Spread Guard และ Shadow HMR 1:100 ช่วงข่าว CPI/NFP",
        "infographic_steps": [
            {"stage": "1. Ribbon", "title": "EMA 24 / 72 / 240", "sub": "ADX 14-40 & Calm Vol"},
            {"stage": "2. Dip", "title": "CumRSI(2) / IBS", "sub": "ช้อนย่อใต้ EMA24 (<=20 / 0.20)"},
            {"stage": "3. Ride", "title": "Swing ATR Trail", "sub": "4.5x Long / 3.5x Short"},
            {"stage": "4. Shield", "title": "HMR 1:100 + Brake", "sub": "0% Dynamic Blow-Up"},
        ],
    },
    {
        "id": "ar_vol_panic_xau_h4",
        "origin": "all_regime_swarm",
        "name": "Gold H4 Parkinson Vol-Expansion & Panic Short L/S (ENG-C2 Fixed)",
        "name_th": "ทองคำ H4 ระเบิดความผันผวน Parkinson RV + เกราะกันดีด (ENG-C2)",
        "symbol": "XAUUSD",
        "timeframe": "H4",
        "style": "All-Regime Vol Breakout",
        "source_ref": "All-Regime Swarm ENG-C2 Audited Fix (Parkinson RV10/RV40 + Pure EMA48 + Rocket Shield)",
        "allow_short": True,
        "use_yz": True,
        "use_inertia": True,
        "sl_atr": 4.5,
        "trail_atr": 4.8,
        "params": {"rv_fast": 10, "rv_slow": 40, "ema_mid": 48, "ema_macro": 300, "chop_short": 50.0, "trail_l": 4.8, "trail_s": 3.5},
        "summary_th": "วัดการขยายตัวของความผันผวนจริงด้วยสมการ Parkinson High-Low (แม่นยำกว่า Close-to-Close 5 เท่า) คู่กับเส้น EMA48 ราคาแท้ (ลบ Tick-VWAP ออกตามผล Audit) พร้อมเกราะ Rocket Short-Squeeze Shield ป้องกันการโดนลากฝั่ง Short",
        "rules_th": "SHORT -0.95x เมื่อ RV10/RV40>=1.25, CHOP<=50, Close<EMA48-2.0*ATR20 & <EMA300 (Trail 3.5x ATR20 และบีบเหลือ 2.0x เมื่อ RSI14<=24; ตัดออกทันทีหากดีด 3 แท่ง >=3.2 ATR) | LONG +1.25x เมื่อ RV10/40>=1.05 & Close>EMA48+1.5*ATR20 เหนือ EMA300 (Trail 4.8x ATR20)",
        "strengths_th": "ทำกำไรบวกทั้งฝั่ง Long และ Short ตลอด 6.3 ปี (2020-2026) OOS Sharpe 1.73 และทน Spread 2 เท่าได้อย่างยอดเยี่ยม (2xC SR 0.90)",
        "risks_th": "ฝั่ง Short รอการยืนยันใต้ EMA300 และ CHOP<=50 จึงออกไม้ฝั่ง Short น้อยแต่เน้นคุณภาพสูง",
        "infographic_steps": [
            {"stage": "1. Vol", "title": "Parkinson RV10/40", "sub": "ตรวจจับการระเบิดความผันผวน"},
            {"stage": "2. Channel", "title": "Pure EMA(48) KC", "sub": "No Tick-VWAP + EMA(300)"},
            {"stage": "3. Shield", "title": "Rocket Sqz + RSI24", "sub": "ตัด Short หากดีด 3.2 ATR"},
            {"stage": "4. Guard", "title": "HMR 1:100 + Split", "sub": "6.3-Year Cross-Cycle"},
        ],
    },
    {
        "id": "ar_allregime_btc_meta_h4",
        "origin": "all_regime_swarm",
        "name": "BTC H4 Unified 4-Engine All-Regime Meta-EA (Flagship)",
        "name_th": "บอทแม่ทัพ BTC H4 รวม 4 เครื่องยนต์ 5 สภาวะตลาด (Flagship)",
        "symbol": "BTCUSD",
        "timeframe": "H4",
        "style": "Flagship Meta-EA",
        "source_ref": "AlphaVault All-Regime Orchestrator (5-State Router: Core Hull + S3 Squeeze + A3 Trap + C1/C3 Crisis)",
        "allow_short": True,
        "use_yz": True,
        "use_inertia": True,
        "sl_atr": 4.0,
        "trail_atr": 4.0,
        "params": {"hma_f": 120, "hma_s": 300, "sma_g": 720, "dwell_min": 4},
        "summary_th": "บอทเดียวครบทุกสภาวะตลาดสำหรับ BTCUSD H4: ใช้ 5-State Non-Repainting Regime Router (S4 Panic > S3 Squeeze > S1 Up > S2 Down > S0 Chop พร้อม Hysteresis & Min-Dwell 4 แท่ง) สั่งการ 4 เครื่องยนต์ประสานกัน + บล็อกเบรกเอาต์เสาร์-อาทิตย์ และเกราะ Shadow HMR 1:50",
        "rules_th": "S1/S2 Trend: Dual-Hull 120/300 + SMA720 (+1.25x/-0.95x) | S3 Squeeze: BB-in-KC Release (+0.25x/-0.20x Boost) | S0 Chop (เมื่อ Core ว่าง): ENG-A3 Trap Fade (+1.10x) | S4 Panic: ENG-C1 Waterfall Short (-0.95x ทับฝั่ง Long ทันที) + ENG-C3 V-Bottom Reclaim (+1.10x) | งดเปิด Aux ใหม่วันเสาร์-อาทิตย์",
        "strengths_th": "ทำกำไรได้ครบทุกสภาวะตลาดตลอด 9.3 ปี (Long +165% / Short +45% บน Balanced), 2x Cost Sharpe ~1.0 และโตทบต้นแรงมากบน 2018+ Exness Parity โดย Dynamic Blow-Up = 0.00%",
        "risks_th": "มี 4 เครื่องยนต์ย่อยจึงต้องให้ประวัติกราฟ BTCUSD H4 อย่างน้อย 800 แท่งก่อนรันจริง และใช้ Auto Order-Splitter เมื่อ Lot > 20",
        "infographic_steps": [
            {"stage": "1. Layer 1", "title": "5-State Router", "sub": "S4 Panic > S3 > S1/S2 > S0"},
            {"stage": "2. Layer 2", "title": "4-Engine Matrix", "sub": "Core + Sqz + A3 Trap + C1/C3"},
            {"stage": "3. Layer 3", "title": "YZ Vol + DD Brake", "sub": "Fast Crash Vol + Inertia 25%"},
            {"stage": "4. Layer 4", "title": "Exness Armor", "sub": "Wknd Guard + HMR 1:50 + Split"},
        ],
    },
    {
        "id": "ar_allregime_xau_meta_h4",
        "origin": "all_regime_swarm",
        "name": "Gold H4 Unified 4-Engine All-Regime Meta-EA (Flagship)",
        "name_th": "บอทแม่ทัพทองคำ H4 รวม 4 เครื่องยนต์ 5 สภาวะตลาด (Flagship)",
        "symbol": "XAUUSD",
        "timeframe": "H4",
        "style": "Flagship Meta-EA",
        "source_ref": "AlphaVault All-Regime Orchestrator (5-State Router: Core Trend + S3 Sqz + A2 Keltner + C1/C2 Panic + E1 Boost)",
        "allow_short": True,
        "use_yz": True,
        "use_inertia": True,
        "sl_atr": 5.0,
        "trail_atr": 5.0,
        "params": {"hi_len": 60, "lo_len": 45, "ema_g": 300, "dwell_min": 2},
        "summary_th": "บอทเดียวครบทุกสภาวะตลาดสำหรับ XAUUSD H4: ใช้ 5-State Regime Router จัดสรรงานระหว่าง Trend Core (Hi60/Lo45), S3 TTM Squeeze, S0 Pure-Price Keltner Chop MR, S4 Crash/Parkinson-RV Short (พร้อม Rocket Shield) และ Grind RSI2 Booster + บล็อกช่วง Rollover 22:00-01:00 UTC",
        "rules_th": "S1/S2 Trend: Multi-Cycle Breakout (+1.10x/-0.85x) + Grind CumRSI2/IBS Dip Booster (+0.25x) | S3 Squeeze: BB-in-KC Release | S0 Chop: Pure-Price Keltner EMA48 Reclaim | S4 Panic: Drop3/RV Panic Short + Rocket Short-Squeeze Shield | บล็อกเข้าใหม่ช่วง Rollover + Shadow HMR 1:100",
        "strengths_th": "OOS Sharpe สูงโดดเด่น (2.27), Profit Factor > 2.1, กำไรบวกทั้ง Long และ Short ข้าม 6.3 ปี (2020-2026) และผ่าน 2x Cost Stress ขาดลอย (0.94)",
        "risks_th": "ต้องใช้งานบนบัญชี Exness Extended Swap-Free เพื่อเลี่ยงต้นทุน Swap ข้ามคืน และเปิด Auto Order-Splitter ช่วง Night Max-Lot Cap",
        "infographic_steps": [
            {"stage": "1. Layer 1", "title": "5-State Router", "sub": "ER / CHOP / ADX / RVP120"},
            {"stage": "2. Layer 2", "title": "4-Engine Matrix", "sub": "Trend + Sqz + A2 KC + C2 Panic"},
            {"stage": "3. Layer 3", "title": "YZ Vol + DD Brake", "sub": "Grind RSI2 Dip Booster"},
            {"stage": "4. Layer 4", "title": "Exness Armor", "sub": "Rollover + SwapFree + HMR 1:100"},
        ],
    },
    # -------------------------------------------------------------------------
    # 6 Convex Multi-Layer Pyramiding ("Pyramid Turbo") Strategies (origin: "pyramid_turbo")
    # Free-Roll Breakeven Stop Locking + Peak-Bank Partial De-Stacking + 0.00% Dynamic Blow-Up
    # -------------------------------------------------------------------------
    {
        "id": "pyr_freeroll_rocket_btc_h4",
        "origin": "pyramid_turbo",
        "name": "BTC H4 4-Layer Free-Roll Breakout Rocket & Peak-Bank Pyramid L/S",
        "name_th": "บิตคอยน์ H4 พีระมิด Free-Roll 4 ชั้น + ล็อกกำไรจุดพีค (Long/Short)",
        "symbol": "BTCUSD",
        "timeframe": "H4",
        "style": "Free-Roll Convex Pyramid",
        "source_ref": "AlphaVault Pyramid Turbo Lab (Donchian90/180 + Free-Roll BE Ratchet + 1.8-ATR Peak-Bank De-Stack)",
        "allow_short": True,
        "use_yz": True,
        "use_inertia": True,
        "sl_atr": 3.5,
        "trail_atr": 5.5,
        "params": {"hi_len": 90, "hi_add": 180, "lo_len": 60, "ema_mid": 200, "sma_macro": 720, "trail_l": 5.5, "trail_s": 3.8, "bank_dd": 1.8},
        "summary_th": "พีระมิดจรวด Free-Roll 4 ชั้นบน BTCUSD H4: เปิดไม้แรก L1 เมื่อเบรก 90 แท่งเหนือ EMA200/SMA720 แล้วค่อยเติม L2 (+1.8 ATR พร้อมเลื่อน SL ล็อกทุน), L3 (+4.0 ATR เบรก 180 แท่ง), L4 (+6.8 ATR) โดยเมื่อราคาย่อจากยอด 1.8 ATR จะทำ Peak-Bank ปิดเฉพาะชั้นบนเก็บกำไรผ่าน PartialCloseOwnPositions() เหลือ L1 รันเทรนด์ใหญ่ต่อ",
        "rules_th": "LONG 4 ชั้น (1.00x -> 1.80x -> 2.60x -> 3.30x): L1 เมื่อ Close>Hi90, >EMA200, >SMA720 (Trail 5.5x ATR20) | L2 เมื่อกำไร>=1.8 ATR & >EMA50 (ล็อก Trail>=Entry) | L3 เมื่อกำไร>=4.0 ATR & >Hi180 (ล็อก Entry+0.8 ATR) | L4 เมื่อกำไร>=6.8 ATR & ROC360>0 (ล็อก Entry+2.0 ATR) | Peak-Bank: ถ้าย่อจากยอด >=1.8 ATR ลดกลับ L1 เก็บกำไร | SHORT 2 ชั้น (-0.90x -> -1.70x) พร้อมเกราะ Short-Squeeze 3.5 ATR และบล็อกเปิดเพิ่มวันเสาร์-อาทิตย์",
        "strengths_th": "เร่งตัวคูณทบต้นบน BTCUSD H4 เหนือกว่าบอทไม้เดียวแบบก้าวกระโดด (Apex70 70.1x full / 72.5x 2018+ เทียบ 18.8x ของ Hull ไม้เดียว) ทำกำไรบวกหนักทั้ง Long และ Short (PF 2.34) ด้วย 0.00% Dynamic Blow-Up ทุก Tier",
        "risks_th": "มีการเติมและลดขนาดไม้หลายรอบจึงต้องรันบนบัญชี Spread ต่ำของ Exness พร้อม Auto Order-Splitter เมื่อพอร์ตโตเกิน 20 Lots",
        "infographic_steps": [
            {"stage": "1. Probe", "title": "L1 Donchian 90", "sub": "EMA200 + SMA720 + Wknd Guard"},
            {"stage": "2. Free-Roll", "title": "L2-L4 Profit Lock", "sub": "BE Ratchet + 180-Bar Cont."},
            {"stage": "3. Peak-Bank", "title": "Partial De-Stack", "sub": "ย่อ 1.8 ATR เก็บกำไรชั้นบน"},
            {"stage": "4. Armor", "title": "HMR 1:50 + Split", "sub": "2-Layer Bear + Sqz Shield"},
        ],
    },
    {
        "id": "pyr_fractal_dip_xau_h4",
        "origin": "pyramid_turbo",
        "name": "Gold H4 4-Layer Fractal Pullback-Add-On Convex Pyramid L/S",
        "name_th": "ทองคำ H4 พีระมิดเติมไม้จังหวะย่อตัว 4 ชั้น + ล็อกทุน Free-Roll",
        "symbol": "XAUUSD",
        "timeframe": "H4",
        "style": "Pullback-Add-On Pyramid",
        "source_ref": "AlphaVault Pyramid Turbo Lab (Hi60/Lo45 Core + CumRSI2/IBS Fractal Dip Stacking + Free-Roll BE)",
        "allow_short": True,
        "use_yz": True,
        "use_inertia": True,
        "sl_atr": 4.5,
        "trail_atr": 5.0,
        "params": {"hi_len": 60, "lo_len": 45, "ema_macro": 300, "dip_rsi2": 35.0, "dip_ibs": 0.30, "bank_dd": 2.2},
        "summary_th": "ออกแบบมาเฉพาะนิสัยทองคำที่ชอบย่อพักตัวก่อนพุ่งต่อ: เปิด L1 เมื่อเบรก 60 แท่งเหนือ EMA300 แล้วห้ามไล่ซื้อยอดดอย แต่รอให้เกิด Fractal Dip (CumRSI2<=35 หรือ IBS<=0.30) แล้วดีดปิดเขียวเหนือทุน >=1.0 ATR จึงเติม L2->L3->L4 พร้อมล็อกจุดคุ้มทุน Free-Roll และเก็บกำไรส่วนเกินเมื่อย่อจากพีค 2.2 ATR",
        "rules_th": "LONG 4 ชั้น (1.05x -> 1.85x -> 2.65x -> 3.35x): L1 เมื่อ Close>Hi60 & >EMA300 (Trail 5.0->4.5->4.0 ATR20) | เติมชั้นถัดไปเฉพาะเมื่อผ่านจังหวะย่อตัว (CumRSI2<=35 หรือ IBS<=0.30) แล้วปิดเขียวสูงกว่าทุน >=1.0 ATR และสูงกว่าไม้ก่อน >=0.8 ATR พร้อมล็อก Trail>=Entry | Peak-Bank: ย่อจากยอด >=2.2 ATR ลด L3/L4 กลับ L2 | SHORT 2 ชั้น (-0.85x -> -1.65x) พร้อมเกราะกันดีด 3.2 ATR และงดเข้าช่วง Rollover 22:00-01:00 UTC",
        "strengths_th": "เร่งพอร์ตทองคำ H4 ใน 6.3 ปีจาก 9.0x (All-Regime Meta) พุ่งเป็น 25.0x บน Apex70 (CAGR 66.3%) พร้อม OOS Sharpe สูงถึง 2.06, PF 2.27 และ Balanced DD ต่ำกว่า (-23.3%) โดย Blow-Up = 0.00%",
        "risks_th": "ต้องรันบนบัญชี Exness Extended Swap-Free เพื่อถือคลื่นทองคำระดับหลายสัปดาห์โดยไม่โดน Swap กินกำไร",
        "infographic_steps": [
            {"stage": "1. Core", "title": "L1 Hi60 Breakout", "sub": "เหนือ EMA300 + Rollover Guard"},
            {"stage": "2. Dip Add", "title": "RSI2/IBS Pullback", "sub": "ไม่ไล่ยอด รอจังหวะย่อแล้วดีด"},
            {"stage": "3. Free-Roll", "title": "BE Lock + PeakBank", "sub": "ล็อกทุนทุกชั้น + ย่อ 2.2 ATR แบ่งปิด"},
            {"stage": "4. Armor", "title": "HMR 1:100 + Split", "sub": "Rocket Sqz Shield + 0% Ruin"},
        ],
    },
    {
        "id": "pyr_squeeze_igniter_btc_d1",
        "origin": "pyramid_turbo",
        "name": "BTC D1 4-Layer Vol-Coil Squeeze Igniter Super-Cycle Pyramid L/S",
        "name_th": "บิตคอยน์ D1 พีระมิดจุดระเบิดจากกรอบบีบตัว 4 ชั้น (Super-Cycle Turbo)",
        "symbol": "BTCUSD",
        "timeframe": "D1",
        "style": "Vol-Coil Super-Cycle Pyramid",
        "source_ref": "AlphaVault Pyramid Turbo Lab (YZ10/YZ60 Coil Multiplier + Donchian20/55 4-Layer Free-Roll Super-Cycle)",
        "allow_short": True,
        "use_yz": True,
        "use_inertia": True,
        "sl_atr": 3.0,
        "trail_atr": 3.4,
        "params": {"hi_fast": 20, "hi_slow": 55, "lo_fast": 15, "lo_slow": 40, "ema_mid": 50, "sma_macro": 200},
        "summary_th": "เครื่องยนต์ทบต้นสาย Super-Cycle บน BTCUSD D1 ที่ยกระดับจาก Asymmetric Breakout: จับจุดระเบิดด้วย Donchian20 + EMA50 คูณโบนัสแรงดีด Vol-Coil (YZ10/YZ60 < 0.85 ได้ x1.20) แล้วต่อยอดพีระมิด Free-Roll 4 ชั้นเมื่อทะลุ 55D High และกำไรสะสมถึง +1.2 / +2.8 / +5.0 ATR พร้อมยกพื้นกำไรขึ้นตามทุกชั้น",
        "rules_th": "LONG 4 ชั้น (0.95x -> 1.80x -> 2.65x -> 3.45x คูณ Vol-Coil 1.20x เมื่อ YZ10/60<0.85): L1 เมื่อ Close>Hi20 & >EMA50 (Trail 3.4->3.1->2.8 ATR14) | L2 เมื่อกำไร>=1.2 ATR & >SMA200 (ล็อก Trail>=Entry) | L3 เมื่อกำไร>=2.8 ATR & >Hi55 & ROC63>0 (ล็อก +0.8 ATR) | L4 เมื่อกำไร>=5.0 ATR & >Hi55 & ROC63>15% (ล็อก +1.8 ATR) | SHORT 2 ชั้น (-0.85x -> -1.65x) ใต้ Lo15/Lo40 & EMA50",
        "strengths_th": "ทำผลงานระดับตำนานบน BTCUSD D1: Balanced CAGR 49.7% (Sharpe 1.27, 2xCost 1.24, PF 4.49), Apex70 2018+ Exness Parity พุ่งเป็น 231.6x (84.7% CAGR เทียบ 137.9x ของ Asymmetric Breakout) และ 0.00% Blow-Up ทุก Tier",
        "risks_th": "ใช้กราฟ D1 จึงมีการเข้า-ออกน้อยครั้ง (~117 ไม้ใน 12 ปี) และต้องอดทนถือผ่านคลื่นใหญ่ช่วงตลาดกระทิง",
        "infographic_steps": [
            {"stage": "1. Coil", "title": "YZ10/60 Squeeze", "sub": "โบนัส 1.20x เมื่อกรอบบีบตัว"},
            {"stage": "2. Ignite", "title": "L1-L2 Free-Roll", "sub": "Hi20 + >SMA200 ล็อกทุน BE"},
            {"stage": "3. Rocket", "title": "L3-L4 Hi55 Stack", "sub": "+2.8/+5.0 ATR ยกพื้นกำไร"},
            {"stage": "4. Armor", "title": "HMR 1:50 + Split", "sub": "231.6x (2018+) / 0% Blow-Up"},
        ],
    },
    {
        "id": "pyr_session_compound_xau_h1",
        "origin": "pyramid_turbo",
        "name": "Gold H1 DST London-NY 3-Layer Session Pyramid & Peak-Bank L/S",
        "name_th": "ทองคำ H1 พีระมิดล่ากรอบลอนดอน-นิวยอร์ก 3 ชั้น (DST Auto + Peak-Bank)",
        "symbol": "XAUUSD",
        "timeframe": "H1",
        "style": "Intraday Session Pyramid",
        "source_ref": "AlphaVault Pyramid Turbo Lab (DST-Aware London/NY Raid + 3-Layer Expansion Stack + 1.2-ATR Peak-Bank)",
        "allow_short": True,
        "use_yz": True,
        "use_inertia": True,
        "sl_atr": 4.0,
        "trail_atr": 4.0,
        "params": {"atr_len": 24, "ema_macro": 240, "box_cap": 2.5, "g2": 1.2, "g3": 2.6, "bank_dd": 1.2},
        "summary_th": "ต่อยอดจาก ar_session_raid_xau_h1 ด้วยระบบพีระมิด 3 ชั้น + Peak-Bank: เปิด L1 ในหน้าต่าง London/NY (ปรับเวลา DST อังกฤษ/สหรัฐฯ อัตโนมัติ) รักษาเส้น Trail 4.0x ATR24 เดิมไม่ให้โดนสะบัดหลุด แล้วซ้อน L2 (+1.2 ATR24) และ L3 (+2.6 ATR24 เบรก High 24 ชม.) ก่อนแบ่งปิดเก็บกำไรชั้นบนทันทีที่ย่อจากพีค 1.2 ATR24",
        "rules_th": "LONG 3 ชั้น (1.25x -> 1.95x -> 2.60x): L1 เมื่อเบรก/กวาดสภาพคล่องกรอบเอเชียในหน้าต่าง London-NY (ปรับ IsUK_DST/IsUS_DST อัตโนมัติ, Box<=2.5 ATR24, >EMA240) | L2 เมื่อกำไร>=1.2 ATR24 & >EMA240 | L3 เมื่อกำไร>=2.6 ATR24 & ทำ High 24 ชม. | Peak-Bank: ถ้าย่อจากยอด >=1.2 ATR24 ลดกลับ L1 1.25x ทันทีเพื่อล็อกกำไรส่วนเกิน ปล่อยแกนหลักรัน Trail 4.0 ATR24 | SHORT 2 ชั้น (-0.95x -> -1.55x)",
        "strengths_th": "อัปเกรดเหนือบอท Session Raid เดิมทุกมิติ: Balanced CAGR 32.0% -> 39.2%, Sharpe 1.63 -> 1.67, OOS Sharpe พุ่งถึง 1.96, Apex70 โตเป็น 120.2% CAGR (6.6x ใน 2.4 ปี, DD แค่ -44.6%) และ 0.00% Blow-Up",
        "risks_th": "ข้อมูล COMEX H1 ครอบคลุม 2.4 ปี (2024-2026) จึงควรใช้ควบคู่กับบอท H4/D1 เพื่อกระจายความเสี่ยงข้ามวัฏจักร",
        "infographic_steps": [
            {"stage": "1. DST Box", "title": "UK/US DST Auto", "sub": "กรอบเอเชีย <= 2.5 ATR24"},
            {"stage": "2. Stack", "title": "L2-L3 NY Surge", "sub": "+1.2 / +2.6 ATR24 & 24H High"},
            {"stage": "3. Peak-Bank", "title": "1.2-ATR De-Stack", "sub": "แบ่งปิดชั้นบน เหลือ Core รันต่อ"},
            {"stage": "4. Armor", "title": "HMR 1:100 + Split", "sub": "OOS SR 1.96 / 0% Blow-Up"},
        ],
    },
    {
        "id": "pyr_housemoney_allregime_btc_h4",
        "origin": "pyramid_turbo",
        "name": "BTC H4 All-Regime 4-Layer Free-Roll & House-Money Turbo Meta-EA (Flagship)",
        "name_th": "บอทแม่ทัพ BTC H4 พีระมิด 4 ชั้น + คันเร่งกำไร House-Money (Flagship)",
        "symbol": "BTCUSD",
        "timeframe": "H4",
        "style": "Flagship Pyramid Meta-EA",
        "source_ref": "AlphaVault Meta-EA Architecture Layer 1-4 (5-State Router + 4-Layer Free-Roll + Causal House-Money Cushion)",
        "allow_short": True,
        "use_yz": True,
        "use_inertia": True,
        "sl_atr": 3.5,
        "trail_atr": 4.4,
        "params": {"hma_f": 120, "hma_s": 300, "sma_g": 720, "hm_boost": 1.25, "bank_dd": 2.2, "max_chop": 58.0},
        "summary_th": "เรือธงรุ่นอัปเกรดของ ar_allregime_btc_meta_h4 ที่รวมสถาปัตยกรรม 4 ชั้นครบวงจร: 5-State Non-Repainting Regime Router + 4-Layer Free-Roll Core Pyramid (กรอง CHOP<=58 กันซ้อนไม้ช่วงไซด์เวย์) + Peak-Bank 2.2 ATR + คันเร่งกำไร House-Money (+25% เฉพาะช่วงใกล้จุดสูงสุดพอร์ต HWM DD<5% และปลดกลับ 1.0x ทันทีเมื่อเริ่มย่อตัว) ผสาน Aux 4 เครื่องยนต์ครบทุกสภาวะตลาด",
        "rules_th": "Core Dual-Hull 120/300 + SMA720 ซ้อนพีระมิด 4 ชั้น (1.00x -> 1.55x -> 2.25x -> 2.95x ที่ +1.2 / +3.2 / +6.5 ATR, กรอง CHOP<=58 & Peak-Bank ย่อ 2.2 ATR) คูณ House-Money Turbo 1.25x เฉพาะเมื่อ Virtual Equity ใกล้ HWM (DD<5% และมีเบาะกำไร >3%) | Short Core 3 ชั้น (-0.90x -> -1.45x -> -2.10x) | ประสาน Aux 4 เครื่องยนต์ (S4 Waterfall Short, C3 V-Bottom Reclaim, S3 Squeeze Breakout, S0 Trap Fade) + บล็อกเสาร์-อาทิตย์ + HMR 1:50",
        "strengths_th": "ทุบสถิติบอทแม่ทัพ BTC H4 เดิมขาดลอย: Apex70 2018+ Exness Parity พุ่งจาก 102.7x -> 223.1x (83.9% CAGR, โตขึ้นกว่า 2.17 เท่า!), Full History 88.7x -> 143.6x, Balanced CAGR 26.1% (SR 1.03, OOS 0.48), กำไรบวกทั้ง Long (+214%) และ Short (+38%) โดย 0.00% Blow-Up ทุก Tier",
        "risks_th": "มีความซับซ้อนสูงสุดในคลัง ต้องมีประวัติแท่งเทียน BTCUSD H4 >= 800 แท่ง และเปิด Auto Order-Splitter เมื่อพอร์ตโตเกิน 20 Lots",
        "infographic_steps": [
            {"stage": "1. Router", "title": "5-State + CHOP<=58", "sub": "ซ้อนไม้เฉพาะเทรนด์ ไม่ซ้อนใน Chop"},
            {"stage": "2. Pyramid", "title": "4-Layer Free-Roll", "sub": "+1.2/+3.2/+6.5 ATR + PeakBank"},
            {"stage": "3. HouseMoney", "title": "HWM +25% Turbo", "sub": "เร่งด้วยเบาะกำไร ปลดทันทีเมื่อย่อ"},
            {"stage": "4. Armor", "title": "223.1x (2018+)", "sub": "4 Aux Engines + HMR 1:50"},
        ],
    },
    {
        "id": "pyr_dual_hyper_ustec_d1",
        "origin": "pyramid_turbo",
        "name": "USTEC D1 4-Layer Dip-to-Breakout Convex Pyramid & Bear Short L/S",
        "name_th": "แนสแด็ก USTEC D1 พีระมิด 4 ชั้นช้อนย่อต่อยอดเบรกเอาต์ + ชอร์ตขาลง",
        "symbol": "USTEC",
        "timeframe": "D1",
        "style": "Index Dual-Mode Pyramid",
        "source_ref": "AlphaVault Pyramid Turbo Lab (SMA200 Regime + CumRSI2/IBS Dip-Snipe -> Calm Hi20/Hi55 4-Layer Pyramid)",
        "allow_short": True,
        "use_yz": True,
        "use_inertia": True,
        "sl_atr": 3.0,
        "trail_atr": 3.0,
        "params": {"sma_macro": 200, "hi_mid": 20, "hi_top": 55, "lo_bear": 20, "dip_ibs": 0.22, "dip_rsi2": 20.0},
        "summary_th": "อัปเกรดดัชนี Nasdaq-100 (USTEC D1) จาก av_nasdaq_convex_ls ด้วยโครงสร้างพีระมิด 4 ชั้นเหนือ SMA200: ถือแกนหลัก 1.00x, ซ้อน L2 (1.65x) ช่วงเทรนด์สงบ, อัด L3/L4 (2.40x -> 3.20x) เมื่อเบรก High 20/55 วันในสภาวะ Calm Vol (YZ10<=1.05*YZ60) พร้อมโหมดช้อนย่อแรง (IBS<0.22 หรือ CumRSI2<20 -> 2.65x) และพีระมิดชอร์ต 2 ชั้นใต้ SMA200",
        "rules_th": "เหนือ SMA200 (Bull 4 ชั้น): ช้อนย่อแรง IBS<0.22 หรือ CumRSI2<20 = 2.65x | Calm Vol (YZ10<=1.05*YZ60) & เบรก Hi55 = 3.20x (L4) | Calm & เบรก Hi20 = 2.40x (L3) | Calm หรือ >EMA20 = 1.65x (L2) | แกนหลัก = 1.00x (L1) | ใต้ SMA200 (Bear 2 ชั้น): EMA10<EMA30 & ROC21<0 & ไม่หลุด Capitulation (RSI2>15, IBS>0.25) ชอร์ต -1.05x และเติมชั้น 2 เป็น -1.75x เมื่อหลุด Lo20 หรือดีดเด้งโอเวอร์บอต (IBS>0.75/RSI2>80) + HMR 1:100",
        "strengths_th": "เพิ่มพลังทบต้นดัชนี USTEC 18 ปีจาก 91.4x พุ่งเป็น 158.2x บน Apex70 (+73% ความมั่งคั่ง), 2018+ Exness Parity 24.7x (DD แค่ -46.6%), OOS Sharpe 1.07, PF 2.93 และ 0.00% Dynamic Blow-Up ทุก Tier",
        "risks_th": "เป็นดัชนีหุ้นสหรัฐฯ ที่มักกระโดดข้ามคืน (Overnight Gap) จึงใช้ Yang-Zhang OHLC Vol + Shadow HMR 1:100 คุม Lot อัตโนมัติ",
        "infographic_steps": [
            {"stage": "1. Macro", "title": "SMA200 + Calm Vol", "sub": "YZ10 <= 1.05x YZ60"},
            {"stage": "2. Dip Snipe", "title": "IBS/RSI2 2.65x", "sub": "ช้อนจังหวะย่อในตลาดกระทิง"},
            {"stage": "3. Rocket", "title": "Hi20/Hi55 3.20x", "sub": "ซ้อน L3-L4 เฉพาะเบรกเอาต์สงบ"},
            {"stage": "4. Armor", "title": "2-Layer Bear + HMR", "sub": "HMR 1:100 / OOS SR 1.07"},
        ],
    },
    # 8 Audit-DNA Convex Multi-Asset & New-Asset Compounders (inspired by mt5_audit_btcusd_xauusd)
    {
        "id": "dna_ma_btc_xau_h4",
        "origin": "audit_dna_portfolio",
        "is_multi_asset": True,
        "name": "Audit-Mirror 2-Asset Shared Equity (BTC D1 + XAU H4)",
        "name_th": "พอร์ตร่วมทุน 2 สินทรัพย์ถอดแบบ Audit (BTC D1 + ทองคำ H4)",
        "symbol": "MULTI",
        "timeframe": "MULTI",
        "style": "Multi-Asset Shared-Equity",
        "source_ref": "Audit-DNA Multi-Asset Lab (Zero Single-Stock, Direct BTC+XAU Mirror, K^-0.50 Vol Alloc + Global DD Brake)",
        "allow_short": True,
        "use_yz": True,
        "use_inertia": True,
        "sl_atr": 3.5,
        "trail_atr": 4.0,
        "default_start": "2020-09-01",
        "sleeves": [
            {"id": "pyr_squeeze_igniter_btc_d1", "symbol": "BTCUSD", "tf": "D1", "sl_atr": 3.0, "label": "BTCUSD D1 Squeeze"},
            {"id": "pyr_fractal_dip_xau_h4", "symbol": "XAUUSD", "tf": "H4", "sl_atr": 3.8, "label": "XAUUSD H4 Fractal Dip"},
        ],
        "params": {"k": 2, "vol_exp": 0.50, "lev_exp": 0.35},
        "summary_th": "ถอดโครงสร้างพอร์ตผสม BTCUSD + XAUUSD จากไฟล์ Audit จริงด้วยเงินทุนร่วม (Shared Equity) แบบ Pure Macro ไร้หุ้นรายตัว: ใช้ BTCUSD D1 สาย Super-Cycle ผสาน XAUUSD H4 สายย่อแล้วเติม ช่วยดึงสหสัมพันธ์ใกล้ศูนย์และลด MaxDD ลึกด้วยเบรกพอร์ตรวม 3 ขั้น",
        "rules_th": "แบ่งความผันผวนแบบ sqrt(K): sleeve_vol = TargetVol / K^0.50 และเพดาน Leverage ต่อขา = MaxLev / K^0.35 | ขา 1: BTCUSD D1 (pyr_squeeze_igniter_btc_d1, HMR 1:50) | ขา 2: XAUUSD H4 (pyr_fractal_dip_xau_h4, HMR 1:100) | ใช้ Global 3-Stage DD Brake + Hard SL + Inertia 25% ร่วมกันทั้งพอร์ตจากกราฟเดียว",
        "strengths_th": "Pure Macro 100% ไร้ความเสี่ยงงบการเงินหุ้นรายตัว ปรับแก้จุดอ่อนไฟล์ Audit เดิม (MC P95 DD -47.5% / Ruin 3.4%) ลงเหลือ MC P95 DD -44.0% และ Ruin 0.00% บน Balanced พร้อม Diversification Ratio 1.34x, สหสัมพันธ์ +0.065, Dynamic Blow-Up 0.00% และบวกถึง 6/7 ปี",
        "risks_th": "ข้อมูล PAXGUSDT H4 บน Binance เริ่ม 2020-09-01 (6.3 ปี) และต้องเปิด Market Watch ทั้ง BTCUSD และ XAUUSD ก่อนรันบอท Master EA บนกราฟเดียว",
        "infographic_steps": [
            {"stage": "1. Sleeve 1", "title": "BTCUSD D1 Coil", "sub": "4-Layer Squeeze Igniter"},
            {"stage": "2. Sleeve 2", "title": "XAUUSD H4 Dip", "sub": "Fractal Pullback Pyramid"},
            {"stage": "3. Synergy", "title": "Corr ~0.06 · K^-0.50", "sub": "Div Ratio 1.34x Shared Equity"},
            {"stage": "4. Armor", "title": "Global DD Brake", "sub": "HMR 50/100 · Auto-Suffix"},
        ],
    },
    {
        "id": "dna_ma_macro_trinity_d1",
        "origin": "audit_dna_portfolio",
        "is_multi_asset": True,
        "name": "Macro Trinity D1 Shared Equity (BTC + XAU TOM + USTEC)",
        "name_th": "พอร์ตมหภาค 3 เสาหลัก D1 (BTC + ทองคำ TOM + แนสแด็ก USTEC)",
        "symbol": "MULTI",
        "timeframe": "D1",
        "style": "Multi-Asset Pure-Macro D1",
        "source_ref": "Audit-DNA Multi-Asset Lab (3-Pillar Pure Macro D1, Zero Single-Stock, Exness 2018+ Full Parity)",
        "allow_short": True,
        "use_yz": True,
        "use_inertia": True,
        "sl_atr": 3.0,
        "trail_atr": 3.4,
        "default_start": "2018-02-14",
        "sleeves": [
            {"id": "pyr_squeeze_igniter_btc_d1", "symbol": "BTCUSD", "tf": "D1", "sl_atr": 3.0, "label": "BTCUSD D1 Squeeze"},
            {"id": "xau_dual_tom_hyb", "symbol": "XAUUSD", "tf": "D1", "sl_atr": 3.0, "label": "XAUUSD D1 TOM Hybrid"},
            {"id": "pyr_dual_hyper_ustec_d1", "symbol": "USTEC", "tf": "D1", "sl_atr": 3.0, "label": "USTEC D1 Dual Hyper"},
        ],
        "params": {"k": 3, "vol_exp": 0.50, "lev_exp": 0.35},
        "summary_th": "พอร์ต Pure Macro 3 เสาหลัก (คริปโต + ทองคำ + ดัชนีหุ้นเทค) บนกราฟรายวัน D1 ทั้งหมด รันเต็มช่วง Exness MT5 2018-2026 ได้แบบไร้หุ้นรายตัว ผสานจุดเด่น R² เส้น Equity เรียบเนียน 0.964 กับ Diversification Ratio 1.59x",
        "rules_th": "แบ่งเป้า Vol = TargetVol / sqrt(3) และ Lev Cap = MaxLev / 3^0.35 | ขา 1: BTCUSD D1 (pyr_squeeze_igniter_btc_d1, L/S) | ขา 2: XAUUSD D1 (xau_dual_tom_hyb, Long TOM+IBS) | ขา 3: USTEC D1 (pyr_dual_hyper_ustec_d1, L/S) | คุม DD รวมทั้งพอร์ตจาก HWM ก้อนเดียว",
        "strengths_th": "ปราศจาก Single-Stock Bias และความเสี่ยงงบออกกระโดดข้ามคืนของหุ้นรายตัว ค่า Spread ต่ำมากบน D1, Equity R² สูงถึง 0.964, ผ่าน 2x Cost Stress (1.29) และเป็น Master EA ตัวเดียวที่เปิดออเดอร์ข้ามทั้ง 3 ตลาด",
        "risks_th": "ปีที่ดัชนีหุ้นและคริปโตพักตัวพร้อมกัน (เช่น 2022) ขาทองคำ TOM แบบ Long-Only อาจชดเชยได้เพียงบางส่วน จึงอาศัยขา Short ของ BTC/USTEC และ Global DD Brake ช่วยพยุง",
        "infographic_steps": [
            {"stage": "1. Crypto", "title": "BTCUSD D1", "sub": "Squeeze Igniter L/S"},
            {"stage": "2. Metal", "title": "XAUUSD D1", "sub": "Dual Momentum + TOM"},
            {"stage": "3. Index", "title": "USTEC D1", "sub": "Dip-to-Breakout L/S"},
            {"stage": "4. Armor", "title": "R2 0.964 · 2018+", "sub": "0 Single-Stock · Div 1.59x"},
        ],
    },
    {
        "id": "dna_ma_mtf_trinity_h4",
        "origin": "audit_dna_portfolio",
        "is_multi_asset": True,
        "name": "MTF Flagship Trinity (BTC H4 + XAU H4 + USTEC D1)",
        "name_th": "พอร์ตเรือธงข้าม TF (BTC H4 + ทองคำ H4 + USTEC D1)",
        "symbol": "MULTI",
        "timeframe": "MULTI",
        "style": "Multi-TF Macro Trinity",
        "source_ref": "Audit-DNA Multi-Asset Lab (All-Regime Flagship H4 + Fractal Gold H4 + USTEC D1, 6/7 Green Years)",
        "allow_short": True,
        "use_yz": True,
        "use_inertia": True,
        "sl_atr": 3.5,
        "trail_atr": 4.2,
        "default_start": "2020-09-01",
        "sleeves": [
            {"id": "pyr_housemoney_allregime_btc_h4", "symbol": "BTCUSD", "tf": "H4", "sl_atr": 3.5, "label": "BTCUSD H4 Flagship"},
            {"id": "pyr_fractal_dip_xau_h4", "symbol": "XAUUSD", "tf": "H4", "sl_atr": 3.8, "label": "XAUUSD H4 Fractal Dip"},
            {"id": "pyr_dual_hyper_ustec_d1", "symbol": "USTEC", "tf": "D1", "sl_atr": 3.0, "label": "USTEC D1 Dual Hyper"},
        ],
        "params": {"k": 3, "vol_exp": 0.50, "lev_exp": 0.35},
        "summary_th": "พอร์ต Pure Macro ระดับเรือธงที่ผสมผสาน TF เร็ว (H4 บนคริปโตและทองคำ) กับ TF ใหญ่ (D1 บนดัชนีเทค) สร้างกระแสกำไรสม่ำเสมอเป็นบวก 6/7 ปี (2020-2026) บน Balanced พร้อม MaxDD ต่ำสุดในกลุ่มพอร์ตร่วมทุน (-20.6%)",
        "rules_th": "แบ่งเป้า Vol = TargetVol / sqrt(3) | ขา 1: BTCUSD H4 (All-Regime 4-Layer House-Money, HMR 1:50) | ขา 2: XAUUSD H4 (Fractal Pullback Pyramid, HMR 1:100) | ขา 3: USTEC D1 (Dip-to-Breakout Pyramid, HMR 1:100) | ตรวจ New Bar แยกตาม TF ของแต่ละสัญลักษณ์",
        "strengths_th": "ทำปีบวก 6/7 ปี, Balanced MaxDD เพียง -20.6% (ต่ำสุดในกลุ่ม Multi-Asset), OOS Sharpe สูง 1.42, Diversification Ratio 1.65x, สหสัมพันธ์เฉลี่ย +0.039 และไร้หุ้นรายตัว",
        "risks_th": "ประวัติ PAXGUSDT H4 เริ่ม 2020-09-01 และโค้ด MQL5 ต้องโหลดประวัติแท่งเทียนทั้ง BTCUSD H4 (>=800 แท่ง), XAUUSD H4 (>=800 แท่ง) และ USTEC D1 (>=250 แท่ง)",
        "infographic_steps": [
            {"stage": "1. H4 Core", "title": "BTCUSD H4", "sub": "All-Regime + HouseMoney"},
            {"stage": "2. H4 Metal", "title": "XAUUSD H4", "sub": "Fractal Dip Pyramid"},
            {"stage": "3. D1 Index", "title": "USTEC D1", "sub": "Dip-to-Breakout L/S"},
            {"stage": "4. Consistency", "title": "6/7 Green Years", "sub": "Div 1.65x · Low DD -20.6%"},
        ],
    },
    {
        "id": "dna_ma_crypto_metal_4x",
        "origin": "audit_dna_portfolio",
        "is_multi_asset": True,
        "name": "4-Asset Pure-Macro (BTC D1 + ETH D1 + XAU H4 + USTEC D1)",
        "name_th": "พอร์ตมหภาค 4 สินทรัพย์ (BTC + ETH + ทองคำ H4 + USTEC)",
        "symbol": "MULTI",
        "timeframe": "MULTI",
        "style": "Multi-Asset 4X Macro",
        "source_ref": "Audit-DNA Multi-Asset Lab (New Asset ETHUSD Added, Zero Single-Stock, 4-Sleeve Shared Equity)",
        "allow_short": True,
        "use_yz": True,
        "use_inertia": True,
        "sl_atr": 3.5,
        "trail_atr": 4.2,
        "default_start": "2020-09-01",
        "sleeves": [
            {"id": "pyr_squeeze_igniter_btc_d1", "symbol": "BTCUSD", "tf": "D1", "sl_atr": 3.0, "label": "BTCUSD D1 Squeeze"},
            {"id": "dna_eth_coil_d1", "symbol": "ETHUSD", "tf": "D1", "sl_atr": 3.6, "label": "ETHUSD D1 Coil Pyr"},
            {"id": "pyr_fractal_dip_xau_h4", "symbol": "XAUUSD", "tf": "H4", "sl_atr": 3.8, "label": "XAUUSD H4 Fractal Dip"},
            {"id": "pyr_dual_hyper_ustec_d1", "symbol": "USTEC", "tf": "D1", "sl_atr": 3.0, "label": "USTEC D1 Dual Hyper"},
        ],
        "params": {"k": 4, "vol_exp": 0.50, "lev_exp": 0.35},
        "summary_th": "ขยายจักรวาลสู่สินทรัพย์ใหม่อย่าง ETHUSD โดยยังคงปราศจากหุ้นรายตัว 100% ผสานคริปโตหลักสองเหรียญ (BTC + ETH) เข้ากับทองคำ H4 และดัชนีหุ้นเทค USTEC D1 เพื่อเร่งพลังทบต้นในช่วงคลื่น Alt-Season และคริปโตไซเคิลใหญ่",
        "rules_th": "แบ่งเป้า Vol = TargetVol / 2.0 (sqrt(4)) และ Lev Cap = MaxLev / 4^0.35 | 4 ขา: BTCUSD D1 + ETHUSD D1 (Coil-Breakout 4-Layer) + XAUUSD H4 + USTEC D1 | ใช้ Global 3-Stage DD Brake + Shadow HMR แยกประเภท (50 Crypto / 100 Metal & Index)",
        "strengths_th": "จับรอบระเบิดของทั้ง BTC และ ETH พร้อมกันโดยมีทองคำ H4 และ USTEC ช่วยพยุงช่วงคริปโตฤดูหนาว ไร้หุ้นรายตัว และบน Apex70 ให้ CAGR สูงเกิน 200% พร้อม Calmar โดดเด่น",
        "risks_th": "สหสัมพันธ์ระหว่าง BTC กับ ETH สูงกว่าสินทรัพย์อื่น (~0.6-0.8 ช่วงวิกฤต) ทำให้ช่วงคริปโตทิ้งตัวพร้อมกันอาจกด DD ลึกกว่าสูตร 3 เสาหลักเล็กน้อย",
        "infographic_steps": [
            {"stage": "1. Crypto 2x", "title": "BTC + ETH D1", "sub": "Squeeze + Coil Pyramid"},
            {"stage": "2. Metal H4", "title": "XAUUSD H4", "sub": "Fractal Pullback L/S"},
            {"stage": "3. Index D1", "title": "USTEC D1", "sub": "Dip-to-Breakout L/S"},
            {"stage": "4. Armor", "title": "4-Sleeve K^-0.50", "sub": "0 Single-Stock · HMR 50/100"},
        ],
    },
    {
        "id": "dna_ma_zerobtc_4asset",
        "origin": "audit_dna_portfolio",
        "is_multi_asset": True,
        "name": "Zero-BTC 4-Asset Convex (ETH + XAU + USTEC + LLY)",
        "name_th": "พอร์ต 4 สินทรัพย์ไร้ BTC (ETH + ทองคำ + USTEC + LLY)",
        "symbol": "MULTI",
        "timeframe": "D1",
        "style": "Multi-Asset Zero-BTC",
        "source_ref": "Audit-DNA Multi-Asset Lab (New Assets ETHUSD & LLY Stock CFD, 9/9 Green Years on Apex70, 2018+ Parity)",
        "allow_short": True,
        "use_yz": True,
        "use_inertia": True,
        "sl_atr": 3.4,
        "trail_atr": 4.2,
        "default_start": "2018-02-14",
        "sleeves": [
            {"id": "dna_eth_coil_d1", "symbol": "ETHUSD", "tf": "D1", "sl_atr": 3.6, "label": "ETHUSD D1 Coil Pyr"},
            {"id": "dna_xau_convex_sleeve", "symbol": "XAUUSD", "tf": "D1", "sl_atr": 3.6, "label": "XAUUSD D1 Convex Coil"},
            {"id": "pyr_dual_hyper_ustec_d1", "symbol": "USTEC", "tf": "D1", "sl_atr": 3.0, "label": "USTEC D1 Dual Hyper"},
            {"id": "dna_lly_dip_sleeve", "symbol": "LLY", "tf": "D1", "sl_atr": 3.2, "label": "LLY D1 Dip Pyramid"},
        ],
        "params": {"k": 4, "vol_exp": 0.50, "lev_exp": 0.35},
        "summary_th": "พิสูจน์ว่า DNA การทบต้นแบบไฟล์ Audit ไม่ได้ผูกติดกับ BTCUSD เพียงตัวเดียว: ผสม ETHUSD + XAUUSD + USTEC เข้ากับหุ้นยารายใหญ่ Eli Lilly (LLY) บนกราฟ D1 ให้การกระจายความเสี่ยงสูงสุด (Div Ratio ~1.89x) และทำปีบวกครบ 9/9 ปีบน Apex70",
        "rules_th": "แบ่งเป้า Vol = TargetVol / 2.0 | 4 ขา D1: ETHUSD (Coil-Breakout 4-Layer, HMR 1:50) + XAUUSD (Convex Coil L/S, HMR 1:100) + USTEC (Dip-to-Breakout, HMR 1:100) + LLY (Dip-to-Breakout, HMR 1:20 Stock CFD)",
        "strengths_th": "แสดงความแข็งแกร่งระดับ 9/9 ปีบวกครบทุกปี (2018-2026 ทั้ง Balanced และ Apex70), Equity R² สูงถึง 0.968-0.976, สหสัมพันธ์เฉลี่ยต่ำเพียง +0.028 และ Diversification Ratio 1.90x",
        "risks_th": "คำเตือนความโปร่งใส: มีหุ้นรายตัว LLY 1 ตัว จึงมีความเสี่ยง Earnings Gap ข้ามคืน และมี Selection Bias จากการเลือกหุ้นผู้ชนะในรอบ 2018-2026 แนะนำให้เปรียบเทียบคู่กับพอร์ต Pure Macro (dna_ma_macro_trinity_d1 / dna_ma_mtf_trinity_h4) เสมอ",
        "infographic_steps": [
            {"stage": "1. New Crypto", "title": "ETHUSD D1", "sub": "Coil Pyramid L/S (1:50)"},
            {"stage": "2. Metal+Idx", "title": "XAU + USTEC D1", "sub": "Convex L/S (1:100)"},
            {"stage": "3. US Stock", "title": "LLY D1 CFD", "sub": "Dip-to-Breakout (1:20)"},
            {"stage": "4. Synergy", "title": "Div 1.90x · 9/9 Yr+", "sub": "Disclosure: Single-Stock Risk"},
        ],
    },
    {
        "id": "dna_ma_omni_5asset",
        "origin": "audit_dna_portfolio",
        "is_multi_asset": True,
        "name": "5-Asset Omni Convex Compounder (BTC+XAU+USTEC+NVDA+LLY)",
        "name_th": "พอร์ตทบต้น 5 สินทรัพย์ Omni (BTC + ทองคำ + USTEC + NVDA + LLY)",
        "symbol": "MULTI",
        "timeframe": "D1",
        "style": "Multi-Asset 5X Omni",
        "source_ref": "Audit-DNA Multi-Asset Lab (Cross-Asset Flagship: Crypto + Gold + Index + Tech & Pharma Stock CFDs)",
        "allow_short": True,
        "use_yz": True,
        "use_inertia": True,
        "sl_atr": 3.2,
        "trail_atr": 4.2,
        "default_start": "2018-02-14",
        "sleeves": [
            {"id": "pyr_squeeze_igniter_btc_d1", "symbol": "BTCUSD", "tf": "D1", "sl_atr": 3.0, "label": "BTCUSD D1 Squeeze"},
            {"id": "dna_xau_convex_sleeve", "symbol": "XAUUSD", "tf": "D1", "sl_atr": 3.6, "label": "XAUUSD D1 Convex Coil"},
            {"id": "pyr_dual_hyper_ustec_d1", "symbol": "USTEC", "tf": "D1", "sl_atr": 3.0, "label": "USTEC D1 Dual Hyper"},
            {"id": "dna_nvda_dip_pyr_d1", "symbol": "NVDA", "tf": "D1", "sl_atr": 3.2, "label": "NVDA D1 Dip Pyramid"},
            {"id": "dna_lly_dip_sleeve", "symbol": "LLY", "tf": "D1", "sl_atr": 3.2, "label": "LLY D1 Dip Pyramid"},
        ],
        "params": {"k": 5, "vol_exp": 0.50, "lev_exp": 0.35},
        "summary_th": "สุดยอดพอร์ต Multi-Asset Cross-Sector 5 สินทรัพย์ที่ใกล้เคียงและก้าวข้ามไฟล์ Audit เดิมในด้าน Diversification Ratio (1.94x) และความเรียบเนียน (R² 0.966): ผสาน Crypto + Gold + Nasdaq Index + Semiconductor Leader (NVDA) + Healthcare Leader (LLY) บน Shared Equity + Global DD Brake",
        "rules_th": "แบ่งเป้า Vol = TargetVol / sqrt(5) และ Lev Cap = MaxLev / 5^0.35 | 5 ขา D1: BTCUSD (1:50) + XAUUSD (1:100) + USTEC (1:100) + NVDA (1:20) + LLY (1:20) | คุม Margin/DD จาก HWM ร่วมกัน พร้อมเปิดใช้ PartialClose และ Auto Order-Splitter แยก Magic Number ตามขา",
        "strengths_th": "ผลลัพธ์สูงสุดในคลัง: Balanced CAGR 82.0% (DD -27.1%, SR 1.45, OOS 1.39, R² 0.966, Div 1.94x, DSR 99.2%) และ Apex70 CAGR 298.8% (215,042.6x) โดย Dynamic Blow-Up 0.00% ทุก Tier",
        "risks_th": "คำเตือนสำคัญด้าน Selection Bias และ Earnings Gap: พอร์ตนี้รวมหุ้นรายตัว 2 ตัว (NVDA, LLY) ซึ่งมีกำไรย้อนหลังโดดเด่นในรอบ AI & GLP-1 (2018-2026) และเสี่ยงกระโดดเปิดตลาดแรงช่วงประกาศงบ ผลตอบแทนอนาคตอาจต่ำกว่า Backtest อย่างมาก แนะนำให้จำกัดสัดส่วนหรือเทียบกับพอร์ต Pure Macro (dna_ma_macro_trinity_d1)",
        "infographic_steps": [
            {"stage": "1. Macro 3x", "title": "BTC+XAU+USTEC", "sub": "Crypto + Safe Haven + Index"},
            {"stage": "2. Equity 2x", "title": "NVDA + LLY CFDs", "sub": "Tech + Pharma (HMR 1:20)"},
            {"stage": "3. Synergy", "title": "Div 1.94x · R2 0.966", "sub": "Corr +0.074 · Shared Equity"},
            {"stage": "4. Warning", "title": "Single-Stock Caveat", "sub": "Earnings Gap + Bias Disclosed"},
        ],
    },
    {
        "id": "dna_eth_coil_d1",
        "origin": "audit_dna_portfolio",
        "name": "ETHUSD D1 Volatility-Coil 4-Layer Breakout Pyramid L/S",
        "name_th": "อีเธอเรียม ETHUSD D1 พีระมิด 4 ชั้นระเบิดกรอบ Vol-Coil L/S",
        "symbol": "ETHUSD",
        "timeframe": "D1",
        "style": "New-Asset Crypto Coil L/S",
        "source_ref": "Audit-DNA New-Asset Lab (Binance ETHUSDT 1d, 2017-2026, YZ10/YZ60 Coil + 4-Layer Free-Roll Pyramid)",
        "allow_short": True,
        "use_yz": True,
        "use_inertia": True,
        "sl_atr": 3.6,
        "trail_atr": 4.2,
        "params": {"hi_l": 20, "lo_l": 18, "sma_m": 150, "tr_l": 4.2, "tr_s": 3.0},
        "summary_th": "กลยุทธ์สินทรัพย์ใหม่ระดับเดี่ยว (Standalone) สำหรับ ETHUSD D1 ที่ใช้โครงสร้าง Asymmetric Payoff แบบเดียวกับไฟล์ Audit: รอจังหวะความผันผวนหดตัว (YZ10 <= 0.92*YZ60) แล้วระเบิดเบรกกรอบ Donchian 20/18 พร้อมต่อยอดพีระมิด 4 ชั้นฝั่ง Long และ 3 ชั้นฝั่ง Short",
        "rules_th": "LONG 4 ชั้น (1.00x -> 1.60x -> 2.30x -> 3.10x คูณโบนัส 1.15x เมื่อเคย Coil): Close > Hi20 & >SMA150 & EMA20>EMA50 | เติมชั้นที่ +1.1 / +2.8 / +5.5 ATR14 พร้อม Peak-Bank 2.2-2.8 ATR | Trail 4.2x ATR20 | SHORT 3 ชั้น (-0.85x -> -1.35x -> -2.05x) เมื่อ Close < Lo18 & <SMA150 & EMA20<EMA50 | Trail 3.0x ATR20 + HMR 1:50",
        "strengths_th": "Payoff Ratio สูง (~3.8x) และ Profit Factor ~3.15 บน Balanced, OOS Sharpe ยืนระยะแข็งแกร่งเท่ากับ IS (0.73 -> 0.74), ผ่าน 2x Cost Stress (0.71) และช่วยเสริมทัพให้พอร์ต Zero-BTC ได้ดีเยี่ยม",
        "risks_th": "เป็นสินทรัพย์คริปโตที่มีความผันผวนสูงกว่า BTC เทรดน้อยครั้ง (~42 รอบใน 9 ปี) และช่วง Alt-Bear ยาวๆ อาจเกิด Drawdown ต่อเนื่องก่อนสลับเป็นรอบ Short",
        "infographic_steps": [
            {"stage": "1. Coil", "title": "YZ10 <= 0.92x YZ60", "sub": "ตรวจจับการบีบตัวก่อนระเบิด"},
            {"stage": "2. Ignite", "title": "Hi20 / Lo18 + SMA150", "sub": "กรองทิศด้วย EMA20 vs EMA50"},
            {"stage": "3. Pyramid", "title": "4L / 3S Asymmetric", "sub": "+1.1/+2.8/+5.5 ATR PeakBank"},
            {"stage": "4. Armor", "title": "HMR 1:50 + Trail", "sub": "PF ~3.15 · Pay ~3.8x"},
        ],
    },
    {
        "id": "dna_nvda_dip_pyr_d1",
        "origin": "audit_dna_portfolio",
        "name": "NVDA D1 4-Layer Dip-to-Breakout Convex Pyramid L/S",
        "name_th": "หุ้น NVIDIA (NVDA D1) พีระมิด 4 ชั้นช้อนย่อต่อยอดเบรกเอาต์ L/S",
        "symbol": "NVDA",
        "timeframe": "D1",
        "style": "New-Asset US Stock CFD L/S",
        "source_ref": "Audit-DNA New-Asset Lab (Yahoo Adjusted NVDA D1, 2008-2026, Exness Stock CFD HMR 1:20)",
        "allow_short": True,
        "use_yz": True,
        "use_inertia": True,
        "sl_atr": 3.2,
        "trail_atr": 3.2,
        "params": {"sma_macro": 200, "hi_mid": 20, "hi_top": 55, "lo_bear": 20, "dip_ibs": 0.22, "dip_rsi2": 20.0},
        "summary_th": "ทดสอบนำกติกา Dip-to-Breakout แบบเดียวกับ USTEC มาใช้กับหุ้น CFD สินทรัพย์ใหม่ (NVDA D1) ตั้งแต่ปี 2008-2026 ครอบคลุมทั้งวิกฤต 2008, ขาลงคริปโต 2018/2022 และรอบ AI Boom พร้อมเพดาน Margin Stock CFD เข้มงวด 1:20",
        "rules_th": "เหนือ SMA200: ช้อนย่อ IBS<0.22 หรือ CumRSI2<20 = 2.65x | Calm Vol (YZ10<=1.05*YZ60) & >Hi55 = 3.20x | >Hi20 = 2.40x | Calm/>EMA20 = 1.65x | แกนหลัก 1.00x | ใต้ SMA200: EMA10<EMA30 & ROC21<0 & ไม่ Oversold สุดขีด ชอร์ต -1.05x ถึง -1.75x | HMR 1:20 Stock CFD",
        "strengths_th": "OOS Sharpe พุ่งสูงกว่า IS (0.95 -> 1.21, Full SR 1.05), Profit Factor 3.86, Payoff Ratio 3.16x, ผ่าน 2x Cost Stress (1.02) และให้ผลลัพธ์ดีเยี่ยมแม้เริ่ม Exness Parity ปี 2018+ (91.4x)",
        "risks_th": "คำเตือนสำคัญ: เป็นหุ้นรายตัว (Single-Stock Selection Bias) ที่เป็นผู้นำตลาด AI ในรอบทศวรรษที่ผ่านมา และหุ้นสหรัฐฯ มีความเสี่ยง Earnings Gap กระโดดข้าม SL ได้ในวันประกาศงบ ห้าม Over-allocate จากผลย้อนหลังเพียงอย่างเดียว",
        "infographic_steps": [
            {"stage": "1. Macro", "title": "SMA200 + Calm Vol", "sub": "คัดกรองรอบกระทิงและหมี 18 ปี"},
            {"stage": "2. Dip Snipe", "title": "IBS/RSI2 2.65x", "sub": "ช้อนจังหวะย่อในขาขึ้น"},
            {"stage": "3. Rocket", "title": "Hi20/Hi55 3.20x", "sub": "ซ้อนเบรกเอาต์ช่วงผันผวนสงบ"},
            {"stage": "4. Warning", "title": "HMR 1:20 · Gap Risk", "sub": "Disclosed Earnings & Bias"},
        ],
    },
    # 5 Non-Stock 4-Pillar & 5-Pillar Macro Multi-Asset Portfolios (Forex + Indices + Energy + Crypto, ZERO Stocks!)
    {
        "id": "fxen_4pillar_core_d1",
        "origin": "nonstock_macro_4p",
        "is_multi_asset": True,
        "name": "4-Pillar Non-Stock Core D1 (USDJPY+USTEC+UKOIL+BTC)",
        "name_th": "พอร์ต 4 เสาหลักไร้หุ้น D1 (Forex + ดัชนี + น้ำมัน Brent + BTC)",
        "symbol": "MULTI",
        "timeframe": "D1",
        "style": "4-Pillar Non-Stock Macro",
        "source_ref": "Non-Stock 4-Pillar Lab (Clean CME 6J FX + Nasdaq Index + Brent Crude Energy + Bitcoin, Zero Single-Stock)",
        "allow_short": True,
        "use_yz": True,
        "use_inertia": True,
        "sl_atr": 3.2,
        "trail_atr": 3.6,
        "default_start": "2018-02-14",
        "sleeves": [
            {"id": "fx_usdjpy_rate_d1", "symbol": "USDJPY_CME", "mql5_symbol": "USDJPY", "tf": "D1", "sl_atr": 3.4, "label": "USDJPY D1 Rate-Cycle"},
            {"id": "pyr_dual_hyper_ustec_d1", "symbol": "USTEC", "tf": "D1", "sl_atr": 3.0, "label": "USTEC D1 Dual Hyper"},
            {"id": "en_ukoil_brk_d1", "symbol": "UKOIL", "tf": "D1", "sl_atr": 3.4, "label": "UKOIL D1 Brent 15/8"},
            {"id": "pyr_squeeze_igniter_btc_d1", "symbol": "BTCUSD", "tf": "D1", "sl_atr": 3.0, "label": "BTCUSD D1 Squeeze"},
        ],
        "params": {"k": 4, "vol_exp": 0.50, "lev_exp": 0.35},
        "summary_th": "พอร์ต 4 เสาหลักแบบไร้หุ้นรายตัว 100% ครบทั้ง 4 ตลาดมหภาค (Forex USDJPY + ดัชนี USTEC + พลังงาน UKOIL Brent + คริปโต BTCUSD) บนกราฟ D1 โดยใช้ข้อมูล CME 6J Futures แปลงกลับเป็น USDJPY แทน Yahoo Spot FX เพื่อตัดบั๊ก O==C ทิ้ง",
        "rules_th": "แบ่งเป้า Vol = TargetVol / sqrt(4) และ Lev Cap = MaxLev / 4^0.35 | 4 ขา D1: USDJPY (Rate-Cycle 12M-1M + 3M Asymmetric L/S, HMR 1:200) + USTEC (Dip-to-Breakout L/S, HMR 1:100) + UKOIL Brent (Donchian 15/8 + 2-Layer Add + Vol Clamp, HMR 1:50) + BTCUSD (4-Layer Squeeze Igniter, HMR 1:50)",
        "strengths_th": "ไร้ Single-Stock Bias และความเสี่ยง Earnings Gap 100% ทำกำไรสวนวิกฤตปี 2022 ได้เป็นบวก (+15.4% Balanced / +17.2% A70), สหสัมพันธ์ใกล้ศูนย์ (+0.014), Diversification Ratio 1.79x, Equity R² 0.928 และ Dynamic Blow-Up 0.00% ทุก Tier",
        "risks_th": "ต้องเปิด Market Watch ครบทั้ง 4 สัญลักษณ์ (USDJPY, USTEC, UKOIL, BTCUSD) บนโบรกเกอร์อื่นที่ไม่ได้ใช้ชื่อ UKOIL สามารถเปลี่ยน Input เป็น XBRUSD หรือ BRENT ได้ทันที และควรระวังช่วงน้ำมัน Brent กระโดดจากข่าว OPEC",
        "infographic_steps": [
            {"stage": "1. Forex", "title": "USDJPY D1 (6J)", "sub": "Rate-Cycle L/S (HMR 1:200)"},
            {"stage": "2. Index+Oil", "title": "USTEC + UKOIL", "sub": "Dip-Pyr + Brent 15/8 (100/50)"},
            {"stage": "3. Crypto", "title": "BTCUSD D1", "sub": "4-Layer Squeeze (HMR 1:50)"},
            {"stage": "4. Synergy", "title": "Corr +0.014 · 0 Stock", "sub": "Div 1.79x · 2022 +15.4%"},
        ],
    },
    {
        "id": "fxen_4pillar_mtf_h4",
        "origin": "nonstock_macro_4p",
        "is_multi_asset": True,
        "name": "4-Pillar Non-Stock MTF Crisis-Alpha (UJ+USTEC+UKOIL+BTC H4)",
        "name_th": "พอร์ต 4 เสาหลักไร้หุ้น MTF กันวิกฤต (FX + ดัชนี + Brent + BTC H4)",
        "symbol": "MULTI",
        "timeframe": "MULTI",
        "style": "4-Pillar MTF Crisis-Alpha",
        "source_ref": "Non-Stock 4-Pillar Lab (3x D1 Macro + Flagship All-Regime BTC H4, 2022 Crisis Alpha Leader)",
        "allow_short": True,
        "use_yz": True,
        "use_inertia": True,
        "sl_atr": 3.4,
        "trail_atr": 4.0,
        "default_start": "2018-02-14",
        "sleeves": [
            {"id": "fx_usdjpy_rate_d1", "symbol": "USDJPY_CME", "mql5_symbol": "USDJPY", "tf": "D1", "sl_atr": 3.4, "label": "USDJPY D1 Rate-Cycle"},
            {"id": "pyr_dual_hyper_ustec_d1", "symbol": "USTEC", "tf": "D1", "sl_atr": 3.0, "label": "USTEC D1 Dual Hyper"},
            {"id": "en_ukoil_brk_d1", "symbol": "UKOIL", "tf": "D1", "sl_atr": 3.4, "label": "UKOIL D1 Brent 15/8"},
            {"id": "pyr_housemoney_allregime_btc_h4", "symbol": "BTCUSD", "tf": "H4", "sl_atr": 3.5, "label": "BTCUSD H4 Flagship"},
        ],
        "params": {"k": 4, "vol_exp": 0.50, "lev_exp": 0.35},
        "summary_th": "ยกระดับพอร์ต 4 เสาหลักไร้หุ้นโดยเปลี่ยนขาคริปโตเป็นบอทแม่ทัพ BTCUSD H4 (All-Regime 4-Layer + House-Money) เพื่อตอบสนองไวต่อขาลงและสภาวะไซด์เวย์ ทำให้เป็นแชมป์ Crisis Alpha ปี 2022",
        "rules_th": "แบ่งเป้า Vol = TargetVol / 2.0 | ขา 1-3 (D1): USDJPY (Rate-Cycle 1:200) + USTEC (Dip-to-Breakout 1:100) + UKOIL (Brent 15/8 1:50) | ขา 4 (H4): BTCUSD H4 All-Regime Flagship (1:50) | ตรวจ New Bar แยก TF อัตโนมัติในไฟล์ EA เดียว",
        "strengths_th": "โดดเด่นที่สุดช่วงตลาดหมีปี 2022 (+38.4% Balanced / +97.7% A70), สหสัมพันธ์เฉลี่ยต่ำสุดเกือบศูนย์ (+0.003), Diversification Ratio 1.89x, MC P95 DD -44.7% (ต่ำกว่าไฟล์ Audit -47.5%), บวก 8/9 ปี และ 0.00% Blow-Up",
        "risks_th": "ขา BTCUSD H4 มีการเทรดถี่กว่า D1 และต้องโหลดประวัติแท่งเทียน BTCUSD H4 >= 800 แท่งพร้อมเช็ก Spread บนกราฟ H4 ก่อนส่งคำสั่ง",
        "infographic_steps": [
            {"stage": "1. FX+Idx", "title": "USDJPY + USTEC D1", "sub": "Rate-Cycle + Dip-Pyr"},
            {"stage": "2. Energy", "title": "UKOIL D1 Brent", "sub": "15/8 Donchian (HMR 1:50)"},
            {"stage": "3. MTF H4", "title": "BTCUSD H4 Flagship", "sub": "All-Regime + HouseMoney"},
            {"stage": "4. Crisis", "title": "2022 +38.4% · 8/9 Yr+", "sub": "Corr +0.003 · MC95 -44.7%"},
        ],
    },
    {
        "id": "fxen_4pillar_zerobtc_d1",
        "origin": "nonstock_macro_4p",
        "is_multi_asset": True,
        "name": "4-Pillar Non-Stock Zero-BTC D1 (USDJPY+USTEC+UKOIL+ETH)",
        "name_th": "พอร์ต 4 เสาหลักไร้หุ้นและไร้ BTC (Forex + ดัชนี + Brent + ETH)",
        "symbol": "MULTI",
        "timeframe": "D1",
        "style": "4-Pillar Zero-BTC Macro",
        "source_ref": "Non-Stock 4-Pillar Lab (Zero Single-Stock, Zero BTC, ETH Coil + Brent + FX + Nasdaq)",
        "allow_short": True,
        "use_yz": True,
        "use_inertia": True,
        "sl_atr": 3.4,
        "trail_atr": 4.0,
        "default_start": "2018-02-14",
        "sleeves": [
            {"id": "fx_usdjpy_rate_d1", "symbol": "USDJPY_CME", "mql5_symbol": "USDJPY", "tf": "D1", "sl_atr": 3.4, "label": "USDJPY D1 Rate-Cycle"},
            {"id": "pyr_dual_hyper_ustec_d1", "symbol": "USTEC", "tf": "D1", "sl_atr": 3.0, "label": "USTEC D1 Dual Hyper"},
            {"id": "en_ukoil_brk_d1", "symbol": "UKOIL", "tf": "D1", "sl_atr": 3.4, "label": "UKOIL D1 Brent 15/8"},
            {"id": "dna_eth_coil_d1", "symbol": "ETHUSD", "tf": "D1", "sl_atr": 3.6, "label": "ETHUSD D1 Coil Pyr"},
        ],
        "params": {"k": 4, "vol_exp": 0.50, "lev_exp": 0.35},
        "summary_th": "พิสูจน์ความทนทานของโครงสร้าง 4 เสาหลักแบบไร้ทั้งหุ้นรายตัวและ BTCUSD โดยแทนที่ขาคริปโตด้วย ETHUSD D1 (Volatility-Coil 4-Layer Pyramid) ช่วยรักษาระดับ MinEq สูงถึง 0.83x แม้บนโหมดสุดขีด Apex70",
        "rules_th": "แบ่งเป้า Vol = TargetVol / 2.0 | 4 ขา D1: USDJPY (Rate-Cycle 1:200) + USTEC (Dip-to-Breakout 1:100) + UKOIL (Brent 15/8 1:50) + ETHUSD (Vol-Coil 4L/3S 1:50) | ใช้ Global 3-Stage DD Brake ร่วมกัน",
        "strengths_th": "บวก 8/9 ปี ทั้ง Balanced และ Apex70, ปี 2022 ทำกำไรโดดเด่น (+32.8% Balanced / +97.7% A70), สหสัมพันธ์ใกล้ศูนย์ (+0.008), Div Ratio 1.83x, MinEq สูงถึง 0.83x บน Apex70 และไร้หุ้นรายตัว 100%",
        "risks_th": "ETHUSD มีความผันผวนสูงและ Spread 9 bps จึงเหมาะเป็นทางเลือกกระจายความเสี่ยงคู่กับพอร์ตหลัก BTCUSD หรือลดน้ำหนักหากต้องการ Volatility ต่ำมาก",
        "infographic_steps": [
            {"stage": "1. FX+Idx", "title": "USDJPY + USTEC D1", "sub": "Rate-Cycle + Dip-Pyr"},
            {"stage": "2. Energy", "title": "UKOIL D1 Brent", "sub": "15/8 Donchian (HMR 1:50)"},
            {"stage": "3. Alt-Cry", "title": "ETHUSD D1 Coil", "sub": "Zero-BTC 4L/3S (1:50)"},
            {"stage": "4. Armor", "title": "MinEq 0.83x · 8/9 Yr+", "sub": "2022 +32.8% · Corr +0.008"},
        ],
    },
    {
        "id": "fxen_5pillar_allweather_d1",
        "origin": "nonstock_macro_4p",
        "is_multi_asset": True,
        "name": "5-Pillar All-Weather Non-Stock D1 (UJ+USTEC+UKOIL+BTC+XAU)",
        "name_th": "พอร์ต 5 เสาหลัก All-Weather ไร้หุ้น D1 (FX+ดัชนี+Brent+BTC+ทองคำ)",
        "symbol": "MULTI",
        "timeframe": "D1",
        "style": "5-Pillar All-Weather D1",
        "source_ref": "Non-Stock 4-Pillar Lab (Flagship All-Weather: FX + Index + Energy + Crypto + Gold, Zero Single-Stock)",
        "allow_short": True,
        "use_yz": True,
        "use_inertia": True,
        "sl_atr": 3.2,
        "trail_atr": 3.6,
        "default_start": "2018-02-14",
        "sleeves": [
            {"id": "fx_usdjpy_rate_d1", "symbol": "USDJPY_CME", "mql5_symbol": "USDJPY", "tf": "D1", "sl_atr": 3.4, "label": "USDJPY D1 Rate-Cycle"},
            {"id": "pyr_dual_hyper_ustec_d1", "symbol": "USTEC", "tf": "D1", "sl_atr": 3.0, "label": "USTEC D1 Dual Hyper"},
            {"id": "en_ukoil_brk_d1", "symbol": "UKOIL", "tf": "D1", "sl_atr": 3.4, "label": "UKOIL D1 Brent 15/8"},
            {"id": "pyr_squeeze_igniter_btc_d1", "symbol": "BTCUSD", "tf": "D1", "sl_atr": 3.0, "label": "BTCUSD D1 Squeeze"},
            {"id": "xau_dual_tom_hyb", "symbol": "XAUUSD", "tf": "D1", "sl_atr": 3.0, "label": "XAUUSD D1 TOM Hybrid"},
        ],
        "params": {"k": 5, "vol_exp": 0.50, "lev_exp": 0.35},
        "summary_th": "เรือธงสาย All-Weather ไร้หุ้นรายตัว 100% ที่รวมครบ 5 เสาหลักมหภาคโลก (Forex + ดัชนีหุ้นสหรัฐฯ + น้ำมัน Brent + คริปโต + ทองคำ) บนกราฟ D1 ให้ผลตอบแทนและคุณภาพเชิงสถิติใกล้เคียงพอร์ตหุ้นรายตัวแต่ปลอด Single-Stock Bias โดยสิ้นเชิง",
        "rules_th": "แบ่งเป้า Vol = TargetVol / sqrt(5) และ Lev Cap = MaxLev / 5^0.35 | 5 ขา D1: USDJPY (1:200) + USTEC (1:100) + UKOIL (1:50) + BTCUSD (1:50) + XAUUSD TOM (1:100) | คุม Global 3-Stage DD Brake + Hard SL + Inertia 25%",
        "strengths_th": "โดดเด่นที่สุดในสายไร้หุ้น: Balanced CAGR 58.7% (DD -23.0%, SR 1.36, DSR 98.1%, R² 0.961, Div 1.99x, Corr +0.007, ปีบวก 8/9, 2022 +5.7%) และ Apex70 ทะลุ 195.6% CAGR (15,051.2x) โดย Dynamic Blow-Up 0.00%",
        "risks_th": "เป็น EA 5 สัญลักษณ์ ต้องเปิด Market Watch ครบทุกตัวบน Exness (USDJPY, USTEC, UKOIL, BTCUSD, XAUUSD) และเผื่อ Margin ช่วงวันศุกร์/ข่าวแรงที่ HMR ลด Leverage ชั่วคราว | หมายเหตุประวัติกราฟ: บน Exness MT5 ข้อมูล USTEC เริ่มราวปี 2020 และ UKOIL เริ่มราวปี 2021 ดังนั้นช่วงทับซ้อนครบ 5 ขาจริงคือ 2021-2026",
        "infographic_steps": [
            {"stage": "1. FX+Idx", "title": "USDJPY + USTEC", "sub": "Rate-Cycle + Dip-Pyr"},
            {"stage": "2. Energy", "title": "UKOIL Brent D1", "sub": "15/8 Donchian (1:50)"},
            {"stage": "3. Cry+Au", "title": "BTC + XAU TOM D1", "sub": "Squeeze + Gold Hedge"},
            {"stage": "4. Flagship", "title": "Div 1.99x · DSR 98.1%", "sub": "R2 0.961 · 0 Stock Bias"},
        ],
    },
    {
        "id": "fxen_5pillar_mtf_h4",
        "origin": "nonstock_macro_4p",
        "is_multi_asset": True,
        "name": "5-Pillar All-Green Non-Stock MTF (UJ+USTEC+UKOIL+BTC+XAU H4)",
        "name_th": "พอร์ต 5 เสาหลัก MTF ปีบวกครบ 7/7 ปี (FX+ดัชนี+Brent+BTC+XAU H4)",
        "symbol": "MULTI",
        "timeframe": "MULTI",
        "style": "5-Pillar MTF All-Green",
        "source_ref": "Non-Stock 4-Pillar Lab (4x D1 Macro + XAUUSD H4 Fractal Pullback, 7/7 Green Years Bal & A70)",
        "allow_short": True,
        "use_yz": True,
        "use_inertia": True,
        "sl_atr": 3.4,
        "trail_atr": 3.8,
        "default_start": "2020-09-01",
        "sleeves": [
            {"id": "fx_usdjpy_rate_d1", "symbol": "USDJPY_CME", "mql5_symbol": "USDJPY", "tf": "D1", "sl_atr": 3.4, "label": "USDJPY D1 Rate-Cycle"},
            {"id": "pyr_dual_hyper_ustec_d1", "symbol": "USTEC", "tf": "D1", "sl_atr": 3.0, "label": "USTEC D1 Dual Hyper"},
            {"id": "en_ukoil_brk_d1", "symbol": "UKOIL", "tf": "D1", "sl_atr": 3.4, "label": "UKOIL D1 Brent 15/8"},
            {"id": "pyr_squeeze_igniter_btc_d1", "symbol": "BTCUSD", "tf": "D1", "sl_atr": 3.0, "label": "BTCUSD D1 Squeeze"},
            {"id": "pyr_fractal_dip_xau_h4", "symbol": "XAUUSD", "tf": "H4", "sl_atr": 3.8, "label": "XAUUSD H4 Fractal Dip"},
        ],
        "params": {"k": 5, "vol_exp": 0.50, "lev_exp": 0.35},
        "summary_th": "อัปเกรดขาทองคำของพอร์ต 5 เสาหลักเป็น XAUUSD H4 (Fractal Pullback Pyramid) เพื่อดึงความสม่ำเสมอขึ้นไปทำปีบวกครบ 7/7 ปี (100% Winning Years) ทั้งบน Balanced และ Apex70 พร้อม MC P95 DD ต่ำที่สุด",
        "rules_th": "แบ่งเป้า Vol = TargetVol / sqrt(5) | 4 ขา D1 (USDJPY 1:200, USTEC 1:100, UKOIL 1:50, BTCUSD 1:50) + 1 ขา H4 (XAUUSD H4 Fractal Dip 1:100) | คุม DD รวมจาก HWM เดียวกัน",
        "strengths_th": "ทำปีบวกครบ 7/7 ปี (2020-2026) ทั้ง Balanced และ Apex70, MC P95 DD -42.8% (ต่ำกว่าไฟล์ Audit -47.5%), MaxDD เพียง -21.7% (Balanced), Div Ratio 1.99x, Corr +0.016, 2022 +13.1% และ 0.00% Blow-Up",
        "risks_th": "ข้อมูล PAXGUSDT H4 เริ่มต้น 2020-09-01 (6.3 ปี) และต้องเปิดประวัติ XAUUSD H4 >= 800 แท่งใน MT5 ก่อนใช้งานจริง",
        "infographic_steps": [
            {"stage": "1. FX+Idx", "title": "USDJPY + USTEC D1", "sub": "Rate-Cycle + Dip-Pyr"},
            {"stage": "2. Energy", "title": "UKOIL Brent D1", "sub": "15/8 Donchian (1:50)"},
            {"stage": "3. Cry+Au", "title": "BTC D1 + XAU H4", "sub": "Squeeze + Fractal Dip"},
            {"stage": "4. Green", "title": "7/7 Yr+ · MC95 -42.8%", "sub": "Div 1.99x · 2022 +13.1%"},
        ],
    },
    # 6 Omni Multi-Engine Swap-Free Hybrids (Trend + Mean Reversion + Squeeze + Bear Crash Short, 100% Exness Swap-Free)
    {
        "id": "omni_5pillar_v2_d1",
        "origin": "omni_swapfree_hyb",
        "is_multi_asset": True,
        "name": "Omni 5-Pillar V2 Swap-Free D1 (Risk-Balanced Multi-Engine)",
        "name_th": "เรือธง Omni 5 เสาหลัก V2 ปลอดสวอป (Trend+MR+Squeeze ปรับสมดุล Risk)",
        "symbol": "MULTI",
        "timeframe": "D1",
        "style": "Omni 5-Pillar V2 Hybrid",
        "source_ref": "Omni Swap-Free Lab (Direct V2 Upgrade of MT5-Audited fxen_5pillar_allweather_d1, Alpha-Weighted risk_wt)",
        "allow_short": True,
        "use_yz": True,
        "use_inertia": True,
        "sl_atr": 3.2,
        "trail_atr": 3.6,
        "default_start": "2018-02-14",
        "sleeves": [
            {"id": "omni_btc_hybrid_d1", "symbol": "BTCUSD", "tf": "D1", "sl_atr": 3.0, "risk_wt": 1.15, "label": "BTCUSD D1 Omni Hybrid"},
            {"id": "xau_dual_tom_hyb", "symbol": "XAUUSD", "tf": "D1", "sl_atr": 3.0, "risk_wt": 1.00, "label": "XAUUSD D1 TOM Hybrid"},
            {"id": "omni_ustec_hybrid_d1", "symbol": "USTEC", "tf": "D1", "sl_atr": 3.0, "risk_wt": 0.95, "label": "USTEC D1 Omni Hybrid"},
            {"id": "fx_usdjpy_rate_d1", "symbol": "USDJPY_CME", "mql5_symbol": "USDJPY", "tf": "D1", "sl_atr": 3.4, "risk_wt": 0.50, "label": "USDJPY D1 Rate-Cycle"},
            {"id": "en_ukoil_brk_d1", "symbol": "UKOIL", "tf": "D1", "sl_atr": 3.4, "risk_wt": 0.50, "label": "UKOIL D1 Brent 15/8"},
        ],
        "params": {"k": 5, "alpha_weighted": True},
        "summary_th": "อัปเกรดตรงรุ่นของ fxen_5pillar_allweather_d1 ที่คุณนำไปรันจริงบน Exness MT5 ($1,000 -> $24.6M, R2 0.983): แก้จุดอ่อน USTEC กินความเสี่ยง 52.4% ด้วย Alpha-Weighted Variance Budgeting (g_slvWt) พร้อมหลอมรวม Trend Following + Mean Reversion + Squeeze + Bear Short ในขา BTC และ USTEC บนสินทรัพย์ปลอดสวอป 100%",
        "rules_th": "จัดงบความผันผวนด้วย wt / sqrt(sum(wt^2)): BTC Omni (1.15, 1:50) + XAU TOM (1.00, 1:100) + USTEC Omni (0.95, 1:100) + USDJPY Rate (0.50, 1:200) + UKOIL Brent (0.50, 1:50) | ทุกขาปลอดสวอป Exness 100% ไร้หุ้นรายตัว",
        "strengths_th": "ยกระดับทั้งผลตอบแทนและ Drawdown เหนือ V1: Balanced CAGR 63.4%, MaxDD ลดเหลือ -20.1% (จาก -23.0%), Sharpe 1.46 (OOS 1.46), DSR 99.4%, MC95 -42.5%, ปีบวก 8/9 (2022 +6.0%) และ Apex70 216.6% (27,695x, DD -51.9%, Calmar 4.18, Blow-Up 0.00%)",
        "risks_th": "รันบนกราฟ D1 5 สัญลักษณ์ ต้องเปิด Market Watch ครบทั้ง 5 ตัว (BTCUSD, XAUUSD, USTEC, USDJPY, UKOIL) และตรวจสอบสถานะ Qualified Extended Swap-Free ในบัญชี Exness | หมายเหตุประวัติกราฟ: บน Exness MT5 ข้อมูล USTEC เริ่มราวปี 2020 และ UKOIL เริ่มราวปี 2021 ดังนั้นช่วงทับซ้อนครบ 5 ขาจริงคือ 2021-2026",
        "infographic_steps": [
            {"stage": "1. Core Hyb", "title": "BTC + USTEC Omni", "sub": "Trend + MR + Squeeze + Bear"},
            {"stage": "2. Metal", "title": "XAUUSD TOM D1", "sub": "Dual Mom + Turn-of-Month"},
            {"stage": "3. Satellite", "title": "USDJPY + UKOIL", "sub": "wt=0.50 Crisis Hedge"},
            {"stage": "4. V2 Edge", "title": "DD -20.1% · SR 1.46", "sub": "A70 216.6% / Cal 4.18"},
        ],
    },
    {
        "id": "omni_7eng_h2h4d1_mtf",
        "origin": "omni_swapfree_hyb",
        "is_multi_asset": True,
        "name": "Omni 7-Engine 3-TF Swap-Free (H2+H4+D1 Trend+MR+Breakout)",
        "name_th": "พอร์ต Omni 7 เครื่องยนต์ 3 Timeframe (H2+H4+D1 ครบ Trend+MR ปลอดสวอป)",
        "symbol": "MULTI",
        "timeframe": "MULTI",
        "style": "Omni 3-TF Multi-Engine",
        "source_ref": "Omni Swap-Free Lab (BTC D1+H4, XAU H4+H2 Keltner MR, USTEC Omni, FX+Brent, 5/5 All-Green)",
        "allow_short": True,
        "use_yz": True,
        "use_inertia": True,
        "sl_atr": 3.4,
        "trail_atr": 3.8,
        "default_start": "2022-01-01",
        "sleeves": [
            {"id": "omni_btc_hybrid_d1", "symbol": "BTCUSD", "tf": "D1", "sl_atr": 3.0, "risk_wt": 1.05, "label": "BTCUSD D1 Omni Hybrid"},
            {"id": "pyr_housemoney_allregime_btc_h4", "symbol": "BTCUSD", "tf": "H4", "sl_atr": 3.5, "risk_wt": 0.80, "label": "BTCUSD H4 Flagship"},
            {"id": "pyr_fractal_dip_xau_h4", "symbol": "XAUUSD", "tf": "H4", "sl_atr": 3.8, "risk_wt": 1.10, "label": "XAUUSD H4 Fractal Dip"},
            {"id": "ar_keltner_chop_xau_h2", "symbol": "XAUUSD", "tf": "H2", "sl_atr": 3.6, "risk_wt": 0.80, "label": "XAUUSD H2 Keltner MR"},
            {"id": "omni_ustec_hybrid_d1", "symbol": "USTEC", "tf": "D1", "sl_atr": 3.0, "risk_wt": 0.95, "label": "USTEC D1 Omni Hybrid"},
            {"id": "fx_usdjpy_rate_d1", "symbol": "USDJPY_CME", "mql5_symbol": "USDJPY", "tf": "D1", "sl_atr": 3.4, "risk_wt": 0.45, "label": "USDJPY D1 Rate-Cycle"},
            {"id": "en_ukoil_brk_d1", "symbol": "UKOIL", "tf": "D1", "sl_atr": 3.4, "risk_wt": 0.45, "label": "UKOIL D1 Brent 15/8"},
        ],
        "params": {"k": 7, "alpha_weighted": True},
        "summary_th": "สถาปัตยกรรม 3 Timeframe (H2+H4+D1) ที่ตรงโจทย์ที่สุด: ในบอท Master EA 1 ไฟล์เดียวรวมครบทั้ง Trend Following, Keltner Chop Mean-Reversion (ทองคำ H2), Dip-Reclaim MR, All-Regime 4-Layer H4 และ Crisis Breakout บนสินทรัพย์ Exness ปลอดสวอป 100%",
        "rules_th": "7 ขาถ่วงน้ำหนักด้วย g_slvWt: BTC D1 Omni (1.05) + BTC H4 Flagship (0.80) + XAU H4 Fractal (1.10) + XAU H2 Keltner MR (0.80) + USTEC D1 Omni (0.95) + USDJPY D1 (0.45) + UKOIL D1 (0.45) | ตรวจ New Bar แยก H2/H4/D1 อัตโนมัติ",
        "strengths_th": "ความนิ่งและ Crisis Alpha ระดับสุดยอด: ปีบวกครบ 5/5 ปี (2022-2026) ทุก Tier, ปี 2022 บวกแรง +18.8% (Bal) / +35.4% (A70), MaxDD -20.8% (Bal) / -52.8% (A70), MC95 -39.2% (ต่ำกว่าไฟล์ Audit BTC+XAU -47.5%!), MinEq 0.90x และ A70 231.3% (397.3x, Calmar 4.38)",
        "risks_th": "ข้อมูล PAXGUSDT H2 เริ่มต้นปี 2022 (5 ปี) จึงควรทดสอบ Forward Test บนบัญชี Demo ควบคู่กับพอร์ตประวัติยาว 9 ปีอย่าง omni_5pillar_v2_d1 หรือ omni_7eng_mtf_2018",
        "infographic_steps": [
            {"stage": "1. H2 MR", "title": "XAUUSD H2 Keltner", "sub": "CHOP>=46 & ADX<=30 MR"},
            {"stage": "2. H4 Core", "title": "BTC + XAU H4", "sub": "All-Regime + Fractal Dip"},
            {"stage": "3. D1 Macro", "title": "BTC+USTEC+UJ+Oil", "sub": "Omni Hybrid + Hedge"},
            {"stage": "4. Armor", "title": "5/5 Yr+ · MC95 -39.2%", "sub": "MinEq 0.90x · 2022 +19%/+35%"},
        ],
    },
    {
        "id": "omni_7eng_mtf_2018",
        "origin": "omni_swapfree_hyb",
        "is_multi_asset": True,
        "name": "Omni 7-Engine Full-9Y Swap-Free (BTC D1+H4+ETH+XAU+USTEC+UJ+Oil)",
        "name_th": "พอร์ต Omni 7 เครื่องยนต์ 9 ปีเต็ม (บวก 9/9 ปี ปลอดสวอป 2018-2026)",
        "symbol": "MULTI",
        "timeframe": "MULTI",
        "style": "Omni 9Y All-Green Hybrid",
        "source_ref": "Omni Swap-Free Lab (Full 2018+ Exness Parity, 9/9 Green Years Bal & Hyper, Zero Stocks)",
        "allow_short": True,
        "use_yz": True,
        "use_inertia": True,
        "sl_atr": 3.4,
        "trail_atr": 3.8,
        "default_start": "2018-02-14",
        "sleeves": [
            {"id": "omni_btc_hybrid_d1", "symbol": "BTCUSD", "tf": "D1", "sl_atr": 3.0, "risk_wt": 1.05, "label": "BTCUSD D1 Omni Hybrid"},
            {"id": "pyr_housemoney_allregime_btc_h4", "symbol": "BTCUSD", "tf": "H4", "sl_atr": 3.5, "risk_wt": 0.85, "label": "BTCUSD H4 Flagship"},
            {"id": "omni_eth_hybrid_d1", "symbol": "ETHUSD", "tf": "D1", "sl_atr": 3.6, "risk_wt": 0.75, "label": "ETHUSD D1 Omni Hybrid"},
            {"id": "xau_dual_tom_hyb", "symbol": "XAUUSD", "tf": "D1", "sl_atr": 3.0, "risk_wt": 1.00, "label": "XAUUSD D1 TOM Hybrid"},
            {"id": "omni_ustec_hybrid_d1", "symbol": "USTEC", "tf": "D1", "sl_atr": 3.0, "risk_wt": 0.95, "label": "USTEC D1 Omni Hybrid"},
            {"id": "fx_usdjpy_rate_d1", "symbol": "USDJPY_CME", "mql5_symbol": "USDJPY", "tf": "D1", "sl_atr": 3.4, "risk_wt": 0.45, "label": "USDJPY D1 Rate-Cycle"},
            {"id": "en_ukoil_brk_d1", "symbol": "UKOIL", "tf": "D1", "sl_atr": 3.4, "risk_wt": 0.45, "label": "UKOIL D1 Brent 15/8"},
        ],
        "params": {"k": 7, "alpha_weighted": True},
        "summary_th": "เวอร์ชันประวัติยาว 9 ปีเต็ม (2018-2026) ที่รวม Trend + Mean Reversion + Squeeze + All-Regime H4 + ETHUSD + ทองคำ TOM + FX + Brent ไว้ในบอทไฟล์เดียว เพื่อสร้างปีบวกครบ 9/9 ปีเหมือนไฟล์ Audit BTC+XAU แต่ปลอดหุ้นรายตัวและฟรี Swap ทุกขา",
        "rules_th": "7 ขาถ่วงน้ำหนักด้วย g_slvWt: BTC D1 Omni (1.05) + BTC H4 Flagship (0.85) + ETH D1 Omni (0.75) + XAU TOM (1.00) + USTEC D1 Omni (0.95) + USDJPY D1 (0.45) + UKOIL D1 (0.45) | Shadow HMR 50/100/200",
        "strengths_th": "บวกครบ 9/9 ปี (2018-2026) ทั้ง Balanced และ Apex70 (8/9 ปีบน Hyper), ปี 2022 บวกทุก Tier (+5.5% Bal / +6.1% Hyper / +9.4% A70), Balanced CAGR 62.8% (75.5x, DSR 94.8%) และ Apex70 173.7% (7,605x, Blow-Up 0.00%)",
        "risks_th": "มีขาคริปโต 3 เครื่องยนต์ (BTC D1, BTC H4, ETH D1) จึงต้องยอมรับ Drawdown ที่ลึกกว่า V2 เล็กน้อยในช่วงคริปโตลงแรงพร้อมกัน และต้องเปิด Market Watch ครบ 6 สัญลักษณ์ | หมายเหตุประวัติกราฟ: บน Exness MT5 ข้อมูล USTEC เริ่มราวปี 2020 และ UKOIL เริ่มราวปี 2021 ดังนั้นช่วงทับซ้อนครบทุกขาจริงคือ 2021-2026",
        "infographic_steps": [
            {"stage": "1. Cry 3x", "title": "BTC D1+H4 & ETH", "sub": "Omni + All-Regime H4"},
            {"stage": "2. Metal+Idx", "title": "XAU TOM + USTEC", "sub": "Gold Flow + Dip/Bear Hyb"},
            {"stage": "3. Macro 2x", "title": "USDJPY + UKOIL", "sub": "wt=0.45 Crisis Offset"},
            {"stage": "4. Parity", "title": "9/9 Green Years", "sub": "2018-2026 · 0% Blow-Up"},
        ],
    },
    {
        "id": "omni_btc_hybrid_d1",
        "origin": "omni_swapfree_hyb",
        "name": "BTCUSD D1 Omni 3-Engine Hybrid (Trend + Hull Squeeze + MR)",
        "name_th": "บิทคอยน์ BTCUSD D1 รวม 3 เครื่องยนต์ (Trend + Hull Squeeze + MR)",
        "symbol": "BTCUSD",
        "timeframe": "D1",
        "style": "Single-Asset Multi-Engine",
        "source_ref": "Omni Swap-Free Lab (Squeeze Igniter 4L + Hull Vol-Squeeze + SMA200 Regime-Gated MR)",
        "allow_short": True,
        "use_yz": True,
        "use_inertia": True,
        "sl_atr": 3.0,
        "trail_atr": 3.4,
        "params": {"w_trend": 0.65, "w_hma": 0.45, "w_mr": 0.45},
        "summary_th": "ตัวอย่างชัดเจนของแนวคิด Multi-Engine ในสัญลักษณ์เดียว: รวมเครื่องยนต์ตามเทรนด์ 4 ชั้น + Hull Volatility-Squeeze L/S + Mean-Reversion ย่อซื้อ/เด้งชอร์ตแบบกรองเทรนด์ใหญ่ SMA200 ทำให้เก็บกำไรได้ครบทั้งคลื่นยาวและจังหวะเหวี่ยงกลับ",
        "rules_th": "w = 0.65 * SqueezeIgniter4L + 0.45 * HullSqueeze34/89 + 0.45 * MR | โดย MR = +0.85 เมื่อ >SMA200 & (IBS<0.18 หรือ RSI2<12) และ -0.75 เมื่อ <SMA200 & (IBS>0.82 หรือ RSI2>88) | Clamp [-2.80, +3.60], HMR 1:50",
        "strengths_th": "เหนือกว่าบอท BTC D1 เดี่ยวทุกตัวในคลัง: Balanced CAGR 52.9%, MaxDD -24.9%, Sharpe 1.36 (IS 1.72, OOS 1.05, 2xCost 1.31), PF 4.54, WR 47.4% และ 0.00% Blow-Up",
        "risks_th": "เป็นสินทรัพย์เดียว (BTCUSD) หากใช้เดี่ยวๆ ช่วงคริปโตไซด์เวย์ยาวจะมี Drawdown สูงกว่าพอร์ตผสมทองคำและดัชนี",
        "infographic_steps": [
            {"stage": "1. Trend", "title": "Squeeze Igniter 4L", "sub": "Weight 0.65x Super-Cycle"},
            {"stage": "2. Squeeze", "title": "Hull 34/89 YZ", "sub": "Weight 0.45x Vol-Coil"},
            {"stage": "3. MR Gate", "title": "SMA200 IBS/RSI2", "sub": "Weight 0.45x Dip & Fade"},
            {"stage": "4. Armor", "title": "PF 4.54 · SR 1.36", "sub": "HMR 1:50 · 0% Blow-Up"},
        ],
    },
    {
        "id": "omni_ustec_hybrid_d1",
        "origin": "omni_swapfree_hyb",
        "name": "USTEC D1 Normalized Multi-Engine (Trend + Connors MR + Bear Short)",
        "name_th": "แนสแด็ก USTEC D1 ปรับสมดุล Risk (Trend + Connors MR + Bear Short)",
        "symbol": "USTEC",
        "timeframe": "D1",
        "style": "Single-Asset Multi-Engine",
        "source_ref": "Omni Swap-Free Lab (Normalized Dual-Hyper + Connors IBS/RSI2 MR + Bear Crash Booster)",
        "allow_short": True,
        "use_yz": True,
        "use_inertia": True,
        "sl_atr": 3.0,
        "trail_atr": 3.0,
        "params": {"w_trend": 0.48, "w_mr": 0.55},
        "summary_th": "สร้างขึ้นเพื่อแก้ปัญหา USTEC กินส่วนแบ่งความเสี่ยง 52.4% ในผล MT5 จริงของ V1: ลดขนาดสัญญาณดิบลงให้อยู่ในกรอบ [-2.20, +2.40], เสริม Connors IBS/RSI2 Mean Reversion และติด Bear Crash Short Booster ช่วงหลุด SMA200",
        "rules_th": "base = 0.48 * DualHyper4L + 0.55 * ConnorsIBS_CRSI2 | เมื่อหลุดใต้ SMA200 & EMA10<EMA30 & ROC21<0 เสริมชอร์ต -1.75 เมื่อเด้งโอเวอร์บอต (IBS>0.72/RSI2>78) หรือ -1.25 เมื่อลงต่อเนื่อง | HMR 1:100",
        "strengths_th": "Sharpe พุ่งขึ้นเหนือ pyr_dual_hyper_ustec_d1 (0.82 -> 0.88), OOS Sharpe แกร่งถึง 1.28, MaxDD ลดลง (-28.9% -> -24.8%), 2xCost 0.81, PF 2.80 และ WR 46.6%",
        "risks_th": "มีความเสี่ยง Overnight Gap ของตลาดหุ้นสหรัฐฯ จึงควบคุมด้วย Yang-Zhang Vol และ Shadow HMR 1:100",
        "infographic_steps": [
            {"stage": "1. Trend", "title": "Dual-Hyper 0.48x", "sub": "ลดสัญญาณไม่ให้กิน Risk พอร์ต"},
            {"stage": "2. MR", "title": "Connors IBS 0.55x", "sub": "ช้อนย่อเหนือ SMA200"},
            {"stage": "3. Bear", "title": "Crash Short Booster", "sub": "ชอร์ต -1.25/-1.75 ใต้ SMA200"},
            {"stage": "4. Result", "title": "OOS SR 1.28 · DD -24.8%", "sub": "PF 2.80 · HMR 1:100"},
        ],
    },
    {
        "id": "omni_eth_hybrid_d1",
        "origin": "omni_swapfree_hyb",
        "name": "ETHUSD D1 Omni 3-Engine Hybrid (Vol-Coil + Hull Squeeze + MR)",
        "name_th": "อีเธอเรียม ETHUSD D1 รวม 3 เครื่องยนต์ (Vol-Coil + Hull Squeeze + MR)",
        "symbol": "ETHUSD",
        "timeframe": "D1",
        "style": "Single-Asset Multi-Engine",
        "source_ref": "Omni Swap-Free Lab (ETH Coil 4L + Hull Vol-Squeeze + SMA200 Regime-Gated MR)",
        "allow_short": True,
        "use_yz": True,
        "use_inertia": True,
        "sl_atr": 3.6,
        "trail_atr": 4.2,
        "params": {"w_coil": 0.65, "w_hma": 0.40, "w_mr": 0.40},
        "summary_th": "ยกระดับ dna_eth_coil_d1 ด้วยโครงสร้าง Multi-Engine แบบเดียวกับ BTC Omni: รวม Vol-Coil Breakout 4 ชั้น + Hull Squeeze + Mean-Reversion Dip/Fade กรองด้วย SMA200 บน ETHUSD D1 ปลอดสวอป 100%",
        "rules_th": "w = 0.65 * EthCoil4L + 0.40 * HullSqueeze34/89 + 0.40 * MR | โดย MR = +0.75 เมื่อ >SMA200 & (IBS<0.18 หรือ RSI2<12) และ -0.75 เมื่อ <SMA200 & (IBS>0.82 หรือ RSI2>88) | Clamp [-2.60, +3.40], HMR 1:50",
        "strengths_th": "ปรับปรุงเหนือ dna_eth_coil_d1 ชัดเจนบน Balanced: CAGR 17.7% -> 18.6%, Sharpe 0.73 -> 0.77, OOS 0.74 -> 0.80, MaxDD -26.4% -> -25.9%, ปี 2022 +14.7%, จำนวนไม้ 42 -> 151 และ Apex70 37.3% CAGR (19.6x, DD -55.5%, Blow-Up 0.00%)",
        "risks_th": "ความผันผวนของ ETHUSD สูงและ Spread 9 bps จึงเหมาะใช้คู่กับ BTC/Gold/Index ในพอร์ต Multi-Asset มากกว่าทุ่มทั้งพอร์ต",
        "infographic_steps": [
            {"stage": "1. Coil", "title": "ETH Coil 4L (0.65x)", "sub": "ระเบิดกรอบ YZ10/YZ60"},
            {"stage": "2. Squeeze", "title": "Hull 34/89 (0.40x)", "sub": "จับเทรนด์กลาง-ยาว L/S"},
            {"stage": "3. MR Gate", "title": "SMA200 MR (0.40x)", "sub": "Dip-Buy & Bear Dead-Cat"},
            {"stage": "4. Armor", "title": "A70 19.6x · OOS 0.80", "sub": "151 ไม้ · HMR 1:50"},
        ],
    },
    # 7 Swap-Free Apex-DNA Strategies (3 Multi-Asset Flagships + 4 Standalone Apex Bots, Zero Stocks)
    {
        "id": "apex_ma_global6_d1",
        "origin": "apex_swapfree_dna",
        "is_multi_asset": True,
        "name": "Apex-DNA Global 6-Asset Swap-Free D1 (BTC+BNB+XAUAUD+USTEC+UKOIL+USDJPY)",
        "name_th": "เรือธง Apex-DNA 6 สินทรัพย์ทั่วโลก D1 ปลอดสวอป (ไร้หุ้น 9/9 ปีบวก)",
        "symbol": "MULTI",
        "timeframe": "D1",
        "style": "Apex-DNA 6-Asset Macro",
        "source_ref": "Apex-DNA Swap-Free Lab (Reverse-Engineered ApexPenta/Quad Fixes, CME Ratio XAUAUD & USDJPY, 0 Stocks)",
        "allow_short": True,
        "use_yz": True,
        "use_inertia": True,
        "sl_atr": 3.4,
        "trail_atr": 3.8,
        "default_start": "2018-02-14",
        "sleeves": [
            {"id": "omni_btc_hybrid_d1", "symbol": "BTCUSD", "tf": "D1", "sl_atr": 3.0, "risk_wt": 1.05, "label": "BTCUSD D1 Omni Hybrid"},
            {"id": "apex_bnb_d1_ens", "symbol": "BNBUSD", "tf": "D1", "sl_atr": 3.4, "risk_wt": 0.70, "label": "BNBUSD D1 Donchian+Hull"},
            {"id": "xau_dual_tom_hyb", "symbol": "XAUAUD_CME", "mql5_symbol": "XAUAUD", "tf": "D1", "sl_atr": 3.0, "risk_wt": 1.15, "label": "XAUAUD D1 TOM Hybrid"},
            {"id": "omni_ustec_hybrid_d1", "symbol": "USTEC", "tf": "D1", "sl_atr": 3.0, "risk_wt": 0.95, "label": "USTEC D1 Omni Hybrid"},
            {"id": "apex_ukoil_d1", "symbol": "UKOIL", "tf": "D1", "sl_atr": 3.4, "risk_wt": 0.55, "label": "UKOIL D1 Donchian+PB"},
            {"id": "fx_usdjpy_rate_d1", "symbol": "USDJPY_CME", "mql5_symbol": "USDJPY", "tf": "D1", "sl_atr": 3.4, "risk_wt": 0.50, "label": "USDJPY D1 Rate-Cycle"},
        ],
        "params": {"k": 6, "alpha_weighted": True},
        "summary_th": "ยกระดับ Benchmark XAUUSD+BTCUSD โดยแทนที่ความกระจุกตัว 2 สินทรัพย์เป็น 6 สินทรัพย์ไร้หุ้นที่ปลอดสวอป Exness 100%: เสริม BNBUSD Multi-Horizon Donchian, ทองคำเทียบดอลลาร์ออสเตรเลีย XAUAUD (CME Ratio ไร้อาการ O==C), UKOIL Pullback และ USDJPY Rate-Cycle เพื่อกด MC95 ลงต่ำกว่า -45% และเก็บกำไรครบทุกปีวิกฤต",
        "rules_th": "จัดงบความผันผวนด้วย g_slvWt: BTC Omni (1.05, 1:50) + BNB Ens (0.70, 1:50) + XAUAUD TOM (1.15, 1:100) + USTEC Omni (0.95, 1:100) + UKOIL Hyb (0.55, 1:50) + USDJPY Rate (0.50, 1:200) | ไร้หุ้นรายตัว 100%",
        "strengths_th": "Balanced CAGR 71.9% (122.8x), MaxDD -23.3%, MC95 -43.0% (ต่ำกว่า Benchmark -51.15%), Sharpe 1.50 (OOS 1.45, 2xCost 1.41), DSR 99.5%, Payoff 4.22, Div 1.91x, ปีบวก 9/9 ปีเต็ม (10/10 รวม 2027, 2021 +54.6%, 2022 +17.6%) และ Apex70 259.5% (86,145.3x, Blow-Up 0.00%)",
        "risks_th": "ใช้กราฟ D1 6 สัญลักษณ์ (เปิด Market Watch ครบ BTCUSD, BNBUSD, XAUAUD, USTEC, UKOIL, USDJPY และเช็กสิทธิ์ Extended Swap-Free) | หมายเหตุประวัติ Exness MT5: ข้อมูล USTEC เริ่มราวปี 2020 และ UKOIL เริ่มราวปี 2021 จึงไม่มีหุ้นรายตัวแต่ช่วงทับซ้อนครบ 6 ขาจริงคือ 2021-2026 | กราฟ XAUAUD/USDJPY ในแล็บสร้างจาก CME Futures Ratio",
        "infographic_steps": [
            {"stage": "1. Cry 2x", "title": "BTC + BNB D1", "sub": "Omni 3-Eng + Donchian Ens"},
            {"stage": "2. Metal+Idx", "title": "XAUAUD + USTEC", "sub": "CME GC/6A TOM + Hyb"},
            {"stage": "3. Macro 2x", "title": "UKOIL + USDJPY", "sub": "Pullback + Rate-Cycle"},
            {"stage": "4. Apex DNA", "title": "9/9 Yr+ · MC95 -43%", "sub": "Bal 71.9% · A70 259.5%"},
        ],
    },
    {
        "id": "apex_ma_quad6_mtf18",
        "origin": "apex_swapfree_dna",
        "is_multi_asset": True,
        "name": "Apex-DNA Quad 6-Asset MTF Swap-Free (H2+H4+D1 Positive Skew)",
        "name_th": "พอร์ต Apex-DNA 6 สินทรัพย์ 3 Timeframe (H2+H4+D1 Skew บวกสูง)",
        "symbol": "MULTI",
        "timeframe": "MULTI",
        "style": "Apex-DNA 3-TF Positive Skew",
        "source_ref": "Apex-DNA Swap-Free Lab (BTC H2 Quad + ETH H4 Quad + XAUAUD + USTEC + UKOIL + USDJPY, 0 Stocks)",
        "allow_short": True,
        "use_yz": True,
        "use_inertia": True,
        "sl_atr": 3.4,
        "trail_atr": 3.8,
        "default_start": "2018-02-14",
        "sleeves": [
            {"id": "apex_btc_h2_quad", "symbol": "BTCUSD", "tf": "H2", "sl_atr": 3.5, "risk_wt": 1.10, "label": "BTCUSD H2 ApexQuad"},
            {"id": "apex_eth_h4_quad", "symbol": "ETHUSD", "tf": "H4", "sl_atr": 3.6, "risk_wt": 0.75, "label": "ETHUSD H4 ApexQuad"},
            {"id": "xau_dual_tom_hyb", "symbol": "XAUAUD_CME", "mql5_symbol": "XAUAUD", "tf": "D1", "sl_atr": 3.0, "risk_wt": 1.15, "label": "XAUAUD D1 TOM Hybrid"},
            {"id": "omni_ustec_hybrid_d1", "symbol": "USTEC", "tf": "D1", "sl_atr": 3.0, "risk_wt": 0.95, "label": "USTEC D1 Omni Hybrid"},
            {"id": "apex_ukoil_d1", "symbol": "UKOIL", "tf": "D1", "sl_atr": 3.4, "risk_wt": 0.55, "label": "UKOIL D1 Donchian+PB"},
            {"id": "fx_usdjpy_rate_d1", "symbol": "USDJPY_CME", "mql5_symbol": "USDJPY", "tf": "D1", "sl_atr": 3.4, "risk_wt": 0.50, "label": "USDJPY D1 Rate-Cycle"},
        ],
        "params": {"k": 6, "alpha_weighted": True},
        "summary_th": "นำ DNA ของ AlphaVault_BTCUSD_ApexQuad_v2 มาพอร์ตเป็น 2 ไทม์เฟรมเร็ว (BTCUSD H2 + ETHUSD H4) พร้อมอุดช่องโหว่ Squeeze Lookahead, CHOP Filter และ Spread Cap แล้วประกบกับ 4 เสาหลักมหภาคไร้หุ้น เพื่อให้ได้ Daily Skew เป็นบวกจัดและ Crisis Correlation ติดลบหนักในทุก Tier",
        "rules_th": "6 ขา 3 TF ด้วย g_slvWt: BTC H2 Quad (1.10) + ETH H4 Quad (0.75) + XAUAUD D1 TOM (1.15) + USTEC D1 Omni (0.95) + UKOIL D1 Hyb (0.55) + USDJPY D1 Rate (0.50) | ตรวจ New Bar แยก H2/H4/D1 อัตโนมัติ",
        "strengths_th": "Balanced CAGR 61.9% (72.0x), MaxDD -25.9%, MC95 -40.5%, Sharpe 1.46 (OOS 1.38, 2xCost 1.16), DSR 99.6%, Payoff 4.34, Daily Skew +1.25 (A70 +1.80), Div 1.96x, ปีบวก 9/9 ปีเต็มครบทั้ง 6 Tier (2021 +56.5%, 2022 +16.2%) และ Blow-Up 0.00%",
        "risks_th": "ขาคริปโต H2/H4 มีจำนวนไม้สูงขึ้นจึงไวต่อค่า Spread จริงช่วงกลางคืน ควรตั้ง MaxSpreadPoints ตามค่า Preset | หมายเหตุประวัติ Exness MT5: ข้อมูล USTEC เริ่มราวปี 2020 และ UKOIL เริ่มราวปี 2021 และไม่มีหุ้นรายตัว",
        "infographic_steps": [
            {"stage": "1. Intraday", "title": "BTC H2 + ETH H4", "sub": "ApexQuad + Anti-Stack"},
            {"stage": "2. Metal+Idx", "title": "XAUAUD + USTEC", "sub": "Gold TOM + Dip/Bear Hyb"},
            {"stage": "3. Macro 2x", "title": "UKOIL + USDJPY", "sub": "2021-2022 Crisis Hedge"},
            {"stage": "4. Tail Armor", "title": "Skew +1.25 · 9/9 Yr+", "sub": "MC95 -40.5% · 0% Blow-Up"},
        ],
    },
    {
        "id": "apex_ma_penta7_mtf20",
        "origin": "apex_swapfree_dna",
        "is_multi_asset": True,
        "name": "Apex-DNA Penta 7-Asset MTF Swap-Free (2020+ Low-DD Champion)",
        "name_th": "พอร์ต Apex-DNA 7 สินทรัพย์ 3 Timeframe (แชมป์ DD ต่ำ ปีบวก 7/7)",
        "symbol": "MULTI",
        "timeframe": "MULTI",
        "style": "Apex-DNA 7-Asset MTF",
        "source_ref": "Apex-DNA Swap-Free Lab (BTC H2 + SOL D1 + XAU H4 + XAUAUD + USTEC + UKOIL + CHFJPY, 0 Stocks)",
        "allow_short": True,
        "use_yz": True,
        "use_inertia": True,
        "sl_atr": 3.4,
        "trail_atr": 3.8,
        "default_start": "2020-09-01",
        "sleeves": [
            {"id": "apex_btc_h2_quad", "symbol": "BTCUSD", "tf": "H2", "sl_atr": 3.5, "risk_wt": 0.95, "label": "BTCUSD H2 ApexQuad"},
            {"id": "apex_sol_d1_ens", "symbol": "SOLUSD", "tf": "D1", "sl_atr": 3.4, "risk_wt": 0.70, "label": "SOLUSD D1 Donchian+Hull"},
            {"id": "pyr_fractal_dip_xau_h4", "symbol": "XAUUSD", "tf": "H4", "sl_atr": 3.8, "risk_wt": 1.05, "label": "XAUUSD H4 Fractal Dip"},
            {"id": "xau_dual_tom_hyb", "symbol": "XAUAUD_CME", "mql5_symbol": "XAUAUD", "tf": "D1", "sl_atr": 3.0, "risk_wt": 0.75, "label": "XAUAUD D1 TOM Hybrid"},
            {"id": "omni_ustec_hybrid_d1", "symbol": "USTEC", "tf": "D1", "sl_atr": 3.0, "risk_wt": 0.95, "label": "USTEC D1 Omni Hybrid"},
            {"id": "apex_ukoil_d1", "symbol": "UKOIL", "tf": "D1", "sl_atr": 3.4, "risk_wt": 0.60, "label": "UKOIL D1 Donchian+PB"},
            {"id": "apex_chfjpy_d1", "symbol": "CHFJPY_CME", "mql5_symbol": "CHFJPY", "tf": "D1", "sl_atr": 3.4, "risk_wt": 0.55, "label": "CHFJPY D1 Rate-Cycle"},
        ],
        "params": {"k": 7, "alpha_weighted": True},
        "summary_th": "พอร์ตกระจายความเสี่ยงสูงสุดในคลัง 7 สินทรัพย์ไร้หุ้น (BTC H2 + SOL D1 + XAU H4 + XAUAUD D1 + USTEC D1 + UKOIL D1 + CHFJPY D1): เพิ่ม CHFJPY Rate-Cycle และ SOLUSD Multi-Horizon Donchian เข้ามาช่วยกระจายความเสี่ยงจน Diversification Ratio ทะลุ 2.15x และ R2 0.969",
        "rules_th": "7 ขาด้วย g_slvWt: BTC H2 (0.95) + SOL D1 (0.70) + XAU H4 (1.05) + XAUAUD D1 (0.75) + USTEC D1 (0.95) + UKOIL D1 (0.60) + CHFJPY D1 (0.55) | เริ่ม 2020-09-01 ตามประวัติ SOLUSD/XAU H4 จริง",
        "strengths_th": "Balanced CAGR 72.2% (31.3x), MaxDD เพียง -19.7%, MC95 -36.4% (ต่ำสุดในพอร์ตเรือธง!), Sharpe 1.64 (OOS 1.59, 2xCost 1.34), DSR 98.7%, Payoff 4.30, Div 2.15x, R2 0.969, ปีบวก 7/7 ปีเต็มครบทั้ง 6 Tier (8/8 รวม 2027, 2021 +102.2%, 2022 +26.6%) และ Apex70 267.6% (3,818.7x, DD -53.8%, Ruin 0.10%, Blow-Up 0.00%)",
        "risks_th": "ช่วงประวัติข้อมูลทับซ้อนครบ 7 ขาเริ่ม 2020-09 (ตามวันเกิด SOLUSD และ PAXGUSDT H4) และบน Exness MT5 ข้อมูล UKOIL เริ่มราวปี 2021, USTEC ราวปี 2020 จึงควรใช้คู่กับ apex_ma_global6_d1 ที่ตรวจย้อนหลัง 9 ปี | ไร้หุ้นรายตัว 100%",
        "infographic_steps": [
            {"stage": "1. Cry 2x", "title": "BTC H2 + SOL D1", "sub": "ApexQuad + Donchian Ens"},
            {"stage": "2. Gold 2x", "title": "XAU H4 + XAUAUD", "sub": "Fractal Dip + CME TOM"},
            {"stage": "3. Macro 3x", "title": "USTEC+Oil+CHFJPY", "sub": "Hyb + PB + CME 6S/6J"},
            {"stage": "4. Champion", "title": "SR 1.64 · DD -19.7%", "sub": "MC95 -36.4% · 7/7 Yr+"},
        ],
    },
    {
        "id": "apex_btc_h2_quad",
        "origin": "apex_swapfree_dna",
        "name": "BTCUSD H2 ApexQuad 4-Engine (Spread-Hygienic Anti-Stack)",
        "name_th": "บิทคอยน์ BTCUSD H2 ApexQuad 4 เครื่องยนต์ (พอร์ตตรงจากต้นแบบ)",
        "symbol": "BTCUSD",
        "timeframe": "H2",
        "style": "Apex-DNA Single-Asset 4-Eng",
        "source_ref": "Apex-DNA Swap-Free Lab (Direct H2 Port of AlphaVault_BTCUSD_ApexQuad_v2 + Strict s=2..7 & CHOP Fixes)",
        "allow_short": True,
        "use_yz": True,
        "use_inertia": True,
        "sl_atr": 3.5,
        "trail_atr": 3.2,
        "params": {"core_ema": 400, "macro_ema": 600, "chop_max": 55.0},
        "summary_th": "พอร์ตตรงรุ่นจาก AlphaVault_BTCUSD_ApexQuad_v2 ลงไทม์เฟรม H2 โดยแก้จุดอ่อนครบชุด: บังคับ TTM Squeeze เฉพาะแท่งก่อนหน้า (s=2..7), ใส่ CHOP Gate กันสับขาหลอก, เพิ่ม Cooldown หลังชน Fail-Cut, บล็อกวันเสาร์-อาทิตย์ และใส่ MaxSpreadPoints ชัดเจน",
        "rules_th": "E1 Core (EMA400+EMA600+CHOP<=55+3L Free-Roll 1.05/1.75/2.45) + E2 Bear Short (6-bar Rocket Shield) + E3 TTM Squeeze (s=2..7, Don9, 16-bar cut) + E4 ADX>=24 Don18 (20-bar cut) + Anti-Stack 1.30x/0.55x | HMR 1:50",
        "strengths_th": "Balanced CAGR 30.7% (12.2x), Sharpe 1.16 (IS 1.43, OOS 0.70, 2xCost 0.78), Payoff 4.93, Daily Skew +1.16, MaxDD -26.9%, 2021 +23.7%, Ruin 0.00% T1-T4 และ Apex70 59.5% (78.3x, Blow-Up 0.00%)",
        "risks_th": "เทรดสินทรัพย์เดียว (BTCUSD H2, ~713 ไม้) และปี 2022 ติดลบ -15.7% จึงเหมาะใช้ร่วมกับทองคำและมหภาคในพอร์ต Multi-Asset | ข้อมูล Binance BTCUSDT 2h เริ่ม 2017-09",
        "infographic_steps": [
            {"stage": "1. Core", "title": "EMA400/600 3L", "sub": "Free-Roll + VolStop"},
            {"stage": "2. Squeeze", "title": "TTM s=2..7 Don9", "sub": "CHOP<=52 · 16b Fail-Cut"},
            {"stage": "3. ADX", "title": "ADX>=24 Don18", "sub": "20b Cut · 6b Cooldown"},
            {"stage": "4. Shield", "title": "Pay 4.93 · Skew +1.16", "sub": "Wknd Block · HMR 1:50"},
        ],
    },
    {
        "id": "apex_xau_h2_penta",
        "origin": "apex_swapfree_dna",
        "name": "XAUUSD H2 ApexPenta 3-Engine (Keltner MR + Channel + TTM Squeeze)",
        "name_th": "ทองคำ XAUUSD H2 ApexPenta 3 เครื่องยนต์ (Keltner MR + เบรกเอาต์ + Squeeze)",
        "symbol": "XAUUSD",
        "timeframe": "H2",
        "style": "Apex-DNA Single-Asset 3-Eng",
        "source_ref": "Apex-DNA Swap-Free Lab (PAXGUSDT 2h 2022-2026: Keltner Chop MR + Hi90/Lo60 + TTM Squeeze)",
        "allow_short": True,
        "use_yz": True,
        "use_inertia": True,
        "sl_atr": 3.6,
        "trail_atr": 4.4,
        "params": {"w_kc": 0.72, "w_brk": 0.65, "w_sq": 0.45},
        "summary_th": "จำลองจิตวิญญาณ ApexPenta บนทองคำ H2 ในรูปแบบที่สะอาดและคุม Spread ได้จริง: หลอมรวม Keltner Chop Mean-Reversion (ช่วงตลาดแกว่ง) + Channel Breakout Hi90/Lo60 (ช่วงเทรนด์แรง) + TTM Squeeze Don14 บนแท่งก่อนหน้า (s=2..7)",
        "rules_th": "w = 0.72 * ar_keltner_chop_xau_h2 + 0.65 * mtf_xau_h2_brk_ls + 0.45 * TTM_Squeeze(s=2..7, Don14, EMA400, 4.4/3.4 ATR20) | Clamp [-2.20, +3.10], HMR 1:100",
        "strengths_th": "OOS Sharpe แรงมากถึง 2.12 (Balanced Sharpe 1.03, 2xCost 0.70), Payoff 4.57, MaxDD -23.9%, MC95 -35.2%, Ruin 0.00% T1-T5 และ Apex70 46.9% (6.8x, Blow-Up 0.00%)",
        "risks_th": "ข้อมูล PAXGUSDT 2h เริ่มต้นปี 2022 (5 ปี, 21,902 แท่ง) ทำให้ช่วง IS สั้นและควรทดสอบ Demo Forward ควบคู่พอร์ต 9 ปีอย่าง apex_ma_global6_d1",
        "infographic_steps": [
            {"stage": "1. MR 0.72", "title": "Keltner Chop H2", "sub": "CHOP>=46 & ADX<=30"},
            {"stage": "2. Brk 0.65", "title": "Hi90 / Lo60 L/S", "sub": "EMA400 Asymmetric Trail"},
            {"stage": "3. Sqz 0.45", "title": "TTM s=2..7 Don14", "sub": "4.4 / 3.4 ATR20"},
            {"stage": "4. Result", "title": "OOS 2.12 · MC95 -35%", "sub": "Pay 4.57 · HMR 1:100"},
        ],
    },
    {
        "id": "apex_eth_h4_quad",
        "origin": "apex_swapfree_dna",
        "name": "ETHUSD H4 ApexQuad 4-Engine (Dual-Hull + Squeeze + Crash Short + RSI3)",
        "name_th": "อีเธอเรียม ETHUSD H4 ApexQuad 4 เครื่องยนต์ (Dual-Hull + Squeeze + Crash Short)",
        "symbol": "ETHUSD",
        "timeframe": "H4",
        "style": "Apex-DNA Single-Asset 4-Eng",
        "source_ref": "Apex-DNA Swap-Free Lab (ETHUSDT 4h 2017-2026: Dual HMA 120/300 + TTM Squeeze + RSI3 Dip)",
        "allow_short": True,
        "use_yz": True,
        "use_inertia": True,
        "sl_atr": 3.6,
        "trail_atr": 3.0,
        "params": {"hma_f": 120, "hma_s": 300, "ema_mac": 360, "sma_mac": 720},
        "summary_th": "ขยาย DNA แบบ ApexQuad ไปยังอีเธอเรียม H4 ด้วย Dual-Hull 120/300 + EMA360/SMA720 3-Layer Pyramid ประกบ Crash Short 3 ชั้น (มี Rocket Shield 3 แท่งกันลาก), TTM Squeeze s=2..7 Don12 และ RSI(3) Dip/Bounce Add",
        "rules_th": "E1 Dual-Hull 3L (+1.15/+1.90/+2.65) & Strong Bear Short (-1.20/-1.80/-2.60) + E3 TTM Squeeze (s=2..7, Don12, CHOP<=56, 10b cut) + E4 RSI(3) <15/>85 Add + Anti-Stack + Wknd Block | HMR 1:50",
        "strengths_th": "Balanced CAGR 20.1% (5.5x), Sharpe 0.96 (IS 1.23, 2xCost 0.78), Payoff 5.29, MaxDD -31.4%, 2021 +26.1%, Ruin 0.00% T1-T4 และ Apex70 41.3% (25.3x, Blow-Up 0.00%)",
        "risks_th": "ความผันผวนของ ETHUSD สูงและ Spread 9 bps ทำให้ช่วง OOS เดี่ยวลดลง (0.34) จึงแนะนำให้ใช้เป็นขาเสริมในพอร์ต Multi-Asset อย่าง apex_ma_quad6_mtf18 | ข้อมูล Binance ETHUSDT 4h เริ่ม 2017-09",
        "infographic_steps": [
            {"stage": "1. Core 3L", "title": "HMA 120/300 L/S", "sub": "EMA360 + SMA720 Gate"},
            {"stage": "2. Squeeze", "title": "TTM s=2..7 Don12", "sub": "CHOP<=56 · 10b Cut"},
            {"stage": "3. RSI3 Add", "title": "Dip <15 / Rip >85", "sub": "Anti-Stack 1.30x/0.50x"},
            {"stage": "4. Armor", "title": "Pay 5.29 · 2xC 0.78", "sub": "Wknd Block · HMR 1:50"},
        ],
    },
    {
        "id": "apex_bnb_d1_ens",
        "origin": "apex_swapfree_dna",
        "name": "BNBUSD D1 Multi-Horizon Donchian + Hull Vol-Squeeze Ensemble",
        "name_th": "ไบแนนซ์ BNBUSD D1 Ensemble (Donchian 4 ช่วงเวลา + Hull Vol-Squeeze)",
        "symbol": "BNBUSD",
        "timeframe": "D1",
        "style": "Apex-DNA Ensemble L/S",
        "source_ref": "Zarattini (2025) Multi-Horizon Donchian {10,20,40,80} + Dual-Hull 34/89 YZ Squeeze (BNBUSDT 1d)",
        "allow_short": True,
        "use_yz": True,
        "use_inertia": True,
        "sl_atr": 3.4,
        "trail_atr": 3.6,
        "params": {"bear_scale": 1.20, "w_don": 0.62, "w_hma": 0.45},
        "summary_th": "นำแนวคิด Multi-Horizon Donchian {10,20,40,80} มาผสาน CHOP Gate และ Dual-Hull 34/89 YZ10/YZ60 Vol-Squeeze บน BNBUSD D1 ปลอดสวอป เพื่อลดสัญญาณหลอกของเหรียญ Altcoin ขนาดใหญ่และเร่งผลตอบแทนช่วงปี 2021-2022",
        "rules_th": "w = 0.62 * DonchianEns(10,20,40,80, EMA50, CHOP<=58, trail 3.6/2.8 ATR14, bear 1.20x) + 0.45 * Hull34/89(SMA150, YZ10/YZ60 boost) | Clamp [-2.65, +3.30], HMR 1:50",
        "strengths_th": "Payoff สูงถึง 6.05 และ Skew +1.32, เอาชนะช่วงวิกฤต 2021 (+112.9%) และ 2022 (+8.2%), 2xCost 0.62 (แทบไม่ตกจาก SR 0.65), Ruin 0.00% T1-T4 และ Apex70 46.0% (32.0x, SR 0.79, OOS 0.76, Blow-Up 0.00%)",
        "risks_th": "จำนวนไม้ต่ำ (~97 ไม้) และ MC95 เดี่ยวสูง (-59.1%) เพราะเป็น Altcoin ตัวเดียว ควรใช้ร่วมในพอร์ตกระจายความเสี่ยง apex_ma_global6_d1 | ข้อมูล Binance BNBUSDT 1d เริ่ม 2017-11",
        "infographic_steps": [
            {"stage": "1. Don 4x", "title": "{10,20,40,80} Ens", "sub": "EMA50 & CHOP<=58 Gate"},
            {"stage": "2. Hull", "title": "HMA 34/89 YZ", "sub": "YZ10/YZ60 Coil Boost"},
            {"stage": "3. Crisis", "title": "Bear Scale 1.20x", "sub": "2021 +113% · 2022 +8%"},
            {"stage": "4. Skew", "title": "Pay 6.05 · Skew +1.32", "sub": "A70 OOS 0.76 · HMR 1:50"},
        ],
    },
    # 7 v2.00 Discrete Multi-Ticket Apex Strategies (3 Multi-Asset Master EAs + 4 Standalone Bots, ZERO PartialClose Churn)
    {
        "id": "v2_ma_quad_9y",
        "origin": "v2_discrete_apex",
        "is_multi_asset": True,
        "is_v2_discrete": True,
        "name": "v2.00 Discrete Quad 9Y Swap-Free (XAU D1 + BTC H4 + USTEC D1 + ETH H4)",
        "name_th": "เรือธง v2.00 ตั๋วแยกอิสระ 4 สินทรัพย์ 9 ปี (XAU D1 + BTC H4 + USTEC D1 + ETH H4)",
        "symbol": "MULTI",
        "timeframe": "MULTI",
        "style": "v2.00 Discrete Multi-Ticket",
        "source_ref": "AlphaVault v2.00 Discrete Lab (All-Server Exness Swap-Free, Zero PartialClose, True ALL-Layer Free-Roll)",
        "allow_short": True,
        "use_yz": True,
        "use_inertia": False,
        "sl_atr": 2.6,
        "trail_atr": 2.8,
        "default_start": "2018-02-14",
        "v2_engines": [
            {"kind": "XAU_D1", "symbol": "XAUUSD", "tf": "D1", "risk_mult": 1.25, "label": "XAUUSD D1 Convex 3-Eng"},
            {"kind": "INDEX_D1", "symbol": "USTEC", "tf": "D1", "risk_mult": 1.10, "label": "USTEC D1 Convex 3-Eng"},
            {"kind": "CRYPTO_H4_CLEAN", "symbol": "BTCUSD", "tf": "H4", "risk_mult": 0.85, "label": "BTCUSD H4 Convex 3-Eng"},
            {"kind": "CRYPTO_H4_CLEAN", "symbol": "ETHUSD", "tf": "H4", "risk_mult": 0.75, "label": "ETHUSD H4 Convex 3-Eng"},
        ],
        "params": {"k": 4, "discrete_v2": True, "zero_partial_close": True},
        "summary_th": "สถาปัตยกรรม v2.00 แท้ที่แก้ปัญหา v1.50 PartialClose Churn (30% เทรด 0 ชม.) และตัดสินทรัพย์ที่หาย/Spread ตัน (BNBUSD/XAUAUD/UKOIL) ออกหมด: ทุก Sub-Engine เปิดตั๋วแยกอิสระตาม Magic Number พร้อม ATR SL แบบเลื่อนทางเดียว (ห้าม BE Choke ก่อนเวลา) และ True ALL-Layer Free-Roll Pyramid บน 4 สินทรัพย์ที่ผ่าน LOO Sharpe ครบทุกตัว",
        "rules_th": "XAUUSD D1 (1.25, 1:100) + USTEC D1 (1.10, 1:100) + BTCUSD H4 (0.85, 1:50) + ETHUSD H4 (0.75, 1:50) | รัน D1 ก่อน H4 | แยก Magic = Base + slv*100 + eng*10 + (layer-1) | Spread Guard แบบ bps (XAU/USTEC 6, BTC 15, ETH 25) หมดอายุใน 1 แท่ง | DD Throttle เฉพาะตั๋วใหม่",
        "strengths_th": "Balanced CAGR +79.5% (179.6x), SR 1.40 (IS22 2.26, OO22 1.13, 2xCost 1.28), PF 1.61, Payoff 2.27, Skew +2.98, MDD -29.3%, MC95 -47.2%, CrisisCorr(XAU/USTEC) -0.515, Div 1.62x, ปีบวก 8/9 (2025 +70.4%), 3,015 ไม้ (MedH 52h, 0% churn), Bal Ruin 0.00% & Blow-Up 0.00% | Apex70 +251.1% (69,308x, MDD -59.3%, Blow-Up 0.00%)",
        "risks_th": "ข้อมูล USTEC บน Exness MT5 จริงเริ่มราวปี 2020 (XAU/BTC/ETH เริ่มตั้งแต่ 2018) และปี 2022 ติดลบ -18.5% บน Balanced จากรอบขาลงคริปโตและดอกเบี้ยขึ้นพร้อมกัน | ห้ามปรับไปใช้ BE+0.15 ก่อนเวลาเพราะจะทำลาย Payoff และ PF ทันที",
        "infographic_steps": [
            {"stage": "1. D1 Macro", "title": "XAU + USTEC D1", "sub": "Convex 3L Free-Roll + Bear"},
            {"stage": "2. H4 Crypto", "title": "BTC + ETH H4", "sub": "EMA200+D1_EMA50 Gate"},
            {"stage": "3. v2.00 Exec", "title": "Discrete Tickets", "sub": "0 PartialClose · bps Guard"},
            {"stage": "4. Result", "title": "PF 1.61 · Pay 2.27", "sub": "Bal 79.5% · A70 251.1%"},
        ],
    },
    {
        "id": "v2_ma_trinity_mtf",
        "origin": "v2_discrete_apex",
        "is_multi_asset": True,
        "is_v2_discrete": True,
        "name": "v2.00 Discrete Trinity MTF Swap-Free (XAU H4 + BTC H4 + USTEC D1)",
        "name_th": "พอร์ต v2.00 ตั๋วแยก 3 เสาหลัก (XAU H4 + BTC H4 + USTEC D1)",
        "symbol": "MULTI",
        "timeframe": "MULTI",
        "style": "v2.00 Discrete Trinity MTF",
        "source_ref": "AlphaVault v2.00 Discrete Lab (Focused 3-Asset MTF Core, PAXG H4 2020-09+ / COMEX GC Verified)",
        "allow_short": True,
        "use_yz": True,
        "use_inertia": False,
        "sl_atr": 2.6,
        "trail_atr": 2.6,
        "default_start": "2020-09-01",
        "v2_engines": [
            {"kind": "INDEX_D1", "symbol": "USTEC", "tf": "D1", "risk_mult": 1.10, "label": "USTEC D1 Convex 3-Eng"},
            {"kind": "XAU_H4_CLEAN", "symbol": "XAUUSD", "tf": "H4", "risk_mult": 1.15, "label": "XAUUSD H4 Clean 3-Eng"},
            {"kind": "CRYPTO_H4_CLEAN", "symbol": "BTCUSD", "tf": "H4", "risk_mult": 0.95, "label": "BTCUSD H4 Convex 3-Eng"},
        ],
        "params": {"k": 3, "discrete_v2": True, "zero_partial_close": True},
        "summary_th": "พอร์ต 3 เสาหลักที่คมและเบาที่สุด (XAUUSD H4 + BTCUSD H4 + USTEC D1): ตัดเหรียญรองออกเพื่อโฟกัสเฉพาะสินทรัพย์ที่ทำ SR สูงสุดในผล Exness MT5 จริง เก็บระเบิดเทรนด์ทองคำปี 2025 ได้เต็มที่ด้วยตั๋วแยกอิสระ + Free-Roll 3 ชั้น",
        "rules_th": "USTEC D1 (1.10, 1:100) + XAUUSD H4 Clean 3-Eng (1.15, 1:100) + BTCUSD H4 (0.95, 1:50) | รัน D1 ก่อน H4 | Spread Guard bps (XAU/USTEC 6, BTC 15) | Waterfall + D1-ATR CB ปิดทุกตั๋ว Long ของ XAUUSD",
        "strengths_th": "Balanced CAGR +58.8% (18.7x), SR 1.33 (OO22 1.55, 2xCost 1.16), PF 1.47, Payoff 2.10, MC95 -41.3% (ต่ำสุดในพอร์ต v2.00!), CrisisCorr -0.542, ปี 2025 พุ่ง +212.6% (Apex70 +2,323.6%!), 1,797 ไม้, Blow-Up 0.00% ทุก Tier",
        "risks_th": "ประวัติ PAXGUSDT H4 เริ่ม 2020-09 จึงสั้นกว่า v2_ma_quad_9y (ตรวจสอบคู่กับ COMEX GC=F H4 ปี 2024-08 ถึง 2026-12 แล้วได้ SR 1.84 / PF 2.06) และปี 2022 ติดลบ -27.0% บน Balanced",
        "infographic_steps": [
            {"stage": "1. Gold H4", "title": "XAUUSD H4 3-Eng", "sub": "2025 +213% Bal / +2324% A70"},
            {"stage": "2. BTC H4", "title": "BTCUSD H4 3-Eng", "sub": "EMA200 + D1_EMA50 Gate"},
            {"stage": "3. Index D1", "title": "USTEC D1 3-Eng", "sub": "Trend + Dip + Bear Short"},
            {"stage": "4. Armor", "title": "MC95 -41.3% · 1.8k Tr", "sub": "OO22 1.55 · 0% Blow-Up"},
        ],
    },
    {
        "id": "v2_ma_quad_mtf",
        "origin": "v2_discrete_apex",
        "is_multi_asset": True,
        "is_v2_discrete": True,
        "name": "v2.00 Discrete Quad MTF Swap-Free (XAU H4 + BTC H4 + USTEC D1 + ETH H4)",
        "name_th": "พอร์ต v2.00 ตั๋วแยก 4 สินทรัพย์ MTF (XAU H4 + BTC H4 + USTEC D1 + ETH H4)",
        "symbol": "MULTI",
        "timeframe": "MULTI",
        "style": "v2.00 Discrete Quad MTF",
        "source_ref": "AlphaVault v2.00 Discrete Lab (4-Asset MTF High-Conviction Swap-Free Portfolio, 2020-09+)",
        "allow_short": True,
        "use_yz": True,
        "use_inertia": False,
        "sl_atr": 2.6,
        "trail_atr": 2.6,
        "default_start": "2020-09-01",
        "v2_engines": [
            {"kind": "INDEX_D1", "symbol": "USTEC", "tf": "D1", "risk_mult": 1.05, "label": "USTEC D1 Convex 3-Eng"},
            {"kind": "XAU_H4_CLEAN", "symbol": "XAUUSD", "tf": "H4", "risk_mult": 1.15, "label": "XAUUSD H4 Clean 3-Eng"},
            {"kind": "CRYPTO_H4_CLEAN", "symbol": "BTCUSD", "tf": "H4", "risk_mult": 0.85, "label": "BTCUSD H4 Convex 3-Eng"},
            {"kind": "CRYPTO_H4_CLEAN", "symbol": "ETHUSD", "tf": "H4", "risk_mult": 0.75, "label": "ETHUSD H4 Convex 3-Eng"},
        ],
        "params": {"k": 4, "discrete_v2": True, "zero_partial_close": True},
        "summary_th": "เวอร์ชัน MTF เต็มกำลังที่รวม XAUUSD H4 แทน XAUUSD D1 คู่กับ BTC H4, ETH H4 และ USTEC D1 เพื่อเพิ่ม Diversification Ratio สูงสุด (1.70x) และจับคลื่นทองคำ 2025 แรงกว่าเดิมบนระบบตั๋วแยก v2.00",
        "rules_th": "USTEC D1 (1.05, 1:100) + XAUUSD H4 (1.15, 1:100) + BTCUSD H4 (0.85, 1:50) + ETHUSD H4 (0.75, 1:50) | Zero PartialClose | True ALL-Layer Free-Roll | Spread Guard bps",
        "strengths_th": "Diversification Ratio สูงถึง 1.70x, Balanced CAGR +58.5% (18.5x), OO22 1.42, PF 1.39, Payoff 2.13, ปี 2025 พุ่ง +233.7%, MC95 -46.6%, 2,736 ไม้, Bal Ruin 0.00% & Blow-Up 0.00% ทุก Tier",
        "risks_th": "มีขาคริปโต H4 ทั้ง BTC และ ETH จึงมี MDD -30.4% และ 2xCost SR 0.99 บน Balanced (ควรเทียบกับ v2_ma_quad_9y ที่ให้ 2xCost SR 1.28 บนประวัติ 9 ปีเต็ม)",
        "infographic_steps": [
            {"stage": "1. Gold H4", "title": "XAUUSD H4 Clean", "sub": "2025 +233.7% Portfolio"},
            {"stage": "2. Cry H4", "title": "BTC + ETH H4", "sub": "2L Bear Short Free-Roll"},
            {"stage": "3. Index D1", "title": "USTEC D1 3-Eng", "sub": "Anti-Rip Rocket Cover"},
            {"stage": "4. Synergy", "title": "Div 1.70x · OO22 1.42", "sub": "2.7k Tr · 0% Blow-Up"},
        ],
    },
    {
        "id": "v2_btc_h4_convex",
        "origin": "v2_discrete_apex",
        "is_v2_discrete": True,
        "name": "v2.00 Discrete BTCUSD H4 Convex 3-Engine (ApexQuad Clean)",
        "name_th": "บิทคอยน์ v2.00 BTCUSD H4 ตั๋วแยกอิสระ (Convex 3-Eng + Bear Free-Roll)",
        "symbol": "BTCUSD",
        "timeframe": "H4",
        "style": "v2.00 Discrete Standalone",
        "source_ref": "AlphaVault v2.00 Discrete Lab (Fixed E1 L1 is_bull Gate, 2L Bear Short Free-Roll, Zero PartialClose)",
        "allow_short": True,
        "use_yz": True,
        "use_inertia": False,
        "sl_atr": 2.5,
        "trail_atr": 2.5,
        "default_start": "2018-02-14",
        "v2_engines": [
            {"kind": "CRYPTO_H4_CLEAN", "symbol": "BTCUSD", "tf": "H4", "risk_mult": 1.00, "label": "BTCUSD H4 Convex 3-Eng"},
        ],
        "params": {"discrete_v2": True, "zero_partial_close": True},
        "summary_th": "บอท BTCUSD H4 เดี่ยวรุ่น v2.00 ที่ตัด PartialClose ออกทั้งหมดและแก้บั๊ก E1 L1 ขาด D1 EMA50 Gate ทำให้กำจัดกับดัก Bull Trap ปี 2022 ได้ 24 ไม้ พร้อมปล่อยเทรนด์รันยาวด้วย Bar-Close ATR7 Trail และ Short L1/L2 Free-Roll",
        "rules_th": "E1 Core (H4 EMA200 + D1 EMA50, Long 3L FR 2.40/1.75/1.15, Short 2L FR 1.65/1.15) + E3 TTM Squeeze (s=2..7, Don10) + E4 ADX>=23 Don18 + Short-Rocket Shield 3.5*ATR | Wknd Block | Spread <= 15 bps | HMR 1:50",
        "strengths_th": "Balanced SR 1.12, 2xCost SR 1.07, PF 1.65, Payoff 2.38, Skew +4.13, MC95 -41.8%, Blow-Up 0.00% ทุก Tier — นำไปจับคู่กับ v2_xau_h4_convex หรือ v2_ustec_d1_convex บน MT5 ได้ทันทีเหมือน ApexQuad_v2",
        "risks_th": "เทรดสินทรัพย์เดียว (BTCUSD H4) จึงมีความผันผวนเฉพาะเหรียญและช่วงไซด์เวย์คริปโต | ควรเปิดร่วมกับทองคำและดัชนีในพอร์ต v2_ma_quad_9y หรือ v2_ma_trinity_mtf",
        "infographic_steps": [
            {"stage": "1. Core E1", "title": "EMA200+D1 Gate", "sub": "3L Long / 2L Short FR"},
            {"stage": "2. Sat E3/E4", "title": "TTM + ADX Don18", "sub": "Fail-Cut + Post-Loss CD"},
            {"stage": "3. Shield", "title": "Rocket 3.5*ATR", "sub": "Wknd Block · 15 bps Cap"},
            {"stage": "4. Edge", "title": "PF 1.65 · Pay 2.38", "sub": "Skew +4.13 · 2xSR 1.07"},
        ],
    },
    {
        "id": "v2_xau_h4_convex",
        "origin": "v2_discrete_apex",
        "is_v2_discrete": True,
        "name": "v2.00 Discrete XAUUSD H4 Convex 3-Engine (ApexPenta Clean)",
        "name_th": "ทองคำ v2.00 XAUUSD H4 ตั๋วแยกอิสระ (Clean 3-Eng + Parabolic FR)",
        "symbol": "XAUUSD",
        "timeframe": "H4",
        "style": "v2.00 Discrete Standalone",
        "source_ref": "AlphaVault v2.00 Discrete Lab (PAXG H4 2020-09+ & COMEX GC=F H4 Cross-Verified SR 1.84 / PF 2.06)",
        "allow_short": True,
        "use_yz": True,
        "use_inertia": False,
        "sl_atr": 2.6,
        "trail_atr": 2.6,
        "default_start": "2020-09-01",
        "v2_engines": [
            {"kind": "XAU_H4_CLEAN", "symbol": "XAUUSD", "tf": "H4", "risk_mult": 1.00, "label": "XAUUSD H4 Clean 3-Eng"},
        ],
        "params": {"discrete_v2": True, "zero_partial_close": True},
        "summary_th": "บอททองคำ H4 เดี่ยวรุ่น v2.00 ที่ตัด E4 Momentum Sniper (ขาดทุนทั้งปี 2022 และ 2025) ออก เหลือ 3 เครื่องยนต์คมที่สุด: Core Trend 3L Free-Roll + TTM Squeeze (s=2..7) + ADX Donchian พร้อม Waterfall และ D1-ATR CB ปิดทุกตั๋ว Long",
        "rules_th": "E1 Core (EMA55/160 + D1 EMA50 + CHOP<=52, 3L FR 2.60/1.85/1.35) + E2 TTM Squeeze (s=2..7, Don9) + E3 ADX>=22 Don18 | Waterfall + D1-ATR CB All-Long Exit | Spread <= 6 bps | HMR 1:100",
        "strengths_th": "Balanced CAGR +16.9%, OO22 SR 1.22, MC95 -31.3%, PF 1.45, Payoff 2.06, Skew +3.36, 2025 +112.0%, 703 ไม้, Blow-Up 0.00% ทุก Tier (Cross-verify บน COMEX GC=F H4 2024-08..2026-12 ได้ SR 1.84, PF 2.06, MDD -10.5%!)",
        "risks_th": "ข้อมูล PAXGUSDT H4 เริ่ม 2020-09 (6.3 ปี) และปี 2022 ติดลบ -12.3% จาก Real Yield ขาขึ้น | บน Exness MT5 ควรตรวจ Spread ทองคำช่วง Rollover 22:00-01:00 UTC",
        "infographic_steps": [
            {"stage": "1. Core E1", "title": "EMA55/160 3L FR", "sub": "Trail 2.6 -> 1.2 ATR"},
            {"stage": "2. Sat E2/E3", "title": "TTM + ADX Don18", "sub": "Drop Losing E4 Sniper"},
            {"stage": "3. Shield", "title": "WF + D1-ATR CB", "sub": "All-Long Exit · 6 bps"},
            {"stage": "4. Parity", "title": "GC H4 SR 1.84 · 2.06", "sub": "2025 +112% · MC95 -31%"},
        ],
    },
    {
        "id": "v2_xau_d1_convex",
        "origin": "v2_discrete_apex",
        "is_v2_discrete": True,
        "name": "v2.00 Discrete XAUUSD D1 Convex 3-Engine (9Y Gold Core)",
        "name_th": "ทองคำ v2.00 XAUUSD D1 ตั๋วแยกอิสระ 9 ปี (Trend + TOM/IBS + Squeeze)",
        "symbol": "XAUUSD",
        "timeframe": "D1",
        "style": "v2.00 Discrete Standalone",
        "source_ref": "AlphaVault v2.00 Discrete Lab (Full 9Y 2018-2026 Gold Discrete 3-Engine, Zero PartialClose)",
        "allow_short": True,
        "use_yz": True,
        "use_inertia": False,
        "sl_atr": 2.6,
        "trail_atr": 2.8,
        "default_start": "2018-02-14",
        "v2_engines": [
            {"kind": "XAU_D1", "symbol": "XAUUSD", "tf": "D1", "risk_mult": 1.00, "label": "XAUUSD D1 Convex 3-Eng"},
        ],
        "params": {"discrete_v2": True, "zero_partial_close": True},
        "summary_th": "บอททองคำรายวัน (D1) ประวัติเต็ม 9 ปีรุ่น v2.00 ใช้เป็นขาหลักในพอร์ต v2_ma_quad_9y: ผสาน Macro Trend 3L Free-Roll + Turn-of-Month/IBS Pullback + TTM Squeeze (s=2..7) เพื่อจับคลื่นทองคำ 2020/2024/2025 แบบไม่โดนสับขาหลอก",
        "rules_th": "E1 Macro Trend (EMA50/SMA200 + Don18/KC, 3L FR 2.60/1.80/1.30) + E2 TOM/IBS Dip-Reclaim (1.50*as_b) + E3 TTM Squeeze (s=2..7, Don9) | 3D Waterfall Shield | Spread <= 6 bps | HMR 1:100",
        "strengths_th": "PF สูงถึง 1.73, Payoff 2.30, OO22 SR 0.86, MC95 -31.8%, 2022 -2.2% (ทนทานสูง), 2025 +26.0%, 207 ไม้, Bal Ruin 0.00% & Blow-Up 0.00% ทุก Tier",
        "risks_th": "จำนวนไม้ต่ำ (~207 ไม้ใน 9 ปี) และ CAGR เดี่ยวบน Balanced อยู่ที่ +7.8% จึงเหมาะใช้เป็นเสาหลักลด DD ในพอร์ต Multi-Asset มากกว่าทุ่มทั้งพอร์ต",
        "infographic_steps": [
            {"stage": "1. Trend", "title": "Macro 3L FR", "sub": "Trail 2.8 -> 1.45 ATR"},
            {"stage": "2. Flow", "title": "TOM + IBS Dip", "sub": "Uncapped Trail 2.4 ATR"},
            {"stage": "3. Squeeze", "title": "TTM s=2..7 Don9", "sub": "Long + Bear Breakdown"},
            {"stage": "4. Edge", "title": "PF 1.73 · Pay 2.30", "sub": "MC95 -31.8% · 207 Tr"},
        ],
    },
    {
        "id": "v2_ustec_d1_convex",
        "origin": "v2_discrete_apex",
        "is_v2_discrete": True,
        "name": "v2.00 Discrete USTEC D1 Convex 3-Engine (Trend + Dip + Crisis Short)",
        "name_th": "แนสแด็ก v2.00 USTEC D1 ตั๋วแยกอิสระ (Trend + Dip + Crisis Short)",
        "symbol": "USTEC",
        "timeframe": "D1",
        "style": "v2.00 Discrete Standalone",
        "source_ref": "AlphaVault v2.00 Discrete Lab (Leveraging USTEC Real MT5 Star SR 2.06, Zero PartialClose)",
        "allow_short": True,
        "use_yz": True,
        "use_inertia": False,
        "sl_atr": 2.8,
        "trail_atr": 3.0,
        "default_start": "2018-02-14",
        "v2_engines": [
            {"kind": "INDEX_D1", "symbol": "USTEC", "tf": "D1", "risk_mult": 1.00, "label": "USTEC D1 Convex 3-Eng"},
        ],
        "params": {"discrete_v2": True, "zero_partial_close": True},
        "summary_th": "นำจุดแข็ง USTEC ที่ทำ SR 2.06 บนผล Exness MT5 จริงมาแปลงเป็นตั๋วแยก 3 เครื่องยนต์: Structural Bull 3L Free-Roll + Connors IBS/CumRSI2 Dip-Reclaim (ปล่อยรันไร้ TP แคบ) + Crisis Breakdown Short 2 ชั้นใต้ SMA200",
        "rules_th": "E1 Bull Trend (SMA200+EMA50, Calm YZ10/60, 3L FR 2.40/1.65/1.15) + E2 Dip-Reclaim (IBS<0.22 หรือ CRSI2<20) + E3 Bear Short 2L (2.00/1.35 ใต้ SMA200+EMA10<30) + Anti-Rip Cover 3.2*ATR | Spread <= 6 bps | HMR 1:100",
        "strengths_th": "Balanced MDD ต่ำเพียง -15.7%, MC95 -28.2%, PF 1.68, SR 0.75, 2xCost SR 0.74 (แทบไม่ตก!), 2021 +12.4%, 2022 -7.5%, 210 ไม้, Blow-Up 0.00% ทุก Tier",
        "risks_th": "บน Exness MT5 ประวัติกราฟ USTEC เริ่มราวปี 2020 และ CAGR เดี่ยว Balanced อยู่ที่ +7.7% แนะนำให้ใช้ร่วมกับทองคำและคริปโตในพอร์ต v2.00",
        "infographic_steps": [
            {"stage": "1. Bull E1", "title": "SMA200 3L FR", "sub": "Calm YZ10/YZ60 Pyramid"},
            {"stage": "2. Dip E2", "title": "Connors IBS/RSI2", "sub": "Uncapped Trail 2.2 ATR"},
            {"stage": "3. Bear E3", "title": "2L Crisis Short", "sub": "Anti-Rip Cover 3.2 ATR"},
            {"stage": "4. Armor", "title": "MDD -15.7% · PF 1.68", "sub": "2xSR 0.74 · MC95 -28%"},
        ],
    },
]

# 19 Honestly Rejected Myths (8 Daily + 11 Intraday/Pyramid/New-Asset/Swap-Free/v2.00 Anti-Survivorship Transparency)
REJECTED_MYTHS: list[dict[str, Any]] = [
    {
        "id": "av_apex_3eng_jpy_raw",
        "name": "USDJPY 3-Engine IBS/Donchian (Yahoo FX Close==Open Leak Trap)",
        "symbol": "USDJPY",
        "timeframe": "D1",
        "source_ref": "AlphaVault Audit (Yahoo JPY=X Close==Open 85.7% OHLC Defect)",
        "reason_th": "ตรวจพบข้อผิดพลาดโครงสร้างแท่งเทียน Yahoo FX (Close==Open 85.7%) ที่ทำให้ IBS เกิด Look-Ahead เทียม เมื่อเปลี่ยนเป็น Open[t]→Open[t+1] ตามจริงใน MT5 ผลทดสอบติดลบจึงคัดออกทันที",
    },
    {
        "id": "turtle_soup_raw",
        "name": "Turtle Soup (Failed 20D Breakout)",
        "symbol": "EURUSD",
        "timeframe": "D1",
        "source_ref": "Raschke & Connors (1995) Street Smarts",
        "reason_th": "แพ้ค่า Spread และแรงเทรนด์ต่อเนื่องในตลาด FX ยุคใหม่ ทำให้ผลตอบแทนและ OOS Sharpe ติดลบหนัก",
    },
    {
        "id": "crabel_nr7_raw",
        "name": "Crabel NR7 Breakout (Raw)",
        "symbol": "USTEC",
        "timeframe": "D1",
        "source_ref": "Toby Crabel (1990) Day Trading Patterns",
        "reason_th": "Edge บีบอัดลงมากหลังถูกเผยแพร่สาธารณะ ช่วง OOS (2020+) ให้ Sharpe ติดลบและไม่คุ้มค่าธรรมเนียม",
    },
    {
        "id": "raschke_holy_grail_raw",
        "name": "Raschke Holy Grail (ADX>22 + EMA20)",
        "symbol": "XAUUSD",
        "timeframe": "D1",
        "source_ref": "Linda Raschke (1995) ADX Pullback",
        "reason_th": "จำนวนไม้ต่ำมาก (< 50 ไม้ใน 18 ปี) และสัญญาณเข้า-ออกไวต่อพารามิเตอร์จนไม่ผ่านเกณฑ์ OOS",
    },
    {
        "id": "lw_range_raw",
        "name": "Larry Williams Range Expansion (Raw)",
        "symbol": "USTEC",
        "timeframe": "D1",
        "source_ref": "Larry Williams Volatility Breakout",
        "reason_th": "เข้าออกถี่ (> 400 ไม้) และโดน Gap/Slippage กิน Edge ช่วงเปิดตลาดจน Sharpe ต่ำกว่าถือดัชนีมาก",
    },
    {
        "id": "btc_m30_ema_raw",
        "name": "BTC M30 EMA(96/336) Cross (Raw)",
        "symbol": "BTCUSD",
        "timeframe": "M30",
        "source_ref": "Classic Intraday MA-Cross Bot (Binance 30m)",
        "reason_th": "เทรดถี่เกินไป (> 1,300 ไม้ใน 2.6 ปี) โดน Spread 8 bps กิน Edge จน Sharpe และ 2x Cost Stress ติดลบหนัก",
    },
    {
        "id": "ustec_h1_brk_raw",
        "name": "USTEC H1 Breakout 120/84 (Raw)",
        "symbol": "USTEC",
        "timeframe": "H1",
        "source_ref": "Intraday Index Donchian Breakout (NQ=F 1h)",
        "reason_th": "ดัชนี Nasdaq-100 ระดับ H1 มักแกว่งกลับเข้ากรอบ (Mean-Reverting) ทำให้เบรกเอาต์โดนสับขาหลอกตลอดทั้ง IS และ OOS",
    },
    {
        "id": "ar_session_eod_m30_raw",
        "name": "XAUUSD M30 Forced 19:30 UTC Daily Flatten Session Scalp (Raw)",
        "symbol": "XAUUSD",
        "timeframe": "M30",
        "source_ref": "All-Regime Lab Empirical Audit (PAXGUSDT 30m EOD 0-Swap Flatten Test)",
        "reason_th": "การบังคับปิดไม้ทุกเย็น 19:30 UTC บน M30 เพื่อเลี่ยง Swap สร้างต้นทุน Spread Churn 3.5 bps/รอบ สูงเกินระยะวิ่งรายวันจน Sharpe และ 2x Cost ติดลบ จึงยกระดับเป็น ar_session_raid_xau_h1 บน COMEX H1 ที่ปล่อยรันด้วย Chandelier Trail บนบัญชี Swap-Free แทน",
    },
    {
        "id": "ar_keltner_pure_band_xau_h2_raw",
        "name": "XAUUSD H2 Unaligned Symmetric Keltner Outer-Band Fade (Raw)",
        "symbol": "XAUUSD",
        "timeframe": "H2",
        "source_ref": "All-Regime Lab Empirical Audit (Counter-Trend Keltner Fade Without Macro Filter)",
        "reason_th": "การสวนกรอบ Keltner บนทองคำ H2 แบบไม่กรองแนวโน้มใหญ่ EMA(360) โดนเทรนด์กระทิงทองคำปี 2024-2026 ลากสวนจน PF เหลือ ~0.74 จึงแก้ด้วย ar_keltner_chop_xau_h2 ที่กรองทิศทาง EMA360 + CHOP/ADX แทน",
    },
    {
        "id": "pyr_martingale_dip_btc_h4_raw",
        "name": "BTCUSD H4 Naive Averaging-Down Martingale Pyramid (Raw)",
        "symbol": "BTCUSD",
        "timeframe": "H4",
        "source_ref": "Pyramid Turbo Lab Empirical Audit (Averaging Down Into Losers Without Free-Roll)",
        "reason_th": "พิสูจน์เชิงประจักษ์ว่า 'พีระมิดขาลง/ถัวเฉลี่ยไม้แพ้' (เพิ่ม Lot 1.0x -> 1.8x -> 2.6x -> 3.5x เมื่อราคาติดลบ -1.5/-3.0/-4.5 ATR) ทำให้ CAGR ติดลบหนัก (-7.6%), Sharpe -0.53, OOS -0.61 และ MaxDD พุ่งถึง -61.0% (344 ไม้) จึงห้ามใช้ถัวไม้แพ้เด็ดขาดและให้ใช้เฉพาะ Free-Roll พีระมิดฝั่งกำไรเท่านั้น",
    },
    {
        "id": "pyr_blind_chase_xau_h2_raw",
        "name": "XAUUSD H2 Blind Fixed-ATR Chasing Pyramid Without BE Lock (Raw)",
        "symbol": "XAUUSD",
        "timeframe": "H2",
        "source_ref": "Pyramid Turbo Lab Empirical Audit (Chasing Spikes Without Free-Roll BE Lock or Macro Filter)",
        "reason_th": "การไล่ซ้อนไม้ทุก +0.8 ATR บนทองคำ H2 แบบไม่กรองเทรนด์ใหญ่และไม่ล็อกทุน Free-Roll/Peak-Bank ทำให้โดนสับขาหลอก 463 ไม้, CAGR ติดลบ (-7.0%), Sharpe -0.39 และ Drawdown พุ่งถึง -52.3% บน Balanced จึงพัฒนาเป็น pyr_fractal_dip_xau_h4 ที่เติมเฉพาะจังหวะย่อตัว + ล็อกทุน Free-Roll แทน",
    },
    {
        "id": "dna_xrp_h4_hull_raw",
        "name": "XRPUSD H4 Dual-Hull Trend Flip (New-Asset Raw Test)",
        "symbol": "XRPUSD",
        "timeframe": "H4",
        "source_ref": "Audit-DNA New-Asset Lab (Binance XRPUSDT 4h, 2018-2026 Raw Hull Trend Test)",
        "reason_th": "ทดสอบนำกติกา Hull Trend ตามเทรนด์ไปใช้กับเหรียญ Altcoin สภาพคล่องสูง XRPUSD H4 พบว่าแรงกระชากหลอกและ Sideways ยาวนาน (770 ไม้, Spread 10 bps) กดให้ OOS Sharpe ติดลบ (-0.01) และ Edge หดหาย จึงคัดตกเพื่อยืนยันว่าไม่บังคับสินทรัพย์ที่ไม่ผ่าน OOS",
    },
    {
        "id": "dna_oil_d1_tsmom_raw",
        "name": "USOIL D1 Multi-Horizon TSMOM (Commodity Raw Test)",
        "symbol": "USOIL",
        "timeframe": "D1",
        "source_ref": "Audit-DNA New-Asset Lab (WTI Crude Oil 20/60/126/252D TSMOM Sign Ensemble)",
        "reason_th": "น้ำมันดิบ WTI มีลักษณะ Mean-Reverting และกระโดดแรงจากข่าวภูมิรัฐศาสตร์/OPEC ทำให้ TSMOM 4 ช่วงเวลาแพ้ค่า Spread/Rollover จน CAGR, Sharpe และ Profit Factor ต่ำกว่าเกณฑ์ จึงคัดตกจากพอร์ต Multi-Asset",
    },
    {
        "id": "fxen_xngusd_d1_ema_raw",
        "name": "XNGUSD D1 Natural Gas EMA(10/40) Trend (Energy Raw Test)",
        "symbol": "XNGUSD",
        "timeframe": "D1",
        "source_ref": "Non-Stock 4-Pillar Lab (Yahoo NG=F Natural Gas, Spread 12 bps, Contango & Spike Whipsaw)",
        "reason_th": "ก๊าซธรรมชาติ XNGUSD มีความผันผวนกระโดดสูงสุดถึง 47.5% ต่อวันและมีฤดูกาลสลับขั้วรุนแรง ทำให้ระบบตามเทรนด์ EMA(10/40) พ่ายแพ้ OOS Sharpe (-0.41) และโดน Spread 12 bps กิน Edge จึงคัดตกและเลือกเฉพาะ UKOIL Brent ที่นิ่งและผ่านเกณฑ์กว่า",
    },
    {
        "id": "omni_btc_mr_h4_raw",
        "name": "BTCUSD H4 Standalone Mean Reversion (High-WR Trap Test)",
        "symbol": "BTCUSD",
        "timeframe": "H4",
        "source_ref": "Omni Swap-Free Lab (EMA360-Gated Keltner/RSI2 Mean Reversion on BTC H4, 640 Trades)",
        "reason_th": "บทเรียนสำคัญของ Mean Reversion บนคริปโต H4: แม้ Win Rate สูงถึง 61.9% แต่กำไรต่อไม้เล็กกว่าขาดทุนเมื่อโดนเทรนด์ลากสวน + ค่า Spread 8 bps กัดกินจน CAGR/Sharpe ติดลบหนัก จึงห้ามใช้ MR เดี่ยวๆ บน BTC H4 และให้ใช้แบบ Regime-Gated เสริม Trend เท่านั้น",
    },
    {
        "id": "omni_xptusd_d1_raw",
        "name": "XPTUSD D1 Platinum 3-Engine Gold Clone (Swap-Free Test)",
        "symbol": "XPTUSD",
        "timeframe": "D1",
        "source_ref": "Omni Swap-Free Lab (Yahoo PL=F Platinum Futures, Exness Swap-Free Metal Test)",
        "reason_th": "ทดสอบนำสูตร 3 เครื่องยนต์ของทองคำไปรันบนโลหะมีค่าปลอดสวอปอีกตัวอย่างแพลทินัม (XPTUSD) พบว่าโครงสร้างราคาแพลทินัมแกว่งไซด์เวย์ยาวและขาดแรงเทรนด์เชิงมหภาคแบบทองคำ ทำให้ผลทดสอบติดลบทั้ง IS และ OOS จึงคัดตกทันที",
    },
    {
        "id": "myth_sol_bb20_mr_h4_raw",
        "name": "SOLUSD H4 Naive Unfiltered Bollinger(20, 2.0) Mean-Reversion (Raw)",
        "symbol": "SOLUSD",
        "timeframe": "H4",
        "source_ref": "Apex-DNA Swap-Free Lab (SOLUSDT 4h 2020-2026, Spread 11 bps, Unfiltered Band Fade)",
        "reason_th": "การสวนกรอบ Bollinger(20, 2.0) แบบไม่กรองเทรนด์บน SOLUSD H4 โดนแรงกระชากเทรนด์แรงของคริปโตเบต้าสูง + ค่า Spread 11 bps กัดกินหนัก (748 ไม้, CAGR -7.65%, Sharpe -1.12, OOS -0.55, MaxDD -44.15%) จึงห้ามสวนกรอบดิบและเลือกใช้ Multi-Horizon Trend Ensemble แทน",
    },
    {
        "id": "myth_ustec_h1_ny_orb_raw",
        "name": "USTEC H1 Naive NY Open ORB + Overnight Drift (Raw CFD Test)",
        "symbol": "USTEC",
        "timeframe": "H1",
        "source_ref": "Apex-DNA Swap-Free Lab (NQ=F 1h, Spread 2 bps, Cash-Equity ORB Granularity Test)",
        "reason_th": "Edge ของ Opening Range Breakout 5 นาทีในหุ้นเงินสดไม่สามารถย่อข้ามมาใช้บนแท่ง H1 CFD พร้อมค่า Spread 2 bps ได้ (476 ไม้, CAGR -10.10%, Sharpe -1.23, OOS -1.00, MaxDD -24.87%) จึงคัดตกทันทีและคงการใช้ D1 Omni Hybrid บน USTEC แทน",
    },
    {
        "id": "myth_v2_premature_be_choke",
        "name": "Premature Break-Even Lock (BE+0.15xATR at +0.8xATR) on Discrete Trend Portfolio",
        "symbol": "MULTI",
        "timeframe": "MULTI",
        "is_v2_discrete_myth": True,
        "source_ref": "AlphaVault v2.00 Discrete Lab (Live Control Test vs v2_ma_quad_9y Clean Bar-Close Trail)",
        "reason_th": "การรีบล็อก BE+0.15xATR ที่กำไร +0.8xATR บนพอร์ต v2_ma_quad_9y สร้างภาพลวงตา Win Rate สูง (68.6%) แต่ตัดไม้ชนะก่อนวิ่งเทรนด์ ทำให้ Payoff พังทลายจาก 2.27 เหลือ 0.68, CAGR ร่วงจาก +79.5% เหลือ +60.4%, SR 1.40 -> 1.20, OO22 1.13 -> 0.60, MC95 แย่ลง (-47.2% -> -52.3%) และไม้พุ่ง 3,015 -> 4,900 (ผลรอบแรกที่ BE+0.15 บน base engine ร่วงหนักถึง +42.0%, Pay 0.87)",
    },
]


# ---------------------------------------------------------------------------
# Pure-Stdlib OHLC Loading & Technical Indicators
# ---------------------------------------------------------------------------
def load_ohlc_by_symbol() -> dict[str, list[dict[str, Any]]]:
    data: dict[str, list[dict[str, Any]]] = {}
    if not OHLC_CACHE_PATH.exists():
        return data
    with OHLC_CACHE_PATH.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        syms = sorted({c.split("__")[0] for c in (reader.fieldnames or []) if "__Close" in c})
        for s in syms:
            data[s] = []
        for row in reader:
            d = row.get("Date", "")
            if not d:
                continue
            for s in syms:
                try:
                    o = float(row.get(f"{s}__Open") or "nan")
                    h = float(row.get(f"{s}__High") or "nan")
                    l = float(row.get(f"{s}__Low") or "nan")
                    c = float(row.get(f"{s}__Close") or "nan")
                except ValueError:
                    continue
                if math.isnan(c) or c <= 0:
                    continue
                if math.isnan(o) or o <= 0:
                    prev_c = data[s][-1]["c"] if data[s] else c
                    o = prev_c if prev_c > 0 else c
                if math.isnan(h) or h <= 0:
                    h = max(o, c)
                else:
                    h = max(h, o, c)
                if math.isnan(l) or l <= 0:
                    l = min(o, c)
                else:
                    l = min(l, o, c)
                if h < l:
                    h, l = l, h
                data[s].append({"date": d, "o": o, "h": h, "l": l, "c": c})
    return data


def _http_get_json(url: str) -> Any:
    req = urllib.request.Request(url, headers={"User-Agent": "AlphaVaultMTF/1.0"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read().decode("utf-8"))


def _fetch_binance_klines(symbol: str, interval: str, start_iso: str, max_reqs: int = 46) -> list[dict[str, Any]]:
    start_ms = int(dt.datetime.fromisoformat(start_iso).replace(tzinfo=dt.timezone.utc).timestamp() * 1000)
    out: list[dict[str, Any]] = []
    cur = start_ms
    for _ in range(max_reqs):
        u = f"https://api.binance.com/api/v3/klines?symbol={symbol}&interval={interval}&startTime={cur}&limit=1000"
        arr = _http_get_json(u)
        if not arr:
            break
        for k in arr:
            ts = dt.datetime.fromtimestamp(k[0] / 1000.0, dt.timezone.utc).strftime("%Y-%m-%d %H:%M")
            o, h, l, c = float(k[1]), float(k[2]), float(k[3]), float(k[4])
            if o <= 0 or c <= 0:
                continue
            if h < l:
                h, l = l, h
            out.append({"date": ts, "o": o, "h": h, "l": l, "c": c})
        nxt = int(arr[-1][0]) + 1
        if len(arr) < 1000 or nxt <= cur:
            break
        cur = nxt
    return out


def _fetch_yahoo_1h(ticker: str) -> list[dict[str, Any]]:
    u = f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(ticker)}?interval=1h&range=729d"
    d = _http_get_json(u)["chart"]["result"][0]
    ts = d["timestamp"]
    q = d["indicators"]["quote"][0]
    out: list[dict[str, Any]] = []
    for i, t in enumerate(ts):
        o, h, l, c = q["open"][i], q["high"][i], q["low"][i], q["close"][i]
        if None in (o, h, l, c) or c <= 0 or o <= 0:
            continue
        fo, fh, fl, fc = float(o), float(h), float(l), float(c)
        if fh < fl:
            fh, fl = fl, fh
        ds = dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime("%Y-%m-%d %H:%M")
        out.append({"date": ds, "o": fo, "h": fh, "l": fl, "c": fc})
    return out


def _resample_weekly(daily_bars: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    cur_wk = None
    grp: list[dict[str, Any]] = []
    for b in daily_bars:
        wk = dt.date.fromisoformat(b["date"][:10]).isocalendar()[:2]
        if cur_wk is None:
            cur_wk = wk
        if wk != cur_wk:
            out.append({
                "date": grp[-1]["date"],
                "o": grp[0]["o"],
                "h": max(x["h"] for x in grp),
                "l": min(x["l"] for x in grp),
                "c": grp[-1]["c"],
            })
            grp = [b]
            cur_wk = wk
        else:
            grp.append(b)
    if grp:
        out.append({
            "date": grp[-1]["date"],
            "o": grp[0]["o"],
            "h": max(x["h"] for x in grp),
            "l": min(x["l"] for x in grp),
            "c": grp[-1]["c"],
        })
    return out


def load_or_fetch_mtf_ohlc(
    ohlc_d1: dict[str, list[dict[str, Any]]],
    force_fetch: bool = False,
) -> dict[tuple[str, str], list[dict[str, Any]]]:
    mtf: dict[tuple[str, str], list[dict[str, Any]]] = {}
    if MTF_CACHE_PATH.exists() and not force_fetch:
        with MTF_CACHE_PATH.open("r", encoding="utf-8", newline="") as f:
            reader = csv.DictReader(f)
            for row in reader:
                key = (row["symbol"], row["tf"])
                mtf.setdefault(key, []).append({
                    "date": row["date"],
                    "o": float(row["o"]),
                    "h": float(row["h"]),
                    "l": float(row["l"]),
                    "c": float(row["c"]),
                })
    else:
        specs = [
            (("XAUUSD", "M30"), lambda: _fetch_binance_klines("PAXGUSDT", "30m", "2024-06-01", 46)),
            (("BTCUSD", "M30"), lambda: _fetch_binance_klines("BTCUSDT", "30m", "2024-06-01", 46)),
            (("XAUUSD", "H1"), lambda: _fetch_yahoo_1h("GC=F")),
            (("USTEC", "H1"), lambda: _fetch_yahoo_1h("NQ=F")),
            (("XAUUSD", "H2"), lambda: _fetch_binance_klines("PAXGUSDT", "2h", "2022-01-01", 25)),
            (("XAUUSD", "H4"), lambda: _fetch_binance_klines("PAXGUSDT", "4h", "2020-09-01", 16)),
            (("BTCUSD", "H4"), lambda: _fetch_binance_klines("BTCUSDT", "4h", "2017-09-01", 25)),
        ]
        for key, fn in specs:
            try:
                bars = fn()
                if len(bars) >= 300:
                    mtf[key] = bars
            except Exception:
                pass
        if mtf:
            MTF_CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
            with MTF_CACHE_PATH.open("w", encoding="utf-8", newline="") as f:
                w = csv.writer(f)
                w.writerow(["symbol", "tf", "date", "o", "h", "l", "c"])
                for (sym, tf), bars in mtf.items():
                    for b in bars:
                        w.writerow([sym, tf, b["date"], b["o"], b["h"], b["l"], b["c"]])

    # Always provide Weekly resampled cleanly from local D1 cache
    if "BTCUSD" in ohlc_d1 and len(ohlc_d1["BTCUSD"]) >= 200:
        mtf[("BTCUSD", "W1")] = _resample_weekly(ohlc_d1["BTCUSD"])
    return mtf


def _fetch_yahoo_d1_stdlib(ysym: str, start: str = "2008-01-01") -> list[dict[str, Any]]:
    p1 = int(dt.datetime.fromisoformat(start).replace(tzinfo=dt.timezone.utc).timestamp())
    p2 = int(dt.datetime.now(dt.timezone.utc).timestamp()) + 86400
    u = f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(ysym)}?period1={p1}&period2={p2}&interval=1d"
    res = _http_get_json(u)["chart"]["result"][0]
    ts = res.get("timestamp") or []
    q = res["indicators"]["quote"][0]
    adj = (res["indicators"].get("adjclose") or [{}])[0].get("adjclose") or []
    out: list[dict[str, Any]] = []
    for i, t in enumerate(ts):
        o, h, l, c = q["open"][i], q["high"][i], q["low"][i], q["close"][i]
        ac = adj[i] if i < len(adj) else c
        if None in (o, h, l, c) or c <= 0 or o <= 0:
            continue
        fac = (float(ac) / float(c)) if (ac is not None and float(ac) > 0) else 1.0
        fo, fh, fl, fc = float(o) * fac, float(h) * fac, float(l) * fac, float(c) * fac
        if fh < fl:
            fh, fl = fl, fh
        fh = max(fh, fo, fc)
        fl = min(fl, fo, fc)
        out.append({
            "date": dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime("%Y-%m-%d"),
            "o": fo,
            "h": fh,
            "l": fl,
            "c": fc,
        })
    return out


def _invert_ohlc_bars(bars: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for b in bars:
        if min(b["o"], b["h"], b["l"], b["c"]) <= 0.0:
            continue
        out.append({
            "date": b["date"],
            "o": 1.0 / b["o"],
            "h": 1.0 / b["l"],
            "l": 1.0 / b["h"],
            "c": 1.0 / b["c"],
        })
    return out


def _ratio_ohlc_bars(num_bars: list[dict[str, Any]], den_bars: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Build synthetic clean CME cross OHLC (avoids Yahoo =X 40%+ O==C defect)."""
    dmap = {b["date"]: b for b in den_bars}
    out: list[dict[str, Any]] = []
    for a in num_bars:
        b = dmap.get(a["date"])
        if not b or min(a["o"], a["h"], a["l"], a["c"], b["o"], b["h"], b["l"], b["c"]) <= 0.0:
            continue
        o = a["o"] / b["o"]
        c = a["c"] / b["c"]
        b_mid = 0.5 * (b["o"] + b["c"])
        a_mid = 0.5 * (a["o"] + a["c"])
        h = max(o, c, a["h"] / b_mid, a_mid / b["l"])
        l = min(o, c, a["l"] / b_mid, a_mid / b["h"])
        if h < l:
            h, l = l, h
        out.append({"date": a["date"], "o": o, "h": h, "l": l, "c": c})
    return out


def load_or_fetch_extra_ohlc(force_fetch: bool = False) -> dict[tuple[str, str], list[dict[str, Any]]]:
    extra: dict[tuple[str, str], list[dict[str, Any]]] = {}
    if EXTRA_OHLC_CACHE_PATH.exists() and not force_fetch:
        with EXTRA_OHLC_CACHE_PATH.open("r", encoding="utf-8", newline="") as f:
            reader = csv.DictReader(f)
            for row in reader:
                key = (row["symbol"], row["tf"])
                extra.setdefault(key, []).append({
                    "date": row["date"],
                    "o": float(row["o"]),
                    "h": float(row["h"]),
                    "l": float(row["l"]),
                    "c": float(row["c"]),
                })

    def _bn_d1(bsym: str, start_iso: str) -> list[dict[str, Any]]:
        bars = _fetch_binance_klines(bsym, "1d", start_iso, max_reqs=6)
        for b in bars:
            b["date"] = b["date"][:10]
        return bars

    specs = [
        (("ETHUSD", "D1"), lambda: _bn_d1("ETHUSDT", "2017-08-17")),
        (("XRPUSD", "H4"), lambda: _fetch_binance_klines("XRPUSDT", "4h", "2018-05-04", max_reqs=26)),
        (("NVDA", "D1"), lambda: _fetch_yahoo_d1_stdlib("NVDA", "2008-01-01")),
        (("LLY", "D1"), lambda: _fetch_yahoo_d1_stdlib("LLY", "2008-01-01")),
        (("USDJPY_CME", "D1"), lambda: _invert_ohlc_bars(_fetch_yahoo_d1_stdlib("6J=F", "2008-01-01"))),
        (("UKOIL", "D1"), lambda: _fetch_yahoo_d1_stdlib("BZ=F", "2008-01-01")),
        (("XNGUSD", "D1"), lambda: _fetch_yahoo_d1_stdlib("NG=F", "2008-01-01")),
        (("XPTUSD", "D1"), lambda: _fetch_yahoo_d1_stdlib("PL=F", "2008-01-01")),
        (("BTCUSD", "H2"), lambda: _fetch_binance_klines("BTCUSDT", "2h", "2017-09-01", max_reqs=46)),
        (("ETHUSD", "H4"), lambda: _fetch_binance_klines("ETHUSDT", "4h", "2017-09-01", max_reqs=25)),
        (("BNBUSD", "D1"), lambda: _bn_d1("BNBUSDT", "2017-11-06")),
        (("SOLUSD", "D1"), lambda: _bn_d1("SOLUSDT", "2020-08-11")),
        (("SOLUSD", "H4"), lambda: _fetch_binance_klines("SOLUSDT", "4h", "2020-08-11", max_reqs=20)),
        (("XAUAUD_CME", "D1"), lambda: _ratio_ohlc_bars(_fetch_yahoo_d1_stdlib("GC=F", "2008-01-01"), _fetch_yahoo_d1_stdlib("6A=F", "2008-01-01"))),
        (("CHFJPY_CME", "D1"), lambda: _ratio_ohlc_bars(_fetch_yahoo_d1_stdlib("6S=F", "2008-01-01"), _fetch_yahoo_d1_stdlib("6J=F", "2008-01-01"))),
    ]
    fetched_new = False
    for key, fn in specs:
        if not force_fetch and key in extra and len(extra[key]) >= 300:
            continue
        try:
            bars = fn()
            if len(bars) >= 300:
                extra[key] = bars
                fetched_new = True
        except Exception:
            pass
    if extra and fetched_new:
        EXTRA_OHLC_CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
        with EXTRA_OHLC_CACHE_PATH.open("w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(["symbol", "tf", "date", "o", "h", "l", "c"])
            for (sym, tf), bars in extra.items():
                for b in bars:
                    w.writerow([sym, tf, b["date"], b["o"], b["h"], b["l"], b["c"]])
    return extra


def _yang_zhang_vol_tf(bars: list[dict[str, Any]], w: int, bpy: float) -> list[float]:
    n = len(bars)
    out = [0.20] * n
    if n <= w + 1:
        return out
    k = 0.34 / (1.34 + (w + 1.0) / (w - 1.0))
    lo = [0.0] * n
    oc = [0.0] * n
    rs = [0.0] * n
    for i in range(1, n):
        o, h, l, c, pc = bars[i]["o"], bars[i]["h"], bars[i]["l"], bars[i]["c"], bars[i - 1]["c"]
        if o <= 0 or c <= 0 or pc <= 0:
            continue
        lo[i] = math.log(o / pc)
        oc[i] = math.log(c / o)
        ho = math.log(max(h, o) / o)
        llo = math.log(min(l, o) / o)
        rs[i] = ho * (ho - oc[i]) + llo * (llo - oc[i])
    plo = [0.0] * (n + 1)
    plo2 = [0.0] * (n + 1)
    poc = [0.0] * (n + 1)
    poc2 = [0.0] * (n + 1)
    prs = [0.0] * (n + 1)
    for i in range(n):
        plo[i + 1] = plo[i] + lo[i]
        plo2[i + 1] = plo2[i] + lo[i] * lo[i]
        poc[i + 1] = poc[i] + oc[i]
        poc2[i + 1] = poc2[i] + oc[i] * oc[i]
        prs[i + 1] = prs[i] + rs[i]
    for i in range(w, n):
        s_lo = plo[i + 1] - plo[i + 1 - w]
        s_lo2 = plo2[i + 1] - plo2[i + 1 - w]
        s_oc = poc[i + 1] - poc[i + 1 - w]
        s_oc2 = poc2[i + 1] - poc2[i + 1 - w]
        ml = s_lo / w
        mo = s_oc / w
        vl = max(0.0, (s_lo2 - w * ml * ml) / (w - 1))
        vo = max(0.0, (s_oc2 - w * mo * mo) / (w - 1))
        var = max(1e-10, vl + k * vo + (1.0 - k) * ((prs[i + 1] - prs[i + 1 - w]) / w))
        out[i] = max(0.05, min(3.5, math.sqrt(var * bpy)))
    return out


def _c2c_vol_tf(rets: list[float], w: int, bpy: float) -> list[float]:
    n = len(rets)
    out = [0.20] * n
    if n <= w + 1:
        return out
    pr = [0.0] * (n + 1)
    pr2 = [0.0] * (n + 1)
    for i in range(n):
        pr[i + 1] = pr[i] + rets[i]
        pr2[i + 1] = pr2[i] + rets[i] * rets[i]
    for i in range(w, n):
        s = pr[i + 1] - pr[i + 1 - w]
        s2 = pr2[i + 1] - pr2[i + 1 - w]
        m = s / w
        var = max(1e-10, (s2 - w * m * m) / (w - 1))
        out[i] = max(0.05, min(3.5, math.sqrt(var * bpy)))
    return out


def _sma(vals: list[float], n: int) -> list[float]:
    out = [0.0] * len(vals)
    acc = 0.0
    for i, v in enumerate(vals):
        acc += v
        if i >= n:
            acc -= vals[i - n]
        out[i] = acc / n if i >= n - 1 else acc / (i + 1)
    return out


def _ema(vals: list[float], n: int) -> list[float]:
    out = [0.0] * len(vals)
    alpha = 2.0 / (n + 1.0)
    out[0] = vals[0]
    for i in range(1, len(vals)):
        out[i] = alpha * vals[i] + (1.0 - alpha) * out[i - 1]
    return out


def _wma(vals: list[float], n: int) -> list[float]:
    out = [0.0] * len(vals)
    denom = n * (n + 1.0) / 2.0
    for i in range(len(vals)):
        if i < n - 1:
            out[i] = vals[i]
        else:
            s = 0.0
            for j in range(n):
                s += vals[i - n + 1 + j] * (j + 1)
            out[i] = s / denom
    return out


def _hma(vals: list[float], n: int) -> list[float]:
    half = max(2, n // 2)
    sq = max(2, int(round(math.sqrt(n))))
    w1 = _wma(vals, half)
    w2 = _wma(vals, n)
    diff = [2.0 * a - b for a, b in zip(w1, w2)]
    return _wma(diff, sq)


def _atr(bars: list[dict[str, Any]], n: int = 14) -> list[float]:
    trs = [bars[0]["h"] - bars[0]["l"]]
    for i in range(1, len(bars)):
        pc = bars[i - 1]["c"]
        trs.append(max(bars[i]["h"] - bars[i]["l"], abs(bars[i]["h"] - pc), abs(bars[i]["l"] - pc)))
    out = [trs[0]]
    alpha = 1.0 / n
    for i in range(1, len(trs)):
        out.append(alpha * trs[i] + (1.0 - alpha) * out[-1])
    return out


def _rsi(closes: list[float], n: int = 2) -> list[float]:
    out = [50.0] * len(closes)
    up_e = 0.0
    dn_e = 0.0
    alpha = 1.0 / n
    for i in range(1, len(closes)):
        d = closes[i] - closes[i - 1]
        up = d if d > 0 else 0.0
        dn = -d if d < 0 else 0.0
        if i == 1:
            up_e, dn_e = up, dn
        else:
            up_e = alpha * up + (1.0 - alpha) * up_e
            dn_e = alpha * dn + (1.0 - alpha) * dn_e
        if dn_e < 1e-12:
            out[i] = 100.0 if up_e > 0 else 50.0
        else:
            out[i] = 100.0 - 100.0 / (1.0 + up_e / dn_e)
    return out


def _kama_and_er(closes: list[float], n: int = 20, fast: int = 2, slow: int = 30) -> tuple[list[float], list[float]]:
    length = len(closes)
    er = [0.0] * length
    kama = list(closes)
    f_sc = 2.0 / (fast + 1.0)
    s_sc = 2.0 / (slow + 1.0)
    diffs = [0.0] * length
    for i in range(1, length):
        diffs[i] = abs(closes[i] - closes[i - 1])
    vol_sum = 0.0
    for i in range(1, length):
        vol_sum += diffs[i]
        if i > n:
            vol_sum -= diffs[i - n]
        if i >= n and vol_sum > 1e-12:
            ch = abs(closes[i] - closes[i - n])
            er[i] = min(1.0, ch / vol_sum)
            sc = (er[i] * (f_sc - s_sc) + s_sc) ** 2
            kama[i] = kama[i - 1] + sc * (closes[i] - kama[i - 1])
    return kama, er


def _ehlers_ss(closes: list[float], period: int = 20) -> list[float]:
    a1 = math.exp(-1.414 * math.pi / period)
    b1 = 2.0 * a1 * math.cos(1.414 * math.pi / period)
    c2 = b1
    c3 = -a1 * a1
    c1 = 1.0 - c2 - c3
    out = list(closes)
    for i in range(2, len(closes)):
        out[i] = c1 * (closes[i] + closes[i - 1]) / 2.0 + c2 * out[i - 1] + c3 * out[i - 2]
    return out


def _supertrend_dir(bars: list[dict[str, Any]], atr_len: int = 10, mult: float = 3.0) -> list[int]:
    a = _atr(bars, atr_len)
    n = len(bars)
    ub = [(bars[i]["h"] + bars[i]["l"]) / 2.0 + mult * a[i] for i in range(n)]
    lb = [(bars[i]["h"] + bars[i]["l"]) / 2.0 - mult * a[i] for i in range(n)]
    dirs = [1] * n
    for i in range(1, n):
        pc = bars[i - 1]["c"]
        if lb[i] < lb[i - 1] and pc > lb[i - 1]:
            lb[i] = lb[i - 1]
        if ub[i] > ub[i - 1] and pc < ub[i - 1]:
            ub[i] = ub[i - 1]
        c = bars[i]["c"]
        if dirs[i - 1] == 1:
            dirs[i] = -1 if c < lb[i] else 1
        else:
            dirs[i] = 1 if c > ub[i] else -1
    return dirs


def _adx(bars: list[dict[str, Any]], n: int = 14) -> tuple[list[float], list[float], list[float]]:
    length = len(bars)
    pdm = [0.0] * length
    ndm = [0.0] * length
    for i in range(1, length):
        up = bars[i]["h"] - bars[i - 1]["h"]
        dn = bars[i - 1]["l"] - bars[i]["l"]
        pdm[i] = up if (up > dn and up > 0) else 0.0
        ndm[i] = dn if (dn > up and dn > 0) else 0.0
    a = _atr(bars, n)
    alpha = 1.0 / n
    ps, ns = pdm[0], ndm[0]
    pdi = [0.0] * length
    ndi = [0.0] * length
    dx = [0.0] * length
    for i in range(1, length):
        ps = alpha * pdm[i] + (1.0 - alpha) * ps
        ns = alpha * ndm[i] + (1.0 - alpha) * ns
        av = max(a[i], 1e-12)
        pdi[i] = 100.0 * ps / av
        ndi[i] = 100.0 * ns / av
        denom = pdi[i] + ndi[i]
        dx[i] = 100.0 * abs(pdi[i] - ndi[i]) / denom if denom > 1e-12 else 0.0
    adx = [0.0] * length
    for i in range(1, length):
        adx[i] = alpha * dx[i] + (1.0 - alpha) * adx[i - 1]
    return adx, pdi, ndi


def _rolling_var(vals: list[float], n: int) -> list[float]:
    out = [0.0] * len(vals)
    s1 = 0.0
    s2 = 0.0
    for i, v in enumerate(vals):
        s1 += v
        s2 += v * v
        if i >= n:
            old = vals[i - n]
            s1 -= old
            s2 -= old * old
        cnt = n if i >= n - 1 else (i + 1)
        if cnt > 1:
            mean = s1 / cnt
            var = max(0.0, (s2 - cnt * mean * mean) / (cnt - 1))
            out[i] = var
    return out


def _yang_zhang_vol(bars: list[dict[str, Any]], n: int = 20) -> list[float]:
    length = len(bars)
    lo = [0.0] * length
    lc = [0.0] * length
    rs = [0.0] * length
    for i in range(length):
        b = bars[i]
        if i > 0:
            lo[i] = math.log(max(b["o"] / bars[i - 1]["c"], 1e-6))
        oc = math.log(max(b["c"] / b["o"], 1e-6))
        ho = math.log(max(b["h"] / b["o"], 1e-6))
        lo_o = math.log(max(b["l"] / b["o"], 1e-6))
        lc[i] = oc
        rs[i] = ho * (ho - oc) + lo_o * (lo_o - oc)
    vo = _rolling_var(lo, n)
    vc = _rolling_var(lc, n)
    rs_m = _sma(rs, n)
    k = 0.34 / (1.34 + (n + 1.0) / (n - 1.0))
    out = [0.20] * length
    for i in range(length):
        yz = vo[i] + k * vc[i] + (1.0 - k) * rs_m[i]
        if i >= n and yz > 1e-9:
            out[i] = max(0.05, min(3.0, math.sqrt(yz * 252.0)))
        elif i > 0:
            out[i] = out[i - 1]
    return out


def _c2c_vol(rets: list[float], n: int = 20) -> list[float]:
    rv = _rolling_var(rets, n)
    out = [0.20] * len(rets)
    for i in range(len(rets)):
        if i >= n and rv[i] > 1e-9:
            out[i] = max(0.05, min(3.0, math.sqrt(rv[i] * 252.0)))
        elif i > 0:
            out[i] = out[i - 1]
    return out


def _ibs_list(bars: list[dict[str, Any]]) -> list[float]:
    out = []
    for b in bars:
        rng = b["h"] - b["l"]
        out.append((b["c"] - b["l"]) / rng if rng > 1e-12 else 0.5)
    return out


def _choppiness(bars: list[dict[str, Any]], n: int = 14) -> list[float]:
    length = len(bars)
    out = [50.0] * length
    trs = [bars[0]["h"] - bars[0]["l"]]
    for i in range(1, length):
        pc = bars[i - 1]["c"]
        trs.append(max(bars[i]["h"] - bars[i]["l"], abs(bars[i]["h"] - pc), abs(bars[i]["l"] - pc)))
    denom_log = math.log10(max(n, 2))
    for i in range(n, length):
        tr_sum = sum(trs[i - n + 1 : i + 1])
        hh = max(bars[k]["h"] for k in range(i - n + 1, i + 1))
        ll = min(bars[k]["l"] for k in range(i - n + 1, i + 1))
        rng = hh - ll
        if rng > 1e-12 and tr_sum > 0.0:
            out[i] = max(0.0, min(100.0, 100.0 * math.log10(max(tr_sum / rng, 1.0)) / denom_log))
    return out


def _parkinson_rv(bars: list[dict[str, Any]], w: int = 10) -> list[float]:
    length = len(bars)
    out = [0.01] * length
    k_coef = 1.0 / (4.0 * w * math.log(2.0))
    sq = [0.0] * length
    for i in range(length):
        h, l = bars[i]["h"], bars[i]["l"]
        if h > l > 0.0:
            r = math.log(h / l)
            sq[i] = r * r
    acc = 0.0
    for i in range(length):
        acc += sq[i]
        if i >= w:
            acc -= sq[i - w]
        if i >= w - 1:
            out[i] = math.sqrt(max(acc * k_coef, 1e-12))
    return out


def _bb_bands(closes: list[float], n: int = 20, mult: float = 2.0) -> tuple[list[float], list[float], list[float]]:
    length = len(closes)
    mid = _sma(closes, n)
    up = list(mid)
    lo = list(mid)
    s1 = 0.0
    s2 = 0.0
    for i, c in enumerate(closes):
        s1 += c
        s2 += c * c
        if i >= n:
            old = closes[i - n]
            s1 -= old
            s2 -= old * old
        if i >= n - 1:
            m = s1 / n
            sd = math.sqrt(max(0.0, s2 / n - m * m))
            up[i] = m + mult * sd
            lo[i] = m - mult * sd
    return mid, up, lo


def _is_uk_dst(d_str: str) -> bool:
    """Deterministic UK BST check: last Sunday of March 01:00 UTC to last Sunday of October 01:00 UTC."""
    y, m, day = int(d_str[0:4]), int(d_str[5:7]), int(d_str[8:10])
    hr = int(d_str[11:13]) if len(d_str) >= 13 else 0
    if m < 3 or m > 10:
        return False
    if 3 < m < 10:
        return True
    dow = dt.date(y, m, 31).weekday()
    last_sun = 31 - ((dow + 1) % 7)
    if m == 3:
        return (day > last_sun) or (day == last_sun and hr >= 1)
    return (day < last_sun) or (day == last_sun and hr < 1)


def _is_us_dst(d_str: str) -> bool:
    """Deterministic US EDT check: 2nd Sunday of March 07:00 UTC to 1st Sunday of November 06:00 UTC."""
    y, m, day = int(d_str[0:4]), int(d_str[5:7]), int(d_str[8:10])
    hr = int(d_str[11:13]) if len(d_str) >= 13 else 0
    if m < 3 or m > 11:
        return False
    if 3 < m < 11:
        return True
    if m == 3:
        first_sun = 1 + ((6 - dt.date(y, 3, 1).weekday()) % 7)
        second_sun = first_sun + 7
        return (day > second_sun) or (day == second_sun and hr >= 7)
    first_sun = 1 + ((6 - dt.date(y, 11, 1).weekday()) % 7)
    return (day < first_sun) or (day == first_sun and hr < 6)


# ---------------------------------------------------------------------------
# Signal Generators (Strictly Causal — decided at Close[t], applied at t+1)
# ---------------------------------------------------------------------------
def generate_signal_series(strat_id: str, bars: list[dict[str, Any]]) -> list[float]:
    n = len(bars)
    closes = [b["c"] for b in bars]
    highs = [b["h"] for b in bars]
    lows = [b["l"] for b in bars]
    sig = [0.0] * n

    if strat_id == "hull_hma_btc":
        hma = _hma(closes, 55)
        sma200 = _sma(closes, 200)
        for i in range(200, n):
            slope_up = hma[i] > hma[i - 1]
            if slope_up and closes[i] > sma200[i]:
                sig[i] = 1.0
            elif (not slope_up) and closes[i] < sma200[i]:
                sig[i] = -0.60
        return sig

    if strat_id == "cppi_pyramid_btc":
        e20 = _ema(closes, 20)
        e60 = _ema(closes, 60)
        sma200 = _sma(closes, 200)
        for i in range(200, n):
            if closes[i] > e60[i] and closes[i] > sma200[i]:
                hi50 = max(highs[i - 50 : i])
                if closes[i] > hi50 and e20[i] > e60[i]:
                    sig[i] = 1.35
                elif closes[i] > e20[i] and e20[i] > e60[i]:
                    sig[i] = 1.05
                else:
                    sig[i] = 0.80
        return sig

    if strat_id == "keltner_brk_btc":
        e20 = _ema(closes, 20)
        a20 = _atr(bars, 20)
        sma150 = _sma(closes, 150)
        pos = 0.0
        trail = 0.0
        for i in range(150, n):
            if pos == 0.0:
                if closes[i] > e20[i] + 1.8 * a20[i] and closes[i] > sma150[i]:
                    pos = 1.0
                    trail = closes[i] - 3.2 * a20[i]
            else:
                trail = max(trail, closes[i] - 3.5 * a20[i])
                if closes[i] < trail or closes[i] < e20[i] - 1.0 * a20[i]:
                    pos = 0.0
            sig[i] = pos
        return sig

    if strat_id == "kama_yz_trend":
        kama, er = _kama_and_er(closes, 20, 2, 30)
        sma200 = _sma(closes, 200)
        pos = 0.0
        for i in range(200, n):
            if pos == 0.0:
                if closes[i] > kama[i] and closes[i] > sma200[i] and er[i] > 0.22:
                    pos = 1.0
                elif closes[i] < kama[i] and closes[i] < sma200[i] and er[i] > 0.28:
                    pos = -0.70
            elif pos > 0.0 and closes[i] < kama[i]:
                pos = 0.0
            elif pos < 0.0 and closes[i] > kama[i]:
                pos = 0.0
            sig[i] = pos
        return sig

    if strat_id == "ehlers_ss_btc":
        sf = _ehlers_ss(closes, 20)
        ss = _ehlers_ss(closes, 80)
        for i in range(127, n):
            roc126 = closes[i] / closes[i - 126] - 1.0
            if sf[i] > ss[i] and closes[i] > sf[i] and roc126 > 0.0:
                sig[i] = 1.0
            elif sf[i] < ss[i] and closes[i] < sf[i] and roc126 < 0.0:
                sig[i] = -0.65
        return sig

    if strat_id == "bk_yz_tsmom":
        rets = [0.0] + [closes[i] / closes[i - 1] - 1.0 for i in range(1, n)]
        for i in range(252, n):
            ts_sum = 0.0
            for w in (21, 63, 126, 252):
                seg = rets[i - w + 1 : i + 1]
                m = sum(seg) / w
                var = sum((x - m) ** 2 for x in seg) / max(1, w - 1)
                sd = math.sqrt(var)
                if sd > 1e-12:
                    ts_sum += (m / sd) * math.sqrt(w)
            t_avg = ts_sum / 4.0
            sig[i] = max(-1.0, min(1.0, t_avg / 1.5))
        return sig

    if strat_id == "ibs_crsi2_ustec":
        ibs = _ibs_list(bars)
        r2 = _rsi(closes, 2)
        sma200 = _sma(closes, 200)
        pos = 0.0
        for i in range(200, n):
            crsi = 0.5 * (r2[i] + r2[i - 1])
            if pos == 0.0:
                if closes[i] > sma200[i] and (ibs[i] < 0.22 or crsi < 22.0):
                    pos = 1.0
            else:
                if closes[i] > highs[i - 1] or ibs[i] > 0.78:
                    pos = 0.0
            sig[i] = pos
        return sig

    if strat_id == "xau_dual_tom_hyb":
        sma200 = _sma(closes, 200)
        ibs = _ibs_list(bars)
        for i in range(200, n):
            roc63 = closes[i] / closes[i - 63] - 1.0
            roc189 = closes[i] / closes[i - 189] - 1.0
            if closes[i] > sma200[i] and (roc63 > 0.0 or roc189 > 0.0):
                day = int(bars[i]["date"].split("-")[2])
                w = 0.85
                if roc63 > 0.0 and roc189 > 0.0:
                    w = 1.15
                if ibs[i] < 0.25:
                    w = 1.30
                if day >= 27 or day <= 4:
                    w = 1.40
                sig[i] = w
        return sig

    if strat_id == "dual_er_switcher":
        kama, er = _kama_and_er(closes, 20, 2, 30)
        ibs = _ibs_list(bars)
        r2 = _rsi(closes, 2)
        sma200 = _sma(closes, 200)
        for i in range(200, n):
            if closes[i] > sma200[i]:
                if er[i] >= 0.28 and closes[i] > kama[i]:
                    sig[i] = 1.0
                elif er[i] < 0.28:
                    if ibs[i] < 0.25 or r2[i] < 20.0:
                        sig[i] = 1.20
                    elif closes[i] > kama[i]:
                        sig[i] = 0.55
        return sig

    if strat_id == "supertrend_roc":
        dirs = _supertrend_dir(bars, 10, 3.0)
        for i in range(64, n):
            roc63 = closes[i] / closes[i - 63] - 1.0
            if dirs[i] == 1 and roc63 > 0.0:
                sig[i] = 1.0
        return sig

    # 6 Original AlphaVault-Invented Bidirectional Long+Short Strategies
    if strat_id == "av_hma_squeeze_ls":
        hm34 = _hma(closes, 34)
        hm89 = _hma(closes, 89)
        s150 = _sma(closes, 150)
        s200 = _sma(closes, 200)
        yz10 = _yang_zhang_vol(bars, 10)
        yz60 = _yang_zhang_vol(bars, 60)
        for i in range(200, n):
            sq = yz10[i] / max(yz60[i], 0.05)
            boost = 1.35 if sq < 0.85 else (0.75 if sq > 1.65 else 1.0)
            if hm34[i] > hm34[i - 1] and hm34[i] > hm89[i] and closes[i] > s150[i]:
                sig[i] = 1.15 * boost
            elif hm34[i] < hm34[i - 1] and hm34[i] < hm89[i] and closes[i] < s150[i]:
                sig[i] = -0.95 * boost
            elif hm34[i] > hm34[i - 1] and closes[i] > s200[i]:
                sig[i] = 0.65
        return sig

    if strat_id == "av_asym_brk_ls":
        e15 = _ema(closes, 15)
        e50 = _ema(closes, 50)
        s200 = _sma(closes, 200)
        a14 = _atr(bars, 14)
        yz10 = _yang_zhang_vol(bars, 10)
        yz20 = _yang_zhang_vol(bars, 20)
        state = 0
        trail = 0.0
        for i in range(200, n):
            hi20 = max(highs[i - 20 : i])
            hi55 = max(highs[i - 55 : i])
            lo15 = min(lows[i - 15 : i])
            lo40 = min(lows[i - 40 : i])
            roc63 = closes[i] / closes[i - 63] - 1.0
            roc21 = closes[i] / closes[i - 21] - 1.0
            if state == 0:
                if closes[i] > hi20 and closes[i] > e50[i]:
                    state = 1
                    trail = closes[i] - 3.2 * a14[i]
                elif closes[i] < lo15 and closes[i] < e50[i] and roc21 < 0.0 and yz10[i] >= yz20[i] * 0.9:
                    state = -1
                    trail = closes[i] + 2.5 * a14[i]
            elif state == 1:
                trail = max(trail, closes[i] - 3.2 * a14[i])
                if closes[i] < trail:
                    state = -1 if (closes[i] < lo15 and closes[i] < e50[i] and roc21 < 0.0) else 0
                    if state == -1:
                        trail = closes[i] + 2.5 * a14[i]
            else:
                trail = min(trail, closes[i] + 2.5 * a14[i])
                if closes[i] > trail or closes[i] > e15[i]:
                    state = 1 if (closes[i] > hi20 and closes[i] > e50[i]) else 0
                    if state == 1:
                        trail = closes[i] - 3.2 * a14[i]
            if state == 1:
                sig[i] = 1.45 if (closes[i] > hi55 and roc63 > 0.0) else (1.15 if closes[i] > s200[i] else 0.75)
            elif state == -1:
                sig[i] = -1.25 if (closes[i] < lo40 and closes[i] < s200[i]) else -0.85
        return sig

    if strat_id == "av_vel_accel_ls":
        e12 = _ema(closes, 12)
        e36 = _ema(closes, 36)
        a20 = _atr(bars, 20)
        s100 = _sma(closes, 100)
        z = [(e12[i] - e36[i]) / max(a20[i], 1e-6) for i in range(n)]
        for i in range(200, n):
            acc = z[i] - z[i - 5]
            if z[i] > 0.20:
                sig[i] = 1.45 if (acc > 0.0 and closes[i] > s100[i]) else 0.85
            elif z[i] < -0.25 and closes[i] < s100[i]:
                sig[i] = -1.15 if acc < 0.0 else (-0.55 if z[i] < -1.0 else 0.0)
        return sig

    if strat_id in ("av_apex_3eng_jpy_ls", "av_apex_3eng_jpy_raw"):
        e20 = _ema(closes, 20)
        e80 = _ema(closes, 80)
        s200 = _sma(closes, 200)
        ibs = _ibs_list(bars)
        r2 = _rsi(closes, 2)
        for i in range(200, n):
            hi40 = max(highs[i - 40 : i])
            lo40 = min(lows[i - 40 : i])
            don = ((closes[i] - lo40) / max(hi40 - lo40, 1e-6)) * 2.0 - 1.0
            tr = (0.7 if e20[i] > e80[i] else -0.7) + (0.45 if closes[i] > s200[i] else -0.45)
            if closes[i] > s200[i] and (ibs[i] < 0.25 or r2[i] < 20.0):
                exh = 0.55
            elif closes[i] < s200[i] and (ibs[i] > 0.75 or r2[i] > 82.0):
                exh = -0.55
            else:
                exh = 0.0
            raw = 0.55 * tr + 0.50 * don + exh
            sig[i] = max(-1.35, min(1.50, raw)) if abs(raw) >= 0.20 else 0.0
        return sig

    if strat_id == "av_nasdaq_convex_ls":
        s200 = _sma(closes, 200)
        e10 = _ema(closes, 10)
        e20 = _ema(closes, 20)
        e30 = _ema(closes, 30)
        ibs = _ibs_list(bars)
        r2 = _rsi(closes, 2)
        yz10 = _yang_zhang_vol(bars, 10)
        yz60 = _yang_zhang_vol(bars, 60)
        for i in range(200, n):
            crsi = 0.5 * (r2[i] + r2[i - 1])
            roc21 = closes[i] / closes[i - 21] - 1.0
            if closes[i] > s200[i]:
                w = 0.90
                if yz10[i] < yz60[i]:
                    w = 1.15
                if ibs[i] < 0.25 or crsi < 22.0:
                    w = 1.45
                sig[i] = w
            else:
                if e10[i] < e30[i] and roc21 < 0.0 and ibs[i] > 0.25 and r2[i] > 15.0:
                    sig[i] = -1.15 if (ibs[i] > 0.72 or r2[i] > 80.0) else -0.85
                elif closes[i] > e20[i] and ibs[i] < 0.20:
                    sig[i] = 0.50
        return sig

    if strat_id == "av_gold_super_ls":
        s200 = _sma(closes, 200)
        e20 = _ema(closes, 20)
        ibs = _ibs_list(bars)
        st = _supertrend_dir(bars, 10, 3.0)
        for i in range(200, n):
            roc63 = closes[i] / closes[i - 63] - 1.0
            roc189 = closes[i] / closes[i - 189] - 1.0
            lo40 = min(lows[i - 40 : i])
            day = int(bars[i]["date"].split("-")[2])
            if closes[i] > s200[i] and (roc63 > 0.0 or roc189 > 0.0):
                w = 0.90
                if roc63 > 0.0 and roc189 > 0.0:
                    w = 1.20
                if ibs[i] < 0.25:
                    w = 1.35
                if day >= 27 or day <= 4:
                    w = 1.45
                sig[i] = w
            elif closes[i] < s200[i] and st[i] == -1 and roc63 < -0.04 and closes[i] < e20[i]:
                sig[i] = -1.10 if closes[i] < lo40 else -0.80
        return sig

    # Rejected Myths (computed strictly on identical causal engine)
    if strat_id == "turtle_soup_raw":
        pos = 0.0
        hold = 0
        for i in range(25, n):
            hi20 = max(highs[i - 20 : i])
            lo20 = min(lows[i - 20 : i])
            if pos == 0.0:
                if lows[i] < lo20 and closes[i] > lo20:
                    pos = 1.0
                    hold = 0
                elif highs[i] > hi20 and closes[i] < hi20:
                    pos = -1.0
                    hold = 0
            else:
                hold += 1
                if hold >= 5:
                    pos = 0.0
            sig[i] = pos
        return sig

    if strat_id == "crabel_nr7_raw":
        rng = [bars[i]["h"] - bars[i]["l"] for i in range(n)]
        sma100 = _sma(closes, 100)
        pos = 0.0
        hold = 0
        for i in range(100, n):
            nr7_prev = rng[i - 1] <= min(rng[i - 7 : i])
            if pos == 0.0:
                if nr7_prev and closes[i] > highs[i - 1] and closes[i] > sma100[i]:
                    pos = 1.0
                    hold = 0
            else:
                hold += 1
                if closes[i] < lows[i - 1] or hold >= 10:
                    pos = 0.0
            sig[i] = pos
        return sig

    if strat_id == "raschke_holy_grail_raw":
        adx, pdi, ndi = _adx(bars, 14)
        e20 = _ema(closes, 20)
        e50 = _ema(closes, 50)
        a14 = _atr(bars, 14)
        pos = 0.0
        trail = 0.0
        for i in range(60, n):
            if pos == 0.0:
                if adx[i] > 22.0 and pdi[i] > ndi[i] and e20[i] > e50[i] and lows[i] <= e20[i] * 1.003 and closes[i] > e20[i]:
                    pos = 1.0
                    trail = closes[i] - 2.8 * a14[i]
            else:
                trail = max(trail, closes[i] - 3.0 * a14[i])
                if closes[i] < trail or closes[i] < e50[i]:
                    pos = 0.0
            sig[i] = pos
        return sig

    if strat_id == "lw_range_raw":
        sma100 = _sma(closes, 100)
        pos = 0.0
        hold = 0
        for i in range(100, n):
            prev_rng = highs[i - 1] - lows[i - 1]
            if pos == 0.0:
                if closes[i] > bars[i]["o"] + 0.5 * prev_rng and closes[i] > sma100[i]:
                    pos = 1.0
                    hold = 0
            else:
                hold += 1
                if hold >= 5 or closes[i] < sma100[i]:
                    pos = 0.0
            sig[i] = pos
        return sig

    # 6 Multi-Timeframe Original L+S Strategies (M30, H1, H2, H4, W1)
    if strat_id in ("mtf_xau_m30_brk_ls", "mtf_xau_h2_brk_ls", "mtf_xau_h4_brk_ls"):
        if strat_id == "mtf_xau_m30_brk_ls":
            hi_len, lo_len, ema_g, atr_l, tr_l, tr_s, s_w = 192, 144, 480, 48, 7.0, 5.5, -0.90
        elif strat_id == "mtf_xau_h2_brk_ls":
            hi_len, lo_len, ema_g, atr_l, tr_l, tr_s, s_w = 90, 60, 400, 20, 5.2, 4.0, -0.95
        else:
            hi_len, lo_len, ema_g, atr_l, tr_l, tr_s, s_w = 60, 45, 300, 20, 5.0, 3.8, -0.95
        eg = _ema(closes, ema_g)
        aa = _atr(bars, atr_l)
        st = 0
        trail = 0.0
        st0 = max(hi_len, ema_g) + 2
        for i in range(st0, n):
            hi = max(highs[i - hi_len : i])
            lo = min(lows[i - lo_len : i])
            if st == 0:
                if closes[i] > hi and closes[i] > eg[i]:
                    st = 1
                    trail = closes[i] - tr_l * aa[i]
                elif closes[i] < lo and closes[i] < eg[i]:
                    st = -1
                    trail = closes[i] + tr_s * aa[i]
            elif st == 1:
                trail = max(trail, closes[i] - tr_l * aa[i])
                if closes[i] < trail:
                    if strat_id != "mtf_xau_m30_brk_ls" and closes[i] < lo and closes[i] < eg[i]:
                        st = -1
                        trail = closes[i] + tr_s * aa[i]
                    else:
                        st = 0
            else:
                trail = min(trail, closes[i] + tr_s * aa[i])
                if closes[i] > trail:
                    if strat_id != "mtf_xau_m30_brk_ls" and closes[i] > hi and closes[i] > eg[i]:
                        st = 1
                        trail = closes[i] - tr_l * aa[i]
                    else:
                        st = 0
            sig[i] = 1.25 if st == 1 else (s_w if st == -1 else 0.0)
        return sig

    if strat_id == "mtf_xau_h1_vel_ls":
        ef = _ema(closes, 24)
        es = _ema(closes, 144)
        sm = _sma(closes, 300)
        a20 = _atr(bars, 20)
        z = [(ef[i] - es[i]) / max(a20[i], 1e-6) for i in range(n)]
        for i in range(302, n):
            acc = z[i] - z[i - 8]
            if z[i] > 0.35 and closes[i] > sm[i]:
                sig[i] = 1.35 if acc > 0.0 else 0.80
            elif z[i] < -0.35 and closes[i] < sm[i]:
                sig[i] = -1.10 if acc < 0.0 else -0.50
        return sig

    if strat_id == "mtf_btc_h4_hull_ls":
        h120 = _hma(closes, 120)
        h300 = _hma(closes, 300)
        s720 = _sma(closes, 720)
        for i in range(725, n):
            roc360 = closes[i] / closes[i - 360] - 1.0
            if h120[i] > h120[i - 1] and h120[i] > h300[i] and closes[i] > s720[i]:
                sig[i] = 1.35 if roc360 > 0.0 else 0.90
            elif h120[i] < h120[i - 1] and h120[i] < h300[i] and closes[i] < s720[i]:
                sig[i] = -0.95
            elif h120[i] > h120[i - 1] and closes[i] > s720[i]:
                sig[i] = 0.65
        return sig

    if strat_id == "mtf_btc_w1_hull_ls":
        d0 = dt.date.fromisoformat(bars[0]["date"][:10])
        d1 = dt.date.fromisoformat(bars[-1]["date"][:10])
        bpy = n / max((d1 - d0).days / 365.25, 0.5)
        hf = _hma(closes, 8)
        hs = _hma(closes, 21)
        sm = _sma(closes, 52)
        vf = _yang_zhang_vol_tf(bars, 10, bpy)
        vs = _yang_zhang_vol_tf(bars, 30, bpy)
        for i in range(52, n):
            sq = vf[i] / max(vs[i], 0.05)
            boost = 1.30 if sq < 0.85 else (0.75 if sq > 1.65 else 1.0)
            if hf[i] > hf[i - 1] and hf[i] > hs[i] and closes[i] > sm[i]:
                sig[i] = 1.15 * boost
            elif hf[i] < hf[i - 1] and hf[i] < hs[i] and closes[i] < sm[i]:
                sig[i] = -0.95 * boost
            elif hf[i] > hf[i - 1] and closes[i] > sm[i]:
                sig[i] = 0.60
        return sig

    # 2 Intraday Rejected Myths
    if strat_id == "btc_m30_ema_raw":
        ef = _ema(closes, 96)
        es = _ema(closes, 336)
        eg = _ema(closes, 960)
        a20 = _atr(bars, 20)
        st = 0
        for i in range(962, n):
            if st <= 0 and ef[i] > es[i] + 0.5 * a20[i] and closes[i] > eg[i]:
                st = 1
            elif st >= 0 and ef[i] < es[i] - 0.5 * a20[i] and closes[i] < eg[i]:
                st = -1
            elif st == 1 and closes[i] < es[i] - 0.5 * a20[i]:
                st = 0
            elif st == -1 and closes[i] > es[i] + 0.5 * a20[i]:
                st = 0
            sig[i] = 1.25 if st == 1 else (-0.95 if st == -1 else 0.0)
        return sig

    if strat_id == "ustec_h1_brk_raw":
        eg = _ema(closes, 480)
        a20 = _atr(bars, 20)
        st = 0
        trail = 0.0
        for i in range(482, n):
            hi = max(highs[i - 120 : i])
            lo = min(lows[i - 84 : i])
            if st == 0:
                if closes[i] > hi and closes[i] > eg[i]:
                    st = 1
                    trail = closes[i] - 5.5 * a20[i]
                elif closes[i] < lo and closes[i] < eg[i]:
                    st = -1
                    trail = closes[i] + 4.0 * a20[i]
            elif st == 1:
                trail = max(trail, closes[i] - 5.5 * a20[i])
                if closes[i] < trail:
                    st = -1 if (closes[i] < lo and closes[i] < eg[i]) else 0
                    if st == -1:
                        trail = closes[i] + 4.0 * a20[i]
            else:
                trail = min(trail, closes[i] + 4.0 * a20[i])
                if closes[i] > trail:
                    st = 1 if (closes[i] > hi and closes[i] > eg[i]) else 0
                    if st == 1:
                        trail = closes[i] - 5.5 * a20[i]
            sig[i] = 1.25 if st == 1 else (-0.95 if st == -1 else 0.0)
        return sig

    # -----------------------------------------------------------------------
    # 8 All-Regime Multi-Engine Suite Signal Generators (Strictly Causal)
    # -----------------------------------------------------------------------
    if strat_id == "ar_trap_fade_btc_h4":
        opens = [b["o"] for b in bars]
        a14 = _atr(bars, 14)
        e200 = _ema(closes, 200)
        _, er20 = _kama_and_er(closes, 20)
        chop14 = _choppiness(bars, 14)
        st = 0
        trail = 0.0
        for i in range(205, n):
            hh = max(highs[i - 26 : i - 1])
            ll = min(lows[i - 26 : i - 1])
            mid = 0.5 * (hh + ll)
            if st == 0:
                if (highs[i] - lows[i]) <= 2.2 * a14[i] and er20[i] <= 0.40 and chop14[i] >= 46.0:
                    if (lows[i - 1] < ll or lows[i - 2] < ll) and closes[i] > ll and closes[i] > opens[i] and (mid - closes[i]) >= 0.8 * a14[i] and closes[i] > e200[i]:
                        st = 1
                        trail = closes[i] - 3.5 * a14[i]
                    elif (highs[i - 1] > hh or highs[i - 2] > hh) and closes[i] < hh and closes[i] < opens[i] and (closes[i] - mid) >= 0.8 * a14[i] and closes[i] < e200[i]:
                        st = -1
                        trail = closes[i] + 3.0 * a14[i]
            elif st == 1:
                trail = max(trail, closes[i] - 3.5 * a14[i])
                if closes[i] < trail or closes[i] < e200[i]:
                    st = 0
            else:
                trail = min(trail, closes[i] + 3.0 * a14[i])
                if closes[i] > trail or closes[i] > e200[i]:
                    st = 0
            sig[i] = 1.25 if st == 1 else (-0.95 if st == -1 else 0.0)
        return sig

    if strat_id == "ar_crash_crisis_btc_h4":
        opens = [b["o"] for b in bars]
        a5 = _atr(bars, 5)
        a14 = _atr(bars, 14)
        a20 = _atr(bars, 20)
        e50 = _ema(closes, 50)
        e400 = _ema(closes, 400)
        r4 = _rsi(closes, 4)
        st = 0
        trail = 0.0
        wash_i = -999
        for i in range(405, n):
            vtr = a5[i] / max(a20[i], 1e-9)
            drop3 = (max(highs[i], highs[i - 1], highs[i - 2]) - closes[i]) / max(a14[i], 1e-9)
            lo18 = min(lows[i - 18 : i])
            z50 = (closes[i] - e50[i]) / max(a20[i], 1e-9)
            if z50 <= -2.2 and r4[i] <= 22.0:
                wash_i = i
            if st == 0:
                if vtr >= 1.30 and drop3 >= 2.6 and closes[i] < lo18 and closes[i] < opens[i]:
                    st = -1
                    trail = closes[i] + 2.8 * a14[i]
                elif (i - wash_i) <= 6 and closes[i] > opens[i] and closes[i] > highs[i - 1] and closes[i] > e400[i] * 0.85:
                    st = 1
                    trail = closes[i] - 5.0 * a14[i]
            elif st == -1:
                trail = min(trail, closes[i] + 2.8 * a14[i])
                if closes[i] > trail:
                    st = 0
            else:
                trail = max(trail, closes[i] - 5.0 * a14[i])
                if closes[i] < trail:
                    st = 0
            sig[i] = 1.25 if st == 1 else (-1.05 if st == -1 else 0.0)
        return sig

    if strat_id == "ar_keltner_chop_xau_h2":
        opens = [b["o"] for b in bars]
        a20 = _atr(bars, 20)
        e48 = _ema(closes, 48)
        e360 = _ema(closes, 360)
        chop20 = _choppiness(bars, 20)
        adx14, _, _ = _adx(bars, 14)
        st = 0
        trail = 0.0
        for i in range(365, n):
            kc_u = e48[i] + 1.6 * a20[i]
            kc_l = e48[i] - 1.6 * a20[i]
            kc_u1 = e48[i - 1] + 1.6 * a20[i - 1]
            kc_l1 = e48[i - 1] - 1.6 * a20[i - 1]
            if st == 0:
                if chop20[i] >= 46.0 and adx14[i] <= 30.0:
                    if lows[i - 1] < kc_l1 and closes[i] > kc_l and closes[i] > opens[i] and closes[i] > e360[i]:
                        st = 1
                        trail = closes[i] - 4.5 * a20[i]
                    elif highs[i - 1] > kc_u1 and closes[i] < kc_u and closes[i] < opens[i] and closes[i] < e360[i]:
                        st = -1
                        trail = closes[i] + 3.2 * a20[i]
            elif st == 1:
                trail = max(trail, closes[i] - 4.5 * a20[i])
                if closes[i] < trail:
                    st = 0
            else:
                trail = min(trail, closes[i] + 3.2 * a20[i])
                if closes[i] > trail:
                    st = 0
            sig[i] = 1.25 if st == 1 else (-0.95 if st == -1 else 0.0)
        return sig

    if strat_id == "ar_session_raid_xau_h1":
        opens = [b["o"] for b in bars]
        a24 = _atr(bars, 24)
        e240 = _ema(closes, 240)
        st = 0
        ahi = 0.0
        alo = 1e18
        cday = ""
        trd = False
        trail = 0.0
        for i in range(245, n):
            ds = bars[i]["date"]
            dk = ds[:10]
            hr = int(ds[11:13]) if len(ds) >= 13 else 0
            uk_dst = _is_uk_dst(ds)
            us_dst = _is_us_dst(ds)
            lon_h = 7 if uk_dst else 8
            ny_h = 13 if us_dst else 14
            if dk != cday:
                cday = dk
                ahi = 0.0
                alo = 1e18
                trd = False
            if hr < lon_h:
                ahi = max(ahi, highs[i])
                alo = min(alo, lows[i])
            if st == 0 and (not trd) and ahi > alo and alo < 1e17:
                box = ahi - alo
                if lon_h <= hr <= ny_h + 2 and box <= 2.5 * a24[i]:
                    if (closes[i] > ahi or (lows[i - 1] < alo and closes[i] > alo and closes[i] > opens[i])) and closes[i] > e240[i]:
                        st = 1
                        trd = True
                        trail = closes[i] - 4.0 * a24[i]
                    elif (closes[i] < alo or (highs[i - 1] > ahi and closes[i] < ahi and closes[i] < opens[i])) and closes[i] < e240[i]:
                        st = -1
                        trd = True
                        trail = closes[i] + 3.2 * a24[i]
            elif st == 1:
                trail = max(trail, closes[i] - 4.0 * a24[i])
                if closes[i] < trail:
                    st = 0
            elif st == -1:
                trail = min(trail, closes[i] + 3.2 * a24[i])
                if closes[i] > trail:
                    st = 0
            sig[i] = 1.25 if st == 1 else (-0.95 if st == -1 else 0.0)
        return sig

    if strat_id == "ar_grind_rsi2_xau_h1":
        a14 = _atr(bars, 14)
        a48 = _atr(bars, 48)
        e24 = _ema(closes, 24)
        e72 = _ema(closes, 72)
        e240 = _ema(closes, 240)
        r2 = _rsi(closes, 2)
        ibs = _ibs_list(bars)
        adx14, _, _ = _adx(bars, 14)
        st = 0
        trail = 0.0
        for i in range(245, n):
            crsi2 = 0.5 * (r2[i] + r2[i - 1])
            calm_vol = a14[i] <= 1.25 * max(a48[i], 1e-9)
            bull_rib = (e24[i] > e72[i] > e240[i]) and (closes[i] > e240[i]) and (14.0 <= adx14[i] <= 40.0)
            bear_rib = (e24[i] < e72[i] < e240[i]) and (closes[i] < e240[i]) and (16.0 <= adx14[i] <= 40.0)
            if st == 0:
                if calm_vol and bull_rib and closes[i] < e24[i] and (crsi2 <= 20.0 or ibs[i] <= 0.20):
                    st = 1
                    trail = closes[i] - 4.5 * a14[i]
                elif calm_vol and bear_rib and closes[i] > e24[i] and (crsi2 >= 82.0 or ibs[i] >= 0.82):
                    st = -1
                    trail = closes[i] + 3.5 * a14[i]
            elif st == 1:
                trail = max(trail, closes[i] - 4.5 * a14[i])
                if closes[i] < trail:
                    st = 0
            else:
                trail = min(trail, closes[i] + 3.5 * a14[i])
                if closes[i] > trail:
                    st = 0
            sig[i] = 1.25 if st == 1 else (-0.90 if st == -1 else 0.0)
        return sig

    if strat_id == "ar_vol_panic_xau_h4":
        opens = [b["o"] for b in bars]
        a14 = _atr(bars, 14)
        a20 = _atr(bars, 20)
        e48 = _ema(closes, 48)
        e300 = _ema(closes, 300)
        rv10 = _parkinson_rv(bars, 10)
        rv40 = _parkinson_rv(bars, 40)
        chop14 = _choppiness(bars, 14)
        r14 = _rsi(closes, 14)
        st = 0
        trail = 0.0
        sqz_cd = 0
        for i in range(305, n):
            rv_rat = rv10[i] / max(rv40[i], 1e-9)
            pump3 = (closes[i] - min(lows[i], lows[i - 1], lows[i - 2])) / max(a14[i], 1e-9)
            if pump3 >= 3.2 and (closes[i] - opens[i]) >= 0.9 * a14[i]:
                sqz_cd = 6
                if st == -1:
                    st = 0
            if sqz_cd > 0:
                sqz_cd -= 1
            kc_hi = e48[i] + 1.5 * a20[i]
            kc_lo = e48[i] - 2.0 * a20[i]
            if st == 0:
                if sqz_cd == 0 and rv_rat >= 1.25 and chop14[i] <= 50.0 and closes[i] < kc_lo and closes[i] < e300[i] and closes[i] < e48[i]:
                    st = -1
                    trail = closes[i] + 3.5 * a20[i]
                elif rv_rat >= 1.05 and closes[i] > kc_hi and closes[i] > e300[i]:
                    st = 1
                    trail = closes[i] - 4.8 * a20[i]
            elif st == -1:
                tm = 2.0 if r14[i] <= 24.0 else 3.5
                trail = min(trail, closes[i] + tm * a20[i])
                if closes[i] > trail:
                    st = 0
            else:
                trail = max(trail, closes[i] - 4.8 * a20[i])
                if closes[i] < trail:
                    st = 0
            sig[i] = 1.25 if st == 1 else (-0.95 if st == -1 else 0.0)
        return sig

    if strat_id == "ar_allregime_btc_meta_h4":
        opens = [b["o"] for b in bars]
        a5 = _atr(bars, 5)
        a14 = _atr(bars, 14)
        a20 = _atr(bars, 20)
        e20 = _ema(closes, 20)
        e50 = _ema(closes, 50)
        e200 = _ema(closes, 200)
        e400 = _ema(closes, 400)
        s720 = _sma(closes, 720)
        hm120 = _hma(closes, 120)
        hm300 = _hma(closes, 300)
        _, er20 = _kama_and_er(closes, 20)
        chop14 = _choppiness(bars, 14)
        adx14, pdi14, mdi14 = _adx(bars, 14)
        _, bbu, bbl = _bb_bands(closes, 20, 2.0)
        rv10 = _parkinson_rv(bars, 10)
        r4 = _rsi(closes, 4)

        reg = 0
        dwell = 0
        panic_cd = 0
        aux_st = 0
        aux_tr = 0.0
        aux_mode = 0
        wash_i = -999
        for i in range(725, n):
            ds = bars[i]["date"]
            is_wknd = dt.date(int(ds[0:4]), int(ds[5:7]), int(ds[8:10])).weekday() >= 5
            vtr = a5[i] / max(a20[i], 1e-9)
            drop3 = (max(highs[i], highs[i - 1], highs[i - 2]) - closes[i]) / max(a14[i], 1e-9)
            pump3 = (closes[i] - min(lows[i], lows[i - 1], lows[i - 2])) / max(a14[i], 1e-9)
            z50 = (closes[i] - e50[i]) / max(a20[i], 1e-9)
            if z50 <= -2.4 and r4[i] <= 20.0:
                wash_i = i

            sqz_cnt = 0
            for s in range(6):
                k = i - s
                if bbu[k] < (e20[k] + 1.8 * a20[k]) and bbl[k] > (e20[k] - 1.8 * a20[k]):
                    sqz_cnt += 1
            rv_cur = rv10[i]
            rvp = sum(1 for k in range(i - 120, i) if rv_cur >= rv10[k]) / 120.0
            b_dir = (1 if closes[i] > e200[i] else -1) + (1 if closes[i] > s720[i] else -1)

            if (rvp >= 0.92 and vtr >= 1.55) or drop3 >= 3.2 or pump3 >= 3.5:
                reg = 4
                dwell = 0
                panic_cd = 6
            elif reg == 4:
                dwell += 1
                if panic_cd > 0:
                    panic_cd -= 1
                if panic_cd == 0 and vtr < 1.25 and rvp < 0.80:
                    reg = 0
                    dwell = 0
            else:
                dwell += 1
                if reg == 1 and (b_dir >= 0 and adx14[i] >= 18.0 and chop14[i] <= 56.0):
                    pass
                elif reg == 2 and (b_dir <= 0 and adx14[i] >= 18.0 and chop14[i] <= 58.0):
                    pass
                elif dwell >= 4:
                    if sqz_cnt >= 2 and vtr <= 0.85:
                        nxt = 3
                    elif b_dir >= 1 and adx14[i] >= 22.0 and pdi14[i] > mdi14[i] and chop14[i] <= 51.0:
                        nxt = 1
                    elif b_dir <= -1 and adx14[i] >= 22.0 and mdi14[i] > pdi14[i] and chop14[i] <= 53.0:
                        nxt = 2
                    else:
                        nxt = 0
                    if nxt != reg:
                        reg = nxt
                        dwell = 0

            roc360 = closes[i] / closes[i - 360] - 1.0
            core_w = 0.0
            if hm120[i] > hm120[i - 1] and hm120[i] > hm300[i] and closes[i] > s720[i]:
                core_w = 1.25 if roc360 > 0.0 else 0.90
            elif hm120[i] < hm120[i - 1] and hm120[i] < hm300[i] and closes[i] < s720[i]:
                core_w = -0.95
            elif hm120[i] > hm120[i - 1] and closes[i] > s720[i]:
                core_w = 0.65

            lo18 = min(lows[i - 18 : i])
            hi18 = max(highs[i - 18 : i])
            ll24 = min(lows[i - 26 : i - 1])
            hh24 = max(highs[i - 26 : i - 1])
            mid24 = 0.5 * (hh24 + ll24)
            if aux_st == 0 and (not is_wknd):
                if reg == 4 and drop3 >= 2.8 and closes[i] < lo18 and closes[i] < opens[i]:
                    aux_st = -1
                    aux_mode = 4
                    aux_tr = closes[i] + 3.0 * a14[i]
                elif (i - wash_i) <= 6 and closes[i] > opens[i] and closes[i] > highs[i - 1] and closes[i] > e400[i] * 0.85:
                    aux_st = 1
                    aux_mode = 3
                    aux_tr = closes[i] - 4.5 * a14[i]
                elif reg == 3 and sqz_cnt >= 2:
                    if closes[i] > hi18 and closes[i] > s720[i]:
                        aux_st = 1
                        aux_mode = 2
                        aux_tr = closes[i] - 4.2 * a20[i]
                    elif closes[i] < lo18 and closes[i] < s720[i]:
                        aux_st = -1
                        aux_mode = 2
                        aux_tr = closes[i] + 3.2 * a20[i]
                elif reg == 0 and core_w == 0.0 and (highs[i] - lows[i]) <= 2.2 * a14[i] and er20[i] <= 0.40 and chop14[i] >= 46.0:
                    if (lows[i - 1] < ll24 or lows[i - 2] < ll24) and closes[i] > ll24 and closes[i] > opens[i] and (mid24 - closes[i]) >= 0.8 * a14[i] and closes[i] > e200[i]:
                        aux_st = 1
                        aux_mode = 1
                        aux_tr = closes[i] - 3.5 * a14[i]
            elif aux_st == 1:
                tm = 3.5 if aux_mode == 1 else 4.4
                aux_tr = max(aux_tr, closes[i] - tm * a14[i])
                if closes[i] < aux_tr or (aux_mode == 1 and closes[i] < e200[i]):
                    aux_st = 0
                    aux_mode = 0
            elif aux_st == -1:
                tm = 3.0 if aux_mode == 4 else 3.2
                aux_tr = min(aux_tr, closes[i] + tm * a14[i])
                if closes[i] > aux_tr:
                    aux_st = 0
                    aux_mode = 0

            if aux_st == -1 and aux_mode == 4:
                w_tot = min(core_w, 0.0) - 0.95
            elif core_w != 0.0:
                boost = 0.25 if (aux_st == 1 and core_w > 0) else (-0.20 if (aux_st == -1 and core_w < 0) else 0.0)
                w_tot = core_w + boost
            else:
                w_tot = 1.10 if aux_st == 1 else (-0.95 if aux_st == -1 else 0.0)

            sig[i] = max(-1.20, min(1.45, w_tot))
        return sig

    if strat_id == "ar_allregime_xau_meta_h4":
        opens = [b["o"] for b in bars]
        a5 = _atr(bars, 5)
        a14 = _atr(bars, 14)
        a20 = _atr(bars, 20)
        e20 = _ema(closes, 20)
        e48 = _ema(closes, 48)
        e200 = _ema(closes, 200)
        e300 = _ema(closes, 300)
        _, bbu, bbl = _bb_bands(closes, 20, 2.0)
        rv10 = _parkinson_rv(bars, 10)
        rv40 = _parkinson_rv(bars, 40)
        chop14 = _choppiness(bars, 14)
        adx14, pdi14, mdi14 = _adx(bars, 14)
        r2 = _rsi(closes, 2)
        ibs = _ibs_list(bars)

        reg = 0
        dwell = 0
        panic_cd = 0
        sqz_cd = 0
        core_st = 0
        core_tr = 0.0
        aux_st = 0
        aux_tr = 0.0
        aux_mode = 0
        for i in range(305, n):
            ds = bars[i]["date"]
            hr = int(ds[11:13]) if len(ds) >= 13 else 12
            in_roll = hr >= 22 or hr < 1
            vtr = a5[i] / max(a20[i], 1e-9)
            drop3 = (max(highs[i], highs[i - 1], highs[i - 2]) - closes[i]) / max(a14[i], 1e-9)
            pump3 = (closes[i] - min(lows[i], lows[i - 1], lows[i - 2])) / max(a14[i], 1e-9)
            if pump3 >= 3.2 and (closes[i] - opens[i]) >= 0.9 * a14[i]:
                sqz_cd = 6
            elif sqz_cd > 0:
                sqz_cd -= 1

            sqz_cnt = 0
            for s in range(6):
                k = i - s
                if bbu[k] < (e20[k] + 1.8 * a20[k]) and bbl[k] > (e20[k] - 1.8 * a20[k]):
                    sqz_cnt += 1
            rv_cur = rv10[i]
            rvp = sum(1 for k in range(i - 120, i) if rv_cur >= rv10[k]) / 120.0
            b_dir = (1 if closes[i] > e200[i] else -1) + (1 if closes[i] > e300[i] else -1)

            if (rvp >= 0.92 and vtr >= 1.55) or drop3 >= 3.3 or pump3 >= 3.5:
                reg = 4
                dwell = 0
                panic_cd = 6
            elif reg == 4:
                dwell += 1
                if panic_cd > 0:
                    panic_cd -= 1
                if panic_cd == 0 and vtr < 1.25 and rvp < 0.80:
                    reg = 0
                    dwell = 0
            else:
                dwell += 1
                if reg == 1 and (b_dir >= 0 and adx14[i] >= 18.0 and chop14[i] <= 55.0):
                    pass
                elif reg == 2 and (b_dir <= 0 and adx14[i] >= 18.0 and chop14[i] <= 57.0):
                    pass
                elif dwell >= 2:
                    if sqz_cnt >= 2 and vtr <= 0.85:
                        nxt = 3
                    elif b_dir >= 1 and adx14[i] >= 22.0 and pdi14[i] > mdi14[i] and chop14[i] <= 50.0:
                        nxt = 1
                    elif b_dir <= -1 and adx14[i] >= 22.0 and mdi14[i] > pdi14[i] and chop14[i] <= 52.0:
                        nxt = 2
                    else:
                        nxt = 0
                    if nxt != reg:
                        reg = nxt
                        dwell = 0

            hi60 = max(highs[i - 60 : i])
            lo45 = min(lows[i - 45 : i])
            if core_st == 0 and (not in_roll):
                if reg != 4 and closes[i] > hi60 and closes[i] > e300[i]:
                    core_st = 1
                    core_tr = closes[i] - 5.0 * a20[i]
                elif sqz_cd == 0 and closes[i] < lo45 and closes[i] < e300[i]:
                    core_st = -1
                    core_tr = closes[i] + 3.8 * a20[i]
            elif core_st == 1:
                core_tr = max(core_tr, closes[i] - 5.0 * a20[i])
                if closes[i] < core_tr or (reg == 4 and drop3 >= 3.3):
                    core_st = -1 if (sqz_cd == 0 and closes[i] < lo45 and closes[i] < e300[i]) else 0
                    if core_st == -1:
                        core_tr = closes[i] + 3.8 * a20[i]
            else:
                core_tr = min(core_tr, closes[i] + 3.8 * a20[i])
                if closes[i] > core_tr or sqz_cd > 0:
                    core_st = 1 if (reg != 4 and closes[i] > hi60 and closes[i] > e300[i]) else 0
                    if core_st == 1:
                        core_tr = closes[i] - 5.0 * a20[i]

            core_w = 1.10 if core_st == 1 else (-0.85 if core_st == -1 else 0.0)

            kc_l = e48[i] - 1.5 * a20[i]
            kc_l1 = e48[i - 1] - 1.5 * a20[i - 1]
            rv_rat = rv10[i] / max(rv40[i], 1e-9)
            hi18 = max(highs[i - 18 : i])
            lo18 = min(lows[i - 18 : i])
            if aux_st == 0 and (not in_roll):
                if reg == 4 and sqz_cd == 0 and (drop3 >= 2.8 or rv_rat >= 1.25) and closes[i] < lo18 and closes[i] < opens[i]:
                    aux_st = -1
                    aux_mode = 4
                    aux_tr = closes[i] + 2.8 * a14[i]
                elif reg == 3 and sqz_cnt >= 1:
                    if closes[i] > hi18 and closes[i] > e300[i]:
                        aux_st = 1
                        aux_mode = 2
                        aux_tr = closes[i] - 4.0 * a20[i]
                    elif sqz_cd == 0 and closes[i] < lo18 and closes[i] < e300[i]:
                        aux_st = -1
                        aux_mode = 2
                        aux_tr = closes[i] + 3.2 * a20[i]
                elif reg == 0 and chop14[i] >= 48.0 and lows[i - 1] < kc_l1 and closes[i] > kc_l and closes[i] > opens[i] and closes[i] > e300[i]:
                    aux_st = 1
                    aux_mode = 3
                    aux_tr = closes[i] - 4.2 * a20[i]
            elif aux_st == 1:
                aux_tr = max(aux_tr, closes[i] - 4.2 * a20[i])
                if closes[i] < aux_tr:
                    aux_st = 0
                    aux_mode = 0
            elif aux_st == -1:
                tm = 2.8 if aux_mode == 4 else 3.2
                aux_tr = min(aux_tr, closes[i] + tm * a14[i])
                if closes[i] > aux_tr or sqz_cd > 0:
                    aux_st = 0
                    aux_mode = 0

            aux_w = 0.0
            if aux_st == 1:
                aux_w = 0.40 if aux_mode == 2 else 0.45
            elif aux_st == -1:
                aux_w = -0.55 if aux_mode == 4 else -0.35

            crsi2 = 0.5 * (r2[i] + r2[i - 1])
            if reg == 1 and core_w > 0 and (crsi2 <= 20.0 or ibs[i] <= 0.20):
                aux_w += 0.25

            w_tot = max(-1.20, min(1.45, core_w + aux_w))
            sig[i] = w_tot if abs(w_tot) >= 0.20 else 0.0
        return sig

    # 2 Honestly Documented All-Regime Rejected Myths
    if strat_id == "ar_session_eod_m30_raw":
        opens = [b["o"] for b in bars]
        am48 = _atr(bars, 48)
        e480 = _ema(closes, 480)
        e96 = _ema(closes, 96)
        st = 0
        ahi = 0.0
        alo = 1e18
        cday = ""
        trd = False
        for i in range(485, n):
            ds = bars[i]["date"]
            dk = ds[:10]
            t_min = int(ds[11:13]) * 60 + int(ds[14:16])
            lon_open = 420 if _is_uk_dst(ds) else 480
            ny_open = 780 if _is_us_dst(ds) else 840
            is_wknd = dt.date(int(dk[0:4]), int(dk[5:7]), int(dk[8:10])).weekday() >= 5
            if dk != cday:
                cday = dk
                ahi = 0.0
                alo = 1e18
                trd = False
            if t_min < lon_open:
                ahi = max(ahi, highs[i])
                alo = min(alo, lows[i])
            if is_wknd or t_min >= 1170:
                st = 0
                sig[i] = 0.0
                continue
            if st == 0 and (not trd) and ahi > alo and alo < 1e17:
                box = ahi - alo
                if lon_open <= t_min <= ny_open + 60 and box <= 3.5 * am48[i]:
                    if (closes[i] > ahi or (lows[i - 1] < alo and closes[i] > alo and closes[i] > opens[i])) and closes[i] > e480[i] and closes[i] > e96[i]:
                        st = 1
                        trd = True
                    elif (closes[i] < alo or (highs[i - 1] > ahi and closes[i] < ahi and closes[i] < opens[i])) and closes[i] < e480[i] and closes[i] < e96[i]:
                        st = -1
                        trd = True
            sig[i] = 1.25 if st == 1 else (-0.95 if st == -1 else 0.0)
        return sig

    if strat_id == "ar_keltner_pure_band_xau_h2_raw":
        opens = [b["o"] for b in bars]
        a20 = _atr(bars, 20)
        e48 = _ema(closes, 48)
        chop20 = _choppiness(bars, 20)
        adx14, _, _ = _adx(bars, 14)
        st = 0
        for i in range(60, n):
            kc_u = e48[i] + 1.8 * a20[i]
            kc_l = e48[i] - 1.8 * a20[i]
            kc_u1 = e48[i - 1] + 1.8 * a20[i - 1]
            kc_l1 = e48[i - 1] - 1.8 * a20[i - 1]
            if st == 0:
                if chop20[i] >= 48.0 and adx14[i] <= 30.0:
                    if lows[i - 1] < kc_l1 and closes[i] > kc_l and closes[i] > opens[i]:
                        st = 1
                    elif highs[i - 1] > kc_u1 and closes[i] < kc_u and closes[i] < opens[i]:
                        st = -1
            elif st == 1 and closes[i] >= kc_u:
                st = 0
            elif st == -1 and closes[i] <= kc_l:
                st = 0
            sig[i] = 1.15 if st == 1 else (-0.85 if st == -1 else 0.0)
        return sig

    # -------------------------------------------------------------------------
    # 6 Convex Multi-Layer Pyramiding ("Pyramid Turbo") Signal Generators
    # -------------------------------------------------------------------------
    if strat_id == "pyr_freeroll_rocket_btc_h4":
        opens = [b["o"] for b in bars]
        a14 = _atr(bars, 14)
        a20 = _atr(bars, 20)
        e50 = _ema(closes, 50)
        e200 = _ema(closes, 200)
        s720 = _sma(closes, 720)
        st = 0
        layer = 0
        entry = 0.0
        peak_p = 0.0
        trail = 0.0
        sqz_cd = 0
        w_l = (0.0, 1.00, 1.80, 2.60, 3.30)
        w_s = (0.0, -0.90, -1.70)
        for i in range(725, n):
            ds = bars[i]["date"]
            is_wknd = dt.date(int(ds[0:4]), int(ds[5:7]), int(ds[8:10])).weekday() >= 5
            pump3 = (closes[i] - min(lows[i], lows[i - 1], lows[i - 2])) / max(a14[i], 1e-9)
            if pump3 >= 3.5 and (closes[i] - opens[i]) >= 0.9 * a14[i]:
                sqz_cd = 6
                if st == -1:
                    st = 0
                    layer = 0
            elif sqz_cd > 0:
                sqz_cd -= 1
            hi_e = max(highs[i - 90 : i])
            hi_2 = max(highs[i - 180 : i])
            lo_e = min(lows[i - 60 : i])
            roc360 = closes[i] / closes[i - 360] - 1.0
            if st == 0 and (not is_wknd):
                if closes[i] > hi_e and closes[i] > e200[i] and closes[i] > s720[i]:
                    st = 1
                    layer = 1
                    entry = closes[i]
                    peak_p = closes[i]
                    trail = closes[i] - 5.5 * a20[i]
                elif sqz_cd == 0 and closes[i] < lo_e and closes[i] < e200[i] and closes[i] < s720[i]:
                    st = -1
                    layer = 1
                    entry = closes[i]
                    peak_p = closes[i]
                    trail = closes[i] + 3.8 * a20[i]
            elif st == 1:
                if closes[i] > peak_p:
                    peak_p = closes[i]
                trail = max(trail, closes[i] - 5.5 * a20[i])
                if closes[i] < trail:
                    if (not is_wknd) and sqz_cd == 0 and closes[i] < lo_e and closes[i] < e200[i] and closes[i] < s720[i]:
                        st = -1
                        layer = 1
                        entry = closes[i]
                        peak_p = closes[i]
                        trail = closes[i] + 3.8 * a20[i]
                    else:
                        st = 0
                        layer = 0
                else:
                    gain = (closes[i] - entry) / max(a20[i], 1e-9)
                    dd_pk = (peak_p - closes[i]) / max(a20[i], 1e-9)
                    if layer == 1 and (not is_wknd) and gain >= 1.8 and closes[i] > e50[i]:
                        layer = 2
                        trail = max(trail, entry)
                    elif layer == 2 and (not is_wknd) and gain >= 4.0 and closes[i] > hi_2 and dd_pk < 1.5:
                        layer = 3
                        trail = max(trail, entry + 0.8 * a20[i])
                    elif layer == 3 and (not is_wknd) and gain >= 6.8 and roc360 > 0.0 and dd_pk < 1.5:
                        layer = 4
                        trail = max(trail, entry + 2.0 * a20[i])
                    if dd_pk >= 1.8 and layer > 1:
                        layer = 1
            else:
                if closes[i] < peak_p:
                    peak_p = closes[i]
                trail = min(trail, closes[i] + 3.8 * a20[i])
                if closes[i] > trail or sqz_cd > 0:
                    if (not is_wknd) and closes[i] > hi_e and closes[i] > e200[i] and closes[i] > s720[i]:
                        st = 1
                        layer = 1
                        entry = closes[i]
                        peak_p = closes[i]
                        trail = closes[i] - 5.5 * a20[i]
                    else:
                        st = 0
                        layer = 0
                else:
                    gain = (entry - closes[i]) / max(a20[i], 1e-9)
                    dd_pk = (closes[i] - peak_p) / max(a20[i], 1e-9)
                    if (not is_wknd) and layer == 1 and gain >= 2.0 and closes[i] < e50[i]:
                        layer = 2
                        trail = min(trail, entry)
                    if dd_pk >= 1.8 and layer > 1:
                        layer = 1
            sig[i] = w_l[layer] if st == 1 else (w_s[layer] if st == -1 else 0.0)
        return sig

    if strat_id == "pyr_fractal_dip_xau_h4":
        opens = [b["o"] for b in bars]
        a14 = _atr(bars, 14)
        a20 = _atr(bars, 20)
        e300 = _ema(closes, 300)
        r2 = _rsi(closes, 2)
        ibs = _ibs_list(bars)
        st = 0
        layer = 0
        entry = 0.0
        last_add = 0.0
        peak_p = 0.0
        trail = 0.0
        dip_seen = False
        sqz_cd = 0
        w_l = (0.0, 1.05, 1.85, 2.65, 3.35)
        w_s = (0.0, -0.85, -1.65)
        for i in range(305, n):
            ds = bars[i]["date"]
            hr = int(ds[11:13]) if len(ds) >= 13 else 12
            in_roll = hr >= 22 or hr < 1
            pump3 = (closes[i] - min(lows[i], lows[i - 1], lows[i - 2])) / max(a14[i], 1e-9)
            if pump3 >= 3.2 and (closes[i] - opens[i]) >= 0.9 * a14[i]:
                sqz_cd = 6
                if st == -1:
                    st = 0
                    layer = 0
            elif sqz_cd > 0:
                sqz_cd -= 1
            hi60 = max(highs[i - 60 : i])
            lo45 = min(lows[i - 45 : i])
            crsi2 = 0.5 * (r2[i] + r2[i - 1])
            if st == 0 and (not in_roll):
                if closes[i] > hi60 and closes[i] > e300[i]:
                    st = 1
                    layer = 1
                    entry = closes[i]
                    last_add = closes[i]
                    peak_p = closes[i]
                    trail = closes[i] - 5.2 * a20[i]
                    dip_seen = False
                elif sqz_cd == 0 and closes[i] < lo45 and closes[i] < e300[i]:
                    st = -1
                    layer = 1
                    entry = closes[i]
                    last_add = closes[i]
                    peak_p = closes[i]
                    trail = closes[i] + 3.8 * a20[i]
                    dip_seen = False
            elif st == 1:
                if closes[i] > peak_p:
                    peak_p = closes[i]
                tr_m = 5.0 if layer <= 2 else (4.5 if layer == 3 else 4.0)
                trail = max(trail, closes[i] - tr_m * a20[i])
                if closes[i] < trail:
                    if sqz_cd == 0 and closes[i] < lo45 and closes[i] < e300[i]:
                        st = -1
                        layer = 1
                        entry = closes[i]
                        last_add = closes[i]
                        peak_p = closes[i]
                        trail = closes[i] + 3.8 * a20[i]
                        dip_seen = False
                    else:
                        st = 0
                        layer = 0
                        dip_seen = False
                else:
                    if crsi2 <= 35.0 or ibs[i] <= 0.30:
                        dip_seen = True
                    if (not in_roll) and layer < 4 and dip_seen and closes[i] > opens[i] and closes[i] > entry + 1.0 * a20[i] and closes[i] >= last_add + 0.8 * a20[i]:
                        layer += 1
                        last_add = closes[i]
                        dip_seen = False
                        trail = max(trail, entry)
                    dd_pk = (peak_p - closes[i]) / max(a20[i], 1e-9)
                    if dd_pk >= 2.2 and layer > 2:
                        layer = 2
            else:
                if closes[i] < peak_p:
                    peak_p = closes[i]
                tr_m = 3.8 if layer == 1 else 3.2
                trail = min(trail, closes[i] + tr_m * a20[i])
                if closes[i] > trail or sqz_cd > 0:
                    if closes[i] > hi60 and closes[i] > e300[i]:
                        st = 1
                        layer = 1
                        entry = closes[i]
                        last_add = closes[i]
                        peak_p = closes[i]
                        trail = closes[i] - 5.2 * a20[i]
                        dip_seen = False
                    else:
                        st = 0
                        layer = 0
                        dip_seen = False
                else:
                    if crsi2 >= 68.0 or ibs[i] >= 0.70:
                        dip_seen = True
                    if (not in_roll) and layer < 2 and dip_seen and closes[i] < opens[i] and closes[i] < entry - 1.0 * a20[i]:
                        layer += 1
                        last_add = closes[i]
                        dip_seen = False
                        trail = min(trail, entry)
            sig[i] = w_l[layer] if st == 1 else (w_s[layer] if st == -1 else 0.0)
        return sig

    if strat_id == "pyr_squeeze_igniter_btc_d1":
        a14 = _atr(bars, 14)
        e15 = _ema(closes, 15)
        e50 = _ema(closes, 50)
        s200 = _sma(closes, 200)
        yz10 = _yang_zhang_vol(bars, 10)
        yz60 = _yang_zhang_vol(bars, 60)
        st = 0
        layer = 0
        entry = 0.0
        trail = 0.0
        w_l = (0.0, 0.95, 1.80, 2.65, 3.45)
        w_s = (0.0, -0.85, -1.65)
        for i in range(202, n):
            hi20 = max(highs[i - 20 : i])
            hi55 = max(highs[i - 55 : i])
            lo15 = min(lows[i - 15 : i])
            lo40 = min(lows[i - 40 : i])
            roc21 = closes[i] / closes[i - 21] - 1.0
            roc63 = closes[i] / closes[i - 63] - 1.0
            sq = yz10[i] / max(yz60[i], 0.05)
            coil_b = 1.20 if sq < 0.85 else (0.85 if sq > 1.65 else 1.0)
            if st == 0:
                if closes[i] > hi20 and closes[i] > e50[i]:
                    st = 1
                    layer = 1
                    entry = closes[i]
                    trail = closes[i] - 3.4 * a14[i]
                elif closes[i] < lo15 and closes[i] < e50[i] and roc21 < 0.0 and yz10[i] >= yz60[i] * 0.80:
                    st = -1
                    layer = 1
                    entry = closes[i]
                    trail = closes[i] + 2.6 * a14[i]
            elif st == 1:
                tr_m = 3.4 if layer <= 2 else (3.1 if layer == 3 else 2.8)
                trail = max(trail, closes[i] - tr_m * a14[i])
                if closes[i] < trail:
                    if closes[i] < lo15 and closes[i] < e50[i] and roc21 < 0.0:
                        st = -1
                        layer = 1
                        entry = closes[i]
                        trail = closes[i] + 2.6 * a14[i]
                    else:
                        st = 0
                        layer = 0
                else:
                    gain = (closes[i] - entry) / max(a14[i], 1e-9)
                    if layer == 1 and gain >= 1.2 and closes[i] > s200[i]:
                        layer = 2
                        trail = max(trail, entry)
                    elif layer == 2 and gain >= 2.8 and closes[i] > hi55 and roc63 > 0.0:
                        layer = 3
                        trail = max(trail, entry + 0.8 * a14[i])
                    elif layer == 3 and gain >= 5.0 and closes[i] > hi55 and roc63 > 0.15:
                        layer = 4
                        trail = max(trail, entry + 1.8 * a14[i])
            else:
                tr_m = 2.6 if layer == 1 else 2.3
                trail = min(trail, closes[i] + tr_m * a14[i])
                if closes[i] > trail or closes[i] > e15[i]:
                    if closes[i] > hi20 and closes[i] > e50[i]:
                        st = 1
                        layer = 1
                        entry = closes[i]
                        trail = closes[i] - 3.4 * a14[i]
                    else:
                        st = 0
                        layer = 0
                else:
                    gain = (entry - closes[i]) / max(a14[i], 1e-9)
                    if layer == 1 and gain >= 1.5 and closes[i] < lo40 and closes[i] < s200[i]:
                        layer = 2
                        trail = min(trail, entry)
            sig[i] = (w_l[layer] * coil_b) if st == 1 else (w_s[layer] if st == -1 else 0.0)
        return sig

    if strat_id == "pyr_session_compound_xau_h1":
        opens = [b["o"] for b in bars]
        a24 = _atr(bars, 24)
        e240 = _ema(closes, 240)
        st = 0
        layer = 0
        entry = 0.0
        peak_p = 0.0
        trail = 0.0
        ahi = 0.0
        alo = 1e18
        cday = ""
        trd = False
        w_l = (0.0, 1.25, 1.95, 2.60)
        w_s = (0.0, -0.95, -1.55)
        for i in range(245, n):
            ds = bars[i]["date"]
            dk = ds[:10]
            hr = int(ds[11:13]) if len(ds) >= 13 else 0
            lon_h = 7 if _is_uk_dst(ds) else 8
            ny_h = 13 if _is_us_dst(ds) else 14
            if dk != cday:
                cday = dk
                ahi = 0.0
                alo = 1e18
                trd = False
            if hr < lon_h:
                ahi = max(ahi, highs[i])
                alo = min(alo, lows[i])
            if st == 0 and (not trd) and ahi > alo and alo < 1e17:
                box = ahi - alo
                if lon_h <= hr <= ny_h + 2 and box <= 2.5 * a24[i]:
                    if (closes[i] > ahi or (lows[i - 1] < alo and closes[i] > alo and closes[i] > opens[i])) and closes[i] > e240[i]:
                        st = 1
                        layer = 1
                        trd = True
                        entry = closes[i]
                        peak_p = closes[i]
                        trail = closes[i] - 4.0 * a24[i]
                    elif (closes[i] < alo or (highs[i - 1] > ahi and closes[i] < ahi and closes[i] < opens[i])) and closes[i] < e240[i]:
                        st = -1
                        layer = 1
                        trd = True
                        entry = closes[i]
                        peak_p = closes[i]
                        trail = closes[i] + 3.2 * a24[i]
            elif st == 1:
                if closes[i] > peak_p:
                    peak_p = closes[i]
                trail = max(trail, closes[i] - 4.0 * a24[i])
                if closes[i] < trail:
                    st = 0
                    layer = 0
                else:
                    gain = (closes[i] - entry) / max(a24[i], 1e-9)
                    dd_pk = (peak_p - closes[i]) / max(a24[i], 1e-9)
                    if dd_pk >= 1.2:
                        layer = 1
                    elif layer == 1 and gain >= 1.2 and closes[i] > e240[i] and dd_pk < 0.8:
                        layer = 2
                    elif layer == 2 and gain >= 2.6 and closes[i] >= max(highs[i - 24 : i]) and dd_pk < 0.8:
                        layer = 3
            elif st == -1:
                if closes[i] < peak_p:
                    peak_p = closes[i]
                trail = min(trail, closes[i] + 3.2 * a24[i])
                if closes[i] > trail:
                    st = 0
                    layer = 0
                else:
                    gain = (entry - closes[i]) / max(a24[i], 1e-9)
                    dd_pk = (closes[i] - peak_p) / max(a24[i], 1e-9)
                    if dd_pk >= 1.2:
                        layer = 1
                    elif layer == 1 and gain >= 1.2 and closes[i] < e240[i] and dd_pk < 0.8:
                        layer = 2
            sig[i] = w_l[layer] if st == 1 else (w_s[layer] if st == -1 else 0.0)
        return sig

    if strat_id == "pyr_housemoney_allregime_btc_h4":
        opens = [b["o"] for b in bars]
        a5 = _atr(bars, 5)
        a14 = _atr(bars, 14)
        a20 = _atr(bars, 20)
        e20 = _ema(closes, 20)
        e50 = _ema(closes, 50)
        e200 = _ema(closes, 200)
        e400 = _ema(closes, 400)
        s720 = _sma(closes, 720)
        hm120 = _hma(closes, 120)
        hm300 = _hma(closes, 300)
        _, er20 = _kama_and_er(closes, 20)
        chop14 = _choppiness(bars, 14)
        adx14, pdi14, mdi14 = _adx(bars, 14)
        _, bbu, bbl = _bb_bands(closes, 20, 2.0)
        rv10 = _parkinson_rv(bars, 10)
        r4 = _rsi(closes, 4)

        reg = 0
        dwell = 0
        panic_cd = 0
        core_dir = 0
        core_ent = 0.0
        core_pk = 0.0
        aux_st = 0
        aux_tr = 0.0
        aux_mode = 0
        wash_i = -999
        hm_eq = 1.0
        hm_hwm = 1.0
        prev_w = 0.0
        for i in range(725, n):
            bar_r = closes[i] / max(closes[i - 1], 1e-9) - 1.0
            hm_eq *= max(0.5, 1.0 + prev_w * 0.20 * bar_r)
            if hm_eq > hm_hwm:
                hm_hwm = hm_eq
            hm_dd = max(0.0, 1.0 - hm_eq / max(hm_hwm, 1e-9))
            hm_turbo = 1.25 if (hm_dd < 0.05 and hm_eq > 1.03) else 1.00

            ds = bars[i]["date"]
            is_wknd = dt.date(int(ds[0:4]), int(ds[5:7]), int(ds[8:10])).weekday() >= 5
            vtr = a5[i] / max(a20[i], 1e-9)
            drop3 = (max(highs[i], highs[i - 1], highs[i - 2]) - closes[i]) / max(a14[i], 1e-9)
            pump3 = (closes[i] - min(lows[i], lows[i - 1], lows[i - 2])) / max(a14[i], 1e-9)
            if ((closes[i] - e50[i]) / max(a20[i], 1e-9)) <= -2.4 and r4[i] <= 20.0:
                wash_i = i

            sqz_cnt = 0
            for s in range(6):
                k = i - s
                if bbu[k] < (e20[k] + 1.8 * a20[k]) and bbl[k] > (e20[k] - 1.8 * a20[k]):
                    sqz_cnt += 1
            rv_cur = rv10[i]
            rvp = sum(1 for k in range(i - 120, i) if rv_cur >= rv10[k]) / 120.0
            b_dir = (1 if closes[i] > e200[i] else -1) + (1 if closes[i] > s720[i] else -1)

            if (rvp >= 0.92 and vtr >= 1.55) or drop3 >= 3.2 or pump3 >= 3.5:
                reg = 4
                dwell = 0
                panic_cd = 6
            elif reg == 4:
                dwell += 1
                if panic_cd > 0:
                    panic_cd -= 1
                if panic_cd == 0 and vtr < 1.25 and rvp < 0.80:
                    reg = 0
                    dwell = 0
            else:
                dwell += 1
                if reg == 1 and (b_dir >= 0 and adx14[i] >= 18.0 and chop14[i] <= 56.0):
                    pass
                elif reg == 2 and (b_dir <= 0 and adx14[i] >= 18.0 and chop14[i] <= 58.0):
                    pass
                elif dwell >= 4:
                    if sqz_cnt >= 2 and vtr <= 0.85:
                        nxt = 3
                    elif b_dir >= 1 and adx14[i] >= 22.0 and pdi14[i] > mdi14[i] and chop14[i] <= 51.0:
                        nxt = 1
                    elif b_dir <= -1 and adx14[i] >= 22.0 and mdi14[i] > pdi14[i] and chop14[i] <= 53.0:
                        nxt = 2
                    else:
                        nxt = 0
                    if nxt != reg:
                        reg = nxt
                        dwell = 0

            roc360 = closes[i] / closes[i - 360] - 1.0
            strong_bull = hm120[i] > hm120[i - 1] and hm120[i] > hm300[i] and closes[i] > s720[i]
            mild_bull = hm120[i] > hm120[i - 1] and closes[i] > s720[i]
            strong_bear = hm120[i] < hm120[i - 1] and hm120[i] < hm300[i] and closes[i] < s720[i]
            raw_dir = 1 if (strong_bull or mild_bull) else (-1 if strong_bear else 0)
            if raw_dir != core_dir:
                core_dir = raw_dir
                core_ent = closes[i]
                core_pk = closes[i]
            elif core_dir == 1 and closes[i] > core_pk:
                core_pk = closes[i]
            elif core_dir == -1 and closes[i] < core_pk:
                core_pk = closes[i]

            core_w = 0.0
            if core_dir == 1:
                g_atr = (closes[i] - core_ent) / max(a14[i], 1e-9)
                dd_pk = (core_pk - closes[i]) / max(a14[i], 1e-9)
                if not strong_bull:
                    core_w = 0.70
                elif g_atr >= 6.5 and roc360 > 0.0 and dd_pk < 2.2 and chop14[i] <= 58.0:
                    core_w = 2.95
                elif g_atr >= 3.2 and dd_pk < 2.2 and chop14[i] <= 58.0:
                    core_w = 2.25
                elif g_atr >= 1.2 and dd_pk < 3.0:
                    core_w = 1.55
                else:
                    core_w = 1.00
                if g_atr >= 1.5 and dd_pk < 2.2:
                    core_w *= hm_turbo
            elif core_dir == -1:
                g_atr = (core_ent - closes[i]) / max(a14[i], 1e-9)
                dd_pk = (closes[i] - core_pk) / max(a14[i], 1e-9)
                if g_atr >= 4.0 and dd_pk < 2.2:
                    core_w = -2.10 * hm_turbo
                elif g_atr >= 1.5 and dd_pk < 2.8:
                    core_w = -1.45 * hm_turbo
                else:
                    core_w = -0.90

            lo18 = min(lows[i - 18 : i])
            hi18 = max(highs[i - 18 : i])
            ll24 = min(lows[i - 26 : i - 1])
            hh24 = max(highs[i - 26 : i - 1])
            mid24 = 0.5 * (hh24 + ll24)
            if aux_st == 0 and (not is_wknd):
                if reg == 4 and drop3 >= 2.8 and closes[i] < lo18 and closes[i] < opens[i]:
                    aux_st = -1
                    aux_mode = 4
                    aux_tr = closes[i] + 3.0 * a14[i]
                elif (i - wash_i) <= 6 and closes[i] > opens[i] and closes[i] > highs[i - 1] and closes[i] > e400[i] * 0.85:
                    aux_st = 1
                    aux_mode = 3
                    aux_tr = closes[i] - 4.5 * a14[i]
                elif reg == 3 and sqz_cnt >= 2:
                    if closes[i] > hi18 and closes[i] > s720[i]:
                        aux_st = 1
                        aux_mode = 2
                        aux_tr = closes[i] - 4.2 * a20[i]
                    elif closes[i] < lo18 and closes[i] < s720[i]:
                        aux_st = -1
                        aux_mode = 2
                        aux_tr = closes[i] + 3.2 * a20[i]
                elif reg == 0 and core_w == 0.0 and (highs[i] - lows[i]) <= 2.2 * a14[i] and er20[i] <= 0.40 and chop14[i] >= 46.0:
                    if (lows[i - 1] < ll24 or lows[i - 2] < ll24) and closes[i] > ll24 and closes[i] > opens[i] and (mid24 - closes[i]) >= 0.8 * a14[i] and closes[i] > e200[i]:
                        aux_st = 1
                        aux_mode = 1
                        aux_tr = closes[i] - 3.5 * a14[i]
            elif aux_st == 1:
                tm = 3.5 if aux_mode == 1 else 4.4
                aux_tr = max(aux_tr, closes[i] - tm * a14[i])
                if closes[i] < aux_tr or (aux_mode == 1 and closes[i] < e200[i]):
                    aux_st = 0
                    aux_mode = 0
            elif aux_st == -1:
                tm = 3.0 if aux_mode == 4 else 3.2
                aux_tr = min(aux_tr, closes[i] + tm * a14[i])
                if closes[i] > aux_tr:
                    aux_st = 0
                    aux_mode = 0

            if aux_st == -1 and aux_mode == 4:
                w_tot = min(core_w, 0.0) - 1.25
            elif core_w != 0.0:
                boost = 0.40 if (aux_st == 1 and core_w > 0) else (-0.30 if (aux_st == -1 and core_w < 0) else 0.0)
                w_tot = core_w + boost
            else:
                w_tot = 1.20 if aux_st == 1 else (-1.00 if aux_st == -1 else 0.0)

            w_tot = max(-2.50, min(3.45, w_tot))
            sig[i] = w_tot
            prev_w = w_tot
        return sig

    if strat_id == "pyr_dual_hyper_ustec_d1":
        e10 = _ema(closes, 10)
        e20 = _ema(closes, 20)
        e30 = _ema(closes, 30)
        s200 = _sma(closes, 200)
        r2 = _rsi(closes, 2)
        ibs = _ibs_list(bars)
        yz10 = _yang_zhang_vol(bars, 10)
        yz60 = _yang_zhang_vol(bars, 60)
        for i in range(202, n):
            crsi2 = 0.5 * (r2[i] + r2[i - 1])
            hi20 = max(highs[i - 20 : i])
            hi55 = max(highs[i - 55 : i])
            lo20 = min(lows[i - 20 : i])
            roc21 = closes[i] / closes[i - 21] - 1.0
            calm = yz10[i] <= yz60[i] * 1.05
            if closes[i] > s200[i]:
                if ibs[i] < 0.22 or crsi2 < 20.0:
                    w = 2.65
                elif calm and closes[i] > hi55:
                    w = 3.20
                elif calm and closes[i] > hi20:
                    w = 2.40
                elif calm or closes[i] > e20[i]:
                    w = 1.65
                else:
                    w = 1.00
                sig[i] = w
            else:
                if e10[i] < e30[i] and roc21 < 0.0 and ibs[i] > 0.25 and r2[i] > 15.0:
                    if closes[i] < lo20 or ibs[i] > 0.75 or r2[i] > 80.0:
                        sig[i] = -1.75
                    else:
                        sig[i] = -1.05
                elif closes[i] > e20[i] and ibs[i] < 0.20:
                    sig[i] = 0.65
        return sig

    # 2 Honestly Documented Failed Naive Pyramiding Myths
    if strat_id == "pyr_martingale_dip_btc_h4_raw":
        a14 = _atr(bars, 14)
        e50 = _ema(closes, 50)
        layer = 0
        entry = 0.0
        w_m = (0.0, 1.0, 1.8, 2.6, 3.5)
        for i in range(60, n):
            if layer == 0:
                if closes[i] < e50[i] - 1.5 * a14[i]:
                    layer = 1
                    entry = closes[i]
            else:
                loss_atr = (entry - closes[i]) / max(a14[i], 1e-9)
                if closes[i] >= entry + 2.0 * a14[i] or loss_atr >= 7.5:
                    layer = 0
                elif loss_atr >= 4.5 and layer < 4:
                    layer = 4
                elif loss_atr >= 3.0 and layer < 3:
                    layer = 3
                elif loss_atr >= 1.5 and layer < 2:
                    layer = 2
            sig[i] = w_m[layer]
        return sig

    if strat_id == "pyr_blind_chase_xau_h2_raw":
        a14 = _atr(bars, 14)
        st = 0
        layer = 0
        entry = 0.0
        trail = 0.0
        w_c = (0.0, 1.0, 1.8, 2.6, 3.4)
        for i in range(30, n):
            hi20 = max(highs[i - 20 : i])
            lo20 = min(lows[i - 20 : i])
            if st == 0:
                if closes[i] > hi20:
                    st = 1
                    layer = 1
                    entry = closes[i]
                    trail = closes[i] - 2.5 * a14[i]
                elif closes[i] < lo20:
                    st = -1
                    layer = 1
                    entry = closes[i]
                    trail = closes[i] + 2.5 * a14[i]
            elif st == 1:
                trail = max(trail, closes[i] - 2.5 * a14[i])
                if closes[i] < trail:
                    st = 0
                    layer = 0
                else:
                    g = (closes[i] - entry) / max(a14[i], 1e-9)
                    layer = 4 if g >= 2.4 else (3 if g >= 1.6 else (2 if g >= 0.8 else 1))
            else:
                trail = min(trail, closes[i] + 2.5 * a14[i])
                if closes[i] > trail:
                    st = 0
                    layer = 0
                else:
                    g = (entry - closes[i]) / max(a14[i], 1e-9)
                    layer = 4 if g >= 2.4 else (3 if g >= 1.6 else (2 if g >= 0.8 else 1))
            sig[i] = w_c[layer] if st == 1 else (-w_c[layer] if st == -1 else 0.0)
        return sig

    # Audit-DNA New-Asset & Sleeve Convex Generators (Pure Stdlib Causal)
    if strat_id in ("dna_eth_coil_d1", "dna_xau_convex_sleeve"):
        hi_l, lo_l, sma_m, tr_l, tr_s = 20, 18, 150, 4.2, 3.0
        e20 = _ema(closes, 20)
        e50 = _ema(closes, 50)
        sm = _sma(closes, sma_m)
        a14 = _atr(bars, 14)
        a20 = _atr(bars, 20)
        yz10 = _yang_zhang_vol(bars, 10)
        yz60 = _yang_zhang_vol(bars, 60)
        st = 0
        ent = 0.0
        pk = 0.0
        tr = 0.0
        was_coil = False
        for i in range(max(sma_m, 65) + 2, n):
            hi = max(highs[i - hi_l : i])
            lo = min(lows[i - lo_l : i])
            atr = max(a14[i], 1e-9)
            coil = any(yz10[k] <= yz60[k] * 0.92 for k in range(i - 4, i + 1))
            if st == 0:
                if closes[i] > hi and closes[i] > sm[i] and e20[i] > e50[i]:
                    st = 1; ent = closes[i]; pk = closes[i]; tr = closes[i] - tr_l * a20[i]; was_coil = coil
                elif closes[i] < lo and closes[i] < sm[i] and e20[i] < e50[i]:
                    st = -1; ent = closes[i]; pk = closes[i]; tr = closes[i] + tr_s * a20[i]; was_coil = coil
            elif st == 1:
                if closes[i] > pk:
                    pk = closes[i]
                tr = max(tr, closes[i] - tr_l * a20[i])
                if closes[i] < tr:
                    st = 0
                    if closes[i] < lo and closes[i] < sm[i] and e20[i] < e50[i]:
                        st = -1; ent = closes[i]; pk = closes[i]; tr = closes[i] + tr_s * a20[i]; was_coil = coil
            elif st == -1:
                if closes[i] < pk:
                    pk = closes[i]
                tr = min(tr, closes[i] + tr_s * a20[i])
                if closes[i] > tr:
                    st = 0
                    if closes[i] > hi and closes[i] > sm[i] and e20[i] > e50[i]:
                        st = 1; ent = closes[i]; pk = closes[i]; tr = closes[i] - tr_l * a20[i]; was_coil = coil
            w = 0.0
            if st == 1:
                g = (closes[i] - ent) / atr
                ddp = (pk - closes[i]) / atr
                cb = 1.15 if was_coil else 1.00
                if g >= 5.5 and ddp < 2.2:
                    w = 3.10 * cb
                elif g >= 2.8 and ddp < 2.4:
                    w = 2.30 * cb
                elif g >= 1.1 and ddp < 2.8:
                    w = 1.60 * cb
                else:
                    w = 1.00 * cb
            elif st == -1:
                g = (ent - closes[i]) / atr
                ddp = (closes[i] - pk) / atr
                if g >= 3.5 and ddp < 2.0:
                    w = -2.05
                elif g >= 1.4 and ddp < 2.5:
                    w = -1.35
                else:
                    w = -0.85
            sig[i] = max(-2.40, min(3.55, w))
        return sig

    if strat_id in ("dna_nvda_dip_pyr_d1", "dna_lly_dip_sleeve"):
        e10 = _ema(closes, 10)
        e20 = _ema(closes, 20)
        e30 = _ema(closes, 30)
        s200 = _sma(closes, 200)
        r2 = _rsi(closes, 2)
        ibs = _ibs_list(bars)
        yz10 = _yang_zhang_vol(bars, 10)
        yz60 = _yang_zhang_vol(bars, 60)
        for i in range(205, n):
            hi20 = max(highs[i - 20 : i])
            hi55 = max(highs[i - 55 : i])
            lo20 = min(lows[i - 20 : i])
            crsi2 = 0.5 * (r2[i] + r2[i - 1])
            roc21 = closes[i] / closes[i - 21] - 1.0
            calm = yz10[i] <= yz60[i] * 1.05
            if closes[i] > s200[i]:
                if ibs[i] < 0.22 or crsi2 < 20.0:
                    sig[i] = 2.65
                elif calm and closes[i] > hi55:
                    sig[i] = 3.20
                elif calm and closes[i] > hi20:
                    sig[i] = 2.40
                elif calm or closes[i] > e20[i]:
                    sig[i] = 1.65
                else:
                    sig[i] = 1.00
            elif e10[i] < e30[i] and roc21 < 0.0 and ibs[i] > 0.25 and r2[i] > 15.0:
                sig[i] = -1.75 if (closes[i] < lo20 or ibs[i] > 0.75 or r2[i] > 80.0) else -1.05
            elif closes[i] > e20[i] and ibs[i] < 0.20:
                sig[i] = 0.65
        return sig

    if strat_id == "dna_xrp_h4_hull_raw":
        hm = _hma(closes, 55)
        s200 = _sma(closes, 200)
        for i in range(202, n):
            if hm[i] > hm[i - 1] and closes[i] > s200[i]:
                sig[i] = 1.0
            elif hm[i] < hm[i - 1] and closes[i] < s200[i]:
                sig[i] = -0.80
        return sig

    if strat_id == "dna_oil_d1_tsmom_raw":
        for i in range(255, n):
            votes = 0.0
            for lb in (20, 60, 126, 252):
                votes += 1.0 if closes[i] > closes[i - lb] else -1.0
            sig[i] = votes / 4.0
        return sig

    # Non-Stock 4-Pillar Macro Signals (Clean Energy Brent & CME Rate-Cycle FX)
    if strat_id == "en_ukoil_brk_d1":
        a14 = _atr(bars, 14)
        yz10 = _yang_zhang_vol(bars, 10)
        yz60 = _yang_zhang_vol(bars, 60)
        st = 0
        ent = 0.0
        for i in range(65, n):
            hi15 = max(highs[i - 15 : i])
            lo15 = min(lows[i - 15 : i])
            lo8 = min(lows[i - 8 : i])
            hi8 = max(highs[i - 8 : i])
            atr = max(a14[i], 1e-9)
            if st == 0:
                if closes[i] > hi15:
                    st = 1; ent = closes[i]
                elif closes[i] < lo15:
                    st = -1; ent = closes[i]
            elif st == 1:
                if closes[i] < lo8:
                    st = -1 if closes[i] < lo15 else 0
                    if st == -1:
                        ent = closes[i]
            elif st == -1:
                if closes[i] > hi8:
                    st = 1 if closes[i] > hi15 else 0
                    if st == 1:
                        ent = closes[i]
            v_fac = 0.75 if yz10[i] > yz60[i] * 1.55 else 1.0
            if st == 1:
                g = (closes[i] - ent) / atr
                sig[i] = (1.65 if g >= 2.0 else 1.20) * v_fac
            elif st == -1:
                g = (ent - closes[i]) / atr
                sig[i] = -(1.50 if g >= 2.0 else 1.10) * v_fac
        return sig

    if strat_id == "fx_usdjpy_rate_d1":
        a14 = _atr(bars, 14)
        e20 = _ema(closes, 20)
        s200 = _sma(closes, 200)
        yz10 = _yang_zhang_vol(bars, 10)
        yz60 = _yang_zhang_vol(bars, 60)
        st = 0
        ent = 0.0
        pk = 0.0
        for i in range(256, n):
            r12_1 = closes[i - 21] / closes[i - 252] - 1.0
            r3 = closes[i] / closes[i - 63] - 1.0
            r1 = closes[i] / closes[i - 21] - 1.0
            atr = max(a14[i], 1e-9)
            calm = yz10[i] <= yz60[i] * 1.15
            bull = (r12_1 > 0.0 and r3 > 0.0)
            bear = (r12_1 < -0.02 and r3 < -0.02 and closes[i] < s200[i] and closes[i] < e20[i])
            raw_d = 1 if bull else (-1 if bear else 0)
            if raw_d != st:
                st = raw_d; ent = closes[i]; pk = closes[i]
            elif st == 1 and closes[i] > pk:
                pk = closes[i]
            elif st == -1 and closes[i] < pk:
                pk = closes[i]
            if st == 1:
                g = (closes[i] - ent) / atr
                ddp = (pk - closes[i]) / atr
                if g >= 3.5 and r1 > 0.0 and ddp < 2.2:
                    sig[i] = 2.40 if calm else 1.85
                elif g >= 1.5 and closes[i] > e20[i] and ddp < 2.4:
                    sig[i] = 1.75
                elif closes[i] > e20[i]:
                    sig[i] = 1.30
                else:
                    sig[i] = 0.85
            elif st == -1:
                g = (ent - closes[i]) / atr
                sig[i] = -1.45 if g >= 2.0 else -0.95
        return sig

    if strat_id == "fxen_xngusd_d1_ema_raw":
        e10 = _ema(closes, 10)
        e40 = _ema(closes, 40)
        for i in range(42, n):
            sig[i] = 1.2 if e10[i] > e40[i] else -1.2
        return sig

    # Omni Multi-Engine Swap-Free Hybrids (Trend + Mean Reversion + Squeeze + Bear Short)
    if strat_id == "omni_btc_hybrid_d1":
        s_tr = generate_signal_series("pyr_squeeze_igniter_btc_d1", bars)
        s_hm = generate_signal_series("av_hma_squeeze_ls", bars)
        s200 = _sma(closes, 200)
        r2 = _rsi(closes, 2)
        ibs = _ibs_list(bars)
        for i in range(205, n):
            mr = 0.85 if (closes[i] > s200[i] and (ibs[i] < 0.18 or r2[i] < 12.0)) else (
                -0.75 if (closes[i] < s200[i] and (ibs[i] > 0.82 or r2[i] > 88.0)) else 0.0
            )
            sig[i] = max(-2.80, min(3.60, 0.65 * s_tr[i] + 0.45 * s_hm[i] + 0.45 * mr))
        return sig

    if strat_id == "omni_eth_hybrid_d1":
        s_cl = generate_signal_series("dna_eth_coil_d1", bars)
        s_hm = generate_signal_series("av_hma_squeeze_ls", bars)
        s200 = _sma(closes, 200)
        r2 = _rsi(closes, 2)
        ibs = _ibs_list(bars)
        for i in range(205, n):
            mr = 0.75 if (closes[i] > s200[i] and (ibs[i] < 0.18 or r2[i] < 12.0)) else (
                -0.75 if (closes[i] < s200[i] and (ibs[i] > 0.82 or r2[i] > 88.0)) else 0.0
            )
            sig[i] = max(-2.60, min(3.40, 0.65 * s_cl[i] + 0.40 * s_hm[i] + 0.40 * mr))
        return sig

    if strat_id == "omni_ustec_hybrid_d1":
        s_tr = generate_signal_series("pyr_dual_hyper_ustec_d1", bars)
        s_mr = generate_signal_series("ibs_crsi2_ustec", bars)
        e10 = _ema(closes, 10)
        e30 = _ema(closes, 30)
        s200 = _sma(closes, 200)
        r2 = _rsi(closes, 2)
        ibs = _ibs_list(bars)
        for i in range(205, n):
            base = 0.48 * s_tr[i] + 0.55 * s_mr[i]
            if closes[i] < s200[i] and e10[i] < e30[i]:
                roc21 = closes[i] / closes[i - 21] - 1.0
                if roc21 < 0.0 and (ibs[i] > 0.72 or r2[i] > 78.0):
                    base = min(base, -1.75)
                elif roc21 < -0.02 and ibs[i] > 0.25 and r2[i] > 18.0:
                    base = min(base, -1.25)
            sig[i] = max(-2.20, min(2.40, base))
        return sig

    if strat_id == "omni_btc_mr_h4_raw":
        e20 = _ema(closes, 20)
        em = _ema(closes, 360)
        a14 = _atr(bars, 14)
        r2 = _rsi(closes, 2)
        ibs = _ibs_list(bars)
        chop = _choppiness(bars, 14)
        pos = 0.0
        hold = 0
        for i in range(380, n):
            atr = max(a14[i], 1e-9)
            z = (closes[i] - e20[i]) / atr
            if pos == 0.0:
                if closes[i] > em[i] and (z <= -1.7 or (r2[i] < 10.0 and ibs[i] < 0.22)):
                    pos = 1.65 if z <= -2.3 else 1.25
                    hold = 0
                elif closes[i] < em[i] and (z >= 1.7 or (r2[i] > 90.0 and ibs[i] > 0.78)):
                    pos = -1.45 if z >= 2.3 else -1.10
                    hold = 0
                elif chop[i] >= 55.0 and z >= 2.8 and r2[i] > 93.0:
                    pos = -0.95
                    hold = 0
            elif pos > 0.0:
                hold += 1
                if z >= 0.6 or r2[i] > 80.0 or hold >= 18:
                    pos = 0.0
            elif pos < 0.0:
                hold += 1
                if z <= -0.6 or r2[i] < 20.0 or hold >= 18:
                    pos = 0.0
            sig[i] = pos
        return sig

    if strat_id == "omni_xptusd_d1_raw":
        e20 = _ema(closes, 20)
        e50 = _ema(closes, 50)
        s200 = _sma(closes, 200)
        a14 = _atr(bars, 14)
        r2 = _rsi(closes, 2)
        ibs = _ibs_list(bars)
        yz10 = _yang_zhang_vol(bars, 10)
        yz60 = _yang_zhang_vol(bars, 60)
        st = 0
        ent = 0.0
        tr = 0.0
        for i in range(205, n):
            hi20 = max(highs[i - 20 : i])
            lo18 = min(lows[i - 18 : i])
            atr = max(a14[i], 1e-9)
            roc63 = closes[i] / closes[i - 63] - 1.0
            roc189 = closes[i] / closes[i - 189] - 1.0
            day = int(bars[i]["date"][8:10])
            tom = (day >= 27 or day <= 4)
            calm = yz10[i] <= yz60[i] * 1.10
            if st == 0:
                if closes[i] > hi20 and closes[i] > s200[i]:
                    st = 1; ent = closes[i]; tr = closes[i] - 3.6 * atr
                elif closes[i] < lo18 and closes[i] < s200[i] and e20[i] < e50[i]:
                    st = -1; ent = closes[i]; tr = closes[i] + 2.8 * atr
            elif st == 1:
                tr = max(tr, closes[i] - 3.6 * atr)
                if closes[i] < tr:
                    st = 0
            elif st == -1:
                tr = min(tr, closes[i] + 2.8 * atr)
                if closes[i] > tr:
                    st = 0
            e1 = (1.65 if (closes[i] - ent) / atr >= 2.0 else 1.05) if st == 1 else (
                (-1.35 if (ent - closes[i]) / atr >= 2.0 else -0.85) if st == -1 else 0.0
            )
            e2 = 1.25 if (closes[i] > s200[i] and (ibs[i] < 0.22 or r2[i] < 15.0)) else (
                -0.95 if (closes[i] < s200[i] and e20[i] < e50[i] and (ibs[i] > 0.78 or r2[i] > 85.0)) else 0.0
            )
            e3 = 0.0
            if closes[i] > s200[i] and (roc63 > 0.0 or roc189 > 0.0):
                e3 = (1.10 if (roc63 > 0.0 and roc189 > 0.0) else 0.65) * (1.30 if tom else 1.0)
                if calm:
                    e3 *= 1.10
            sig[i] = max(-2.20, min(3.10, 0.55 * e1 + 0.55 * e2 + 0.55 * e3))
        return sig

    # --- Swap-Free Apex-DNA Single-Asset & Sleeve Signal Generators ---
    if strat_id == "apex_btc_h2_quad":
        opens = [b["o"] for b in bars]
        e_core = _ema(closes, 400)
        e_d50 = _ema(closes, 600)
        e20 = _ema(closes, 20)
        a14 = _atr(bars, 14)
        a20 = _atr(bars, 20)
        r19 = _rsi(closes, 19)
        chop = _choppiness(bars, 14)
        adx, pdi, mdi = _adx(bars, 14)
        _, bbu, bbl = _bb_bands(closes, 20, 2.0)
        e1_st = 0; e1_ent = 0.0; e1_pk = 0.0; e1_tr = 0.0; e1_cd = 0; sqz_cd = 0
        e3_st = 0; e3_ent = 0.0; e3_tr = 0.0; e3_age = 0; e3_cd = 0
        e4_st = 0; e4_ent = 0.0; e4_tr = 0.0; e4_age = 0; e4_cd = 0
        for i in range(610, n):
            c = closes[i]; o = opens[i]; h = highs[i]; l = lows[i]
            atr = max(a14[i], 1e-9); atr20 = max(a20[i], 1e-9)
            ds = bars[i]["date"]
            is_wknd = dt.date(int(ds[0:4]), int(ds[5:7]), int(ds[8:10])).weekday() >= 5
            if e1_cd > 0: e1_cd -= 1
            if sqz_cd > 0: sqz_cd -= 1
            if e3_cd > 0: e3_cd -= 1
            if e4_cd > 0: e4_cd -= 1
            if (c - min(lows[i - 5 : i + 1])) > 3.5 * atr and c > closes[i - 1] and (c - o) > 1.0 * atr:
                sqz_cd = 12
                if e1_st == -1: e1_st = 0
                if e3_st == -1: e3_st = 0
                if e4_st == -1: e4_st = 0
            vol_stop = c < (max(highs[i - 160 : i]) - 6.0 * atr)
            if e1_st == 1:
                if c > e1_pk: e1_pk = c
                e1_tr = max(e1_tr, c - 3.2 * atr)
                if c < e1_tr: e1_st = 0; e1_cd = 6
            elif e1_st == -1:
                if c < e1_pk: e1_pk = c
                e1_tr = min(e1_tr, c + 3.0 * atr)
                if c > e1_tr: e1_st = 0; e1_cd = 6
            if e1_st == 0 and e1_cd == 0 and not is_wknd:
                if c > e_core[i] + 0.20 * atr and c > e_d50[i] and r19[i] < 72.0 and chop[i] <= 55.0 and not vol_stop:
                    e1_st = 1; e1_ent = c; e1_pk = c; e1_tr = c - 3.2 * atr
                elif sqz_cd == 0 and c < e_core[i] - 0.20 * atr and c < e_d50[i] and r19[i] > 28.0 and chop[i] <= 55.0:
                    e1_st = -1; e1_ent = c; e1_pk = c; e1_tr = c + 3.0 * atr
            e1_layer = 0; e1_w = 0.0
            if e1_st == 1:
                g = (c - e1_ent) / atr; ddp = (e1_pk - c) / atr; fr = (e1_tr >= e1_ent)
                if g >= 5.5 and fr and ddp < 2.2 and chop[i] <= 55.0: e1_layer = 3; e1_w = 2.45
                elif g >= 2.2 and (fr or g >= 2.8) and ddp < 2.4 and chop[i] <= 55.0: e1_layer = 2; e1_w = 1.75
                else: e1_layer = 1; e1_w = 1.05
            elif e1_st == -1:
                g = (e1_ent - c) / atr; ddp = (c - e1_pk) / atr; fr = (e1_tr <= e1_ent)
                if g >= 3.5 and fr and ddp < 2.0: e1_layer = 2; e1_w = -1.65
                else: e1_layer = 1; e1_w = -1.00
            if e3_st == 1:
                e3_age += 1
                if (c - e3_ent) >= 1.2 * atr20: e3_tr = max(e3_tr, c - 2.4 * atr20)
                if c < e3_tr or (e3_age >= 16 and (c - e3_ent) < 0.3 * atr20): e3_st = 0; e3_cd = 6
            elif e3_st == -1:
                e3_age += 1
                if (e3_ent - c) >= 1.2 * atr20: e3_tr = min(e3_tr, c + 2.2 * atr20)
                if c > e3_tr or (e3_age >= 16 and (e3_ent - c) < 0.3 * atr20): e3_st = 0; e3_cd = 6
            if e3_st == 0 and e3_cd == 0 and not is_wknd and chop[i] <= 52.0 and (h - l) <= 2.8 * atr20:
                sqz_p = any(bbu[i - s] < e20[i - s] + 1.8 * a20[i - s] and bbl[i - s] > e20[i - s] - 1.8 * a20[i - s] for s in range(2, 8))
                if sqz_p:
                    hi9 = max(highs[i - 9 : i]); lo9 = min(lows[i - 9 : i])
                    if c > hi9 and c > o and c > e_d50[i] and not vol_stop:
                        e3_st = 1; e3_ent = c; e3_tr = c - 2.4 * atr20; e3_age = 0
                    elif sqz_cd == 0 and c < lo9 and c < o and c < e_d50[i]:
                        e3_st = -1; e3_ent = c; e3_tr = c + 2.2 * atr20; e3_age = 0
            if e4_st == 1:
                e4_age += 1
                if (c - e4_ent) >= 1.2 * atr: e4_tr = max(e4_tr, c - 2.6 * atr)
                if c < e4_tr or (e4_age >= 20 and (c - e4_ent) < 0.25 * atr): e4_st = 0; e4_cd = 6
            elif e4_st == -1:
                e4_age += 1
                if (e4_ent - c) >= 1.2 * atr: e4_tr = min(e4_tr, c + 2.4 * atr)
                if c > e4_tr or (e4_age >= 20 and (e4_ent - c) < 0.25 * atr): e4_st = 0; e4_cd = 6
            if e4_st == 0 and e4_cd == 0 and not is_wknd and adx[i] >= 24.0 and chop[i] <= 52.0 and (h - l) <= 2.8 * atr:
                hi18 = max(highs[i - 18 : i]); lo18 = min(lows[i - 18 : i])
                if c > hi18 and c > o and pdi[i] > mdi[i] and c > e_d50[i] and not vol_stop:
                    e4_st = 1; e4_ent = c; e4_tr = c - 2.6 * atr; e4_age = 0
                elif sqz_cd == 0 and c < lo18 and c < o and mdi[i] > pdi[i] and c < e_d50[i]:
                    e4_st = -1; e4_ent = c; e4_tr = c + 2.4 * atr; e4_age = 0
            as_buy = 1.30 if e1_st <= 0 else (0.55 if e1_layer >= 2 else 0.90)
            as_sell = 1.20 if e1_st >= 0 else 0.60
            e3_w = (0.75 * as_buy) if e3_st == 1 else ((-0.65 * as_sell) if e3_st == -1 else 0.0)
            e4_w = (0.65 * as_buy) if e4_st == 1 else ((-0.55 * as_sell) if e4_st == -1 else 0.0)
            sig[i] = max(-2.50, min(3.30, e1_w + e3_w + e4_w))
        return sig

    if strat_id == "apex_eth_h4_quad":
        opens = [b["o"] for b in bars]
        hm_f = _hma(closes, 120); hm_s = _hma(closes, 300)
        e_mac = _ema(closes, 360); s_mac = _sma(closes, 720); e20 = _ema(closes, 20)
        a14 = _atr(bars, 14); a20 = _atr(bars, 20)
        chop = _choppiness(bars, 14); adx, _, _ = _adx(bars, 14)
        r3 = _rsi(closes, 3); _, bbu, bbl = _bb_bands(closes, 20, 2.0)
        core_dir = 0; core_ent = 0.0; core_pk = 0.0
        e3_st = 0; e3_ent = 0.0; e3_tr = 0.0; e3_age = 0; sqz_cd = 0
        for i in range(725, n):
            c = closes[i]; o = opens[i]; h = highs[i]; l = lows[i]
            atr = max(a14[i], 1e-9); atr20 = max(a20[i], 1e-9)
            ds = bars[i]["date"]
            is_wknd = dt.date(int(ds[0:4]), int(ds[5:7]), int(ds[8:10])).weekday() >= 5
            if sqz_cd > 0: sqz_cd -= 1
            if (c - min(lows[i - 2], lows[i - 1], l)) > 3.8 * atr and c > closes[i - 1] and (c - o) > 1.0 * atr:
                sqz_cd = 6
                if e3_st == -1: e3_st = 0
            strong_bull = (hm_f[i] > hm_f[i - 1] and hm_f[i] > hm_s[i] and c > e_mac[i] and c > s_mac[i])
            mild_bull = (hm_f[i] > hm_f[i - 1] and c > s_mac[i])
            strong_bear = (hm_f[i] < hm_f[i - 1] and hm_f[i] < hm_s[i] and c < e_mac[i] and c < s_mac[i])
            mild_bear = (hm_f[i] < hm_f[i - 1] and c < e_mac[i] and c < s_mac[i] and adx[i] >= 20.0)
            raw_dir = 1 if (strong_bull or mild_bull) else (-1 if ((strong_bear or mild_bear) and sqz_cd == 0) else 0)
            if raw_dir != core_dir: core_dir = raw_dir; core_ent = c; core_pk = c
            elif core_dir == 1 and c > core_pk: core_pk = c
            elif core_dir == -1 and c < core_pk: core_pk = c
            e1_layer = 0; e1_w = 0.0
            if core_dir == 1:
                g = (c - core_ent) / atr; ddp = (core_pk - c) / atr
                if not strong_bull: e1_layer = 1; e1_w = 0.70
                elif g >= 5.5 and ddp < 2.2 and chop[i] <= 58.0: e1_layer = 3; e1_w = 2.65
                elif g >= 2.5 and ddp < 2.4 and chop[i] <= 58.0: e1_layer = 2; e1_w = 1.90
                else: e1_layer = 1; e1_w = 1.15
            elif core_dir == -1:
                g = (core_ent - c) / atr; ddp = (c - core_pk) / atr
                if strong_bear and g >= 4.0 and ddp < 2.0 and chop[i] <= 58.0: e1_layer = 3; e1_w = -2.60
                elif strong_bear and g >= 1.8 and ddp < 2.4: e1_layer = 2; e1_w = -1.80
                else: e1_layer = 1; e1_w = -1.20
            if e3_st == 1:
                e3_age += 1
                if (c - e3_ent) >= 1.2 * atr20: e3_tr = max(e3_tr, c - 3.0 * atr20)
                if c < e3_tr or (e3_age >= 10 and (c - e3_ent) < 0.35 * atr20): e3_st = 0
            elif e3_st == -1:
                e3_age += 1
                if (e3_ent - c) >= 1.2 * atr20: e3_tr = min(e3_tr, c + 2.6 * atr20)
                if c > e3_tr or (e3_age >= 10 and (e3_ent - c) < 0.35 * atr20): e3_st = 0
            if e3_st == 0 and not is_wknd and chop[i] <= 56.0 and (h - l) <= 2.8 * atr20:
                sqz_p = any(bbu[i - s] < e20[i - s] + 1.8 * a20[i - s] and bbl[i - s] > e20[i - s] - 1.8 * a20[i - s] for s in range(2, 8))
                if sqz_p:
                    hi12 = max(highs[i - 12 : i]); lo12 = min(lows[i - 12 : i])
                    if c > hi12 and c > o and c > e_mac[i]: e3_st = 1; e3_ent = c; e3_tr = c - 3.0 * atr20; e3_age = 0
                    elif sqz_cd == 0 and c < lo12 and c < o and c < e_mac[i]: e3_st = -1; e3_ent = c; e3_tr = c + 2.6 * atr20; e3_age = 0
            as_b = 1.30 if core_dir <= 0 else (0.50 if e1_layer >= 2 else 0.85)
            as_s = 1.25 if core_dir >= 0 else (0.50 if e1_layer >= 2 else 0.85)
            e3_w = (0.95 * as_b) if e3_st == 1 else ((-1.10 * as_s) if e3_st == -1 else 0.0)
            e4_w = 0.45 if (core_dir == 1 and r3[i] < 15.0) else (-0.55 if (core_dir == -1 and r3[i] > 85.0 and sqz_cd == 0) else 0.0)
            sig[i] = max(-2.80, min(3.35, e1_w + e3_w + e4_w))
        return sig

    if strat_id in ("apex_bnb_d1_ens", "apex_sol_d1_ens"):
        bear_scale = 1.25 if strat_id == "apex_sol_d1_ens" else 1.20
        e20 = _ema(closes, 20); e50 = _ema(closes, 50); s150 = _sma(closes, 150)
        hm34 = _hma(closes, 34); hm89 = _hma(closes, 89)
        a14 = _atr(bars, 14); chop = _choppiness(bars, 14)
        yz10 = _yang_zhang_vol(bars, 10); yz60 = _yang_zhang_vol(bars, 60)
        lbs = (10, 20, 40, 80); sts = [0, 0, 0, 0]; trs = [0.0, 0.0, 0.0, 0.0]
        for i in range(155, n):
            c = closes[i]; atr = max(a14[i], 1e-9); tot = 0.0
            for idx, L in enumerate(lbs):
                hi = max(highs[i - L : i]); lo = min(lows[i - L : i]); st = sts[idx]
                if st == 1:
                    trs[idx] = max(trs[idx], c - 3.6 * atr)
                    if c < trs[idx] or c < lo: st = -1 if (c < lo and c < e50[i]) else 0; trs[idx] = c + 2.8 * atr
                elif st == -1:
                    trs[idx] = min(trs[idx], c + 2.8 * atr)
                    if c > trs[idx] or c > hi: st = 1 if (c > hi and c > e50[i]) else 0; trs[idx] = c - 3.6 * atr
                else:
                    if c > hi and c > e50[i] and chop[i] <= 58.0: st = 1; trs[idx] = c - 3.6 * atr
                    elif c < lo and c < e50[i] and chop[i] <= 58.0: st = -1; trs[idx] = c + 2.8 * atr
                sts[idx] = st
                tot += (1.0 if st == 1 else (-1.0 * bear_scale if st == -1 else 0.0))
            avg = tot / 4.0
            e1 = 2.60 if avg >= 0.99 else (-2.15 * bear_scale if avg <= -0.95 * bear_scale else avg * 1.85)
            sq = yz10[i] / max(yz60[i], 0.05)
            boost = 1.28 if sq < 0.85 else (0.78 if sq > 1.65 else 1.0)
            e2 = 0.0
            if hm34[i] > hm34[i - 1] and hm34[i] > hm89[i] and c > s150[i]: e2 = 1.20 * boost
            elif hm34[i] < hm34[i - 1] and hm34[i] < hm89[i] and c < s150[i]: e2 = -1.15 * boost * bear_scale
            elif hm34[i] < hm34[i - 1] and c < e20[i] and e20[i] < e50[i]: e2 = -0.65 * bear_scale
            sig[i] = max(-2.65, min(3.30, 0.62 * e1 + 0.45 * e2))
        return sig

    if strat_id == "apex_xau_h2_penta":
        opens = [b["o"] for b in bars]
        s_kc = generate_signal_series("ar_keltner_chop_xau_h2", bars)
        s_brk = generate_signal_series("mtf_xau_h2_brk_ls", bars)
        e20 = _ema(closes, 20); e400 = _ema(closes, 400)
        a20 = _atr(bars, 20); _, bbu, bbl = _bb_bands(closes, 20, 2.0)
        sq_st = 0; sq_tr = 0.0
        for i in range(410, n):
            c = closes[i]; o = opens[i]; atr20 = max(a20[i], 1e-9)
            if sq_st == 1:
                sq_tr = max(sq_tr, c - 4.4 * atr20)
                if c < sq_tr: sq_st = 0
            elif sq_st == -1:
                sq_tr = min(sq_tr, c + 3.4 * atr20)
                if c > sq_tr: sq_st = 0
            if sq_st == 0 and (highs[i] - lows[i]) <= 2.6 * atr20:
                sqz_p = any(bbu[i - s] < e20[i - s] + 1.8 * a20[i - s] and bbl[i - s] > e20[i - s] - 1.8 * a20[i - s] for s in range(2, 8))
                if sqz_p:
                    hi14 = max(highs[i - 14 : i]); lo14 = min(lows[i - 14 : i])
                    if c > hi14 and c > o and c > e400[i]: sq_st = 1; sq_tr = c - 4.4 * atr20
                    elif c < lo14 and c < o and c < e400[i]: sq_st = -1; sq_tr = c + 3.4 * atr20
            sq_w = 0.90 if sq_st == 1 else (-0.80 if sq_st == -1 else 0.0)
            sig[i] = max(-2.20, min(3.10, 0.72 * s_kc[i] + 0.65 * s_brk[i] + 0.45 * sq_w))
        return sig

    if strat_id == "apex_ukoil_d1":
        e100 = _ema(closes, 100); a14 = _atr(bars, 14)
        r4 = _rsi(closes, 4); ibs = _ibs_list(bars)
        yz10 = _yang_zhang_vol(bars, 10); yz60 = _yang_zhang_vol(bars, 60)
        st = 0; ent = 0.0; pb = 0; pb_age = 0
        for i in range(130, n):
            c = closes[i]; atr = max(a14[i], 1e-9)
            hi15 = max(highs[i - 15 : i]); lo15 = min(lows[i - 15 : i])
            hi8 = max(highs[i - 8 : i]); lo8 = min(lows[i - 8 : i])
            roc63 = c / closes[i - 63] - 1.0
            if st == 0:
                if c > hi15: st = 1; ent = c
                elif c < lo15: st = -1; ent = c
            elif st == 1 and c < lo8:
                st = -1 if c < lo15 else 0
                if st == -1: ent = c
            elif st == -1 and c > hi8:
                st = 1 if c > hi15 else 0
                if st == 1: ent = c
            e1 = (2.15 if ((c - ent) / atr >= 3.0 and roc63 > 0.0) else (1.65 if (c - ent) / atr >= 1.5 else 1.20)) if st == 1 else (
                (-1.90 if ((ent - c) / atr >= 3.0 and roc63 < 0.0) else (-1.50 if (ent - c) / atr >= 1.5 else -1.10)) if st == -1 else 0.0
            )
            if pb == 1:
                pb_age += 1
                if c > highs[i - 1] or ibs[i] > 0.78 or pb_age >= 5: pb = 0
            elif pb == -1:
                pb_age += 1
                if c < lows[i - 1] or ibs[i] < 0.22 or pb_age >= 5: pb = 0
            if pb == 0:
                if c > e100[i] and roc63 > 0.0 and (r4[i] < 24.0 or ibs[i] < 0.20): pb = 1; pb_age = 0
                elif c < e100[i] and roc63 < 0.0 and (r4[i] > 76.0 or ibs[i] > 0.80): pb = -1; pb_age = 0
            e2 = 0.85 if pb == 1 else (-0.85 if pb == -1 else 0.0)
            v_fac = 0.75 if yz10[i] > yz60[i] * 1.55 else (1.10 if yz10[i] < yz60[i] * 0.90 else 1.0)
            sig[i] = max(-2.40, min(2.60, (0.72 * e1 + 0.42 * e2) * v_fac))
        return sig

    if strat_id == "apex_chfjpy_d1":
        e20 = _ema(closes, 20); s200 = _sma(closes, 200); a14 = _atr(bars, 14)
        yz10 = _yang_zhang_vol(bars, 10); yz60 = _yang_zhang_vol(bars, 60)
        st = 0; ent = 0.0; pk = 0.0
        for i in range(256, n):
            c = closes[i]; atr = max(a14[i], 1e-9)
            r12_1 = closes[i - 21] / closes[i - 252] - 1.0; r3 = c / closes[i - 63] - 1.0; r1 = c / closes[i - 21] - 1.0
            calm = yz10[i] <= yz60[i] * 1.15
            bull = (r12_1 > 0.0 and r3 > 0.0 and c > s200[i])
            bear = (r12_1 < -0.02 and r3 < -0.02 and c < s200[i] and c < e20[i])
            raw_d = 1 if bull else (-1 if bear else 0)
            if raw_d != st: st = raw_d; ent = c; pk = c
            elif st == 1 and c > pk: pk = c
            elif st == -1 and c < pk: pk = c
            if st == 1:
                g = (c - ent) / atr; ddp = (pk - c) / atr
                if g >= 3.5 and r1 > 0.0 and ddp < 2.2: sig[i] = 2.40 if calm else 1.85
                elif g >= 1.5 and c > e20[i] and ddp < 2.4: sig[i] = 1.75
                else: sig[i] = 1.25 if c > e20[i] else 0.85
            elif st == -1:
                sig[i] = -1.55 if (ent - c) / atr >= 2.0 else -1.00
        return sig

    # --- 2 Honestly Documented Failed Swap-Free Myths ---
    if strat_id == "myth_sol_bb20_mr_h4_raw":
        mid, bbu, bbl = _bb_bands(closes, 20, 2.0)
        st = 0
        for i in range(25, n):
            if st == 0:
                if closes[i] < bbl[i]: st = 1
                elif closes[i] > bbu[i]: st = -1
            elif st == 1 and closes[i] >= mid[i]: st = 0
            elif st == -1 and closes[i] <= mid[i]: st = 0
            sig[i] = float(st)
        return sig

    if strat_id == "myth_ustec_h1_ny_orb_raw":
        a20 = _atr(bars, 20); e_d50 = _ema(closes, 600)
        cday = ""; or_h = 0.0; or_l = 1e18; or_ready = False; orb_st = 0; orb_tr = 0.0; orb_done = False
        for i in range(605, n):
            ds = bars[i]["date"]; dk = ds[:10]; hr = int(ds[11:13]) if len(ds) >= 13 else 0
            ny_open = 13 if _is_us_dst(ds) else 14
            if dk != cday:
                cday = dk; or_h = 0.0; or_l = 1e18; or_ready = False; orb_st = 0; orb_done = False
            c = closes[i]; atr = max(a20[i], 1e-9)
            if hr == ny_open:
                or_h = highs[i]; or_l = lows[i]; or_ready = (or_h - or_l) <= 1.5 * atr
            if ny_open < hr <= ny_open + 6:
                if orb_st == 1:
                    orb_tr = max(orb_tr, c - 1.5 * atr)
                    if c < orb_tr: orb_st = 0
                elif orb_st == -1:
                    orb_tr = min(orb_tr, c + 1.5 * atr)
                    if c > orb_tr: orb_st = 0
                if orb_st == 0 and or_ready and not orb_done:
                    if c > or_h and c > e_d50[i]: orb_st = 1; orb_tr = 0.5 * (or_h + or_l); orb_done = True
                    elif c < or_l and c < e_d50[i]: orb_st = -1; orb_tr = 0.5 * (or_h + or_l); orb_done = True
                sig[i] = 1.45 if orb_st == 1 else (-1.45 if orb_st == -1 else 0.0)
            elif 7 <= hr < ny_open:
                if c > e_d50[i]: sig[i] = 0.90
            else:
                orb_st = 0
        return sig

    return sig


# ---------------------------------------------------------------------------
# Pure-Stdlib Statistical Metrics & 1,000-Path Compounding MC Ruin Audit
# ---------------------------------------------------------------------------
def _norm_cdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def _safe_round(v: float, nd: int = 2) -> float:
    if math.isnan(v) or math.isinf(v):
        return 0.0
    return round(float(v), nd)


def _compute_metrics_from_returns(
    dates: list[str],
    net_r: list[float],
    eq: list[float],
    trade_rets: list[float],
    exposure_days: int,
    spread_cost_2x_r: list[float],
    margin_levels: list[float],
    n_trials: int = 28,
    seed: int = 42,
    unbraked_r: list[float] | None = None,
    long_days: int = 0,
    short_days: int = 0,
    long_pnl_sum: float = 0.0,
    short_pnl_sum: float = 0.0,
    dd_tiers: tuple[float, float, float] = (-0.10, -0.16, -0.24),
    dd_mults: tuple[float, float, float] = (0.75, 0.50, 0.25),
    use_fast_vol: bool = False,
    timeframe: str = "D1",
    bpy: float = 252.0,
    skip_mc: bool = False,
) -> dict[str, Any]:
    n = len(net_r)
    if n < 30:
        return {}
    d0 = dt.date.fromisoformat(dates[0][:10])
    d1 = dt.date.fromisoformat(dates[-1][:10])
    cal_days = max((d1 - d0).days, 1)
    years = max(cal_days / 365.25, 0.5)
    eff_bpy = 252.0 if timeframe == "D1" else max(bpy, 12.0)
    bars_per_day = n / cal_days
    final_mult = eq[-1]
    cagr = (final_mult ** (1.0 / years) - 1.0) * 100.0 if final_mult > 0 else -100.0
    total_ret = (final_mult - 1.0) * 100.0

    mean_d = sum(net_r) / n
    var_d = sum((x - mean_d) ** 2 for x in net_r) / max(1, n - 1)
    sd_d = math.sqrt(var_d)
    ann_vol = sd_d * math.sqrt(eff_bpy)
    sharpe = (mean_d * eff_bpy) / ann_vol if ann_vol > 1e-9 else 0.0

    down_sq = sum(x * x for x in net_r if x < 0.0) / n
    dd_vol = math.sqrt(down_sq) * math.sqrt(eff_bpy)
    sortino = (mean_d * eff_bpy) / dd_vol if dd_vol > 1e-9 else 0.0

    peak = 1.0
    dds = []
    max_dd = 0.0
    uw_cur = 0
    uw_max = 0
    for e in eq:
        if e >= peak:
            peak = e
            uw_cur = 0
        else:
            uw_cur += 1
            if uw_cur > uw_max:
                uw_max = uw_cur
        dd = (e - peak) / peak
        dds.append(dd * 100.0)
        if dd < max_dd:
            max_dd = dd
    max_dd_pct = max_dd * 100.0
    uw_days_out = int(uw_max) if timeframe == "D1" else (int(uw_max * 7) if timeframe == "W1" else int(round(uw_max / max(bars_per_day, 1.0))))
    ulcer = math.sqrt(sum(d * d for d in dds) / n)
    calmar = cagr / abs(max_dd_pct) if max_dd_pct < -0.5 else 0.0
    martin = (mean_d * eff_bpy * 100.0) / ulcer if ulcer > 0.1 else 0.0
    rec_factor = total_ret / abs(max_dd_pct) if max_dd_pct < -0.5 else 0.0

    pos_sum = sum(x for x in net_r if x > 0.0)
    neg_sum = abs(sum(x for x in net_r if x < 0.0))
    omega = pos_sum / neg_sum if neg_sum > 1e-9 else 9.9
    g2p = sum(net_r) / neg_sum if neg_sum > 1e-9 else 9.9

    sr_sorted = sorted(net_r)
    i5 = max(0, int(0.05 * n) - 1)
    i95 = min(n - 1, int(0.95 * n))
    var95 = sr_sorted[i5] * 100.0
    tail_slice = sr_sorted[: i5 + 1]
    cvar95 = (sum(tail_slice) / len(tail_slice)) * 100.0
    tail_ratio = abs(sr_sorted[i95]) / max(abs(sr_sorted[i5]), 1e-9)

    if sd_d > 1e-12:
        skew = sum(((x - mean_d) / sd_d) ** 3 for x in net_r) / n
        kurt = sum(((x - mean_d) / sd_d) ** 4 for x in net_r) / n - 3.0
    else:
        skew, kurt = 0.0, 0.0

    # IS vs OOS (2020+ for long D1/W1 series; 60/40 chronological split for intraday)
    if timeframe in ("D1", "W1") and dates[0][:10] < "2020-01-01":
        is_r = [net_r[i] for i in range(n) if dates[i][:10] < "2020-01-01"]
        oos_r = [net_r[i] for i in range(n) if dates[i][:10] >= "2020-01-01"]
    else:
        split_idx = int(n * 0.60)
        is_r = net_r[:split_idx]
        oos_r = net_r[split_idx:]
    def _sr(arr: list[float]) -> float:
        if len(arr) < 30:
            return 0.0
        m = sum(arr) / len(arr)
        sd = math.sqrt(sum((x - m) ** 2 for x in arr) / max(1, len(arr) - 1))
        return (m / sd) * math.sqrt(eff_bpy) if sd > 1e-12 else 0.0
    is_sr = _sr(is_r)
    oos_sr = _sr(oos_r)
    wfe = (oos_sr / is_sr * 100.0) if is_sr > 0.1 else (100.0 if oos_sr > 0.3 else 0.0)

    # PSR & DSR (Bailey & Lopez de Prado 2014)
    sr_bar = sharpe / math.sqrt(eff_bpy)
    denom_var = max(1e-6, 1.0 - skew * sr_bar + ((kurt + 3.0) - 1.0) / 4.0 * (sr_bar ** 2))
    se_sr = math.sqrt(denom_var / max(1, n - 1))
    psr = _norm_cdf(sr_bar / se_sr) * 100.0
    # Expected max SR under null for n_trials
    euler = 0.5772156649
    sr_star = math.sqrt(denom_var / max(1, n - 1)) * (
        (1.0 - euler) * math.sqrt(2.0 * math.log(max(2, n_trials)))
        + euler * math.sqrt(2.0 * math.log(max(2, n_trials))) * 0.92
    )
    dsr = _norm_cdf((sr_bar - sr_star) / se_sr) * 100.0

    # Double-cost stress
    dc_sr = _sr(spread_cost_2x_r)
    dc_pos = sum(x for x in spread_cost_2x_r if x > 0.0)
    dc_neg = abs(sum(x for x in spread_cost_2x_r if x < 0.0))
    dc_pf = dc_pos / dc_neg if dc_neg > 1e-9 else 1.0

    # Trade stats
    n_tr = len(trade_rets)
    wins = [x for x in trade_rets if x > 0.0]
    losses = [x for x in trade_rets if x <= 0.0]
    wr = (len(wins) / n_tr * 100.0) if n_tr else 0.0
    gp = sum(wins)
    gl = abs(sum(losses))
    pf = gp / gl if gl > 1e-9 else (3.0 if gp > 0 else 0.0)
    avg_w = (sum(wins) / len(wins)) if wins else 0.0
    avg_l = abs(sum(losses) / len(losses)) if losses else 0.0
    payoff = (avg_w / avg_l) if avg_l > 1e-9 else 0.0
    exp_pct = (sum(trade_rets) / n_tr * 100.0) if n_tr else 0.0
    if n_tr > 2:
        tm = sum(trade_rets) / n_tr
        tsd = math.sqrt(sum((x - tm) ** 2 for x in trade_rets) / (n_tr - 1))
        sqn = math.sqrt(min(n_tr, 100)) * (tm / tsd) if tsd > 1e-12 else 0.0
    else:
        sqn = 0.0
    half_kelly = 0.0
    if avg_l > 1e-9 and payoff > 1e-9 and n_tr:
        p = len(wins) / n_tr
        full_k = p - (1.0 - p) / payoff
        half_kelly = max(0.0, full_k * 50.0)

    # Calendar-day aggregation for intraday MC bootstrap so 10-day block risk is apples-to-apples
    if bars_per_day > 1.5:
        day_net: dict[str, float] = {}
        day_unb: dict[str, float] = {}
        src_u_full = unbraked_r if unbraked_r is not None else net_r
        for idx_r in range(n):
            dk = dates[idx_r][:10]
            day_net[dk] = (1.0 + day_net.get(dk, 0.0)) * (1.0 + net_r[idx_r]) - 1.0
            day_unb[dk] = (1.0 + day_unb.get(dk, 0.0)) * (1.0 + src_u_full[idx_r]) - 1.0
        mc_net = [max(-0.85, day_net[k]) for k in sorted(day_net.keys())]
        mc_unb = [max(-0.85, day_unb[k]) for k in sorted(day_unb.keys())]
        mc_n = len(mc_net)
        blk = 10
    else:
        mc_net = net_r
        mc_unb = unbraked_r if unbraked_r is not None else net_r
        mc_n = n
        blk = 2 if timeframe == "W1" else 10

    if skip_mc:
        mc_p50 = mc_p95 = mc_p99 = mc_dyn_p95 = abs(max_dd_pct)
        mc_ruin = 0.0
        mc_dyn_blowup = 0.0
    else:
        # 1,000-path Compounding Block-Bootstrap Monte Carlo Ruin Audit
        rng = random.Random(seed)
        n_blocks = max(1, (mc_n + blk - 1) // blk)
        # Sample active & quiet blocks matching series length for realistic DD distribution
        mc_mdds: list[float] = []
        ruin_cnt = 0
        ruin_floor = 0.20  # 80% loss from initial = catastrophic ruin stop
        max_start = max(1, mc_n - blk)
        n_mc = 1000
        for _ in range(n_mc):
            cur = 1.0
            pk = 1.0
            mdd = 0.0
            for _b in range(n_blocks):
                st = rng.randint(0, max_start - 1)
                for j in range(st, min(mc_n, st + blk)):
                    cur *= (1.0 + mc_net[j])
                    if cur <= ruin_floor:
                        ruin_cnt += 1
                        mdd = -1.0
                        cur = ruin_floor
                        break
                    if cur > pk:
                        pk = cur
                    dd = (cur - pk) / pk
                    if dd < mdd:
                        mdd = dd
                if mdd <= -0.999:
                    break
            mc_mdds.append(abs(mdd) * 100.0)
        mc_mdds.sort()
        mc_p50 = mc_mdds[int(0.50 * (n_mc - 1))]
        mc_p95 = mc_mdds[int(0.95 * (n_mc - 1))]
        mc_p99 = mc_mdds[int(0.99 * (n_mc - 1))]
        mc_ruin = (ruin_cnt / n_mc) * 100.0

        # 1,000-path Dynamic-Brake Block-Bootstrap MC Survival Audit (re-engages 3-stage DD brake live)
        t1_b, t2_b, t3_b = dd_tiers
        m1_b, m2_b, m3_b = dd_mults
        rng_dyn = random.Random(seed + 777)
        dyn_blow = 0
        dyn_mdds: list[float] = []
        blow_floor = 0.05  # 95% equity wipeout = true account blow-up
        for _ in range(n_mc):
            cur = 1.0
            pk2 = 1.0
            md2 = 0.0
            for _b in range(n_blocks):
                st = rng_dyn.randint(0, max_start - 1)
                for j in range(st, min(mc_n, st + blk)):
                    dd2 = (cur - pk2) / pk2
                    bm = m3_b if dd2 <= t3_b else (m2_b if dd2 <= t2_b else (m1_b if dd2 <= t1_b else 1.0))
                    r_eff = max(-0.85, mc_unb[j] * bm)
                    cur *= (1.0 + r_eff)
                    if cur <= blow_floor:
                        dyn_blow += 1
                        md2 = -1.0
                        cur = blow_floor
                        break
                    if cur > pk2:
                        pk2 = cur
                    d2 = (cur - pk2) / pk2
                    if d2 < md2:
                        md2 = d2
                if md2 <= -0.999:
                    break
            dyn_mdds.append(abs(md2) * 100.0)
        dyn_mdds.sort()
        mc_dyn_p95 = dyn_mdds[int(0.95 * (n_mc - 1))]
        mc_dyn_blowup = (dyn_blow / n_mc) * 100.0

    min_eq_mult = min(eq) if eq else 1.0
    worst_day_pct = (min(mc_net) * 100.0) if mc_net else 0.0

    # Grade (preserve Tiers 1-4 logic unchanged; use Calmar + Dynamic Survival for Hyper/Apex70)
    score = 0
    if sharpe >= 1.1: score += 30
    elif sharpe >= 0.8: score += 23
    elif sharpe >= 0.6: score += 16
    elif sharpe >= 0.4: score += 10
    if oos_sr >= 0.8: score += 25
    elif oos_sr >= 0.55: score += 19
    elif oos_sr >= 0.35: score += 12
    if use_fast_vol:
        if calmar >= 1.2: score += 20
        elif calmar >= 0.7: score += 14
        elif calmar >= 0.4: score += 8
        if mc_dyn_blowup == 0.0 and min_eq_mult >= 0.25: score += 15
    else:
        if abs(max_dd_pct) <= 18: score += 20
        elif abs(max_dd_pct) <= 28: score += 14
        elif abs(max_dd_pct) <= 38: score += 8
        if mc_ruin == 0.0: score += 15
    if dsr >= 50.0: score += 10
    elif dsr >= 25.0: score += 5
    grade = "A+" if score >= 90 else "A" if score >= 80 else "B+" if score >= 70 else "B" if score >= 60 else "C" if score >= 45 else "D"

    return {
        "cagr_pct": _safe_round(cagr, 2),
        "final_mult": _safe_round(final_mult, 2),
        "total_return_pct": _safe_round(total_ret, 1),
        "ann_vol_pct": _safe_round(ann_vol * 100.0, 2),
        "sharpe": _safe_round(sharpe, 2),
        "sortino": _safe_round(sortino, 2),
        "calmar": _safe_round(calmar, 2),
        "omega_ratio": _safe_round(min(omega, 9.9), 2),
        "gain_to_pain": _safe_round(min(g2p, 9.9), 2),
        "martin_ratio": _safe_round(min(martin, 9.9), 2),
        "recovery_factor": _safe_round(rec_factor, 2),
        "max_dd_pct": _safe_round(max_dd_pct, 2),
        "ulcer_index_pct": _safe_round(ulcer, 2),
        "max_underwater_days": uw_days_out,
        "var_95_daily_pct": _safe_round(var95, 2),
        "cvar_95_daily_pct": _safe_round(cvar95, 2),
        "tail_ratio": _safe_round(min(tail_ratio, 9.9), 2),
        "skewness": _safe_round(skew, 2),
        "excess_kurtosis": _safe_round(kurt, 2),
        "trades": int(n_tr),
        "win_rate_pct": _safe_round(wr, 1),
        "profit_factor": _safe_round(min(pf, 9.9), 2),
        "payoff_ratio": _safe_round(min(payoff, 9.9), 2),
        "expectancy_pct": _safe_round(exp_pct, 2),
        "sqn": _safe_round(sqn, 2),
        "exposure_pct": _safe_round(exposure_days / n * 100.0, 1),
        "long_exposure_pct": _safe_round(long_days / n * 100.0, 1),
        "short_exposure_pct": _safe_round(short_days / n * 100.0, 1),
        "long_pnl_pct": _safe_round(long_pnl_sum * 100.0, 1),
        "short_pnl_pct": _safe_round(short_pnl_sum * 100.0, 1),
        "min_equity_mult": _safe_round(min_eq_mult, 2),
        "worst_day_pct": _safe_round(worst_day_pct, 2),
        "is_sharpe": _safe_round(is_sr, 2),
        "oos_sharpe": _safe_round(oos_sr, 2),
        "wfe_pct": _safe_round(min(wfe, 300.0), 1),
        "psr_pct": _safe_round(psr, 1),
        "dsr_pct": _safe_round(dsr, 1),
        "half_kelly_pct": _safe_round(half_kelly, 1),
        "double_cost_sharpe": _safe_round(dc_sr, 2),
        "double_cost_pf": _safe_round(min(dc_pf, 9.9), 2),
        "mc_p50_dd_pct": _safe_round(-mc_p50, 1),
        "mc_p95_dd_pct": _safe_round(-mc_p95, 1),
        "mc_p99_dd_pct": _safe_round(-mc_p99, 1),
        "mc_ruin_prob_pct": _safe_round(mc_ruin, 2),
        "mc_dyn_p95_dd_pct": _safe_round(-mc_dyn_p95, 1),
        "mc_dyn_blowup_pct": _safe_round(mc_dyn_blowup, 2),
        "min_margin_level_pct": _safe_round(min(margin_levels) if margin_levels else 9999.0, 0),
        "score": int(score),
        "grade": grade,
    }


def _precompute_sim_inputs(spec: dict[str, Any], bars: list[dict[str, Any]]) -> dict[str, Any]:
    tf = spec.get("timeframe", "D1")
    n_all = len(bars)
    closes = [b["c"] for b in bars]
    dates_all = [b["date"] for b in bars]
    d0 = dt.date.fromisoformat(dates_all[0][:10])
    d1 = dt.date.fromisoformat(dates_all[-1][:10])
    yrs = max((d1 - d0).days / 365.25, 0.5)
    bpy = 252.0 if tf == "D1" else (n_all / yrs)
    rets_c = [0.0] + [closes[i] / closes[i - 1] - 1.0 for i in range(1, n_all)]
    atr14 = _atr(bars, 14)
    if tf == "D1":
        v20 = _yang_zhang_vol(bars, 20) if spec.get("use_yz", True) else _c2c_vol(rets_c, 20)
        v10 = _yang_zhang_vol(bars, 10) if spec.get("use_yz", True) else _c2c_vol(rets_c, 10)
    else:
        v20 = _yang_zhang_vol_tf(bars, 20, bpy) if spec.get("use_yz", True) else _c2c_vol_tf(rets_c, 20, bpy)
        v10 = _yang_zhang_vol_tf(bars, 10, bpy) if spec.get("use_yz", True) else _c2c_vol_tf(rets_c, 10, bpy)
    return {"dates_all": dates_all, "rets_c": rets_c, "atr14": atr14, "v10": v10, "v20": v20, "bpy": bpy}


def simulate_strategy_tier(
    spec: dict[str, Any],
    bars: list[dict[str, Any]],
    tier: dict[str, Any],
    raw_sig: list[float] | None = None,
    seed: int = 42,
    include_curves: bool = True,
    compact_curves: bool = False,
    start_date: str | None = None,
    precomputed: dict[str, Any] | None = None,
    skip_mc: bool = False,
    curve_pts: int = 75,
) -> dict[str, Any]:
    sym = spec["symbol"]
    tf = spec.get("timeframe", "D1")
    spread_bps = SPREAD_BPS.get(sym, 3.0)
    n_all = len(bars)
    pre = precomputed if precomputed is not None else _precompute_sim_inputs(spec, bars)
    dates_all = pre["dates_all"]
    bpy = pre["bpy"]
    atr14 = pre["atr14"]
    v10 = pre["v10"]
    v20 = pre["v20"]
    sig = raw_sig if raw_sig is not None else generate_signal_series(spec["id"], bars)
    use_fast_vol = bool(tier.get("use_fast_vol", False))
    vol = [max(v10[i], v20[i]) for i in range(n_all)] if use_fast_vol else v20

    start_idx = 1
    if start_date:
        for k, d in enumerate(dates_all):
            if d[:10] >= start_date:
                start_idx = max(1, k)
                break
    dates = dates_all[start_idx - 1 :]
    n = len(dates)

    t_vol = tier["target_vol"]
    t1, t2, t3 = tier["dd_tiers"]
    m1, m2, m3 = tier["dd_mults"]
    max_lev = tier["max_lev"]
    margin_cap_frac = tier["margin_cap_pct"] / 100.0
    max_risk_per_trade = float(tier.get("max_trade_risk_pct", 16.0 if t_vol >= 0.45 else 8.0)) / 100.0
    sl_mult = float(spec.get("sl_atr", 3.0))
    # Effective Exness leverage cap assumption for margin level telemetry
    acct_lev = 200.0
    cap_by_margin = margin_cap_frac * acct_lev
    eff_cap = min(max_lev, cap_by_margin)

    eq = [1.0] * n
    bnh = [1.0] * n
    net_r = [0.0] * n
    dc_r = [0.0] * n
    unbraked_r = [0.0] * n
    peak = 1.0
    prev_w = 0.0
    sl_price = 0.0
    sl_hits = 0
    exposure_days = 0
    long_days = 0
    short_days = 0
    long_pnl_sum = 0.0
    short_pnl_sum = 0.0
    margin_levels: list[float] = []

    # Track discrete trade returns (flat -> in -> flat, sign flip, or intraday protective SL)
    trade_rets: list[float] = []
    cur_tr_eq = 1.0
    in_trade = False
    cur_side = 0

    for j, i in enumerate(range(start_idx, n_all), start=1):
        exec_px = bars[i]["o"]
        next_px = bars[i + 1]["o"] if (i + 1 < n_all) else bars[i]["c"]
        bnh[j] = bnh[j - 1] * (next_px / max(exec_px, 1e-9))

        dd = (eq[j - 1] - peak) / peak
        mult = 1.0
        if dd <= t3:
            mult = m3
        elif dd <= t2:
            mult = m2
        elif dd <= t1:
            mult = m1

        s_prev = sig[i - 1]
        v_prev = max(vol[i - 1], 0.06)
        raw_w = s_prev * (t_vol / v_prev)
        base_w = max(-eff_cap, min(eff_cap, raw_w))
        tw = max(-eff_cap, min(eff_cap, raw_w * mult))

        # Exact MQL5 CalcSafeLots() ATR-risk clamp (8% Tiers 1-4 / 16% Tiers 5-6)
        sl_dist = sl_mult * atr14[i - 1]
        sl_pct = sl_dist / max(exec_px, 1e-9)
        if sl_pct > 1e-6:
            risk_cap_w = max_risk_per_trade / sl_pct
            tw = max(-risk_cap_w, min(risk_cap_w, tw))
            base_w = max(-risk_cap_w, min(risk_cap_w, base_w))

        if abs(tw) < 0.02:
            tw = 0.0

        # Always-on MQL5 rebalance inertia (25%)
        if prev_w != 0.0 and tw * prev_w > 0.0 and abs(tw - prev_w) / abs(prev_w) < 0.25:
            w = prev_w
        else:
            w = tw
            if w > 0.0:
                sl_price = exec_px - sl_dist
            elif w < 0.0:
                sl_price = exec_px + sl_dist
            else:
                sl_price = 0.0

        if abs(w) > 0.01:
            exposure_days += 1
            used_margin_frac = abs(w) / acct_lev
            ml = (1.0 / used_margin_frac) * 100.0 if used_margin_frac > 1e-6 else 9999.0
            margin_levels.append(min(ml, 9999.0))

        # Intraday protective SL check (matches MT5 bar-level hard SL execution)
        hit_sl = False
        if w > 0.0 and sl_price > 0.0 and bars[i]["l"] <= sl_price:
            bar_ret = min(exec_px, sl_price) / exec_px - 1.0
            hit_sl = True
        elif w < 0.0 and sl_price > 0.0 and bars[i]["h"] >= sl_price:
            bar_ret = max(exec_px, sl_price) / exec_px - 1.0
            hit_sl = True
        else:
            bar_ret = next_px / exec_px - 1.0

        if hit_sl:
            sl_hits += 1

        turn = abs(w - prev_w)
        cost = turn * (spread_bps / 10000.0) + (abs(w) * (spread_bps / 10000.0) * 0.5 if hit_sl else 0.0)
        dr = max(-0.85, w * bar_ret - cost)
        dr2 = max(-0.85, w * bar_ret - 2.0 * cost)
        unbraked_r[j] = max(-0.85, base_w * bar_ret - abs(base_w) * (spread_bps / 10000.0) * 0.1)
        net_r[j] = dr
        dc_r[j] = dr2
        if w > 0.01:
            long_days += 1
            long_pnl_sum += dr
        elif w < -0.01:
            short_days += 1
            short_pnl_sum += dr
        eq[j] = eq[j - 1] * (1.0 + dr)
        if eq[j] > peak:
            peak = eq[j]

        side = 1 if w > 0.01 else (-1 if w < -0.01 else 0)
        if in_trade:
            cur_tr_eq *= (1.0 + dr)
            if side != cur_side or hit_sl:
                trade_rets.append(cur_tr_eq - 1.0)
                cur_tr_eq = 1.0
                if side == 0 or hit_sl:
                    in_trade = False
                    cur_side = 0
                else:
                    cur_side = side
        elif side != 0:
            if hit_sl:
                trade_rets.append(dr)
            else:
                in_trade = True
                cur_side = side
                cur_tr_eq = 1.0 + dr

        prev_w = 0.0 if hit_sl else w
        if hit_sl:
            sl_price = 0.0

    if in_trade:
        trade_rets.append(cur_tr_eq - 1.0)

    metrics = _compute_metrics_from_returns(
        dates,
        net_r,
        eq,
        trade_rets,
        exposure_days,
        dc_r,
        margin_levels,
        n_trials=len(MT5_INTERNET_STRATEGIES) + len(REJECTED_MYTHS),
        seed=seed,
        unbraked_r=unbraked_r,
        long_days=long_days,
        short_days=short_days,
        long_pnl_sum=long_pnl_sum,
        short_pnl_sum=short_pnl_sum,
        dd_tiers=tier["dd_tiers"],
        dd_mults=tier["dd_mults"],
        use_fast_vol=use_fast_vol,
        timeframe=tf,
        bpy=bpy,
        skip_mc=skip_mc,
    )
    metrics["sl_hits"] = int(sl_hits)

    out: dict[str, Any] = {"metrics": metrics}

    if include_curves:
        # Downsample cleanly so snapshot JSON remains compact
        step = max(1, (n - 1) // curve_pts)
        idxs = list(range(0, n, step))
        if idxs[-1] != n - 1:
            idxs.append(n - 1)
        c_dates, c_eq, c_bnh, c_dd = [], [], [], []
        pk_c = 1.0
        cur_pks = [1.0] * n
        for k in range(n):
            if eq[k] > pk_c:
                pk_c = eq[k]
            cur_pks[k] = pk_c
        for idx in idxs:
            c_dates.append(dates[idx])
            c_eq.append(_safe_round(eq[idx] * 100.0, 1))
            c_bnh.append(_safe_round(bnh[idx] * 100.0, 1))
            c_dd.append(_safe_round((eq[idx] - cur_pks[idx]) / cur_pks[idx] * 100.0, 1))
        # Yearly returns
        yearly = []
        yr_start_eq = eq[0]
        yr_pk = eq[0]
        yr_mdd = 0.0
        cur_yr = dates[0][:4]
        for k in range(1, n):
            yr = dates[k][:4]
            if eq[k] > yr_pk:
                yr_pk = eq[k]
            d = (eq[k] - yr_pk) / yr_pk * 100.0
            if d < yr_mdd:
                yr_mdd = d
            if yr != cur_yr or k == n - 1:
                yret = (eq[k - 1 if yr != cur_yr else k] / yr_start_eq - 1.0) * 100.0
                yearly.append({"year": cur_yr, "ret_pct": _safe_round(yret, 1), "max_dd_pct": _safe_round(yr_mdd, 1)})
                if yr != cur_yr:
                    cur_yr = yr
                    yr_start_eq = eq[k - 1]
                    yr_pk = eq[k - 1]
                    yr_mdd = 0.0
        if compact_curves:
            out["curves"] = {"equity_idx": c_eq, "dd_pct": c_dd}
            out["_base_curves"] = {"dates": c_dates, "bnh_idx": c_bnh}
        else:
            out["curves"] = {
                "dates": c_dates,
                "equity_idx": c_eq,
                "bnh_idx": c_bnh,
                "dd_pct": c_dd,
            }
        out["yearly"] = yearly
    return out


def _pearson_corr(xs: list[float], ys: list[float]) -> float:
    n = min(len(xs), len(ys))
    if n < 10:
        return 0.0
    mx = sum(xs[:n]) / n
    my = sum(ys[:n]) / n
    vx = sum((xs[i] - mx) ** 2 for i in range(n))
    vy = sum((ys[i] - my) ** 2 for i in range(n))
    if vx <= 1e-18 or vy <= 1e-18:
        return 0.0
    cov = sum((xs[i] - mx) * (ys[i] - my) for i in range(n))
    return max(-1.0, min(1.0, cov / math.sqrt(vx * vy)))


def _log_equity_r2(eq: list[float]) -> float:
    n = len(eq)
    if n < 10:
        return 0.0
    ys = [math.log(max(v, 1e-6)) for v in eq]
    xm = (n - 1) / 2.0
    ym = sum(ys) / n
    sxx = sum((i - xm) ** 2 for i in range(n))
    syy = sum((ys[i] - ym) ** 2 for i in range(n))
    if sxx <= 1e-12 or syy <= 1e-12:
        return 0.0
    sxy = sum((i - xm) * (ys[i] - ym) for i in range(n))
    b = sxy / sxx
    a = ym - b * xm
    sse = sum((ys[i] - (a + b * i)) ** 2 for i in range(n))
    return max(0.0, min(1.0, 1.0 - sse / syy))


def simulate_multi_asset_tier(
    spec: dict[str, Any],
    sleeve_bundles: list[dict[str, Any]],
    tier: dict[str, Any],
    *,
    seed: int = 42,
    include_curves: bool = True,
    compact_curves: bool = True,
    start_date: str | None = None,
    skip_mc: bool = False,
    curve_pts: int = 75,
) -> dict[str, Any]:
    s_dt = start_date or spec.get("default_start", EXNESS_PARITY_START)
    all_dates = sorted({
        b["date"][:10]
        for sb in sleeve_bundles
        for b in sb["bars"]
        if b["date"][:10] >= s_dt
    })
    n_d = len(all_dates)
    k = len(sleeve_bundles)
    if n_d < 60 or k == 0:
        return {"metrics": {}}

    t_vol = tier["target_vol"]
    t1, t2, t3 = tier["dd_tiers"]
    m1, m2, m3 = tier["dd_mults"]
    max_lev = tier["max_lev"]
    margin_cap_frac = tier["margin_cap_pct"] / 100.0
    acct_lev = 200.0
    eff_cap_total = min(max_lev, margin_cap_frac * acct_lev)
    use_fast = bool(tier.get("use_fast_vol", False))
    max_risk = float(tier.get("max_trade_risk_pct", 16.0 if t_vol >= 0.45 else 8.0)) / 100.0

    wts = [float(sb.get("risk_wt", 1.0)) for sb in sleeve_bundles]
    use_custom_wt = any(abs(w - 1.0) > 1e-6 for w in wts)
    norm_l2 = math.sqrt(sum(w * w for w in wts)) if use_custom_wt else (k ** 0.50)
    norm_l1 = sum(wts) if use_custom_wt else float(k)
    sleeve_vol_target = t_vol / (k ** 0.50)
    sleeve_lev_cap = eff_cap_total / (k ** 0.35)

    sl_state: list[dict[str, Any]] = []
    for sb, wt in zip(sleeve_bundles, wts):
        bars = sb["bars"]
        pre = sb["pre"]
        sym = sb["symbol"]
        sp_bps = SPREAD_BPS.get(sym, 4.0)
        vol_s = [max(pre["v10"][i], pre["v20"][i]) for i in range(len(bars))] if use_fast else pre["v20"]
        by_day: dict[str, list[int]] = {}
        for idx, b in enumerate(bars):
            by_day.setdefault(b["date"][:10], []).append(idx)
        sl_state.append({
            "sym": sym,
            "tf": sb["tf"],
            "label": sb.get("label", f"{sym} {sb['tf']}"),
            "bars": bars,
            "sig": sb["sig"],
            "vol": vol_s,
            "atr": pre["atr14"],
            "by_day": by_day,
            "sl_mult": float(sb.get("sl_atr", spec.get("sl_atr", 3.5))),
            "sl_vol": (t_vol * (wt / norm_l2)) if use_custom_wt else sleeve_vol_target,
            "sl_cap": (eff_cap_total * (wt / norm_l1) * (k ** 0.65)) if use_custom_wt else sleeve_lev_cap,
            "sp_bps": sp_bps,
            "w_cur": 0.0,
            "w_base_cur": 0.0,
            "sl_px": 0.0,
            "rets": [0.0] * n_d,
            "in_trade": False,
            "cur_side": 0,
            "cur_tr_eq": 1.0,
        })

    eq = [1.0] * n_d
    bnh = [1.0] * n_d
    net_r = [0.0] * n_d
    dc_r = [0.0] * n_d
    unbraked_r = [0.0] * n_d
    peak = 1.0
    exposure_days = 0
    long_days = 0
    short_days = 0
    long_pnl_sum = 0.0
    short_pnl_sum = 0.0
    sl_hits = 0
    margin_levels: list[float] = []
    trade_rets: list[float] = []

    for ti in range(1, n_d):
        d = all_dates[ti]
        dd = (eq[ti - 1] - peak) / peak
        bm = m3 if dd <= t3 else (m2 if dd <= t2 else (m1 if dd <= t1 else 1.0))
        day_r = 0.0
        day_dc_r = 0.0
        day_ub_r = 0.0
        day_long_pnl = 0.0
        day_short_pnl = 0.0
        gross_w = 0.0
        long_w_sum = 0.0
        short_w_sum = 0.0
        bnh_parts: list[float] = []

        for st in sl_state:
            idxs = st["by_day"].get(d)
            if not idxs:
                gross_w += abs(st["w_cur"])
                if st["w_cur"] > 0.01:
                    long_w_sum += st["w_cur"]
                elif st["w_cur"] < -0.01:
                    short_w_sum += abs(st["w_cur"])
                continue
            bars = st["bars"]
            n_b = len(bars)
            s_dr = 0.0
            s_dc = 0.0
            s_ub = 0.0
            s_bnh = 1.0
            for bi in idxs:
                if bi < 2:
                    continue
                b = bars[bi]
                o_px, h_px, l_px, c_px = b["o"], b["h"], b["l"], b["c"]
                if o_px <= 0.0 or c_px <= 0.0:
                    continue
                nxt_px = bars[bi + 1]["o"] if (bi + 1 < n_b and bars[bi + 1]["o"] > 0.0) else c_px
                s_bnh *= (nxt_px / o_px)

                s_prev = st["sig"][bi - 1]
                v_prev = max(st["vol"][bi - 1], 0.06)
                atr_prev = max(st["atr"][bi - 1], o_px * 0.002)
                sl_dist = st["sl_mult"] * atr_prev
                sl_pct = max(sl_dist / o_px, 0.004)
                rcap = max_risk / sl_pct
                eff_sl_cap = min(st["sl_cap"], rcap)
                raw_w = s_prev * (st["sl_vol"] / v_prev)
                base_w = max(-eff_sl_cap, min(eff_sl_cap, raw_w))
                tw = max(-eff_sl_cap, min(eff_sl_cap, raw_w * bm))
                if abs(tw) < 0.015:
                    tw = 0.0

                prev_w = st["w_cur"]
                if prev_w != 0.0 and tw * prev_w > 0.0 and abs(tw - prev_w) / abs(prev_w) < 0.25:
                    w = prev_w
                else:
                    w = tw
                    if w > 0.0:
                        st["sl_px"] = o_px - sl_dist
                    elif w < 0.0:
                        st["sl_px"] = o_px + sl_dist
                    else:
                        st["sl_px"] = 0.0

                hit_sl = False
                if w > 0.0 and st["sl_px"] > 0.0 and l_px <= st["sl_px"]:
                    bar_ret = min(o_px, st["sl_px"]) / o_px - 1.0
                    hit_sl = True
                elif w < 0.0 and st["sl_px"] > 0.0 and h_px >= st["sl_px"]:
                    bar_ret = max(o_px, st["sl_px"]) / o_px - 1.0
                    hit_sl = True
                else:
                    bar_ret = nxt_px / o_px - 1.0

                if hit_sl:
                    sl_hits += 1

                turn = abs(w - prev_w)
                cost = turn * (st["sp_bps"] / 10000.0) + (abs(w) * (st["sp_bps"] / 10000.0) * 0.5 if hit_sl else 0.0)
                br = max(-0.45, w * bar_ret - cost)
                br2 = max(-0.45, w * bar_ret - 2.0 * cost)
                ubr = max(-0.45, base_w * bar_ret - abs(base_w) * (st["sp_bps"] / 10000.0) * 0.1)
                s_dr += br
                s_dc += br2
                s_ub += ubr
                if w > 0.01:
                    day_long_pnl += br
                elif w < -0.01:
                    day_short_pnl += br

                side = 1 if w > 0.01 else (-1 if w < -0.01 else 0)
                if st["in_trade"]:
                    st["cur_tr_eq"] *= (1.0 + br)
                    if side != st["cur_side"] or hit_sl:
                        trade_rets.append(st["cur_tr_eq"] - 1.0)
                        st["cur_tr_eq"] = 1.0
                        if side == 0 or hit_sl:
                            st["in_trade"] = False
                            st["cur_side"] = 0
                        else:
                            st["cur_side"] = side
                elif side != 0:
                    if hit_sl:
                        trade_rets.append(br)
                    else:
                        st["in_trade"] = True
                        st["cur_side"] = side
                        st["cur_tr_eq"] = 1.0 + br

                st["w_cur"] = 0.0 if hit_sl else w
                st["w_base_cur"] = 0.0 if hit_sl else base_w
                if hit_sl:
                    st["sl_px"] = 0.0

            st["rets"][ti] = s_dr
            day_r += s_dr
            day_dc_r += s_dc
            day_ub_r += s_ub
            bnh_parts.append(s_bnh - 1.0)
            gross_w += abs(st["w_cur"])
            if st["w_cur"] > 0.01:
                long_w_sum += st["w_cur"]
            elif st["w_cur"] < -0.01:
                short_w_sum += abs(st["w_cur"])

        if bnh_parts:
            bnh[ti] = bnh[ti - 1] * max(0.05, 1.0 + sum(bnh_parts) / k)
        else:
            bnh[ti] = bnh[ti - 1]

        dr = max(-0.85, day_r)
        dr2 = max(-0.85, day_dc_r)
        net_r[ti] = dr
        dc_r[ti] = dr2
        unbraked_r[ti] = max(-0.85, day_ub_r)
        long_pnl_sum += day_long_pnl
        short_pnl_sum += day_short_pnl
        if gross_w > 0.01:
            exposure_days += 1
            used_margin_frac = gross_w / acct_lev
            ml = (1.0 / used_margin_frac) * 100.0 if used_margin_frac > 1e-6 else 9999.0
            margin_levels.append(min(ml, 9999.0))
        if long_w_sum > 0.01:
            long_days += 1
        if short_w_sum > 0.01:
            short_days += 1
        eq[ti] = eq[ti - 1] * (1.0 + dr)
        if eq[ti] > peak:
            peak = eq[ti]

    for st in sl_state:
        if st["in_trade"]:
            trade_rets.append(st["cur_tr_eq"] - 1.0)

    d0 = dt.date.fromisoformat(all_dates[0])
    d1 = dt.date.fromisoformat(all_dates[-1])
    yrs = max((d1 - d0).days / 365.25, 0.5)
    eff_bpy = max(12.0, n_d / yrs)

    metrics = _compute_metrics_from_returns(
        all_dates,
        net_r,
        eq,
        trade_rets,
        exposure_days,
        dc_r,
        margin_levels,
        n_trials=len(MT5_INTERNET_STRATEGIES) + len(REJECTED_MYTHS),
        seed=seed,
        unbraked_r=unbraked_r,
        long_days=long_days,
        short_days=short_days,
        long_pnl_sum=long_pnl_sum,
        short_pnl_sum=short_pnl_sum,
        dd_tiers=tier["dd_tiers"],
        dd_mults=tier["dd_mults"],
        use_fast_vol=use_fast,
        timeframe="D1",
        bpy=eff_bpy,
        skip_mc=skip_mc,
    )
    metrics["sl_hits"] = int(sl_hits)

    # Audit DNA Portfolio Synergy Metrics
    pair_corrs: list[float] = []
    for a in range(k):
        for b_idx in range(a + 1, k):
            pair_corrs.append(_pearson_corr(sl_state[a]["rets"][1:], sl_state[b_idx]["rets"][1:]))
    avg_corr = sum(pair_corrs) / len(pair_corrs) if pair_corrs else 0.0

    def _std(xs: list[float]) -> float:
        if len(xs) < 2:
            return 0.0
        m = sum(xs) / len(xs)
        return math.sqrt(sum((x - m) ** 2 for x in xs) / (len(xs) - 1))

    sum_stds = sum(_std(st["rets"][1:]) for st in sl_state)
    port_std = _std(net_r[1:])
    div_ratio = (sum_stds / port_std) if port_std > 1e-9 else 1.0
    eq_r2 = _log_equity_r2(eq)

    # Yearly returns
    yearly = []
    yr_start_eq = eq[0]
    yr_pk = eq[0]
    yr_mdd = 0.0
    cur_yr = all_dates[0][:4]
    for idx_y in range(1, n_d):
        yr = all_dates[idx_y][:4]
        if eq[idx_y] > yr_pk:
            yr_pk = eq[idx_y]
        d_pct = (eq[idx_y] - yr_pk) / yr_pk * 100.0
        if d_pct < yr_mdd:
            yr_mdd = d_pct
        if yr != cur_yr or idx_y == n_d - 1:
            yret = (eq[idx_y - 1 if yr != cur_yr else idx_y] / yr_start_eq - 1.0) * 100.0
            yearly.append({"year": cur_yr, "ret_pct": _safe_round(yret, 1), "max_dd_pct": _safe_round(yr_mdd, 1)})
            if yr != cur_yr:
                cur_yr = yr
                yr_start_eq = eq[idx_y - 1]
                yr_pk = eq[idx_y - 1]
                yr_mdd = 0.0

    pos_yrs = sum(1 for y in yearly if y["ret_pct"] > 0)
    metrics["avg_pairwise_corr"] = _safe_round(avg_corr, 3)
    metrics["diversification_ratio"] = _safe_round(div_ratio, 2)
    metrics["equity_r2"] = _safe_round(eq_r2, 3)
    metrics["daily_skew"] = metrics.get("skewness", 0.0)
    metrics["positive_years_str"] = f"{pos_yrs}/{len(yearly)}"
    metrics["sleeve_count"] = k
    metrics["sleeves_list"] = [st["label"] for st in sl_state]

    out: dict[str, Any] = {"metrics": metrics}
    if include_curves:
        step = max(1, (n_d - 1) // curve_pts)
        idxs = list(range(0, n_d, step))
        if idxs[-1] != n_d - 1:
            idxs.append(n_d - 1)
        c_dates, c_eq, c_bnh, c_dd = [], [], [], []
        pk_c = 1.0
        cur_pks = [1.0] * n_d
        for idx_k in range(n_d):
            if eq[idx_k] > pk_c:
                pk_c = eq[idx_k]
            cur_pks[idx_k] = pk_c
        for idx_s in idxs:
            c_dates.append(all_dates[idx_s])
            c_eq.append(_safe_round(eq[idx_s] * 100.0, 1))
            c_bnh.append(_safe_round(bnh[idx_s] * 100.0, 1))
            c_dd.append(_safe_round((eq[idx_s] - cur_pks[idx_s]) / cur_pks[idx_s] * 100.0, 1))
        if compact_curves:
            out["curves"] = {"equity_idx": c_eq, "dd_pct": c_dd}
            out["_base_curves"] = {"dates": c_dates, "bnh_idx": c_bnh, "bh_eq": c_bnh}
        else:
            out["curves"] = {"dates": c_dates, "equity_idx": c_eq, "bnh_idx": c_bnh, "dd_pct": c_dd}
        out["yearly"] = yearly
    return out


# ---------------------------------------------------------------------------
# v2.00 Discrete Multi-Ticket Event-Driven Simulator (Pure Python Stdlib)
# ---------------------------------------------------------------------------
def _v2_align_d1_to_bars(
    bars: list[dict[str, Any]],
    d1_bars: list[dict[str, Any]],
) -> tuple[list[float], list[float], list[float], list[float]]:
    """Strictly causal alignment: bar i only sees completed D1 strictly BEFORE bars[i]['date'][:10]."""
    d_c = [b["c"] for b in d1_bars]
    d_e50 = _ema(d_c, 50)
    d_e200 = _ema(d_c, 200)
    d_a14 = _atr(d1_bars, 14)
    d_dates = [b["date"][:10] for b in d1_bars]
    n = len(bars)
    out_c = [0.0] * n
    out_e50 = [0.0] * n
    out_e200 = [0.0] * n
    out_a14 = [0.0] * n
    p = -1
    nd = len(d_dates)
    for i in range(n):
        dk = bars[i]["date"][:10]
        while p + 1 < nd and d_dates[p + 1] < dk:
            p += 1
        if p >= 0:
            out_c[i] = d_c[p]
            out_e50[i] = d_e50[p]
            out_e200[i] = d_e200[p]
            out_a14[i] = d_a14[p]
    return out_c, out_e50, out_e200, out_a14


class _V2Ticket:
    __slots__ = (
        "sym", "eng", "side", "layer", "entry_px", "sl_px", "notional",
        "entry_bar_ts", "entry_eq", "init_risk_usd", "be_locked",
        "hh", "ll", "age", "be_trig", "be_off", "trail_wide", "trail_tight",
        "tight_trig", "trail_mode", "fail_bars", "fail_min_atr", "max_hold",
        "atr_ref", "trail_act_atr", "post_loss_cd",
    )

    def __init__(
        self, sym: str, eng: str, side: int, layer: int, entry_px: float,
        sl_px: float, notional: float, entry_bar_ts: str, entry_eq: float,
        init_risk_usd: float, atr_ref: float, *,
        be_trig: float = 99.0, be_off: float = 0.0,
        trail_wide: float = 2.6, trail_tight: float = 1.4, tight_trig: float = 3.0,
        trail_mode: str = "barclose", fail_bars: int = 0, fail_min_atr: float = 0.30,
        max_hold: int = 0, trail_act_atr: float = 0.0, post_loss_cd: int = 0,
    ) -> None:
        self.sym = sym
        self.eng = eng
        self.side = side
        self.layer = layer
        self.entry_px = entry_px
        self.sl_px = sl_px
        self.notional = notional
        self.entry_bar_ts = entry_bar_ts
        self.entry_eq = entry_eq
        self.init_risk_usd = init_risk_usd
        self.be_locked = False
        self.hh = entry_px
        self.ll = entry_px
        self.age = 0
        self.be_trig = be_trig
        self.be_off = be_off
        self.trail_wide = trail_wide
        self.trail_tight = trail_tight
        self.tight_trig = tight_trig
        self.trail_mode = trail_mode
        self.fail_bars = fail_bars
        self.fail_min_atr = fail_min_atr
        self.max_hold = max_hold
        self.atr_ref = atr_ref
        self.trail_act_atr = trail_act_atr
        self.post_loss_cd = post_loss_cd


class _V2EngineBase:
    def __init__(self, sym: str, tf: str, bars: list[dict[str, Any]], d1_bars: list[dict[str, Any]], risk_mult: float = 1.0) -> None:
        self.sym = sym
        self.tf = tf
        self.bars = bars
        self.d1_bars = d1_bars
        self.risk_mult = risk_mult
        self.n = len(bars)
        self.closes = [b["c"] for b in bars]
        self.opens = [b["o"] for b in bars]
        self.highs = [b["h"] for b in bars]
        self.lows = [b["l"] for b in bars]
        self.dates = [b["date"] for b in bars]
        self.d1_c, self.d1_e50, self.d1_e200, self.d1_a14 = _v2_align_d1_to_bars(bars, d1_bars)
        self.prepare_indicators()
        self.reset_state()

    def prepare_indicators(self) -> None:
        pass

    def reset_state(self) -> None:
        pass

    def on_ticket_closed(self, tk: _V2Ticket, pnl: float) -> None:
        pass

    def on_bar_open(self, i: int, open_tickets: list[_V2Ticket]) -> tuple[list[tuple[_V2Ticket, str]], list[dict[str, Any]]]:
        return [], []


class _V2XauConvexH4(_V2EngineBase):
    """Clean 3-Engine XAUUSD H4 (E1 Core 3L FR + E2 Squeeze s=2..7 + E3 ADX-Don18; losing E4 dropped)."""
    def prepare_indicators(self) -> None:
        self.e20 = _ema(self.closes, 20)
        self.e55 = _ema(self.closes, 55)
        self.e160 = _ema(self.closes, 160)
        self.a14 = _atr(self.bars, 14)
        self.a20 = _atr(self.bars, 20)
        self.r12 = _rsi(self.closes, 12)
        self.chop14 = _choppiness(self.bars, 14)
        self.adx14, self.pdi14, self.mdi14 = _adx(self.bars, 14)
        _, self.bbu, self.bbl = _bb_bands(self.closes, 20, 2.0)

    def reset_state(self) -> None:
        self.wf_cd = 0
        self.sqz_cd = 0
        self.eng_cd = {"E1": 0, "E2": 0, "E3": 0}

    def on_ticket_closed(self, tk: _V2Ticket, pnl: float) -> None:
        if pnl < 0 and tk.post_loss_cd > 0:
            self.eng_cd[tk.eng] = max(self.eng_cd.get(tk.eng, 0), tk.post_loss_cd)

    def on_bar_open(self, i: int, open_tickets: list[_V2Ticket]):
        if i < 185:
            return [], []
        k = i - 1
        c1 = self.closes[k]; o1 = self.opens[k]; h1 = self.highs[k]; l1 = self.lows[k]
        o0 = self.opens[i]
        atr = max(self.a14[k], 1e-9); atr20 = max(self.a20[k], 1e-9)
        d1_c = self.d1_c[i]; d1_e50 = self.d1_e50[i]; d1_a14 = max(self.d1_a14[i], atr)
        if d1_c <= 0 or d1_e50 <= 0:
            return [], []
        ds = self.dates[i]
        hr = int(ds[11:13]) if len(ds) >= 13 else 12
        in_roll = (hr >= 22 or hr < 1)
        if self.wf_cd > 0: self.wf_cd -= 1
        if self.sqz_cd > 0: self.sqz_cd -= 1
        for ek in self.eng_cd:
            if self.eng_cd[ek] > 0: self.eng_cd[ek] -= 1

        closes_req: list[tuple[_V2Ticket, str]] = []
        orders: list[dict[str, Any]] = []
        waterfall = ((max(self.highs[k - 2 : k + 1]) - c1) > 3.3 * atr and c1 < self.closes[k - 1] and (o1 - c1) > 0.85 * atr)
        d1_cb = (o0 < d1_e50 - 0.50 * d1_a14)
        short_rocket = ((c1 - min(self.lows[k - 2 : k + 1])) > 3.3 * atr and c1 > self.closes[k - 1] and (c1 - o1) > 0.85 * atr)
        if waterfall:
            self.wf_cd = 6
            for tk in open_tickets:
                if tk.sym == self.sym and tk.side == 1:
                    closes_req.append((tk, "waterfall"))
        elif d1_cb:
            for tk in open_tickets:
                if tk.sym == self.sym and tk.side == 1:
                    closes_req.append((tk, "d1_cb"))
        if short_rocket:
            self.sqz_cd = 6
            for tk in open_tickets:
                if tk.sym == self.sym and tk.side == -1:
                    closes_req.append((tk, "short_rocket"))

        cset = {id(t) for t, _ in closes_req}
        my_tks = [t for t in open_tickets if t.sym == self.sym and id(t) not in cset]
        e1_longs = [t for t in my_tks if t.eng == "E1" and t.side == 1]
        e1_shorts = [t for t in my_tks if t.eng == "E1" and t.side == -1]
        e2_cnt = sum(1 for t in my_tks if t.eng == "E2")
        e3_cnt = sum(1 for t in my_tks if t.eng == "E3")
        is_bull = (d1_c >= d1_e50) and (o0 >= d1_e50)
        is_bear = (d1_c < d1_e50)

        if len(e1_longs) == 0 and len(e1_shorts) == 0 and self.eng_cd["E1"] == 0 and not in_roll:
            if self.wf_cd == 0 and is_bull and self.chop14[k] <= 52.0 and self.e55[k] > self.e160[k] + 0.18 * atr and c1 > self.e55[k] and self.r12[k] < 72.0:
                orders.append({
                    "sym": self.sym, "eng": "E1", "side": 1, "layer": 1,
                    "risk_pct": 2.60 * self.risk_mult, "sl_dist": 2.60 * atr, "atr_ref": atr,
                    "be_trig": 99.0, "be_off": 0.0, "trail_wide": 2.60, "trail_tight": 1.20,
                    "tight_trig": 2.80, "trail_mode": "barclose", "trail_act_atr": 0.0, "post_loss_cd": 3,
                })
            elif self.sqz_cd == 0 and is_bear and self.chop14[k] <= 52.0 and self.e55[k] < self.e160[k] - 0.18 * atr and c1 < self.e55[k] and self.r12[k] > 28.0:
                orders.append({
                    "sym": self.sym, "eng": "E1", "side": -1, "layer": 1,
                    "risk_pct": 1.40 * self.risk_mult, "sl_dist": 2.30 * atr, "atr_ref": atr,
                    "be_trig": 99.0, "be_off": 0.0, "trail_wide": 2.30, "trail_tight": 1.15,
                    "tight_trig": 2.50, "trail_mode": "barclose", "trail_act_atr": 0.0, "post_loss_cd": 3,
                })
        elif 1 <= len(e1_longs) < 3 and self.wf_cd == 0 and is_bull and not in_roll:
            if all(t.be_locked for t in e1_longs) and self.chop14[k] <= 54.0 and (o0 - max(t.entry_px for t in e1_longs)) >= 0.90 * atr and c1 > self.e55[k]:
                nxt = len(e1_longs) + 1
                orders.append({
                    "sym": self.sym, "eng": "E1", "side": 1, "layer": nxt,
                    "risk_pct": (1.85 if nxt == 2 else 1.35) * self.risk_mult,
                    "sl_dist": 2.40 * atr, "atr_ref": atr,
                    "be_trig": 99.0, "be_off": 0.0, "trail_wide": 2.40, "trail_tight": 1.15,
                    "tight_trig": 2.60, "trail_mode": "barclose", "trail_act_atr": 0.0, "post_loss_cd": 2,
                })

        as_b = 1.30 if len(e1_longs) == 0 else (0.55 if len(e1_longs) >= 2 else 0.85)
        rng = max(h1 - l1, 1e-9)
        if e2_cnt == 0 and self.eng_cd["E2"] == 0 and not in_roll and self.chop14[k] <= 54.0 and rng <= 2.80 * atr20:
            sqz_p = any(
                self.bbu[k - s] < self.e20[k - s] + 1.80 * self.a20[k - s]
                and self.bbl[k - s] > self.e20[k - s] - 1.80 * self.a20[k - s]
                for s in range(1, 7)
            )
            if sqz_p:
                hi9 = max(self.highs[k - 9 : k]); lo9 = min(self.lows[k - 9 : k])
                if c1 > hi9 and c1 > o1 and self.wf_cd == 0 and is_bull:
                    orders.append({
                        "sym": self.sym, "eng": "E2", "side": 1, "layer": 1,
                        "risk_pct": 1.40 * as_b * self.risk_mult, "sl_dist": 2.00 * atr20, "atr_ref": atr20,
                        "be_trig": 99.0, "be_off": 0.0, "trail_wide": 2.00, "trail_tight": 1.30,
                        "tight_trig": 3.00, "trail_mode": "barclose", "trail_act_atr": 1.00,
                        "fail_bars": 6, "fail_min_atr": 0.30, "post_loss_cd": 3,
                    })
                elif c1 < lo9 and c1 < o1 and self.sqz_cd == 0 and is_bear:
                    orders.append({
                        "sym": self.sym, "eng": "E2", "side": -1, "layer": 1,
                        "risk_pct": 1.05 * self.risk_mult, "sl_dist": 1.90 * atr20, "atr_ref": atr20,
                        "be_trig": 99.0, "be_off": 0.0, "trail_wide": 1.90, "trail_tight": 1.20,
                        "tight_trig": 2.60, "trail_mode": "barclose", "trail_act_atr": 1.00,
                        "fail_bars": 6, "fail_min_atr": 0.30, "post_loss_cd": 3,
                    })
        if e3_cnt == 0 and self.eng_cd["E3"] == 0 and not in_roll and self.adx14[k] >= 22.0 and self.chop14[k] <= 53.0 and rng <= 2.60 * atr:
            hi18 = max(self.highs[k - 18 : k]); lo18 = min(self.lows[k - 18 : k])
            if c1 > hi18 and c1 > o1 and self.pdi14[k] > self.mdi14[k] and self.wf_cd == 0 and is_bull:
                orders.append({
                    "sym": self.sym, "eng": "E3", "side": 1, "layer": 1,
                    "risk_pct": 1.25 * as_b * self.risk_mult, "sl_dist": 2.20 * atr, "atr_ref": atr,
                    "be_trig": 99.0, "be_off": 0.0, "trail_wide": 2.20, "trail_tight": 1.35,
                    "tight_trig": 3.00, "trail_mode": "barclose", "trail_act_atr": 1.00,
                    "fail_bars": 8, "fail_min_atr": 0.25, "post_loss_cd": 3,
                })
            elif c1 < lo18 and c1 < o1 and self.mdi14[k] > self.pdi14[k] and self.sqz_cd == 0 and is_bear:
                orders.append({
                    "sym": self.sym, "eng": "E3", "side": -1, "layer": 1,
                    "risk_pct": 1.00 * self.risk_mult, "sl_dist": 2.00 * atr, "atr_ref": atr,
                    "be_trig": 99.0, "be_off": 0.0, "trail_wide": 2.00, "trail_tight": 1.25,
                    "tight_trig": 2.60, "trail_mode": "barclose", "trail_act_atr": 1.00,
                    "fail_bars": 8, "fail_min_atr": 0.25, "post_loss_cd": 3,
                })
        return closes_req, orders


class _V2XauConvexD1(_V2EngineBase):
    """Convex 3-Engine XAUUSD D1 (Full 9Y 2018-2026)."""
    def prepare_indicators(self) -> None:
        self.e20 = _ema(self.closes, 20)
        self.e50 = _ema(self.closes, 50)
        self.s200 = _sma(self.closes, 200)
        self.a14 = _atr(self.bars, 14)
        self.a20 = _atr(self.bars, 20)
        self.chop14 = _choppiness(self.bars, 14)
        self.r4 = _rsi(self.closes, 4)
        self.ibs = _ibs_list(self.bars)
        _, self.bbu, self.bbl = _bb_bands(self.closes, 20, 2.0)

    def reset_state(self) -> None:
        self.wf_cd = 0
        self.eng_cd = {"E1": 0, "E2": 0, "E3": 0}

    def on_ticket_closed(self, tk: _V2Ticket, pnl: float) -> None:
        if pnl < 0 and tk.post_loss_cd > 0:
            self.eng_cd[tk.eng] = max(self.eng_cd.get(tk.eng, 0), tk.post_loss_cd)

    def on_bar_open(self, i: int, open_tickets: list[_V2Ticket]):
        if i < 205:
            return [], []
        k = i - 1
        c1 = self.closes[k]; o1 = self.opens[k]; h1 = self.highs[k]; l1 = self.lows[k]
        o0 = self.opens[i]; atr = max(self.a14[k], 1e-9); atr20 = max(self.a20[k], 1e-9)
        if self.wf_cd > 0: self.wf_cd -= 1
        for ek in self.eng_cd:
            if self.eng_cd[ek] > 0: self.eng_cd[ek] -= 1

        closes_req: list[tuple[_V2Ticket, str]] = []
        orders: list[dict[str, Any]] = []
        if (max(self.highs[k - 2 : k + 1]) - c1) > 3.5 * atr and c1 < self.closes[k - 1] and (o1 - c1) > 1.0 * atr:
            self.wf_cd = 4
            for tk in open_tickets:
                if tk.sym == self.sym and tk.side == 1:
                    closes_req.append((tk, "waterfall"))

        cset = {id(t) for t, _ in closes_req}
        my_tks = [t for t in open_tickets if t.sym == self.sym and id(t) not in cset]
        e1_longs = [t for t in my_tks if t.eng == "E1" and t.side == 1]
        e1_shorts = [t for t in my_tks if t.eng == "E1" and t.side == -1]
        e2_cnt = sum(1 for t in my_tks if t.eng == "E2")
        e3_cnt = sum(1 for t in my_tks if t.eng == "E3")
        roc63 = c1 / self.closes[k - 63] - 1.0
        macro_bull = (c1 > self.e50[k] and c1 > self.s200[k])
        macro_bear = (c1 < self.e50[k] and c1 < self.s200[k] and roc63 < -0.025)
        hi18 = max(self.highs[k - 18 : k]); lo18 = min(self.lows[k - 18 : k])

        if len(e1_longs) == 0 and len(e1_shorts) == 0 and self.eng_cd["E1"] == 0:
            if self.wf_cd == 0 and macro_bull and self.chop14[k] <= 55.0 and (c1 > hi18 or c1 > self.e20[k] + 1.3 * atr20):
                orders.append({
                    "sym": self.sym, "eng": "E1", "side": 1, "layer": 1,
                    "risk_pct": 2.60 * self.risk_mult, "sl_dist": 2.60 * atr, "atr_ref": atr,
                    "be_trig": 99.0, "be_off": 0.0, "trail_wide": 2.80, "trail_tight": 1.45,
                    "tight_trig": 3.80, "trail_mode": "barclose", "trail_act_atr": 0.0, "post_loss_cd": 2,
                })
            elif macro_bear and self.chop14[k] <= 54.0 and c1 < lo18:
                orders.append({
                    "sym": self.sym, "eng": "E1", "side": -1, "layer": 1,
                    "risk_pct": 1.30 * self.risk_mult, "sl_dist": 2.20 * atr, "atr_ref": atr,
                    "be_trig": 99.0, "be_off": 0.0, "trail_wide": 2.20, "trail_tight": 1.30,
                    "tight_trig": 3.00, "trail_mode": "barclose", "trail_act_atr": 0.0, "post_loss_cd": 2,
                })
        elif 1 <= len(e1_longs) < 3 and self.wf_cd == 0 and macro_bull:
            if all(t.be_locked for t in e1_longs) and (o0 - max(t.entry_px for t in e1_longs)) >= 1.00 * atr and c1 > self.e20[k]:
                nxt = len(e1_longs) + 1
                orders.append({
                    "sym": self.sym, "eng": "E1", "side": 1, "layer": nxt,
                    "risk_pct": (1.80 if nxt == 2 else 1.30) * self.risk_mult,
                    "sl_dist": 2.40 * atr, "atr_ref": atr,
                    "be_trig": 99.0, "be_off": 0.0, "trail_wide": 2.60, "trail_tight": 1.40,
                    "tight_trig": 3.20, "trail_mode": "barclose", "trail_act_atr": 0.0, "post_loss_cd": 2,
                })

        as_b = 1.30 if len(e1_longs) == 0 else (0.55 if len(e1_longs) >= 2 else 0.85)
        day = int(self.dates[k][8:10])
        tom = (day >= 27 or day <= 4)
        if e2_cnt == 0 and self.eng_cd["E2"] == 0 and self.wf_cd == 0 and c1 > self.s200[k] and roc63 > 0.0:
            if (self.ibs[k] < 0.25 or self.r4[k] < 24.0) or (tom and self.ibs[k] < 0.45 and c1 > self.e50[k]):
                orders.append({
                    "sym": self.sym, "eng": "E2", "side": 1, "layer": 1,
                    "risk_pct": 1.50 * as_b * self.risk_mult, "sl_dist": 2.20 * atr, "atr_ref": atr,
                    "be_trig": 99.0, "be_off": 0.0, "trail_wide": 2.40, "trail_tight": 1.40,
                    "tight_trig": 3.00, "trail_mode": "barclose", "trail_act_atr": 1.00, "post_loss_cd": 2,
                })
        if e3_cnt == 0 and self.eng_cd["E3"] == 0 and (h1 - l1) <= 2.6 * atr20 and self.chop14[k] <= 55.0:
            sqz_p = any(
                self.bbu[k - s] < self.e20[k - s] + 1.80 * self.a20[k - s]
                and self.bbl[k - s] > self.e20[k - s] - 1.80 * self.a20[k - s]
                for s in range(1, 7)
            )
            if sqz_p:
                hi9 = max(self.highs[k - 9 : k]); lo9 = min(self.lows[k - 9 : k])
                if c1 > hi9 and c1 > o1 and self.wf_cd == 0 and c1 > self.e50[k]:
                    orders.append({
                        "sym": self.sym, "eng": "E3", "side": 1, "layer": 1,
                        "risk_pct": 1.35 * as_b * self.risk_mult, "sl_dist": 2.00 * atr20, "atr_ref": atr20,
                        "be_trig": 99.0, "be_off": 0.0, "trail_wide": 2.20, "trail_tight": 1.35,
                        "tight_trig": 3.00, "trail_mode": "barclose", "trail_act_atr": 1.00,
                        "fail_bars": 6, "fail_min_atr": 0.30, "post_loss_cd": 2,
                    })
                elif c1 < lo9 and c1 < o1 and macro_bear:
                    orders.append({
                        "sym": self.sym, "eng": "E3", "side": -1, "layer": 1,
                        "risk_pct": 1.05 * self.risk_mult, "sl_dist": 1.90 * atr20, "atr_ref": atr20,
                        "be_trig": 99.0, "be_off": 0.0, "trail_wide": 2.00, "trail_tight": 1.20,
                        "tight_trig": 2.60, "trail_mode": "barclose", "trail_act_atr": 1.00,
                        "fail_bars": 6, "fail_min_atr": 0.30, "post_loss_cd": 2,
                    })
        return closes_req, orders


class _V2CryptoConvexH4(_V2EngineBase):
    """Clean 3-Engine Crypto H4 (BTC/ETH): E1 (is_bull fixed on L1 Long, 2L Bear Short FR) + E3 Squeeze + E4 ADX-Don18."""
    def prepare_indicators(self) -> None:
        self.e20 = _ema(self.closes, 20)
        self.e_core = _ema(self.closes, 200)
        self.a7 = _atr(self.bars, 7)
        self.a14 = _atr(self.bars, 14)
        self.a20 = _atr(self.bars, 20)
        self.r19 = _rsi(self.closes, 19)
        self.chop14 = _choppiness(self.bars, 14)
        self.adx14, self.pdi14, self.mdi14 = _adx(self.bars, 14)
        _, self.bbu, self.bbl = _bb_bands(self.closes, 20, 2.0)

    def reset_state(self) -> None:
        self.sqz_cd = 0
        self.eng_cd = {"E1": 0, "E3": 0, "E4": 0}

    def on_ticket_closed(self, tk: _V2Ticket, pnl: float) -> None:
        if tk.eng == "E1":
            self.eng_cd["E1"] = max(self.eng_cd["E1"], 4)
        elif pnl < 0 and tk.post_loss_cd > 0:
            self.eng_cd[tk.eng] = max(self.eng_cd.get(tk.eng, 0), tk.post_loss_cd)

    def on_bar_open(self, i: int, open_tickets: list[_V2Ticket]):
        if i < 215:
            return [], []
        k = i - 1
        c1 = self.closes[k]; o1 = self.opens[k]; h1 = self.highs[k]; l1 = self.lows[k]
        o0 = self.opens[i]
        atr = max(self.a14[k], 1e-9); atr7 = max(self.a7[k], 1e-9); atr20 = max(self.a20[k], 1e-9)
        d1_c = self.d1_c[i]; d1_e50 = self.d1_e50[i]; d1_a14 = max(self.d1_a14[i], atr)
        if d1_c <= 0 or d1_e50 <= 0:
            return [], []
        ds = self.dates[i]
        is_wknd = dt.date(int(ds[0:4]), int(ds[5:7]), int(ds[8:10])).weekday() >= 5
        if self.sqz_cd > 0: self.sqz_cd -= 1
        for ek in self.eng_cd:
            if self.eng_cd[ek] > 0: self.eng_cd[ek] -= 1

        closes_req: list[tuple[_V2Ticket, str]] = []
        orders: list[dict[str, Any]] = []
        min_l3 = min(self.lows[k - 2 : k + 1])
        if (c1 - min_l3) > 3.5 * atr and c1 > self.closes[k - 1] and (c1 - o1) > 1.0 * atr:
            self.sqz_cd = 6
            for tk in open_tickets:
                if tk.sym == self.sym and tk.side == -1:
                    closes_req.append((tk, "short_rocket"))

        cset = {id(t) for t, _ in closes_req}
        my_tks = [t for t in open_tickets if t.sym == self.sym and id(t) not in cset]
        e1_longs = [t for t in my_tks if t.eng == "E1" and t.side == 1]
        e1_shorts = [t for t in my_tks if t.eng == "E1" and t.side == -1]
        e3_cnt = sum(1 for t in my_tks if t.eng == "E3")
        e4_cnt = sum(1 for t in my_tks if t.eng == "E4")
        hi_20d = max(self.highs[k - 120 : k])
        vol_stop = (o0 < hi_20d - 2.50 * d1_a14)
        is_bull = (d1_c > d1_e50); is_bear = (d1_c < d1_e50)

        if len(e1_longs) == 0 and len(e1_shorts) == 0 and self.eng_cd["E1"] == 0 and not is_wknd:
            if is_bull and c1 > self.e_core[k] + 0.20 * atr7 and self.r19[k] < 70.0 and not vol_stop:
                orders.append({
                    "sym": self.sym, "eng": "E1", "side": 1, "layer": 1,
                    "risk_pct": 2.40 * self.risk_mult, "sl_dist": 2.50 * atr7, "atr_ref": atr7,
                    "be_trig": 99.0, "be_off": 0.0, "trail_wide": 2.50, "trail_tight": 1.80,
                    "tight_trig": 4.50, "trail_mode": "barclose", "trail_act_atr": 0.0, "post_loss_cd": 4,
                })
            elif self.sqz_cd == 0 and c1 < self.e_core[k] - 0.20 * atr7 and is_bear and self.r19[k] > 30.0 and self.chop14[k] <= 55.0:
                orders.append({
                    "sym": self.sym, "eng": "E1", "side": -1, "layer": 1,
                    "risk_pct": 1.65 * self.risk_mult, "sl_dist": 2.65 * atr7, "atr_ref": atr7,
                    "be_trig": 99.0, "be_off": 0.0, "trail_wide": 2.65, "trail_tight": 1.75,
                    "tight_trig": 4.00, "trail_mode": "barclose", "trail_act_atr": 0.0, "post_loss_cd": 3,
                })
        elif 1 <= len(e1_longs) < 3 and is_bull and not is_wknd and not vol_stop:
            if all(t.be_locked for t in e1_longs) and self.r19[k] > 50.0 and (o0 - max(t.entry_px for t in e1_longs)) >= 0.85 * atr:
                nxt = len(e1_longs) + 1
                orders.append({
                    "sym": self.sym, "eng": "E1", "side": 1, "layer": nxt,
                    "risk_pct": (1.75 if nxt == 2 else 1.15) * self.risk_mult,
                    "sl_dist": 2.40 * atr7, "atr_ref": atr7,
                    "be_trig": 99.0, "be_off": 0.0, "trail_wide": 2.40, "trail_tight": 1.70,
                    "tight_trig": 4.00, "trail_mode": "barclose", "trail_act_atr": 0.0, "post_loss_cd": 3,
                })
        elif len(e1_shorts) == 1 and is_bear and self.sqz_cd == 0 and not is_wknd:
            if e1_shorts[0].be_locked and (e1_shorts[0].entry_px - o0) >= 1.10 * atr and self.r19[k] < 50.0:
                orders.append({
                    "sym": self.sym, "eng": "E1", "side": -1, "layer": 2,
                    "risk_pct": 1.15 * self.risk_mult, "sl_dist": 2.45 * atr7, "atr_ref": atr7,
                    "be_trig": 99.0, "be_off": 0.0, "trail_wide": 2.45, "trail_tight": 1.65,
                    "tight_trig": 3.80, "trail_mode": "barclose", "trail_act_atr": 0.0, "post_loss_cd": 3,
                })

        as_b = 1.35 if len(e1_longs) == 0 else (0.55 if len(e1_longs) >= 2 else 0.85)
        as_s = 1.25 if len(e1_shorts) == 0 else 0.60
        rng = max(h1 - l1, 1e-9)
        if e3_cnt == 0 and self.eng_cd["E3"] == 0 and not is_wknd and self.chop14[k] <= 54.0 and rng <= 2.80 * atr20:
            sqz_p = any(
                self.bbu[k - s] < self.e20[k - s] + 1.80 * self.a20[k - s]
                and self.bbl[k - s] > self.e20[k - s] - 1.80 * self.a20[k - s]
                for s in range(1, 7)
            )
            if sqz_p:
                hi10 = max(self.highs[k - 10 : k]); lo10 = min(self.lows[k - 10 : k])
                if c1 > hi10 and c1 > o1 and is_bull and not vol_stop:
                    orders.append({
                        "sym": self.sym, "eng": "E3", "side": 1, "layer": 1,
                        "risk_pct": 1.35 * as_b * self.risk_mult, "sl_dist": 2.20 * atr20, "atr_ref": atr20,
                        "be_trig": 99.0, "be_off": 0.0, "trail_wide": 2.20, "trail_tight": 1.50,
                        "tight_trig": 3.50, "trail_mode": "barclose", "trail_act_atr": 1.00,
                        "fail_bars": 8, "fail_min_atr": 0.25, "post_loss_cd": 5,
                    })
                elif self.sqz_cd == 0 and c1 < lo10 and c1 < o1 and is_bear:
                    orders.append({
                        "sym": self.sym, "eng": "E3", "side": -1, "layer": 1,
                        "risk_pct": 1.20 * as_s * self.risk_mult, "sl_dist": 2.10 * atr20, "atr_ref": atr20,
                        "be_trig": 99.0, "be_off": 0.0, "trail_wide": 2.10, "trail_tight": 1.40,
                        "tight_trig": 3.20, "trail_mode": "barclose", "trail_act_atr": 1.00,
                        "fail_bars": 8, "fail_min_atr": 0.25, "post_loss_cd": 5,
                    })
        if e4_cnt == 0 and self.eng_cd["E4"] == 0 and not is_wknd and self.adx14[k] >= 23.0 and self.chop14[k] <= 53.0 and rng <= 2.70 * atr:
            hi18 = max(self.highs[k - 18 : k]); lo18 = min(self.lows[k - 18 : k])
            if c1 > hi18 and c1 > o1 and self.pdi14[k] > self.mdi14[k] and is_bull and not vol_stop:
                orders.append({
                    "sym": self.sym, "eng": "E4", "side": 1, "layer": 1,
                    "risk_pct": 1.15 * as_b * self.risk_mult, "sl_dist": 2.30 * atr, "atr_ref": atr,
                    "be_trig": 99.0, "be_off": 0.0, "trail_wide": 2.30, "trail_tight": 1.50,
                    "tight_trig": 3.50, "trail_mode": "barclose", "trail_act_atr": 1.00,
                    "fail_bars": 9, "fail_min_atr": 0.25, "post_loss_cd": 5,
                })
            elif self.sqz_cd == 0 and c1 < lo18 and c1 < o1 and self.mdi14[k] > self.pdi14[k] and is_bear:
                orders.append({
                    "sym": self.sym, "eng": "E4", "side": -1, "layer": 1,
                    "risk_pct": 1.10 * as_s * self.risk_mult, "sl_dist": 2.20 * atr, "atr_ref": atr,
                    "be_trig": 99.0, "be_off": 0.0, "trail_wide": 2.20, "trail_tight": 1.40,
                    "tight_trig": 3.20, "trail_mode": "barclose", "trail_act_atr": 1.00,
                    "fail_bars": 9, "fail_min_atr": 0.25, "post_loss_cd": 5,
                })
        return closes_req, orders


class _V2IndexConvexD1(_V2EngineBase):
    """Convex 3-Engine Index D1 (USTEC): E1 Bull 3L FR + E2 Connors Dip + E3 Crisis Short 2L."""
    def prepare_indicators(self) -> None:
        self.e10 = _ema(self.closes, 10)
        self.e20 = _ema(self.closes, 20)
        self.e30 = _ema(self.closes, 30)
        self.e50 = _ema(self.closes, 50)
        self.s200 = _sma(self.closes, 200)
        self.a14 = _atr(self.bars, 14)
        self.r2 = _rsi(self.closes, 2)
        self.ibs = _ibs_list(self.bars)
        self.yz10 = _yang_zhang_vol(self.bars, 10)
        self.yz60 = _yang_zhang_vol(self.bars, 60)

    def reset_state(self) -> None:
        self.short_cd = 0
        self.eng_cd = {"E1": 0, "E2": 0, "E3": 0}

    def on_ticket_closed(self, tk: _V2Ticket, pnl: float) -> None:
        if pnl < 0 and tk.post_loss_cd > 0:
            self.eng_cd[tk.eng] = max(self.eng_cd.get(tk.eng, 0), tk.post_loss_cd)

    def on_bar_open(self, i: int, open_tickets: list[_V2Ticket]):
        if i < 205:
            return [], []
        k = i - 1
        c1 = self.closes[k]; o1 = self.opens[k]; o0 = self.opens[i]; atr = max(self.a14[k], 1e-9)
        if self.short_cd > 0: self.short_cd -= 1
        for ek in self.eng_cd:
            if self.eng_cd[ek] > 0: self.eng_cd[ek] -= 1

        closes_req: list[tuple[_V2Ticket, str]] = []
        orders: list[dict[str, Any]] = []
        if (c1 - min(self.lows[k - 2 : k + 1])) > 3.2 * atr and c1 > self.closes[k - 1] and (c1 - o1) > 1.0 * atr:
            self.short_cd = 4
            for tk in open_tickets:
                if tk.sym == self.sym and tk.side == -1:
                    closes_req.append((tk, "short_rocket"))

        cset = {id(t) for t, _ in closes_req}
        my_tks = [t for t in open_tickets if t.sym == self.sym and id(t) not in cset]
        e1_longs = [t for t in my_tks if t.eng == "E1" and t.side == 1]
        e2_longs = [t for t in my_tks if t.eng == "E2" and t.side == 1]
        e3_shorts = [t for t in my_tks if t.eng == "E3" and t.side == -1]
        crsi2 = 0.5 * (self.r2[k] + self.r2[k - 1])
        roc21 = c1 / self.closes[k - 21] - 1.0
        calm = self.yz10[k] <= self.yz60[k] * 1.15
        hi18 = max(self.highs[k - 18 : k]); lo15 = min(self.lows[k - 15 : k])

        if len(e1_longs) == 0 and self.eng_cd["E1"] == 0 and c1 > self.s200[k] and c1 > self.e50[k] and (c1 > hi18 or (calm and c1 > self.e20[k])):
            orders.append({
                "sym": self.sym, "eng": "E1", "side": 1, "layer": 1,
                "risk_pct": 2.40 * self.risk_mult, "sl_dist": 2.80 * atr, "atr_ref": atr,
                "be_trig": 99.0, "be_off": 0.0, "trail_wide": 3.00, "trail_tight": 1.75,
                "tight_trig": 4.20, "trail_mode": "barclose", "trail_act_atr": 0.0, "post_loss_cd": 2,
            })
        elif 1 <= len(e1_longs) < 3 and c1 > self.s200[k] and c1 > self.e20[k]:
            if all(t.be_locked for t in e1_longs) and (o0 - max(t.entry_px for t in e1_longs)) >= 1.25 * atr and calm:
                nxt = len(e1_longs) + 1
                orders.append({
                    "sym": self.sym, "eng": "E1", "side": 1, "layer": nxt,
                    "risk_pct": (1.65 if nxt == 2 else 1.15) * self.risk_mult,
                    "sl_dist": 2.50 * atr, "atr_ref": atr,
                    "be_trig": 99.0, "be_off": 0.0, "trail_wide": 2.70, "trail_tight": 1.60,
                    "tight_trig": 3.60, "trail_mode": "barclose", "trail_act_atr": 0.0, "post_loss_cd": 2,
                })
        as_b = 1.25 if len(e1_longs) == 0 else (0.60 if len(e1_longs) >= 2 else 0.90)
        if len(e2_longs) == 0 and self.eng_cd["E2"] == 0 and c1 > self.s200[k] and self.yz10[k] <= self.yz60[k] * 1.85:
            if self.ibs[k] < 0.22 or crsi2 < 20.0:
                orders.append({
                    "sym": self.sym, "eng": "E2", "side": 1, "layer": 1,
                    "risk_pct": 1.90 * as_b * self.risk_mult, "sl_dist": 2.40 * atr, "atr_ref": atr,
                    "be_trig": 99.0, "be_off": 0.0, "trail_wide": 2.20, "trail_tight": 1.30,
                    "tight_trig": 2.80, "trail_mode": "barclose", "trail_act_atr": 1.00, "post_loss_cd": 2,
                })
        if len(e3_shorts) == 0 and self.eng_cd["E3"] == 0 and self.short_cd == 0 and c1 < self.s200[k] and self.e10[k] < self.e30[k] and roc21 < 0.0:
            if (self.ibs[k] > 0.72 or self.r2[k] > 78.0) or (c1 < lo15 and self.r2[k] > 18.0 and c1 < o1):
                orders.append({
                    "sym": self.sym, "eng": "E3", "side": -1, "layer": 1,
                    "risk_pct": 2.00 * self.risk_mult, "sl_dist": 2.20 * atr, "atr_ref": atr,
                    "be_trig": 99.0, "be_off": 0.0, "trail_wide": 2.20, "trail_tight": 1.30,
                    "tight_trig": 3.00, "trail_mode": "barclose", "trail_act_atr": 1.00,
                    "fail_bars": 8, "fail_min_atr": 0.30, "post_loss_cd": 3,
                })
        elif len(e3_shorts) == 1 and self.short_cd == 0 and c1 < self.s200[k] and self.e10[k] < self.e30[k] and roc21 < -0.025:
            if e3_shorts[0].be_locked and (e3_shorts[0].entry_px - o0) >= 1.20 * atr and c1 < lo15:
                orders.append({
                    "sym": self.sym, "eng": "E3", "side": -1, "layer": 2,
                    "risk_pct": 1.35 * self.risk_mult, "sl_dist": 2.00 * atr, "atr_ref": atr,
                    "be_trig": 99.0, "be_off": 0.0, "trail_wide": 2.00, "trail_tight": 1.20,
                    "tight_trig": 2.60, "trail_mode": "barclose", "trail_act_atr": 0.0, "post_loss_cd": 2,
                })
        return closes_req, orders


class _V2PrematureBEWrap:
    """Wrapper forcing premature BE+0.15*ATR lock at +0.8*ATR (for myth_v2_premature_be_choke)."""
    def __init__(self, eng: _V2EngineBase, be_trig: float = 0.8, be_off: float = 0.15) -> None:
        self._e = eng
        self._bt = be_trig
        self._bo = be_off

    def __getattr__(self, k: str) -> Any:
        return getattr(self._e, k)

    def on_bar_open(self, i: int, open_tickets: list[_V2Ticket]):
        cl, ords = self._e.on_bar_open(i, open_tickets)
        for o in ords:
            o["be_trig"] = self._bt
            o["be_off"] = self._bo
        return cl, ords


def _build_v2_engines(
    spec: dict[str, Any],
    ohlc: dict[str, list[dict[str, Any]]],
    mtf: dict[tuple[str, str], list[dict[str, Any]]],
    extra: dict[tuple[str, str], list[dict[str, Any]]],
) -> list[_V2EngineBase]:
    def _trim(bars: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return [b for b in bars if b["date"][:10] <= "2026-12-31"]

    cls_map = {
        "XAU_H4_CLEAN": _V2XauConvexH4,
        "XAU_D1": _V2XauConvexD1,
        "CRYPTO_H4_CLEAN": _V2CryptoConvexH4,
        "INDEX_D1": _V2IndexConvexD1,
    }
    engines: list[_V2EngineBase] = []
    for cfg in spec.get("v2_engines", []):
        sym = cfg["symbol"]
        tf = cfg["tf"]
        bars = _trim(_resolve_bars(sym, tf, ohlc, mtf, extra))
        d1_bars = _trim(_resolve_bars(sym, "D1", ohlc, mtf, extra))
        if len(bars) < 220 or len(d1_bars) < 220:
            continue
        engines.append(cls_map[cfg["kind"]](sym, tf, bars, d1_bars, float(cfg.get("risk_mult", 1.0))))
    return engines


def simulate_v2_discrete_tier(
    engines: list[_V2EngineBase],
    tier_cfg: dict[str, Any],
    start_date: str = "2018-02-14",
    cost_mult: float = 1.0,
    seed: int = 700,
    include_curves: bool = True,
    compact_curves: bool = True,
    skip_mc: bool = False,
    curve_pts: int = 75,
    sp500_ret_map: dict[str, float] | None = None,
) -> dict[str, Any]:
    for eng in engines:
        eng.reset_state()
    eng_by_sym = {e.sym: e for e in engines}
    tf_rank_map = {"D1": 0, "H4": 1, "H2": 2, "H1": 3}
    events_by_day: dict[str, list[tuple[str, int, int, int]]] = {}
    for e_idx, eng in enumerate(engines):
        r_tf = tf_rank_map.get(eng.tf, 2)
        for bi, b in enumerate(eng.bars):
            dk = b["date"][:10]
            if dk < start_date:
                continue
            ts = b["date"] if len(b["date"]) >= 16 else (dk + " 00:00")
            events_by_day.setdefault(dk, []).append((ts, r_tf, e_idx, bi))

    all_days = sorted(events_by_day.keys())
    if len(all_days) < 60:
        return {"metrics": {}, "curves": {}, "yearly": []}

    r_scale = tier_cfg["risk_scale"]
    max_port_risk = tier_cfg["max_port_risk_pct"] / 100.0
    max_sym_risk = tier_cfg["max_sym_risk_pct"] / 100.0
    max_margin_frac = tier_cfg["max_margin_pct"] / 100.0
    max_lev_total = tier_cfg["max_lev"]
    t1, t2, t3 = tier_cfg["dd_tiers"]
    m1, m2, m3 = tier_cfg["dd_mults"]

    balance = 1.0
    peak_eq = 1.0
    open_tickets: list[_V2Ticket] = []
    last_close: dict[str, float] = {}
    first_close: dict[str, float] = {}
    sym_pnl_daily: dict[str, list[float]] = {eng.sym: [] for eng in engines}

    daily_eq: list[float] = [1.0]
    daily_bnh: list[float] = [1.0]
    daily_dates: list[str] = [all_days[0]]
    daily_rets: list[float] = [0.0]
    daily_unbraked: list[float] = [0.0]
    trade_rets: list[float] = []
    trade_hold_hrs: list[float] = []
    trade_by_sym: dict[str, list[float]] = {eng.sym: [] for eng in engines}
    max_conc = 0
    peak_margin_pct = 0.0
    exposure_days = 0
    sl_hits = 0

    def _current_equity() -> float:
        eq = balance
        for tk in open_tickets:
            px = last_close.get(tk.sym, tk.entry_px)
            eq += tk.notional * tk.side * (px / tk.entry_px - 1.0)
        return max(1e-6, eq)

    def _close_ticket(tk: _V2Ticket, exit_px: float, cur_ts: str) -> float:
        nonlocal balance
        half_sp = 0.5 * (V2_SPREAD_BPS.get(tk.sym, 4.0) * cost_mult) / 10000.0
        eff_exit = exit_px * (1.0 - half_sp) if tk.side == 1 else exit_px * (1.0 + half_sp)
        pnl = tk.notional * tk.side * (eff_exit / tk.entry_px - 1.0)
        balance = max(1e-6, balance + pnl)
        t_ret = pnl / max(tk.entry_eq, 1e-6)
        trade_rets.append(t_ret)
        trade_by_sym.setdefault(tk.sym, []).append(t_ret)
        eng_obj = eng_by_sym.get(tk.sym)
        if eng_obj is not None:
            eng_obj.on_ticket_closed(tk, pnl)
        try:
            t0 = dt.datetime.fromisoformat(tk.entry_bar_ts[:16])
            t1_dt = dt.datetime.fromisoformat(cur_ts[:16])
            hrs = max(1.0, (t1_dt - t0).total_seconds() / 3600.0)
        except Exception:
            hrs = max(1.0, tk.age * 4.0)
        trade_hold_hrs.append(hrs)
        return pnl

    prev_eq = 1.0
    prev_sym_eq = {eng.sym: 0.0 for eng in engines}
    for day in all_days:
        evs = events_by_day[day]
        evs.sort()
        day_sym_realized = {eng.sym: 0.0 for eng in engines}
        for ts, _rtf, e_idx, bi in evs:
            eng = engines[e_idx]
            b = eng.bars[bi]
            o_px, h_px, l_px, c_px = b["o"], b["h"], b["l"], b["c"]
            if eng.sym not in first_close and c_px > 0.0:
                first_close[eng.sym] = c_px
            if bi < 2 or o_px <= 0.0:
                last_close[eng.sym] = c_px
                continue
            pb = eng.bars[bi - 1]
            to_close_open: list[tuple[_V2Ticket, str]] = []
            for tk in open_tickets:
                if tk.sym != eng.sym:
                    continue
                tk.age += 1
                if pb["h"] > tk.hh: tk.hh = pb["h"]
                if pb["l"] < tk.ll: tk.ll = pb["l"]
                atr_u = max(tk.atr_ref, 1e-9)
                if tk.side == 1:
                    fav_pk = (tk.hh - tk.entry_px) / atr_u
                    fav_c = (pb["c"] - tk.entry_px) / atr_u
                    if fav_pk >= tk.be_trig:
                        tk.sl_px = max(tk.sl_px, tk.entry_px + tk.be_off * atr_u)
                    if max(fav_pk, fav_c) >= tk.trail_act_atr:
                        k_tr = tk.trail_tight if fav_c >= tk.tight_trig else tk.trail_wide
                        ref_p = pb["c"] if tk.trail_mode == "barclose" else tk.hh
                        tk.sl_px = max(tk.sl_px, ref_p - k_tr * atr_u)
                    tk.be_locked = (tk.sl_px >= tk.entry_px - 1e-12)
                    if tk.fail_bars > 0 and tk.age >= tk.fail_bars and ((o_px - tk.entry_px) / atr_u) < tk.fail_min_atr:
                        to_close_open.append((tk, "fail_cut"))
                    elif tk.max_hold > 0 and tk.age >= tk.max_hold:
                        to_close_open.append((tk, "max_hold"))
                else:
                    fav_pk = (tk.entry_px - tk.ll) / atr_u
                    fav_c = (tk.entry_px - pb["c"]) / atr_u
                    if fav_pk >= tk.be_trig:
                        tk.sl_px = min(tk.sl_px, tk.entry_px - tk.be_off * atr_u)
                    if max(fav_pk, fav_c) >= tk.trail_act_atr:
                        k_tr = tk.trail_tight if fav_c >= tk.tight_trig else tk.trail_wide
                        ref_p = pb["c"] if tk.trail_mode == "barclose" else tk.ll
                        tk.sl_px = min(tk.sl_px, ref_p + k_tr * atr_u)
                    tk.be_locked = (tk.sl_px <= tk.entry_px + 1e-12)
                    if tk.fail_bars > 0 and tk.age >= tk.fail_bars and ((tk.entry_px - o_px) / atr_u) < tk.fail_min_atr:
                        to_close_open.append((tk, "fail_cut"))
                    elif tk.max_hold > 0 and tk.age >= tk.max_hold:
                        to_close_open.append((tk, "max_hold"))

            eng_closes, new_orders = eng.on_bar_open(bi, open_tickets)
            close_map = {id(t): (t, r) for t, r in to_close_open}
            for t, r in eng_closes:
                close_map[id(t)] = (t, r)
            if close_map:
                rem_tks = []
                for tk in open_tickets:
                    if id(tk) in close_map:
                        pnl = _close_ticket(tk, o_px, ts)
                        day_sym_realized[tk.sym] = day_sym_realized.get(tk.sym, 0.0) + pnl
                    else:
                        rem_tks.append(tk)
                open_tickets = rem_tks

            if new_orders:
                last_close[eng.sym] = o_px
                cur_eq = _current_equity()
                if cur_eq > peak_eq:
                    peak_eq = cur_eq
                dd = (cur_eq - peak_eq) / peak_eq
                dd_mult = m3 if dd <= t3 else (m2 if dd <= t2 else (m1 if dd <= t1 else 1.0))
                cap = min(balance, cur_eq)
                port_open_risk = 0.0; sym_open_risk = 0.0; used_margin = 0.0; gross_notional = 0.0
                for tk in open_tickets:
                    gross_notional += tk.notional
                    used_margin += tk.notional / V2_HMR_LEV.get(tk.sym, 100.0)
                    if not tk.be_locked:
                        r_usd = tk.notional * abs(tk.entry_px - tk.sl_px) / max(tk.entry_px, 1e-9)
                        port_open_risk += r_usd
                        if tk.sym == eng.sym:
                            sym_open_risk += r_usd

                half_sp = 0.5 * (V2_SPREAD_BPS.get(eng.sym, 4.0) * cost_mult) / 10000.0
                hmr_l = V2_HMR_LEV.get(eng.sym, 100.0)
                for req in new_orders:
                    side = req["side"]
                    sl_dist = max(req["sl_dist"], o_px * 0.002)
                    entry_px = o_px * (1.0 + half_sp) if side == 1 else o_px * (1.0 - half_sp)
                    sl_px = (entry_px - sl_dist) if side == 1 else (entry_px + sl_dist)
                    sl_pct = sl_dist / max(entry_px, 1e-9)
                    eff_risk_frac = (req["risk_pct"] / 100.0) * r_scale * dd_mult
                    rem_port = max(0.0, max_port_risk * cap - port_open_risk)
                    rem_sym = max(0.0, max_sym_risk * cap - sym_open_risk)
                    risk_usd = min(cap * eff_risk_frac, rem_port, rem_sym)
                    if risk_usd < cap * 0.0015:
                        continue
                    notional = risk_usd / max(sl_pct, 1e-4)
                    rem_margin = max(0.0, max_margin_frac * cur_eq - used_margin)
                    rem_lev_not = max(0.0, max_lev_total * cur_eq - gross_notional)
                    notional = min(notional, rem_margin * hmr_l, rem_lev_not)
                    if notional < cur_eq * 0.02:
                        continue
                    actual_risk_usd = notional * sl_pct
                    tk = _V2Ticket(
                        sym=eng.sym, eng=req["eng"], side=side, layer=req["layer"],
                        entry_px=entry_px, sl_px=sl_px, notional=notional,
                        entry_bar_ts=ts, entry_eq=cur_eq, init_risk_usd=actual_risk_usd,
                        atr_ref=req["atr_ref"],
                        be_trig=req.get("be_trig", 99.0), be_off=req.get("be_off", 0.0),
                        trail_wide=req.get("trail_wide", 2.5), trail_tight=req.get("trail_tight", 1.4),
                        tight_trig=req.get("tight_trig", 3.0), trail_mode=req.get("trail_mode", "barclose"),
                        fail_bars=req.get("fail_bars", 0), fail_min_atr=req.get("fail_min_atr", 0.30),
                        max_hold=req.get("max_hold", 0),
                        trail_act_atr=req.get("trail_act_atr", 0.0),
                        post_loss_cd=req.get("post_loss_cd", 0),
                    )
                    open_tickets.append(tk)
                    port_open_risk += actual_risk_usd
                    sym_open_risk += actual_risk_usd
                    used_margin += notional / hmr_l
                    gross_notional += notional

            rem_after_sl: list[_V2Ticket] = []
            for tk in open_tickets:
                if tk.sym != eng.sym:
                    rem_after_sl.append(tk)
                    continue
                hit = False; fill = tk.sl_px
                if tk.side == 1 and l_px <= tk.sl_px:
                    hit = True; fill = min(o_px, tk.sl_px)
                elif tk.side == -1 and h_px >= tk.sl_px:
                    hit = True; fill = max(o_px, tk.sl_px)
                if hit:
                    sl_hits += 1
                    pnl = _close_ticket(tk, fill, ts)
                    day_sym_realized[tk.sym] = day_sym_realized.get(tk.sym, 0.0) + pnl
                else:
                    rem_after_sl.append(tk)
            open_tickets = rem_after_sl
            last_close[eng.sym] = c_px
            if len(open_tickets) > max_conc:
                max_conc = len(open_tickets)

        eq_now = _current_equity()
        if eq_now > peak_eq:
            peak_eq = eq_now
        if open_tickets:
            exposure_days += 1
            m_pct = sum(tk.notional / V2_HMR_LEV.get(tk.sym, 100.0) for tk in open_tickets) / max(eq_now, 1e-6) * 100.0
            if m_pct > peak_margin_pct:
                peak_margin_pct = m_pct

        d_ret = max(-0.85, eq_now / max(prev_eq, 1e-9) - 1.0)
        dd_eod = (eq_now - peak_eq) / peak_eq
        dm_eod = m3 if dd_eod <= t3 else (m2 if dd_eod <= t2 else (m1 if dd_eod <= t1 else 1.0))
        daily_dates.append(day); daily_eq.append(eq_now); daily_rets.append(d_ret)
        daily_unbraked.append(max(-0.85, d_ret / max(dm_eod, 0.25)))
        bnh_ratios = [last_close[s] / first_close[s] for s in first_close if s in last_close and first_close[s] > 0.0]
        daily_bnh.append(sum(bnh_ratios) / len(bnh_ratios) if bnh_ratios else 1.0)

        for eng in engines:
            s = eng.sym
            unr = sum(tk.notional * tk.side * (last_close.get(s, tk.entry_px) / tk.entry_px - 1.0) for tk in open_tickets if tk.sym == s)
            s_delta = day_sym_realized.get(s, 0.0) + (unr - prev_sym_eq[s])
            sym_pnl_daily[s].append(s_delta / max(prev_eq, 1e-6))
            prev_sym_eq[s] = unr
        prev_eq = eq_now

    for tk in open_tickets:
        _close_ticket(tk, last_close.get(tk.sym, tk.entry_px), all_days[-1] + " 23:59")
    open_tickets.clear()

    d0 = dt.date.fromisoformat(daily_dates[0]); d1 = dt.date.fromisoformat(daily_dates[-1])
    yrs = max((d1 - d0).days / 365.25, 0.5)
    eff_bpy = max(12.0, len(daily_rets) / yrs)
    m = _compute_metrics_from_returns(
        daily_dates, daily_rets, daily_eq, trade_rets, exposure_days,
        daily_rets, [9999.0], n_trials=len(MT5_INTERNET_STRATEGIES) + len(REJECTED_MYTHS), seed=seed,
        unbraked_r=daily_unbraked, dd_tiers=tier_cfg["dd_tiers"],
        dd_mults=tier_cfg["dd_mults"], use_fast_vol=(tier_cfg["id"] in ("hyper", "apex70")),
        timeframe="D1", bpy=eff_bpy, skip_mc=skip_mc,
    )
    def _sr_arr(arr: list[float]) -> float:
        if len(arr) < 30:
            return 0.0
        mu = sum(arr) / len(arr)
        sd = math.sqrt(sum((x - mu) ** 2 for x in arr) / max(1, len(arr) - 1))
        return (mu / sd) * math.sqrt(eff_bpy) if sd > 1e-12 else 0.0

    m["sl_hits"] = sl_hits
    m["daily_skew"] = m["skewness"]
    m["is_22_sr"] = _safe_round(_sr_arr([daily_rets[j] for j in range(1, len(daily_rets)) if daily_dates[j] < "2022-01-01"]), 2)
    m["oos_22_sr"] = _safe_round(_sr_arr([daily_rets[j] for j in range(1, len(daily_rets)) if daily_dates[j] >= "2022-01-01"]), 2)
    m["med_hold_h"] = _safe_round(sorted(trade_hold_hrs)[len(trade_hold_hrs) // 2], 1) if trade_hold_hrs else 0.0
    m["max_conc"] = max_conc
    m["peak_margin_pct"] = _safe_round(peak_margin_pct, 1)
    m["equity_r2"] = _safe_round(_log_equity_r2(daily_eq), 3)

    yearly: list[dict[str, Any]] = []
    yr_s = daily_eq[0]; yr_pk = daily_eq[0]; yr_mdd = 0.0; cur_y = daily_dates[0][:4]
    for j in range(1, len(daily_eq)):
        y = daily_dates[j][:4]
        if daily_eq[j] > yr_pk:
            yr_pk = daily_eq[j]
        dd_y = (daily_eq[j] - yr_pk) / max(yr_pk, 1e-9) * 100.0
        if dd_y < yr_mdd:
            yr_mdd = dd_y
        if y != cur_y or j == len(daily_eq) - 1:
            end_e = daily_eq[j - 1] if y != cur_y else daily_eq[j]
            yearly.append({"year": cur_y, "ret_pct": _safe_round((end_e / yr_s - 1.0) * 100.0, 1), "max_dd_pct": _safe_round(yr_mdd, 1)})
            if y != cur_y:
                cur_y = y; yr_s = daily_eq[j - 1]; yr_pk = daily_eq[j - 1]; yr_mdd = 0.0
    m["positive_years_str"] = f"{sum(1 for y in yearly if y['ret_pct'] > 0)}/{len(yearly)}"

    syms = [e.sym for e in engines]
    m["sleeve_count"] = len(syms)
    m["sleeves_list"] = [f"{e.sym} {e.tf}" for e in engines]
    m["per_sym_trades"] = {s: len(trade_by_sym.get(s, [])) for s in syms}
    if len(syms) >= 2:
        pcorrs = [_pearson_corr(sym_pnl_daily[syms[a]], sym_pnl_daily[syms[b]]) for a in range(len(syms)) for b in range(a + 1, len(syms))]
        m["avg_pairwise_corr"] = _safe_round(sum(pcorrs) / len(pcorrs), 3)
        def _sd(xs: list[float]) -> float:
            mu = sum(xs) / max(1, len(xs))
            return math.sqrt(sum((x - mu) ** 2 for x in xs) / max(1, len(xs) - 1))
        m["diversification_ratio"] = _safe_round(sum(_sd(sym_pnl_daily[s]) for s in syms) / max(_sd(daily_rets[1:]), 1e-9), 2)
        r0 = sym_pnl_daily[syms[0]]; r1 = sym_pnl_daily[syms[1]]
        comb = [(r0[j] + r1[j], r0[j], r1[j]) for j in range(min(len(r0), len(r1))) if abs(r0[j]) + abs(r1[j]) > 1e-6]
        if len(comb) > 30:
            comb.sort(key=lambda x: x[0]); cut = max(10, int(0.15 * len(comb)))
            m["sleeve01_crisis_corr"] = _safe_round(_pearson_corr([x[1] for x in comb[:cut]], [x[2] for x in comb[:cut]]), 3)
    if sp500_ret_map:
        paired = [(daily_rets[j], sp500_ret_map[daily_dates[j]]) for j in range(1, len(daily_dates)) if daily_dates[j] in sp500_ret_map]
        if len(paired) > 30:
            thr = sorted(x[1] for x in paired)[int(0.15 * len(paired))]
            cr = [x for x in paired if x[1] <= thr]
            m["sp500_crisis_corr"] = _safe_round(_pearson_corr([x[0] for x in cr], [x[1] for x in cr]), 3)

    out: dict[str, Any] = {"metrics": m}
    if include_curves:
        n_d = len(daily_eq)
        step = max(1, (n_d - 1) // curve_pts)
        idxs = list(range(0, n_d, step))
        if idxs[-1] != n_d - 1:
            idxs.append(n_d - 1)
        c_dates, c_eq, c_bnh, c_dd = [], [], [], []
        pk_c = 1.0
        cur_pks = [1.0] * n_d
        for idx_k in range(n_d):
            if daily_eq[idx_k] > pk_c:
                pk_c = daily_eq[idx_k]
            cur_pks[idx_k] = pk_c
        for idx_s in idxs:
            c_dates.append(daily_dates[idx_s])
            c_eq.append(_safe_round(daily_eq[idx_s] * 100.0, 1))
            c_bnh.append(_safe_round(daily_bnh[idx_s] * 100.0, 1))
            c_dd.append(_safe_round((daily_eq[idx_s] - cur_pks[idx_s]) / cur_pks[idx_s] * 100.0, 1))
        if compact_curves:
            out["curves"] = {"equity_idx": c_eq, "dd_pct": c_dd}
            out["_base_curves"] = {"dates": c_dates, "bnh_idx": c_bnh, "bh_eq": c_bnh}
        else:
            out["curves"] = {"dates": c_dates, "equity_idx": c_eq, "bnh_idx": c_bnh, "dd_pct": c_dd}
        out["yearly"] = yearly
    return out


# ---------------------------------------------------------------------------
# Compilable MQL5 (.mq5) & Strategy Tester (.set) Generator
# ---------------------------------------------------------------------------
def _mql5_signal_code(strat_id: str, spec: dict[str, Any]) -> str:
    p = spec["params"]
    if strat_id == "hull_hma_btc":
        return f"""
double CalcWMA(int period, int shift)
{{
   double sum = 0.0, wsum = 0.0;
   for(int i = 0; i < period; i++)
   {{
      double c = iClose(_Symbol, PERIOD_D1, shift + i);
      double w = (double)(period - i);
      sum += c * w;
      wsum += w;
   }}
   return (wsum > 0.0) ? sum / wsum : iClose(_Symbol, PERIOD_D1, shift);
}}

double CalcHMA(int period, int shift)
{{
   int half = MathMax(2, period / 2);
   int sq   = MathMax(2, (int)MathRound(MathSqrt((double)period)));
   double sum = 0.0, wsum = 0.0;
   for(int i = 0; i < sq; i++)
   {{
      double raw = 2.0 * CalcWMA(half, shift + i) - CalcWMA(period, shift + i);
      double w = (double)(sq - i);
      sum += raw * w;
      wsum += w;
   }}
   return (wsum > 0.0) ? sum / wsum : iClose(_Symbol, PERIOD_D1, shift);
}}

double GetTargetSignal()
{{
   double c1 = iClose(_Symbol, PERIOD_D1, 1);
   double hma1 = CalcHMA({p['hma_len']}, 1);
   double hma2 = CalcHMA({p['hma_len']}, 2);
   double sma200 = CalcSMA({p['sma_len']}, 1);
   if(hma1 > hma2 && c1 > sma200) return 1.0;
   if(InpAllowShort && hma1 < hma2 && c1 < sma200) return -0.60;
   return 0.0;
}}"""

    if strat_id == "cppi_pyramid_btc":
        return f"""
double GetTargetSignal()
{{
   double c1 = iClose(_Symbol, PERIOD_D1, 1);
   double e20 = CalcEMA({p['ema_fast']}, 1);
   double e60 = CalcEMA({p['ema_slow']}, 1);
   double sma200 = CalcSMA({p['sma_len']}, 1);
   double hi50 = CalcHighestHigh({p['bo_len']}, 2);
   if(c1 > e60 && c1 > sma200)
   {{
      if(c1 > hi50 && e20 > e60) return 1.35;
      if(c1 > e20 && e20 > e60)  return 1.05;
      return 0.80;
   }}
   return 0.0;
}}"""

    if strat_id == "keltner_brk_btc":
        return f"""
double g_kcTrail = 0.0;
double g_kcState = 0.0;

double GetTargetSignal()
{{
   double c1 = iClose(_Symbol, PERIOD_D1, 1);
   double e20 = CalcEMA({p['ema_len']}, 1);
   double a20 = GetATR({p['atr_len']}, 1);
   double sma150 = CalcSMA({p['sma_len']}, 1);
   if(g_kcState == 0.0)
   {{
      if(c1 > e20 + {p['kc_mult']} * a20 && c1 > sma150)
      {{
         g_kcState = 1.0;
         g_kcTrail = c1 - 3.2 * a20;
      }}
   }}
   else
   {{
      g_kcTrail = MathMax(g_kcTrail, c1 - 3.5 * a20);
      if(c1 < g_kcTrail || c1 < e20 - {p['mid_exit_mult']} * a20)
         g_kcState = 0.0;
   }}
   return g_kcState;
}}"""

    if strat_id == "kama_yz_trend":
        return f"""
double g_kamaState = 0.0;

void CalcKAMAAndER(int erLen, int shift, double &kamaOut, double &erOut)
{{
   int start = shift + erLen + 40;
   int barsAvail = Bars(_Symbol, PERIOD_D1);
   if(start >= barsAvail - 2) start = barsAvail - 3;
   double k = iClose(_Symbol, PERIOD_D1, start);
   double fsc = 2.0 / 3.0;
   double ssc = 2.0 / 31.0;
   double erVal = 0.0;
   for(int idx = start - 1; idx >= shift; idx--)
   {{
      double ch = MathAbs(iClose(_Symbol, PERIOD_D1, idx) - iClose(_Symbol, PERIOD_D1, idx + erLen));
      double vol = 0.0;
      for(int j = 0; j < erLen; j++)
         vol += MathAbs(iClose(_Symbol, PERIOD_D1, idx + j) - iClose(_Symbol, PERIOD_D1, idx + j + 1));
      erVal = (vol > 1e-9) ? MathMin(1.0, ch / vol) : 0.0;
      double sc = MathPow(erVal * (fsc - ssc) + ssc, 2.0);
      k = k + sc * (iClose(_Symbol, PERIOD_D1, idx) - k);
   }}
   kamaOut = k;
   erOut = erVal;
}}

double GetTargetSignal()
{{
   double c1 = iClose(_Symbol, PERIOD_D1, 1);
   double kama1 = 0.0, er1 = 0.0;
   CalcKAMAAndER({p['er_len']}, 1, kama1, er1);
   double sma200 = CalcSMA({p['sma_len']}, 1);
   if(g_kamaState == 0.0)
   {{
      if(c1 > kama1 && c1 > sma200 && er1 > {p['er_long']}) g_kamaState = 1.0;
      else if(InpAllowShort && c1 < kama1 && c1 < sma200 && er1 > {p['er_short']}) g_kamaState = -0.70;
   }}
   else if(g_kamaState > 0.0 && c1 < kama1) g_kamaState = 0.0;
   else if(g_kamaState < 0.0 && c1 > kama1) g_kamaState = 0.0;
   return g_kamaState;
}}"""

    if strat_id == "ehlers_ss_btc":
        return f"""
double CalcSuperSmoother(int period, int shift)
{{
   double a1 = MathExp(-1.414 * M_PI / (double)period);
   double b1 = 2.0 * a1 * MathCos(1.414 * M_PI / (double)period);
   double c2 = b1;
   double c3 = -a1 * a1;
   double c1 = 1.0 - c2 - c3;
   int start = shift + period * 4;
   int barsAvail = Bars(_Symbol, PERIOD_D1);
   if(start >= barsAvail - 3) start = barsAvail - 4;
   double s2 = iClose(_Symbol, PERIOD_D1, start);
   double s1 = iClose(_Symbol, PERIOD_D1, start - 1);
   double cur = s1;
   for(int idx = start - 2; idx >= shift; idx--)
   {{
      double x0 = iClose(_Symbol, PERIOD_D1, idx);
      double x1 = iClose(_Symbol, PERIOD_D1, idx + 1);
      cur = c1 * 0.5 * (x0 + x1) + c2 * s1 + c3 * s2;
      s2 = s1;
      s1 = cur;
   }}
   return cur;
}}

double GetTargetSignal()
{{
   double c1 = iClose(_Symbol, PERIOD_D1, 1);
   double sf = CalcSuperSmoother({p['ss_fast']}, 1);
   double ss = CalcSuperSmoother({p['ss_slow']}, 1);
   double cOld = iClose(_Symbol, PERIOD_D1, 1 + {p['roc_len']});
   double roc = (cOld > 0.0) ? (c1 / cOld - 1.0) : 0.0;
   if(sf > ss && c1 > sf && roc > 0.0) return 1.0;
   if(InpAllowShort && sf < ss && c1 < sf && roc < 0.0) return -0.65;
   return 0.0;
}}"""

    if strat_id == "bk_yz_tsmom":
        return """
double CalcTStat(int win, int shift)
{
   double sum = 0.0, sum2 = 0.0;
   for(int i = 0; i < win; i++)
   {
      double c0 = iClose(_Symbol, PERIOD_D1, shift + i);
      double c1 = iClose(_Symbol, PERIOD_D1, shift + i + 1);
      double r = (c1 > 0.0) ? (c0 / c1 - 1.0) : 0.0;
      sum += r;
      sum2 += r * r;
   }
   double m = sum / (double)win;
   double var = (win > 1) ? MathMax(0.0, (sum2 - win * m * m) / (double)(win - 1)) : 0.0;
   double sd = MathSqrt(var);
   return (sd > 1e-9) ? (m / sd) * MathSqrt((double)win) : 0.0;
}

double GetTargetSignal()
{
   double t = 0.25 * (CalcTStat(21, 1) + CalcTStat(63, 1) + CalcTStat(126, 1) + CalcTStat(252, 1));
   double sig = MathMax(-1.0, MathMin(1.0, t / 1.5));
   if(!InpAllowShort && sig < 0.0) sig = 0.0;
   return sig;
}"""

    if strat_id == "ibs_crsi2_ustec":
        return f"""
double g_ibsState = 0.0;

double GetTargetSignal()
{{
   double c1 = iClose(_Symbol, PERIOD_D1, 1);
   double h1 = iHigh(_Symbol, PERIOD_D1, 1);
   double l1 = iLow(_Symbol, PERIOD_D1, 1);
   double h2 = iHigh(_Symbol, PERIOD_D1, 2);
   double ibs = (h1 > l1) ? (c1 - l1) / (h1 - l1) : 0.5;
   double crsi = 0.5 * (GetRSI(2, 1) + GetRSI(2, 2));
   double sma200 = CalcSMA({p['sma_len']}, 1);
   if(g_ibsState == 0.0)
   {{
      if(c1 > sma200 && (ibs < {p['ibs_lo']} || crsi < {p['crsi_lo']}))
         g_ibsState = 1.0;
   }}
   else
   {{
      if(c1 > h2 || ibs > {p['ibs_hi']})
         g_ibsState = 0.0;
   }}
   return g_ibsState;
}}"""

    if strat_id == "xau_dual_tom_hyb":
        return f"""
double GetTargetSignal()
{{
   double c1 = iClose(_Symbol, PERIOD_D1, 1);
   double h1 = iHigh(_Symbol, PERIOD_D1, 1);
   double l1 = iLow(_Symbol, PERIOD_D1, 1);
   double sma200 = CalcSMA({p['sma_len']}, 1);
   double c63 = iClose(_Symbol, PERIOD_D1, 1 + {p['roc_fast']});
   double c189 = iClose(_Symbol, PERIOD_D1, 1 + {p['roc_slow']});
   double roc63 = (c63 > 0.0) ? (c1 / c63 - 1.0) : 0.0;
   double roc189 = (c189 > 0.0) ? (c1 / c189 - 1.0) : 0.0;
   double ibs = (h1 > l1) ? (c1 - l1) / (h1 - l1) : 0.5;
   MqlDateTime dt;
   TimeToStruct(iTime(_Symbol, PERIOD_D1, 1), dt);
   if(c1 > sma200 && (roc63 > 0.0 || roc189 > 0.0))
   {{
      double w = 0.85;
      if(roc63 > 0.0 && roc189 > 0.0) w = 1.15;
      if(ibs < {p['ibs_lo']}) w = 1.30;
      if(dt.day >= 27 || dt.day <= 4) w = 1.40;
      return w;
   }}
   return 0.0;
}}"""

    if strat_id == "dual_er_switcher":
        return f"""
void CalcKAMAAndER(int erLen, int shift, double &kamaOut, double &erOut)
{{
   int start = shift + erLen + 40;
   int barsAvail = Bars(_Symbol, PERIOD_D1);
   if(start >= barsAvail - 2) start = barsAvail - 3;
   double k = iClose(_Symbol, PERIOD_D1, start);
   double fsc = 2.0 / 3.0;
   double ssc = 2.0 / 31.0;
   double erVal = 0.0;
   for(int idx = start - 1; idx >= shift; idx--)
   {{
      double ch = MathAbs(iClose(_Symbol, PERIOD_D1, idx) - iClose(_Symbol, PERIOD_D1, idx + erLen));
      double vol = 0.0;
      for(int j = 0; j < erLen; j++)
         vol += MathAbs(iClose(_Symbol, PERIOD_D1, idx + j) - iClose(_Symbol, PERIOD_D1, idx + j + 1));
      erVal = (vol > 1e-9) ? MathMin(1.0, ch / vol) : 0.0;
      double sc = MathPow(erVal * (fsc - ssc) + ssc, 2.0);
      k = k + sc * (iClose(_Symbol, PERIOD_D1, idx) - k);
   }}
   kamaOut = k;
   erOut = erVal;
}}

double GetTargetSignal()
{{
   double c1 = iClose(_Symbol, PERIOD_D1, 1);
   double h1 = iHigh(_Symbol, PERIOD_D1, 1);
   double l1 = iLow(_Symbol, PERIOD_D1, 1);
   double ibs = (h1 > l1) ? (c1 - l1) / (h1 - l1) : 0.5;
   double r2 = GetRSI(2, 1);
   double kama1 = 0.0, er1 = 0.0;
   CalcKAMAAndER({p['er_len']}, 1, kama1, er1);
   double sma200 = CalcSMA({p['sma_len']}, 1);
   if(c1 > sma200)
   {{
      if(er1 >= {p['er_split']} && c1 > kama1) return 1.0;
      if(er1 < {p['er_split']})
      {{
         if(ibs < {p['ibs_lo']} || r2 < {p['rsi_lo']}) return 1.20;
         if(c1 > kama1) return 0.55;
      }}
   }}
   return 0.0;
}}"""

    if strat_id == "av_hma_squeeze_ls":
        return f"""
double CalcWMA(int period, int shift)
{{
   double sum = 0.0, wsum = 0.0;
   for(int i = 0; i < period; i++)
   {{
      double c = iClose(_Symbol, PERIOD_D1, shift + i);
      double w = (double)(period - i);
      sum += c * w;
      wsum += w;
   }}
   return (wsum > 0.0) ? sum / wsum : iClose(_Symbol, PERIOD_D1, shift);
}}

double CalcHMA(int period, int shift)
{{
   int half = MathMax(2, period / 2);
   int sq   = MathMax(2, (int)MathRound(MathSqrt((double)period)));
   double sum = 0.0, wsum = 0.0;
   for(int i = 0; i < sq; i++)
   {{
      double raw = 2.0 * CalcWMA(half, shift + i) - CalcWMA(period, shift + i);
      double w = (double)(sq - i);
      sum += raw * w;
      wsum += w;
   }}
   return (wsum > 0.0) ? sum / wsum : iClose(_Symbol, PERIOD_D1, shift);
}}

double GetTargetSignal()
{{
   double c1 = iClose(_Symbol, PERIOD_D1, 1);
   double hm34_1 = CalcHMA({p['hma_fast']}, 1);
   double hm34_2 = CalcHMA({p['hma_fast']}, 2);
   double hm89_1 = CalcHMA({p['hma_slow']}, 1);
   double s150 = CalcSMA({p['sma_mid']}, 1);
   double s200 = CalcSMA({p['sma_long']}, 1);
   double yz10 = CalcAnnualVol(10, 1);
   double yz60 = MathMax(CalcAnnualVol(60, 1), 0.05);
   double sq = yz10 / yz60;
   double boost = (sq < 0.85) ? 1.35 : ((sq > 1.65) ? 0.75 : 1.0);
   if(hm34_1 > hm34_2 && hm34_1 > hm89_1 && c1 > s150) return 1.15 * boost;
   if(InpAllowShort && hm34_1 < hm34_2 && hm34_1 < hm89_1 && c1 < s150) return -0.95 * boost;
   if(hm34_1 > hm34_2 && c1 > s200) return 0.65;
   return 0.0;
}}"""

    if strat_id == "av_asym_brk_ls":
        return f"""
int    g_asymState = 0;
double g_asymTrail = 0.0;

double GetTargetSignal()
{{
   double c1 = iClose(_Symbol, PERIOD_D1, 1);
   double e15 = CalcEMA(15, 1);
   double e50 = CalcEMA(50, 1);
   double s200 = CalcSMA(200, 1);
   double a14 = GetATR(14, 1);
   double hi20 = CalcHighestHigh({p['hi_fast']}, 2);
   double hi55 = CalcHighestHigh({p['hi_slow']}, 2);
   double lo15 = CalcLowestLow({p['lo_fast']}, 2);
   double lo40 = CalcLowestLow({p['lo_slow']}, 2);
   double c21 = iClose(_Symbol, PERIOD_D1, 22);
   double c63 = iClose(_Symbol, PERIOD_D1, 64);
   double roc21 = (c21 > 0.0) ? (c1 / c21 - 1.0) : 0.0;
   double roc63 = (c63 > 0.0) ? (c1 / c63 - 1.0) : 0.0;
   double yz10 = CalcAnnualVol(10, 1);
   double yz20 = CalcAnnualVol(20, 1);

   if(g_asymState == 0)
   {{
      if(c1 > hi20 && c1 > e50) {{ g_asymState = 1; g_asymTrail = c1 - 3.2 * a14; }}
      else if(InpAllowShort && c1 < lo15 && c1 < e50 && roc21 < 0.0 && yz10 >= yz20 * 0.9) {{ g_asymState = -1; g_asymTrail = c1 + 2.5 * a14; }}
   }}
   else if(g_asymState == 1)
   {{
      g_asymTrail = MathMax(g_asymTrail, c1 - 3.2 * a14);
      if(c1 < g_asymTrail)
      {{
         if(InpAllowShort && c1 < lo15 && c1 < e50 && roc21 < 0.0) {{ g_asymState = -1; g_asymTrail = c1 + 2.5 * a14; }}
         else g_asymState = 0;
      }}
   }}
   else
   {{
      g_asymTrail = MathMin(g_asymTrail, c1 + 2.5 * a14);
      if(c1 > g_asymTrail || c1 > e15)
      {{
         if(c1 > hi20 && c1 > e50) {{ g_asymState = 1; g_asymTrail = c1 - 3.2 * a14; }}
         else g_asymState = 0;
      }}
   }}
   if(g_asymState == 1)
   {{
      if(c1 > hi55 && roc63 > 0.0) return 1.45;
      return (c1 > s200) ? 1.15 : 0.75;
   }}
   if(g_asymState == -1 && InpAllowShort)
      return (c1 < lo40 && c1 < s200) ? -1.25 : -0.85;
   return 0.0;
}}"""

    if strat_id == "av_vel_accel_ls":
        return f"""
double GetTargetSignal()
{{
   double c1 = iClose(_Symbol, PERIOD_D1, 1);
   double e12_1 = CalcEMA({p['ema_fast']}, 1);
   double e36_1 = CalcEMA({p['ema_slow']}, 1);
   double a20_1 = MathMax(GetATR({p['atr_len']}, 1), 1e-6);
   double z1 = (e12_1 - e36_1) / a20_1;
   double e12_6 = CalcEMA({p['ema_fast']}, 1 + {p['acc_lag']});
   double e36_6 = CalcEMA({p['ema_slow']}, 1 + {p['acc_lag']});
   double a20_6 = MathMax(GetATR({p['atr_len']}, 1 + {p['acc_lag']}), 1e-6);
   double z6 = (e12_6 - e36_6) / a20_6;
   double acc = z1 - z6;
   double s100 = CalcSMA({p['sma_len']}, 1);
   if(z1 > 0.20)
      return (acc > 0.0 && c1 > s100) ? 1.45 : 0.85;
   if(InpAllowShort && z1 < -0.25 && c1 < s100)
   {{
      if(acc < 0.0) return -1.15;
      if(z1 < -1.0) return -0.55;
   }}
   return 0.0;
}}"""

    if strat_id == "av_nasdaq_convex_ls":
        return f"""
double GetTargetSignal()
{{
   double c1 = iClose(_Symbol, PERIOD_D1, 1);
   double h1 = iHigh(_Symbol, PERIOD_D1, 1);
   double l1 = iLow(_Symbol, PERIOD_D1, 1);
   double s200 = CalcSMA({p['sma_len']}, 1);
   double e10 = CalcEMA({p['ema_fast']}, 1);
   double e20 = CalcEMA({p['ema_mid']}, 1);
   double e30 = CalcEMA({p['ema_slow']}, 1);
   double ibs = (h1 > l1) ? (c1 - l1) / (h1 - l1) : 0.5;
   double r2_1 = GetRSI(2, 1);
   double crsi = 0.5 * (r2_1 + GetRSI(2, 2));
   double c21 = iClose(_Symbol, PERIOD_D1, 1 + {p['roc_len']});
   double roc21 = (c21 > 0.0) ? (c1 / c21 - 1.0) : 0.0;
   double yz10 = CalcAnnualVol(10, 1);
   double yz60 = CalcAnnualVol(60, 1);
   if(c1 > s200)
   {{
      double w = 0.90;
      if(yz10 < yz60) w = 1.15;
      if(ibs < 0.25 || crsi < 22.0) w = 1.45;
      return w;
   }}
   if(InpAllowShort && e10 < e30 && roc21 < 0.0 && ibs > 0.25 && r2_1 > 15.0)
      return (ibs > 0.72 || r2_1 > 80.0) ? -1.15 : -0.85;
   if(c1 > e20 && ibs < 0.20) return 0.50;
   return 0.0;
}}"""

    if strat_id == "av_gold_super_ls":
        return f"""
int CalcSuperTrendDir(int atrLen, double mult, int shift)
{{
   int start = shift + 200;
   int barsAvail = Bars(_Symbol, PERIOD_D1);
   if(start >= barsAvail - 2) start = barsAvail - 3;
   double prevUb = 0.0, prevLb = 0.0;
   int dir = 1;
   for(int idx = start; idx >= shift; idx--)
   {{
      double hl2 = 0.5 * (iHigh(_Symbol, PERIOD_D1, idx) + iLow(_Symbol, PERIOD_D1, idx));
      double atr = GetATR(atrLen, idx);
      double ub = hl2 + mult * atr;
      double lb = hl2 - mult * atr;
      double pc = iClose(_Symbol, PERIOD_D1, idx + 1);
      if(idx < start)
      {{
         if(lb < prevLb && pc > prevLb) lb = prevLb;
         if(ub > prevUb && pc < prevUb) ub = prevUb;
         double c = iClose(_Symbol, PERIOD_D1, idx);
         if(dir == 1) dir = (c < lb) ? -1 : 1;
         else         dir = (c > ub) ?  1 : -1;
      }}
      prevUb = ub;
      prevLb = lb;
   }}
   return dir;
}}

double GetTargetSignal()
{{
   double c1 = iClose(_Symbol, PERIOD_D1, 1);
   double h1 = iHigh(_Symbol, PERIOD_D1, 1);
   double l1 = iLow(_Symbol, PERIOD_D1, 1);
   double s200 = CalcSMA({p['sma_len']}, 1);
   double e20 = CalcEMA(20, 1);
   double c63 = iClose(_Symbol, PERIOD_D1, 1 + {p['roc_fast']});
   double c189 = iClose(_Symbol, PERIOD_D1, 1 + {p['roc_slow']});
   double roc63 = (c63 > 0.0) ? (c1 / c63 - 1.0) : 0.0;
   double roc189 = (c189 > 0.0) ? (c1 / c189 - 1.0) : 0.0;
   double ibs = (h1 > l1) ? (c1 - l1) / (h1 - l1) : 0.5;
   double lo40 = CalcLowestLow({p['lo_len']}, 2);
   MqlDateTime dt;
   TimeToStruct(iTime(_Symbol, PERIOD_D1, 1), dt);
   if(c1 > s200 && (roc63 > 0.0 || roc189 > 0.0))
   {{
      double w = 0.90;
      if(roc63 > 0.0 && roc189 > 0.0) w = 1.20;
      if(ibs < 0.25) w = 1.35;
      if(dt.day >= 27 || dt.day <= 4) w = 1.45;
      return w;
   }}
   int stDir = CalcSuperTrendDir(10, 3.0, 1);
   if(InpAllowShort && c1 < s200 && stDir == -1 && roc63 < -0.04 && c1 < e20)
      return (c1 < lo40) ? -1.10 : -0.80;
   return 0.0;
}}"""

    if strat_id in ("mtf_xau_m30_brk_ls", "mtf_xau_h2_brk_ls", "mtf_xau_h4_brk_ls"):
        sw_val = -0.90 if strat_id == "mtf_xau_m30_brk_ls" else -0.95
        allow_flip = "false" if strat_id == "mtf_xau_m30_brk_ls" else "true"
        return f"""
int    g_mtfState = 0;
double g_mtfTrail = 0.0;

double GetTargetSignal()
{{
   double c1 = iClose(_Symbol, InpTimeframe, 1);
   double eg = CalcEMA({p['ema_gate']}, 1);
   double aa = GetATR({p['atr_len']}, 1);
   double hi = CalcHighestHigh({p['hi_len']}, 2);
   double lo = CalcLowestLow({p['lo_len']}, 2);
   bool flipOk = {allow_flip};

   if(g_mtfState == 0)
   {{
      if(c1 > hi && c1 > eg) {{ g_mtfState = 1; g_mtfTrail = c1 - {p['trail_l']} * aa; }}
      else if(InpAllowShort && c1 < lo && c1 < eg) {{ g_mtfState = -1; g_mtfTrail = c1 + {p['trail_s']} * aa; }}
   }}
   else if(g_mtfState == 1)
   {{
      g_mtfTrail = MathMax(g_mtfTrail, c1 - {p['trail_l']} * aa);
      if(c1 < g_mtfTrail)
      {{
         if(flipOk && InpAllowShort && c1 < lo && c1 < eg) {{ g_mtfState = -1; g_mtfTrail = c1 + {p['trail_s']} * aa; }}
         else g_mtfState = 0;
      }}
   }}
   else
   {{
      g_mtfTrail = MathMin(g_mtfTrail, c1 + {p['trail_s']} * aa);
      if(c1 > g_mtfTrail)
      {{
         if(flipOk && c1 > hi && c1 > eg) {{ g_mtfState = 1; g_mtfTrail = c1 - {p['trail_l']} * aa; }}
         else g_mtfState = 0;
      }}
   }}
   if(g_mtfState == 1) return 1.25;
   if(g_mtfState == -1 && InpAllowShort) return {sw_val};
   return 0.0;
}}"""

    if strat_id == "mtf_xau_h1_vel_ls":
        return f"""
double GetTargetSignal()
{{
   double c1 = iClose(_Symbol, InpTimeframe, 1);
   double ef1 = CalcEMA({p['ema_fast']}, 1);
   double es1 = CalcEMA({p['ema_slow']}, 1);
   double a20_1 = MathMax(GetATR({p['atr_len']}, 1), 1e-6);
   double z1 = (ef1 - es1) / a20_1;
   double efL = CalcEMA({p['ema_fast']}, 1 + {p['acc_lag']});
   double esL = CalcEMA({p['ema_slow']}, 1 + {p['acc_lag']});
   double a20_L = MathMax(GetATR({p['atr_len']}, 1 + {p['acc_lag']}), 1e-6);
   double zL = (efL - esL) / a20_L;
   double acc = z1 - zL;
   double sm = CalcSMA({p['sma_gate']}, 1);
   if(z1 > 0.35 && c1 > sm) return (acc > 0.0) ? 1.35 : 0.80;
   if(InpAllowShort && z1 < -0.35 && c1 < sm) return (acc < 0.0) ? -1.10 : -0.50;
   return 0.0;
}}"""

    if strat_id == "mtf_btc_h4_hull_ls":
        return f"""
double CalcWMA(int period, int shift)
{{
   double sum = 0.0, wsum = 0.0;
   for(int i = 0; i < period; i++)
   {{
      double c = iClose(_Symbol, InpTimeframe, shift + i);
      double w = (double)(period - i);
      sum += c * w;
      wsum += w;
   }}
   return (wsum > 0.0) ? sum / wsum : iClose(_Symbol, InpTimeframe, shift);
}}

double CalcHMA(int period, int shift)
{{
   int half = MathMax(2, period / 2);
   int sq   = MathMax(2, (int)MathRound(MathSqrt((double)period)));
   double sum = 0.0, wsum = 0.0;
   for(int i = 0; i < sq; i++)
   {{
      double raw = 2.0 * CalcWMA(half, shift + i) - CalcWMA(period, shift + i);
      double w = (double)(sq - i);
      sum += raw * w;
      wsum += w;
   }}
   return (wsum > 0.0) ? sum / wsum : iClose(_Symbol, InpTimeframe, shift);
}}

double GetTargetSignal()
{{
   double c1 = iClose(_Symbol, InpTimeframe, 1);
   double hF1 = CalcHMA({p['hma_fast']}, 1);
   double hF2 = CalcHMA({p['hma_fast']}, 2);
   double hS1 = CalcHMA({p['hma_slow']}, 1);
   double sm = CalcSMA({p['sma_gate']}, 1);
   double cOld = iClose(_Symbol, InpTimeframe, 1 + {p['roc_len']});
   double roc = (cOld > 0.0) ? (c1 / cOld - 1.0) : 0.0;
   if(hF1 > hF2 && hF1 > hS1 && c1 > sm) return (roc > 0.0) ? 1.35 : 0.90;
   if(InpAllowShort && hF1 < hF2 && hF1 < hS1 && c1 < sm) return -0.95;
   if(hF1 > hF2 && c1 > sm) return 0.65;
   return 0.0;
}}"""

    if strat_id == "mtf_btc_w1_hull_ls":
        return f"""
double CalcWMA(int period, int shift)
{{
   double sum = 0.0, wsum = 0.0;
   for(int i = 0; i < period; i++)
   {{
      double c = iClose(_Symbol, InpTimeframe, shift + i);
      double w = (double)(period - i);
      sum += c * w;
      wsum += w;
   }}
   return (wsum > 0.0) ? sum / wsum : iClose(_Symbol, InpTimeframe, shift);
}}

double CalcHMA(int period, int shift)
{{
   int half = MathMax(2, period / 2);
   int sq   = MathMax(2, (int)MathRound(MathSqrt((double)period)));
   double sum = 0.0, wsum = 0.0;
   for(int i = 0; i < sq; i++)
   {{
      double raw = 2.0 * CalcWMA(half, shift + i) - CalcWMA(period, shift + i);
      double w = (double)(sq - i);
      sum += raw * w;
      wsum += w;
   }}
   return (wsum > 0.0) ? sum / wsum : iClose(_Symbol, InpTimeframe, shift);
}}

double GetTargetSignal()
{{
   double c1 = iClose(_Symbol, InpTimeframe, 1);
   double hF1 = CalcHMA({p['hma_fast']}, 1);
   double hF2 = CalcHMA({p['hma_fast']}, 2);
   double hS1 = CalcHMA({p['hma_slow']}, 1);
   double sm = CalcSMA({p['sma_gate']}, 1);
   double vf = CalcAnnualVol({p['v_fast']}, 1);
   double vs = MathMax(CalcAnnualVol({p['v_slow']}, 1), 0.05);
   double sq = vf / vs;
   double boost = (sq < 0.85) ? 1.30 : ((sq > 1.65) ? 0.75 : 1.0);
   if(hF1 > hF2 && hF1 > hS1 && c1 > sm) return 1.15 * boost;
   if(InpAllowShort && hF1 < hF2 && hF1 < hS1 && c1 < sm) return -0.95 * boost;
   if(hF1 > hF2 && c1 > sm) return 0.60;
   return 0.0;
}}"""

    # -----------------------------------------------------------------------
    # 8 All-Regime Multi-Engine Suite Exact 1-to-1 MQL5 Signal Generators
    # -----------------------------------------------------------------------
    ar_helpers = """
double CalcCHOP(int period, int shift)
{
   double trSum = 0.0, hh = -1e18, ll = 1e18;
   for(int i = 0; i < period; i++)
   {
      int idx = shift + i;
      double h = iHigh(_Symbol, InpTimeframe, idx);
      double l = iLow(_Symbol, InpTimeframe, idx);
      double pc = iClose(_Symbol, InpTimeframe, idx + 1);
      trSum += MathMax(h - l, MathMax(MathAbs(h - pc), MathAbs(l - pc)));
      if(h > hh) hh = h;
      if(l < ll) ll = l;
   }
   double rng = hh - ll;
   if(rng <= 1e-12 || trSum <= 0.0 || period <= 1) return 50.0;
   double val = 100.0 * MathLog10(MathMax(trSum / rng, 1.0)) / MathLog10((double)period);
   return MathMax(0.0, MathMin(100.0, val));
}

double CalcER(int period, int shift)
{
   double ch = MathAbs(iClose(_Symbol, InpTimeframe, shift) - iClose(_Symbol, InpTimeframe, shift + period));
   double vol = 0.0;
   for(int i = 0; i < period; i++)
      vol += MathAbs(iClose(_Symbol, InpTimeframe, shift + i) - iClose(_Symbol, InpTimeframe, shift + i + 1));
   return (vol > 1e-12) ? MathMin(1.0, ch / vol) : 0.0;
}

double CalcParkinsonRV(int win, int shift)
{
   double acc = 0.0;
   for(int i = 0; i < win; i++)
   {
      double h = iHigh(_Symbol, InpTimeframe, shift + i);
      double l = iLow(_Symbol, InpTimeframe, shift + i);
      if(h > l && l > 0.0) { double r = MathLog(h / l); acc += r * r; }
   }
   double k = 1.0 / (4.0 * (double)win * MathLog(2.0));
   return MathSqrt(MathMax(acc * k, 1e-12));
}

double CalcRSI_Wilder(int period, int shift)
{
   int start = shift + period * 6;
   int barsAvail = Bars(_Symbol, InpTimeframe);
   if(start >= barsAvail - 2) start = barsAvail - 3;
   double alpha = 1.0 / (double)period;
   double upE = 0.0, dnE = 0.0;
   for(int idx = start; idx >= shift; idx--)
   {
      double d = iClose(_Symbol, InpTimeframe, idx) - iClose(_Symbol, InpTimeframe, idx + 1);
      double up = (d > 0.0) ? d : 0.0;
      double dn = (d < 0.0) ? -d : 0.0;
      if(idx == start) { upE = up; dnE = dn; }
      else { upE = alpha * up + (1.0 - alpha) * upE; dnE = alpha * dn + (1.0 - alpha) * dnE; }
   }
   if(dnE < 1e-12) return (upE > 0.0) ? 100.0 : 50.0;
   return 100.0 - 100.0 / (1.0 + upE / dnE);
}

void CalcADX_Full(int period, int shift, double &adxOut, double &pdiOut, double &ndiOut)
{
   int start = shift + period * 6;
   int barsAvail = Bars(_Symbol, InpTimeframe);
   if(start >= barsAvail - 2) start = barsAvail - 3;
   double alpha = 1.0 / (double)period;
   double ps = 0.0, ns = 0.0, trs = 0.0, adx = 0.0;
   double pdi = 0.0, ndi = 0.0;
   for(int idx = start; idx >= shift; idx--)
   {
      double h0 = iHigh(_Symbol, InpTimeframe, idx), h1 = iHigh(_Symbol, InpTimeframe, idx + 1);
      double l0 = iLow(_Symbol, InpTimeframe, idx),  l1 = iLow(_Symbol, InpTimeframe, idx + 1);
      double c1 = iClose(_Symbol, InpTimeframe, idx + 1);
      double up = h0 - h1, dn = l1 - l0;
      double pdm = (up > dn && up > 0.0) ? up : 0.0;
      double ndm = (dn > up && dn > 0.0) ? dn : 0.0;
      double tr  = MathMax(h0 - l0, MathMax(MathAbs(h0 - c1), MathAbs(l0 - c1)));
      if(idx == start) { ps = pdm; ns = ndm; trs = tr; }
      else { ps = alpha * pdm + (1.0 - alpha) * ps; ns = alpha * ndm + (1.0 - alpha) * ns; trs = alpha * tr + (1.0 - alpha) * trs; }
      double av = MathMax(trs, 1e-12);
      pdi = 100.0 * ps / av;
      ndi = 100.0 * ns / av;
      double dx = (pdi + ndi > 1e-12) ? (100.0 * MathAbs(pdi - ndi) / (pdi + ndi)) : 0.0;
      adx = (idx == start) ? dx : (alpha * dx + (1.0 - alpha) * adx);
   }
   adxOut = adx; pdiOut = pdi; ndiOut = ndi;
}

void CalcBB_Bands(int period, double mult, int shift, double &midOut, double &upOut, double &loOut)
{
   double s1 = 0.0, s2 = 0.0;
   for(int i = 0; i < period; i++) { double c = iClose(_Symbol, InpTimeframe, shift + i); s1 += c; s2 += c * c; }
   double m = s1 / (double)period;
   double sd = MathSqrt(MathMax(0.0, s2 / (double)period - m * m));
   midOut = m; upOut = m + mult * sd; loOut = m - mult * sd;
}
"""

    if strat_id == "ar_trap_fade_btc_h4":
        return ar_helpers + """
int    g_arState = 0;
double g_arTrail = 0.0;

double GetTargetSignal()
{
   double c1 = iClose(_Symbol, InpTimeframe, 1), o1 = iOpen(_Symbol, InpTimeframe, 1);
   double h1 = iHigh(_Symbol, InpTimeframe, 1),  l1 = iLow(_Symbol, InpTimeframe, 1);
   double h2 = iHigh(_Symbol, InpTimeframe, 2),  l2 = iLow(_Symbol, InpTimeframe, 2);
   double h3 = iHigh(_Symbol, InpTimeframe, 3),  l3 = iLow(_Symbol, InpTimeframe, 3);
   double a14 = GetATR(14, 1);
   double e200 = CalcEMA(200, 1);
   double er20 = CalcER(20, 1);
   double chop14 = CalcCHOP(14, 1);
   double hh = CalcHighestHigh(25, 3);
   double ll = CalcLowestLow(25, 3);
   double mid = 0.5 * (hh + ll);

   if(g_arState == 0)
   {
      if((h1 - l1) <= 2.2 * a14 && er20 <= 0.40 && chop14 >= 46.0)
      {
         if((l2 < ll || l3 < ll) && c1 > ll && c1 > o1 && (mid - c1) >= 0.8 * a14 && c1 > e200)
         { g_arState = 1; g_arTrail = c1 - 3.5 * a14; }
         else if(InpAllowShort && (h2 > hh || h3 > hh) && c1 < hh && c1 < o1 && (c1 - mid) >= 0.8 * a14 && c1 < e200)
         { g_arState = -1; g_arTrail = c1 + 3.0 * a14; }
      }
   }
   else if(g_arState == 1)
   {
      g_arTrail = MathMax(g_arTrail, c1 - 3.5 * a14);
      if(c1 < g_arTrail || c1 < e200) g_arState = 0;
   }
   else
   {
      g_arTrail = MathMin(g_arTrail, c1 + 3.0 * a14);
      if(c1 > g_arTrail || c1 > e200) g_arState = 0;
   }
   if(g_arState == 1) return 1.25;
   if(g_arState == -1 && InpAllowShort) return -0.95;
   return 0.0;
}"""

    if strat_id == "ar_crash_crisis_btc_h4":
        return ar_helpers + """
int    g_arState = 0;
double g_arTrail = 0.0;
int    g_barsSinceWash = 999;

double GetTargetSignal()
{
   double c1 = iClose(_Symbol, InpTimeframe, 1), o1 = iOpen(_Symbol, InpTimeframe, 1);
   double h1 = iHigh(_Symbol, InpTimeframe, 1),  h2 = iHigh(_Symbol, InpTimeframe, 2), h3 = iHigh(_Symbol, InpTimeframe, 3);
   double a5 = GetATR(5, 1), a14 = GetATR(14, 1), a20 = MathMax(GetATR(20, 1), 1e-9);
   double e50 = CalcEMA(50, 1), e400 = CalcEMA(400, 1);
   double r4 = CalcRSI_Wilder(4, 1);
   double vtr = a5 / a20;
   double drop3 = (MathMax(h1, MathMax(h2, h3)) - c1) / MathMax(a14, 1e-9);
   double lo18 = CalcLowestLow(18, 2);
   double z50 = (c1 - e50) / a20;

   g_barsSinceWash++;
   if(z50 <= -2.2 && r4 <= 22.0) g_barsSinceWash = 0;

   if(g_arState == 0)
   {
      if(InpAllowShort && vtr >= 1.30 && drop3 >= 2.6 && c1 < lo18 && c1 < o1)
      { g_arState = -1; g_arTrail = c1 + 2.8 * a14; }
      else if(g_barsSinceWash <= 6 && c1 > o1 && c1 > h2 && c1 > e400 * 0.85)
      { g_arState = 1; g_arTrail = c1 - 5.0 * a14; }
   }
   else if(g_arState == -1)
   {
      g_arTrail = MathMin(g_arTrail, c1 + 2.8 * a14);
      if(c1 > g_arTrail) g_arState = 0;
   }
   else
   {
      g_arTrail = MathMax(g_arTrail, c1 - 5.0 * a14);
      if(c1 < g_arTrail) g_arState = 0;
   }
   if(g_arState == 1) return 1.25;
   if(g_arState == -1 && InpAllowShort) return -1.05;
   return 0.0;
}"""

    if strat_id == "ar_keltner_chop_xau_h2":
        return ar_helpers + """
int    g_arState = 0;
double g_arTrail = 0.0;

double GetTargetSignal()
{
   double c1 = iClose(_Symbol, InpTimeframe, 1), o1 = iOpen(_Symbol, InpTimeframe, 1);
   double h2 = iHigh(_Symbol, InpTimeframe, 2),  l2 = iLow(_Symbol, InpTimeframe, 2);
   double a20 = GetATR(20, 1), a20_p = GetATR(20, 2);
   double e48 = CalcEMA(48, 1), e48_p = CalcEMA(48, 2);
   double e360 = CalcEMA(360, 1);
   double chop20 = CalcCHOP(20, 1);
   double adx14 = 0.0, pdi = 0.0, ndi = 0.0;
   CalcADX_Full(14, 1, adx14, pdi, ndi);

   double kcU = e48 + 1.6 * a20, kcL = e48 - 1.6 * a20;
   double kcU1 = e48_p + 1.6 * a20_p, kcL1 = e48_p - 1.6 * a20_p;

   if(g_arState == 0)
   {
      if(chop20 >= 46.0 && adx14 <= 30.0)
      {
         if(l2 < kcL1 && c1 > kcL && c1 > o1 && c1 > e360)
         { g_arState = 1; g_arTrail = c1 - 4.5 * a20; }
         else if(InpAllowShort && h2 > kcU1 && c1 < kcU && c1 < o1 && c1 < e360)
         { g_arState = -1; g_arTrail = c1 + 3.2 * a20; }
      }
   }
   else if(g_arState == 1)
   {
      g_arTrail = MathMax(g_arTrail, c1 - 4.5 * a20);
      if(c1 < g_arTrail) g_arState = 0;
   }
   else
   {
      g_arTrail = MathMin(g_arTrail, c1 + 3.2 * a20);
      if(c1 > g_arTrail) g_arState = 0;
   }
   if(g_arState == 1) return 1.25;
   if(g_arState == -1 && InpAllowShort) return -0.95;
   return 0.0;
}"""

    if strat_id == "ar_session_raid_xau_h1":
        return """
bool IsUK_DST(datetime utcTime)
{
   MqlDateTime dt; TimeToStruct(utcTime, dt);
   if(dt.mon < 3 || dt.mon > 10) return false;
   if(dt.mon > 3 && dt.mon < 10) return true;
   MqlDateTime last; last.year = dt.year; last.mon = dt.mon; last.day = 31; last.hour = 0; last.min = 0; last.sec = 0;
   TimeToStruct(StructToTime(last), last);
   int lastSun = 31 - last.day_of_week;
   if(dt.mon == 3) return (dt.day > lastSun) || (dt.day == lastSun && dt.hour >= 1);
   return (dt.day < lastSun) || (dt.day == lastSun && dt.hour < 1);
}

bool IsUS_DST(datetime utcTime)
{
   MqlDateTime dt; TimeToStruct(utcTime, dt);
   if(dt.mon < 3 || dt.mon > 11) return false;
   if(dt.mon > 3 && dt.mon < 11) return true;
   MqlDateTime fst; fst.year = dt.year; fst.mon = dt.mon; fst.day = 1; fst.hour = 0; fst.min = 0; fst.sec = 0;
   TimeToStruct(StructToTime(fst), fst);
   int firstSun = 1 + ((7 - fst.day_of_week) % 7);
   if(dt.mon == 3) { int secSun = firstSun + 7; return (dt.day > secSun) || (dt.day == secSun && dt.hour >= 7); }
   return (dt.day < firstSun) || (dt.day == firstSun && dt.hour < 6);
}

int    g_arState = 0;
double g_arTrail = 0.0;
double g_asianHi = 0.0, g_asianLo = 1e18;
int    g_sessDay = -1;
bool   g_sessTraded = false;

double GetTargetSignal()
{
   datetime t1 = iTime(_Symbol, InpTimeframe, 1);
   MqlDateTime dt; TimeToStruct(t1, dt);
   int dKey = dt.year * 1000 + dt.day_of_year;
   double c1 = iClose(_Symbol, InpTimeframe, 1), o1 = iOpen(_Symbol, InpTimeframe, 1);
   double h1 = iHigh(_Symbol, InpTimeframe, 1),  l1 = iLow(_Symbol, InpTimeframe, 1);
   double h2 = iHigh(_Symbol, InpTimeframe, 2),  l2 = iLow(_Symbol, InpTimeframe, 2);
   double a24 = GetATR(24, 1);
   double e240 = CalcEMA(240, 1);
   int lonH = IsUK_DST(t1) ? 7 : 8;
   int nyH  = IsUS_DST(t1) ? 13 : 14;

   if(dKey != g_sessDay) { g_sessDay = dKey; g_asianHi = 0.0; g_asianLo = 1e18; g_sessTraded = false; }
   if(dt.hour < lonH) { if(h1 > g_asianHi) g_asianHi = h1; if(l1 < g_asianLo) g_asianLo = l1; }

   if(g_arState == 0 && !g_sessTraded && g_asianHi > g_asianLo && g_asianLo < 1e17)
   {
      double box = g_asianHi - g_asianLo;
      if(dt.hour >= lonH && dt.hour <= nyH + 2 && box <= 2.5 * a24)
      {
         if((c1 > g_asianHi || (l2 < g_asianLo && c1 > g_asianLo && c1 > o1)) && c1 > e240)
         { g_arState = 1; g_sessTraded = true; g_arTrail = c1 - 4.0 * a24; }
         else if(InpAllowShort && (c1 < g_asianLo || (h2 > g_asianHi && c1 < g_asianHi && c1 < o1)) && c1 < e240)
         { g_arState = -1; g_sessTraded = true; g_arTrail = c1 + 3.2 * a24; }
      }
   }
   else if(g_arState == 1)
   {
      g_arTrail = MathMax(g_arTrail, c1 - 4.0 * a24);
      if(c1 < g_arTrail) g_arState = 0;
   }
   else if(g_arState == -1)
   {
      g_arTrail = MathMin(g_arTrail, c1 + 3.2 * a24);
      if(c1 > g_arTrail) g_arState = 0;
   }
   if(g_arState == 1) return 1.25;
   if(g_arState == -1 && InpAllowShort) return -0.95;
   return 0.0;
}"""

    if strat_id == "ar_grind_rsi2_xau_h1":
        return ar_helpers + """
int    g_arState = 0;
double g_arTrail = 0.0;

double GetTargetSignal()
{
   double c1 = iClose(_Symbol, InpTimeframe, 1), h1 = iHigh(_Symbol, InpTimeframe, 1), l1 = iLow(_Symbol, InpTimeframe, 1);
   double a14 = GetATR(14, 1), a48 = MathMax(GetATR(48, 1), 1e-9);
   double e24 = CalcEMA(24, 1), e72 = CalcEMA(72, 1), e240 = CalcEMA(240, 1);
   double crsi2 = 0.5 * (GetRSI(2, 1) + GetRSI(2, 2));
   double ibs = (h1 > l1) ? (c1 - l1) / (h1 - l1) : 0.5;
   double adx14 = 0.0, pdi = 0.0, ndi = 0.0;
   CalcADX_Full(14, 1, adx14, pdi, ndi);

   bool calmVol = (a14 <= 1.25 * a48);
   bool bullRib = (e24 > e72 && e72 > e240 && c1 > e240 && adx14 >= 14.0 && adx14 <= 40.0);
   bool bearRib = (e24 < e72 && e72 < e240 && c1 < e240 && adx14 >= 16.0 && adx14 <= 40.0);

   if(g_arState == 0)
   {
      if(calmVol && bullRib && c1 < e24 && (crsi2 <= 20.0 || ibs <= 0.20))
      { g_arState = 1; g_arTrail = c1 - 4.5 * a14; }
      else if(InpAllowShort && calmVol && bearRib && c1 > e24 && (crsi2 >= 82.0 || ibs >= 0.82))
      { g_arState = -1; g_arTrail = c1 + 3.5 * a14; }
   }
   else if(g_arState == 1)
   {
      g_arTrail = MathMax(g_arTrail, c1 - 4.5 * a14);
      if(c1 < g_arTrail) g_arState = 0;
   }
   else
   {
      g_arTrail = MathMin(g_arTrail, c1 + 3.5 * a14);
      if(c1 > g_arTrail) g_arState = 0;
   }
   if(g_arState == 1) return 1.25;
   if(g_arState == -1 && InpAllowShort) return -0.90;
   return 0.0;
}"""

    if strat_id == "ar_vol_panic_xau_h4":
        return ar_helpers + """
int    g_arState = 0;
double g_arTrail = 0.0;
int    g_sqzCd   = 0;

double GetTargetSignal()
{
   double c1 = iClose(_Symbol, InpTimeframe, 1), o1 = iOpen(_Symbol, InpTimeframe, 1);
   double l1 = iLow(_Symbol, InpTimeframe, 1), l2 = iLow(_Symbol, InpTimeframe, 2), l3 = iLow(_Symbol, InpTimeframe, 3);
   double a14 = MathMax(GetATR(14, 1), 1e-9), a20 = GetATR(20, 1);
   double e48 = CalcEMA(48, 1), e300 = CalcEMA(300, 1);
   double rvRat = CalcParkinsonRV(10, 1) / MathMax(CalcParkinsonRV(40, 1), 1e-9);
   double chop14 = CalcCHOP(14, 1);
   double r14 = CalcRSI_Wilder(14, 1);

   double pump3 = (c1 - MathMin(l1, MathMin(l2, l3))) / a14;
   if(pump3 >= 3.2 && (c1 - o1) >= 0.9 * a14) { g_sqzCd = 6; if(g_arState == -1) g_arState = 0; }
   if(g_sqzCd > 0) g_sqzCd--;

   double kcHi = e48 + 1.5 * a20, kcLo = e48 - 2.0 * a20;
   if(g_arState == 0)
   {
      if(InpAllowShort && g_sqzCd == 0 && rvRat >= 1.25 && chop14 <= 50.0 && c1 < kcLo && c1 < e300 && c1 < e48)
      { g_arState = -1; g_arTrail = c1 + 3.5 * a20; }
      else if(rvRat >= 1.05 && c1 > kcHi && c1 > e300)
      { g_arState = 1; g_arTrail = c1 - 4.8 * a20; }
   }
   else if(g_arState == -1)
   {
      double tm = (r14 <= 24.0) ? 2.0 : 3.5;
      g_arTrail = MathMin(g_arTrail, c1 + tm * a20);
      if(c1 > g_arTrail) g_arState = 0;
   }
   else
   {
      g_arTrail = MathMax(g_arTrail, c1 - 4.8 * a20);
      if(c1 < g_arTrail) g_arState = 0;
   }
   if(g_arState == 1) return 1.25;
   if(g_arState == -1 && InpAllowShort) return -0.95;
   return 0.0;
}"""

    if strat_id == "ar_allregime_btc_meta_h4":
        return ar_helpers + """
double CalcWMA(int period, int shift)
{
   double sum = 0.0, wsum = 0.0;
   for(int i = 0; i < period; i++) { double w = (double)(period - i); sum += iClose(_Symbol, InpTimeframe, shift + i) * w; wsum += w; }
   return (wsum > 0.0) ? sum / wsum : iClose(_Symbol, InpTimeframe, shift);
}

double CalcHMA(int period, int shift)
{
   int half = MathMax(2, period / 2), sq = MathMax(2, (int)MathRound(MathSqrt((double)period)));
   double sum = 0.0, wsum = 0.0;
   for(int i = 0; i < sq; i++) { double w = (double)(sq - i); sum += (2.0 * CalcWMA(half, shift + i) - CalcWMA(period, shift + i)) * w; wsum += w; }
   return (wsum > 0.0) ? sum / wsum : iClose(_Symbol, InpTimeframe, shift);
}

int    g_reg = 0, g_dwell = 0, g_panicCd = 0;
int    g_auxSt = 0, g_auxMode = 0, g_barsWash = 999;
double g_auxTr = 0.0;

double GetTargetSignal()
{
   datetime t1 = iTime(_Symbol, InpTimeframe, 1);
   MqlDateTime dt; TimeToStruct(t1, dt);
   bool isWknd = (dt.day_of_week == 0 || dt.day_of_week == 6);

   double c1 = iClose(_Symbol, InpTimeframe, 1), o1 = iOpen(_Symbol, InpTimeframe, 1);
   double h1 = iHigh(_Symbol, InpTimeframe, 1), l1 = iLow(_Symbol, InpTimeframe, 1);
   double h2 = iHigh(_Symbol, InpTimeframe, 2), l2 = iLow(_Symbol, InpTimeframe, 2);
   double h3 = iHigh(_Symbol, InpTimeframe, 3), l3 = iLow(_Symbol, InpTimeframe, 3);
   double a5 = GetATR(5, 1), a14 = MathMax(GetATR(14, 1), 1e-9), a20 = MathMax(GetATR(20, 1), 1e-9);
   double e50 = CalcEMA(50, 1), e200 = CalcEMA(200, 1), e400 = CalcEMA(400, 1), s720 = CalcSMA(720, 1);
   double hm120 = CalcHMA(120, 1), hm120p = CalcHMA(120, 2), hm300 = CalcHMA(300, 1);
   double er20 = CalcER(20, 1), chop14 = CalcCHOP(14, 1), r4 = CalcRSI_Wilder(4, 1);
   double adx14 = 0.0, pdi14 = 0.0, mdi14 = 0.0;
   CalcADX_Full(14, 1, adx14, pdi14, mdi14);

   double vtr = a5 / a20;
   double drop3 = (MathMax(h1, MathMax(h2, h3)) - c1) / a14;
   double pump3 = (c1 - MathMin(l1, MathMin(l2, l3))) / a14;
   g_barsWash++;
   if(((c1 - e50) / a20) <= -2.4 && r4 <= 20.0) g_barsWash = 0;

   int sqzCnt = 0;
   for(int s = 1; s <= 6; s++)
   {
      double bm = 0.0, bu = 0.0, bl = 0.0;
      CalcBB_Bands(20, 2.0, s, bm, bu, bl);
      double ke = CalcEMA(20, s), ka = GetATR(20, s);
      if(bu < ke + 1.8 * ka && bl > ke - 1.8 * ka) sqzCnt++;
   }
   double rvCur = CalcParkinsonRV(10, 1);
   int rvGe = 0;
   for(int k = 2; k <= 121; k++) if(rvCur >= CalcParkinsonRV(10, k)) rvGe++;
   double rvp = (double)rvGe / 120.0;
   int bDir = ((c1 > e200) ? 1 : -1) + ((c1 > s720) ? 1 : -1);

   // Layer 1: 5-State Non-Repainting Regime Router
   if((rvp >= 0.92 && vtr >= 1.55) || drop3 >= 3.2 || pump3 >= 3.5) { g_reg = 4; g_dwell = 0; g_panicCd = 6; }
   else if(g_reg == 4)
   {
      g_dwell++; if(g_panicCd > 0) g_panicCd--;
      if(g_panicCd == 0 && vtr < 1.25 && rvp < 0.80) { g_reg = 0; g_dwell = 0; }
   }
   else
   {
      g_dwell++;
      bool stayUp = (g_reg == 1 && bDir >= 0 && adx14 >= 18.0 && chop14 <= 56.0);
      bool stayDn = (g_reg == 2 && bDir <= 0 && adx14 >= 18.0 && chop14 <= 58.0);
      if(!stayUp && !stayDn && g_dwell >= 4)
      {
         int nxt = 0;
         if(sqzCnt >= 2 && vtr <= 0.85) nxt = 3;
         else if(bDir >= 1 && adx14 >= 22.0 && pdi14 > mdi14 && chop14 <= 51.0) nxt = 1;
         else if(bDir <= -1 && adx14 >= 22.0 && mdi14 > pdi14 && chop14 <= 53.0) nxt = 2;
         if(nxt != g_reg) { g_reg = nxt; g_dwell = 0; }
      }
   }

   // Core Dual-Hull Trend
   double cOld = iClose(_Symbol, InpTimeframe, 361);
   double roc360 = (cOld > 0.0) ? (c1 / cOld - 1.0) : 0.0;
   double coreW = 0.0;
   if(hm120 > hm120p && hm120 > hm300 && c1 > s720) coreW = (roc360 > 0.0) ? 1.25 : 0.90;
   else if(InpAllowShort && hm120 < hm120p && hm120 < hm300 && c1 < s720) coreW = -0.95;
   else if(hm120 > hm120p && c1 > s720) coreW = 0.65;

   // Aux Orthogonal Engines (S4 Waterfall/V-Bottom + S3 Squeeze + S0 Trap Fade)
   double lo18 = CalcLowestLow(18, 2), hi18 = CalcHighestHigh(18, 2);
   double ll24 = CalcLowestLow(25, 3), hh24 = CalcHighestHigh(25, 3), mid24 = 0.5 * (hh24 + ll24);
   if(g_auxSt == 0 && !isWknd)
   {
      if(InpAllowShort && g_reg == 4 && drop3 >= 2.8 && c1 < lo18 && c1 < o1)
      { g_auxSt = -1; g_auxMode = 4; g_auxTr = c1 + 3.0 * a14; }
      else if(g_barsWash <= 6 && c1 > o1 && c1 > h2 && c1 > e400 * 0.85)
      { g_auxSt = 1; g_auxMode = 3; g_auxTr = c1 - 4.5 * a14; }
      else if(g_reg == 3 && sqzCnt >= 2)
      {
         if(c1 > hi18 && c1 > s720) { g_auxSt = 1; g_auxMode = 2; g_auxTr = c1 - 4.2 * a20; }
         else if(InpAllowShort && c1 < lo18 && c1 < s720) { g_auxSt = -1; g_auxMode = 2; g_auxTr = c1 + 3.2 * a20; }
      }
      else if(g_reg == 0 && coreW == 0.0 && (h1 - l1) <= 2.2 * a14 && er20 <= 0.40 && chop14 >= 46.0)
      {
         if((l2 < ll24 || l3 < ll24) && c1 > ll24 && c1 > o1 && (mid24 - c1) >= 0.8 * a14 && c1 > e200)
         { g_auxSt = 1; g_auxMode = 1; g_auxTr = c1 - 3.5 * a14; }
      }
   }
   else if(g_auxSt == 1)
   {
      double tm = (g_auxMode == 1) ? 3.5 : 4.4;
      g_auxTr = MathMax(g_auxTr, c1 - tm * a14);
      if(c1 < g_auxTr || (g_auxMode == 1 && c1 < e200)) { g_auxSt = 0; g_auxMode = 0; }
   }
   else if(g_auxSt == -1)
   {
      double tm = (g_auxMode == 4) ? 3.0 : 3.2;
      g_auxTr = MathMin(g_auxTr, c1 + tm * a14);
      if(c1 > g_auxTr) { g_auxSt = 0; g_auxMode = 0; }
   }

   double wTot = 0.0;
   if(g_auxSt == -1 && g_auxMode == 4 && InpAllowShort) wTot = MathMin(coreW, 0.0) - 0.95;
   else if(coreW != 0.0)
   {
      double boost = (g_auxSt == 1 && coreW > 0.0) ? 0.25 : ((g_auxSt == -1 && coreW < 0.0) ? -0.20 : 0.0);
      wTot = coreW + boost;
   }
   else wTot = (g_auxSt == 1) ? 1.10 : ((g_auxSt == -1 && InpAllowShort) ? -0.95 : 0.0);

   return MathMax(-1.20, MathMin(1.45, wTot));
}"""

    if strat_id == "ar_allregime_xau_meta_h4":
        return ar_helpers + """
int    g_reg = 0, g_dwell = 0, g_panicCd = 0, g_sqzCd = 0;
int    g_coreSt = 0, g_auxSt = 0, g_auxMode = 0;
double g_coreTr = 0.0, g_auxTr = 0.0;

double GetTargetSignal()
{
   datetime t1 = iTime(_Symbol, InpTimeframe, 1);
   MqlDateTime dt; TimeToStruct(t1, dt);
   bool inRoll = (dt.hour >= 22 || dt.hour < 1);

   double c1 = iClose(_Symbol, InpTimeframe, 1), o1 = iOpen(_Symbol, InpTimeframe, 1);
   double h1 = iHigh(_Symbol, InpTimeframe, 1),  l1 = iLow(_Symbol, InpTimeframe, 1);
   double h2 = iHigh(_Symbol, InpTimeframe, 2),  l2 = iLow(_Symbol, InpTimeframe, 2);
   double h3 = iHigh(_Symbol, InpTimeframe, 3),  l3 = iLow(_Symbol, InpTimeframe, 3);
   double a5 = GetATR(5, 1), a14 = MathMax(GetATR(14, 1), 1e-9), a20 = MathMax(GetATR(20, 1), 1e-9);
   double a20p = GetATR(20, 2);
   double e48 = CalcEMA(48, 1), e48p = CalcEMA(48, 2), e200 = CalcEMA(200, 1), e300 = CalcEMA(300, 1);
   double chop14 = CalcCHOP(14, 1);
   double adx14 = 0.0, pdi14 = 0.0, mdi14 = 0.0;
   CalcADX_Full(14, 1, adx14, pdi14, mdi14);

   double vtr = a5 / a20;
   double drop3 = (MathMax(h1, MathMax(h2, h3)) - c1) / a14;
   double pump3 = (c1 - MathMin(l1, MathMin(l2, l3))) / a14;
   if(pump3 >= 3.2 && (c1 - o1) >= 0.9 * a14) g_sqzCd = 6;
   else if(g_sqzCd > 0) g_sqzCd--;

   int sqzCnt = 0;
   for(int s = 1; s <= 6; s++)
   {
      double bm = 0.0, bu = 0.0, bl = 0.0;
      CalcBB_Bands(20, 2.0, s, bm, bu, bl);
      double ke = CalcEMA(20, s), ka = GetATR(20, s);
      if(bu < ke + 1.8 * ka && bl > ke - 1.8 * ka) sqzCnt++;
   }
   double rvCur = CalcParkinsonRV(10, 1);
   double rvRat = rvCur / MathMax(CalcParkinsonRV(40, 1), 1e-9);
   int rvGe = 0;
   for(int k = 2; k <= 121; k++) if(rvCur >= CalcParkinsonRV(10, k)) rvGe++;
   double rvp = (double)rvGe / 120.0;
   int bDir = ((c1 > e200) ? 1 : -1) + ((c1 > e300) ? 1 : -1);

   // Layer 1: 5-State Non-Repainting Regime Router
   if((rvp >= 0.92 && vtr >= 1.55) || drop3 >= 3.3 || pump3 >= 3.5) { g_reg = 4; g_dwell = 0; g_panicCd = 6; }
   else if(g_reg == 4)
   {
      g_dwell++; if(g_panicCd > 0) g_panicCd--;
      if(g_panicCd == 0 && vtr < 1.25 && rvp < 0.80) { g_reg = 0; g_dwell = 0; }
   }
   else
   {
      g_dwell++;
      bool stayUp = (g_reg == 1 && bDir >= 0 && adx14 >= 18.0 && chop14 <= 55.0);
      bool stayDn = (g_reg == 2 && bDir <= 0 && adx14 >= 18.0 && chop14 <= 57.0);
      if(!stayUp && !stayDn && g_dwell >= 2)
      {
         int nxt = 0;
         if(sqzCnt >= 2 && vtr <= 0.85) nxt = 3;
         else if(bDir >= 1 && adx14 >= 22.0 && pdi14 > mdi14 && chop14 <= 50.0) nxt = 1;
         else if(bDir <= -1 && adx14 >= 22.0 && mdi14 > pdi14 && chop14 <= 52.0) nxt = 2;
         if(nxt != g_reg) { g_reg = nxt; g_dwell = 0; }
      }
   }

   // Core Trend Multi-Cycle Breakout
   double hi60 = CalcHighestHigh(60, 2), lo45 = CalcLowestLow(45, 2);
   if(g_coreSt == 0 && !inRoll)
   {
      if(g_reg != 4 && c1 > hi60 && c1 > e300) { g_coreSt = 1; g_coreTr = c1 - 5.0 * a20; }
      else if(InpAllowShort && g_sqzCd == 0 && c1 < lo45 && c1 < e300) { g_coreSt = -1; g_coreTr = c1 + 3.8 * a20; }
   }
   else if(g_coreSt == 1)
   {
      g_coreTr = MathMax(g_coreTr, c1 - 5.0 * a20);
      if(c1 < g_coreTr || (g_reg == 4 && drop3 >= 3.3))
      {
         if(InpAllowShort && g_sqzCd == 0 && c1 < lo45 && c1 < e300) { g_coreSt = -1; g_coreTr = c1 + 3.8 * a20; }
         else g_coreSt = 0;
      }
   }
   else
   {
      g_coreTr = MathMin(g_coreTr, c1 + 3.8 * a20);
      if(c1 > g_coreTr || g_sqzCd > 0)
      {
         if(g_reg != 4 && c1 > hi60 && c1 > e300) { g_coreSt = 1; g_coreTr = c1 - 5.0 * a20; }
         else g_coreSt = 0;
      }
   }
   double coreW = (g_coreSt == 1) ? 1.10 : ((g_coreSt == -1 && InpAllowShort) ? -0.85 : 0.0);

   // Aux Engines: S0 Pure-Price Keltner Chop MR + S3 Squeeze + S4 Panic Short
   double kcL = e48 - 1.5 * a20, kcL1 = e48p - 1.5 * a20p;
   double hi18 = CalcHighestHigh(18, 2), lo18 = CalcLowestLow(18, 2);
   if(g_auxSt == 0 && !inRoll)
   {
      if(InpAllowShort && g_reg == 4 && g_sqzCd == 0 && (drop3 >= 2.8 || rvRat >= 1.25) && c1 < lo18 && c1 < o1)
      { g_auxSt = -1; g_auxMode = 4; g_auxTr = c1 + 2.8 * a14; }
      else if(g_reg == 3 && sqzCnt >= 1)
      {
         if(c1 > hi18 && c1 > e300) { g_auxSt = 1; g_auxMode = 2; g_auxTr = c1 - 4.0 * a20; }
         else if(InpAllowShort && g_sqzCd == 0 && c1 < lo18 && c1 < e300) { g_auxSt = -1; g_auxMode = 2; g_auxTr = c1 + 3.2 * a20; }
      }
      else if(g_reg == 0 && chop14 >= 48.0 && l2 < kcL1 && c1 > kcL && c1 > o1 && c1 > e300)
      { g_auxSt = 1; g_auxMode = 3; g_auxTr = c1 - 4.2 * a20; }
   }
   else if(g_auxSt == 1)
   {
      g_auxTr = MathMax(g_auxTr, c1 - 4.2 * a20);
      if(c1 < g_auxTr) { g_auxSt = 0; g_auxMode = 0; }
   }
   else if(g_auxSt == -1)
   {
      double tm = (g_auxMode == 4) ? 2.8 : 3.2;
      g_auxTr = MathMin(g_auxTr, c1 + tm * a14);
      if(c1 > g_auxTr || g_sqzCd > 0) { g_auxSt = 0; g_auxMode = 0; }
   }

   double auxW = 0.0;
   if(g_auxSt == 1) auxW = (g_auxMode == 2) ? 0.40 : 0.45;
   else if(g_auxSt == -1 && InpAllowShort) auxW = (g_auxMode == 4) ? -0.55 : -0.35;

   double crsi2 = 0.5 * (GetRSI(2, 1) + GetRSI(2, 2));
   double ibs = (h1 > l1) ? (c1 - l1) / (h1 - l1) : 0.5;
   if(g_reg == 1 && coreW > 0.0 && (crsi2 <= 20.0 || ibs <= 0.20)) auxW += 0.25;

   double wTot = MathMax(-1.20, MathMin(1.45, coreW + auxW));
   return (MathAbs(wTot) >= 0.20) ? wTot : 0.0;
}"""

    if strat_id == "pyr_freeroll_rocket_btc_h4":
        return """
int    g_pyrSt = 0, g_pyrLayer = 0, g_sqzCd = 0;
double g_pyrEntry = 0.0, g_pyrPeak = 0.0, g_pyrTrail = 0.0;

double GetTargetSignal()
{
   datetime t1 = iTime(_Symbol, InpTimeframe, 1);
   MqlDateTime dt; TimeToStruct(t1, dt);
   bool isWknd = (dt.day_of_week == 0 || dt.day_of_week == 6);

   double c1 = iClose(_Symbol, InpTimeframe, 1), o1 = iOpen(_Symbol, InpTimeframe, 1);
   double l1 = iLow(_Symbol, InpTimeframe, 1), l2 = iLow(_Symbol, InpTimeframe, 2), l3 = iLow(_Symbol, InpTimeframe, 3);
   double a14 = MathMax(GetATR(14, 1), 1e-9), a20 = MathMax(GetATR(20, 1), 1e-9);
   double e50 = CalcEMA(50, 1), e200 = CalcEMA(200, 1), s720 = CalcSMA(720, 1);

   double pump3 = (c1 - MathMin(l1, MathMin(l2, l3))) / a14;
   if(pump3 >= 3.5 && (c1 - o1) >= 0.9 * a14) { g_sqzCd = 6; if(g_pyrSt == -1) { g_pyrSt = 0; g_pyrLayer = 0; } }
   else if(g_sqzCd > 0) g_sqzCd--;

   double hiE = CalcHighestHigh(90, 2), hi2 = CalcHighestHigh(180, 2), loE = CalcLowestLow(60, 2);
   double cOld = iClose(_Symbol, InpTimeframe, 361);
   double roc360 = (cOld > 0.0) ? (c1 / cOld - 1.0) : 0.0;

   if(g_pyrSt == 0 && !isWknd)
   {
      if(c1 > hiE && c1 > e200 && c1 > s720)
      { g_pyrSt = 1; g_pyrLayer = 1; g_pyrEntry = c1; g_pyrPeak = c1; g_pyrTrail = c1 - 5.5 * a20; }
      else if(InpAllowShort && g_sqzCd == 0 && c1 < loE && c1 < e200 && c1 < s720)
      { g_pyrSt = -1; g_pyrLayer = 1; g_pyrEntry = c1; g_pyrPeak = c1; g_pyrTrail = c1 + 3.8 * a20; }
   }
   else if(g_pyrSt == 1)
   {
      if(c1 > g_pyrPeak) g_pyrPeak = c1;
      g_pyrTrail = MathMax(g_pyrTrail, c1 - 5.5 * a20);
      if(c1 < g_pyrTrail)
      {
         if(!isWknd && InpAllowShort && g_sqzCd == 0 && c1 < loE && c1 < e200 && c1 < s720)
         { g_pyrSt = -1; g_pyrLayer = 1; g_pyrEntry = c1; g_pyrPeak = c1; g_pyrTrail = c1 + 3.8 * a20; }
         else { g_pyrSt = 0; g_pyrLayer = 0; }
      }
      else
      {
         double gain = (c1 - g_pyrEntry) / a20;
         double ddPk = (g_pyrPeak - c1) / a20;
         if(g_pyrLayer == 1 && !isWknd && gain >= 1.8 && c1 > e50)
         { g_pyrLayer = 2; g_pyrTrail = MathMax(g_pyrTrail, g_pyrEntry); }
         else if(g_pyrLayer == 2 && !isWknd && gain >= 4.0 && c1 > hi2 && ddPk < 1.5)
         { g_pyrLayer = 3; g_pyrTrail = MathMax(g_pyrTrail, g_pyrEntry + 0.8 * a20); }
         else if(g_pyrLayer == 3 && !isWknd && gain >= 6.8 && roc360 > 0.0 && ddPk < 1.5)
         { g_pyrLayer = 4; g_pyrTrail = MathMax(g_pyrTrail, g_pyrEntry + 2.0 * a20); }
         if(ddPk >= 1.8 && g_pyrLayer > 1) g_pyrLayer = 1;
      }
   }
   else if(g_pyrSt == -1)
   {
      if(c1 < g_pyrPeak) g_pyrPeak = c1;
      g_pyrTrail = MathMin(g_pyrTrail, c1 + 3.8 * a20);
      if(c1 > g_pyrTrail || g_sqzCd > 0)
      {
         if(!isWknd && c1 > hiE && c1 > e200 && c1 > s720)
         { g_pyrSt = 1; g_pyrLayer = 1; g_pyrEntry = c1; g_pyrPeak = c1; g_pyrTrail = c1 - 5.5 * a20; }
         else { g_pyrSt = 0; g_pyrLayer = 0; }
      }
      else
      {
         double gain = (g_pyrEntry - c1) / a20;
         double ddPk = (c1 - g_pyrPeak) / a20;
         if(!isWknd && g_pyrLayer == 1 && gain >= 2.0 && c1 < e50)
         { g_pyrLayer = 2; g_pyrTrail = MathMin(g_pyrTrail, g_pyrEntry); }
         if(ddPk >= 1.8 && g_pyrLayer > 1) g_pyrLayer = 1;
      }
   }

   double wL[5] = {0.0, 1.00, 1.80, 2.60, 3.30};
   double wS[3] = {0.0, -0.90, -1.70};
   if(g_pyrSt == 1 && g_pyrLayer >= 1 && g_pyrLayer <= 4) return wL[g_pyrLayer];
   if(g_pyrSt == -1 && InpAllowShort && g_pyrLayer >= 1 && g_pyrLayer <= 2) return wS[g_pyrLayer];
   return 0.0;
}"""

    if strat_id == "pyr_fractal_dip_xau_h4":
        return """
int    g_pyrSt = 0, g_pyrLayer = 0, g_sqzCd = 0;
bool   g_dipSeen = false;
double g_pyrEntry = 0.0, g_pyrLastAdd = 0.0, g_pyrPeak = 0.0, g_pyrTrail = 0.0;

double GetTargetSignal()
{
   datetime t1 = iTime(_Symbol, InpTimeframe, 1);
   MqlDateTime dt; TimeToStruct(t1, dt);
   bool inRoll = (dt.hour >= 22 || dt.hour < 1);

   double c1 = iClose(_Symbol, InpTimeframe, 1), o1 = iOpen(_Symbol, InpTimeframe, 1);
   double h1 = iHigh(_Symbol, InpTimeframe, 1),  l1 = iLow(_Symbol, InpTimeframe, 1);
   double l2 = iLow(_Symbol, InpTimeframe, 2),   l3 = iLow(_Symbol, InpTimeframe, 3);
   double a14 = MathMax(GetATR(14, 1), 1e-9), a20 = MathMax(GetATR(20, 1), 1e-9);
   double e300 = CalcEMA(300, 1);
   double crsi2 = 0.5 * (GetRSI(2, 1) + GetRSI(2, 2));
   double ibs = (h1 > l1) ? (c1 - l1) / (h1 - l1) : 0.5;

   double pump3 = (c1 - MathMin(l1, MathMin(l2, l3))) / a14;
   if(pump3 >= 3.2 && (c1 - o1) >= 0.9 * a14) { g_sqzCd = 6; if(g_pyrSt == -1) { g_pyrSt = 0; g_pyrLayer = 0; } }
   else if(g_sqzCd > 0) g_sqzCd--;

   double hi60 = CalcHighestHigh(60, 2), lo45 = CalcLowestLow(45, 2);
   if(g_pyrSt == 0 && !inRoll)
   {
      if(c1 > hi60 && c1 > e300)
      { g_pyrSt = 1; g_pyrLayer = 1; g_pyrEntry = c1; g_pyrLastAdd = c1; g_pyrPeak = c1; g_pyrTrail = c1 - 5.2 * a20; g_dipSeen = false; }
      else if(InpAllowShort && g_sqzCd == 0 && c1 < lo45 && c1 < e300)
      { g_pyrSt = -1; g_pyrLayer = 1; g_pyrEntry = c1; g_pyrLastAdd = c1; g_pyrPeak = c1; g_pyrTrail = c1 + 3.8 * a20; g_dipSeen = false; }
   }
   else if(g_pyrSt == 1)
   {
      if(c1 > g_pyrPeak) g_pyrPeak = c1;
      double trM = (g_pyrLayer <= 2) ? 5.0 : ((g_pyrLayer == 3) ? 4.5 : 4.0);
      g_pyrTrail = MathMax(g_pyrTrail, c1 - trM * a20);
      if(c1 < g_pyrTrail)
      {
         if(InpAllowShort && g_sqzCd == 0 && c1 < lo45 && c1 < e300)
         { g_pyrSt = -1; g_pyrLayer = 1; g_pyrEntry = c1; g_pyrLastAdd = c1; g_pyrPeak = c1; g_pyrTrail = c1 + 3.8 * a20; g_dipSeen = false; }
         else { g_pyrSt = 0; g_pyrLayer = 0; g_dipSeen = false; }
      }
      else
      {
         if(crsi2 <= 35.0 || ibs <= 0.30) g_dipSeen = true;
         if(!inRoll && g_pyrLayer < 4 && g_dipSeen && c1 > o1 && c1 > g_pyrEntry + 1.0 * a20 && c1 >= g_pyrLastAdd + 0.8 * a20)
         {
            g_pyrLayer++;
            g_pyrLastAdd = c1;
            g_dipSeen = false;
            g_pyrTrail = MathMax(g_pyrTrail, g_pyrEntry);
         }
         double ddPk = (g_pyrPeak - c1) / a20;
         if(ddPk >= 2.2 && g_pyrLayer > 2) g_pyrLayer = 2;
      }
   }
   else if(g_pyrSt == -1)
   {
      if(c1 < g_pyrPeak) g_pyrPeak = c1;
      double trM = (g_pyrLayer == 1) ? 3.8 : 3.2;
      g_pyrTrail = MathMin(g_pyrTrail, c1 + trM * a20);
      if(c1 > g_pyrTrail || g_sqzCd > 0)
      {
         if(c1 > hi60 && c1 > e300)
         { g_pyrSt = 1; g_pyrLayer = 1; g_pyrEntry = c1; g_pyrLastAdd = c1; g_pyrPeak = c1; g_pyrTrail = c1 - 5.2 * a20; g_dipSeen = false; }
         else { g_pyrSt = 0; g_pyrLayer = 0; g_dipSeen = false; }
      }
      else
      {
         if(crsi2 >= 68.0 || ibs >= 0.70) g_dipSeen = true;
         if(!inRoll && g_pyrLayer < 2 && g_dipSeen && c1 < o1 && c1 < g_pyrEntry - 1.0 * a20)
         {
            g_pyrLayer++;
            g_pyrLastAdd = c1;
            g_dipSeen = false;
            g_pyrTrail = MathMin(g_pyrTrail, g_pyrEntry);
         }
      }
   }

   double wL[5] = {0.0, 1.05, 1.85, 2.65, 3.35};
   double wS[3] = {0.0, -0.85, -1.65};
   if(g_pyrSt == 1 && g_pyrLayer >= 1 && g_pyrLayer <= 4) return wL[g_pyrLayer];
   if(g_pyrSt == -1 && InpAllowShort && g_pyrLayer >= 1 && g_pyrLayer <= 2) return wS[g_pyrLayer];
   return 0.0;
}"""

    if strat_id == "pyr_squeeze_igniter_btc_d1":
        return """
int    g_pyrSt = 0, g_pyrLayer = 0;
double g_pyrEntry = 0.0, g_pyrTrail = 0.0;

double GetTargetSignal()
{
   double c1 = iClose(_Symbol, InpTimeframe, 1);
   double a14 = MathMax(GetATR(14, 1), 1e-9);
   double e15 = CalcEMA(15, 1), e50 = CalcEMA(50, 1), s200 = CalcSMA(200, 1);
   double hi20 = CalcHighestHigh(20, 2), hi55 = CalcHighestHigh(55, 2);
   double lo15 = CalcLowestLow(15, 2),   lo40 = CalcLowestLow(40, 2);
   double c22 = iClose(_Symbol, InpTimeframe, 22), c64 = iClose(_Symbol, InpTimeframe, 64);
   double roc21 = (c22 > 0.0) ? (c1 / c22 - 1.0) : 0.0;
   double roc63 = (c64 > 0.0) ? (c1 / c64 - 1.0) : 0.0;
   double yz10 = CalcAnnualVol(10, 1), yz60 = MathMax(CalcAnnualVol(60, 1), 0.05);
   double sq = yz10 / yz60;
   double coilB = (sq < 0.85) ? 1.20 : ((sq > 1.65) ? 0.85 : 1.0);

   if(g_pyrSt == 0)
   {
      if(c1 > hi20 && c1 > e50)
      { g_pyrSt = 1; g_pyrLayer = 1; g_pyrEntry = c1; g_pyrTrail = c1 - 3.4 * a14; }
      else if(InpAllowShort && c1 < lo15 && c1 < e50 && roc21 < 0.0 && yz10 >= yz60 * 0.80)
      { g_pyrSt = -1; g_pyrLayer = 1; g_pyrEntry = c1; g_pyrTrail = c1 + 2.6 * a14; }
   }
   else if(g_pyrSt == 1)
   {
      double trM = (g_pyrLayer <= 2) ? 3.4 : ((g_pyrLayer == 3) ? 3.1 : 2.8);
      g_pyrTrail = MathMax(g_pyrTrail, c1 - trM * a14);
      if(c1 < g_pyrTrail)
      {
         if(InpAllowShort && c1 < lo15 && c1 < e50 && roc21 < 0.0)
         { g_pyrSt = -1; g_pyrLayer = 1; g_pyrEntry = c1; g_pyrTrail = c1 + 2.6 * a14; }
         else { g_pyrSt = 0; g_pyrLayer = 0; }
      }
      else
      {
         double gain = (c1 - g_pyrEntry) / a14;
         if(g_pyrLayer == 1 && gain >= 1.2 && c1 > s200)
         { g_pyrLayer = 2; g_pyrTrail = MathMax(g_pyrTrail, g_pyrEntry); }
         else if(g_pyrLayer == 2 && gain >= 2.8 && c1 > hi55 && roc63 > 0.0)
         { g_pyrLayer = 3; g_pyrTrail = MathMax(g_pyrTrail, g_pyrEntry + 0.8 * a14); }
         else if(g_pyrLayer == 3 && gain >= 5.0 && c1 > hi55 && roc63 > 0.15)
         { g_pyrLayer = 4; g_pyrTrail = MathMax(g_pyrTrail, g_pyrEntry + 1.8 * a14); }
      }
   }
   else if(g_pyrSt == -1)
   {
      double trM = (g_pyrLayer == 1) ? 2.6 : 2.3;
      g_pyrTrail = MathMin(g_pyrTrail, c1 + trM * a14);
      if(c1 > g_pyrTrail || c1 > e15)
      {
         if(c1 > hi20 && c1 > e50)
         { g_pyrSt = 1; g_pyrLayer = 1; g_pyrEntry = c1; g_pyrTrail = c1 - 3.4 * a14; }
         else { g_pyrSt = 0; g_pyrLayer = 0; }
      }
      else
      {
         double gain = (g_pyrEntry - c1) / a14;
         if(g_pyrLayer == 1 && gain >= 1.5 && c1 < lo40 && c1 < s200)
         { g_pyrLayer = 2; g_pyrTrail = MathMin(g_pyrTrail, g_pyrEntry); }
      }
   }

   double wL[5] = {0.0, 0.95, 1.80, 2.65, 3.45};
   double wS[3] = {0.0, -0.85, -1.65};
   if(g_pyrSt == 1 && g_pyrLayer >= 1 && g_pyrLayer <= 4) return wL[g_pyrLayer] * coilB;
   if(g_pyrSt == -1 && InpAllowShort && g_pyrLayer >= 1 && g_pyrLayer <= 2) return wS[g_pyrLayer];
   return 0.0;
}"""

    if strat_id == "pyr_session_compound_xau_h1":
        return """
bool IsUK_DST(datetime utcTime)
{
   MqlDateTime dt; TimeToStruct(utcTime, dt);
   if(dt.mon < 3 || dt.mon > 10) return false;
   if(dt.mon > 3 && dt.mon < 10) return true;
   MqlDateTime last; last.year = dt.year; last.mon = dt.mon; last.day = 31; last.hour = 0; last.min = 0; last.sec = 0;
   TimeToStruct(StructToTime(last), last);
   int lastSun = 31 - last.day_of_week;
   if(dt.mon == 3) return (dt.day > lastSun) || (dt.day == lastSun && dt.hour >= 1);
   return (dt.day < lastSun) || (dt.day == lastSun && dt.hour < 1);
}

bool IsUS_DST(datetime utcTime)
{
   MqlDateTime dt; TimeToStruct(utcTime, dt);
   if(dt.mon < 3 || dt.mon > 11) return false;
   if(dt.mon > 3 && dt.mon < 11) return true;
   MqlDateTime fst; fst.year = dt.year; fst.mon = dt.mon; fst.day = 1; fst.hour = 0; fst.min = 0; fst.sec = 0;
   TimeToStruct(StructToTime(fst), fst);
   int firstSun = 1 + ((7 - fst.day_of_week) % 7);
   if(dt.mon == 3) { int secSun = firstSun + 7; return (dt.day > secSun) || (dt.day == secSun && dt.hour >= 7); }
   return (dt.day < firstSun) || (dt.day == firstSun && dt.hour < 6);
}

int    g_pyrSt = 0, g_pyrLayer = 0, g_sessDay = -1;
bool   g_sessTraded = false;
double g_pyrEntry = 0.0, g_pyrPeak = 0.0, g_pyrTrail = 0.0;
double g_asianHi = 0.0, g_asianLo = 1e18;

double GetTargetSignal()
{
   datetime t1 = iTime(_Symbol, InpTimeframe, 1);
   MqlDateTime dt; TimeToStruct(t1, dt);
   int dKey = dt.year * 1000 + dt.day_of_year;
   double c1 = iClose(_Symbol, InpTimeframe, 1), o1 = iOpen(_Symbol, InpTimeframe, 1);
   double h1 = iHigh(_Symbol, InpTimeframe, 1),  l1 = iLow(_Symbol, InpTimeframe, 1);
   double h2 = iHigh(_Symbol, InpTimeframe, 2),  l2 = iLow(_Symbol, InpTimeframe, 2);
   double a24 = MathMax(GetATR(24, 1), 1e-9);
   double e240 = CalcEMA(240, 1);
   int lonH = IsUK_DST(t1) ? 7 : 8;
   int nyH  = IsUS_DST(t1) ? 13 : 14;

   if(dKey != g_sessDay) { g_sessDay = dKey; g_asianHi = 0.0; g_asianLo = 1e18; g_sessTraded = false; }
   if(dt.hour < lonH) { if(h1 > g_asianHi) g_asianHi = h1; if(l1 < g_asianLo) g_asianLo = l1; }

   if(g_pyrSt == 0 && !g_sessTraded && g_asianHi > g_asianLo && g_asianLo < 1e17)
   {
      double box = g_asianHi - g_asianLo;
      if(dt.hour >= lonH && dt.hour <= nyH + 2 && box <= 2.5 * a24)
      {
         if((c1 > g_asianHi || (l2 < g_asianLo && c1 > g_asianLo && c1 > o1)) && c1 > e240)
         { g_pyrSt = 1; g_pyrLayer = 1; g_sessTraded = true; g_pyrEntry = c1; g_pyrPeak = c1; g_pyrTrail = c1 - 4.0 * a24; }
         else if(InpAllowShort && (c1 < g_asianLo || (h2 > g_asianHi && c1 < g_asianHi && c1 < o1)) && c1 < e240)
         { g_pyrSt = -1; g_pyrLayer = 1; g_sessTraded = true; g_pyrEntry = c1; g_pyrPeak = c1; g_pyrTrail = c1 + 3.2 * a24; }
      }
   }
   else if(g_pyrSt == 1)
   {
      if(c1 > g_pyrPeak) g_pyrPeak = c1;
      g_pyrTrail = MathMax(g_pyrTrail, c1 - 4.0 * a24);
      if(c1 < g_pyrTrail) { g_pyrSt = 0; g_pyrLayer = 0; }
      else
      {
         double gain = (c1 - g_pyrEntry) / a24;
         double ddPk = (g_pyrPeak - c1) / a24;
         if(ddPk >= 1.2) g_pyrLayer = 1;
         else if(g_pyrLayer == 1 && gain >= 1.2 && c1 > e240 && ddPk < 0.8) g_pyrLayer = 2;
         else if(g_pyrLayer == 2 && gain >= 2.6 && c1 >= CalcHighestHigh(24, 2) && ddPk < 0.8) g_pyrLayer = 3;
      }
   }
   else if(g_pyrSt == -1)
   {
      if(c1 < g_pyrPeak) g_pyrPeak = c1;
      g_pyrTrail = MathMin(g_pyrTrail, c1 + 3.2 * a24);
      if(c1 > g_pyrTrail) { g_pyrSt = 0; g_pyrLayer = 0; }
      else
      {
         double gain = (g_pyrEntry - c1) / a24;
         double ddPk = (c1 - g_pyrPeak) / a24;
         if(ddPk >= 1.2) g_pyrLayer = 1;
         else if(g_pyrLayer == 1 && gain >= 1.2 && c1 < e240 && ddPk < 0.8) g_pyrLayer = 2;
      }
   }

   double wL[4] = {0.0, 1.25, 1.95, 2.60};
   double wS[3] = {0.0, -0.95, -1.55};
   if(g_pyrSt == 1 && g_pyrLayer >= 1 && g_pyrLayer <= 3) return wL[g_pyrLayer];
   if(g_pyrSt == -1 && InpAllowShort && g_pyrLayer >= 1 && g_pyrLayer <= 2) return wS[g_pyrLayer];
   return 0.0;
}"""

    if strat_id == "pyr_housemoney_allregime_btc_h4":
        return ar_helpers + """
double CalcWMA(int period, int shift)
{
   double sum = 0.0, wsum = 0.0;
   for(int i = 0; i < period; i++) { double w = (double)(period - i); sum += iClose(_Symbol, InpTimeframe, shift + i) * w; wsum += w; }
   return (wsum > 0.0) ? sum / wsum : iClose(_Symbol, InpTimeframe, shift);
}

double CalcHMA(int period, int shift)
{
   int half = MathMax(2, period / 2), sq = MathMax(2, (int)MathRound(MathSqrt((double)period)));
   double sum = 0.0, wsum = 0.0;
   for(int i = 0; i < sq; i++) { double w = (double)(sq - i); sum += (2.0 * CalcWMA(half, shift + i) - CalcWMA(period, shift + i)) * w; wsum += w; }
   return (wsum > 0.0) ? sum / wsum : iClose(_Symbol, InpTimeframe, shift);
}

int    g_reg = 0, g_dwell = 0, g_panicCd = 0;
int    g_coreDir = 0, g_auxSt = 0, g_auxMode = 0, g_barsWash = 999;
double g_coreEnt = 0.0, g_corePk = 0.0, g_auxTr = 0.0;
double g_hmEq = 1.0, g_hmHwm = 1.0, g_prevW5 = 0.0;

double GetTargetSignal()
{
   double c1 = iClose(_Symbol, InpTimeframe, 1), c2 = iClose(_Symbol, InpTimeframe, 2);
   double barR = (c2 > 0.0) ? (c1 / c2 - 1.0) : 0.0;
   g_hmEq *= MathMax(0.5, 1.0 + g_prevW5 * 0.20 * barR);
   if(g_hmEq > g_hmHwm) g_hmHwm = g_hmEq;
   double hmDd = MathMax(0.0, 1.0 - g_hmEq / MathMax(g_hmHwm, 1e-9));
   double hmTurbo = (hmDd < 0.05 && g_hmEq > 1.03) ? 1.25 : 1.00;

   datetime t1 = iTime(_Symbol, InpTimeframe, 1);
   MqlDateTime dt; TimeToStruct(t1, dt);
   bool isWknd = (dt.day_of_week == 0 || dt.day_of_week == 6);

   double o1 = iOpen(_Symbol, InpTimeframe, 1);
   double h1 = iHigh(_Symbol, InpTimeframe, 1), l1 = iLow(_Symbol, InpTimeframe, 1);
   double h2 = iHigh(_Symbol, InpTimeframe, 2), l2 = iLow(_Symbol, InpTimeframe, 2);
   double h3 = iHigh(_Symbol, InpTimeframe, 3), l3 = iLow(_Symbol, InpTimeframe, 3);
   double a5 = GetATR(5, 1), a14 = MathMax(GetATR(14, 1), 1e-9), a20 = MathMax(GetATR(20, 1), 1e-9);
   double e50 = CalcEMA(50, 1), e200 = CalcEMA(200, 1), e400 = CalcEMA(400, 1), s720 = CalcSMA(720, 1);
   double hm120 = CalcHMA(120, 1), hm120p = CalcHMA(120, 2), hm300 = CalcHMA(300, 1);
   double er20 = CalcER(20, 1), chop14 = CalcCHOP(14, 1), r4 = CalcRSI_Wilder(4, 1);
   double adx14 = 0.0, pdi14 = 0.0, mdi14 = 0.0;
   CalcADX_Full(14, 1, adx14, pdi14, mdi14);

   double vtr = a5 / a20;
   double drop3 = (MathMax(h1, MathMax(h2, h3)) - c1) / a14;
   double pump3 = (c1 - MathMin(l1, MathMin(l2, l3))) / a14;
   g_barsWash++;
   if(((c1 - e50) / a20) <= -2.4 && r4 <= 20.0) g_barsWash = 0;

   int sqzCnt = 0;
   for(int s = 1; s <= 6; s++)
   {
      double bm = 0.0, bu = 0.0, bl = 0.0;
      CalcBB_Bands(20, 2.0, s, bm, bu, bl);
      double ke = CalcEMA(20, s), ka = GetATR(20, s);
      if(bu < ke + 1.8 * ka && bl > ke - 1.8 * ka) sqzCnt++;
   }
   double rvCur = CalcParkinsonRV(10, 1);
   int rvGe = 0;
   for(int k = 2; k <= 121; k++) if(rvCur >= CalcParkinsonRV(10, k)) rvGe++;
   double rvp = (double)rvGe / 120.0;
   int bDir = ((c1 > e200) ? 1 : -1) + ((c1 > s720) ? 1 : -1);

   // Layer 1: 5-State Non-Repainting Regime Router
   if((rvp >= 0.92 && vtr >= 1.55) || drop3 >= 3.2 || pump3 >= 3.5) { g_reg = 4; g_dwell = 0; g_panicCd = 6; }
   else if(g_reg == 4)
   {
      g_dwell++; if(g_panicCd > 0) g_panicCd--;
      if(g_panicCd == 0 && vtr < 1.25 && rvp < 0.80) { g_reg = 0; g_dwell = 0; }
   }
   else
   {
      g_dwell++;
      bool stayUp = (g_reg == 1 && bDir >= 0 && adx14 >= 18.0 && chop14 <= 56.0);
      bool stayDn = (g_reg == 2 && bDir <= 0 && adx14 >= 18.0 && chop14 <= 58.0);
      if(!stayUp && !stayDn && g_dwell >= 4)
      {
         int nxt = 0;
         if(sqzCnt >= 2 && vtr <= 0.85) nxt = 3;
         else if(bDir >= 1 && adx14 >= 22.0 && pdi14 > mdi14 && chop14 <= 51.0) nxt = 1;
         else if(bDir <= -1 && adx14 >= 22.0 && mdi14 > pdi14 && chop14 <= 53.0) nxt = 2;
         if(nxt != g_reg) { g_reg = nxt; g_dwell = 0; }
      }
   }

   // Core Dual-Hull + 4-Layer Free-Roll Convex Pyramid + House-Money Turbo
   double cOld = iClose(_Symbol, InpTimeframe, 361);
   double roc360 = (cOld > 0.0) ? (c1 / cOld - 1.0) : 0.0;
   bool strongBull = (hm120 > hm120p && hm120 > hm300 && c1 > s720);
   bool mildBull   = (hm120 > hm120p && c1 > s720);
   bool strongBear = (InpAllowShort && hm120 < hm120p && hm120 < hm300 && c1 < s720);
   int rawDir = (strongBull || mildBull) ? 1 : (strongBear ? -1 : 0);

   if(rawDir != g_coreDir) { g_coreDir = rawDir; g_coreEnt = c1; g_corePk = c1; }
   else if(g_coreDir == 1 && c1 > g_corePk) g_corePk = c1;
   else if(g_coreDir == -1 && c1 < g_corePk) g_corePk = c1;

   double coreW = 0.0;
   if(g_coreDir == 1)
   {
      double gAtr = (c1 - g_coreEnt) / a14;
      double ddPk = (g_corePk - c1) / a14;
      if(!strongBull) coreW = 0.70;
      else if(gAtr >= 6.5 && roc360 > 0.0 && ddPk < 2.2 && chop14 <= 58.0) coreW = 2.95;
      else if(gAtr >= 3.2 && ddPk < 2.2 && chop14 <= 58.0) coreW = 2.25;
      else if(gAtr >= 1.2 && ddPk < 3.0) coreW = 1.55;
      else coreW = 1.00;
      if(gAtr >= 1.5 && ddPk < 2.2) coreW *= hmTurbo;
   }
   else if(g_coreDir == -1 && InpAllowShort)
   {
      double gAtr = (g_coreEnt - c1) / a14;
      double ddPk = (c1 - g_corePk) / a14;
      if(gAtr >= 4.0 && ddPk < 2.2) coreW = -2.10 * hmTurbo;
      else if(gAtr >= 1.5 && ddPk < 2.8) coreW = -1.45 * hmTurbo;
      else coreW = -0.90;
   }

   // Aux Orthogonal Engines (S4 Waterfall/V-Bottom + S3 Squeeze + S0 Trap Fade)
   double lo18 = CalcLowestLow(18, 2), hi18 = CalcHighestHigh(18, 2);
   double ll24 = CalcLowestLow(25, 3), hh24 = CalcHighestHigh(25, 3), mid24 = 0.5 * (hh24 + ll24);
   if(g_auxSt == 0 && !isWknd)
   {
      if(InpAllowShort && g_reg == 4 && drop3 >= 2.8 && c1 < lo18 && c1 < o1)
      { g_auxSt = -1; g_auxMode = 4; g_auxTr = c1 + 3.0 * a14; }
      else if(g_barsWash <= 6 && c1 > o1 && c1 > h2 && c1 > e400 * 0.85)
      { g_auxSt = 1; g_auxMode = 3; g_auxTr = c1 - 4.5 * a14; }
      else if(g_reg == 3 && sqzCnt >= 2)
      {
         if(c1 > hi18 && c1 > s720) { g_auxSt = 1; g_auxMode = 2; g_auxTr = c1 - 4.2 * a20; }
         else if(InpAllowShort && c1 < lo18 && c1 < s720) { g_auxSt = -1; g_auxMode = 2; g_auxTr = c1 + 3.2 * a20; }
      }
      else if(g_reg == 0 && coreW == 0.0 && (h1 - l1) <= 2.2 * a14 && er20 <= 0.40 && chop14 >= 46.0)
      {
         if((l2 < ll24 || l3 < ll24) && c1 > ll24 && c1 > o1 && (mid24 - c1) >= 0.8 * a14 && c1 > e200)
         { g_auxSt = 1; g_auxMode = 1; g_auxTr = c1 - 3.5 * a14; }
      }
   }
   else if(g_auxSt == 1)
   {
      double tm = (g_auxMode == 1) ? 3.5 : 4.4;
      g_auxTr = MathMax(g_auxTr, c1 - tm * a14);
      if(c1 < g_auxTr || (g_auxMode == 1 && c1 < e200)) { g_auxSt = 0; g_auxMode = 0; }
   }
   else if(g_auxSt == -1)
   {
      double tm = (g_auxMode == 4) ? 3.0 : 3.2;
      g_auxTr = MathMin(g_auxTr, c1 + tm * a14);
      if(c1 > g_auxTr) { g_auxSt = 0; g_auxMode = 0; }
   }

   double wTot = 0.0;
   if(g_auxSt == -1 && g_auxMode == 4 && InpAllowShort) wTot = MathMin(coreW, 0.0) - 1.25;
   else if(coreW != 0.0)
   {
      double boost = (g_auxSt == 1 && coreW > 0.0) ? 0.40 : ((g_auxSt == -1 && coreW < 0.0) ? -0.30 : 0.0);
      wTot = coreW + boost;
   }
   else wTot = (g_auxSt == 1) ? 1.20 : ((g_auxSt == -1 && InpAllowShort) ? -1.00 : 0.0);

   wTot = MathMax(-2.50, MathMin(3.45, wTot));
   g_prevW5 = wTot;
   return wTot;
}"""

    if strat_id == "pyr_dual_hyper_ustec_d1":
        return """
double GetTargetSignal()
{
   double c1 = iClose(_Symbol, InpTimeframe, 1), h1 = iHigh(_Symbol, InpTimeframe, 1), l1 = iLow(_Symbol, InpTimeframe, 1);
   double e10 = CalcEMA(10, 1), e20 = CalcEMA(20, 1), e30 = CalcEMA(30, 1), s200 = CalcSMA(200, 1);
   double r2 = GetRSI(2, 1), crsi2 = 0.5 * (r2 + GetRSI(2, 2));
   double ibs = (h1 > l1) ? (c1 - l1) / (h1 - l1) : 0.5;
   double hi20 = CalcHighestHigh(20, 2), hi55 = CalcHighestHigh(55, 2), lo20 = CalcLowestLow(20, 2);
   double c22 = iClose(_Symbol, InpTimeframe, 22);
   double roc21 = (c22 > 0.0) ? (c1 / c22 - 1.0) : 0.0;
   double yz10 = CalcAnnualVol(10, 1), yz60 = CalcAnnualVol(60, 1);
   bool calm = (yz10 <= yz60 * 1.05);

   if(c1 > s200)
   {
      if(ibs < 0.22 || crsi2 < 20.0) return 2.65;
      if(calm && c1 > hi55) return 3.20;
      if(calm && c1 > hi20) return 2.40;
      if(calm || c1 > e20)  return 1.65;
      return 1.00;
   }
   if(InpAllowShort && e10 < e30 && roc21 < 0.0 && ibs > 0.25 && r2 > 15.0)
   {
      if(c1 < lo20 || ibs > 0.75 || r2 > 80.0) return -1.75;
      return -1.05;
   }
   if(c1 > e20 && ibs < 0.20) return 0.65;
   return 0.0;
}"""

    if strat_id == "supertrend_roc":
        return f"""
int CalcSuperTrendDir(int atrLen, double mult, int shift)
{{
   int start = shift + 200;
   int barsAvail = Bars(_Symbol, PERIOD_D1);
   if(start >= barsAvail - 2) start = barsAvail - 3;
   double prevUb = 0.0, prevLb = 0.0;
   int dir = 1;
   for(int idx = start; idx >= shift; idx--)
   {{
      double hl2 = 0.5 * (iHigh(_Symbol, PERIOD_D1, idx) + iLow(_Symbol, PERIOD_D1, idx));
      double atr = GetATR(atrLen, idx);
      double ub = hl2 + mult * atr;
      double lb = hl2 - mult * atr;
      double pc = iClose(_Symbol, PERIOD_D1, idx + 1);
      if(idx < start)
      {{
         if(lb < prevLb && pc > prevLb) lb = prevLb;
         if(ub > prevUb && pc < prevUb) ub = prevUb;
         double c = iClose(_Symbol, PERIOD_D1, idx);
         if(dir == 1) dir = (c < lb) ? -1 : 1;
         else         dir = (c > ub) ?  1 : -1;
      }}
      prevUb = ub;
      prevLb = lb;
   }}
   return dir;
}}

double GetTargetSignal()
{{
   double c1 = iClose(_Symbol, PERIOD_D1, 1);
   double cOld = iClose(_Symbol, PERIOD_D1, 1 + {p['roc_len']});
   double roc63 = (cOld > 0.0) ? (c1 / cOld - 1.0) : 0.0;
   int stDir = CalcSuperTrendDir({p['atr_len']}, {p['mult']}, 1);
   if(stDir == 1 && roc63 > 0.0) return 1.0;
   return 0.0;
}}"""

    if strat_id == "dna_eth_coil_d1":
        return f"""
double GetTargetSignal()
{{
   static int st = 0;
   static double ent = 0.0, pk = 0.0, tr = 0.0;
   static bool wasCoil = false;
   int hiIdx = iHighest(_Symbol, PERIOD_D1, MODE_HIGH, 20, 2);
   int loIdx = iLowest(_Symbol, PERIOD_D1, MODE_LOW, 18, 2);
   double hi20 = (hiIdx >= 0) ? iHigh(_Symbol, PERIOD_D1, hiIdx) : iHigh(_Symbol, PERIOD_D1, 2);
   double lo18 = (loIdx >= 0) ? iLow(_Symbol, PERIOD_D1, loIdx) : iLow(_Symbol, PERIOD_D1, 2);
   double c1 = iClose(_Symbol, PERIOD_D1, 1);
   double e20 = CalcEMA(20, 1), e50 = CalcEMA(50, 1), sm150 = CalcSMA(150, 1);
   double a14 = MathMax(GetATR(14, 1), 1e-9);
   double a20 = MathMax(GetATR(20, 1), 1e-9);
   bool coil = false;
   for(int k = 1; k <= 5; k++)
   {{
      if(CalcAnnualVol(10, k) <= CalcAnnualVol(60, k) * 0.92) coil = true;
   }}
   if(st == 0)
   {{
      if(c1 > hi20 && c1 > sm150 && e20 > e50) {{ st = 1; ent = c1; pk = c1; tr = c1 - 4.2 * a20; wasCoil = coil; }}
      else if(InpAllowShort && c1 < lo18 && c1 < sm150 && e20 < e50) {{ st = -1; ent = c1; pk = c1; tr = c1 + 3.0 * a20; wasCoil = coil; }}
   }}
   else if(st == 1)
   {{
      if(c1 > pk) pk = c1;
      tr = MathMax(tr, c1 - 4.2 * a20);
      if(c1 < tr)
      {{
         st = 0;
         if(InpAllowShort && c1 < lo18 && c1 < sm150 && e20 < e50) {{ st = -1; ent = c1; pk = c1; tr = c1 + 3.0 * a20; wasCoil = coil; }}
      }}
   }}
   else if(st == -1)
   {{
      if(c1 < pk) pk = c1;
      tr = MathMin(tr, c1 + 3.0 * a20);
      if(c1 > tr)
      {{
         st = 0;
         if(c1 > hi20 && c1 > sm150 && e20 > e50) {{ st = 1; ent = c1; pk = c1; tr = c1 - 4.2 * a20; wasCoil = coil; }}
      }}
   }}
   double w = 0.0;
   if(st == 1)
   {{
      double g = (c1 - ent) / a14;
      double ddp = (pk - c1) / a14;
      double cb = wasCoil ? 1.15 : 1.00;
      if(g >= 5.5 && ddp < 2.2) w = 3.10 * cb;
      else if(g >= 2.8 && ddp < 2.4) w = 2.30 * cb;
      else if(g >= 1.1 && ddp < 2.8) w = 1.60 * cb;
      else w = 1.00 * cb;
   }}
   else if(st == -1)
   {{
      double g = (ent - c1) / a14;
      double ddp = (c1 - pk) / a14;
      if(g >= 3.5 && ddp < 2.0) w = -2.05;
      else if(g >= 1.4 && ddp < 2.5) w = -1.35;
      else w = -0.85;
   }}
   return MathMax(-2.40, MathMin(3.55, w));
}}"""

    if strat_id == "dna_nvda_dip_pyr_d1":
        return f"""
double GetTargetSignal()
{{
   double c1 = iClose(_Symbol, PERIOD_D1, 1);
   double h1 = iHigh(_Symbol, PERIOD_D1, 1);
   double l1 = iLow(_Symbol, PERIOD_D1, 1);
   double ibs = (h1 > l1) ? (c1 - l1) / (h1 - l1) : 0.5;
   double r2_1 = GetRSI(2, 1), r2_2 = GetRSI(2, 2);
   double crsi2 = 0.5 * (r2_1 + r2_2);
   double e10 = CalcEMA(10, 1), e20 = CalcEMA(20, 1), e30 = CalcEMA(30, 1), s200 = CalcSMA(200, 1);
   double c22 = iClose(_Symbol, PERIOD_D1, 22);
   double roc21 = (c22 > 0.0) ? (c1 / c22 - 1.0) : 0.0;
   double hi20 = CalcHighestHigh(20, 2);
   double hi55 = CalcHighestHigh(55, 2);
   double lo20 = CalcLowestLow(20, 2);
   bool calm = CalcAnnualVol(10, 1) <= CalcAnnualVol(60, 1) * 1.05;
   if(c1 > s200)
   {{
      if(ibs < 0.22 || crsi2 < 20.0) return 2.65;
      if(calm && c1 > hi55) return 3.20;
      if(calm && c1 > hi20) return 2.40;
      if(calm || c1 > e20) return 1.65;
      return 1.00;
   }}
   if(InpAllowShort && e10 < e30 && roc21 < 0.0 && ibs > 0.25 && r2_1 > 15.0)
      return (c1 < lo20 || ibs > 0.75 || r2_1 > 80.0) ? -1.75 : -1.05;
   if(c1 > e20 && ibs < 0.20) return 0.65;
   return 0.0;
}}"""

    if strat_id == "omni_btc_hybrid_d1":
        return f"""
double CalcWMA(int period, int shift)
{{
   double sum = 0.0, wsum = 0.0;
   for(int i = 0; i < period; i++)
   {{
      double c = iClose(_Symbol, PERIOD_D1, shift + i);
      double w = (double)(period - i);
      sum += c * w;
      wsum += w;
   }}
   return (wsum > 0.0) ? sum / wsum : iClose(_Symbol, PERIOD_D1, shift);
}}

double CalcHMA(int period, int shift)
{{
   int half = MathMax(2, period / 2);
   int sq   = MathMax(2, (int)MathRound(MathSqrt((double)period)));
   double sum = 0.0, wsum = 0.0;
   for(int i = 0; i < sq; i++)
   {{
      double raw = 2.0 * CalcWMA(half, shift + i) - CalcWMA(period, shift + i);
      double w = (double)(sq - i);
      sum += raw * w;
      wsum += w;
   }}
   return (wsum > 0.0) ? sum / wsum : iClose(_Symbol, PERIOD_D1, shift);
}}

double GetTargetSignal()
{{
   static int st = 0, ly = 0;
   static double ent = 0.0, tr = 0.0;
   double c1 = iClose(_Symbol, PERIOD_D1, 1);
   double h1 = iHigh(_Symbol, PERIOD_D1, 1), l1 = iLow(_Symbol, PERIOD_D1, 1);
   double ibs = (h1 > l1) ? (c1 - l1) / (h1 - l1) : 0.5;
   double r2 = GetRSI(2, 1);
   double a14 = MathMax(GetATR(14, 1), 1e-9);
   double e15 = CalcEMA(15, 1), e50 = CalcEMA(50, 1);
   double s150 = CalcSMA(150, 1), s200 = CalcSMA(200, 1);
   double hi20 = CalcHighestHigh(20, 2), hi55 = CalcHighestHigh(55, 2);
   double lo15 = CalcLowestLow(15, 2), lo40 = CalcLowestLow(40, 2);
   double c22 = iClose(_Symbol, PERIOD_D1, 22), c64 = iClose(_Symbol, PERIOD_D1, 64);
   double roc21 = (c22 > 0.0) ? (c1 / c22 - 1.0) : 0.0;
   double roc63 = (c64 > 0.0) ? (c1 / c64 - 1.0) : 0.0;
   double yz10 = CalcAnnualVol(10, 1), yz60 = CalcAnnualVol(60, 1);
   double sq = yz10 / MathMax(yz60, 0.05);
   double coilB = (sq < 0.85) ? 1.20 : ((sq > 1.65) ? 0.85 : 1.00);
   if(st == 0)
   {{
      if(c1 > hi20 && c1 > e50) {{ st = 1; ly = 1; ent = c1; tr = c1 - 3.4 * a14; }}
      else if(InpAllowShort && c1 < lo15 && c1 < e50 && roc21 < 0.0 && yz10 >= yz60 * 0.80) {{ st = -1; ly = 1; ent = c1; tr = c1 + 2.6 * a14; }}
   }}
   else if(st == 1)
   {{
      double trM = (ly <= 2) ? 3.4 : ((ly == 3) ? 3.1 : 2.8);
      tr = MathMax(tr, c1 - trM * a14);
      if(c1 < tr)
      {{
         if(InpAllowShort && c1 < lo15 && c1 < e50 && roc21 < 0.0) {{ st = -1; ly = 1; ent = c1; tr = c1 + 2.6 * a14; }}
         else {{ st = 0; ly = 0; }}
      }}
      else
      {{
         double gain = (c1 - ent) / a14;
         if(ly == 1 && gain >= 1.2 && c1 > s200) {{ ly = 2; tr = MathMax(tr, ent); }}
         else if(ly == 2 && gain >= 2.8 && c1 > hi55 && roc63 > 0.0) {{ ly = 3; tr = MathMax(tr, ent + 0.8 * a14); }}
         else if(ly == 3 && gain >= 5.0 && c1 > hi55 && roc63 > 0.15) {{ ly = 4; tr = MathMax(tr, ent + 1.8 * a14); }}
      }}
   }}
   else if(st == -1)
   {{
      double trM = (ly == 1) ? 2.6 : 2.3;
      tr = MathMin(tr, c1 + trM * a14);
      if(c1 > tr || c1 > e15)
      {{
         if(c1 > hi20 && c1 > e50) {{ st = 1; ly = 1; ent = c1; tr = c1 - 3.4 * a14; }}
         else {{ st = 0; ly = 0; }}
      }}
      else
      {{
         double gain = (ent - c1) / a14;
         if(ly == 1 && gain >= 1.5 && c1 < lo40 && c1 < s200) {{ ly = 2; tr = MathMin(tr, ent); }}
      }}
   }}
   double sTr = (st == 1) ? (((ly == 1) ? 0.95 : ((ly == 2) ? 1.80 : ((ly == 3) ? 2.65 : 3.45))) * coilB) : ((st == -1) ? ((ly == 1) ? -0.85 : -1.65) : 0.0);
   double hm34 = CalcHMA(34, 1), hm34p = CalcHMA(34, 2), hm89 = CalcHMA(89, 1);
   double boost = (sq < 0.85) ? 1.35 : ((sq > 1.65) ? 0.75 : 1.0);
   double sHm = (hm34 > hm34p && hm34 > hm89 && c1 > s150) ? (1.15 * boost) : ((InpAllowShort && hm34 < hm34p && hm34 < hm89 && c1 < s150) ? (-0.95 * boost) : ((hm34 > hm34p && c1 > s200) ? 0.65 : 0.0));
   double sMr = (c1 > s200 && (ibs < 0.18 || r2 < 12.0)) ? 0.85 : ((InpAllowShort && c1 < s200 && (ibs > 0.82 || r2 > 88.0)) ? -0.75 : 0.0);
   return MathMax(-2.80, MathMin(3.60, 0.65 * sTr + 0.45 * sHm + 0.45 * sMr));
}}"""

    if strat_id == "omni_eth_hybrid_d1":
        return f"""
double CalcWMA(int period, int shift)
{{
   double sum = 0.0, wsum = 0.0;
   for(int i = 0; i < period; i++)
   {{
      double c = iClose(_Symbol, PERIOD_D1, shift + i);
      double w = (double)(period - i);
      sum += c * w;
      wsum += w;
   }}
   return (wsum > 0.0) ? sum / wsum : iClose(_Symbol, PERIOD_D1, shift);
}}

double CalcHMA(int period, int shift)
{{
   int half = MathMax(2, period / 2);
   int sq   = MathMax(2, (int)MathRound(MathSqrt((double)period)));
   double sum = 0.0, wsum = 0.0;
   for(int i = 0; i < sq; i++)
   {{
      double raw = 2.0 * CalcWMA(half, shift + i) - CalcWMA(period, shift + i);
      double w = (double)(sq - i);
      sum += raw * w;
      wsum += w;
   }}
   return (wsum > 0.0) ? sum / wsum : iClose(_Symbol, PERIOD_D1, shift);
}}

double GetTargetSignal()
{{
   static int st = 0;
   static double ent = 0.0, pk = 0.0, tr = 0.0;
   static bool wasCoil = false;
   double c1 = iClose(_Symbol, PERIOD_D1, 1);
   double h1 = iHigh(_Symbol, PERIOD_D1, 1), l1 = iLow(_Symbol, PERIOD_D1, 1);
   double ibs = (h1 > l1) ? (c1 - l1) / (h1 - l1) : 0.5;
   double r2 = GetRSI(2, 1);
   double hi20 = CalcHighestHigh(20, 2), lo18 = CalcLowestLow(18, 2);
   double e20 = CalcEMA(20, 1), e50 = CalcEMA(50, 1), sm150 = CalcSMA(150, 1), s200 = CalcSMA(200, 1);
   double a14 = MathMax(GetATR(14, 1), 1e-9), a20 = MathMax(GetATR(20, 1), 1e-9);
   bool coil = false;
   for(int ck = 1; ck <= 5; ck++)
      if(CalcAnnualVol(10, ck) <= CalcAnnualVol(60, ck) * 0.92) coil = true;
   if(st == 0)
   {{
      if(c1 > hi20 && c1 > sm150 && e20 > e50) {{ st = 1; ent = c1; pk = c1; tr = c1 - 4.2 * a20; wasCoil = coil; }}
      else if(InpAllowShort && c1 < lo18 && c1 < sm150 && e20 < e50) {{ st = -1; ent = c1; pk = c1; tr = c1 + 3.0 * a20; wasCoil = coil; }}
   }}
   else if(st == 1)
   {{
      if(c1 > pk) pk = c1;
      tr = MathMax(tr, c1 - 4.2 * a20);
      if(c1 < tr) {{ st = 0; if(InpAllowShort && c1 < lo18 && c1 < sm150 && e20 < e50) {{ st = -1; ent = c1; pk = c1; tr = c1 + 3.0 * a20; wasCoil = coil; }} }}
   }}
   else if(st == -1)
   {{
      if(c1 < pk) pk = c1;
      tr = MathMin(tr, c1 + 3.0 * a20);
      if(c1 > tr) {{ st = 0; if(c1 > hi20 && c1 > sm150 && e20 > e50) {{ st = 1; ent = c1; pk = c1; tr = c1 - 4.2 * a20; wasCoil = coil; }} }}
   }}
   double sCl = 0.0;
   if(st == 1)
   {{
      double g = (c1 - ent) / a14, ddp = (pk - c1) / a14, cb = wasCoil ? 1.15 : 1.00;
      sCl = (g >= 5.5 && ddp < 2.2) ? (3.10 * cb) : ((g >= 2.8 && ddp < 2.4) ? (2.30 * cb) : ((g >= 1.1 && ddp < 2.8) ? (1.60 * cb) : (1.00 * cb)));
   }}
   else if(st == -1)
   {{
      double g = (ent - c1) / a14, ddp = (c1 - pk) / a14;
      sCl = (g >= 3.5 && ddp < 2.0) ? -2.05 : ((g >= 1.4 && ddp < 2.5) ? -1.35 : -0.85);
   }}
   double hm34 = CalcHMA(34, 1), hm34p = CalcHMA(34, 2), hm89 = CalcHMA(89, 1);
   double sq = CalcAnnualVol(10, 1) / MathMax(CalcAnnualVol(60, 1), 0.05);
   double boost = (sq < 0.85) ? 1.35 : ((sq > 1.65) ? 0.75 : 1.0);
   double sHm = (hm34 > hm34p && hm34 > hm89 && c1 > sm150) ? (1.15 * boost) : ((InpAllowShort && hm34 < hm34p && hm34 < hm89 && c1 < sm150) ? (-0.95 * boost) : ((hm34 > hm34p && c1 > s200) ? 0.65 : 0.0));
   double sMr = (c1 > s200 && (ibs < 0.18 || r2 < 12.0)) ? 0.75 : ((InpAllowShort && c1 < s200 && (ibs > 0.82 || r2 > 88.0)) ? -0.75 : 0.0);
   return MathMax(-2.60, MathMin(3.40, 0.65 * sCl + 0.40 * sHm + 0.40 * sMr));
}}"""

    if strat_id == "omni_ustec_hybrid_d1":
        return f"""
double GetTargetSignal()
{{
   static double mrPos = 0.0;
   double c1 = iClose(_Symbol, PERIOD_D1, 1);
   double h1 = iHigh(_Symbol, PERIOD_D1, 1), l1 = iLow(_Symbol, PERIOD_D1, 1), h2 = iHigh(_Symbol, PERIOD_D1, 2);
   double ibs = (h1 > l1) ? (c1 - l1) / (h1 - l1) : 0.5;
   double r2_1 = GetRSI(2, 1), r2_2 = GetRSI(2, 2);
   double crsi2 = 0.5 * (r2_1 + r2_2);
   double e10 = CalcEMA(10, 1), e20 = CalcEMA(20, 1), e30 = CalcEMA(30, 1), s200 = CalcSMA(200, 1);
   double c22 = iClose(_Symbol, PERIOD_D1, 22);
   double roc21 = (c22 > 0.0) ? (c1 / c22 - 1.0) : 0.0;
   double hi20 = CalcHighestHigh(20, 2), hi55 = CalcHighestHigh(55, 2), lo20 = CalcLowestLow(20, 2);
   bool calm = CalcAnnualVol(10, 1) <= CalcAnnualVol(60, 1) * 1.05;
   double sTr = 0.0;
   if(c1 > s200)
   {{
      if(ibs < 0.22 || crsi2 < 20.0) sTr = 2.65;
      else if(calm && c1 > hi55) sTr = 3.20;
      else if(calm && c1 > hi20) sTr = 2.40;
      else if(calm || c1 > e20) sTr = 1.65;
      else sTr = 1.00;
   }}
   else if(InpAllowShort && e10 < e30 && roc21 < 0.0 && ibs > 0.25 && r2_1 > 15.0)
      sTr = (c1 < lo20 || ibs > 0.75 || r2_1 > 80.0) ? -1.75 : -1.05;
   else if(c1 > e20 && ibs < 0.20)
      sTr = 0.65;
   if(mrPos == 0.0)
   {{
      if(c1 > s200 && (ibs < 0.22 || crsi2 < 22.0)) mrPos = 1.0;
   }}
   else if(c1 > h2 || ibs > 0.78) mrPos = 0.0;
   double base = 0.48 * sTr + 0.55 * mrPos;
   if(InpAllowShort && c1 < s200 && e10 < e30)
   {{
      if(roc21 < 0.0 && (ibs > 0.72 || r2_1 > 78.0)) base = MathMin(base, -1.75);
      else if(roc21 < -0.02 && ibs > 0.25 && r2_1 > 18.0) base = MathMin(base, -1.25);
   }}
   return MathMax(-2.20, MathMin(2.40, base));
}}"""

    # --- Swap-Free Apex-DNA Standalone 1:1 Strict Parity MQL5 Signal Generators ---
    hma_helpers_tf = """
double CalcWMA(int period, int shift)
{
   double sum = 0.0, wsum = 0.0;
   for(int i = 0; i < period; i++)
   {
      double c = iClose(_Symbol, InpTimeframe, shift + i);
      double w = (double)(period - i);
      sum += c * w;
      wsum += w;
   }
   return (wsum > 0.0) ? sum / wsum : iClose(_Symbol, InpTimeframe, shift);
}

double CalcHMA(int period, int shift)
{
   int half = MathMax(2, period / 2);
   int sq   = MathMax(2, (int)MathRound(MathSqrt((double)period)));
   double sum = 0.0, wsum = 0.0;
   for(int i = 0; i < sq; i++)
   {
      double raw = 2.0 * CalcWMA(half, shift + i) - CalcWMA(period, shift + i);
      double w = (double)(sq - i);
      sum += raw * w;
      wsum += w;
   }
   return (wsum > 0.0) ? sum / wsum : iClose(_Symbol, InpTimeframe, shift);
}
"""

    if strat_id == "apex_btc_h2_quad":
        return ar_helpers + """
int    g_aqE1St = 0, g_aqE1Cd = 0, g_aqSqzCd = 0;
double g_aqE1Ent = 0.0, g_aqE1Pk = 0.0, g_aqE1Tr = 0.0;
int    g_aqE3St = 0, g_aqE3Age = 0, g_aqE3Cd = 0;
double g_aqE3Ent = 0.0, g_aqE3Tr = 0.0;
int    g_aqE4St = 0, g_aqE4Age = 0, g_aqE4Cd = 0;
double g_aqE4Ent = 0.0, g_aqE4Tr = 0.0;

double GetTargetSignal()
{
   double c1 = iClose(_Symbol, InpTimeframe, 1), c2 = iClose(_Symbol, InpTimeframe, 2);
   double o1 = iOpen(_Symbol, InpTimeframe, 1);
   double h1 = iHigh(_Symbol, InpTimeframe, 1), l1 = iLow(_Symbol, InpTimeframe, 1);
   double a14 = MathMax(GetATR(14, 1), 1e-9), a20 = MathMax(GetATR(20, 1), 1e-9);
   double eCore = CalcEMA(400, 1), eD50 = CalcEMA(600, 1);
   double r19 = GetRSI(19, 1);
   double chop14 = CalcCHOP(14, 1);
   double adx14 = 0.0, pdi14 = 0.0, mdi14 = 0.0;
   CalcADX_Full(14, 1, adx14, pdi14, mdi14);
   MqlDateTime dtBar; TimeToStruct(iTime(_Symbol, InpTimeframe, 1), dtBar);
   bool isWknd = (dtBar.day_of_week == 0 || dtBar.day_of_week == 6);

   if(g_aqE1Cd > 0) g_aqE1Cd--;
   if(g_aqSqzCd > 0) g_aqSqzCd--;
   if(g_aqE3Cd > 0) g_aqE3Cd--;
   if(g_aqE4Cd > 0) g_aqE4Cd--;

   double lo6 = CalcLowestLow(6, 1);
   if((c1 - lo6) > 3.5 * a14 && c1 > c2 && (c1 - o1) > 1.0 * a14)
   {
      g_aqSqzCd = 12;
      if(g_aqE1St == -1) g_aqE1St = 0;
      if(g_aqE3St == -1) g_aqE3St = 0;
      if(g_aqE4St == -1) g_aqE4St = 0;
   }
   bool volStop = (c1 < (CalcHighestHigh(160, 2) - 6.0 * a14));

   if(g_aqE1St == 1)
   {
      if(c1 > g_aqE1Pk) g_aqE1Pk = c1;
      g_aqE1Tr = MathMax(g_aqE1Tr, c1 - 3.2 * a14);
      if(c1 < g_aqE1Tr) { g_aqE1St = 0; g_aqE1Cd = 6; }
   }
   else if(g_aqE1St == -1)
   {
      if(c1 < g_aqE1Pk) g_aqE1Pk = c1;
      g_aqE1Tr = MathMin(g_aqE1Tr, c1 + 3.0 * a14);
      if(c1 > g_aqE1Tr) { g_aqE1St = 0; g_aqE1Cd = 6; }
   }
   if(g_aqE1St == 0 && g_aqE1Cd == 0 && !isWknd)
   {
      if(c1 > eCore + 0.20 * a14 && c1 > eD50 && r19 < 72.0 && chop14 <= 55.0 && !volStop)
      { g_aqE1St = 1; g_aqE1Ent = c1; g_aqE1Pk = c1; g_aqE1Tr = c1 - 3.2 * a14; }
      else if(InpAllowShort && g_aqSqzCd == 0 && c1 < eCore - 0.20 * a14 && c1 < eD50 && r19 > 28.0 && chop14 <= 55.0)
      { g_aqE1St = -1; g_aqE1Ent = c1; g_aqE1Pk = c1; g_aqE1Tr = c1 + 3.0 * a14; }
   }
   int e1Layer = 0; double e1W = 0.0;
   if(g_aqE1St == 1)
   {
      double g = (c1 - g_aqE1Ent) / a14, ddp = (g_aqE1Pk - c1) / a14;
      bool fr = (g_aqE1Tr >= g_aqE1Ent);
      if(g >= 5.5 && fr && ddp < 2.2 && chop14 <= 55.0) { e1Layer = 3; e1W = 2.45; }
      else if(g >= 2.2 && (fr || g >= 2.8) && ddp < 2.4 && chop14 <= 55.0) { e1Layer = 2; e1W = 1.75; }
      else { e1Layer = 1; e1W = 1.05; }
   }
   else if(g_aqE1St == -1)
   {
      double g = (g_aqE1Ent - c1) / a14, ddp = (c1 - g_aqE1Pk) / a14;
      bool fr = (g_aqE1Tr <= g_aqE1Ent);
      if(g >= 3.5 && fr && ddp < 2.0) { e1Layer = 2; e1W = -1.65; }
      else { e1Layer = 1; e1W = -1.00; }
   }

   if(g_aqE3St == 1)
   {
      g_aqE3Age++;
      if((c1 - g_aqE3Ent) >= 1.2 * a20) g_aqE3Tr = MathMax(g_aqE3Tr, c1 - 2.4 * a20);
      if(c1 < g_aqE3Tr || (g_aqE3Age >= 16 && (c1 - g_aqE3Ent) < 0.3 * a20)) { g_aqE3St = 0; g_aqE3Cd = 6; }
   }
   else if(g_aqE3St == -1)
   {
      g_aqE3Age++;
      if((g_aqE3Ent - c1) >= 1.2 * a20) g_aqE3Tr = MathMin(g_aqE3Tr, c1 + 2.2 * a20);
      if(c1 > g_aqE3Tr || (g_aqE3Age >= 16 && (g_aqE3Ent - c1) < 0.3 * a20)) { g_aqE3St = 0; g_aqE3Cd = 6; }
   }
   if(g_aqE3St == 0 && g_aqE3Cd == 0 && !isWknd && chop14 <= 52.0 && (h1 - l1) <= 2.8 * a20)
   {
      bool sqzP = false;
      for(int s = 3; s <= 8; s++)
      {
         double bm = 0.0, bu = 0.0, bl = 0.0;
         CalcBB_Bands(20, 2.0, s, bm, bu, bl);
         double ke = CalcEMA(20, s), ka = GetATR(20, s);
         if(bu < ke + 1.8 * ka && bl > ke - 1.8 * ka) { sqzP = true; break; }
      }
      if(sqzP)
      {
         double hi9 = CalcHighestHigh(9, 2), lo9 = CalcLowestLow(9, 2);
         if(c1 > hi9 && c1 > o1 && c1 > eD50 && !volStop)
         { g_aqE3St = 1; g_aqE3Ent = c1; g_aqE3Tr = c1 - 2.4 * a20; g_aqE3Age = 0; }
         else if(InpAllowShort && g_aqSqzCd == 0 && c1 < lo9 && c1 < o1 && c1 < eD50)
         { g_aqE3St = -1; g_aqE3Ent = c1; g_aqE3Tr = c1 + 2.2 * a20; g_aqE3Age = 0; }
      }
   }

   if(g_aqE4St == 1)
   {
      g_aqE4Age++;
      if((c1 - g_aqE4Ent) >= 1.2 * a14) g_aqE4Tr = MathMax(g_aqE4Tr, c1 - 2.6 * a14);
      if(c1 < g_aqE4Tr || (g_aqE4Age >= 20 && (c1 - g_aqE4Ent) < 0.25 * a14)) { g_aqE4St = 0; g_aqE4Cd = 6; }
   }
   else if(g_aqE4St == -1)
   {
      g_aqE4Age++;
      if((g_aqE4Ent - c1) >= 1.2 * a14) g_aqE4Tr = MathMin(g_aqE4Tr, c1 + 2.4 * a14);
      if(c1 > g_aqE4Tr || (g_aqE4Age >= 20 && (g_aqE4Ent - c1) < 0.25 * a14)) { g_aqE4St = 0; g_aqE4Cd = 6; }
   }
   if(g_aqE4St == 0 && g_aqE4Cd == 0 && !isWknd && adx14 >= 24.0 && chop14 <= 52.0 && (h1 - l1) <= 2.8 * a14)
   {
      double hi18 = CalcHighestHigh(18, 2), lo18 = CalcLowestLow(18, 2);
      if(c1 > hi18 && c1 > o1 && pdi14 > mdi14 && c1 > eD50 && !volStop)
      { g_aqE4St = 1; g_aqE4Ent = c1; g_aqE4Tr = c1 - 2.6 * a14; g_aqE4Age = 0; }
      else if(InpAllowShort && g_aqSqzCd == 0 && c1 < lo18 && c1 < o1 && mdi14 > pdi14 && c1 < eD50)
      { g_aqE4St = -1; g_aqE4Ent = c1; g_aqE4Tr = c1 + 2.4 * a14; g_aqE4Age = 0; }
   }

   double asBuy  = (g_aqE1St <= 0) ? 1.30 : ((e1Layer >= 2) ? 0.55 : 0.90);
   double asSell = (g_aqE1St >= 0) ? 1.20 : 0.60;
   double e3W = (g_aqE3St == 1) ? (0.75 * asBuy) : ((g_aqE3St == -1) ? (-0.65 * asSell) : 0.0);
   double e4W = (g_aqE4St == 1) ? (0.65 * asBuy) : ((g_aqE4St == -1) ? (-0.55 * asSell) : 0.0);
   return MathMax(-2.50, MathMin(3.30, e1W + e3W + e4W));
}"""

    if strat_id == "apex_eth_h4_quad":
        return ar_helpers + hma_helpers_tf + """
int    g_eqCoreDir = 0, g_eqE3St = 0, g_eqE3Age = 0, g_eqSqzCd = 0;
double g_eqCoreEnt = 0.0, g_eqCorePk = 0.0, g_eqE3Ent = 0.0, g_eqE3Tr = 0.0;

double GetTargetSignal()
{
   double c1 = iClose(_Symbol, InpTimeframe, 1), c2 = iClose(_Symbol, InpTimeframe, 2);
   double o1 = iOpen(_Symbol, InpTimeframe, 1);
   double h1 = iHigh(_Symbol, InpTimeframe, 1), l1 = iLow(_Symbol, InpTimeframe, 1);
   double l2 = iLow(_Symbol, InpTimeframe, 2), l3 = iLow(_Symbol, InpTimeframe, 3);
   double a14 = MathMax(GetATR(14, 1), 1e-9), a20 = MathMax(GetATR(20, 1), 1e-9);
   double hmF = CalcHMA(120, 1), hmFp = CalcHMA(120, 2), hmS = CalcHMA(300, 1);
   double eMac = CalcEMA(360, 1), sMac = CalcSMA(720, 1);
   double chop14 = CalcCHOP(14, 1), r3 = GetRSI(3, 1);
   double adx14 = 0.0, pdi14 = 0.0, mdi14 = 0.0;
   CalcADX_Full(14, 1, adx14, pdi14, mdi14);
   MqlDateTime dtBar; TimeToStruct(iTime(_Symbol, InpTimeframe, 1), dtBar);
   bool isWknd = (dtBar.day_of_week == 0 || dtBar.day_of_week == 6);

   if(g_eqSqzCd > 0) g_eqSqzCd--;
   double lo3 = MathMin(l1, MathMin(l2, l3));
   if((c1 - lo3) > 3.8 * a14 && c1 > c2 && (c1 - o1) > 1.0 * a14)
   {
      g_eqSqzCd = 6;
      if(g_eqE3St == -1) g_eqE3St = 0;
   }

   bool strongBull = (hmF > hmFp && hmF > hmS && c1 > eMac && c1 > sMac);
   bool mildBull   = (hmF > hmFp && c1 > sMac);
   bool strongBear = (InpAllowShort && hmF < hmFp && hmF < hmS && c1 < eMac && c1 < sMac);
   bool mildBear   = (InpAllowShort && hmF < hmFp && c1 < eMac && c1 < sMac && adx14 >= 20.0);
   int rawDir = (strongBull || mildBull) ? 1 : (((strongBear || mildBear) && g_eqSqzCd == 0) ? -1 : 0);
   if(rawDir != g_eqCoreDir) { g_eqCoreDir = rawDir; g_eqCoreEnt = c1; g_eqCorePk = c1; }
   else if(g_eqCoreDir == 1 && c1 > g_eqCorePk) g_eqCorePk = c1;
   else if(g_eqCoreDir == -1 && c1 < g_eqCorePk) g_eqCorePk = c1;

   int e1Layer = 0; double e1W = 0.0;
   if(g_eqCoreDir == 1)
   {
      double g = (c1 - g_eqCoreEnt) / a14, ddp = (g_eqCorePk - c1) / a14;
      if(!strongBull) { e1Layer = 1; e1W = 0.70; }
      else if(g >= 5.5 && ddp < 2.2 && chop14 <= 58.0) { e1Layer = 3; e1W = 2.65; }
      else if(g >= 2.5 && ddp < 2.4 && chop14 <= 58.0) { e1Layer = 2; e1W = 1.90; }
      else { e1Layer = 1; e1W = 1.15; }
   }
   else if(g_eqCoreDir == -1)
   {
      double g = (g_eqCoreEnt - c1) / a14, ddp = (c1 - g_eqCorePk) / a14;
      if(strongBear && g >= 4.0 && ddp < 2.0 && chop14 <= 58.0) { e1Layer = 3; e1W = -2.60; }
      else if(strongBear && g >= 1.8 && ddp < 2.4) { e1Layer = 2; e1W = -1.80; }
      else { e1Layer = 1; e1W = -1.20; }
   }

   if(g_eqE3St == 1)
   {
      g_eqE3Age++;
      if((c1 - g_eqE3Ent) >= 1.2 * a20) g_eqE3Tr = MathMax(g_eqE3Tr, c1 - 3.0 * a20);
      if(c1 < g_eqE3Tr || (g_eqE3Age >= 10 && (c1 - g_eqE3Ent) < 0.35 * a20)) g_eqE3St = 0;
   }
   else if(g_eqE3St == -1)
   {
      g_eqE3Age++;
      if((g_eqE3Ent - c1) >= 1.2 * a20) g_eqE3Tr = MathMin(g_eqE3Tr, c1 + 2.6 * a20);
      if(c1 > g_eqE3Tr || (g_eqE3Age >= 10 && (g_eqE3Ent - c1) < 0.35 * a20)) g_eqE3St = 0;
   }
   if(g_eqE3St == 0 && !isWknd && chop14 <= 56.0 && (h1 - l1) <= 2.8 * a20)
   {
      bool sqzP = false;
      for(int s = 3; s <= 8; s++)
      {
         double bm = 0.0, bu = 0.0, bl = 0.0;
         CalcBB_Bands(20, 2.0, s, bm, bu, bl);
         double ke = CalcEMA(20, s), ka = GetATR(20, s);
         if(bu < ke + 1.8 * ka && bl > ke - 1.8 * ka) { sqzP = true; break; }
      }
      if(sqzP)
      {
         double hi12 = CalcHighestHigh(12, 2), lo12 = CalcLowestLow(12, 2);
         if(c1 > hi12 && c1 > o1 && c1 > eMac)
         { g_eqE3St = 1; g_eqE3Ent = c1; g_eqE3Tr = c1 - 3.0 * a20; g_eqE3Age = 0; }
         else if(InpAllowShort && g_eqSqzCd == 0 && c1 < lo12 && c1 < o1 && c1 < eMac)
         { g_eqE3St = -1; g_eqE3Ent = c1; g_eqE3Tr = c1 + 2.6 * a20; g_eqE3Age = 0; }
      }
   }

   double asB = (g_eqCoreDir <= 0) ? 1.30 : ((e1Layer >= 2) ? 0.50 : 0.85);
   double asS = (g_eqCoreDir >= 0) ? 1.25 : ((e1Layer >= 2) ? 0.50 : 0.85);
   double e3W = (g_eqE3St == 1) ? (0.95 * asB) : ((g_eqE3St == -1) ? (-1.10 * asS) : 0.0);
   double e4W = (g_eqCoreDir == 1 && r3 < 15.0) ? 0.45 : ((InpAllowShort && g_eqCoreDir == -1 && r3 > 85.0 && g_eqSqzCd == 0) ? -0.55 : 0.0);
   return MathMax(-2.80, MathMin(3.35, e1W + e3W + e4W));
}"""

    if strat_id == "apex_bnb_d1_ens":
        return ar_helpers + hma_helpers_tf + """
int    g_dnSt[4] = {0, 0, 0, 0};
double g_dnTr[4] = {0.0, 0.0, 0.0, 0.0};

double GetTargetSignal()
{
   double bearScale = 1.20;
   double c1 = iClose(_Symbol, InpTimeframe, 1);
   double a14 = MathMax(GetATR(14, 1), 1e-9);
   double e20 = CalcEMA(20, 1), e50 = CalcEMA(50, 1), s150 = CalcSMA(150, 1);
   double hm34 = CalcHMA(34, 1), hm34p = CalcHMA(34, 2), hm89 = CalcHMA(89, 1);
   double chop14 = CalcCHOP(14, 1);
   double yz10 = CalcAnnualVol(10, 1), yz60 = CalcAnnualVol(60, 1);
   int lbs[4] = {10, 20, 40, 80};
   double tot = 0.0;
   for(int k = 0; k < 4; k++)
   {
      int L = lbs[k];
      double hi = CalcHighestHigh(L, 2), lo = CalcLowestLow(L, 2);
      int st = g_dnSt[k];
      if(st == 1)
      {
         g_dnTr[k] = MathMax(g_dnTr[k], c1 - 3.6 * a14);
         if(c1 < g_dnTr[k] || c1 < lo)
         {
            st = (InpAllowShort && c1 < lo && c1 < e50) ? -1 : 0;
            g_dnTr[k] = c1 + 2.8 * a14;
         }
      }
      else if(st == -1)
      {
         g_dnTr[k] = MathMin(g_dnTr[k], c1 + 2.8 * a14);
         if(c1 > g_dnTr[k] || c1 > hi)
         {
            st = (c1 > hi && c1 > e50) ? 1 : 0;
            g_dnTr[k] = c1 - 3.6 * a14;
         }
      }
      else
      {
         if(c1 > hi && c1 > e50 && chop14 <= 58.0) { st = 1; g_dnTr[k] = c1 - 3.6 * a14; }
         else if(InpAllowShort && c1 < lo && c1 < e50 && chop14 <= 58.0) { st = -1; g_dnTr[k] = c1 + 2.8 * a14; }
      }
      g_dnSt[k] = st;
      tot += (st == 1) ? 1.0 : ((st == -1) ? (-1.0 * bearScale) : 0.0);
   }
   double avg = tot / 4.0;
   double e1 = (avg >= 0.99) ? 2.60 : ((avg <= -0.95 * bearScale) ? (-2.15 * bearScale) : (avg * 1.85));
   double sq = yz10 / MathMax(yz60, 0.05);
   double boost = (sq < 0.85) ? 1.28 : ((sq > 1.65) ? 0.78 : 1.0);
   double e2 = 0.0;
   if(hm34 > hm34p && hm34 > hm89 && c1 > s150) e2 = 1.20 * boost;
   else if(InpAllowShort && hm34 < hm34p && hm34 < hm89 && c1 < s150) e2 = -1.15 * boost * bearScale;
   else if(InpAllowShort && hm34 < hm34p && c1 < e20 && e20 < e50) e2 = -0.65 * bearScale;
   return MathMax(-2.65, MathMin(3.30, 0.62 * e1 + 0.45 * e2));
}"""

    if strat_id == "apex_xau_h2_penta":
        return ar_helpers + """
int    g_xpKcSt = 0, g_xpBrkSt = 0, g_xpSqSt = 0;
double g_xpKcTr = 0.0, g_xpBrkTr = 0.0, g_xpSqTr = 0.0;

double GetTargetSignal()
{
   double c1 = iClose(_Symbol, InpTimeframe, 1), o1 = iOpen(_Symbol, InpTimeframe, 1);
   double h1 = iHigh(_Symbol, InpTimeframe, 1), l1 = iLow(_Symbol, InpTimeframe, 1);
   double h2 = iHigh(_Symbol, InpTimeframe, 2), l2 = iLow(_Symbol, InpTimeframe, 2);
   double a20 = MathMax(GetATR(20, 1), 1e-9), a20p = MathMax(GetATR(20, 2), 1e-9);
   double e48 = CalcEMA(48, 1), e48p = CalcEMA(48, 2);
   double e360 = CalcEMA(360, 1), e400 = CalcEMA(400, 1);
   double chop20 = CalcCHOP(20, 1);
   double adx14 = 0.0, pdi14 = 0.0, mdi14 = 0.0;
   CalcADX_Full(14, 1, adx14, pdi14, mdi14);

   // Sub-engine 1: ar_keltner_chop_xau_h2
   double kcU = e48 + 1.6 * a20, kcL = e48 - 1.6 * a20;
   double kcU1 = e48p + 1.6 * a20p, kcL1 = e48p - 1.6 * a20p;
   if(g_xpKcSt == 0)
   {
      if(chop20 >= 46.0 && adx14 <= 30.0)
      {
         if(l2 < kcL1 && c1 > kcL && c1 > o1 && c1 > e360) { g_xpKcSt = 1; g_xpKcTr = c1 - 4.5 * a20; }
         else if(InpAllowShort && h2 > kcU1 && c1 < kcU && c1 < o1 && c1 < e360) { g_xpKcSt = -1; g_xpKcTr = c1 + 3.2 * a20; }
      }
   }
   else if(g_xpKcSt == 1)
   {
      g_xpKcTr = MathMax(g_xpKcTr, c1 - 4.5 * a20);
      if(c1 < g_xpKcTr) g_xpKcSt = 0;
   }
   else
   {
      g_xpKcTr = MathMin(g_xpKcTr, c1 + 3.2 * a20);
      if(c1 > g_xpKcTr) g_xpKcSt = 0;
   }
   double sKc = (g_xpKcSt == 1) ? 1.25 : ((g_xpKcSt == -1 && InpAllowShort) ? -0.95 : 0.0);

   // Sub-engine 2: mtf_xau_h2_brk_ls (Hi90 / Lo60 / EMA400 / 5.2 & 4.0 ATR20)
   double hi90 = CalcHighestHigh(90, 2), lo60 = CalcLowestLow(60, 2);
   if(g_xpBrkSt == 0)
   {
      if(c1 > hi90 && c1 > e400) { g_xpBrkSt = 1; g_xpBrkTr = c1 - 5.2 * a20; }
      else if(InpAllowShort && c1 < lo60 && c1 < e400) { g_xpBrkSt = -1; g_xpBrkTr = c1 + 4.0 * a20; }
   }
   else if(g_xpBrkSt == 1)
   {
      g_xpBrkTr = MathMax(g_xpBrkTr, c1 - 5.2 * a20);
      if(c1 < g_xpBrkTr)
      {
         if(InpAllowShort && c1 < lo60 && c1 < e400) { g_xpBrkSt = -1; g_xpBrkTr = c1 + 4.0 * a20; }
         else g_xpBrkSt = 0;
      }
   }
   else
   {
      g_xpBrkTr = MathMin(g_xpBrkTr, c1 + 4.0 * a20);
      if(c1 > g_xpBrkTr)
      {
         if(c1 > hi90 && c1 > e400) { g_xpBrkSt = 1; g_xpBrkTr = c1 - 5.2 * a20; }
         else g_xpBrkSt = 0;
      }
   }
   double sBrk = (g_xpBrkSt == 1) ? 1.25 : ((g_xpBrkSt == -1 && InpAllowShort) ? -0.95 : 0.0);

   // Sub-engine 3: Strictly prior TTM Squeeze (s=2..7 => shifts 3..8, Don14, EMA400)
   if(g_xpSqSt == 1)
   {
      g_xpSqTr = MathMax(g_xpSqTr, c1 - 4.4 * a20);
      if(c1 < g_xpSqTr) g_xpSqSt = 0;
   }
   else if(g_xpSqSt == -1)
   {
      g_xpSqTr = MathMin(g_xpSqTr, c1 + 3.4 * a20);
      if(c1 > g_xpSqTr) g_xpSqSt = 0;
   }
   if(g_xpSqSt == 0 && (h1 - l1) <= 2.6 * a20)
   {
      bool sqzP = false;
      for(int s = 3; s <= 8; s++)
      {
         double bm = 0.0, bu = 0.0, bl = 0.0;
         CalcBB_Bands(20, 2.0, s, bm, bu, bl);
         double ke = CalcEMA(20, s), ka = GetATR(20, s);
         if(bu < ke + 1.8 * ka && bl > ke - 1.8 * ka) { sqzP = true; break; }
      }
      if(sqzP)
      {
         double hi14 = CalcHighestHigh(14, 2), lo14 = CalcLowestLow(14, 2);
         if(c1 > hi14 && c1 > o1 && c1 > e400) { g_xpSqSt = 1; g_xpSqTr = c1 - 4.4 * a20; }
         else if(InpAllowShort && c1 < lo14 && c1 < o1 && c1 < e400) { g_xpSqSt = -1; g_xpSqTr = c1 + 3.4 * a20; }
      }
   }
   double sqW = (g_xpSqSt == 1) ? 0.90 : ((g_xpSqSt == -1 && InpAllowShort) ? -0.80 : 0.0);
   return MathMax(-2.20, MathMin(3.10, 0.72 * sKc + 0.65 * sBrk + 0.45 * sqW));
}"""

    return """
double GetTargetSignal()
{
   return 0.0;
}"""


def check_mql5_braces(code: str) -> bool:
    bal_b = 0
    bal_p = 0
    for ch in code:
        if ch == "{":
            bal_b += 1
        elif ch == "}":
            bal_b -= 1
        elif ch == "(":
            bal_p += 1
        elif ch == ")":
            bal_p -= 1
        if bal_b < 0 or bal_p < 0:
            return False
    return bal_b == 0 and bal_p == 0


def _sleeve_hmr_lev(sym: str) -> float:
    if sym in ("BTCUSD", "ETHUSD", "BNBUSD", "SOLUSD", "XRPUSD", "UKOIL", "USOIL", "XNGUSD"):
        return 50.0
    if sym in ("XAUUSD", "XAUAUD", "XAUAUD_CME", "XPTUSD", "USTEC", "US500"):
        return 100.0
    if sym in ("NVDA", "LLY"):
        return 20.0
    return 200.0


def _exness_mql5_bpy(sym: str, tf: str) -> float:
    if tf == "D1":
        return 252.0
    if tf == "W1":
        return 52.0
    if sym in ("BTCUSD", "ETHUSD", "XRPUSD", "BNBUSD", "SOLUSD"):
        return {"M30": 17520.0, "H1": 8760.0, "H2": 4380.0, "H4": 2190.0}.get(tf, 252.0)
    return {"M30": 11600.0, "H1": 5800.0, "H2": 2900.0, "H4": 1450.0}.get(tf, 252.0)


def _generate_multi_asset_mql5(
    spec: dict[str, Any],
    tier: dict[str, Any],
    capital: float,
    account_type: str,
    leverage: int,
    swap_free: bool,
    magic: int,
) -> tuple[str, str]:
    sleeves = spec.get("sleeves", [])
    k = len(sleeves)
    t1, t2, t3 = [abs(x) * 100.0 for x in tier["dd_tiers"]]
    m1, m2, m3 = tier["dd_mults"]
    use_yz_str = "true" if spec.get("use_yz", True) else "false"
    use_fast_str = "true" if tier.get("use_fast_vol", False) else "false"
    max_trade_risk_pct = float(tier.get("max_trade_risk_pct", 16.0 if tier["target_vol"] >= 0.45 else 8.0))
    fname = f"AlphaVault_IL_{spec['id']}_{tier['id']}.mq5"
    acct_note = "Standard Cent, 1 USD = 100 USC" if account_type == "cent" else "Standard / Pro / Raw"
    sleeve_vol_pct = (tier["target_vol"] * 100.0) / (k ** 0.50)
    sleeve_max_lev = tier["max_lev"] / (k ** 0.35)

    sym_inputs = "\n".join(
        f'input string InpSleeveSymbol_{idx} = "{sl.get("mql5_symbol", sl["symbol"])}"; // Sleeve {idx + 1}: {sl["label"]}'
        + (" | non-Exness try XBRUSD or BRENT" if sl.get("mql5_symbol", sl["symbol"]) == "UKOIL" else "")
        for idx, sl in enumerate(sleeves)
    )
    wts_list = [float(sl.get("risk_wt", 1.0)) for sl in sleeves]
    use_custom_wt = any(abs(w - 1.0) > 1e-6 for w in wts_list)
    wt_norm_l2 = math.sqrt(sum(w * w for w in wts_list)) if use_custom_wt else (k ** 0.50)
    wt_norm_l1 = sum(wts_list) if use_custom_wt else float(k)

    init_defs = "\n".join(
        f'   g_slvId[{idx}] = "{sl["id"]}"; g_slvSym[{idx}] = ResolveBrokerSymbol(InpSleeveSymbol_{idx}); '
        f'g_slvTF[{idx}] = {TF_META.get(sl["tf"], TF_META["D1"])["mt5_period"]}; '
        f'g_slvBPY[{idx}] = {_exness_mql5_bpy(sl.get("mql5_symbol", sl["symbol"]), sl["tf"]):.1f}; '
        f'g_slvSLMult[{idx}] = {float(sl.get("sl_atr", spec["sl_atr"])):.2f}; '
        f'g_slvHMR[{idx}] = {_sleeve_hmr_lev(sl.get("mql5_symbol", sl["symbol"])):.1f}; '
        f'g_slvWt[{idx}] = {float(sl.get("risk_wt", 1.0)):.4f}; '
        f'g_slvMaxSp[{idx}] = {MAX_SPREAD_PTS.get(sl.get("mql5_symbol", sl["symbol"]), MAX_SPREAD_PTS.get(sl["symbol"], 500))}; '
        f'g_slvMagic[{idx}] = InpMagicNumber + {idx * 10}; '
        f'g_lastBarTime[{idx}] = 0;'
        for idx, sl in enumerate(sleeves)
    )
    slv_summary = " + ".join(f"{sl.get('mql5_symbol', sl['symbol'])} {sl['tf']}" for sl in sleeves)

    code = f"""//+------------------------------------------------------------------+
//| {fname}
//| AlphaVault MT5 Multi-Asset Audit-DNA Master EA v1.50             |
//| Strategy : {spec['name']}
//| Sleeves  : {slv_summary}
//| Tier     : {tier['label']} | PortVol {tier['target_vol']*100:.0f}% | SleeveVol {sleeve_vol_pct:.1f}%
//| Parity   : v1.50 Strict Wilder ATR/RSI/ADX, Full H4 Engines,      |
//|            Own-Margin Cap, SL Sync, Spread Retry, Global DD Brake|
//| Account  : {acct_note} | Ref Capital {capital:,.0f} USD | Lev 1:{leverage}
//+------------------------------------------------------------------+
#property copyright "AlphaVault Quant Lab"
#property version   "1.50"
#property strict

#define AV_SLEEVE_COUNT {k}

#include <Trade\\Trade.mqh>
CTrade trade;

//--- Inputs
input group "=== 1. Portfolio Compounding & Global DD Brake ==="
input ENUM_TIMEFRAMES InpTimeframe = PERIOD_D1;                    // Master Chart Reference TF
input double InpTargetVolPct     = {tier['target_vol']*100.0:.1f}; // Portfolio Target Annual Vol (%)
input double InpMaxLeverage      = {tier['max_lev']:.2f};          // Portfolio Max Effective Leverage
input double InpMaxMarginPct     = {tier['margin_cap_pct']:.1f};   // Portfolio Max Used Margin (% Equity)
input double InpHMRMaxLeverage   = 50.0;                           // Default Shadow HMR Leverage Floor
input double InpMaxTradeRiskPct  = {max_trade_risk_pct:.1f};       // Max ATR-SL Risk Per Sleeve Trade (%)
input double InpDailyLossLimitPct= {tier['daily_loss_pct']:.1f};   // Daily Equity Loss Kill Switch (%)
input double InpDDTier1Pct       = {t1:.1f};                       // Global DD Tier 1 Brake (%)
input double InpDDTier2Pct       = {t2:.1f};                       // Global DD Tier 2 Brake (%)
input double InpDDTier3Pct       = {t3:.1f};                       // Global DD Tier 3 Brake (%)
input double InpDDMult1          = {m1:.2f};                       // Lot Mult at Tier 1
input double InpDDMult2          = {m2:.2f};                       // Lot Mult at Tier 2
input double InpDDMult3          = {m3:.2f};                       // Lot Mult at Tier 3

input group "=== 2. Execution & Multi-Symbol Sleeves ==="
input bool   InpAllowShort       = true;                           // Allow Short Positions
input bool   InpUseYangZhangVol  = {use_yz_str};                   // Use Yang-Zhang OHLC Vol Estimator
input bool   InpUseFastCrashVol  = {use_fast_str};                 // Fast Crash Shield max Vol10/Vol20
input double InpSL_ATRMult       = {spec['sl_atr']:.2f};           // Default SL Fallback x ATR14
input double InpRebalInertia     = 0.25;                           // Rebalance Inertia Threshold 25%
input int    InpMaxSpreadPoints  = 8500;                           // Fallback Spread Cap points
input int    InpMagicNumber      = {magic};                        // Base Magic Number + idx*10
input bool   InpExnessSwapFree   = {"true" if swap_free else "false"}; // Exness Extended Swap-Free Flag
{sym_inputs}

//--- Runtime State
string          g_slvId[AV_SLEEVE_COUNT];
string          g_slvSym[AV_SLEEVE_COUNT];
ENUM_TIMEFRAMES g_slvTF[AV_SLEEVE_COUNT];
double          g_slvBPY[AV_SLEEVE_COUNT];
double          g_slvSLMult[AV_SLEEVE_COUNT];
double          g_slvHMR[AV_SLEEVE_COUNT];
double          g_slvWt[AV_SLEEVE_COUNT];
int             g_slvMaxSp[AV_SLEEVE_COUNT];
int             g_slvMagic[AV_SLEEVE_COUNT];
datetime        g_lastBarTime[AV_SLEEVE_COUNT];
int             g_stDir[AV_SLEEVE_COUNT];
double          g_stEnt[AV_SLEEVE_COUNT];
double          g_stPk[AV_SLEEVE_COUNT];
double          g_stTr[AV_SLEEVE_COUNT];
bool            g_stCoil[AV_SLEEVE_COUNT];
double          g_slvLastSig[AV_SLEEVE_COUNT];
bool            g_slvPending[AV_SLEEVE_COUNT];
int             g_stLayer[AV_SLEEVE_COUNT];
int             g_stCd[AV_SLEEVE_COUNT];
double          g_stLastAdd[AV_SLEEVE_COUNT];
bool            g_stDip[AV_SLEEVE_COUNT];
int             g_stReg[AV_SLEEVE_COUNT];
int             g_stDwell[AV_SLEEVE_COUNT];
int             g_stPanic[AV_SLEEVE_COUNT];
int             g_stAuxSt[AV_SLEEVE_COUNT];
int             g_stAuxMode[AV_SLEEVE_COUNT];
int             g_stWash[AV_SLEEVE_COUNT];
double          g_stAuxTr[AV_SLEEVE_COUNT];
double          g_stHmEq[AV_SLEEVE_COUNT];
double          g_stHmHwm[AV_SLEEVE_COUNT];
double          g_stPrevW[AV_SLEEVE_COUNT];
int             g_stCd2[AV_SLEEVE_COUNT];
int             g_stCd3[AV_SLEEVE_COUNT];
int             g_stCd4[AV_SLEEVE_COUNT];
int             g_stAuxSt2[AV_SLEEVE_COUNT];
int             g_stAge[AV_SLEEVE_COUNT];
int             g_stAge2[AV_SLEEVE_COUNT];
double          g_stEnt2[AV_SLEEVE_COUNT];
double          g_stEnt3[AV_SLEEVE_COUNT];
double          g_stAuxTr2[AV_SLEEVE_COUNT];
int             g_stDirArr[AV_SLEEVE_COUNT][4];
double          g_stTrArr[AV_SLEEVE_COUNT][4];
bool            g_useCustomWt = {"true" if use_custom_wt else "false"};
double          g_wtNormL2    = {wt_norm_l2:.6f};
double          g_wtNormL1    = {wt_norm_l1:.6f};
double          g_hwmEquity  = 0.0;
double          g_dayStartEq = 0.0;
int             g_lastDayKey = -1;

string ResolveBrokerSymbol(string baseSym)
{{
   string suffixes[5] = {{"", "m", "c", ".m", "_m"}};
   for(int i = 0; i < 5; i++)
   {{
      string cand = baseSym + suffixes[i];
      if(SymbolSelect(cand, true))
      {{
         double pt = SymbolInfoDouble(cand, SYMBOL_POINT);
         if(pt > 0.0) return cand;
      }}
   }}
   Print("[AlphaVault] WARNING: symbol not found in Market Watch: ", baseSym);
   return baseSym;
}}

int OnInit()
{{
   trade.SetDeviationInPoints(50);
   g_hwmEquity = AccountInfoDouble(ACCOUNT_EQUITY);
   g_dayStartEq = g_hwmEquity;
   for(int i = 0; i < AV_SLEEVE_COUNT; i++)
   {{
      g_stDir[i] = 0; g_stEnt[i] = 0.0; g_stPk[i] = 0.0; g_stTr[i] = 0.0; g_stCoil[i] = false;
      g_slvLastSig[i] = 0.0; g_slvPending[i] = false;
      g_stLayer[i] = 0; g_stCd[i] = 0; g_stLastAdd[i] = 0.0; g_stDip[i] = false;
      g_stReg[i] = 0; g_stDwell[i] = 0; g_stPanic[i] = 0;
      g_stAuxSt[i] = 0; g_stAuxMode[i] = 0; g_stWash[i] = 999; g_stAuxTr[i] = 0.0;
      g_stHmEq[i] = 1.0; g_stHmHwm[i] = 1.0; g_stPrevW[i] = 0.0;
      g_stCd2[i] = 0; g_stCd3[i] = 0; g_stCd4[i] = 0;
      g_stAuxSt2[i] = 0; g_stAge[i] = 0; g_stAge2[i] = 0;
      g_stEnt2[i] = 0.0; g_stEnt3[i] = 0.0; g_stAuxTr2[i] = 0.0;
      for(int k = 0; k < 4; k++) {{ g_stDirArr[i][k] = 0; g_stTrArr[i][k] = 0.0; }}
   }}
{init_defs}
   Print("[AlphaVault] Master Multi-Asset EA Ready: {spec['id']} | Tier={tier['id']} | Sleeves=", AV_SLEEVE_COUNT);
   return(INIT_SUCCEEDED);
}}

void OnDeinit(const int reason)
{{
}}

double CalcSMA_Sym(string sym, ENUM_TIMEFRAMES tf, int period, int shift)
{{
   double sum = 0.0;
   for(int i = 0; i < period; i++) sum += iClose(sym, tf, shift + i);
   return sum / (double)MathMax(1, period);
}}

double CalcEMA_Sym(string sym, ENUM_TIMEFRAMES tf, int period, int shift)
{{
   int start = shift + period * 5;
   int barsAvail = Bars(sym, tf);
   if(start >= barsAvail - 2) start = barsAvail - 3;
   if(start < shift) return iClose(sym, tf, shift);
   double alpha = 2.0 / ((double)period + 1.0);
   double e = iClose(sym, tf, start);
   for(int idx = start - 1; idx >= shift; idx--)
      e = alpha * iClose(sym, tf, idx) + (1.0 - alpha) * e;
   return e;
}}

double CalcWMA_Sym(string sym, ENUM_TIMEFRAMES tf, int period, int shift)
{{
   double sum = 0.0, wsum = 0.0;
   for(int i = 0; i < period; i++)
   {{
      double c = iClose(sym, tf, shift + i);
      double w = (double)(period - i);
      sum += c * w;
      wsum += w;
   }}
   return (wsum > 0.0) ? sum / wsum : iClose(sym, tf, shift);
}}

double CalcHMA_Sym(string sym, ENUM_TIMEFRAMES tf, int period, int shift)
{{
   int half = MathMax(2, period / 2);
   int sq   = MathMax(2, (int)MathRound(MathSqrt((double)period)));
   double sum = 0.0, wsum = 0.0;
   for(int i = 0; i < sq; i++)
   {{
      double raw = 2.0 * CalcWMA_Sym(sym, tf, half, shift + i) - CalcWMA_Sym(sym, tf, period, shift + i);
      double w = (double)(sq - i);
      sum += raw * w;
      wsum += w;
   }}
   return (wsum > 0.0) ? sum / wsum : iClose(sym, tf, shift);
}}

double CalcATR_Sym(string sym, ENUM_TIMEFRAMES tf, int period, int shift)
{{
   int barsAvail = Bars(sym, tf);
   int start = MathMin(shift + MathMax(period * 6, 60), barsAvail - 3);
   if(start < shift || period <= 0) return 0.0;
   double alpha = 1.0 / (double)period;
   double atr = 0.0;
   bool init = false;
   for(int idx = start; idx >= shift; idx--)
   {{
      double h = iHigh(sym, tf, idx);
      double l = iLow(sym, tf, idx);
      double pc = iClose(sym, tf, idx + 1);
      double tr = MathMax(h - l, MathMax(MathAbs(h - pc), MathAbs(l - pc)));
      if(!init) {{ atr = tr; init = true; }}
      else atr = alpha * tr + (1.0 - alpha) * atr;
   }}
   return atr;
}}

double CalcRSI_Sym(string sym, ENUM_TIMEFRAMES tf, int period, int shift)
{{
   int barsAvail = Bars(sym, tf);
   int start = MathMin(shift + MathMax(period * 10, 40), barsAvail - 3);
   if(start < shift || period <= 0) return 50.0;
   double alpha = 1.0 / (double)period;
   double upE = 0.0, dnE = 0.0;
   bool init = false;
   for(int idx = start; idx >= shift; idx--)
   {{
      double diff = iClose(sym, tf, idx) - iClose(sym, tf, idx + 1);
      double up = (diff > 0.0) ? diff : 0.0;
      double dn = (diff < 0.0) ? -diff : 0.0;
      if(!init) {{ upE = up; dnE = dn; init = true; }}
      else {{ upE = alpha * up + (1.0 - alpha) * upE; dnE = alpha * dn + (1.0 - alpha) * dnE; }}
   }}
   if(dnE <= 1e-12) return (upE > 0.0) ? 100.0 : 50.0;
   return 100.0 - (100.0 / (1.0 + upE / dnE));
}}

void CalcADX_Sym(string sym, ENUM_TIMEFRAMES tf, int period, int shift, double &adxOut, double &pdiOut, double &ndiOut)
{{
   int barsAvail = Bars(sym, tf);
   int start = MathMin(shift + period * 6, barsAvail - 3);
   if(start < shift || period <= 0) {{ adxOut = 0.0; pdiOut = 0.0; ndiOut = 0.0; return; }}
   double alpha = 1.0 / (double)period;
   double ps = 0.0, ns = 0.0, trs = 0.0, adx = 0.0, pdi = 0.0, ndi = 0.0;
   bool init = false;
   for(int idx = start; idx >= shift; idx--)
   {{
      double h0 = iHigh(sym, tf, idx), h1 = iHigh(sym, tf, idx + 1);
      double l0 = iLow(sym, tf, idx),  l1 = iLow(sym, tf, idx + 1);
      double c1 = iClose(sym, tf, idx + 1);
      double up = h0 - h1, dn = l1 - l0;
      double pdm = (up > dn && up > 0.0) ? up : 0.0;
      double ndm = (dn > up && dn > 0.0) ? dn : 0.0;
      double tr  = MathMax(h0 - l0, MathMax(MathAbs(h0 - c1), MathAbs(l0 - c1)));
      if(!init) {{ ps = pdm; ns = ndm; trs = tr; init = true; }}
      else {{ ps = alpha * pdm + (1.0 - alpha) * ps; ns = alpha * ndm + (1.0 - alpha) * ns; trs = alpha * tr + (1.0 - alpha) * trs; }}
      double av = MathMax(trs, 1e-12);
      pdi = 100.0 * ps / av;
      ndi = 100.0 * ns / av;
      double dx = (pdi + ndi > 1e-12) ? (100.0 * MathAbs(pdi - ndi) / (pdi + ndi)) : 0.0;
      adx = (idx == start) ? dx : (alpha * dx + (1.0 - alpha) * adx);
   }}
   adxOut = adx; pdiOut = pdi; ndiOut = ndi;
}}

double CalcER_Sym(string sym, ENUM_TIMEFRAMES tf, int period, int shift)
{{
   double ch = MathAbs(iClose(sym, tf, shift) - iClose(sym, tf, shift + period));
   double vol = 0.0;
   for(int i = 0; i < period; i++)
      vol += MathAbs(iClose(sym, tf, shift + i) - iClose(sym, tf, shift + i + 1));
   return (vol > 1e-12) ? MathMin(1.0, ch / vol) : 0.0;
}}

double CalcParkinsonRV_Sym(string sym, ENUM_TIMEFRAMES tf, int win, int shift)
{{
   double acc = 0.0;
   for(int i = 0; i < win; i++)
   {{
      double h = iHigh(sym, tf, shift + i);
      double l = iLow(sym, tf, shift + i);
      if(h > l && l > 0.0) {{ double r = MathLog(h / l); acc += r * r; }}
   }}
   double k = 1.0 / (4.0 * (double)MathMax(1, win) * MathLog(2.0));
   return MathSqrt(MathMax(acc * k, 1e-12));
}}

void CalcBB_Bands_Sym(string sym, ENUM_TIMEFRAMES tf, int period, double mult, int shift, double &midOut, double &upOut, double &loOut)
{{
   double s1 = 0.0, s2 = 0.0;
   for(int i = 0; i < period; i++) {{ double c = iClose(sym, tf, shift + i); s1 += c; s2 += c * c; }}
   double m = s1 / (double)MathMax(1, period);
   double sd = MathSqrt(MathMax(0.0, s2 / (double)MathMax(1, period) - m * m));
   midOut = m; upOut = m + mult * sd; loOut = m - mult * sd;
}}

double CalcHighestHigh_Sym(string sym, ENUM_TIMEFRAMES tf, int period, int shift)
{{
   int hiIdx = iHighest(sym, tf, MODE_HIGH, period, shift);
   return (hiIdx >= 0) ? iHigh(sym, tf, hiIdx) : iHigh(sym, tf, shift);
}}

double CalcLowestLow_Sym(string sym, ENUM_TIMEFRAMES tf, int period, int shift)
{{
   int loIdx = iLowest(sym, tf, MODE_LOW, period, shift);
   return (loIdx >= 0) ? iLow(sym, tf, loIdx) : iLow(sym, tf, shift);
}}

double CalcIBSSym(string sym, ENUM_TIMEFRAMES tf, int shift)
{{
   double h = iHigh(sym, tf, shift);
   double l = iLow(sym, tf, shift);
   double c = iClose(sym, tf, shift);
   return (h > l) ? (c - l) / (h - l) : 0.5;
}}

double CalcChoppiness_Sym(string sym, ENUM_TIMEFRAMES tf, int period, int shift)
{{
   double sumTr = 0.0;
   for(int i = 0; i < period; i++)
   {{
      int idx = shift + i;
      double h = iHigh(sym, tf, idx);
      double l = iLow(sym, tf, idx);
      double pc = iClose(sym, tf, idx + 1);
      sumTr += MathMax(h - l, MathMax(MathAbs(h - pc), MathAbs(l - pc)));
   }}
   double hh = CalcHighestHigh_Sym(sym, tf, period, shift);
   double ll = CalcLowestLow_Sym(sym, tf, period, shift);
   double rng = MathMax(hh - ll, 1e-9);
   if(sumTr <= 0.0) return 50.0;
   return 100.0 * MathLog10(sumTr / rng) / MathLog10((double)MathMax(2, period));
}}

double CalcAnnualVol_Sym(string sym, ENUM_TIMEFRAMES tf, double bpy, int win, int shift)
{{
   double sumLo = 0.0, sumLo2 = 0.0, sumOc = 0.0, sumOc2 = 0.0, sumRs = 0.0, sumC2c = 0.0, sumC2c2 = 0.0;
   for(int i = 0; i < win; i++)
   {{
      int idx = shift + i;
      double o = iOpen(sym, tf, idx);
      double h = iHigh(sym, tf, idx);
      double l = iLow(sym, tf, idx);
      double c = iClose(sym, tf, idx);
      double pc = iClose(sym, tf, idx + 1);
      if(o <= 0.0 || c <= 0.0 || pc <= 0.0) continue;
      double lo = MathLog(o / pc);
      double oc = MathLog(c / o);
      double ho = MathLog(MathMax(h, o) / o);
      double llo = MathLog(MathMin(l, o) / o);
      double rc = (c - pc) / pc;
      sumLo += lo; sumLo2 += lo * lo;
      sumOc += oc; sumOc2 += oc * oc;
      sumRs += ho * (ho - oc) + llo * (llo - oc);
      sumC2c += rc; sumC2c2 += rc * rc;
   }}
   double mLo = sumLo / (double)win;
   double mOc = sumOc / (double)win;
   double mC = sumC2c / (double)win;
   double vLo = MathMax(0.0, (sumLo2 - win * mLo * mLo) / (double)MathMax(1, win - 1));
   double vOc = MathMax(0.0, (sumOc2 - win * mOc * mOc) / (double)MathMax(1, win - 1));
   double vC2c = MathMax(0.0, (sumC2c2 - win * mC * mC) / (double)MathMax(1, win - 1));
   double rsM = sumRs / (double)win;
   double k = 0.34 / (1.34 + ((double)(win + 1) / (double)(win - 1)));
   double var = InpUseYangZhangVol ? (vLo + k * vOc + (1.0 - k) * rsM) : vC2c;
   return MathMax(0.05, MathMin(3.5, MathSqrt(MathMax(1e-8, var) * bpy)));
}}

double GetDDBrakeMult()
{{
   double eq = AccountInfoDouble(ACCOUNT_EQUITY);
   if(eq > g_hwmEquity) g_hwmEquity = eq;
   double ddPct = (g_hwmEquity > 0.0) ? ((g_hwmEquity - eq) / g_hwmEquity) * 100.0 : 0.0;
   if(ddPct >= InpDDTier3Pct) return InpDDMult3;
   if(ddPct >= InpDDTier2Pct) return InpDDMult2;
   if(ddPct >= InpDDTier1Pct) return InpDDMult1;
   return 1.0;
}}

int GetVolumeDigits(double step)
{{
   if(step >= 1.0) return 0;
   if(step >= 0.1) return 1;
   if(step >= 0.01) return 2;
   if(step >= 0.001) return 3;
   return 4;
}}

bool IsNewBar_Sym(int idx)
{{
   datetime cur = iTime(g_slvSym[idx], g_slvTF[idx], 0);
   if(cur == g_lastBarTime[idx] || cur == 0) return false;
   g_lastBarTime[idx] = cur;
   return true;
}}

double CurrentOwnMargin_Sym(string sym, int magicNum)
{{
   double totalM = 0.0;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {{
      ulong tk = PositionGetTicket(i);
      if(tk == 0) continue;
      if(PositionGetString(POSITION_SYMBOL) != sym) continue;
      if(PositionGetInteger(POSITION_MAGIC) != magicNum) continue;
      ENUM_ORDER_TYPE oType = (PositionGetInteger(POSITION_TYPE) == POSITION_TYPE_BUY) ? ORDER_TYPE_BUY : ORDER_TYPE_SELL;
      double vol = PositionGetDouble(POSITION_VOLUME);
      double op  = PositionGetDouble(POSITION_PRICE_OPEN);
      double m = 0.0;
      if(OrderCalcMargin(oType, sym, vol, op, m) && m > 0.0)
         totalM += m;
   }}
   return totalM;
}}

void SyncStopLoss_Sym(string sym, int magicNum, ENUM_ORDER_TYPE oType, double newSl)
{{
   int digits = (int)SymbolInfoInteger(sym, SYMBOL_DIGITS);
   double pt = SymbolInfoDouble(sym, SYMBOL_POINT);
   double stopLvl = (double)SymbolInfoInteger(sym, SYMBOL_TRADE_STOPS_LEVEL) * pt;
   double refPx = (oType == ORDER_TYPE_BUY) ? SymbolInfoDouble(sym, SYMBOL_BID) : SymbolInfoDouble(sym, SYMBOL_ASK);
   if(pt <= 0.0 || refPx <= 0.0 || newSl <= 0.0) return;
   if(oType == ORDER_TYPE_BUY && (refPx - newSl) <= stopLvl) return;
   if(oType == ORDER_TYPE_SELL && (newSl - refPx) <= stopLvl) return;
   double normSl = NormalizeDouble(newSl, digits);
   long wantType = (oType == ORDER_TYPE_BUY) ? POSITION_TYPE_BUY : POSITION_TYPE_SELL;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {{
      ulong tk = PositionGetTicket(i);
      if(tk == 0) continue;
      if(PositionGetString(POSITION_SYMBOL) != sym) continue;
      if(PositionGetInteger(POSITION_MAGIC) != magicNum) continue;
      if(PositionGetInteger(POSITION_TYPE) != wantType) continue;
      double curSl = PositionGetDouble(POSITION_SL);
      if(MathAbs(curSl - normSl) >= pt * 10.0)
         trade.PositionModify(tk, normSl, 0);
   }}
}}

double CalcSafeLots_Sym(int slvIdx, string sym, double hmrLev, double targetWeightAbs, ENUM_ORDER_TYPE oType, double price, double slDist)
{{
   double eq = AccountInfoDouble(ACCOUNT_EQUITY);
   double minLot = SymbolInfoDouble(sym, SYMBOL_VOLUME_MIN);
   double maxLot = SymbolInfoDouble(sym, SYMBOL_VOLUME_MAX);
   double step   = SymbolInfoDouble(sym, SYMBOL_VOLUME_STEP);
   double pt     = SymbolInfoDouble(sym, SYMBOL_POINT);
   if(eq <= 0.0 || price <= 0.0 || step <= 0.0 || pt <= 0.0) return 0.0;

   double lossFor1Lot = 0.0;
   double testSl = (oType == ORDER_TYPE_BUY) ? MathMax(pt, price - slDist) : price + slDist;
   if(!OrderCalcProfit(oType, sym, 1.0, price, testSl, lossFor1Lot))
      return 0.0;
   double absLoss1Lot = MathAbs(lossFor1Lot);
   if(absLoss1Lot <= 0.0 || slDist <= 0.0) return 0.0;

   double riskFrac = (slDist / price) * targetWeightAbs;
   double maxRiskPerTrade = InpMaxTradeRiskPct / 100.0;
   double maxLossUsd = eq * MathMin(riskFrac, maxRiskPerTrade);
   double rawLots = maxLossUsd / absLoss1Lot;

   double margin1Lot = 0.0;
   if(OrderCalcMargin(oType, sym, 1.0, price, margin1Lot) && margin1Lot > 0.0)
   {{
      double effHMR = (hmrLev > 0.0) ? hmrLev : InpHMRMaxLeverage;
      double notional1Lot = (absLoss1Lot * price) / slDist;
      double hmrMargin1Lot = (effHMR > 0.0) ? (notional1Lot / effHMR) : margin1Lot;
      double effMargin1Lot = MathMax(margin1Lot, hmrMargin1Lot);
      double ownMargin = CurrentOwnMargin_Sym(sym, g_slvMagic[slvIdx]);
      double availMargin = AccountInfoDouble(ACCOUNT_MARGIN_FREE) + ownMargin;
      double perSleeveCap = g_useCustomWt
         ? (eq * (InpMaxMarginPct / 100.0) * (g_slvWt[slvIdx] / MathMax(g_wtNormL2, 1e-6)))
         : ((eq * (InpMaxMarginPct / 100.0)) / MathSqrt((double)AV_SLEEVE_COUNT));
      double capMargin = MathMin(perSleeveCap, availMargin * 0.80);
      double maxLotsByMargin = capMargin / effMargin1Lot;
      if(rawLots > maxLotsByMargin) rawLots = maxLotsByMargin;
   }}

   double floored = MathFloor(rawLots / step) * step;
   if(floored < minLot) return 0.0;
   if(floored > maxLot * 15.0) floored = maxLot * 15.0;
   return NormalizeDouble(floored, GetVolumeDigits(step));
}}

void OpenSplitPosition_Sym(string sym, int magicNum, ENUM_ORDER_TYPE oType, double totalLots, double price, double sl, string cmt)
{{
   trade.SetExpertMagicNumber(magicNum);
   double minLot = SymbolInfoDouble(sym, SYMBOL_VOLUME_MIN);
   double maxLot = SymbolInfoDouble(sym, SYMBOL_VOLUME_MAX);
   double step   = SymbolInfoDouble(sym, SYMBOL_VOLUME_STEP);
   int vDigits   = GetVolumeDigits(step);
   double rem = totalLots;
   int chunks = 0;
   while(rem >= minLot - 1e-9 && chunks < 15)
   {{
      double chunk = NormalizeDouble(MathFloor(MathMin(rem, maxLot) / step + 1e-9) * step, vDigits);
      if(chunk < minLot) break;
      double px = (oType == ORDER_TYPE_BUY) ? SymbolInfoDouble(sym, SYMBOL_ASK) : SymbolInfoDouble(sym, SYMBOL_BID);
      if(px <= 0.0) px = price;
      bool ok = (oType == ORDER_TYPE_BUY) ? trade.Buy(chunk, sym, px, sl, 0, cmt) : trade.Sell(chunk, sym, px, sl, 0, cmt);
      if(!ok) break;
      rem -= chunk;
      chunks++;
      if(rem >= minLot && !MQLInfoInteger(MQL_TESTER)) Sleep(50);
   }}
}}

void CloseOwnPositions_Sym(string sym, int magicNum)
{{
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {{
      ulong tk = PositionGetTicket(i);
      if(tk == 0) continue;
      if(PositionGetString(POSITION_SYMBOL) != sym) continue;
      if(PositionGetInteger(POSITION_MAGIC) != magicNum) continue;
      trade.PositionClose(tk);
   }}
}}

void PartialCloseOwnPositions_Sym(string sym, int magicNum, double lotsToClose)
{{
   double rem = lotsToClose;
   double step = SymbolInfoDouble(sym, SYMBOL_VOLUME_STEP);
   double minLot = SymbolInfoDouble(sym, SYMBOL_VOLUME_MIN);
   int vDigits = GetVolumeDigits(step);
   for(int i = PositionsTotal() - 1; i >= 0 && rem >= minLot - 1e-9; i--)
   {{
      ulong tk = PositionGetTicket(i);
      if(tk == 0) continue;
      if(PositionGetString(POSITION_SYMBOL) != sym) continue;
      if(PositionGetInteger(POSITION_MAGIC) != magicNum) continue;
      double vol = PositionGetDouble(POSITION_VOLUME);
      if(vol <= rem + 1e-9)
      {{
         if(trade.PositionClose(tk)) rem -= vol;
      }}
      else
      {{
         double closeVol = NormalizeDouble(MathFloor(rem / step) * step, vDigits);
         if(closeVol >= minLot && (vol - closeVol) >= minLot - 1e-9)
         {{
            if(trade.PositionClosePartial(tk, closeVol)) rem -= closeVol;
         }}
         else if(closeVol >= minLot)
         {{
            if(trade.PositionClose(tk)) rem -= vol;
         }}
      }}
   }}
}}

double CurrentNetLots_Sym(string sym, int magicNum)
{{
   double net = 0.0;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {{
      ulong tk = PositionGetTicket(i);
      if(tk == 0) continue;
      if(PositionGetString(POSITION_SYMBOL) != sym) continue;
      if(PositionGetInteger(POSITION_MAGIC) != magicNum) continue;
      double vol = PositionGetDouble(POSITION_VOLUME);
      net += (PositionGetInteger(POSITION_TYPE) == POSITION_TYPE_BUY) ? vol : -vol;
   }}
   return net;
}}

double GetSleeveSignal(int idx, string sym, ENUM_TIMEFRAMES tf)
{{
   string sid = g_slvId[idx];
   double bpy = g_slvBPY[idx];
   double c1 = iClose(sym, tf, 1);
   if(c1 <= 0.0) return 0.0;

   if(sid == "pyr_squeeze_igniter_btc_d1")
   {{
      double a14 = MathMax(CalcATR_Sym(sym, tf, 14, 1), 1e-9);
      double e15 = CalcEMA_Sym(sym, tf, 15, 1), e50 = CalcEMA_Sym(sym, tf, 50, 1), s200 = CalcSMA_Sym(sym, tf, 200, 1);
      double hi20 = CalcHighestHigh_Sym(sym, tf, 20, 2), hi55 = CalcHighestHigh_Sym(sym, tf, 55, 2);
      double lo15 = CalcLowestLow_Sym(sym, tf, 15, 2), lo40 = CalcLowestLow_Sym(sym, tf, 40, 2);
      double c22 = iClose(sym, tf, 22), c64 = iClose(sym, tf, 64);
      double roc21 = (c22 > 0.0) ? (c1 / c22 - 1.0) : 0.0;
      double roc63 = (c64 > 0.0) ? (c1 / c64 - 1.0) : 0.0;
      double yz10 = CalcAnnualVol_Sym(sym, tf, bpy, 10, 1);
      double yz60 = CalcAnnualVol_Sym(sym, tf, bpy, 60, 1);
      double sq = yz10 / MathMax(yz60, 0.05);
      double coilB = (sq < 0.85) ? 1.20 : ((sq > 1.65) ? 0.85 : 1.00);
      if(g_stDir[idx] == 0)
      {{
         if(c1 > hi20 && c1 > e50) {{ g_stDir[idx] = 1; g_stEnt[idx] = c1; g_stPk[idx] = 1.0; g_stTr[idx] = c1 - 3.4 * a14; }}
         else if(InpAllowShort && c1 < lo15 && c1 < e50 && roc21 < 0.0 && yz10 >= yz60 * 0.80) {{ g_stDir[idx] = -1; g_stEnt[idx] = c1; g_stPk[idx] = 1.0; g_stTr[idx] = c1 + 2.6 * a14; }}
      }}
      else if(g_stDir[idx] == 1)
      {{
         double trM = (g_stPk[idx] <= 2.0) ? 3.4 : ((g_stPk[idx] == 3.0) ? 3.1 : 2.8);
         g_stTr[idx] = MathMax(g_stTr[idx], c1 - trM * a14);
         if(c1 < g_stTr[idx])
         {{
            if(InpAllowShort && c1 < lo15 && c1 < e50 && roc21 < 0.0) {{ g_stDir[idx] = -1; g_stEnt[idx] = c1; g_stPk[idx] = 1.0; g_stTr[idx] = c1 + 2.6 * a14; }}
            else {{ g_stDir[idx] = 0; g_stPk[idx] = 0.0; }}
         }}
         else
         {{
            double gain = (c1 - g_stEnt[idx]) / a14;
            if(g_stPk[idx] == 1.0 && gain >= 1.2 && c1 > s200) {{ g_stPk[idx] = 2.0; g_stTr[idx] = MathMax(g_stTr[idx], g_stEnt[idx]); }}
            else if(g_stPk[idx] == 2.0 && gain >= 2.8 && c1 > hi55 && roc63 > 0.0) {{ g_stPk[idx] = 3.0; g_stTr[idx] = MathMax(g_stTr[idx], g_stEnt[idx] + 0.8 * a14); }}
            else if(g_stPk[idx] == 3.0 && gain >= 5.0 && c1 > hi55 && roc63 > 0.15) {{ g_stPk[idx] = 4.0; g_stTr[idx] = MathMax(g_stTr[idx], g_stEnt[idx] + 1.8 * a14); }}
         }}
      }}
      else if(g_stDir[idx] == -1)
      {{
         double trM = (g_stPk[idx] == 1.0) ? 2.6 : 2.3;
         g_stTr[idx] = MathMin(g_stTr[idx], c1 + trM * a14);
         if(c1 > g_stTr[idx] || c1 > e15)
         {{
            if(c1 > hi20 && c1 > e50) {{ g_stDir[idx] = 1; g_stEnt[idx] = c1; g_stPk[idx] = 1.0; g_stTr[idx] = c1 - 3.4 * a14; }}
            else {{ g_stDir[idx] = 0; g_stPk[idx] = 0.0; }}
         }}
         else
         {{
            double gain = (g_stEnt[idx] - c1) / a14;
            if(g_stPk[idx] == 1.0 && gain >= 1.5 && c1 < lo40 && c1 < s200) {{ g_stPk[idx] = 2.0; g_stTr[idx] = MathMin(g_stTr[idx], g_stEnt[idx]); }}
         }}
      }}
      int ly = (int)g_stPk[idx];
      if(g_stDir[idx] == 1)
      {{
         double w = (ly == 1) ? 0.95 : ((ly == 2) ? 1.80 : ((ly == 3) ? 2.65 : 3.45));
         return w * coilB;
      }}
      if(g_stDir[idx] == -1) return (ly == 1) ? -0.85 : -1.65;
      return 0.0;
   }}

   if(sid == "xau_dual_tom_hyb")
   {{
      double s200 = CalcSMA_Sym(sym, tf, 200, 1);
      double c64 = iClose(sym, tf, 64), c190 = iClose(sym, tf, 190);
      double roc63 = (c64 > 0.0) ? (c1 / c64 - 1.0) : 0.0;
      double roc189 = (c190 > 0.0) ? (c1 / c190 - 1.0) : 0.0;
      if(c1 > s200 && (roc63 > 0.0 || roc189 > 0.0))
      {{
         double w = (roc63 > 0.0 && roc189 > 0.0) ? 1.15 : 0.85;
         if(CalcIBSSym(sym, tf, 1) < 0.25) w = 1.30;
         MqlDateTime dtBar;
         TimeToStruct(iTime(sym, tf, 1), dtBar);
         if(dtBar.day >= 27 || dtBar.day <= 4) w = 1.40;
         return w;
      }}
      return 0.0;
   }}

   if(sid == "pyr_dual_hyper_ustec_d1" || sid == "dna_nvda_dip_pyr_d1" || sid == "dna_lly_dip_sleeve")
   {{
      double ibs = CalcIBSSym(sym, tf, 1);
      double r2_1 = CalcRSI_Sym(sym, tf, 2, 1), r2_2 = CalcRSI_Sym(sym, tf, 2, 2);
      double crsi2 = 0.5 * (r2_1 + r2_2);
      double e10 = CalcEMA_Sym(sym, tf, 10, 1), e20 = CalcEMA_Sym(sym, tf, 20, 1), e30 = CalcEMA_Sym(sym, tf, 30, 1), s200 = CalcSMA_Sym(sym, tf, 200, 1);
      double c22 = iClose(sym, tf, 22);
      double roc21 = (c22 > 0.0) ? (c1 / c22 - 1.0) : 0.0;
      double hi20 = CalcHighestHigh_Sym(sym, tf, 20, 2);
      double hi55 = CalcHighestHigh_Sym(sym, tf, 55, 2);
      double lo20 = CalcLowestLow_Sym(sym, tf, 20, 2);
      bool calm = CalcAnnualVol_Sym(sym, tf, bpy, 10, 1) <= CalcAnnualVol_Sym(sym, tf, bpy, 60, 1) * 1.05;
      if(c1 > s200)
      {{
         if(ibs < 0.22 || crsi2 < 20.0) return 2.65;
         if(calm && c1 > hi55) return 3.20;
         if(calm && c1 > hi20) return 2.40;
         if(calm || c1 > e20) return 1.65;
         return 1.00;
      }}
      if(InpAllowShort && e10 < e30 && roc21 < 0.0 && ibs > 0.25 && r2_1 > 15.0)
         return (c1 < lo20 || ibs > 0.75 || r2_1 > 80.0) ? -1.75 : -1.05;
      if(c1 > e20 && ibs < 0.20) return 0.65;
      return 0.0;
   }}

   if(sid == "dna_eth_coil_d1" || sid == "dna_xau_convex_sleeve")
   {{
      double hi20 = CalcHighestHigh_Sym(sym, tf, 20, 2);
      double lo18 = CalcLowestLow_Sym(sym, tf, 18, 2);
      double e20 = CalcEMA_Sym(sym, tf, 20, 1), e50 = CalcEMA_Sym(sym, tf, 50, 1), sm150 = CalcSMA_Sym(sym, tf, 150, 1);
      double a14 = MathMax(CalcATR_Sym(sym, tf, 14, 1), 1e-9);
      double a20 = MathMax(CalcATR_Sym(sym, tf, 20, 1), 1e-9);
      bool coil = false;
      for(int ck = 1; ck <= 5; ck++)
      {{
         if(CalcAnnualVol_Sym(sym, tf, bpy, 10, ck) <= CalcAnnualVol_Sym(sym, tf, bpy, 60, ck) * 0.92) coil = true;
      }}
      if(g_stDir[idx] == 0)
      {{
         if(c1 > hi20 && c1 > sm150 && e20 > e50) {{ g_stDir[idx] = 1; g_stEnt[idx] = c1; g_stPk[idx] = c1; g_stTr[idx] = c1 - 4.2 * a20; g_stCoil[idx] = coil; }}
         else if(InpAllowShort && c1 < lo18 && c1 < sm150 && e20 < e50) {{ g_stDir[idx] = -1; g_stEnt[idx] = c1; g_stPk[idx] = c1; g_stTr[idx] = c1 + 3.0 * a20; g_stCoil[idx] = coil; }}
      }}
      else if(g_stDir[idx] == 1)
      {{
         if(c1 > g_stPk[idx]) g_stPk[idx] = c1;
         g_stTr[idx] = MathMax(g_stTr[idx], c1 - 4.2 * a20);
         if(c1 < g_stTr[idx])
         {{
            g_stDir[idx] = 0;
            if(InpAllowShort && c1 < lo18 && c1 < sm150 && e20 < e50) {{ g_stDir[idx] = -1; g_stEnt[idx] = c1; g_stPk[idx] = c1; g_stTr[idx] = c1 + 3.0 * a20; g_stCoil[idx] = coil; }}
         }}
      }}
      else if(g_stDir[idx] == -1)
      {{
         if(c1 < g_stPk[idx]) g_stPk[idx] = c1;
         g_stTr[idx] = MathMin(g_stTr[idx], c1 + 3.0 * a20);
         if(c1 > g_stTr[idx])
         {{
            g_stDir[idx] = 0;
            if(c1 > hi20 && c1 > sm150 && e20 > e50) {{ g_stDir[idx] = 1; g_stEnt[idx] = c1; g_stPk[idx] = c1; g_stTr[idx] = c1 - 4.2 * a20; g_stCoil[idx] = coil; }}
         }}
      }}
      double w = 0.0;
      if(g_stDir[idx] == 1)
      {{
         double g = (c1 - g_stEnt[idx]) / a14;
         double ddp = (g_stPk[idx] - c1) / a14;
         double cb = g_stCoil[idx] ? 1.15 : 1.00;
         if(g >= 5.5 && ddp < 2.2) w = 3.10 * cb;
         else if(g >= 2.8 && ddp < 2.4) w = 2.30 * cb;
         else if(g >= 1.1 && ddp < 2.8) w = 1.60 * cb;
         else w = 1.00 * cb;
      }}
      else if(g_stDir[idx] == -1)
      {{
         double g = (g_stEnt[idx] - c1) / a14;
         double ddp = (c1 - g_stPk[idx]) / a14;
         if(g >= 3.5 && ddp < 2.0) w = -2.05;
         else if(g >= 1.4 && ddp < 2.5) w = -1.35;
         else w = -0.85;
      }}
      return MathMax(-2.40, MathMin(3.55, w));
   }}

   if(sid == "pyr_fractal_dip_xau_h4")
   {{
      datetime t1 = iTime(sym, tf, 1);
      MqlDateTime dt; TimeToStruct(t1, dt);
      bool inRoll = (dt.hour >= 22 || dt.hour < 1);
      double o1 = iOpen(sym, tf, 1);
      double h1 = iHigh(sym, tf, 1), l1 = iLow(sym, tf, 1);
      double l2 = iLow(sym, tf, 2),  l3 = iLow(sym, tf, 3);
      double a14 = MathMax(CalcATR_Sym(sym, tf, 14, 1), 1e-9);
      double a20 = MathMax(CalcATR_Sym(sym, tf, 20, 1), 1e-9);
      double e300 = CalcEMA_Sym(sym, tf, 300, 1);
      double crsi2 = 0.5 * (CalcRSI_Sym(sym, tf, 2, 1) + CalcRSI_Sym(sym, tf, 2, 2));
      double ibs = (h1 > l1) ? (c1 - l1) / (h1 - l1) : 0.5;
      double pump3 = (c1 - MathMin(l1, MathMin(l2, l3))) / a14;
      if(pump3 >= 3.2 && (c1 - o1) >= 0.9 * a14) {{ g_stCd[idx] = 6; if(g_stDir[idx] == -1) {{ g_stDir[idx] = 0; g_stLayer[idx] = 0; }} }}
      else if(g_stCd[idx] > 0) g_stCd[idx]--;
      double hi60 = CalcHighestHigh_Sym(sym, tf, 60, 2), lo45 = CalcLowestLow_Sym(sym, tf, 45, 2);
      if(g_stDir[idx] == 0 && !inRoll)
      {{
         if(c1 > hi60 && c1 > e300)
         {{ g_stDir[idx] = 1; g_stLayer[idx] = 1; g_stEnt[idx] = c1; g_stLastAdd[idx] = c1; g_stPk[idx] = c1; g_stTr[idx] = c1 - 5.2 * a20; g_stDip[idx] = false; }}
         else if(InpAllowShort && g_stCd[idx] == 0 && c1 < lo45 && c1 < e300)
         {{ g_stDir[idx] = -1; g_stLayer[idx] = 1; g_stEnt[idx] = c1; g_stLastAdd[idx] = c1; g_stPk[idx] = c1; g_stTr[idx] = c1 + 3.8 * a20; g_stDip[idx] = false; }}
      }}
      else if(g_stDir[idx] == 1)
      {{
         if(c1 > g_stPk[idx]) g_stPk[idx] = c1;
         double trM = (g_stLayer[idx] <= 2) ? 5.0 : ((g_stLayer[idx] == 3) ? 4.5 : 4.0);
         g_stTr[idx] = MathMax(g_stTr[idx], c1 - trM * a20);
         if(c1 < g_stTr[idx])
         {{
            if(InpAllowShort && g_stCd[idx] == 0 && c1 < lo45 && c1 < e300)
            {{ g_stDir[idx] = -1; g_stLayer[idx] = 1; g_stEnt[idx] = c1; g_stLastAdd[idx] = c1; g_stPk[idx] = c1; g_stTr[idx] = c1 + 3.8 * a20; g_stDip[idx] = false; }}
            else {{ g_stDir[idx] = 0; g_stLayer[idx] = 0; g_stDip[idx] = false; }}
         }}
         else
         {{
            if(crsi2 <= 35.0 || ibs <= 0.30) g_stDip[idx] = true;
            if(!inRoll && g_stLayer[idx] < 4 && g_stDip[idx] && c1 > o1 && c1 > g_stEnt[idx] + 1.0 * a20 && c1 >= g_stLastAdd[idx] + 0.8 * a20)
            {{ g_stLayer[idx]++; g_stLastAdd[idx] = c1; g_stDip[idx] = false; g_stTr[idx] = MathMax(g_stTr[idx], g_stEnt[idx]); }}
            double ddPk = (g_stPk[idx] - c1) / a20;
            if(ddPk >= 2.2 && g_stLayer[idx] > 2) g_stLayer[idx] = 2;
         }}
      }}
      else if(g_stDir[idx] == -1)
      {{
         if(c1 < g_stPk[idx]) g_stPk[idx] = c1;
         double trM = (g_stLayer[idx] == 1) ? 3.8 : 3.2;
         g_stTr[idx] = MathMin(g_stTr[idx], c1 + trM * a20);
         if(c1 > g_stTr[idx] || g_stCd[idx] > 0)
         {{
            if(c1 > hi60 && c1 > e300)
            {{ g_stDir[idx] = 1; g_stLayer[idx] = 1; g_stEnt[idx] = c1; g_stLastAdd[idx] = c1; g_stPk[idx] = c1; g_stTr[idx] = c1 - 5.2 * a20; g_stDip[idx] = false; }}
            else {{ g_stDir[idx] = 0; g_stLayer[idx] = 0; g_stDip[idx] = false; }}
         }}
         else
         {{
            if(crsi2 >= 68.0 || ibs >= 0.70) g_stDip[idx] = true;
            if(!inRoll && g_stLayer[idx] < 2 && g_stDip[idx] && c1 < o1 && c1 < g_stEnt[idx] - 1.0 * a20)
            {{ g_stLayer[idx]++; g_stLastAdd[idx] = c1; g_stDip[idx] = false; g_stTr[idx] = MathMin(g_stTr[idx], g_stEnt[idx]); }}
         }}
      }}
      double wL[5] = {{0.0, 1.05, 1.85, 2.65, 3.35}};
      double wS[3] = {{0.0, -0.85, -1.65}};
      if(g_stDir[idx] == 1 && g_stLayer[idx] >= 1 && g_stLayer[idx] <= 4) return wL[g_stLayer[idx]];
      if(g_stDir[idx] == -1 && InpAllowShort && g_stLayer[idx] >= 1 && g_stLayer[idx] <= 2) return wS[g_stLayer[idx]];
      return 0.0;
   }}

   if(sid == "pyr_housemoney_allregime_btc_h4")
   {{
      double c2 = iClose(sym, tf, 2);
      double barR = (c2 > 0.0) ? (c1 / c2 - 1.0) : 0.0;
      g_stHmEq[idx] *= MathMax(0.5, 1.0 + g_stPrevW[idx] * 0.20 * barR);
      if(g_stHmEq[idx] > g_stHmHwm[idx]) g_stHmHwm[idx] = g_stHmEq[idx];
      double hmDd = MathMax(0.0, 1.0 - g_stHmEq[idx] / MathMax(g_stHmHwm[idx], 1e-9));
      double hmTurbo = (hmDd < 0.05 && g_stHmEq[idx] > 1.03) ? 1.25 : 1.00;
      datetime t1 = iTime(sym, tf, 1);
      MqlDateTime dt; TimeToStruct(t1, dt);
      bool isWknd = (dt.day_of_week == 0 || dt.day_of_week == 6);
      double o1 = iOpen(sym, tf, 1);
      double h1 = iHigh(sym, tf, 1), l1 = iLow(sym, tf, 1);
      double h2 = iHigh(sym, tf, 2), l2 = iLow(sym, tf, 2);
      double h3 = iHigh(sym, tf, 3), l3 = iLow(sym, tf, 3);
      double a5 = CalcATR_Sym(sym, tf, 5, 1);
      double a14 = MathMax(CalcATR_Sym(sym, tf, 14, 1), 1e-9);
      double a20 = MathMax(CalcATR_Sym(sym, tf, 20, 1), 1e-9);
      double e50 = CalcEMA_Sym(sym, tf, 50, 1), e200 = CalcEMA_Sym(sym, tf, 200, 1), e400 = CalcEMA_Sym(sym, tf, 400, 1), s720 = CalcSMA_Sym(sym, tf, 720, 1);
      double hm120 = CalcHMA_Sym(sym, tf, 120, 1), hm120p = CalcHMA_Sym(sym, tf, 120, 2), hm300 = CalcHMA_Sym(sym, tf, 300, 1);
      double er20 = CalcER_Sym(sym, tf, 20, 1), chop14 = CalcChoppiness_Sym(sym, tf, 14, 1), r4 = CalcRSI_Sym(sym, tf, 4, 1);
      double adx14 = 0.0, pdi14 = 0.0, mdi14 = 0.0;
      CalcADX_Sym(sym, tf, 14, 1, adx14, pdi14, mdi14);
      double vtr = a5 / a20;
      double drop3 = (MathMax(h1, MathMax(h2, h3)) - c1) / a14;
      double pump3 = (c1 - MathMin(l1, MathMin(l2, l3))) / a14;
      g_stWash[idx]++;
      if(((c1 - e50) / a20) <= -2.4 && r4 <= 20.0) g_stWash[idx] = 0;
      int sqzCnt = 0;
      for(int s = 1; s <= 6; s++)
      {{
         double bm = 0.0, bu = 0.0, bl = 0.0;
         CalcBB_Bands_Sym(sym, tf, 20, 2.0, s, bm, bu, bl);
         double ke = CalcEMA_Sym(sym, tf, 20, s), ka = CalcATR_Sym(sym, tf, 20, s);
         if(bu < ke + 1.8 * ka && bl > ke - 1.8 * ka) sqzCnt++;
      }}
      double rvCur = CalcParkinsonRV_Sym(sym, tf, 10, 1);
      int rvGe = 0;
      for(int k = 2; k <= 121; k++) if(rvCur >= CalcParkinsonRV_Sym(sym, tf, 10, k)) rvGe++;
      double rvp = (double)rvGe / 120.0;
      int bDir = ((c1 > e200) ? 1 : -1) + ((c1 > s720) ? 1 : -1);
      if((rvp >= 0.92 && vtr >= 1.55) || drop3 >= 3.2 || pump3 >= 3.5) {{ g_stReg[idx] = 4; g_stDwell[idx] = 0; g_stPanic[idx] = 6; }}
      else if(g_stReg[idx] == 4)
      {{
         g_stDwell[idx]++; if(g_stPanic[idx] > 0) g_stPanic[idx]--;
         if(g_stPanic[idx] == 0 && vtr < 1.25 && rvp < 0.80) {{ g_stReg[idx] = 0; g_stDwell[idx] = 0; }}
      }}
      else
      {{
         g_stDwell[idx]++;
         bool stayUp = (g_stReg[idx] == 1 && bDir >= 0 && adx14 >= 18.0 && chop14 <= 56.0);
         bool stayDn = (g_stReg[idx] == 2 && bDir <= 0 && adx14 >= 18.0 && chop14 <= 58.0);
         if(!stayUp && !stayDn && g_stDwell[idx] >= 4)
         {{
            int nxt = 0;
            if(sqzCnt >= 2 && vtr <= 0.85) nxt = 3;
            else if(bDir >= 1 && adx14 >= 22.0 && pdi14 > mdi14 && chop14 <= 51.0) nxt = 1;
            else if(bDir <= -1 && adx14 >= 22.0 && mdi14 > pdi14 && chop14 <= 53.0) nxt = 2;
            if(nxt != g_stReg[idx]) {{ g_stReg[idx] = nxt; g_stDwell[idx] = 0; }}
         }}
      }}
      double cOld = iClose(sym, tf, 361);
      double roc360 = (cOld > 0.0) ? (c1 / cOld - 1.0) : 0.0;
      bool strongBull = (hm120 > hm120p && hm120 > hm300 && c1 > s720);
      bool mildBull   = (hm120 > hm120p && c1 > s720);
      bool strongBear = (InpAllowShort && hm120 < hm120p && hm120 < hm300 && c1 < s720);
      int rawDir = (strongBull || mildBull) ? 1 : (strongBear ? -1 : 0);
      if(rawDir != g_stDir[idx]) {{ g_stDir[idx] = rawDir; g_stEnt[idx] = c1; g_stPk[idx] = c1; }}
      else if(g_stDir[idx] == 1 && c1 > g_stPk[idx]) g_stPk[idx] = c1;
      else if(g_stDir[idx] == -1 && c1 < g_stPk[idx]) g_stPk[idx] = c1;
      double coreW = 0.0;
      if(g_stDir[idx] == 1)
      {{
         double gAtr = (c1 - g_stEnt[idx]) / a14, ddPk = (g_stPk[idx] - c1) / a14;
         if(!strongBull) coreW = 0.70;
         else if(gAtr >= 6.5 && roc360 > 0.0 && ddPk < 2.2 && chop14 <= 58.0) coreW = 2.95;
         else if(gAtr >= 3.2 && ddPk < 2.2 && chop14 <= 58.0) coreW = 2.25;
         else if(gAtr >= 1.2 && ddPk < 3.0) coreW = 1.55;
         else coreW = 1.00;
         if(gAtr >= 1.5 && ddPk < 2.2) coreW *= hmTurbo;
      }}
      else if(g_stDir[idx] == -1 && InpAllowShort)
      {{
         double gAtr = (g_stEnt[idx] - c1) / a14, ddPk = (c1 - g_stPk[idx]) / a14;
         if(gAtr >= 4.0 && ddPk < 2.2) coreW = -2.10 * hmTurbo;
         else if(gAtr >= 1.5 && ddPk < 2.8) coreW = -1.45 * hmTurbo;
         else coreW = -0.90;
      }}
      double lo18 = CalcLowestLow_Sym(sym, tf, 18, 2), hi18 = CalcHighestHigh_Sym(sym, tf, 18, 2);
      double ll24 = CalcLowestLow_Sym(sym, tf, 25, 3), hh24 = CalcHighestHigh_Sym(sym, tf, 25, 3), mid24 = 0.5 * (hh24 + ll24);
      if(g_stAuxSt[idx] == 0 && !isWknd)
      {{
         if(InpAllowShort && g_stReg[idx] == 4 && drop3 >= 2.8 && c1 < lo18 && c1 < o1)
         {{ g_stAuxSt[idx] = -1; g_stAuxMode[idx] = 4; g_stAuxTr[idx] = c1 + 3.0 * a14; }}
         else if(g_stWash[idx] <= 6 && c1 > o1 && c1 > h2 && c1 > e400 * 0.85)
         {{ g_stAuxSt[idx] = 1; g_stAuxMode[idx] = 3; g_stAuxTr[idx] = c1 - 4.5 * a14; }}
         else if(g_stReg[idx] == 3 && sqzCnt >= 2)
         {{
            if(c1 > hi18 && c1 > s720) {{ g_stAuxSt[idx] = 1; g_stAuxMode[idx] = 2; g_stAuxTr[idx] = c1 - 4.2 * a20; }}
            else if(InpAllowShort && c1 < lo18 && c1 < s720) {{ g_stAuxSt[idx] = -1; g_stAuxMode[idx] = 2; g_stAuxTr[idx] = c1 + 3.2 * a20; }}
         }}
         else if(g_stReg[idx] == 0 && coreW == 0.0 && (h1 - l1) <= 2.2 * a14 && er20 <= 0.40 && chop14 >= 46.0)
         {{
            if((l2 < ll24 || l3 < ll24) && c1 > ll24 && c1 > o1 && (mid24 - c1) >= 0.8 * a14 && c1 > e200)
            {{ g_stAuxSt[idx] = 1; g_stAuxMode[idx] = 1; g_stAuxTr[idx] = c1 - 3.5 * a14; }}
         }}
      }}
      else if(g_stAuxSt[idx] == 1)
      {{
         double tm = (g_stAuxMode[idx] == 1) ? 3.5 : 4.4;
         g_stAuxTr[idx] = MathMax(g_stAuxTr[idx], c1 - tm * a14);
         if(c1 < g_stAuxTr[idx] || (g_stAuxMode[idx] == 1 && c1 < e200)) {{ g_stAuxSt[idx] = 0; g_stAuxMode[idx] = 0; }}
      }}
      else if(g_stAuxSt[idx] == -1)
      {{
         double tm = (g_stAuxMode[idx] == 4) ? 3.0 : 3.2;
         g_stAuxTr[idx] = MathMin(g_stAuxTr[idx], c1 + tm * a14);
         if(c1 > g_stAuxTr[idx]) {{ g_stAuxSt[idx] = 0; g_stAuxMode[idx] = 0; }}
      }}
      double wTot = 0.0;
      if(g_stAuxSt[idx] == -1 && g_stAuxMode[idx] == 4 && InpAllowShort) wTot = MathMin(coreW, 0.0) - 1.25;
      else if(coreW != 0.0)
      {{
         double boost = (g_stAuxSt[idx] == 1 && coreW > 0.0) ? 0.40 : ((g_stAuxSt[idx] == -1 && coreW < 0.0) ? -0.30 : 0.0);
         wTot = coreW + boost;
      }}
      else wTot = (g_stAuxSt[idx] == 1) ? 1.20 : ((g_stAuxSt[idx] == -1 && InpAllowShort) ? -1.00 : 0.0);
      wTot = MathMax(-2.50, MathMin(3.45, wTot));
      g_stPrevW[idx] = wTot;
      return wTot;
   }}

   if(sid == "en_ukoil_brk_d1")
   {{
      double hi15 = CalcHighestHigh_Sym(sym, tf, 15, 2);
      double lo15 = CalcLowestLow_Sym(sym, tf, 15, 2);
      double lo8  = CalcLowestLow_Sym(sym, tf, 8, 2);
      double hi8  = CalcHighestHigh_Sym(sym, tf, 8, 2);
      double a14  = MathMax(CalcATR_Sym(sym, tf, 14, 1), 1e-9);
      double yz10 = CalcAnnualVol_Sym(sym, tf, bpy, 10, 1);
      double yz60 = CalcAnnualVol_Sym(sym, tf, bpy, 60, 1);
      if(g_stDir[idx] == 0)
      {{
         if(c1 > hi15) {{ g_stDir[idx] = 1; g_stEnt[idx] = c1; }}
         else if(InpAllowShort && c1 < lo15) {{ g_stDir[idx] = -1; g_stEnt[idx] = c1; }}
      }}
      else if(g_stDir[idx] == 1)
      {{
         if(c1 < lo8)
         {{
            g_stDir[idx] = (InpAllowShort && c1 < lo15) ? -1 : 0;
            if(g_stDir[idx] == -1) g_stEnt[idx] = c1;
         }}
      }}
      else if(g_stDir[idx] == -1)
      {{
         if(c1 > hi8)
         {{
            g_stDir[idx] = (c1 > hi15) ? 1 : 0;
            if(g_stDir[idx] == 1) g_stEnt[idx] = c1;
         }}
      }}
      double vFac = (yz10 > yz60 * 1.55) ? 0.75 : 1.0;
      if(g_stDir[idx] == 1)
      {{
         double g = (c1 - g_stEnt[idx]) / a14;
         return ((g >= 2.0) ? 1.65 : 1.20) * vFac;
      }}
      if(g_stDir[idx] == -1)
      {{
         double g = (g_stEnt[idx] - c1) / a14;
         return -((g >= 2.0) ? 1.50 : 1.10) * vFac;
      }}
      return 0.0;
   }}

   if(sid == "fx_usdjpy_rate_d1")
   {{
      double c22  = iClose(sym, tf, 22);
      double c64  = iClose(sym, tf, 64);
      double c253 = iClose(sym, tf, 253);
      if(c22 <= 0.0 || c64 <= 0.0 || c253 <= 0.0) return 0.0;
      double r12_1 = c22 / c253 - 1.0;
      double r3    = c1 / c64 - 1.0;
      double r1    = c1 / c22 - 1.0;
      double a14   = MathMax(CalcATR_Sym(sym, tf, 14, 1), 1e-9);
      double e20   = CalcEMA_Sym(sym, tf, 20, 1);
      double s200  = CalcSMA_Sym(sym, tf, 200, 1);
      bool calm    = CalcAnnualVol_Sym(sym, tf, bpy, 10, 1) <= CalcAnnualVol_Sym(sym, tf, bpy, 60, 1) * 1.15;
      bool bull    = (r12_1 > 0.0 && r3 > 0.0);
      bool bear    = (InpAllowShort && r12_1 < -0.02 && r3 < -0.02 && c1 < s200 && c1 < e20);
      int rawD     = bull ? 1 : (bear ? -1 : 0);
      if(rawD != g_stDir[idx]) {{ g_stDir[idx] = rawD; g_stEnt[idx] = c1; g_stPk[idx] = c1; }}
      else if(g_stDir[idx] == 1 && c1 > g_stPk[idx]) g_stPk[idx] = c1;
      else if(g_stDir[idx] == -1 && c1 < g_stPk[idx]) g_stPk[idx] = c1;
      if(g_stDir[idx] == 1)
      {{
         double g   = (c1 - g_stEnt[idx]) / a14;
         double ddp = (g_stPk[idx] - c1) / a14;
         if(g >= 3.5 && r1 > 0.0 && ddp < 2.2) return calm ? 2.40 : 1.85;
         if(g >= 1.5 && c1 > e20 && ddp < 2.4) return 1.75;
         if(c1 > e20) return 1.30;
         return 0.85;
      }}
      if(g_stDir[idx] == -1)
      {{
         double g = (g_stEnt[idx] - c1) / a14;
         return (g >= 2.0) ? -1.45 : -0.95;
      }}
      return 0.0;
   }}

   if(sid == "ar_keltner_chop_xau_h2")
   {{
      double o1 = iOpen(sym, tf, 1);
      double h2 = iHigh(sym, tf, 2), l2 = iLow(sym, tf, 2);
      double a20 = MathMax(CalcATR_Sym(sym, tf, 20, 1), 1e-9);
      double a20p = MathMax(CalcATR_Sym(sym, tf, 20, 2), 1e-9);
      double e48 = CalcEMA_Sym(sym, tf, 48, 1), e48p = CalcEMA_Sym(sym, tf, 48, 2);
      double e360 = CalcEMA_Sym(sym, tf, 360, 1);
      double chop20 = CalcChoppiness_Sym(sym, tf, 20, 1);
      double adx14 = 0.0, pdi14 = 0.0, mdi14 = 0.0;
      CalcADX_Sym(sym, tf, 14, 1, adx14, pdi14, mdi14);
      double kcU = e48 + 1.6 * a20, kcL = e48 - 1.6 * a20;
      double kcU1 = e48p + 1.6 * a20p, kcL1 = e48p - 1.6 * a20p;
      if(g_stDir[idx] == 0)
      {{
         if(chop20 >= 46.0 && adx14 <= 30.0)
         {{
            if(l2 < kcL1 && c1 > kcL && c1 > o1 && c1 > e360) {{ g_stDir[idx] = 1; g_stTr[idx] = c1 - 4.5 * a20; }}
            else if(InpAllowShort && h2 > kcU1 && c1 < kcU && c1 < o1 && c1 < e360) {{ g_stDir[idx] = -1; g_stTr[idx] = c1 + 3.2 * a20; }}
         }}
      }}
      else if(g_stDir[idx] == 1)
      {{
         g_stTr[idx] = MathMax(g_stTr[idx], c1 - 4.5 * a20);
         if(c1 < g_stTr[idx]) g_stDir[idx] = 0;
      }}
      else
      {{
         g_stTr[idx] = MathMin(g_stTr[idx], c1 + 3.2 * a20);
         if(c1 > g_stTr[idx]) g_stDir[idx] = 0;
      }}
      if(g_stDir[idx] == 1) return 1.25;
      if(g_stDir[idx] == -1 && InpAllowShort) return -0.95;
      return 0.0;
   }}

   if(sid == "omni_btc_hybrid_d1")
   {{
      double a14 = MathMax(CalcATR_Sym(sym, tf, 14, 1), 1e-9);
      double e15 = CalcEMA_Sym(sym, tf, 15, 1), e50 = CalcEMA_Sym(sym, tf, 50, 1);
      double s150 = CalcSMA_Sym(sym, tf, 150, 1), s200 = CalcSMA_Sym(sym, tf, 200, 1);
      double hi20 = CalcHighestHigh_Sym(sym, tf, 20, 2), hi55 = CalcHighestHigh_Sym(sym, tf, 55, 2);
      double lo15 = CalcLowestLow_Sym(sym, tf, 15, 2), lo40 = CalcLowestLow_Sym(sym, tf, 40, 2);
      double c22 = iClose(sym, tf, 22), c64 = iClose(sym, tf, 64);
      double roc21 = (c22 > 0.0) ? (c1 / c22 - 1.0) : 0.0;
      double roc63 = (c64 > 0.0) ? (c1 / c64 - 1.0) : 0.0;
      double yz10 = CalcAnnualVol_Sym(sym, tf, bpy, 10, 1), yz60 = CalcAnnualVol_Sym(sym, tf, bpy, 60, 1);
      double sq = yz10 / MathMax(yz60, 0.05);
      double coilB = (sq < 0.85) ? 1.20 : ((sq > 1.65) ? 0.85 : 1.00);
      if(g_stDir[idx] == 0)
      {{
         if(c1 > hi20 && c1 > e50) {{ g_stDir[idx] = 1; g_stEnt[idx] = c1; g_stPk[idx] = 1.0; g_stTr[idx] = c1 - 3.4 * a14; }}
         else if(InpAllowShort && c1 < lo15 && c1 < e50 && roc21 < 0.0 && yz10 >= yz60 * 0.80) {{ g_stDir[idx] = -1; g_stEnt[idx] = c1; g_stPk[idx] = 1.0; g_stTr[idx] = c1 + 2.6 * a14; }}
      }}
      else if(g_stDir[idx] == 1)
      {{
         double trM = (g_stPk[idx] <= 2.0) ? 3.4 : ((g_stPk[idx] == 3.0) ? 3.1 : 2.8);
         g_stTr[idx] = MathMax(g_stTr[idx], c1 - trM * a14);
         if(c1 < g_stTr[idx])
         {{
            if(InpAllowShort && c1 < lo15 && c1 < e50 && roc21 < 0.0) {{ g_stDir[idx] = -1; g_stEnt[idx] = c1; g_stPk[idx] = 1.0; g_stTr[idx] = c1 + 2.6 * a14; }}
            else {{ g_stDir[idx] = 0; g_stPk[idx] = 0.0; }}
         }}
         else
         {{
            double gain = (c1 - g_stEnt[idx]) / a14;
            if(g_stPk[idx] == 1.0 && gain >= 1.2 && c1 > s200) {{ g_stPk[idx] = 2.0; g_stTr[idx] = MathMax(g_stTr[idx], g_stEnt[idx]); }}
            else if(g_stPk[idx] == 2.0 && gain >= 2.8 && c1 > hi55 && roc63 > 0.0) {{ g_stPk[idx] = 3.0; g_stTr[idx] = MathMax(g_stTr[idx], g_stEnt[idx] + 0.8 * a14); }}
            else if(g_stPk[idx] == 3.0 && gain >= 5.0 && c1 > hi55 && roc63 > 0.15) {{ g_stPk[idx] = 4.0; g_stTr[idx] = MathMax(g_stTr[idx], g_stEnt[idx] + 1.8 * a14); }}
         }}
      }}
      else if(g_stDir[idx] == -1)
      {{
         double trM = (g_stPk[idx] == 1.0) ? 2.6 : 2.3;
         g_stTr[idx] = MathMin(g_stTr[idx], c1 + trM * a14);
         if(c1 > g_stTr[idx] || c1 > e15)
         {{
            if(c1 > hi20 && c1 > e50) {{ g_stDir[idx] = 1; g_stEnt[idx] = c1; g_stPk[idx] = 1.0; g_stTr[idx] = c1 - 3.4 * a14; }}
            else {{ g_stDir[idx] = 0; g_stPk[idx] = 0.0; }}
         }}
         else
         {{
            double gain = (g_stEnt[idx] - c1) / a14;
            if(g_stPk[idx] == 1.0 && gain >= 1.5 && c1 < lo40 && c1 < s200) {{ g_stPk[idx] = 2.0; g_stTr[idx] = MathMin(g_stTr[idx], g_stEnt[idx]); }}
         }}
      }}
      int ly = (int)g_stPk[idx];
      double sTr = (g_stDir[idx] == 1) ? (((ly == 1) ? 0.95 : ((ly == 2) ? 1.80 : ((ly == 3) ? 2.65 : 3.45))) * coilB) : ((g_stDir[idx] == -1) ? ((ly == 1) ? -0.85 : -1.65) : 0.0);
      double hm34 = CalcHMA_Sym(sym, tf, 34, 1), hm34p = CalcHMA_Sym(sym, tf, 34, 2), hm89 = CalcHMA_Sym(sym, tf, 89, 1);
      double boost = (sq < 0.85) ? 1.35 : ((sq > 1.65) ? 0.75 : 1.0);
      double sHm = (hm34 > hm34p && hm34 > hm89 && c1 > s150) ? (1.15 * boost) : ((InpAllowShort && hm34 < hm34p && hm34 < hm89 && c1 < s150) ? (-0.95 * boost) : ((hm34 > hm34p && c1 > s200) ? 0.65 : 0.0));
      double ibs = CalcIBSSym(sym, tf, 1), r2 = CalcRSI_Sym(sym, tf, 2, 1);
      double sMr = (c1 > s200 && (ibs < 0.18 || r2 < 12.0)) ? 0.85 : ((InpAllowShort && c1 < s200 && (ibs > 0.82 || r2 > 88.0)) ? -0.75 : 0.0);
      return MathMax(-2.80, MathMin(3.60, 0.65 * sTr + 0.45 * sHm + 0.45 * sMr));
   }}

   if(sid == "omni_eth_hybrid_d1")
   {{
      double hi20 = CalcHighestHigh_Sym(sym, tf, 20, 2), lo18 = CalcLowestLow_Sym(sym, tf, 18, 2);
      double e20 = CalcEMA_Sym(sym, tf, 20, 1), e50 = CalcEMA_Sym(sym, tf, 50, 1), sm150 = CalcSMA_Sym(sym, tf, 150, 1), s200 = CalcSMA_Sym(sym, tf, 200, 1);
      double a14 = MathMax(CalcATR_Sym(sym, tf, 14, 1), 1e-9), a20 = MathMax(CalcATR_Sym(sym, tf, 20, 1), 1e-9);
      bool coil = false;
      for(int ck = 1; ck <= 5; ck++)
         if(CalcAnnualVol_Sym(sym, tf, bpy, 10, ck) <= CalcAnnualVol_Sym(sym, tf, bpy, 60, ck) * 0.92) coil = true;
      if(g_stDir[idx] == 0)
      {{
         if(c1 > hi20 && c1 > sm150 && e20 > e50) {{ g_stDir[idx] = 1; g_stEnt[idx] = c1; g_stPk[idx] = c1; g_stTr[idx] = c1 - 4.2 * a20; g_stCoil[idx] = coil; }}
         else if(InpAllowShort && c1 < lo18 && c1 < sm150 && e20 < e50) {{ g_stDir[idx] = -1; g_stEnt[idx] = c1; g_stPk[idx] = c1; g_stTr[idx] = c1 + 3.0 * a20; g_stCoil[idx] = coil; }}
      }}
      else if(g_stDir[idx] == 1)
      {{
         if(c1 > g_stPk[idx]) g_stPk[idx] = c1;
         g_stTr[idx] = MathMax(g_stTr[idx], c1 - 4.2 * a20);
         if(c1 < g_stTr[idx]) {{ g_stDir[idx] = 0; if(InpAllowShort && c1 < lo18 && c1 < sm150 && e20 < e50) {{ g_stDir[idx] = -1; g_stEnt[idx] = c1; g_stPk[idx] = c1; g_stTr[idx] = c1 + 3.0 * a20; g_stCoil[idx] = coil; }} }}
      }}
      else if(g_stDir[idx] == -1)
      {{
         if(c1 < g_stPk[idx]) g_stPk[idx] = c1;
         g_stTr[idx] = MathMin(g_stTr[idx], c1 + 3.0 * a20);
         if(c1 > g_stTr[idx]) {{ g_stDir[idx] = 0; if(c1 > hi20 && c1 > sm150 && e20 > e50) {{ g_stDir[idx] = 1; g_stEnt[idx] = c1; g_stPk[idx] = c1; g_stTr[idx] = c1 - 4.2 * a20; g_stCoil[idx] = coil; }} }}
      }}
      double sCl = 0.0;
      if(g_stDir[idx] == 1)
      {{
         double g = (c1 - g_stEnt[idx]) / a14, ddp = (g_stPk[idx] - c1) / a14, cb = g_stCoil[idx] ? 1.15 : 1.00;
         sCl = (g >= 5.5 && ddp < 2.2) ? (3.10 * cb) : ((g >= 2.8 && ddp < 2.4) ? (2.30 * cb) : ((g >= 1.1 && ddp < 2.8) ? (1.60 * cb) : (1.00 * cb)));
      }}
      else if(g_stDir[idx] == -1)
      {{
         double g = (g_stEnt[idx] - c1) / a14, ddp = (c1 - g_stPk[idx]) / a14;
         sCl = (g >= 3.5 && ddp < 2.0) ? -2.05 : ((g >= 1.4 && ddp < 2.5) ? -1.35 : -0.85);
      }}
      double hm34 = CalcHMA_Sym(sym, tf, 34, 1), hm34p = CalcHMA_Sym(sym, tf, 34, 2), hm89 = CalcHMA_Sym(sym, tf, 89, 1);
      double sq = CalcAnnualVol_Sym(sym, tf, bpy, 10, 1) / MathMax(CalcAnnualVol_Sym(sym, tf, bpy, 60, 1), 0.05);
      double boost = (sq < 0.85) ? 1.35 : ((sq > 1.65) ? 0.75 : 1.0);
      double sHm = (hm34 > hm34p && hm34 > hm89 && c1 > sm150) ? (1.15 * boost) : ((InpAllowShort && hm34 < hm34p && hm34 < hm89 && c1 < sm150) ? (-0.95 * boost) : ((hm34 > hm34p && c1 > s200) ? 0.65 : 0.0));
      double ibs = CalcIBSSym(sym, tf, 1), r2 = CalcRSI_Sym(sym, tf, 2, 1);
      double sMr = (c1 > s200 && (ibs < 0.18 || r2 < 12.0)) ? 0.75 : ((InpAllowShort && c1 < s200 && (ibs > 0.82 || r2 > 88.0)) ? -0.75 : 0.0);
      return MathMax(-2.60, MathMin(3.40, 0.65 * sCl + 0.40 * sHm + 0.40 * sMr));
   }}

   if(sid == "omni_ustec_hybrid_d1")
   {{
      double ibs = CalcIBSSym(sym, tf, 1), h2 = iHigh(sym, tf, 2);
      double r2_1 = CalcRSI_Sym(sym, tf, 2, 1), r2_2 = CalcRSI_Sym(sym, tf, 2, 2);
      double crsi2 = 0.5 * (r2_1 + r2_2);
      double e10 = CalcEMA_Sym(sym, tf, 10, 1), e20 = CalcEMA_Sym(sym, tf, 20, 1), e30 = CalcEMA_Sym(sym, tf, 30, 1), s200 = CalcSMA_Sym(sym, tf, 200, 1);
      double c22 = iClose(sym, tf, 22);
      double roc21 = (c22 > 0.0) ? (c1 / c22 - 1.0) : 0.0;
      double hi20 = CalcHighestHigh_Sym(sym, tf, 20, 2), hi55 = CalcHighestHigh_Sym(sym, tf, 55, 2), lo20 = CalcLowestLow_Sym(sym, tf, 20, 2);
      bool calm = CalcAnnualVol_Sym(sym, tf, bpy, 10, 1) <= CalcAnnualVol_Sym(sym, tf, bpy, 60, 1) * 1.05;
      double sTr = 0.0;
      if(c1 > s200)
      {{
         if(ibs < 0.22 || crsi2 < 20.0) sTr = 2.65;
         else if(calm && c1 > hi55) sTr = 3.20;
         else if(calm && c1 > hi20) sTr = 2.40;
         else if(calm || c1 > e20) sTr = 1.65;
         else sTr = 1.00;
      }}
      else if(InpAllowShort && e10 < e30 && roc21 < 0.0 && ibs > 0.25 && r2_1 > 15.0)
         sTr = (c1 < lo20 || ibs > 0.75 || r2_1 > 80.0) ? -1.75 : -1.05;
      else if(c1 > e20 && ibs < 0.20)
         sTr = 0.65;
      if(g_stDir[idx] == 0)
      {{
         if(c1 > s200 && (ibs < 0.22 || crsi2 < 22.0)) g_stDir[idx] = 1;
      }}
      else if(c1 > h2 || ibs > 0.78) g_stDir[idx] = 0;
      double sMr = (g_stDir[idx] == 1) ? 1.0 : 0.0;
      double base = 0.48 * sTr + 0.55 * sMr;
      if(InpAllowShort && c1 < s200 && e10 < e30)
      {{
         if(roc21 < 0.0 && (ibs > 0.72 || r2_1 > 78.0)) base = MathMin(base, -1.75);
         else if(roc21 < -0.02 && ibs > 0.25 && r2_1 > 18.0) base = MathMin(base, -1.25);
      }}
      return MathMax(-2.20, MathMin(2.40, base));
   }}

   if(sid == "apex_btc_h2_quad")
   {{
      double c2 = iClose(sym, tf, 2), o1 = iOpen(sym, tf, 1);
      double h1 = iHigh(sym, tf, 1), l1 = iLow(sym, tf, 1);
      double a14 = MathMax(CalcATR_Sym(sym, tf, 14, 1), 1e-9), a20 = MathMax(CalcATR_Sym(sym, tf, 20, 1), 1e-9);
      double eCore = CalcEMA_Sym(sym, tf, 400, 1), eD50 = CalcEMA_Sym(sym, tf, 600, 1);
      double r19 = CalcRSI_Sym(sym, tf, 19, 1);
      double chop14 = CalcChoppiness_Sym(sym, tf, 14, 1);
      double adx14 = 0.0, pdi14 = 0.0, mdi14 = 0.0;
      CalcADX_Sym(sym, tf, 14, 1, adx14, pdi14, mdi14);
      MqlDateTime dtBar; TimeToStruct(iTime(sym, tf, 1), dtBar);
      bool isWknd = (dtBar.day_of_week == 0 || dtBar.day_of_week == 6);

      if(g_stCd[idx] > 0) g_stCd[idx]--;
      if(g_stCd2[idx] > 0) g_stCd2[idx]--;
      if(g_stCd3[idx] > 0) g_stCd3[idx]--;
      if(g_stCd4[idx] > 0) g_stCd4[idx]--;

      double lo6 = CalcLowestLow_Sym(sym, tf, 6, 1);
      if((c1 - lo6) > 3.5 * a14 && c1 > c2 && (c1 - o1) > 1.0 * a14)
      {{
         g_stCd2[idx] = 12;
         if(g_stDir[idx] == -1) g_stDir[idx] = 0;
         if(g_stAuxSt[idx] == -1) g_stAuxSt[idx] = 0;
         if(g_stAuxSt2[idx] == -1) g_stAuxSt2[idx] = 0;
      }}
      bool volStop = (c1 < (CalcHighestHigh_Sym(sym, tf, 160, 2) - 6.0 * a14));

      if(g_stDir[idx] == 1)
      {{
         if(c1 > g_stPk[idx]) g_stPk[idx] = c1;
         g_stTr[idx] = MathMax(g_stTr[idx], c1 - 3.2 * a14);
         if(c1 < g_stTr[idx]) {{ g_stDir[idx] = 0; g_stCd[idx] = 6; }}
      }}
      else if(g_stDir[idx] == -1)
      {{
         if(c1 < g_stPk[idx]) g_stPk[idx] = c1;
         g_stTr[idx] = MathMin(g_stTr[idx], c1 + 3.0 * a14);
         if(c1 > g_stTr[idx]) {{ g_stDir[idx] = 0; g_stCd[idx] = 6; }}
      }}
      if(g_stDir[idx] == 0 && g_stCd[idx] == 0 && !isWknd)
      {{
         if(c1 > eCore + 0.20 * a14 && c1 > eD50 && r19 < 72.0 && chop14 <= 55.0 && !volStop)
         {{ g_stDir[idx] = 1; g_stEnt[idx] = c1; g_stPk[idx] = c1; g_stTr[idx] = c1 - 3.2 * a14; }}
         else if(InpAllowShort && g_stCd2[idx] == 0 && c1 < eCore - 0.20 * a14 && c1 < eD50 && r19 > 28.0 && chop14 <= 55.0)
         {{ g_stDir[idx] = -1; g_stEnt[idx] = c1; g_stPk[idx] = c1; g_stTr[idx] = c1 + 3.0 * a14; }}
      }}
      int e1Layer = 0; double e1W = 0.0;
      if(g_stDir[idx] == 1)
      {{
         double g = (c1 - g_stEnt[idx]) / a14, ddp = (g_stPk[idx] - c1) / a14;
         bool fr = (g_stTr[idx] >= g_stEnt[idx]);
         if(g >= 5.5 && fr && ddp < 2.2 && chop14 <= 55.0) {{ e1Layer = 3; e1W = 2.45; }}
         else if(g >= 2.2 && (fr || g >= 2.8) && ddp < 2.4 && chop14 <= 55.0) {{ e1Layer = 2; e1W = 1.75; }}
         else {{ e1Layer = 1; e1W = 1.05; }}
      }}
      else if(g_stDir[idx] == -1)
      {{
         double g = (g_stEnt[idx] - c1) / a14, ddp = (c1 - g_stPk[idx]) / a14;
         bool fr = (g_stTr[idx] <= g_stEnt[idx]);
         if(g >= 3.5 && fr && ddp < 2.0) {{ e1Layer = 2; e1W = -1.65; }}
         else {{ e1Layer = 1; e1W = -1.00; }}
      }}

      if(g_stAuxSt[idx] == 1)
      {{
         g_stAge[idx]++;
         if((c1 - g_stEnt2[idx]) >= 1.2 * a20) g_stAuxTr[idx] = MathMax(g_stAuxTr[idx], c1 - 2.4 * a20);
         if(c1 < g_stAuxTr[idx] || (g_stAge[idx] >= 16 && (c1 - g_stEnt2[idx]) < 0.3 * a20)) {{ g_stAuxSt[idx] = 0; g_stCd3[idx] = 6; }}
      }}
      else if(g_stAuxSt[idx] == -1)
      {{
         g_stAge[idx]++;
         if((g_stEnt2[idx] - c1) >= 1.2 * a20) g_stAuxTr[idx] = MathMin(g_stAuxTr[idx], c1 + 2.2 * a20);
         if(c1 > g_stAuxTr[idx] || (g_stAge[idx] >= 16 && (g_stEnt2[idx] - c1) < 0.3 * a20)) {{ g_stAuxSt[idx] = 0; g_stCd3[idx] = 6; }}
      }}
      if(g_stAuxSt[idx] == 0 && g_stCd3[idx] == 0 && !isWknd && chop14 <= 52.0 && (h1 - l1) <= 2.8 * a20)
      {{
         bool sqzP = false;
         for(int s = 3; s <= 8; s++)
         {{
            double bm = 0.0, bu = 0.0, bl = 0.0;
            CalcBB_Bands_Sym(sym, tf, 20, 2.0, s, bm, bu, bl);
            double ke = CalcEMA_Sym(sym, tf, 20, s), ka = CalcATR_Sym(sym, tf, 20, s);
            if(bu < ke + 1.8 * ka && bl > ke - 1.8 * ka) {{ sqzP = true; break; }}
         }}
         if(sqzP)
         {{
            double hi9 = CalcHighestHigh_Sym(sym, tf, 9, 2), lo9 = CalcLowestLow_Sym(sym, tf, 9, 2);
            if(c1 > hi9 && c1 > o1 && c1 > eD50 && !volStop)
            {{ g_stAuxSt[idx] = 1; g_stEnt2[idx] = c1; g_stAuxTr[idx] = c1 - 2.4 * a20; g_stAge[idx] = 0; }}
            else if(InpAllowShort && g_stCd2[idx] == 0 && c1 < lo9 && c1 < o1 && c1 < eD50)
            {{ g_stAuxSt[idx] = -1; g_stEnt2[idx] = c1; g_stAuxTr[idx] = c1 + 2.2 * a20; g_stAge[idx] = 0; }}
         }}
      }}

      if(g_stAuxSt2[idx] == 1)
      {{
         g_stAge2[idx]++;
         if((c1 - g_stEnt3[idx]) >= 1.2 * a14) g_stAuxTr2[idx] = MathMax(g_stAuxTr2[idx], c1 - 2.6 * a14);
         if(c1 < g_stAuxTr2[idx] || (g_stAge2[idx] >= 20 && (c1 - g_stEnt3[idx]) < 0.25 * a14)) {{ g_stAuxSt2[idx] = 0; g_stCd4[idx] = 6; }}
      }}
      else if(g_stAuxSt2[idx] == -1)
      {{
         g_stAge2[idx]++;
         if((g_stEnt3[idx] - c1) >= 1.2 * a14) g_stAuxTr2[idx] = MathMin(g_stAuxTr2[idx], c1 + 2.4 * a14);
         if(c1 > g_stAuxTr2[idx] || (g_stAge2[idx] >= 20 && (g_stEnt3[idx] - c1) < 0.25 * a14)) {{ g_stAuxSt2[idx] = 0; g_stCd4[idx] = 6; }}
      }}
      if(g_stAuxSt2[idx] == 0 && g_stCd4[idx] == 0 && !isWknd && adx14 >= 24.0 && chop14 <= 52.0 && (h1 - l1) <= 2.8 * a14)
      {{
         double hi18 = CalcHighestHigh_Sym(sym, tf, 18, 2), lo18 = CalcLowestLow_Sym(sym, tf, 18, 2);
         if(c1 > hi18 && c1 > o1 && pdi14 > mdi14 && c1 > eD50 && !volStop)
         {{ g_stAuxSt2[idx] = 1; g_stEnt3[idx] = c1; g_stAuxTr2[idx] = c1 - 2.6 * a14; g_stAge2[idx] = 0; }}
         else if(InpAllowShort && g_stCd2[idx] == 0 && c1 < lo18 && c1 < o1 && mdi14 > pdi14 && c1 < eD50)
         {{ g_stAuxSt2[idx] = -1; g_stEnt3[idx] = c1; g_stAuxTr2[idx] = c1 + 2.4 * a14; g_stAge2[idx] = 0; }}
      }}

      double asBuy  = (g_stDir[idx] <= 0) ? 1.30 : ((e1Layer >= 2) ? 0.55 : 0.90);
      double asSell = (g_stDir[idx] >= 0) ? 1.20 : 0.60;
      double e3W = (g_stAuxSt[idx] == 1) ? (0.75 * asBuy) : ((g_stAuxSt[idx] == -1) ? (-0.65 * asSell) : 0.0);
      double e4W = (g_stAuxSt2[idx] == 1) ? (0.65 * asBuy) : ((g_stAuxSt2[idx] == -1) ? (-0.55 * asSell) : 0.0);
      return MathMax(-2.50, MathMin(3.30, e1W + e3W + e4W));
   }}

   if(sid == "apex_eth_h4_quad")
   {{
      double c2 = iClose(sym, tf, 2), o1 = iOpen(sym, tf, 1);
      double h1 = iHigh(sym, tf, 1), l1 = iLow(sym, tf, 1);
      double l2 = iLow(sym, tf, 2), l3 = iLow(sym, tf, 3);
      double a14 = MathMax(CalcATR_Sym(sym, tf, 14, 1), 1e-9), a20 = MathMax(CalcATR_Sym(sym, tf, 20, 1), 1e-9);
      double hmF = CalcHMA_Sym(sym, tf, 120, 1), hmFp = CalcHMA_Sym(sym, tf, 120, 2), hmS = CalcHMA_Sym(sym, tf, 300, 1);
      double eMac = CalcEMA_Sym(sym, tf, 360, 1), sMac = CalcSMA_Sym(sym, tf, 720, 1);
      double chop14 = CalcChoppiness_Sym(sym, tf, 14, 1), r3 = CalcRSI_Sym(sym, tf, 3, 1);
      double adx14 = 0.0, pdi14 = 0.0, mdi14 = 0.0;
      CalcADX_Sym(sym, tf, 14, 1, adx14, pdi14, mdi14);
      MqlDateTime dtBar; TimeToStruct(iTime(sym, tf, 1), dtBar);
      bool isWknd = (dtBar.day_of_week == 0 || dtBar.day_of_week == 6);

      if(g_stCd2[idx] > 0) g_stCd2[idx]--;
      double lo3 = MathMin(l1, MathMin(l2, l3));
      if((c1 - lo3) > 3.8 * a14 && c1 > c2 && (c1 - o1) > 1.0 * a14)
      {{
         g_stCd2[idx] = 6;
         if(g_stAuxSt[idx] == -1) g_stAuxSt[idx] = 0;
      }}

      bool strongBull = (hmF > hmFp && hmF > hmS && c1 > eMac && c1 > sMac);
      bool mildBull   = (hmF > hmFp && c1 > sMac);
      bool strongBear = (InpAllowShort && hmF < hmFp && hmF < hmS && c1 < eMac && c1 < sMac);
      bool mildBear   = (InpAllowShort && hmF < hmFp && c1 < eMac && c1 < sMac && adx14 >= 20.0);
      int rawDir = (strongBull || mildBull) ? 1 : (((strongBear || mildBear) && g_stCd2[idx] == 0) ? -1 : 0);
      if(rawDir != g_stDir[idx]) {{ g_stDir[idx] = rawDir; g_stEnt[idx] = c1; g_stPk[idx] = c1; }}
      else if(g_stDir[idx] == 1 && c1 > g_stPk[idx]) g_stPk[idx] = c1;
      else if(g_stDir[idx] == -1 && c1 < g_stPk[idx]) g_stPk[idx] = c1;

      int e1Layer = 0; double e1W = 0.0;
      if(g_stDir[idx] == 1)
      {{
         double g = (c1 - g_stEnt[idx]) / a14, ddp = (g_stPk[idx] - c1) / a14;
         if(!strongBull) {{ e1Layer = 1; e1W = 0.70; }}
         else if(g >= 5.5 && ddp < 2.2 && chop14 <= 58.0) {{ e1Layer = 3; e1W = 2.65; }}
         else if(g >= 2.5 && ddp < 2.4 && chop14 <= 58.0) {{ e1Layer = 2; e1W = 1.90; }}
         else {{ e1Layer = 1; e1W = 1.15; }}
      }}
      else if(g_stDir[idx] == -1)
      {{
         double g = (g_stEnt[idx] - c1) / a14, ddp = (c1 - g_stPk[idx]) / a14;
         if(strongBear && g >= 4.0 && ddp < 2.0 && chop14 <= 58.0) {{ e1Layer = 3; e1W = -2.60; }}
         else if(strongBear && g >= 1.8 && ddp < 2.4) {{ e1Layer = 2; e1W = -1.80; }}
         else {{ e1Layer = 1; e1W = -1.20; }}
      }}

      if(g_stAuxSt[idx] == 1)
      {{
         g_stAge[idx]++;
         if((c1 - g_stEnt2[idx]) >= 1.2 * a20) g_stAuxTr[idx] = MathMax(g_stAuxTr[idx], c1 - 3.0 * a20);
         if(c1 < g_stAuxTr[idx] || (g_stAge[idx] >= 10 && (c1 - g_stEnt2[idx]) < 0.35 * a20)) g_stAuxSt[idx] = 0;
      }}
      else if(g_stAuxSt[idx] == -1)
      {{
         g_stAge[idx]++;
         if((g_stEnt2[idx] - c1) >= 1.2 * a20) g_stAuxTr[idx] = MathMin(g_stAuxTr[idx], c1 + 2.6 * a20);
         if(c1 > g_stAuxTr[idx] || (g_stAge[idx] >= 10 && (g_stEnt2[idx] - c1) < 0.35 * a20)) g_stAuxSt[idx] = 0;
      }}
      if(g_stAuxSt[idx] == 0 && !isWknd && chop14 <= 56.0 && (h1 - l1) <= 2.8 * a20)
      {{
         bool sqzP = false;
         for(int s = 3; s <= 8; s++)
         {{
            double bm = 0.0, bu = 0.0, bl = 0.0;
            CalcBB_Bands_Sym(sym, tf, 20, 2.0, s, bm, bu, bl);
            double ke = CalcEMA_Sym(sym, tf, 20, s), ka = CalcATR_Sym(sym, tf, 20, s);
            if(bu < ke + 1.8 * ka && bl > ke - 1.8 * ka) {{ sqzP = true; break; }}
         }}
         if(sqzP)
         {{
            double hi12 = CalcHighestHigh_Sym(sym, tf, 12, 2), lo12 = CalcLowestLow_Sym(sym, tf, 12, 2);
            if(c1 > hi12 && c1 > o1 && c1 > eMac)
            {{ g_stAuxSt[idx] = 1; g_stEnt2[idx] = c1; g_stAuxTr[idx] = c1 - 3.0 * a20; g_stAge[idx] = 0; }}
            else if(InpAllowShort && g_stCd2[idx] == 0 && c1 < lo12 && c1 < o1 && c1 < eMac)
            {{ g_stAuxSt[idx] = -1; g_stEnt2[idx] = c1; g_stAuxTr[idx] = c1 + 2.6 * a20; g_stAge[idx] = 0; }}
         }}
      }}

      double asB = (g_stDir[idx] <= 0) ? 1.30 : ((e1Layer >= 2) ? 0.50 : 0.85);
      double asS = (g_stDir[idx] >= 0) ? 1.25 : ((e1Layer >= 2) ? 0.50 : 0.85);
      double e3W = (g_stAuxSt[idx] == 1) ? (0.95 * asB) : ((g_stAuxSt[idx] == -1) ? (-1.10 * asS) : 0.0);
      double e4W = (g_stDir[idx] == 1 && r3 < 15.0) ? 0.45 : ((InpAllowShort && g_stDir[idx] == -1 && r3 > 85.0 && g_stCd2[idx] == 0) ? -0.55 : 0.0);
      return MathMax(-2.80, MathMin(3.35, e1W + e3W + e4W));
   }}

   if(sid == "apex_bnb_d1_ens" || sid == "apex_sol_d1_ens")
   {{
      double bearScale = (sid == "apex_sol_d1_ens") ? 1.25 : 1.20;
      double a14 = MathMax(CalcATR_Sym(sym, tf, 14, 1), 1e-9);
      double e20 = CalcEMA_Sym(sym, tf, 20, 1), e50 = CalcEMA_Sym(sym, tf, 50, 1), s150 = CalcSMA_Sym(sym, tf, 150, 1);
      double hm34 = CalcHMA_Sym(sym, tf, 34, 1), hm34p = CalcHMA_Sym(sym, tf, 34, 2), hm89 = CalcHMA_Sym(sym, tf, 89, 1);
      double chop14 = CalcChoppiness_Sym(sym, tf, 14, 1);
      double yz10 = CalcAnnualVol_Sym(sym, tf, bpy, 10, 1), yz60 = CalcAnnualVol_Sym(sym, tf, bpy, 60, 1);
      int lbs[4] = {{10, 20, 40, 80}};
      double tot = 0.0;
      for(int k = 0; k < 4; k++)
      {{
         int L = lbs[k];
         double hi = CalcHighestHigh_Sym(sym, tf, L, 2), lo = CalcLowestLow_Sym(sym, tf, L, 2);
         int st = g_stDirArr[idx][k];
         if(st == 1)
         {{
            g_stTrArr[idx][k] = MathMax(g_stTrArr[idx][k], c1 - 3.6 * a14);
            if(c1 < g_stTrArr[idx][k] || c1 < lo)
            {{
               st = (InpAllowShort && c1 < lo && c1 < e50) ? -1 : 0;
               g_stTrArr[idx][k] = c1 + 2.8 * a14;
            }}
         }}
         else if(st == -1)
         {{
            g_stTrArr[idx][k] = MathMin(g_stTrArr[idx][k], c1 + 2.8 * a14);
            if(c1 > g_stTrArr[idx][k] || c1 > hi)
            {{
               st = (c1 > hi && c1 > e50) ? 1 : 0;
               g_stTrArr[idx][k] = c1 - 3.6 * a14;
            }}
         }}
         else
         {{
            if(c1 > hi && c1 > e50 && chop14 <= 58.0) {{ st = 1; g_stTrArr[idx][k] = c1 - 3.6 * a14; }}
            else if(InpAllowShort && c1 < lo && c1 < e50 && chop14 <= 58.0) {{ st = -1; g_stTrArr[idx][k] = c1 + 2.8 * a14; }}
         }}
         g_stDirArr[idx][k] = st;
         tot += (st == 1) ? 1.0 : ((st == -1) ? (-1.0 * bearScale) : 0.0);
      }}
      double avg = tot / 4.0;
      double e1 = (avg >= 0.99) ? 2.60 : ((avg <= -0.95 * bearScale) ? (-2.15 * bearScale) : (avg * 1.85));
      double sq = yz10 / MathMax(yz60, 0.05);
      double boost = (sq < 0.85) ? 1.28 : ((sq > 1.65) ? 0.78 : 1.0);
      double e2 = 0.0;
      if(hm34 > hm34p && hm34 > hm89 && c1 > s150) e2 = 1.20 * boost;
      else if(InpAllowShort && hm34 < hm34p && hm34 < hm89 && c1 < s150) e2 = -1.15 * boost * bearScale;
      else if(InpAllowShort && hm34 < hm34p && c1 < e20 && e20 < e50) e2 = -0.65 * bearScale;
      return MathMax(-2.65, MathMin(3.30, 0.62 * e1 + 0.45 * e2));
   }}

   if(sid == "apex_ukoil_d1")
   {{
      double c64 = iClose(sym, tf, 64);
      if(c64 <= 0.0) return 0.0;
      double e100 = CalcEMA_Sym(sym, tf, 100, 1);
      double a14 = MathMax(CalcATR_Sym(sym, tf, 14, 1), 1e-9);
      double r4 = CalcRSI_Sym(sym, tf, 4, 1);
      double ibs = CalcIBSSym(sym, tf, 1);
      double yz10 = CalcAnnualVol_Sym(sym, tf, bpy, 10, 1), yz60 = CalcAnnualVol_Sym(sym, tf, bpy, 60, 1);
      double hi15 = CalcHighestHigh_Sym(sym, tf, 15, 2), lo15 = CalcLowestLow_Sym(sym, tf, 15, 2);
      double hi8 = CalcHighestHigh_Sym(sym, tf, 8, 2), lo8 = CalcLowestLow_Sym(sym, tf, 8, 2);
      double roc63 = c1 / c64 - 1.0;
      if(g_stDir[idx] == 0)
      {{
         if(c1 > hi15) {{ g_stDir[idx] = 1; g_stEnt[idx] = c1; }}
         else if(InpAllowShort && c1 < lo15) {{ g_stDir[idx] = -1; g_stEnt[idx] = c1; }}
      }}
      else if(g_stDir[idx] == 1 && c1 < lo8)
      {{
         g_stDir[idx] = (InpAllowShort && c1 < lo15) ? -1 : 0;
         if(g_stDir[idx] == -1) g_stEnt[idx] = c1;
      }}
      else if(g_stDir[idx] == -1 && c1 > hi8)
      {{
         g_stDir[idx] = (c1 > hi15) ? 1 : 0;
         if(g_stDir[idx] == 1) g_stEnt[idx] = c1;
      }}
      double e1 = 0.0;
      if(g_stDir[idx] == 1)
         e1 = ((c1 - g_stEnt[idx]) / a14 >= 3.0 && roc63 > 0.0) ? 2.15 : (((c1 - g_stEnt[idx]) / a14 >= 1.5) ? 1.65 : 1.20);
      else if(g_stDir[idx] == -1)
         e1 = ((g_stEnt[idx] - c1) / a14 >= 3.0 && roc63 < 0.0) ? -1.90 : (((g_stEnt[idx] - c1) / a14 >= 1.5) ? -1.50 : -1.10);

      double h2 = iHigh(sym, tf, 2), l2 = iLow(sym, tf, 2);
      if(g_stAuxSt[idx] == 1)
      {{
         g_stAge[idx]++;
         if(c1 > h2 || ibs > 0.78 || g_stAge[idx] >= 5) g_stAuxSt[idx] = 0;
      }}
      else if(g_stAuxSt[idx] == -1)
      {{
         g_stAge[idx]++;
         if(c1 < l2 || ibs < 0.22 || g_stAge[idx] >= 5) g_stAuxSt[idx] = 0;
      }}
      if(g_stAuxSt[idx] == 0)
      {{
         if(c1 > e100 && roc63 > 0.0 && (r4 < 24.0 || ibs < 0.20)) {{ g_stAuxSt[idx] = 1; g_stAge[idx] = 0; }}
         else if(InpAllowShort && c1 < e100 && roc63 < 0.0 && (r4 > 76.0 || ibs > 0.80)) {{ g_stAuxSt[idx] = -1; g_stAge[idx] = 0; }}
      }}
      double e2 = (g_stAuxSt[idx] == 1) ? 0.85 : ((g_stAuxSt[idx] == -1) ? -0.85 : 0.0);
      double vFac = (yz10 > yz60 * 1.55) ? 0.75 : ((yz10 < yz60 * 0.90) ? 1.10 : 1.0);
      return MathMax(-2.40, MathMin(2.60, (0.72 * e1 + 0.42 * e2) * vFac));
   }}

   if(sid == "apex_chfjpy_d1")
   {{
      double c22 = iClose(sym, tf, 22), c64 = iClose(sym, tf, 64), c253 = iClose(sym, tf, 253);
      if(c22 <= 0.0 || c64 <= 0.0 || c253 <= 0.0) return 0.0;
      double r12_1 = c22 / c253 - 1.0, r3 = c1 / c64 - 1.0, r1 = c1 / c22 - 1.0;
      double a14 = MathMax(CalcATR_Sym(sym, tf, 14, 1), 1e-9);
      double e20 = CalcEMA_Sym(sym, tf, 20, 1), s200 = CalcSMA_Sym(sym, tf, 200, 1);
      bool calm = CalcAnnualVol_Sym(sym, tf, bpy, 10, 1) <= CalcAnnualVol_Sym(sym, tf, bpy, 60, 1) * 1.15;
      bool bull = (r12_1 > 0.0 && r3 > 0.0 && c1 > s200);
      bool bear = (InpAllowShort && r12_1 < -0.02 && r3 < -0.02 && c1 < s200 && c1 < e20);
      int rawD = bull ? 1 : (bear ? -1 : 0);
      if(rawD != g_stDir[idx]) {{ g_stDir[idx] = rawD; g_stEnt[idx] = c1; g_stPk[idx] = c1; }}
      else if(g_stDir[idx] == 1 && c1 > g_stPk[idx]) g_stPk[idx] = c1;
      else if(g_stDir[idx] == -1 && c1 < g_stPk[idx]) g_stPk[idx] = c1;
      if(g_stDir[idx] == 1)
      {{
         double g = (c1 - g_stEnt[idx]) / a14, ddp = (g_stPk[idx] - c1) / a14;
         if(g >= 3.5 && r1 > 0.0 && ddp < 2.2) return calm ? 2.40 : 1.85;
         if(g >= 1.5 && c1 > e20 && ddp < 2.4) return 1.75;
         return (c1 > e20) ? 1.25 : 0.85;
      }}
      if(g_stDir[idx] == -1)
         return ((g_stEnt[idx] - c1) / a14 >= 2.0) ? -1.55 : -1.00;
      return 0.0;
   }}
   return 0.0;
}}

void OnTick()
{{
   double eq = AccountInfoDouble(ACCOUNT_EQUITY);
   MqlDateTime nowDt;
   TimeToStruct(TimeCurrent(), nowDt);
   int dayKey = nowDt.year * 1000 + nowDt.day_of_year;
   if(dayKey != g_lastDayKey)
   {{
      g_lastDayKey = dayKey;
      g_dayStartEq = eq;
   }}
   bool dailyKill = (g_dayStartEq > 0.0 && ((g_dayStartEq - eq) / g_dayStartEq) * 100.0 >= InpDailyLossLimitPct);

   double ddMult = GetDDBrakeMult();
   double baseVolTarget = (InpTargetVolPct / 100.0) / MathSqrt((double)AV_SLEEVE_COUNT);
   double baseLevCap = InpMaxLeverage / MathPow((double)AV_SLEEVE_COUNT, 0.35);

   for(int i = 0; i < AV_SLEEVE_COUNT; i++)
   {{
      string sym = g_slvSym[i];
      ENUM_TIMEFRAMES tf = g_slvTF[i];
      int magicNum = g_slvMagic[i];
      bool isNew = IsNewBar_Sym(i);
      if(isNew)
      {{
         g_slvLastSig[i] = GetSleeveSignal(i, sym, tf);
         g_slvPending[i] = true;
      }}
      if(!g_slvPending[i]) continue;

      double sig = g_slvLastSig[i];
      double annVol20 = CalcAnnualVol_Sym(sym, tf, g_slvBPY[i], 20, 1);
      double annVol = InpUseFastCrashVol ? MathMax(CalcAnnualVol_Sym(sym, tf, g_slvBPY[i], 10, 1), annVol20) : annVol20;
      double sleeveVolTarget = g_useCustomWt ? ((InpTargetVolPct / 100.0) * (g_slvWt[i] / MathMax(g_wtNormL2, 1e-6))) : baseVolTarget;
      double sleeveLevCap = g_useCustomWt ? (InpMaxLeverage * (g_slvWt[i] / MathMax(g_wtNormL1, 1e-6)) * MathPow((double)AV_SLEEVE_COUNT, 0.65)) : baseLevCap;
      double targetWeight = sig * (sleeveVolTarget / MathMax(annVol, 0.06)) * ddMult;
      targetWeight = MathMax(-sleeveLevCap, MathMin(sleeveLevCap, targetWeight));

      if(MathAbs(targetWeight) < 0.015)
      {{
         CloseOwnPositions_Sym(sym, magicNum);
         g_slvPending[i] = false;
         continue;
      }}

      ENUM_ORDER_TYPE oType = (targetWeight > 0.0) ? ORDER_TYPE_BUY : ORDER_TYPE_SELL;
      double price = (oType == ORDER_TYPE_BUY) ? SymbolInfoDouble(sym, SYMBOL_ASK) : SymbolInfoDouble(sym, SYMBOL_BID);
      double atr14 = CalcATR_Sym(sym, tf, 14, 1);
      int digits = (int)SymbolInfoInteger(sym, SYMBOL_DIGITS);
      if(atr14 <= 0.0 || price <= 0.0) continue;

      double slDist = atr14 * g_slvSLMult[i];
      double targetLots = CalcSafeLots_Sym(i, sym, g_slvHMR[i], MathAbs(targetWeight), oType, price, slDist);
      double curLots = CurrentNetLots_Sym(sym, magicNum);
      double signedTarget = (targetWeight > 0.0) ? targetLots : -targetLots;

      if(targetLots <= 0.0)
      {{
         CloseOwnPositions_Sym(sym, magicNum);
         g_slvPending[i] = false;
         continue;
      }}
      if(curLots * signedTarget < 0.0)
      {{
         CloseOwnPositions_Sym(sym, magicNum);
         curLots = 0.0;
      }}
      if(curLots != 0.0 && MathAbs(signedTarget - curLots) / MathMax(MathAbs(curLots), 1e-6) < InpRebalInertia)
      {{
         g_slvPending[i] = false;
         continue;
      }}

      double step = SymbolInfoDouble(sym, SYMBOL_VOLUME_STEP);
      double minLot = SymbolInfoDouble(sym, SYMBOL_VOLUME_MIN);
      double delta = MathFloor((MathAbs(signedTarget - curLots)) / step) * step;
      if(delta < minLot)
      {{
         g_slvPending[i] = false;
         continue;
      }}

      double sl = (oType == ORDER_TYPE_BUY) ? NormalizeDouble(price - slDist, digits) : NormalizeDouble(price + slDist, digits);
      if(MathAbs(signedTarget) > MathAbs(curLots))
      {{
         if(dailyKill)
         {{
            g_slvPending[i] = false;
            continue;
         }}
         long spreadPts = SymbolInfoInteger(sym, SYMBOL_SPREAD);
         if(spreadPts > g_slvMaxSp[i]) continue;
         OpenSplitPosition_Sym(sym, magicNum, oType, delta, price, sl, "AV_MA_" + g_slvId[i]);
         SyncStopLoss_Sym(sym, magicNum, oType, sl);
         g_slvPending[i] = false;
      }}
      else
      {{
         PartialCloseOwnPositions_Sym(sym, magicNum, delta);
         SyncStopLoss_Sym(sym, magicNum, oType, sl);
         g_slvPending[i] = false;
      }}
   }}
}}
//+------------------------------------------------------------------+
"""
    return code, fname


def _generate_v2_discrete_mql5(
    spec: dict[str, Any],
    tier: dict[str, Any],
    capital: float,
    account_type: str,
    leverage: int,
    swap_free: bool,
    magic: int,
) -> tuple[str, str]:
    """Generate true v2.00 Discrete Multi-Ticket MQL5 EA (zero rebal-trim churn, bps guard, ALL-layer Free-Roll)."""
    v2_tier = V2_DISCRETE_TIERS.get(tier["id"], V2_DISCRETE_TIERS["balanced"])
    tf_order = {"D1": 0, "H4": 1}
    raw_engines = list(spec.get("v2_engines", []))
    engines = sorted(raw_engines, key=lambda e: tf_order.get(e["tf"], 2))
    k = len(engines)
    t1, t2, t3 = [abs(x) * 100.0 for x in v2_tier["dd_tiers"]]
    m1, m2, m3 = v2_tier["dd_mults"]
    kind_id_map = {"XAU_H4_CLEAN": 1, "XAU_D1": 2, "CRYPTO_H4_CLEAN": 3, "INDEX_D1": 4}
    fname = f"AlphaVault_V2_{spec['id']}_{v2_tier['id']}.mq5"
    acct_note = "Standard Cent, 1 USD = 100 USC" if account_type == "cent" else "Standard / Pro / Raw"
    total_base_mult = sum(float(e.get("risk_mult", 1.0)) for e in engines)
    slv_summary = " + ".join(f"{e['symbol']} {e['tf']}" for e in engines)
    sym_inputs = "\n".join(
        f'input string InpSleeveSymbol_{idx} = "{e["symbol"]}"; // Sleeve {idx + 1}: {e["label"]} ({e["tf"]})'
        for idx, e in enumerate(engines)
    )
    init_defs = "\n".join(
        f'   g_slvKind[{idx}] = {kind_id_map[e["kind"]]}; '
        f'g_slvBaseSym[{idx}] = InpSleeveSymbol_{idx}; '
        f'g_slvTF[{idx}] = {TF_META.get(e["tf"], TF_META["D1"])["mt5_period"]}; '
        f'g_slvBPY[{idx}] = {_exness_mql5_bpy(e["symbol"], e["tf"]):.1f}; '
        f'g_slvBaseMult[{idx}] = {float(e.get("risk_mult", 1.0)):.4f}; '
        f'g_slvHMR[{idx}] = {V2_HMR_LEV.get(e["symbol"], 100.0):.1f}; '
        f'g_slvMaxBps[{idx}] = {V2_MAX_SPREAD_BPS.get(e["symbol"], 10.0):.1f}; '
        f'g_lastBarTime[{idx}] = 0; g_wfCd[{idx}] = 0; g_sqzCd[{idx}] = 0;'
        for idx, e in enumerate(engines)
    )
    primary_hmr = V2_HMR_LEV.get(engines[0]["symbol"], 100.0) if k == 1 else 100.0

    code = f"""//+------------------------------------------------------------------+
//| {fname}
//| AlphaVault MT5 v2.00 Discrete Multi-Ticket Apex EA               |
//| Strategy : {spec['name']}
//| Sleeves  : {slv_summary} (D1 executes BEFORE H4)
//| Tier     : {tier['label']} | RiskScale {v2_tier['risk_scale']:.2f}x | PortRisk {v2_tier['max_port_risk_pct']:.1f}%
//| Parity   : v2.00 Zero Rebal-Trim Churn, Per-Engine Magic,        |
//|            Monotonic Bar-Close Trail (NO Premature BE-Choke),    |
//|            True ALL-Layer Free-Roll, Digit-Free bps Spread Guard |
//| Account  : {acct_note} | Ref Capital {capital:,.0f} USD | Lev 1:{leverage}
//+------------------------------------------------------------------+
#property copyright "AlphaVault Quant Lab"
#property version   "2.00"
#property strict

#define AV2_SLEEVE_COUNT {k}
#define AV2_KIND_XAU_H4   1
#define AV2_KIND_XAU_D1   2
#define AV2_KIND_CRP_H4   3
#define AV2_KIND_IDX_D1   4

#include <Trade\\Trade.mqh>
CTrade trade;

//--- Inputs
input group "=== 1. v2.00 Discrete Risk & Drawdown Brake ==="
input double InpRiskScale        = {v2_tier['risk_scale']:.2f};          // Base Ticket Risk Multiplier
input double InpMaxPortRiskPct   = {v2_tier['max_port_risk_pct']:.1f};   // Max Un-Locked Portfolio Risk (%)
input double InpMaxSymRiskPct    = {v2_tier['max_sym_risk_pct']:.1f};    // Max Un-Locked Per-Symbol Risk (%)
input double InpMaxMarginPct     = {v2_tier['max_margin_pct']:.1f};      // Max Used Margin Cap (% Equity)
input double InpMaxLeverage      = {v2_tier['max_lev']:.2f};             // Max Gross Leverage Cap (x)
input double InpHMRMaxLeverage   = {primary_hmr:.1f};                    // Default Shadow HMR Leverage Floor
input double InpDDTier1Pct       = {t1:.1f};                             // Global DD Brake Tier 1 (%)
input double InpDDTier2Pct       = {t2:.1f};                             // Global DD Brake Tier 2 (%)
input double InpDDTier3Pct       = {t3:.1f};                             // Global DD Brake Tier 3 (%)
input double InpDDMult1          = {m1:.2f};                             // New-Ticket Risk Mult at Tier 1
input double InpDDMult2          = {m2:.2f};                             // New-Ticket Risk Mult at Tier 2
input double InpDDMult3          = {m3:.2f};                             // New-Ticket Risk Mult at Tier 3

input group "=== 2. Execution & Verified Swap-Free Symbols ==="
input bool   InpAllowShort       = true;                                 // Allow Short Sub-Engines
input int    InpMagicNumber      = {magic};                              // Base Magic (slv*100 + eng*10 + layer-1)
input bool   InpExnessSwapFree   = {"true" if swap_free else "false"};   // Exness Extended Swap-Free Flag
{sym_inputs}

//--- Runtime State (strictly isolated per sleeve & engine)
int             g_slvKind[AV2_SLEEVE_COUNT];
string          g_slvBaseSym[AV2_SLEEVE_COUNT];
string          g_slvSym[AV2_SLEEVE_COUNT];
bool            g_slvActive[AV2_SLEEVE_COUNT];
ENUM_TIMEFRAMES g_slvTF[AV2_SLEEVE_COUNT];
double          g_slvBPY[AV2_SLEEVE_COUNT];
double          g_slvBaseMult[AV2_SLEEVE_COUNT];
double          g_slvEffMult[AV2_SLEEVE_COUNT];
double          g_slvHMR[AV2_SLEEVE_COUNT];
double          g_slvMaxBps[AV2_SLEEVE_COUNT];
datetime        g_lastBarTime[AV2_SLEEVE_COUNT];
int             g_wfCd[AV2_SLEEVE_COUNT];
int             g_sqzCd[AV2_SLEEVE_COUNT];
int             g_engCd[AV2_SLEEVE_COUNT][6];
double          g_activeWtSum   = 0.0;
double          g_totalBaseMult = {total_base_mult:.6f};
double          g_hwmEquity     = 0.0;

int MagicFor(int slvIdx, int engIdx, int layer)
{{
   return InpMagicNumber + slvIdx * 100 + engIdx * 10 + (layer - 1);
}}

string GVKeyAtr(int magicNum)
{{
   return "AV2_M_" + IntegerToString(magicNum) + "_ATR";
}}

string ResolveBrokerSymbol(string baseSym, bool &okOut)
{{
   string suffixes[5] = {{"", "m", "c", ".m", "_m"}};
   for(int i = 0; i < 5; i++)
   {{
      string cand = baseSym + suffixes[i];
      if(SymbolSelect(cand, true))
      {{
         double pt = SymbolInfoDouble(cand, SYMBOL_POINT);
         if(pt > 0.0) {{ okOut = true; return cand; }}
      }}
   }}
   okOut = false;
   Print("[AV2] WARNING: symbol unavailable in Market Watch, excluding from active weight: ", baseSym);
   return baseSym;
}}

int OnInit()
{{
   trade.SetDeviationInPoints(50);
   g_hwmEquity = AccountInfoDouble(ACCOUNT_EQUITY);
   for(int i = 0; i < AV2_SLEEVE_COUNT; i++)
   {{
      g_slvActive[i] = false;
      for(int e = 0; e < 6; e++) g_engCd[i][e] = 0;
   }}
{init_defs}
   g_activeWtSum = 0.0;
   for(int i = 0; i < AV2_SLEEVE_COUNT; i++)
   {{
      bool ok = false;
      g_slvSym[i] = ResolveBrokerSymbol(g_slvBaseSym[i], ok);
      g_slvActive[i] = ok;
      if(ok) g_activeWtSum += g_slvBaseMult[i];
   }}
   for(int i = 0; i < AV2_SLEEVE_COUNT; i++)
   {{
      if(g_slvActive[i] && g_activeWtSum > 0.0)
         g_slvEffMult[i] = g_slvBaseMult[i] * (g_totalBaseMult / g_activeWtSum);
      else
         g_slvEffMult[i] = 0.0;
   }}
   Print("[AV2] Ready v2.00 Discrete Multi-Ticket: {spec['id']} | Tier={v2_tier['id']} | ActiveWt=", DoubleToString(g_activeWtSum, 2));
   return(INIT_SUCCEEDED);
}}

void OnDeinit(const int reason) {{}}

//--- Strict Wilder Indicators (1:1 Python Parity)
double CalcSMA_Sym(string sym, ENUM_TIMEFRAMES tf, int period, int shift)
{{
   double sum = 0.0;
   for(int i = 0; i < period; i++) sum += iClose(sym, tf, shift + i);
   return sum / (double)MathMax(1, period);
}}

double CalcEMA_Sym(string sym, ENUM_TIMEFRAMES tf, int period, int shift)
{{
   int barsAvail = Bars(sym, tf);
   int start = MathMin(shift + period * 5, barsAvail - 3);
   if(start < shift) return iClose(sym, tf, shift);
   double alpha = 2.0 / ((double)period + 1.0);
   double e = iClose(sym, tf, start);
   for(int idx = start - 1; idx >= shift; idx--)
      e = alpha * iClose(sym, tf, idx) + (1.0 - alpha) * e;
   return e;
}}

double CalcATR_Sym(string sym, ENUM_TIMEFRAMES tf, int period, int shift)
{{
   int barsAvail = Bars(sym, tf);
   int start = MathMin(shift + MathMax(period * 6, 60), barsAvail - 3);
   if(start < shift || period <= 0) return 0.0;
   double alpha = 1.0 / (double)period;
   double atr = 0.0; bool init = false;
   for(int idx = start; idx >= shift; idx--)
   {{
      double h = iHigh(sym, tf, idx), l = iLow(sym, tf, idx), pc = iClose(sym, tf, idx + 1);
      double tr = MathMax(h - l, MathMax(MathAbs(h - pc), MathAbs(l - pc)));
      if(!init) {{ atr = tr; init = true; }}
      else atr = alpha * tr + (1.0 - alpha) * atr;
   }}
   return atr;
}}

double CalcRSI_Sym(string sym, ENUM_TIMEFRAMES tf, int period, int shift)
{{
   int barsAvail = Bars(sym, tf);
   int start = MathMin(shift + MathMax(period * 10, 40), barsAvail - 3);
   if(start < shift || period <= 0) return 50.0;
   double alpha = 1.0 / (double)period;
   double upE = 0.0, dnE = 0.0; bool init = false;
   for(int idx = start; idx >= shift; idx--)
   {{
      double d = iClose(sym, tf, idx) - iClose(sym, tf, idx + 1);
      double up = (d > 0.0) ? d : 0.0;
      double dn = (d < 0.0) ? -d : 0.0;
      if(!init) {{ upE = up; dnE = dn; init = true; }}
      else {{ upE = alpha * up + (1.0 - alpha) * upE; dnE = alpha * dn + (1.0 - alpha) * dnE; }}
   }}
   if(dnE <= 1e-12) return (upE > 0.0) ? 100.0 : 50.0;
   return 100.0 - (100.0 / (1.0 + upE / dnE));
}}

void CalcADX_Sym(string sym, ENUM_TIMEFRAMES tf, int period, int shift, double &adxOut, double &pdiOut, double &ndiOut)
{{
   int barsAvail = Bars(sym, tf);
   int start = MathMin(shift + period * 6, barsAvail - 3);
   if(start < shift || period <= 0) {{ adxOut = 0.0; pdiOut = 0.0; ndiOut = 0.0; return; }}
   double alpha = 1.0 / (double)period;
   double ps = 0.0, ns = 0.0, trs = 0.0, adx = 0.0, pdi = 0.0, ndi = 0.0;
   bool init = false;
   for(int idx = start; idx >= shift; idx--)
   {{
      double h0 = iHigh(sym, tf, idx), h1 = iHigh(sym, tf, idx + 1);
      double l0 = iLow(sym, tf, idx),  l1 = iLow(sym, tf, idx + 1);
      double c1 = iClose(sym, tf, idx + 1);
      double up = h0 - h1, dn = l1 - l0;
      double pdm = (up > dn && up > 0.0) ? up : 0.0;
      double ndm = (dn > up && dn > 0.0) ? dn : 0.0;
      double tr  = MathMax(h0 - l0, MathMax(MathAbs(h0 - c1), MathAbs(l0 - c1)));
      if(!init) {{ ps = pdm; ns = ndm; trs = tr; init = true; }}
      else {{ ps = alpha * pdm + (1.0 - alpha) * ps; ns = alpha * ndm + (1.0 - alpha) * ns; trs = alpha * tr + (1.0 - alpha) * trs; }}
      double av = MathMax(trs, 1e-12);
      pdi = 100.0 * ps / av; ndi = 100.0 * ns / av;
      double dx = (pdi + ndi > 1e-12) ? (100.0 * MathAbs(pdi - ndi) / (pdi + ndi)) : 0.0;
      adx = (idx == start) ? dx : (alpha * dx + (1.0 - alpha) * adx);
   }}
   adxOut = adx; pdiOut = pdi; ndiOut = ndi;
}}

void CalcBB_Bands_Sym(string sym, ENUM_TIMEFRAMES tf, int period, double mult, int shift, double &midOut, double &upOut, double &loOut)
{{
   double s1 = 0.0, s2 = 0.0;
   for(int i = 0; i < period; i++) {{ double c = iClose(sym, tf, shift + i); s1 += c; s2 += c * c; }}
   double m = s1 / (double)MathMax(1, period);
   double sd = MathSqrt(MathMax(0.0, s2 / (double)MathMax(1, period) - m * m));
   midOut = m; upOut = m + mult * sd; loOut = m - mult * sd;
}}

double CalcHighestHigh_Sym(string sym, ENUM_TIMEFRAMES tf, int period, int shift)
{{
   int hiIdx = iHighest(sym, tf, MODE_HIGH, period, shift);
   return (hiIdx >= 0) ? iHigh(sym, tf, hiIdx) : iHigh(sym, tf, shift);
}}

double CalcLowestLow_Sym(string sym, ENUM_TIMEFRAMES tf, int period, int shift)
{{
   int loIdx = iLowest(sym, tf, MODE_LOW, period, shift);
   return (loIdx >= 0) ? iLow(sym, tf, loIdx) : iLow(sym, tf, shift);
}}

double CalcIBSSym(string sym, ENUM_TIMEFRAMES tf, int shift)
{{
   double h = iHigh(sym, tf, shift), l = iLow(sym, tf, shift), c = iClose(sym, tf, shift);
   return (h > l) ? (c - l) / (h - l) : 0.5;
}}

double CalcChoppiness_Sym(string sym, ENUM_TIMEFRAMES tf, int period, int shift)
{{
   double sumTr = 0.0;
   for(int i = 0; i < period; i++)
   {{
      int idx = shift + i;
      double h = iHigh(sym, tf, idx), l = iLow(sym, tf, idx), pc = iClose(sym, tf, idx + 1);
      sumTr += MathMax(h - l, MathMax(MathAbs(h - pc), MathAbs(l - pc)));
   }}
   double rng = MathMax(CalcHighestHigh_Sym(sym, tf, period, shift) - CalcLowestLow_Sym(sym, tf, period, shift), 1e-9);
   if(sumTr <= 0.0) return 50.0;
   return MathMax(0.0, MathMin(100.0, 100.0 * MathLog10(MathMax(sumTr / rng, 1.0)) / MathLog10((double)MathMax(2, period))));
}}

double CalcYZVol_Sym(string sym, ENUM_TIMEFRAMES tf, double bpy, int win, int shift)
{{
   double sumLo = 0.0, sumLo2 = 0.0, sumOc = 0.0, sumOc2 = 0.0, sumRs = 0.0;
   for(int i = 0; i < win; i++)
   {{
      int idx = shift + i;
      double o = iOpen(sym, tf, idx), h = iHigh(sym, tf, idx), l = iLow(sym, tf, idx), c = iClose(sym, tf, idx), pc = iClose(sym, tf, idx + 1);
      if(o <= 0.0 || c <= 0.0 || pc <= 0.0) continue;
      double lo = MathLog(o / pc), oc = MathLog(c / o), ho = MathLog(MathMax(h, o) / o), llo = MathLog(MathMin(l, o) / o);
      sumLo += lo; sumLo2 += lo * lo; sumOc += oc; sumOc2 += oc * oc;
      sumRs += ho * (ho - oc) + llo * (llo - oc);
   }}
   double mLo = sumLo / (double)win, mOc = sumOc / (double)win;
   double vLo = MathMax(0.0, (sumLo2 - win * mLo * mLo) / (double)MathMax(1, win - 1));
   double vOc = MathMax(0.0, (sumOc2 - win * mOc * mOc) / (double)MathMax(1, win - 1));
   double k = 0.34 / (1.34 + ((double)(win + 1) / (double)(win - 1)));
   double var = vLo + k * vOc + (1.0 - k) * (sumRs / (double)win);
   return MathMax(0.05, MathMin(3.5, MathSqrt(MathMax(1e-8, var) * bpy)));
}}

int GetCompletedD1Shift(string sym, datetime bar0Time)
{{
   MqlDateTime b0; TimeToStruct(bar0Time, b0);
   int b0Key = b0.year * 10000 + b0.mon * 100 + b0.day;
   int dBars = Bars(sym, PERIOD_D1);
   int lim = MathMin(dBars - 2, 10);
   for(int s = 1; s <= lim; s++)
   {{
      MqlDateTime ds; TimeToStruct(iTime(sym, PERIOD_D1, s), ds);
      int dKey = ds.year * 10000 + ds.mon * 100 + ds.day;
      if(dKey < b0Key) return s;
   }}
   return 1;
}}

double GetDDBrakeMult()
{{
   double eq = AccountInfoDouble(ACCOUNT_EQUITY);
   if(eq > g_hwmEquity) g_hwmEquity = eq;
   double ddPct = (g_hwmEquity > 0.0) ? ((g_hwmEquity - eq) / g_hwmEquity) * 100.0 : 0.0;
   if(ddPct >= InpDDTier3Pct) return InpDDMult3;
   if(ddPct >= InpDDTier2Pct) return InpDDMult2;
   if(ddPct >= InpDDTier1Pct) return InpDDMult1;
   return 1.0;
}}

int GetVolumeDigits(double step)
{{
   if(step >= 1.0) return 0;
   if(step >= 0.1) return 1;
   if(step >= 0.01) return 2;
   if(step >= 0.001) return 3;
   return 4;
}}

bool IsFreeRollPos(string sym, long pType, double openPx, double slPx)
{{
   double pt = SymbolInfoDouble(sym, SYMBOL_POINT);
   if(slPx <= 0.0) return false;
   if(pType == POSITION_TYPE_BUY)  return (slPx >= openPx - pt * 0.5);
   if(pType == POSITION_TYPE_SELL) return (slPx <= openPx + pt * 0.5);
   return false;
}}

void GetRuleParams(int kind, int engIdx, int side, int layer, double &tWide, double &tTight, double &tightTrig, double &tAct, int &failBars, double &failMinAtr, int &postLossCd)
{{
   tWide = 2.5; tTight = 1.4; tightTrig = 3.0; tAct = 0.0; failBars = 0; failMinAtr = 0.30; postLossCd = 2;
   if(kind == AV2_KIND_XAU_H4)
   {{
      if(engIdx == 1 && side == 1 && layer == 1) {{ tWide = 2.60; tTight = 1.20; tightTrig = 2.80; tAct = 0.0; postLossCd = 3; }}
      else if(engIdx == 1 && side == 1)          {{ tWide = 2.40; tTight = 1.15; tightTrig = 2.60; tAct = 0.0; postLossCd = 2; }}
      else if(engIdx == 1 && side == -1)         {{ tWide = 2.30; tTight = 1.15; tightTrig = 2.50; tAct = 0.0; postLossCd = 3; }}
      else if(engIdx == 2 && side == 1)          {{ tWide = 2.00; tTight = 1.30; tightTrig = 3.00; tAct = 1.00; failBars = 6; failMinAtr = 0.30; postLossCd = 3; }}
      else if(engIdx == 2 && side == -1)         {{ tWide = 1.90; tTight = 1.20; tightTrig = 2.60; tAct = 1.00; failBars = 6; failMinAtr = 0.30; postLossCd = 3; }}
      else if(engIdx == 3 && side == 1)          {{ tWide = 2.20; tTight = 1.35; tightTrig = 3.00; tAct = 1.00; failBars = 8; failMinAtr = 0.25; postLossCd = 3; }}
      else if(engIdx == 3 && side == -1)         {{ tWide = 2.00; tTight = 1.25; tightTrig = 2.60; tAct = 1.00; failBars = 8; failMinAtr = 0.25; postLossCd = 3; }}
   }}
   else if(kind == AV2_KIND_XAU_D1)
   {{
      if(engIdx == 1 && side == 1 && layer == 1) {{ tWide = 2.80; tTight = 1.45; tightTrig = 3.80; tAct = 0.0; postLossCd = 2; }}
      else if(engIdx == 1 && side == 1)          {{ tWide = 2.60; tTight = 1.40; tightTrig = 3.20; tAct = 0.0; postLossCd = 2; }}
      else if(engIdx == 1 && side == -1)         {{ tWide = 2.20; tTight = 1.30; tightTrig = 3.00; tAct = 0.0; postLossCd = 2; }}
      else if(engIdx == 2 && side == 1)          {{ tWide = 2.40; tTight = 1.40; tightTrig = 3.00; tAct = 1.00; postLossCd = 2; }}
      else if(engIdx == 3 && side == 1)          {{ tWide = 2.20; tTight = 1.35; tightTrig = 3.00; tAct = 1.00; failBars = 6; failMinAtr = 0.30; postLossCd = 2; }}
      else if(engIdx == 3 && side == -1)         {{ tWide = 2.00; tTight = 1.20; tightTrig = 2.60; tAct = 1.00; failBars = 6; failMinAtr = 0.30; postLossCd = 2; }}
   }}
   else if(kind == AV2_KIND_CRP_H4)
   {{
      if(engIdx == 1 && side == 1 && layer == 1) {{ tWide = 2.50; tTight = 1.80; tightTrig = 4.50; tAct = 0.0; postLossCd = 4; }}
      else if(engIdx == 1 && side == 1)          {{ tWide = 2.40; tTight = 1.70; tightTrig = 4.00; tAct = 0.0; postLossCd = 3; }}
      else if(engIdx == 1 && side == -1 && layer == 1) {{ tWide = 2.65; tTight = 1.75; tightTrig = 4.00; tAct = 0.0; postLossCd = 3; }}
      else if(engIdx == 1 && side == -1)         {{ tWide = 2.45; tTight = 1.65; tightTrig = 3.80; tAct = 0.0; postLossCd = 3; }}
      else if(engIdx == 3 && side == 1)          {{ tWide = 2.20; tTight = 1.50; tightTrig = 3.50; tAct = 1.00; failBars = 8; failMinAtr = 0.25; postLossCd = 5; }}
      else if(engIdx == 3 && side == -1)         {{ tWide = 2.10; tTight = 1.40; tightTrig = 3.20; tAct = 1.00; failBars = 8; failMinAtr = 0.25; postLossCd = 5; }}
      else if(engIdx == 4 && side == 1)          {{ tWide = 2.30; tTight = 1.50; tightTrig = 3.50; tAct = 1.00; failBars = 9; failMinAtr = 0.25; postLossCd = 5; }}
      else if(engIdx == 4 && side == -1)         {{ tWide = 2.20; tTight = 1.40; tightTrig = 3.20; tAct = 1.00; failBars = 9; failMinAtr = 0.25; postLossCd = 5; }}
   }}
   else if(kind == AV2_KIND_IDX_D1)
   {{
      if(engIdx == 1 && side == 1 && layer == 1) {{ tWide = 3.00; tTight = 1.75; tightTrig = 4.20; tAct = 0.0; postLossCd = 2; }}
      else if(engIdx == 1 && side == 1)          {{ tWide = 2.70; tTight = 1.60; tightTrig = 3.60; tAct = 0.0; postLossCd = 2; }}
      else if(engIdx == 2 && side == 1)          {{ tWide = 2.20; tTight = 1.30; tightTrig = 2.80; tAct = 1.00; postLossCd = 2; }}
      else if(engIdx == 3 && side == -1 && layer == 1) {{ tWide = 2.20; tTight = 1.30; tightTrig = 3.00; tAct = 1.00; failBars = 8; failMinAtr = 0.30; postLossCd = 3; }}
      else if(engIdx == 3 && side == -1)         {{ tWide = 2.00; tTight = 1.20; tightTrig = 2.60; tAct = 0.0; postLossCd = 2; }}
   }}
}}

double RecoverAtrRef(int magicNum, string cmt, string sym, ENUM_TIMEFRAMES tf)
{{
   string gv = GVKeyAtr(magicNum);
   if(GlobalVariableCheck(gv))
   {{
      double v = GlobalVariableGet(gv);
      if(v > 0.0) return v;
   }}
   string parts[];
   int cnt = StringSplit(cmt, '|', parts);
   if(cnt >= 4 && parts[0] == "AV2")
   {{
      double cv = StringToDouble(parts[3]);
      if(cv > 0.0) return cv;
   }}
   return MathMax(CalcATR_Sym(sym, tf, 14, 1), 1e-9);
}}

void ModifySLMonotonic(ulong tk, string sym, long pType, double curSl, double newSl)
{{
   int digits = (int)SymbolInfoInteger(sym, SYMBOL_DIGITS);
   double pt = SymbolInfoDouble(sym, SYMBOL_POINT);
   double stopLvl = (double)SymbolInfoInteger(sym, SYMBOL_TRADE_STOPS_LEVEL) * pt;
   double refPx = (pType == POSITION_TYPE_BUY) ? SymbolInfoDouble(sym, SYMBOL_BID) : SymbolInfoDouble(sym, SYMBOL_ASK);
   if(pt <= 0.0 || refPx <= 0.0 || newSl <= 0.0) return;
   double normSl = NormalizeDouble(newSl, digits);
   if(pType == POSITION_TYPE_BUY)
   {{
      if(normSl <= curSl + pt * 2.0) return; // STRICT MONOTONIC: NEVER widen!
      if((refPx - normSl) <= stopLvl) return;
   }}
   else
   {{
      if(curSl > 0.0 && normSl >= curSl - pt * 2.0) return; // STRICT MONOTONIC: NEVER widen!
      if((normSl - refPx) <= stopLvl) return;
   }}
   trade.PositionModify(tk, normSl, 0);
}}

void ManageOpenTickets_V2(int slvIdx)
{{
   string sym = g_slvSym[slvIdx];
   ENUM_TIMEFRAMES tf = g_slvTF[slvIdx];
   int kind = g_slvKind[slvIdx];
   double c1 = iClose(sym, tf, 1);
   double o0 = iOpen(sym, tf, 0);
   if(c1 <= 0.0 || o0 <= 0.0) return;
   int baseMin = InpMagicNumber + slvIdx * 100;
   int baseMax = baseMin + 99;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {{
      ulong tk = PositionGetTicket(i);
      if(tk == 0) continue;
      if(PositionGetString(POSITION_SYMBOL) != sym) continue;
      int mag = (int)PositionGetInteger(POSITION_MAGIC);
      if(mag < baseMin || mag > baseMax) continue;
      int rel = mag - baseMin;
      int engIdx = rel / 10;
      int layer = (rel % 10) + 1;
      long pType = PositionGetInteger(POSITION_TYPE);
      int side = (pType == POSITION_TYPE_BUY) ? 1 : -1;
      double openPx = PositionGetDouble(POSITION_PRICE_OPEN);
      double curSl  = PositionGetDouble(POSITION_SL);
      datetime openTime = (datetime)PositionGetInteger(POSITION_TIME);
      string cmt = PositionGetString(POSITION_COMMENT);
      double atrRef = MathMax(RecoverAtrRef(mag, cmt, sym, tf), 1e-9);

      double tWide, tTight, tightTrig, tAct, failMinAtr; int failBars, postLossCd;
      GetRuleParams(kind, engIdx, side, layer, tWide, tTight, tightTrig, tAct, failBars, failMinAtr, postLossCd);

      int ageBars = MathMax(1, iBarShift(sym, tf, openTime, false));
      double hh = MathMax(openPx, CalcHighestHigh_Sym(sym, tf, ageBars, 1));
      double ll = MathMin(openPx, CalcLowestLow_Sym(sym, tf, ageBars, 1));
      double favPk = ((side == 1) ? (hh - openPx) : (openPx - ll)) / atrRef;
      double favC  = ((side == 1) ? (c1 - openPx) : (openPx - c1)) / atrRef;

      // Monotonic bar-close trailing stop ONLY (NO premature BE lock!)
      if(MathMax(favPk, favC) >= tAct)
      {{
         double kTr = (favC >= tightTrig) ? tTight : tWide;
         double newSl = (side == 1) ? (c1 - kTr * atrRef) : (c1 + kTr * atrRef);
         ModifySLMonotonic(tk, sym, pType, curSl, newSl);
      }}
      double favOpen = ((side == 1) ? (o0 - openPx) : (openPx - o0)) / atrRef;
      if(failBars > 0 && ageBars >= failBars && favOpen < failMinAtr)
      {{
         if(trade.PositionClose(tk))
         {{
            if(engIdx >= 1 && engIdx <= 4)
               g_engCd[slvIdx][engIdx] = MathMax(g_engCd[slvIdx][engIdx], MathMax(1, postLossCd));
            GlobalVariableDel(GVKeyAtr(mag));
         }}
      }}
   }}
}}

void CloseSleeveSideAll(int slvIdx, int sideToClose)
{{
   string sym = g_slvSym[slvIdx];
   int baseMin = InpMagicNumber + slvIdx * 100;
   int baseMax = baseMin + 99;
   long wantType = (sideToClose == 1) ? POSITION_TYPE_BUY : POSITION_TYPE_SELL;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {{
      ulong tk = PositionGetTicket(i);
      if(tk == 0) continue;
      if(PositionGetString(POSITION_SYMBOL) != sym) continue;
      int mag = (int)PositionGetInteger(POSITION_MAGIC);
      if(mag < baseMin || mag > baseMax) continue;
      if(PositionGetInteger(POSITION_TYPE) == wantType)
         trade.PositionClose(tk);
   }}
}}

int CountEngineSide(int slvIdx, int engIdx, int side, bool &allFR, double &maxEntry, double &minEntry, int &freeLayer)
{{
   string sym = g_slvSym[slvIdx];
   int magMin = InpMagicNumber + slvIdx * 100 + engIdx * 10;
   int magMax = magMin + 9;
   long wantType = (side == 1) ? POSITION_TYPE_BUY : POSITION_TYPE_SELL;
   bool used[4] = {{false, false, false, false}};
   int cnt = 0; allFR = true; maxEntry = 0.0; minEntry = 1e18;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {{
      ulong tk = PositionGetTicket(i);
      if(tk == 0) continue;
      if(PositionGetString(POSITION_SYMBOL) != sym) continue;
      int mag = (int)PositionGetInteger(POSITION_MAGIC);
      if(mag < magMin || mag > magMax) continue;
      if(PositionGetInteger(POSITION_TYPE) != wantType) continue;
      int lyr = (mag - magMin) + 1;
      if(lyr >= 1 && lyr <= 3) used[lyr] = true;
      double op = PositionGetDouble(POSITION_PRICE_OPEN);
      double sl = PositionGetDouble(POSITION_SL);
      if(!IsFreeRollPos(sym, wantType, op, sl)) allFR = false;
      if(op > maxEntry) maxEntry = op;
      if(op < minEntry) minEntry = op;
      cnt++;
   }}
   freeLayer = cnt + 1;
   for(int l = 1; l <= 3; l++) if(!used[l]) {{ freeLayer = l; break; }}
   return cnt;
}}

void CalcOpenRiskAndMargin(string symFilter, double &portRiskUsd, double &symRiskUsd, double &usedMargin, double &grossNotional)
{{
   portRiskUsd = 0.0; symRiskUsd = 0.0; usedMargin = 0.0; grossNotional = 0.0;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {{
      ulong tk = PositionGetTicket(i);
      if(tk == 0) continue;
      int mag = (int)PositionGetInteger(POSITION_MAGIC);
      if(mag < InpMagicNumber || mag >= InpMagicNumber + AV2_SLEEVE_COUNT * 100) continue;
      string psym = PositionGetString(POSITION_SYMBOL);
      long pType  = PositionGetInteger(POSITION_TYPE);
      double vol  = PositionGetDouble(POSITION_VOLUME);
      double op   = PositionGetDouble(POSITION_PRICE_OPEN);
      double sl   = PositionGetDouble(POSITION_SL);
      ENUM_ORDER_TYPE oType = (pType == POSITION_TYPE_BUY) ? ORDER_TYPE_BUY : ORDER_TYPE_SELL;
      double hmr = InpHMRMaxLeverage;
      for(int s = 0; s < AV2_SLEEVE_COUNT; s++) if(g_slvSym[s] == psym) hmr = g_slvHMR[s];
      double m1 = 0.0;
      OrderCalcMargin(oType, psym, vol, op, m1);
      double pRef = 0.0;
      double posNot = 0.0;
      if(op > 0.0 && OrderCalcProfit(ORDER_TYPE_BUY, psym, vol, op, op * 1.01, pRef))
         posNot = MathAbs(pRef) * 100.0;
      grossNotional += posNot;
      double lossSl = 0.0;
      // TRUE ALL-LAYER FREE-ROLL: free-rolled tickets count 0.0% un-locked risk!
      if(sl > 0.0 && !IsFreeRollPos(psym, pType, op, sl) && OrderCalcProfit(oType, psym, vol, op, sl, lossSl))
      {{
         double ru = MathAbs(lossSl);
         portRiskUsd += ru;
         if(psym == symFilter) symRiskUsd += ru;
      }}
      double hmrM = (hmr > 0.0 && posNot > 0.0) ? (posNot / hmr) : m1;
      usedMargin += MathMax(m1, hmrM);
   }}
}}

bool OpenDiscreteTicket_V2(int slvIdx, int engIdx, int side, int layer, double riskPct, double slDistRaw, double atrRef)
{{
   if(side == -1 && !InpAllowShort) return false;
   string sym = g_slvSym[slvIdx];
   ENUM_ORDER_TYPE oType = (side == 1) ? ORDER_TYPE_BUY : ORDER_TYPE_SELL;
   double ask = SymbolInfoDouble(sym, SYMBOL_ASK);
   double bid = SymbolInfoDouble(sym, SYMBOL_BID);
   double price = (side == 1) ? ask : bid;
   double pt = SymbolInfoDouble(sym, SYMBOL_POINT);
   int digits = (int)SymbolInfoInteger(sym, SYMBOL_DIGITS);
   if(price <= 0.0 || pt <= 0.0) return false;

   double eq = AccountInfoDouble(ACCOUNT_EQUITY);
   double bal = AccountInfoDouble(ACCOUNT_BALANCE);
   double cap = MathMin(bal, eq);
   double ddMult = GetDDBrakeMult();

   double portRisk, symRisk, usedMargin, grossNot;
   CalcOpenRiskAndMargin(sym, portRisk, symRisk, usedMargin, grossNot);
   double remPort = MathMax(0.0, (InpMaxPortRiskPct / 100.0) * cap - portRisk);
   double remSym  = MathMax(0.0, (InpMaxSymRiskPct  / 100.0) * cap - symRisk);
   double effRiskFrac = (riskPct / 100.0) * InpRiskScale * ddMult;
   double riskUsd = MathMin(cap * effRiskFrac, MathMin(remPort, remSym));
   if(riskUsd < cap * 0.0015) return false;

   double stopsMin = (double)SymbolInfoInteger(sym, SYMBOL_TRADE_STOPS_LEVEL) * pt + pt * 2.0;
   double slDist = MathMax(MathMax(slDistRaw, price * 0.002), stopsMin);
   if(slDist <= 0.0) return false;
   double testSl = (side == 1) ? MathMax(pt, price - slDist) : price + slDist;
   double loss1Lot = 0.0;
   if(!OrderCalcProfit(oType, sym, 1.0, price, testSl, loss1Lot)) return false;
   double absLoss1Lot = MathAbs(loss1Lot);
   if(absLoss1Lot <= 0.0) return false;

   double rawLots = riskUsd / absLoss1Lot;
   double notional1Lot = (absLoss1Lot * price) / slDist;
   double hmrLev = (g_slvHMR[slvIdx] > 0.0) ? g_slvHMR[slvIdx] : InpHMRMaxLeverage;
   double m1Lot = 0.0;
   OrderCalcMargin(oType, sym, 1.0, price, m1Lot);
   double effM1Lot = MathMax(m1Lot, notional1Lot / hmrLev);
   double remMargin = MathMax(0.0, (InpMaxMarginPct / 100.0) * eq - usedMargin);
   double remLevNot = MathMax(0.0, InpMaxLeverage * eq - grossNot);
   if(effM1Lot > 0.0) rawLots = MathMin(rawLots, remMargin / effM1Lot);
   if(notional1Lot > 0.0) rawLots = MathMin(rawLots, remLevNot / notional1Lot);

   double step = SymbolInfoDouble(sym, SYMBOL_VOLUME_STEP);
   double minLot = SymbolInfoDouble(sym, SYMBOL_VOLUME_MIN);
   double maxLot = SymbolInfoDouble(sym, SYMBOL_VOLUME_MAX);
   if(step <= 0.0 || minLot <= 0.0 || maxLot <= 0.0) return false;
   double lots = NormalizeDouble(MathFloor(MathMin(rawLots, maxLot) / step) * step, GetVolumeDigits(step));
   if(lots < minLot || (lots * notional1Lot) < eq * 0.02) return false;

   double sl = NormalizeDouble((side == 1) ? (price - slDist) : (price + slDist), digits);
   int mag = MagicFor(slvIdx, engIdx, layer);
   trade.SetExpertMagicNumber(mag);
   string cmt = "AV2|" + IntegerToString(engIdx) + "|" + IntegerToString(layer) + "|" + DoubleToString(atrRef, digits);
   bool ok = (side == 1) ? trade.Buy(lots, sym, price, sl, 0, cmt) : trade.Sell(lots, sym, price, sl, 0, cmt);
   if(ok) GlobalVariableSet(GVKeyAtr(mag), atrRef);
   return ok;
}}

void OnTradeTransaction(const MqlTradeTransaction &trans, const MqlTradeRequest &request, const MqlTradeResult &result)
{{
   if(trans.type != TRADE_TRANSACTION_DEAL_ADD) return;
   ulong dealTk = trans.deal;
   if(dealTk == 0 || !HistoryDealSelect(dealTk)) return;
   long entryType = HistoryDealGetInteger(dealTk, DEAL_ENTRY);
   if(entryType != DEAL_ENTRY_OUT && entryType != DEAL_ENTRY_OUT_BY) return;
   int mag = (int)HistoryDealGetInteger(dealTk, DEAL_MAGIC);
   if(mag < InpMagicNumber || mag >= InpMagicNumber + AV2_SLEEVE_COUNT * 100) return;
   int relAll = mag - InpMagicNumber;
   int slvIdx = relAll / 100;
   int rel    = relAll % 100;
   int engIdx = rel / 10;
   int layer  = (rel % 10) + 1;
   if(slvIdx < 0 || slvIdx >= AV2_SLEEVE_COUNT || engIdx < 1 || engIdx > 5) return;
   double netPnl = HistoryDealGetDouble(dealTk, DEAL_PROFIT) + HistoryDealGetDouble(dealTk, DEAL_SWAP) + HistoryDealGetDouble(dealTk, DEAL_COMMISSION);
   int kind = g_slvKind[slvIdx];
   double tWide, tTight, tightTrig, tAct, failMinAtr; int failBars, postLossCd;
   int side = (HistoryDealGetInteger(dealTk, DEAL_TYPE) == DEAL_TYPE_SELL) ? 1 : -1;
   GetRuleParams(kind, engIdx, side, layer, tWide, tTight, tightTrig, tAct, failBars, failMinAtr, postLossCd);
   if(kind == AV2_KIND_CRP_H4 && engIdx == 1)
      g_engCd[slvIdx][1] = MathMax(g_engCd[slvIdx][1], 4);
   else if(netPnl < 0.0 && postLossCd > 0)
      g_engCd[slvIdx][engIdx] = MathMax(g_engCd[slvIdx][engIdx], postLossCd);
   GlobalVariableDel(GVKeyAtr(mag));
}}

void ProcessSleeveNewBar(int idx)
{{
   string sym = g_slvSym[idx];
   ENUM_TIMEFRAMES tf = g_slvTF[idx];
   int kind = g_slvKind[idx];
   double rm = g_slvEffMult[idx];
   if(rm <= 0.0 || Bars(sym, tf) < 220) return;

   // Tick cooldowns for prior bars BEFORE ManageOpenTickets_V2 so same-bar fail-cut sets cd >= 1 cleanly!
   if(g_wfCd[idx] > 0) g_wfCd[idx]--;
   if(g_sqzCd[idx] > 0) g_sqzCd[idx]--;
   for(int e = 1; e <= 4; e++) if(g_engCd[idx][e] > 0) g_engCd[idx][e]--;

   // 1. Manage existing discrete tickets FIRST (monotonic bar-close trailing SL + fail-cut)
   ManageOpenTickets_V2(idx);

   double c1 = iClose(sym, tf, 1), c2 = iClose(sym, tf, 2), o1 = iOpen(sym, tf, 1);
   double h1 = iHigh(sym, tf, 1),  l1 = iLow(sym, tf, 1),  o0 = iOpen(sym, tf, 0);
   double a14 = MathMax(CalcATR_Sym(sym, tf, 14, 1), 1e-9);
   double a20 = MathMax(CalcATR_Sym(sym, tf, 20, 1), 1e-9);
   double rng = MathMax(h1 - l1, 1e-9);
   datetime t0 = iTime(sym, tf, 0);
   MqlDateTime dt0; TimeToStruct(t0, dt0);
   bool isWknd = (dt0.day_of_week == 0 || dt0.day_of_week == 6);
   bool inRoll = (dt0.hour >= 22 || dt0.hour < 1);

   // 2. Emergency Crash / Short-Rocket Shields (propagated to ALL long/short magics!)
   double hh3 = CalcHighestHigh_Sym(sym, tf, 3, 1);
   double ll3 = CalcLowestLow_Sym(sym, tf, 3, 1);
   bool d1Ok = true;
   double d1C = c1, d1E50 = c1, d1A14 = a14;
   if(kind == AV2_KIND_XAU_H4 || kind == AV2_KIND_CRP_H4)
   {{
      int dSh = GetCompletedD1Shift(sym, t0);
      d1C   = iClose(sym, PERIOD_D1, dSh);
      d1E50 = CalcEMA_Sym(sym, PERIOD_D1, 50, dSh);
      d1A14 = MathMax(CalcATR_Sym(sym, PERIOD_D1, 14, dSh), a14);
      if(d1C <= 0.0 || d1E50 <= 0.0) d1Ok = false;
   }}
   if(kind == AV2_KIND_XAU_H4)
   {{
      bool waterfall = ((hh3 - c1) > 3.3 * a14 && c1 < c2 && (o1 - c1) > 0.85 * a14);
      bool d1Cb      = (d1Ok && o0 < d1E50 - 0.50 * d1A14);
      bool sRocket   = ((c1 - ll3) > 3.3 * a14 && c1 > c2 && (c1 - o1) > 0.85 * a14);
      if(waterfall) {{ g_wfCd[idx] = 6; CloseSleeveSideAll(idx, 1); }}
      else if(d1Cb) {{ CloseSleeveSideAll(idx, 1); }}
      if(sRocket)   {{ g_sqzCd[idx] = 6; CloseSleeveSideAll(idx, -1); }}
   }}
   else if(kind == AV2_KIND_XAU_D1)
   {{
      if((hh3 - c1) > 3.5 * a14 && c1 < c2 && (o1 - c1) > 1.0 * a14) {{ g_wfCd[idx] = 4; CloseSleeveSideAll(idx, 1); }}
   }}
   else if(kind == AV2_KIND_CRP_H4)
   {{
      if((c1 - ll3) > 3.5 * a14 && c1 > c2 && (c1 - o1) > 1.0 * a14) {{ g_sqzCd[idx] = 6; CloseSleeveSideAll(idx, -1); }}
   }}
   else if(kind == AV2_KIND_IDX_D1)
   {{
      if((c1 - ll3) > 3.2 * a14 && c1 > c2 && (c1 - o1) > 1.0 * a14) {{ g_sqzCd[idx] = 4; CloseSleeveSideAll(idx, -1); }}
   }}
   if(!d1Ok) return;

   // 3. Digit-Independent bps Spread Guard (expires signal after 1 bar — NO stale pending!)
   double ask = SymbolInfoDouble(sym, SYMBOL_ASK);
   double bid = SymbolInfoDouble(sym, SYMBOL_BID);
   double mid = 0.5 * (ask + bid);
   double spBps = (mid > 0.0) ? ((ask - bid) / mid) * 10000.0 : 9999.0;
   if(spBps > g_slvMaxBps[idx]) return;

   bool frE1L, frE1S, frTmp; double maxE1L, minE1L, maxE1S, minE1S, tMx, tMn;
   int flE1L, flE1S, flTmp;
   int nE1L = CountEngineSide(idx, 1, 1, frE1L, maxE1L, minE1L, flE1L);
   int nE1S = CountEngineSide(idx, 1, -1, frE1S, maxE1S, minE1S, flE1S);

   // 4. Per-Kind Exact 1:1 Sub-Engine Rules
   if(kind == AV2_KIND_XAU_H4)
   {{
      if(inRoll) return;
      double e55 = CalcEMA_Sym(sym, tf, 55, 1), e160 = CalcEMA_Sym(sym, tf, 160, 1);
      double r12 = CalcRSI_Sym(sym, tf, 12, 1), chop14 = CalcChoppiness_Sym(sym, tf, 14, 1);
      double adx14 = 0.0, pdi14 = 0.0, mdi14 = 0.0; CalcADX_Sym(sym, tf, 14, 1, adx14, pdi14, mdi14);
      bool isBull = (d1C >= d1E50 && o0 >= d1E50), isBear = (d1C < d1E50);
      if(nE1L == 0 && nE1S == 0 && g_engCd[idx][1] == 0)
      {{
         if(g_wfCd[idx] == 0 && isBull && chop14 <= 52.0 && e55 > e160 + 0.18 * a14 && c1 > e55 && r12 < 72.0)
            OpenDiscreteTicket_V2(idx, 1, 1, 1, 2.60 * rm, 2.60 * a14, a14);
         else if(g_sqzCd[idx] == 0 && isBear && chop14 <= 52.0 && e55 < e160 - 0.18 * a14 && c1 < e55 && r12 > 28.0)
            OpenDiscreteTicket_V2(idx, 1, -1, 1, 1.40 * rm, 2.30 * a14, a14);
      }}
      else if(nE1L >= 1 && nE1L < 3 && g_wfCd[idx] == 0 && isBull && frE1L && chop14 <= 54.0 && (o0 - maxE1L) >= 0.90 * a14 && c1 > e55)
      {{
         int nxt = nE1L + 1;
         OpenDiscreteTicket_V2(idx, 1, 1, flE1L, ((nxt == 2) ? 1.85 : 1.35) * rm, 2.40 * a14, a14);
      }}
      double asB = (nE1L == 0) ? 1.30 : ((nE1L >= 2) ? 0.55 : 0.85);
      int nE2 = CountEngineSide(idx, 2, 1, frTmp, tMx, tMn, flTmp) + CountEngineSide(idx, 2, -1, frTmp, tMx, tMn, flTmp);
      if(nE2 == 0 && g_engCd[idx][2] == 0 && chop14 <= 54.0 && rng <= 2.80 * a20)
      {{
         bool sqzP = false;
         for(int s = 2; s <= 7; s++)
         {{
            double bm, bu, bl; CalcBB_Bands_Sym(sym, tf, 20, 2.0, s, bm, bu, bl);
            double ke = CalcEMA_Sym(sym, tf, 20, s), ka = CalcATR_Sym(sym, tf, 20, s);
            if(bu < ke + 1.80 * ka && bl > ke - 1.80 * ka) {{ sqzP = true; break; }}
         }}
         if(sqzP)
         {{
            double hi9 = CalcHighestHigh_Sym(sym, tf, 9, 2), lo9 = CalcLowestLow_Sym(sym, tf, 9, 2);
            if(c1 > hi9 && c1 > o1 && g_wfCd[idx] == 0 && isBull) OpenDiscreteTicket_V2(idx, 2, 1, 1, 1.40 * asB * rm, 2.00 * a20, a20);
            else if(c1 < lo9 && c1 < o1 && g_sqzCd[idx] == 0 && isBear) OpenDiscreteTicket_V2(idx, 2, -1, 1, 1.05 * rm, 1.90 * a20, a20);
         }}
      }}
      int nE3 = CountEngineSide(idx, 3, 1, frTmp, tMx, tMn, flTmp) + CountEngineSide(idx, 3, -1, frTmp, tMx, tMn, flTmp);
      if(nE3 == 0 && g_engCd[idx][3] == 0 && adx14 >= 22.0 && chop14 <= 53.0 && rng <= 2.60 * a14)
      {{
         double hi18 = CalcHighestHigh_Sym(sym, tf, 18, 2), lo18 = CalcLowestLow_Sym(sym, tf, 18, 2);
         if(c1 > hi18 && c1 > o1 && pdi14 > mdi14 && g_wfCd[idx] == 0 && isBull) OpenDiscreteTicket_V2(idx, 3, 1, 1, 1.25 * asB * rm, 2.20 * a14, a14);
         else if(c1 < lo18 && c1 < o1 && mdi14 > pdi14 && g_sqzCd[idx] == 0 && isBear) OpenDiscreteTicket_V2(idx, 3, -1, 1, 1.00 * rm, 2.00 * a14, a14);
      }}
   }}
   else if(kind == AV2_KIND_XAU_D1)
   {{
      double e20 = CalcEMA_Sym(sym, tf, 20, 1), e50 = CalcEMA_Sym(sym, tf, 50, 1), s200 = CalcSMA_Sym(sym, tf, 200, 1);
      double chop14 = CalcChoppiness_Sym(sym, tf, 14, 1), r4 = CalcRSI_Sym(sym, tf, 4, 1), ibs = CalcIBSSym(sym, tf, 1);
      double c64 = iClose(sym, tf, 64); double roc63 = (c64 > 0.0) ? (c1 / c64 - 1.0) : 0.0;
      bool macroBull = (c1 > e50 && c1 > s200), macroBear = (c1 < e50 && c1 < s200 && roc63 < -0.025);
      double hi18 = CalcHighestHigh_Sym(sym, tf, 18, 2), lo18 = CalcLowestLow_Sym(sym, tf, 18, 2);
      if(nE1L == 0 && nE1S == 0 && g_engCd[idx][1] == 0)
      {{
         if(g_wfCd[idx] == 0 && macroBull && chop14 <= 55.0 && (c1 > hi18 || c1 > e20 + 1.3 * a20))
            OpenDiscreteTicket_V2(idx, 1, 1, 1, 2.60 * rm, 2.60 * a14, a14);
         else if(macroBear && chop14 <= 54.0 && c1 < lo18)
            OpenDiscreteTicket_V2(idx, 1, -1, 1, 1.30 * rm, 2.20 * a14, a14);
      }}
      else if(nE1L >= 1 && nE1L < 3 && g_wfCd[idx] == 0 && macroBull && frE1L && (o0 - maxE1L) >= 1.00 * a14 && c1 > e20)
      {{
         int nxt = nE1L + 1;
         OpenDiscreteTicket_V2(idx, 1, 1, flE1L, ((nxt == 2) ? 1.80 : 1.30) * rm, 2.40 * a14, a14);
      }}
      double asB = (nE1L == 0) ? 1.30 : ((nE1L >= 2) ? 0.55 : 0.85);
      MqlDateTime dt1; TimeToStruct(iTime(sym, tf, 1), dt1);
      bool tom = (dt1.day >= 27 || dt1.day <= 4);
      int nE2 = CountEngineSide(idx, 2, 1, frTmp, tMx, tMn, flTmp);
      if(nE2 == 0 && g_engCd[idx][2] == 0 && g_wfCd[idx] == 0 && c1 > s200 && roc63 > 0.0)
      {{
         if((ibs < 0.25 || r4 < 24.0) || (tom && ibs < 0.45 && c1 > e50))
            OpenDiscreteTicket_V2(idx, 2, 1, 1, 1.50 * asB * rm, 2.20 * a14, a14);
      }}
      int nE3 = CountEngineSide(idx, 3, 1, frTmp, tMx, tMn, flTmp) + CountEngineSide(idx, 3, -1, frTmp, tMx, tMn, flTmp);
      if(nE3 == 0 && g_engCd[idx][3] == 0 && rng <= 2.60 * a20 && chop14 <= 55.0)
      {{
         bool sqzP = false;
         for(int s = 2; s <= 7; s++)
         {{
            double bm, bu, bl; CalcBB_Bands_Sym(sym, tf, 20, 2.0, s, bm, bu, bl);
            double ke = CalcEMA_Sym(sym, tf, 20, s), ka = CalcATR_Sym(sym, tf, 20, s);
            if(bu < ke + 1.80 * ka && bl > ke - 1.80 * ka) {{ sqzP = true; break; }}
         }}
         if(sqzP)
         {{
            double hi9 = CalcHighestHigh_Sym(sym, tf, 9, 2), lo9 = CalcLowestLow_Sym(sym, tf, 9, 2);
            if(c1 > hi9 && c1 > o1 && g_wfCd[idx] == 0 && c1 > e50) OpenDiscreteTicket_V2(idx, 3, 1, 1, 1.35 * asB * rm, 2.00 * a20, a20);
            else if(c1 < lo9 && c1 < o1 && macroBear) OpenDiscreteTicket_V2(idx, 3, -1, 1, 1.05 * rm, 1.90 * a20, a20);
         }}
      }}
   }}
   else if(kind == AV2_KIND_CRP_H4)
   {{
      if(isWknd) return;
      double eCore = CalcEMA_Sym(sym, tf, 200, 1);
      double a7 = MathMax(CalcATR_Sym(sym, tf, 7, 1), 1e-9);
      double r19 = CalcRSI_Sym(sym, tf, 19, 1), chop14 = CalcChoppiness_Sym(sym, tf, 14, 1);
      double adx14 = 0.0, pdi14 = 0.0, mdi14 = 0.0; CalcADX_Sym(sym, tf, 14, 1, adx14, pdi14, mdi14);
      double hi20d = CalcHighestHigh_Sym(sym, tf, 120, 2);
      bool volStop = (o0 < hi20d - 2.50 * d1A14);
      bool isBull = (d1C > d1E50), isBear = (d1C < d1E50);
      if(nE1L == 0 && nE1S == 0 && g_engCd[idx][1] == 0)
      {{
         if(isBull && c1 > eCore + 0.20 * a7 && r19 < 70.0 && !volStop)
            OpenDiscreteTicket_V2(idx, 1, 1, 1, 2.40 * rm, 2.50 * a7, a7);
         else if(g_sqzCd[idx] == 0 && c1 < eCore - 0.20 * a7 && isBear && r19 > 30.0 && chop14 <= 55.0)
            OpenDiscreteTicket_V2(idx, 1, -1, 1, 1.65 * rm, 2.65 * a7, a7);
      }}
      else if(nE1L >= 1 && nE1L < 3 && isBull && !volStop && frE1L && r19 > 50.0 && (o0 - maxE1L) >= 0.85 * a14)
      {{
         int nxt = nE1L + 1;
         OpenDiscreteTicket_V2(idx, 1, 1, flE1L, ((nxt == 2) ? 1.75 : 1.15) * rm, 2.40 * a7, a7);
      }}
      else if(nE1S == 1 && isBear && g_sqzCd[idx] == 0 && frE1S && (minE1S - o0) >= 1.10 * a14 && r19 < 50.0)
      {{
         OpenDiscreteTicket_V2(idx, 1, -1, flE1S, 1.15 * rm, 2.45 * a7, a7);
      }}
      double asB = (nE1L == 0) ? 1.35 : ((nE1L >= 2) ? 0.55 : 0.85);
      double asS = (nE1S == 0) ? 1.25 : 0.60;
      int nE3 = CountEngineSide(idx, 3, 1, frTmp, tMx, tMn, flTmp) + CountEngineSide(idx, 3, -1, frTmp, tMx, tMn, flTmp);
      if(nE3 == 0 && g_engCd[idx][3] == 0 && chop14 <= 54.0 && rng <= 2.80 * a20)
      {{
         bool sqzP = false;
         for(int s = 2; s <= 7; s++)
         {{
            double bm, bu, bl; CalcBB_Bands_Sym(sym, tf, 20, 2.0, s, bm, bu, bl);
            double ke = CalcEMA_Sym(sym, tf, 20, s), ka = CalcATR_Sym(sym, tf, 20, s);
            if(bu < ke + 1.80 * ka && bl > ke - 1.80 * ka) {{ sqzP = true; break; }}
         }}
         if(sqzP)
         {{
            double hi10 = CalcHighestHigh_Sym(sym, tf, 10, 2), lo10 = CalcLowestLow_Sym(sym, tf, 10, 2);
            if(c1 > hi10 && c1 > o1 && isBull && !volStop) OpenDiscreteTicket_V2(idx, 3, 1, 1, 1.35 * asB * rm, 2.20 * a20, a20);
            else if(g_sqzCd[idx] == 0 && c1 < lo10 && c1 < o1 && isBear) OpenDiscreteTicket_V2(idx, 3, -1, 1, 1.20 * asS * rm, 2.10 * a20, a20);
         }}
      }}
      int nE4 = CountEngineSide(idx, 4, 1, frTmp, tMx, tMn, flTmp) + CountEngineSide(idx, 4, -1, frTmp, tMx, tMn, flTmp);
      if(nE4 == 0 && g_engCd[idx][4] == 0 && adx14 >= 23.0 && chop14 <= 53.0 && rng <= 2.70 * a14)
      {{
         double hi18 = CalcHighestHigh_Sym(sym, tf, 18, 2), lo18 = CalcLowestLow_Sym(sym, tf, 18, 2);
         if(c1 > hi18 && c1 > o1 && pdi14 > mdi14 && isBull && !volStop) OpenDiscreteTicket_V2(idx, 4, 1, 1, 1.15 * asB * rm, 2.30 * a14, a14);
         else if(g_sqzCd[idx] == 0 && c1 < lo18 && c1 < o1 && mdi14 > pdi14 && isBear) OpenDiscreteTicket_V2(idx, 4, -1, 1, 1.10 * asS * rm, 2.20 * a14, a14);
      }}
   }}
   else if(kind == AV2_KIND_IDX_D1)
   {{
      double e10 = CalcEMA_Sym(sym, tf, 10, 1), e20 = CalcEMA_Sym(sym, tf, 20, 1), e30 = CalcEMA_Sym(sym, tf, 30, 1), e50 = CalcEMA_Sym(sym, tf, 50, 1), s200 = CalcSMA_Sym(sym, tf, 200, 1);
      double r2_1 = CalcRSI_Sym(sym, tf, 2, 1), r2_2 = CalcRSI_Sym(sym, tf, 2, 2);
      double crsi2 = 0.5 * (r2_1 + r2_2), ibs = CalcIBSSym(sym, tf, 1);
      double c22 = iClose(sym, tf, 22); double roc21 = (c22 > 0.0) ? (c1 / c22 - 1.0) : 0.0;
      double yz10 = CalcYZVol_Sym(sym, tf, g_slvBPY[idx], 10, 1), yz60 = CalcYZVol_Sym(sym, tf, g_slvBPY[idx], 60, 1);
      bool calm = (yz10 <= yz60 * 1.15);
      double hi18 = CalcHighestHigh_Sym(sym, tf, 18, 2), lo15 = CalcLowestLow_Sym(sym, tf, 15, 2);
      if(nE1L == 0 && g_engCd[idx][1] == 0 && c1 > s200 && c1 > e50 && (c1 > hi18 || (calm && c1 > e20)))
         OpenDiscreteTicket_V2(idx, 1, 1, 1, 2.40 * rm, 2.80 * a14, a14);
      else if(nE1L >= 1 && nE1L < 3 && c1 > s200 && c1 > e20 && frE1L && (o0 - maxE1L) >= 1.25 * a14 && calm)
      {{
         int nxt = nE1L + 1;
         OpenDiscreteTicket_V2(idx, 1, 1, flE1L, ((nxt == 2) ? 1.65 : 1.15) * rm, 2.50 * a14, a14);
      }}
      double asB = (nE1L == 0) ? 1.25 : ((nE1L >= 2) ? 0.60 : 0.90);
      int nE2 = CountEngineSide(idx, 2, 1, frTmp, tMx, tMn, flTmp);
      if(nE2 == 0 && g_engCd[idx][2] == 0 && c1 > s200 && yz10 <= yz60 * 1.85 && (ibs < 0.22 || crsi2 < 20.0))
         OpenDiscreteTicket_V2(idx, 2, 1, 1, 1.90 * asB * rm, 2.40 * a14, a14);
      bool frE3S; double mxE3S, mnE3S; int flE3S;
      int nE3S = CountEngineSide(idx, 3, -1, frE3S, mxE3S, mnE3S, flE3S);
      if(nE3S == 0 && g_engCd[idx][3] == 0 && g_sqzCd[idx] == 0 && c1 < s200 && e10 < e30 && roc21 < 0.0)
      {{
         if((ibs > 0.72 || r2_1 > 78.0) || (c1 < lo15 && r2_1 > 18.0 && c1 < o1))
            OpenDiscreteTicket_V2(idx, 3, -1, 1, 2.00 * rm, 2.20 * a14, a14);
      }}
      else if(nE3S == 1 && g_sqzCd[idx] == 0 && c1 < s200 && e10 < e30 && roc21 < -0.025 && frE3S && (mnE3S - o0) >= 1.20 * a14 && c1 < lo15)
      {{
         OpenDiscreteTicket_V2(idx, 3, -1, flE3S, 1.35 * rm, 2.00 * a14, a14);
      }}
   }}
}}

void OnTick()
{{
   // Sleeves are pre-sorted so ALL PERIOD_D1 execute strictly BEFORE PERIOD_H4!
   for(int i = 0; i < AV2_SLEEVE_COUNT; i++)
   {{
      if(!g_slvActive[i]) continue;
      datetime cur = iTime(g_slvSym[i], g_slvTF[i], 0);
      if(cur == g_lastBarTime[i] || cur == 0) continue;
      g_lastBarTime[i] = cur;
      ProcessSleeveNewBar(i);
   }}
}}
//+------------------------------------------------------------------+
"""
    return code, fname


def _generate_v2_discrete_set(
    spec: dict[str, Any],
    tier: dict[str, Any],
    swap_free: bool,
    magic: int,
) -> tuple[str, str]:
    v2_tier = V2_DISCRETE_TIERS.get(tier["id"], V2_DISCRETE_TIERS["balanced"])
    tf_order = {"D1": 0, "H4": 1}
    engines = sorted(list(spec.get("v2_engines", [])), key=lambda e: tf_order.get(e["tf"], 2))
    t1, t2, t3 = [abs(x) * 100.0 for x in v2_tier["dd_tiers"]]
    m1, m2, m3 = v2_tier["dd_mults"]
    primary_hmr = V2_HMR_LEV.get(engines[0]["symbol"], 100.0) if len(engines) == 1 else 100.0
    lines = [
        f"; AlphaVault v2.00 Discrete Multi-Ticket Preset ({spec['id']} / {v2_tier['id']})",
        f"InpRiskScale={v2_tier['risk_scale']:.2f}",
        f"InpMaxPortRiskPct={v2_tier['max_port_risk_pct']:.1f}",
        f"InpMaxSymRiskPct={v2_tier['max_sym_risk_pct']:.1f}",
        f"InpMaxMarginPct={v2_tier['max_margin_pct']:.1f}",
        f"InpMaxLeverage={v2_tier['max_lev']:.2f}",
        f"InpHMRMaxLeverage={primary_hmr:.1f}",
        f"InpDDTier1Pct={t1:.1f}",
        f"InpDDTier2Pct={t2:.1f}",
        f"InpDDTier3Pct={t3:.1f}",
        f"InpDDMult1={m1:.2f}",
        f"InpDDMult2={m2:.2f}",
        f"InpDDMult3={m3:.2f}",
        f"InpAllowShort={'true' if spec.get('allow_short', True) else 'false'}",
        f"InpMagicNumber={magic}",
        f"InpExnessSwapFree={'true' if swap_free else 'false'}",
    ]
    for s_idx, e in enumerate(engines):
        lines.append(f"InpSleeveSymbol_{s_idx}={e['symbol']}")
    return "\n".join(lines) + "\n", f"AlphaVault_V2_{spec['id']}_{v2_tier['id']}.set"


def generate_strategy_mql5(
    strat_id: str,
    tier_id: str = "balanced",
    capital: float = 1000.0,
    account_type: str = "standard",
    leverage: int = 200,
    swap_free: bool = True,
    magic: int = 202700,
) -> tuple[str, str]:
    spec = next((s for s in MT5_INTERNET_STRATEGIES if s["id"] == strat_id), MT5_INTERNET_STRATEGIES[0])
    tier = TIER_MAP.get(tier_id, TIER_MAP["balanced"])
    if spec.get("is_v2_discrete"):
        return _generate_v2_discrete_mql5(spec, tier, capital, account_type, leverage, swap_free, magic)
    if spec.get("is_multi_asset"):
        return _generate_multi_asset_mql5(spec, tier, capital, account_type, leverage, swap_free, magic)
    sym = spec["symbol"]
    tf = spec.get("timeframe", "D1")
    tf_info = TF_META.get(tf, TF_META["D1"])
    mt5_period = tf_info["mt5_period"]
    bpy_val = _exness_mql5_bpy(sym, tf)
    sig_code = _mql5_signal_code(spec["id"], spec).replace("PERIOD_D1", "InpTimeframe")
    allow_short_str = "true" if spec["allow_short"] else "false"
    max_sp = MAX_SPREAD_PTS.get(sym, 500)
    t1, t2, t3 = [abs(x) * 100.0 for x in tier["dd_tiers"]]
    m1, m2, m3 = tier["dd_mults"]
    use_yz_str = "true" if spec.get("use_yz", True) else "false"
    use_fast_str = "true" if tier.get("use_fast_vol", False) else "false"
    max_trade_risk_pct = float(tier.get("max_trade_risk_pct", 16.0 if tier["target_vol"] >= 0.45 else 8.0))
    hmr_max_lev = _sleeve_hmr_lev(sym)
    fname = f"AlphaVault_IL_{spec['id']}_{tier['id']}.mq5"
    acct_note = "Standard Cent (1 USD = 100 USC)" if account_type == "cent" else "Standard / Pro / Raw"

    code = f"""//+------------------------------------------------------------------+
//| {fname}
//| AlphaVault MT5 Multi-TF Research Lab - Ruin-Proof Compounder EA  |
//| Strategy : {spec['name']} ({sym} {tf})
//| Source   : {spec['source_ref']}
//| Tier     : {tier['label']} | Vol {tier['target_vol']*100:.0f}% | MaxLev {tier['max_lev']:.2f}x
//| Parity   : v1.50 Open[0] Exec, Hard SL Sync, Own-Margin Cap,      |
//|            Spread Retry, Inertia 25%, PartialClose, HMR 1:{int(hmr_max_lev)}, Split
//| Account  : {acct_note} | Ref Capital {capital:,.0f} USD | Lev 1:{leverage}
//+------------------------------------------------------------------+
#property copyright "AlphaVault Quant Lab"
#property version   "1.50"
#property strict

#define AV_BARS_PER_YEAR {bpy_val:.1f}

#include <Trade\\Trade.mqh>
CTrade trade;

//--- Inputs
input group "=== 1. Compounding & Drawdown Tier Guard ==="
input ENUM_TIMEFRAMES InpTimeframe = {mt5_period};          // Native Strategy Timeframe
input double InpTargetVolPct     = {tier['target_vol']*100.0:.1f};   // Target Annual Volatility (%)
input double InpMaxLeverage      = {tier['max_lev']:.2f};            // Hard Effective Leverage Cap (x)
input double InpMaxMarginPct     = {tier['margin_cap_pct']:.1f};     // Hard Used Margin Cap (% Equity)
input double InpHMRMaxLeverage   = {hmr_max_lev:.1f};                // Exness Shadow HMR Leverage (50 BTC / 100 XAU & USTEC)
input double InpMaxTradeRiskPct  = {max_trade_risk_pct:.1f};         // Max ATR-SL Risk Per Trade (%)
input double InpDailyLossLimitPct= {tier['daily_loss_pct']:.1f};     // Daily Equity Loss Kill Switch (%)
input double InpDDTier1Pct       = {t1:.1f};                         // DD Tier 1 Brake (%)
input double InpDDTier2Pct       = {t2:.1f};                         // DD Tier 2 Brake (%)
input double InpDDTier3Pct       = {t3:.1f};                         // DD Tier 3 Brake (%)
input double InpDDMult1          = {m1:.2f};                         // Lot Mult at Tier 1
input double InpDDMult2          = {m2:.2f};                         // Lot Mult at Tier 2
input double InpDDMult3          = {m3:.2f};                         // Lot Mult at Tier 3

input group "=== 2. Strategy & Execution ==="
input bool   InpAllowShort       = {allow_short_str};                // Allow Short Positions
input bool   InpUseYangZhangVol  = {use_yz_str};                     // Use Yang-Zhang OHLC Vol Estimator
input bool   InpUseFastCrashVol  = {use_fast_str};                   // Fast Crash Shield: max(Vol10, Vol20)
input double InpSL_ATRMult       = {spec['sl_atr']:.2f};             // Protective Stop Loss (x ATR14)
input double InpRebalInertia     = 0.25;                             // Rebalance Inertia Threshold (25%)
input int    InpMaxSpreadPoints  = {max_sp};                         // Max Allowed Spread (points)
input int    InpMagicNumber      = {magic};                          // Unique EA Magic Number
input bool   InpExnessSwapFree   = {"true" if swap_free else "false"}; // Exness Extended Swap-Free Flag

//--- Runtime State
datetime g_lastBarTime = 0;
double   g_lastSig     = 0.0;
bool     g_pendingExec = false;
double   g_hwmEquity   = 0.0;
double   g_dayStartEq  = 0.0;
int      g_lastDayKey  = -1;
int      g_atrHandle5  = INVALID_HANDLE;
int      g_atrHandle14 = INVALID_HANDLE;
int      g_atrHandle10 = INVALID_HANDLE;
int      g_atrHandle20 = INVALID_HANDLE;
int      g_atrHandle24 = INVALID_HANDLE;
int      g_atrHandle48 = INVALID_HANDLE;
int      g_rsiHandle2  = INVALID_HANDLE;

int OnInit()
{{
   trade.SetExpertMagicNumber(InpMagicNumber);
   trade.SetDeviationInPoints(50);
   g_hwmEquity = AccountInfoDouble(ACCOUNT_EQUITY);
   g_dayStartEq = g_hwmEquity;
   g_atrHandle5  = iATR(_Symbol, InpTimeframe, 5);
   g_atrHandle14 = iATR(_Symbol, InpTimeframe, 14);
   g_atrHandle10 = iATR(_Symbol, InpTimeframe, 10);
   g_atrHandle20 = iATR(_Symbol, InpTimeframe, 20);
   g_atrHandle24 = iATR(_Symbol, InpTimeframe, 24);
   g_atrHandle48 = iATR(_Symbol, InpTimeframe, 48);
   g_rsiHandle2  = iRSI(_Symbol, InpTimeframe, 2, PRICE_CLOSE);
   if(g_atrHandle5 == INVALID_HANDLE || g_atrHandle14 == INVALID_HANDLE || g_atrHandle24 == INVALID_HANDLE || g_atrHandle48 == INVALID_HANDLE || g_rsiHandle2 == INVALID_HANDLE)
   {{
      Print("Indicator handle creation failed.");
      return(INIT_FAILED);
   }}
   Print("[AlphaVault] Ready: ", _Symbol, " | TF=", EnumToString(InpTimeframe), " | Strategy={spec['id']} | Tier={tier['id']} | HMR=1:", (int)InpHMRMaxLeverage);
   return(INIT_SUCCEEDED);
}}

void OnDeinit(const int reason)
{{
   if(g_atrHandle5  != INVALID_HANDLE) IndicatorRelease(g_atrHandle5);
   if(g_atrHandle14 != INVALID_HANDLE) IndicatorRelease(g_atrHandle14);
   if(g_atrHandle10 != INVALID_HANDLE) IndicatorRelease(g_atrHandle10);
   if(g_atrHandle20 != INVALID_HANDLE) IndicatorRelease(g_atrHandle20);
   if(g_atrHandle24 != INVALID_HANDLE) IndicatorRelease(g_atrHandle24);
   if(g_atrHandle48 != INVALID_HANDLE) IndicatorRelease(g_atrHandle48);
   if(g_rsiHandle2  != INVALID_HANDLE) IndicatorRelease(g_rsiHandle2);
}}

double GetATR(int period, int shift)
{{
   int h = g_atrHandle14;
   if(period == 5)       h = g_atrHandle5;
   else if(period == 10) h = g_atrHandle10;
   else if(period == 20) h = g_atrHandle20;
   else if(period == 24) h = g_atrHandle24;
   else if(period == 48) h = g_atrHandle48;
   double buf[];
   ArraySetAsSeries(buf, true);
   if(CopyBuffer(h, 0, shift, 1, buf) <= 0) return 0.0;
   return buf[0];
}}

double CalcRSI_Wilder_Base(int period, int shift)
{{
   int barsAvail = Bars(_Symbol, InpTimeframe);
   int start = MathMin(shift + MathMax(period * 10, 40), barsAvail - 3);
   if(start < shift || period <= 0) return 50.0;
   double alpha = 1.0 / (double)period;
   double upE = 0.0, dnE = 0.0;
   bool init = false;
   for(int idx = start; idx >= shift; idx--)
   {{
      double diff = iClose(_Symbol, InpTimeframe, idx) - iClose(_Symbol, InpTimeframe, idx + 1);
      double up = (diff > 0.0) ? diff : 0.0;
      double dn = (diff < 0.0) ? -diff : 0.0;
      if(!init) {{ upE = up; dnE = dn; init = true; }}
      else {{ upE = alpha * up + (1.0 - alpha) * upE; dnE = alpha * dn + (1.0 - alpha) * dnE; }}
   }}
   if(dnE <= 1e-12) return (upE > 0.0) ? 100.0 : 50.0;
   return 100.0 - (100.0 / (1.0 + upE / dnE));
}}

double GetRSI(int period, int shift)
{{
   if(period != 2) return CalcRSI_Wilder_Base(period, shift);
   double buf[];
   ArraySetAsSeries(buf, true);
   if(CopyBuffer(g_rsiHandle2, 0, shift, 1, buf) <= 0) return 50.0;
   return buf[0];
}}

double CalcSMA(int period, int shift)
{{
   double sum = 0.0;
   for(int i = 0; i < period; i++) sum += iClose(_Symbol, InpTimeframe, shift + i);
   return sum / (double)period;
}}

double CalcEMA(int period, int shift)
{{
   int start = shift + period * 5;
   int barsAvail = Bars(_Symbol, InpTimeframe);
   if(start >= barsAvail - 2) start = barsAvail - 3;
   double alpha = 2.0 / ((double)period + 1.0);
   double e = iClose(_Symbol, InpTimeframe, start);
   for(int idx = start - 1; idx >= shift; idx--)
      e = alpha * iClose(_Symbol, InpTimeframe, idx) + (1.0 - alpha) * e;
   return e;
}}

double CalcHighestHigh(int period, int shift)
{{
   int hiIdx = iHighest(_Symbol, InpTimeframe, MODE_HIGH, period, shift);
   return (hiIdx >= 0) ? iHigh(_Symbol, InpTimeframe, hiIdx) : iHigh(_Symbol, InpTimeframe, shift);
}}

double CalcLowestLow(int period, int shift)
{{
   int loIdx = iLowest(_Symbol, InpTimeframe, MODE_LOW, period, shift);
   return (loIdx >= 0) ? iLow(_Symbol, InpTimeframe, loIdx) : iLow(_Symbol, InpTimeframe, shift);
}}

double CalcAnnualVol(int win, int shift)
{{
   double sumLo = 0.0, sumLo2 = 0.0, sumOc = 0.0, sumOc2 = 0.0, sumRs = 0.0, sumC2c = 0.0, sumC2c2 = 0.0;
   for(int i = 0; i < win; i++)
   {{
      int idx = shift + i;
      double o = iOpen(_Symbol, InpTimeframe, idx);
      double h = iHigh(_Symbol, InpTimeframe, idx);
      double l = iLow(_Symbol, InpTimeframe, idx);
      double c = iClose(_Symbol, InpTimeframe, idx);
      double pc = iClose(_Symbol, InpTimeframe, idx + 1);
      if(o <= 0.0 || c <= 0.0 || pc <= 0.0) continue;
      double lo = MathLog(o / pc);
      double oc = MathLog(c / o);
      double ho = MathLog(MathMax(h, o) / o);
      double llo = MathLog(MathMin(l, o) / o);
      double rc = (c - pc) / pc;
      sumLo += lo; sumLo2 += lo * lo;
      sumOc += oc; sumOc2 += oc * oc;
      sumRs += ho * (ho - oc) + llo * (llo - oc);
      sumC2c += rc; sumC2c2 += rc * rc;
   }}
   double mLo = sumLo / (double)win;
   double mOc = sumOc / (double)win;
   double mC = sumC2c / (double)win;
   double vLo = MathMax(0.0, (sumLo2 - win * mLo * mLo) / (double)MathMax(1, win - 1));
   double vOc = MathMax(0.0, (sumOc2 - win * mOc * mOc) / (double)MathMax(1, win - 1));
   double vC2c = MathMax(0.0, (sumC2c2 - win * mC * mC) / (double)MathMax(1, win - 1));
   double rsM = sumRs / (double)win;
   double k = 0.34 / (1.34 + ((double)(win + 1) / (double)(win - 1)));
   double var = InpUseYangZhangVol ? (vLo + k * vOc + (1.0 - k) * rsM) : vC2c;
   return MathMax(0.05, MathMin(3.5, MathSqrt(MathMax(1e-8, var) * AV_BARS_PER_YEAR)));
}}

double GetDDBrakeMult()
{{
   double eq = AccountInfoDouble(ACCOUNT_EQUITY);
   if(eq > g_hwmEquity) g_hwmEquity = eq;
   double ddPct = (g_hwmEquity > 0.0) ? ((g_hwmEquity - eq) / g_hwmEquity) * 100.0 : 0.0;
   if(ddPct >= InpDDTier3Pct) return InpDDMult3;
   if(ddPct >= InpDDTier2Pct) return InpDDMult2;
   if(ddPct >= InpDDTier1Pct) return InpDDMult1;
   return 1.0;
}}

int GetVolumeDigits(double step)
{{
   if(step >= 1.0) return 0;
   if(step >= 0.1) return 1;
   if(step >= 0.01) return 2;
   if(step >= 0.001) return 3;
   return 4;
}}

double CurrentOwnMargin()
{{
   double totalM = 0.0;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {{
      ulong tk = PositionGetTicket(i);
      if(tk == 0) continue;
      if(PositionGetString(POSITION_SYMBOL) != _Symbol) continue;
      if(PositionGetInteger(POSITION_MAGIC) != InpMagicNumber) continue;
      ENUM_ORDER_TYPE oType = (PositionGetInteger(POSITION_TYPE) == POSITION_TYPE_BUY) ? ORDER_TYPE_BUY : ORDER_TYPE_SELL;
      double vol = PositionGetDouble(POSITION_VOLUME);
      double op  = PositionGetDouble(POSITION_PRICE_OPEN);
      double m = 0.0;
      if(OrderCalcMargin(oType, _Symbol, vol, op, m) && m > 0.0)
         totalM += m;
   }}
   return totalM;
}}

void SyncStopLoss(ENUM_ORDER_TYPE oType, double newSl)
{{
   double stopLvl = (double)SymbolInfoInteger(_Symbol, SYMBOL_TRADE_STOPS_LEVEL) * _Point;
   double refPx = (oType == ORDER_TYPE_BUY) ? SymbolInfoDouble(_Symbol, SYMBOL_BID) : SymbolInfoDouble(_Symbol, SYMBOL_ASK);
   if(_Point <= 0.0 || refPx <= 0.0 || newSl <= 0.0) return;
   if(oType == ORDER_TYPE_BUY && (refPx - newSl) <= stopLvl) return;
   if(oType == ORDER_TYPE_SELL && (newSl - refPx) <= stopLvl) return;
   double normSl = NormalizeDouble(newSl, _Digits);
   long wantType = (oType == ORDER_TYPE_BUY) ? POSITION_TYPE_BUY : POSITION_TYPE_SELL;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {{
      ulong tk = PositionGetTicket(i);
      if(tk == 0) continue;
      if(PositionGetString(POSITION_SYMBOL) != _Symbol) continue;
      if(PositionGetInteger(POSITION_MAGIC) != InpMagicNumber) continue;
      if(PositionGetInteger(POSITION_TYPE) != wantType) continue;
      double curSl = PositionGetDouble(POSITION_SL);
      if(MathAbs(curSl - normSl) >= _Point * 10.0)
         trade.PositionModify(tk, normSl, 0);
   }}
}}

double CalcSafeLots(double targetWeightAbs, ENUM_ORDER_TYPE oType, double price, double slDist)
{{
   double eq = AccountInfoDouble(ACCOUNT_EQUITY);
   double minLot = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN);
   double maxLot = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MAX);
   double step   = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_STEP);
   if(eq <= 0.0 || price <= 0.0 || step <= 0.0) return 0.0;

   // Compute notional per 1.0 lot safely via OrderCalcProfit (handles XAU, BTC, Cent automatically)
   double lossFor1Lot = 0.0;
   double testSl = (oType == ORDER_TYPE_BUY) ? MathMax(_Point, price - slDist) : price + slDist;
   if(!OrderCalcProfit(oType, _Symbol, 1.0, price, testSl, lossFor1Lot))
      return 0.0;
   double absLoss1Lot = MathAbs(lossFor1Lot);
   if(absLoss1Lot <= 0.0 || slDist <= 0.0) return 0.0;

   double riskFrac = (slDist / price) * targetWeightAbs;
   double maxRiskPerTrade = InpMaxTradeRiskPct / 100.0;
   double maxLossUsd = eq * MathMin(riskFrac, maxRiskPerTrade);
   double rawLots = maxLossUsd / absLoss1Lot;

   // Hard Margin Cap via Live OrderCalcMargin + Shadow Exness HMR (1:50 BTC / 1:100 XAU)
   double margin1Lot = 0.0;
   if(OrderCalcMargin(oType, _Symbol, 1.0, price, margin1Lot) && margin1Lot > 0.0)
   {{
      double notional1Lot = (absLoss1Lot * price) / slDist;
      double hmrMargin1Lot = (InpHMRMaxLeverage > 0.0) ? (notional1Lot / InpHMRMaxLeverage) : margin1Lot;
      double effMargin1Lot = MathMax(margin1Lot, hmrMargin1Lot);
      double availMargin = AccountInfoDouble(ACCOUNT_MARGIN_FREE) + CurrentOwnMargin();
      double capMargin = MathMin(eq * (InpMaxMarginPct / 100.0), availMargin * 0.80);
      double maxLotsByMargin = capMargin / effMargin1Lot;
      if(rawLots > maxLotsByMargin) rawLots = maxLotsByMargin;
   }}

   // Floor-round to volume step (NEVER round up risk; allow up to 15x maxLot for Auto Order-Splitting)
   double floored = MathFloor(rawLots / step) * step;
   if(floored < minLot) return 0.0;
   if(floored > maxLot * 15.0) floored = maxLot * 15.0;
   return NormalizeDouble(floored, GetVolumeDigits(step));
}}

void OpenSplitPosition(ENUM_ORDER_TYPE oType, double totalLots, double price, double sl, string cmt)
{{
   double minLot = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN);
   double maxLot = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MAX);
   double step   = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_STEP);
   int vDigits   = GetVolumeDigits(step);
   double rem = totalLots;
   int chunks = 0;
   while(rem >= minLot - 1e-9 && chunks < 15)
   {{
      double chunk = NormalizeDouble(MathFloor(MathMin(rem, maxLot) / step + 1e-9) * step, vDigits);
      if(chunk < minLot) break;
      double px = (oType == ORDER_TYPE_BUY) ? SymbolInfoDouble(_Symbol, SYMBOL_ASK) : SymbolInfoDouble(_Symbol, SYMBOL_BID);
      if(px <= 0.0) px = price;
      bool ok = (oType == ORDER_TYPE_BUY) ? trade.Buy(chunk, _Symbol, px, sl, 0, cmt) : trade.Sell(chunk, _Symbol, px, sl, 0, cmt);
      if(!ok) break;
      rem -= chunk;
      chunks++;
      if(rem >= minLot && !MQLInfoInteger(MQL_TESTER)) Sleep(50);
   }}
}}

bool IsNewBar()
{{
   datetime cur = iTime(_Symbol, InpTimeframe, 0);
   if(cur == g_lastBarTime || cur == 0) return false;
   g_lastBarTime = cur;
   return true;
}}

void CloseOwnPositions(int sideFilter)
{{
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {{
      ulong tk = PositionGetTicket(i);
      if(tk == 0) continue;
      if(PositionGetString(POSITION_SYMBOL) != _Symbol) continue;
      if(PositionGetInteger(POSITION_MAGIC) != InpMagicNumber) continue;
      long pType = PositionGetInteger(POSITION_TYPE);
      if(sideFilter == 0 || (sideFilter == 1 && pType == POSITION_TYPE_BUY) || (sideFilter == -1 && pType == POSITION_TYPE_SELL))
         trade.PositionClose(tk);
   }}
}}

void PartialCloseOwnPositions(double lotsToClose)
{{
   double rem = lotsToClose;
   double step = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_STEP);
   double minLot = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN);
   int vDigits = GetVolumeDigits(step);
   for(int i = PositionsTotal() - 1; i >= 0 && rem >= minLot - 1e-9; i--)
   {{
      ulong tk = PositionGetTicket(i);
      if(tk == 0) continue;
      if(PositionGetString(POSITION_SYMBOL) != _Symbol) continue;
      if(PositionGetInteger(POSITION_MAGIC) != InpMagicNumber) continue;
      double vol = PositionGetDouble(POSITION_VOLUME);
      if(vol <= rem + 1e-9)
      {{
         if(trade.PositionClose(tk)) rem -= vol;
      }}
      else
      {{
         double closeVol = NormalizeDouble(MathFloor(rem / step) * step, vDigits);
         if(closeVol >= minLot && (vol - closeVol) >= minLot - 1e-9)
         {{
            if(trade.PositionClosePartial(tk, closeVol)) rem -= closeVol;
         }}
         else if(closeVol >= minLot)
         {{
            if(trade.PositionClose(tk)) rem -= vol;
         }}
      }}
   }}
}}

double CurrentNetLots()
{{
   double net = 0.0;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {{
      ulong tk = PositionGetTicket(i);
      if(tk == 0) continue;
      if(PositionGetString(POSITION_SYMBOL) != _Symbol) continue;
      if(PositionGetInteger(POSITION_MAGIC) != InpMagicNumber) continue;
      double vol = PositionGetDouble(POSITION_VOLUME);
      net += (PositionGetInteger(POSITION_TYPE) == POSITION_TYPE_BUY) ? vol : -vol;
   }}
   return net;
}}

{sig_code}

void OnTick()
{{
   double eq = AccountInfoDouble(ACCOUNT_EQUITY);
   MqlDateTime nowDt;
   TimeToStruct(TimeCurrent(), nowDt);
   int dayKey = nowDt.year * 1000 + nowDt.day_of_year;
   if(dayKey != g_lastDayKey)
   {{
      g_lastDayKey = dayKey;
      g_dayStartEq = eq;
   }}
   bool dailyKill = (g_dayStartEq > 0.0 && ((g_dayStartEq - eq) / g_dayStartEq) * 100.0 >= InpDailyLossLimitPct);

   if(IsNewBar())
   {{
      g_lastSig = GetTargetSignal();
      g_pendingExec = true;
   }}
   if(!g_pendingExec) return;

   double sig = g_lastSig;
   double annVol20 = CalcAnnualVol(20, 1);
   double annVol = InpUseFastCrashVol ? MathMax(CalcAnnualVol(10, 1), annVol20) : annVol20;
   double ddMult = GetDDBrakeMult();
   double targetWeight = sig * ((InpTargetVolPct / 100.0) / MathMax(annVol, 0.06)) * ddMult;
   targetWeight = MathMax(-InpMaxLeverage, MathMin(InpMaxLeverage, targetWeight));

   if(MathAbs(targetWeight) < 0.02)
   {{
      CloseOwnPositions(0);
      g_pendingExec = false;
      return;
   }}

   ENUM_ORDER_TYPE oType = (targetWeight > 0.0) ? ORDER_TYPE_BUY : ORDER_TYPE_SELL;
   double price = (oType == ORDER_TYPE_BUY) ? SymbolInfoDouble(_Symbol, SYMBOL_ASK) : SymbolInfoDouble(_Symbol, SYMBOL_BID);
   double atr14 = GetATR(14, 1);
   if(atr14 <= 0.0 || price <= 0.0) return;

   double slDist = atr14 * InpSL_ATRMult;
   double targetLots = CalcSafeLots(MathAbs(targetWeight), oType, price, slDist);
   double curLots = CurrentNetLots();
   double signedTarget = (targetWeight > 0.0) ? targetLots : -targetLots;

   if(targetLots <= 0.0)
   {{
      CloseOwnPositions(0);
      g_pendingExec = false;
      return;
   }}
   if(curLots * signedTarget < 0.0)
   {{
      CloseOwnPositions(0);
      curLots = 0.0;
   }}
   if(curLots != 0.0 && MathAbs(signedTarget - curLots) / MathMax(MathAbs(curLots), 1e-6) < InpRebalInertia)
   {{
      g_pendingExec = false;
      return;
   }}

   double step = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_STEP);
   double minLot = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN);
   double delta = MathFloor((MathAbs(signedTarget - curLots)) / step) * step;
   if(delta < minLot)
   {{
      g_pendingExec = false;
      return;
   }}

   double sl = (oType == ORDER_TYPE_BUY) ? NormalizeDouble(price - slDist, _Digits) : NormalizeDouble(price + slDist, _Digits);
   if(MathAbs(signedTarget) > MathAbs(curLots))
   {{
      if(dailyKill)
      {{
         g_pendingExec = false;
         return;
      }}
      long spreadPts = SymbolInfoInteger(_Symbol, SYMBOL_SPREAD);
      if(spreadPts > InpMaxSpreadPoints) return;
      OpenSplitPosition(oType, delta, price, sl, "AV_IL_{spec['id']}");
      SyncStopLoss(oType, sl);
      g_pendingExec = false;
   }}
   else
   {{
      PartialCloseOwnPositions(delta);
      SyncStopLoss(oType, sl);
      g_pendingExec = false;
   }}
}}
//+------------------------------------------------------------------+
"""
    return code, fname


def generate_strategy_set(
    strat_id: str,
    tier_id: str = "balanced",
    leverage: int = 200,
    swap_free: bool = True,
    magic: int = 202700,
) -> tuple[str, str]:
    spec = next((s for s in MT5_INTERNET_STRATEGIES if s["id"] == strat_id), MT5_INTERNET_STRATEGIES[0])
    tier = TIER_MAP.get(tier_id, TIER_MAP["balanced"])
    if spec.get("is_v2_discrete"):
        return _generate_v2_discrete_set(spec, tier, swap_free, magic)
    t1, t2, t3 = [abs(x) * 100.0 for x in tier["dd_tiers"]]
    m1, m2, m3 = tier["dd_mults"]
    tf = spec.get("timeframe", "D1")
    mt5_period = TF_META.get(tf, TF_META["D1"])["mt5_period"]
    max_trade_risk_pct = float(tier.get("max_trade_risk_pct", 16.0 if tier["target_vol"] >= 0.45 else 8.0))
    hmr_max_lev = 50.0 if spec.get("is_multi_asset") else _sleeve_hmr_lev(spec["symbol"])
    lines = [
        f"; AlphaVault Multi-TF Lab Tester Preset ({spec['id']} / {tier['id']} / {tf})",
        f"InpTimeframe={mt5_period}",
        f"InpTargetVolPct={tier['target_vol']*100.0:.1f}",
        f"InpMaxLeverage={tier['max_lev']:.2f}",
        f"InpMaxMarginPct={tier['margin_cap_pct']:.1f}",
        f"InpHMRMaxLeverage={hmr_max_lev:.1f}",
        f"InpMaxTradeRiskPct={max_trade_risk_pct:.1f}",
        f"InpDailyLossLimitPct={tier['daily_loss_pct']:.1f}",
        f"InpDDTier1Pct={t1:.1f}",
        f"InpDDTier2Pct={t2:.1f}",
        f"InpDDTier3Pct={t3:.1f}",
        f"InpDDMult1={m1:.2f}",
        f"InpDDMult2={m2:.2f}",
        f"InpDDMult3={m3:.2f}",
        f"InpAllowShort={'true' if spec['allow_short'] else 'false'}",
        f"InpUseYangZhangVol={'true' if spec.get('use_yz', True) else 'false'}",
        f"InpUseFastCrashVol={'true' if tier.get('use_fast_vol', False) else 'false'}",
        f"InpSL_ATRMult={spec['sl_atr']:.2f}",
        f"InpRebalInertia=0.25",
        f"InpMaxSpreadPoints={MAX_SPREAD_PTS.get(spec['symbol'], 500)}",
        f"InpMagicNumber={magic}",
        f"InpExnessSwapFree={'true' if swap_free else 'false'}",
    ]
    if spec.get("is_multi_asset"):
        for s_idx, sl in enumerate(spec.get("sleeves", [])):
            lines.append(f"InpSleeveSymbol_{s_idx}={sl.get('mql5_symbol', sl['symbol'])}")
    return "\n".join(lines) + "\n", f"AlphaVault_IL_{spec['id']}_{tier['id']}.set"


def _resolve_bars(
    sym: str,
    tf: str,
    ohlc: dict[str, list[dict[str, Any]]],
    mtf: dict[tuple[str, str], list[dict[str, Any]]],
    extra: dict[tuple[str, str], list[dict[str, Any]]],
) -> list[dict[str, Any]]:
    if (sym, tf) in extra:
        return extra[(sym, tf)]
    if tf == "D1":
        return ohlc.get(sym, [])
    return mtf.get((sym, tf), [])


def build_mt5_internet_lab_report(save_snapshot: bool = True, force_fetch_mtf: bool = False) -> dict[str, Any]:
    ohlc = load_ohlc_by_symbol()
    mtf = load_or_fetch_mtf_ohlc(ohlc, force_fetch=force_fetch_mtf)
    extra = load_or_fetch_extra_ohlc(force_fetch=force_fetch_mtf)
    as_of = ""
    for sym_bars in ohlc.values():
        if sym_bars and sym_bars[-1]["date"] > as_of:
            as_of = sym_bars[-1]["date"]
    for eb in extra.values():
        if eb and eb[-1]["date"][:10] > as_of:
            as_of = eb[-1]["date"][:10]

    strategies_out: list[dict[str, Any]] = []
    tier_aggs: dict[str, dict[str, list[float]]] = {
        t["id"]: {"cagr": [], "mdd": [], "cagr18": [], "mdd18": [], "sr": [], "ruin": [], "blow": [], "mult": []} for t in DD_TIERS
    }
    tf_counts: dict[str, int] = {}
    p18_keys = (
        "cagr_pct", "final_mult", "total_return_pct", "max_dd_pct", "sharpe", "sortino",
        "calmar", "profit_factor", "payoff_ratio", "win_rate_pct", "trades", "exposure_pct",
        "long_exposure_pct", "short_exposure_pct", "long_pnl_pct", "short_pnl_pct", "sl_hits",
        "min_equity_mult", "worst_day_pct", "score", "grade",
        "avg_pairwise_corr", "diversification_ratio", "equity_r2", "daily_skew", "positive_years_str",
        "sleeve_count", "sleeves_list",
    )

    # Cache signal & precomputed inputs for multi-asset sleeve reuse
    sleeve_cache: dict[tuple[str, str, str], dict[str, Any]] = {}

    def _get_sleeve_bundle(sl_def: dict[str, Any]) -> dict[str, Any] | None:
        key = (sl_def["id"], sl_def["symbol"], sl_def["tf"])
        if key in sleeve_cache:
            return sleeve_cache[key]
        sb_bars = _resolve_bars(sl_def["symbol"], sl_def["tf"], ohlc, mtf, extra)
        if len(sb_bars) < 200:
            return None
        sp_ref = next((s for s in MT5_INTERNET_STRATEGIES if s["id"] == sl_def["id"]), {
            "id": sl_def["id"],
            "symbol": sl_def["symbol"],
            "timeframe": sl_def["tf"],
            "use_yz": True,
            "sl_atr": sl_def.get("sl_atr", 3.5),
        })
        sb_sig = generate_signal_series(sl_def["id"], sb_bars)
        sb_pre = _precompute_sim_inputs({"timeframe": sl_def["tf"], "use_yz": sp_ref.get("use_yz", True)}, sb_bars)
        bundle = {
            "id": sl_def["id"],
            "symbol": sl_def["symbol"],
            "tf": sl_def["tf"],
            "label": sl_def.get("label", f"{sl_def['symbol']} {sl_def['tf']}"),
            "sl_atr": float(sl_def.get("sl_atr", sp_ref.get("sl_atr", 3.5))),
            "spec": sp_ref,
            "bars": sb_bars,
            "sig": sb_sig,
            "pre": sb_pre,
        }
        sleeve_cache[key] = bundle
        return bundle

    # Precompute SP500 daily return map for crisis correlation on v2.00 strategies
    sp500_bars = [b for b in ohlc.get("US500", []) if b["date"][:10] <= "2026-12-31"]
    sp500_ret_map = {
        sp500_bars[j]["date"][:10]: sp500_bars[j]["c"] / sp500_bars[j - 1]["c"] - 1.0
        for j in range(1, len(sp500_bars))
        if sp500_bars[j - 1]["c"] > 0.0
    }

    for idx, spec in enumerate(MT5_INTERNET_STRATEGIES):
        tf = spec.get("timeframe", "D1")
        is_ma = bool(spec.get("is_multi_asset"))
        is_v2 = bool(spec.get("is_v2_discrete"))
        tiers_res: dict[str, Any] = {}
        base_curves: dict[str, Any] = {}
        parity_base_curves: dict[str, Any] = {}

        if is_v2:
            v2_engines = _build_v2_engines(spec, ohlc, mtf, extra)
            if not v2_engines:
                continue
            def_start = spec.get("default_start", EXNESS_PARITY_START)
            has_p18 = def_start <= EXNESS_PARITY_START
            data_dates_all = sorted({
                b["date"][:10]
                for eng in v2_engines
                for b in eng.bars
                if b["date"][:10] >= def_start
            })
            bar_count = len(data_dates_all)
            data_range = f"{data_dates_all[0]} -> {data_dates_all[-1]}"
            for t_idx, tier in enumerate(DD_TIERS):
                vt = V2_DISCRETE_TIERS[tier["id"]]
                sim = simulate_v2_discrete_tier(
                    v2_engines, vt, start_date=def_start, cost_mult=1.0, seed=700,
                    include_curves=True, compact_curves=True, skip_mc=False, curve_pts=75,
                    sp500_ret_map=sp500_ret_map,
                )
                sim2 = simulate_v2_discrete_tier(
                    v2_engines, vt, start_date=def_start, cost_mult=2.0, seed=700,
                    include_curves=False, skip_mc=True,
                )
                if sim2.get("metrics"):
                    sim["metrics"]["double_cost_sharpe"] = sim2["metrics"]["sharpe"]
                    sim["metrics"]["double_cost_pf"] = sim2["metrics"]["profit_factor"]
                if not base_curves and "_base_curves" in sim:
                    base_curves = sim.pop("_base_curves")
                else:
                    sim.pop("_base_curves", None)
                m = sim["metrics"]
                if has_p18:
                    p18 = simulate_v2_discrete_tier(
                        v2_engines, vt, start_date=EXNESS_PARITY_START, cost_mult=1.0, seed=700,
                        include_curves=True, compact_curves=True, skip_mc=True, curve_pts=45,
                        sp500_ret_map=sp500_ret_map,
                    )
                    if not parity_base_curves and "_base_curves" in p18:
                        parity_base_curves = p18.pop("_base_curves")
                    else:
                        p18.pop("_base_curves", None)
                    pm = {k_p: p18["metrics"][k_p] for k_p in p18_keys if k_p in p18["metrics"]}
                    sim["parity_2018"] = {"metrics": pm, "curves": p18["curves"]}
                    tier_aggs[tier["id"]]["cagr18"].append(pm["cagr_pct"])
                    tier_aggs[tier["id"]]["mdd18"].append(pm["max_dd_pct"])
                else:
                    tier_aggs[tier["id"]]["cagr18"].append(m["cagr_pct"])
                    tier_aggs[tier["id"]]["mdd18"].append(m["max_dd_pct"])
                tiers_res[tier["id"]] = sim
                tier_aggs[tier["id"]]["cagr"].append(m["cagr_pct"])
                tier_aggs[tier["id"]]["mdd"].append(m["max_dd_pct"])
                tier_aggs[tier["id"]]["sr"].append(m["sharpe"])
                tier_aggs[tier["id"]]["ruin"].append(m["mc_ruin_prob_pct"])
                tier_aggs[tier["id"]]["blow"].append(m["mc_dyn_blowup_pct"])
                tier_aggs[tier["id"]]["mult"].append(m["final_mult"])
            oos_label = "2022+ OOS" if def_start < "2020-01-01" else "Last 40% OOS"
            parity_start_out = EXNESS_PARITY_START if has_p18 else def_start
        elif is_ma:
            bundles = []
            for sl_def in spec.get("sleeves", []):
                bd = _get_sleeve_bundle(sl_def)
                if bd is not None:
                    bundles.append({**bd, "risk_wt": float(sl_def.get("risk_wt", 1.0))})
            if len(bundles) < 2:
                continue
            def_start = spec.get("default_start", EXNESS_PARITY_START)
            has_p18 = def_start <= EXNESS_PARITY_START
            data_dates_all = sorted({
                b["date"][:10]
                for bd in bundles
                for b in bd["bars"]
                if b["date"][:10] >= def_start
            })
            bar_count = len(data_dates_all)
            data_range = f"{data_dates_all[0]} -> {data_dates_all[-1]}"
            for t_idx, tier in enumerate(DD_TIERS):
                sim = simulate_multi_asset_tier(
                    spec, bundles, tier, seed=100 + idx * 17 + t_idx,
                    include_curves=True, compact_curves=True, start_date=def_start, skip_mc=False, curve_pts=75,
                )
                if not base_curves and "_base_curves" in sim:
                    base_curves = sim.pop("_base_curves")
                else:
                    sim.pop("_base_curves", None)
                m = sim["metrics"]
                if has_p18:
                    p18 = simulate_multi_asset_tier(
                        spec, bundles, tier, seed=100 + idx * 17 + t_idx,
                        include_curves=True, compact_curves=True, start_date=EXNESS_PARITY_START, skip_mc=True, curve_pts=45,
                    )
                    if not parity_base_curves and "_base_curves" in p18:
                        parity_base_curves = p18.pop("_base_curves")
                    else:
                        p18.pop("_base_curves", None)
                    pm = {k_p: p18["metrics"][k_p] for k_p in p18_keys if k_p in p18["metrics"]}
                    sim["parity_2018"] = {"metrics": pm, "curves": p18["curves"]}
                    tier_aggs[tier["id"]]["cagr18"].append(pm["cagr_pct"])
                    tier_aggs[tier["id"]]["mdd18"].append(pm["max_dd_pct"])
                else:
                    tier_aggs[tier["id"]]["cagr18"].append(m["cagr_pct"])
                    tier_aggs[tier["id"]]["mdd18"].append(m["max_dd_pct"])
                tiers_res[tier["id"]] = sim
                tier_aggs[tier["id"]]["cagr"].append(m["cagr_pct"])
                tier_aggs[tier["id"]]["mdd"].append(m["max_dd_pct"])
                tier_aggs[tier["id"]]["sr"].append(m["sharpe"])
                tier_aggs[tier["id"]]["ruin"].append(m["mc_ruin_prob_pct"])
                tier_aggs[tier["id"]]["blow"].append(m["mc_dyn_blowup_pct"])
                tier_aggs[tier["id"]]["mult"].append(m["final_mult"])
            oos_label = "2020+" if def_start < "2020-01-01" else "Last 40% OOS"
            parity_start_out = EXNESS_PARITY_START if has_p18 else def_start
        else:
            bars = _resolve_bars(spec["symbol"], tf, ohlc, mtf, extra)
            if len(bars) < 200:
                continue
            raw_sig = generate_signal_series(spec["id"], bars)
            precomp = _precompute_sim_inputs(spec, bars)
            has_p18 = bars[0]["date"][:10] < EXNESS_PARITY_START
            bar_count = len(bars)
            data_range = f"{bars[0]['date']} -> {bars[-1]['date']}"
            for t_idx, tier in enumerate(DD_TIERS):
                sim = simulate_strategy_tier(
                    spec, bars, tier, raw_sig=raw_sig, seed=100 + idx * 17 + t_idx,
                    include_curves=True, compact_curves=True, precomputed=precomp, skip_mc=False, curve_pts=75,
                )
                if not base_curves and "_base_curves" in sim:
                    base_curves = sim.pop("_base_curves")
                else:
                    sim.pop("_base_curves", None)
                m = sim["metrics"]
                if has_p18:
                    p18 = simulate_strategy_tier(
                        spec, bars, tier, raw_sig=raw_sig, seed=100 + idx * 17 + t_idx,
                        include_curves=True, compact_curves=True, start_date=EXNESS_PARITY_START,
                        precomputed=precomp, skip_mc=True, curve_pts=45,
                    )
                    if not parity_base_curves and "_base_curves" in p18:
                        parity_base_curves = p18.pop("_base_curves")
                    else:
                        p18.pop("_base_curves", None)
                    pm = {k_p: p18["metrics"][k_p] for k_p in p18_keys if k_p in p18["metrics"]}
                    sim["parity_2018"] = {"metrics": pm, "curves": p18["curves"]}
                    tier_aggs[tier["id"]]["cagr18"].append(pm["cagr_pct"])
                    tier_aggs[tier["id"]]["mdd18"].append(pm["max_dd_pct"])
                else:
                    tier_aggs[tier["id"]]["cagr18"].append(m["cagr_pct"])
                    tier_aggs[tier["id"]]["mdd18"].append(m["max_dd_pct"])
                tiers_res[tier["id"]] = sim
                tier_aggs[tier["id"]]["cagr"].append(m["cagr_pct"])
                tier_aggs[tier["id"]]["mdd"].append(m["max_dd_pct"])
                tier_aggs[tier["id"]]["sr"].append(m["sharpe"])
                tier_aggs[tier["id"]]["ruin"].append(m["mc_ruin_prob_pct"])
                tier_aggs[tier["id"]]["blow"].append(m["mc_dyn_blowup_pct"])
                tier_aggs[tier["id"]]["mult"].append(m["final_mult"])
            oos_label = "2020+" if (tf in ("D1", "W1") and bars[0]["date"][:10] < "2020-01-01") else "Last 40% OOS"
            parity_start_out = EXNESS_PARITY_START if has_p18 else bars[0]["date"][:10]

        code_sample, _ = generate_strategy_mql5(spec["id"], "balanced")
        code_apex, _ = generate_strategy_mql5(spec["id"], "apex70")
        tf_meta = TF_META.get(tf, TF_META["D1"])
        tf_counts[tf] = tf_counts.get(tf, 0) + 1
        strat_entry: dict[str, Any] = {
            "id": spec["id"],
            "origin": spec.get("origin", "internet_research"),
            "is_multi_asset": is_ma,
            "is_v2_discrete": is_v2,
            "name": spec["name"],
            "name_th": spec["name_th"],
            "symbol": spec["symbol"],
            "timeframe": tf,
            "tf_label_th": tf_meta["label_th"],
            "mt5_period": tf_meta["mt5_period"],
            "oos_label": oos_label,
            "style": spec["style"],
            "source_ref": spec["source_ref"],
            "allow_short": spec["allow_short"],
            "contract_note": CONTRACT_NOTES.get(spec["symbol"], ""),
            "spread_bps": SPREAD_BPS.get(spec["symbol"], 3.0),
            "summary_th": spec["summary_th"],
            "rules_th": spec["rules_th"],
            "strengths_th": spec["strengths_th"],
            "risks_th": spec["risks_th"],
            "infographic_steps": spec["infographic_steps"],
            "data_range": data_range,
            "bars": bar_count,
            "braces_ok": check_mql5_braces(code_sample) and check_mql5_braces(code_apex),
            "has_parity_2018": has_p18,
            "exness_parity_start": parity_start_out,
            "base_curves": base_curves,
            "tiers": tiers_res,
        }
        if has_p18:
            strat_entry["parity_base_curves"] = parity_base_curves
        strategies_out.append(strat_entry)

    # Rejected Myths (computed honestly on Balanced tier)
    rejected_out: list[dict[str, Any]] = []
    bal_tier = TIER_MAP["balanced"]
    for idx, myth in enumerate(REJECTED_MYTHS):
        if myth.get("is_v2_discrete_myth"):
            q9_spec = next(s for s in MT5_INTERNET_STRATEGIES if s["id"] == "v2_ma_quad_9y")
            wrapped = [_V2PrematureBEWrap(e, 0.8, 0.15) for e in _build_v2_engines(q9_spec, ohlc, mtf, extra)]
            sim = simulate_v2_discrete_tier(
                wrapped, V2_DISCRETE_TIERS["balanced"], start_date="2018-02-14",
                cost_mult=1.0, seed=700, include_curves=False, skip_mc=False,
            )
            m = sim["metrics"]
            rejected_out.append({
                "id": myth["id"],
                "name": myth["name"],
                "symbol": myth["symbol"],
                "timeframe": myth.get("timeframe", "MULTI"),
                "source_ref": myth["source_ref"],
                "reason_th": myth["reason_th"],
                "cagr_pct": m["cagr_pct"],
                "sharpe": m["sharpe"],
                "oos_sharpe": m["oos_22_sr"],
                "max_dd_pct": m["max_dd_pct"],
                "trades": m["trades"],
            })
            continue
        tf = myth.get("timeframe", "D1")
        bars = _resolve_bars(myth["symbol"], tf, ohlc, mtf, extra)
        if len(bars) < 200:
            continue
        raw_sig = generate_signal_series(myth["id"], bars)
        sim = simulate_strategy_tier(
            {**myth, "use_yz": False, "use_inertia": True, "sl_atr": 3.0},
            bars,
            bal_tier,
            raw_sig=raw_sig,
            seed=900 + idx,
            include_curves=False,
        )
        m = sim["metrics"]
        rejected_out.append({
            "id": myth["id"],
            "name": myth["name"],
            "symbol": myth["symbol"],
            "timeframe": tf,
            "source_ref": myth["source_ref"],
            "reason_th": myth["reason_th"],
            "cagr_pct": m["cagr_pct"],
            "sharpe": m["sharpe"],
            "oos_sharpe": m["oos_sharpe"],
            "max_dd_pct": m["max_dd_pct"],
            "trades": m["trades"],
        })

    tier_cards = []
    for t in DD_TIERS:
        ag = tier_aggs[t["id"]]
        avg = lambda xs: _safe_round(sum(xs) / len(xs), 2) if xs else 0.0
        max_r = max(ag["ruin"]) if ag["ruin"] else 0.0
        max_b = max(ag["blow"]) if ag["blow"] else 0.0
        tier_cards.append({
            **t,
            "avg_cagr_pct": avg(ag["cagr"]),
            "avg_max_dd_pct": avg(ag["mdd"]),
            "avg_cagr_2018_pct": avg(ag["cagr18"]),
            "avg_max_dd_2018_pct": avg(ag["mdd18"]),
            "avg_sharpe": avg(ag["sr"]),
            "avg_final_mult": avg(ag["mult"]),
            "max_ruin_prob_pct": _safe_round(max_r, 2),
            "max_dyn_blowup_pct": _safe_round(max_b, 2),
        })

    n_orig = sum(1 for s in strategies_out if s["origin"] == "alphavault_original")
    n_all_reg = sum(1 for s in strategies_out if s["origin"] == "all_regime_swarm")
    n_pyr = sum(1 for s in strategies_out if s["origin"] == "pyramid_turbo")
    n_dna = sum(1 for s in strategies_out if s["origin"] == "audit_dna_portfolio")
    n_macro = sum(1 for s in strategies_out if s["origin"] == "nonstock_macro_4p")
    n_omni = sum(1 for s in strategies_out if s["origin"] == "omni_swapfree_hyb")
    n_apex = sum(1 for s in strategies_out if s["origin"] == "apex_swapfree_dna")
    n_v2 = sum(1 for s in strategies_out if s["origin"] == "v2_discrete_apex")
    n_net = sum(1 for s in strategies_out if s["origin"] == "internet_research")
    report = {
        "as_of_date": as_of,
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "engine": "pure_stdlib_mt5_parity_open_sl_inertia_multi_asset_v2_discrete",
        "exness_parity_cutoff": EXNESS_PARITY_START,
        "total_tested": len(strategies_out) + len(rejected_out),
        "total_passed": len(strategies_out),
        "total_original": n_orig,
        "total_all_regime": n_all_reg,
        "total_pyramid": n_pyr,
        "total_audit_dna": n_dna,
        "total_nonstock_macro": n_macro,
        "total_omni_hyb": n_omni,
        "total_apex_dna": n_apex,
        "total_v2_discrete": n_v2,
        "total_internet": n_net,
        "total_rejected": len(rejected_out),
        "by_timeframe": tf_counts,
        "tiers": tier_cards,
        "strategies": strategies_out,
        "rejected": rejected_out,
    }

    if save_snapshot:
        SNAPSHOT_PATH.parent.mkdir(parents=True, exist_ok=True)
        raw = json.dumps(report, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
        SNAPSHOT_PATH.write_text(raw, encoding="utf-8")

    return report


def load_or_build_report(force: bool = False) -> dict[str, Any]:
    if not force and SNAPSHOT_PATH.exists():
        try:
            return json.loads(SNAPSHOT_PATH.read_text(encoding="utf-8"))
        except Exception:
            pass
    return build_mt5_internet_lab_report(save_snapshot=OHLC_CACHE_PATH.exists())


if __name__ == "__main__":
    rep = build_mt5_internet_lab_report(save_snapshot=True)
    snap_bytes = SNAPSHOT_PATH.stat().st_size
    print(f"SNAPSHOT_OK: {SNAPSHOT_PATH} ({snap_bytes / 1024:.1f} KB) | as_of={rep['as_of_date']} | TFs={rep['by_timeframe']}")
    print(
        f"PASSED={rep['total_passed']} "
        f"(INTERNET={rep['total_internet']}, ORIGINAL={rep['total_original']}, "
        f"ALL_REGIME={rep['total_all_regime']}, PYRAMID={rep['total_pyramid']}, "
        f"AUDIT_DNA={rep['total_audit_dna']}, NONSTOCK_MACRO={rep['total_nonstock_macro']}, "
        f"OMNI_HYB={rep['total_omni_hyb']}, APEX_DNA={rep['total_apex_dna']}, V2_DISC={rep['total_v2_discrete']}) | REJECTED={rep['total_rejected']}"
    )
    max_ruin_t14 = 0.0
    max_dyn_blow_all = 0.0
    min_eq_all = 999.0
    for s in rep["strategies"]:
        b = s["tiers"]["balanced"]["metrics"]
        h = s["tiers"]["hyper"]["metrics"]
        a = s["tiers"]["apex70"]["metrics"]
        for tid in ("fortress", "balanced", "growth", "turbo"):
            max_ruin_t14 = max(max_ruin_t14, s["tiers"][tid]["metrics"]["mc_ruin_prob_pct"])
        for tid in ("fortress", "balanced", "growth", "turbo", "hyper", "apex70"):
            tm = s["tiers"][tid]["metrics"]
            max_dyn_blow_all = max(max_dyn_blow_all, tm["mc_dyn_blowup_pct"])
            min_eq_all = min(min_eq_all, tm["min_equity_mult"])
        for tid in ("balanced", "apex70"):
            code, fn = generate_strategy_mql5(s["id"], tid)
            assert check_mql5_braces(code), f"Brace mismatch in {fn}"
            if s.get("is_v2_discrete"):
                for kw in (
                    '#property version   "2.00"', "OrderCalcProfit", "OrderCalcMargin", "MathFloor",
                    "OnInit", "OnTick", "OnDeinit", "OnTradeTransaction", "ResolveBrokerSymbol",
                    "ModifySLMonotonic", "ManageOpenTickets_V2", "OpenDiscreteTicket_V2", "IsFreeRollPos",
                    "CalcATR_Sym", "CalcRSI_Sym", "CalcADX_Sym", "g_activeWtSum", "g_slvMaxBps", "MagicFor",
                ):
                    assert kw in code, f"Missing {kw} in {fn}"
                for banned in ("PartialClose", "PositionClosePartial", "OpenSplitPosition", "InpRebalInertia", "_CME", "adxProxy", "BNBUSD", "XAUAUD", "UKOIL"):
                    assert banned not in code, f"Banned token {banned} leaked into {fn}"
                set_txt, set_fn = generate_strategy_set(s["id"], tid)
                for banned in ("_CME", "BNBUSD", "XAUAUD", "UKOIL", "InpRebalInertia"):
                    assert banned not in set_txt, f"Banned token {banned} leaked into {set_fn}"
            elif s.get("is_multi_asset"):
                for kw in (
                    "OrderCalcProfit", "OrderCalcMargin", "MathFloor", "IsNewBar_Sym", "OnInit", "OnTick", "OnDeinit",
                    "ResolveBrokerSymbol", "GetSleeveSignal", "CalcSafeLots_Sym", "OpenSplitPosition_Sym",
                    "PartialCloseOwnPositions_Sym", "CloseOwnPositions_Sym", "InpHMRMaxLeverage", "InpMaxTradeRiskPct",
                ):
                    assert kw in code, f"Missing {kw} in {fn}"
                assert "USDJPY_CME" not in code, f"USDJPY_CME leaked into {fn}"
                assert "_CME" not in code, f"_CME symbol leaked into {fn}"
                assert "adxProxy" not in code, f"adxProxy leaked into {fn}"
                _, set_fn = generate_strategy_set(s["id"], tid)
                set_txt, _ = generate_strategy_set(s["id"], tid)
                assert "USDJPY_CME" not in set_txt, f"USDJPY_CME leaked into {set_fn}"
                assert "_CME" not in set_txt, f"_CME symbol leaked into {set_fn}"
                if s["origin"] == "nonstock_macro_4p":
                    assert 'InpSleeveSymbol_0 = "USDJPY"' in code, f"Missing USDJPY live symbol in {fn}"
                    assert "en_ukoil_brk_d1" in code and "fx_usdjpy_rate_d1" in code, f"Missing FX/Energy signal in {fn}"
                if s["origin"] == "omni_swapfree_hyb":
                    assert "g_slvWt" in code and "omni_btc_hybrid_d1" in code and "omni_ustec_hybrid_d1" in code, f"Missing Omni multi-engine code in {fn}"
                    assert "g_useCustomWt = true" in code, f"Custom risk_wt not enabled in {fn}"
                if s["origin"] == "apex_swapfree_dna":
                    assert "g_slvWt" in code and "g_useCustomWt = true" in code, f"Missing Apex-DNA custom risk_wt in {fn}"
                    assert "g_stDirArr" in code and "g_stCd2" in code, f"Missing Apex-DNA state arrays in {fn}"
            else:
                for kw in (
                    "OrderCalcProfit", "OrderCalcMargin", "MathFloor", "IsNewBar", "OnInit", "OnTick", "OnDeinit",
                    "CalcLowestLow", "InpUseFastCrashVol", "InpTimeframe", "AV_BARS_PER_YEAR", "g_atrHandle48",
                    "PartialCloseOwnPositions", "PositionClosePartial", "InpMaxTradeRiskPct",
                    "InpHMRMaxLeverage", "OpenSplitPosition", s["mt5_period"],
                ):
                    assert kw in code, f"Missing {kw} in {fn}"
                assert "USDJPY_CME" not in code, f"USDJPY_CME leaked into {fn}"
                assert "_CME" not in code, f"_CME symbol leaked into {fn}"
                assert "adxProxy" not in code, f"adxProxy leaked into {fn}"
                _, set_fn = generate_strategy_set(s["id"], tid)
                set_txt, _ = generate_strategy_set(s["id"], tid)
                assert "USDJPY_CME" not in set_txt, f"USDJPY_CME leaked into {set_fn}"
                assert "_CME" not in set_txt, f"_CME symbol leaked into {set_fn}"
                if s["timeframe"] != "D1":
                    assert "PERIOD_D1" not in code, f"Hardcoded PERIOD_D1 leaked into {fn}"
                if s["id"] in ("av_hma_squeeze_ls", "mtf_btc_h4_hull_ls", "mtf_btc_w1_hull_ls", "ar_allregime_btc_meta_h4", "pyr_housemoney_allregime_btc_h4", "omni_btc_hybrid_d1", "omni_eth_hybrid_d1", "apex_eth_h4_quad", "apex_bnb_d1_ens"):
                    assert "CalcWMA" in code and "CalcHMA" in code, f"Missing HMA helpers in {fn}"
                if s["id"] == "av_gold_super_ls":
                    assert "CalcSuperTrendDir" in code, f"Missing SuperTrend helper in {fn}"
                if s["id"] in ("ar_session_raid_xau_h1", "pyr_session_compound_xau_h1"):
                    assert "IsUK_DST" in code and "IsUS_DST" in code, f"Missing DST helpers in {fn}"
                if s["symbol"] == "USTEC":
                    assert "InpHMRMaxLeverage   = 100.0" in code, f"USTEC HMR cap must be 100.0 in {fn}"
                if s["symbol"] in ("ETHUSD", "BNBUSD", "SOLUSD"):
                    assert "InpHMRMaxLeverage   = 50.0" in code, f"{s['symbol']} HMR cap must be 50.0 in {fn}"
                if s["symbol"] == "NVDA":
                    assert "InpHMRMaxLeverage   = 20.0" in code, f"NVDA HMR cap must be 20.0 in {fn}"
        tag = (
            "V2-DISC" if s["origin"] == "v2_discrete_apex"
            else ("APEX-DNA" if s["origin"] == "apex_swapfree_dna"
            else ("OMNI" if s["origin"] == "omni_swapfree_hyb"
            else ("FX-EN" if s["origin"] == "nonstock_macro_4p"
            else ("DNA-MA" if s["origin"] == "audit_dna_portfolio"
            else ("PYR-T" if s["origin"] == "pyramid_turbo"
            else ("AR-SW" if s["origin"] == "all_regime_swarm"
            else ("ORIG" if s["origin"] == "alphavault_original" else "INET")))))))
        )
        p18_info = ""
        if s.get("has_parity_2018") and "parity_2018" in s["tiers"]["apex70"]:
            pm = s["tiers"]["apex70"]["parity_2018"]["metrics"]
            p18_info = f" | 2018+:${pm['final_mult']*1000:,.0f}({pm['final_mult']:.1f}x) C={pm['cagr_pct']:.1f}% DD={pm['max_dd_pct']:.1f}% SL={pm['sl_hits']}"
        syn_info = ""
        if "diversification_ratio" in b:
            syn_info = f" | Div={b['diversification_ratio']:.2f}x Corr={b['avg_pairwise_corr']:+.2f} R2={b['equity_r2']:.3f} Yr+={b['positive_years_str']}"
        print(
            f"  [{tag}] {s['id']:26s} {s['symbol']:6s} {s['timeframe']:5s} | "
            f"B:{b['cagr_pct']:5.1f}%/{b['max_dd_pct']:5.1f}% SR={b['sharpe']:.2f}/OOS={b['oos_sharpe']:.2f} 2xC={b['double_cost_sharpe']:.2f} | "
            f"H5:{h['cagr_pct']:5.1f}%/{h['max_dd_pct']:5.1f}% | "
            f"A70:{a['cagr_pct']:6.1f}% {a['final_mult']:9.1f}x DD={a['max_dd_pct']:5.1f}% MinEq={a['min_equity_mult']:.2f} Blow={a['mc_dyn_blowup_pct']:.2f}% SL={a['sl_hits']:3d} | "
            f"braces={s['braces_ok']}{syn_info}{p18_info}"
        )
    print(f"MAX_STATIC_RUIN_T14={max_ruin_t14:.2f}% | MAX_DYN_BLOWUP_ALL_{rep['total_passed']*6}={max_dyn_blow_all:.2f}% | MIN_EQ_ALL={min_eq_all:.2f}x")
    print("REJECTED MYTHS:")
    for r in rep["rejected"]:
        print(f"  {r['id']:24s} {r['symbol']:6s} {r['timeframe']:5s} CAGR={r['cagr_pct']:5.1f}% SR={r['sharpe']:5.2f} OOS={r['oos_sharpe']:5.2f} MDD={r['max_dd_pct']:6.1f}% tr={r['trades']}")
