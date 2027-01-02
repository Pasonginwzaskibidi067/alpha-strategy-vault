"""Pure-Stdlib Universal MT5 Strategy Tester Report Parser & Institutional Quant Analyzer.

Zero heavy dependencies (100% Python stdlib — safe for Vercel Serverless `api/index.py`).
Supports MetaTrader 5 exports in BOTH Thai and English UI:
  - `.xlsx` (OpenXML worksheets + sharedStrings + inlineStr + Excel serial dates)
  - `.htm` / `.html` / `.xls` (UTF-16 LE/BE BOM, UTF-8, CP874, Latin-1 HTML tables)
  - `.xml` (Excel 2003 SpreadsheetML)
  - `.csv` / `.tsv` (deals ledger OR closed-trades-per-row exports)

Computes 45+ institutional quant metrics, statistical/overfitting checks (PSR, DSR,
t-test, bootstrap p, runs test, Hill alpha, ACI conformal coverage), seeded Monte Carlo,
0x/1x/2x/3x cost stress ladder, and 10 chart series — strictly JSON-safe (`allow_nan=False`).
"""

from __future__ import annotations

import base64
from collections import defaultdict, deque
import csv
from datetime import datetime, timedelta
import hashlib
from html.parser import HTMLParser
import io
import json
import math
import random
import re
import statistics
from typing import Any
import xml.etree.ElementTree as ET
import zipfile


# ---------------------------------------------------------------------------
# Low-level finite JSON sanitization
# ---------------------------------------------------------------------------
def _finite(val: float, default: float = 0.0, ndigits: int = 4) -> float:
    try:
        x = float(val)
        if not math.isfinite(x):
            return default
        return round(x, ndigits)
    except Exception:
        return default


