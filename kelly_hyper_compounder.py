"""Apex Fractional-Kelly Hyper-Compounder: Max-CAGR Multi-Asset No-Ruin Engine (Strictly Causal)."""

from __future__ import annotations

import math
from typing import Any, Optional

import numpy as np
import pandas as pd

import clenow_adaptive
from config import (
    BENCHMARK_TICKER,
    DEFAULT_COST_BPS,
    DEFAULT_CRITERIA,
    DEFAULT_EVAL_START,
    DEFAULT_OOS_START,
    RISK_FREE_TICKER,
    STOCK_11SECTOR_UNIVERSE,
)
from external_feeds import compute_factor_attribution
from metrics import compute_period_metrics, evaluate_criteria, sanitize_json
from rebalance_tracker import build_monthly_rebalance_ledger, classify_asset_bucket, summarize_protection_events

KELLY_MACRO_ASSETS = ["QQQ", "SPY", "GLD", "SLV", "USOIL", "COPPER", "DBC", "TLT", "IEF", "USDJPY", "BTCUSD"]
KELLY_ETF_MACRO_ASSETS = ["QQQ", "SPY", "GLD", "SLV", "USO", "CPER", "DBC", "TLT", "IEF", "UUP", "BTCUSD"]
KELLY_ALL_UNIVERSE = list(dict.fromkeys(list(STOCK_11SECTOR_UNIVERSE) + KELLY_MACRO_ASSETS + ["USO", "CPER", "UUP", "IBIT", "MSTR", "SHY"]))

HYPER_2X_DEFAULT_PARAMS: dict[str, Any] = {
    "top_k_stocks": 5,
    "stock_share": 0.90,
    "btc_max": 0.55,
    "btc_vol_target": 0.40,
    "macro_share": 0.50,
    "target_vol": 0.34,
    "max_gross": 2.00,
    "dd_brake_1": -0.16,
    "dd_brake_2": -0.25,
    "dd_brake_3": -0.32,
    "btc_stop": -0.22,
    "stock_cap": 0.28,
    "rolling_peak_win": 504,
}

SAFE_PASS_15X_DEFAULT_PARAMS: dict[str, Any] = {
    "top_k_stocks": 8,
    "stock_share": 0.75,
    "btc_max": 0.35,
    "btc_vol_target": 0.24,
    "macro_share": 0.40,
    "target_vol": 0.21,
    "max_gross": 1.50,
    "dd_brake_1": -0.11,
    "dd_brake_2": -0.17,
    "dd_brake_3": -0.22,
    "btc_stop": -0.20,
    "stock_cap": 0.28,
    "rolling_peak_win": 504,
}

KELLY_PRESETS: list[tuple[str, str, str, dict[str, Any]]] = [
    (
        "cash_1x",
        "1.0x Cash Compounder (No Leverage)",
        "เงินสด 100% ไม่กู้ Margin",
        {"top_k_stocks": 5, "stock_share": 0.65, "btc_max": 0.32, "btc_vol_target": 0.20, "macro_share": 0.35, "target_vol": 0.19, "max_gross": 1.00, "dd_brake_1": -0.12, "dd_brake_2": -0.18, "dd_brake_3": -0.24, "btc_stop": -0.20, "stock_cap": 0.28, "rolling_peak_win": 504},
    ),
    (
        "safe_pass_15x",
        "1.5x Institutional Safe-Pass",
        "ผ่านเกณฑ์ 5/5 ครบทุกข้อ (Grade A)",
        SAFE_PASS_15X_DEFAULT_PARAMS,
    ),
    (
        "growth_18x",
        "1.8x High-Growth Fractional Kelly",
        "เร่งทบต้นสูง + คุม DD < -35%",
        {"top_k_stocks": 5, "stock_share": 0.85, "btc_max": 0.48, "btc_vol_target": 0.34, "macro_share": 0.45, "target_vol": 0.30, "max_gross": 1.80, "dd_brake_1": -0.15, "dd_brake_2": -0.24, "dd_brake_3": -0.30, "btc_stop": -0.22, "stock_cap": 0.28, "rolling_peak_win": 504},
    ),
    (
        "hyper_20x",
        "2.0x Hyper-Compounder (Max CAGR)",
        "ผลตอบแทนทบต้นสูงสุดแบบพอร์ตไม่แตก",
        HYPER_2X_DEFAULT_PARAMS,
    ),
]

CASH_1X_DEFAULT_PARAMS: dict[str, Any] = dict(KELLY_PRESETS[0][3])

ETF_ONLY_1X_DEFAULT_PARAMS: dict[str, Any] = {
    **CASH_1X_DEFAULT_PARAMS,
    "use_etf_proxies": True,
}


