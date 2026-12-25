"""Multi-Source Research & External Strategy Harvester (10 Free Zero-Key Sources).

Academic OA (5): arXiv q-fin, OpenAlex, DOAJ, Zenodo, Crossref OA.
External Strategy Scout (5): YouTube Quant Channels (10 RSS), Google News RSS,
Quant Blogs RSS (Quantpedia, Alpha Architect, Allocate Smartly, Robot Wealth),
GitHub Quant Repos API, and Hacker News Algolia API.
"""

from concurrent.futures import ThreadPoolExecutor
from email.utils import parsedate_to_datetime
import html
import json
import re
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from typing import Any, Optional

from config import BRANCH_MAP
import database as db

ARXIV_NS = {"a": "http://www.w3.org/2005/Atom"}
YT_NS = {
    "a": "http://www.w3.org/2005/Atom",
    "m": "http://search.yahoo.com/mrss/",
    "yt": "http://www.youtube.com/xml/schemas/2015",
}
USER_AGENT = "AlphaVaultQuantLab/1.3 (mailto:research@alphavault.local)"

YOUTUBE_QUANT_CHANNELS: list[tuple[str, str]] = [
    ("QuantifiedStrategies", "UCBP0QGCn6bKRHJRsEmh7Q5A"),
    ("PartTimeLarry", "UCY2ifv8iH1Dsgjrz-h3lWLQ"),
    ("QuantPy", "UClT4BTqePQDxFHsnrSWQ8Wg"),
    ("Algovibes", "UC87aeHqMrlR6ED0w2SVi5nw"),
    ("MoonDev", "UCN7D80fY9xMYu5mHhUhXEFw"),
    ("AlphaArchitect", "UCAAsCF_TbSpAjNBplgkPAfw"),
    ("QuantConnect", "UCAdFNuXoeO6zRYC39pyDA6g"),
    ("RaynerTeo", "UCFSn-h8wTnhpKJMteN76Abg"),
    ("QuantInsti", "UC8kXgHG13XdgsigIPRmrIyA"),
    ("DimitriBianco", "UCLHvJ1KNGE1s-A3ODiSgplw"),
]

QUANT_BLOG_FEEDS: list[tuple[str, str]] = [
    ("Quantpedia", "https://quantpedia.com/feed/"),
    ("Alpha Architect", "https://alphaarchitect.com/feed/"),
    ("Allocate Smartly", "https://allocatesmartly.com/feed/"),
    ("Robot Wealth", "https://robotwealth.com/feed/"),
]

CONTINUOUS_TOPICS = [
    "time series momentum",
    "tactical asset allocation",
    "volatility targeting risk parity",
    "mean reversion trading",
    "pairs trading cointegration",
    "hidden markov regime asset allocation",
]


def _clean_text(raw: Optional[str], max_len: int = 550) -> str:
    if not raw:
        return ""
    stripped = re.sub(r"<[^>]+>", " ", html.unescape(raw))
    clean = " ".join(stripped.split())
    if len(clean) > max_len:
        clean = clean[: max_len - 3].rsplit(" ", 1)[0] + "..."
    return clean


def _infer_branch(title: str, abstract: str) -> str:
    text = f"{title} {abstract}".lower()
    if any(k in text for k in ["markov", "regime", "machine learning", "reinforcement", "transformer", "neural", "minimum variance", "adaptive", "credit spread"]):
        return "adaptive_ml"
    if any(k in text for k in ["pairs", "cointegration", "arbitrage", "spread", "stat arb", "copula"]):
        return "stat_arb"
    if any(k in text for k in ["mean reversion", "reversal", "contrarian", "rsi", "bollinger", "overreaction"]):
        return "mean_reversion"
    if any(k in text for k in ["volatility", "risk parity", "risk-parity", "variance", "drawdown control", "volatility targeting"]):
        return "volatility_risk_parity"
    if any(k in text for k in ["cross-sectional", "sector", "rotation", "dual momentum", "factor", "vigilant"]):
        return "momentum_rotation"
    return "trend_following"


def _reconstruct_openalex_abstract(inv_index: dict[str, list[int]] | None) -> str:
    if not inv_index or not isinstance(inv_index, dict):
        return ""
    words: dict[int, str] = {}
    for token, positions in inv_index.items():
        for pos in positions:
            words[pos] = token
    if not words:
        return ""
    ordered = [words[i] for i in sorted(words.keys())]
    return _clean_text(" ".join(ordered))


