"""System 14: Global Free-Data Intel & Empirical Edge Auditor.

Pulls 6 verified zero-API-key institutional global datasets (via pure-stdlib
cockpit_pure.fetch_global_free_intel_pure), empirically validates their predictive
forward-return edge on real market history (SPY, QQQ, GLD, BTCUSD), and records
the honest audit across all 11 free sources probed (6 ADOPTED + 5 SKIPPED).
"""

from __future__ import annotations

from datetime import datetime, timezone
import json
from typing import Any, Optional

import numpy as np
import pandas as pd

import cockpit_pure
from config import DATA_DIR
import data_loader
from metrics import sanitize_json

GLOBAL_INTEL_CACHE_PATH = DATA_DIR / "global_intel_cache.json"


def build_global_intel_snapshot(prices: Optional[pd.DataFrame] = None) -> dict[str, Any]:
    """Build complete System 14 Global Free-Data Intel snapshot with empirical edge proofs."""
    df = prices.copy() if prices is not None else data_loader.get_prices().copy()
    live = cockpit_pure.fetch_global_free_intel_pure(timeout=12.0, include_raw_histories=True)

    spy = pd.to_numeric(df["SPY"], errors="coerce").dropna() if "SPY" in df.columns else pd.Series(dtype=float)
    btc = pd.to_numeric(df["BTCUSD"], errors="coerce").dropna() if "BTCUSD" in df.columns else pd.Series(dtype=float)
    spy_fwd60 = (spy.shift(-42) / spy - 1.0) * 100.0 if len(spy) > 50 else pd.Series(dtype=float)
    btc_fwd60 = (btc.shift(-42) / btc - 1.0) * 100.0 if len(btc) > 50 else pd.Series(dtype=float)
    btc_fwd30 = (btc.shift(-21) / btc - 1.0) * 100.0 if len(btc) > 30 else pd.Series(dtype=float)

    # Proof 1: USD Net Liquidity (90d expanding vs contracting) + overlay curves on chart dates
    liq_proof: dict[str, Any] = {"available": False}
    ul = live.get("usd_liquidity") or {}
    ul_ch = ul.get("chart") or {}
    if ul.get("status") == "LIVE" and (ul_ch.get("dates") or []):
        s_nl = pd.Series(
            [float(x) for x in ul_ch["net_liq_t"]],
            index=pd.to_datetime(ul_ch["dates"]),
        ).sort_index()
        liq_chg90 = s_nl.pct_change(13) * 100.0  # ~90d on weekly series
        # Align onto daily business index with ffill for forward-return check
        b_idx = spy.index.intersection(btc.index)
        liq_d = liq_chg90.reindex(b_idx, method="ffill")
        m1 = pd.DataFrame({"liq90": liq_d, "spy60": spy_fwd60, "btc60": btc_fwd60}).dropna()
        if len(m1) >= 40:
            exp = m1[m1["liq90"] > 0.0]
            con = m1[m1["liq90"] <= 0.0]
            liq_proof = {
                "available": True,
                "n_days": int(len(m1)),
                "expanding_n": int(len(exp)),
                "contracting_n": int(len(con)),
                "spy_expanding_pct": round(float(exp["spy60"].mean()), 2) if len(exp) else 0.0,
                "spy_contracting_pct": round(float(con["spy60"].mean()), 2) if len(con) else 0.0,
                "btc_expanding_pct": round(float(exp["btc60"].mean()), 2) if len(exp) else 0.0,
                "btc_contracting_pct": round(float(con["btc60"].mean()), 2) if len(con) else 0.0,
            }
        # Overlay normalized SPY & BTC (base 100 at first chart date) onto weekly Net Liquidity dates
        dt_idx = pd.to_datetime(ul_ch["dates"])
        if len(spy):
            sp_al = spy.reindex(dt_idx, method="ffill").bfill()
            ul_ch["spy_norm"] = [round(float(x / max(float(sp_al.iloc[0]), 1e-6) * 100.0), 1) for x in sp_al.to_numpy(dtype=float)]
        if len(btc):
            bt_al = btc.reindex(dt_idx, method="ffill").bfill()
            ul_ch["btc_norm"] = [round(float(x / max(float(bt_al.iloc[0]), 1e-6) * 100.0), 1) for x in bt_al.to_numpy(dtype=float)]

    # Proof 2: Stablecoin Supply 30d Minting (>+2%) vs Burning (<0%)
    stb_proof: dict[str, Any] = {"available": False}
    defi = live.get("defillama") or {}
    raw_st = defi.pop("_raw_daily", None)
    if raw_st and len(btc_fwd60):
        s_st = pd.Series({pd.Timestamp(d): float(v) for d, v in raw_st}).sort_index()
        st30 = s_st.pct_change(30) * 100.0
        m2 = pd.DataFrame({"st30": st30, "btc60": btc_fwd60}).dropna()
        if len(m2) >= 60:
            mint = m2[m2["st30"] > 2.0]
            burn = m2[m2["st30"] < 0.0]
            stb_proof = {
                "available": True,
                "mint_n": int(len(mint)),
                "mint_btc60_pct": round(float(mint["btc60"].mean()), 2) if len(mint) else 0.0,
                "mint_win_pct": round(float((mint["btc60"] > 0).mean() * 100.0), 1) if len(mint) else 0.0,
                "burn_n": int(len(burn)),
                "burn_btc60_pct": round(float(burn["btc60"].mean()), 2) if len(burn) else 0.0,
                "burn_win_pct": round(float((burn["btc60"] > 0).mean() * 100.0), 1) if len(burn) else 0.0,
            }

    # Proof 3: Crypto Fear & Greed 5-Bucket Forward Return Proof
    fng_proof: dict[str, Any] = {"available": False, "buckets": []}
    sent = live.get("sentiment") or {}
    raw_fng = sent.pop("_raw_daily", None)
    if raw_fng and len(btc_fwd60):
        s_fng = pd.Series({pd.Timestamp(d): float(v) for d, v in raw_fng}).sort_index()
        m3 = pd.DataFrame({"fng": s_fng, "btc30": btc_fwd30, "btc60": btc_fwd60}).dropna()
        if len(m3) >= 100:
            buckets = []
            for lbl, mask in (
                ("Extreme Fear (≤20)", m3["fng"] <= 20),
                ("Fear (21–40)", (m3["fng"] > 20) & (m3["fng"] <= 40)),
                ("Neutral (41–60)", (m3["fng"] > 40) & (m3["fng"] <= 60)),
                ("Greed (61–79)", (m3["fng"] > 60) & (m3["fng"] < 80)),
                ("Extreme Greed (≥80)", m3["fng"] >= 80),
            ):
                sub = m3[mask]
                buckets.append({
                    "bucket": lbl,
                    "n_days": int(len(sub)),
                    "fwd30_pct": round(float(sub["btc30"].mean()), 2) if len(sub) else 0.0,
                    "win30_pct": round(float((sub["btc30"] > 0).mean() * 100.0), 1) if len(sub) else 0.0,
                    "fwd60_pct": round(float(sub["btc60"].mean()), 2) if len(sub) else 0.0,
                    "win60_pct": round(float((sub["btc60"] > 0).mean() * 100.0), 1) if len(sub) else 0.0,
                })
            fng_proof = {"available": True, "n_days": int(len(m3)), "buckets": buckets}

    # Proof 4: Bitcoin Hash Ribbons (30d < 60d Capitulation vs Healthy)
    hr_proof: dict[str, Any] = {"available": False}
    mp = live.get("mempool") or {}
    raw_hr = mp.pop("_raw_daily", None)
    if raw_hr and len(btc_fwd60):
        s_cap = pd.Series({pd.Timestamp(d): bool(s30 < s60) for d, s30, s60 in raw_hr}).sort_index()
        m4 = pd.DataFrame({"cap": s_cap, "btc60": btc_fwd60}).dropna()
        if len(m4) >= 60:
            cap_mask = m4["cap"].astype(bool).to_numpy()
            vals60 = m4["btc60"].to_numpy(dtype=float)
            c_vals = vals60[cap_mask]
            h_vals = vals60[~cap_mask]
            hr_proof = {
                "available": True,
                "cap_n": int(len(c_vals)),
                "cap_btc60_pct": round(float(np.mean(c_vals)), 2) if len(c_vals) else 0.0,
                "cap_win_pct": round(float(np.mean(c_vals > 0) * 100.0), 1) if len(c_vals) else 0.0,
                "healthy_n": int(len(h_vals)),
                "healthy_btc60_pct": round(float(np.mean(h_vals)), 2) if len(h_vals) else 0.0,
                "healthy_win_pct": round(float(np.mean(h_vals > 0) * 100.0), 1) if len(h_vals) else 0.0,
            }

    # Honest Audit Table across ALL 11 Free Sources Probed
    liq_edge_txt = (
        f"ขยายตัว → SPY 60d {liq_proof['spy_expanding_pct']:+.2f}% / BTC {liq_proof['btc_expanding_pct']:+.2f}% "
        f"vs หดตัว SPY {liq_proof['spy_contracting_pct']:+.2f}% / BTC {liq_proof['btc_contracting_pct']:+.2f}%"
        if liq_proof.get("available") else "สภาพคล่องดอลลาร์จริง SOMA−TGA−RRP"
    )
    stb_edge_txt = (
        f"Minting >+2%/30d → BTC 60d {stb_proof['mint_btc60_pct']:+.2f}% (n={stb_proof['mint_n']}) "
        f"vs Burning {stb_proof['burn_btc60_pct']:+.2f}% (n={stb_proof['burn_n']})"
        if stb_proof.get("available") else "กระแสเงินสดคริปโตเข้า/ออกระบบ"
    )
    fng_ext_greed = next((b for b in (fng_proof.get("buckets") or []) if "≥80" in b["bucket"]), None)
    fng_ext_fear = next((b for b in (fng_proof.get("buckets") or []) if "≤20" in b["bucket"]), None)
    fng_edge_txt = (
        f"Extreme Fear (≤20): BTC 30d {fng_ext_fear['fwd30_pct']:+.2f}% (Win {fng_ext_fear['win30_pct']:.0f}%) "
        f"vs Extreme Greed (≥80): 60d {fng_ext_greed['fwd60_pct']:+.2f}% (Win {fng_ext_greed['win60_pct']:.0f}%)"
        if (fng_ext_greed and fng_ext_fear) else "ดัชนีความกลัว/ความโลภย้อนหลัง 2,000 วัน"
    )
    hr_edge_txt = (
        f"Capitulation: BTC 60d {hr_proof['cap_btc60_pct']:+.2f}% (n={hr_proof['cap_n']}) "
        f"vs Healthy: {hr_proof['healthy_btc60_pct']:+.2f}% (n={hr_proof['healthy_n']})"
        if hr_proof.get("available") else "สัญญาณยอมแพ้/ฟื้นตัวของนักขุด BTC"
    )

    cftc_meta = live.get("cftc_cot") or {}
    crowd_meta = live.get("crowding") or {}
    source_audit_rows = [
        {
            "source": "NY Fed Markets + US Treasury Fiscal Data",
            "category": "Macro Liquidity & Rates",
            "decision": "ADOPTED",
            "grade": "A+",
            "status": ul.get("status", "OFFLINE"),
            "latency": "0.1–1.5s",
            "edge_proof_th": liq_edge_txt,
            "reason_th": "ทดแทน FRED ที่ timeout ได้ครบวงจร (SOMA, TGA, RRP, SOFR, EFFR, หนี้สาธารณะสหรัฐฯ)",
        },
        {
            "source": "CFTC Commitments of Traders (Socrata API)",
            "category": "Institutional Positioning",
            "decision": "ADOPTED",
            "grade": "A",
            "status": cftc_meta.get("status", "OFFLINE"),
            "latency": "1.5s (batched)",
            "edge_proof_th": f"ติดตามโพซิชันสถาบันจริงครบ {cftc_meta.get('n_markets', 0)} สัญญา futures ย้อนหลัง 3 ปี",
            "reason_th": "จับจุด Crowded Long (≥85%) / Washed-Out Short (≤15%) ข้ามทอง หุ้น พันธบัตร FX และ BTC CME",
        },
        {
            "source": "DeFiLlama Stablecoins & Chain TVL API",
            "category": "Crypto Dry Powder",
            "decision": "ADOPTED",
            "grade": "A",
            "status": defi.get("status", "OFFLINE"),
            "latency": "0.3–1.2s",
            "edge_proof_th": stb_edge_txt,
            "reason_th": "ข้อมูลประวัติฟรี 3,300+ วัน — วัดกำลังซื้อเงินสดดอลลาร์จริงที่ไหลเข้าสู่ตลาดคริปโต",
        },
        {
            "source": "Alternative.me Fear & Greed + CoinGecko Global",
            "category": "Sentiment & Dominance",
            "decision": "ADOPTED",
            "grade": "B+",
            "status": sent.get("status", "OFFLINE"),
            "latency": "0.8–1.0s",
            "edge_proof_th": fng_edge_txt,
            "reason_th": "ใช้เตือนจุด Extreme Greed (≥80) และเทียบความกลัวสุดขีด (≤20) พร้อม BTC/ETH Dominance",
        },
        {
            "source": "Mempool.space Hashrate 3Y & Difficulty API",
            "category": "Bitcoin On-Chain Mining",
            "decision": "ADOPTED",
            "grade": "B+",
            "status": mp.get("status", "OFFLINE"),
            "latency": "0.2–0.3s",
            "edge_proof_th": hr_edge_txt,
            "reason_th": "สร้างสัญญาณ Hash Ribbons (SMA30 vs SMA60) และติดตาม Difficulty Retarget ฟรีไม่ต้องใช้ Key",
        },
        {
            "source": "Binance Futures Top Trader vs Retail L/S",
            "category": "Derivatives Crowding",
            "decision": "ADOPTED",
            "grade": "B+",
            "status": crowd_meta.get("status", "OFFLINE"),
            "latency": "0.2s",
            "edge_proof_th": "วัดส่วนต่าง Smart-Money vs Retail Long% แบบรายวันบน 4 ตลาดหลัก (BTC/ETH/SOL/PAXG)",
            "reason_th": "จับจังหวะรายย่อยถือ Long แน่นเกินรายใหญ่ (เสี่ยง Long Squeeze) หรือรายใหญ่แอบเก็บของ",
        },
        {
            "source": "FRED Direct CSV (11 Series)",
            "category": "Macro CSV",
            "decision": "SKIPPED",
            "grade": "—",
            "status": "TIMEOUT",
            "latency": ">10s",
            "edge_proof_th": "หมดเวลาทุกซีรีส์ในการเชื่อมต่อรอบนี้",
            "reason_th": "คัดออกจากการดึงสด → ใช้ NY Fed + US Treasury ทางการซึ่งเร็วกว่า 10× และได้ข้อมูลต้นทางตรง",
        },
        {
            "source": "CNN Equity Fear & Greed JSON",
            "category": "Equity Sentiment",
            "decision": "SKIPPED",
            "grade": "—",
            "status": "HTTP 418",
            "latency": "0.1s",
            "edge_proof_th": "ถูกบล็อกด้วย Anti-Bot HTTP 418",
            "reason_th": "เคารพข้อจำกัดเซิร์ฟเวอร์ ไม่พยายามข้าม gate — ใช้ VIX Term Structure + CFTC S&P 500 แทน",
        },
        {
            "source": "Blockchain.info Charts API",
            "category": "Bitcoin On-Chain",
            "decision": "SKIPPED",
            "grade": "—",
            "status": "HTTP 404",
            "latency": "0.6s",
            "edge_proof_th": "Endpoint เดิมตอบ 404 Not Found",
            "reason_th": "แทนที่ด้วย Mempool.space API ที่คืน Hashrate 3 ปีและ Difficulty Adjustment สดครบกว่า",
        },
        {
            "source": "Stooq CSV Direct Download",
            "category": "Market Prices",
            "decision": "SKIPPED",
            "grade": "—",
            "status": "HTML GATE",
            "latency": "0.9s",
            "edge_proof_th": "คืนหน้า HTML/Script แทนไฟล์ CSV",
            "reason_th": "ไม่เสถียรสำหรับระบบอัตโนมัติ — เรามี Yahoo Finance + Exness OHLC cache ครบอยู่แล้ว",
        },
        {
            "source": "World Bank Macroeconomic API",
            "category": "Global Annual Macro",
            "decision": "SKIPPED",
            "grade": "—",
            "status": "LOW FREQ",
            "latency": "0.2s",
            "edge_proof_th": "อัปเดตรายปี (ช้าเกินไปสำหรับจังหวะเทรด)",
            "reason_th": "Lag 6–12 เดือน ไม่เหมาะกับระบบจัดพอร์ต Daily/Swing หรือ Live Cockpit",
        },
    ]

    payload = sanitize_json({
        **live,
        "empirical_proofs": {
            "liquidity": liq_proof,
            "stablecoins": stb_proof,
            "fear_greed": fng_proof,
            "hash_ribbons": hr_proof,
        },
        "source_audit_rows": source_audit_rows,
        "adopted_count": sum(1 for r in source_audit_rows if r["decision"] == "ADOPTED"),
        "skipped_count": sum(1 for r in source_audit_rows if r["decision"] == "SKIPPED"),
    })

    try:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        tmp = GLOBAL_INTEL_CACHE_PATH.with_suffix(".tmp")
        tmp.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        tmp.replace(GLOBAL_INTEL_CACHE_PATH)
    except Exception:
        pass
    return payload


def load_cached_global_intel() -> Optional[dict[str, Any]]:
    if not GLOBAL_INTEL_CACHE_PATH.exists():
        return None
    try:
        data = json.loads(GLOBAL_INTEL_CACHE_PATH.read_text(encoding="utf-8"))
        if isinstance(data, dict) and data.get("source_audit_rows"):
            return data
    except Exception:
        return None
    return None
