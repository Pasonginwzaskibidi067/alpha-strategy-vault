"""Pure-Stdlib Google News Finance RSS Fetcher & Lexicon Sentiment Scorer."""

from __future__ import annotations

from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import html
import re
import threading
import time
from typing import Any, Optional
from urllib.parse import quote_plus
import urllib.request
import xml.etree.ElementTree as ET

USER_AGENT = "AlphaVaultQuantLab/1.3 (mailto:research@alphavault.local)"
RSS_CACHE_TTL_SEC = 600.0

_RSS_LOCK = threading.Lock()
_RSS_CACHE: dict[str, tuple[float, dict[str, Any]]] = {}

TOPIC_QUERIES: dict[str, tuple[str, str]] = {
    "market": ("S&P 500 OR stock market OR Wall Street OR Nasdaq when:3d", "ตลาดหุ้นสหรัฐฯ & วอลล์สตรีท"),
    "macro": ("Federal Reserve OR inflation CPI OR Treasury yield OR recession when:4d", "ดอกเบี้ย เฟด & เศรษฐกิจมหภาค"),
    "gold_fx": ("gold price XAUUSD OR US dollar USDJPY OR crude oil when:4d", "ทองคำ ฟอเร็กซ์ & น้ำมัน"),
    "crypto": ("Bitcoin BTC OR crypto ETF IBIT when:3d", "Bitcoin & Spot ETF"),
    "tech_ai": ("NVDA OR semiconductor AI stocks OR Magnificent 7 when:3d", "หุ้นเทค AI & เซมิคอนดักเตอร์"),
}

_BULLISH_TERMS = (
    "rally", "rallies", "rallied", "surge", "surges", "surged", "soar", "soars", "soared",
    "jump", "jumps", "jumped", "gain", "gains", "beat", "beats", "record high", "all-time high",
    "breakout", "upgrade", "upgrades", "upgraded", "bullish", "rebound", "rebounds", "comeback",
    "growth", "dovish", "rate cut", "rate cuts", "outperform", "strong", "optimism", "boost",
    "boosts", "boom", "tops estimates", "tops expectations", "accelerate", "upside", "climb", "climbs",
)

_BEARISH_TERMS = (
    "plunge", "plunges", "plunged", "slump", "slumps", "slumped", "drop", "drops", "dropped",
    "fall", "falls", "fell", "tumble", "tumbles", "tumbled", "crash", "crashes", "selloff", "sell-off",
    "miss", "misses", "missed", "downgrade", "downgrades", "downgraded", "bearish", "recession",
    "warning", "warns", "hawkish", "rate hike", "rate hikes", "inflation spike", "tariff", "tariffs",
    "default", "loss", "losses", "fear", "fears", "weak", "cut forecast", "cuts outlook",
    "bankruptcy", "slips", "tanks", "sink", "sinks", "decline", "declines", "downside", "drag",
)

_KNOWN_TICKERS = (
    "SPY", "QQQ", "DIA", "IWM", "TLT", "IEF", "SHY", "GLD", "SLV", "DBC", "USO", "CPER", "UNG",
    "AAPL", "MSFT", "NVDA", "AMZN", "GOOGL", "GOOG", "META", "TSLA", "AVGO", "NFLX", "AMD", "PLTR",
    "CRWD", "LLY", "UNH", "JPM", "BAC", "GS", "XOM", "CVX", "CAT", "BA", "COST", "WMT", "IBIT", "MSTR",
    "XAUUSD", "XAGUSD", "USOIL", "EURUSD", "GBPUSD", "USDJPY", "AUDUSD", "BTCUSD", "ETHUSD",
)
_ALIAS_MAP = (
    (re.compile(r"\bs&p\s*500\b|\bspx\b", re.IGNORECASE), "SPY"),
    (re.compile(r"\bnasdaq(?:-100)?\b|\bustec\b", re.IGNORECASE), "QQQ"),
    (re.compile(r"\bdow\s+jones\b", re.IGNORECASE), "DIA"),
    (re.compile(r"\bgold\b|\bxau\b", re.IGNORECASE), "XAUUSD"),
    (re.compile(r"\bsilver\b|\bxag\b", re.IGNORECASE), "XAGUSD"),
    (re.compile(r"\bcrude\s+oil\b|\bwti\b|\bbrent\b", re.IGNORECASE), "USOIL"),
    (re.compile(r"\bbitcoin\b|\bbtc\b", re.IGNORECASE), "BTCUSD"),
    (re.compile(r"\btreasur(?:y|ies)\b|\byield\b", re.IGNORECASE), "TLT"),
    (re.compile(r"\bfederal\s+reserve\b|\bfomc\b|\bfed\b", re.IGNORECASE), "MACRO"),
    (re.compile(r"\bnvidia\b", re.IGNORECASE), "NVDA"),
    (re.compile(r"\bapple\b", re.IGNORECASE), "AAPL"),
    (re.compile(r"\bmicrosoft\b", re.IGNORECASE), "MSFT"),
    (re.compile(r"\bamazon\b", re.IGNORECASE), "AMZN"),
    (re.compile(r"\balphabet\b|\bgoogle\b", re.IGNORECASE), "GOOGL"),
    (re.compile(r"\btesla\b", re.IGNORECASE), "TSLA"),
)
_TICKER_PATTERNS = [(sym, re.compile(rf"(?<![A-Z0-9]){re.escape(sym)}(?![A-Z0-9])")) for sym in _KNOWN_TICKERS]