def fetch_arxiv_papers(query: str, max_results: int = 6) -> list[dict[str, Any]]:
    clean = " ".join(query.strip().split())
    if not clean:
        return []

    cats = "(cat:q-fin.PM OR cat:q-fin.TR OR cat:q-fin.ST OR cat:q-fin.RM OR cat:q-fin.CP)"
    queries_to_try = [f'(all:"{clean}") AND {cats}']
    tokens = [t for t in clean.split() if len(t) > 1]
    if len(tokens) > 1:
        tok_expr = " AND ".join(f"all:{t}" for t in tokens[:5])
        queries_to_try.append(f"({tok_expr}) AND {cats}")

    seen_ids: set[str] = set()
    papers: list[dict[str, Any]] = []

    for q_expr in queries_to_try:
        if len(papers) >= max_results:
            break
        url = (
            "https://export.arxiv.org/api/query?search_query="
            + urllib.parse.quote(q_expr)
            + f"&max_results={max_results}&sortBy=relevance"
        )
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=8) as resp:
                root = ET.fromstring(resp.read())
            for entry in root.findall("a:entry", ARXIV_NS):
                raw_id = (entry.findtext("a:id", "", ARXIV_NS) or "").strip()
                if not raw_id or raw_id in seen_ids:
                    continue
                seen_ids.add(raw_id)
                title = _clean_text(entry.findtext("a:title", "", ARXIV_NS), max_len=240)
                abstract = _clean_text(entry.findtext("a:summary", "", ARXIV_NS))
                pub = (entry.findtext("a:published", "", ARXIV_NS) or "")[:4]
                year = int(pub) if pub.isdigit() else None
                authors = [
                    a.findtext("a:name", "", ARXIV_NS).strip()
                    for a in entry.findall("a:author", ARXIV_NS)[:4]
                ]
                pdf_url = raw_id.replace("/abs/", "/pdf/")
                branch_id = _infer_branch(title, abstract)
                papers.append(
                    {
                        "paper_id": f"arxiv:{raw_id.rsplit('/', 1)[-1]}",
                        "title": title,
                        "authors": authors,
                        "year": year,
                        "source": "arXiv q-fin",
                        "oa_url": raw_id,
                        "pdf_url": pdf_url,
                        "abstract": abstract,
                        "citations": None,
                        "branch_id": branch_id,
                        "branch_name_th": BRANCH_MAP.get(branch_id, {}).get("name_th", ""),
                    }
                )
        except Exception:
            continue
    return papers[:max_results]


def fetch_openalex_papers(query: str, max_results: int = 6) -> list[dict[str, Any]]:
    clean = " ".join(query.strip().split())
    if not clean:
        return []
    search_term = f"{clean} quantitative trading finance"
    url = (
        "https://api.openalex.org/works?search="
        + urllib.parse.quote(search_term)
        + f"&filter=is_oa:true&per-page={max_results}"
    )
    papers: list[dict[str, Any]] = []
    try:
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read())
        for w in data.get("results", []):
            wid = w.get("id") or ""
            title = (w.get("title") or "").strip()
            if not title:
                continue
            oa = w.get("open_access") or {}
            oa_url = oa.get("oa_url") or w.get("doi") or wid
            pdf_url = None
            for loc in w.get("locations", []):
                if loc.get("is_oa") and loc.get("pdf_url"):
                    pdf_url = loc.get("pdf_url")
                    break
            authors = [
                a["author"]["display_name"]
                for a in w.get("authorships", [])[:4]
                if a.get("author", {}).get("display_name")
            ]
            abstract = _reconstruct_openalex_abstract(w.get("abstract_inverted_index"))
            branch_id = _infer_branch(title, abstract)
            papers.append(
                {
                    "paper_id": f"oa:{wid.rsplit('/', 1)[-1]}",
                    "title": title,
                    "authors": authors,
                    "year": w.get("publication_year"),
                    "source": "OpenAlex OA",
                    "oa_url": oa_url,
                    "pdf_url": pdf_url or oa_url,
                    "abstract": abstract,
                    "citations": w.get("cited_by_count"),
                    "branch_id": branch_id,
                    "branch_name_th": BRANCH_MAP.get(branch_id, {}).get("name_th", ""),
                }
            )
    except Exception:
        return []
    return papers[:max_results]


