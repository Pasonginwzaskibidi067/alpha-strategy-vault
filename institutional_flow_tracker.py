"""System 15: Institutional & Government Flow Tracker.

Tracks exact named institutions, sovereign wealth funds, central banks, and foreign
governments buying/selling individual stocks/ETFs, government bonds, commodities,
and crypto — with exact dollar flow estimates and % change vs prior holdings.

100% Free Official Regulatory APIs (Zero API Key):
1. SEC EDGAR Form 13F-HR (10 named institutions & governments, QoQ share delta + CUSIP guard)
2. US Treasury TIC Major Foreign Holders (slt_table5.txt — sovereign US bond flows)
3. NY Fed SOMA Holdings Summary (Fed bond-class QE/QT flows)
4. CFTC Disaggregated Futures (Managed Money vs Swap Dealers vs Producers on 7 commodities)
5. US Treasury Deep Storage Gold Reserves (gold_reserve)
6. CoinGecko Public Corporate BTC & ETH Treasuries
"""

from __future__ import annotations

from datetime import datetime, timezone
import json
import re
import time
from typing import Any, Optional
import urllib.request
import xml.etree.ElementTree as ET

import cockpit_pure
from config import DATA_DIR
from metrics import sanitize_json

WHALE_FLOWS_CACHE_PATH = DATA_DIR / "whale_flows_cache.json"
SEC_UA = "AlphaVaultQuantLab/2.0 (research@alphavault.local)"

TRACKED_ENTITIES: list[tuple[str, str, str, str, str]] = [
    ("berkshire", "Berkshire Hathaway (Warren Buffett)", "Conglomerate / Value", "US", "0001067983"),
    ("snb", "Swiss National Bank (ธนาคารกลางสวิส)", "Central Bank / Gov", "CH", "0001582202"),
    ("temasek", "Temasek Holdings (รัฐบาลสิงคโปร์ SWF)", "Sovereign Wealth Fund", "SG", "0001021944"),
    ("wisconsin", "State of Wisconsin (รัฐวิสคอนซิน)", "US State Gov Pension", "US", "0000854157"),
    ("pif", "PIF (รัฐบาลซาอุฯ SWF)", "Sovereign Wealth Fund", "SA", "0001767640"),
    ("bridgewater", "Bridgewater Associates (Ray Dalio)", "Macro Hedge Fund", "US", "0001350694"),
    ("renaissance", "Renaissance Technologies (Jim Simons)", "Quant Hedge Fund", "US", "0001037389"),
    ("duquesne", "Duquesne Family Office (Druckenmiller)", "Macro Legend", "US", "0001536411"),
    ("appaloosa", "Appaloosa LP (David Tepper)", "Hedge Fund", "US", "0001656456"),
    ("ark", "ARK Invest (Cathie Wood)", "Thematic ETF Manager", "US", "0001697748"),
]

_KNOWN_TICKERS: dict[str, str] = {
    "67066G104": "NVDA", "037833100": "AAPL", "594918104": "MSFT", "023135106": "AMZN",
    "02079K305": "GOOGL", "02079K107": "GOOG", "30303M102": "META", "88160R101": "TSLA",
    "007903107": "AMD", "458140100": "INTC", "11135F101": "AVGO", "874039100": "TSM",
    "78462F103": "SPY", "46090E103": "QQQ", "78463V107": "GLD", "464285204": "IAU",
    "46428Q109": "SLV", "464287432": "TLT", "91232N207": "USO", "674599105": "OXY",
    "166764100": "CVX", "30231G102": "XOM", "060505104": "BAC", "025816109": "AXP",
    "191216100": "KO", "46438F101": "IBIT", "315948109": "FBTC", "09174C104": "BITB",
    "040919102": "ARKB", "46438R105": "ETHA", "594972408": "MSTR", "19260Q107": "COIN",
    "770700102": "HOOD", "526057104": "LEN", "651639106": "NEM", "35671D857": "FCX",
    "037833100": "AAPL", "00206R102": "T", "92826C839": "V", "57636Q104": "MA",
    "64110L106": "NFLX", "79466L302": "CRM", "68389X105": "ORCL", "038336103": "APTV",
    "037833": "AAPL", "464287200": "IVV", "922908363": "VOO",
}

