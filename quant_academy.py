"""Quant Academy & Visual Infographics Builder (Quantpedia-Grade Metrics & Visuals).

Produces 6 data-backed educational & analytical modules for #view-academy
and the 24-Metric Institutional Tear-Sheet inside the Strategy Deep-Dive Modal:
1. metrics_encyclopedia (24 core metrics across 5 pillars + 66-strategy X-Ray)
2. asset_quilt (15-year Periodic Table of Asset Class Returns, 2012–2026)
3. drawdown_asymmetry (Exponential recovery math + 8 real strategy/asset markers)
4. risk_parity_infographic (60/40 vs Equal-Weight vs Risk Parity + exact cov_ann)
5. graphical_screener (9-branch dispersion strip plot + pass-rate/CAGR bars)
6. market_phases_infographic (4 SPY regimes: Bull / Correction / Bear / Recovery)
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd

import cockpit_pure
import config
from metrics import sanitize_json

PILLAR_META: list[dict[str, str]] = [
    {"id": "return_efficiency", "name_th": "⚡ ผลตอบแทนและประสิทธิภาพ", "color": "#10b981"},
    {"id": "drawdown_pain", "name_th": "🩹 Drawdown และความเจ็บปวด", "color": "#38bdf8"},
    {"id": "tail_risk", "name_th": "🌪️ หางความเสี่ยง (Tail Risk)", "color": "#f43f5e"},
    {"id": "benchmark_crisis", "name_th": "🛡️ Benchmark และวิกฤต", "color": "#f59e0b"},
    {"id": "sizing_stat", "name_th": "🎯 Sizing และสถิติจริง", "color": "#a855f7"},
]

# 24 Institutional Metrics Catalog (Exact field extractor names resolved cleanly)
METRIC_SPECS: list[dict[str, Any]] = [
    # Pillar 1: Return & Efficiency (5)
    {
        "key": "sharpe", "pillar": "return_efficiency", "name_en": "Sharpe Ratio", "name_th": "กำไรส่วนเกินต่อความเสี่ยงรวม",
        "formula": "(R_p − R_f) / σ_p", "unit": "", "decimals": 2, "hib": True,
        "poor": 0.4, "watch": 0.7, "elite": 1.1,
        "good_th": "≥ 0.70 (ดี), ≥ 1.10 (ระดับสถาบัน)", "bad_th": "< 0.50 เสี่ยงสูงแต่ผลตอบแทนไม่คุ้ม",
        "meaning_th": "วัดว่าทุก 1 หน่วยของความผันผวน ได้ผลตอบแทนชนะพันธบัตรสั้น SHY กี่หน่วย",
    },
    {
        "key": "sortino", "pillar": "return_efficiency", "name_en": "Sortino Ratio", "name_th": "กำไรส่วนเกินต่อความผันผวนขาลง",
        "formula": "(R_p − R_f) / σ_down", "unit": "", "decimals": 2, "hib": True,
        "poor": 0.6, "watch": 1.0, "elite": 1.6,
        "good_th": "≥ 1.00 (คุมขาลงเยี่ยม)", "bad_th": "< 0.60 ขาลงเหวี่ยงหนักเกินกำไร",
        "meaning_th": "คล้าย Sharpe แต่ไม่ลงโทษวันที่ราคาพุ่งขึ้น แยกวัดเฉพาะความเสี่ยงขาลงจริง",
    },
    {
        "key": "calmar", "pillar": "return_efficiency", "name_en": "Calmar Ratio", "name_th": "CAGR ต่อ Max Drawdown",
        "formula": "CAGR / |MaxDD|", "unit": "", "decimals": 2, "hib": True,
        "poor": 0.25, "watch": 0.5, "elite": 0.9,
        "good_th": "≥ 0.50 (ฟื้นไว), ≥ 0.90 (ยอดเยี่ยม)", "bad_th": "< 0.30 กว่าจะฟื้นจากหลุมใช้เวลานาน",
        "meaning_th": "วัดว่าผลตอบแทนทบต้นต่อปีคุ้มค่าแค่ไหนเมื่อเทียบกับหลุมขาดทุนลึกที่สุดในประวัติศาสตร์",
    },
    {
        "key": "omega_ratio", "pillar": "return_efficiency", "name_en": "Omega Ratio", "name_th": "สัดส่วนกำไรรวมต่อขาดทุนรวม",
        "formula": "Σ max(r,0) / Σ max(−r,0)", "unit": "", "decimals": 2, "hib": True,
        "poor": 1.05, "watch": 1.15, "elite": 1.25,
        "good_th": "≥ 1.15 (การกระจายผลตอบแทนได้เปรียบ)", "bad_th": "≤ 1.05 กำไรแทบไม่ชนะขาดทุน",
        "meaning_th": "ใช้ทุกโมเมนต์ของการกระจาย (รวม Skew และหางหนา) แตกต่างจาก Sharpe ที่สมมติ Normal",
    },
    {
        "key": "gain_to_pain", "pillar": "return_efficiency", "name_en": "Gain-to-Pain Ratio", "name_th": "อัตราส่วนกำไรต่อความเจ็บปวด (Schwager)",
        "formula": "Σ r_i / |Σ min(r_i, 0)|", "unit": "", "decimals": 2, "hib": True,
        "poor": 0.08, "watch": 0.16, "elite": 0.25,
        "good_th": "≥ 0.16 รายวัน (เทียบ ≥ 1.0 รายเดือน)", "bad_th": "< 0.08 กำไรได้มาแลกกับแรงกดดันสูง",
        "meaning_th": "เมตริกโปรดของ Jack Schwager วัดผลตอบแทนสุทธิหารด้วยผลรวมของการขาดทุนทั้งหมด",
    },
    # Pillar 2: Drawdown & Pain (4)
    {
        "key": "ulcer_index", "pillar": "drawdown_pain", "name_en": "Ulcer Index", "name_th": "ดัชนีความเครียดจากการติดดอย",
        "formula": "√(mean(DD_t²))", "unit": "", "decimals": 2, "hib": False,
        "poor": 12.0, "watch": 7.5, "elite": 4.5,
        "good_th": "≤ 5.0 (หลับสบาย ไม่ติดดอยนาน)", "bad_th": "≥ 10.0 ติดลบสะสมลึกและนาน",
        "meaning_th": "วัดทั้ง 'ความลึก' และ 'ระยะเวลา' ของการติดดอย ยิ่งต่ำยิ่งสบายใจในการถือจริง",
    },
    {
        "key": "martin_ratio", "pillar": "drawdown_pain", "name_en": "Martin Ratio", "name_th": "กำไรส่วนเกินต่อ Ulcer Index",
        "formula": "(CAGR − R_f) / Ulcer Index", "unit": "", "decimals": 2, "hib": True,
        "poor": 0.7, "watch": 1.5, "elite": 2.5,
        "good_th": "≥ 1.50 (เหนือกว่าค่าเฉลี่ย)", "bad_th": "< 0.70 ผลตอบแทนไม่คุ้มความเครียดติดดอย",
        "meaning_th": "หรือ Ulcer Performance Index — เหมือน Sharpe แต่เปลี่ยนตัวหารเป็นความทรมานจากการติดดอย",
    },
    {
        "key": "recovery_factor", "pillar": "drawdown_pain", "name_en": "Recovery Factor", "name_th": "กำไรสะสมทั้งหมดต่อ Max DD",
        "formula": "Total Return% / |MaxDD%|", "unit": "", "decimals": 1, "hib": True,
        "poor": 5.0, "watch": 15.0, "elite": 30.0,
        "good_th": "≥ 15x (สะสมกำไรชนะหลุมใหญ่หลายเท่า)", "bad_th": "< 5x เสี่ยงสูงเทียบกำไรที่ทำได้",
        "meaning_th": "บอกว่าตลอดช่วงทดสอบ 14+ ปี กลยุทธ์ทำกำไรสะสมเป็นกี่เท่าของขาดทุนสูงสุดครั้งเดียว",
    },
    {
        "key": "max_underwater_days", "pillar": "drawdown_pain", "name_en": "Max Underwater Days", "name_th": "จำนวนวันติดดอยนานสุด",
        "formula": "max duration below peak", "unit": "d", "decimals": 0, "hib": False,
        "poor": 900.0, "watch": 550.0, "elite": 365.0,
        "good_th": "≤ 365 วัน (ไม่เกิน 1 ปี)", "bad_th": "≥ 750 วัน (ติดดอยเกิน 2 ปี เลิกกลางทางง่าย)",
        "meaning_th": "ระยะเวลานานที่สุดที่พอร์ตยังไม่สามารถทำ New All-Time High ได้ใหม่",
    },
    # Pillar 3: Tail Risk & Distribution (5)
    {
        "key": "cvar_95_daily_pct", "pillar": "tail_risk", "name_en": "CVaR 95% (Expected Shortfall)", "name_th": "ขาดทุนเฉลี่ยใน 5% วันที่แย่ที่สุด",
        "formula": "E[r | r ≤ VaR_95]", "unit": "%", "decimals": 2, "hib": True,
        "poor": -3.0, "watch": -2.0, "elite": -1.3,
        "good_th": "≥ −1.50% / วัน (หางซ้ายแคบ)", "bad_th": "< −2.80% / วัน เสี่ยงวันทุบหนัก",
        "meaning_th": "เหนือกว่า VaR เพราะบอกว่า 'เมื่อซวยเกินระดับ 95%' โดยเฉลี่ยจะขาดทุนวันละเท่าไร",
    },
    {
        "key": "var_99_daily_pct", "pillar": "tail_risk", "name_en": "VaR 99% (Daily)", "name_th": "ขีดขาดทุนรายวันระดับ 99%",
        "formula": "Quantile_1%(r_daily)", "unit": "%", "decimals": 2, "hib": True,
        "poor": -3.8, "watch": -2.5, "elite": -1.6,
        "good_th": "≥ −1.80% (คุมวันวิกฤตได้)", "bad_th": "< −3.50% วันแพนิคโดนหนัก",
        "meaning_th": "ใน 100 วันทำการ จะมีเพียง ~1 วันที่ขาดทุนลึกกว่าค่านี้",
    },
    {
        "key": "skewness", "pillar": "tail_risk", "name_en": "Skewness", "name_th": "ความเบ้ของผลตอบแทน",
        "formula": "E[(r−μ)³] / σ³", "unit": "", "decimals": 2, "hib": True,
        "poor": -0.7, "watch": -0.2, "elite": 0.25,
        "good_th": "> 0.0 (เบ้ขวา — ล้มเบา ชนะแรง)", "bad_th": "< −0.60 (เบ้ซ้าย — เก็บเหรียญหน้ารถบด)",
        "meaning_th": "กลยุทธ์ Trend มักได้ Skew บวก/ใกล้ศูนย์ ส่วนกลยุทธ์ขาย Vol มักมี Skew ลบลึก",
    },
    {
        "key": "excess_kurtosis", "pillar": "tail_risk", "name_en": "Excess Kurtosis", "name_th": "ความอ้วนของหาง (Fat Tails)",
        "formula": "E[(r−μ)⁴] / σ⁴ − 3", "unit": "", "decimals": 1, "hib": False,
        "poor": 12.0, "watch": 6.0, "elite": 3.0,
        "good_th": "≤ 3.5 (ใกล้การแจกแจงปกติ)", "bad_th": "≥ 10.0 เกิด Crash บ่อยกว่าที่โมเดลคาด",
        "meaning_th": "ยิ่งสูงแปลว่ามีวันกระโดดแรง/Crash มากกว่า Bell Curve ของ Black-Scholes",
    },
    {
        "key": "tail_ratio", "pillar": "tail_risk", "name_en": "Tail Ratio (P95/P5)", "name_th": "อัตราส่วนวันพุ่งแรงต่อวันร่วงแรง",
        "formula": "P95(r) / |P5(r)|", "unit": "", "decimals": 2, "hib": True,
        "poor": 0.85, "watch": 0.98, "elite": 1.10,
        "good_th": "≥ 1.05 (หางกำไรใหญ่กว่าหางขาดทุน)", "bad_th": "< 0.88 วันลงหนักกว่าวันขึ้น",
        "meaning_th": "เทียบขนาดวันกำไรท็อป 5% กับวันขาดทุนแย่สุด 5% แบบไม่พึ่งสมมติฐาน Normal",
    },
    # Pillar 4: Benchmark & Crisis Capture (5)
    {
        "key": "up_capture_pct", "pillar": "benchmark_crisis", "name_en": "Upside Capture %", "name_th": "อัตราตามตลาดขาขึ้น (%)",
        "formula": "E[r_p | SPY>0] / E[r_SPY | SPY>0]", "unit": "%", "decimals": 1, "hib": True,
        "poor": 35.0, "watch": 60.0, "elite": 90.0,
        "good_th": "≥ 70% โดยยังคุม Downside ต่ำ", "bad_th": "< 35% ตลาดขึ้นแรงแต่พอร์ตไม่ขยับ",
        "meaning_th": "วัดว่าเมื่อ S&P 500 ขึ้น 1% กลยุทธ์ของเราจับกำไรตามได้กี่เปอร์เซ็นต์",
    },
    {
        "key": "down_capture_pct", "pillar": "benchmark_crisis", "name_en": "Downside Capture %", "name_th": "อัตราตามตลาดขาลง (%)",
        "formula": "E[r_p | SPY<0] / E[r_SPY | SPY<0]", "unit": "%", "decimals": 1, "hib": False,
        "poor": 85.0, "watch": 55.0, "elite": 30.0,
        "good_th": "≤ 40% (กันชนวิกฤตยอดเยี่ยม)", "bad_th": "≥ 85% ลงตามตลาดหุ้นแทบเต็มๆ",
        "meaning_th": "วัดว่าเมื่อ S&P 500 ลง 1% กลยุทธ์เราลงตามกี่ % — เป้าหมายคือ Up สูงกว่า Down",
    },
    {
        "key": "capture_ratio", "pillar": "benchmark_crisis", "name_en": "Capture Ratio (Up/Down)", "name_th": "ความไม่สมมาตรขาขึ้นต่อขาลง",
        "formula": "Upside Capture / Downside Capture", "unit": "x", "decimals": 2, "hib": True,
        "poor": 1.0, "watch": 1.4, "elite": 2.0,
        "good_th": "≥ 1.50x (ขึ้นแรงกว่าลงอย่างมีนัยสำคัญ)", "bad_th": "< 1.0x ลงแรงกว่าขึ้น (แย่กว่าถือดัชนี)",
        "meaning_th": "ตัวเลขเดียวที่สรุปว่ากลยุทธ์มี 'Asymmetric Convexity' ชนะตลาดหุ้นหรือไม่",
    },
    {
        "key": "ann_alpha_pct", "pillar": "benchmark_crisis", "name_en": "Jensen's Alpha (Ann.)", "name_th": "กำไรส่วนเกินแท้จริงเหนือ Beta",
        "formula": "R_p − [R_f + β(R_m − R_f)]", "unit": "%", "decimals": 2, "hib": True,
        "poor": 0.0, "watch": 3.0, "elite": 7.0,
        "good_th": "> +3.0%/ปี (มี Edge เกินการแบก Beta)", "bad_th": "≤ 0% ได้กำไรเพียงเพราะตลาดหุ้นขึ้น",
        "meaning_th": "กำไรที่เหลืออยู่หลังจากหักผลตอบแทนที่ได้ฟรีจากการเคลื่อนตาม S&P 500 (Beta)",
    },
    {
        "key": "correlation_spy", "pillar": "benchmark_crisis", "name_en": "Correlation to SPY", "name_th": "ความสัมพันธ์กับ S&P 500",
        "formula": "Corr(r_p, r_SPY)", "unit": "", "decimals": 2, "hib": False,
        "poor": 0.85, "watch": 0.55, "elite": 0.25,
        "good_th": "≤ 0.45 (ช่วยกระจายความเสี่ยงพอร์ตได้จริง)", "bad_th": "≥ 0.85 แทบซ้อนทับกับถือ SPY",
        "meaning_th": "ยิ่งใกล้ 0 ยิ่งเหมาะนำไปผสมในพอร์ต HRP เพื่อเพิ่ม Sharpe โดยไม่ต้องลดกำไร",
    },
    # Pillar 5: Position Sizing & Statistical Edge (5)
    {
        "key": "half_kelly_x", "pillar": "sizing_stat", "name_en": "Half-Kelly Leverage", "name_th": "ขนาด Leverage ปลอดภัยระดับสถาบัน",
        "formula": "0.5 × (μ − r_f) / σ²", "unit": "x", "decimals": 2, "hib": True,
        "poor": 0.5, "watch": 1.2, "elite": 2.2,
        "good_th": "≥ 1.2x (มี Edge แกร่งพอรองรับ 1.0x เงินสด)", "bad_th": "< 0.5x Edge บางเกินไปสำหรับลงเต็มพอร์ต",
        "meaning_th": "Full Kelly มักเหวี่ยงโหดเกินไป สถาบันจึงใช้ Half-Kelly เพื่อได้กำไร 75% ด้วยความผันผวนครึ่งเดียว",
    },
    {
        "key": "profit_factor_monthly", "pillar": "sizing_stat", "name_en": "Profit Factor (Monthly)", "name_th": "ผลรวมเดือนบวกต่อเดือนลบ",
        "formula": "Σ r_m⁺ / |Σ r_m⁻|", "unit": "", "decimals": 2, "hib": True,
        "poor": 1.4, "watch": 2.0, "elite": 2.8,
        "good_th": "≥ 2.00 (เดือนกำไรท่วมเดือนขาดทุน)", "bad_th": "< 1.40 กำไรสุทธิเปราะบาง",
        "meaning_th": "เปรียบเทียบยอดกำไรสะสมในเดือนที่ดีทั้งหมดกับยอดขาดทุนในเดือนที่แย่ทั้งหมด",
    },
    {
        "key": "expectancy_bps_day", "pillar": "sizing_stat", "name_en": "Daily Expectancy (bps)", "name_th": "กำไรคาดหวังเฉลี่ยต่อวัน (bps)",
        "formula": "mean(r_daily) × 10,000", "unit": "bps", "decimals": 2, "hib": True,
        "poor": 2.0, "watch": 4.0, "elite": 7.0,
        "good_th": "≥ 4.0 bps/วัน (~10%+ / ปี)", "bad_th": "< 2.0 bps/วัน โดนค่าคอมฯ/Slippage กินง่าย",
        "meaning_th": "บอกระยะเผื่อความปลอดภัยเทียบกับต้นทุนซื้อขายจริง (10 bps = 0.10%)",
    },
    {
        "key": "psr_0_pct", "pillar": "sizing_stat", "name_en": "Probabilistic Sharpe (PSR)", "name_th": "ความมั่นใจทางสถิติว่า SR > 0",
        "formula": "Φ((SR − 0)·√(T−1) / √(1 − γ₃SR + ...))", "unit": "%", "decimals": 1, "hib": True,
        "poor": 85.0, "watch": 95.0, "elite": 99.0,
        "good_th": "≥ 95% (มีนัยสำคัญทางสถิติสูง)", "bad_th": "< 85% อาจเกิดจากดวงหรือจำนวนแท่งน้อย",
        "meaning_th": "ปรับแก้ Sharpe Ratio ด้วย Skewness, Kurtosis และจำนวนข้อมูล เพื่อกันภาพลวงตาจากข้อมูลสั้น",
    },
    {
        "key": "dsr", "pillar": "sizing_stat", "name_en": "Deflated Sharpe (DSR)", "name_th": "Sharpe ที่ลดทอนจาก Multiple-Testing",
        "formula": "PSR(SR* adjusted for N trials)", "unit": "", "decimals": 2, "hib": True,
        "poor": 0.2, "watch": 0.5, "elite": 0.8,
        "good_th": "≥ 0.50 (ชนะเกณฑ์ทดสอบหลายสิบครั้ง)", "bad_th": "< 0.20 ระวัง Overfitting / Data Mining",
        "meaning_th": "ยิ่งทดสอบกลยุทธ์ในคลังเยอะ ยิ่งต้องใช้ DSR ตรวจว่าตัวที่ชนะ 'เก่งจริง' ไม่ใช่ฟลุ๊ก",
    },
    # Phase 2 Expansion (+6 metrics inspired by @quantfinancetogo Parts 1-61 & E-book)
    {
        "key": "smart_sharpe", "pillar": "return_efficiency", "name_en": "Smart Sharpe (AC-Adj)", "name_th": "Sharpe ปรับแก้ Autocorrelation",
        "formula": "SR × √(penalty(ρ₁))", "unit": "", "decimals": 2, "hib": True,
        "poor": 0.4, "watch": 0.7, "elite": 1.1,
        "good_th": "≥ 0.70 (ไม่พึ่งภาพลวงตาจากความสัมพันธ์รายวัน)", "bad_th": "< 0.45 ค่า Sharpe ถูกปั่นจากสัญญาณค้าง",
        "meaning_th": "ลดทอน Sharpe ของกลยุทธ์ที่ผลตอบแทนวันติดกันเกาะกลุ่มเกินจริง (Lo 2002 / QuantFinanceToGo Mod 23)",
    },
    {
        "key": "treynor_ratio", "pillar": "benchmark_crisis", "name_en": "Treynor Ratio", "name_th": "กำไรส่วนเกินต่อ Market Beta",
        "formula": "(CAGR − R_f) / β_SPY", "unit": "%", "decimals": 1, "hib": True,
        "poor": 5.0, "watch": 12.0, "elite": 25.0,
        "good_th": "≥ 12%/1.0β (ชนะผลตอบแทนส่วนเกินของ SPY)", "bad_th": "< 5%/1.0β แบกความเสี่ยงตลาดแต่ได้กำไรน้อย",
        "meaning_th": "วัดประสิทธิภาพเทียบกับความเสี่ยงตลาดเชิงระบบ (Beta) แทนความผันผวนรวม (Parts 14–15 CAPM)",
    },
    {
        "key": "information_ratio", "pillar": "benchmark_crisis", "name_en": "Information Ratio", "name_th": "กำไรชนะ SPY ต่อ Tracking Error",
        "formula": "(R_p − R_SPY) / σ(R_p − R_SPY)", "unit": "", "decimals": 2, "hib": True,
        "poor": -0.3, "watch": 0.0, "elite": 0.5,
        "good_th": "> 0.0 (ชนะ SPY แบบสม่ำเสมอ), ≥ 0.5 (ยอดเยี่ยม)", "bad_th": "< −0.30 แพ้ดัชนีเทียบความต่าง",
        "meaning_th": "วัดว่าผลตอบแทนที่ต่างจาก S&P 500 คุ้มค่ากับความเสี่ยงที่เบี่ยงออกจากดัชนีหรือไม่",
    },
    {
        "key": "lag1_autocorr", "pillar": "sizing_stat", "name_en": "Autocorrelation (Lag-1)", "name_th": "สหสัมพันธ์ผลตอบแทนวันติดกัน (ρ₁)",
        "formula": "Corr(r_t, r_{t−1})", "unit": "", "decimals": 3, "hib": True,
        "poor": -0.12, "watch": 0.0, "elite": 0.08,
        "good_th": "≈ 0 (Random) หรือ > 0 (Trending Persistence)", "bad_th": "< −0.10 มีจังหวะ Mean-Reversion / Whipsaw",
        "meaning_th": "บอกว่าวันที่บวกมักตามด้วยบวก (ρ₁ > 0) หรือมักเด้งกลับสวนทาง (ρ₁ < 0) (E-book / Mod 23)",
    },
    {
        "key": "sharpe_ci95_low", "pillar": "sizing_stat", "name_en": "Sharpe 95% CI Lower", "name_th": "ขอบล่างช่วงความเชื่อมั่น 95% ของ SR",
        "formula": "SR − 1.96 × SE(SR)", "unit": "", "decimals": 2, "hib": True,
        "poor": -0.2, "watch": 0.15, "elite": 0.55,
        "good_th": "> 0.0 (ยืนยัน SR > 0 อย่างมีนัยสำคัญ 95%)", "bad_th": "≤ 0.0 ยังมีโอกาสสูงที่เกิดจากความบังเอิญ",
        "meaning_th": "แสดงช่วงความไม่แน่นอนของ Sharpe จาก Part 22 Hypothesis Testing & /free Module",
    },
    {
        "key": "min_trl_years", "pillar": "sizing_stat", "name_en": "Min Track Record (MinTRL)", "name_th": "จำนวนปีขั้นต่ำที่พิสูจน์ว่า SR > 0",
        "formula": "T_min (95% confidence, Skew/Kurt adj)", "unit": "y", "decimals": 1, "hib": False,
        "poor": 15.0, "watch": 6.0, "elite": 2.5,
        "good_th": "≤ 3.5 ปี (พิสูจน์ Edge ได้เร็ว)", "bad_th": "≥ 12 ปี ต้องรอนานมากถึงจะมั่นใจได้ว่าไม่ฟลุ๊ก",
        "meaning_th": "จำนวนปีข้อมูลที่จำเป็นต้องมีเพื่อยืนยันที่ความเชื่อมั่น 95% ว่า Sharpe ที่เห็นไม่ได้มาจากการเดาสุ่ม",
    },
]


def _extract_2022_ret(monthly_matrix: Any) -> float | None:
    if isinstance(monthly_matrix, list):
        for row in monthly_matrix:
            if isinstance(row, dict) and int(row.get("year") or 0) == 2022:
                if row.get("ytd") is not None:
                    return round(float(row["ytd"]), 2)
    elif isinstance(monthly_matrix, dict):
        row = monthly_matrix.get("2022") or monthly_matrix.get(2022)
        if isinstance(row, dict) and row.get("ytd") is not None:
            return round(float(row["ytd"]), 2)
    return None


def _build_metrics_encyclopedia(
    saved_backtests: dict[str, Any],
    rob_map: dict[str, Any],
    rf_cagr_pct: float = 1.5,
) -> tuple[list[dict[str, Any]], dict[str, dict[str, Any]]]:
    import strategies as strat_mod

    xray_keys = [sp["key"] for sp in METRIC_SPECS]
    xray: dict[str, dict[str, Any]] = {}
    for sid, meta in strat_mod.STRATEGIES.items():
        bt = saved_backtests.get(sid) or {}
        m = bt.get("metrics") or {}
        fm = m.get("full") or {}
        ev = m.get("evaluation") or {}
        fw = m.get("firewall") or {}
        dsr_obj = fw.get("dsr") or {}
        rob_raw = rob_map.get(sid) or {}
        rob = (rob_raw.get("payload") if isinstance(rob_raw.get("payload"), dict) else rob_raw) if rob_raw else (m.get("robustness") or {})
        qm = rob.get("quant_metrics") or {}
        et = rob.get("edge_test") or {}
        rsm = rob.get("summary") or {}

        r22 = _extract_2022_ret(m.get("monthly_matrix"))
        down_cap = qm.get("down_capture_pct")
        corr_spy = qm.get("correlation_spy")
        if (r22 is not None and r22 >= 0.0) or (down_cap is not None and corr_spy is not None and float(down_cap) < 40.0 and float(corr_spy) < 0.45):
            crisis_rating = "Yes"
        elif (r22 is not None and r22 >= -8.0) or (down_cap is not None and float(down_cap) < 65.0):
            crisis_rating = "Partially"
        else:
            crisis_rating = "No"

        beta_val = qm.get("beta", fm.get("beta"))
        cagr_val = fm.get("cagr_pct")
        treynor = (
            (float(cagr_val) - rf_cagr_pct) / float(beta_val)
            if (beta_val is not None and cagr_val is not None and float(beta_val) >= 0.08)
            else None
        )
        vals = {
            "sharpe": qm.get("sharpe", fm.get("sharpe")),
            "sortino": qm.get("sortino", fm.get("sortino")),
            "calmar": qm.get("calmar", fm.get("calmar")),
            "omega_ratio": qm.get("omega_ratio"),
            "gain_to_pain": qm.get("gain_to_pain"),
            "ulcer_index": qm.get("ulcer_index"),
            "martin_ratio": qm.get("martin_ratio"),
            "recovery_factor": qm.get("recovery_factor"),
            "max_underwater_days": qm.get("max_underwater_days"),
            "cvar_95_daily_pct": qm.get("cvar_95_daily_pct"),
            "var_99_daily_pct": qm.get("var_99_daily_pct"),
            "skewness": qm.get("skewness"),
            "excess_kurtosis": qm.get("excess_kurtosis"),
            "tail_ratio": qm.get("tail_ratio"),
            "up_capture_pct": qm.get("up_capture_pct"),
            "down_capture_pct": down_cap,
            "capture_ratio": qm.get("capture_ratio"),
            "ann_alpha_pct": qm.get("ann_alpha_pct", fm.get("alpha_pct")),
            "correlation_spy": corr_spy,
            "half_kelly_x": qm.get("half_kelly_x"),
            "profit_factor_monthly": qm.get("profit_factor_monthly", fm.get("profit_factor")),
            "expectancy_bps_day": qm.get("expectancy_bps_day"),
            "psr_0_pct": et.get("psr_0_pct"),
            "dsr": dsr_obj.get("dsr") if isinstance(dsr_obj, dict) else dsr_obj,
            "smart_sharpe": et.get("smart_sharpe"),
            "treynor_ratio": treynor,
            "information_ratio": qm.get("information_ratio"),
            "lag1_autocorr": et.get("lag1_autocorr"),
            "sharpe_ci95_low": et.get("sharpe_ci95_low"),
            "min_trl_years": et.get("min_trl_years"),
        }
        clean_vals = {k: (round(float(v), 3) if v is not None and np.isfinite(float(v)) else None) for k, v in vals.items()}

        xray[sid] = {
            "id": sid,
            "name_en": meta.get("name_en", sid),
            "passed": bool(bt.get("passed", ev.get("passed", False))),
            "grade": str(ev.get("grade") or "-"),
            "rob_score": round(float(rsm["score"]), 1) if rsm.get("score") is not None else None,
            "rob_grade": rsm.get("grade"),
            "ret_2022_pct": r22,
            "crisis_hedge_rating": crisis_rating,
            "vals": [clean_vals[k] for k in xray_keys],
        }

    encyclopedia: list[dict[str, Any]] = []
    for k_idx, sp in enumerate(METRIC_SPECS):
        k = sp["key"]
        hib = bool(sp["hib"])
        all_pairs = [(sid, d["vals"][k_idx]) for sid, d in xray.items() if d["vals"][k_idx] is not None]
        pass_vals = [v for sid, v in all_pairs if xray[sid]["passed"]]
        all_vals = [v for _, v in all_pairs]

        all_pairs.sort(key=lambda x: x[1], reverse=hib)
        # Prefer passed strategies for top3 if enough exist
        passed_pairs = [(sid, v) for sid, v in all_pairs if xray[sid]["passed"]]
        top_src = passed_pairs[:3] if len(passed_pairs) >= 3 else all_pairs[:3]

        encyclopedia.append({
            **sp,
            "vault_median": round(float(np.median(all_vals)), sp["decimals"]) if all_vals else None,
            "passed_median": round(float(np.median(pass_vals)), sp["decimals"]) if pass_vals else None,
            "top3": [
                {
                    "id": sid,
                    "name": xray[sid]["name_en"].split("(")[0].strip()[:30],
                    "value": round(float(val), sp["decimals"]),
                    "passed": xray[sid]["passed"],
                }
                for sid, val in top_src
            ],
        })
    return encyclopedia, xray


def _build_asset_quilt(prices: pd.DataFrame) -> dict[str, Any]:
    spec = [
        ("BTCUSD", "Bitcoin", "#f97316"),
        ("QQQ", "Nasdaq-100", "#38bdf8"),
        ("SPY", "S&P 500", "#10b981"),
        ("XLE", "Energy", "#eab308"),
        ("GLD", "Gold", "#facc15"),
        ("VNQ", "REITs", "#ec4899"),
        ("EFA", "Dev Intl", "#818cf8"),
        ("DBC", "Commodities", "#fb923c"),
        ("TLT", "20Y Bond", "#6366f1"),
        ("SHY", "Cash/T-Bill", "#64748b"),
    ]
    avail = [(t, lbl, col) for t, lbl, col in spec if t in prices.columns]
    sub = prices[[t for t, _, _ in avail]].loc[config.DEFAULT_EVAL_START:]
    years = sorted({int(y) for y in sub.index.year.unique()})

    columns: list[dict[str, Any]] = []
    top1_cnt = {t: 0 for t, _, _ in avail}
    bot1_cnt = {t: 0 for t, _, _ in avail}
    win_cnt = {t: 0 for t, _, _ in avail}
    yr_cnt = {t: 0 for t, _, _ in avail}

    for yr in years:
        y_df = sub[sub.index.year == yr]
        if len(y_df) < 10:
            continue
        ranked: list[dict[str, Any]] = []
        for t, lbl, col in avail:
            s = y_df[t].dropna()
            if len(s) < min(180, len(y_df) - 5):
                continue
            r_pct = (float(s.iloc[-1]) / float(s.iloc[0]) - 1.0) * 100.0
            if np.isfinite(r_pct):
                ranked.append({"ticker": t, "label": lbl, "color": col, "ret_pct": round(r_pct, 1)})
                yr_cnt[t] += 1
                if r_pct > 0.0:
                    win_cnt[t] += 1
        ranked.sort(key=lambda x: x["ret_pct"], reverse=True)
        if ranked:
            top1_cnt[ranked[0]["ticker"]] += 1
            bot1_cnt[ranked[-1]["ticker"]] += 1
            columns.append({"year": yr, "ranked": ranked})

    asset_summary: list[dict[str, Any]] = []
    for t, lbl, col in avail:
        s = sub[t].dropna()
        if len(s) < 200:
            continue
        yrs = max((s.index[-1] - s.index[0]).days / 365.25, 0.5)
        cagr = ((float(s.iloc[-1]) / float(s.iloc[0])) ** (1.0 / yrs) - 1.0) * 100.0
        vol = float(s.pct_change().dropna().std() * math.sqrt(252.0) * 100.0)
        asset_summary.append({
            "ticker": t,
            "label": lbl,
            "color": col,
            "cagr_pct": round(cagr, 2),
            "ann_vol_pct": round(vol, 1),
            "win_years": win_cnt[t],
            "total_years": yr_cnt[t],
            "top1_count": top1_cnt[t],
            "bottom1_count": bot1_cnt[t],
        })
    asset_summary.sort(key=lambda x: x["cagr_pct"], reverse=True)
    return {
        "years": [c["year"] for c in columns],
        "columns": columns,
        "asset_summary": asset_summary,
    }


def _build_drawdown_asymmetry(prices: pd.DataFrame, saved_backtests: dict[str, Any]) -> dict[str, Any]:
    dds = [-5, -10, -15, -20, -25, -30, -40, -50, -60, -70, -80]
    curve = [{"dd_pct": d, "gain_needed_pct": round((1.0 / (1.0 + d / 100.0) - 1.0) * 100.0, 1)} for d in dds]

    markers: list[dict[str, Any]] = []
    strat_picks = [
        ("qf_ito_vol_drag_optimal", "Itô 1.0x (A+)", "#10b981"),
        ("dalio_all_weather_dynamic", "All Weather", "#38bdf8"),
        ("qp_shannon_rebal_premium", "Shannon #0701", "#a855f7"),
        ("apex_velocity_surge_1x", "Velocity 1.0x", "#f97316"),
    ]
    for sid, lbl, col in strat_picks:
        bt = saved_backtests.get(sid) or {}
        mdd = ((bt.get("metrics") or {}).get("full") or {}).get("max_drawdown_pct")
        if mdd is not None and float(mdd) < -1.0:
            d = max(-90.0, float(mdd))
            markers.append({
                "label": lbl,
                "dd_pct": round(d, 1),
                "gain_needed_pct": round((1.0 / (1.0 + d / 100.0) - 1.0) * 100.0, 1),
                "color": col,
                "kind": "strategy",
            })

    sub = prices.loc[config.DEFAULT_EVAL_START:]
    for sym, lbl, col in (("SPY", "S&P 500", "#eab308"), ("QQQ", "Nasdaq-100", "#0ea5e9"), ("TLT", "20Y Bond", "#818cf8"), ("BTCUSD", "Bitcoin", "#fb7185")):
        if sym in sub.columns:
            s = sub[sym].dropna()
            if len(s) > 200:
                dd_min = float(((s / s.cummax()) - 1.0).min() * 100.0)
                markers.append({
                    "label": lbl,
                    "dd_pct": round(dd_min, 1),
                    "gain_needed_pct": round((1.0 / (1.0 + max(-92.0, dd_min) / 100.0) - 1.0) * 100.0, 1),
                    "color": col,
                    "kind": "asset",
                })

    return {
        "curve": curve,
        "markers": markers,
        "default_calc": cockpit_pure.compute_drawdown_recovery_pure(-25.0, 12.0, 10000.0, 300.0),
    }


def _build_risk_parity_infographic(prices: pd.DataFrame) -> dict[str, Any]:
    assets = [a for a in ("SPY", "EFA", "GLD", "IEF") if a in prices.columns]
    if len(assets) < 4:
        return {"available": False, "assets": assets, "portfolios": [], "cov_ann": [], "mean_ann_pct": []}

    sub = prices[assets].loc[config.DEFAULT_EVAL_START:].dropna()
    rets = sub.pct_change().dropna()
    cov_ann = (rets.cov() * 252.0).to_numpy()
    mean_ann_pct = [round(float(rets[a].mean() * 252.0 * 100.0), 2) for a in assets]
    cov_list = [[round(float(x), 6) for x in row] for row in cov_ann]

    m = pd.Series(sub.index.month, index=sub.index)
    rb = (m != m.shift(1)).fillna(False).to_numpy()
    vol126 = rets.rolling(126, min_periods=63).std() * math.sqrt(252.0)

    def _sim_port(name_th: str, mode: str) -> dict[str, Any]:
        w_df = pd.DataFrame(0.0, index=rets.index, columns=assets)
        cur = pd.Series([0.60, 0.0, 0.0, 0.40] if mode == "60_40" else [0.25, 0.25, 0.25, 0.25], index=assets)
        for i in range(len(rets)):
            if rb[i]:
                if mode == "60_40":
                    cur = pd.Series([0.60, 0.0, 0.0, 0.40], index=assets)
                elif mode == "equal":
                    cur = pd.Series([0.25, 0.25, 0.25, 0.25], index=assets)
                else:
                    vr = vol126.iloc[i].clip(lower=0.05)
                    if vr.notna().all():
                        iv = 1.0 / vr
                        cur = iv / iv.sum()
            w_df.iloc[i] = cur
        ew = w_df.shift(1).fillna(cur)
        net = (ew * rets).sum(axis=1)
        eq = (1.0 + net).cumprod()
        yrs = max(len(net) / 252.0, 0.5)
        cagr = (float(eq.iloc[-1]) ** (1.0 / yrs) - 1.0) * 100.0
        vol = float(net.std() * math.sqrt(252.0) * 100.0)
        dd = (eq / eq.cummax() - 1.0) * 100.0
        mdd = float(dd.min())
        dd95 = float(np.percentile(dd.values, 5))
        rf_s = (
            prices["SHY"].pct_change().reindex(net.index).fillna(0.0)
            if "SHY" in prices.columns
            else pd.Series(0.02 / 252.0, index=net.index)
        )
        ex_s = net - rf_s
        sr = float(ex_s.mean() / net.std() * math.sqrt(252.0)) if net.std() > 1e-9 else 0.0
        w_last = {a: round(float(cur[a] * 100.0), 1) for a in assets}
        rc_info = cockpit_pure.compute_risk_contribution_pure(w_last, assets, cov_list, mean_ann_pct)
        return {
            "id": mode,
            "name_th": name_th,
            "cagr_pct": round(cagr, 2),
            "vol_pct": round(vol, 2),
            "sharpe": round(sr, 2),
            "max_dd_pct": round(mdd, 2),
            "dd_95_pct": round(dd95, 2),
            "calmar": round(cagr / abs(mdd), 2) if mdd < -0.1 else 0.0,
            "car_to_dd95": round(cagr / abs(dd95), 2) if dd95 < -0.1 else 0.0,
            "diversification_ratio": rc_info["diversification_ratio"],
            "equity_risk_share_pct": rc_info["equity_risk_share_pct"],
            "capital_weights_pct": rc_info["weights_pct"],
            "risk_contrib_pct": rc_info["risk_contrib_pct"],
        }

    portfolios = [
        _sim_port("60/40 Classic (SPY 60 / IEF 40)", "60_40"),
        _sim_port("Equal-Weight 1/N (25% เท่ากัน)", "equal"),
        _sim_port("Naive Risk Parity (126d Inv-Vol)", "risk_parity"),
    ]
    return {
        "available": True,
        "assets": assets,
        "cov_ann": cov_list,
        "mean_ann_pct": mean_ann_pct,
        "portfolios": portfolios,
        "default_custom": cockpit_pure.compute_risk_contribution_pure(
            {"SPY": 60.0, "EFA": 20.0, "GLD": 10.0, "IEF": 10.0},
            assets,
            cov_list,
            mean_ann_pct,
        ),
    }


def _build_graphical_screener(
    saved_backtests: dict[str, Any],
    rob_map: dict[str, Any],
) -> dict[str, Any]:
    import strategies as strat_mod

    branch_rows: list[dict[str, Any]] = []
    points: list[dict[str, Any]] = []
    b_idx_map = {b["id"]: i for i, b in enumerate(config.BRANCHES)}

    short_labels = {
        "trend_following": "Trend",
        "momentum_rotation": "Momentum",
        "volatility_risk_parity": "Vol/RP",
        "mean_reversion": "MeanRev",
        "stat_arb": "StatArb",
        "adaptive_ml": "Adaptive/ML",
        "exness_cfd_ls": "Exness L/S",
        "commodities_oil": "Commodities",
        "quant_value_vi": "Quant VI",
    }

    for b in config.BRANCHES:
        bid = b["id"]
        srs, cagrs, mdds = [], [], []
        passed_c = 0
        tot_c = 0
        for sid, meta in strat_mod.STRATEGIES.items():
            if meta.get("branch_id") != bid:
                continue
            bt = saved_backtests.get(sid) or {}
            m = bt.get("metrics") or {}
            fm = m.get("full") or {}
            rob_raw = rob_map.get(sid) or {}
            rob = (rob_raw.get("payload") if isinstance(rob_raw.get("payload"), dict) else rob_raw) if rob_raw else (m.get("robustness") or {})
            rsm = rob.get("summary") or {}
            tot_c += 1
            is_p = bool(bt.get("passed", False))
            if is_p:
                passed_c += 1
            sr = float(fm.get("sharpe") or 0.0)
            cg = float(fm.get("cagr_pct") or 0.0)
            md = float(fm.get("max_drawdown_pct") or 0.0)
            vl = float(fm.get("ann_vol_pct") or 0.0)
            srs.append(sr); cagrs.append(cg); mdds.append(md)
            points.append({
                "id": sid,
                "name": meta.get("name_en", sid).split("(")[0].strip()[:32],
                "branch_idx": b_idx_map[bid],
                "sharpe": round(sr, 2),
                "cagr": round(cg, 2),
                "mdd": round(md, 1),
                "vol": round(vl, 1),
                "passed": is_p,
                "rob": round(float(rsm["score"]), 1) if rsm.get("score") is not None else None,
            })

        branch_rows.append({
            "branch_id": bid,
            "name_th": b["name_th"].split("(")[0].strip(),
            "short": short_labels.get(bid, bid),
            "color": b["color"],
            "total": tot_c,
            "passed": passed_c,
            "pass_rate_pct": round((passed_c / tot_c) * 100.0, 1) if tot_c else 0.0,
            "avg_sharpe": round(float(np.mean(srs)), 2) if srs else 0.0,
            "median_sharpe": round(float(np.median(srs)), 2) if srs else 0.0,
            "max_sharpe": round(float(np.max(srs)), 2) if srs else 0.0,
            "avg_cagr": round(float(np.mean(cagrs)), 2) if cagrs else 0.0,
            "avg_mdd": round(float(np.mean(mdds)), 1) if mdds else 0.0,
        })

    return {"branches": branch_rows, "points": points}


def _build_market_phases(prices: pd.DataFrame) -> dict[str, Any]:
    if "SPY" not in prices.columns:
        return {"current_phase": "BULL", "phases": []}

    cols = [c for c in ("SPY", "QQQ", "GLD", "TLT", "SHY") if c in prices.columns]
    p_full = prices[cols]
    spy = p_full["SPY"]
    sma200 = spy.rolling(200).mean()
    dd = (spy / spy.cummax() - 1.0) * 100.0
    ret63 = (spy / spy.shift(63) - 1.0) * 100.0

    # Strictly causal shift(1) regime label applied to next day's return
    phase_s = pd.Series("BULL", index=prices.index)
    for i in range(len(prices)):
        px = spy.iloc[i]; sm = sma200.iloc[i]; d = dd.iloc[i]; r63 = ret63.iloc[i]
        if np.isfinite(sm) and px < sm and d <= -12.0:
            phase_s.iloc[i] = "BEAR"
        elif d <= -8.0 and np.isfinite(r63) and r63 > 4.0:
            phase_s.iloc[i] = "RECOVERY"
        elif d <= -5.0:
            phase_s.iloc[i] = "CORRECTION"
        else:
            phase_s.iloc[i] = "BULL"

    eval_ts = pd.Timestamp(config.DEFAULT_EVAL_START)
    lag_phase = phase_s.shift(1).loc[eval_ts:].dropna()
    rets = p_full.pct_change(fill_method=None).loc[lag_phase.index]
    n_tot = max(len(lag_phase), 1)

    phase_defs = [
        ("BULL", "🐂 Bull Market (ขาขึ้น)", "#10b981", "Momentum Rotation • Velocity Surge • Trend Following"),
        ("CORRECTION", "🟡 Correction (พักฐาน -5% ถึง -12%)", "#f59e0b", "RSI(2) Mean Reversion • Itô Vol-Drag • Low-Beta BAB"),
        ("RECOVERY", "🌱 Recovery (ฟื้นตัวจากฐานลึก)", "#38bdf8", "High-Beta Rotation • Clenow 11-Sector • QQQ"),
        ("BEAR", "🐻 Bear Market (ขาลง < SMA200)", "#f43f5e", "Gold/SHY Shield • Exness L/S • All Weather Dynamic"),
    ]
    rows: list[dict[str, Any]] = []
    for pid, lbl, col, rec in phase_defs:
        mask = lag_phase == pid
        cnt = int(mask.sum())
        asset_ann: dict[str, float] = {}
        for a in cols:
            r_sub = rets.loc[mask, a].dropna()
            asset_ann[a] = round(float(r_sub.mean() * 252.0 * 100.0), 1) if len(r_sub) >= 10 else 0.0
        rows.append({
            "id": pid,
            "label_th": lbl,
            "color": col,
            "days": cnt,
            "pct_of_time": round(cnt / n_tot * 100.0, 1),
            "asset_ann_ret_pct": asset_ann,
            "best_archetype_th": rec,
        })

    return {
        "as_of_date": prices.index[-1].strftime("%Y-%m-%d"),
        "current_phase": str(phase_s.iloc[-1]),
        "assets": cols,
        "phases": rows,
    }


def _build_efficient_frontier(prices: pd.DataFrame) -> dict[str, Any]:
    assets = [a for a in ("SPY", "QQQ", "EFA", "GLD", "TLT", "BTCUSD") if a in prices.columns]
    if len(assets) < 4:
        return {"available": False}
    sub = prices[assets].loc["2015-01-01":].dropna()
    rets = sub.pct_change().dropna()
    rf_ann = 0.02
    if "SHY" in prices.columns:
        sr_rf = prices["SHY"].pct_change().reindex(rets.index).dropna()
        if len(sr_rf) > 100:
            rf_ann = float(sr_rf.mean() * 252.0)

    mu = rets.mean().to_numpy() * 252.0
    cov = rets.cov().to_numpy() * 252.0
    n = len(assets)
    rng = np.random.default_rng(42)

    pts: list[tuple[float, float, float, np.ndarray]] = []
    # Mix Dirichlet concentrations for rich coverage across corners and interior
    for alpha in (0.35, 1.0, 2.5):
        ws = rng.dirichlet(np.full(n, alpha), size=80)
        for w in ws:
            r = float(np.dot(w, mu)) * 100.0
            v = float(math.sqrt(max(float(w @ cov @ w), 1e-12))) * 100.0
            sh = (r - rf_ann * 100.0) / max(v, 1e-6)
            pts.append((v, r, sh, w))

    # Add Equal-Weight and individual asset corners
    w_eq = np.full(n, 1.0 / n)
    eq_r = float(np.dot(w_eq, mu)) * 100.0
    eq_v = float(math.sqrt(max(float(w_eq @ cov @ w_eq), 1e-12))) * 100.0
    eq_sr = (eq_r - rf_ann * 100.0) / max(eq_v, 1e-6)

    min_v = min(pts, key=lambda x: x[0])
    max_sr = max(pts, key=lambda x: x[2])

    # Build upper-left efficient frontier envelope
    pts_sorted = sorted(pts, key=lambda x: x[0])
    frontier: list[list[float]] = []
    best_r = -1e9
    for v, r, sh, _ in pts_sorted:
        if r > best_r and v >= min_v[0] - 0.01:
            frontier.append([round(v, 2), round(r, 2), round(sh, 2)])
            best_r = r

    # Thin scatter cloud to 96 points
    cloud = [[round(v, 2), round(r, 2), round(sh, 2)] for v, r, sh, _ in pts[::2][:96]]
    max_vol_cal = min(max(p[0] for p in pts), max_sr[0] * 1.9 + 5.0)
    cal = [
        [0.0, round(rf_ann * 100.0, 2)],
        [round(max_vol_cal, 2), round(rf_ann * 100.0 + max_sr[2] * max_vol_cal, 2)],
    ]
    asset_pts = [
        {"ticker": a, "vol_pct": round(float(math.sqrt(cov[i, i])) * 100.0, 2), "ret_pct": round(float(mu[i]) * 100.0, 2)}
        for i, a in enumerate(assets)
    ]

    return {
        "available": True,
        "window": f"{sub.index[0].strftime('%Y-%m-%d')} → {sub.index[-1].strftime('%Y-%m-%d')}",
        "rf_pct": round(rf_ann * 100.0, 2),
        "cloud": cloud,
        "frontier": frontier,
        "cal": cal,
        "assets": asset_pts,
        "equal_weight": {"vol_pct": round(eq_v, 2), "ret_pct": round(eq_r, 2), "sharpe": round(eq_sr, 2)},
        "min_var": {"vol_pct": round(min_v[0], 2), "ret_pct": round(min_v[1], 2), "sharpe": round(min_v[2], 2)},
        "max_sharpe": {
            "vol_pct": round(max_sr[0], 2),
            "ret_pct": round(max_sr[1], 2),
            "sharpe": round(max_sr[2], 2),
            "weights": [{"ticker": a, "pct": round(float(max_sr[3][i]) * 100.0, 1)} for i, a in enumerate(assets)],
        },
    }


def _build_markov_matrix(prices: pd.DataFrame) -> dict[str, Any]:
    if "SPY" not in prices.columns:
        return {"available": False}
    spy = prices["SPY"]
    sma200 = spy.rolling(200).mean()
    dd = (spy / spy.cummax() - 1.0) * 100.0
    ret63 = (spy / spy.shift(63) - 1.0) * 100.0
    eval_ts = pd.Timestamp(config.DEFAULT_EVAL_START)
    states = ["BULL", "CORRECTION", "RECOVERY", "BEAR"]
    s_idx = {s: i for i, s in enumerate(states)}

    ph = pd.Series("BULL", index=prices.index)
    for i in range(len(prices)):
        px, sm, d, r63 = spy.iloc[i], sma200.iloc[i], dd.iloc[i], ret63.iloc[i]
        if np.isfinite(sm) and px < sm and d <= -12.0:
            ph.iloc[i] = "BEAR"
        elif d <= -8.0 and np.isfinite(r63) and r63 > 4.0:
            ph.iloc[i] = "RECOVERY"
        elif d <= -5.0:
            ph.iloc[i] = "CORRECTION"
        else:
            ph.iloc[i] = "BULL"

    m_ph = ph.loc[eval_ts:].resample("ME").last().dropna()
    counts = np.zeros((4, 4), dtype=float)
    for a, b in zip(m_ph.iloc[:-1], m_ph.iloc[1:]):
        counts[s_idx[str(a)], s_idx[str(b)]] += 1.0
    # Add tiny Laplace smoothing 0.25 so empty transitions remain finite
    probs = (counts + 0.25) / (counts.sum(axis=1, keepdims=True) + 1.0)

    # Stationary distribution pi* via power iteration
    pi = np.full(4, 0.25)
    for _ in range(100):
        pi = pi @ probs

    cur_state = str(m_ph.iloc[-1])
    cur_i = s_idx[cur_state]
    dur = [round(1.0 / max(1.0 - float(probs[i, i]), 0.05), 1) for i in range(4)]

    return {
        "available": True,
        "states": states,
        "n_months": int(len(m_ph)),
        "current_state": cur_state,
        "matrix_pct": [[round(float(x) * 100.0, 1) for x in row] for row in probs],
        "expected_duration_months": dur,
        "stationary_pct": [round(float(x) * 100.0, 1) for x in pi],
        "next_month_probs_pct": [round(float(x) * 100.0, 1) for x in probs[cur_i]],
    }


def _build_garch_vol_clustering(prices: pd.DataFrame) -> dict[str, Any]:
    if "SPY" not in prices.columns:
        return {"available": False}
    r_spy = prices["SPY"].loc["2015-01-01":].pct_change().dropna()
    r_arr = r_spy.to_numpy()
    var_lt = float(np.var(r_arr))
    alpha, beta = 0.09, 0.89
    omega = var_lt * (1.0 - alpha - beta)
    g_var = np.empty_like(r_arr)
    g_var[0] = var_lt
    for i in range(1, len(r_arr)):
        g_var[i] = omega + alpha * (r_arr[i - 1] ** 2) + beta * g_var[i - 1]
    g_vol = pd.Series(np.sqrt(g_var * 252.0) * 100.0, index=r_spy.index)
    rv20 = (r_spy.rolling(20).std() * math.sqrt(252.0) * 100.0).bfill()

    step = max(1, len(r_spy) // 119)
    pos = list(range(0, len(r_spy), step))
    if pos[-1] != len(r_spy) - 1:
        pos.append(len(r_spy) - 1)

    asym_rows: list[dict[str, Any]] = []
    for sym in ("SPY", "QQQ", "BTCUSD", "XAUUSD"):
        if sym not in prices.columns:
            continue
        r = prices[sym].loc[config.DEFAULT_EVAL_START:].pct_change().dropna()
        if len(r) < 300:
            continue
        vol_fwd = r.rolling(10).std().shift(-10) * math.sqrt(252.0) * 100.0
        dn = float(vol_fwd[r < -r.std()].mean())
        up = float(vol_fwd[r > r.std()].mean())
        ac1 = float(r.autocorr(1))
        vr5 = float(r.rolling(5).sum().var() / (5.0 * r.var()))
        asym_rows.append({
            "symbol": sym,
            "vol_after_down_pct": round(dn, 1),
            "vol_after_up_pct": round(up, 1),
            "leverage_asym_pct": round(dn - up, 1),
            "ac1": round(ac1, 3),
            "vr5": round(vr5, 3),
            "vr_regime": "MEAN_REV" if vr5 < 0.94 else ("TREND" if vr5 > 1.06 else "RANDOM"),
        })

    half_life = math.log(0.5) / math.log(alpha + beta)
    return {
        "available": True,
        "alpha": alpha,
        "beta": beta,
        "persistence": round(alpha + beta, 2),
        "half_life_days": round(half_life, 1),
        "latest_garch_vol_pct": round(float(g_vol.iloc[-1]), 1),
        "latest_rv20_pct": round(float(rv20.iloc[-1]), 1),
        "chart": {
            "dates": [r_spy.index[i].strftime("%Y-%m-%d") for i in pos],
            "garch_vol": [round(float(g_vol.iloc[i]), 1) for i in pos],
            "rv20_vol": [round(float(rv20.iloc[i]), 1) for i in pos],
        },
        "assets": asym_rows,
    }


def _build_pca_hidden_drivers(prices: pd.DataFrame) -> dict[str, Any]:
    assets = [a for a in ("SPY", "QQQ", "IWM", "EFA", "XLK", "XLF", "VNQ", "HYG", "GLD", "TLT") if a in prices.columns]
    if len(assets) < 5:
        return {"available": False}
    rets = prices[assets].loc[config.DEFAULT_EVAL_START:].pct_change().dropna()
    corr = rets.corr().to_numpy()
    eigvals, eigvecs = np.linalg.eigh(corr)
    order = np.argsort(eigvals)[::-1]
    eigvals = np.maximum(eigvals[order], 0.0)
    eigvecs = eigvecs[:, order]
    # Flip sign so PC1 SPY loading is positive for readability
    if eigvecs[0, 0] < 0:
        eigvecs[:, 0] = -eigvecs[:, 0]

    p_ev = eigvals / max(eigvals.sum(), 1e-12)
    cum_ev = np.cumsum(p_ev)
    enb = float(np.exp(-np.sum(p_ev * np.log(np.maximum(p_ev, 1e-12)))))

    return {
        "available": True,
        "n_assets": len(assets),
        "pc_labels": [f"PC{i+1}" for i in range(min(6, len(assets)))],
        "explained_var_pct": [round(float(x) * 100.0, 1) for x in p_ev[:6]],
        "cumulative_var_pct": [round(float(x) * 100.0, 1) for x in cum_ev[:6]],
        "absorption_ratio_top2_pct": round(float(p_ev[:2].sum()) * 100.0, 1),
        "effective_num_bets_enb": round(enb, 2),
        "loadings": [
            {"ticker": a, "pc1": round(float(eigvecs[i, 0]), 3), "pc2": round(float(eigvecs[i, 1]), 3)}
            for i, a in enumerate(assets)
        ],
    }


def _build_vrp_options_lab(prices: pd.DataFrame) -> dict[str, Any]:
    vix_path = config.DATA_DIR / "vix_term_cache.csv"
    chart: dict[str, Any] = {"dates": [], "vix": [], "rv20": [], "vrp": []}
    stats: dict[str, Any] = {"available": False}
    if vix_path.exists() and "SPY" in prices.columns:
        vt = pd.read_csv(vix_path, index_col=0, parse_dates=True).sort_index()
        vix_s = pd.to_numeric(vt["VIX"], errors="coerce").dropna()
        rv20 = (prices["SPY"].pct_change().dropna().rolling(20).std() * math.sqrt(252.0) * 100.0).dropna()
        common = vix_s.index.intersection(rv20.index)
        if len(common) > 60:
            v_c = vix_s.loc[common]
            r_c = rv20.loc[common]
            vrp = v_c - r_c
            step = max(1, len(common) // 119)
            pos = list(range(0, len(common), step))
            if pos[-1] != len(common) - 1:
                pos.append(len(common) - 1)
            chart = {
                "dates": [common[i].strftime("%Y-%m-%d") for i in pos],
                "vix": [round(float(v_c.iloc[i]), 1) for i in pos],
                "rv20": [round(float(r_c.iloc[i]), 1) for i in pos],
                "vrp": [round(float(vrp.iloc[i]), 1) for i in pos],
            }
            lat_vrp = float(vrp.iloc[-1])
            stats = {
                "available": True,
                "latest_vix": round(float(v_c.iloc[-1]), 2),
                "latest_rv20": round(float(r_c.iloc[-1]), 2),
                "latest_vrp": round(lat_vrp, 2),
                "mean_vrp": round(float(vrp.mean()), 2),
                "pct_positive_vrp": round(float((vrp > 0.0).mean()) * 100.0, 1),
                "regime_th": (
                    "🟢 ตลาดจ่ายเบี้ยความกลัวแพงกว่าผันผวนจริง (IV > RV)"
                    if lat_vrp >= 0.0
                    else "🔴 ผันผวนจริงแซงหน้า VIX แล้ว (RV > IV — ระวังแรงเหวี่ยงต่อ)"
                ),
            }
    return {
        **stats,
        "chart": chart,
        "default_bs": cockpit_pure.compute_black_scholes_pure(100.0, 100.0, 45, 20.0, 4.5, "call"),
    }


def _build_lump_sum_vs_dca(prices: pd.DataFrame) -> dict[str, Any]:
    rows: list[dict[str, Any]] = []
    spy_dist: dict[str, Any] = {"labels": ["P5 (แย่สุด)", "P25", "Median", "P75", "P95 (ดีสุด)"], "ls": [], "dca": []}
    for sym in ("SPY", "QQQ", "GLD", "BTCUSD"):
        if sym not in prices.columns:
            continue
        s = prices[sym].loc["2008-01-01":].dropna()
        m_px = s.resample("ME").last().dropna()
        if len(m_px) < 36:
            continue
        ls_rets, dca_rets = [], []
        ls_wins = 0
        for i in range(len(m_px) - 12):
            w = m_px.iloc[i : i + 13]
            ls_end = float(w.iloc[-1] / w.iloc[0])
            dca_sh = sum((1.0 / 12.0) / float(w.iloc[k]) for k in range(12))
            dca_end = dca_sh * float(w.iloc[-1])
            ls_rets.append((ls_end - 1.0) * 100.0)
            dca_rets.append((dca_end - 1.0) * 100.0)
            if ls_end > dca_end:
                ls_wins += 1
        n = len(ls_rets)
        ls_p5 = float(np.percentile(ls_rets, 5))
        dca_p5 = float(np.percentile(dca_rets, 5))
        rows.append({
            "symbol": sym,
            "windows": n,
            "ls_win_rate_pct": round((ls_wins / n) * 100.0, 1),
            "ls_median_pct": round(float(np.median(ls_rets)), 1),
            "dca_median_pct": round(float(np.median(dca_rets)), 1),
            "ls_p5_pct": round(ls_p5, 1),
            "dca_p5_pct": round(dca_p5, 1),
            "p5_crash_reduction_pct": round(dca_p5 - ls_p5, 1),
        })
        if sym == "SPY":
            spy_dist["ls"] = [round(float(np.percentile(ls_rets, p)), 1) for p in (5, 25, 50, 75, 95)]
            spy_dist["dca"] = [round(float(np.percentile(dca_rets, p)), 1) for p in (5, 25, 50, 75, 95)]
    return {"available": len(rows) > 0, "rows": rows, "spy_dist": spy_dist}


def build_quant_academy_report(
    prices: pd.DataFrame,
    saved_backtests: dict[str, Any],
    rob_map: dict[str, Any],
) -> dict[str, Any]:
    """Build complete Quant Academy & Visual Infographics payload (30 metrics, 12 panels)."""
    rf_cagr = 1.5
    if "SHY" in prices.columns:
        shy = prices["SHY"].loc[config.DEFAULT_EVAL_START:].dropna()
        if len(shy) > 252:
            yrs = max((shy.index[-1] - shy.index[0]).days / 365.25, 0.5)
            rf_cagr = ((float(shy.iloc[-1]) / float(shy.iloc[0])) ** (1.0 / yrs) - 1.0) * 100.0
    encyclopedia, xray = _build_metrics_encyclopedia(saved_backtests, rob_map, rf_cagr_pct=rf_cagr)
    payload = {
        "as_of_date": prices.index[-1].strftime("%Y-%m-%d") if len(prices) else "",
        "total_strategies": len(xray),
        "pillars": PILLAR_META,
        "xray_keys": [sp["key"] for sp in METRIC_SPECS],
        "metrics_encyclopedia": encyclopedia,
        "strategy_xray": xray,
        "asset_quilt": _build_asset_quilt(prices),
        "drawdown_asymmetry": _build_drawdown_asymmetry(prices, saved_backtests),
        "risk_parity_infographic": _build_risk_parity_infographic(prices),
        "graphical_screener": _build_graphical_screener(saved_backtests, rob_map),
        "market_phases_infographic": _build_market_phases(prices),
        "efficient_frontier": _build_efficient_frontier(prices),
        "markov_matrix": _build_markov_matrix(prices),
        "garch_vol_clustering": _build_garch_vol_clustering(prices),
        "pca_hidden_drivers": _build_pca_hidden_drivers(prices),
        "vrp_options_lab": _build_vrp_options_lab(prices),
        "lump_sum_vs_dca": _build_lump_sum_vs_dca(prices),
    }
    return sanitize_json(payload)
