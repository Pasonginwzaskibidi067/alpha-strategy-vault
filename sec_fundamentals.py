"""Point-in-Time SEC EDGAR XBRL Financial Statements & Quantitative VI Ratios Loader."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta, timezone
import json
import math
import threading
import time
from typing import Any, Optional
import urllib.request

import numpy as np
import pandas as pd
import yfinance as yf

from config import (
    DATA_START_DATE,
    SEC_FUNDAMENTALS_CACHE_PATH,
    STOCK_11SECTOR_UNIVERSE,
    STOCK_TO_SECTOR_MAP,
    UNADJ_11SEC_CACHE_PATH,
)

SEC_HEADERS = {
    "User-Agent": "AlphaVaultQuantLab/1.0 (contact: quant-research@alphavault.local)",
    "Accept-Encoding": "identity",
}

LEGACY_CIK_MAP: dict[str, list[str]] = {
    "XOM": ["0000034088"],
    "GOOGL": ["0001288776"],
    "LIN": ["0000884905"],
    "AVGO": ["0001441634"],
    "DIS": ["0001001039"],
    "KHC": ["0001545158"],
    "TMUS": ["0001283699"],
}

_FLOW_TAGS: dict[str, list[str]] = {
    "rev": [
        "RevenueFromContractWithCustomerExcludingAssessedTax",
        "Revenues",
        "SalesRevenueNet",
        "SalesRevenueGoodsNet",
        "RevenueFromContractWithCustomerIncludingAssessedTax",
        "RevenuesNetOfInterestExpense",
        "InterestAndDividendIncomeOperating",
    ],
    "cost_of_rev": [
        "CostOfRevenue",
        "CostOfGoodsAndServicesSold",
        "CostOfGoodsSold",
        "CostOfGoodsAndServiceExcludingDepreciationDepletionAndAmortization",
    ],
    "gp": ["GrossProfit"],
    "ebit": [
        "OperatingIncomeLoss",
        "IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest",
        "IncomeLossFromContinuingOperationsBeforeIncomeTaxesMinorityInterestAndIncomeLossFromEquityMethodInvestments",
    ],
    "ni": ["NetIncomeLoss", "ProfitLoss"],
    "cfo": [
        "NetCashProvidedByUsedInOperatingActivities",
        "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations",
    ],
    "capex": [
        "PaymentsToAcquirePropertyPlantAndEquipment",
        "PaymentsToAcquireProductiveAssets",
        "PaymentsToAcquirePropertyPlantAndEquipmentAndIntangibleAssets",
    ],
}

_INSTANT_TAGS: dict[str, list[str]] = {
    "assets": ["Assets"],
    "ca": ["AssetsCurrent"],
    "cl": ["LiabilitiesCurrent"],
    "liab": ["Liabilities"],
    "equity": [
        "StockholdersEquity",
        "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest",
    ],
    "cash": [
        "CashAndCashEquivalentsAtCarryingValue",
        "CashCashEquivalentsAndShortTermInvestments",
        "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents",
    ],
    "lt_debt": [
        "LongTermDebtNoncurrent",
        "LongTermDebt",
        "LongTermDebtAndCapitalLeaseObligations",
    ],
    "st_debt": [
        "ShortTermBorrowings",
        "LongTermDebtCurrent",
        "DebtCurrent",
    ],
    "re": ["RetainedEarningsAccumulatedDeficit"],
}

_SHARE_TAGS_DEI = ["EntityCommonStockSharesOutstanding"]
_SHARE_TAGS_GAAP = [
    "CommonStockSharesOutstanding",
    "EntityCommonStockSharesOutstanding",
    "WeightedAverageNumberOfDilutedSharesOutstanding",
    "WeightedAverageNumberOfSharesOutstandingBasic",
]

_SEC_RATE_LOCK = threading.Lock()
_SEC_LAST_CALL = 0.0
_MEM_FUND_CACHE: dict[str, Any] = {}


def _sec_fetch_json(url: str, retries: int = 3, min_interval: float = 0.13) -> dict[str, Any]:
    global _SEC_LAST_CALL
    last_exc: Optional[Exception] = None
    for attempt in range(retries):
        with _SEC_RATE_LOCK:
            now = time.monotonic()
            wait = min_interval - (now - _SEC_LAST_CALL)
            if wait > 0:
                time.sleep(wait)
            _SEC_LAST_CALL = time.monotonic()
        try:
            req = urllib.request.Request(url, headers=SEC_HEADERS)
            with urllib.request.urlopen(req, timeout=25) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except Exception as exc:
            last_exc = exc
            time.sleep(0.5 * (attempt + 1))
    raise RuntimeError(f"SEC fetch failed ({url}): {last_exc}")


def _cache_is_fresh(path: Any, max_age_hours: float) -> bool:
    if not path.exists() or path.stat().st_size < 100:
        return False
    age = datetime.now(timezone.utc) - datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc)
    return age < timedelta(hours=max_age_hours)


def fetch_unadj_close_and_splits(
    tickers: Optional[list[str]] = None,
    force_refresh: bool = False,
) -> tuple[pd.DataFrame, dict[str, list[tuple[str, float]]]]:
    """Download split-adjusted Close (non-dividend-adjusted) and historical split ratios via yfinance."""
    syms = list(dict.fromkeys(tickers or STOCK_11SECTOR_UNIVERSE))
    splits_path = UNADJ_11SEC_CACHE_PATH.parent / "stocks_11sector_splits.json"

    cached_close = pd.DataFrame()
    if UNADJ_11SEC_CACHE_PATH.exists() and UNADJ_11SEC_CACHE_PATH.stat().st_size > 100:
        try:
            cached_close = pd.read_csv(UNADJ_11SEC_CACHE_PATH, index_col=0, parse_dates=True).sort_index()
        except Exception:
            cached_close = pd.DataFrame()

    cached_splits: dict[str, list[tuple[str, float]]] = {}
    if splits_path.exists():
        try:
            raw_sp = json.loads(splits_path.read_text(encoding="utf-8"))
            cached_splits = {k: [(str(d), float(r)) for d, r in v] for k, v in raw_sp.items()}
        except Exception:
            cached_splits = {}

    if not force_refresh and _cache_is_fresh(UNADJ_11SEC_CACHE_PATH, 24.0) and not cached_close.empty and cached_splits:
        return cached_close, cached_splits

    close_df = pd.DataFrame()
    splits_out: dict[str, list[tuple[str, float]]] = dict(cached_splits)

    for attempt in range(2):
        try:
            dl = yf.download(
                syms,
                start=DATA_START_DATE,
                auto_adjust=False,
                actions=True,
                progress=False,
                threads=True,
            )
            if isinstance(dl, pd.DataFrame) and not dl.empty and "Close" in dl:
                c_part = dl["Close"]
                if isinstance(c_part, pd.Series):
                    c_part = c_part.to_frame(name=syms[0])
                c_part.index = pd.to_datetime(c_part.index).tz_localize(None)
                c_part.columns = [str(c).strip().upper() for c in c_part.columns]
                try:
                    import data_loader as _dl_mod
                    c_part = _dl_mod.patch_yahoo_null_last_bar(dl, c_part, syms)
                except Exception:
                    pass
                close_df = c_part.sort_index()
                if "Stock Splits" in dl:
                    sp_df = dl["Stock Splits"]
                    if isinstance(sp_df, pd.Series):
                        sp_df = sp_df.to_frame(name=syms[0])
                    for sym in sp_df.columns:
                        s = pd.to_numeric(sp_df[sym], errors="coerce").dropna()
                        s = s[s > 0.0]
                        if len(s) > 0:
                            splits_out[str(sym)] = [
                                (pd.Timestamp(dt).strftime("%Y-%m-%d"), float(val))
                                for dt, val in s.items()
                            ]
                        elif str(sym) not in splits_out:
                            splits_out[str(sym)] = []
                break
        except Exception:
            time.sleep(1.5 * (attempt + 1))

    if not close_df.empty and not cached_close.empty:
        close_df = close_df.combine_first(cached_close).sort_index()
    elif close_df.empty and not cached_close.empty:
        close_df = cached_close

    if not close_df.empty:
        UNADJ_11SEC_CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
        close_df.to_csv(UNADJ_11SEC_CACHE_PATH)
        splits_path.write_text(json.dumps(splits_out, indent=2), encoding="utf-8")

    return close_df, splits_out


_ETF_SPLIT_WATCHLIST: list[str] = [
    "SPY", "QQQ", "DIA", "IWM", "TLT", "IEF", "SHY", "GLD", "SLV",
    "USO", "CPER", "UUP", "DBC", "VNQ", "EFA", "EEM", "IBIT", "MSTR",
    "BITO", "TIP", "XLE", "XLF", "XLK",
]


def get_known_splits_map(
    min_date: str = "2015-01-01",
    force_refresh_etfs: bool = False,
) -> dict[str, list[list[Any]]]:
    """Return merged stock & ETF split history (date >= min_date) cached cleanly on disk."""
    data_dir = UNADJ_11SEC_CACHE_PATH.parent
    stock_splits_path = data_dir / "stocks_11sector_splits.json"
    etf_splits_path = data_dir / "etf_splits.json"

    merged_raw: dict[str, list[tuple[str, float]]] = {}
    if stock_splits_path.exists():
        try:
            raw_st = json.loads(stock_splits_path.read_text(encoding="utf-8"))
            for sym, evs in raw_st.items():
                merged_raw[str(sym).upper()] = [(str(d), float(r)) for d, r in (evs or [])]
        except Exception:
            pass

    etf_splits: dict[str, list[tuple[str, float]]] = {}
    if etf_splits_path.exists():
        try:
            raw_etf = json.loads(etf_splits_path.read_text(encoding="utf-8"))
            for sym, evs in raw_etf.items():
                etf_splits[str(sym).upper()] = [(str(d), float(r)) for d, r in (evs or [])]
        except Exception:
            etf_splits = {}

    if force_refresh_etfs or not _cache_is_fresh(etf_splits_path, 168.0) or not etf_splits:
        try:
            dl = yf.download(
                _ETF_SPLIT_WATCHLIST,
                start="2014-01-01",
                auto_adjust=False,
                actions=True,
                progress=False,
                threads=True,
            )
            if isinstance(dl, pd.DataFrame) and not dl.empty and "Stock Splits" in dl:
                sp_df = dl["Stock Splits"]
                if isinstance(sp_df, pd.Series):
                    sp_df = sp_df.to_frame(name=_ETF_SPLIT_WATCHLIST[0])
                fresh: dict[str, list[tuple[str, float]]] = {}
                for col in sp_df.columns:
                    s = pd.to_numeric(sp_df[col], errors="coerce").dropna()
                    s = s[s > 0.0]
                    if len(s) > 0:
                        fresh[str(col).upper()] = [
                            (pd.Timestamp(dt).strftime("%Y-%m-%d"), round(float(val), 6))
                            for dt, val in s.items()
                        ]
                if fresh:
                    etf_splits = fresh
                    data_dir.mkdir(parents=True, exist_ok=True)
                    etf_splits_path.write_text(json.dumps(etf_splits, indent=2), encoding="utf-8")
        except Exception:
            pass

    for sym, evs in etf_splits.items():
        if sym not in merged_raw or not merged_raw[sym]:
            merged_raw[sym] = list(evs)
        else:
            existing_dates = {d for d, _ in merged_raw[sym]}
            for d, r in evs:
                if d not in existing_dates:
                    merged_raw[sym].append((d, r))

    out: dict[str, list[list[Any]]] = {}
    for sym, evs in sorted(merged_raw.items()):
        cleaned = sorted(
            [
                [str(d), round(float(r), 6)]
                for d, r in evs
                if str(d) >= min_date and r > 0.0 and abs(float(r) - 1.0) > 1e-4
            ],
            key=lambda x: x[0],
        )
        if cleaned:
            out[sym] = cleaned
    return out


def _extract_flow_values(gaap: dict[str, Any], tags: list[str]) -> tuple[dict[tuple[str, str], tuple[str, float]], dict[str, tuple[str, float]]]:
    """Extract quarterly standalone (de-cumulating YTD if needed) & annual flows keyed by period_end."""
    # Map (start, end, form) -> earliest (filed, val)
    best_obs: dict[tuple[str, str], tuple[int, str, str, float]] = {}
    for prio, tag in enumerate(tags):
        usd_items = gaap.get(tag, {}).get("units", {}).get("USD", [])
        for it in usd_items:
            form = str(it.get("form") or "")
            if form not in ("10-K", "10-Q", "10-K/A", "10-Q/A"):
                continue
            start = str(it.get("start") or "")
            end = str(it.get("end") or "")
            filed = str(it.get("filed") or "")
            val = it.get("val")
            if not start or not end or not filed or val is None:
                continue
            try:
                v_f = float(val)
            except Exception:
                continue
            if not math.isfinite(v_f):
                continue
            key = (start, end)
            prev = best_obs.get(key)
            if prev is None:
                best_obs[key] = (prio, filed, form, v_f)
            else:
                # Prefer lower tag priority, and for the same tag prefer earliest filed
                if prio < prev[0] or (prio == prev[0] and filed < prev[1]):
                    best_obs[key] = (prio, filed, form, v_f)

    quarters_direct: dict[str, tuple[str, str, float]] = {}
    ytd_by_start: dict[str, list[tuple[int, str, str, float]]] = {}
    annuals: dict[str, tuple[str, float]] = {}

    for (start, end), (_, filed, form, val) in best_obs.items():
        try:
            days = (datetime.strptime(end, "%Y-%m-%d") - datetime.strptime(start, "%Y-%m-%d")).days
        except Exception:
            continue
        if 70 <= days <= 115:
            prev_q = quarters_direct.get(end)
            if prev_q is None or filed < prev_q[0]:
                quarters_direct[end] = (filed, start, val)
        if 70 <= days <= 390:
            ytd_by_start.setdefault(start, []).append((days, end, filed, val))
        if 300 <= days <= 395:
            prev_a = annuals.get(end)
            if prev_a is None or filed < prev_a[0]:
                annuals[end] = (filed, val)

    # De-cumulate YTD observations sharing the same fiscal start date
    quarters: dict[str, tuple[str, str, float]] = dict(quarters_direct)
    for start, items in ytd_by_start.items():
        # Group by distinct end date keeping earliest filed
        by_end: dict[str, tuple[int, str, float]] = {}
        for days, end, filed, val in items:
            cur = by_end.get(end)
            if cur is None or filed < cur[1]:
                by_end[end] = (days, filed, val)
        seq = sorted([(days, end, filed, val) for end, (days, filed, val) in by_end.items()], key=lambda x: x[1])
        for idx, (days, end, filed, val) in enumerate(seq):
            if end in quarters:
                continue
            if 155 <= days <= 390 and idx > 0:
                prev_days, _, _, prev_val = seq[idx - 1]
                gap = days - prev_days
                if 70 <= gap <= 120:
                    quarters[end] = (filed, start, val - prev_val)

    return quarters, annuals


def _extract_instant_values(section: dict[str, Any], tags: list[str], unit_name: str = "USD") -> dict[str, tuple[str, float]]:
    """Extract balance-sheet/share instant facts keyed by period_end preserving earliest filed."""
    out: dict[str, tuple[int, str, float]] = {}
    for prio, tag in enumerate(tags):
        items = section.get(tag, {}).get("units", {}).get(unit_name, [])
        for it in items:
            form = str(it.get("form") or "")
            if form not in ("10-K", "10-Q", "10-K/A", "10-Q/A"):
                continue
            end = str(it.get("end") or "")
            filed = str(it.get("filed") or "")
            val = it.get("val")
            if not end or not filed or val is None:
                continue
            try:
                v_f = float(val)
            except Exception:
                continue
            if not math.isfinite(v_f):
                continue
            prev = out.get(end)
            if prev is None or prio < prev[0] or (prio == prev[0] and filed < prev[1]):
                out[end] = (prio, filed, v_f)
    return {end: (filed, val) for end, (_, filed, val) in out.items()}


def _compute_ttm_at_end(
    quarters: dict[str, tuple[str, str, float]],
    annuals: dict[str, tuple[str, float]],
    target_end: str,
    target_filed: str,
) -> Optional[float]:
    """Compute strictly point-in-time TTM flow using filings with filed <= target_filed."""
    # Direct annual filing matching target_end
    if target_end in annuals and annuals[target_end][0] <= target_filed:
        return annuals[target_end][1]

    # Sum 4 latest quarters ending <= target_end with filed <= target_filed
    valid_q = [
        (end, v[2])
        for end, v in quarters.items()
        if end <= target_end and v[0] <= target_filed
    ]
    valid_q.sort(key=lambda x: x[0])
    if len(valid_q) >= 4:
        last4 = valid_q[-4:]
        span = (datetime.strptime(last4[-1][0], "%Y-%m-%d") - datetime.strptime(last4[0][0], "%Y-%m-%d")).days
        if 230 <= span <= 330:
            return float(sum(x[1] for x in last4))

    # Fallback to latest annual filing prior to target_end with filed <= target_filed
    prior_a = [
        (end, v[1])
        for end, v in annuals.items()
        if end <= target_end and v[0] <= target_filed
    ]
    if prior_a:
        prior_a.sort(key=lambda x: x[0])
        return float(prior_a[-1][1])
    return None


def _parse_company_facts_for_ticker(
    sym: str,
    cf_list: list[dict[str, Any]],
    splits: list[tuple[str, float]],
) -> list[dict[str, Any]]:
    """Merge primary + legacy SEC companyfacts JSONs into tidy point-in-time filing snapshots."""
    merged_gaap: dict[str, Any] = {}
    merged_dei: dict[str, Any] = {}
    for cf in cf_list:
        facts = cf.get("facts", {})
        for tag, payload in facts.get("us-gaap", {}).items():
            if tag not in merged_gaap:
                merged_gaap[tag] = {"units": {}}
            for u_name, u_items in payload.get("units", {}).items():
                merged_gaap[tag]["units"].setdefault(u_name, []).extend(u_items)
        for tag, payload in facts.get("dei", {}).items():
            if tag not in merged_dei:
                merged_dei[tag] = {"units": {}}
            for u_name, u_items in payload.get("units", {}).items():
                merged_dei[tag]["units"].setdefault(u_name, []).extend(u_items)

    flows = {k: _extract_flow_values(merged_gaap, tags) for k, tags in _FLOW_TAGS.items()}
    instants = {k: _extract_instant_values(merged_gaap, tags, "USD") for k, tags in _INSTANT_TAGS.items()}

    # Combine DEI and GAAP shares
    dei_sh = _extract_instant_values(merged_dei, _SHARE_TAGS_DEI, "shares")
    gaap_sh = _extract_instant_values(merged_gaap, _SHARE_TAGS_GAAP, "shares")

    # Identify all unique filing periods anchored by Assets or Net Income
    filing_anchors: dict[str, tuple[str, str]] = {}
    for end, (filed, _) in instants["assets"].items():
        if filed >= "2009-01-01":
            try:
                lag_days = (datetime.strptime(filed, "%Y-%m-%d") - datetime.strptime(end, "%Y-%m-%d")).days
            except Exception:
                continue
            if lag_days < -5 or lag_days > 150:
                continue
            prev = filing_anchors.get(end)
            if prev is None or filed < prev[0]:
                filing_anchors[end] = (filed, "10-Q")
    ni_q, ni_a = flows["ni"]
    for end, (filed, _) in ni_a.items():
        if filed >= "2009-01-01":
            try:
                lag_days = (datetime.strptime(filed, "%Y-%m-%d") - datetime.strptime(end, "%Y-%m-%d")).days
            except Exception:
                continue
            if lag_days < -5 or lag_days > 150:
                continue
            prev = filing_anchors.get(end)
            if prev is None or filed <= prev[0]:
                filing_anchors[end] = (filed, "10-K")
    for end, (filed, _, _) in ni_q.items():
        if filed >= "2009-01-01" and end not in filing_anchors:
            try:
                lag_days = (datetime.strptime(filed, "%Y-%m-%d") - datetime.strptime(end, "%Y-%m-%d")).days
            except Exception:
                continue
            if lag_days < -5 or lag_days > 150:
                continue
            filing_anchors[end] = (filed, "10-Q")

    def _split_adj(
        shares_raw: float,
        measure_date: str,
        filed_date: str,
        prev_raw: Optional[float] = None,
    ) -> float:
        if shares_raw <= 0 or not math.isfinite(shares_raw):
            return np.nan
        mult = 1.0
        for s_dt, ratio in splits:
            if ratio <= 0:
                continue
            if s_dt > filed_date:
                mult *= ratio
            elif measure_date < s_dt <= filed_date:
                # Split occurred between period_end and filing date (ASC 260 retroactive reporting).
                # Causally compare against prior filing's raw shares to avoid double-multiplying.
                if prev_raw is not None and prev_raw > 0 and math.isfinite(prev_raw):
                    dist_pre = abs(math.log(max(shares_raw / prev_raw, 1e-9)))
                    dist_post = abs(math.log(max(shares_raw / (prev_raw * ratio), 1e-9)))
                    if dist_pre < dist_post:
                        mult *= ratio
        return float(shares_raw * mult)

    # All share observations list: (measure_date, filed, raw_shares, priority)
    sh_obs: list[tuple[str, str, float, int]] = []
    for end, (filed, val) in dei_sh.items():
        if val > 0:
            sh_obs.append((end, filed, val, 0))
    for end, (filed, val) in gaap_sh.items():
        if val > 0:
            sh_obs.append((end, filed, val, 1))
    sh_obs.sort(key=lambda x: (x[1], x[0]))

    def _pick_instant(inst_map: dict[str, tuple[str, float]], target_end: str, target_filed: str) -> float:
        if target_end in inst_map and inst_map[target_end][0] <= target_filed:
            return float(inst_map[target_end][1])
        cands = [(e, v[1]) for e, v in inst_map.items() if e <= target_end and v[0] <= target_filed]
        if cands:
            cands.sort(key=lambda x: x[0])
            return float(cands[-1][1])
        return float("nan")

    def _pick_shares(
        target_end: str,
        target_filed: str,
        prev_raw: Optional[float] = None,
    ) -> tuple[float, float]:
        # Prefer share measurement matching the filing date window (within 35 days after period_end and filed <= target_filed)
        cands = [x for x in sh_obs if x[1] <= target_filed]
        if not cands:
            return float("nan"), float("nan")
        # Exact/near match by filed date first, preferring DEI cover page shares (priority 0)
        same_filing = [x for x in cands if abs((datetime.strptime(target_filed, "%Y-%m-%d") - datetime.strptime(x[1], "%Y-%m-%d")).days) <= 7]
        if same_filing:
            same_filing.sort(key=lambda x: (x[3], -abs((datetime.strptime(target_end, "%Y-%m-%d") - datetime.strptime(x[0], "%Y-%m-%d")).days)))
            m_dt, _, raw_s, _ = same_filing[0]
            return float(raw_s), _split_adj(raw_s, m_dt, target_filed, prev_raw=prev_raw)
        # Fallback: latest prior share observation
        cands.sort(key=lambda x: (x[0], -x[3]))
        m_dt, _, raw_s, _ = cands[-1]
        return float(raw_s), _split_adj(raw_s, m_dt, target_filed, prev_raw=prev_raw)

    rows: list[dict[str, Any]] = []
    ordered_anchors = sorted(filing_anchors.items(), key=lambda kv: (kv[1][0], kv[0]))
    prev_raw_valid: Optional[float] = None
    prev_adj_valid: Optional[float] = None

    for end, (filed, form) in ordered_anchors:
        rev = _compute_ttm_at_end(flows["rev"][0], flows["rev"][1], end, filed)
        cost_rev = _compute_ttm_at_end(flows["cost_of_rev"][0], flows["cost_of_rev"][1], end, filed)
        gp = _compute_ttm_at_end(flows["gp"][0], flows["gp"][1], end, filed)
        ebit = _compute_ttm_at_end(flows["ebit"][0], flows["ebit"][1], end, filed)
        ni = _compute_ttm_at_end(flows["ni"][0], flows["ni"][1], end, filed)
        cfo = _compute_ttm_at_end(flows["cfo"][0], flows["cfo"][1], end, filed)
        capex_raw = _compute_ttm_at_end(flows["capex"][0], flows["capex"][1], end, filed)

        assets = _pick_instant(instants["assets"], end, filed)
        ca = _pick_instant(instants["ca"], end, filed)
        cl = _pick_instant(instants["cl"], end, filed)
        liab = _pick_instant(instants["liab"], end, filed)
        equity = _pick_instant(instants["equity"], end, filed)
        cash = _pick_instant(instants["cash"], end, filed)
        lt_debt = _pick_instant(instants["lt_debt"], end, filed)
        st_debt = _pick_instant(instants["st_debt"], end, filed)
        re_val = _pick_instant(instants["re"], end, filed)
        sh_raw, sh_adj = _pick_shares(end, filed, prev_raw=prev_raw_valid)

        if not math.isfinite(assets) or assets <= 0 or not math.isfinite(sh_adj) or sh_adj <= 0:
            continue
        if rev is None and ebit is None and ni is None:
            continue

        # Strictly causal share-count XBRL unit-scale & outlier guard (zero look-ahead)
        if prev_adj_valid is not None and prev_adj_valid > 0 and (
            sh_adj < prev_adj_valid * 0.125 or sh_adj > prev_adj_valid * 8.0
        ):
            fixed_adj: Optional[float] = None
            for scale_f in (1e3, 1e6, 1e-3, 1e-6):
                cand_adj = sh_adj * scale_f
                if prev_adj_valid * 0.55 <= cand_adj <= prev_adj_valid * 1.80:
                    fixed_adj = cand_adj
                    sh_raw = sh_raw * scale_f
                    break
            if fixed_adj is not None:
                sh_adj = fixed_adj
            elif sh_adj < prev_adj_valid * 0.10 or sh_adj > prev_adj_valid * 10.0:
                sh_adj = prev_adj_valid

        prev_adj_valid = float(sh_adj)
        if math.isfinite(sh_raw) and sh_raw > 0:
            prev_raw_valid = float(sh_raw)

        if gp is None or not math.isfinite(gp):
            if rev is not None and cost_rev is not None:
                gp = float(rev) - float(cost_rev)
            elif ebit is not None:
                gp = float(ebit)
            elif rev is not None:
                gp = float(rev) * 0.40
        if ebit is None or not math.isfinite(ebit):
            ebit = float(ni) if ni is not None else float(gp) * 0.5
        if ni is None or not math.isfinite(ni):
            ni = float(ebit) * 0.79
        if cfo is None or not math.isfinite(cfo):
            cfo = float(ni)
        capex = abs(float(capex_raw)) if (capex_raw is not None and math.isfinite(capex_raw)) else 0.0
        fcf = float(cfo) - capex
        if not math.isfinite(liab):
            liab = (assets - equity) if math.isfinite(equity) else 0.0
        if not math.isfinite(equity):
            equity = max(assets - liab, assets * 0.1)
        cash = 0.0 if not math.isfinite(cash) else float(cash)
        debt = (0.0 if not math.isfinite(lt_debt) else float(lt_debt)) + (0.0 if not math.isfinite(st_debt) else float(st_debt))

        rows.append(
            {
                "ticker": sym,
                "filed": filed,
                "period_end": end,
                "form": form,
                "rev": round(float(rev), 2) if rev is not None and math.isfinite(rev) else np.nan,
                "gp": round(float(gp), 2) if gp is not None and math.isfinite(gp) else np.nan,
                "ebit": round(float(ebit), 2),
                "ni": round(float(ni), 2),
                "cfo": round(float(cfo), 2),
                "capex": round(float(capex), 2),
                "fcf": round(float(fcf), 2),
                "assets": round(float(assets), 2),
                "ca": round(float(ca), 2) if math.isfinite(ca) else np.nan,
                "cl": round(float(cl), 2) if math.isfinite(cl) else np.nan,
                "liab": round(float(liab), 2),
                "equity": round(float(equity), 2),
                "cash": round(float(cash), 2),
                "debt": round(float(debt), 2),
                "re": round(float(re_val), 2) if math.isfinite(re_val) else 0.0,
                "shares_raw": round(float(sh_raw), 0),
                "shares_split_adj": round(float(sh_adj), 0),
            }
        )

    return rows


def _yfinance_fallback_rows(sym: str, splits: list[tuple[str, float]]) -> list[dict[str, Any]]:
    """Emergency fallback using yfinance financial statements when SEC companyfacts is missing."""
    try:
        tk = yf.Ticker(sym)
        fin = tk.financials
        bs = tk.balance_sheet
        cf = tk.cashflow
        sh_now = tk.fast_info.get("shares") if hasattr(tk, "fast_info") else None
        if bs is None or bs.empty or not sh_now:
            return []
        rows: list[dict[str, Any]] = []
        for col in bs.columns:
            p_end = pd.Timestamp(col).strftime("%Y-%m-%d")
            filed = (pd.Timestamp(col) + pd.Timedelta(days=55)).strftime("%Y-%m-%d")

            def _g(df: pd.DataFrame, keys: list[str], default: float = np.nan) -> float:
                if df is None or df.empty or col not in df.columns:
                    return default
                for k in keys:
                    if k in df.index and pd.notna(df.loc[k, col]):
                        return float(df.loc[k, col])
                return default

            assets = _g(bs, ["Total Assets"])
            if not math.isfinite(assets) or assets <= 0:
                continue
            rev = _g(fin, ["Total Revenue", "Operating Revenue"])
            gp = _g(fin, ["Gross Profit"])
            ebit = _g(fin, ["Operating Income", "EBIT"])
            ni = _g(fin, ["Net Income"])
            cfo = _g(cf, ["Operating Cash Flow"])
            capex = abs(_g(cf, ["Capital Expenditure"], 0.0))
            equity = _g(bs, ["Stockholders Equity", "Common Stock Equity"], assets * 0.3)
            liab = _g(bs, ["Total Liabilities Net Minority Interest"], assets - equity)
            ca = _g(bs, ["Current Assets"])
            cl = _g(bs, ["Current Liabilities"])
            cash = _g(bs, ["Cash And Cash Equivalents"], 0.0)
            debt = _g(bs, ["Total Debt"], 0.0)
            re_val = _g(bs, ["Retained Earnings"], 0.0)
            if not math.isfinite(ebit) or not math.isfinite(ni):
                continue
            rows.append(
                {
                    "ticker": sym,
                    "filed": filed,
                    "period_end": p_end,
                    "form": "10-K",
                    "rev": rev,
                    "gp": gp if math.isfinite(gp) else ebit,
                    "ebit": ebit,
                    "ni": ni,
                    "cfo": cfo if math.isfinite(cfo) else ni,
                    "capex": capex,
                    "fcf": (cfo if math.isfinite(cfo) else ni) - capex,
                    "assets": assets,
                    "ca": ca,
                    "cl": cl,
                    "liab": liab,
                    "equity": equity,
                    "cash": cash,
                    "debt": debt,
                    "re": re_val,
                    "shares_raw": float(sh_now),
                    "shares_split_adj": float(sh_now),
                }
            )
        return rows
    except Exception:
        return []


def fetch_sec_fundamentals(
    tickers: Optional[list[str]] = None,
    force_refresh: bool = False,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return (fundamentals_df, unadj_close_df) cached cleanly on disk and in memory."""
    syms = list(dict.fromkeys(tickers or STOCK_11SECTOR_UNIVERSE))
    if not force_refresh and "df" in _MEM_FUND_CACHE and "unadj" in _MEM_FUND_CACHE:
        return _MEM_FUND_CACHE["df"], _MEM_FUND_CACHE["unadj"]

    unadj_df, splits_map = fetch_unadj_close_and_splits(syms, force_refresh=force_refresh)

    if (
        not force_refresh
        and _cache_is_fresh(SEC_FUNDAMENTALS_CACHE_PATH, 168.0)
        and not unadj_df.empty
    ):
        try:
            cached_df = pd.read_csv(SEC_FUNDAMENTALS_CACHE_PATH)
            if not cached_df.empty and cached_df["ticker"].nunique() >= min(len(syms), 60):
                _MEM_FUND_CACHE["df"] = cached_df
                _MEM_FUND_CACHE["unadj"] = unadj_df
                return cached_df, unadj_df
        except Exception:
            pass

    existing_df = pd.DataFrame()
    if SEC_FUNDAMENTALS_CACHE_PATH.exists():
        try:
            existing_df = pd.read_csv(SEC_FUNDAMENTALS_CACHE_PATH)
        except Exception:
            existing_df = pd.DataFrame()

    cik_map: dict[str, list[str]] = {}
    try:
        tk_json = _sec_fetch_json("https://www.sec.gov/files/company_tickers.json")
        primary_map = {str(v["ticker"]).upper(): str(v["cik_str"]).zfill(10) for v in tk_json.values()}
        for s in syms:
            ciks: list[str] = []
            if s in primary_map:
                ciks.append(primary_map[s])
            for leg in LEGACY_CIK_MAP.get(s, []):
                if leg not in ciks:
                    ciks.append(leg)
            if ciks:
                cik_map[s] = ciks
    except Exception:
        cik_map = {}

    def _process_one(sym: str) -> list[dict[str, Any]]:
        ciks = cik_map.get(sym, [])
        cf_list: list[dict[str, Any]] = []
        for cik in ciks:
            try:
                cf_list.append(_sec_fetch_json(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json"))
            except Exception:
                pass
        rows = _parse_company_facts_for_ticker(sym, cf_list, splits_map.get(sym, [])) if cf_list else []
        if not rows:
            rows = _yfinance_fallback_rows(sym, splits_map.get(sym, []))
        return rows

    all_rows: list[dict[str, Any]] = []
    if cik_map:
        with ThreadPoolExecutor(max_workers=4) as pool:
            futs = {pool.submit(_process_one, s): s for s in syms}
            for fut in as_completed(futs):
                s = futs[fut]
                try:
                    rows = fut.result()
                    if rows:
                        all_rows.extend(rows)
                    elif not existing_df.empty:
                        all_rows.extend(existing_df[existing_df["ticker"] == s].to_dict("records"))
                except Exception:
                    if not existing_df.empty:
                        all_rows.extend(existing_df[existing_df["ticker"] == s].to_dict("records"))

    if all_rows:
        out_df = pd.DataFrame(all_rows).sort_values(["ticker", "filed", "period_end"]).reset_index(drop=True)
        SEC_FUNDAMENTALS_CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
        out_df.to_csv(SEC_FUNDAMENTALS_CACHE_PATH, index=False)
    elif not existing_df.empty:
        out_df = existing_df
    else:
        raise RuntimeError("Could not load SEC fundamentals and no cache exists.")

    _MEM_FUND_CACHE["df"] = out_df
    _MEM_FUND_CACHE["unadj"] = unadj_df
    return out_df, unadj_df


def prepare_fundamentals_index(fund_df: pd.DataFrame) -> dict[str, list[dict[str, Any]]]:
    """Group SEC filing rows by ticker sorted chronologically by filed date."""
    grouped: dict[str, list[dict[str, Any]]] = {}
    if fund_df is None or fund_df.empty:
        return grouped
    for sym, grp in fund_df.groupby("ticker"):
        recs = grp.sort_values(["filed", "period_end"]).to_dict("records")
        grouped[str(sym).upper()] = recs
    return grouped


def compute_vi_metrics_for_ticker(
    sym: str,
    recs: list[dict[str, Any]],
    unadj_px: float,
    dt_str: str,
) -> Optional[dict[str, Any]]:
    """Compute strictly point-in-time mathematical VI ratios for one stock on date dt_str."""
    if not recs or not math.isfinite(unadj_px) or unadj_px <= 0.0:
        return None
    avail = [r for r in recs if str(r.get("filed", "")) <= dt_str]
    if not avail:
        return None
    cur = avail[-1]
    sh_adj = float(cur.get("shares_split_adj") or 0.0)
    assets = float(cur.get("assets") or 0.0)
    if sh_adj <= 0.0 or assets <= 0.0:
        return None

    # Find prior-year filing (~270-550 days before current period_end) with filed <= dt_str
    cur_end_dt = datetime.strptime(str(cur["period_end"]), "%Y-%m-%d")
    prev = None
    for cand in reversed(avail[:-1]):
        cand_end_dt = datetime.strptime(str(cand["period_end"]), "%Y-%m-%d")
        diff_d = (cur_end_dt - cand_end_dt).days
        if 270 <= diff_d <= 550:
            prev = cand
            break

    mkt_cap = float(unadj_px) * sh_adj
    if mkt_cap <= 0.0:
        return None

    debt = float(cur.get("debt") or 0.0)
    cash = float(cur.get("cash") or 0.0)
    equity = float(cur.get("equity") or 0.0)
    liab = float(cur.get("liab") or max(assets - equity, 0.0))
    rev = float(cur.get("rev") or 0.0) if pd.notna(cur.get("rev")) else 0.0
    gp = float(cur.get("gp") or 0.0) if pd.notna(cur.get("gp")) else 0.0
    ebit = float(cur.get("ebit") or 0.0)
    ni = float(cur.get("ni") or 0.0)
    cfo = float(cur.get("cfo") or 0.0)
    fcf = float(cur.get("fcf") or 0.0)
    ca = float(cur["ca"]) if pd.notna(cur.get("ca")) else float("nan")
    cl = float(cur["cl"]) if pd.notna(cur.get("cl")) else float("nan")
    re_val = float(cur.get("re") or 0.0)

    is_fin = STOCK_TO_SECTOR_MAP.get(sym) == "financials"
    ev = max(mkt_cap + debt - cash, mkt_cap * 0.50)

    ey_raw = (ni / mkt_cap) if is_fin else (ebit / ev)
    ey = float(np.clip(ey_raw, -0.50, 0.50))
    fcf_yield = float(np.clip(fcf / mkt_cap, -0.50, 0.50))
    bm_ratio = float(np.clip(equity / mkt_cap, -0.50, 3.0))

    invested_cap = max(equity + debt - cash, assets * 0.15)
    roic_raw = (ni / max(equity, assets * 0.05)) if is_fin else ((ebit * 0.79) / invested_cap)
    roic = float(np.clip(roic_raw, -0.50, 1.00))
    roe = float(np.clip(ni / max(equity, assets * 0.05), -0.50, 1.50))
    roa = float(np.clip(ni / assets, -0.50, 0.60))
    gpa = float(np.clip(gp / assets, -0.30, 1.50)) if gp else 0.0
    op_margin = float(np.clip(ebit / rev, -0.50, 0.80)) if rev > 0 else 0.0
    fcf_margin = float(np.clip(fcf / rev, -0.50, 0.80)) if rev > 0 else 0.0
    accruals = float(np.clip((ni - cfo) / assets, -0.50, 0.50))
    debt_ratio = float(np.clip(debt / assets, 0.0, 2.0))

    if prev is not None and float(prev.get("shares_split_adj") or 0.0) > 0:
        prev_sh = float(prev["shares_split_adj"])
        buyback_yield = float(np.clip(-(sh_adj - prev_sh) / prev_sh, -0.25, 0.25))
    else:
        buyback_yield = 0.0

    # Piotroski F-Score (9 tests, normalized out of 9 when current ratio is N/A for banks)
    tests_avail = 4
    tests_pass = (
        int(roa > 0.0)
        + int(cfo > 0.0)
        + int(cfo > ni)
    )
    # Test 4: delta ROA
    if prev is not None and float(prev.get("assets") or 0.0) > 0:
        prev_assets = float(prev["assets"])
        prev_roa = float(prev.get("ni") or 0.0) / prev_assets
        tests_pass += int(roa > prev_roa)
        # Test 5: decrease in leverage
        prev_debt_ratio = float(prev.get("debt") or 0.0) / prev_assets
        tests_avail += 1
        tests_pass += int(debt_ratio <= prev_debt_ratio + 0.005)
        # Test 6: increase in current ratio (skip banks/REITs if CA/CL unavailable)
        if math.isfinite(ca) and math.isfinite(cl) and cl > 0 and pd.notna(prev.get("ca")) and pd.notna(prev.get("cl")) and float(prev["cl"]) > 0:
            tests_avail += 1
            tests_pass += int((ca / cl) > (float(prev["ca"]) / float(prev["cl"])))
        # Test 7: no dilution
        prev_sh = float(prev.get("shares_split_adj") or 0.0)
        if prev_sh > 0:
            tests_avail += 1
            tests_pass += int(sh_adj <= prev_sh * 1.015)
        # Test 8: higher gross margin
        prev_rev = float(prev.get("rev") or 0.0) if pd.notna(prev.get("rev")) else 0.0
        prev_gp = float(prev.get("gp") or 0.0) if pd.notna(prev.get("gp")) else 0.0
        if rev > 0 and prev_rev > 0 and gp > 0 and prev_gp > 0:
            tests_avail += 1
            tests_pass += int((gp / rev) > (prev_gp / prev_rev) - 0.002)
        # Test 9: higher asset turnover
        if rev > 0 and prev_rev > 0:
            tests_avail += 1
            tests_pass += int((rev / assets) > (prev_rev / prev_assets))
    else:
        # Without YoY comparison, award partial stability points if low leverage & solid margin
        tests_avail = 4
        tests_pass += int(ebit > 0.0)

    f_score = round(tests_pass * 9.0 / max(tests_avail, 1), 1)

    # Altman Z-Score (standard for non-Financials, solvency proxy for Financials)
    if is_fin:
        eq_ratio = equity / assets
        altman_z = round(1.8 + 2.5 * float(eq_ratio >= 0.07) + 1.2 * float(roa > 0.005) + 0.5 * float(cfo > 0.0), 2)
    else:
        wc_a = ((ca - cl) / assets) if (math.isfinite(ca) and math.isfinite(cl)) else 0.0
        re_a = re_val / assets
        ebit_a = ebit / assets
        mv_tl = mkt_cap / max(liab, assets * 0.05)
        s_a = rev / assets
        z_raw = 1.2 * wc_a + 1.4 * re_a + 3.3 * ebit_a + 0.6 * min(mv_tl, 25.0) + 1.0 * s_a
        altman_z = round(float(np.clip(z_raw, -5.0, 20.0)), 2)

    return {
        "ticker": sym,
        "sector_id": STOCK_TO_SECTOR_MAP.get(sym, "other"),
        "is_fin": is_fin,
        "filed": str(cur["filed"]),
        "period_end": str(cur["period_end"]),
        "unadj_px": round(float(unadj_px), 2),
        "mkt_cap_b": round(mkt_cap / 1e9, 2),
        "ev_b": round(ev / 1e9, 2),
        "ey_pct": round(ey * 100.0, 2),
        "fcf_yield_pct": round(fcf_yield * 100.0, 2),
        "bm_ratio": round(bm_ratio, 3),
        "pe": round(mkt_cap / ni, 1) if ni > 0 else None,
        "ev_ebit": round(ev / ebit, 1) if (not is_fin and ebit > 0) else None,
        "roic_pct": round(roic * 100.0, 2),
        "roe_pct": round(roe * 100.0, 2),
        "roa_pct": round(roa * 100.0, 2),
        "gpa_pct": round(gpa * 100.0, 2),
        "op_margin_pct": round(op_margin * 100.0, 2),
        "fcf_margin_pct": round(fcf_margin * 100.0, 2),
        "accruals_pct": round(accruals * 100.0, 2),
        "buyback_yield_pct": round(buyback_yield * 100.0, 2),
        "debt_ratio_pct": round(debt_ratio * 100.0, 1),
        "f_score": f_score,
        "altman_z": altman_z,
        "cfo": cfo,
        "ebit": ebit,
        "ey": ey,
        "fcf_yield": fcf_yield,
        "bm": bm_ratio,
        "roic": roic,
        "gpa": gpa,
        "op_margin": op_margin,
        "accruals": accruals,
        "buyback_yield": buyback_yield,
        "debt_ratio": debt_ratio,
    }


if __name__ == "__main__":
    df_f, df_u = fetch_sec_fundamentals(force_refresh=True)
    idx_f = prepare_fundamentals_index(df_f)
    print(f"SEC Fundamentals cached: {len(df_f)} rows across {len(idx_f)}/{len(STOCK_11SECTOR_UNIVERSE)} tickers")
    for test_sym in ["AAPL", "NVDA", "GOOGL", "JPM", "XOM", "EQIX", "PCG"]:
        recs = idx_f.get(test_sym, [])
        if recs and test_sym in df_u.columns:
            s_u = pd.to_numeric(df_u[test_sym], errors="coerce").dropna()
            # 2014 check
            s_14 = s_u.loc["2014-06-01":"2014-06-30"]
            if len(s_14) > 0:
                m14 = compute_vi_metrics_for_ticker(test_sym, recs, float(s_14.iloc[-1]), "2014-06-30")
                if m14:
                    print(f"  {test_sym:5s} @ 2014-06: MktCap=${m14['mkt_cap_b']:7.1f}B | EY={m14['ey_pct']:5.1f}% | ROIC={m14['roic_pct']:5.1f}% | F={m14['f_score']} | Z={m14['altman_z']}")
            m_now = compute_vi_metrics_for_ticker(test_sym, recs, float(s_u.iloc[-1]), df_u.index[-1].strftime("%Y-%m-%d"))
            if m_now:
                print(f"  {test_sym:5s} @ NOW    : MktCap=${m_now['mkt_cap_b']:7.1f}B | EY={m_now['ey_pct']:5.1f}% | FCF={m_now['fcf_yield_pct']:5.1f}% | ROIC={m_now['roic_pct']:5.1f}% | GPA={m_now['gpa_pct']:5.1f}% | F={m_now['f_score']} | Z={m_now['altman_z']} (filed {m_now['filed']})")
