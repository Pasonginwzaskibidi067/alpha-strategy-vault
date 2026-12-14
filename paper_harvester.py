"""Multi-Source Open-Access Research Harvester (arXiv, OpenAlex, DOAJ, Zenodo, Crossref)."""

from concurrent.futures import ThreadPoolExecutor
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
USER_AGENT = "AlphaVaultQuantLab/1.2 (mailto:research@alphavault.local)"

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


FETCHER_MAP = {
    "arxiv": fetch_arxiv_papers,
    "openalex": fetch_openalex_papers,
    "doaj": fetch_doaj_papers,
    "zenodo": fetch_zenodo_papers,
    "crossref": fetch_crossref_papers,
}


def search_open_access_papers(
    query: str, source: str = "all", limit: int = 15
) -> dict[str, Any]:
    """Aggregate live free open-access papers across up to 5 public repositories in parallel."""
    src = source.lower().strip()
    if src == "all":
        selected = ["arxiv", "openalex", "doaj", "zenodo", "crossref"]
    elif src == "both":
        selected = ["arxiv", "openalex"]
    elif src in FETCHER_MAP:
        selected = [src]
    else:
        selected = ["arxiv", "openalex", "doaj", "zenodo", "crossref"]

    per_src = max(3, math_ceil_div(limit, len(selected)) + 1)
    results_by_src: dict[str, list[dict[str, Any]]] = {}

    with ThreadPoolExecutor(max_workers=len(selected)) as pool:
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
