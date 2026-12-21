"""Market data downloader and local CSV cache for ETF/equity + Exness CFD + Binance Crypto universe."""

import threading
import time
from datetime import datetime, timezone
from typing import Iterable, Optional

import numpy as np
import pandas as pd
import yfinance as yf

from pathlib import Path

from config import (
    BENCHMARK_TICKER,
    COMMODITIES_CACHE_PATH,
    COMMODITY_CORE_UNIVERSE,
    COMMODITY_SYMBOL_MAP,
    CORE_UNIVERSE,
    DATA_DIR,
    DATA_START_DATE,
    ETF_PROXIES_CACHE_PATH,
    ETF_PROXY_TICKERS,
    EXNESS_ALL_UNIVERSE,
    EXNESS_CFD_CACHE_PATH,
    EXNESS_CORE_UNIVERSE,
    EXNESS_SYMBOL_MAP,
    PRICE_CACHE_PATH,
    RISK_FREE_TICKER,
    SINGLE_STOCK_UNIVERSE,
    STAGGERED_UNIVERSE,
    STOCKS_11SECTOR_CACHE_PATH,
    STOCKS_CACHE_PATH,
    STOCK_11SECTOR_EXTRA,
    STOCK_11SECTOR_UNIVERSE,
    USDTHB_CACHE_PATH,
)
from external_feeds import get_binance_crypto

_CACHE_LOCK = threading.Lock()
_EXNESS_LOCK = threading.Lock()
_COMM_LOCK = threading.Lock()
_STOCKS_LOCK = threading.Lock()
_STOCKS_11SEC_LOCK = threading.Lock()
_ETF_PROXIES_LOCK = threading.Lock()
_USDTHB_LOCK = threading.Lock()
_YF_DOWNLOAD_LOCK = threading.Lock()
CACHE_MAX_AGE_SECONDS = 24 * 3600


def _extract_raw_close_frame(raw: pd.DataFrame, tickers: list[str]) -> pd.DataFrame:
    """Extract Close prices without forward-filling (preserves pre-IPO and post-delisting NaNs)."""
    if raw is None or raw.empty:
        raise ValueError("Empty dataframe returned from Yahoo Finance")

    if isinstance(raw.columns, pd.MultiIndex):
        level0 = raw.columns.get_level_values(0)
        if "Close" in level0:
            close = raw["Close"].copy()
        elif "Adj Close" in level0:
            close = raw["Adj Close"].copy()
        else:
            close = raw.xs(level0[0], axis=1, level=0).copy()
    else:
        if "Close" in raw.columns:
            close = raw[["Close"]].copy()
            close.columns = [tickers[0]]
        elif "Adj Close" in raw.columns:
            close = raw[["Adj Close"]].copy()
            close.columns = [tickers[0]]
        else:
            close = raw.copy()

    if isinstance(close, pd.Series):
        close = close.to_frame(name=tickers[0])

    close.columns = [str(c).strip().upper() for c in close.columns]
    close.index = pd.to_datetime(close.index).tz_localize(None)
    close = close.sort_index().dropna(how="all")
    return close


def _extract_close_frame(raw: pd.DataFrame, tickers: list[str]) -> pd.DataFrame:
    close = _extract_raw_close_frame(raw, tickers)
    close = close.ffill().dropna(how="all")
    return close


def _download_tickers(tickers: list[str], start: str) -> pd.DataFrame:
    clean = sorted({t.strip().upper() for t in tickers if t and t.strip()})
    if not clean:
        raise ValueError("No valid tickers provided")
    with _YF_DOWNLOAD_LOCK:
        raw = yf.download(
            clean,
            start=start,
            progress=False,
            auto_adjust=True,
            threads=True,
        )
    frame = _extract_close_frame(raw, clean)
    available = [t for t in clean if t in frame.columns and frame[t].dropna().shape[0] > 60]
    missing = [t for t in clean if t not in available]
    if missing:
        time.sleep(1.5)
        try:
            with _YF_DOWNLOAD_LOCK:
                raw_retry = yf.download(
                    missing,
                    start=start,
                    progress=False,
                    auto_adjust=True,
                    threads=False,
                )
            retry_frame = _extract_close_frame(raw_retry, missing)
            for t in missing:
                if t in retry_frame.columns and retry_frame[t].dropna().shape[0] > 60:
                    frame[t] = retry_frame[t]
            frame = frame.sort_index().ffill()
            available = [t for t in clean if t in frame.columns and frame[t].dropna().shape[0] > 60]
        except Exception:
            pass
    if not available:
        raise ValueError(f"No valid historical price series downloaded for {clean}")
    return frame[available]