def _sanitize(obj: Any) -> Any:
    if obj is None or isinstance(obj, (bool, str, int)):
        return obj
    if isinstance(obj, float):
        return round(obj, 6) if math.isfinite(obj) else 0.0
    if isinstance(obj, dict):
        return {str(k): _sanitize(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_sanitize(v) for v in obj]
    return str(obj)


# ---------------------------------------------------------------------------
# Normal / statistical pure-stdlib helpers
# ---------------------------------------------------------------------------
def _norm_cdf(z: float) -> float:
    return 0.5 * math.erfc(-z / math.sqrt(2.0))


def _norm_ppf(p: float) -> float:
    """Acklam rational approximation of standard normal inverse CDF."""
    p = min(max(float(p), 1e-12), 1.0 - 1e-12)
    a = [-3.969683028665376e01, 2.209460984245205e02, -2.759285104469687e02, 1.383577518672690e02, -3.066479806614716e01, 2.506628277459239e00]
    b = [-5.447609879822406e01, 1.615858368580409e02, -1.556989798598866e02, 6.680131188771972e01, -1.328068155288572e01]
    c = [-7.784894002430293e-03, -3.223964580411365e-01, -2.400758277161838e00, -2.549732539343734e00, 4.374664141464968e00, 2.938163982698783e00]
    d = [7.784695709041462e-03, 3.224671290700398e-01, 2.445134137142996e00, 3.754408661907416e00]
    plow, phigh = 0.02425, 1.0 - 0.02425
    if p < plow:
        q = math.sqrt(-2.0 * math.log(p))
        return (((((c[0]*q + c[1])*q + c[2])*q + c[3])*q + c[4])*q + c[5]) / ((((d[0]*q + d[1])*q + d[2])*q + d[3])*q + 1.0)
    if p <= phigh:
        q = p - 0.5
        r = q * q
        return (((((a[0]*r + a[1])*r + a[2])*r + a[3])*r + a[4])*r + a[5])*q / (((((b[0]*r + b[1])*r + b[2])*r + b[3])*r + b[4])*r + 1.0)
    q = math.sqrt(-2.0 * math.log(1.0 - p))
    return -(((((c[0]*q + c[1])*q + c[2])*q + c[3])*q + c[4])*q + c[5]) / ((((d[0]*q + d[1])*q + d[2])*q + d[3])*q + 1.0)


def _quantile(sorted_vals: list[float], q: float) -> float:
    if not sorted_vals:
        return 0.0
    if len(sorted_vals) == 1:
        return sorted_vals[0]
    q = min(max(float(q), 0.0), 1.0)
    pos = q * (len(sorted_vals) - 1)
    lo = int(math.floor(pos))
    hi = min(lo + 1, len(sorted_vals) - 1)
    frac = pos - lo
    return sorted_vals[lo] * (1.0 - frac) + sorted_vals[hi] * frac


# ---------------------------------------------------------------------------
# Parsing helpers: numbers, dates, encodings
# ---------------------------------------------------------------------------
_EXCEL_EPOCH = datetime(1899, 12, 30)
_CURR_RE = re.compile(r"(USD|USC|EUR|GBP|JPY|THB|CHF|AUD|CAD|NZD|BTC|ETH|\$|€|£|฿)", re.I)


def _clean_num(raw: Any) -> float | None:
    if raw is None:
        return None
    if isinstance(raw, (int, float)):
        return float(raw) if math.isfinite(float(raw)) else None
    s = str(raw).strip()
    if not s or s in ("-", "--", "N/A", "n/a", "nan", "NaN"):
        return None
    # Strip currency, spaces, NBSP, thin spaces used by MT5 thousands separators
    s = s.replace("\xa0", "").replace("\u202f", "").replace("\u2009", "")
    s = _CURR_RE.sub("", s).strip()
    s = s.replace(" ", "")
    neg_paren = s.startswith("(") and s.endswith(")")
    if neg_paren:
        s = s[1:-1]
    # Comma decimal vs thousands handling
    if "," in s and "." in s:
        if s.rfind(",") > s.rfind("."):
            s = s.replace(".", "").replace(",", ".")
        else:
            s = s.replace(",", "")
    elif "," in s:
        parts = s.split(",")
        if len(parts) == 2 and len(parts[1]) in (1, 2):
            s = s.replace(",", ".")
        else:
            s = s.replace(",", "")
    # Keep only leading sign, digits, decimal point
    m = re.match(r"^[+-]?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?", s)
    if not m:
        return None
    try:
        v = float(m.group(0))
        if neg_paren:
            v = -abs(v)
        return v if math.isfinite(v) else None
    except Exception:
        return None


def _parse_dt(raw: Any) -> datetime | None:
    if raw is None:
        return None
    if isinstance(raw, datetime):
        return raw
    s = str(raw).strip().replace("\xa0", " ")
    if not s:
        return None
    # Excel serial date check
    if re.match(r"^\d{5}(?:\.\d+)?$", s):
        try:
            fv = float(s)
            if 25000.0 <= fv <= 75000.0:
                return _EXCEL_EPOCH + timedelta(days=fv)
        except Exception:
            pass
    for fmt in (
        "%Y.%m.%d %H:%M:%S",
        "%Y.%m.%d %H:%M",
        "%Y.%m.%d",
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%d %H:%M",
        "%Y-%m-%d",
        "%d.%m.%Y %H:%M:%S",
        "%d.%m.%Y %H:%M",
        "%d/%m/%Y %H:%M:%S",
        "%d/%m/%Y %H:%M",
        "%d/%m/%Y",
        "%m/%d/%Y %H:%M:%S",
        "%m/%d/%Y",
    ):
        try:
            return datetime.strptime(s[:19] if len(s) >= 19 and "T" in fmt else s, fmt)
        except Exception:
            continue
    # Try stripping trailing fractional seconds
    s2 = re.sub(r"\.\d+$", "", s)
    if s2 != s:
        return _parse_dt(s2)
    return None


def _decode_text(raw: bytes) -> str:
    if raw.startswith(b"\xff\xfe"):
        return raw.decode("utf-16-le", errors="replace").lstrip("\ufeff")
    if raw.startswith(b"\xfe\xff"):
        return raw.decode("utf-16-be", errors="replace").lstrip("\ufeff")
    if raw.startswith(b"\xef\xbb\xbf"):
        return raw.decode("utf-8-sig", errors="replace")
    # Heuristic for un-BOM'd UTF-16LE MT5 HTML exports
    if len(raw) >= 40 and raw[1:40:2].count(0) > 10:
        return raw.decode("utf-16-le", errors="replace")
    try:
        return raw.decode("utf-8")
    except Exception:
        try:
            return raw.decode("cp874", errors="replace")
        except Exception:
            return raw.decode("latin-1", errors="replace")


# ---------------------------------------------------------------------------
# Format parsers: XLSX, HTML/XLS, XML SpreadsheetML, CSV/TSV
# ---------------------------------------------------------------------------
def _col_ref_to_idx(ref: str) -> int:
    col = 0
    for ch in ref:
        if ch.isalpha():
            col = col * 26 + (ord(ch.upper()) - 64)
        else:
            break
    return max(col - 1, 0)


def _strip_ns(tag: str) -> str:
    return tag.split("}", 1)[1] if "}" in tag else tag


def _si_text(elem: ET.Element) -> str:
    parts: list[str] = []
    for child in elem:
        tag = _strip_ns(child.tag)
        if tag == "rPh":
            continue
        if tag == "t" and child.text:
            parts.append(child.text)
        else:
            parts.append(_si_text(child))
    return "".join(parts)


def _parse_xlsx_rows(raw: bytes) -> list[list[str]]:
    zf = zipfile.ZipFile(io.BytesIO(raw))
    names = zf.namelist()
    shared: list[str] = []
    ss_name = next((n for n in names if n.lstrip("/").lower() == "xl/sharedstrings.xml"), None)
    if ss_name is not None:
        ss_root = ET.fromstring(zf.read(ss_name))
        for si in ss_root:
            if _strip_ns(si.tag) != "si":
                continue
            shared.append(_si_text(si))

    sheet_names = sorted(n for n in names if re.match(r"^/?xl/worksheets/sheet\d+\.xml$", n, re.I))
    if not sheet_names:
        raise ValueError("ไม่พบ worksheet ภายในไฟล์ .xlsx")

    best_rows: list[list[str]] = []
    for sname in sheet_names:
        root = ET.fromstring(zf.read(sname))
        rows: list[list[str]] = []
        for elem in root.iter():
            if _strip_ns(elem.tag) != "row":
                continue
            row_map: dict[int, str] = {}
            next_idx = 0
            for c in elem:
                if _strip_ns(c.tag) != "c":
                    continue
                ref = c.attrib.get("r", "")
                idx = _col_ref_to_idx(ref) if ref else next_idx
                next_idx = idx + 1
                ctype = c.attrib.get("t", "")
                val_txt = ""
                if ctype == "inlineStr":
                    val_txt = _si_text(c)
                else:
                    v_el = next((ch for ch in c if _strip_ns(ch.tag) == "v"), None)
                    if v_el is not None and v_el.text is not None:
                        if ctype == "s":
                            try:
                                si_i = int(v_el.text)
                                val_txt = shared[si_i] if 0 <= si_i < len(shared) else v_el.text
                            except Exception:
                                val_txt = v_el.text
                        else:
                            val_txt = v_el.text
                row_map[idx] = val_txt.strip()
            if row_map:
                max_i = max(row_map.keys())
                rows.append([row_map.get(i, "") for i in range(min(max_i + 1, 40))])
        if len(rows) > len(best_rows):
            best_rows = rows
    return best_rows


class _TableHTMLParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.rows: list[list[str]] = []
        self._in_cell = False
        self._in_row = False
        self._cur_colspan = 1
        self._cur_row: list[str] = []
        self._cur_buf: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        if t == "tr":
            self._in_row = True
            self._cur_row = []
        elif t in ("td", "th") and self._in_row:
            self._in_cell = True
            self._cur_buf = []
            span = 1
            for k, v in attrs:
                if k and k.lower() == "colspan" and v:
                    try:
                        span = max(1, min(20, int(str(v).strip())))
                    except Exception:
                        span = 1
                    break
            self._cur_colspan = span
        elif t == "br" and self._in_cell:
            self._cur_buf.append(" ")

    def handle_data(self, data: str) -> None:
        if self._in_cell:
            self._cur_buf.append(data)

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t in ("td", "th") and self._in_cell:
            txt = " ".join("".join(self._cur_buf).replace("\xa0", " ").split())
            self._cur_row.append(txt)
            for _ in range(self._cur_colspan - 1):
                self._cur_row.append("")
            self._cur_colspan = 1
            self._in_cell = False
        elif t == "tr" and self._in_row:
            if any(c for c in self._cur_row):
                self.rows.append(self._cur_row)
            self._in_row = False


def _parse_html_rows(raw: bytes) -> list[list[str]]:
    text = _decode_text(raw)
    p = _TableHTMLParser()
    p.feed(text)
    return p.rows


def _parse_xml_spreadsheet_rows(raw: bytes) -> list[list[str]]:
    text = _decode_text(raw)
    root = ET.fromstring(text)
    rows: list[list[str]] = []
    for elem in root.iter():
        if _strip_ns(elem.tag) != "Row":
            continue
        r: list[str] = []
        for c in elem:
            if _strip_ns(c.tag) != "Cell":
                continue
            for ak, av in c.attrib.items():
                if _strip_ns(ak) == "Index" and av:
                    try:
                        idx = max(1, min(40, int(str(av).strip())))
                        while len(r) < idx - 1:
                            r.append("")
                    except Exception:
                        pass
                    break
            d_el = next((ch for ch in c if _strip_ns(ch.tag) == "Data"), None)
            r.append((d_el.text or "").strip() if d_el is not None else "")
        if any(r):
            rows.append(r)
    return rows


def _parse_csv_rows(raw: bytes) -> list[list[str]]:
    text = _decode_text(raw)
    sample = text[:4096]
    delim = "\t" if sample.count("\t") >= max(sample.count(","), sample.count(";")) else (";" if sample.count(";") > sample.count(",") else ",")
    reader = csv.reader(io.StringIO(text), delimiter=delim)
    return [[c.strip() for c in row] for row in reader if any(c.strip() for c in row)]


def _parse_any_rows(raw: bytes, filename: str) -> tuple[list[list[str]], str]:
    fn = (filename or "").lower()
    if raw[:4] == b"PK\x03\x04" or fn.endswith(".xlsx"):
        try:
            return _parse_xlsx_rows(raw), "xlsx"
        except Exception as exc:
            if fn.endswith(".xlsx"):
                raise ValueError(f"อ่านไฟล์ .xlsx ไม่สำเร็จ: {exc}")
    head = raw[:512].lower()
    head_txt = _decode_text(raw[:1024]).lower()
    if "<html" in head_txt or "<table" in head_txt or "<tr" in head_txt or fn.endswith((".htm", ".html")):
        rows = _parse_html_rows(raw)
        if rows:
            return rows, "html"
    if "workbook" in head_txt and "worksheet" in head_txt and fn.endswith((".xml", ".xls")):
        rows = _parse_xml_spreadsheet_rows(raw)
        if rows:
            return rows, "xml"
    if fn.endswith(".xls"):
        # Many MT5 .xls files are HTML tables; try HTML then XML then CSV
        if b"<" in head:
            try:
                rows = _parse_html_rows(raw)
                if rows:
                    return rows, "xls-html"
            except Exception:
                pass
            try:
                rows = _parse_xml_spreadsheet_rows(raw)
                if rows:
                    return rows, "xls-xml"
            except Exception:
                pass
        rows = _parse_csv_rows(raw)
        if rows:
            return rows, "xls-csv"
        raise ValueError("ไม่รองรับไฟล์ .xls แบบ binary เก่า (BIFF8) — กรุณา Export จาก MT5 เป็น .xlsx หรือ .htm หรือ Save As .xlsx ใน Excel")
    rows = _parse_csv_rows(raw)
    if rows:
        return rows, "csv"
    raise ValueError("ไม่สามารถแยกตารางข้อมูลจากไฟล์นี้ได้ (รองรับ MT5 .xlsx, .htm, .html, .xml, .csv)")


# ---------------------------------------------------------------------------
# Thai + English MT5 Metadata & Deals / Closed-Trades Extractor
# ---------------------------------------------------------------------------
def _extract_dd_pair(text: str) -> tuple[float | None, float | None]:
    # e.g. "1 234.56 (12.34%)" or "12.34% (1 234.56)"
    m = re.search(r"([\d\s\xa0.,]+)\s*\(\s*([\d.,]+)\s*%\s*\)", text)
    if m:
        return _clean_num(m.group(1)), _clean_num(m.group(2))
    m2 = re.search(r"([\d.,]+)\s*%", text)
    if m2:
        return None, _clean_num(m2.group(1))
    return _clean_num(text), None


_HEADER_SYM_NOISE = {
    "TYPE", "VOLUME", "ORDER", "DEAL", "DIRECTION", "PRICE", "PROFIT", "BALANCE",
    "SWAP", "COMMISSION", "TIME", "STATE", "COMMENT",
    "ประเภท", "ปริมาณ", "คำสั่ง", "ดีล", "ทิศทาง", "ราคา", "กำไร", "ยอดคงเหลือ",
}
_CRYPTO_SYM_TOKENS = ("BTC", "ETH", "SOL", "XRP", "BNB", "LTC", "DOGE", "ADA", "AVAX", "DOT")


def _clean_symbol_token(raw: Any) -> str:
    s = str(raw or "").strip()
    if "(" in s:
        s = s.split("(", 1)[0].strip()
    tok = re.sub(r"\s+", " ", s).strip().upper()
    if not tok or len(tok) > 32 or tok in _HEADER_SYM_NOISE or "=" in tok:
        return ""
    return tok


def _is_crypto_symbol(sym: str) -> bool:
    su = str(sym or "").upper()
    return any(t in su for t in _CRYPTO_SYM_TOKENS)


def _extract_metadata(rows: list[list[str]]) -> dict[str, Any]:
    meta: dict[str, Any] = {
        "expert": "",
        "symbol": "",
        "chart_symbol": "",
        "symbols_found": [],
        "period": "",
        "currency": "USD",
        "initial_deposit": None,
        "mt5_equity_dd_abs": None,
        "mt5_equity_dd_pct": None,
        "mt5_balance_dd_abs": None,
        "mt5_balance_dd_pct": None,
        "mt5_reported_net_profit": None,
        "mt5_reported_sharpe": None,
    }
    for row in rows[:220]:
        joined = " ".join(c.lower() for c in row if c).strip().rstrip(":")
        if joined in ("orders", "deals", "positions", "transactions", "คำสั่ง", "ดีล", "ข้อตกลง", "ประวัติดีล", "โพซิชั่น"):
            break
        matched_fields: set[str] = set()
        for cell in row:
            cl = cell.lower().strip().rstrip(":")
            if not cl:
                continue
            for field, aliases in _COL_ALIASES.items():
                if field not in matched_fields and cl in aliases:
                    matched_fields.add(field)
                    break
        if len(matched_fields) >= 3 and ("time" in matched_fields or "profit" in matched_fields):
            break
        non_empty = [c.strip() for c in row if c and c.strip()]
        if len(non_empty) < 2:
            continue
        for i in range(len(non_empty) - 1):
            k = non_empty[i].lower().rstrip(":").strip()
            v = non_empty[i + 1].strip()
            if not v:
                continue
            if k in ("expert", "ea", "เอ็กซ์เปิร์ท", "บอท"):
                if not meta["expert"]:
                    meta["expert"] = v[:80]
            elif k in ("symbol", "สัญลักษณ์"):
                tok = _clean_symbol_token(v)
                if not meta["symbol"] and tok:
                    meta["symbol"] = tok
                    meta["chart_symbol"] = tok
            elif k in ("period", "ช่วงเวลา", "timeframe"):
                if not meta["period"] and len(v) <= 40:
                    meta["period"] = v
            elif k in ("currency", "สกุลเงิน"):
                meta["currency"] = v.upper()[:8]
            elif k in ("initial deposit", "เงินฝากเริ่มต้น", "เงินฝาก", "deposit"):
                nv = _clean_num(v)
                if nv and nv > 0 and meta["initial_deposit"] is None:
                    meta["initial_deposit"] = nv
                if "usc" in v.lower():
                    meta["currency"] = "USC"
            elif "equity drawdown maximal" in k or "drawdown สูงสุดของอิควิตี้" in k:
                a, p = _extract_dd_pair(v)
                if a is not None:
                    meta["mt5_equity_dd_abs"] = a
                if p is not None:
                    meta["mt5_equity_dd_pct"] = p
            elif "balance drawdown maximal" in k or "drawdown สูงสุดของยอดคงเหลือ" in k:
                a, p = _extract_dd_pair(v)
                if a is not None:
                    meta["mt5_balance_dd_abs"] = a
                if p is not None:
                    meta["mt5_balance_dd_pct"] = p
            elif k in ("total net profit", "กำไรสุทธิรวม"):
                nv = _clean_num(v)
                if nv is not None and meta["mt5_reported_net_profit"] is None:
                    meta["mt5_reported_net_profit"] = nv
            elif k in ("sharpe ratio", "อัตราส่วนชาร์ป"):
                nv = _clean_num(v)
                if nv is not None and meta["mt5_reported_sharpe"] is None:
                    meta["mt5_reported_sharpe"] = nv
    return meta


_COL_ALIASES: dict[str, tuple[str, ...]] = {
    "time": ("time", "open time", "close time", "date", "timestamp", "เวลา", "เวลาเปิด", "เวลาปิด", "วันที่"),
    "close_time": ("close time", "exit time", "เวลาปิด"),
    "deal": ("deal", "ticket", "order", "ดีล", "ตั๋ว", "คำสั่ง"),
    "symbol": ("symbol", "pair", "instrument", "asset", "ticker", "สัญลักษณ์", "คู่เงิน", "สินทรัพย์"),
    "type": ("type", "side", "action", "ประเภท", "ฝั่ง"),
    "direction": ("direction", "dir", "ทิศทาง"),
    "volume": ("volume", "lots", "lot", "size", "ปริมาณ", "วอลุ่ม", "ล็อต"),
    "price": ("price", "open price", "entry", "ราคา", "ราคาเปิด"),
    "close_price": ("close price", "exit price", "ราคาปิด"),
    "commission": ("commission", "comm", "ค่าคอมมิชชั่น", "คอมมิชชั่น"),
    "fee": ("fee", "fees", "ค่าธรรมเนียม"),
    "swap": ("swap", "swaps", "สวอป"),
    "profit": ("profit", "pnl", "net profit", "net pnl", "กำไร", "กำไรสุทธิ", "ผลกำไร"),
    "balance": ("balance", "equity", "ยอดคงเหลือ", "บาลานซ์", "เงินคงเหลือ"),
    "comment": ("comment", "note", "tag", "ความคิดเห็น", "หมายเหตุ"),
}


def _match_header_row(rows: list[list[str]]) -> tuple[int, dict[str, int]] | None:
    best: tuple[int, int, dict[str, int]] | None = None
    # Prefer the Deals section (MT5 puts Orders first, then Deals!)
    in_deals_section = False
    for r_idx, row in enumerate(rows):
        joined = " ".join(c.lower() for c in row if c).strip()
        if joined.rstrip(":") in ("deals", "ดีล", "ข้อตกลง", "transactions", "ประวัติดีล"):
            in_deals_section = True
            continue
        col_map: dict[str, int] = {}
        for c_idx, cell in enumerate(row):
            cl = cell.lower().strip().rstrip(":")
            if not cl:
                continue
            for field, aliases in _COL_ALIASES.items():
                if field in col_map:
                    continue
                if cl in aliases:
                    col_map[field] = c_idx
                    break
        score = len(col_map)
        if "profit" in col_map and "time" in col_map and score >= 4:
            bonus = (10 if in_deals_section else 0) + (5 if "direction" in col_map else 0) + (4 if "balance" in col_map else 0) + (2 if "swap" in col_map else 0)
            tot = score + bonus
            if best is None or tot > best[0]:
                best = (tot, r_idx, col_map)
    if best is None:
        return None
    return best[1], best[2]


def _extract_trades(rows: list[list[str]], meta: dict[str, Any]) -> tuple[list[dict[str, Any]], float, int]:
    hdr = _match_header_row(rows)
    if hdr is None:
        raise ValueError("ไม่พบตาราง Deals / ประวัติการเทรด (ต้องมีคอลัมน์ Time, Profit และ Volume/Type/Balance)")
    hdr_idx, cmap = hdr
    has_direction = "direction" in cmap

    initial_deposit = meta.get("initial_deposit")
    open_lots: dict[str, deque[dict[str, Any]]] = defaultdict(deque)
    pending_in_cost: dict[str, float] = defaultdict(float)
    closed_trades: list[dict[str, Any]] = []
    raw_deals_count = 0
    running_bal = float(initial_deposit) if initial_deposit else 0.0

    for row in rows[hdr_idx + 1 :]:
        if not row or len(row) <= max(cmap["time"], cmap["profit"]):
            continue
        t_raw = row[cmap["time"]].strip() if cmap["time"] < len(row) else ""
        if not t_raw:
            continue
        tl = t_raw.lower()
        if tl in ("total", "summary", "รวม", "สรุป"):
            break
        dt = _parse_dt(t_raw)
        if dt is None:
            continue

        typ = (row[cmap["type"]].strip().lower() if "type" in cmap and cmap["type"] < len(row) else "")
        direc = (row[cmap["direction"]].strip().lower() if "direction" in cmap and cmap["direction"] < len(row) else "")
        raw_sym = row[cmap["symbol"]].strip() if "symbol" in cmap and cmap["symbol"] < len(row) else ""
        sym = _clean_symbol_token(raw_sym) or meta.get("chart_symbol") or meta.get("symbol") or "UNKNOWN"
        vol = _clean_num(row[cmap["volume"]]) if "volume" in cmap and cmap["volume"] < len(row) else 0.0
        vol = abs(vol) if vol is not None else 0.0
        px = _clean_num(row[cmap["price"]]) if "price" in cmap and cmap["price"] < len(row) else 0.0
        px = px if px is not None else 0.0
        cpx = _clean_num(row[cmap["close_price"]]) if "close_price" in cmap and cmap["close_price"] < len(row) else px
        cpx = cpx if cpx is not None else px
        comm = _clean_num(row[cmap["commission"]]) if "commission" in cmap and cmap["commission"] < len(row) else 0.0
        fee = _clean_num(row[cmap["fee"]]) if "fee" in cmap and cmap["fee"] < len(row) else 0.0
        swap = _clean_num(row[cmap["swap"]]) if "swap" in cmap and cmap["swap"] < len(row) else 0.0
        prof = _clean_num(row[cmap["profit"]]) if "profit" in cmap and cmap["profit"] < len(row) else 0.0
        bal = _clean_num(row[cmap["balance"]]) if "balance" in cmap and cmap["balance"] < len(row) else None
        comment = row[cmap["comment"]].strip() if "comment" in cmap and cmap["comment"] < len(row) else ""
        ct_dt = _parse_dt(row[cmap["close_time"]]) if "close_time" in cmap and cmap["close_time"] < len(row) else dt
        if ct_dt is None:
            ct_dt = dt

        comm = (comm or 0.0) + (fee or 0.0)
        swap = swap or 0.0
        prof = prof or 0.0
        raw_deals_count += 1

        # Handle balance / deposit / credit row
        if any(w in typ for w in ("balance", "credit", "ยอดเงิน", "เงินฝาก", "เครดิต")):
            if initial_deposit is None and prof > 0:
                initial_deposit = prof
                running_bal = prof
            elif bal is not None and initial_deposit is None:
                initial_deposit = bal
                running_bal = bal
            continue

        if has_direction:
            is_in = direc in ("in", "เข้า")
            is_out = direc in ("out", "in/out", "out by", "ออก", "เข้า/ออก")
            if is_in and not is_out:
                open_lots[sym].append({"dt": dt, "price": px, "vol": vol, "side": "BUY" if ("buy" in typ or "ซื้อ" in typ) else "SELL"})
                pending_in_cost[sym] += comm
                running_bal += comm
                continue
            if is_out:
                # Exit deal: match FIFO entry for hold time & original trade side
                entry = open_lots[sym].popleft() if open_lots[sym] else None
                in_comm = pending_in_cost[sym]
                pending_in_cost[sym] = 0.0
                if "in/out" in direc or "เข้า/ออก" in direc:
                    open_lots[sym].append({"dt": dt, "price": px, "vol": vol, "side": "BUY" if ("buy" in typ or "ซื้อ" in typ) else "SELL"})
                if entry is not None:
                    side = entry["side"]
                    open_dt = entry["dt"]
                    open_px = entry["price"]
                else:
                    # Opposite of exit deal type
                    side = "BUY" if ("sell" in typ or "ขาย" in typ) else "SELL"
                    open_dt = dt
                    open_px = px
                total_comm = comm + in_comm
                net_pnl = prof + total_comm + swap
                running_bal = bal if bal is not None else (running_bal + prof + comm + swap)
                hold_hrs = max((dt - open_dt).total_seconds() / 3600.0, 0.0)
                closed_trades.append({
                    "idx": len(closed_trades) + 1,
                    "open_time": open_dt.strftime("%Y-%m-%d %H:%M"),
                    "close_time": dt.strftime("%Y-%m-%d %H:%M"),
                    "close_dt": dt,
                    "symbol": sym,
                    "side": side,
                    "volume": round(vol, 4),
                    "open_price": round(open_px, 5),
                    "close_price": round(px, 5),
                    "gross_pnl": round(prof, 4),
                    "commission": round(total_comm, 4),
                    "swap": round(swap, 4),
                    "net_pnl": round(net_pnl, 4),
                    "balance": round(running_bal, 2),
                    "hold_hrs": round(hold_hrs, 2),
                    "comment": comment[:60],
                })
                continue

        # Fallback for closed-trade-per-row CSV/Excel (no direction column)
        side = "SELL" if ("sell" in typ or "short" in typ or "ขาย" in typ) else "BUY"
        net_pnl = prof + comm + swap
        running_bal = bal if bal is not None else (running_bal + net_pnl)
        hold_hrs = max((ct_dt - dt).total_seconds() / 3600.0, 0.0)
        closed_trades.append({
            "idx": len(closed_trades) + 1,
            "open_time": dt.strftime("%Y-%m-%d %H:%M"),
            "close_time": ct_dt.strftime("%Y-%m-%d %H:%M"),
            "close_dt": ct_dt,
            "symbol": sym,
            "side": side,
            "volume": round(vol, 4),
            "open_price": round(px, 5),
            "close_price": round(cpx, 5),
            "gross_pnl": round(prof, 4),
            "commission": round(comm, 4),
            "swap": round(swap, 4),
            "net_pnl": round(net_pnl, 4),
            "balance": round(running_bal, 2),
            "hold_hrs": round(hold_hrs, 2),
            "comment": comment[:60],
        })

    if not closed_trades:
        raise ValueError("พบหัวตารางแต่ไม่พบดีลที่ปิดแล้ว (Closed Trades = 0)")

    closed_trades.sort(key=lambda t: t["close_dt"])
    if initial_deposit is None or initial_deposit <= 0:
        # Infer from first trade's balance minus net pnl
        inferred = closed_trades[0]["balance"] - closed_trades[0]["net_pnl"]
        initial_deposit = inferred if inferred > 0 else 10000.0

    # Rebuild consistent running balance starting from initial_deposit when balance col absent
    if "balance" not in cmap:
        b = float(initial_deposit)
        for i, t in enumerate(closed_trades, 1):
            t["idx"] = i
            b += t["net_pnl"]
            t["balance"] = round(b, 2)
    else:
        for i, t in enumerate(closed_trades, 1):
            t["idx"] = i

    chart_sym = _clean_symbol_token(meta.get("chart_symbol") or meta.get("symbol") or "")
    traded_syms = sorted({t["symbol"] for t in closed_trades if t.get("symbol") and t["symbol"] != "UNKNOWN"})
    if chart_sym and chart_sym in traded_syms:
        ordered_syms = [chart_sym] + [s for s in traded_syms if s != chart_sym]
    else:
        ordered_syms = traded_syms
    meta["chart_symbol"] = chart_sym or (ordered_syms[0] if ordered_syms else "UNKNOWN")
    meta["symbols_found"] = ordered_syms
    if len(ordered_syms) == 1:
        meta["symbol"] = ordered_syms[0]
    elif len(ordered_syms) >= 2:
        meta["symbol"] = " + ".join(ordered_syms) if len(ordered_syms) <= 6 else (" + ".join(ordered_syms[:5]) + f" (+{len(ordered_syms) - 5})")
    elif not meta.get("symbol"):
        meta["symbol"] = closed_trades[0]["symbol"]
    return closed_trades, float(initial_deposit), raw_deals_count


# ---------------------------------------------------------------------------
# Full 45+ Institutional Quant Metrics & 10 Chart Datasets
# ---------------------------------------------------------------------------
def _compute_stats_from_trades(
    trades: list[dict[str, Any]],
    initial_deposit: float,
    ann_factor: float,
    n_trials: int,
    mc_paths: int,
    extra_cost_per_lot: float,
    meta: dict[str, Any],
    fmt: str,
    filename: str,
    raw_deals_count: int,
    is_demo: bool,
    force_is_compounding: bool | None = None,
    mc_day_aligned: bool = False,
    extra_multi_asset: dict[str, Any] | None = None,
    portfolio_mode_label: str | None = None,
) -> dict[str, Any]:
    N = len(trades)
    adj_pnls = [t["net_pnl"] - extra_cost_per_lot * t["volume"] for t in trades]
    bals: list[float] = [initial_deposit]
    cur_b = initial_deposit
    for p in adj_pnls:
        cur_b = max(0.0, cur_b + p) if force_is_compounding is not None else (cur_b + p)
        bals.append(cur_b)

    final_balance = bals[-1]
    net_profit = final_balance - initial_deposit
    total_return_pct = (net_profit / initial_deposit) * 100.0
    start_dt = trades[0]["close_dt"]
    end_dt = trades[-1]["close_dt"]
    cal_days = max((end_dt - start_dt).days, 1)
    years = max(cal_days / 365.25, 1.0 / 365.25)
    cagr_pct = ((max(final_balance, 0.01) / initial_deposit) ** (1.0 / years) - 1.0) * 100.0 if final_balance > 0 else -100.0

    # Daily equity curve & daily returns (for true institutional Sharpe/Sortino/VaR/CVaR/ACI)
    daily_bal: dict[str, float] = {}
    for t, b in zip(trades, bals[1:]):
        daily_bal[t["close_dt"].strftime("%Y-%m-%d")] = b
    d_dates = sorted(daily_bal.keys())
    daily_rets: list[float] = []
    prev_b = initial_deposit
    for ds in d_dates:
        nb = daily_bal[ds]
        if prev_b > 1e-6:
            daily_rets.append((nb - prev_b) / prev_b)
        prev_b = nb

    # Full equity drawdown (trade-by-trade) + HWM + durations
    peak = bals[0]
    peak_dt = start_dt
    dd_pcts: list[float] = [0.0]
    dd_abs_max = 0.0
    max_dd_pct = 0.0
    max_dd_dur_days = 0
    longest_stag_days = 0
    last_hwm_dt = start_dt
    in_dd_trades = 0
    for t, b in zip(trades, bals[1:]):
        if b >= peak:
            stag = (t["close_dt"] - last_hwm_dt).days
            if stag > longest_stag_days:
                longest_stag_days = stag
            peak = b
            peak_dt = t["close_dt"]
            last_hwm_dt = t["close_dt"]
            dd_pcts.append(0.0)
        else:
            in_dd_trades += 1
            dd_a = peak - b
            dd_p = (b / peak - 1.0) * 100.0 if peak > 0 else 0.0
            dd_pcts.append(dd_p)
            if dd_a > dd_abs_max:
                dd_abs_max = dd_a
            if dd_p < max_dd_pct:
                max_dd_pct = dd_p
            dur = (t["close_dt"] - peak_dt).days
            if dur > max_dd_dur_days:
                max_dd_dur_days = dur
    end_stag = (end_dt - last_hwm_dt).days
    if end_stag > longest_stag_days:
        longest_stag_days = end_stag
    if end_stag > max_dd_dur_days and bals[-1] < peak:
        max_dd_dur_days = end_stag

    avg_dd_pct = sum(dd_pcts) / len(dd_pcts)
    ulcer_index = math.sqrt(sum(d * d for d in dd_pcts) / len(dd_pcts))
    time_in_dd_pct = (in_dd_trades / float(N)) * 100.0

    # Daily return statistics
    r_use = daily_rets if len(daily_rets) >= 5 else [p / max(initial_deposit, 1.0) for p in adj_pnls]
    eff_ann = ann_factor * (len(d_dates) / years / ann_factor) if len(daily_rets) >= 5 else (N / years)
    eff_ann = max(1.0, min(ann_factor * 2.0, eff_ann))
    mu_d = sum(r_use) / len(r_use)
    var_d = sum((r - mu_d) ** 2 for r in r_use) / max(len(r_use) - 1, 1)
    sd_d = math.sqrt(max(var_d, 1e-12))
    ann_vol_pct = sd_d * math.sqrt(eff_ann) * 100.0
    sharpe = (mu_d / sd_d) * math.sqrt(eff_ann) if sd_d > 1e-9 else 0.0
    down_sq = sum(min(r, 0.0) ** 2 for r in r_use) / len(r_use)
    dd_dev = math.sqrt(max(down_sq, 1e-12))
    sortino = (mu_d / dd_dev) * math.sqrt(eff_ann) if dd_dev > 1e-9 else 0.0
    calmar = (cagr_pct / abs(max_dd_pct)) if max_dd_pct < -1e-6 else 0.0
    recovery_factor = (net_profit / dd_abs_max) if dd_abs_max > 1e-6 else 0.0
    martin_upi = (cagr_pct / ulcer_index) if ulcer_index > 1e-6 else 0.0
    pos_sum_r = sum(r for r in r_use if r > 0)
    neg_sum_r = abs(sum(r for r in r_use if r < 0))
    omega_ratio = (pos_sum_r / neg_sum_r) if neg_sum_r > 1e-12 else 10.0
    gain_to_pain = (sum(r_use) / neg_sum_r) if neg_sum_r > 1e-12 else 10.0

    # Higher moments & Tail risk
    skew_d = sum(((r - mu_d) / sd_d) ** 3 for r in r_use) / len(r_use) if sd_d > 1e-9 else 0.0
    kurt_d = (sum(((r - mu_d) / sd_d) ** 4 for r in r_use) / len(r_use) - 3.0) if sd_d > 1e-9 else 0.0
    rs_sorted = sorted(r_use)
    q05 = _quantile(rs_sorted, 0.05)
    q01 = _quantile(rs_sorted, 0.01)
    q95 = _quantile(rs_sorted, 0.95)
    daily_var95_pct = q05 * 100.0
    daily_var99_pct = q01 * 100.0
    cvar95_vals = [r for r in rs_sorted if r <= q05]
    cvar99_vals = [r for r in rs_sorted if r <= q01]
    daily_cvar95_pct = (sum(cvar95_vals) / len(cvar95_vals) * 100.0) if cvar95_vals else daily_var95_pct
    daily_cvar99_pct = (sum(cvar99_vals) / len(cvar99_vals) * 100.0) if cvar99_vals else daily_var99_pct
    z95 = -1.64485
    z_cf = z95 + (z95*z95 - 1.0) * skew_d / 6.0 + (z95**3 - 3.0*z95) * kurt_d / 24.0 - (2.0*(z95**3) - 5.0*z95) * (skew_d**2) / 36.0
    cf_var95_pct = (mu_d + z_cf * sd_d) * 100.0
    tail_ratio = (abs(q95) / abs(q05)) if abs(q05) > 1e-9 else 1.0

    # Hill tail index alpha on absolute losses
    losses_abs = sorted([abs(r) for r in r_use if r < 0], reverse=True)
    k_hill = max(5, min(len(losses_abs) // 4, 25))
    if len(losses_abs) > k_hill and losses_abs[k_hill] > 1e-9:
        denom_h = sum(math.log(losses_abs[i] / losses_abs[k_hill]) for i in range(k_hill))
        hill_alpha = (k_hill / denom_h) if denom_h > 1e-9 else 4.0
    else:
        hill_alpha = 4.0

    # Causal ACI 95% conformal coverage on daily returns
    aci_hits, aci_tot = 0, 0
    alpha_t = 0.05
    w_aci = min(60, max(15, len(r_use) // 3))
    ew_var = sd_d * sd_d
    scores: list[float] = []
    next_band_pct = abs(q05) * 100.0
    for i, r in enumerate(r_use):
        sig = math.sqrt(max(ew_var, 1e-10))
        if i >= w_aci and len(scores) >= w_aci:
            trail = sorted(scores[-w_aci:])
            q_hat = _quantile(trail, min(max(1.0 - alpha_t, 0.5), 0.999))
            band = q_hat * sig
            err = 1.0 if abs(r) > band else 0.0
            aci_hits += int(1.0 - err)
            aci_tot += 1
            alpha_t = min(max(alpha_t + 0.005 * (0.05 - err), 0.005), 0.25)
            next_band_pct = band * 100.0
        scores.append(abs(r) / sig)
        ew_var = 0.94 * ew_var + 0.06 * r * r
    aci_cov95_pct = (aci_hits / aci_tot * 100.0) if aci_tot > 0 else 95.0

    # K-Ratio & Equity Curve R^2 (on log equity)
    log_eq = [math.log(max(b, 0.01)) for b in bals[1:]]
    xs = list(range(len(log_eq)))
    if len(xs) >= 3:
        xm = (len(xs) - 1) / 2.0
        ym = sum(log_eq) / len(log_eq)
        sxx = sum((x - xm) ** 2 for x in xs)
        sxy = sum((x - xm) * (y - ym) for x, y in zip(xs, log_eq))
        slope = sxy / max(sxx, 1e-12)
        intercept = ym - slope * xm
        res_sq = sum((y - (slope * x + intercept)) ** 2 for x, y in zip(xs, log_eq))
        tot_sq = sum((y - ym) ** 2 for y in log_eq)
        eq_r2 = max(0.0, 1.0 - res_sq / max(tot_sq, 1e-12))
        se_slope = math.sqrt((res_sq / max(len(xs) - 2, 1)) / max(sxx, 1e-12))
        k_ratio = slope / max(se_slope, 1e-12)
    else:
        eq_r2, k_ratio = 0.0, 0.0

    # Trade-level Edge & Sizing
    wins_l = [p for p in adj_pnls if p > 0]
    losses_l = [p for p in adj_pnls if p < 0]
    be_cnt = N - len(wins_l) - len(losses_l)
    gross_profit = sum(wins_l)
    gross_loss = abs(sum(losses_l))
    total_comm = sum(t["commission"] for t in trades) - extra_cost_per_lot * sum(t["volume"] for t in trades)
    total_swap = sum(t["swap"] for t in trades)
    total_cost = abs(total_comm) + abs(min(total_swap, 0.0))
    cost_drag_pct = (total_cost / max(gross_profit, 1e-6)) * 100.0
    win_rate = len(wins_l) / float(N)
    pf = (gross_profit / gross_loss) if gross_loss > 1e-9 else (10.0 if gross_profit > 0 else 0.0)
    avg_win = (gross_profit / len(wins_l)) if wins_l else 0.0
    avg_loss = (gross_loss / len(losses_l)) if losses_l else 0.0
    payoff = (avg_win / avg_loss) if avg_loss > 1e-9 else 0.0
    expectancy_usd = net_profit / float(N)
    t_mean = statistics.fmean(adj_pnls)
    t_sd = statistics.stdev(adj_pnls) if N >= 2 else 0.0

    largest_win = max(adj_pnls)
    largest_loss = min(adj_pnls)

    # Streaks
    max_cw = max_cl = cw = cl = 0
    for p in adj_pnls:
        if p > 0:
            cw += 1; cl = 0
            if cw > max_cw: max_cw = cw
        elif p < 0:
            cl += 1; cw = 0
            if cl > max_cl: max_cl = cl
        else:
            cw = cl = 0

    holds = [t["hold_hrs"] for t in trades]
    raw_vols = [t["volume"] for t in trades]
    vols = sorted([v for v in raw_vols if v > 0]) or [0.0]
    lot_ratio = (vols[-1] / vols[0]) if vols[0] > 0 else 1.0
    # Martingale vs Equity-Compounding classifier
    after_loss_lots = [trades[i]["volume"] for i in range(1, N) if adj_pnls[i - 1] < 0 and trades[i]["volume"] > 0]
    after_win_lots = [trades[i]["volume"] for i in range(1, N) if adj_pnls[i - 1] > 0 and trades[i]["volume"] > 0]
    al_ratio = (statistics.fmean(after_loss_lots) / max(statistics.fmean(after_win_lots), 1e-9)) if (after_loss_lots and after_win_lots) else 1.0
    loss_steps = [
        trades[i]["volume"] / trades[i - 1]["volume"]
        for i in range(1, N)
        if adj_pnls[i - 1] < 0 and trades[i - 1]["volume"] > 0 and trades[i]["volume"] > 0
    ]
    mean_loss_step = statistics.fmean(loss_steps) if loss_steps else 1.0
    med_loss_step = statistics.median(loss_steps) if loss_steps else 1.0
    pre_bals = bals[:-1]
    if N >= 3:
        mv = statistics.fmean(raw_vols)
        mb_c = statistics.fmean(pre_bals)
        num_lb = sum((raw_vols[i] - mv) * (pre_bals[i] - mb_c) for i in range(N))
        den_lb = math.sqrt(sum((v - mv) ** 2 for v in raw_vols) * sum((b_v - mb_c) ** 2 for b_v in pre_bals))
        lot_bal_corr = max(-1.0, min(1.0, num_lb / den_lb)) if den_lb > 1e-12 else 0.0
    else:
        lot_bal_corr = 0.0
    if (mean_loss_step >= 1.30 and al_ratio >= 1.25) or (med_loss_step >= 1.20 and al_ratio >= 1.15):
        sizing_style = "MARTINGALE_ALERT"
    elif lot_ratio >= 2.0 and lot_bal_corr >= 0.45:
        sizing_style = "EQUITY_COMPOUNDING"
    elif lot_ratio >= 2.0:
        sizing_style = "DYNAMIC_SCALING"
    else:
        sizing_style = "FIXED_LOT"

    # Scale-invariant return series for compounding accounts vs dollar PnL for fixed-lot
    trade_rets = [max(-1.0, adj_pnls[i] / max(bals[i], 1.0)) for i in range(N)]
    if force_is_compounding is not None:
        is_compounding = bool(force_is_compounding)
    else:
        is_compounding = (
            (sizing_style in ("EQUITY_COMPOUNDING", "DYNAMIC_SCALING"))
            or (lot_ratio >= 2.0)
            or (final_balance / max(initial_deposit, 1.0) >= 3.0)
        )
    if mc_day_aligned and len(daily_rets) >= 5:
        mc_mode = "PORTFOLIO_DAY_CORR_MC" if is_compounding else "FIXED_DAY_CORR_MC"
    else:
        mc_mode = "COMPOUND_PCT_RETURN" if is_compounding else "FIXED_LOT_DOLLAR"
    stat_series = trade_rets if is_compounding else adj_pnls
    stat_mean = statistics.fmean(stat_series)
    stat_sd = statistics.stdev(stat_series) if N >= 2 else 0.0

    sqn = (math.sqrt(min(N, 100)) * stat_mean / stat_sd) if stat_sd > 1e-9 else 0.0
    sqn_grade = "Superb" if sqn >= 5.0 else ("Excellent" if sqn >= 3.0 else ("Good" if sqn >= 2.0 else ("Average" if sqn >= 1.6 else "Weak")))

    # Scale-invariant Trade Edge metrics
    win_rets = [r for r in trade_rets if r > 0]
    loss_rets = [r for r in trade_rets if r < 0]
    avg_win_r = statistics.fmean(win_rets) if win_rets else 0.0
    avg_loss_r = abs(statistics.fmean(loss_rets)) if loss_rets else 0.0
    payoff_r = (avg_win_r / avg_loss_r) if avg_loss_r > 1e-9 else 0.0
    pf_eq_weighted = (sum(win_rets) / abs(sum(loss_rets))) if (loss_rets and abs(sum(loss_rets)) > 1e-12) else (10.0 if win_rets else 0.0)
    payoff_eff = payoff_r if is_compounding else payoff
    expectancy_pct = (statistics.fmean(trade_rets) * 100.0) if is_compounding else ((expectancy_usd / initial_deposit) * 100.0)
    kelly_full = (win_rate - (1.0 - win_rate) / payoff_eff) if payoff_eff > 1e-9 else 0.0
    kelly_full_pct = max(-100.0, min(100.0, kelly_full * 100.0))

    ll_idx = adj_pnls.index(largest_loss)
    largest_loss_at_bal_pct = min(100.0, abs(min(adj_pnls[ll_idx], 0.0)) / max(bals[ll_idx], 1.0) * 100.0)
    worst_loss_eq_pct = min(100.0, abs(min(min(trade_rets), 0.0)) * 100.0)
    largest_loss_eff_pct = worst_loss_eq_pct if is_compounding else (abs(largest_loss) / initial_deposit * 100.0)
    best_win_eq_pct = max(max(trade_rets), 0.0) * 100.0
    if is_compounding:
        log_rets = [math.log1p(max(r, -0.999999)) for r in trade_rets]
        total_log_ret = sum(log_rets)
        best_log_ret = max(max(log_rets), 0.0)
        largest_win_share = (best_log_ret / total_log_ret * 100.0) if total_log_ret > 1e-6 else 0.0
    else:
        largest_win_share = (largest_win / net_profit * 100.0) if net_profit > 0 else 0.0

    # Analytical Risk of Ruin (50% DD threshold proxy)
    if is_compounding:
        exp_r = statistics.fmean(trade_rets)
        edge_ratio = exp_r / max(avg_loss_r, 1e-6)
        if edge_ratio <= 0:
            ror_50 = 100.0
        else:
            risk_units = max(1.0, 0.50 / max(avg_loss_r, 1e-4))
            base_r = max(0.0, min(0.9999, (1.0 - edge_ratio) / (1.0 + edge_ratio)))
            ror_50 = (base_r ** risk_units) * 100.0
    else:
        edge_ratio = (expectancy_usd / max(avg_loss, 1e-6))
        if edge_ratio <= 0:
            ror_50 = 100.0
        else:
            risk_units = max(1.0, (0.5 * initial_deposit) / max(avg_loss, 1.0))
            base_r = max(0.0, min(0.9999, (1.0 - edge_ratio) / (1.0 + edge_ratio)))
            ror_50 = (base_r ** risk_units) * 100.0

    # Statistical & Overfitting Audit (PSR, DSR, t-test, Bootstrap p, Runs Test, IS vs OOS)
    n_obs = max(len(r_use), 2)
    sr_per_bar = mu_d / sd_d if sd_d > 1e-9 else 0.0
    sr_denom = math.sqrt(max(1.0 - skew_d * sr_per_bar + ((kurt_d + 3.0) - 1.0) / 4.0 * (sr_per_bar ** 2), 1e-6))
    psr_z = (sr_per_bar * math.sqrt(max(n_obs - 1, 1))) / sr_denom
    psr_pct = _norm_cdf(psr_z) * 100.0

    trials = max(1, min(10000, int(n_trials)))
    euler_g = 0.5772156649
    sr_star_bar = (
        math.sqrt(var_d) / sd_d if False else 0.0
    )
    if trials > 1:
        sr_bench_ann = math.sqrt(1.0 / max(years, 0.25)) * ((1.0 - euler_g) * _norm_ppf(1.0 - 1.0 / trials) + euler_g * _norm_ppf(1.0 - 1.0 / (trials * math.e)))
        sr_star_bar = sr_bench_ann / math.sqrt(eff_ann)
    dsr_z = ((sr_per_bar - sr_star_bar) * math.sqrt(max(n_obs - 1, 1))) / sr_denom
    dsr_pct = _norm_cdf(dsr_z) * 100.0

    ttest_t = (stat_mean / (stat_sd / math.sqrt(N))) if (stat_sd > 1e-9 and N >= 2) else 0.0
    ttest_p = math.erfc(abs(ttest_t) / math.sqrt(2.0))

    rng_bs = random.Random(101)
    bs_neg = 0
    for _ in range(1000):
        sm = sum(stat_series[rng_bs.randrange(N)] for _ in range(N))
        if sm <= 0:
            bs_neg += 1
    bootstrap_p = bs_neg / 1000.0

    # Lag-1 autocorrelation & Wald-Wolfowitz Runs test
    if N >= 4:
        m_p = stat_mean
        num_ac = sum((stat_series[i] - m_p) * (stat_series[i - 1] - m_p) for i in range(1, N))
        den_ac = sum((x - m_p) ** 2 for x in stat_series)
        lag1_ac = num_ac / den_ac if den_ac > 1e-12 else 0.0
    else:
        lag1_ac = 0.0
    signs = [1 if p > 0 else 0 for p in adj_pnls if p != 0]
    n1 = sum(signs)
    n0 = len(signs) - n1
    if n1 > 0 and n0 > 0 and len(signs) >= 6:
        runs = 1 + sum(1 for i in range(1, len(signs)) if signs[i] != signs[i - 1])
        mu_r = (2.0 * n1 * n0) / len(signs) + 1.0
        var_r = (2.0 * n1 * n0 * (2.0 * n1 * n0 - len(signs))) / ((len(signs) ** 2) * (len(signs) - 1.0))
        runs_z = (runs - mu_r) / math.sqrt(max(var_r, 1e-9))
        runs_p = math.erfc(abs(runs_z) / math.sqrt(2.0))
    else:
        runs_z, runs_p = 0.0, 1.0

    # IS / OOS 50-50 split
    mid_i = max(1, N // 2)
    def _sub_metrics(sub: list[float]) -> tuple[float, float, float]:
        if len(sub) < 2:
            return 0.0, 0.0, 0.0
        sm = statistics.fmean(sub)
        ss = statistics.stdev(sub)
        sr_s = (sm / ss * math.sqrt(max(N / years, 1.0))) if ss > 1e-9 else 0.0
        gp = sum(x for x in sub if x > 0)
        gl = abs(sum(x for x in sub if x < 0))
        pf_s = (gp / gl) if gl > 1e-9 else (10.0 if gp > 0 else 0.0)
        wr_s = sum(1 for x in sub if x > 0) / len(sub) * 100.0
        return sr_s, pf_s, wr_s

    is_sr, is_pf, is_wr = _sub_metrics(stat_series[:mid_i])
    oos_sr, oos_pf, oos_wr = _sub_metrics(stat_series[mid_i:])
    oos_decay_pct = ((is_sr - oos_sr) / abs(is_sr) * 100.0) if is_sr > 0.05 else 0.0

    # Monte Carlo Bootstrap (seeded random.Random(42)) with Stop-Out / NBP floor [0%, 100%]
    mc_n = max(200, min(2000, int(mc_paths)))
    rng = random.Random(42)
    mc_finals: list[float] = []
    mc_mdds: list[float] = []
    ruin25 = ruin50 = prof_cnt = 0
    use_day_mc = bool(mc_day_aligned and len(daily_rets) >= 5)
    if use_day_mc:
        daily_pnl_map: dict[str, float] = defaultdict(float)
        for t, p in zip(trades, adj_pnls):
            daily_pnl_map[t["close_dt"].strftime("%Y-%m-%d")] += p
        mc_seq = daily_rets if is_compounding else [daily_pnl_map[ds] for ds in d_dates]
        mc_len = len(mc_seq)
        mc_actual_curve = [daily_bal[ds] for ds in d_dates]
        mc_step_prefix = "D"
    else:
        mc_seq = trade_rets if is_compounding else adj_pnls
        mc_len = N
        mc_actual_curve = bals[1:]
        mc_step_prefix = "T"
    # Sample ~30 checkpoint indices for the fan chart
    n_chk = min(30, mc_len)
    chk_idx = sorted(set([int(round(i * (mc_len - 1) / max(n_chk - 1, 1))) for i in range(n_chk)]))
    chk_mat: list[list[float]] = [[] for _ in chk_idx]
    chk_set = {idx: pos for pos, idx in enumerate(chk_idx)}
    for _ in range(mc_n):
        b = initial_deposit
        pk = b
        mdd = 0.0
        hit25 = hit50 = blown = False
        for step in range(mc_len):
            if not blown:
                r_idx = rng.randrange(mc_len)
                if is_compounding:
                    b *= (1.0 + max(-1.0, mc_seq[r_idx]))
                    if not math.isfinite(b) or b > 1e18:
                        b = 1e18
                else:
                    b += mc_seq[r_idx]
                if b <= 1e-6:
                    b = 0.0
                    blown = True
                    mdd = 100.0
                    hit25 = True
                    hit50 = True
                else:
                    if b > pk:
                        pk = b
                    elif pk > 0:
                        d = min(100.0, (pk - b) / pk * 100.0)
                        if d > mdd:
                            mdd = d
                        if d >= 25.0:
                            hit25 = True
                        if d >= 50.0:
                            hit50 = True
            if step in chk_set:
                chk_mat[chk_set[step]].append(b)
        mc_finals.append(b)
        mc_mdds.append(min(100.0, mdd))
        if hit25: ruin25 += 1
        if hit50: ruin50 += 1
        if b > initial_deposit: prof_cnt += 1

    mc_finals.sort()
    mc_mdds.sort()
    mc_p5_final = _quantile(mc_finals, 0.05)
    mc_p50_final = _quantile(mc_finals, 0.50)
    mc_p95_final = _quantile(mc_finals, 0.95)
    mc_p50_mdd = _quantile(mc_mdds, 0.50)
    mc_p95_mdd = _quantile(mc_mdds, 0.95)
    mc_p99_mdd = _quantile(mc_mdds, 0.99)
    mc_ruin25_pct = ruin25 / float(mc_n) * 100.0
    mc_ruin50_pct = ruin50 / float(mc_n) * 100.0
    mc_prob_profit = prof_cnt / float(mc_n) * 100.0

    # MC Fan Chart arrays
    fan_p5, fan_p25, fan_p50, fan_p75, fan_p95 = [], [], [], [], []
    for col in chk_mat:
        col.sort()
        fan_p5.append(round(_quantile(col, 0.05), 2))
        fan_p25.append(round(_quantile(col, 0.25), 2))
        fan_p50.append(round(_quantile(col, 0.50), 2))
        fan_p75.append(round(_quantile(col, 0.75), 2))
        fan_p95.append(round(_quantile(col, 0.95), 2))

    # MC MaxDD Histogram (12 bins, capped at 100%)
    dd_max_h = min(100.0, max(mc_mdds[-1], 5.0))
    nb_dd = 12
    dd_step = dd_max_h / float(nb_dd)
    dd_counts = [0] * nb_dd
    for v in mc_mdds:
        dd_counts[min(nb_dd - 1, int(v / max(dd_step, 1e-6)))] += 1
    dd_labels = [f"{i*dd_step:.0f}-{(i+1)*dd_step:.0f}%" for i in range(nb_dd)]

    # Cost Stress Ladder (0x, 1x, 2x, 3x base friction)
    t_frics = [abs(t["commission"]) + abs(min(t["swap"], 0.0)) for t in trades]
    base_friction_abs = sum(t_frics)
    stress_ladder = []
    for label, mult in (("0× (Zero Friction)", 0.0), ("1× (Reported Base)", 1.0), ("2× (Double Cost)", 2.0), ("3× (Extreme Stress)", 3.0)):
        spnls = [t["net_pnl"] - (mult - 1.0) * tf - extra_cost_per_lot * t["volume"] for t, tf in zip(trades, t_frics)]
        s_stat = [spnls[i] / max(bals[i], 1.0) for i in range(N)] if is_compounding else spnls
        snp = sum(spnls)
        sgp = sum(x for x in spnls if x > 0)
        sgl = abs(sum(x for x in spnls if x < 0))
        spf = (sgp / sgl) if sgl > 1e-9 else (10.0 if sgp > 0 else 0.0)
        ssr = (statistics.fmean(s_stat) / statistics.stdev(s_stat) * math.sqrt(max(N / years, 1.0))) if (N >= 2 and statistics.stdev(s_stat) > 1e-9) else 0.0
        stress_ladder.append({
            "label": label,
            "extra_cost_usd": round((mult - 1.0) * base_friction_abs, 2),
            "net_profit": round(snp, 2),
            "total_return_pct": round(snp / initial_deposit * 100.0, 2),
            "profit_factor": round(spf, 2),
            "sharpe": round(ssr, 2),
            "survives": bool(snp > 0 and spf >= 1.1),
        })

    # Monthly Heatmap & Yearly Table
    ym_pnl: dict[tuple[int, int], float] = defaultdict(float)
    y_trades: dict[int, list[tuple[dict[str, Any], float]]] = defaultdict(list)
    for t, p in zip(trades, adj_pnls):
        ym_pnl[(t["close_dt"].year, t["close_dt"].month)] += p
        y_trades[t["close_dt"].year].append((t, p))
    years_list = sorted(y_trades.keys())
    year_start_bal: dict[int, float] = {}
    yb = initial_deposit
    for yr in years_list:
        year_start_bal[yr] = max(yb, 1.0)
        yb += sum(p for _, p in y_trades[yr])
    # Compute monthly % relative to running balance at start of each month
    heat_cells: list[list[Any]] = []
    mb = initial_deposit
    ytd_by_year: dict[str, float] = {}
    for yr in years_list:
        y_base = max(mb, 1.0)
        for mo in range(1, 13):
            mp = ym_pnl.get((yr, mo), 0.0)
            if (yr, mo) in ym_pnl:
                pct = mp / max(mb, 1.0) * 100.0
                heat_cells.append([mo - 1, years_list.index(yr), round(pct, 2)])
                mb += mp
        ytd_by_year[str(yr)] = round((mb / y_base - 1.0) * 100.0, 2)

    yearly_table = []
    for yr in years_list:
        sub = y_trades[yr]
        sp = [p for _, p in sub]
        ypnl = sum(sp)
        ybase = year_start_bal[yr]
        ypk = ybase
        ycur = ybase
        ymdd = 0.0
        for p in sp:
            ycur += p
            if ycur > ypk: ypk = ycur
            else:
                d = (ycur / ypk - 1.0) * 100.0
                if d < ymdd: ymdd = d
        gp = sum(x for x in sp if x > 0)
        gl = abs(sum(x for x in sp if x < 0))
        yearly_table.append({
            "year": yr,
            "trades": len(sub),
            "net_pnl": round(ypnl, 2),
            "return_pct": round(ypnl / ybase * 100.0, 2),
            "max_dd_pct": round(ymdd, 2),
            "win_rate_pct": round(sum(1 for x in sp if x > 0) / len(sp) * 100.0, 1),
            "pf": round((gp / gl) if gl > 1e-9 else (10.0 if gp > 0 else 0.0), 2),
        })

    # Trade Return / PnL Histogram (16 bins)
    if is_compounding:
        hist_vals = [r * 100.0 for r in trade_rets]
        hist_unit = "%"
    else:
        hist_vals = adj_pnls
        hist_unit = "$"
    pmin, pmax = min(hist_vals), max(hist_vals)
    if pmax <= pmin:
        pmax = pmin + 1.0
    nb_p = 16
    ps = (pmax - pmin) / float(nb_p)
    pcounts = [0] * nb_p
    for p in hist_vals:
        pcounts[min(nb_p - 1, int((p - pmin) / ps))] += 1
    plabels = [f"{pmin + i*ps:+.1f}%" for i in range(nb_p)] if is_compounding else [f"{pmin + i*ps:.0f}" for i in range(nb_p)]
    pis_pos = [(pmin + (i + 0.5) * ps) >= 0 for i in range(nb_p)]
    tp_sorted = sorted(hist_vals)
    hist_mean = round(statistics.fmean(hist_vals), 3) if is_compounding else round(t_mean, 2)
    var95_pnl = _quantile(tp_sorted, 0.05)

    # Hourly & Day-of-Week Breakdown
    h_pnl = [0.0] * 24; h_cnt = [0] * 24; h_win = [0] * 24
    dow_pnl = [0.0] * 7; dow_cnt = [0] * 7; dow_win = [0] * 7
    for t, p in zip(trades, adj_pnls):
        hr = t["close_dt"].hour
        dw = t["close_dt"].weekday()
        h_pnl[hr] += p; h_cnt[hr] += 1; h_win[hr] += int(p > 0)
        dow_pnl[dw] += p; dow_cnt[dw] += 1; dow_win[dw] += int(p > 0)

    # Long vs Short
    long_short = []
    for side in ("BUY", "SELL"):
        sub = [p for t, p in zip(trades, adj_pnls) if t["side"] == side]
        gp = sum(x for x in sub if x > 0)
        gl = abs(sum(x for x in sub if x < 0))
        long_short.append({
            "side": "LONG (Buy)" if side == "BUY" else "SHORT (Sell)",
            "trades": len(sub),
            "win_rate_pct": round(sum(1 for x in sub if x > 0) / len(sub) * 100.0, 1) if sub else 0.0,
            "net_pnl": round(sum(sub), 2),
            "gross_profit": round(gp, 2),
            "gross_loss": round(-gl, 2),
            "pf": round((gp / gl) if gl > 1e-9 else (10.0 if gp > 0 else 0.0), 2) if sub else 0.0,
            "avg_pnl": round(sum(sub) / len(sub), 2) if sub else 0.0,
        })

    # Top 5 Best / Worst trades
    enriched = sorted(((i, t, p) for i, (t, p) in enumerate(zip(trades, adj_pnls))), key=lambda x: x[2], reverse=True)
    top_best = [{"idx": t["idx"], "date": t["close_time"], "symbol": t["symbol"], "side": t["side"], "volume": t["volume"], "net_pnl": round(p, 2), "ret_pct": round(trade_rets[i] * 100.0, 2)} for i, t, p in enriched[:5]]
    top_worst = [{"idx": t["idx"], "date": t["close_time"], "symbol": t["symbol"], "side": t["side"], "volume": t["volume"], "net_pnl": round(p, 2), "ret_pct": round(trade_rets[i] * 100.0, 2)} for i, t, p in enriched[-5:][::-1]]

    # Rolling Alpha Decay (window adapts cleanly to trade count)
    r_win = min(30, max(10, N // 4))
    roll_idx, roll_dates, roll_sr, roll_wr, roll_pf = [], [], [], [], []
    if N >= r_win:
        step_r = max(1, (N - r_win) // 120)
        for i in range(r_win, N + 1, step_r):
            sub_stat = stat_series[i - r_win : i]
            sub_pnl = adj_pnls[i - r_win : i]
            sm = statistics.fmean(sub_stat)
            ss = statistics.stdev(sub_stat) if len(sub_stat) >= 2 else 0.0
            gp = sum(x for x in sub_stat if x > 0)
            gl = abs(sum(x for x in sub_stat if x < 0))
            roll_idx.append(i)
            roll_dates.append(trades[i - 1]["close_time"][:10])
            roll_sr.append(round((sm / ss * math.sqrt(max(N / years, 1.0))) if ss > 1e-9 else 0.0, 2))
            roll_wr.append(round(sum(1 for x in sub_pnl if x > 0) / len(sub_pnl) * 100.0, 1))
            roll_pf.append(round(min(10.0, (gp / gl) if gl > 1e-9 else (10.0 if gp > 0 else 0.0)), 2))

    # Equity & Drawdown chart downsampling (<= 360 points)
    step_eq = max(1, N // 350)
    eq_idx = list(range(0, N, step_eq))
    if eq_idx[-1] != N - 1:
        eq_idx.append(N - 1)
    hwm_series: list[float] = []
    cur_pk = initial_deposit
    for b in bals[1:]:
        if b > cur_pk: cur_pk = b
        hwm_series.append(cur_pk)
    equity_dd = {
        "dates": [trades[i]["close_time"][:10] for i in eq_idx],
        "balance": [round(bals[i + 1], 2) for i in eq_idx],
        "hwm": [round(hwm_series[i], 2) for i in eq_idx],
        "return_pct": [round((bals[i + 1] / initial_deposit - 1.0) * 100.0, 2) for i in eq_idx],
        "dd_pct": [round(dd_pcts[i + 1], 2) for i in eq_idx],
    }

    # Institutional Grade (0-100) + Honest Diagnostics
    score = 0.0
    if sharpe >= 1.5: score += 20
    elif sharpe >= 1.0: score += 16
    elif sharpe >= 0.7: score += 11
    elif sharpe >= 0.3: score += 6
    if pf >= 1.8: score += 15
    elif pf >= 1.4: score += 12
    elif pf >= 1.15: score += 7
    elif pf > 1.0: score += 3
    if abs(max_dd_pct) <= 10: score += 15
    elif abs(max_dd_pct) <= 20: score += 12
    elif abs(max_dd_pct) <= 30: score += 7
    elif abs(max_dd_pct) <= 45: score += 3
    if dsr_pct >= 80: score += 15
    elif dsr_pct >= 50: score += 10
    elif psr_pct >= 90: score += 5
    if mc_p95_mdd <= 20: score += 15
    elif mc_p95_mdd <= 30: score += 11
    elif mc_p95_mdd <= 45: score += 5
    if oos_sr >= 0.5 and oos_decay_pct <= 40: score += 10
    elif oos_sr > 0: score += 5
    if N >= 100 and stress_ladder[2]["survives"]: score += 10
    elif N >= 50 and stress_ladder[2]["net_profit"] > 0: score += 6
    elif N >= 30: score += 3
    if sizing_style == "MARTINGALE_ALERT":
        score = max(0.0, score - 15)
    score = round(min(100.0, max(0.0, score)), 1)
    letter = "A+" if score >= 90 else ("A" if score >= 82 else ("B+" if score >= 74 else ("B" if score >= 65 else ("C" if score >= 52 else ("D" if score >= 38 else "F")))))

    strengths, red_flags = [], []
    if sharpe >= 1.0: strengths.append(f"Sharpe {sharpe:.2f} แข็งแกร่ง (Sortino {sortino:.2f})")
    if pf >= 1.4:
        if is_compounding:
            strengths.append(f"Profit Factor {pf:.2f} (Eq-wt {pf_eq_weighted:.2f}) • Expectancy {expectancy_pct:+.2f}%/ไม้")
        else:
            strengths.append(f"Profit Factor {pf:.2f} • Expectancy ${expectancy_usd:,.2f}/ไม้")
    if dsr_pct >= 70: strengths.append(f"DSR {dsr_pct:.1f}% ผ่านเกณฑ์ต้าน Data Mining (N_trials={trials})")
    if mc_ruin50_pct <= 1.0: strengths.append(f"Monte Carlo Risk of Ruin (50% DD) ต่ำเพียง {mc_ruin50_pct:.1f}%")
    if stress_ladder[2]["survives"]: strengths.append(f"ทน Double Cost (2×) ได้: PF {stress_ladder[2]['profit_factor']:.2f}")
    if sizing_style == "FIXED_LOT":
        strengths.append("ขนาด Lot สม่ำเสมอ ไม่พบพฤติกรรม Martingale")
    elif sizing_style == "EQUITY_COMPOUNDING":
        strengths.append(f"Auto-Lot ทบต้นตามพอร์ต (หลังแพ้÷ชนะ = {al_ratio:.2f}×, Corr Lot-Bal = {lot_bal_corr:.2f})")

    if N < 30: red_flags.append(f"จำนวนไม้เทรดน้อยเกินไป ({N} < 30 ไม้) — ค่าสถิติยังไม่เสถียร")
    if sizing_style == "MARTINGALE_ALERT": red_flags.append(f"ตรวจพบการเร่ง Lot หลังแพ้ (หลังแพ้/หลังชนะ = {al_ratio:.2f}×, Step หลังแพ้ = {mean_loss_step:.2f}×, Max/Min = {lot_ratio:.1f}×) เสี่ยงพอร์ตแตก!")
    if largest_win_share > 35: red_flags.append(f"พึ่งพาไม้ชนะใหญ่สุดมากเกินไป ({largest_win_share:.1f}% ของกำไรสุทธิ)")
    if oos_decay_pct > 50: red_flags.append(f"OOS Decay สูง ({oos_decay_pct:.1f}%): IS Sharpe {is_sr:.2f} → OOS {oos_sr:.2f}")
    if dsr_pct < 50: red_flags.append(f"DSR ต่ำ ({dsr_pct:.1f}% < 50%) — เสี่ยง overfitting เมื่อลอง {trials} รอบ")
    if mc_p95_mdd > 35: red_flags.append(f"Monte Carlo P95 MaxDD สูง ({mc_p95_mdd:.1f}%) ควรลด Risk/Lot")
    if cost_drag_pct > 30: red_flags.append(f"ต้นทุนค่าคอม+สวอปกินกำไรขั้นต้น {cost_drag_pct:.1f}%")
    if not stress_ladder[2]["survives"]: red_flags.append("ไม่ผ่าน Double Cost Stress (2×) — edge บางต่อ slippage/spread")

    # Pre-formatted 45+ Scorecard Rows
    def _st(ok: bool, warn: bool = False) -> str:
        return "PASS" if ok else ("WARN" if warn else "FAIL")

    scorecard_rows = [
        {"category": "Return & Ratios", "metric": "Net Profit", "value_str": f"${net_profit:,.2f}", "benchmark": "> $0", "status": _st(net_profit > 0), "note_th": "กำไรสุทธิหลังหักค่าคอม สวอป และ Extra Cost"},
        {"category": "Return & Ratios", "metric": "Total Return %", "value_str": f"{total_return_pct:+.2f}%", "benchmark": "> 0%", "status": _st(total_return_pct > 0), "note_th": "ผลตอบแทนรวมเทียบเงินฝากเริ่มต้น"},
        {"category": "Return & Ratios", "metric": "CAGR %", "value_str": f"{cagr_pct:+.2f}%", "benchmark": "> 10%", "status": _st(cagr_pct >= 10, cagr_pct > 0), "note_th": "ผลตอบแทนทบต้นเฉลี่ยต่อปี"},
        {"category": "Return & Ratios", "metric": "Annualized Volatility", "value_str": f"{ann_vol_pct:.2f}%", "benchmark": "< 25%", "status": "INFO", "note_th": "ความผันผวนต่อปีจากผลตอบแทนรายวัน"},
        {"category": "Return & Ratios", "metric": "Sharpe Ratio", "value_str": f"{sharpe:.2f}", "benchmark": "≥ 1.00", "status": _st(sharpe >= 1.0, sharpe >= 0.5), "note_th": "ผลตอบแทนต่อความเสี่ยงรวม"},
        {"category": "Return & Ratios", "metric": "Sortino Ratio", "value_str": f"{sortino:.2f}", "benchmark": "≥ 1.30", "status": _st(sortino >= 1.3, sortino >= 0.7), "note_th": "วัดความเสี่ยงเฉพาะฝั่งขาดทุน"},
        {"category": "Return & Ratios", "metric": "Calmar Ratio", "value_str": f"{calmar:.2f}", "benchmark": "≥ 0.80", "status": _st(calmar >= 0.8, calmar >= 0.35), "note_th": "CAGR หาร |MaxDD|"},
        {"category": "Return & Ratios", "metric": "Recovery Factor", "value_str": f"{recovery_factor:.2f}", "benchmark": "≥ 2.00", "status": _st(recovery_factor >= 2.0, recovery_factor >= 1.0), "note_th": "กำไรสุทธิ ÷ Drawdown สูงสุด ($)"},
        {"category": "Return & Ratios", "metric": "Omega Ratio", "value_str": f"{omega_ratio:.2f}", "benchmark": "≥ 1.30", "status": _st(omega_ratio >= 1.3, omega_ratio >= 1.05), "note_th": "อัตราส่วนกำไรสะสม ÷ ขาดทุนสะสม"},
        {"category": "Return & Ratios", "metric": "Gain-to-Pain Ratio", "value_str": f"{gain_to_pain:.2f}", "benchmark": "≥ 1.00", "status": _st(gain_to_pain >= 1.0, gain_to_pain >= 0.3), "note_th": "Schwager Gain-to-Pain"},
        {"category": "Return & Ratios", "metric": "Ulcer Index", "value_str": f"{ulcer_index:.2f}", "benchmark": "< 10.0", "status": _st(ulcer_index < 10, ulcer_index < 18), "note_th": "วัดความลึก+ระยะเวลาที่ติดดอย"},
        {"category": "Return & Ratios", "metric": "Martin Ratio (UPI)", "value_str": f"{martin_upi:.2f}", "benchmark": "≥ 1.50", "status": _st(martin_upi >= 1.5, martin_upi >= 0.5), "note_th": "CAGR ÷ Ulcer Index"},
        {"category": "Return & Ratios", "metric": "K-Ratio", "value_str": f"{k_ratio:.2f}", "benchmark": "≥ 1.00", "status": _st(k_ratio >= 1.0, k_ratio >= 0.4), "note_th": "ความสม่ำเสมอของความชัน log-equity"},
        {"category": "Return & Ratios", "metric": "Equity Curve R²", "value_str": f"{eq_r2:.3f}", "benchmark": "≥ 0.80", "status": _st(eq_r2 >= 0.80, eq_r2 >= 0.55), "note_th": "ความตรงสวยของเส้นพอร์ต"},
        {"category": "Return & Ratios", "metric": f"SQN ({sqn_grade})", "value_str": f"{sqn:.2f}", "benchmark": "≥ 2.00", "status": _st(sqn >= 2.0, sqn >= 1.6), "note_th": "Van Tharp System Quality Number"},
        {"category": "Drawdown & Tail", "metric": "Max Drawdown ($ / %)", "value_str": f"${dd_abs_max:,.2f} ({max_dd_pct:.2f}%)", "benchmark": "> -25%", "status": _st(max_dd_pct >= -25, max_dd_pct >= -40), "note_th": "ย่อลึกสุดจากยอด High-Water Mark"},
        {"category": "Drawdown & Tail", "metric": "Average Drawdown %", "value_str": f"{avg_dd_pct:.2f}%", "benchmark": "> -8%", "status": _st(avg_dd_pct >= -8, avg_dd_pct >= -15), "note_th": "ระดับติดดอยเฉลี่ยตลอดช่วง"},
        {"category": "Drawdown & Tail", "metric": "Max DD Duration (days)", "value_str": f"{max_dd_dur_days} d", "benchmark": "< 180 d", "status": _st(max_dd_dur_days < 180, max_dd_dur_days < 365), "note_th": "ช่วงติดดอยนานสุด"},
        {"category": "Drawdown & Tail", "metric": "Longest Stagnation", "value_str": f"{longest_stag_days} d", "benchmark": "< 180 d", "status": _st(longest_stag_days < 180, longest_stag_days < 365), "note_th": "ช่วงไม่ทำ New High นานสุด"},
        {"category": "Drawdown & Tail", "metric": "Time in Drawdown %", "value_str": f"{time_in_dd_pct:.1f}%", "benchmark": "< 70%", "status": _st(time_in_dd_pct < 70, time_in_dd_pct < 85), "note_th": "สัดส่วนไม้ที่อยู่ต่ำกว่า HWM"},
        {"category": "Drawdown & Tail", "metric": "Daily VaR 95% / 99%", "value_str": f"{daily_var95_pct:.2f}% / {daily_var99_pct:.2f}%", "benchmark": "Info", "status": "INFO", "note_th": "ขาดทุนรายวันที่เปอร์เซ็นไทล์ 5% และ 1%"},
        {"category": "Drawdown & Tail", "metric": "Daily CVaR 95% / 99%", "value_str": f"{daily_cvar95_pct:.2f}% / {daily_cvar99_pct:.2f}%", "benchmark": "Info", "status": "INFO", "note_th": "Expected Shortfall เฉลี่ยช่วงหางร้าย"},
        {"category": "Drawdown & Tail", "metric": "Cornish-Fisher VaR 95%", "value_str": f"{cf_var95_pct:.2f}%", "benchmark": "Info", "status": "INFO", "note_th": "VaR ปรับแก้ความเบ้ (Skew) และความโด่ง (Kurt)"},
        {"category": "Drawdown & Tail", "metric": "Daily Skewness / Excess Kurt", "value_str": f"{skew_d:+.2f} / {kurt_d:+.2f}", "benchmark": "Skew > 0", "status": _st(skew_d >= 0, skew_d >= -0.8), "note_th": "เบ้บวกคือมีโอกาสกำไรกระโดดมากกว่าพัง"},
        {"category": "Drawdown & Tail", "metric": "Tail Ratio (P95 / |P5|)", "value_str": f"{tail_ratio:.2f}", "benchmark": "≥ 1.00", "status": _st(tail_ratio >= 1.0, tail_ratio >= 0.75), "note_th": "ขนาดวันชนะแรง ÷ วันแพ้แรง"},
        {"category": "Drawdown & Tail", "metric": "Hill Tail Index (α)", "value_str": f"{hill_alpha:.2f}", "benchmark": "≥ 3.00", "status": _st(hill_alpha >= 3.0, hill_alpha >= 2.2), "note_th": "ยิ่งต่ำหางยิ่งอ้วน (α<2 ความแปรปรวนอนันต์)"},
        {"category": "Drawdown & Tail", "metric": "ACI Conformal 95% Cov", "value_str": f"{aci_cov95_pct:.1f}% (±{next_band_pct:.2f}%)", "benchmark": "~95%", "status": _st(91.0 <= aci_cov95_pct <= 98.5, True), "note_th": "ความแม่นยำกรอบความเสี่ยงแบบปรับตัวสด"},
        {"category": "Trade Edge & Sizing", "metric": "Total Trades (W / L / BE)", "value_str": f"{N} ({len(wins_l)} / {len(losses_l)} / {be_cnt})", "benchmark": "≥ 100", "status": _st(N >= 100, N >= 30), "note_th": "จำนวนตัวอย่างปิดจริง"},
        {"category": "Trade Edge & Sizing", "metric": "Win Rate %", "value_str": f"{win_rate*100:.1f}%", "benchmark": "> 40%", "status": _st(win_rate >= 0.45, win_rate >= 0.30), "note_th": "อัตราชนะสุทธิหลังต้นทุน"},
        {"category": "Trade Edge & Sizing", "metric": "Profit Factor", "value_str": f"{pf:.2f}", "benchmark": "≥ 1.40", "status": _st(pf >= 1.4, pf >= 1.1), "note_th": f"Gross Profit ÷ |Gross Loss| (Eq-weighted PF = {pf_eq_weighted:.2f})" if is_compounding else "Gross Profit ÷ |Gross Loss|"},
        {"category": "Trade Edge & Sizing", "metric": "Payoff Ratio (AvgW / AvgL)", "value_str": f"{payoff_eff:.2f}", "benchmark": "≥ 1.20", "status": _st(payoff_eff >= 1.2, payoff_eff >= 0.8), "note_th": f"Avg Win +{avg_win_r*100:.2f}% ÷ Avg Loss -{avg_loss_r*100:.2f}% (% Equity)" if is_compounding else "อัตราส่วนกำไรต่อขาดทุนเฉลี่ย"},
        {"category": "Trade Edge & Sizing", "metric": "Expectancy (% / $)" if is_compounding else "Expectancy ($ / %)", "value_str": f"{expectancy_pct:+.3f}%/ไม้ (${expectancy_usd:,.2f})" if is_compounding else f"${expectancy_usd:,.2f} ({expectancy_pct:+.3f}%)", "benchmark": "> 0%" if is_compounding else "> $0", "status": _st(expectancy_pct > 0) if is_compounding else _st(expectancy_usd > 0), "note_th": "ค่าคาดหวังต่อ 1 ไม้ (%-return เฉลี่ยเทียบ Balance ณ ขณะเทรด)" if is_compounding else "ค่าคาดหวังต่อ 1 ไม้เทรด"},
        {"category": "Trade Edge & Sizing", "metric": "Largest Win Share %", "value_str": f"{largest_win_share:.1f}% log-share (+{best_win_eq_pct:.2f}% Eq)" if is_compounding else f"${largest_win:,.2f} ({largest_win_share:.1f}%)", "benchmark": "< 35%", "status": _st(largest_win_share <= 35, largest_win_share <= 55), "note_th": f"สัดส่วนการโตทบต้นจากไม้ชนะดีสุด (ไม้ $ สูงสุด = ${largest_win:,.0f})" if is_compounding else "สัดส่วนกำไรจากไม้โชคดีที่สุด"},
        {"category": "Trade Edge & Sizing", "metric": "Largest Loss (% Equity)" if is_compounding else "Largest Loss (% Deposit)", "value_str": f"-{worst_loss_eq_pct:.2f}% Eq (${largest_loss:,.0f})" if is_compounding else f"${largest_loss:,.2f} ({largest_loss_eff_pct:.2f}%)", "benchmark": "< 5%", "status": _st(largest_loss_eff_pct <= 5, largest_loss_eff_pct <= 10), "note_th": f"ขาดทุนหนักสุดต่อ 1 ไม้เทียบ Balance ณ ขณะเทรด (ไม้ $ สูงสุด = -{largest_loss_at_bal_pct:.2f}% Eq)" if is_compounding else "ไม้ขาดทุนหนักสุดเทียบทุนเริ่มต้น"},
        {"category": "Trade Edge & Sizing", "metric": "Max Consec Wins / Losses", "value_str": f"{max_cw} / {max_cl}", "benchmark": "L ≤ 10", "status": _st(max_cl <= 8, max_cl <= 14), "note_th": "สถิติชนะ/แพ้ติดกันสูงสุด"},
        {"category": "Trade Edge & Sizing", "metric": "Kelly Full / Half %", "value_str": f"{kelly_full_pct:.1f}% / {kelly_full_pct*0.5:.1f}%", "benchmark": "> 0%", "status": _st(kelly_full_pct > 0), "note_th": "แนะนำใช้ไม่เกิน 1/4–1/2 Kelly"},
        {"category": "Trade Edge & Sizing", "metric": "Cost Drag (% Gross Profit)", "value_str": f"{cost_drag_pct:.1f}% (${total_cost:,.2f})", "benchmark": "< 25%", "status": _st(cost_drag_pct < 25, cost_drag_pct < 40), "note_th": "ภาระค่าคอม+สวอปเทียบกำไรขั้นต้น"},
        {"category": "Trade Edge & Sizing", "metric": "Avg / Median Hold (hrs)", "value_str": f"{statistics.fmean(holds):.1f}h / {statistics.median(holds):.1f}h", "benchmark": "Info", "status": "INFO", "note_th": "ระยะเวลาถือออเดอร์เฉลี่ย"},
        {"category": "Trade Edge & Sizing", "metric": "Lot Sizing Style", "value_str": f"{sizing_style} ({lot_ratio:.2f}×)", "benchmark": "No Martingale", "status": _st(sizing_style != "MARTINGALE_ALERT"), "note_th": f"Min {vols[0]} / Med {statistics.median(vols):.2f} / Max {vols[-1]} • หลังแพ้÷ชนะ {al_ratio:.2f}× • Corr {lot_bal_corr:.2f} • Stepหลังแพ้ {mean_loss_step:.2f}×"},
        {"category": "Stat & Overfitting", "metric": "PSR (Probabilistic Sharpe)", "value_str": f"{psr_pct:.1f}%", "benchmark": "≥ 95%", "status": _st(psr_pct >= 95, psr_pct >= 75), "note_th": "ความมั่นใจว่า SR > 0 ปรับ Skew/Kurt"},
        {"category": "Stat & Overfitting", "metric": f"DSR (Trials={trials})", "value_str": f"{dsr_pct:.1f}%", "benchmark": "≥ 50%", "status": _st(dsr_pct >= 50, dsr_pct >= 25), "note_th": "ลดทอน Sharpe ตามจำนวนรอบที่ลอง"},
        {"category": "Stat & Overfitting", "metric": "t-test (t / p-value)", "value_str": f"t={ttest_t:+.2f} (p={ttest_p:.4f})", "benchmark": "p < 0.05", "status": _st(ttest_p < 0.05 and ttest_t > 0, ttest_p < 0.15 and ttest_t > 0), "note_th": "ทดสอบนัยสำคัญค่าคาดหวัง > 0"},
        {"category": "Stat & Overfitting", "metric": "Bootstrap p-value (1,000×)", "value_str": f"{bootstrap_p:.4f}", "benchmark": "< 0.05", "status": _st(bootstrap_p < 0.05, bootstrap_p < 0.15), "note_th": "โอกาสที่สุ่มใหม่แล้วขาดทุน"},
        {"category": "Stat & Overfitting", "metric": "Runs Test / Lag-1 Autocorr", "value_str": f"z={runs_z:+.2f} (p={runs_p:.3f}) • r={lag1_ac:+.2f}", "benchmark": "p > 0.05", "status": "INFO", "note_th": "ตรวจการกระจุกตัวเป็นรอบแพ้/ชนะ"},
        {"category": "Stat & Overfitting", "metric": "IS vs OOS Sharpe (50/50)", "value_str": f"{is_sr:.2f} → {oos_sr:.2f} (Δ {oos_decay_pct:+.0f}%)", "benchmark": "Decay < 50%", "status": _st(oos_sr > 0 and oos_decay_pct <= 40, oos_sr > 0), "note_th": "เปรียบเทียบครึ่งแรก vs ครึ่งหลัง"},
        {"category": "Monte Carlo & Ruin", "metric": f"MC P5 / P50 / P95 Final", "value_str": f"${mc_p5_final:,.0f} / ${mc_p50_final:,.0f} / ${mc_p95_final:,.0f}", "benchmark": "P5 > Deposit", "status": _st(mc_p5_final > initial_deposit, mc_p50_final > initial_deposit), "note_th": f"ผลจำลอง {mc_n} เส้นทาง • {mc_mode} (Seed 42)"},
        {"category": "Monte Carlo & Ruin", "metric": "MC P50 / P95 / P99 MaxDD", "value_str": f"{mc_p50_mdd:.1f}% / {mc_p95_mdd:.1f}% / {mc_p99_mdd:.1f}%", "benchmark": "P95 ≤ 30%", "status": _st(mc_p95_mdd <= 30, mc_p95_mdd <= 45), "note_th": f"Worst-case DD ({mc_mode} • Stop-Out/NBP Cap 0–100%)"},
        {"category": "Monte Carlo & Ruin", "metric": "MC Ruin 25% / 50%", "value_str": f"{mc_ruin25_pct:.1f}% / {mc_ruin50_pct:.1f}%", "benchmark": "50% < 1%", "status": _st(mc_ruin50_pct < 1.0, mc_ruin50_pct < 5.0), "note_th": f"Analytical RoR(50%) = {ror_50:.2f}% • {mc_mode}"},
    ]

    # Auto-detect multi-symbol single report & build multi_asset block when not pre-supplied
    multi_asset_block = extra_multi_asset
    if multi_asset_block is None:
        uniq_syms = sorted({t["symbol"] for t in trades if t.get("symbol")})
        if len(uniq_syms) >= 2:
            multi_asset_block = _auto_multi_asset_from_single_trades(
                trades=trades,
                adj_pnls=adj_pnls,
                bals=bals,
                trade_rets=trade_rets,
                initial_deposit=initial_deposit,
                is_compounding=is_compounding,
                ann_factor=ann_factor,
                leverage=200.0,
            )

    if multi_asset_block:
        dr_v = float(multi_asset_block.get("diversification_ratio") or 1.0)
        spike_v = float(multi_asset_block.get("crisis_corr_spike") or 0.0)
        min_ml = float((multi_asset_block.get("exposure") or {}).get("min_margin_level_pct") or 99999.0)
        if dr_v >= 1.15:
            strengths.append(f"Diversification Ratio {dr_v:.2f}× — การรวมหลายสินทรัพย์ช่วยลดความเสี่ยงได้จริง")
        if spike_v >= 0.20:
            red_flags.append(f"Crisis-Tail Correlation Spike +{spike_v:.2f} — สินทรัพย์ไหลพร้อมกันช่วงตลาดลงแรง")
        if min_ml < 150.0:
            red_flags.append(f"Margin Level ต่ำสุด {min_ml:.0f}% (< 150%) เสี่ยงโดน Exness Margin Call/Stop-Out!")
        drags = [r["symbol"] for r in (multi_asset_block.get("contribution_table") or []) if r.get("verdict") == "DRAG"]
        if drags:
            red_flags.append(f"สินทรัพย์ที่ฉุดพอร์ต (LOO Sharpe < 0): {', '.join(drags)}")

    # Trades ledger (latest 300)
    ledger = []
    for t, p in list(zip(trades, adj_pnls))[-300:][::-1]:
        ledger.append({
            "idx": t["idx"],
            "open_time": t["open_time"],
            "close_time": t["close_time"],
            "symbol": t["symbol"],
            "side": t["side"],
            "volume": t["volume"],
            "open_price": t["open_price"],
            "close_price": t["close_price"],
            "commission": t["commission"],
            "swap": t["swap"],
            "net_pnl": round(p, 2),
            "balance": t["balance"],
            "hold_hrs": t["hold_hrs"],
            "comment": t["comment"],
        })

    return _sanitize({
        "meta": {
            "filename": filename,
            "format_detected": fmt,
            "is_demo": is_demo,
            "expert": meta.get("expert") or "MT5 Expert Advisor",
            "symbol": meta.get("symbol") or "UNKNOWN",
            "chart_symbol": meta.get("chart_symbol") or meta.get("symbol") or "UNKNOWN",
            "symbols_found": meta.get("symbols_found") or sorted({t["symbol"] for t in trades if t.get("symbol")}),
            "period": meta.get("period") or "-",
            "currency": meta.get("currency") or "USD",
            "initial_deposit": round(initial_deposit, 2),
            "final_balance": round(final_balance, 2),
            "start_date": start_dt.strftime("%Y-%m-%d"),
            "end_date": end_dt.strftime("%Y-%m-%d"),
            "calendar_days": cal_days,
            "trading_days": len(d_dates),
            "ann_factor": int(ann_factor),
            "mt5_reported_equity_dd_abs": meta.get("mt5_equity_dd_abs"),
            "mt5_reported_equity_dd_pct": meta.get("mt5_equity_dd_pct"),
            "total_deals_parsed": raw_deals_count,
            "closed_trades": N,
            "n_trials": trials,
            "mc_paths": mc_n,
            "extra_cost_per_lot": round(extra_cost_per_lot, 2),
        },
        "grade": {
            "score": score,
            "letter": letter,
            "verdict": "INSTITUTIONAL_READY" if score >= 75 else ("NEEDS_TUNING" if score >= 52 else "HIGH_RISK_REVISE"),
        },
        "diagnostics": {
            "strengths": strengths,
            "red_flags": red_flags,
        },
        "metrics": {
            "net_profit": round(net_profit, 2),
            "total_return_pct": round(total_return_pct, 2),
            "cagr_pct": round(cagr_pct, 2),
            "gross_profit": round(gross_profit, 2),
            "gross_loss": round(-gross_loss, 2),
            "total_commission": round(total_comm, 2),
            "total_swap": round(total_swap, 2),
            "total_cost": round(total_cost, 2),
            "cost_drag_pct_gross": round(cost_drag_pct, 2),
            "ann_vol_pct": round(ann_vol_pct, 2),
            "sharpe": round(sharpe, 2),
            "sortino": round(sortino, 2),
            "calmar": round(calmar, 2),
            "recovery_factor": round(recovery_factor, 2),
            "omega_ratio": round(omega_ratio, 2),
            "gain_to_pain": round(gain_to_pain, 2),
            "ulcer_index": round(ulcer_index, 2),
            "martin_upi": round(martin_upi, 2),
            "k_ratio": round(k_ratio, 2),
            "equity_r2": round(eq_r2, 3),
            "sqn": round(sqn, 2),
            "sqn_grade": sqn_grade,
            "max_dd_abs": round(dd_abs_max, 2),
            "max_dd_pct": round(max_dd_pct, 2),
            "avg_dd_pct": round(avg_dd_pct, 2),
            "max_dd_duration_days": max_dd_dur_days,
            "longest_stagnation_days": longest_stag_days,
            "time_in_dd_pct": round(time_in_dd_pct, 1),
            "daily_var95_pct": round(daily_var95_pct, 2),
            "daily_var99_pct": round(daily_var99_pct, 2),
            "daily_cvar95_pct": round(daily_cvar95_pct, 2),
            "daily_cvar99_pct": round(daily_cvar99_pct, 2),
            "cf_var95_pct": round(cf_var95_pct, 2),
            "daily_skew": round(skew_d, 2),
            "daily_kurtosis": round(kurt_d, 2),
            "tail_ratio": round(tail_ratio, 2),
            "hill_alpha": round(hill_alpha, 2),
            "aci_cov95_pct": round(aci_cov95_pct, 1),
            "aci_next_band_pct": round(next_band_pct, 2),
            "total_trades": N,
            "wins": len(wins_l),
            "losses": len(losses_l),
            "breakevens": be_cnt,
            "win_rate_pct": round(win_rate * 100.0, 1),
            "profit_factor": round(pf, 2),
            "pf_eq_weighted": round(pf_eq_weighted, 2),
            "payoff_ratio": round(payoff_eff, 2),
            "expectancy_usd": round(expectancy_usd, 2),
            "expectancy_pct": round(expectancy_pct, 3),
            "avg_win_usd": round(avg_win, 2),
            "avg_loss_usd": round(-avg_loss, 2),
            "avg_win_pct": round(avg_win_r * 100.0, 3),
            "avg_loss_pct": round(-avg_loss_r * 100.0, 3),
            "largest_win_usd": round(largest_win, 2),
            "largest_win_share_pct": round(largest_win_share, 1),
            "largest_loss_usd": round(largest_loss, 2),
            "largest_loss_deposit_pct": round(largest_loss_eff_pct, 2),
            "largest_loss_equity_pct": round(worst_loss_eq_pct, 2),
            "best_win_equity_pct": round(best_win_eq_pct, 2),
            "max_consec_wins": max_cw,
            "max_consec_losses": max_cl,
            "kelly_full_pct": round(kelly_full_pct, 1),
            "kelly_half_pct": round(kelly_full_pct * 0.5, 1),
            "risk_of_ruin_50_pct": round(ror_50, 2),
            "avg_hold_hours": round(statistics.fmean(holds), 1),
            "median_hold_hours": round(statistics.median(holds), 1),
            "min_lot": round(vols[0], 3),
            "median_lot": round(statistics.median(vols), 3),
            "max_lot": round(vols[-1], 3),
            "lot_ratio_max_min": round(lot_ratio, 2),
            "after_loss_lot_ratio": round(al_ratio, 2),
            "lot_bal_corr": round(lot_bal_corr, 3),
            "mean_loss_step": round(mean_loss_step, 3),
            "sizing_style": sizing_style,
            "mc_mode": mc_mode,
            "psr_pct": round(psr_pct, 1),
            "dsr_pct": round(dsr_pct, 1),
            "ttest_t": round(ttest_t, 2),
            "ttest_p": round(ttest_p, 4),
            "bootstrap_p": round(bootstrap_p, 4),
            "lag1_autocorr": round(lag1_ac, 3),
            "runs_z": round(runs_z, 2),
            "runs_p": round(runs_p, 4),
            "is_sharpe": round(is_sr, 2),
            "oos_sharpe": round(oos_sr, 2),
            "is_pf": round(is_pf, 2),
            "oos_pf": round(oos_pf, 2),
            "is_win_rate_pct": round(is_wr, 1),
            "oos_win_rate_pct": round(oos_wr, 1),
            "oos_decay_pct": round(oos_decay_pct, 1),
            "mc_paths": mc_n,
            "mc_p5_final": round(mc_p5_final, 2),
            "mc_p50_final": round(mc_p50_final, 2),
            "mc_p95_final": round(mc_p95_final, 2),
            "mc_p50_mdd_pct": round(mc_p50_mdd, 2),
            "mc_p95_mdd_pct": round(mc_p95_mdd, 2),
            "mc_p99_mdd_pct": round(mc_p99_mdd, 2),
            "mc_ruin_25_pct": round(mc_ruin25_pct, 2),
            "mc_ruin_50_pct": round(mc_ruin50_pct, 2),
            "mc_prob_profit_pct": round(mc_prob_profit, 1),
            "stress_ladder": stress_ladder,
        },
        "scorecard_rows": scorecard_rows,
        "charts": {
            "equity_dd": equity_dd,
            "monthly_heatmap": {
                "years": [str(y) for y in years_list],
                "months": ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
                "cells": heat_cells,
                "ytd_by_year": ytd_by_year,
            },
            "yearly_table": yearly_table,
            "pnl_hist": {"labels": plabels, "counts": pcounts, "is_pos": pis_pos, "mean_pnl": hist_mean, "var95_pnl": round(var95_pnl, 2), "unit": hist_unit},
            "hourly": {
                "hours": [f"{h:02d}h" for h in range(24)],
                "net_pnl": [round(x, 2) for x in h_pnl],
                "trades": h_cnt,
                "win_rate_pct": [round(h_win[h] / h_cnt[h] * 100.0, 1) if h_cnt[h] else 0.0 for h in range(24)],
            },
            "dow": {
                "days": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"],
                "net_pnl": [round(x, 2) for x in dow_pnl],
                "trades": dow_cnt,
                "win_rate_pct": [round(dow_win[d] / dow_cnt[d] * 100.0, 1) if dow_cnt[d] else 0.0 for d in range(7)],
            },
            "long_short": long_short,
            "top_best_trades": top_best,
            "top_worst_trades": top_worst,
            "mc_fan": {
                "steps": [f"{mc_step_prefix}{i+1}" for i in chk_idx],
                "actual": [round(mc_actual_curve[i], 2) for i in chk_idx],
                "p5": fan_p5, "p25": fan_p25, "p50": fan_p50, "p75": fan_p75, "p95": fan_p95,
            },
            "mc_dd_hist": {"labels": dd_labels, "counts": dd_counts},
            "rolling": {"window": r_win, "trade_idx": roll_idx, "dates": roll_dates, "roll_sharpe": roll_sr, "roll_wr_pct": roll_wr, "roll_pf": roll_pf},
            "is_oos_stress": {
                "is_sharpe": round(is_sr, 2),
                "oos_sharpe": round(oos_sr, 2),
                "is_pf": round(is_pf, 2),
                "oos_pf": round(oos_pf, 2),
                "stress_labels": [r["label"].split(" ")[0] for r in stress_ladder],
                "stress_net_profit": [r["net_profit"] for r in stress_ladder],
                "stress_pf": [r["profit_factor"] for r in stress_ladder],
            },
        },
        "trades_ledger": ledger,
        "multi_asset": multi_asset_block,
    })


def analyze_mt5_report_bytes(
    raw_bytes: bytes,
    filename: str = "report.xlsx",
    n_trials: int = 20,
    mc_paths: int = 1000,
    extra_cost_per_lot: float = 0.0,
    is_demo: bool = False,
) -> dict[str, Any]:
    if not raw_bytes:
        raise ValueError("ไฟล์ว่างเปล่า")
    if len(raw_bytes) > 4 * 1024 * 1024:
        raise ValueError("ขนาดไฟล์เกิน 4 MB")
    rows, fmt = _parse_any_rows(raw_bytes, filename)
    meta = _extract_metadata(rows)
    trades, initial_deposit, raw_deals = _extract_trades(rows, meta)
    all_syms = meta.get("symbols_found") or [str(meta.get("symbol") or "")]
    ann_factor = 365.0 if any(_is_crypto_symbol(s) for s in all_syms) else 252.0
    return _compute_stats_from_trades(
        trades=trades,
        initial_deposit=initial_deposit,
        ann_factor=ann_factor,
        n_trials=n_trials,
        mc_paths=mc_paths,
        extra_cost_per_lot=float(extra_cost_per_lot or 0.0),
        meta=meta,
        fmt=fmt,
        filename=filename,
        raw_deals_count=raw_deals,
        is_demo=is_demo,
    )


# ---------------------------------------------------------------------------
# Pure-Stdlib Minimal OpenXML `.xlsx` Writer (Demo + Thai Sample Verification)
# ---------------------------------------------------------------------------
def _xml_esc(s: str) -> str:
    return (
        str(s)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def _col_letter(idx: int) -> str:
    out = ""
    n = idx + 1
    while n > 0:
        n, rem = divmod(n - 1, 26)
        out = chr(65 + rem) + out
    return out


def _build_xlsx_from_rows(rows: list[list[Any]]) -> bytes:
    sheet_lines = ['<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
                   '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>']
    for r_i, row in enumerate(rows, 1):
        sheet_lines.append(f'<row r="{r_i}">')
        for c_i, val in enumerate(row):
            if val is None or val == "":
                continue
            ref = f"{_col_letter(c_i)}{r_i}"
            if isinstance(val, (int, float)) and not isinstance(val, bool) and math.isfinite(float(val)):
                sheet_lines.append(f'<c r="{ref}"><v>{val}</v></c>')
            else:
                sheet_lines.append(f'<c r="{ref}" t="inlineStr"><is><t>{_xml_esc(str(val))}</t></is></c>')
        sheet_lines.append("</row>")
    sheet_lines.append("</sheetData></worksheet>")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
            '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
            '</Types>')
        zf.writestr("_rels/.rels",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
            '</Relationships>')
        zf.writestr("xl/workbook.xml",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
            '<sheets><sheet name="ReportTester" sheetId="1" r:id="rId1"/></sheets></workbook>')
        zf.writestr("xl/_rels/workbook.xml.rels",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>'
            '</Relationships>')
        zf.writestr("xl/worksheets/sheet1.xml", "".join(sheet_lines))
    return buf.getvalue()


def build_demo_mt5_xlsx_bytes(thai: bool = False) -> bytes:
    """Generate a realistic multi-year MT5 Strategy Tester `.xlsx` report in memory."""
    rng = random.Random(202612)
    deposit = 10000.0
    bal = deposit
    if thai:
        rows: list[list[Any]] = [
            ["รายงาน Strategy Tester (ตัวอย่างภาษาไทย)"],
            ["เอ็กซ์เปิร์ท", "AlphaVault_XAUUSD_Trend_v3"],
            ["สัญลักษณ์", "XAUUSD"],
            ["ช่วงเวลา", "H2 (2023.01.02 - 2026.12.20)"],
            ["เงินฝากเริ่มต้น", "10 000.00"],
            ["Drawdown สูงสุดของอิควิตี้", "1 420.50 (11.20%)"],
            [""],
            ["ดีล"],
            ["เวลา", "ดีล", "สัญลักษณ์", "ประเภท", "ทิศทาง", "ปริมาณ", "ราคา", "คำสั่ง", "ค่าคอมมิชชั่น", "สวอป", "กำไร", "ยอดคงเหลือ", "ความคิดเห็น"],
            ["2023.01.02 00:00:00", 1, "", "balance", "", "", "", "", 0.0, 0.0, deposit, f"{deposit:,.2f}".replace(",", " "), "initial"],
        ]
    else:
        rows = [
            ["Strategy Tester Report"],
            ["Expert", "AlphaVault_XAUUSD_Trend_v3"],
            ["Symbol", "XAUUSD"],
            ["Period", "H2 (2023.01.02 - 2026.12.20)"],
            ["Initial Deposit", "10 000.00"],
            ["Equity Drawdown Maximal", "1 420.50 (11.20%)"],
            [""],
            ["Deals"],
            ["Time", "Deal", "Symbol", "Type", "Direction", "Volume", "Price", "Order", "Commission", "Swap", "Profit", "Balance", "Comment"],
            ["2023.01.02 00:00:00", 1, "", "balance", "", "", "", "", 0.0, 0.0, deposit, deposit, "initial"],
        ]

    cur_dt = datetime(2023, 1, 5, 8, 0, 0)
    deal_id = 2
    price = 1835.0
    for i in range(215):
        cur_dt += timedelta(days=rng.randint(3, 9), hours=rng.randint(1, 14))
        if cur_dt.weekday() >= 5:
            cur_dt += timedelta(days=2)
        hold_h = rng.randint(6, 72)
        exit_dt = cur_dt + timedelta(hours=hold_h)
        side = "buy" if rng.random() < 0.58 else "sell"
        lot = round(rng.choice([0.05, 0.08, 0.10, 0.12, 0.15]) * (1.0 + max(0.0, (bal - deposit) / 25000.0)), 2)
        is_win = rng.random() < 0.49
        pnl = round(rng.uniform(110.0, 520.0) if is_win else -rng.uniform(70.0, 240.0), 2)
        comm_in = round(-3.5 * lot, 2)
        comm_out = round(-3.5 * lot, 2)
        swap = round(-rng.uniform(0.0, 4.5) * lot * (hold_h / 24.0), 2)
        move = rng.uniform(4.0, 32.0) * (1.0 if (is_win == (side == "buy")) else -1.0)
        entry_px = round(price, 2)
        exit_px = round(max(1500.0, price + move), 2)
        price = exit_px
        bal_after_in = round(bal + comm_in, 2)
        bal = round(bal_after_in + pnl + comm_out + swap, 2)
        in_lbl = "เข้า" if thai else "in"
        out_lbl = "ออก" if thai else "out"
        exit_side = "sell" if side == "buy" else "buy"
        if thai:
            fmt_p = f"{pnl:,.2f}".replace(",", " ")
            fmt_b = f"{bal:,.2f}".replace(",", " ")
            # Mix Excel serial date occasionally to prove serial parser works
            in_time_val: Any = round((cur_dt - _EXCEL_EPOCH).total_seconds() / 86400.0, 6) if i % 10 == 0 else cur_dt.strftime("%Y.%m.%d %H:%M:%S")
            rows.append([in_time_val, deal_id, "XAUUSD", side, in_lbl, lot, entry_px, deal_id, comm_in, 0.0, 0.0, bal_after_in, "AV_E1"])
            deal_id += 1
            rows.append([exit_dt.strftime("%Y.%m.%d %H:%M:%S"), deal_id, "XAUUSD", exit_side, out_lbl, lot, exit_px, deal_id, comm_out, swap, fmt_p, fmt_b, "tp" if is_win else "sl"])
        else:
            rows.append([cur_dt.strftime("%Y.%m.%d %H:%M:%S"), deal_id, "XAUUSD", side, in_lbl, lot, entry_px, deal_id, comm_in, 0.0, 0.0, bal_after_in, "AV_E1"])
            deal_id += 1
            rows.append([exit_dt.strftime("%Y.%m.%d %H:%M:%S"), deal_id, "XAUUSD", exit_side, out_lbl, lot, exit_px, deal_id, comm_out, swap, pnl, bal, "tp" if is_win else "sl"])
        deal_id += 1
    return _build_xlsx_from_rows(rows)


# ---------------------------------------------------------------------------
# Multi-Asset Portfolio Combiner, Correlation & Concurrent Margin Engine
# ---------------------------------------------------------------------------
def _contract_size_for_symbol(sym: str) -> tuple[float, str]:
    s = re.sub(r"[^A-Z0-9]", "", str(sym or "").upper())
    if s.startswith(("XAU", "GOLD")):
        return 100.0, "METAL"
    if s.startswith(("XAG", "SILVER")):
        return 5000.0, "METAL"
    if s.startswith(("BTC", "ETH", "SOL", "XRP", "BNB", "LTC", "DOGE")):
        return 1.0, "CRYPTO"
    if s.startswith(("USTEC", "NAS100", "US100", "US500", "SPX", "US30", "DE40", "GER40", "UK100", "JP225")):
        return 1.0, "INDEX"
    if s.startswith(("USOIL", "WTI", "XTI", "UKOIL", "XBR")):
        return 1000.0, "ENERGY"
    if s.startswith("USD"):
        return 100000.0, "FX_USD_BASE"
    return 100000.0, "FX"


def _estimate_margin_usd(sym: str, open_price: float, vol: float, leverage: float) -> float:
    cs, kind = _contract_size_for_symbol(sym)
    v = abs(float(vol or 0.0))
    px = float(open_price or 0.0)
    if kind == "FX_USD_BASE":
        notional = cs * v
    elif kind == "FX":
        notional = cs * (px if px > 0 else 1.0) * v
    else:
        notional = cs * max(px, 1.0) * v
    return notional / max(float(leverage or 200.0), 1.0)


def _pearson_corr(xs: list[float], ys: list[float]) -> float:
    n = len(xs)
    if n < 3 or n != len(ys):
        return 0.0
    mx = sum(xs) / n
    my = sum(ys) / n
    vx = sum((x - mx) ** 2 for x in xs)
    vy = sum((y - my) ** 2 for y in ys)
    if vx <= 1e-18 or vy <= 1e-18:
        return 0.0
    cov = sum((xs[i] - mx) * (ys[i] - my) for i in range(n))
    val = cov / math.sqrt(vx * vy)
    if not math.isfinite(val):
        return 0.0
    return max(-1.0, min(1.0, val))


def _solve_erc_weights(cov_mat: list[list[float]]) -> list[float]:
    m = len(cov_mat)
    if m <= 1:
        return [1.0] * m
    cov = [[float(cov_mat[i][j]) for j in range(m)] for i in range(m)]
    for i in range(m):
        cov[i][i] = max(cov[i][i], 1e-10) + 1e-9
    w = [1.0 / math.sqrt(max(cov[i][i], 1e-10)) for i in range(m)]
    sw0 = sum(w)
    if sw0 <= 1e-18 or not math.isfinite(sw0):
        return [1.0 / m] * m
    w = [x / sw0 for x in w]
    for _ in range(60):
        sw = [sum(cov[i][j] * w[j] for j in range(m)) for i in range(m)]
        rc = [w[i] * sw[i] for i in range(m)]
        tot_rc = sum(rc)
        if tot_rc <= 1e-18 or not math.isfinite(tot_rc):
            return [1.0 / m] * m
        target = tot_rc / float(m)
        nxt = [max(1e-4, w[i] * ((target / max(rc[i], 1e-12)) ** 0.5)) for i in range(m)]
        sn = sum(nxt)
        if sn <= 1e-18 or not math.isfinite(sn):
            return [1.0 / m] * m
        w = [x / sn for x in nxt]
    if any(not math.isfinite(x) for x in w):
        return [1.0 / m] * m
    return w


def _sweep_concurrent_exposure(events_trades: list[dict[str, Any]], leverage: float) -> dict[str, Any]:
    if not events_trades:
        return {
            "max_concurrent_positions": 0,
            "max_concurrent_assets": 0,
            "max_concurrent_lots": 0.0,
            "peak_lots_date": "-",
            "peak_margin_usd": 0.0,
            "peak_margin_pct_eq": 0.0,
            "min_margin_level_pct": 99999.0,
            "pct_trades_overlapping": 0.0,
            "timeline": {"dates": [], "open_positions": [], "open_assets": [], "open_lots": [], "margin_pct_eq": []},
        }
    events: list[tuple[datetime, int, int]] = []
    for tid, tr in enumerate(events_trades):
        odt = tr["open_dt"]
        cdt = tr["close_dt"]
        if cdt <= odt:
            cdt = odt + timedelta(seconds=1)
        events.append((odt, 1, tid))
        events.append((cdt, 0, tid))
    events.sort(key=lambda x: (x[0], x[1], x[2]))

    active_by_asset: dict[int, int] = defaultdict(int)
    active_tids: dict[int, int] = {}
    overlapped_tids: set[int] = set()
    active_pos = 0
    active_lots = 0.0
    active_margin = 0.0
    max_pos = 0
    max_assets = 0
    max_lots = 0.0
    peak_lots_date = "-"
    peak_margin_usd = 0.0
    peak_margin_pct_eq = 0.0
    min_margin_level_pct = 99999.0
    raw_tl: list[tuple[str, int, int, float, float]] = []

    for dt_ev, kind, tid in events:
        tr = events_trades[tid]
        ai = int(tr["asset_idx"])
        vol = float(tr["vol_port"])
        m_usd = float(tr["margin_usd"])
        eq = max(float(tr["pre_equity"]), 1.0)
        if kind == 1:
            # Check cross-asset overlap BEFORE adding self
            for other_tid, other_ai in active_tids.items():
                if other_ai != ai:
                    overlapped_tids.add(tid)
                    overlapped_tids.add(other_tid)
            active_tids[tid] = ai
            active_by_asset[ai] += 1
            active_pos += 1
            active_lots += vol
            active_margin += m_usd
            n_assets = sum(1 for cnt in active_by_asset.values() if cnt > 0)
            m_pct = min(999.9, (active_margin / eq) * 100.0)
            ml_pct = min(99999.0, (eq / active_margin) * 100.0) if active_margin > 1e-6 else 99999.0
            if active_pos > max_pos:
                max_pos = active_pos
            if n_assets > max_assets:
                max_assets = n_assets
            if active_lots > max_lots:
                max_lots = active_lots
                peak_lots_date = dt_ev.strftime("%Y-%m-%d")
            if active_margin > peak_margin_usd:
                peak_margin_usd = active_margin
            if m_pct > peak_margin_pct_eq:
                peak_margin_pct_eq = m_pct
            if ml_pct < min_margin_level_pct:
                min_margin_level_pct = ml_pct
            raw_tl.append((dt_ev.strftime("%Y-%m-%d"), active_pos, n_assets, round(active_lots, 3), round(m_pct, 1)))
        else:
            if tid in active_tids:
                del active_tids[tid]
            active_by_asset[ai] = max(0, active_by_asset[ai] - 1)
            active_pos = max(0, active_pos - 1)
            active_lots = max(0.0, active_lots - vol)
            active_margin = max(0.0, active_margin - m_usd)

    step = max(1, len(raw_tl) // 220)
    sampled = raw_tl[::step]
    if raw_tl and (not sampled or sampled[-1] != raw_tl[-1]):
        sampled.append(raw_tl[-1])
    pct_ov = (len(overlapped_tids) / float(len(events_trades))) * 100.0
    return {
        "max_concurrent_positions": int(max_pos),
        "max_concurrent_assets": int(max_assets),
        "max_concurrent_lots": round(max_lots, 3),
        "peak_lots_date": peak_lots_date,
        "peak_margin_usd": round(peak_margin_usd, 2),
        "peak_margin_pct_eq": round(peak_margin_pct_eq, 1),
        "min_margin_level_pct": round(min_margin_level_pct, 1),
        "pct_trades_overlapping": round(pct_ov, 1),
        "leverage": round(float(leverage), 0),
        "timeline": {
            "dates": [r[0] for r in sampled],
            "open_positions": [r[1] for r in sampled],
            "open_assets": [r[2] for r in sampled],
            "open_lots": [r[3] for r in sampled],
            "margin_pct_eq": [r[4] for r in sampled],
        },
    }


def _quick_daily_stats(daily_rets: list[float], ann_factor: float) -> tuple[float, float]:
    if len(daily_rets) < 3:
        return 0.0, 0.0
    mu = sum(daily_rets) / len(daily_rets)
    var = sum((r - mu) ** 2 for r in daily_rets) / max(len(daily_rets) - 1, 1)
    sd = math.sqrt(max(var, 1e-12))
    sr = (mu / sd) * math.sqrt(ann_factor) if sd > 1e-9 else 0.0
    vol_ann = sd * math.sqrt(ann_factor) * 100.0
    return sr, vol_ann


def _build_multi_asset_analytics(
    asset_specs: list[dict[str, Any]],
    all_dates: list[str],
    port_daily_rets: list[float],
    port_eq_by_date: dict[str, float],
    port_dd_by_date: dict[str, float],
    concurrent_exposure: dict[str, Any],
    shared_capital: float,
    combine_mode: str,
    weight_scheme: str,
    leverage: float,
    overlap_only: bool,
    ann_factor: float = 252.0,
) -> dict[str, Any]:
    M = len(asset_specs)
    T = len(all_dates)
    labels = [a["label"] for a in asset_specs]
    short_labels = [f"{a['symbol']} ({i+1})" if sum(1 for x in asset_specs if x["symbol"] == a["symbol"]) > 1 else a["symbol"] for i, a in enumerate(asset_specs)]
    w_norm = [float(a["weight_norm"]) for a in asset_specs]
    r_mat: list[list[float]] = []
    eq_curves: list[list[float]] = []
    dd_curves: list[list[float]] = []
    sa_rets_pct: list[float] = []
    sa_sharpes: list[float] = []
    sa_mdds_pct: list[float] = []

    for a in asset_specs:
        drm = a["daily_rets_map"]
        dpm = a["daily_pnls_map"]
        r_vec = [float(drm.get(d, 0.0)) for d in all_dates]
        r_mat.append(r_vec)
        b = shared_capital
        pk = b
        eq_c: list[float] = []
        dd_c: list[float] = []
        mdd_k = 0.0
        scale_f = shared_capital / max(float(a["initial_deposit"]), 1.0)
        for d in all_dates:
            if combine_mode == "compound":
                b *= max(0.0, 1.0 + float(drm.get(d, 0.0)))
                if not math.isfinite(b) or b > 1e18:
                    b = 1e18
            else:
                b = max(0.0, b + float(dpm.get(d, 0.0)) * scale_f)
            if b > pk:
                pk = b
            dd = max(-100.0, (b / pk - 1.0) * 100.0) if pk > 0 else -100.0
            if dd < mdd_k:
                mdd_k = dd
            eq_c.append(round(b, 2))
            dd_c.append(round(dd, 2))
        eq_curves.append(eq_c)
        dd_curves.append(dd_c)
        sa_rets_pct.append(((b / max(shared_capital, 1.0)) - 1.0) * 100.0)
        sr_k, _ = _quick_daily_stats(r_vec, ann_factor)
        sa_sharpes.append(sr_k)
        sa_mdds_pct.append(mdd_k)

    # Full-period overlap-aware pairwise correlation matrix
    corr_norm: list[list[float]] = [[1.0 if i == j else 0.0 for j in range(M)] for i in range(M)]
    pair_norm_vals: list[float] = []
    for i in range(M):
        for j in range(i + 1, M):
            ov_s = max(asset_specs[i]["start_date"], asset_specs[j]["start_date"])
            ov_e = min(asset_specs[i]["end_date"], asset_specs[j]["end_date"])
            idxs = [t for t, d in enumerate(all_dates) if ov_s <= d <= ov_e]
            if len(idxs) < 3:
                idxs = list(range(T))
            c = _pearson_corr([r_mat[i][t] for t in idxs], [r_mat[j][t] for t in idxs])
            corr_norm[i][j] = corr_norm[j][i] = round(c, 3)
            pair_norm_vals.append(c)
    avg_pair_corr = (sum(pair_norm_vals) / len(pair_norm_vals)) if pair_norm_vals else 0.0

    # Crisis-tail correlation matrix (worst 15% of portfolio days, min 10)
    tail_n = max(10, int(T * 0.15)) if T >= 67 else max(5, int(T * 0.25))
    tail_n = min(tail_n, T)
    tail_idxs = sorted(range(T), key=lambda t: port_daily_rets[t])[:tail_n]
    corr_crisis: list[list[float]] = [[1.0 if i == j else 0.0 for j in range(M)] for i in range(M)]
    pair_crisis_vals: list[float] = []
    for i in range(M):
        for j in range(i + 1, M):
            c = _pearson_corr([r_mat[i][t] for t in tail_idxs], [r_mat[j][t] for t in tail_idxs])
            corr_crisis[i][j] = corr_crisis[j][i] = round(c, 3)
            pair_crisis_vals.append(c)
    avg_crisis_corr = (sum(pair_crisis_vals) / len(pair_crisis_vals)) if pair_crisis_vals else 0.0
    crisis_spike = avg_crisis_corr - avg_pair_corr

    # Annualized covariance matrix, Diversification Ratio, ERC & Euler Risk Contrib
    means = [sum(r_mat[i]) / max(T, 1) for i in range(M)]
    cov_mat: list[list[float]] = [[0.0] * M for _ in range(M)]
    denom_c = max(T - 1, 1)
    for i in range(M):
        for j in range(i, M):
            cv = (sum((r_mat[i][t] - means[i]) * (r_mat[j][t] - means[j]) for t in range(T)) / denom_c) * ann_factor
            cov_mat[i][j] = cov_mat[j][i] = cv
    sw = [sum(cov_mat[i][j] * w_norm[j] for j in range(M)) for i in range(M)]
    var_p = max(sum(w_norm[i] * sw[i] for i in range(M)), 1e-12)
    sig_p = math.sqrt(var_p)
    sig_assets = [math.sqrt(max(cov_mat[i][i], 1e-12)) for i in range(M)]
    dr = sum(w_norm[i] * sig_assets[i] for i in range(M)) / max(sig_p, 1e-12)
    if not math.isfinite(dr):
        dr = 1.0
    erc_w = _solve_erc_weights(cov_mat)
    rc_pct = [(w_norm[i] * sw[i] / var_p) * 100.0 for i in range(M)]

    # Portfolio aligned daily Sharpe & LOO Marginal Sharpe Contribution
    sr_full, _ = _quick_daily_stats(port_daily_rets, ann_factor)
    tot_pnl_contrib = sum(float(a["pnl_contrib_usd"]) for a in asset_specs)
    tot_abs_pnl = sum(abs(float(a["pnl_contrib_usd"])) for a in asset_specs) or 1.0
    denom_pnl = tot_pnl_contrib if abs(tot_pnl_contrib) > 1e-6 else tot_abs_pnl

    # Worst joint loss day
    wj_idx = min(range(T), key=lambda t: port_daily_rets[t]) if T > 0 else 0
    worst_joint_day = {
        "date": all_dates[wj_idx] if T > 0 else "-",
        "portfolio_ret_pct": round(port_daily_rets[wj_idx] * 100.0, 2) if T > 0 else 0.0,
        "by_asset": [
            {"symbol": short_labels[i], "ret_pct": round(r_mat[i][wj_idx] * 100.0, 2) if T > 0 else 0.0}
            for i in range(M)
        ],
    }

    sim_sl_shock_pct = min(100.0, sum(w_norm[i] * float(asset_specs[i].get("worst_loss_eq_pct", 0.0)) for i in range(M)))

    contrib_table = []
    for i, a in enumerate(asset_specs):
        corr_p = _pearson_corr(r_mat[i], port_daily_rets)
        corr_cp = _pearson_corr([r_mat[i][t] for t in tail_idxs], [port_daily_rets[t] for t in tail_idxs])
        if M >= 2 and (1.0 - w_norm[i]) > 1e-6:
            inv_rem = 1.0 / (1.0 - w_norm[i])
            loo_r = [sum(w_norm[j] * inv_rem * r_mat[j][t] for j in range(M) if j != i) for t in range(T)]
            sr_loo, _ = _quick_daily_stats(loo_r, ann_factor)
            marg_sr = sr_full - sr_loo
        else:
            sr_loo, marg_sr = 0.0, sr_full
        pnl_c_pct = (float(a["pnl_contrib_usd"]) / denom_pnl) * 100.0
        ov_days = sum(1 for d in all_dates if a["start_date"] <= d <= a["end_date"])
        if marg_sr >= 0.05 and pnl_c_pct >= 0:
            verdict = "CORE_DRIVER"
        elif corr_p < 0.25 and marg_sr >= -0.02:
            verdict = "DIVERSIFIER"
        elif marg_sr < -0.05 or pnl_c_pct < -5.0:
            verdict = "DRAG"
        else:
            verdict = "WATCH"
        contrib_table.append({
            "label": a["label"],
            "symbol": short_labels[i],
            "raw_weight": round(float(a["raw_weight"]), 3),
            "weight_pct": round(w_norm[i] * 100.0, 1),
            "erc_weight_pct": round(erc_w[i] * 100.0, 1),
            "trades": int(a["trades_count"]),
            "overlap_days": int(ov_days),
            "standalone_return_pct": round(sa_rets_pct[i], 2),
            "standalone_sharpe": round(sa_sharpes[i], 2),
            "standalone_mdd_pct": round(sa_mdds_pct[i], 2),
            "corr_with_port": round(corr_p, 3),
            "crisis_corr_with_port": round(corr_cp, 3),
            "risk_contrib_pct": round(rc_pct[i], 1),
            "pnl_contrib_pct": round(pnl_c_pct, 1),
            "loo_sharpe_without": round(sr_loo, 2),
            "marginal_sharpe_contrib": round(marg_sr, 2),
            "verdict": verdict,
        })

    # Downsample aligned curves <= 280 points
    step_d = max(1, T // 270)
    ds_idxs = list(range(0, T, step_d))
    if T > 0 and ds_idxs[-1] != T - 1:
        ds_idxs.append(T - 1)
    port_eq_arr = [round(port_eq_by_date[all_dates[t]], 2) for t in ds_idxs]
    port_dd_arr = [round(port_dd_by_date[all_dates[t]], 2) for t in ds_idxs]
    port_mdd = min(port_dd_by_date.values()) if port_dd_by_date else 0.0
    worst_sa_mdd = min(sa_mdds_pct) if sa_mdds_pct else 0.0
    avg_sa_sr = sum(sa_sharpes) / M if M > 0 else 0.0

    return _sanitize({
        "asset_count": M,
        "combine_mode": combine_mode,
        "weight_scheme": weight_scheme,
        "overlap_only": bool(overlap_only),
        "shared_capital": round(shared_capital, 2),
        "leverage": round(float(leverage), 0),
        "diversification_ratio": round(dr, 3),
        "avg_pairwise_corr": round(avg_pair_corr, 3),
        "avg_crisis_corr": round(avg_crisis_corr, 3),
        "crisis_corr_spike": round(crisis_spike, 3),
        "crisis_tail_days": int(tail_n),
        "portfolio_daily_sharpe": round(sr_full, 2),
        "avg_standalone_sharpe": round(avg_sa_sr, 2),
        "sharpe_synergy": round(sr_full - avg_sa_sr, 2),
        "portfolio_mdd_pct": round(port_mdd, 2),
        "worst_standalone_mdd_pct": round(worst_sa_mdd, 2),
        "dd_reduction_pct": round(abs(worst_sa_mdd) - abs(port_mdd), 2),
        "simultaneous_sl_shock_pct": round(sim_sl_shock_pct, 2),
        "worst_joint_day": worst_joint_day,
        "exposure": concurrent_exposure,
        "corr_normal": {"labels": short_labels, "matrix": corr_norm},
        "corr_crisis": {"labels": short_labels, "matrix": corr_crisis},
        "curves": {
            "dates": [all_dates[t] for t in ds_idxs],
            "portfolio_eq": port_eq_arr,
            "portfolio_dd": port_dd_arr,
            "assets": [
                {"symbol": short_labels[i], "eq": [eq_curves[i][t] for t in ds_idxs], "dd": [dd_curves[i][t] for t in ds_idxs]}
                for i in range(M)
            ],
        },
        "contribution_table": contrib_table,
    })


def _auto_multi_asset_from_single_trades(
    trades: list[dict[str, Any]],
    adj_pnls: list[float],
    bals: list[float],
    trade_rets: list[float],
    initial_deposit: float,
    is_compounding: bool,
    ann_factor: float,
    leverage: float = 200.0,
) -> dict[str, Any]:
    by_sym: dict[str, list[int]] = defaultdict(list)
    for idx, t in enumerate(trades):
        by_sym[t["symbol"]].append(idx)
    syms = sorted(by_sym.keys())

    all_dates_set: set[str] = set()
    port_eq_by_date: dict[str, float] = {}
    for t, b in zip(trades, bals[1:]):
        ds = t["close_dt"].strftime("%Y-%m-%d")
        all_dates_set.add(ds)
        port_eq_by_date[ds] = b
    all_dates = sorted(all_dates_set)
    port_daily_rets: list[float] = []
    port_dd_by_date: dict[str, float] = {}
    prev_b = initial_deposit
    pk = initial_deposit
    for ds in all_dates:
        nb = port_eq_by_date[ds]
        port_daily_rets.append((nb - prev_b) / prev_b if prev_b > 1e-6 else 0.0)
        if nb > pk:
            pk = nb
        port_dd_by_date[ds] = max(-100.0, (nb / pk - 1.0) * 100.0) if pk > 0 else -100.0
        prev_b = nb

    asset_specs: list[dict[str, Any]] = []
    ev_trades: list[dict[str, Any]] = []
    tot_abs_t = sum(len(by_sym[s]) for s in syms) or 1
    for ai, sym in enumerate(syms):
        idxs = by_sym[sym]
        drm: dict[str, float] = defaultdict(float)
        dpm: dict[str, float] = defaultdict(float)
        worst_eq = 0.0
        pnl_sum = 0.0
        for idx in idxs:
            t = trades[idx]
            ds = t["close_dt"].strftime("%Y-%m-%d")
            drm[ds] += trade_rets[idx]
            dpm[ds] += adj_pnls[idx]
            pnl_sum += adj_pnls[idx]
            if trade_rets[idx] < 0:
                worst_eq = max(worst_eq, abs(trade_rets[idx]) * 100.0)
            odt = _parse_dt(t.get("open_time") or "") or t["close_dt"]
            ev_trades.append({
                "open_dt": odt,
                "close_dt": t["close_dt"],
                "asset_idx": ai,
                "symbol": sym,
                "vol_port": t["volume"],
                "margin_usd": _estimate_margin_usd(sym, t.get("open_price") or 0.0, t["volume"], leverage),
                "pre_equity": max(bals[idx], 1.0),
            })
        wn = len(idxs) / float(tot_abs_t)
        asset_specs.append({
            "label": f"{sym} (auto-split)",
            "symbol": sym,
            "weight_norm": wn,
            "raw_weight": wn,
            "daily_rets_map": dict(drm),
            "daily_pnls_map": dict(dpm),
            "trades_count": len(idxs),
            "initial_deposit": initial_deposit,
            "final_balance": initial_deposit + pnl_sum,
            "worst_loss_eq_pct": min(100.0, worst_eq),
            "pnl_contrib_usd": pnl_sum,
            "start_date": trades[idxs[0]]["close_dt"].strftime("%Y-%m-%d"),
            "end_date": trades[idxs[-1]]["close_dt"].strftime("%Y-%m-%d"),
        })
    exp = _sweep_concurrent_exposure(ev_trades, leverage)
    return _build_multi_asset_analytics(
        asset_specs=asset_specs,
        all_dates=all_dates,
        port_daily_rets=port_daily_rets,
        port_eq_by_date=port_eq_by_date,
        port_dd_by_date=port_dd_by_date,
        concurrent_exposure=exp,
        shared_capital=initial_deposit,
        combine_mode="compound" if is_compounding else "fixed",
        weight_scheme="auto_split",
        leverage=leverage,
        overlap_only=False,
        ann_factor=ann_factor,
    )


def parse_mt5_asset_bytes(
    raw_bytes: bytes,
    filename: str = "report.xlsx",
    extra_cost_per_lot: float = 0.0,
) -> dict[str, Any]:
    if not raw_bytes:
        raise ValueError("ไฟล์ว่างเปล่า")
    if len(raw_bytes) > 4 * 1024 * 1024:
        raise ValueError("ขนาดไฟล์เกิน 4 MB")
    rows, fmt = _parse_any_rows(raw_bytes, filename)
    meta = _extract_metadata(rows)
    trades, initial_deposit, _ = _extract_trades(rows, meta)
    N = len(trades)
    xcost = float(extra_cost_per_lot or 0.0)
    adj_pnls = [t["net_pnl"] - xcost * t["volume"] for t in trades]
    bals = [initial_deposit]
    cb = initial_deposit
    pk = initial_deposit
    mdd_pct = 0.0
    for p in adj_pnls:
        cb += p
        bals.append(cb)
        if cb > pk:
            pk = cb
        elif pk > 0:
            dd = (cb / pk - 1.0) * 100.0
            if dd < mdd_pct:
                mdd_pct = dd
    final_bal = bals[-1]
    raw_vols = [t["volume"] for t in trades]
    vols = sorted([v for v in raw_vols if v > 0]) or [0.0]
    lot_ratio = (vols[-1] / vols[0]) if vols[0] > 0 else 1.0
    after_loss_lots = [trades[i]["volume"] for i in range(1, N) if adj_pnls[i - 1] < 0 and trades[i]["volume"] > 0]
    after_win_lots = [trades[i]["volume"] for i in range(1, N) if adj_pnls[i - 1] > 0 and trades[i]["volume"] > 0]
    al_ratio = (statistics.fmean(after_loss_lots) / max(statistics.fmean(after_win_lots), 1e-9)) if (after_loss_lots and after_win_lots) else 1.0
    loss_steps = [trades[i]["volume"] / trades[i - 1]["volume"] for i in range(1, N) if adj_pnls[i - 1] < 0 and trades[i - 1]["volume"] > 0 and trades[i]["volume"] > 0]
    mean_loss_step = statistics.fmean(loss_steps) if loss_steps else 1.0
    med_loss_step = statistics.median(loss_steps) if loss_steps else 1.0
    lot_bal_corr = _pearson_corr(raw_vols, bals[:-1])
    if (mean_loss_step >= 1.30 and al_ratio >= 1.25) or (med_loss_step >= 1.20 and al_ratio >= 1.15):
        sizing_style = "MARTINGALE_ALERT"
    elif lot_ratio >= 2.0 and lot_bal_corr >= 0.45:
        sizing_style = "EQUITY_COMPOUNDING"
    elif lot_ratio >= 2.0:
        sizing_style = "DYNAMIC_SCALING"
    else:
        sizing_style = "FIXED_LOT"
    is_compounding = (sizing_style in ("EQUITY_COMPOUNDING", "DYNAMIC_SCALING")) or (lot_ratio >= 2.0) or (final_bal / max(initial_deposit, 1.0) >= 3.0)

    syms_found = list(meta.get("symbols_found") or sorted({t["symbol"] for t in trades if t.get("symbol")}))
    expert = str(meta.get("expert") or "MT5 EA")
    if len(syms_found) == 1:
        sym_primary = syms_found[0]
        label = f"{sym_primary} • {expert}"[:44]
    elif len(syms_found) == 2:
        sym_primary = "+".join(syms_found)
        label = f"{' + '.join(syms_found)} • {expert}"[:56]
    elif len(syms_found) >= 3:
        sym_primary = f"{syms_found[0]}+{len(syms_found)-1}"
        label = f"{' + '.join(syms_found)} • {expert}"[:64]
    else:
        sym_primary = str(meta.get("symbol") or trades[0]["symbol"]).upper()
        label = f"{sym_primary} • {expert}"[:44]
    ann_factor = 365.0 if any(_is_crypto_symbol(s) for s in syms_found) else 252.0
    daily_bal: dict[str, float] = {}
    for t, b in zip(trades, bals[1:]):
        daily_bal[t["close_dt"].strftime("%Y-%m-%d")] = b
    d_dates = sorted(daily_bal.keys())
    d_rets: list[float] = []
    pb = initial_deposit
    for ds in d_dates:
        nb = daily_bal[ds]
        if pb > 1e-6:
            d_rets.append((nb - pb) / pb)
        pb = nb
    sa_sr, _ = _quick_daily_stats(d_rets, ann_factor)

    compact_trades = []
    for i, (t, p) in enumerate(zip(trades, adj_pnls)):
        pre_b = max(bals[i], 1.0)
        tr_r = max(-1.0, p / pre_b)
        compact_trades.append({
            "o": t["open_time"],
            "c": t["close_time"],
            "s": t["symbol"],
            "d": t["side"],
            "v": t["volume"],
            "op": t["open_price"],
            "cp": t["close_price"],
            "cm": round(t["commission"], 4),
            "sw": round(t["swap"], 4),
            "p": round(p, 4),
            "b": round(pre_b, 2),
            "r": round(tr_r, 6),
            "h": t["hold_hrs"],
            "m": str(t["comment"] or "")[:32],
        })
    aid = hashlib.sha1(f"{filename}|{sym_primary}|{N}|{round(initial_deposit,2)}".encode("utf-8")).hexdigest()[:10]
    return _sanitize({
        "id": aid,
        "label": label,
        "filename": filename,
        "format_detected": fmt,
        "expert": expert,
        "symbol": sym_primary,
        "chart_symbol": str(meta.get("chart_symbol") or sym_primary),
        "symbols_found": syms_found,
        "period": str(meta.get("period") or "-"),
        "currency": str(meta.get("currency") or "USD"),
        "initial_deposit": round(initial_deposit, 2),
        "final_balance": round(final_bal, 2),
        "closed_trades": N,
        "start_date": trades[0]["close_dt"].strftime("%Y-%m-%d"),
        "end_date": trades[-1]["close_dt"].strftime("%Y-%m-%d"),
        "sizing_style": sizing_style,
        "is_compounding": bool(is_compounding),
        "standalone_return_pct": round((final_bal / max(initial_deposit, 1.0) - 1.0) * 100.0, 2),
        "standalone_sharpe": round(sa_sr, 2),
        "standalone_mdd_pct": round(mdd_pct, 2),
        "weight": 1.0,
        "enabled": True,
        "trades": compact_trades,
    })


def analyze_multi_asset_portfolio(
    assets: list[dict[str, Any]],
    shared_capital: float = 10000.0,
    combine_mode: str = "auto",
    weight_scheme: str = "custom",
    overlap_only: bool = False,
    leverage: float = 200.0,
    n_trials: int = 20,
    mc_paths: int = 1000,
    extra_cost_per_lot: float = 0.0,
    is_demo: bool = False,
) -> dict[str, Any]:
    enabled = [a for a in (assets or []) if a.get("enabled", True) is not False and (a.get("trades") or [])]
    if not enabled:
        raise ValueError("กรุณาเปิดใช้งานอย่างน้อย 1 สินทรัพย์ที่มีไม้เทรด")
    if len(enabled) > 10:
        enabled = enabled[:10]

    shared_cap = max(100.0, float(shared_capital or 10000.0))
    lev = max(1.0, float(leverage or 200.0))
    w_scheme = str(weight_scheme or "custom").lower()
    if w_scheme not in ("custom", "equal", "inv_vol", "risk_parity"):
        w_scheme = "custom"
    c_mode_in = str(combine_mode or "auto").lower()
    if c_mode_in == "auto":
        deps = [max(float(a.get("initial_deposit") or 10000.0), 1.0) for a in enabled]
        dep_ratio = (max(deps) / min(deps)) if deps else 1.0
        combine_mode_eff = "compound" if (any(a.get("is_compounding") for a in enabled) or dep_ratio > 1.5) else "fixed"
    elif c_mode_in in ("compound", "fixed"):
        combine_mode_eff = c_mode_in
    else:
        combine_mode_eff = "compound"

    # Prepare parsed datetime trade records per asset, optionally clamped to overlap window
    parsed_assets: list[list[dict[str, Any]]] = []
    date_ranges: list[tuple[str, str]] = []
    for a in enabled:
        rows_tr = []
        for tr in a.get("trades") or []:
            cdt = _parse_dt(str(tr.get("c") or ""))
            if cdt is None:
                continue
            odt = _parse_dt(str(tr.get("o") or "")) or cdt
            rows_tr.append({
                "open_dt": odt,
                "close_dt": cdt,
                "open_time": odt.strftime("%Y-%m-%d %H:%M"),
                "close_time": cdt.strftime("%Y-%m-%d %H:%M"),
                "date_str": cdt.strftime("%Y-%m-%d"),
                "symbol": str(tr.get("s") or a.get("symbol") or "UNKNOWN").upper(),
                "side": "SELL" if str(tr.get("d") or "").upper() == "SELL" else "BUY",
                "volume": abs(float(tr.get("v") or 0.0)),
                "open_price": float(tr.get("op") or 0.0),
                "close_price": float(tr.get("cp") or 0.0),
                "commission": float(tr.get("cm") or 0.0),
                "swap": float(tr.get("sw") or 0.0),
                "net_pnl": float(tr.get("p") or 0.0),
                "pre_bal": max(float(tr.get("b") or a.get("initial_deposit") or 10000.0), 1.0),
                "ret": max(-1.0, float(tr.get("r") or 0.0)),
                "hold_hrs": max(0.0, float(tr.get("h") or 0.0)),
                "comment": str(tr.get("m") or ""),
            })
        rows_tr.sort(key=lambda x: x["close_dt"])
        if not rows_tr:
            continue
        parsed_assets.append(rows_tr)
        date_ranges.append((rows_tr[0]["date_str"], rows_tr[-1]["date_str"]))

    if not parsed_assets:
        raise ValueError("ไม่พบไม้เทรดที่ใช้งานได้ในไฟล์ที่อัปโหลด")

    if overlap_only and len(parsed_assets) >= 2:
        ov_s = max(r[0] for r in date_ranges)
        ov_e = min(r[1] for r in date_ranges)
        if ov_s > ov_e:
            raise ValueError(f"ไม่มีช่วงวันที่ซ้อนทับกัน ({ov_s} > {ov_e}) กรุณาเลือก Date Window = Union")
        filtered_pa = []
        filtered_en = []
        for a, rows_tr in zip(enabled, parsed_assets):
            sub = [x for x in rows_tr if ov_s <= x["date_str"] <= ov_e]
            if sub:
                filtered_pa.append(sub)
                filtered_en.append(a)
        if not filtered_pa:
            raise ValueError("ไม่พบไม้เทรดในช่วงวันที่ซ้อนทับกัน")
        enabled = filtered_en
        parsed_assets = filtered_pa

    M = len(enabled)
    has_crypto = any(any(_is_crypto_symbol(s) for s in (a.get("symbols_found") or [a.get("symbol") or ""])) for a in enabled)
    ann_factor = 365.0 if has_crypto else 252.0

    # Precompute daily return maps & covariance for automatic weight schemes
    all_dates_set: set[str] = set()
    d_ret_maps: list[dict[str, float]] = []
    d_pnl_maps: list[dict[str, float]] = []
    for rows_tr in parsed_assets:
        drm: dict[str, float] = defaultdict(float)
        dpm: dict[str, float] = defaultdict(float)
        for tr in rows_tr:
            all_dates_set.add(tr["date_str"])
            drm[tr["date_str"]] += tr["ret"]
            dpm[tr["date_str"]] += tr["net_pnl"]
        d_ret_maps.append(dict(drm))
        d_pnl_maps.append(dict(dpm))
    all_dates = sorted(all_dates_set)
    T = len(all_dates)
    r_mat = [[d_ret_maps[i].get(d, 0.0) for d in all_dates] for i in range(M)]
    means = [sum(r_mat[i]) / max(T, 1) for i in range(M)]
    cov_mat = [[0.0] * M for _ in range(M)]
    denom_c = max(T - 1, 1)
    for i in range(M):
        for j in range(i, M):
            cv = (sum((r_mat[i][t] - means[i]) * (r_mat[j][t] - means[j]) for t in range(T)) / denom_c) * ann_factor
            cov_mat[i][j] = cov_mat[j][i] = cv

    raw_weights = [max(0.01, float(a.get("weight") or 1.0)) for a in enabled]
    if w_scheme == "equal":
        w_norm = [1.0 / M] * M
    elif w_scheme == "inv_vol":
        iv = [1.0 / max(math.sqrt(max(cov_mat[i][i], 1e-8)), 1e-4) for i in range(M)]
        siv = sum(iv) or 1.0
        w_norm = [x / siv for x in iv]
    elif w_scheme == "risk_parity":
        w_norm = _solve_erc_weights(cov_mat)
    else:
        srw = sum(raw_weights) or 1.0
        w_norm = [x / srw for x in raw_weights]

    # Chronological combined account simulation on shared_capital
    tagged: list[tuple[datetime, int, dict[str, Any]]] = []
    for ai, rows_tr in enumerate(parsed_assets):
        for tr in rows_tr:
            tagged.append((tr["close_dt"], ai, tr))
    tagged.sort(key=lambda x: (x[0], x[1]))

    combined_trades: list[dict[str, Any]] = []
    ev_trades: list[dict[str, Any]] = []
    cur_bal = shared_cap
    pnl_contrib_by_asset = [0.0] * M
    worst_loss_eq_by_asset = [0.0] * M
    port_eq_by_date: dict[str, float] = {}
    xcost = float(extra_cost_per_lot or 0.0)

    for idx, (_, ai, tr) in enumerate(tagged, 1):
        wn = w_norm[ai]
        dep_k = max(float(enabled[ai].get("initial_deposit") or 10000.0), 1.0)
        pre_eq = max(cur_bal, 0.0)
        if combine_mode_eff == "compound":
            if pre_eq <= 1e-6:
                p_pnl = 0.0
                vol_port = 0.0
                comm_port = 0.0
                swap_port = 0.0
            else:
                lot_scale = (pre_eq / tr["pre_bal"]) * wn
                lot_scale = min(lot_scale, 1e6)
                vol_port = max(0.0, tr["volume"] * lot_scale)
                extra_slip = xcost * vol_port
                p_pnl = pre_eq * (wn * tr["ret"]) - extra_slip
                if pre_eq + p_pnl <= 0.0:
                    p_pnl = -pre_eq
                comm_port = tr["commission"] * lot_scale
                swap_port = tr["swap"] * lot_scale
        else:
            scale_f = (shared_cap / dep_k) * wn
            vol_port = max(0.0, tr["volume"] * scale_f)
            extra_slip = xcost * vol_port
            p_pnl = tr["net_pnl"] * scale_f - extra_slip
            if pre_eq + p_pnl <= 0.0:
                p_pnl = -pre_eq
            comm_port = tr["commission"] * scale_f
            swap_port = tr["swap"] * scale_f

        cur_bal = max(0.0, cur_bal + p_pnl)
        pnl_contrib_by_asset[ai] += p_pnl
        if tr["ret"] < 0:
            worst_loss_eq_by_asset[ai] = max(worst_loss_eq_by_asset[ai], abs(tr["ret"]) * 100.0)
        port_eq_by_date[tr["date_str"]] = cur_bal
        tag_cmt = f"[{tr['symbol']}] {tr['comment']}"[:60].strip()
        combined_trades.append({
            "idx": idx,
            "open_time": tr["open_time"],
            "close_time": tr["close_time"],
            "close_dt": tr["close_dt"],
            "symbol": tr["symbol"],
            "side": tr["side"],
            "volume": round(vol_port, 4),
            "open_price": tr["open_price"],
            "close_price": tr["close_price"],
            "gross_pnl": round(p_pnl - comm_port - swap_port, 4),
            "commission": round(comm_port, 4),
            "swap": round(swap_port, 4),
            "net_pnl": round(p_pnl, 4),
            "balance": round(cur_bal, 2),
            "hold_hrs": tr["hold_hrs"],
            "comment": tag_cmt,
        })
        if vol_port > 0:
            ev_trades.append({
                "open_dt": tr["open_dt"],
                "close_dt": tr["close_dt"],
                "asset_idx": ai,
                "symbol": tr["symbol"],
                "vol_port": vol_port,
                "margin_usd": _estimate_margin_usd(tr["symbol"], tr["open_price"], vol_port, lev),
                "pre_equity": max(pre_eq, 1.0),
            })

    # Recompute aligned portfolio daily returns & DD map
    port_daily_rets: list[float] = []
    port_dd_by_date: dict[str, float] = {}
    prev_b = shared_cap
    pk = shared_cap
    for ds in all_dates:
        nb = port_eq_by_date.get(ds, prev_b)
        port_eq_by_date[ds] = nb
        port_daily_rets.append((nb - prev_b) / prev_b if prev_b > 1e-6 else 0.0)
        if nb > pk:
            pk = nb
        port_dd_by_date[ds] = max(-100.0, (nb / pk - 1.0) * 100.0) if pk > 0 else -100.0
        prev_b = nb

    concurrent_exp = _sweep_concurrent_exposure(ev_trades, lev)
    multi_block = None
    if M >= 2:
        specs = []
        for ai, a in enumerate(enabled):
            rows_tr = parsed_assets[ai]
            specs.append({
                "label": str(a.get("label") or a.get("symbol") or f"Asset {ai+1}"),
                "symbol": str(a.get("symbol") or "ASSET").upper(),
                "weight_norm": w_norm[ai],
                "raw_weight": raw_weights[ai],
                "daily_rets_map": d_ret_maps[ai],
                "daily_pnls_map": d_pnl_maps[ai],
                "trades_count": len(rows_tr),
                "initial_deposit": float(a.get("initial_deposit") or 10000.0),
                "final_balance": float(a.get("final_balance") or 10000.0),
                "worst_loss_eq_pct": min(100.0, worst_loss_eq_by_asset[ai]),
                "pnl_contrib_usd": pnl_contrib_by_asset[ai],
                "start_date": rows_tr[0]["date_str"],
                "end_date": rows_tr[-1]["date_str"],
            })
        multi_block = _build_multi_asset_analytics(
            asset_specs=specs,
            all_dates=all_dates,
            port_daily_rets=port_daily_rets,
            port_eq_by_date=port_eq_by_date,
            port_dd_by_date=port_dd_by_date,
            concurrent_exposure=concurrent_exp,
            shared_capital=shared_cap,
            combine_mode=combine_mode_eff,
            weight_scheme=w_scheme,
            leverage=lev,
            overlap_only=overlap_only,
            ann_factor=ann_factor,
        )

    syms_joined = " + ".join(str(a.get("symbol") or "ASSET").upper() for a in enabled)
    all_traded_syms = sorted({str(t.get("symbol") or "").upper() for t in combined_trades if t.get("symbol")})
    meta = {
        "expert": f"Multi-Asset Portfolio ({M} bots)",
        "symbol": syms_joined[:60],
        "symbols_found": all_traded_syms,
        "period": f"{combine_mode_eff.upper()} • {w_scheme.upper()}",
        "currency": "USD",
        "initial_deposit": shared_cap,
        "mt5_equity_dd_abs": None,
        "mt5_equity_dd_pct": None,
    }
    return _compute_stats_from_trades(
        trades=combined_trades,
        initial_deposit=shared_cap,
        ann_factor=ann_factor,
        n_trials=n_trials,
        mc_paths=mc_paths,
        extra_cost_per_lot=0.0,  # already applied per trade with scaled lot
        meta=meta,
        fmt=f"portfolio-{M}x",
        filename=f"MultiAsset_{M}_Assets_Portfolio",
        raw_deals_count=len(combined_trades) * 2,
        is_demo=is_demo,
        force_is_compounding=(combine_mode_eff == "compound"),
        mc_day_aligned=(M >= 2),
        extra_multi_asset=multi_block,
        portfolio_mode_label=f"{combine_mode_eff}/{w_scheme}",
    )


def build_demo_multi_asset_entries() -> list[dict[str, Any]]:
    """Build 3 deterministic realistic MT5 asset entries (XAUUSD, BTCUSD, USTEC) over 2023–2026."""
    rng = random.Random(202699)
    start = datetime(2023, 1, 3, 8, 0, 0)
    end = datetime(2026, 12, 20, 18, 0, 0)
    total_days = (end - start).days
    # Shared macro stress weeks where Gold / BTC / Nasdaq drop together (for realistic crisis tail spike!)
    stress_days = {45, 46, 132, 133, 218, 219, 340, 341, 490, 491, 610, 611, 775, 776, 912, 913, 1085, 1086, 1240, 1241, 1360, 1361}

    configs = [
        {"filename": "Demo_XAUUSD_Trend_H2.xlsx", "expert": "AV_GoldTrend_v3", "symbol": "XAUUSD", "period": "H2", "deposit": 10000.0, "base_px": 1850.0, "base_lot": 0.10, "wr": 0.50, "win_r": (0.018, 0.052), "loss_r": (0.010, 0.025), "step_d": (3, 7), "hold_h": (8, 60), "comm_per_lot": 7.0, "beta_stress": -0.032},
        {"filename": "Demo_BTCUSD_Mom_H4.xlsx", "expert": "AV_BTCMomentum_v2", "symbol": "BTCUSD", "period": "H4", "deposit": 10000.0, "base_px": 22500.0, "base_lot": 0.04, "wr": 0.47, "win_r": (0.026, 0.075), "loss_r": (0.014, 0.036), "step_d": (2, 6), "hold_h": (6, 48), "comm_per_lot": 10.0, "beta_stress": -0.055},
        {"filename": "Demo_USTEC_MeanRev_H1.xlsx", "expert": "AV_USTEC_MR_v1", "symbol": "USTEC", "period": "H1", "deposit": 10000.0, "base_px": 12200.0, "base_lot": 0.15, "wr": 0.57, "win_r": (0.011, 0.028), "loss_r": (0.010, 0.023), "step_d": (2, 5), "hold_h": (4, 36), "comm_per_lot": 2.0, "beta_stress": -0.028},
    ]

    entries: list[dict[str, Any]] = []
    for cfg in configs:
        bal = cfg["deposit"]
        px = cfg["base_px"]
        d_off = rng.randint(1, 3)
        trades_compact = []
        pk = bal
        mdd = 0.0
        d_bal: dict[str, float] = {}
        # Guarantee trades hit the shared stress windows for authentic tail-correlation spike
        trade_days: set[int] = set()
        cur = d_off
        while cur < total_days - 3:
            trade_days.add(cur)
            cur += rng.randint(cfg["step_d"][0], cfg["step_d"][1])
        for sd in stress_days:
            if sd < total_days - 3:
                trade_days.add(sd)
        for day_i in sorted(trade_days):
            odt = start + timedelta(days=day_i, hours=rng.randint(1, 14))
            hh = rng.randint(cfg["hold_h"][0], cfg["hold_h"][1])
            cdt = odt + timedelta(hours=hh)
            side = "BUY" if rng.random() < 0.56 else "SELL"
            lot = max(0.01, round(cfg["base_lot"] * (bal / cfg["deposit"]), 2))
            if day_i in stress_days:
                ret = cfg["beta_stress"] * rng.uniform(0.65, 1.35)
            else:
                if rng.random() < cfg["wr"]:
                    ret = rng.uniform(cfg["win_r"][0], cfg["win_r"][1])
                else:
                    ret = -rng.uniform(cfg["loss_r"][0], cfg["loss_r"][1])
            pre_b = bal
            comm = round(-cfg["comm_per_lot"] * lot, 2)
            swap = round(-rng.uniform(0.0, 2.0) * lot * (hh / 24.0), 2)
            net_pnl = round(pre_b * ret + comm + swap, 2)
            ret_eff = max(-0.99, net_pnl / max(pre_b, 1.0))
            bal = max(100.0, round(pre_b + net_pnl, 2))
            if bal > pk:
                pk = bal
            elif pk > 0:
                dd = (bal / pk - 1.0) * 100.0
                if dd < mdd:
                    mdd = dd
            px_move = px * rng.uniform(-0.012, 0.016)
            exit_px = round(max(10.0, px + px_move), 2)
            d_bal[cdt.strftime("%Y-%m-%d")] = bal
            trades_compact.append({
                "o": odt.strftime("%Y-%m-%d %H:%M"),
                "c": cdt.strftime("%Y-%m-%d %H:%M"),
                "s": cfg["symbol"],
                "d": side,
                "v": lot,
                "op": round(px, 2),
                "cp": exit_px,
                "cm": comm,
                "sw": swap,
                "p": net_pnl,
                "b": round(pre_b, 2),
                "r": round(ret_eff, 6),
                "h": float(hh),
                "m": "stress" if day_i in stress_days else ("tp" if net_pnl >= 0 else "sl"),
            })
            px = exit_px
        ddates = sorted(d_bal.keys())
        dr_l = []
        pb = cfg["deposit"]
        for ds in ddates:
            dr_l.append((d_bal[ds] - pb) / pb if pb > 1e-6 else 0.0)
            pb = d_bal[ds]
        ann_f = 365.0 if _is_crypto_symbol(cfg["symbol"]) else 252.0
        sa_sr, _ = _quick_daily_stats(dr_l, ann_f)
        aid = hashlib.sha1(cfg["filename"].encode("utf-8")).hexdigest()[:10]
        entries.append(_sanitize({
            "id": aid,
            "label": f"{cfg['symbol']} • {cfg['expert']}",
            "filename": cfg["filename"],
            "format_detected": "demo-xlsx",
            "expert": cfg["expert"],
            "symbol": cfg["symbol"],
            "symbols_found": [cfg["symbol"]],
            "period": cfg["period"],
            "currency": "USD",
            "initial_deposit": cfg["deposit"],
            "final_balance": round(bal, 2),
            "closed_trades": len(trades_compact),
            "start_date": trades_compact[0]["c"][:10],
            "end_date": trades_compact[-1]["c"][:10],
            "sizing_style": "EQUITY_COMPOUNDING",
            "is_compounding": True,
            "standalone_return_pct": round((bal / cfg["deposit"] - 1.0) * 100.0, 2),
            "standalone_sharpe": round(sa_sr, 2),
            "standalone_mdd_pct": round(mdd, 2),
            "weight": 1.0,
            "enabled": True,
            "trades": trades_compact,
        }))
    return entries
