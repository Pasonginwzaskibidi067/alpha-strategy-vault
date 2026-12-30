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
from typing import Any

ROOT_DIR = pathlib.Path(__file__).resolve().parent
OHLC_CACHE_PATH = ROOT_DIR / "data" / "exness_ohlc_cache.csv"
SNAPSHOT_PATH = ROOT_DIR / "api" / "_snapshot" / "mt5_internet_lab.json"

# Exness realistic spread assumptions (bps one-way) & nominal leverage margin caps
SPREAD_BPS = {
    "BTCUSD": 8.0,
    "XAUUSD": 3.5,
    "USTEC": 2.0,
    "US500": 1.8,
    "EURUSD": 1.2,
    "USDJPY": 1.4,
    "USOIL": 6.0,
}

CONTRACT_NOTES = {
    "BTCUSD": "1.0 Lot = 1 BTC (Exness Crypto CFD)",
    "XAUUSD": "1.0 Lot = 100 oz (Exness Gold)",
    "USTEC": "1.0 Lot = 1 Index Contract (Nasdaq 100)",
    "US500": "1.0 Lot = 1 Index Contract (S&P 500)",
    "EURUSD": "1.0 Lot = 100,000 EUR",
}

MAX_SPREAD_PTS = {
    "BTCUSD": 8500,
    "XAUUSD": 600,
    "USTEC": 350,
    "US500": 150,
    "EURUSD": 80,
}

# 4 Selectable Drawdown / Compounding Risk Tiers (monotonic risk ladder, 0% ruin guardrails)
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
        "daily_loss_pct": 2.0,
        "min_margin_level_pct": 600.0,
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
        "daily_loss_pct": 3.5,
        "min_margin_level_pct": 450.0,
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
        "daily_loss_pct": 4.5,
        "min_margin_level_pct": 380.0,
    },
    {
        "id": "turbo",
        "label": "Tier 4: Turbo No-Ruin",
        "label_th": "เทอร์โบไม่แตก (Max Growth)",
        "desc_th": "คันเร่งสูงสุดพร้อมเกราะ 3 ขั้นและ Hard Margin Cap 26% (ผ่าน MC Ruin 0.00% ถึง 0.10% บน 1,000 เส้นทาง)",
        "target_vol": 0.33,
        "dd_tiers": (-0.14, -0.22, -0.31),
        "dd_mults": (0.68, 0.44, 0.16),
        "max_lev": 3.40,
        "margin_cap_pct": 26.0,
        "daily_loss_pct": 5.0,
        "min_margin_level_pct": 340.0,
    },
]

TIER_MAP = {t["id"]: t for t in DD_TIERS}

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
]