def _try_fast_read_csv(
    path: Path,
    required_cols: list[str],
    allow_stale: bool = False,
) -> Optional[pd.DataFrame]:
    """Lock-free read from an atomically replaced CSV cache to avoid stalling on background sync."""
    if not path.exists():
        return None
    try:
        if not allow_stale and (time.time() - path.stat().st_mtime) >= CACHE_MAX_AGE_SECONDS:
            return None
        df = pd.read_csv(path, index_col=0, parse_dates=True)
        df.columns = [str(c).strip().upper() for c in df.columns]
        if required_cols and not all(c in df.columns for c in required_cols):
            return None
        df = df.sort_index()
        return df[required_cols].copy() if required_cols else df.copy()
    except Exception:
        return None


def _load_sanitized_pool(
    alias_to_yf: dict[str, str],
    cache_path: Path,
    lock: threading.Lock,
    symbols: Optional[Iterable[str]] = None,
    force_refresh: bool = False,
) -> pd.DataFrame:
    """Download, causally sanitize (>0, ffill), and cache a symbol-mapped price pool."""
    target_cols = (
        [s.strip().upper() for s in symbols if s and s.strip().upper() in alias_to_yf]
        if symbols is not None
        else list(alias_to_yf.keys())
    )
    if not target_cols:
        return pd.DataFrame()

    if not force_refresh:
        fast_df = _try_fast_read_csv(cache_path, target_cols, allow_stale=lock.locked())
        if fast_df is not None:
            return fast_df

    with lock:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        cached: Optional[pd.DataFrame] = None
        cache_fresh = False

        if cache_path.exists() and not force_refresh:
            age = time.time() - cache_path.stat().st_mtime
            cache_fresh = age < CACHE_MAX_AGE_SECONDS
            try:
                cached = pd.read_csv(cache_path, index_col=0, parse_dates=True)
                cached.columns = [str(c).strip().upper() for c in cached.columns]
                cached = cached.sort_index()
            except Exception:
                cached = None
                cache_fresh = False

        if force_refresh or cached is None or not cache_fresh or any(c not in cached.columns for c in target_cols):
            yf_tickers = list(dict.fromkeys(alias_to_yf.values()))
            with _YF_DOWNLOAD_LOCK:
                raw = yf.download(
                    yf_tickers,
                    start=DATA_START_DATE,
                    progress=False,
                    auto_adjust=True,
                    threads=True,
                )
            frame = _extract_close_frame(raw, yf_tickers)
            inv_map = {v.upper(): k for k, v in alias_to_yf.items()}
            renamed = frame.rename(columns=inv_map).sort_index()
            for col in renamed.columns:
                s = pd.to_numeric(renamed[col], errors="coerce")
                renamed[col] = s.where(s > 0.0).ffill()
            renamed = renamed.dropna(how="all")
            if not all(c in renamed.columns for c in target_cols):
                missing_c = [c for c in target_cols if c not in renamed.columns]
                if cached is not None and all(c in cached.columns for c in target_cols):
                    return cached[target_cols].copy()
                raise ValueError(f"Missing columns from Yahoo download: {missing_c}")
            tmp_path = cache_path.with_suffix(".tmp")
            renamed.to_csv(tmp_path)
            tmp_path.replace(cache_path)
            cached = renamed

        return cached[target_cols].copy()


def get_exness_cfd_prices(
    symbols: Optional[Iterable[str]] = None,
    force_refresh: bool = False,
) -> pd.DataFrame:
    """Return causal sanitized daily Close prices for Exness CFD instruments."""
    return _load_sanitized_pool(EXNESS_SYMBOL_MAP, EXNESS_CFD_CACHE_PATH, _EXNESS_LOCK, symbols, force_refresh)