def fetch_doaj_papers(query: str, max_results: int = 6) -> list[dict[str, Any]]:
    clean = " ".join(query.strip().split())
    if not clean:
        return []
    q_str = urllib.parse.quote(f"{clean} finance")
    url = f"https://doaj.org/api/search/articles/{q_str}?pageSize={max_results}"
    papers: list[dict[str, Any]] = []
    try:
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read())
        for item in data.get("results", []):
            bib = item.get("bibjson") or {}
            title = _clean_text(bib.get("title"), max_len=240)
            if not title:
                continue
            authors = [a.get("name", "").strip() for a in bib.get("author", [])[:4] if a.get("name")]
            year_raw = str(bib.get("year") or "")
            year = int(year_raw[:4]) if year_raw[:4].isdigit() else None
            links = bib.get("link") or []
            oa_url = next((l.get("url") for l in links if l.get("url")), None)
            if not oa_url:
                continue
            abstract = _clean_text(bib.get("abstract"))
            branch_id = _infer_branch(title, abstract)
            papers.append(
                {
                    "paper_id": f"doaj:{item.get('id', hash(title))}",
                    "title": title,
                    "authors": authors,
                    "year": year,
                    "source": "DOAJ",
                    "oa_url": oa_url,
                    "pdf_url": oa_url,
                    "abstract": abstract,
                    "citations": None,
                    "branch_id": branch_id,
                    "branch_name_th": BRANCH_MAP.get(branch_id, {}).get("name_th", ""),
                }
            )
    except Exception:
        return []
    return papers[:max_results]


def fetch_zenodo_papers(query: str, max_results: int = 6) -> list[dict[str, Any]]:
    clean = " ".join(query.strip().split())
    if not clean:
        return []
    url = (
        "https://zenodo.org/api/records?q="
        + urllib.parse.quote(f"{clean} finance OR trading")
        + f"&type=publication&access_right=open&size={max_results}"
    )
    papers: list[dict[str, Any]] = []
    try:
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read())
        for hit in data.get("hits", {}).get("hits", []):
            meta = hit.get("metadata") or {}
            title = _clean_text(meta.get("title"), max_len=240)
            if not title:
                continue
            authors = [c.get("name", "").strip() for c in meta.get("creators", [])[:4] if c.get("name")]
            pub_date = str(meta.get("publication_date") or "")
            year = int(pub_date[:4]) if pub_date[:4].isdigit() else None
            links = hit.get("links") or {}
            oa_url = links.get("self_html") or hit.get("doi_url") or links.get("html")
            if not oa_url:
                continue
            files = hit.get("files") or []
            pdf_url = next((f.get("links", {}).get("self") for f in files if str(f.get("key", "")).lower().endswith(".pdf")), oa_url)
            abstract = _clean_text(meta.get("description"))
            branch_id = _infer_branch(title, abstract)
            papers.append(
                {
                    "paper_id": f"zenodo:{hit.get('id')}",
                    "title": title,
                    "authors": authors,
                    "year": year,
                    "source": "Zenodo",
                    "oa_url": oa_url,
                    "pdf_url": pdf_url,
                    "abstract": abstract,
                    "citations": None,
                    "branch_id": branch_id,
                    "branch_name_th": BRANCH_MAP.get(branch_id, {}).get("name_th", ""),
                }
            )
    except Exception:
        return []
    return papers[:max_results]


