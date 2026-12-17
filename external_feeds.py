"""Free & Safe External Data Feeds: FRED Macro, Kenneth French Factors, Binance Crypto, ECB FX."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import io
import math
from pathlib import Path
import re
import threading
import time
import urllib.request
import zipfile
from typing import Any, Optional
import json

import numpy as np
import pandas as pd

from config import (
    BINANCE_CACHE_PATH,
    COMMODITIES_CACHE_PATH,
    DATA_DIR,
    DATA_SOURCES,
    DATA_START_DATE,
    ECB_FX_CACHE_PATH,
    ETF_PROXIES_CACHE_PATH,
    EXNESS_CFD_CACHE_PATH,
    FRED_CACHE_PATH,
    KEN_FRENCH_CACHE_PATH,
    PRICE_CACHE_PATH,
    SEC_FUNDAMENTALS_CACHE_PATH,
    STOCKS_11SECTOR_CACHE_PATH,
    STOCKS_CACHE_PATH,
    USDTHB_CACHE_PATH,
)
from metrics import sanitize_json

USER_AGENT = "AlphaVaultQuantLab/1.2 (mailto:research@alphavault.local)"
CACHE_MAX_AGE_SECONDS = 12 * 3600

_FRED_LOCK = threading.Lock()
_KF_LOCK = threading.Lock()
_BINANCE_LOCK = threading.Lock()
_ECB_LOCK = threading.Lock()

FRED_SERIES = ["VIXCLS", "T10Y2Y", "T10Y3M", "BAA10Y", "DGS10", "DGS3MO", "FEDFUNDS"]
BINANCE_SYMBOLS = {
    "CRYPTO:BTC": "BTCUSDT",
    "CRYPTO:ETH": "ETHUSDT",
    "CRYPTO:SOL": "SOLUSDT",
    "CRYPTO:BNB": "BNBUSDT",
}


def _cache_is_fresh(path: Path) -> bool:
    if not path.exists():
        return False
    return (time.time() - path.stat().st_mtime) < CACHE_MAX_AGE_SECONDS


def _atomic_write_csv(df: pd.DataFrame, path: Path) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    df.to_csv(tmp)
    tmp.replace(path)


# ==============================================================================
# 1. FRED (St. Louis Fed) Public Macro Series
# ==============================================================================
def _fetch_single_fred(series_id: str) -> pd.Series:
    url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={series_id}"
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=10) as resp:
        text = resp.read().decode("utf-8", errors="ignore")
    df = pd.read_csv(io.StringIO(text))
    date_col = df.columns[0]
    val_col = df.columns[1]
    df[date_col] = pd.to_datetime(df[date_col], errors="coerce")
    df[val_col] = pd.to_numeric(df[val_col], errors="coerce")
    df = df.dropna(subset=[date_col]).set_index(date_col)
    s = df[val_col].rename(series_id)
    return s.loc[s.index >= pd.Timestamp(DATA_START_DATE)]


def get_fred_macro(force_refresh: bool = False) -> pd.DataFrame:
    with _FRED_LOCK:
        if not force_refresh and _cache_is_fresh(FRED_CACHE_PATH):
            try:
                return pd.read_csv(FRED_CACHE_PATH, index_col=0, parse_dates=True).sort_index()
            except Exception:
                pass

        series_list: list[pd.Series] = []
        with ThreadPoolExecutor(max_workers=4) as pool:
            futs = {sid: pool.submit(_fetch_single_fred, sid) for sid in FRED_SERIES}
            for sid, fut in futs.items():
                try:
                    series_list.append(fut.result(timeout=12))
                except Exception:
                    pass

        if series_list:
            df = pd.concat(series_list, axis=1).sort_index().ffill()
            _atomic_write_csv(df, FRED_CACHE_PATH)
            return df

        if FRED_CACHE_PATH.exists():
            return pd.read_csv(FRED_CACHE_PATH, index_col=0, parse_dates=True).sort_index()
        raise RuntimeError("Failed to download FRED macro data and no cache exists")


# ==============================================================================
# 2. Kenneth French Data Library (Dartmouth) + 4-Factor OLS Attribution
# ==============================================================================
def _parse_kf_zip(url: str, expected_cols: list[str]) -> pd.DataFrame:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=12) as resp:
        raw_bytes = resp.read()
    zf = zipfile.ZipFile(io.BytesIO(raw_bytes))
    csv_text = zf.read(zf.namelist()[0]).decode("utf-8", errors="ignore")

    rows: list[tuple[str, list[float]]] = []
    date_pat = re.compile(r"^\s*(\d{8})\s*,(.+)$")
    for line in csv_text.splitlines():
        m = date_pat.match(line)
        if not m:
            continue
        dt_str = m.group(1)
        parts = [p.strip() for p in m.group(2).split(",")]
        if len(parts) < len(expected_cols):
            continue
        vals: list[float] = []
        for p in parts[: len(expected_cols)]:
            try:
                v = float(p)
                vals.append(np.nan if v <= -99.0 else v / 100.0)
            except ValueError:
                vals.append(np.nan)
        rows.append((dt_str, vals))

    if not rows:
        raise ValueError(f"No factor rows parsed from {url}")

    idx = pd.to_datetime([r[0] for r in rows], format="%Y%m%d")
    df = pd.DataFrame([r[1] for r in rows], index=idx, columns=expected_cols).sort_index()
    return df.loc[df.index >= pd.Timestamp(DATA_START_DATE)]


def get_ken_french_factors(force_refresh: bool = False) -> pd.DataFrame:
    with _KF_LOCK:
        if not force_refresh and _cache_is_fresh(KEN_FRENCH_CACHE_PATH):
            try:
                return pd.read_csv(KEN_FRENCH_CACHE_PATH, index_col=0, parse_dates=True).sort_index()
            except Exception:
                pass

        try:
            ff3_url = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/F-F_Research_Data_Factors_daily_CSV.zip"
            mom_url = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/F-F_Momentum_Factor_daily_CSV.zip"
            with ThreadPoolExecutor(max_workers=2) as pool:
                f_ff3 = pool.submit(_parse_kf_zip, ff3_url, ["Mkt-RF", "SMB", "HML", "RF"])
                f_mom = pool.submit(_parse_kf_zip, mom_url, ["Mom"])
                ff3 = f_ff3.result(timeout=15)
                mom = f_mom.result(timeout=15)
            df = ff3.join(mom, how="inner").dropna().sort_index()
            _atomic_write_csv(df, KEN_FRENCH_CACHE_PATH)
            return df
        except Exception:
            if KEN_FRENCH_CACHE_PATH.exists():
                return pd.read_csv(KEN_FRENCH_CACHE_PATH, index_col=0, parse_dates=True).sort_index()
            raise


def compute_factor_attribution(port_ret: pd.Series) -> dict[str, Any]:
    """Run Fama-French-Carhart 4-Factor OLS regression (Mkt-RF, SMB, HML, Mom)."""
    try:
        factors = get_ken_french_factors(force_refresh=False)
    except Exception:
        return {"available": False}

    aligned = pd.concat([port_ret.rename("PORT"), factors], axis=1).dropna()
    if len(aligned) < 60:
        return {"available": False}

    y = (aligned["PORT"] - aligned["RF"]).values
    f_cols = ["Mkt-RF", "SMB", "HML", "Mom"]
    X = np.column_stack([np.ones(len(aligned)), aligned[f_cols].values])

    coef, _, _, _ = np.linalg.lstsq(X, y, rcond=None)
    y_hat = X @ coef
    resid = y - y_hat
    n, k = X.shape
    dof = max(n - k, 1)
    sigma2 = float((resid @ resid) / dof)
    cov_beta = sigma2 * np.linalg.pinv(X.T @ X)
    se = np.sqrt(np.maximum(np.diag(cov_beta), 1e-18))

    ss_tot = float(np.sum((y - y.mean()) ** 2))
    r2 = 1.0 - float(resid @ resid) / ss_tot if ss_tot > 1e-16 else 0.0

    alpha_ann_pct = float(coef[0] * 252.0 * 100.0)
    alpha_tstat = float(coef[0] / se[0]) if se[0] > 1e-12 else 0.0

    return sanitize_json(
        {
            "available": True,
            "obs_days": int(n),
            "sample_start": aligned.index[0].strftime("%Y-%m-%d"),
            "sample_end": aligned.index[-1].strftime("%Y-%m-%d"),
            "alpha_ann_pct": round(alpha_ann_pct, 2),
            "alpha_tstat": round(alpha_tstat, 2),
            "beta_mkt": round(float(coef[1]), 3),
            "beta_smb": round(float(coef[2]), 3),
            "beta_hml": round(float(coef[3]), 3),
            "beta_mom": round(float(coef[4]), 3),
            "r_squared": round(max(0.0, min(1.0, r2)), 3),
        }
    )


# ==============================================================================
# 3. Binance Public Spot API (24/7 Crypto Daily Close)
# ==============================================================================
def _fetch_binance_symbol(pair: str, alias: str) -> pd.Series:
    all_rows: list[tuple[pd.Timestamp, float]] = []
    end_time: Optional[int] = None
    for _ in range(2):
        url = f"https://api.binance.com/api/v3/klines?symbol={pair}&interval=1d&limit=1000"
        if end_time is not None:
            url += f"&endTime={end_time}"
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=10) as resp:
            klines = json.loads(resp.read())
        if not klines:
            break
        batch = [
            (pd.to_datetime(int(k[0]), unit="ms").normalize(), float(k[4]))
            for k in klines
        ]
        all_rows.extend(batch)
        end_time = int(klines[0][0]) - 1
        if len(klines) < 1000:
            break

    if not all_rows:
        raise ValueError(f"No klines returned from Binance for {pair}")
    s = pd.Series(
        [r[1] for r in all_rows],
        index=pd.DatetimeIndex([r[0] for r in all_rows]),
        name=alias,
    )
    return s[~s.index.duplicated(keep="last")].sort_index()


def get_binance_crypto(
    symbols: Optional[dict[str, str]] = None, force_refresh: bool = False
) -> pd.DataFrame:
    target = symbols or BINANCE_SYMBOLS
    with _BINANCE_LOCK:
        if not force_refresh and _cache_is_fresh(BINANCE_CACHE_PATH):
            try:
                cached = pd.read_csv(BINANCE_CACHE_PATH, index_col=0, parse_dates=True).sort_index()
                if all(k in cached.columns for k in target):
                    return cached[list(target.keys())]
            except Exception:
                pass

        series_list: list[pd.Series] = []
        with ThreadPoolExecutor(max_workers=4) as pool:
            futs = {alias: pool.submit(_fetch_binance_symbol, pair, alias) for alias, pair in target.items()}
            for alias, fut in futs.items():
                try:
                    series_list.append(fut.result(timeout=12))
                except Exception:
                    pass

        if series_list:
            df = pd.concat(series_list, axis=1).sort_index().ffill()
            _atomic_write_csv(df, BINANCE_CACHE_PATH)
            return df

        if BINANCE_CACHE_PATH.exists():
            return pd.read_csv(BINANCE_CACHE_PATH, index_col=0, parse_dates=True).sort_index()
        raise RuntimeError("Failed to fetch Binance crypto data")


# ==============================================================================
# 4. European Central Bank (ECB) Reference FX Rates
# ==============================================================================
def _fetch_ecb_currency(ccy: str) -> pd.Series:
    url = f"https://data-api.ecb.europa.eu/service/data/EXR/D.{ccy}.EUR.SP00.A?format=csvdata&startPeriod=2012-01-01"
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=10) as resp:
        text = resp.read().decode("utf-8", errors="ignore")
    df = pd.read_csv(io.StringIO(text), usecols=["TIME_PERIOD", "OBS_VALUE"])
    df["TIME_PERIOD"] = pd.to_datetime(df["TIME_PERIOD"], errors="coerce")
    df["OBS_VALUE"] = pd.to_numeric(df["OBS_VALUE"], errors="coerce")
    df = df.dropna().set_index("TIME_PERIOD")
    return df["OBS_VALUE"].rename(ccy).sort_index()


def get_ecb_fx(force_refresh: bool = False) -> pd.DataFrame:
    with _ECB_LOCK:
        if not force_refresh and _cache_is_fresh(ECB_FX_CACHE_PATH):
            try:
                return pd.read_csv(ECB_FX_CACHE_PATH, index_col=0, parse_dates=True).sort_index()
            except Exception:
                pass

        try:
            with ThreadPoolExecutor(max_workers=3) as pool:
                f_usd = pool.submit(_fetch_ecb_currency, "USD")
                f_gbp = pool.submit(_fetch_ecb_currency, "GBP")
                f_jpy = pool.submit(_fetch_ecb_currency, "JPY")
                usd = f_usd.result(timeout=12)
                gbp = f_gbp.result(timeout=12)
                jpy = f_jpy.result(timeout=12)

            raw = pd.concat([usd, gbp, jpy], axis=1).sort_index().ffill().dropna()
            fx = pd.DataFrame(
                {
                    "EURUSD": raw["USD"],
                    "USDJPY": raw["JPY"] / raw["USD"],
                    "GBPUSD": raw["USD"] / raw["GBP"],
                },
                index=raw.index,
            )
            _atomic_write_csv(fx, ECB_FX_CACHE_PATH)
            return fx
        except Exception:
            if ECB_FX_CACHE_PATH.exists():
                return pd.read_csv(ECB_FX_CACHE_PATH, index_col=0, parse_dates=True).sort_index()
            raise


# ==============================================================================
# Live Telemetry & Feed Status Summary
# ==============================================================================
def _file_info(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {"status": "not_synced", "rows": 0, "start_date": None, "end_date": None, "updated_at": None, "cols": []}
    try:
        mtime = datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc).isoformat(timespec="seconds")
        if path == SEC_FUNDAMENTALS_CACHE_PATH:
            df = pd.read_csv(path, usecols=["ticker", "filed", "period_end"])
            if df.empty:
                return {"status": "not_synced", "rows": 0, "start_date": None, "end_date": None, "updated_at": mtime, "cols": []}
            filed_dt = pd.to_datetime(df["filed"], errors="coerce").dropna()
            tickers = sorted(df["ticker"].dropna().astype(str).unique().tolist())
            return {
                "status": "online",
                "rows": int(len(df)),
                "start_date": filed_dt.min().strftime("%Y-%m-%d") if len(filed_dt) else None,
                "end_date": filed_dt.max().strftime("%Y-%m-%d") if len(filed_dt) else None,
                "updated_at": mtime,
                "cols": tickers,
            }
        df = pd.read_csv(path, index_col=0, parse_dates=True)
        return {
            "status": "online",
            "rows": int(len(df)),
            "start_date": df.index[0].strftime("%Y-%m-%d") if len(df) else None,
            "end_date": df.index[-1].strftime("%Y-%m-%d") if len(df) else None,
            "updated_at": mtime,
            "cols": list(df.columns),
        }
    except Exception:
        return {"status": "error", "rows": 0, "start_date": None, "end_date": None, "updated_at": None, "cols": []}


def get_feed_statuses() -> list[dict[str, Any]]:
    cache_map = {
        "yfinance": PRICE_CACHE_PATH,
        "fred": FRED_CACHE_PATH,
        "ken_french": KEN_FRENCH_CACHE_PATH,
        "binance": BINANCE_CACHE_PATH,
        "ecb": ECB_FX_CACHE_PATH,
        "exness_cfd": EXNESS_CFD_CACHE_PATH,
        "commodities_feed": COMMODITIES_CACHE_PATH,
        "single_stocks_feed": STOCKS_CACHE_PATH,
        "stocks_11sector_feed": STOCKS_11SECTOR_CACHE_PATH,
        "etf_proxies_feed": ETF_PROXIES_CACHE_PATH,
        "sec_edgar_fundamentals": SEC_FUNDAMENTALS_CACHE_PATH,
    }
    out = []
    for meta in DATA_SOURCES:
        info = _file_info(cache_map[meta["id"]])
        out.append({**meta, **info})
    return sanitize_json(out)


def get_macro_telemetry() -> dict[str, Any]:
    telemetry: dict[str, Any] = {}

    if FRED_CACHE_PATH.exists():
        try:
            fred = pd.read_csv(FRED_CACHE_PATH, index_col=0, parse_dates=True).sort_index()
            for sid in ["VIXCLS", "T10Y2Y", "BAA10Y", "DGS10", "FEDFUNDS"]:
                if sid in fred.columns and fred[sid].dropna().shape[0] > 0:
                    s = fred[sid].dropna()
                    telemetry[sid] = {
                        "value": round(float(s.iloc[-1]), 2),
                        "date": s.index[-1].strftime("%Y-%m-%d"),
                    }
        except Exception:
            pass

    if BINANCE_CACHE_PATH.exists():
        try:
            bn = pd.read_csv(BINANCE_CACHE_PATH, index_col=0, parse_dates=True).sort_index()
            for sym in ["CRYPTO:BTC", "CRYPTO:ETH"]:
                if sym in bn.columns and bn[sym].dropna().shape[0] > 30:
                    s = bn[sym].dropna()
                    ret30 = (float(s.iloc[-1]) / float(s.iloc[-31]) - 1.0) * 100.0
                    telemetry[sym] = {
                        "value": round(float(s.iloc[-1]), 2),
                        "ret_30d_pct": round(ret30, 2),
                        "date": s.index[-1].strftime("%Y-%m-%d"),
                    }
        except Exception:
            pass

    if ECB_FX_CACHE_PATH.exists():
        try:
            fx = pd.read_csv(ECB_FX_CACHE_PATH, index_col=0, parse_dates=True).sort_index()
            for pair in ["EURUSD", "USDJPY"]:
                if pair in fx.columns and fx[pair].dropna().shape[0] > 0:
                    s = fx[pair].dropna()
                    telemetry[pair] = {
                        "value": round(float(s.iloc[-1]), 4 if pair == "EURUSD" else 2),
                        "date": s.index[-1].strftime("%Y-%m-%d"),
                    }
        except Exception:
            pass

    if EXNESS_CFD_CACHE_PATH.exists():
        try:
            ex = pd.read_csv(EXNESS_CFD_CACHE_PATH, index_col=0, parse_dates=True).sort_index()
            for sym in ["XAUUSD", "USOIL", "USTEC"]:
                if sym in ex.columns and ex[sym].dropna().shape[0] > 30:
                    s = ex[sym].dropna()
                    ret30 = (float(s.iloc[-1]) / float(s.iloc[-31]) - 1.0) * 100.0
                    telemetry[sym] = {
                        "value": round(float(s.iloc[-1]), 2),
                        "ret_30d_pct": round(ret30, 2),
                        "date": s.index[-1].strftime("%Y-%m-%d"),
                    }
        except Exception:
            pass

    if COMMODITIES_CACHE_PATH.exists():
        try:
            cm = pd.read_csv(COMMODITIES_CACHE_PATH, index_col=0, parse_dates=True).sort_index()
            for sym in ["COPPER", "NATGAS"]:
                if sym in cm.columns and cm[sym].dropna().shape[0] > 30:
                    s = cm[sym].dropna()
                    ret30 = (float(s.iloc[-1]) / float(s.iloc[-31]) - 1.0) * 100.0
                    telemetry[sym] = {
                        "value": round(float(s.iloc[-1]), 2),
                        "ret_30d_pct": round(ret30, 2),
                        "date": s.index[-1].strftime("%Y-%m-%d"),
                    }
        except Exception:
            pass

    if USDTHB_CACHE_PATH.exists():
        try:
            thb_df = pd.read_csv(USDTHB_CACHE_PATH, index_col=0, parse_dates=True).sort_index()
            if "USDTHB" in thb_df.columns and thb_df["USDTHB"].dropna().shape[0] > 0:
                s = thb_df["USDTHB"].dropna()
                telemetry["USDTHB"] = {
                    "value": round(float(s.iloc[-1]), 2),
                    "date": s.index[-1].strftime("%Y-%m-%d"),
                }
        except Exception:
            pass

    return sanitize_json(telemetry)