def score_headline_sentiment(title: str) -> dict[str, Any]:
    """Score a financial headline into BULLISH / BEARISH / NEUTRAL with normalized [-1, +1] score."""
    txt = html.unescape(str(title or "")).strip()
    low = txt.lower()
    bull_hits = sum(1 for term in _BULLISH_TERMS if re.search(rf"(?<![a-z0-9]){re.escape(term)}(?![a-z0-9])", low))
    bear_hits = sum(1 for term in _BEARISH_TERMS if re.search(rf"(?<![a-z0-9]){re.escape(term)}(?![a-z0-9])", low))
    total_hits = bull_hits + bear_hits
    raw_diff = bull_hits - bear_hits
    if total_hits == 0 or raw_diff == 0:
        score = 0.0
        label = "NEUTRAL"
    else:
        score = max(-1.0, min(1.0, raw_diff / max(2.0, float(total_hits))))
        label = "BULLISH" if raw_diff > 0 else "BEARISH"
    return {
        "label": label,
        "score": round(score, 3),
        "bull_hits": int(bull_hits),
        "bear_hits": int(bear_hits),
    }


def _extract_matched_tickers(title: str) -> list[str]:
    found: list[str] = []
    seen: set[str] = set()
    up = str(title or "").upper()
    for sym, pat in _TICKER_PATTERNS:
        if pat.search(up) and sym not in seen:
            seen.add(sym)
            found.append(sym)
    for pat, mapped in _ALIAS_MAP:
        if pat.search(title or "") and mapped not in seen:
            seen.add(mapped)
            found.append(mapped)
    return found[:4]


def _parse_pub_date(raw: str) -> tuple[str, str, float]:
    now_ts = time.time()
    if not raw:
        iso = datetime.now(timezone.utc).isoformat(timespec="seconds")
        return iso, "just now", now_ts
    try:
        dt = parsedate_to_datetime(raw.strip())
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        else:
            dt = dt.astimezone(timezone.utc)
        ts = dt.timestamp()
        diff_min = max(0, int((now_ts - ts) / 60))
        if diff_min < 60:
            age = f"{max(1, diff_min)}m ago"
        elif diff_min < 1440:
            age = f"{diff_min // 60}h ago"
        else:
            age = f"{diff_min // 1440}d ago"
        return dt.isoformat(timespec="seconds"), age, ts
    except Exception:
        iso = datetime.now(timezone.utc).isoformat(timespec="seconds")
        return iso, "-", now_ts


def _clean_title_and_source(raw_title: str, source_tag: str) -> tuple[str, str]:
    title = html.unescape(str(raw_title or "")).strip()
    source = html.unescape(str(source_tag or "")).strip()
    if " - " in title:
        head, tail = title.rsplit(" - ", 1)
        if tail and len(tail) <= 48:
            title = head.strip()
            if not source:
                source = tail.strip()
    return title, source or "Google News"