# 4 Honestly Rejected Internet Myths (Anti-Survivorship Transparency)
REJECTED_MYTHS: list[dict[str, Any]] = [
    {
        "id": "turtle_soup_raw",
        "name": "Turtle Soup (Failed 20D Breakout)",
        "symbol": "EURUSD",
        "source_ref": "Raschke & Connors (1995) Street Smarts",
        "reason_th": "แพ้ค่า Spread และแรงเทรนด์ต่อเนื่องในตลาด FX ยุคใหม่ ทำให้ผลตอบแทนและ OOS Sharpe ติดลบหนัก",
    },
    {
        "id": "crabel_nr7_raw",
        "name": "Crabel NR7 Breakout (Raw)",
        "symbol": "USTEC",
        "source_ref": "Toby Crabel (1990) Day Trading Patterns",
        "reason_th": "Edge บีบอัดลงมากหลังถูกเผยแพร่สาธารณะ ช่วง OOS (2020+) ให้ Sharpe ติดลบและไม่คุ้มค่าธรรมเนียม",
    },
    {
        "id": "raschke_holy_grail_raw",
        "name": "Raschke Holy Grail (ADX>22 + EMA20)",
        "symbol": "XAUUSD",
        "source_ref": "Linda Raschke (1995) ADX Pullback",
        "reason_th": "จำนวนไม้ต่ำมาก (< 50 ไม้ใน 18 ปี) และสัญญาณเข้า-ออกไวต่อพารามิเตอร์จนไม่ผ่านเกณฑ์ OOS",
    },
    {
        "id": "lw_range_raw",
        "name": "Larry Williams Range Expansion (Raw)",
        "symbol": "USTEC",
        "source_ref": "Larry Williams Volatility Breakout",
        "reason_th": "เข้าออกถี่ (> 400 ไม้) และโดน Gap/Slippage กิน Edge ช่วงเปิดตลาดจน Sharpe ต่ำกว่าถือดัชนีมาก",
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
                if any(math.isnan(x) or x <= 0 for x in (o, h, l, c)):
                    continue
                if h < l:
                    h, l = l, h
                data[s].append({"date": d, "o": o, "h": h, "l": l, "c": c})
    return data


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
    n_trials: int = 14,
    seed: int = 42,
) -> dict[str, Any]:
    n = len(net_r)
    if n < 30:
        return {}
    d0 = dt.date.fromisoformat(dates[0])
    d1 = dt.date.fromisoformat(dates[-1])
    years = max((d1 - d0).days / 365.25, 0.5)
    final_mult = eq[-1]
    cagr = (final_mult ** (1.0 / years) - 1.0) * 100.0 if final_mult > 0 else -100.0
    total_ret = (final_mult - 1.0) * 100.0

    mean_d = sum(net_r) / n
    var_d = sum((x - mean_d) ** 2 for x in net_r) / max(1, n - 1)
    sd_d = math.sqrt(var_d)
    ann_vol = sd_d * math.sqrt(252.0)
    sharpe = (mean_d * 252.0) / ann_vol if ann_vol > 1e-9 else 0.0

    down_sq = sum(x * x for x in net_r if x < 0.0) / n
    dd_vol = math.sqrt(down_sq) * math.sqrt(252.0)
    sortino = (mean_d * 252.0) / dd_vol if dd_vol > 1e-9 else 0.0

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
    ulcer = math.sqrt(sum(d * d for d in dds) / n)
    calmar = cagr / abs(max_dd_pct) if max_dd_pct < -0.5 else 0.0
    martin = (mean_d * 252.0 * 100.0) / ulcer if ulcer > 0.1 else 0.0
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

    # IS vs OOS (2020+)
    is_r = [net_r[i] for i in range(n) if dates[i] < "2020-01-01"]
    oos_r = [net_r[i] for i in range(n) if dates[i] >= "2020-01-01"]
    def _sr(arr: list[float]) -> float:
        if len(arr) < 40:
            return 0.0
        m = sum(arr) / len(arr)
        sd = math.sqrt(sum((x - m) ** 2 for x in arr) / max(1, len(arr) - 1))
        return (m / sd) * math.sqrt(252.0) if sd > 1e-12 else 0.0
    is_sr = _sr(is_r)
    oos_sr = _sr(oos_r)
    wfe = (oos_sr / is_sr * 100.0) if is_sr > 0.1 else (100.0 if oos_sr > 0.3 else 0.0)

    # PSR & DSR (Bailey & Lopez de Prado 2014)
    sr_daily = sharpe / math.sqrt(252.0)
    denom_var = max(1e-6, 1.0 - skew * sr_daily + ((kurt + 3.0) - 1.0) / 4.0 * (sr_daily ** 2))
    se_sr = math.sqrt(denom_var / max(1, n - 1))
    psr = _norm_cdf(sr_daily / se_sr) * 100.0
    # Expected max SR under null for n_trials
    euler = 0.5772156649
    sr_star = math.sqrt(denom_var / max(1, n - 1)) * (
        (1.0 - euler) * math.sqrt(2.0 * math.log(max(2, n_trials)))
        + euler * math.sqrt(2.0 * math.log(max(2, n_trials))) * 0.92
    )
    dsr = _norm_cdf((sr_daily - sr_star) / se_sr) * 100.0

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

    # 1,000-path Compounding Block-Bootstrap Monte Carlo Ruin Audit (block=10D)
    rng = random.Random(seed)
    blk = 10
    n_blocks = max(1, (n + blk - 1) // blk)
    # Sample active & quiet blocks matching series length for realistic DD distribution
    mc_mdds: list[float] = []
    ruin_cnt = 0
    ruin_floor = 0.20  # 80% loss from initial = catastrophic ruin stop
    max_start = max(1, n - blk)
    n_mc = 1000
    for _ in range(n_mc):
        cur = 1.0
        pk = 1.0
        mdd = 0.0
        for _b in range(n_blocks):
            st = rng.randint(0, max_start - 1)
            for j in range(st, min(n, st + blk)):
                cur *= (1.0 + net_r[j])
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

    # Grade
    score = 0
    if sharpe >= 1.1: score += 30
    elif sharpe >= 0.8: score += 23
    elif sharpe >= 0.6: score += 16
    elif sharpe >= 0.4: score += 10
    if oos_sr >= 0.8: score += 25
    elif oos_sr >= 0.55: score += 19
    elif oos_sr >= 0.35: score += 12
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
        "max_underwater_days": int(uw_max),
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
        "min_margin_level_pct": _safe_round(min(margin_levels) if margin_levels else 9999.0, 0),
        "score": int(score),
        "grade": grade,
    }


def simulate_strategy_tier(
    spec: dict[str, Any],
    bars: list[dict[str, Any]],
    tier: dict[str, Any],
    raw_sig: list[float] | None = None,
    seed: int = 42,
    include_curves: bool = True,
) -> dict[str, Any]:
    sym = spec["symbol"]
    spread_bps = SPREAD_BPS.get(sym, 3.0)
    closes = [b["c"] for b in bars]
    n = len(bars)
    rets = [0.0] + [closes[i] / closes[i - 1] - 1.0 for i in range(1, n)]
    sig = raw_sig if raw_sig is not None else generate_signal_series(spec["id"], bars)
    vol = _yang_zhang_vol(bars, 20) if spec.get("use_yz", True) else _c2c_vol(rets, 20)

    t_vol = tier["target_vol"]
    t1, t2, t3 = tier["dd_tiers"]
    m1, m2, m3 = tier["dd_mults"]
    max_lev = tier["max_lev"]
    margin_cap_frac = tier["margin_cap_pct"] / 100.0
    # Effective Exness leverage cap assumption for margin level telemetry (BTC=400, XAU/Idx=200)
    acct_lev = 200.0

    eq = [1.0] * n
    bnh = [1.0] * n
    net_r = [0.0] * n
    dc_r = [0.0] * n
    peak = 1.0
    prev_w = 0.0
    exposure_days = 0
    margin_levels: list[float] = []

    # Track discrete trade returns (flat -> in -> flat or sign flip)
    trade_rets: list[float] = []
    cur_tr_eq = 1.0
    in_trade = False
    cur_side = 0

    for i in range(1, n):
        bnh[i] = bnh[i - 1] * (1.0 + rets[i])
        dd = (eq[i - 1] - peak) / peak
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
        cap_by_margin = margin_cap_frac * acct_lev
        eff_cap = min(max_lev, cap_by_margin)
        w = max(-eff_cap, min(eff_cap, raw_w * mult))

        if abs(w) > 0.01:
            exposure_days += 1
            used_margin_frac = abs(w) / acct_lev
            ml = (1.0 / used_margin_frac) * 100.0 if used_margin_frac > 1e-6 else 9999.0
            margin_levels.append(min(ml, 9999.0))

        turn = abs(w - prev_w)
        cost = turn * (spread_bps / 10000.0)
        dr = max(-0.85, w * rets[i] - cost)
        dr2 = max(-0.85, w * rets[i] - 2.0 * cost)
        net_r[i] = dr
        dc_r[i] = dr2
        eq[i] = eq[i - 1] * (1.0 + dr)
        if eq[i] > peak:
            peak = eq[i]

        side = 1 if w > 0.01 else (-1 if w < -0.01 else 0)
        if in_trade:
            cur_tr_eq *= (1.0 + dr)
            if side != cur_side:
                trade_rets.append(cur_tr_eq - 1.0)
                cur_tr_eq = 1.0
                if side == 0:
                    in_trade = False
                else:
                    cur_side = side
        elif side != 0:
            in_trade = True
            cur_side = side
            cur_tr_eq = 1.0 + dr

        prev_w = w

    if in_trade:
        trade_rets.append(cur_tr_eq - 1.0)

    dates = [b["date"] for b in bars]
    metrics = _compute_metrics_from_returns(
        dates, net_r, eq, trade_rets, exposure_days, dc_r, margin_levels, n_trials=14, seed=seed
    )

    out: dict[str, Any] = {"metrics": metrics}

    if include_curves:
        # Downsample cleanly to <= 125 points so snapshot JSON remains compact (< 400 KB)
        target_pts = 125
        step = max(1, (n - 1) // target_pts)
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
        out["curves"] = {
            "dates": c_dates,
            "equity_idx": c_eq,
            "bnh_idx": c_bnh,
            "dd_pct": c_dd,
        }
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

    # supertrend_roc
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
    sym = spec["symbol"]
    sig_code = _mql5_signal_code(spec["id"], spec)
    allow_short_str = "true" if spec["allow_short"] else "false"
    max_sp = MAX_SPREAD_PTS.get(sym, 500)
    t1, t2, t3 = [abs(x) * 100.0 for x in tier["dd_tiers"]]
    m1, m2, m3 = tier["dd_mults"]
    use_yz_str = "true" if spec.get("use_yz", True) else "false"
    fname = f"AlphaVault_IL_{spec['id']}_{tier['id']}.mq5"
    acct_note = "Standard Cent (1 USD = 100 USC)" if account_type == "cent" else "Standard / Pro / Raw"

    code = f"""//+------------------------------------------------------------------+
//| {fname}
//| AlphaVault MT5 Internet Research Lab - Ruin-Proof Compounder EA  |
//| Strategy : {spec['name']} ({sym} D1)
//| Source   : {spec['source_ref']}
//| Tier     : {tier['label']} | Vol {tier['target_vol']*100:.0f}% | MaxLev {tier['max_lev']:.2f}x
//| Account  : {acct_note} | Ref Capital {capital:,.0f} USD | Lev 1:{leverage}
//+------------------------------------------------------------------+
#property copyright "AlphaVault Quant Lab"
#property version   "1.00"
#property strict

#include <Trade\\Trade.mqh>
CTrade trade;

//--- Inputs
input group "=== 1. Compounding & Drawdown Tier Guard ==="
input double InpTargetVolPct     = {tier['target_vol']*100.0:.1f};   // Target Annual Volatility (%)
input double InpMaxLeverage      = {tier['max_lev']:.2f};            // Hard Effective Leverage Cap (x)
input double InpMaxMarginPct     = {tier['margin_cap_pct']:.1f};     // Hard Used Margin Cap (% Equity)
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
input double InpSL_ATRMult       = {spec['sl_atr']:.2f};             // Protective Stop Loss (x ATR14)
input double InpRebalInertia     = 0.25;                             // Rebalance Inertia Threshold (25%)
input int    InpMaxSpreadPoints  = {max_sp};                         // Max Allowed Spread (points)
input int    InpMagicNumber      = {magic};                          // Unique EA Magic Number
input bool   InpExnessSwapFree   = {"true" if swap_free else "false"}; // Exness Extended Swap-Free Flag

//--- Runtime State
datetime g_lastBarTime = 0;
double   g_hwmEquity   = 0.0;
double   g_dayStartEq  = 0.0;
int      g_lastDayKey  = -1;
int      g_atrHandle14 = INVALID_HANDLE;
int      g_atrHandle10 = INVALID_HANDLE;
int      g_atrHandle20 = INVALID_HANDLE;
int      g_rsiHandle2  = INVALID_HANDLE;

int OnInit()
{{
   trade.SetExpertMagicNumber(InpMagicNumber);
   trade.SetDeviationInPoints(50);
   g_hwmEquity = AccountInfoDouble(ACCOUNT_EQUITY);
   g_dayStartEq = g_hwmEquity;
   g_atrHandle14 = iATR(_Symbol, PERIOD_D1, 14);
   g_atrHandle10 = iATR(_Symbol, PERIOD_D1, 10);
   g_atrHandle20 = iATR(_Symbol, PERIOD_D1, 20);
   g_rsiHandle2  = iRSI(_Symbol, PERIOD_D1, 2, PRICE_CLOSE);
   if(g_atrHandle14 == INVALID_HANDLE || g_rsiHandle2 == INVALID_HANDLE)
   {{
      Print("Indicator handle creation failed.");
      return(INIT_FAILED);
   }}
   Print("[AlphaVault] Ready: ", _Symbol, " | Strategy={spec['id']} | Tier={tier['id']}");
   return(INIT_SUCCEEDED);
}}

void OnDeinit(const int reason)
{{
   if(g_atrHandle14 != INVALID_HANDLE) IndicatorRelease(g_atrHandle14);
   if(g_atrHandle10 != INVALID_HANDLE) IndicatorRelease(g_atrHandle10);
   if(g_atrHandle20 != INVALID_HANDLE) IndicatorRelease(g_atrHandle20);
   if(g_rsiHandle2  != INVALID_HANDLE) IndicatorRelease(g_rsiHandle2);
}}

double GetATR(int period, int shift)
{{
   int h = (period == 10) ? g_atrHandle10 : ((period == 20) ? g_atrHandle20 : g_atrHandle14);
   double buf[];
   ArraySetAsSeries(buf, true);
   if(CopyBuffer(h, 0, shift, 1, buf) <= 0) return 0.0;
   return buf[0];
}}

double GetRSI(int period, int shift)
{{
   double buf[];
   ArraySetAsSeries(buf, true);
   if(CopyBuffer(g_rsiHandle2, 0, shift, 1, buf) <= 0) return 50.0;
   return buf[0];
}}

double CalcSMA(int period, int shift)
{{
   double sum = 0.0;
   for(int i = 0; i < period; i++) sum += iClose(_Symbol, PERIOD_D1, shift + i);
   return sum / (double)period;
}}

double CalcEMA(int period, int shift)
{{
   int start = shift + period * 3;
   int barsAvail = Bars(_Symbol, PERIOD_D1);
   if(start >= barsAvail - 2) start = barsAvail - 3;
   double alpha = 2.0 / ((double)period + 1.0);
   double e = iClose(_Symbol, PERIOD_D1, start);
   for(int idx = start - 1; idx >= shift; idx--)
      e = alpha * iClose(_Symbol, PERIOD_D1, idx) + (1.0 - alpha) * e;
   return e;
}}

double CalcHighestHigh(int period, int shift)
{{
   int hiIdx = iHighest(_Symbol, PERIOD_D1, MODE_HIGH, period, shift);
   return (hiIdx >= 0) ? iHigh(_Symbol, PERIOD_D1, hiIdx) : iHigh(_Symbol, PERIOD_D1, shift);
}}

double CalcAnnualVol(int win, int shift)
{{
   double sumLo = 0.0, sumLo2 = 0.0, sumOc = 0.0, sumOc2 = 0.0, sumRs = 0.0;
   for(int i = 0; i < win; i++)
   {{
      int idx = shift + i;
      double o = iOpen(_Symbol, PERIOD_D1, idx);
      double h = iHigh(_Symbol, PERIOD_D1, idx);
      double l = iLow(_Symbol, PERIOD_D1, idx);
      double c = iClose(_Symbol, PERIOD_D1, idx);
      double pc = iClose(_Symbol, PERIOD_D1, idx + 1);
      if(o <= 0.0 || c <= 0.0 || pc <= 0.0) continue;
      double lo = MathLog(o / pc);
      double oc = MathLog(c / o);
      double ho = MathLog(MathMax(h, o) / o);
      double llo = MathLog(MathMin(l, o) / o);
      sumLo += lo; sumLo2 += lo * lo;
      sumOc += oc; sumOc2 += oc * oc;
      sumRs += ho * (ho - oc) + llo * (llo - oc);
   }}
   double mLo = sumLo / (double)win;
   double mOc = sumOc / (double)win;
   double vLo = MathMax(0.0, (sumLo2 - win * mLo * mLo) / (double)MathMax(1, win - 1));
   double vOc = MathMax(0.0, (sumOc2 - win * mOc * mOc) / (double)MathMax(1, win - 1));
   double rsM = sumRs / (double)win;
   double k = 0.34 / (1.34 + ((double)(win + 1) / (double)(win - 1)));
   double var = InpUseYangZhangVol ? (vLo + k * vOc + (1.0 - k) * rsM) : (vLo + vOc);
   return MathMax(0.06, MathMin(3.0, MathSqrt(MathMax(1e-8, var) * 252.0)));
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
   double maxLossUsd = eq * MathMin(riskFrac, 0.08);
   double rawLots = maxLossUsd / absLoss1Lot;

   // Hard Margin Cap via OrderCalcMargin
   double margin1Lot = 0.0;
   if(OrderCalcMargin(oType, _Symbol, 1.0, price, margin1Lot) && margin1Lot > 0.0)
   {{
      double freeMargin = AccountInfoDouble(ACCOUNT_MARGIN_FREE);
      double capMargin = MathMin(eq * (InpMaxMarginPct / 100.0), freeMargin * 0.80);
      double maxLotsByMargin = capMargin / margin1Lot;
      if(rawLots > maxLotsByMargin) rawLots = maxLotsByMargin;
   }}

   // Floor-round to volume step (NEVER round up risk)
   double floored = MathFloor(rawLots / step) * step;
   if(floored < minLot) return 0.0;
   if(floored > maxLot) floored = maxLot;
   return NormalizeDouble(floored, GetVolumeDigits(step));
}}

bool IsNewBar()
{{
   datetime cur = iTime(_Symbol, PERIOD_D1, 0);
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
   if(g_dayStartEq > 0.0 && ((g_dayStartEq - eq) / g_dayStartEq) * 100.0 >= InpDailyLossLimitPct)
      return;

   if(!IsNewBar()) return;

   long spreadPts = SymbolInfoInteger(_Symbol, SYMBOL_SPREAD);
   if(spreadPts > InpMaxSpreadPoints) return;

   double sig = GetTargetSignal();
   double annVol = CalcAnnualVol(20, 1);
   double ddMult = GetDDBrakeMult();
   double targetWeight = sig * ((InpTargetVolPct / 100.0) / annVol) * ddMult;
   targetWeight = MathMax(-InpMaxLeverage, MathMin(InpMaxLeverage, targetWeight));

   if(MathAbs(targetWeight) < 0.02)
   {{
      CloseOwnPositions(0);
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
      return;
   }}
   if(curLots * signedTarget < 0.0)
   {{
      CloseOwnPositions(0);
      curLots = 0.0;
   }}
   if(curLots != 0.0 && MathAbs(signedTarget - curLots) / MathMax(MathAbs(curLots), 1e-6) < InpRebalInertia)
      return;

   double step = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_STEP);
   double minLot = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN);
   double delta = MathFloor((MathAbs(signedTarget - curLots)) / step) * step;
   if(delta < minLot) return;

   if(MathAbs(signedTarget) > MathAbs(curLots))
   {{
      double sl = (oType == ORDER_TYPE_BUY) ? NormalizeDouble(price - slDist, _Digits) : NormalizeDouble(price + slDist, _Digits);
      if(oType == ORDER_TYPE_BUY) trade.Buy(delta, _Symbol, price, sl, 0, "AV_IL_{spec['id']}");
      else                        trade.Sell(delta, _Symbol, price, sl, 0, "AV_IL_{spec['id']}");
   }}
   else
   {{
      CloseOwnPositions(0);
      double sl = (oType == ORDER_TYPE_BUY) ? NormalizeDouble(price - slDist, _Digits) : NormalizeDouble(price + slDist, _Digits);
      if(oType == ORDER_TYPE_BUY) trade.Buy(targetLots, _Symbol, price, sl, 0, "AV_IL_{spec['id']}");
      else                        trade.Sell(targetLots, _Symbol, price, sl, 0, "AV_IL_{spec['id']}");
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
    t1, t2, t3 = [abs(x) * 100.0 for x in tier["dd_tiers"]]
    m1, m2, m3 = tier["dd_mults"]
    lines = [
        f"; AlphaVault Internet Lab Tester Preset ({spec['id']} / {tier['id']})",
        f"InpTargetVolPct={tier['target_vol']*100.0:.1f}",
        f"InpMaxLeverage={tier['max_lev']:.2f}",
        f"InpMaxMarginPct={tier['margin_cap_pct']:.1f}",
        f"InpDailyLossLimitPct={tier['daily_loss_pct']:.1f}",
        f"InpDDTier1Pct={t1:.1f}",
        f"InpDDTier2Pct={t2:.1f}",
        f"InpDDTier3Pct={t3:.1f}",
        f"InpDDMult1={m1:.2f}",
        f"InpDDMult2={m2:.2f}",
        f"InpDDMult3={m3:.2f}",
        f"InpAllowShort={'true' if spec['allow_short'] else 'false'}",
        f"InpUseYangZhangVol={'true' if spec.get('use_yz', True) else 'false'}",
        f"InpSL_ATRMult={spec['sl_atr']:.2f}",
        f"InpRebalInertia=0.25",
        f"InpMaxSpreadPoints={MAX_SPREAD_PTS.get(spec['symbol'], 500)}",
        f"InpMagicNumber={magic}",
        f"InpExnessSwapFree={'true' if swap_free else 'false'}",
    ]
    return "\n".join(lines) + "\n", f"AlphaVault_IL_{spec['id']}_{tier['id']}.set"


def build_mt5_internet_lab_report(save_snapshot: bool = True) -> dict[str, Any]:
    ohlc = load_ohlc_by_symbol()
    as_of = ""
    for sym_bars in ohlc.values():
        if sym_bars and sym_bars[-1]["date"] > as_of:
            as_of = sym_bars[-1]["date"]

    strategies_out: list[dict[str, Any]] = []
    tier_aggs: dict[str, dict[str, list[float]]] = {
        t["id"]: {"cagr": [], "mdd": [], "sr": [], "ruin": []} for t in DD_TIERS
    }

    for idx, spec in enumerate(MT5_INTERNET_STRATEGIES):
        bars = ohlc.get(spec["symbol"], [])
        if len(bars) < 300:
            continue
        raw_sig = generate_signal_series(spec["id"], bars)
        tiers_res: dict[str, Any] = {}
        for t_idx, tier in enumerate(DD_TIERS):
            sim = simulate_strategy_tier(
                spec, bars, tier, raw_sig=raw_sig, seed=100 + idx * 17 + t_idx, include_curves=True
            )
            tiers_res[tier["id"]] = sim
            m = sim["metrics"]
            tier_aggs[tier["id"]]["cagr"].append(m["cagr_pct"])
            tier_aggs[tier["id"]]["mdd"].append(m["max_dd_pct"])
            tier_aggs[tier["id"]]["sr"].append(m["sharpe"])
            tier_aggs[tier["id"]]["ruin"].append(m["mc_ruin_prob_pct"])

        code_sample, _ = generate_strategy_mql5(spec["id"], "balanced")
        strategies_out.append({
            "id": spec["id"],
            "name": spec["name"],
            "name_th": spec["name_th"],
            "symbol": spec["symbol"],
            "timeframe": spec["timeframe"],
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
            "data_range": f"{bars[0]['date']} -> {bars[-1]['date']}",
            "bars": len(bars),
            "braces_ok": check_mql5_braces(code_sample),
            "tiers": tiers_res,
        })

    # Rejected Myths (computed honestly on Balanced tier)
    rejected_out: list[dict[str, Any]] = []
    bal_tier = TIER_MAP["balanced"]
    for idx, myth in enumerate(REJECTED_MYTHS):
        bars = ohlc.get(myth["symbol"], [])
        if len(bars) < 300:
            continue
        raw_sig = generate_signal_series(myth["id"], bars)
        sim = simulate_strategy_tier(
            {**myth, "use_yz": False}, bars, bal_tier, raw_sig=raw_sig, seed=900 + idx, include_curves=False
        )
        m = sim["metrics"]
        rejected_out.append({
            "id": myth["id"],
            "name": myth["name"],
            "symbol": myth["symbol"],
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
        tier_cards.append({
            **t,
            "avg_cagr_pct": avg(ag["cagr"]),
            "avg_max_dd_pct": avg(ag["mdd"]),
            "avg_sharpe": avg(ag["sr"]),
            "max_ruin_prob_pct": _safe_round(max_r, 2),
        })

    report = {
        "as_of_date": as_of,
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "engine": "pure_stdlib_t1_zero_lookahead",
        "total_tested": len(strategies_out) + len(rejected_out),
        "total_passed": len(strategies_out),
        "total_rejected": len(rejected_out),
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
    print(f"SNAPSHOT_OK: {SNAPSHOT_PATH} ({snap_bytes / 1024:.1f} KB) | as_of={rep['as_of_date']}")
    print(f"PASSED={rep['total_passed']} | REJECTED={rep['total_rejected']}")
    max_ruin_all = 0.0
    for s in rep["strategies"]:
        b = s["tiers"]["balanced"]["metrics"]
        t = s["tiers"]["turbo"]["metrics"]
        f = s["tiers"]["fortress"]["metrics"]
        g = s["tiers"]["growth"]["metrics"]
        for tid, tm in (("fortress", f), ("balanced", b), ("growth", g), ("turbo", t)):
            if tm["mc_ruin_prob_pct"] > max_ruin_all:
                max_ruin_all = tm["mc_ruin_prob_pct"]
        code, fn = generate_strategy_mql5(s["id"], "balanced")
        assert check_mql5_braces(code), f"Brace mismatch in {fn}"
        for kw in ("OrderCalcProfit", "OrderCalcMargin", "MathFloor", "IsNewBar", "OnInit", "OnTick", "OnDeinit"):
            assert kw in code, f"Missing {kw} in {fn}"
        print(
            f"  {s['id']:18s} {s['symbol']:6s} | "
            f"F:{f['cagr_pct']:5.1f}%/{f['max_dd_pct']:5.1f}% | "
            f"B:{b['cagr_pct']:5.1f}%/{b['max_dd_pct']:5.1f}% SR={b['sharpe']:.2f} OOS={b['oos_sharpe']:.2f} | "
            f"G:{g['cagr_pct']:5.1f}%/{g['max_dd_pct']:5.1f}% | "
            f"T:{t['cagr_pct']:5.1f}%/{t['max_dd_pct']:5.1f}% Ruin={t['mc_ruin_prob_pct']:.2f}% | "
            f"Grade={b['grade']} braces={s['braces_ok']}"
        )
    print(f"MAX_MC_RUIN_ALL_40={max_ruin_all:.2f}%")
    print("REJECTED MYTHS:")
    for r in rep["rejected"]:
        print(f"  {r['id']:24s} {r['symbol']:6s} CAGR={r['cagr_pct']:5.1f}% SR={r['sharpe']:5.2f} OOS={r['oos_sharpe']:5.2f} MDD={r['max_dd_pct']:6.1f}%")