_CRYPTO_CUSIPS = {"46438F101", "315948109", "09174C104", "040919102", "46438R105", "594972408", "19260Q107", "770700102", "389637109"}
_CRYPTO_KW = ("BITCOIN", "ETHEREUM", "COINBASE", "STRATEGY INC", "MICROSTRATEGY", "GRAYSCALE", "MARA HOLDINGS", "RIOT PLATFORMS", "CLEANSPARK", "ROBINHOOD")
_COMM_CUSIPS = {"78463V107", "464285204", "46428Q109", "91232N207", "674599105", "166764100", "30231G102", "651639106", "35671D857"}
_COMM_KW = ("GOLD TR", "SILVER TR", "EXXON", "CHEVRON", "OCCIDENTAL PETE", "NEWMONT", "BARRICK", "FREEPORT-MCMORAN", "SPDR GOLD", "ISHARES GOLD", "ISHARES SILVER", "CRUDE", "CONOCOPHILLIPS")

_CORP_SUFFIX_RE = re.compile(r"\b(INC|CORP|CORPORATION|CO|LTD|LLC|PLC|HOLDINGS?|GROUP|COMPANY|CLASS|CL|ORD|SHS|NEW|THE|TRUST|TR|FUND|ETF|COM|ADR|NV|SA|AG)\b")


def _sec_fetch(url: str, timeout: float = 20.0) -> str:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": SEC_UA, "Accept-Encoding": "identity"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="replace")


def _clean_alpha(name: str) -> str:
    s = re.sub(r"[^A-Z0-9 ]+", " ", (name or "").upper())
    s = _CORP_SUFFIX_RE.sub(" ", s)
    return re.sub(r"\s+", "", s)


def _display_name(raw_name: str, cusip: str) -> str:
    nm = re.sub(r"\s+", " ", (raw_name or "").strip())
    if len(nm) > 28:
        nm = nm[:27].rstrip() + "…"
    tk = _KNOWN_TICKERS.get(cusip)
    return f"{tk} · {nm}" if tk else nm


