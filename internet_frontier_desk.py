"""System 19 — Global Internet Quant Discovery & Pure-Stdlib Statistical Frontier Desk.

100% pure Python standard library (zero numpy/pandas/scipy/requests) so both the local
Tornado server (app.py) and Vercel zero-dependency serverless runtime (api/index.py) can
execute live telemetry merges and interactive statistical calculators directly.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
import csv
from datetime import datetime, timedelta, timezone
import io
import json
import math
from pathlib import Path
import re
import time
from typing import Any
import urllib.error
from urllib.parse import quote_plus
import urllib.request

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
CACHE_PATH = DATA_DIR / "sys19_desk_cache.json"
SNAP_PATH = BASE_DIR / "api" / "_snapshot" / "sys19_desk.json"

CORE_8_ASSETS = ["SPY", "QQQ", "TLT", "GLD", "DBC", "USO", "UUP", "BTCUSD"]
EVALUE_ASSETS = ["SPY", "QQQ", "GLD", "TLT", "BTCUSD", "UUP"]
BOCPD_ASSETS = ["SPY", "QQQ", "GLD", "TLT", "BTCUSD"]
FINRA_TICKERS = ["SPY", "QQQ", "GLD", "IBIT", "NVDA", "AAPL", "TSLA", "TLT", "HYG", "SMH"]

_UA = "AlphaVaultQuantLab/1.0 (https://github.com/alphavault; research@alphavault.local)"

FRED_META: list[dict[str, Any]] = [
    {"id": "BAMLH0A0HYM2", "label": "US High Yield OAS", "unit": "%", "category": "credit", "warn": 4.0, "stress": 5.0},
    {"id": "BAMLC0A0CM", "label": "US Inv-Grade OAS", "unit": "%", "category": "credit", "warn": 1.3, "stress": 1.8},
    {"id": "STLFSI4", "label": "St. Louis Fed FSI", "unit": "idx", "category": "stress", "warn": 0.0, "stress": 0.5},
    {"id": "T5YIFR", "label": "5Y5Y Fwd Inflation", "unit": "%", "category": "inflation", "warn": 2.35, "stress": 2.65},
    {"id": "ICSA", "label": "Initial Jobless Claims", "unit": "k", "category": "labor", "warn": 250.0, "stress": 300.0},
    {"id": "THREEFYTP10", "label": "Kim-Wright 10Y Term Prem", "unit": "%", "category": "rates", "warn": 0.75, "stress": 1.25},
    {"id": "SAHMREALTIME", "label": "Sahm Rule Recession", "unit": "pp", "category": "labor", "warn": 0.25, "stress": 0.50},
    {"id": "USEPUINDXD", "label": "US Daily Policy Uncert.", "unit": "idx", "category": "policy", "warn": 180.0, "stress": 300.0},
]

_STABLE_SYMBOLS = ("USDT", "USDC", "USDe", "USDS")


# ---------------------------------------------------------------------------
# Basic numeric / JSON / HTTP helpers
# ---------------------------------------------------------------------------

def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _safe_float(val: Any, default: float | None = None) -> float | None:
    if val is None or val == "" or val == ".":
        return default
    try:
        f = float(val)
    except (TypeError, ValueError):
        return default
    return f if math.isfinite(f) else default


def _r(val: float | None, ndigits: int = 4) -> float:
    if val is None or not math.isfinite(val):
        return 0.0
    return round(float(val), ndigits)


def sanitize_json(obj: Any) -> Any:
    """Recursively ensure no NaN/Inf values survive into JSON payloads."""
    if isinstance(obj, dict):
        return {str(k): sanitize_json(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [sanitize_json(v) for v in obj]
    if isinstance(obj, bool) or obj is None or isinstance(obj, (str, int)):
        return obj
    if isinstance(obj, float):
        return obj if math.isfinite(val := obj) else 0.0
    try:
        f = float(obj)
        return f if math.isfinite(f) else 0.0
    except (TypeError, ValueError):
        return str(obj)


def _logsumexp(vals: list[float]) -> float:
    if not vals:
        return -1e300
    m = max(vals)
    if not math.isfinite(m) or m <= -1e290:
        return -1e300
    s = 0.0
    for v in vals:
        if v - m > -700.0:
            s += math.exp(v - m)
    return m + math.log(max(s, 1e-300))


def _mean(xs: list[float]) -> float:
    return sum(xs) / len(xs) if xs else 0.0


def _std_sample(xs: list[float]) -> float:
    n = len(xs)
    if n < 2:
        return 0.0
    mu = _mean(xs)
    var = sum((x - mu) ** 2 for x in xs) / (n - 1)
    return math.sqrt(max(var, 0.0))


def _percentile_rank(xs: list[float], target: float) -> float:
    if not xs:
        return 50.0
    le = sum(1 for x in xs if x <= target)
    return _r(100.0 * le / len(xs), 1)


def _downsample_indices(n: int, max_pts: int = 180) -> list[int]:
    if n <= max_pts:
        return list(range(n))
    step = (n - 1) / float(max_pts - 1)
    idxs = sorted({int(round(i * step)) for i in range(max_pts)})
    if idxs[0] != 0:
        idxs.insert(0, 0)
    if idxs[-1] != n - 1:
        idxs.append(n - 1)
    return idxs


def _http_get_bytes(url: str, timeout: float = 6.0) -> bytes:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": _UA,
            "Accept": "application/json,text/csv,text/plain,*/*",
        },
        method="GET",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def _http_get_json(url: str, timeout: float = 6.0) -> Any:
    raw = _http_get_bytes(url, timeout=timeout)
    return json.loads(raw.decode("utf-8", errors="replace"))


def _http_post_json(url: str, body: dict[str, Any], timeout: float = 6.0) -> Any:
    data = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        headers={
            "User-Agent": _UA,
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", errors="replace"))


# ---------------------------------------------------------------------------
# Pure-stdlib Live Telemetry Fetchers (verified in #28)
# ---------------------------------------------------------------------------

def _parse_poly_outcome(mkt: dict[str, Any], ev_title: str) -> tuple[str, float] | None:
    raw_prices = mkt.get("outcomePrices")
    raw_outcomes = mkt.get("outcomes")
    try:
        prices = json.loads(raw_prices) if isinstance(raw_prices, str) else list(raw_prices or [])
    except Exception:
        prices = []
    try:
        outcomes = json.loads(raw_outcomes) if isinstance(raw_outcomes, str) else list(raw_outcomes or [])
    except Exception:
        outcomes = []
    if not prices:
        return None
    p_vals = [_safe_float(p, None) for p in prices]
    if not p_vals or p_vals[0] is None:
        return None
    lbl = str(mkt.get("groupItemTitle") or mkt.get("question") or ev_title or "").strip()
    if outcomes and str(outcomes[0]).strip().lower() == "yes":
        prob = p_vals[0] * 100.0
    else:
        prob = p_vals[0] * 100.0
        if outcomes:
            lbl = f"{lbl} ({outcomes[0]})" if lbl else str(outcomes[0])
    if prob < 0.0 or prob > 100.0:
        return None
    return lbl[:120], prob


_POLY_GOLD_RE = re.compile(r"\b(gold|xau|gc)\b", re.IGNORECASE)
_POLY_SPORTS_RE = re.compile(
    r"\b(golden knights|o/u|nhl|nba|nfl|mlb|ufc|ncaa|premier league|champions league|olympic|medal|oscar|grammy|box office|golden globe|spread:|moneyline|stanley cup)\b|\bvs\.?(?:\s|$)",
    re.IGNORECASE,
)


def _poly_event_relevant(title: str, cat: str) -> bool:
    t = title.strip()
    if not t:
        return False
    if cat == "fed":
        return True
    if _POLY_SPORTS_RE.search(t):
        return False
    if cat == "gold":
        return bool(_POLY_GOLD_RE.search(t))
    if cat == "bitcoin":
        return bool(re.search(r"\b(bitcoin|btc)\b", t, re.IGNORECASE))
    if cat == "recession":
        return bool(re.search(r"\b(recession|gdp|downturn|nber)\b", t, re.IGNORECASE))
    if cat == "inflation":
        return bool(re.search(r"\b(inflation|cpi|pce|tariff|rate|fed)\b", t, re.IGNORECASE))
    return True


def _fetch_polymarket(timeout: float = 6.0) -> dict[str, Any]:
    t0 = time.perf_counter()
    rows: list[dict[str, Any]] = []
    seen_ids: set[str] = set()

    def _ingest_event(ev: dict[str, Any], cat: str) -> None:
        eid = str(ev.get("id") or ev.get("slug") or ev.get("title") or "")
        if not eid or eid in seen_ids:
            return
        title = str(ev.get("title") or "").strip()
        if not _poly_event_relevant(title, cat):
            return
        markets = ev.get("markets") or []
        best_mkt = None
        best_vol = -1.0
        for m in markets:
            if m.get("closed") is True:
                continue
            v = _safe_float(m.get("volumeNum"), None)
            if v is None:
                v = _safe_float(m.get("volume"), 0.0) or 0.0
            parsed = _parse_poly_outcome(m, title)
            if parsed is not None and v >= best_vol:
                # For multi-strike events pick highest active probability or volume
                best_vol = v
                best_mkt = (m, parsed)
        if best_mkt is None:
            return
        # If multiple active markets share an event (e.g. Fed cuts), show the highest-probability active outcome
        active_parsed = []
        for m in markets:
            if m.get("closed") is True:
                continue
            parsed = _parse_poly_outcome(m, title)
            if parsed is not None:
                active_parsed.append((parsed[1], parsed[0]))
        if active_parsed:
            active_parsed.sort(key=lambda x: x[0], reverse=True)
            top_prob, top_lbl = active_parsed[0]
        else:
            top_lbl, top_prob = best_mkt[1]
        vol = _safe_float(ev.get("volume"), None)
        if vol is None:
            vol = _safe_float(ev.get("volumeNum"), 0.0) or 0.0
        vol24 = _safe_float(ev.get("volume24hr"), 0.0) or 0.0
        slug = str(ev.get("slug") or "")
        seen_ids.add(eid)
        rows.append({
            "id": eid,
            "category": cat,
            "title": title[:140],
            "outcome_label": top_lbl[:110],
            "prob_pct": _r(top_prob, 1),
            "volume_usd": _r(vol, 0),
            "volume_24h_usd": _r(vol24, 0),
            "end_date": str(ev.get("endDate") or "")[:10],
            "url": f"https://polymarket.com/event/{slug}" if slug else "https://polymarket.com",
        })

    # 1) Fed tag query (most reliable high-signal rates feed)
    fed_data = _http_get_json(
        "https://gamma-api.polymarket.com/events?tag_slug=fed&active=true&closed=false&limit=6&order=volume24hr&ascending=false",
        timeout=timeout,
    )
    if isinstance(fed_data, list):
        for ev in fed_data:
            if isinstance(ev, dict):
                _ingest_event(ev, "fed")

    # 2) Public search queries for recession, inflation, Bitcoin, Gold (parallelized for low latency)
    search_items = [("recession", "recession"), ("inflation", "inflation"), ("Bitcoin", "bitcoin"), ("Gold", "gold")]
    with ThreadPoolExecutor(max_workers=4) as ex:
        futs = {
            ex.submit(
                _http_get_json,
                f"https://gamma-api.polymarket.com/public-search?q={quote_plus(q)}&limit_per_type=6",
                timeout,
            ): cat
            for q, cat in search_items
        }
        for fut in as_completed(futs):
            cat = futs[fut]
            try:
                res = fut.result()
                evs = res.get("events") if isinstance(res, dict) else []
                if isinstance(evs, list):
                    for ev in evs:
                        if isinstance(ev, dict) and not ev.get("closed"):
                            _ingest_event(ev, cat)
            except Exception:
                continue

    rows.sort(key=lambda r: (0 if r["category"] == "fed" else 1, -float(r["volume_24h_usd"]), -float(r["volume_usd"])))
    rows = rows[:16]
    latency_ms = int((time.perf_counter() - t0) * 1000)
    return {
        "ok": len(rows) > 0,
        "latency_ms": latency_ms,
        "data": {
            "status": "LIVE" if rows else "OFFLINE",
            "updated_utc": _utc_now(),
            "events": rows,
        },
    }


def _fetch_kalshi(timeout: float = 6.0) -> dict[str, Any]:
    t0 = time.perf_counter()
    rows: list[dict[str, Any]] = []
    for series in ("KXFEDDECISION", "KXCPI", "KXGDP"):
        try:
            url = (
                f"https://api.elections.kalshi.com/trade-api/v2/events"
                f"?series_ticker={series}&status=open&limit=2&with_nested_markets=true"
            )
            payload = _http_get_json(url, timeout=timeout)
            events = payload.get("events") if isinstance(payload, dict) else []
            if not isinstance(events, list):
                continue
            for ev in events:
                if not isinstance(ev, dict):
                    continue
                ev_title = str(ev.get("title") or series).strip()
                ev_ticker = str(ev.get("event_ticker") or series)
                mkts = ev.get("markets") or []
                parsed_mkts: list[dict[str, Any]] = []
                for m in mkts:
                    if not isinstance(m, dict):
                        continue
                    # Support updated *_dollars / *_fp schema AND legacy cents fallback
                    bid = _safe_float(m.get("yes_bid_dollars"), None)
                    ask = _safe_float(m.get("yes_ask_dollars"), None)
                    last_px = _safe_float(m.get("last_price_dollars"), None)
                    if bid is None:
                        cb = _safe_float(m.get("yes_bid"), None)
                        bid = (cb / 100.0) if cb is not None else 0.0
                    if ask is None:
                        ca = _safe_float(m.get("yes_ask"), None)
                        ask = (ca / 100.0) if ca is not None else 0.0
                    if last_px is None:
                        cl = _safe_float(m.get("last_price"), None)
                        last_px = (cl / 100.0) if cl is not None else None
                    if bid > 0.0 and ask > 0.0 and ask >= bid:
                        prob = 0.5 * (bid + ask) * 100.0
                    elif last_px is not None and 0.0 <= last_px <= 1.0:
                        prob = last_px * 100.0
                    elif ask > 0.0 and ask <= 1.0:
                        prob = ask * 100.0
                    else:
                        prob = 0.0
                    vol = _safe_float(m.get("volume_fp"), None)
                    if vol is None:
                        vol = _safe_float(m.get("volume"), 0.0) or 0.0
                    oi = _safe_float(m.get("open_interest_fp"), None)
                    if oi is None:
                        oi = _safe_float(m.get("open_interest"), 0.0) or 0.0
                    strike = str(m.get("yes_sub_title") or m.get("subtitle") or m.get("title") or m.get("ticker") or "")
                    parsed_mkts.append({
                        "series_ticker": series,
                        "event_ticker": ev_ticker,
                        "title": ev_title[:120],
                        "subtitle": str(ev.get("sub_title") or "")[:90],
                        "strike_label": strike[:90],
                        "yes_bid": _r(bid, 4),
                        "yes_ask": _r(ask, 4),
                        "prob_pct": _r(min(100.0, max(0.0, prob)), 1),
                        "volume": _r(vol, 0),
                        "open_interest": _r(oi, 0),
                        "close_time": str(m.get("close_time") or "")[:10],
                    })
                # Keep top 6 strikes by volume per event
                parsed_mkts.sort(key=lambda x: (-float(x["volume"]), -float(x["prob_pct"])))
                rows.extend(parsed_mkts[:6])
        except Exception:
            continue
    rows.sort(key=lambda x: (x["series_ticker"], -float(x["volume"])))
    latency_ms = int((time.perf_counter() - t0) * 1000)
    return {
        "ok": len(rows) > 0,
        "latency_ms": latency_ms,
        "data": {
            "status": "LIVE" if rows else "OFFLINE",
            "updated_utc": _utc_now(),
            "events": rows[:18],
        },
    }


def _fetch_fred_single(meta: dict[str, Any], timeout: float) -> dict[str, Any] | None:
    sid = meta["id"]
    url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}"
    raw = _http_get_bytes(url, timeout=timeout).decode("utf-8", errors="replace")
    reader = csv.reader(io.StringIO(raw))
    next(reader, None)
    dates: list[str] = []
    vals: list[float] = []
    for row in reader:
        if len(row) < 2:
            continue
        v = _safe_float(row[1], None)
        if v is None:
            continue
        if sid == "ICSA":
            v = v / 1000.0  # Display in thousands (k)
        dates.append(row[0].strip())
        vals.append(v)
    if not vals:
        return None
    latest = vals[-1]
    prev = vals[-2] if len(vals) >= 2 else latest
    delta = latest - prev
    pctile = _percentile_rank(vals, latest)
    if latest >= meta["stress"]:
        sig = "STRESS"
    elif latest >= meta["warn"]:
        sig = "ELEVATED"
    else:
        sig = "NORMAL"
    tail_n = min(len(vals), 252)
    t_dates = dates[-tail_n:]
    t_vals = vals[-tail_n:]
    idxs = _downsample_indices(len(t_vals), 60)
    return {
        "id": sid,
        "label": meta["label"],
        "unit": meta["unit"],
        "category": meta["category"],
        "as_of_date": dates[-1],
        "latest": _r(latest, 4 if sid in ("STLFSI4", "THREEFYTP10", "SAHMREALTIME") else 2),
        "prev": _r(prev, 4 if sid in ("STLFSI4", "THREEFYTP10", "SAHMREALTIME") else 2),
        "delta": _r(delta, 4 if sid in ("STLFSI4", "THREEFYTP10", "SAHMREALTIME") else 2),
        "pctile": pctile,
        "signal": sig,
        "n_obs": len(vals),
        "trend_dates": [t_dates[i] for i in idxs],
        "trend_values": [_r(t_vals[i], 4) for i in idxs],
    }


def _fetch_fred_bundle(timeout: float = 6.0) -> dict[str, Any]:
    t0 = time.perf_counter()
    results: dict[str, dict[str, Any]] = {}
    with ThreadPoolExecutor(max_workers=4) as ex:
        futs = {ex.submit(_fetch_fred_single, m, timeout): m["id"] for m in FRED_META}
        for fut in as_completed(futs):
            sid = futs[fut]
            try:
                item = fut.result()
                if item is not None:
                    results[sid] = item
            except Exception:
                continue
    ordered = [results[m["id"]] for m in FRED_META if m["id"] in results]
    latency_ms = int((time.perf_counter() - t0) * 1000)
    return {
        "ok": len(ordered) > 0,
        "latency_ms": latency_ms,
        "data": {
            "status": "LIVE" if ordered else "OFFLINE",
            "updated_utc": _utc_now(),
            "series": ordered,
        },
    }


def _fetch_treasury_auctions(timeout: float = 6.0) -> dict[str, Any]:
    t0 = time.perf_counter()
    auctions: list[dict[str, Any]] = []
    avg_rates: list[dict[str, Any]] = []
    try:
        url = (
            "https://api.fiscaldata.treasury.gov/services/api/fiscal_service/v1/accounting/od/auctions_query"
            "?filter=security_type:in:(Note,Bond)&sort=-issue_date&page[size]=25"
        )
        payload = _http_get_json(url, timeout=timeout)
        for row in (payload.get("data") or []):
            btc = _safe_float(row.get("bid_to_cover_ratio"), None)
            if btc is None or btc <= 0.0:
                continue
            hy = _safe_float(row.get("high_yield"), None)
            tot = _safe_float(row.get("total_accepted"), None)
            ind = _safe_float(row.get("indirect_bidder_accepted"), None)
            dir_b = _safe_float(row.get("direct_bidder_accepted"), None)
            pd_b = _safe_float(row.get("primary_dealer_accepted"), None)
            ind_pct = (ind / tot * 100.0) if (ind is not None and tot and tot > 0) else None
            dir_pct = (dir_b / tot * 100.0) if (dir_b is not None and tot and tot > 0) else None
            pd_pct = (pd_b / tot * 100.0) if (pd_b is not None and tot and tot > 0) else None
            if btc < 2.2 or (ind_pct is not None and ind_pct < 55.0):
                sig = "WEAK"
            elif btc >= 2.6 and (ind_pct is not None and ind_pct >= 65.0):
                sig = "STRONG"
            else:
                sig = "NORMAL"
            auctions.append({
                "issue_date": str(row.get("issue_date") or ""),
                "security_type": str(row.get("security_type") or ""),
                "security_term": str(row.get("security_term") or ""),
                "cusip": str(row.get("cusip") or ""),
                "bid_to_cover": _r(btc, 2),
                "high_yield_pct": _r(hy, 3) if hy is not None else 0.0,
                "indirect_pct": _r(ind_pct, 1),
                "direct_pct": _r(dir_pct, 1),
                "primary_dealer_pct": _r(pd_pct, 1),
                "total_accepted_b": _r((tot / 1e9) if tot else None, 2),
                "signal": sig,
            })
            if len(auctions) >= 10:
                break
    except Exception:
        pass

    try:
        url_r = (
            "https://api.fiscaldata.treasury.gov/services/api/fiscal_service/v2/accounting/od/avg_interest_rates"
            "?sort=-record_date&page[size]=18"
        )
        payload_r = _http_get_json(url_r, timeout=timeout)
        seen_desc: set[str] = set()
        want_order = (
            "Treasury Bills",
            "Treasury Notes",
            "Treasury Bonds",
            "Treasury Inflation-Protected Securities (TIPS)",
            "Treasury Floating Rate Note (FRN)",
            "Total Interest-bearing Debt",
        )
        raw_map: dict[str, dict[str, Any]] = {}
        for row in (payload_r.get("data") or []):
            desc = str(row.get("security_desc") or "").strip()
            if not desc or desc in seen_desc:
                continue
            rate = _safe_float(row.get("avg_interest_rate_amt"), None)
            if rate is None:
                continue
            seen_desc.add(desc)
            raw_map[desc] = {
                "record_date": str(row.get("record_date") or ""),
                "security_desc": desc,
                "avg_rate_pct": _r(rate, 3),
            }
        for k in want_order:
            if k in raw_map:
                avg_rates.append(raw_map[k])
        if not avg_rates:
            avg_rates = list(raw_map.values())[:6]
    except Exception:
        pass

    ok = len(auctions) > 0 or len(avg_rates) > 0
    latency_ms = int((time.perf_counter() - t0) * 1000)
    return {
        "ok": ok,
        "latency_ms": latency_ms,
        "data": {
            "status": "LIVE" if ok else "OFFLINE",
            "updated_utc": _utc_now(),
            "auctions": auctions,
            "avg_rates": avg_rates,
        },
    }


def _fetch_finra_regsho(timeout: float = 6.0) -> dict[str, Any]:
    t0 = time.perf_counter()
    target_set = set(FINRA_TICKERS)
    today = datetime.now(timezone.utc).date()
    for step in range(8):
        dt = today - timedelta(days=step)
        if dt.weekday() >= 5:
            continue
        ds = dt.strftime("%Y%m%d")
        url = f"https://cdn.finra.org/equity/regsho/daily/CNMSshvol{ds}.txt"
        try:
            raw = _http_get_bytes(url, timeout=timeout).decode("utf-8", errors="replace")
        except Exception:
            continue
        lines = raw.splitlines()
        if len(lines) < 10:
            continue
        agg: dict[str, list[float]] = {}
        total_tickers = 0
        all_exempt_pcts: list[float] = []
        for ln in lines[1:]:
            parts = ln.split("|")
            if len(parts) < 5:
                continue
            sym = parts[1].strip().upper()
            sv = _safe_float(parts[2], 0.0) or 0.0
            ev = _safe_float(parts[3], 0.0) or 0.0
            tv = _safe_float(parts[4], 0.0) or 0.0
            if tv <= 0.0:
                continue
            total_tickers += 1
            if tv >= 5_000_000.0 and ev > 0.0:
                all_exempt_pcts.append(100.0 * ev / tv)
            if sym in target_set:
                cur = agg.get(sym)
                if cur is None:
                    agg[sym] = [sv, ev, tv]
                else:
                    cur[0] += sv
                    cur[1] += ev
                    cur[2] += tv
        if not agg:
            continue
        if all_exempt_pcts:
            all_exempt_pcts.sort()
            med_ex = all_exempt_pcts[len(all_exempt_pcts) // 2]
        else:
            med_ex = 0.25
        base_ex = max(med_ex, 0.10)
        rows: list[dict[str, Any]] = []
        for sym in FINRA_TICKERS:
            if sym not in agg:
                continue
            sv, ev, tv = agg[sym]
            sp = 100.0 * sv / tv
            ep = 100.0 * ev / tv
            surge = ep / base_ex
            if surge >= 2.0 and ep >= 0.40:
                sig = "SQUEEZE_WATCH"
            elif sp >= 55.0:
                sig = "ELEVATED_SHORT"
            else:
                sig = "NORMAL"
            rows.append({
                "symbol": sym,
                "short_volume": _r(sv, 0),
                "short_exempt_volume": _r(ev, 0),
                "total_volume": _r(tv, 0),
                "short_pct": _r(sp, 1),
                "exempt_pct": _r(ep, 3),
                "exempt_surge_ratio": _r(surge, 2),
                "signal": sig,
            })
        latency_ms = int((time.perf_counter() - t0) * 1000)
        return {
            "ok": True,
            "latency_ms": latency_ms,
            "data": {
                "status": "LIVE",
                "trade_date": ds,
                "total_tickers": total_tickers,
                "median_exempt_pct": _r(base_ex, 3),
                "rows": rows,
            },
        }
    return {
        "ok": False,
        "latency_ms": int((time.perf_counter() - t0) * 1000),
        "data": {"status": "OFFLINE", "trade_date": "", "total_tickers": 0, "rows": []},
    }


def _fetch_defi_onchain(timeout: float = 7.0) -> dict[str, Any]:
    t0 = time.perf_counter()
    stables: list[dict[str, Any]] = []
    dex_summary: dict[str, Any] = {
        "total_24h_usd": 0.0,
        "total_24h_b": 0.0,
        "change_1d_pct": 0.0,
        "change_7d_pct": 0.0,
        "top_dexs": [],
    }
    chains: list[dict[str, Any]] = []

    try:
        sc_raw = _http_get_json("https://stablecoins.llama.fi/stablecoins?includePrices=true", timeout=timeout)
        pegged = sc_raw.get("peggedAssets") if isinstance(sc_raw, dict) else []
        by_sym: dict[str, dict[str, Any]] = {}
        for a in (pegged or []):
            sym = str(a.get("symbol") or "").strip()
            if sym.upper() in {s.upper() for s in _STABLE_SYMBOLS}:
                circ = _safe_float(((a.get("circulating") or {}).get("peggedUSD")), 0.0) or 0.0
                prev = by_sym.get(sym.upper())
                if prev is None or circ > float(prev.get("_circ", 0.0)):
                    px = _safe_float(a.get("price"), None)
                    dev_bps = ((px - 1.0) * 10000.0) if px is not None else 0.0
                    if abs(dev_bps) >= 50.0:
                        pstat = "DEPEG"
                    elif abs(dev_bps) >= 20.0:
                        pstat = "WATCH"
                    else:
                        pstat = "PEGGED"
                    by_sym[sym.upper()] = {
                        "_circ": circ,
                        "symbol": sym,
                        "name": str(a.get("name") or sym),
                        "price_usd": _r(px, 5) if px is not None else 1.0,
                        "peg_dev_bps": _r(dev_bps, 1),
                        "circulating_b": _r(circ / 1e9, 2),
                        "peg_status": pstat,
                    }
        for s in _STABLE_SYMBOLS:
            if s.upper() in by_sym:
                d = dict(by_sym[s.upper()])
                d.pop("_circ", None)
                stables.append(d)
    except Exception:
        pass

    try:
        dx = _http_get_json("https://api.llama.fi/overview/dexs?excludeTotalDataChartBreakdown=true", timeout=timeout)
        if isinstance(dx, dict):
            t24 = _safe_float(dx.get("total24h"), 0.0) or 0.0
            c1 = _safe_float(dx.get("change_1d"), 0.0) or 0.0
            c7 = _safe_float(dx.get("change_7d"), 0.0) or 0.0
            prots = dx.get("protocols") or []
            top_p = []
            for p in prots:
                v24 = _safe_float(p.get("total24h"), 0.0) or 0.0
                if v24 > 0.0:
                    top_p.append({
                        "name": str(p.get("name") or ""),
                        "vol_24h_b": _r(v24 / 1e9, 3),
                        "change_1d_pct": _r(_safe_float(p.get("change_1d"), 0.0), 1),
                    })
            top_p.sort(key=lambda x: -float(x["vol_24h_b"]))
            dex_summary = {
                "total_24h_usd": _r(t24, 0),
                "total_24h_b": _r(t24 / 1e9, 2),
                "change_1d_pct": _r(c1, 2),
                "change_7d_pct": _r(c7, 2),
                "top_dexs": top_p[:6],
            }
    except Exception:
        pass

    try:
        ch = _http_get_json("https://api.llama.fi/v2/chains", timeout=timeout)
        if isinstance(ch, list):
            valid = [(str(c.get("name") or ""), _safe_float(c.get("tvl"), 0.0) or 0.0) for c in ch if isinstance(c, dict)]
            valid = [(nm, tv) for nm, tv in valid if nm and tv > 0.0]
            valid.sort(key=lambda x: -x[1])
            tot_tvl = sum(tv for _, tv in valid) or 1.0
            for nm, tv in valid[:8]:
                chains.append({
                    "name": nm,
                    "tvl_b": _r(tv / 1e9, 2),
                    "share_pct": _r(100.0 * tv / tot_tvl, 1),
                })
    except Exception:
        pass

    ok = bool(stables or chains or dex_summary["total_24h_usd"] > 0.0)
    latency_ms = int((time.perf_counter() - t0) * 1000)
    return {
        "ok": ok,
        "latency_ms": latency_ms,
        "data": {
            "status": "LIVE" if ok else "OFFLINE",
            "updated_utc": _utc_now(),
            "stablecoins": stables,
            "dex_summary": dex_summary,
            "chains": chains,
        },
    }


def _fetch_hyperliquid(timeout: float = 5.0) -> dict[str, Any]:
    t0 = time.perf_counter()
    raw = _http_post_json("https://api.hyperliquid.xyz/info", {"type": "metaAndAssetCtxs"}, timeout=timeout)
    if not isinstance(raw, list) or len(raw) < 2:
        raise ValueError("Unexpected Hyperliquid response")
    universe = (raw[0] or {}).get("universe") or []
    ctxs = raw[1] or []
    perps: list[dict[str, Any]] = []
    tot_oi = 0.0
    tot_vol = 0.0
    fundings: list[float] = []
    for meta, ctx in zip(universe, ctxs):
        if not isinstance(meta, dict) or not isinstance(ctx, dict):
            continue
        coin = str(meta.get("name") or "")
        mark_px = _safe_float(ctx.get("markPx"), 0.0) or 0.0
        oi_qty = _safe_float(ctx.get("openInterest"), 0.0) or 0.0
        oi_usd = oi_qty * mark_px
        vol24 = _safe_float(ctx.get("dayNtlVlm"), 0.0) or 0.0
        f_hr = _safe_float(ctx.get("funding"), 0.0) or 0.0
        f_ann = f_hr * 24.0 * 365.0 * 100.0
        tot_oi += oi_usd
        tot_vol += vol24
        if oi_usd >= 100000.0:
            fundings.append(f_ann)
        if f_ann >= 15.0:
            stag = "LONG_CROWD"
        elif f_ann <= -5.0:
            stag = "SHORT_CROWD"
        else:
            stag = "BALANCED"
        perps.append({
            "coin": coin,
            "mark_px": _r(mark_px, 4 if mark_px < 10.0 else 2),
            "oi_usd_m": _r(oi_usd / 1e6, 2),
            "vol_24h_m": _r(vol24 / 1e6, 2),
            "funding_ann_pct": _r(f_ann, 2),
            "skew_tag": stag,
        })
    perps.sort(key=lambda x: -float(x["oi_usd_m"]))
    latency_ms = int((time.perf_counter() - t0) * 1000)
    return {
        "ok": len(perps) > 0,
        "latency_ms": latency_ms,
        "data": {
            "status": "LIVE" if perps else "OFFLINE",
            "updated_utc": _utc_now(),
            "n_perps": len(perps),
            "total_oi_b": _r(tot_oi / 1e9, 2),
            "total_vol_24h_b": _r(tot_vol / 1e9, 2),
            "funding_mean_ann_pct": _r(_mean(fundings), 2),
            "funding_std_ann_pct": _r(_std_sample(fundings), 2),
            "funding_min_ann_pct": _r(min(fundings) if fundings else 0.0, 2),
            "funding_max_ann_pct": _r(max(fundings) if fundings else 0.0, 2),
            "top_oi": perps[:10],
        },
    }


def _fetch_mempool(timeout: float = 5.0) -> dict[str, Any]:
    t0 = time.perf_counter()
    fees = _http_get_json("https://mempool.space/api/v1/fees/recommended", timeout=timeout)
    mp = _http_get_json("https://mempool.space/api/mempool", timeout=timeout)
    fastest = int(_safe_float(fees.get("fastestFee"), 0.0) or 0)
    half_h = int(_safe_float(fees.get("halfHourFee"), 0.0) or 0)
    hour_f = int(_safe_float(fees.get("hourFee"), 0.0) or 0)
    econ = int(_safe_float(fees.get("economyFee"), 0.0) or 0)
    min_f = int(_safe_float(fees.get("minimumFee"), 0.0) or 0)
    tx_cnt = int(_safe_float(mp.get("count"), 0.0) or 0)
    vsize_mb = (_safe_float(mp.get("vsize"), 0.0) or 0.0) / 1e6
    tot_fee_btc = (_safe_float(mp.get("total_fee"), 0.0) or 0.0) / 1e8
    if fastest >= 50 or vsize_mb >= 150.0:
        cong = "HIGH"
    elif fastest >= 15 or vsize_mb >= 80.0:
        cong = "NORMAL"
    else:
        cong = "LOW"
    latency_ms = int((time.perf_counter() - t0) * 1000)
    return {
        "ok": True,
        "latency_ms": latency_ms,
        "data": {
            "status": "LIVE",
            "updated_utc": _utc_now(),
            "fastest_fee_sat_vb": fastest,
            "half_hour_fee_sat_vb": half_h,
            "hour_fee_sat_vb": hour_f,
            "economy_fee_sat_vb": econ,
            "minimum_fee_sat_vb": min_f,
            "tx_count": tx_cnt,
            "vsize_mb": _r(vsize_mb, 2),
            "total_fee_btc": _r(tot_fee_btc, 4),
            "congestion": cong,
        },
    }


def fetch_all_live_feeds(timeout: float = 6.0) -> dict[str, Any]:
    """Fetch all 8 live keyless telemetry feeds concurrently with bounded timeouts."""
    t0 = time.perf_counter()
    specs = [
        ("polymarket", "Polymarket Gamma API", lambda: _fetch_polymarket(timeout=timeout)),
        ("kalshi", "Kalshi Trade API v2", lambda: _fetch_kalshi(timeout=timeout)),
        ("fred_macro", "FRED Macro CSV Bundle", lambda: _fetch_fred_bundle(timeout=timeout)),
        ("treasury_auctions", "US Treasury Auctions", lambda: _fetch_treasury_auctions(timeout=timeout)),
        ("finra_regsho", "FINRA Reg SHO Daily", lambda: _fetch_finra_regsho(timeout=timeout)),
        ("defi_onchain", "DefiLlama Pegs/DEX/TVL", lambda: _fetch_defi_onchain(timeout=min(7.0, timeout + 1.0))),
        ("hyperliquid", "Hyperliquid 235 Perps", lambda: _fetch_hyperliquid(timeout=min(5.5, timeout))),
        ("mempool", "Mempool.space Fees/Congestion", lambda: _fetch_mempool(timeout=min(5.0, timeout))),
    ]
    out: dict[str, Any] = {}
    feed_statuses: dict[str, dict[str, Any]] = {}
    with ThreadPoolExecutor(max_workers=6) as ex:
        futs = {ex.submit(fn): (fid, lbl) for fid, lbl, fn in specs}
        for fut in as_completed(futs):
            fid, lbl = futs[fut]
            try:
                res = fut.result()
                ok = bool(res.get("ok"))
                out[fid] = res.get("data") or {"status": "OFFLINE"}
                items = 0
                d = out[fid]
                if fid in ("polymarket", "kalshi"):
                    items = len(d.get("events") or [])
                elif fid == "fred_macro":
                    items = len(d.get("series") or [])
                elif fid == "treasury_auctions":
                    items = len(d.get("auctions") or [])
                elif fid == "finra_regsho":
                    items = len(d.get("rows") or [])
                elif fid == "defi_onchain":
                    items = len(d.get("stablecoins") or []) + len(d.get("chains") or [])
                elif fid == "hyperliquid":
                    items = int(d.get("n_perps") or 0)
                elif fid == "mempool":
                    items = 1 if ok else 0
                feed_statuses[fid] = {
                    "id": fid,
                    "label": lbl,
                    "status": "LIVE" if ok else "OFFLINE",
                    "latency_ms": int(res.get("latency_ms") or 0),
                    "items": items,
                    "note": "",
                }
            except Exception as exc:
                out[fid] = {"status": "OFFLINE"}
                feed_statuses[fid] = {
                    "id": fid,
                    "label": lbl,
                    "status": "OFFLINE",
                    "latency_ms": 0,
                    "items": 0,
                    "note": str(exc)[:100],
                }
    ordered_status = [feed_statuses[fid] for fid, _, _ in specs]
    live_count = sum(1 for f in ordered_status if f["status"] == "LIVE")
    out["live_status"] = {
        "live_count": live_count,
        "total_feeds": len(specs),
        "updated_utc": _utc_now(),
        "total_ms": int((time.perf_counter() - t0) * 1000),
        "feeds": ordered_status,
    }
    return out


# ---------------------------------------------------------------------------
# Pure-stdlib Historical CSV Loading (zero pandas)
# ---------------------------------------------------------------------------

def _read_csv_columns(path: Path, want_cols: dict[str, str]) -> dict[str, dict[str, float]]:
    """Read {target_name: {date: price}} from a CSV where want_cols maps csv_col -> target_name."""
    out: dict[str, dict[str, float]] = {t: {} for t in want_cols.values()}
    if not path.exists():
        return out
    with path.open(encoding="utf-8", errors="replace") as f:
        reader = csv.DictReader(f)
        for row in reader:
            dt = str(row.get("Date") or row.get("observation_date") or "").strip()[:10]
            if not dt or len(dt) != 10:
                continue
            for src_col, tgt_name in want_cols.items():
                val = _safe_float(row.get(src_col), None)
                if val is not None and val > 0.0:
                    out[tgt_name][dt] = val
    return out


def _load_core_price_returns() -> tuple[list[str], dict[str, list[float]], list[str], list[float]]:
    """Load real aligned daily returns for CORE_8_ASSETS + full SPY pre-2020..latest returns."""
    p1 = _read_csv_columns(DATA_DIR / "prices_cache.csv", {c: c for c in ("SPY", "QQQ", "TLT", "GLD", "DBC")})
    p2 = _read_csv_columns(DATA_DIR / "etf_proxies_cache.csv", {"UUP": "UUP"})
    p3 = _read_csv_columns(DATA_DIR / "commodities_cache.csv", {"USO": "USO"})
    p4 = _read_csv_columns(DATA_DIR / "exness_ohlc_cache.csv", {"BTCUSD__Close": "BTCUSD"})

    price_maps: dict[str, dict[str, float]] = {}
    price_maps.update(p1)
    price_maps.update(p2)
    price_maps.update(p3)
    price_maps.update(p4)

    # Full SPY trading calendar from prices_cache (2008+)
    spy_dates = sorted(price_maps.get("SPY", {}).keys())
    spy_rets_full: list[float] = []
    spy_ret_dates_full: list[str] = []
    spy_map = price_maps.get("SPY", {})
    for i in range(1, len(spy_dates)):
        d0, d1 = spy_dates[i - 1], spy_dates[i]
        v0, v1 = spy_map[d0], spy_map[d1]
        if v0 > 0.0:
            r = (v1 / v0) - 1.0
            if -0.5 < r < 0.5:
                spy_ret_dates_full.append(d1)
                spy_rets_full.append(r)

    # Aligned CORE_8_ASSETS dates: equity trading days where all equity/ETF assets exist
    # and BTCUSD has started (forward-fill BTCUSD onto equity calendar)
    btc_dates = sorted(price_maps.get("BTCUSD", {}).keys())
    btc_start = btc_dates[0] if btc_dates else "2014-09-17"
    btc_map = price_maps.get("BTCUSD", {})

    base_eq_dates = sorted(
        d for d in spy_dates
        if d >= btc_start
        and all(d in price_maps.get(a, {}) for a in ("SPY", "QQQ", "TLT", "GLD", "DBC", "USO", "UUP"))
    )
    # Forward-fill BTCUSD onto equity trading days
    aligned_prices: dict[str, list[float]] = {a: [] for a in CORE_8_ASSETS}
    aligned_dates: list[str] = []
    last_btc = None
    b_idx = 0
    for d in base_eq_dates:
        while b_idx < len(btc_dates) and btc_dates[b_idx] <= d:
            last_btc = btc_map[btc_dates[b_idx]]
            b_idx += 1
        if last_btc is None or last_btc <= 0.0:
            continue
        aligned_dates.append(d)
        for a in CORE_8_ASSETS:
            aligned_prices[a].append(last_btc if a == "BTCUSD" else price_maps[a][d])

    ret_dates: list[str] = []
    ret_series: dict[str, list[float]] = {a: [] for a in CORE_8_ASSETS}
    for i in range(1, len(aligned_dates)):
        valid = True
        step_r: dict[str, float] = {}
        for a in CORE_8_ASSETS:
            p0 = aligned_prices[a][i - 1]
            p1 = aligned_prices[a][i]
            if p0 <= 0.0:
                valid = False
                break
            r = (p1 / p0) - 1.0
            if not math.isfinite(r) or abs(r) > 0.90:
                valid = False
                break
            step_r[a] = r
        if valid:
            ret_dates.append(aligned_dates[i])
            for a in CORE_8_ASSETS:
                ret_series[a].append(step_r[a])

    return ret_dates, ret_series, spy_ret_dates_full, spy_rets_full


# ---------------------------------------------------------------------------
# Engine A: Anytime-Valid E-Values (GROW Safe t-Test + ONS Betting Martingale)
# ---------------------------------------------------------------------------

def _safe_t_log_e(n: int, s_n: float, v_n: float, sr1: float) -> float:
    """Perez-Ortiz et al. (2024) GROW Safe t-Test via 32-pt log-space midpoint integral."""
    if n < 2 or v_n <= 1e-24:
        return 0.0
    delta1 = sr1 / math.sqrt(252.0)
    z_n = s_n / math.sqrt(v_n)
    b = delta1 * z_n
    disc = b * b + 4.0 * (n - 1.0)
    u_star = 0.5 * (b + math.sqrt(max(disc, 0.0)))
    if u_star <= 1e-12:
        return 0.0
    sigma_u = 1.0 / math.sqrt((n - 1.0) / (u_star * u_star) + 1.0)
    lo = max(1e-9, u_star - 8.0 * sigma_u)
    hi = u_star + 8.0 * sigma_u
    if hi <= lo:
        return 0.0
    k_pts = 32
    du = (hi - lo) / float(k_pts)
    log_hs: list[float] = []
    for k in range(k_pts):
        u = lo + (k + 0.5) * du
        log_hs.append((n - 1.0) * math.log(u) - 0.5 * u * u + b * u)
    log_int = _logsumexp(log_hs) + math.log(du)
    log_norm = -0.5 * n * delta1 * delta1 - (0.5 * n - 1.0) * math.log(2.0) - math.lgamma(0.5 * n)
    log_e = log_norm + log_int
    if not math.isfinite(log_e):
        return 0.0
    return max(-700.0, min(700.0, log_e))


def compute_evalue_engine(
    ticker: str,
    dates: list[str],
    returns: list[float],
    sr_targets: tuple[float, ...] = (0.5, 1.0, 1.5),
    bound_b: float = 0.25,
    alpha: float = 0.05,
    max_pts: int = 180,
) -> dict[str, Any]:
    """Dual anytime-valid E-value engine: Safe t-Test mixture + Waudby-Smith & Ramdas (2024) ONS."""
    n_tot = len(returns)
    if n_tot < 5:
        return {
            "ticker": ticker,
            "n_obs": n_tot,
            "ann_sharpe": 0.0,
            "bound_b": _r(bound_b, 4),
            "alpha": alpha,
            "threshold_e": _r(1.0 / max(alpha, 1e-6), 2),
            "e_safe_t": 1.0,
            "e_safe_t_sup": 1.0,
            "p_any_safe_t": 1.0,
            "e_ons": 1.0,
            "e_ons_sup": 1.0,
            "p_any_ons": 1.0,
            "ons_breach_count": 0,
            "verdict": "INCONCLUSIVE",
            "dates": dates,
            "e_safe_t_curve": [1.0] * n_tot,
            "e_ons_curve": [1.0] * n_tot,
            "p_any_curve": [1.0] * n_tot,
        }

    b_val = max(0.02, min(1.0, float(bound_b)))
    c_ons = 2.0 / (2.0 - math.log(3.0))
    s_n = 0.0
    v_n = 0.0
    log_e_ons = 0.0
    a_ons = 1.0
    lam = 0.0
    breaches = 0
    sup_st = 1.0
    sup_ons = 1.0
    e_st_all: list[float] = []
    e_ons_all: list[float] = []
    p_any_all: list[float] = []

    log_k = math.log(float(len(sr_targets)))
    for i, r_raw in enumerate(returns):
        r = float(r_raw) if math.isfinite(r_raw) else 0.0
        s_n += r
        v_n += r * r
        n = i + 1
        # 1) GROW Safe t-Test mixture
        if n < 2 or v_n <= 1e-24:
            e_st = 1.0
        else:
            l_es = [_safe_t_log_e(n, s_n, v_n, sr) for sr in sr_targets]
            log_mix = max(-700.0, min(700.0, _logsumexp(l_es) - log_k))
            e_st = math.exp(log_mix) if log_mix < 50.0 else min(1e12, math.exp(min(27.6, log_mix)))
        # 2) Waudby-Smith & Ramdas (2024) ONS betting martingale
        raw_z = r / b_val
        if raw_z < -1.0:
            breaches += 1
        z = max(-0.999999, min(5.0, raw_z))
        step = max(1e-12, 1.0 + lam * z)
        log_e_ons = max(-700.0, min(700.0, log_e_ons + math.log(step)))
        e_ons = math.exp(log_e_ons) if log_e_ons < 50.0 else min(1e12, math.exp(min(27.6, log_e_ons)))
        g = z / step
        a_ons += g * g
        lam = max(0.0, min(0.5, lam + c_ons * (g / a_ons)))

        if e_st > sup_st:
            sup_st = e_st
        if e_ons > sup_ons:
            sup_ons = e_ons
        p_any = min(1.0, 1.0 / max(sup_st, 1e-12))
        e_st_all.append(e_st)
        e_ons_all.append(e_ons)
        p_any_all.append(p_any)

    sd = _std_sample(returns)
    ann_sr = (_mean(returns) / sd * math.sqrt(252.0)) if sd > 1e-12 else 0.0
    threshold_e = 1.0 / max(alpha, 1e-6)
    verdict = "REJECT_H0" if sup_st >= threshold_e else "INCONCLUSIVE"
    idxs = _downsample_indices(n_tot, max_pts=max_pts)

    return {
        "ticker": ticker,
        "n_obs": n_tot,
        "ann_sharpe": _r(ann_sr, 3),
        "sr_targets": [_r(x, 3) for x in sr_targets],
        "bound_b": _r(b_val, 4),
        "alpha": alpha,
        "threshold_e": _r(threshold_e, 2),
        "e_safe_t": _r(e_st_all[-1], 3),
        "e_safe_t_sup": _r(sup_st, 3),
        "p_any_safe_t": _r(p_any_all[-1], 5),
        "e_ons": _r(e_ons_all[-1], 3),
        "e_ons_sup": _r(sup_ons, 3),
        "p_any_ons": _r(min(1.0, 1.0 / max(sup_ons, 1e-12)), 5),
        "ons_breach_count": breaches,
        "verdict": verdict,
        "dates": [dates[i] for i in idxs],
        "e_safe_t_curve": [_r(min(e_st_all[i], 1e6), 3) for i in idxs],
        "e_ons_curve": [_r(min(e_ons_all[i], 1e6), 3) for i in idxs],
        "p_any_curve": [_r(p_any_all[i], 5) for i in idxs],
    }


# ---------------------------------------------------------------------------
# Engine B: Outlier-Robust Log-Space Daily BOCPD
# ---------------------------------------------------------------------------

def compute_bocpd_engine(
    ticker: str,
    dates: list[str],
    returns: list[float],
    hazard_days: float = 125.0,
    outlier_c: float = 4.0,
    run_cap: int = 150,
    max_pts: int = 180,
) -> dict[str, Any]:
    """Adams & MacKay (2007) log-space NIG BOCPD + Altamirano et al. (2023) IMQ damping."""
    n = len(returns)
    if n < 30:
        return {
            "ticker": ticker,
            "n_obs": n,
            "hazard_days": _r(hazard_days, 1),
            "outlier_c": _r(outlier_c, 2),
            "latest_date": dates[-1] if dates else "",
            "expected_run_length": 0.0,
            "cp_prob_le5": 0.0,
            "max_cp_prob": 0.0,
            "confirmed_breaks_count": 0,
            "latest_break_date": "",
            "status": "STABLE",
            "dates": dates,
            "expected_run_length_curve": [0.0] * n,
            "cp_prob_le5_curve": [0.0] * n,
            "confirmed_breaks": [],
        }

    h_days = max(15.0, min(1000.0, float(hazard_days)))
    c_val = max(1.5, min(20.0, float(outlier_c)))
    c2 = c_val * c_val
    h = 1.0 / h_days
    log_h = math.log(h)
    log_1mh = math.log(1.0 - h)

    # Causal warmup prior from initial slice (variance floored to [1e-7, 0.05])
    warm = returns[: min(60, max(20, n // 4))]
    w_mu = _mean(warm)
    w_var = sum((x - w_mu) ** 2 for x in warm) / max(1, len(warm) - 1)
    w_var = max(1e-7, min(0.05, w_var))
    mu0 = 0.0
    kappa0 = 1.0
    alpha0 = 2.0
    beta0 = w_var * (alpha0 - 1.0)

    log_R = [0.0]
    kappas = [kappa0]
    mus = [mu0]
    alphas = [alpha0]
    betas = [beta0]

    # Precompute log gamma cache for alpha steps? Small enough to call math.lgamma directly
    erl_all: list[float] = []
    cp5_all: list[float] = []
    confirmed: list[dict[str, Any]] = []
    streak = 0
    cooldown = 0
    lgamma = math.lgamma
    log = math.log
    log_pi = math.log(math.pi)

    for t in range(n):
        x = float(returns[t]) if math.isfinite(returns[t]) else 0.0
        m = len(log_R)
        log_joint = [0.0] * m
        weights = [1.0] * m

        for r in range(m):
            kr = kappas[r]
            mr = mus[r]
            ar = alphas[r]
            br = betas[r]
            nu = 2.0 * ar
            s2 = max(1e-10, (br * (kr + 1.0)) / (ar * kr))
            diff = x - mr
            z2 = (diff * diff) / s2
            # Altamirano et al. (2023) IMQ influence weight w in (0, 1]
            # Smoothly saturating innovation z2 * w^2 = (z2 * c2) / (z2 + c2) <= c^2
            # bounds single-day flash-crash surprise while preserving sustained shift detection.
            w2 = 1.0 / (1.0 + z2 / c2)
            w = math.sqrt(w2)
            weights[r] = w
            eff_z2 = z2 * w2
            ln_pred = (
                lgamma(0.5 * (nu + 1.0))
                - lgamma(0.5 * nu)
                - 0.5 * (log_pi + log(nu * s2))
                - 0.5 * (nu + 1.0) * math.log1p(eff_z2 / nu)
            )
            log_joint[r] = log_R[r] + ln_pred

        # Growth & changepoint transitions entirely in log-space
        log_growth = [lj + log_1mh for lj in log_joint]
        log_cp = _logsumexp(log_joint) + log_h
        new_log_R = [log_cp] + log_growth

        # Truncate tail by folding [run_cap-1, run_cap] in log-space
        if len(new_log_R) > run_cap:
            tail = _logsumexp(new_log_R[run_cap - 1 :])
            new_log_R = new_log_R[: run_cap - 1] + [tail]

        log_norm = _logsumexp(new_log_R)
        log_R = [v - log_norm for v in new_log_R]

        # Posterior metrics E[r_t] and P(r_t <= 5)
        erl = 0.0
        cp5 = 0.0
        for r, lr in enumerate(log_R):
            if lr > -40.0:
                pr = math.exp(lr)
                erl += r * pr
                if r <= 5:
                    cp5 += pr
        cp5 = min(1.0, max(0.0, cp5))
        erl_all.append(erl)
        cp5_all.append(cp5)

        # 2-day confirmation gate after warmup to avoid single-bar noise
        # (Under IMQ damping z2*w^2 <= c^2, 2 consecutive days > 0.20 separates sustained shifts from 1-day flash spikes)
        if cooldown > 0:
            cooldown -= 1
        if t >= 15 and cp5 > 0.20:
            streak += 1
            if streak >= 2 and cooldown == 0:
                confirmed.append({
                    "date": dates[t],
                    "cp_prob_le5": _r(cp5, 3),
                    "ret_pct": _r(x * 100.0, 2),
                })
                cooldown = 10
                streak = 0
        else:
            streak = 0

        # IMQ-damped conjugate NIG parameter update
        new_k = [kappa0]
        new_m = [mu0]
        new_a = [alpha0]
        new_b = [beta0]
        for r in range(m):
            kr = kappas[r]
            mr = mus[r]
            ar = alphas[r]
            br = betas[r]
            w = weights[r]
            kn = kr + w
            mn = (kr * mr + w * x) / kn
            an = ar + 0.5 * w
            diff = x - mr
            bn = br + (kr * w * diff * diff) / (2.0 * kn)
            new_k.append(kn)
            new_m.append(mn)
            new_a.append(an)
            new_b.append(max(1e-10, bn))
        if len(new_k) > run_cap:
            new_k = new_k[:run_cap]
            new_m = new_m[:run_cap]
            new_a = new_a[:run_cap]
            new_b = new_b[:run_cap]
        kappas, mus, alphas, betas = new_k, new_m, new_a, new_b

    recent_cp = max(cp5_all[-5:]) if cp5_all else 0.0
    post_warm_cp = cp5_all[15:] if len(cp5_all) > 15 else cp5_all
    if confirmed and confirmed[-1]["date"] >= dates[max(0, n - 10)]:
        status = "CHANGEPOINT_CONFIRMED"
    elif recent_cp > 0.20:
        status = "WATCH"
    else:
        status = "STABLE"

    # Downsample while preserving confirmed break indices
    idx_set = set(_downsample_indices(n, max_pts=max_pts))
    break_dates = {b["date"] for b in confirmed}
    for i, d in enumerate(dates):
        if d in break_dates:
            idx_set.add(i)
    idxs = sorted(idx_set)

    return {
        "ticker": ticker,
        "n_obs": n,
        "hazard_days": _r(h_days, 1),
        "outlier_c": _r(c_val, 2),
        "latest_date": dates[-1],
        "expected_run_length": _r(erl_all[-1], 1),
        "cp_prob_le5": _r(cp5_all[-1], 3),
        "max_cp_prob": _r(max(post_warm_cp) if post_warm_cp else 0.0, 3),
        "confirmed_breaks_count": len(confirmed),
        "latest_break_date": confirmed[-1]["date"] if confirmed else "",
        "status": status,
        "dates": [dates[i] for i in idxs],
        "expected_run_length_curve": [_r(erl_all[i], 1) for i in idxs],
        "cp_prob_le5_curve": [_r(cp5_all[i], 3) for i in idxs],
        "confirmed_breaks": confirmed[-12:],
    }


# ---------------------------------------------------------------------------
# Pure-stdlib Matrix Helpers (for Engine C & Engine E)
# ---------------------------------------------------------------------------

def _mat_mul(A: list[list[float]], B: list[list[float]]) -> list[list[float]]:
    rows = len(A)
    mid = len(B)
    cols = len(B[0]) if B else 0
    out = [[0.0] * cols for _ in range(rows)]
    for i in range(rows):
        ai = A[i]
        oi = out[i]
        for k in range(mid):
            aik = ai[k]
            if aik == 0.0:
                continue
            bk = B[k]
            for j in range(cols):
                oi[j] += aik * bk[j]
    return out


def _mat_transpose(A: list[list[float]]) -> list[list[float]]:
    if not A:
        return []
    r, c = len(A), len(A[0])
    return [[A[i][j] for i in range(r)] for j in range(c)]


def _mat_inv(A: list[list[float]]) -> list[list[float]]:
    """Gauss-Jordan matrix inversion with partial pivoting."""
    n = len(A)
    aug = [list(A[i]) + [1.0 if i == j else 0.0 for j in range(n)] for i in range(n)]
    for col in range(n):
        piv_row = max(range(col, n), key=lambda r: abs(aug[r][col]))
        if abs(aug[piv_row][col]) < 1e-14:
            raise ValueError("Singular matrix in inversion")
        if piv_row != col:
            aug[col], aug[piv_row] = aug[piv_row], aug[col]
        piv = aug[col][col]
        inv_piv = 1.0 / piv
        row_c = aug[col]
        for j in range(2 * n):
            row_c[j] *= inv_piv
        for r in range(n):
            if r == col:
                continue
            factor = aug[r][col]
            if factor == 0.0:
                continue
            row_r = aug[r]
            for j in range(2 * n):
                row_r[j] -= factor * row_c[j]
    return [row[n:] for row in aug]


def _est_spectral_radius(A: list[list[float]]) -> float:
    """Estimate spectral radius via max norm bound / power iteration on square matrix A."""
    n = len(A)
    if n == 0:
        return 0.0
    v = [1.0 / math.sqrt(n)] * n
    prev_nrm = 0.0
    for _ in range(30):
        nv = [sum(A[i][j] * v[j] for j in range(n)) for i in range(n)]
        nrm = math.sqrt(sum(x * x for x in nv))
        if nrm < 1e-12:
            return 0.0
        v = [x / nrm for x in nv]
        prev_nrm = nrm
    return prev_nrm


# ---------------------------------------------------------------------------
# Engine C: Diebold-Yilmaz (2012/2014) + Adjusted TCI (2021) VAR(1) GFEVD
# ---------------------------------------------------------------------------

def compute_diebold_yilmaz(
    assets: list[str],
    ret_series: dict[str, list[float]],
    as_of_date: str,
    window_days: int = 252,
    horizon_h: int = 10,
) -> dict[str, Any]:
    n = len(assets)
    avail = min(len(ret_series[a]) for a in assets)
    t_len = min(avail, max(40, int(window_days)))
    if t_len < max(3 * n, 40):
        raise ValueError("Insufficient observations for Diebold-Yilmaz VAR(1)")
    cols = [ret_series[a][-t_len:] for a in assets]
    means = [_mean(c) for c in cols]
    Y = [[cols[j][t] - means[j] for j in range(n)] for t in range(t_len)]
    X = Y[:-1]  # (T-1) x N
    Z = Y[1:]   # (T-1) x N
    tm1 = len(X)
    Xt = _mat_transpose(X)
    XtX = _mat_mul(Xt, X)
    ZtX = _mat_mul(_mat_transpose(Z), X)
    tr = sum(XtX[i][i] for i in range(n))
    lam = 1e-6 * max(tr / n, 1e-12)
    for i in range(n):
        XtX[i][i] += lam
    Phi = _mat_mul(ZtX, _mat_inv(XtX))

    # Explosive VAR guard
    rho = _est_spectral_radius(Phi)
    damped = False
    if rho >= 0.98:
        scale = 0.95 / rho
        Phi = [[Phi[i][j] * scale for j in range(n)] for i in range(n)]
        rho = 0.95
        damped = True

    # Residuals & covariance Sigma
    Phi_T = _mat_transpose(Phi)
    pred = _mat_mul(X, Phi_T)
    E = [[Z[t][j] - pred[t][j] for j in range(n)] for t in range(tm1)]
    denom = max(1, t_len - n - 2)
    EtE = _mat_mul(_mat_transpose(E), E)
    Sigma = [[EtE[i][j] / denom for j in range(n)] for i in range(n)]
    sigma_diag = [max(Sigma[j][j], 1e-12) for j in range(n)]

    # MA recursion A_0 = I, A_h = Phi^h
    A_h = [[1.0 if i == j else 0.0 for j in range(n)] for i in range(n)]
    num = [[0.0] * n for _ in range(n)]
    den = [0.0] * n
    h_steps = max(2, min(30, int(horizon_h)))
    for _ in range(h_steps):
        AS = _mat_mul(A_h, Sigma)
        ASA = _mat_mul(AS, _mat_transpose(A_h))
        max_abs = max(abs(A_h[i][j]) for i in range(n) for j in range(n))
        if max_abs > 1e6:
            damped = True
            break
        for i in range(n):
            den[i] += max(ASA[i][i], 0.0)
            for j in range(n):
                val = AS[i][j]
                num[i][j] += (val * val) / sigma_diag[j]
        A_h = _mat_mul(A_h, Phi)

    theta_tilde = [[0.0] * n for _ in range(n)]
    max_err = 0.0
    for i in range(n):
        raw_row = [num[i][j] / max(den[i], 1e-24) for j in range(n)]
        rs = sum(raw_row)
        if rs <= 0.0:
            theta_tilde[i][i] = 1.0
        else:
            for j in range(n):
                theta_tilde[i][j] = raw_row[j] / rs
        max_err = max(max_err, abs(sum(theta_tilde[i]) - 1.0))

    off_sum = sum(theta_tilde[i][j] for i in range(n) for j in range(n) if i != j)
    tci_adj = (100.0 / max(1, n - 1)) * off_sum
    tci_raw = (100.0 / n) * off_sum
    rows = []
    for i, a in enumerate(assets):
        to_i = (100.0 / n) * sum(theta_tilde[k][i] for k in range(n) if k != i)
        from_i = (100.0 / n) * sum(theta_tilde[i][k] for k in range(n) if k != i)
        net_i = to_i - from_i
        own_i = 100.0 * theta_tilde[i][i]
        if net_i >= 1.5:
            role = "TRANSMITTER"
        elif net_i <= -1.5:
            role = "RECEIVER"
        else:
            role = "BALANCED"
        rows.append({
            "asset": a,
            "to_pct": _r(to_i, 2),
            "from_pct": _r(from_i, 2),
            "net_pct": _r(net_i, 2),
            "own_pct": _r(own_i, 2),
            "role": role,
        })
    rows.sort(key=lambda r: -float(r["net_pct"]))

    return {
        "method": "Diebold & Yilmaz (2012/2014) VAR(1) GFEVD H=10 + Chatziantoniou & Gabauer (2021) Adjusted TCI",
        "assets": list(assets),
        "window_days": t_len,
        "horizon_h": h_steps,
        "as_of_date": as_of_date,
        "tci_adj_pct": _r(tci_adj, 2),
        "tci_raw_pct": _r(tci_raw, 2),
        "spectral_radius": _r(rho, 4),
        "damped_var": damped,
        "row_sum_max_err": float(f"{max_err:.2e}"),
        "matrix_pct": [[_r(100.0 * theta_tilde[i][j], 2) for j in range(n)] for i in range(n)],
        "rows": rows,
    }


# ---------------------------------------------------------------------------
# Engine D: 1D Wasserstein-1 (EMD) Regime Shift Detector (Horvath et al. 2024)
# ---------------------------------------------------------------------------

def _w1_sorted(su: list[float], sv: list[float]) -> float:
    """Exact 1D Wasserstein-1 distance between two pre-sorted unequal empirical samples."""
    n = len(su)
    m = len(sv)
    if n == 0 or m == 0:
        return 0.0
    if n == m:
        return sum(abs(su[k] - sv[k]) for k in range(n)) / float(n)
    i = 0
    j = 0
    fp = 0.0
    fq = 0.0
    inv_n = 1.0 / n
    inv_m = 1.0 / m
    prev_x = su[0] if su[0] <= sv[0] else sv[0]
    area = 0.0
    while i < n or j < m:
        if i < n and (j >= m or su[i] <= sv[j]):
            x = su[i]
        else:
            x = sv[j]
        area += abs(fp - fq) * (x - prev_x)
        while i < n and su[i] == x:
            i += 1
            fp = i * inv_n
        while j < m and sv[j] == x:
            j += 1
            fq = j * inv_m
        prev_x = x
    return area


def compute_wasserstein_engine(
    spy_dates: list[str],
    spy_rets: list[float],
    rolling_window: int = 63,
) -> dict[str, Any]:
    """Compare trailing 63d SPY returns vs causal pre-2020 Bull / Chop / Crisis empirical prototypes."""
    win = max(21, min(126, int(rolling_window)))
    bull: list[float] = []
    chop: list[float] = []
    crisis: list[float] = []
    sqrt252 = math.sqrt(252.0)

    # Strictly causal pre-2020 classification of daily SPY returns
    for i in range(win, len(spy_dates)):
        if spy_dates[i] >= "2020-01-01":
            break
        sl = spy_rets[i - win : i]
        cum = 1.0
        for r in sl:
            cum *= (1.0 + r)
        cum_ret = cum - 1.0
        vol_ann = _std_sample(sl) * sqrt252
        if cum_ret < -0.05 or vol_ann >= 0.24:
            crisis.append(spy_rets[i])
        elif cum_ret >= 0.04 and vol_ann < 0.18:
            bull.append(spy_rets[i])
        else:
            chop.append(spy_rets[i])

    # Safe fallback if history is unexpectedly short
    if len(bull) < 20 or len(chop) < 20 or len(crisis) < 20:
        pre = [r for d, r in zip(spy_dates, spy_rets) if d < "2020-01-01"] or spy_rets[:252]
        pre_s = sorted(pre)
        q1 = len(pre_s) // 3
        q2 = 2 * len(pre_s) // 3
        crisis = pre_s[:q1]
        chop = pre_s[q1:q2]
        bull = pre_s[q2:]

    protos = {"Bull": sorted(bull), "Chop": sorted(chop), "Crisis": sorted(crisis)}
    pre_all = [r for d, r in zip(spy_dates, spy_rets) if d < "2020-01-01"]
    sigma_ref = max(_std_sample(pre_all), 1e-4)

    # Rolling sweep over last ~3 years (step 4 days -> ~190 pts, crisp & fast)
    start_idx = max(win, len(spy_rets) - 760)
    sample_idxs = list(range(start_idx, len(spy_rets), 4))
    if sample_idxs[-1] != len(spy_rets) - 1:
        sample_idxs.append(len(spy_rets) - 1)

    r_dates: list[str] = []
    bull_bps: list[float] = []
    chop_bps: list[float] = []
    crisis_bps: list[float] = []
    nearest: list[str] = []

    for idx in sample_idxs:
        cur = sorted(spy_rets[idx - win + 1 : idx + 1])
        db = _w1_sorted(cur, protos["Bull"]) * 10000.0
        dc = _w1_sorted(cur, protos["Chop"]) * 10000.0
        dx = _w1_sorted(cur, protos["Crisis"]) * 10000.0
        r_dates.append(spy_dates[idx])
        bull_bps.append(_r(db, 2))
        chop_bps.append(_r(dc, 2))
        crisis_bps.append(_r(dx, 2))
        best = min((("Bull", db), ("Chop", dc), ("Crisis", dx)), key=lambda t: t[1])[0]
        nearest.append(best)

    dists = {"Bull": bull_bps[-1], "Chop": chop_bps[-1], "Crisis": crisis_bps[-1]}
    cur_reg = nearest[-1]
    cur_dist = dists[cur_reg]
    d_vals = sorted(dists.values())
    tau = max(1.0, 0.35 * d_vals[1])
    min_d = d_vals[0]
    exps = {k: math.exp(-(v - min_d) / tau) for k, v in dists.items()}
    esum = sum(exps.values()) or 1.0
    weights_pct = {k: _r(100.0 * v / esum, 1) for k, v in exps.items()}

    return {
        "method": "1D Wasserstein-1 (Earth Mover's Distance) Regime Shift Detector (Horvath et al. 2024)",
        "target_ticker": "SPY",
        "rolling_window": win,
        "prototype_source": f"Causal pre-2020 SPY empirical (Bull n={len(bull)}, Chop n={len(chop)}, Crisis n={len(crisis)})",
        "current_regime": cur_reg,
        "current_dist_bps": _r(cur_dist, 2),
        "current_dist_vol_norm": _r((cur_dist / 10000.0) / sigma_ref, 3),
        "distances_bps": dists,
        "distances_vol_norm": {k: _r((v / 10000.0) / sigma_ref, 3) for k, v in dists.items()},
        "weights_pct": weights_pct,
        "series": {
            "dates": r_dates,
            "bull_bps": bull_bps,
            "chop_bps": chop_bps,
            "crisis_bps": crisis_bps,
            "nearest_regime": nearest,
        },
    }


# ---------------------------------------------------------------------------
# Engine E: Marchenko-Pastur RMT + BBP (2017) Optimal RIE Denoising
# ---------------------------------------------------------------------------

def _jacobi_eigh(A_in: list[list[float]], max_sweeps: int = 60, tol: float = 1e-12) -> tuple[list[float], list[list[float]]]:
    """Cyclic Jacobi symmetric eigendecomposition returning descending (eigenvalues, eigenvector columns)."""
    n = len(A_in)
    A = [[0.5 * (A_in[i][j] + A_in[j][i]) for j in range(n)] for i in range(n)]
    V = [[1.0 if i == j else 0.0 for j in range(n)] for i in range(n)]
    for _ in range(max_sweeps):
        max_off = 0.0
        for p in range(n - 1):
            for q in range(p + 1, n):
                apq = A[p][q]
                if abs(apq) > max_off:
                    max_off = abs(apq)
                if abs(apq) <= tol:
                    continue
                app = A[p][p]
                aqq = A[q][q]
                tau = (aqq - app) / (2.0 * apq)
                t = math.copysign(1.0 / (abs(tau) + math.sqrt(1.0 + tau * tau)), tau) if tau != 0.0 else 1.0
                c = 1.0 / math.sqrt(1.0 + t * t)
                s = t * c
                A[p][p] = app - t * apq
                A[q][q] = aqq + t * apq
                A[p][q] = 0.0
                A[q][p] = 0.0
                for r in range(n):
                    if r != p and r != q:
                        arp = A[r][p]
                        arq = A[r][q]
                        A[r][p] = c * arp - s * arq
                        A[p][r] = A[r][p]
                        A[r][q] = s * arp + c * arq
                        A[q][r] = A[r][q]
                for r in range(n):
                    vrp = V[r][p]
                    vrq = V[r][q]
                    V[r][p] = c * vrp - s * vrq
                    V[r][q] = s * vrp + c * vrq
        if max_off <= tol:
            break
    pairs = [(A[i][i], [V[r][i] for r in range(n)]) for i in range(n)]
    pairs.sort(key=lambda x: -x[0])
    eigs = [p[0] for p in pairs]
    # Re-pack columns into V[row][col]
    vecs = [[pairs[col][1][row] for col in range(n)] for row in range(n)]
    return eigs, vecs


def _pav_isotonic_increasing(vals: list[float]) -> list[float]:
    """O(N) Pool-Adjacent-Violators non-decreasing isotonic regression."""
    blocks: list[list[float]] = []  # [sum, count]
    for v in vals:
        blocks.append([float(v), 1.0])
        while len(blocks) >= 2:
            m1 = blocks[-2][0] / blocks[-2][1]
            m2 = blocks[-1][0] / blocks[-1][1]
            if m1 > m2:
                blocks[-2][0] += blocks[-1][0]
                blocks[-2][1] += blocks[-1][1]
                blocks.pop()
            else:
                break
    out: list[float] = []
    for s, cnt in blocks:
        out.extend([s / cnt] * int(cnt))
    return out


def _effective_rank(eigs: list[float]) -> float:
    pos = [max(0.0, x) for x in eigs]
    tot = sum(pos)
    if tot <= 1e-12:
        return 1.0
    ent = 0.0
    for x in pos:
        p = x / tot
        if p > 1e-15:
            ent -= p * math.log(p)
    return math.exp(ent)


def _sample_corr_matrix(assets: list[str], ret_series: dict[str, list[float]], window_days: int) -> tuple[list[list[float]], int]:
    n = len(assets)
    avail = min(len(ret_series[a]) for a in assets)
    t_len = min(avail, max(20, int(window_days)))
    cols = [ret_series[a][-t_len:] for a in assets]
    mus = [_mean(c) for c in cols]
    sds = [_std_sample(c) for c in cols]
    C = [[0.0] * n for _ in range(n)]
    for i in range(n):
        C[i][i] = 1.0
        for j in range(i + 1, n):
            if sds[i] <= 1e-12 or sds[j] <= 1e-12:
                cij = 0.0
            else:
                cov = sum((cols[i][t] - mus[i]) * (cols[j][t] - mus[j]) for t in range(t_len)) / max(1, t_len - 1)
                cij = max(-1.0, min(1.0, cov / (sds[i] * sds[j])))
            C[i][j] = cij
            C[j][i] = cij
    return C, t_len


def compute_rmt_engine(
    assets: list[str],
    ret_series: dict[str, list[float]],
    window_days: int = 252,
    shrink_method: str = "rie",
) -> dict[str, Any]:
    """Marchenko-Pastur clipping + BBP (2017) Optimal RIE denoising via pure-stdlib Jacobi & PAV."""
    method = shrink_method if shrink_method in ("rie", "mp") else "rie"
    n = len(assets)
    C, t_len = _sample_corr_matrix(assets, ret_series, window_days)
    raw_eigs, V = _jacobi_eigh(C)
    clamped = [max(1e-8, x) for x in raw_eigs]
    q = n / float(max(1, t_len))
    fallback_lw = q >= 0.95

    if fallback_lw:
        alpha_lw = 0.25
        mp_eigs = [(1.0 - alpha_lw) * x + alpha_lw * 1.0 for x in clamped]
        rie_eigs = list(mp_eigs)
        sigma2_bulk = 1.0
        lam_minus = (1.0 - math.sqrt(min(q, 1.0))) ** 2
        lam_plus = (1.0 + math.sqrt(min(q, 1.0))) ** 2
        n_sig = sum(1 for x in clamped if x > lam_plus)
    else:
        # Iterative MP bulk variance fit
        sqrt_q = math.sqrt(q)
        sigma2_bulk = 1.0
        for _ in range(6):
            lp = sigma2_bulk * ((1.0 + sqrt_q) ** 2)
            sig_sum = sum(x for x in clamped if x > lp)
            n_noise = sum(1 for x in clamped if x <= lp)
            if n_noise <= 0:
                break
            sigma2_bulk = max(1e-4, min(1.5, (n - sig_sum) / float(n_noise)))
        lam_minus = sigma2_bulk * ((1.0 - sqrt_q) ** 2)
        lam_plus = sigma2_bulk * ((1.0 + sqrt_q) ** 2)
        n_sig = sum(1 for x in clamped if x > lam_plus)
        noise_vals = [x for x in clamped if x <= lam_plus]
        noise_mean = _mean(noise_vals) if noise_vals else sigma2_bulk
        mp_eigs = [x if x > lam_plus else noise_mean for x in clamped]
        mp_sum = sum(mp_eigs) or float(n)
        mp_eigs = [x * (n / mp_sum) for x in mp_eigs]

        # BBP (2017) Optimal RIE using Python built-in complex Stieltjes transform
        eta = n ** -0.5
        rie_raw: list[float] = []
        for lk in clamped:
            z = complex(lk, -eta)
            g_e = sum(1.0 / (z - lj) for lj in clamped) / float(n)
            denom = abs(1.0 - q + q * z * g_e) ** 2
            rie_raw.append(max(1e-6, lk / max(denom, 1e-8)))
        # Enforce monotonicity via O(N) PAV in ascending order, then reverse to descending
        rie_asc = _pav_isotonic_increasing(list(reversed(rie_raw)))
        rie_eigs = list(reversed(rie_asc))
        rie_sum = sum(rie_eigs) or float(n)
        rie_eigs = [x * (n / rie_sum) for x in rie_eigs]

    chosen_eigs = rie_eigs if method == "rie" else mp_eigs
    # Reconstruct C_den = V diag(chosen_eigs) V^T and unit-normalize diagonal
    C_den = [[0.0] * n for _ in range(n)]
    for i in range(n):
        for j in range(i, n):
            s = sum(V[i][k] * chosen_eigs[k] * V[j][k] for k in range(n))
            C_den[i][j] = s
            C_den[j][i] = s
    diag_sq = [math.sqrt(max(C_den[i][i], 1e-12)) for i in range(n)]
    for i in range(n):
        for j in range(n):
            val = C_den[i][j] / (diag_sq[i] * diag_sq[j])
            C_den[i][j] = 1.0 if i == j else max(-1.0, min(1.0, val))

    diffs = [abs(C_den[i][j] - C[i][j]) for i in range(n) for j in range(n) if i < j]
    frob = math.sqrt(sum((C_den[i][j] - C[i][j]) ** 2 for i in range(n) for j in range(n)))
    er_raw = _effective_rank(clamped)
    er_mp = _effective_rank(mp_eigs)
    er_rie = _effective_rank(rie_eigs)

    return {
        "method": "Marchenko-Pastur (1967) + BBP (2017) Optimal RIE (Cyclic Jacobi + Stieltjes + O(N) PAV)",
        "assets": list(assets),
        "window_days": t_len,
        "shrink_method": method,
        "q_ratio": _r(q, 4),
        "sigma_bulk_sq": _r(sigma2_bulk, 4),
        "lambda_minus": _r(lam_minus, 4),
        "lambda_plus": _r(lam_plus, 4),
        "n_signal_eigs": n_sig,
        "n_noise_eigs": n - n_sig,
        "fallback_lw": fallback_lw,
        "effective_rank_raw": _r(er_raw, 3),
        "effective_rank_mp": _r(er_mp, 3),
        "effective_rank_rie": _r(er_rie, 3),
        "effective_rank_denoised": _r(er_rie if method == "rie" else er_mp, 3),
        "raw_eigs": [_r(x, 4) for x in clamped],
        "mp_eigs": [_r(x, 4) for x in mp_eigs],
        "rie_eigs": [_r(x, 4) for x in rie_eigs],
        "denoised_eigs": [_r(x, 4) for x in chosen_eigs],
        "raw_corr": [[_r(C[i][j], 4) for j in range(n)] for i in range(n)],
        "denoised_corr": [[_r(C_den[i][j], 4) for j in range(n)] for i in range(n)],
        "diff_summary": {
            "max_abs_diff": _r(max(diffs) if diffs else 0.0, 4),
            "mean_abs_diff": _r(_mean(diffs), 4),
            "frobenius_diff": _r(frob, 4),
        },
    }


# ---------------------------------------------------------------------------
# Audit & Citations (verified primary references from #28, #30, #31)
# ---------------------------------------------------------------------------

def _build_audit_section(strategy_status_note: str = "") -> dict[str, Any]:
    return {
        "feeds": [
            {"name": "Polymarket Gamma API", "status": "ACTIVE", "http_code": "200", "note": "Fed tag + macro/BTC/Gold public-search odds & 24h volume"},
            {"name": "Kalshi Trade API v2", "status": "ACTIVE", "http_code": "200", "note": "CFTC-regulated KXFEDDECISION, KXCPI, KXGDP (*_dollars/volume_fp)"},
            {"name": "FRED Macro CSV Bundle (8 series)", "status": "ACTIVE", "http_code": "200", "note": "HY/IG OAS, STLFSI4, T5YIFR, ICSA, THREEFYTP10, SAHM, USEPU"},
            {"name": "US Treasury Fiscal Data Auctions", "status": "ACTIVE", "http_code": "200", "note": "Note/Bond bid-to-cover, foreign indirect %, avg rollover rates"},
            {"name": "FINRA Reg SHO Daily Short Volume", "status": "ACTIVE", "http_code": "200", "note": "CNMSshvolYYYYMMDD.txt short % & short-exempt surge ratio"},
            {"name": "DefiLlama Stablecoins / DEX / Chains", "status": "ACTIVE", "http_code": "200", "note": "USDT/USDC/USDe/USDS de-peg bps, 24h DEX vol, top 8 TVL"},
            {"name": "Hyperliquid metaAndAssetCtxs", "status": "UPGRADE", "http_code": "200", "note": "Expanded from BTC-only to all ~235 perps OI & funding dispersion"},
            {"name": "Mempool.space Fees & Congestion", "status": "UPGRADE", "http_code": "200", "note": "Same host as hashrate, adds live sat/vB fees & vsize backlog"},
            {"name": "OFR FSI / NY Fed / Cboe Vol / DIX", "status": "DUPLICATE_EXCLUDED", "http_code": "200", "note": "Already wired in Systems 14, 15, 16, 17"},
            {"name": "DefiLlama overview/derivatives", "status": "DEAD_EXCLUDED", "http_code": "402", "note": "Paywalled endpoint excluded"},
            {"name": "CoinMetrics Community API v4", "status": "DEAD_EXCLUDED", "http_code": "403", "note": "Blocked keyless access excluded"},
            {"name": "BIS SDMX v2 & DefiLlama Bridges", "status": "DEAD_EXCLUDED", "http_code": "503", "note": "Upstream HTTP 503 unavailable"},
            {"name": "FRED ACMTP10 & GSCPI", "status": "DEAD_EXCLUDED", "http_code": "404", "note": "Replaced with THREEFYTP10 (Kim-Wright 10Y)"},
            {"name": "NY Fed gscpi_data.xlsx", "status": "DEAD_EXCLUDED", "http_code": "200", "note": "Legacy OLE2 .xls magic bytes (needs xlrd, not pure stdlib)"},
        ],
        "citations": [
            {"tag": "Engine A", "authors": "Perez-Ortiz, Lardy, de Heide & Grunwald", "year": 2024, "title": "E-statistics, group invariance and anytime-valid testing", "venue": "Annals of Statistics 52(4)", "id": "arXiv:2208.07610", "url": "https://arxiv.org/abs/2208.07610"},
            {"tag": "Engine A", "authors": "Waudby-Smith & Ramdas", "year": 2024, "title": "Estimating means of bounded random variables by betting", "venue": "JRSS-B", "id": "doi:10.1093/jrsssb/qkad009", "url": "https://doi.org/10.1093/jrsssb/qkad009"},
            {"tag": "Engine A", "authors": "Ramdas, Grunwald, Vovk & Shafer", "year": 2023, "title": "Game-theoretic statistics and safe anytime-valid inference", "venue": "Statistical Science 38(4)", "id": "doi:10.1214/23-STS894", "url": "https://doi.org/10.1214/23-STS894"},
            {"tag": "Engine B", "authors": "Adams & MacKay", "year": 2007, "title": "Bayesian online changepoint detection", "venue": "Cambridge Technical Report", "id": "arXiv:0710.3742", "url": "https://arxiv.org/abs/0710.3742"},
            {"tag": "Engine B", "authors": "Altamirano, Briol & Knoblauch", "year": 2023, "title": "Robust and scalable Bayesian online changepoint detection", "venue": "ICML 2023 (PMLR 202)", "id": "arXiv:2302.04759", "url": "https://arxiv.org/abs/2302.04759"},
            {"tag": "Engine C", "authors": "Diebold & Yilmaz", "year": 2012, "title": "Better to give than to receive: Predictive directional measurement of volatility spillovers", "venue": "Int. J. Forecasting 28(1)", "id": "doi:10.1016/j.ijforecast.2011.02.006", "url": "https://doi.org/10.1016/j.ijforecast.2011.02.006"},
            {"tag": "Engine C", "authors": "Diebold & Yilmaz", "year": 2014, "title": "On the network topology of variance decompositions", "venue": "J. Econometrics 182(1)", "id": "doi:10.1016/j.jeconom.2014.04.012", "url": "https://doi.org/10.1016/j.jeconom.2014.04.012"},
            {"tag": "Engine C", "authors": "Chatziantoniou & Gabauer", "year": 2021, "title": "EMU risk-synchronisation and financial fragility through the prism of dynamic connectedness", "venue": "QREF", "id": "doi:10.1016/j.qref.2020.12.003", "url": "https://doi.org/10.1016/j.qref.2020.12.003"},
            {"tag": "Engine D", "authors": "Horvath, Issa & Muguruza", "year": 2024, "title": "Clustering market regimes using the Wasserstein distance", "venue": "J. Comput. Finance 28(1)", "id": "arXiv:2110.11848", "url": "https://arxiv.org/abs/2110.11848"},
            {"tag": "Engine E", "authors": "Bun, Bouchaud & Potters", "year": 2017, "title": "Cleaning large correlation matrices: Tools from Random Matrix Theory", "venue": "Physics Reports 666", "id": "doi:10.1016/j.physrep.2016.10.005", "url": "https://doi.org/10.1016/j.physrep.2016.10.005"},
            {"tag": "Engine E", "authors": "Laloux, Cizeau, Bouchaud & Potters", "year": 1999, "title": "Noise dressing of financial correlation matrices", "venue": "Physical Review Letters 83(7)", "id": "doi:10.1103/PhysRevLett.83.1467", "url": "https://doi.org/10.1103/PhysRevLett.83.1467"},
            {"tag": "Strategy", "authors": "Baltas & Kosowski", "year": 2020, "title": "Demystifying Time-Series Momentum Strategies (Yang-Zhang OHLC Vol)", "venue": "SSRN 2140091", "id": "SSRN:2140091", "url": "https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2140091"},
        ],
        "strategy_discovery": {
            "candidate": "yz_corr_tsmom_ohlc_ls",
            "status": "PROTOTYPED_DEFERRED" if not strategy_status_note else "ADDED",
            "note": strategy_status_note or "Scout #30 verified 5/5 PASS (CAGR 8.26%, Sh 0.74, OOS Sh 0.83, MaxDD -20.19%) on exness_ohlc_cache.csv; deferred cleanly in Phase 2 because backtester.py passes Close-only DataFrames and full DB/snapshot rebuild exceeds 3 min.",
        },
    }


# ---------------------------------------------------------------------------
# Headline KPIs, Cache I/O, Merge, Snapshot Builder & Interactive Calculator
# ---------------------------------------------------------------------------

def _compute_headline_kpis(payload: dict[str, Any]) -> dict[str, Any]:
    ls = payload.get("live_status") or {}
    poly_evs = (payload.get("polymarket") or {}).get("events") or []
    fed_top = next((e for e in poly_evs if e.get("category") == "fed"), poly_evs[0] if poly_evs else None)
    fred_s = (payload.get("fred_macro") or {}).get("series") or []
    hy = next((s for s in fred_s if s.get("id") == "BAMLH0A0HYM2"), None)
    sahm = next((s for s in fred_s if s.get("id") == "SAHMREALTIME"), None)
    eng = payload.get("engines") or {}
    ev_sum = (eng.get("evalues") or {}).get("summary") or []
    bo_sum = (eng.get("bocpd") or {}).get("summary") or []
    dy = eng.get("diebold_yilmaz") or {}
    wa = eng.get("wasserstein") or {}
    rmt = eng.get("rmt") or {}
    hl = payload.get("hyperliquid") or {}
    dex = (payload.get("defi_onchain") or {}).get("dex_summary") or {}
    return {
        "live_feed_count": int(ls.get("live_count") or 0),
        "total_feeds": int(ls.get("total_feeds") or 8),
        "fed_top_prob_pct": _r(_safe_float(fed_top.get("prob_pct") if fed_top else 0.0, 0.0), 1),
        "fed_top_label": (str(fed_top.get("title") or "")[:44] + (" — " + str(fed_top.get("outcome_label") or "")[:24] if fed_top.get("outcome_label") else "")) if fed_top else "Unavailable",
        "hy_oas_pct": _r(_safe_float(hy.get("latest") if hy else 0.0, 0.0), 2),
        "sahm_rule": _r(_safe_float(sahm.get("latest") if sahm else 0.0, 0.0), 2),
        "evalue_pass_count": sum(1 for r in ev_sum if r.get("verdict") == "REJECT_H0"),
        "evalue_total": len(ev_sum),
        "bocpd_alert_count": sum(1 for r in bo_sum if r.get("status") in ("WATCH", "CHANGEPOINT_CONFIRMED")),
        "dy_tci_adj_pct": _r(_safe_float(dy.get("tci_adj_pct"), 0.0), 2),
        "wass_regime": str(wa.get("current_regime") or "Unknown"),
        "wass_dist_bps": _r(_safe_float(wa.get("current_dist_bps"), 0.0), 1),
        "rmt_effective_rank": _r(_safe_float(rmt.get("effective_rank_denoised"), 0.0), 2),
        "hl_total_oi_b": _r(_safe_float(hl.get("total_oi_b"), 0.0), 2),
        "dex_24h_vol_b": _r(_safe_float(dex.get("total_24h_b"), 0.0), 2),
    }


def load_cached_sys19_desk() -> dict[str, Any] | None:
    for p in (CACHE_PATH, SNAP_PATH):
        try:
            if p.exists():
                obj = json.loads(p.read_text(encoding="utf-8"))
                if isinstance(obj, dict) and obj.get("engines"):
                    return obj
        except Exception:
            continue
    return None


def merge_sys19_live_pure(base: dict[str, Any], live: dict[str, Any]) -> dict[str, Any]:
    """Overlay newly fetched live feeds onto base snapshot, preserving last good data per offline feed."""
    merged = json.loads(json.dumps(base))
    feed_keys = ("polymarket", "kalshi", "fred_macro", "treasury_auctions", "finra_regsho", "defi_onchain", "hyperliquid", "mempool")
    new_ls = live.get("live_status") or {}
    merged_feeds: list[dict[str, Any]] = []
    live_cnt = 0
    for f in (new_ls.get("feeds") or []):
        fid = f.get("id")
        if fid in feed_keys:
            cand = live.get(fid) or {}
            if cand.get("status") == "LIVE":
                merged[fid] = cand
                live_cnt += 1
                merged_feeds.append(f)
            elif (merged.get(fid) or {}).get("status") in ("LIVE", "CACHED"):
                merged[fid]["status"] = "CACHED"
                fc = dict(f)
                fc["status"] = "CACHED"
                fc["note"] = "Fallback to cached snapshot"
                merged_feeds.append(fc)
            else:
                merged_feeds.append(f)
    merged["live_status"] = {
        "live_count": live_cnt,
        "total_feeds": len(feed_keys),
        "updated_utc": new_ls.get("updated_utc") or _utc_now(),
        "total_ms": int(new_ls.get("total_ms") or 0),
        "feeds": merged_feeds,
    }
    merged["generated_at"] = _utc_now()
    merged["headline_kpis"] = _compute_headline_kpis(merged)
    return sanitize_json(merged)


def build_sys19_desk_snapshot(
    fetch_live: bool = True,
    write_cache: bool = True,
    timeout: float = 6.0,
    strategy_status_note: str = "",
) -> dict[str, Any]:
    """Build complete System 19 payload from real CSV caches + live keyless APIs."""
    ret_dates, ret_series, spy_dates_full, spy_rets_full = _load_core_price_returns()
    as_of_date = ret_dates[-1] if ret_dates else datetime.now(timezone.utc).strftime("%Y-%m-%d")

    # Engine A: E-Values (trailing 500 trading days)
    ev_win = min(500, len(ret_dates))
    ev_dates = ret_dates[-ev_win:]
    ev_summary = []
    ev_curves = {}
    for t in EVALUE_ASSETS:
        res = compute_evalue_engine(t, ev_dates, ret_series[t][-ev_win:], sr_targets=(0.5, 1.0, 1.5), bound_b=0.25, alpha=0.05)
        ev_summary.append({
            "ticker": t,
            "n_obs": res["n_obs"],
            "ann_sharpe": res["ann_sharpe"],
            "e_safe_t": res["e_safe_t"],
            "e_safe_t_sup": res["e_safe_t_sup"],
            "p_any_safe_t": res["p_any_safe_t"],
            "e_ons": res["e_ons"],
            "e_ons_sup": res["e_ons_sup"],
            "p_any_ons": res["p_any_ons"],
            "ons_breach_count": res["ons_breach_count"],
            "verdict": res["verdict"],
        })
        ev_curves[t] = {
            "dates": res["dates"],
            "e_safe_t": res["e_safe_t_curve"],
            "e_ons": res["e_ons_curve"],
            "p_any": res["p_any_curve"],
        }

    # Engine B: Outlier-Robust Log-Space Daily BOCPD (trailing 500 trading days)
    bo_win = min(500, len(ret_dates))
    bo_dates = ret_dates[-bo_win:]
    bo_summary = []
    bo_curves = {}
    for t in BOCPD_ASSETS:
        res = compute_bocpd_engine(t, bo_dates, ret_series[t][-bo_win:], hazard_days=125.0, outlier_c=4.0, run_cap=150)
        bo_summary.append({
            "ticker": t,
            "n_obs": res["n_obs"],
            "latest_date": res["latest_date"],
            "expected_run_length": res["expected_run_length"],
            "cp_prob_le5": res["cp_prob_le5"],
            "max_cp_prob": res["max_cp_prob"],
            "confirmed_breaks_count": res["confirmed_breaks_count"],
            "latest_break_date": res["latest_break_date"],
            "status": res["status"],
        })
        bo_curves[t] = {
            "dates": res["dates"],
            "expected_run_length": res["expected_run_length_curve"],
            "cp_prob_le5": res["cp_prob_le5_curve"],
            "confirmed_breaks": res["confirmed_breaks"],
        }

    # Engine C: Diebold-Yilmaz GFEVD (8 core assets, 252d, H=10)
    dy_res = compute_diebold_yilmaz(CORE_8_ASSETS, ret_series, as_of_date=as_of_date, window_days=252, horizon_h=10)

    # Engine D: Wasserstein-1 Regime Shift Detector (SPY 63d vs pre-2020 prototypes)
    wa_res = compute_wasserstein_engine(spy_dates_full, spy_rets_full, rolling_window=63)

    # Engine E: Marchenko-Pastur + BBP RIE Denoising (8 core assets, 252d)
    rmt_res = compute_rmt_engine(CORE_8_ASSETS, ret_series, window_days=252, shrink_method="rie")

    # Compact calc return history (trailing 1500 equity days ~6y so Vercel snapshot stays lightweight!)
    calc_n = min(1500, len(ret_dates))
    calc_returns = {
        "dates": ret_dates[-calc_n:],
        "series": {a: [_r(x, 6) for x in ret_series[a][-calc_n:]] for a in CORE_8_ASSETS},
    }

    payload: dict[str, Any] = {
        "system_id": "system_19_global_frontier",
        "generated_at": _utc_now(),
        "as_of_date": as_of_date,
        "live_status": {"live_count": 0, "total_feeds": 8, "updated_utc": _utc_now(), "total_ms": 0, "feeds": []},
        "polymarket": {"status": "OFFLINE", "updated_utc": _utc_now(), "events": []},
        "kalshi": {"status": "OFFLINE", "updated_utc": _utc_now(), "events": []},
        "fred_macro": {"status": "OFFLINE", "updated_utc": _utc_now(), "series": []},
        "treasury_auctions": {"status": "OFFLINE", "updated_utc": _utc_now(), "auctions": [], "avg_rates": []},
        "finra_regsho": {"status": "OFFLINE", "trade_date": "", "total_tickers": 0, "rows": []},
        "defi_onchain": {"status": "OFFLINE", "updated_utc": _utc_now(), "stablecoins": [], "dex_summary": {"total_24h_usd": 0.0, "total_24h_b": 0.0, "change_1d_pct": 0.0, "change_7d_pct": 0.0, "top_dexs": []}, "chains": []},
        "hyperliquid": {"status": "OFFLINE", "updated_utc": _utc_now(), "n_perps": 0, "total_oi_b": 0.0, "total_vol_24h_b": 0.0, "funding_mean_ann_pct": 0.0, "funding_std_ann_pct": 0.0, "funding_min_ann_pct": 0.0, "funding_max_ann_pct": 0.0, "top_oi": []},
        "mempool": {"status": "OFFLINE", "updated_utc": _utc_now(), "fastest_fee_sat_vb": 0, "half_hour_fee_sat_vb": 0, "hour_fee_sat_vb": 0, "economy_fee_sat_vb": 0, "minimum_fee_sat_vb": 0, "tx_count": 0, "vsize_mb": 0.0, "total_fee_btc": 0.0, "congestion": "LOW"},
        "engines": {
            "evalues": {
                "method": "GROW Safe t-Test (32-pt log-space midpoint, SR1 in {0.5, 1.0, 1.5}) + Waudby-Smith & Ramdas (2024) ONS",
                "alpha": 0.05,
                "threshold_e": 20.0,
                "lookback_days": ev_win,
                "default_ticker": "SPY",
                "summary": ev_summary,
                "curves": ev_curves,
            },
            "bocpd": {
                "method": "Adams & MacKay (2007) log-space NIG + Altamirano et al. (2023) IMQ influence damping",
                "hazard_days": 125.0,
                "outlier_c": 4.0,
                "lookback_days": bo_win,
                "default_ticker": "SPY",
                "summary": bo_summary,
                "curves": bo_curves,
            },
            "diebold_yilmaz": dy_res,
            "wasserstein": wa_res,
            "rmt": rmt_res,
        },
        "audit": _build_audit_section(strategy_status_note=strategy_status_note),
        "_calc_returns": calc_returns,
    }

    # Preserve previous cached live feeds if any new feed fails
    prev = load_cached_sys19_desk()
    if prev:
        for k in ("polymarket", "kalshi", "fred_macro", "treasury_auctions", "finra_regsho", "defi_onchain", "hyperliquid", "mempool"):
            if prev.get(k) and (prev[k].get("status") in ("LIVE", "CACHED")):
                payload[k] = prev[k]

    if fetch_live:
        live = fetch_all_live_feeds(timeout=timeout)
        payload = merge_sys19_live_pure(payload, live)
    else:
        payload["headline_kpis"] = _compute_headline_kpis(payload)

    clean = sanitize_json(payload)
    # Validate strict allow_nan=False serialization
    raw_json = json.dumps(clean, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    if write_cache:
        CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
        CACHE_PATH.write_text(raw_json, encoding="utf-8")
    return clean


def _extract_calc_series(snap: dict[str, Any]) -> tuple[list[str], dict[str, list[float]]]:
    cr = snap.get("_calc_returns") or {}
    dates = cr.get("dates") or []
    series = cr.get("series") or {}
    if dates and series:
        return dates, series
    if (DATA_DIR / "prices_cache.csv").exists():
        d, s, _, _ = _load_core_price_returns()
        return d, s
    raise ValueError("Return history unavailable for interactive calculator")


def _parse_custom_returns(raw: Any) -> list[float]:
    if isinstance(raw, list):
        vals = [_safe_float(x, None) for x in raw]
        return [v for v in vals if v is not None]
    txt = str(raw or "").strip()
    if not txt:
        return []
    out: list[float] = []
    for tok in txt.replace("\n", ",").replace(" ", ",").split(","):
        t = tok.strip()
        if not t:
            continue
        v = _safe_float(t, None)
        if v is not None:
            out.append(v)
    return out


def run_sys19_calc_pure(snap: dict[str, Any], body: dict[str, Any]) -> dict[str, Any]:
    """Pure-stdlib interactive calculator for POST /api/cockpit/sys19-calc."""
    mode = str(body.get("mode") or "").strip().lower()
    dates_all, series_all = _extract_calc_series(snap)

    if mode == "evalue":
        custom = _parse_custom_returns(body.get("custom_returns"))
        sr_t = max(0.05, min(5.0, float(_safe_float(body.get("sr_target"), 0.75) or 0.75)))
        lookback = max(20, min(1500, int(_safe_float(body.get("lookback_days"), 500) or 500)))
        bound_b = max(0.02, min(1.0, float(_safe_float(body.get("bound_b"), 0.25) or 0.25)))
        if custom:
            if len(custom) < 5:
                raise ValueError("Custom returns require at least 5 numeric daily observations")
            ticker = "CUSTOM"
            rets = custom[-lookback:]
            dates = [f"T+{i + 1}" for i in range(len(rets))]
        else:
            ticker = str(body.get("ticker") or "SPY").strip().upper()
            if ticker not in series_all:
                raise ValueError(f"Unsupported ticker: {ticker}")
            n_take = min(lookback, len(dates_all), len(series_all[ticker]))
            dates = dates_all[-n_take:]
            rets = series_all[ticker][-n_take:]
        res = compute_evalue_engine(ticker, dates, rets, sr_targets=(sr_t,), bound_b=bound_b, alpha=0.05)
        return sanitize_json({
            "mode": "evalue",
            "ticker": res["ticker"],
            "n_obs": res["n_obs"],
            "ann_sharpe": res["ann_sharpe"],
            "sr_target": _r(sr_t, 3),
            "bound_b": res["bound_b"],
            "alpha": res["alpha"],
            "threshold_e": res["threshold_e"],
            "e_safe_t": res["e_safe_t"],
            "e_safe_t_sup": res["e_safe_t_sup"],
            "p_any_safe_t": res["p_any_safe_t"],
            "e_ons": res["e_ons"],
            "e_ons_sup": res["e_ons_sup"],
            "p_any_ons": res["p_any_ons"],
            "ons_breach_count": res["ons_breach_count"],
            "verdict": res["verdict"],
            "dates": res["dates"],
            "e_safe_t_curve": res["e_safe_t_curve"],
            "e_ons_curve": res["e_ons_curve"],
            "p_any_curve": res["p_any_curve"],
        })

    if mode == "bocpd":
        ticker = str(body.get("ticker") or "SPY").strip().upper()
        if ticker not in series_all:
            raise ValueError(f"Unsupported ticker: {ticker}")
        hazard_days = max(15.0, min(1000.0, float(_safe_float(body.get("hazard_days"), 125.0) or 125.0)))
        outlier_c = max(1.5, min(20.0, float(_safe_float(body.get("outlier_c"), 4.0) or 4.0)))
        lookback = max(60, min(1000, int(_safe_float(body.get("lookback_days"), 500) or 500)))
        n_take = min(lookback, len(dates_all), len(series_all[ticker]))
        res = compute_bocpd_engine(
            ticker,
            dates_all[-n_take:],
            series_all[ticker][-n_take:],
            hazard_days=hazard_days,
            outlier_c=outlier_c,
            run_cap=150,
        )
        return sanitize_json({
            "mode": "bocpd",
            "ticker": res["ticker"],
            "n_obs": res["n_obs"],
            "hazard_days": res["hazard_days"],
            "outlier_c": res["outlier_c"],
            "latest_date": res["latest_date"],
            "expected_run_length": res["expected_run_length"],
            "cp_prob_le5": res["cp_prob_le5"],
            "max_cp_prob": res["max_cp_prob"],
            "confirmed_breaks_count": res["confirmed_breaks_count"],
            "latest_break_date": res["latest_break_date"],
            "status": res["status"],
            "dates": res["dates"],
            "expected_run_length_curve": res["expected_run_length_curve"],
            "cp_prob_le5_curve": res["cp_prob_le5_curve"],
            "confirmed_breaks": res["confirmed_breaks"],
        })

    if mode == "rmt":
        window_days = max(20, min(1500, int(_safe_float(body.get("window_days"), 252) or 252)))
        shrink_method = str(body.get("shrink_method") or "rie").strip().lower()
        if shrink_method not in ("rie", "mp"):
            shrink_method = "rie"
        assets = [a for a in CORE_8_ASSETS if a in series_all]
        res = compute_rmt_engine(assets, series_all, window_days=window_days, shrink_method=shrink_method)
        res["mode"] = "rmt"
        return sanitize_json(res)

    raise ValueError(f"Unknown sys19-calc mode: {mode!r} (expected 'evalue', 'bocpd', or 'rmt')")