def get_commodity_prices(
    symbols: Optional[Iterable[str]] = None,
    force_refresh: bool = False,
) -> pd.DataFrame:
    """Return causal sanitized daily Close prices for Commodity futures & ETFs."""
    return _load_sanitized_pool(COMMODITY_SYMBOL_MAP, COMMODITIES_CACHE_PATH, _COMM_LOCK, symbols, force_refresh)


def get_single_stock_prices(
    symbols: Optional[Iterable[str]] = None,
    force_refresh: bool = False,
) -> pd.DataFrame:
    """Return causal daily adjusted Close prices for US Blue-Chip single stocks."""
    stock_map = {s: s for s in SINGLE_STOCK_UNIVERSE}
    return _load_sanitized_pool(stock_map, STOCKS_CACHE_PATH, _STOCKS_LOCK, symbols, force_refresh)


def get_11sector_stock_prices(
    symbols: Optional[Iterable[str]] = None,
    force_refresh: bool = False,
) -> pd.DataFrame:
    """Return staggered-IPO & delisting-safe Close prices across all 11 GICS sectors (never ffill pre-IPO!)."""
    all_syms = list(STOCK_11SECTOR_UNIVERSE)
    sym_set = set(all_syms)
    target_cols = (
        [s.strip().upper() for s in symbols if s and s.strip().upper() in sym_set]
        if symbols is not None
        else all_syms
    )
    if not target_cols:
        return pd.DataFrame()

    if not force_refresh:
        fast_df = _try_fast_read_csv(STOCKS_11SECTOR_CACHE_PATH, target_cols, allow_stale=_STOCKS_11SEC_LOCK.locked())
        if fast_df is not None:
            return fast_df

    with _STOCKS_11SEC_LOCK:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        cached: Optional[pd.DataFrame] = None
        cache_fresh = False

        if STOCKS_11SECTOR_CACHE_PATH.exists() and not force_refresh:
            age = time.time() - STOCKS_11SECTOR_CACHE_PATH.stat().st_mtime
            cache_fresh = age < CACHE_MAX_AGE_SECONDS
            try:
                cached = pd.read_csv(STOCKS_11SECTOR_CACHE_PATH, index_col=0, parse_dates=True)
                cached.columns = [str(c).strip().upper() for c in cached.columns]
                cached = cached.sort_index()
            except Exception:
                cached = None
                cache_fresh = False

        if force_refresh or cached is None or not cache_fresh or any(c not in cached.columns for c in target_cols):
            with _YF_DOWNLOAD_LOCK:
                raw = yf.download(
                    all_syms,
                    start=DATA_START_DATE,
                    progress=False,
                    auto_adjust=True,
                    threads=True,
                )
            frame = _extract_raw_close_frame(raw, all_syms)
            out_df = pd.DataFrame(index=frame.index)
            for col in all_syms:
                if col in frame.columns and frame[col].dropna().shape[0] > 0:
                    s = pd.to_numeric(frame[col], errors="coerce")
                    s = s.where(s > 0.0)
                    out_df[col] = s
                elif cached is not None and col in cached.columns:
                    # Preserve historical series of a newly delisted ticker with NaN after last quote
                    s_old = pd.to_numeric(cached[col], errors="coerce").where(lambda x: x > 0.0)
                    out_df[col] = s_old.reindex(frame.index)
                else:
                    out_df[col] = np.nan
            out_df = out_df.sort_index().dropna(how="all")
            if not all(c in out_df.columns for c in target_cols):
                missing_c = [c for c in target_cols if c not in out_df.columns]
                raise ValueError(f"Missing 11-sector columns from Yahoo download: {missing_c}")
            tmp_path = STOCKS_11SECTOR_CACHE_PATH.with_suffix(".tmp")
            out_df.to_csv(tmp_path)
            tmp_path.replace(STOCKS_11SECTOR_CACHE_PATH)
            cached = out_df

        return cached[target_cols].copy()