def fetch_market_news(
    topic: str = "market",
    query: str = "",
    tickers: Optional[list[str]] = None,
    limit: int = 24,
    force_refresh: bool = False,
) -> dict[str, Any]:
    """Fetch and sentiment-score live financial news headlines from public Google News RSS."""
    clean_topic = str(topic or "market").strip().lower()
    clean_q = re.sub(r"\s+", " ", str(query or "").strip())[:80]
    clean_tickers = [
        re.sub(r"[^A-Z0-9.=_-]", "", str(t).strip().upper())
        for t in (tickers or [])
        if str(t).strip()
    ]
    clean_tickers = [t for t in clean_tickers if t][:8]
    max_items = min(max(int(limit), 5), 50)

    if clean_q:
        effective_query = f"{clean_q} (stock OR market OR price OR finance) when:7d"
        topic_label_th = f"ค้นหาข่าว: {clean_q}"
    elif clean_topic == "portfolio" and clean_tickers:
        joined = " OR ".join(clean_tickers)
        effective_query = f"({joined}) (stock OR price OR market OR earnings) when:7d"
        topic_label_th = f"ข่าวสินทรัพย์ในพอร์ต ({', '.join(clean_tickers[:4])})"
    else:
        if clean_topic not in TOPIC_QUERIES:
            clean_topic = "market"
        effective_query, topic_label_th = TOPIC_QUERIES[clean_topic]

    cache_key = f"{clean_topic}|{clean_q}|{','.join(clean_tickers)}|{max_items}"
    now = time.time()
    if not force_refresh:
        with _RSS_LOCK:
            cached = _RSS_CACHE.get(cache_key)
            if cached and (now - cached[0]) < RSS_CACHE_TTL_SEC:
                return cached[1]

    url = f"https://news.google.com/rss/search?q={quote_plus(effective_query)}&hl=en-US&gl=US&ceid=US:en"
    fetched_at = datetime.now(timezone.utc).isoformat(timespec="seconds")

    try:
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=8) as resp:
            raw_xml = resp.read()
        root = ET.fromstring(raw_xml)
        raw_items = root.findall(".//item")
    except Exception as exc:
        return {
            "source": "Google News Finance RSS",
            "live": False,
            "topic": clean_topic,
            "topic_label_th": topic_label_th,
            "query": clean_q,
            "effective_query": effective_query,
            "fetched_at": fetched_at,
            "error": str(exc),
            "summary": {
                "total": 0,
                "bullish_count": 0,
                "neutral_count": 0,
                "bearish_count": 0,
                "bullish_pct": 0.0,
                "neutral_pct": 0.0,
                "bearish_pct": 0.0,
                "net_sentiment_score": 0.0,
                "mood_label": "NEUTRAL",
            },
            "items": [],
        }

    items: list[dict[str, Any]] = []
    seen_titles: set[str] = set()
    for node in raw_items:
        raw_t = node.findtext("title") or ""
        src_t = node.findtext("source") or ""
        title, publisher = _clean_title_and_source(raw_t, src_t)
        if not title:
            continue
        dedupe_key = re.sub(r"[^a-z0-9]", "", title.lower())[:72]
        if not dedupe_key or dedupe_key in seen_titles:
            continue
        seen_titles.add(dedupe_key)

        pub_iso, age_label, pub_ts = _parse_pub_date(node.findtext("pubDate") or "")
        sent = score_headline_sentiment(title)
        matched = _extract_matched_tickers(title)
        items.append(
            {
                "title": title,
                "url": (node.findtext("link") or "").strip(),
                "source": publisher,
                "published_at": pub_iso,
                "age_label": age_label,
                "_ts": pub_ts,
                "sentiment": sent["label"],
                "sentiment_score": sent["score"],
                "matched_tickers": matched,
            }
        )

    items.sort(key=lambda x: x["_ts"], reverse=True)
    items = items[:max_items]
    for it in items:
        it.pop("_ts", None)

    total = len(items)
    bull_cnt = sum(1 for x in items if x["sentiment"] == "BULLISH")
    bear_cnt = sum(1 for x in items if x["sentiment"] == "BEARISH")
    neut_cnt = total - bull_cnt - bear_cnt
    net_score = round(((bull_cnt - bear_cnt) / total) * 100.0, 1) if total > 0 else 0.0
    if net_score >= 12.0:
        mood = "BULLISH"
    elif net_score <= -12.0:
        mood = "BEARISH"
    else:
        mood = "NEUTRAL"

    payload: dict[str, Any] = {
        "source": "Google News Finance RSS",
        "live": True,
        "topic": clean_topic,
        "topic_label_th": topic_label_th,
        "query": clean_q,
        "effective_query": effective_query,
        "fetched_at": fetched_at,
        "summary": {
            "total": total,
            "bullish_count": bull_cnt,
            "neutral_count": neut_cnt,
            "bearish_count": bear_cnt,
            "bullish_pct": round(bull_cnt / total * 100.0, 1) if total else 0.0,
            "neutral_pct": round(neut_cnt / total * 100.0, 1) if total else 0.0,
            "bearish_pct": round(bear_cnt / total * 100.0, 1) if total else 0.0,
            "net_sentiment_score": net_score,
            "mood_label": mood,
        },
        "items": items,
    }

    with _RSS_LOCK:
        _RSS_CACHE[cache_key] = (now, payload)
    return payload