def _parse_13f_xml(cik_int: int, accession: str) -> dict[str, dict[str, Any]]:
    acc_nd = accession.replace("-", "")
    idx = json.loads(_sec_fetch(f"https://www.sec.gov/Archives/edgar/data/{cik_int}/{acc_nd}/index.json", timeout=16.0))
    items = (idx.get("directory") or {}).get("item") or []
    xmls = [
        x for x in items
        if str(x.get("name") or "").lower().endswith(".xml")
        and "primary_doc" not in str(x.get("name") or "").lower()
        and "xsl" not in str(x.get("name") or "").lower()
    ]
    if not xmls:
        return {}
    xmls.sort(key=lambda x: int(x.get("size") or 0), reverse=True)
    fname = xmls[0]["name"]
    raw = _sec_fetch(f"https://www.sec.gov/Archives/edgar/data/{cik_int}/{acc_nd}/{fname}", timeout=30.0)
    root = ET.fromstring(raw)

    holdings: dict[str, dict[str, Any]] = {}
    for elem in root.iter():
        if not elem.tag.endswith("infoTable"):
            continue
        name = cusip = putcall = sh_type = ""
        val = sh = 0.0
        for ch in elem:
            t = ch.tag.split("}")[-1]
            if t == "nameOfIssuer":
                name = (ch.text or "").strip()
            elif t == "cusip":
                cusip = (ch.text or "").strip().upper()
            elif t == "value":
                try:
                    val = float((ch.text or "0").replace(",", ""))
                except ValueError:
                    val = 0.0
            elif t == "putCall":
                putcall = (ch.text or "").strip().upper()
            elif t == "shrsOrPrnAmt":
                for sub in ch:
                    st = sub.tag.split("}")[-1]
                    if st == "sshPrnamt":
                        try:
                            sh = float((sub.text or "0").replace(",", ""))
                        except ValueError:
                            sh = 0.0
                    elif st == "sshPrnamtType":
                        sh_type = (sub.text or "").strip().upper()
        # Exclude options & principal debt (convertible bonds) so only direct equity/ETF shares count
        if putcall or sh_type == "PRN" or not cusip or sh <= 0.0:
            continue
        if cusip not in holdings:
            holdings[cusip] = {"name": name, "cusip": cusip, "value": 0.0, "shares": 0.0}
        holdings[cusip]["value"] += val
        holdings[cusip]["shares"] += sh

    # Auto-detect filers still reporting 13F <value> in $thousands (median px/sh < $0.50)
    if holdings:
        pxs = sorted(h["value"] / h["shares"] for h in holdings.values() if h["shares"] > 0 and h["value"] > 0)
        if pxs and pxs[len(pxs) // 2] < 0.50:
            for h in holdings.values():
                h["value"] *= 1000.0
    return holdings


def _diff_13f(
    cur: dict[str, dict[str, Any]],
    prv: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    """Compute QoQ holding diffs with CUSIP re-domiciliation / corporate-action guard."""
    only_cur = set(cur.keys()) - set(prv.keys())
    only_prv = set(prv.keys()) - set(cur.keys())

    # Map matched CUSIP pairs (same root issuer prefix >=5 chars & share count within 8%)
    remapped_prv: dict[str, dict[str, Any]] = {}
    used_prv: set[str] = set()
    used_cur: set[str] = set()
    for c_cus in list(only_cur):
        cn = _clean_alpha(cur[c_cus]["name"])
        if len(cn) < 5:
            continue
        c_sh = cur[c_cus]["shares"]
        best_p = None
        for p_cus in list(only_prv - used_prv):
            pn = _clean_alpha(prv[p_cus]["name"])
            if len(pn) < 5:
                continue
            pref_match = (cn[:5] == pn[:5]) or (cn in pn) or (pn in cn)
            if not pref_match:
                continue
            p_sh = prv[p_cus]["shares"]
            if p_sh > 0 and abs(c_sh - p_sh) / p_sh <= 0.08:
                best_p = p_cus
                break
        if best_p:
            remapped_prv[c_cus] = prv[best_p]
            used_prv.add(best_p)
            used_cur.add(c_cus)

    all_cusips = (set(cur.keys()) | (set(prv.keys()) - used_prv))
    diffs: list[dict[str, Any]] = []
    for cus in all_cusips:
        c_rec = cur.get(cus)
        p_rec = prv.get(cus) if cus in prv else remapped_prv.get(cus)
        c_sh = c_rec["shares"] if c_rec else 0.0
        p_sh = p_rec["shares"] if p_rec else 0.0
        c_val = c_rec["value"] if c_rec else 0.0
        p_val = p_rec["value"] if p_rec else 0.0
        raw_nm = (c_rec or p_rec)["name"]
        d_sh = c_sh - p_sh
        unit_px = (c_val / c_sh) if c_sh > 0 else ((p_val / p_sh) if p_sh > 0 else 0.0)
        est_flow = d_sh * unit_px

        if p_sh <= 0.0 and c_sh > 0.0:
            pct_chg: Optional[float] = None
            act = "NEW_BUY"
        elif c_sh <= 0.0 and p_sh > 0.0:
            pct_chg = -100.0
            act = "SOLD_OUT"
        else:
            pct_chg = round((d_sh / max(p_sh, 1.0)) * 100.0, 1)
            if abs(pct_chg) < 0.5:
                act = "UNCHANGED"
            elif pct_chg > 0:
                act = "ADD"
            else:
                act = "TRIM"

        diffs.append({
            "cusip": cus,
            "raw_name": raw_nm,
            "issuer": _display_name(raw_nm, cus),
            "ticker": _KNOWN_TICKERS.get(cus, ""),
            "val_m": round(c_val / 1e6, 2),
            "prev_val_m": round(p_val / 1e6, 2),
            "shares": int(round(c_sh)),
            "d_shares": int(round(d_sh)),
            "flow_m": round(est_flow / 1e6, 2),
            "pct_chg": pct_chg,
            "action": act,
            "reconciled_cusip": cus in used_cur,
        })
    return diffs


def build_whale_flows_snapshot() -> dict[str, Any]:
    """Build complete System 15 Institutional & Government Flow Tracker snapshot."""
    ts_now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    entities_out: list[dict[str, Any]] = []
    agg_by_key: dict[str, dict[str, Any]] = {}
    crypto_13f: list[dict[str, Any]] = []
    comm_13f: list[dict[str, Any]] = []
    total_aum_b = 0.0

    for eid, disp_name, e_type, country, cik_str in TRACKED_ENTITIES:
        try:
            cik_int = int(cik_str)
            sub = json.loads(_sec_fetch(f"https://data.sec.gov/submissions/CIK{cik_str}.json", timeout=16.0))
            rec = (sub.get("filings") or {}).get("recent") or {}
            forms = rec.get("form") or []
            f13 = [
                (rec["filingDate"][i], rec["reportDate"][i], rec["accessionNumber"][i])
                for i in range(len(forms))
                if forms[i] == "13F-HR"
            ]
            if len(f13) < 2:
                continue
            cur_fdt, cur_rdt, cur_acc = f13[0]
            prv_fdt, prv_rdt, prv_acc = f13[1]

            cur_h = _parse_13f_xml(cik_int, cur_acc)
            time.sleep(0.12)
            prv_h = _parse_13f_xml(cik_int, prv_acc)
            time.sleep(0.12)

            if not cur_h:
                continue
            diffs = _diff_13f(cur_h, prv_h)
            aum_b = sum(x["val_m"] for x in diffs) / 1000.0
            total_aum_b += aum_b
            buys = sorted([x for x in diffs if x["flow_m"] > 0.5 and x["action"] in ("NEW_BUY", "ADD")], key=lambda x: -x["flow_m"])
            sells = sorted([x for x in diffs if x["flow_m"] < -0.5 and x["action"] in ("TRIM", "SOLD_OUT")], key=lambda x: x["flow_m"])

            short_entity = disp_name.split(" (")[0]
            entities_out.append({
                "id": eid,
                "name": disp_name,
                "short_name": short_entity,
                "entity_type": e_type,
                "country": country,
                "cik": cik_str,
                "report_date": cur_rdt,
                "prev_report_date": prv_rdt,
                "filing_date": cur_fdt,
                "aum_b": round(aum_b, 2),
                "n_positions": sum(1 for x in diffs if x["val_m"] > 0.01),
                "n_buys": len(buys),
                "n_sells": len(sells),
                "top_buys": [
                    {
                        "issuer": x["issuer"],
                        "cusip": x["cusip"],
                        "val_m": x["val_m"],
                        "flow_m": x["flow_m"],
                        "pct_chg": x["pct_chg"],
                        "action": x["action"],
                    }
                    for x in buys[:12]
                ],
                "top_sells": [
                    {
                        "issuer": x["issuer"],
                        "cusip": x["cusip"],
                        "val_m": x["val_m"],
                        "flow_m": x["flow_m"],
                        "pct_chg": x["pct_chg"],
                        "action": x["action"],
                    }
                    for x in sells[:12]
                ],
            })

            # Cross-entity aggregation
            for x in diffs:
                if x["val_m"] < 0.5 and abs(x["flow_m"]) < 0.5:
                    continue
                nm_up = x["raw_name"].upper()
                is_crypto = (x["cusip"] in _CRYPTO_CUSIPS) or any(kw in nm_up for kw in _CRYPTO_KW)
                is_comm = (x["cusip"] in _COMM_CUSIPS) or any(kw in nm_up for kw in _COMM_KW)
                if is_crypto and (x["val_m"] >= 1.0 or abs(x["flow_m"]) >= 1.0):
                    crypto_13f.append({
                        "entity": short_entity,
                        "entity_type": e_type,
                        "issuer": x["issuer"],
                        "val_m": x["val_m"],
                        "flow_m": x["flow_m"],
                        "d_shares": x["d_shares"],
                        "pct_chg": x["pct_chg"],
                        "action": x["action"],
                        "report_date": cur_rdt,
                    })
                if is_comm and (x["val_m"] >= 5.0 or abs(x["flow_m"]) >= 5.0):
                    comm_13f.append({
                        "entity": short_entity,
                        "entity_type": e_type,
                        "issuer": x["issuer"],
                        "val_m": x["val_m"],
                        "flow_m": x["flow_m"],
                        "d_shares": x["d_shares"],
                        "pct_chg": x["pct_chg"],
                        "action": x["action"],
                        "report_date": cur_rdt,
                    })

                key = x["cusip"]
                rec_agg = agg_by_key.setdefault(
                    key,
                    {
                        "cusip": key,
                        "issuer": x["issuer"],
                        "ticker": x["ticker"],
                        "total_val_m": 0.0,
                        "net_flow_m": 0.0,
                        "buyers": [],
                        "sellers": [],
                        "holders": [],
                    },
                )
                rec_agg["total_val_m"] += x["val_m"]
                rec_agg["net_flow_m"] += x["flow_m"]
                h_entry = {
                    "entity": short_entity,
                    "type": e_type,
                    "val_m": round(x["val_m"], 1),
                    "flow_m": round(x["flow_m"], 1),
                    "pct_chg": x["pct_chg"],
                    "action": x["action"],
                }
                rec_agg["holders"].append(h_entry)
                if x["flow_m"] > 1.0 and x["action"] in ("NEW_BUY", "ADD"):
                    rec_agg["buyers"].append(h_entry)
                elif x["flow_m"] < -1.0 and x["action"] in ("TRIM", "SOLD_OUT"):
                    rec_agg["sellers"].append(h_entry)
        except Exception:
            continue

    # Build Consensus Buys & Sells
    agg_list = list(agg_by_key.values())
    for item in agg_list:
        item["total_val_m"] = round(item["total_val_m"], 1)
        item["net_flow_m"] = round(item["net_flow_m"], 1)
        item["n_holders"] = len(item["holders"])
        item["n_buyers"] = len(item["buyers"])
        item["n_sellers"] = len(item["sellers"])
        item["buyers"].sort(key=lambda h: -h["flow_m"])
        item["sellers"].sort(key=lambda h: h["flow_m"])
        item["holders"].sort(key=lambda h: -h["val_m"])

    cons_buys_raw = sorted(
        [a for a in agg_list if a["net_flow_m"] > 50.0 and a["n_buyers"] >= 1],
        key=lambda a: (-(a["n_buyers"] >= 2), -a["n_buyers"], -a["net_flow_m"]),
    )[:15]
    cons_sells_raw = sorted(
        [a for a in agg_list if a["net_flow_m"] < -50.0 and a["n_sellers"] >= 1],
        key=lambda a: (-(a["n_sellers"] >= 2), -a["n_sellers"], a["net_flow_m"]),
    )[:15]

    def _slim_cons(a: dict[str, Any], side: str) -> dict[str, Any]:
        who = a["buyers"][:5] if side == "buy" else a["sellers"][:5]
        return {
            "cusip": a["cusip"],
            "issuer": a["issuer"],
            "total_val_m": a["total_val_m"],
            "net_flow_m": a["net_flow_m"],
            "n_buyers": a["n_buyers"],
            "n_sellers": a["n_sellers"],
            "participants": who,
        }

    consensus_buys = [_slim_cons(a, "buy") for a in cons_buys_raw]
    consensus_sells = [_slim_cons(a, "sell") for a in cons_sells_raw]

    crypto_13f.sort(key=lambda x: -abs(x["flow_m"]))
    comm_13f.sort(key=lambda x: -abs(x["flow_m"]))

    # Compact search index (top 220 by total AUM + abs net flow)
    ranked_search = sorted(agg_list, key=lambda a: -(a["total_val_m"] + abs(a["net_flow_m"]) * 2.0))[:220]
    search_index = [
        {
            "issuer": a["issuer"],
            "cusip": a["cusip"],
            "total_val_m": a["total_val_m"],
            "net_flow_m": a["net_flow_m"],
            "n_holders": a["n_holders"],
            "holders": a["holders"][:8],
        }
        for a in ranked_search
    ]

    # Fetch fast live feeds (Bonds TIC + Fed SOMA, Commodities CFTC Disagg + US Gold, Crypto CoinGecko Treasuries)
    fast = cockpit_pure.fetch_whale_fast_feeds_pure(timeout=12.0)

    payload = sanitize_json({
        "generated_at": ts_now,
        "fast_updated_at": fast.get("updated_at"),
        "n_entities": len(entities_out),
        "total_13f_aum_b": round(total_aum_b, 1),
        "latest_13f_period": entities_out[0]["report_date"] if entities_out else "",
        "prev_13f_period": entities_out[0]["prev_report_date"] if entities_out else "",
        "entities": entities_out,
        "consensus_buys": consensus_buys,
        "consensus_sells": consensus_sells,
        "crypto_13f_moves": crypto_13f[:25],
        "commodity_13f_moves": comm_13f[:25],
        "search_index": search_index,
        "tic_bonds": fast["tic_bonds"],
        "fed_soma": fast["fed_soma"],
        "cftc_disagg": fast["cftc_disagg"],
        "us_gold": fast["us_gold"],
        "crypto_treasuries": fast["crypto_treasuries"],
    })

    try:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        tmp = WHALE_FLOWS_CACHE_PATH.with_suffix(".tmp")
        tmp.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        tmp.replace(WHALE_FLOWS_CACHE_PATH)
    except Exception:
        pass
    return payload


def load_cached_whale_flows() -> Optional[dict[str, Any]]:
    if not WHALE_FLOWS_CACHE_PATH.exists():
        return None
    try:
        data = json.loads(WHALE_FLOWS_CACHE_PATH.read_text(encoding="utf-8"))
        if isinstance(data, dict) and data.get("entities"):
            return data
    except Exception:
        return None
    return None