def fetch_crossref_papers(query: str, max_results: int = 6) -> list[dict[str, Any]]:
    clean = " ".join(query.strip().split())
    if not clean:
        return []
    url = (
        "https://api.crossref.org/works?query="
        + urllib.parse.quote(f"{clean} quantitative finance")
        + f"&filter=has-full-text:true&rows={max_results}"
    )
    papers: list[dict[str, Any]] = []
    try:
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read())
        for item in data.get("message", {}).get("items", []):
            titles = item.get("title") or []
            title = _clean_text(titles[0], max_len=240) if titles else ""
            if not title:
                continue
            authors = []
            for a in item.get("author", [])[:4]:
                full = f"{a.get('given', '')} {a.get('family', '')}".strip()
                if full:
                    authors.append(full)
            year = None
            issued = (item.get("issued") or {}).get("date-parts") or []
            if issued and issued[0] and isinstance(issued[0][0], int):
                year = issued[0][0]
            links = item.get("link") or []
            pdf_url = next((l.get("URL") for l in links if "pdf" in str(l.get("content-type", "")).lower()), None)
            oa_url = item.get("URL") or pdf_url
            if not oa_url:
                continue
            abstract = _clean_text(item.get("abstract"))
            branch_id = _infer_branch(title, abstract)
            papers.append(
                {
                    "paper_id": f"crossref:{item.get('DOI', hash(title))}",
                    "title": title,
                    "authors": authors,
                    "year": year,
                    "source": "Crossref OA",
                    "oa_url": oa_url,
                    "pdf_url": pdf_url or oa_url,
                    "abstract": abstract,
                    "citations": item.get("is-referenced-by-count"),
                    "branch_id": branch_id,
                    "branch_name_th": BRANCH_MAP.get(branch_id, {}).get("name_th", ""),
                }
            )
    except Exception:
        return []
    return papers[:max_results]


def _score_text_tokens(text: str, query: str) -> int:
    tl = text.lower()
    tokens = [t for t in re.split(r"[^a-z0-9]+", query.lower()) if len(t) >= 2]
    if not tokens:
        return 1
    return sum(1 for tok in tokens if tok in tl)


def _extract_rss_year(date_str: str) -> Optional[int]:
    if not date_str:
        return None
    try:
        dt = parsedate_to_datetime(date_str)
        return int(dt.year)
    except Exception:
        m = re.search(r"(20\d{2}|19\d{2})", date_str)
        return int(m.group(1)) if m else None


def fetch_youtube_strategies(query: str, max_results: int = 8) -> list[dict[str, Any]]:
    """Fetch strategy & backtest videos from 10 verified YouTube Quant RSS feeds (pure stdlib)."""
    clean = " ".join((query or "").strip().split())
    collected: list[tuple[int, str, dict[str, Any]]] = []

    def _pull_channel(label: str, cid: str) -> list[tuple[int, str, dict[str, Any]]]:
        url = f"https://www.youtube.com/feeds/videos.xml?channel_id={cid}"
        out: list[tuple[int, str, dict[str, Any]]] = []
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 " + USER_AGENT})
            with urllib.request.urlopen(req, timeout=6) as resp:
                root = ET.fromstring(resp.read())
            for entry in root.findall("a:entry", YT_NS):
                vid = (entry.findtext("yt:videoId", "", YT_NS) or "").strip()
                title = _clean_text(entry.findtext("a:title", "", YT_NS), max_len=200)
                if not title:
                    continue
                link_el = entry.find("a:link", YT_NS)
                link = (link_el.attrib.get("href") if link_el is not None else "") or (
                    f"https://www.youtube.com/watch?v={vid}" if vid else f"https://www.youtube.com/channel/{cid}"
                )
                pub = (entry.findtext("a:published", "", YT_NS) or "").strip()
                year = int(pub[:4]) if pub[:4].isdigit() else None
                desc_el = entry.find("m:group/m:description", YT_NS)
                abstract = _clean_text(desc_el.text if desc_el is not None else "", max_len=360)
                if not abstract:
                    abstract = f"วิดีโอกลยุทธ์และงานวิจัยเชิงปริมาณจากช่อง YouTube {label}"
                sc = _score_text_tokens(f"{title} {abstract}", clean)
                strat_bonus = 1 if any(k in f"{title} {abstract}".lower() for k in ("strateg", "backtest", "momentum", "trend", "reversion", "portfolio", "alpha", "trading", "python", "etf", "sharpe")) else 0
                branch_id = _infer_branch(title, abstract)
                out.append(
                    (
                        sc * 10 + strat_bonus,
                        pub,
                        {
                            "paper_id": f"yt:{vid or hash(title)}",
                            "title": title,
                            "authors": [label],
                            "year": year,
                            "source": "YouTube Quant",
                            "oa_url": link,
                            "pdf_url": link,
                            "abstract": abstract,
                            "citations": None,
                            "branch_id": branch_id,
                            "branch_name_th": BRANCH_MAP.get(branch_id, {}).get("name_th", ""),
                        },
                    )
                )
        except Exception:
            return []
        return out

    with ThreadPoolExecutor(max_workers=6) as pool:
        futs = [pool.submit(_pull_channel, lbl, cid) for lbl, cid in YOUTUBE_QUANT_CHANNELS]
        for fut in futs:
            try:
                collected.extend(fut.result(timeout=8))
            except Exception:
                pass

    if not collected:
        return []
    # Prefer query matches; fall back to latest strategy-related entries if narrow query has few hits
    matched = [row for row in collected if row[0] >= 10]
    chosen = matched if len(matched) >= max(2, min(4, max_results)) else collected
    chosen.sort(key=lambda r: (r[0], r[1]), reverse=True)
    return [row[2] for row in chosen[:max_results]]


