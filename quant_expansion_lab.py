"""5-System Institutional Quant Expansion Lab Builders.

Generates 4 compact JSON snapshots (< 350 KB combined) powering:
1. strategy_blender.json    — Custom 2-5 Strategy Blender + FIRE Sequence-of-Returns + Attribution monthly lookup
2. factor_lab.json          — Alphalens-style Cross-Sectional Factor Lab (73 US Stocks + PIT SEC EDGAR)
3. intraday_funding.json    — Intraday 1H ORB/VWAP Engine + Binance Perpetual Funding-Rate Carry Lab
4. survivorship_digest.json — Single-Stock Delisting/Bankruptcy Stress Auditor + Weekly Quant Digest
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
import config
from metrics import sanitize_json
import sec_fundamentals
from strategies import STRATEGIES
import webhook_alerts

DATA_DIR = Path(__file__).resolve().parent / "data"
FUNDING_CACHE_PATH = DATA_DIR / "binance_funding_cache.json"
INTRADAY_CACHE_PATH = DATA_DIR / "intraday_1h_cache.json"


# ------------------------------------------------------------------------------
# 1. Strategy Blender & FIRE Sequence-of-Returns Snapshot
# ------------------------------------------------------------------------------
def _extract_monthly_returns_map(bt: dict[str, Any]) -> dict[str, float]:
    """Extract {YYYY-MM: decimal_return} directly from stored monthly_matrix."""
    out: dict[str, float] = {}
    mm = ((bt.get("metrics") or {}).get("monthly_matrix")) or []
    for row in mm:
        yr = row.get("year")
        months = row.get("months") or []
        if yr is None or not isinstance(months, list):
            continue
        for idx, val in enumerate(months[:12], start=1):
            if val is None or (isinstance(val, float) and math.isnan(val)):
                continue
            out[f"{int(yr):04d}-{idx:02d}"] = float(val) / 100.0
    return out


def _extract_holdings_dict(bt: dict[str, Any]) -> dict[str, float]:
    """Extract normalized positive {ticker: weight_pct} from stored latest_weights."""
    lw = ((bt.get("metrics") or {}).get("latest_weights")) or []
    out: dict[str, float] = {}
    if isinstance(lw, list):
        for item in lw:
            if not isinstance(item, dict):
                continue
            tk = str(item.get("ticker") or "").strip().upper()
            wt = float(item.get("weight_pct") or 0.0)
            if tk and wt > 0.05:
                out[tk] = out.get(tk, 0.0) + wt
    elif isinstance(lw, dict):
        for tk, wt in lw.items():
            fv = float(wt or 0.0)
            if fv > 0.05:
                out[str(tk).strip().upper()] = fv
    if not out:
        return {"SHY": 100.0}
    tot = sum(out.values())
    return {k: round((v / tot) * 100.0, 2) for k, v in sorted(out.items(), key=lambda kv: -kv[1])[:12]}


BLENDER_BENCHMARKS: list[dict[str, str]] = [
    {"id": "SPY", "label": "S&P 500 (SPY)", "category": "US Equity"},
    {"id": "QQQ", "label": "Nasdaq-100 (QQQ)", "category": "US Tech"},
    {"id": "BAL_60_40", "label": "60/40 Balanced (SPY/IEF)", "category": "Balanced"},
    {"id": "GLD", "label": "Gold Spot (GLD)", "category": "Commodity"},
    {"id": "DIA", "label": "Dow Jones 30 (DIA)", "category": "US Blue Chip"},
    {"id": "IWM", "label": "Russell 2000 (IWM)", "category": "US Small Cap"},
    {"id": "EFA", "label": "Developed Intl (EFA)", "category": "Global DM"},
    {"id": "EEM", "label": "Emerging Mkts (EEM)", "category": "Global EM"},
    {"id": "TLT", "label": "US 20Y+ Bonds (TLT)", "category": "Fixed Income"},
    {"id": "BTCUSD", "label": "Bitcoin (BTC • 2015+)", "category": "Crypto"},
]


def _series_monthly_rets(prices: pd.DataFrame, ticker: str, month_keys: list[str]) -> list[float]:
    if ticker not in prices.columns or not month_keys:
        return [0.0] * len(month_keys)
    s = pd.to_numeric(prices[ticker], errors="coerce").dropna()
    m_px = s.resample("ME").last().pct_change().dropna()
    m_map = {dt.strftime("%Y-%m"): float(v) for dt, v in m_px.items()}
    return [round(m_map.get(k, 0.0), 5) for k in month_keys]


def _series_monthly_rets_nullable(
    prices: pd.DataFrame,
    ticker: str,
    month_keys: list[str],
) -> list[Optional[float]]:
    """Return monthly returns with None before inception (never fake 0.0 pre-history)."""
    if ticker not in prices.columns or not month_keys:
        return [None] * len(month_keys)
    s = pd.to_numeric(prices[ticker], errors="coerce").dropna()
    if len(s) < 25:
        return [None] * len(month_keys)
    m_px = s.resample("ME").last().pct_change().dropna()
    if m_px.empty:
        return [None] * len(month_keys)
    m_map = {dt.strftime("%Y-%m"): float(v) for dt, v in m_px.items() if math.isfinite(float(v))}
    if not m_map:
        return [None] * len(month_keys)
    first_key = min(m_map.keys())
    return [None if k < first_key else round(m_map.get(k, 0.0), 5) for k in month_keys]


def build_strategy_blender_snapshot(
    prices: pd.DataFrame,
    saved_backtests: dict[str, Any],
    tracker_payload: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """Build compact strategy_blender.json covering all passed strategies."""
    passed_ids = [
        sid
        for sid in STRATEGIES.keys()
        if (saved_backtests.get(sid) or {}).get("passed")
    ]
    # Also ensure key reference strategies exist
    all_maps: dict[str, dict[str, float]] = {}
    date_union: set[str] = set()
    for sid in passed_ids:
        mp = _extract_monthly_returns_map(saved_backtests[sid])
        if mp:
            all_maps[sid] = mp
            date_union.update(mp.keys())

    # Filter 2012-01 onward and sort cleanly
    month_keys = sorted(d for d in date_union if d >= "2012-01")
    strat_monthly_rets: dict[str, list[float]] = {}
    latest_holdings: dict[str, dict[str, float]] = {}
    strat_meta: dict[str, dict[str, Any]] = {}
    strategies_list: list[dict[str, Any]] = []

    for sid in passed_ids:
        bt = saved_backtests.get(sid) or {}
        if sid not in all_maps:
            continue
        meta = STRATEGIES.get(sid) or {}
        ev = (bt.get("metrics") or {}).get("evaluation") or {}
        full = (bt.get("metrics") or {}).get("full") or {}
        oos = (bt.get("metrics") or {}).get("out_of_sample") or {}
        short_nm = str(meta.get("name_en") or sid).split("(")[0].strip()[:34]
        grade = str(bt.get("grade") or ev.get("grade") or "-")
        cagr = round(float(full.get("cagr_pct") or 0.0), 2)
        sr = round(float(full.get("sharpe") or 0.0), 2)
        mdd = round(float(full.get("max_drawdown_pct") or 0.0), 2)
        strat_monthly_rets[sid] = [round(all_maps[sid].get(k, 0.0), 5) for k in month_keys]
        latest_holdings[sid] = _extract_holdings_dict(bt)
        strat_meta[sid] = {
            "id": sid,
            "short_name": short_nm,
            "branch_id": str(meta.get("branch_id") or ""),
            "grade": grade,
            "cagr_pct": cagr,
            "oos_cagr_pct": round(float(oos.get("cagr_pct") or 0.0), 2),
            "sharpe": sr,
            "max_dd_pct": mdd,
        }
        strategies_list.append(strat_meta[sid])

    strategies_list.sort(key=lambda x: (-x["sharpe"], -x["cagr_pct"]))
    spy_rets = _series_monthly_rets(prices, "SPY", month_keys)
    shy_rets = _series_monthly_rets(prices, "SHY", month_keys)
    ief_rets = _series_monthly_rets_nullable(prices, "IEF", month_keys)

    benchmark_meta: list[dict[str, str]] = []
    benchmark_monthly_rets: dict[str, list[Optional[float]]] = {}
    for bmeta in BLENDER_BENCHMARKS:
        bid = bmeta["id"]
        if bid == "BAL_60_40":
            spy_n = _series_monthly_rets_nullable(prices, "SPY", month_keys)
            ser = [
                round(0.60 * float(a) + 0.40 * float(b), 5) if (a is not None and b is not None) else None
                for a, b in zip(spy_n, ief_rets)
            ]
        else:
            ser = _series_monthly_rets_nullable(prices, bid, month_keys)
        if any(v is not None for v in ser):
            benchmark_meta.append(dict(bmeta))
            benchmark_monthly_rets[bid] = ser

    # Define 4 curated actionable presets (only include IDs present in strat_monthly_rets)
    def _clean_preset(raw_items: list[tuple[str, float]], pid: str, label: str, desc: str) -> dict[str, Any]:
        kept = [(s, w) for s, w in raw_items if s in strat_monthly_rets]
        if len(kept) < 2:
            kept = [(s["id"], 25.0) for s in strategies_list[:4]]
        tot = sum(w for _, w in kept) or 100.0
        return {
            "id": pid,
            "label": label,
            "desc_th": desc,
            "strategy_ids": [s for s, _ in kept],
            "weights_pct": [round((w / tot) * 100.0, 1) for _, w in kept],
        }

    presets = [
        _clean_preset(
            [("qf_ito_vol_drag_optimal", 30), ("tb_residual_mom", 25), ("qp_shannon_rebal_premium", 25), ("tb_afml_metalabel", 20)],
            "all_star_4",
            "⭐ All-Star Core 4",
            "สมดุล CAGR สูง + DD ต่ำ ข้าม 4 แขนง (Itô + Residual Mom + Shannon + AFML)",
        ),
        _clean_preset(
            [("tb_cppi_cushion", 35), ("dalio_all_weather_dynamic", 25), ("tb_afml_metalabel", 25), ("qf_ito_vol_drag_optimal", 15)],
            "low_dd_fortress",
            "🛡️ Low-DD Fortress",
            "เน้นนอนหลับสบาย คุม Drawdown ลึกสุดไม่เกิน ~-12% ถึง -15%",
        ),
        _clean_preset(
            [("tb_residual_mom", 40), ("tb_afml_metalabel", 35), ("tb_cppi_cushion", 25)],
            "textbook_classics_3",
            "📚 Textbook Classics 3",
            "รวม 3 กลยุทธ์ตำรา Quant ระดับโลก (Blitz + López de Prado + Perold)",
        ),
        _clean_preset(
            [("apex_kelly_etf_1x", 30), ("qf_ito_vol_drag_optimal", 25), ("qp_shannon_rebal_premium", 25), ("qp_bab_low_beta_stocks", 20)],
            "growth_shield_4",
            "🚀 Growth + Defensive Shield",
            "เร่งโตด้วย Apex Kelly ETF + กันกระแทกด้วย BAB Low-Beta และ Shannon",
        ),
    ]

    p0 = presets[0]
    default_blend = cockpit_pure.simulate_strategy_blender_pure(
        strategy_ids=p0["strategy_ids"],
        weights_pct=p0["weights_pct"],
        monthly_dates=month_keys,
        strat_monthly_rets=strat_monthly_rets,
        spy_rets=spy_rets,
        shy_rets=shy_rets,
        latest_holdings=latest_holdings,
        strat_meta=strat_meta,
        benchmark_monthly_rets=benchmark_monthly_rets,
        benchmark_meta=benchmark_meta,
    )
    default_fire = cockpit_pure.simulate_fire_sequence_pure(
        monthly_dates=month_keys,
        blended_monthly_rets=default_blend.get("blended_monthly_rets") or [],
        initial_thb=500000.0,
        monthly_dca_thb=15000.0,
        years_accum=10,
        years_retire=20,
        swr_pct=4.0,
        inflation_pct=2.5,
    )
    # Strip duplicate blended_monthly_rets from default_blend to stay lean
    default_blend_slim = {k: v for k, v in default_blend.items() if k != "blended_monthly_rets"}

    # Include compact attribution model labels map (re-uses strat_monthly_rets!)
    as_of = prices.index[-1].strftime("%Y-%m-%d") if len(prices) else ""
    return sanitize_json(
        {
            "as_of_date": as_of,
            "monthly_dates": month_keys,
            "spy_rets": spy_rets,
            "shy_rets": shy_rets,
            "benchmark_meta": benchmark_meta,
            "benchmark_monthly_rets": benchmark_monthly_rets,
            "strategies": strategies_list,
            "strat_monthly_rets": strat_monthly_rets,
            "latest_holdings": latest_holdings,
            "presets": presets,
            "default_blend": default_blend_slim,
            "default_fire": default_fire,
        }
    )


# ------------------------------------------------------------------------------
# 2. Alphalens-Style Cross-Sectional Factor Lab (73 US Stocks + PIT SEC EDGAR)
# ------------------------------------------------------------------------------
def _spearman_corr(x: np.ndarray, y: np.ndarray) -> float:
    mask = np.isfinite(x) & np.isfinite(y)
    if int(mask.sum()) < 15:
        return np.nan
    xs = pd.Series(x[mask]).rank().to_numpy(dtype=float)
    ys = pd.Series(y[mask]).rank().to_numpy(dtype=float)
    sx = np.std(xs)
    sy = np.std(ys)
    if sx < 1e-12 or sy < 1e-12:
        return np.nan
    return float(np.corrcoef(xs, ys)[0, 1])


def _load_pit_sec_panels(idx: pd.DatetimeIndex, tickers: list[str]) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Build strictly causal PIT ROE and FCF/share DataFrames (filed <= date)."""
    roe_df = pd.DataFrame(np.nan, index=idx, columns=tickers)
    fcf_ps_df = pd.DataFrame(np.nan, index=idx, columns=tickers)
    csv_path = Path(sec_fundamentals.SEC_FUNDAMENTALS_CACHE_PATH)
    if not csv_path.exists():
        return roe_df, fcf_ps_df
    try:
        raw = pd.read_csv(csv_path)
        raw["filed_dt"] = pd.to_datetime(raw["filed"], errors="coerce")
        raw = raw.dropna(subset=["ticker", "filed_dt"]).sort_values("filed_dt")
        for tk, grp in raw.groupby("ticker"):
            tk_u = str(tk).upper()
            if tk_u not in roe_df.columns:
                continue
            g = grp.drop_duplicates(subset=["filed_dt"], keep="last").set_index("filed_dt")
            eq = pd.to_numeric(g["equity"], errors="coerce")
            ni = pd.to_numeric(g["ni"], errors="coerce")
            fcf = pd.to_numeric(g["fcf"], errors="coerce")
            sh = pd.to_numeric(g["shares_split_adj"], errors="coerce")
            roe_s = (ni / eq.where(eq > 0.0, np.nan)).clip(-1.0, 2.0)
            fps_s = fcf / sh.where(sh > 0.0, np.nan)
            roe_df[tk_u] = roe_s.reindex(idx, method="ffill")
            fcf_ps_df[tk_u] = fps_s.reindex(idx, method="ffill")
    except Exception:
        pass
    return roe_df, fcf_ps_df