def get_etf_proxy_prices(
    symbols: Optional[Iterable[str]] = None,
    force_refresh: bool = False,
) -> pd.DataFrame:
    """Return staggered-safe Close prices for US Stock/ETF substitutes replacing Forex/Commodities."""
    all_syms = list(ETF_PROXY_TICKERS)
    sym_set = set(all_syms)
    target_cols = (
        [s.strip().upper() for s in symbols if s and s.strip().upper() in sym_set]
        if symbols is not None
        else all_syms
    )
    if not target_cols:
        return pd.DataFrame()

    with _ETF_PROXIES_LOCK:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        cached: Optional[pd.DataFrame] = None
        cache_fresh = False

        if ETF_PROXIES_CACHE_PATH.exists() and not force_refresh:
            age = time.time() - ETF_PROXIES_CACHE_PATH.stat().st_mtime
            cache_fresh = age < CACHE_MAX_AGE_SECONDS
            try:
                cached = pd.read_csv(ETF_PROXIES_CACHE_PATH, index_col=0, parse_dates=True)
                cached.columns = [str(c).strip().upper() for c in cached.columns]
                cached = cached.sort_index()
            except Exception:
                cached = None
                cache_fresh = False

        if force_refresh or cached is None or not cache_fresh or any(c not in cached.columns for c in target_cols):
            with _YF_DOWNLOAD_LOCK:
                raw = yf.download(
                    all_syms,
                    start=DATA_START_DATE,
                    progress=False,
                    auto_adjust=True,
                    threads=True,
                )
            frame = _extract_raw_close_frame(raw, all_syms)
            out_df = pd.DataFrame(index=frame.index)
            for col in all_syms:
                if col in frame.columns and frame[col].dropna().shape[0] > 0:
                    s = pd.to_numeric(frame[col], errors="coerce").where(lambda x: x > 0.0)
                    fv = s.first_valid_index()
                    if fv is not None and col not in ("CPER", "COPX", "IBIT"):
                        s.loc[fv:] = s.loc[fv:].ffill()
                    elif fv is not None:
                        s.loc[fv:] = s.loc[fv:].ffill(limit=5)
                    out_df[col] = s
                elif cached is not None and col in cached.columns:
                    out_df[col] = pd.to_numeric(cached[col], errors="coerce").reindex(frame.index)
                else:
                    out_df[col] = np.nan
            out_df = out_df.sort_index().dropna(how="all")
            tmp_path = ETF_PROXIES_CACHE_PATH.with_suffix(".tmp")
            out_df.to_csv(tmp_path)
            tmp_path.replace(ETF_PROXIES_CACHE_PATH)
            cached = out_df

        return cached[target_cols].copy()


def get_live_usdthb_rate(force_refresh: bool = False) -> tuple[float, str]:
    """Download/cache latest USD/THB exchange rate (THB=X) from Yahoo Finance with hourly TTL."""
    with _USDTHB_LOCK:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        cached: Optional[pd.DataFrame] = None
        cache_fresh = False

        if USDTHB_CACHE_PATH.exists() and not force_refresh:
            age = time.time() - USDTHB_CACHE_PATH.stat().st_mtime
            cache_fresh = age < 3600
            try:
                cached = pd.read_csv(USDTHB_CACHE_PATH, index_col=0, parse_dates=True).sort_index()
            except Exception:
                cached = None
                cache_fresh = False

        if force_refresh or cached is None or cached.empty or not cache_fresh:
            try:
                with _YF_DOWNLOAD_LOCK:
                    raw = yf.download("THB=X", period="1mo", progress=False, auto_adjust=True)
                frame = _extract_close_frame(raw, ["USDTHB"])
                if not frame.empty:
                    col_name = frame.columns[0]
                    s = pd.to_numeric(frame[col_name], errors="coerce").dropna()
                    s = s[s > 10.0]
                    if len(s) > 0:
                        out_df = pd.DataFrame({"USDTHB": s})
                        tmp_path = USDTHB_CACHE_PATH.with_suffix(".tmp")
                        out_df.to_csv(tmp_path)
                        tmp_path.replace(USDTHB_CACHE_PATH)
                        cached = out_df
            except Exception:
                pass

        if cached is not None and not cached.empty and "USDTHB" in cached.columns:
            s = pd.to_numeric(cached["USDTHB"], errors="coerce").dropna()
            s = s[s > 10.0]
            if len(s) > 0:
                return round(float(s.iloc[-1]), 2), s.index[-1].strftime("%Y-%m-%d")

        return 34.50, ""