def fetch_google_strategies(query: str, max_results: int = 8) -> list[dict[str, Any]]:
    """Fetch external trading strategies & backtests via Google News public RSS search."""
    clean = " ".join((query or "quantitative trading strategy").strip().split())
    q_term = f"{clean} trading strategy backtest"
    url = (
        "https://news.google.com/rss/search?q="
        + urllib.parse.quote(q_term)
        + "&hl=en-US&gl=US&ceid=US:en"
    )
    papers: list[dict[str, Any]] = []
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 " + USER_AGENT})
        with urllib.request.urlopen(req, timeout=8) as resp:
            root = ET.fromstring(resp.read())
        for item in root.findall("./channel/item"):
            title = _clean_text(item.findtext("title", ""), max_len=220)
            link = (item.findtext("link", "") or "").strip()
            if not title or not link:
                continue
            src_el = item.find("source")
            pub_name = (src_el.text.strip() if src_el is not None and src_el.text else "Google Web")
            pub_date = (item.findtext("pubDate", "") or "").strip()
            year = _extract_rss_year(pub_date)
            desc = _clean_text(item.findtext("description", ""), max_len=340)
            branch_id = _infer_branch(title, desc)
            papers.append(
                {
                    "paper_id": f"goog:{abs(hash(link)) % 10**12}",
                    "title": title,
                    "authors": [pub_name],
                    "year": year,
                    "source": "Google Search",
                    "oa_url": link,
                    "pdf_url": link,
                    "abstract": desc or f"บทความกลยุทธ์จาก {pub_name} ผ่าน Google Search RSS",
                    "citations": None,
                    "branch_id": branch_id,
                    "branch_name_th": BRANCH_MAP.get(branch_id, {}).get("name_th", ""),
                }
            )
            if len(papers) >= max_results:
                break
    except Exception:
        return []
    return papers[:max_results]


def fetch_quant_blogs(query: str, max_results: int = 8) -> list[dict[str, Any]]:
    """Fetch strategy articles from Quantpedia, Alpha Architect, Allocate Smartly & Robot Wealth RSS."""
    clean = " ".join((query or "").strip().split())
    collected: list[tuple[int, str, dict[str, Any]]] = []

    def _pull_blog(label: str, url: str) -> list[tuple[int, str, dict[str, Any]]]:
        out: list[tuple[int, str, dict[str, Any]]] = []
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 " + USER_AGENT})
            with urllib.request.urlopen(req, timeout=7) as resp:
                root = ET.fromstring(resp.read())
            for item in root.findall("./channel/item")[:10]:
                title = _clean_text(item.findtext("title", ""), max_len=220)
                link = (item.findtext("link", "") or "").strip()
                if not title or not link:
                    continue
                pub_date = (item.findtext("pubDate", "") or "").strip()
                year = _extract_rss_year(pub_date)
                desc = _clean_text(item.findtext("description", ""), max_len=360)
                sc = _score_text_tokens(f"{title} {desc}", clean)
                branch_id = _infer_branch(title, desc)
                out.append(
                    (
                        sc,
                        str(year or 0),
                        {
                            "paper_id": f"blog:{label.lower().replace(' ', '')}:{abs(hash(link)) % 10**10}",
                            "title": title,
                            "authors": [label],
                            "year": year,
                            "source": "Quant Blogs",
                            "oa_url": link,
                            "pdf_url": link,
                            "abstract": desc or f"บทความวิจัยกลยุทธ์จาก {label}",
                            "citations": None,
                            "branch_id": branch_id,
                            "branch_name_th": BRANCH_MAP.get(branch_id, {}).get("name_th", ""),
                        },
                    )
                )
        except Exception:
            return []
        return out

    with ThreadPoolExecutor(max_workers=4) as pool:
        futs = [pool.submit(_pull_blog, lbl, u) for lbl, u in QUANT_BLOG_FEEDS]
        for fut in futs:
            try:
                collected.extend(fut.result(timeout=9))
            except Exception:
                pass

    if not collected:
        return []
    collected.sort(key=lambda r: (r[0], r[1]), reverse=True)
    return [row[2] for row in collected[:max_results]]