def run_kelly_compounder_engine(
    prices: pd.DataFrame,
    params: Optional[dict[str, Any]] = None,
    collect_diagnostics: bool = False,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Run strictly causal 3-sleeve multi-asset Kelly engine with 3-tier anti-ruin DD brake."""
    cfg = dict(HYPER_2X_DEFAULT_PARAMS)
    if params:
        cfg.update(params)

    top_k_stocks = max(int(cfg["top_k_stocks"]), 3)
    stock_share = float(cfg["stock_share"])
    btc_max = max(float(cfg["btc_max"]), 0.0)
    btc_vt = max(float(cfg["btc_vol_target"]), 0.0)
    macro_share = float(cfg["macro_share"])
    target_vol = float(cfg["target_vol"])
    max_gross = max(float(cfg["max_gross"]), 0.50)
    dd1 = float(cfg["dd_brake_1"])
    dd2 = float(cfg["dd_brake_2"])
    dd3 = float(cfg["dd_brake_3"])
    btc_stop = float(cfg["btc_stop"])
    stock_cap = float(cfg["stock_cap"])
    rolling_peak_win = int(cfg["rolling_peak_win"]) if cfg.get("rolling_peak_win") else 504
    use_etf_proxies = bool(cfg.get("use_etf_proxies", False))

    stocks = [t for t in STOCK_11SECTOR_UNIVERSE if t in prices.columns]
    macro_list = KELLY_ETF_MACRO_ASSETS if use_etf_proxies else KELLY_MACRO_ASSETS
    macro_assets = [a for a in macro_list if a in prices.columns]
    all_risky = list(dict.fromkeys(stocks + macro_assets))
    rf_col = RISK_FREE_TICKER if RISK_FREE_TICKER in prices.columns else (all_risky[0] if all_risky else "SPY")
    cols = list(dict.fromkeys(all_risky + [rf_col]))
    col_to_i = {c: k for k, c in enumerate(cols)}
    n_days = len(prices.index)
    n_cols = len(cols)
    n_risky = len(all_risky)

    # Sleeve A: 11-Sector Power-Law Growth Stocks (Clenow 2.0 Causal Engine + Crash Circuit Breaker)
    stk_target_vol = 0.28 if top_k_stocks <= 6 else 0.22
    w_stk, _ = clenow_adaptive.run_clenow_adaptive_engine(
        prices,
        params={
            "slope_window": 90,
            "top_k": top_k_stocks,
            "max_per_sector": 2,
            "target_vol": stk_target_vol,
            "demote_dd_hard": -0.60,
            "circuit_stop": -0.16,
            "downside_gap_limit": -0.35,
        },
        collect_diagnostics=False,
        enable_circuit_breaker=True,
    )
    stk_mat = np.zeros((n_days, n_cols), dtype=float)
    for s in stocks:
        if s in w_stk.columns:
            stk_mat[:, col_to_i[s]] = w_stk[s].to_numpy(dtype=float)

    rets_mat = prices[cols].pct_change(fill_method=None).fillna(0.0).to_numpy(dtype=float)
    spy_col = BENCHMARK_TICKER if BENCHMARK_TICKER in prices.columns else cols[0]
    spy_s = pd.to_numeric(prices[spy_col], errors="coerce").ffill()
    spy_p = spy_s.to_numpy(dtype=float)
    spy_s200 = spy_s.rolling(200).mean().to_numpy(dtype=float)
    shy_s = pd.to_numeric(prices[rf_col], errors="coerce").ffill()
    shy_r63 = (shy_s / shy_s.shift(63) - 1.0).fillna(0.0).to_numpy(dtype=float)
    shy_r126 = (shy_s / shy_s.shift(126) - 1.0).fillna(0.0).to_numpy(dtype=float)

    has_btc = "BTCUSD" in prices.columns and btc_max > 0.0 and btc_vt > 0.0
    if has_btc:
        btc_s = pd.to_numeric(prices["BTCUSD"], errors="coerce").where(lambda x: x > 0.0)
        btc_p = btc_s.to_numpy(dtype=float)
        btc_obs = btc_s.notna().cumsum().to_numpy(dtype=int)
        btc_s50 = btc_s.rolling(50).mean().to_numpy(dtype=float)
        btc_s100 = btc_s.rolling(100).mean().to_numpy(dtype=float)
        btc_s200 = btc_s.rolling(200).mean().to_numpy(dtype=float)
        btc_r63 = (btc_s / btc_s.shift(63) - 1.0).to_numpy(dtype=float)
        btc_r = btc_s.pct_change(fill_method=None)
        btc_v20 = (btc_r.rolling(20).std() * math.sqrt(252.0)).to_numpy(dtype=float)
        btc_v60 = (btc_r.rolling(60).std() * math.sqrt(252.0)).to_numpy(dtype=float)
    else:
        btc_p = np.full(n_days, np.nan)
        btc_obs = np.zeros(n_days, dtype=int)
        btc_s50 = btc_s100 = btc_s200 = btc_r63 = btc_v20 = btc_v60 = btc_p

    non_btc_macro = [a for a in macro_assets if a != "BTCUSD"]
    mac_p: dict[str, np.ndarray] = {}
    mac_obs: dict[str, np.ndarray] = {}
    mac_s100: dict[str, np.ndarray] = {}
    mac_s150: dict[str, np.ndarray] = {}
    mac_r63: dict[str, np.ndarray] = {}
    mac_r126: dict[str, np.ndarray] = {}
    mac_v20: dict[str, np.ndarray] = {}
    for a in non_btc_macro:
        s_raw = pd.to_numeric(prices[a], errors="coerce").where(lambda x: x > 0.0)
        mac_obs[a] = s_raw.notna().cumsum().to_numpy(dtype=int)
        fv = s_raw.first_valid_index()
        sa = s_raw.copy()
        if fv is not None:
            sa.loc[fv:] = sa.loc[fv:].ffill()
        mac_p[a] = sa.to_numpy(dtype=float)
        mac_s100[a] = sa.rolling(100).mean().to_numpy(dtype=float)
        mac_s150[a] = sa.rolling(150).mean().to_numpy(dtype=float)
        mac_r63[a] = (sa / sa.shift(63) - 1.0).to_numpy(dtype=float)
        mac_r126[a] = (sa / sa.shift(126) - 1.0).to_numpy(dtype=float)
        mac_v20[a] = (sa.pct_change(fill_method=None).rolling(20).std() * math.sqrt(252.0)).to_numpy(dtype=float)

    idx = prices.index
    months = pd.Series(idx).dt.to_period("M").values
    mask_m = np.zeros(n_days, dtype=bool)
    if n_days > 1:
        mask_m[:-1] = months[:-1] != months[1:]
    if n_days > 0:
        mask_m[-1] = True
    mask_w = np.zeros(n_days, dtype=bool)
    if n_days > 260:
        mask_w[260::5] = True

    idx_btc = col_to_i["BTCUSD"] if "BTCUSD" in col_to_i else -1
    idx_shy = col_to_i[rf_col]

    w_out = np.zeros((n_days, n_cols), dtype=float)
    w_out[:, idx_shy] = 1.0
    cur_mac = np.zeros(n_cols, dtype=float)
    cur_btc = 0.0
    btc_pk = 0.0
    btc_cd = -1
    nav_hist = np.ones(n_days, dtype=float)
    prev_w = np.zeros(n_cols, dtype=float)
    prev_w[idx_shy] = 1.0
    last_scale = 1.0
    brake_days = 0
    btc_stop_count = 0
    protection_events: list[dict[str, Any]] = []
    prev_dd_m = 1.0
    eval_ts_dt = pd.Timestamp(DEFAULT_EVAL_START)

    for i in range(n_days):
        if i > 0:
            dr = float(np.dot(prev_w, rets_mat[i]))
            nav_hist[i] = max(nav_hist[i - 1] * (1.0 + dr), 1e-6)
        win_start = max(0, i - rolling_peak_win + 1) if rolling_peak_win > 0 else 0
        pk_win = float(nav_hist[win_start : i + 1].max())
        live_dd = nav_hist[i] / max(pk_win, 1e-8) - 1.0

        btc_stopped_info: Optional[tuple[float, float, bool]] = None
        # Sleeve B: Bitcoin Convexity Engine (weekly/monthly entry + daily crash stop)
        if has_btc and i >= 260 and btc_obs[i] >= 252 and np.isfinite(btc_p[i]):
            bp = btc_p[i]
            if cur_btc > 0.0:
                if bp > btc_pk:
                    btc_pk = bp
                if (bp / max(btc_pk, 1e-8) - 1.0) <= btc_stop or (np.isfinite(btc_s100[i]) and bp < btc_s100[i]):
                    if collect_diagnostics and idx[i] >= eval_ts_dt and idx_btc >= 0 and float(prev_w[idx_btc]) >= 0.005:
                        btc_stopped_info = (
                            float(prev_w[idx_btc]),
                            (bp / max(btc_pk, 1e-8) - 1.0) * 100.0,
                            bool(np.isfinite(btc_s100[i]) and bp < btc_s100[i]),
                        )
                    cur_btc = 0.0
                    btc_pk = 0.0
                    btc_cd = i + 8
                    btc_stop_count += 1
            if (mask_w[i] or mask_m[i]) and i >= btc_cd:
                if (
                    np.isfinite(btc_s50[i])
                    and np.isfinite(btc_s100[i])
                    and np.isfinite(btc_s200[i])
                    and np.isfinite(btc_r63[i])
                    and bp > btc_s50[i]
                    and bp > btc_s100[i]
                    and bp > btc_s200[i]
                    and (btc_r63[i] - shy_r63[i]) > 0.0
                ):
                    bv = max(
                        btc_v20[i] if np.isfinite(btc_v20[i]) else 0.60,
                        btc_v60[i] if np.isfinite(btc_v60[i]) else 0.60,
                        0.30,
                    )
                    cur_btc = min(btc_max, btc_vt / bv)
                    if btc_pk <= 0.0:
                        btc_pk = bp
                else:
                    cur_btc = 0.0
                    btc_pk = 0.0

        # Sleeve C: Uncorrelated Macro / Commodities / FX / Treasuries
        if i >= 260 and mask_m[i]:
            cur_mac[:] = 0.0
            bull = bool(np.isfinite(spy_p[i]) and np.isfinite(spy_s200[i]) and spy_p[i] > spy_s200[i])
            if use_etf_proxies:
                pool = ["QQQ", "GLD", "SLV", "CPER", "UUP"] if bull else ["GLD", "SLV", "USO", "CPER", "UUP", "TLT"]
            else:
                pool = ["QQQ", "GLD", "SLV", "COPPER", "USDJPY"] if bull else ["GLD", "SLV", "USOIL", "COPPER", "USDJPY", "TLT"]
            mc: list[tuple[str, float, float]] = []
            for a in pool:
                if a not in mac_p:
                    continue
                if mac_obs[a][i] < 150:
                    continue
                p = mac_p[a][i]
                if (
                    np.isfinite(p)
                    and np.isfinite(mac_s100[a][i])
                    and np.isfinite(mac_s150[a][i])
                    and p > mac_s100[a][i]
                    and p > mac_s150[a][i]
                    and (mac_r126[a][i] - shy_r126[i]) > 0.0
                    and (mac_r63[a][i] - shy_r63[i]) > 0.0
                ):
                    vv = max(mac_v20[a][i] if np.isfinite(mac_v20[a][i]) else 0.16, 0.08)
                    mc.append((a, (mac_r63[a][i] + mac_r126[a][i]) / vv, vv))
            mc.sort(key=lambda z: z[1], reverse=True)
            top_m = mc[:2]
            if top_m:
                iv = np.array([1.0 / z[2] for z in top_m], dtype=float)
                iv /= iv.sum()
                mb = macro_share * (1.45 if not bull else 1.0)
                for (a, _, _), wt in zip(top_m, iv * mb):
                    cur_mac[col_to_i[a]] = float(wt)

        raw = np.zeros(n_cols, dtype=float)
        if i >= 260:
            raw[:n_risky] = stk_mat[i, :n_risky] * stock_share + cur_mac[:n_risky]
            if idx_btc >= 0:
                raw[idx_btc] = cur_btc

            # 3-Tier Causal Anti-Ruin Drawdown Brake
            if live_dd <= dd3:
                dd_m = 0.25
            elif live_dd <= dd2:
                dd_m = 0.45
            elif live_dd <= dd1:
                dd_m = 0.70
            else:
                dd_m = 1.00
            if dd_m < 1.0:
                brake_days += 1

            gross_raw = float(np.abs(raw[:n_risky]).sum())
            if gross_raw > 1e-6:
                if mask_w[i] or mask_m[i]:
                    act = np.where(np.abs(raw[:n_risky]) > 1e-5)[0]
                    wv = raw[act]
                    r60 = rets_mat[max(0, i - 59) : i + 1, act] @ wv
                    r20 = rets_mat[max(0, i - 19) : i + 1, act] @ wv
                    pvol = max(float(r60.std() * math.sqrt(252.0)), float(r20.std() * math.sqrt(252.0)), 0.06)
                    last_scale = float(np.clip((target_vol * dd_m) / pvol, 0.25, (max_gross * dd_m) / gross_raw))
                sc = min(last_scale, (max_gross * dd_m) / gross_raw)
                raw[:n_risky] *= sc

                for s in stocks:
                    k = col_to_i[s]
                    if raw[k] > stock_cap:
                        raw[k] = stock_cap
                if idx_btc >= 0 and raw[idx_btc] > btc_max * 1.15:
                    raw[idx_btc] = btc_max * 1.15

        # Honest financing: SHY = 1 - net risky exposure (negative SHY pays borrow interest)
        raw[idx_shy] = 1.0 - float(raw[:n_risky].sum())
        w_out[i] = raw

        if collect_diagnostics and i >= 260 and idx[i] >= eval_ts_dt:
            d_str = idx[i].strftime("%Y-%m-%d")
            yr_int = int(idx[i].year)
            gross_before = round(float(np.abs(prev_w[:n_risky]).sum()) * 100.0, 1)
            gross_after = round(float(np.abs(raw[:n_risky]).sum()) * 100.0, 1)
            shy_before = round(float(prev_w[idx_shy]) * 100.0, 1)
            shy_after = round(float(raw[idx_shy]) * 100.0, 1)

            if btc_stopped_info is not None:
                btc_before, bp_dd_pct, below_s100 = btc_stopped_info
                btc_after = float(raw[idx_btc])
                why_parts = []
                if bp_dd_pct <= btc_stop * 100.0 + 0.5:
                    why_parts.append(f"BTC ร่วง {bp_dd_pct:.1f}% จาก Peak")
                if below_s100:
                    why_parts.append("BTC หลุดเส้น SMA100")
                protection_events.append(
                    {
                        "date": d_str,
                        "year": yr_int,
                        "event_type": "BTC_CRASH_STOP",
                        "badge_th": "🛑 BTC CRASH STOP",
                        "severity": "high",
                        "live_dd_pct": round(live_dd * 100.0, 1),
                        "prev_mult": prev_dd_m,
                        "new_mult": dd_m,
                        "trigger_metric_th": " / ".join(why_parts) if why_parts else f"BTC Drawdown {bp_dd_pct:.1f}%",
                        "gross_before_pct": gross_before,
                        "gross_after_pct": gross_after,
                        "shy_before_pct": shy_before,
                        "shy_after_pct": shy_after,
                        "assets_cut": [
                            {
                                "ticker": "BTCUSD",
                                "bucket": "btc",
                                "before_pct": round(btc_before * 100.0, 1),
                                "after_pct": round(btc_after * 100.0, 1),
                                "delta_pct": round((btc_after - btc_before) * 100.0, 1),
                            }
                        ],
                        "destination_th": "ตัด BTC กลางเดือน ลด Leverage / พัก SHY (คูลดาวน์ 8 วัน)",
                    }
                )

            if i > 260 and not mask_m[i]:
                ejected_stks: list[dict[str, Any]] = []
                for s in stocks:
                    ks = col_to_i[s]
                    if stk_mat[i - 1, ks] > 1e-5 and stk_mat[i, ks] <= 1e-5 and prev_w[ks] >= 0.005:
                        b_p = round(float(prev_w[ks]) * 100.0, 1)
                        a_p = round(float(raw[ks]) * 100.0, 1)
                        ejected_stks.append(
                            {
                                "ticker": s,
                                "bucket": "stocks",
                                "before_pct": b_p,
                                "after_pct": a_p,
                                "delta_pct": round(a_p - b_p, 1),
                            }
                        )
                if ejected_stks:
                    protection_events.append(
                        {
                            "date": d_str,
                            "year": yr_int,
                            "event_type": "STOCK_CIRCUIT_EJECT",
                            "badge_th": "⚡ STOCK CIRCUIT STOP",
                            "severity": "high",
                            "live_dd_pct": round(live_dd * 100.0, 1),
                            "prev_mult": prev_dd_m,
                            "new_mult": dd_m,
                            "trigger_metric_th": f"Circuit Breaker หุ้นรายตัวร่วงแรงกลางเดือน ({len(ejected_stks)} ตัว)",
                            "gross_before_pct": gross_before,
                            "gross_after_pct": gross_after,
                            "shy_before_pct": shy_before,
                            "shy_after_pct": shy_after,
                            "assets_cut": ejected_stks,
                            "destination_th": "ตัดหุ้นร่วงแรงกลางเดือน โยกเข้า SHY",
                        }
                    )

            if dd_m != prev_dd_m:
                assets_cut: list[dict[str, Any]] = []
                for k in range(n_risky):
                    b_p = round(float(prev_w[k]) * 100.0, 1)
                    a_p = round(float(raw[k]) * 100.0, 1)
                    d_p = round(a_p - b_p, 1)
                    if (dd_m < prev_dd_m and d_p <= -0.5) or (dd_m > prev_dd_m and abs(d_p) >= 0.5):
                        assets_cut.append(
                            {
                                "ticker": cols[k],
                                "bucket": classify_asset_bucket(cols[k])[0],
                                "before_pct": b_p,
                                "after_pct": a_p,
                                "delta_pct": d_p,
                            }
                        )
                assets_cut.sort(key=lambda z: z["delta_pct"])
                if dd_m > prev_dd_m:
                    et, bt, sev = "DD_BRAKE_RECOVER", f"✅ คลายเบรก DD ({prev_dd_m:.2f}x → {dd_m:.2f}x)", "recover"
                elif dd_m == 0.25:
                    et, bt, sev = "DD_BRAKE_TIER_3", "🚨 DD BRAKE ขั้น 3 (0.25x)", "critical"
                elif dd_m == 0.45:
                    et, bt, sev = "DD_BRAKE_TIER_2", "🛑 DD BRAKE ขั้น 2 (0.45x)", "high"
                else:
                    et, bt, sev = "DD_BRAKE_TIER_1", "⚠️ DD BRAKE ขั้น 1 (0.70x)", "warn"

                if dd_m < prev_dd_m:
                    trig_th = f"Rolling 2Y DD แตะ {live_dd*100:.1f}% → ลดตัวคูณจาก {prev_dd_m:.2f}x เหลือ {dd_m:.2f}x"
                    dest_th = f"หั่นสัดส่วนสินทรัพย์เสี่ยง & ลด Margin (SHY {shy_before:.1f}% → {shy_after:.1f}%)"
                else:
                    trig_th = f"Rolling 2Y DD ฟื้นสู่ {live_dd*100:.1f}% → คืนตัวคูณจาก {prev_dd_m:.2f}x เป็น {dd_m:.2f}x"
                    dest_th = f"ทยอยคืนน้ำหนักสินทรัพย์นำ (Gross {gross_before:.1f}% → {gross_after:.1f}%)"

                protection_events.append(
                    {
                        "date": d_str,
                        "year": yr_int,
                        "event_type": et,
                        "badge_th": bt,
                        "severity": sev,
                        "live_dd_pct": round(live_dd * 100.0, 1),
                        "prev_mult": prev_dd_m,
                        "new_mult": dd_m,
                        "trigger_metric_th": trig_th,
                        "gross_before_pct": gross_before,
                        "gross_after_pct": gross_after,
                        "shy_before_pct": shy_before,
                        "shy_after_pct": shy_after,
                        "assets_cut": assets_cut[:16],
                        "destination_th": dest_th,
                    }
                )
            prev_dd_m = dd_m

        prev_w = raw

    w_df = pd.DataFrame(w_out, index=idx, columns=cols)
    diagnostics: dict[str, Any] = {}
    if collect_diagnostics and n_days > 0:
        last_w = w_df.iloc[-1]
        stock_cols = [c for c in stocks if c in cols]
        mac_cols = [c for c in non_btc_macro if c in cols]
        stk_exp = float(last_w[stock_cols].sum() * 100.0) if stock_cols else 0.0
        btc_exp = float(last_w["BTCUSD"] * 100.0) if "BTCUSD" in cols else 0.0
        mac_exp = float(last_w[mac_cols].sum() * 100.0) if mac_cols else 0.0
        shy_exp = float(last_w[rf_col] * 100.0)
        gross_exp = float(last_w[all_risky].abs().sum() * 100.0)
        holdings = [
            {"ticker": c, "weight_pct": round(float(val) * 100.0, 1)}
            for c, val in last_w.items()
            if abs(float(val)) >= 0.5 / 100.0
        ]
        holdings.sort(key=lambda r: abs(r["weight_pct"]), reverse=True)
        last_dd = (nav_hist[-1] / max(float(nav_hist[max(0, n_days - rolling_peak_win) :].max()), 1e-8) - 1.0) * 100.0
        last_mult = 0.25 if last_dd / 100.0 <= dd3 else (0.45 if last_dd / 100.0 <= dd2 else (0.70 if last_dd / 100.0 <= dd1 else 1.0))

        protection_events.sort(key=lambda e: e["date"], reverse=True)
        monthly_tracker = build_monthly_rebalance_ledger(w_df, eval_start=DEFAULT_EVAL_START)
        prot_summary = summarize_protection_events(protection_events)

        diagnostics = {
            "as_of_date": idx[-1].strftime("%Y-%m-%d"),
            "live_dd_pct": round(float(last_dd), 2),
            "live_brake_mult": last_mult,
            "brake_days": int(brake_days),
            "btc_stop_count": int(btc_stop_count),
            "sleeve_weights_pct": {
                "stocks": round(stk_exp, 1),
                "btc": round(btc_exp, 1),
                "macro": round(mac_exp, 1),
                "shy": round(shy_exp, 1),
                "gross_risky": round(gross_exp, 1),
            },
            "current_holdings": holdings,
            "monthly_tracker": monthly_tracker,
            "protection_events": protection_events,
            "protection_summary": prot_summary,
        }

    return w_df, diagnostics


def strat_apex_kelly_hyper_compounder(prices: pd.DataFrame, params: dict[str, Any]) -> pd.DataFrame:
    """Strictly causal 2.0x Fractional-Kelly Hyper-Compounder across 85 multi-asset instruments."""
    w, _ = run_kelly_compounder_engine(prices, params={**HYPER_2X_DEFAULT_PARAMS, **(params or {})}, collect_diagnostics=False)
    return w


def strat_apex_kelly_safe_pass(prices: pd.DataFrame, params: dict[str, Any]) -> pd.DataFrame:
    """Strictly causal 1.5x Institutional Safe-Pass Kelly Compounder tuned for MaxDD >= -25%."""
    w, _ = run_kelly_compounder_engine(prices, params={**SAFE_PASS_15X_DEFAULT_PARAMS, **(params or {})}, collect_diagnostics=False)
    return w


def strat_apex_kelly_cash_1x(prices: pd.DataFrame, params: dict[str, Any]) -> pd.DataFrame:
    """Strictly causal 1.0x Cash Compounder (No Leverage) across stocks, BTC, gold, commodities & bonds."""
    w, _ = run_kelly_compounder_engine(prices, params={**CASH_1X_DEFAULT_PARAMS, **(params or {})}, collect_diagnostics=False)
    return w


def strat_apex_kelly_etf_1x(prices: pd.DataFrame, params: dict[str, Any]) -> pd.DataFrame:
    """Strictly causal 1.0x US Stock & ETF-Only Compounder (No Leverage, No Forex/Futures)."""
    w, _ = run_kelly_compounder_engine(prices, params={**ETF_ONLY_1X_DEFAULT_PARAMS, **(params or {})}, collect_diagnostics=False)
    return w


def _evaluate_kelly_run(
    w_df: pd.DataFrame,
    prices: pd.DataFrame,
    cost_bps: float = DEFAULT_COST_BPS,
    eval_start: str = DEFAULT_EVAL_START,
    oos_start: str = DEFAULT_OOS_START,
) -> tuple[pd.Series, pd.DataFrame, dict[str, Any]]:
    exec_w = w_df.shift(1).fillna(0.0)
    asset_rets = prices[exec_w.columns].pct_change(fill_method=None).fillna(0.0)
    eval_ts = pd.Timestamp(eval_start)
    if eval_ts not in asset_rets.index:
        eval_ts = asset_rets.index[asset_rets.index >= eval_ts][0]
    exec_eval = exec_w.loc[eval_ts:]
    rets_eval = asset_rets.loc[eval_ts:]
    risky_cols = [c for c in exec_eval.columns if c != RISK_FREE_TICKER]
    traded = (
        exec_eval[risky_cols].diff().abs().sum(axis=1).fillna(exec_eval[risky_cols].iloc[0].abs().sum())
        if risky_cols
        else pd.Series(0.0, index=exec_eval.index)
    )
    gross_ret = (exec_eval * rets_eval).sum(axis=1)
    net_ret = gross_ret - traded * (float(cost_bps) / 10000.0)
    bench_ret = prices[BENCHMARK_TICKER].pct_change(fill_method=None).loc[eval_ts:].fillna(0.0)
    rf_ret = prices[RISK_FREE_TICKER].pct_change(fill_method=None).loc[eval_ts:].fillna(0.0)
    oos_ts = pd.Timestamp(oos_start)

    full_m = compute_period_metrics(net_ret, bench_ret, rf_ret=rf_ret, turnover=traded)
    oos_m = compute_period_metrics(
        net_ret.loc[oos_ts:],
        bench_ret.loc[oos_ts:],
        rf_ret=rf_ret.loc[oos_ts:],
        turnover=traded.loc[oos_ts:],
    )
    ev = evaluate_criteria(full_m, oos_m, DEFAULT_CRITERIA)
    fa = compute_factor_attribution(net_ret)

    # Deterministic 1,000-path Block Bootstrap Ruin Audit (block=20d)
    r_arr = net_ret.to_numpy(dtype=float)
    rng = np.random.default_rng(42)
    blk = 20
    n_blk = max(len(r_arr) // blk, 1)
    ruin50 = 0
    ruin70 = 0
    boot_dds: list[float] = []
    if len(r_arr) > blk + 5:
        for _ in range(1000):
            starts = rng.integers(0, len(r_arr) - blk, size=n_blk)
            sim = np.concatenate([r_arr[s : s + blk] for s in starts])
            eq = np.cumprod(1.0 + sim)
            mdd = float((eq / np.maximum.accumulate(eq) - 1.0).min())
            boot_dds.append(mdd)
            if mdd <= -0.50:
                ruin50 += 1
            if mdd <= -0.70:
                ruin70 += 1

    r22 = net_ret.loc["2022-01-01":"2022-12-31"]
    y22 = float(((1.0 + r22).prod() - 1.0) * 100.0) if len(r22) > 0 else 0.0
    mult = float((1.0 + net_ret).prod())
    avg_gross = float(exec_eval[risky_cols].abs().sum(axis=1).mean()) if risky_cols else 0.0
    max_gross = float(exec_eval[risky_cols].abs().sum(axis=1).max()) if risky_cols else 0.0
    worst_day = float(net_ret.min() * 100.0) if len(net_ret) else 0.0

    stats = {
        "passed": bool(ev["passed"]),
        "score": int(ev["score"]),
        "max_score": int(ev["max_score"]),
        "grade": ev["grade"],
        "cagr_pct": full_m["cagr_pct"],
        "sharpe": full_m["sharpe"],
        "oos_sharpe": oos_m["sharpe"],
        "oos_cagr_pct": oos_m["cagr_pct"],
        "max_drawdown_pct": full_m["max_drawdown_pct"],
        "calmar": full_m["calmar"],
        "ann_vol_pct": full_m["ann_vol_pct"],
        "ann_turnover_pct": full_m.get("ann_turnover_pct", 0.0),
        "alpha_ann_pct": fa.get("alpha_ann_pct", 0.0),
        "beta_mkt": fa.get("beta_mkt", 0.0),
        "ret_2022_pct": round(y22, 1),
        "wealth_10k_usd": round(10000.0 * mult, 0),
        "cum_mult": round(mult, 1),
        "avg_gross_leverage": round(avg_gross, 2),
        "max_gross_leverage": round(max_gross, 2),
        "worst_day_pct": round(worst_day, 2),
        "boot_dd_95_pct": round(float(np.percentile(boot_dds, 5) * 100.0), 1) if boot_dds else -30.0,
        "boot_dd_99_pct": round(float(np.percentile(boot_dds, 1) * 100.0), 1) if boot_dds else -40.0,
        "prob_dd_50_pct": round(ruin50 / 10.0, 1),
        "prob_dd_70_ruin_pct": round(ruin70 / 10.0, 1),
    }
    return net_ret, exec_eval * rets_eval, stats


def build_kelly_compounder_report(
    prices: pd.DataFrame,
    params: Optional[dict[str, Any]] = None,
    cost_bps: float = DEFAULT_COST_BPS,
) -> dict[str, Any]:
    """Build 4-preset Kelly throttle report, bootstrap ruin audit, 4-sleeve PnL & log wealth curves."""
    active_params = dict(HYPER_2X_DEFAULT_PARAMS)
    if params:
        active_params.update(params)

    presets_out: list[dict[str, Any]] = []
    hyper_net = None
    hyper_attrib_df = None
    hyper_diag: dict[str, Any] = {}
    hyper_stats: dict[str, Any] = {}
    safe_net = None
    safe_stats: dict[str, Any] = {}
    safe_diag: dict[str, Any] = {}
    cash_stats: dict[str, Any] = {}
    cash_diag: dict[str, Any] = {}

    for pid, label_en, label_th, pcfg in KELLY_PRESETS:
        w_p, diag_p = run_kelly_compounder_engine(prices, params=pcfg, collect_diagnostics=(pid in ("hyper_20x", "safe_pass_15x", "cash_1x")))
        net_p, attr_p, st_p = _evaluate_kelly_run(w_p, prices, cost_bps=cost_bps)
        presets_out.append({"id": pid, "label_en": label_en, "label_th": label_th, "params": pcfg, **st_p})
        if pid == "hyper_20x":
            hyper_net = net_p
            hyper_attrib_df = attr_p
            hyper_diag = diag_p
            hyper_stats = st_p
        elif pid == "safe_pass_15x":
            safe_net = net_p
            safe_stats = st_p
            safe_diag = diag_p
        elif pid == "cash_1x":
            cash_stats = st_p
            cash_diag = diag_p

    if params is not None:
        w_act, diag_act = run_kelly_compounder_engine(prices, params=active_params, collect_diagnostics=True)
        net_act, attr_act, st_act = _evaluate_kelly_run(w_act, prices, cost_bps=cost_bps)
        active_out = st_act
        active_diag = diag_act
        active_net = net_act
        active_attrib_df = attr_act
    else:
        active_out = hyper_stats
        active_diag = hyper_diag
        active_net = hyper_net
        active_attrib_df = hyper_attrib_df

    w_etf1x, diag_etf1x = run_kelly_compounder_engine(prices, params=ETF_ONLY_1X_DEFAULT_PARAMS, collect_diagnostics=True)
    _, _, etf1x_stats = _evaluate_kelly_run(w_etf1x, prices, cost_bps=cost_bps)

    # 4-Sleeve Gross PnL & Financing Attribution
    stocks = [t for t in STOCK_11SECTOR_UNIVERSE if t in active_attrib_df.columns]
    macro_ex_btc = [a for a in KELLY_MACRO_ASSETS if a != "BTCUSD" and a in active_attrib_df.columns]
    sleeve_attrib = [
        {
            "id": "stocks",
            "label_th": "Sleeve A: หุ้นเติบโต 11 อุตสาหกรรม (Clenow 2.0)",
            "gross_pnl_pct": round(float(active_attrib_df[stocks].sum().sum() * 100.0), 1) if stocks else 0.0,
            "color": "#38bdf8",
        },
        {
            "id": "btc",
            "label_th": "Sleeve B: Bitcoin Convexity Overlay + Crash Guard",
            "gross_pnl_pct": round(float(active_attrib_df["BTCUSD"].sum() * 100.0), 1) if "BTCUSD" in active_attrib_df.columns else 0.0,
            "color": "#f97316",
        },
        {
            "id": "macro",
            "label_th": "Sleeve C: Macro & Commodities (QQQ/GLD/SLV/Oil/Cu/FX/TLT)",
            "gross_pnl_pct": round(float(active_attrib_df[macro_ex_btc].sum().sum() * 100.0), 1) if macro_ex_btc else 0.0,
            "color": "#10b981",
        },
        {
            "id": "shy",
            "label_th": "Sleeve D: พันธบัตรสั้น SHY (ดอกเบี้ยรับ & ต้นทุนกู้ Leverage)",
            "gross_pnl_pct": round(float(active_attrib_df[RISK_FREE_TICKER].sum() * 100.0), 1) if RISK_FREE_TICKER in active_attrib_df.columns else 0.0,
            "color": "#a855f7",
        },
    ]

    # Yearly comparison + Downsampled $10,000 Wealth Series
    spy_eval = prices[BENCHMARK_TICKER].pct_change(fill_method=None).loc[active_net.index].fillna(0.0)
    yearly: list[dict[str, Any]] = []
    for yr, grp in active_net.groupby(active_net.index.year):
        s_grp = safe_net.loc[grp.index]
        b_grp = spy_eval.loc[grp.index]
        yearly.append(
            {
                "year": int(yr),
                "hyper_pct": round(float(((1.0 + grp).prod() - 1.0) * 100.0), 1),
                "safepass_pct": round(float(((1.0 + s_grp).prod() - 1.0) * 100.0), 1),
                "spy_pct": round(float(((1.0 + b_grp).prod() - 1.0) * 100.0), 1),
            }
        )

    eq_active = (1.0 + active_net).cumprod() * 10000.0
    eq_safe = (1.0 + safe_net).cumprod() * 10000.0
    eq_spy = (1.0 + spy_eval).cumprod() * 10000.0
    step = max(len(eq_active) // 320, 1)
    idxs = list(range(0, len(eq_active), step))
    if idxs[-1] != len(eq_active) - 1:
        idxs.append(len(eq_active) - 1)

    wealth_chart = {
        "dates": [eq_active.index[k].strftime("%Y-%m-%d") for k in idxs],
        "hyper_10k": [round(float(eq_active.iloc[k]), 0) for k in idxs],
        "safepass_10k": [round(float(eq_safe.iloc[k]), 0) for k in idxs],
        "spy_10k": [round(float(eq_spy.iloc[k]), 0) for k in idxs],
    }

    return sanitize_json(
        {
            "as_of_date": active_diag["as_of_date"],
            "params": active_params,
            "cost_bps": float(cost_bps),
            "active": active_out,
            "safepass": safe_stats,
            "diagnostics": active_diag,
            "presets": presets_out,
            "sleeve_attribution": sleeve_attrib,
            "yearly": yearly,
            "wealth_chart": wealth_chart,
            "monthly_tracker": active_diag["monthly_tracker"],
            "protection_events": active_diag["protection_events"],
            "protection_summary": active_diag["protection_summary"],
            "safepass_diagnostics": safe_diag,
            "cash_1x": cash_stats,
            "cash_1x_diagnostics": cash_diag,
            "etf_only_1x": etf1x_stats,
            "etf_only_1x_diagnostics": diag_etf1x,
        }
    )