def build_factor_lab_snapshot(prices: pd.DataFrame) -> dict[str, Any]:
    """Evaluate 7 cross-sectional factors on 73 US stocks with strictly causal T+1 alignment."""
    u = [t for t in config.STOCK_11SECTOR_UNIVERSE if t in prices.columns]
    if len(u) < 20 or "SPY" not in prices.columns:
        return {"error": "insufficient_stock_universe", "factors": []}

    px = prices[u].loc["2011-01-01":].ffill()
    spy_px = prices["SPY"].loc[px.index].ffill()
    rets = px.pct_change()
    spy_r = spy_px.pct_change()

    # 5 price-based factors (strictly causal)
    mom_12_1 = (px.shift(21) / px.shift(252) - 1.0)
    spy_var = spy_r.rolling(252, min_periods=126).var().replace(0.0, np.nan)
    betas = rets.rolling(252, min_periods=126).cov(spy_r).div(spy_var, axis=0).clip(-0.5, 3.0)
    resid = rets - betas.mul(spy_r, axis=0)
    r_sh = resid.shift(21)
    resid_mom = (r_sh.rolling(231, min_periods=63).mean() / r_sh.rolling(231, min_periods=63).std().replace(0.0, np.nan)) * math.sqrt(252.0)
    low_vol_63d = -(rets.rolling(63, min_periods=30).std() * math.sqrt(252.0))
    high_52w = px / px.rolling(252, min_periods=126).max().replace(0.0, np.nan)
    st_rev_21d = -(px / px.shift(21) - 1.0)

    # 2 SEC EDGAR Point-in-Time fundamental factors
    roe_df, fcf_ps_df = _load_pit_sec_panels(px.index, u)
    sec_fcf_yield = (fcf_ps_df / px.replace(0.0, np.nan)).clip(-0.30, 0.30)

    factor_defs = [
        ("mom_12_1", "12-1 Momentum", "Price", mom_12_1),
        ("resid_mom", "Residual Mom (Blitz)", "Alpha", resid_mom),
        ("low_vol_63d", "Low Volatility (63d)", "Risk", low_vol_63d),
        ("high_52w", "52-Week High Ratio", "Price", high_52w),
        ("st_rev_21d", "Short-Term Rev (21d)", "Reversal", st_rev_21d),
        ("sec_roe", "SEC PIT ROE", "Quality", roe_df),
        ("sec_fcf_yield", "SEC PIT FCF Yield", "Value", sec_fcf_yield),
    ]

    # Forward returns strictly from T+1 close (avoid look-ahead)
    fwd_map = {
        "5d": px.shift(-6) / px.shift(-1) - 1.0,
        "21d": px.shift(-22) / px.shift(-1) - 1.0,
        "63d": px.shift(-64) / px.shift(-1) - 1.0,
        "126d": px.shift(-127) / px.shift(-1) - 1.0,
    }

    # Monthly First-of-Month evaluation grid starting 2012-01
    m_s = pd.Series(px.index.month, index=px.index)
    fom_idx = np.where((m_s != m_s.shift(1)).to_numpy())[0]
    eval_pos = [int(i) for i in fom_idx if px.index[i] >= pd.Timestamp("2012-01-01") and i < len(px) - 25]
    eval_dates = [px.index[i].strftime("%Y-%m") for i in eval_pos]

    ic_series_21d: dict[str, list[float]] = {fid: [] for fid, _, _, _ in factor_defs}
    factor_catalog: list[dict[str, Any]] = []
    ls_spreads: dict[str, list[float]] = {}
    q_returns_map: dict[str, list[float]] = {}

    for fid, label, cat, fdf in factor_defs:
        f_arr = fdf.to_numpy(dtype=float)
        r21_arr = fwd_map["21d"].to_numpy(dtype=float)
        ics_21: list[float] = []
        q_buckets: list[list[float]] = [[] for _ in range(5)]
        ls_nav = 100.0
        ls_curve_raw: list[tuple[str, float]] = []

        for i in eval_pos:
            fv = f_arr[i]
            rv = r21_arr[i]
            ic_v = _spearman_corr(fv, rv)
            ic_series_21d[fid].append(0.0 if np.isnan(ic_v) else float(ic_v))
            if np.isfinite(ic_v):
                ics_21.append(float(ic_v))
            valid = np.isfinite(fv) & np.isfinite(rv)
            if int(valid.sum()) >= 20:
                vf = fv[valid]
                vr = rv[valid]
                order = np.argsort(vf)
                chunks = np.array_split(order, 5)
                q_means = [float(np.mean(vr[c])) for c in chunks]
                for qi in range(5):
                    q_buckets[qi].append(q_means[qi])
                ls_r = q_means[4] - q_means[0]
                ls_nav *= (1.0 + max(-0.4, min(0.6, ls_r)))
                ls_curve_raw.append((px.index[i].strftime("%Y-%m"), round(ls_nav, 2)))

        mean_ic = float(np.mean(ics_21)) if ics_21 else 0.0
        std_ic = float(np.std(ics_21, ddof=1)) if len(ics_21) > 2 else 0.10
        ic_ir = mean_ic / std_ic if std_ic > 1e-6 else 0.0
        hit_pct = (sum(1 for x in ics_21 if x > 0.0) / len(ics_21) * 100.0) if ics_21 else 0.0
        q_ann = [round(float(np.mean(qb)) * 12.0 * 100.0, 2) if qb else 0.0 for qb in q_buckets]
        q_returns_map[fid] = q_ann

        # Downsample L/S curve to ~60 points
        step = max(1, len(ls_curve_raw) // 60)
        ls_ds = ls_curve_raw[::step]
        if ls_curve_raw and (not ls_ds or ls_ds[-1] != ls_curve_raw[-1]):
            ls_ds.append(ls_curve_raw[-1])
        ls_spreads[fid] = {"dates": [d for d, _ in ls_ds], "nav": [v for _, v in ls_ds]}

        # Horizon decay (5d / 21d / 63d / 126d)
        decay: dict[str, float] = {}
        for hk, hdf in fwd_map.items():
            h_arr = hdf.to_numpy(dtype=float)
            h_ics = []
            stride = 1 if hk in ("5d", "21d") else 2
            for i in eval_pos[::stride]:
                if i < len(px) - (130 if hk == "126d" else 70):
                    iv = _spearman_corr(f_arr[i], h_arr[i])
                    if np.isfinite(iv):
                        h_ics.append(iv)
            decay[hk] = round(float(np.mean(h_ics)), 4) if h_ics else 0.0

        factor_catalog.append(
            {
                "id": fid,
                "label": label,
                "category": cat,
                "mean_ic": round(mean_ic, 4),
                "ic_std": round(std_ic, 4),
                "ic_ir": round(ic_ir, 3),
                "hit_pct": round(hit_pct, 1),
                "q1_ann_pct": q_ann[0],
                "q5_ann_pct": q_ann[4],
                "spread_ann_pct": round(q_ann[4] - q_ann[0], 2),
                "decay": decay,
            }
        )

    # 7x7 IC Correlation Matrix
    fids = [fid for fid, _, _, _ in factor_defs]
    ic_mat = np.array([ic_series_21d[fid] for fid in fids], dtype=float)
    ic_corr = np.nan_to_num(np.corrcoef(ic_mat), nan=0.0)
    np.fill_diagonal(ic_corr, 1.0)
    ic_corr_list = [[round(float(ic_corr[i, j]), 3) for j in range(len(fids))] for i in range(len(fids))]

    # Latest cross-sectional Z-scores for all 73 stocks
    stock_zscores: dict[str, list[float]] = {tk: [] for tk in u}
    for fid, _, _, fdf in factor_defs:
        latest_s = fdf.iloc[-1].astype(float)
        mu = float(latest_s.dropna().mean()) if latest_s.notna().sum() >= 5 else 0.0
        sd = float(latest_s.dropna().std(ddof=1)) if latest_s.notna().sum() >= 5 else 1.0
        if sd < 1e-8 or not np.isfinite(sd):
            sd = 1.0
        for tk in u:
            v = latest_s.get(tk, np.nan)
            z = ((float(v) - mu) / sd) if np.isfinite(v) else 0.0
            stock_zscores[tk].append(round(max(-3.0, min(3.0, z)), 2))

    default_weights = {
        "mom_12_1": 0.15,
        "resid_mom": 0.25,
        "low_vol_63d": 0.15,
        "high_52w": 0.15,
        "st_rev_21d": 0.05,
        "sec_roe": 0.15,
        "sec_fcf_yield": 0.10,
    }
    default_combined = cockpit_pure.combine_factors_pure(
        weights_map=default_weights,
        factor_catalog=factor_catalog,
        ic_corr_matrix=ic_corr_list,
        stock_zscores=stock_zscores,
    )

    return sanitize_json(
        {
            "as_of_date": px.index[-1].strftime("%Y-%m-%d") if len(px) else "",
            "universe_count": len(u),
            "sample_months": len(eval_dates),
            "factors": factor_catalog,
            "quintile_returns": q_returns_map,
            "ls_spreads": ls_spreads,
            "ic_corr_matrix": ic_corr_list,
            "stock_zscores": stock_zscores,
            "default_weights": default_weights,
            "default_combined": default_combined,
        }
    )


# ------------------------------------------------------------------------------
# 3. Intraday 1H Alpha & Binance Crypto Perpetual Funding-Rate Engine
# ------------------------------------------------------------------------------
def _fetch_binance_funding() -> dict[str, list[dict[str, Any]]]:
    coins = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT"]
    cached: dict[str, Any] = {}
    if FUNDING_CACHE_PATH.exists():
        try:
            cached = json.loads(FUNDING_CACHE_PATH.read_text(encoding="utf-8"))
        except Exception:
            cached = {}
    out: dict[str, list[dict[str, Any]]] = {}
    updated = False
    for sym in coins:
        try:
            url = f"https://fapi.binance.com/fapi/v1/fundingRate?symbol={sym}&limit=1000"
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 AlphaVault/1.0"})
            with urllib.request.urlopen(req, timeout=8) as resp:
                rows = json.loads(resp.read().decode("utf-8"))
            if isinstance(rows, list) and len(rows) > 30:
                out[sym] = [{"t": int(r["fundingTime"]), "r": float(r["fundingRate"])} for r in rows]
                updated = True
                continue
        except Exception:
            pass
        if sym in cached and isinstance(cached[sym], list):
            out[sym] = cached[sym]
    if updated and out:
        try:
            DATA_DIR.mkdir(parents=True, exist_ok=True)
            FUNDING_CACHE_PATH.write_text(json.dumps(out, separators=(",", ":")), encoding="utf-8")
        except Exception:
            pass
    return out


def _build_funding_lab() -> dict[str, Any]:
    raw_map = _fetch_binance_funding()
    if not raw_map:
        return {"error": "funding_unavailable", "coin_stats": [], "dates": [], "coin_daily_pct": {}}

    daily_dfs = []
    for sym, rows in raw_map.items():
        if not rows:
            continue
        df = pd.DataFrame(rows)
        df["date"] = pd.to_datetime(df["t"], unit="ms", utc=True).dt.strftime("%Y-%m-%d")
        s = df.groupby("date")["r"].sum() * 100.0  # Daily funding % (sum of 3 x 8h settlements)
        s.name = sym
        daily_dfs.append(s)
    if not daily_dfs:
        return {"error": "funding_empty", "coin_stats": [], "dates": [], "coin_daily_pct": {}}

    panel = pd.concat(daily_dfs, axis=1).sort_index().fillna(0.0)
    dates = panel.index.tolist()
    coin_daily_pct = {c: [round(float(v), 5) for v in panel[c].to_numpy()] for c in panel.columns}

    coin_stats = []
    for c in panel.columns:
        s = panel[c].to_numpy(dtype=float) / 100.0
        n = len(s)
        tot = float(np.prod(1.0 + s) - 1.0)
        apy = ((1.0 + tot) ** (365.0 / max(n, 1)) - 1.0) * 100.0
        mu = float(np.mean(s))
        sd = float(np.std(s, ddof=1)) if n > 2 else 1e-4
        sr = (mu / sd) * math.sqrt(365.0) if sd > 1e-9 else 0.0
        pos_pct = float(np.mean(s > 0.0) * 100.0)
        # Longest negative streak
        cur_neg = 0
        max_neg = 0
        for v in s:
            if v < 0:
                cur_neg += 1
                max_neg = max(max_neg, cur_neg)
            else:
                cur_neg = 0
        coin_stats.append(
            {
                "symbol": c,
                "days": n,
                "apy_pct": round(apy, 2),
                "mean_8h_bps": round((mu / 3.0) * 10000.0, 2),
                "pos_days_pct": round(pos_pct, 1),
                "max_neg_streak_d": int(max_neg),
                "sharpe": round(sr, 2),
            }
        )
    coin_stats.sort(key=lambda r: -r["apy_pct"])

    default_sim = cockpit_pure.simulate_funding_carry_pure(
        dates=dates,
        coin_daily_funding_pct=coin_daily_pct,
        selected_coins=list(panel.columns),
        capital_usd=10000.0,
        leverage=1.0,
        fee_bps_rt=12.0,
        neg_stop_pct=-0.03,
    )
    return {
        "source": "Binance Futures Public API (8h Funding)",
        "window_days": len(dates),
        "dates": dates,
        "coin_daily_pct": coin_daily_pct,
        "coin_stats": coin_stats,
        "default_sim": default_sim,
    }


def _fetch_intraday_1h(symbols: list[str]) -> dict[str, pd.DataFrame]:
    import yfinance as yf

    out: dict[str, pd.DataFrame] = {}
    cache_obj: dict[str, Any] = {}
    if INTRADAY_CACHE_PATH.exists():
        try:
            cache_obj = json.loads(INTRADAY_CACHE_PATH.read_text(encoding="utf-8"))
        except Exception:
            cache_obj = {}
    updated = False
    for sym in symbols:
        try:
            df = yf.download(sym, period="60d", interval="1h", progress=False, auto_adjust=True)
            if isinstance(df.columns, pd.MultiIndex):
                df.columns = df.columns.get_level_values(0)
            df = df[["Open", "High", "Low", "Close", "Volume"]].dropna()
            if len(df) >= 80:
                out[sym] = df
                cache_obj[sym] = {
                    "idx": [str(x) for x in df.index],
                    "data": [[round(float(r[0]), 4), round(float(r[1]), 4), round(float(r[2]), 4), round(float(r[3]), 4), round(float(r[4]), 1)] for r in df.to_numpy()],
                }
                updated = True
                continue
        except Exception:
            pass
        if sym in cache_obj:
            co = cache_obj[sym]
            df = pd.DataFrame(co["data"], index=pd.to_datetime(co["idx"]), columns=["Open", "High", "Low", "Close", "Volume"])
            out[sym] = df
    if updated:
        try:
            DATA_DIR.mkdir(parents=True, exist_ok=True)
            INTRADAY_CACHE_PATH.write_text(json.dumps(cache_obj, separators=(",", ":")), encoding="utf-8")
        except Exception:
            pass
    return out


def _eval_intraday_series(bar_rets: pd.Series, spy_daily_rets: pd.Series, bars_per_day: float, label: str, strat_name: str, asset: str) -> dict[str, Any]:
    r = bar_rets.dropna().to_numpy(dtype=float)
    n = len(r)
    if n < 20:
        return {"strategy": strat_name, "asset": asset, "ret_pct": 0.0, "win_pct": 0.0, "pf": 0.0, "sharpe": 0.0, "max_dd_pct": 0.0, "trades": 0, "corr_spy": 0.0}
    nav = np.cumprod(1.0 + r)
    pk = np.maximum.accumulate(np.insert(nav, 0, 1.0))[1:]
    mdd = float(np.min(nav / pk - 1.0) * 100.0)
    tot_ret = float((nav[-1] - 1.0) * 100.0)
    nz = r[np.abs(r) > 1e-8]
    win_pct = float(np.mean(nz > 0.0) * 100.0) if len(nz) else 0.0
    gp = float(np.sum(nz[nz > 0.0]))
    gl = float(abs(np.sum(nz[nz < 0.0])))
    pf = (gp / gl) if gl > 1e-8 else (3.0 if gp > 0 else 0.0)
    sd = float(np.std(r, ddof=1))
    sr = (float(np.mean(r)) / sd) * math.sqrt(252.0 * bars_per_day) if sd > 1e-9 else 0.0

    # Daily correlation vs SPY
    d_ret = bar_rets.groupby(bar_rets.index.date).apply(lambda s: float(np.prod(1.0 + s.to_numpy()) - 1.0))
    d_ret.index = pd.to_datetime(d_ret.index)
    aligned = pd.concat([d_ret.rename("st"), spy_daily_rets.rename("spy")], axis=1).dropna()
    corr_spy = float(aligned.corr().iloc[0, 1]) if len(aligned) >= 10 and aligned["st"].std() > 1e-8 else 0.0
    return {
        "strategy": strat_name,
        "asset": asset,
        "label": label,
        "bars": n,
        "ret_pct": round(tot_ret, 2),
        "win_pct": round(win_pct, 1),
        "pf": round(min(9.99, pf), 2),
        "sharpe": round(sr, 2),
        "max_dd_pct": round(mdd, 2),
        "active_bars": int(len(nz)),
        "corr_spy": round(0.0 if math.isnan(corr_spy) else corr_spy, 2),
    }


def _build_intraday_1h_lab(prices: pd.DataFrame) -> dict[str, Any]:
    symbols = ["SPY", "QQQ", "GLD", "BTC-USD"]
    dfs = _fetch_intraday_1h(symbols)
    spy_daily = prices["SPY"].pct_change().dropna() if "SPY" in prices.columns else pd.Series(dtype=float)
    spy_daily.index = pd.to_datetime(spy_daily.index.date)
    cost = 0.0003  # 3 bps slippage/fee per side
    rows: list[dict[str, Any]] = []

    for sym, df in dfs.items():
        bars_pd = 24.0 if sym == "BTC-USD" else 6.5
        d_key = df.index.date
        rets = df["Close"].pct_change().fillna(0.0)

        # 1. Opening Range Breakout (ORB): breakout above/below 1st hour range, flat at end of day
        orb_hi = df.groupby(d_key)["High"].transform("first")
        orb_lo = df.groupby(d_key)["Low"].transform("first")
        pos_orb = pd.Series(0.0, index=df.index)
        bar_num = df.groupby(d_key).cumcount()
        pos_orb = np.where((bar_num >= 1) & (df["Close"] > orb_hi), 1.0, np.where((bar_num >= 1) & (df["Close"] < orb_lo), -1.0, 0.0))
        pos_orb = pd.Series(pos_orb, index=df.index).groupby(d_key).ffill().fillna(0.0)
        # Strictly causal: bar t signal executes on bar t+1
        p_exec_orb = pos_orb.shift(1).fillna(0.0)
        turn_orb = p_exec_orb.diff().abs().fillna(0.0)
        r_orb = p_exec_orb * rets - turn_orb * cost
        rows.append(_eval_intraday_series(r_orb, spy_daily, bars_pd, f"{sym} ORB", "1H ORB Breakout", sym))

        # 2. Session VWAP Z-Score Mean Reversion
        tp = (df["High"] + df["Low"] + df["Close"]) / 3.0
        vol = df["Volume"].replace(0.0, np.nan).fillna(1.0)
        cum_pv = (tp * vol).groupby(d_key).cumsum()
        cum_v = vol.groupby(d_key).cumsum()
        vwap = cum_pv / cum_v
        dev = (df["Close"] - vwap) / vwap.replace(0.0, np.nan)
        dev_sd = dev.rolling(20, min_periods=5).std().replace(0.0, np.nan)
        z = (dev / dev_sd).fillna(0.0)
        pos_vw = np.where(z < -1.5, 1.0, np.where(z > 1.5, -1.0, 0.0))
        p_exec_vw = pd.Series(pos_vw, index=df.index).shift(1).fillna(0.0)
        turn_vw = p_exec_vw.diff().abs().fillna(0.0)
        r_vw = p_exec_vw * rets - turn_vw * cost
        rows.append(_eval_intraday_series(r_vw, spy_daily, bars_pd, f"{sym} VWAP", "1H VWAP Reversion", sym))

    return {
        "source": "yfinance 60-day 1H OHLCV (T+1 causal, 3 bps/side)",
        "results": rows,
        "avg_corr_spy": round(float(np.mean([abs(r["corr_spy"]) for r in rows])), 2) if rows else 0.0,
    }


def build_intraday_funding_snapshot(prices: pd.DataFrame) -> dict[str, Any]:
    return sanitize_json(
        {
            "as_of_date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
            "funding_lab": _build_funding_lab(),
            "intraday_1h": _build_intraday_1h_lab(prices),
        }
    )


# ------------------------------------------------------------------------------
# 4. Survivorship/Bankruptcy Stress Auditor & Weekly Quant Digest
# ------------------------------------------------------------------------------
def build_survivorship_and_digest_snapshot(
    prices: pd.DataFrame,
    saved_backtests: dict[str, Any],
    overview: Optional[dict[str, Any]] = None,
    market_pulse: Optional[dict[str, Any]] = None,
    event_risk: Optional[dict[str, Any]] = None,
    alpha_regen: Optional[dict[str, Any]] = None,
    intraday_funding: Optional[dict[str, Any]] = None,
    sources: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """Audit single-stock strategies against delisting/bankruptcy + build Weekly Digest."""
    stock_set = set(config.STOCK_11SECTOR_UNIVERSE) | set(config.SINGLE_STOCK_UNIVERSE)
    audit_rows: list[dict[str, Any]] = []

    for sid, meta in STRATEGIES.items():
        uni = set(meta.get("universe") or [])
        n_stk = len(uni & stock_set)
        if n_stk < 5:
            continue
        bt = saved_backtests.get(sid) or {}
        if not bt:
            continue
        full = (bt.get("metrics") or {}).get("full") or {}
        lw = ((bt.get("metrics") or {}).get("latest_weights")) or []
        avg_hold = max(6, min(25, len(lw) if isinstance(lw, list) and len(lw) >= 4 else 12))
        st_in = {
            "id": sid,
            "cagr_pct": float(full.get("cagr_pct") or 0.0),
            "vol_pct": float(full.get("annual_vol_pct") or full.get("vol_pct") or 14.0),
            "sharpe": float(full.get("sharpe") or 0.0),
            "max_dd_pct": float(full.get("max_drawdown_pct") or -20.0),
        }
        std_stress = cockpit_pure.simulate_survivorship_stress_pure(
            st_in, annual_bankruptcy_pct=2.0, delist_loss_pct=-90.0, haircut_bps=100.0, avg_holdings=avg_hold
        )
        sev_stress = cockpit_pure.simulate_survivorship_stress_pure(
            st_in, annual_bankruptcy_pct=4.0, delist_loss_pct=-95.0, haircut_bps=150.0, avg_holdings=avg_hold
        )
        audit_rows.append(
            {
                "id": sid,
                "name": str(meta.get("name_en") or sid).split("(")[0].strip()[:34],
                "passed": bool(bt.get("passed")),
                "grade": str(bt.get("grade") or "-"),
                "avg_holdings": avg_hold,
                "base_cagr_pct": st_in["cagr_pct"],
                "base_sharpe": st_in["sharpe"],
                "base_vol_pct": st_in["vol_pct"],
                "base_mdd_pct": st_in["max_dd_pct"],
                "std_cagr_pct": std_stress["stressed_cagr_p50_pct"],
                "std_sharpe": std_stress["stressed_sharpe_p50"],
                "std_mdd_p95_pct": std_stress["stressed_mdd_p95_pct"],
                "sev_cagr_pct": sev_stress["stressed_cagr_p50_pct"],
                "sev_sharpe": sev_stress["stressed_sharpe_p50"],
                "verdict": std_stress["verdict"],
            }
        )
    audit_rows.sort(key=lambda r: (0 if r["passed"] else 1, -r["std_sharpe"]))

    as_of = prices.index[-1].strftime("%Y-%m-%d") if len(prices) else ""
    digest = webhook_alerts.build_weekly_digest(
        overview=overview,
        market_pulse=market_pulse,
        event_risk=event_risk,
        alpha_regen=alpha_regen,
        intraday_funding=intraday_funding,
        sources=sources,
        as_of_date=as_of,
    )
    default_sim = None
    if audit_rows:
        r0 = audit_rows[0]
        default_sim = cockpit_pure.simulate_survivorship_stress_pure(
            {
                "id": r0["id"],
                "cagr_pct": r0["base_cagr_pct"],
                "vol_pct": r0["base_vol_pct"],
                "sharpe": r0["base_sharpe"],
                "max_dd_pct": r0["base_mdd_pct"],
            },
            annual_bankruptcy_pct=2.0,
            delist_loss_pct=-90.0,
            haircut_bps=100.0,
            avg_holdings=r0["avg_holdings"],
        )

    return sanitize_json(
        {
            "as_of_date": as_of,
            "survivorship_audit": {
                "count": len(audit_rows),
                "rows": audit_rows,
                "default_sim": default_sim,
            },
            "weekly_digest": digest,
        }
    )