def fetch_github_strategies(query: str, max_results: int = 6) -> list[dict[str, Any]]:
    """Fetch top-starred open-source trading strategy & backtest repositories from GitHub API."""
    clean = " ".join((query or "momentum").strip().split())
    q_term = f"{clean} trading strategy backtest"
    url = (
        "https://api.github.com/search/repositories?q="
        + urllib.parse.quote(q_term)
        + f"&sort=stars&order=desc&per_page={max_results}"
    )
    papers: list[dict[str, Any]] = []
    try:
        req = urllib.request.Request(
            url,
            headers={"User-Agent": USER_AGENT, "Accept": "application/vnd.github+json"},
        )
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read())
        for repo in data.get("items", []):
            full_name = str(repo.get("full_name") or "").strip()
            html_url = str(repo.get("html_url") or "").strip()
            if not full_name or not html_url:
                continue
            desc = _clean_text(repo.get("description") or "", max_len=340)
            lang = repo.get("language") or "Code"
            pushed = str(repo.get("pushed_at") or "")[:4]
            year = int(pushed) if pushed.isdigit() else None
            owner = (repo.get("owner") or {}).get("login") or full_name.split("/")[0]
            branch_id = _infer_branch(full_name, desc)
            papers.append(
                {
                    "paper_id": f"gh:{repo.get('id', abs(hash(full_name)) % 10**10)}",
                    "title": f"{full_name} [{lang}]",
                    "authors": [owner],
                    "year": year,
                    "source": "GitHub Quant",
                    "oa_url": html_url,
                    "pdf_url": html_url,
                    "abstract": desc or f"Open-source algorithmic trading repository ({lang})",
                    "citations": int(repo.get("stargazers_count") or 0),
                    "branch_id": branch_id,
                    "branch_name_th": BRANCH_MAP.get(branch_id, {}).get("name_th", ""),
                }
            )
    except Exception:
        return []
    return papers[:max_results]


def fetch_hackernews_strategies(query: str, max_results: int = 6) -> list[dict[str, Any]]:
    """Fetch high-signal quantitative trading stories from Hacker News Algolia API."""
    clean = " ".join((query or "momentum").strip().split())
    q_term = f"{clean} trading strategy"
    url = (
        "https://hn.algolia.com/api/v1/search?query="
        + urllib.parse.quote(q_term)
        + f"&tags=story&hitsPerPage={max_results}"
    )
    papers: list[dict[str, Any]] = []
    try:
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read())
        for hit in data.get("hits", []):
            title = _clean_text(hit.get("title") or "", max_len=220)
            oid = str(hit.get("objectID") or "").strip()
            if not title or not oid:
                continue
            link = (hit.get("url") or f"https://news.ycombinator.com/item?id={oid}").strip()
            created = str(hit.get("created_at") or "")[:4]
            year = int(created) if created.isdigit() else None
            author = str(hit.get("author") or "HN")
            pts = int(hit.get("points") or 0)
            cmts = int(hit.get("num_comments") or 0)
            branch_id = _infer_branch(title, "")
            papers.append(
                {
                    "paper_id": f"hn:{oid}",
                    "title": title,
                    "authors": [author],
                    "year": year,
                    "source": "HackerNews",
                    "oa_url": link,
                    "pdf_url": f"https://news.ycombinator.com/item?id={oid}",
                    "abstract": f"โพสต์ชุมชน Hacker News ({pts} points, {cmts} comments) — กดอ่านต้นฉบับเพื่อดูแนวคิดและผลทดสอบ",
                    "citations": pts,
                    "branch_id": branch_id,
                    "branch_name_th": BRANCH_MAP.get(branch_id, {}).get("name_th", ""),
                }
            )
    except Exception:
        return []
    return papers[:max_results]