def get_prices(
    tickers: Optional[Iterable[str]] = None,
    start: str = DATA_START_DATE,
    force_refresh: bool = False,
) -> pd.DataFrame:
    """Return adjusted daily Close prices for ETFs, Exness CFDs, Commodities, Single Stocks & Crypto."""
    default_mode = tickers is None
    stock_set = set(SINGLE_STOCK_UNIVERSE)
    stock_11sec_extra_set = set(STOCK_11SECTOR_EXTRA)
    etf_proxy_set = set(ETF_PROXY_TICKERS)
    if default_mode:
        requested = sorted(set(CORE_UNIVERSE) | {BENCHMARK_TICKER, RISK_FREE_TICKER})
        exness_requested = list(EXNESS_ALL_UNIVERSE)
        comm_requested = list(COMMODITY_CORE_UNIVERSE)
        stock_requested = list(SINGLE_STOCK_UNIVERSE)
        stock_11sec_requested = list(STOCK_11SECTOR_EXTRA)
        etf_proxy_requested = list(ETF_PROXY_TICKERS)
        crypto_requested: list[str] = []
        yf_requested = list(requested)
    else:
        raw_req = sorted({t.strip().upper() for t in tickers if t and t.strip()})
        for req_base in (RISK_FREE_TICKER, BENCHMARK_TICKER):
            if req_base not in raw_req:
                raw_req.append(req_base)
        crypto_requested = [t for t in raw_req if t.startswith("CRYPTO:")]
        exness_requested = [t for t in raw_req if t in EXNESS_SYMBOL_MAP]
        comm_requested = [t for t in raw_req if t in COMMODITY_SYMBOL_MAP]
        stock_requested = [t for t in raw_req if t in stock_set]
        stock_11sec_requested = [t for t in raw_req if t in stock_11sec_extra_set]
        etf_proxy_requested = [t for t in raw_req if t in etf_proxy_set]
        yf_requested = [
            t
            for t in raw_req
            if not t.startswith("CRYPTO:")
            and t not in EXNESS_SYMBOL_MAP
            and t not in COMMODITY_SYMBOL_MAP
            and t not in stock_set
            and t not in stock_11sec_extra_set
            and t not in etf_proxy_set
        ]

    sub: Optional[pd.DataFrame] = None
    if not force_refresh:
        fast_sub = _try_fast_read_csv(PRICE_CACHE_PATH, yf_requested, allow_stale=_CACHE_LOCK.locked())
        if fast_sub is not None:
            sub = fast_sub

    if sub is None:
        with _CACHE_LOCK:
            DATA_DIR.mkdir(parents=True, exist_ok=True)
            cached: Optional[pd.DataFrame] = None
            cache_fresh = False

            if PRICE_CACHE_PATH.exists() and not force_refresh:
                age = time.time() - PRICE_CACHE_PATH.stat().st_mtime
                cache_fresh = age < CACHE_MAX_AGE_SECONDS
                try:
                    cached = pd.read_csv(PRICE_CACHE_PATH, index_col=0, parse_dates=True)
                    cached.columns = [str(c).strip().upper() for c in cached.columns]
                    cached = cached.sort_index()
                except Exception:
                    cached = None
                    cache_fresh = False

            need_download = force_refresh or cached is None or not cache_fresh
            if not need_download and cached is not None:
                missing_in_cache = [t for t in yf_requested if t not in cached.columns]
                if missing_in_cache:
                    extra = _download_tickers(missing_in_cache, start=DATA_START_DATE)
                    cached = cached.join(extra, how="outer").sort_index().ffill()
                    tmp_path = PRICE_CACHE_PATH.with_suffix(".tmp")
                    cached.to_csv(tmp_path)
                    tmp_path.replace(PRICE_CACHE_PATH)
            else:
                to_fetch = sorted(set(CORE_UNIVERSE) | set(yf_requested))
                if cached is not None and not force_refresh:
                    to_fetch = sorted(set(cached.columns) | set(to_fetch))
                downloaded = _download_tickers(to_fetch, start=DATA_START_DATE)
                combined = downloaded if cached is None else downloaded.combine_first(cached)
                combined = combined.sort_index().ffill()
                tmp_path = PRICE_CACHE_PATH.with_suffix(".tmp")
                combined.to_csv(tmp_path)
                tmp_path.replace(PRICE_CACHE_PATH)
                cached = combined

            present = [t for t in yf_requested if t in cached.columns]
            missing_after = [t for t in yf_requested if t not in cached.columns]
            if missing_after:
                raise ValueError(f"Tickers not found on Yahoo Finance: {', '.join(missing_after)}")

            sub = cached[present].copy()

    staggered_all = set(STAGGERED_UNIVERSE)
    if exness_requested:
        ex_df = get_exness_cfd_prices(exness_requested, force_refresh=force_refresh)
        ex_core = [c for c in exness_requested if c not in staggered_all]
        ex_stag = [c for c in exness_requested if c in staggered_all]
        if ex_core:
            sub = sub.join(ex_df[ex_core].reindex(sub.index).ffill(), how="left")
        if ex_stag:
            sub = sub.join(ex_df[ex_stag].reindex(sub.index), how="left")

    if comm_requested:
        cm_df = get_commodity_prices(comm_requested, force_refresh=force_refresh)
        sub = sub.join(cm_df.reindex(sub.index).ffill(), how="left")

    if stock_requested:
        st_df = get_single_stock_prices(stock_requested, force_refresh=force_refresh)
        sub = sub.join(st_df.reindex(sub.index).ffill(), how="left")

    if stock_11sec_requested:
        s11_df = get_11sector_stock_prices(stock_11sec_requested, force_refresh=force_refresh)
        sub = sub.join(s11_df.reindex(sub.index), how="left")

    if etf_proxy_requested:
        ep_df = get_etf_proxy_prices(etf_proxy_requested, force_refresh=force_refresh)
        ep_core = [c for c in etf_proxy_requested if c not in staggered_all]
        ep_stag = [c for c in etf_proxy_requested if c in staggered_all]
        if ep_core:
            sub = sub.join(ep_df[ep_core].reindex(sub.index).ffill(), how="left")
        if ep_stag:
            sub = sub.join(ep_df[ep_stag].reindex(sub.index), how="left")

    if crypto_requested:
        crypto_df = get_binance_crypto(force_refresh=force_refresh)
        missing_crypto = [c for c in crypto_requested if c not in crypto_df.columns]
        if missing_crypto:
            raise ValueError(f"Crypto symbols not found on Binance: {', '.join(missing_crypto)}")
        sub = sub.join(crypto_df[crypto_requested], how="inner")

    if start:
        sub = sub.loc[sub.index >= pd.Timestamp(start)]
    staggered_cols = staggered_all & set(sub.columns)
    non_staggered = [c for c in sub.columns if c not in staggered_cols]
    if non_staggered:
        sub[non_staggered] = sub[non_staggered].ffill()
        sub = sub.dropna(subset=non_staggered)
    return sub


def get_data_info() -> dict:
    if not PRICE_CACHE_PATH.exists():
        return {
            "cached": False,
            "rows": 0,
            "tickers": [],
            "start_date": None,
            "end_date": None,
            "updated_at": None,
        }
    df = pd.read_csv(PRICE_CACHE_PATH, index_col=0, parse_dates=True)
    mtime = datetime.fromtimestamp(PRICE_CACHE_PATH.stat().st_mtime, tz=timezone.utc).isoformat(
        timespec="seconds"
    )
    return {
        "cached": True,
        "rows": int(len(df)),
        "tickers": list(df.columns),
        "start_date": df.index[0].strftime("%Y-%m-%d") if len(df) else None,
        "end_date": df.index[-1].strftime("%Y-%m-%d") if len(df) else None,
        "updated_at": mtime,
    }