FETCHER_MAP = {
    "arxiv": fetch_arxiv_papers,
    "openalex": fetch_openalex_papers,
    "doaj": fetch_doaj_papers,
    "zenodo": fetch_zenodo_papers,
    "crossref": fetch_crossref_papers,
    "youtube": fetch_youtube_strategies,
    "google": fetch_google_strategies,
    "quant_blogs": fetch_quant_blogs,
    "github": fetch_github_strategies,
    "hackernews": fetch_hackernews_strategies,
}

EXTERNAL_SOURCES = ["youtube", "google", "quant_blogs", "github", "hackernews"]


def search_open_access_papers(
    query: str, source: str = "all", limit: int = 15
) -> dict[str, Any]:
    """Aggregate live free strategies & open-access papers across up to 10 public sources."""
    src = source.lower().strip()
    if src == "all":
        selected = list(FETCHER_MAP.keys())
    elif src == "external":
        selected = list(EXTERNAL_SOURCES)
    elif src == "academic":
        selected = ["arxiv", "openalex", "doaj", "zenodo", "crossref"]
    elif src == "both":
        selected = ["arxiv", "openalex"]
    elif src in FETCHER_MAP:
        selected = [src]
    else:
        selected = list(FETCHER_MAP.keys())

    per_src = max(3, math_ceil_div(limit, len(selected)) + 1)
    results_by_src: dict[str, list[dict[str, Any]]] = {}

    with ThreadPoolExecutor(max_workers=min(len(selected), 10)) as pool:
        futs = {s: pool.submit(FETCHER_MAP[s], query, per_src) for s in selected}
        for s, fut in futs.items():
            try:
                results_by_src[s] = fut.result(timeout=12)
            except Exception:
                results_by_src[s] = []

    combined: list[dict[str, Any]] = []
    seen_titles: set[str] = set()
    # Interleave across sources for diverse results
    max_len = max((len(v) for v in results_by_src.values()), default=0)
    for idx in range(max_len):
        for s in selected:
            lst = results_by_src.get(s, [])
            if idx < len(lst):
                item = lst[idx]
                norm_title = " ".join(item["title"].lower().split())
                if norm_title not in seen_titles:
                    seen_titles.add(norm_title)
                    combined.append(item)

    by_source_counts = {s: len(results_by_src.get(s, [])) for s in selected}
    return {
        "query": query,
        "source": src,
        "count": min(len(combined), limit),
        "by_source": by_source_counts,
        "papers": combined[:limit],
    }


def math_ceil_div(a: int, b: int) -> int:
    return (a + b - 1) // max(b, 1)


def harvest_continuous_batch(
    enabled_sources: Optional[list[str]] = None,
    topics: Optional[list[str]] = None,
    per_topic_limit: int = 8,
) -> dict[str, Any]:
    """Sweep multiple quant topics across enabled OA sources and persist into discovered_papers."""
    sources = [s for s in (enabled_sources or list(FETCHER_MAP.keys())) if s in FETCHER_MAP]
    if not sources:
        sources = list(FETCHER_MAP.keys())
    topic_list = topics or CONTINUOUS_TOPICS

    all_collected: list[dict[str, Any]] = []
    source_counts: dict[str, int] = {s: 0 for s in sources}

    with ThreadPoolExecutor(max_workers=4) as pool:
        futs = []
        for topic in topic_list:
            for s in sources:
                futs.append((topic, s, pool.submit(FETCHER_MAP[s], topic, max(2, per_topic_limit // 2))))
        for topic, s, fut in futs:
            try:
                rows = fut.result(timeout=12)
                source_counts[s] += len(rows)
                for p in rows:
                    p["topic"] = topic
                    all_collected.append(p)
            except Exception:
                pass

    # Deduplicate before DB upsert
    deduped: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for p in all_collected:
        if p["paper_id"] not in seen_ids:
            seen_ids.add(p["paper_id"])
            deduped.append(p)

    added, total = db.upsert_discovered_papers(deduped)
    return {
        "fetched": len(deduped),
        "added": added,
        "total": total,
        "by_source": source_counts,
    }
