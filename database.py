"""SQLite persistence layer for AlphaVault Quant Lab."""

import json
import math
import sqlite3
from datetime import datetime, timezone
from typing import Any, Optional

from config import DATA_DIR, DB_PATH, DEFAULT_CRITERIA, DEFAULT_SYNC_SETTINGS


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def get_connection() -> sqlite3.Connection:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    return conn


def init_db() -> None:
    conn = get_connection()
    try:
        with conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS criteria_settings (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    json_data TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS backtest_results (
                    strategy_id TEXT PRIMARY KEY,
                    passed INTEGER NOT NULL,
                    grade TEXT NOT NULL,
                    score INTEGER NOT NULL,
                    max_score INTEGER NOT NULL,
                    metrics_json TEXT NOT NULL,
                    equity_json TEXT NOT NULL,
                    params_json TEXT NOT NULL,
                    cost_bps REAL NOT NULL,
                    eval_start TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS robustness_results (
                    strategy_id TEXT PRIMARY KEY,
                    robustness_score REAL NOT NULL,
                    robustness_grade TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    cost_bps REAL NOT NULL,
                    eval_start TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS saved_papers (
                    paper_id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    authors_json TEXT NOT NULL,
                    year INTEGER,
                    source TEXT NOT NULL,
                    oa_url TEXT,
                    pdf_url TEXT,
                    abstract TEXT,
                    branch_id TEXT,
                    citations INTEGER,
                    notes TEXT,
                    saved_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS custom_strategies (
                    strategy_id TEXT PRIMARY KEY,
                    name_en TEXT NOT NULL,
                    name_th TEXT NOT NULL,
                    branch_id TEXT NOT NULL,
                    template_id TEXT NOT NULL,
                    paper_title TEXT,
                    paper_authors TEXT,
                    paper_year INTEGER,
                    paper_url TEXT,
                    summary_th TEXT,
                    tickers_json TEXT NOT NULL,
                    params_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS discovered_papers (
                    paper_id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    authors_json TEXT NOT NULL,
                    year INTEGER,
                    source TEXT NOT NULL,
                    oa_url TEXT,
                    pdf_url TEXT,
                    abstract TEXT,
                    branch_id TEXT,
                    citations INTEGER,
                    topic TEXT,
                    discovered_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS sync_settings (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    json_data TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS sync_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    sync_type TEXT NOT NULL,
                    status TEXT NOT NULL,
                    added_papers INTEGER NOT NULL,
                    total_papers INTEGER NOT NULL,
                    sources_summary_json TEXT NOT NULL,
                    duration_sec REAL NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS trial_ledger (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    strategy_id TEXT NOT NULL,
                    params_json TEXT NOT NULL,
                    sharpe REAL,
                    oos_sharpe REAL,
                    cagr_pct REAL,
                    max_drawdown_pct REAL,
                    source TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_trial_ledger_strategy ON trial_ledger(strategy_id)"
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS strategy_param_overrides (
                    strategy_id TEXT PRIMARY KEY,
                    params_json TEXT NOT NULL,
                    reason_th TEXT,
                    before_sharpe REAL,
                    after_sharpe REAL,
                    before_oos_sharpe REAL,
                    after_oos_sharpe REAL,
                    before_tier TEXT,
                    after_tier TEXT,
                    updated_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS alpha_regen_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    strategy_id TEXT NOT NULL,
                    action_type TEXT NOT NULL,
                    target_id TEXT,
                    summary_th TEXT NOT NULL,
                    before_json TEXT,
                    after_json TEXT,
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_alpha_regen_history_sid ON alpha_regen_history(strategy_id)"
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS alert_settings (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    json_data TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS alert_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    alert_type TEXT NOT NULL,
                    severity TEXT NOT NULL,
                    channel TEXT NOT NULL,
                    message TEXT NOT NULL,
                    status TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS my_portfolios (
                    portfolio_id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    icon TEXT NOT NULL DEFAULT '💼',
                    color TEXT NOT NULL DEFAULT '#a855f7',
                    default_mode TEXT NOT NULL DEFAULT 'spot',
                    compare_strategy TEXT NOT NULL DEFAULT 'none',
                    note TEXT DEFAULT '',
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS my_portfolio_trades (
                    trade_id TEXT PRIMARY KEY,
                    portfolio_id TEXT NOT NULL DEFAULT 'pf_main',
                    ticker TEXT NOT NULL,
                    mode TEXT NOT NULL,
                    action TEXT NOT NULL,
                    trade_date TEXT NOT NULL,
                    price REAL NOT NULL,
                    qty REAL NOT NULL,
                    amount_usd REAL NOT NULL,
                    fee_usd REAL NOT NULL,
                    swap_usd REAL NOT NULL,
                    account_type TEXT,
                    leverage REAL,
                    note TEXT,
                    created_at TEXT NOT NULL
                )
                """
            )
            cols = {r["name"] for r in conn.execute("PRAGMA table_info(my_portfolio_trades)").fetchall()}
            if "portfolio_id" not in cols:
                conn.execute(
                    "ALTER TABLE my_portfolio_trades ADD COLUMN portfolio_id TEXT NOT NULL DEFAULT 'pf_main'"
                )
            if "journal_tag" not in cols:
                conn.execute(
                    "ALTER TABLE my_portfolio_trades ADD COLUMN journal_tag TEXT NOT NULL DEFAULT 'follow_signal'"
                )
            if "signal_px" not in cols:
                conn.execute(
                    "ALTER TABLE my_portfolio_trades ADD COLUMN signal_px REAL NOT NULL DEFAULT 0.0"
                )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_my_portfolio_trades_pf ON my_portfolio_trades(portfolio_id)"
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS forward_test_inception (
                    strategy_id TEXT PRIMARY KEY,
                    inception_date TEXT NOT NULL,
                    backtest_sharpe REAL,
                    backtest_cagr_pct REAL,
                    backtest_vol_pct REAL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            if conn.execute("SELECT 1 FROM my_portfolios LIMIT 1").fetchone() is None:
                conn.execute(
                    """
                    INSERT INTO my_portfolios (
                        portfolio_id, name, icon, color, default_mode, compare_strategy, note, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    ("pf_main", "พอร์ตหลัก", "💼", "#a855f7", "spot", "none", "พอร์ตลงทุนหลัก", _utc_now()),
                )
            if conn.execute("SELECT 1 FROM criteria_settings WHERE id = 1").fetchone() is None:
                conn.execute(
                    "INSERT INTO criteria_settings (id, json_data, updated_at) VALUES (1, ?, ?)",
                    (json.dumps(DEFAULT_CRITERIA), _utc_now()),
                )
            if conn.execute("SELECT 1 FROM sync_settings WHERE id = 1").fetchone() is None:
                conn.execute(
                    "INSERT INTO sync_settings (id, json_data, updated_at) VALUES (1, ?, ?)",
                    (json.dumps(DEFAULT_SYNC_SETTINGS), _utc_now()),
                )
    finally:
        conn.close()


def get_criteria() -> dict[str, float]:
    init_db()
    conn = get_connection()
    try:
        row = conn.execute("SELECT json_data FROM criteria_settings WHERE id = 1").fetchone()
        if row:
            saved = json.loads(row["json_data"])
            merged = dict(DEFAULT_CRITERIA)
            merged.update(saved)
            return merged
        return dict(DEFAULT_CRITERIA)
    finally:
        conn.close()


def save_criteria(criteria: dict[str, float]) -> dict[str, float]:
    init_db()
    merged = dict(DEFAULT_CRITERIA)
    for k in DEFAULT_CRITERIA:
        if k in criteria and criteria[k] is not None:
            merged[k] = float(criteria[k])
    conn = get_connection()
    try:
        with conn:
            conn.execute(
                """
                INSERT INTO criteria_settings (id, json_data, updated_at)
                VALUES (1, ?, ?)
                ON CONFLICT(id) DO UPDATE SET json_data = excluded.json_data, updated_at = excluded.updated_at
                """,
                (json.dumps(merged), _utc_now()),
            )
        return merged
    finally:
        conn.close()


def save_backtest_result(
    strategy_id: str,
    passed: bool,
    grade: str,
    score: int,
    max_score: int,
    metrics_payload: dict[str, Any],
    equity_payload: dict[str, Any],
    params: dict[str, Any],
    cost_bps: float,
    eval_start: str,
) -> None:
    init_db()
    conn = get_connection()
    try:
        with conn:
            conn.execute(
                """
                INSERT INTO backtest_results (
                    strategy_id, passed, grade, score, max_score,
                    metrics_json, equity_json, params_json, cost_bps, eval_start, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(strategy_id) DO UPDATE SET
                    passed = excluded.passed,
                    grade = excluded.grade,
                    score = excluded.score,
                    max_score = excluded.max_score,
                    metrics_json = excluded.metrics_json,
                    equity_json = excluded.equity_json,
                    params_json = excluded.params_json,
                    cost_bps = excluded.cost_bps,
                    eval_start = excluded.eval_start,
                    updated_at = excluded.updated_at
                """,
                (
                    strategy_id,
                    1 if passed else 0,
                    grade,
                    int(score),
                    int(max_score),
                    json.dumps(metrics_payload),
                    json.dumps(equity_payload),
                    json.dumps(params),
                    float(cost_bps),
                    eval_start,
                    _utc_now(),
                ),
            )
    finally:
        conn.close()


def get_all_backtest_results() -> dict[str, dict[str, Any]]:
    init_db()
    conn = get_connection()
    try:
        rows = conn.execute("SELECT * FROM backtest_results").fetchall()
        results: dict[str, dict[str, Any]] = {}
        for row in rows:
            results[row["strategy_id"]] = {
                "strategy_id": row["strategy_id"],
                "passed": bool(row["passed"]),
                "grade": row["grade"],
                "score": row["score"],
                "max_score": row["max_score"],
                "metrics": json.loads(row["metrics_json"]),
                "equity": json.loads(row["equity_json"]),
                "params": json.loads(row["params_json"]),
                "cost_bps": row["cost_bps"],
                "eval_start": row["eval_start"],
                "updated_at": row["updated_at"],
            }
        return results
    finally:
        conn.close()


def get_backtest_result(strategy_id: str) -> Optional[dict[str, Any]]:
    init_db()
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT * FROM backtest_results WHERE strategy_id = ?", (strategy_id,)
        ).fetchone()
        if not row:
            return None
        return {
            "strategy_id": row["strategy_id"],
            "passed": bool(row["passed"]),
            "grade": row["grade"],
            "score": row["score"],
            "max_score": row["max_score"],
            "metrics": json.loads(row["metrics_json"]),
            "equity": json.loads(row["equity_json"]),
            "params": json.loads(row["params_json"]),
            "cost_bps": row["cost_bps"],
            "eval_start": row["eval_start"],
            "updated_at": row["updated_at"],
        }
    finally:
        conn.close()


def save_robustness_result(
    strategy_id: str,
    payload: dict[str, Any],
    cost_bps: float,
    eval_start: str,
) -> None:
    init_db()
    sm = (payload or {}).get("summary") or {}
    score = float(sm.get("score") or 0.0)
    grade = str(sm.get("grade") or "F")
    conn = get_connection()
    try:
        with conn:
            conn.execute(
                """
                INSERT INTO robustness_results (
                    strategy_id, robustness_score, robustness_grade,
                    payload_json, cost_bps, eval_start, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(strategy_id) DO UPDATE SET
                    robustness_score = excluded.robustness_score,
                    robustness_grade = excluded.robustness_grade,
                    payload_json = excluded.payload_json,
                    cost_bps = excluded.cost_bps,
                    eval_start = excluded.eval_start,
                    updated_at = excluded.updated_at
                """,
                (
                    strategy_id,
                    score,
                    grade,
                    json.dumps(payload),
                    float(cost_bps),
                    str(eval_start),
                    _utc_now(),
                ),
            )
    finally:
        conn.close()


def get_robustness_result(strategy_id: str) -> Optional[dict[str, Any]]:
    init_db()
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT * FROM robustness_results WHERE strategy_id = ?", (strategy_id,)
        ).fetchone()
        if not row:
            return None
        return {
            "strategy_id": row["strategy_id"],
            "robustness_score": float(row["robustness_score"]),
            "robustness_grade": row["robustness_grade"],
            "payload": json.loads(row["payload_json"]),
            "cost_bps": float(row["cost_bps"]),
            "eval_start": row["eval_start"],
            "updated_at": row["updated_at"],
        }
    finally:
        conn.close()


def get_all_robustness_results() -> dict[str, dict[str, Any]]:
    init_db()
    conn = get_connection()
    try:
        rows = conn.execute("SELECT * FROM robustness_results").fetchall()
        out: dict[str, dict[str, Any]] = {}
        for row in rows:
            out[row["strategy_id"]] = {
                "strategy_id": row["strategy_id"],
                "robustness_score": float(row["robustness_score"]),
                "robustness_grade": row["robustness_grade"],
                "payload": json.loads(row["payload_json"]),
                "cost_bps": float(row["cost_bps"]),
                "eval_start": row["eval_start"],
                "updated_at": row["updated_at"],
            }
        return out
    finally:
        conn.close()


def get_alert_settings() -> dict[str, Any]:
    import webhook_alerts
    conn = get_connection()
    try:
        row = conn.execute("SELECT json_data FROM alert_settings WHERE id = 1").fetchone()
        if not row:
            return dict(webhook_alerts.DEFAULT_ALERT_SETTINGS)
        return webhook_alerts.merge_with_defaults(json.loads(row["json_data"]))
    except Exception:
        return dict(webhook_alerts.DEFAULT_ALERT_SETTINGS)
    finally:
        conn.close()


def save_alert_settings(patch: dict[str, Any]) -> dict[str, Any]:
    import webhook_alerts
    cur = get_alert_settings()
    # Keep existing secret if UI sends empty/masked value intentionally unchanged
    for sk in ("telegram_bot_token", "discord_webhook_url"):
        if sk in patch:
            val = str(patch[sk] or "").strip()
            if val.startswith("••••") or val == "__KEEP__":
                patch = {k: v for k, v in patch.items() if k != sk}
    merged = dict(cur)
    merged.update(patch)
    clean = webhook_alerts.merge_with_defaults(merged)
    conn = get_connection()
    try:
        with conn:
            conn.execute(
                """
                INSERT INTO alert_settings (id, json_data, updated_at) VALUES (1, ?, ?)
                ON CONFLICT(id) DO UPDATE SET json_data=excluded.json_data, updated_at=excluded.updated_at
                """,
                (json.dumps(clean), _utc_now()),
            )
        return clean
    finally:
        conn.close()


def record_alert_history(entry: dict[str, Any]) -> int:
    conn = get_connection()
    try:
        with conn:
            cur = conn.execute(
                """
                INSERT INTO alert_history (alert_type, severity, channel, message, status, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    str(entry.get("alert_type") or "INFO"),
                    str(entry.get("severity") or "INFO"),
                    str(entry.get("channel") or ""),
                    str(entry.get("message") or ""),
                    str(entry.get("status") or "logged"),
                    _utc_now(),
                ),
            )
            return int(cur.lastrowid or 0)
    finally:
        conn.close()


def list_alert_history(limit: int = 30) -> list[dict[str, Any]]:
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT * FROM alert_history ORDER BY id DESC LIMIT ?",
            (int(limit),),
        ).fetchall()
        return [
            {
                "id": int(r["id"]),
                "alert_type": r["alert_type"],
                "severity": r["severity"],
                "channel": r["channel"],
                "message": r["message"],
                "status": r["status"],
                "created_at": r["created_at"],
            }
            for r in rows
        ]
    finally:
        conn.close()


def update_backtest_evaluation(
    strategy_id: str, passed: bool, grade: str, score: int, max_score: int, evaluation_payload: dict[str, Any]
) -> None:
    init_db()
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT metrics_json FROM backtest_results WHERE strategy_id = ?", (strategy_id,)
        ).fetchone()
        if not row:
            return
        metrics_data = json.loads(row["metrics_json"])
        metrics_data["evaluation"] = evaluation_payload
        with conn:
            conn.execute(
                """
                UPDATE backtest_results
                SET passed = ?, grade = ?, score = ?, max_score = ?, metrics_json = ?, updated_at = ?
                WHERE strategy_id = ?
                """,
                (
                    1 if passed else 0,
                    grade,
                    int(score),
                    int(max_score),
                    json.dumps(metrics_data),
                    _utc_now(),
                    strategy_id,
                ),
            )
    finally:
        conn.close()


def list_saved_papers() -> list[dict[str, Any]]:
    init_db()
    conn = get_connection()
    try:
        rows = conn.execute("SELECT * FROM saved_papers ORDER BY saved_at DESC").fetchall()
        return [
            {
                "paper_id": row["paper_id"],
                "title": row["title"],
                "authors": json.loads(row["authors_json"]),
                "year": row["year"],
                "source": row["source"],
                "oa_url": row["oa_url"],
                "pdf_url": row["pdf_url"],
                "abstract": row["abstract"],
                "branch_id": row["branch_id"],
                "citations": row["citations"],
                "notes": row["notes"],
                "saved_at": row["saved_at"],
            }
            for row in rows
        ]
    finally:
        conn.close()


def save_paper(paper: dict[str, Any]) -> dict[str, Any]:
    init_db()
    conn = get_connection()
    saved_at = _utc_now()
    try:
        with conn:
            conn.execute(
                """
                INSERT INTO saved_papers (
                    paper_id, title, authors_json, year, source,
                    oa_url, pdf_url, abstract, branch_id, citations, notes, saved_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(paper_id) DO UPDATE SET
                    title = excluded.title,
                    authors_json = excluded.authors_json,
                    year = excluded.year,
                    source = excluded.source,
                    oa_url = excluded.oa_url,
                    pdf_url = excluded.pdf_url,
                    abstract = excluded.abstract,
                    branch_id = excluded.branch_id,
                    citations = excluded.citations,
                    notes = excluded.notes,
                    saved_at = excluded.saved_at
                """,
                (
                    str(paper["paper_id"]),
                    str(paper.get("title", "Untitled Paper")),
                    json.dumps(paper.get("authors", [])),
                    paper.get("year"),
                    str(paper.get("source", "Open Access")),
                    paper.get("oa_url"),
                    paper.get("pdf_url"),
                    paper.get("abstract", ""),
                    paper.get("branch_id", "momentum_rotation"),
                    paper.get("citations"),
                    paper.get("notes", ""),
                    saved_at,
                ),
            )
        return {**paper, "saved_at": saved_at}
    finally:
        conn.close()


def delete_saved_paper(paper_id: str) -> bool:
    init_db()
    conn = get_connection()
    try:
        with conn:
            cur = conn.execute("DELETE FROM saved_papers WHERE paper_id = ?", (paper_id,))
            return cur.rowcount > 0
    finally:
        conn.close()


def list_custom_strategies() -> list[dict[str, Any]]:
    init_db()
    conn = get_connection()
    try:
        rows = conn.execute("SELECT * FROM custom_strategies ORDER BY created_at DESC").fetchall()
        return [
            {
                "strategy_id": row["strategy_id"],
                "name_en": row["name_en"],
                "name_th": row["name_th"],
                "branch_id": row["branch_id"],
                "template_id": row["template_id"],
                "paper_title": row["paper_title"],
                "paper_authors": row["paper_authors"],
                "paper_year": row["paper_year"],
                "paper_url": row["paper_url"],
                "summary_th": row["summary_th"],
                "tickers": json.loads(row["tickers_json"]),
                "params": json.loads(row["params_json"]),
                "created_at": row["created_at"],
            }
            for row in rows
        ]
    finally:
        conn.close()


def get_custom_strategy(strategy_id: str) -> Optional[dict[str, Any]]:
    init_db()
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT * FROM custom_strategies WHERE strategy_id = ?", (strategy_id,)
        ).fetchone()
        if not row:
            return None
        return {
            "strategy_id": row["strategy_id"],
            "name_en": row["name_en"],
            "name_th": row["name_th"],
            "branch_id": row["branch_id"],
            "template_id": row["template_id"],
            "paper_title": row["paper_title"],
            "paper_authors": row["paper_authors"],
            "paper_year": row["paper_year"],
            "paper_url": row["paper_url"],
            "summary_th": row["summary_th"],
            "tickers": json.loads(row["tickers_json"]),
            "params": json.loads(row["params_json"]),
            "created_at": row["created_at"],
        }
    finally:
        conn.close()


def save_custom_strategy(spec: dict[str, Any]) -> dict[str, Any]:
    init_db()
    created_at = _utc_now()
    conn = get_connection()
    try:
        with conn:
            conn.execute(
                """
                INSERT INTO custom_strategies (
                    strategy_id, name_en, name_th, branch_id, template_id,
                    paper_title, paper_authors, paper_year, paper_url,
                    summary_th, tickers_json, params_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(strategy_id) DO UPDATE SET
                    name_en = excluded.name_en,
                    name_th = excluded.name_th,
                    branch_id = excluded.branch_id,
                    template_id = excluded.template_id,
                    paper_title = excluded.paper_title,
                    paper_authors = excluded.paper_authors,
                    paper_year = excluded.paper_year,
                    paper_url = excluded.paper_url,
                    summary_th = excluded.summary_th,
                    tickers_json = excluded.tickers_json,
                    params_json = excluded.params_json
                """,
                (
                    spec["strategy_id"],
                    spec["name_en"],
                    spec["name_th"],
                    spec["branch_id"],
                    spec["template_id"],
                    spec.get("paper_title", ""),
                    spec.get("paper_authors", ""),
                    spec.get("paper_year"),
                    spec.get("paper_url", ""),
                    spec.get("summary_th", ""),
                    json.dumps(spec["tickers"]),
                    json.dumps(spec["params"]),
                    created_at,
                ),
            )
        return {**spec, "created_at": created_at}
    finally:
        conn.close()


def delete_custom_strategy(strategy_id: str) -> bool:
    init_db()
    conn = get_connection()
    try:
        with conn:
            cur = conn.execute(
                "DELETE FROM custom_strategies WHERE strategy_id = ?", (strategy_id,)
            )
            conn.execute("DELETE FROM backtest_results WHERE strategy_id = ?", (strategy_id,))
            return cur.rowcount > 0
    finally:
        conn.close()


# ==============================================================================
# Continuous Discovered Research Catalog + Auto-Sync Settings & Logs
# ==============================================================================
def upsert_discovered_papers(papers: list[dict[str, Any]]) -> tuple[int, int]:
    init_db()
    if not papers:
        stats = get_discovered_paper_stats()
        return 0, stats["total"]
    now = _utc_now()
    conn = get_connection()
    try:
        before = conn.execute("SELECT COUNT(*) FROM discovered_papers").fetchone()[0]
        with conn:
            for p in papers:
                conn.execute(
                    """
                    INSERT INTO discovered_papers (
                        paper_id, title, authors_json, year, source,
                        oa_url, pdf_url, abstract, branch_id, citations, topic, discovered_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(paper_id) DO UPDATE SET
                        title = excluded.title,
                        authors_json = excluded.authors_json,
                        year = COALESCE(excluded.year, discovered_papers.year),
                        oa_url = COALESCE(excluded.oa_url, discovered_papers.oa_url),
                        pdf_url = COALESCE(excluded.pdf_url, discovered_papers.pdf_url),
                        abstract = CASE WHEN length(excluded.abstract) > length(COALESCE(discovered_papers.abstract, '')) THEN excluded.abstract ELSE discovered_papers.abstract END,
                        citations = COALESCE(excluded.citations, discovered_papers.citations),
                        topic = COALESCE(excluded.topic, discovered_papers.topic)
                    """,
                    (
                        str(p["paper_id"]),
                        str(p.get("title", "Untitled")),
                        json.dumps(p.get("authors", [])),
                        p.get("year"),
                        str(p.get("source", "Open Access")),
                        p.get("oa_url"),
                        p.get("pdf_url"),
                        p.get("abstract", ""),
                        p.get("branch_id", "trend_following"),
                        p.get("citations"),
                        p.get("topic", ""),
                        now,
                    ),
                )
        after = conn.execute("SELECT COUNT(*) FROM discovered_papers").fetchone()[0]
        return max(0, int(after - before)), int(after)
    finally:
        conn.close()


def list_discovered_papers(
    branch_id: Optional[str] = None,
    source: Optional[str] = None,
    query: Optional[str] = None,
    limit: int = 60,
) -> list[dict[str, Any]]:
    init_db()
    conn = get_connection()
    try:
        clauses = []
        params: list[Any] = []
        if branch_id and branch_id != "all":
            clauses.append("branch_id = ?")
            params.append(branch_id)
        if source and source != "all":
            clauses.append("lower(source) LIKE ?")
            params.append(f"%{source.lower()}%")
        if query and query.strip():
            q_like = f"%{query.strip().lower()}%"
            clauses.append("(lower(title) LIKE ? OR lower(abstract) LIKE ? OR lower(topic) LIKE ?)")
            params.extend([q_like, q_like, q_like])
        where_sql = ("WHERE " + " AND ".join(clauses)) if clauses else ""
        sql = f"""
            SELECT * FROM discovered_papers
            {where_sql}
            ORDER BY discovered_at DESC, COALESCE(year, 0) DESC
            LIMIT ?
        """
        params.append(int(limit))
        rows = conn.execute(sql, tuple(params)).fetchall()
        return [
            {
                "paper_id": row["paper_id"],
                "title": row["title"],
                "authors": json.loads(row["authors_json"]),
                "year": row["year"],
                "source": row["source"],
                "oa_url": row["oa_url"],
                "pdf_url": row["pdf_url"],
                "abstract": row["abstract"],
                "branch_id": row["branch_id"],
                "citations": row["citations"],
                "topic": row["topic"],
                "discovered_at": row["discovered_at"],
            }
            for row in rows
        ]
    finally:
        conn.close()


def get_discovered_paper_stats() -> dict[str, Any]:
    init_db()
    conn = get_connection()
    try:
        total = conn.execute("SELECT COUNT(*) FROM discovered_papers").fetchone()[0]
        rows = conn.execute(
            "SELECT source, COUNT(*) AS cnt FROM discovered_papers GROUP BY source"
        ).fetchall()
        by_source = {r["source"]: int(r["cnt"]) for r in rows}
        return {"total": int(total), "by_source": by_source}
    finally:
        conn.close()


def get_sync_settings() -> dict[str, Any]:
    init_db()
    conn = get_connection()
    try:
        row = conn.execute("SELECT json_data FROM sync_settings WHERE id = 1").fetchone()
        if row:
            merged = dict(DEFAULT_SYNC_SETTINGS)
            merged.update(json.loads(row["json_data"]))
            return merged
        return dict(DEFAULT_SYNC_SETTINGS)
    finally:
        conn.close()


def save_sync_settings(settings: dict[str, Any]) -> dict[str, Any]:
    init_db()
    current = get_sync_settings()
    for k in DEFAULT_SYNC_SETTINGS:
        if k in settings and settings[k] is not None:
            current[k] = settings[k]
    conn = get_connection()
    try:
        with conn:
            conn.execute(
                """
                INSERT INTO sync_settings (id, json_data, updated_at)
                VALUES (1, ?, ?)
                ON CONFLICT(id) DO UPDATE SET json_data = excluded.json_data, updated_at = excluded.updated_at
                """,
                (json.dumps(current), _utc_now()),
            )
        return current
    finally:
        conn.close()


def record_sync_log(
    sync_type: str,
    status: str,
    added_papers: int,
    total_papers: int,
    sources_summary: dict[str, Any],
    duration_sec: float,
) -> None:
    init_db()
    conn = get_connection()
    try:
        with conn:
            conn.execute(
                """
                INSERT INTO sync_logs (
                    sync_type, status, added_papers, total_papers,
                    sources_summary_json, duration_sec, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    sync_type,
                    status,
                    int(added_papers),
                    int(total_papers),
                    json.dumps(sources_summary),
                    round(float(duration_sec), 2),
                    _utc_now(),
                ),
            )
    finally:
        conn.close()


def list_sync_logs(limit: int = 15) -> list[dict[str, Any]]:
    init_db()
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT * FROM sync_logs ORDER BY id DESC LIMIT ?", (int(limit),)
        ).fetchall()
        return [
            {
                "id": row["id"],
                "sync_type": row["sync_type"],
                "status": row["status"],
                "added_papers": row["added_papers"],
                "total_papers": row["total_papers"],
                "sources_summary": json.loads(row["sources_summary_json"]),
                "duration_sec": row["duration_sec"],
                "created_at": row["created_at"],
            }
            for row in rows
        ]
    finally:
        conn.close()


# ==============================================================================
# Anti-Overfitting Trial Ledger (Multiple Testing Audit Log)
# ==============================================================================
def _clean_float(val: Any) -> Optional[float]:
    if val is None:
        return None
    try:
        f = float(val)
        return f if math.isfinite(f) else None
    except (TypeError, ValueError):
        return None


def record_trial(
    strategy_id: str,
    params: dict[str, Any],
    sharpe: float,
    oos_sharpe: float,
    cagr_pct: float,
    max_drawdown_pct: float,
    source: str = "backtest",
) -> None:
    """Append an executed backtest/simulation trial to the immutable Trial Ledger."""
    init_db()
    conn = get_connection()
    try:
        with conn:
            conn.execute(
                """
                INSERT INTO trial_ledger (
                    strategy_id, params_json, sharpe, oos_sharpe,
                    cagr_pct, max_drawdown_pct, source, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    str(strategy_id),
                    json.dumps(params or {}, sort_keys=True),
                    _clean_float(sharpe),
                    _clean_float(oos_sharpe),
                    _clean_float(cagr_pct),
                    _clean_float(max_drawdown_pct),
                    str(source or "backtest"),
                    _utc_now(),
                ),
            )
    finally:
        conn.close()


def get_trial_stats(strategy_id: Optional[str] = None) -> dict[str, Any]:
    """Return Trial Ledger counts, cross-trial daily Sharpe variance, and recent trials."""
    init_db()
    conn = get_connection()
    try:
        total_trials = int(conn.execute("SELECT COUNT(*) FROM trial_ledger").fetchone()[0])
        if strategy_id:
            strategy_trials = int(
                conn.execute(
                    "SELECT COUNT(*) FROM trial_ledger WHERE strategy_id = ?",
                    (str(strategy_id),),
                ).fetchone()[0]
            )
            recent_rows = conn.execute(
                "SELECT * FROM trial_ledger WHERE strategy_id = ? ORDER BY id DESC LIMIT 20",
                (str(strategy_id),),
            ).fetchall()
        else:
            strategy_trials = total_trials
            recent_rows = conn.execute(
                "SELECT * FROM trial_ledger ORDER BY id DESC LIMIT 20"
            ).fetchall()

        sharpe_rows = conn.execute(
            "SELECT sharpe FROM trial_ledger WHERE sharpe IS NOT NULL"
        ).fetchall()
        sharpes = [float(r["sharpe"]) for r in sharpe_rows if r["sharpe"] is not None and math.isfinite(float(r["sharpe"]))]

        # Cross-trial daily Sharpe variance: Var(SR_ann / sqrt(252)) = Var(SR_ann) / 252
        if len(sharpes) >= 2:
            mean_sr = sum(sharpes) / len(sharpes)
            var_ann = sum((s - mean_sr) ** 2 for s in sharpes) / (len(sharpes) - 1)
            sharpe_var = round(var_ann / 252.0, 8)
        else:
            sharpe_var = 0.0

        recent_trials = [
            {
                "id": int(row["id"]),
                "strategy_id": row["strategy_id"],
                "params": json.loads(row["params_json"]),
                "sharpe": row["sharpe"],
                "oos_sharpe": row["oos_sharpe"],
                "cagr_pct": row["cagr_pct"],
                "max_drawdown_pct": row["max_drawdown_pct"],
                "source": row["source"],
                "created_at": row["created_at"],
            }
            for row in recent_rows
        ]
        return {
            "total_trials": total_trials,
            "strategy_trials": strategy_trials,
            "sharpe_var": sharpe_var,
            "recent_trials": recent_trials,
        }
    finally:
        conn.close()


def _row_to_portfolio(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "portfolio_id": row["portfolio_id"],
        "name": row["name"],
        "icon": row["icon"] or "💼",
        "color": row["color"] or "#a855f7",
        "default_mode": row["default_mode"] or "spot",
        "compare_strategy": row["compare_strategy"] or "none",
        "note": row["note"] or "",
        "created_at": row["created_at"],
    }


def list_my_portfolios() -> list[dict[str, Any]]:
    init_db()
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT * FROM my_portfolios ORDER BY created_at ASC"
        ).fetchall()
        if not rows:
            with conn:
                conn.execute(
                    """
                    INSERT INTO my_portfolios (
                        portfolio_id, name, icon, color, default_mode, compare_strategy, note, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    ("pf_main", "พอร์ตหลัก", "💼", "#a855f7", "spot", "none", "พอร์ตลงทุนหลัก", _utc_now()),
                )
            rows = conn.execute("SELECT * FROM my_portfolios ORDER BY created_at ASC").fetchall()
        return [_row_to_portfolio(r) for r in rows]
    finally:
        conn.close()


def upsert_my_portfolio(pf: dict[str, Any]) -> dict[str, Any]:
    init_db()
    pid = str(pf.get("portfolio_id") or f"pf_{int(datetime.now(timezone.utc).timestamp() * 1000)}").strip()
    name = str(pf.get("name") or "").strip()[:80]
    if not name:
        raise ValueError("portfolio name is required")
    icon = str(pf.get("icon") or "💼").strip()[:8] or "💼"
    color = str(pf.get("color") or "#a855f7").strip()[:24] or "#a855f7"
    default_mode = str(pf.get("default_mode") or "spot").strip().lower()
    if default_mode not in ("spot", "cfd"):
        default_mode = "spot"
    compare_strategy = str(pf.get("compare_strategy") or "none").strip()[:64] or "none"
    note = str(pf.get("note") or "").strip()[:200]
    created_at = str(pf.get("created_at") or _utc_now())

    conn = get_connection()
    try:
        with conn:
            conn.execute(
                """
                INSERT INTO my_portfolios (
                    portfolio_id, name, icon, color, default_mode, compare_strategy, note, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(portfolio_id) DO UPDATE SET
                    name = excluded.name,
                    icon = excluded.icon,
                    color = excluded.color,
                    default_mode = excluded.default_mode,
                    compare_strategy = excluded.compare_strategy,
                    note = excluded.note
                """,
                (pid, name, icon, color, default_mode, compare_strategy, note, created_at),
            )
        row = conn.execute("SELECT * FROM my_portfolios WHERE portfolio_id = ?", (pid,)).fetchone()
        return _row_to_portfolio(row)
    finally:
        conn.close()


def delete_my_portfolio(portfolio_id: str, reassign_to: str | None = None) -> dict[str, Any]:
    init_db()
    pid = str(portfolio_id or "").strip()
    conn = get_connection()
    try:
        all_rows = conn.execute("SELECT * FROM my_portfolios ORDER BY created_at ASC").fetchall()
        if len(all_rows) <= 1:
            raise ValueError("ต้องมีอย่างน้อย 1 พอร์ต")
        existing_ids = [r["portfolio_id"] for r in all_rows]
        if pid not in existing_ids:
            return {"deleted": False, "portfolio_id": pid, "remaining_portfolios": [_row_to_portfolio(r) for r in all_rows]}
        with conn:
            if reassign_to and reassign_to in existing_ids and reassign_to != pid:
                conn.execute(
                    "UPDATE my_portfolio_trades SET portfolio_id = ? WHERE portfolio_id = ?",
                    (reassign_to, pid),
                )
            else:
                conn.execute("DELETE FROM my_portfolio_trades WHERE portfolio_id = ?", (pid,))
            conn.execute("DELETE FROM my_portfolios WHERE portfolio_id = ?", (pid,))
        rem = conn.execute("SELECT * FROM my_portfolios ORDER BY created_at ASC").fetchall()
        return {"deleted": True, "portfolio_id": pid, "remaining_portfolios": [_row_to_portfolio(r) for r in rem]}
    finally:
        conn.close()


def _row_to_trade(row: sqlite3.Row) -> dict[str, Any]:
    keys = row.keys()
    pf_val = row["portfolio_id"] if "portfolio_id" in keys else "pf_main"
    jt_val = row["journal_tag"] if "journal_tag" in keys else "follow_signal"
    sp_val = row["signal_px"] if "signal_px" in keys else 0.0
    return {
        "trade_id": row["trade_id"],
        "portfolio_id": pf_val or "pf_main",
        "ticker": row["ticker"],
        "mode": row["mode"],
        "action": row["action"],
        "trade_date": row["trade_date"],
        "price": float(row["price"]),
        "qty": float(row["qty"]),
        "amount_usd": float(row["amount_usd"]),
        "fee_usd": float(row["fee_usd"]),
        "swap_usd": float(row["swap_usd"]),
        "account_type": row["account_type"] or "standard",
        "leverage": float(row["leverage"] or 200.0),
        "note": row["note"] or "",
        "journal_tag": str(jt_val or "follow_signal"),
        "signal_px": float(sp_val or 0.0),
        "created_at": row["created_at"],
    }


def list_my_portfolio_trades(portfolio_id: str | None = None) -> list[dict[str, Any]]:
    init_db()
    conn = get_connection()
    try:
        if portfolio_id and portfolio_id != "__ALL__":
            rows = conn.execute(
                "SELECT * FROM my_portfolio_trades WHERE portfolio_id = ? ORDER BY trade_date ASC, created_at ASC",
                (str(portfolio_id),),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM my_portfolio_trades ORDER BY trade_date ASC, created_at ASC"
            ).fetchall()
        return [_row_to_trade(r) for r in rows]
    finally:
        conn.close()


def upsert_my_portfolio_trade(trade: dict[str, Any]) -> dict[str, Any]:
    init_db()
    tid = str(trade.get("trade_id") or f"tr_{int(datetime.now(timezone.utc).timestamp() * 1000)}")
    portfolio_id = str(trade.get("portfolio_id") or "pf_main").strip() or "pf_main"
    ticker = str(trade.get("ticker") or "").strip().upper()
    if not ticker:
        raise ValueError("ticker is required")
    mode = str(trade.get("mode") or "spot").strip().lower()
    if mode not in ("spot", "cfd"):
        mode = "spot"
    action = str(trade.get("action") or "BUY").strip().upper()
    if action not in ("BUY", "SELL", "SHORT", "SPLIT"):
        action = "BUY"
    trade_date = str(trade.get("trade_date") or datetime.now(timezone.utc).strftime("%Y-%m-%d"))[:10]
    price = max(float(trade.get("price") or 0.0), 0.0)
    qty = max(float(trade.get("qty") or 0.0), 0.0)
    if action == "SPLIT":
        if qty <= 0.0:
            raise ValueError("split ratio must be > 0")
        price = 0.0
        amount_usd = 0.0
        swap_usd = 0.0
    else:
        amount_usd = max(float(trade.get("amount_usd") or (price * qty)), 0.0)
        swap_usd = float(trade.get("swap_usd") or 0.0)
    fee_usd = max(float(trade.get("fee_usd") or 0.0), 0.0)
    account_type = str(trade.get("account_type") or "standard").strip().lower()
    leverage = max(float(trade.get("leverage") or 200.0), 1.0)
    note = str(trade.get("note") or "").strip()[:300]
    journal_tag = str(trade.get("journal_tag") or "follow_signal").strip().lower()
    if journal_tag not in ("follow_signal", "dca_plan", "fomo", "panic_cut", "late_fill", "manual_override"):
        journal_tag = "follow_signal"
    signal_px = max(float(trade.get("signal_px") or 0.0), 0.0)
    created_at = str(trade.get("created_at") or _utc_now())

    conn = get_connection()
    try:
        with conn:
            conn.execute(
                """
                INSERT INTO my_portfolio_trades (
                    trade_id, portfolio_id, ticker, mode, action, trade_date,
                    price, qty, amount_usd, fee_usd, swap_usd,
                    account_type, leverage, note, journal_tag, signal_px, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(trade_id) DO UPDATE SET
                    portfolio_id = excluded.portfolio_id,
                    ticker = excluded.ticker,
                    mode = excluded.mode,
                    action = excluded.action,
                    trade_date = excluded.trade_date,
                    price = excluded.price,
                    qty = excluded.qty,
                    amount_usd = excluded.amount_usd,
                    fee_usd = excluded.fee_usd,
                    swap_usd = excluded.swap_usd,
                    account_type = excluded.account_type,
                    leverage = excluded.leverage,
                    note = excluded.note,
                    journal_tag = excluded.journal_tag,
                    signal_px = excluded.signal_px
                """,
                (
                    tid, portfolio_id, ticker, mode, action, trade_date,
                    price, qty, amount_usd, fee_usd, swap_usd,
                    account_type, leverage, note, journal_tag, signal_px, created_at,
                ),
            )
        row = conn.execute("SELECT * FROM my_portfolio_trades WHERE trade_id = ?", (tid,)).fetchone()
        return _row_to_trade(row)
    finally:
        conn.close()


def delete_my_portfolio_trade(trade_id: str) -> bool:
    init_db()
    conn = get_connection()
    try:
        with conn:
            cur = conn.execute("DELETE FROM my_portfolio_trades WHERE trade_id = ?", (str(trade_id),))
            return cur.rowcount > 0
    finally:
        conn.close()


def clear_my_portfolio_trades(portfolio_id: str | None = None) -> int:
    init_db()
    conn = get_connection()
    try:
        with conn:
            if portfolio_id and portfolio_id != "__ALL__":
                cur = conn.execute(
                    "DELETE FROM my_portfolio_trades WHERE portfolio_id = ?",
                    (str(portfolio_id),),
                )
            else:
                cur = conn.execute("DELETE FROM my_portfolio_trades")
            return int(cur.rowcount)
    finally:
        conn.close()


def save_strategy_param_override(
    strategy_id: str,
    params: dict[str, Any],
    reason_th: str = "",
    before_sharpe: Optional[float] = None,
    after_sharpe: Optional[float] = None,
    before_oos_sharpe: Optional[float] = None,
    after_oos_sharpe: Optional[float] = None,
    before_tier: Optional[str] = None,
    after_tier: Optional[str] = None,
) -> dict[str, Any]:
    init_db()
    now = _utc_now()
    conn = get_connection()
    try:
        with conn:
            conn.execute(
                """
                INSERT INTO strategy_param_overrides (
                    strategy_id, params_json, reason_th,
                    before_sharpe, after_sharpe, before_oos_sharpe, after_oos_sharpe,
                    before_tier, after_tier, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(strategy_id) DO UPDATE SET
                    params_json = excluded.params_json,
                    reason_th = excluded.reason_th,
                    before_sharpe = excluded.before_sharpe,
                    after_sharpe = excluded.after_sharpe,
                    before_oos_sharpe = excluded.before_oos_sharpe,
                    after_oos_sharpe = excluded.after_oos_sharpe,
                    before_tier = excluded.before_tier,
                    after_tier = excluded.after_tier,
                    updated_at = excluded.updated_at
                """,
                (
                    str(strategy_id),
                    json.dumps(params),
                    str(reason_th or ""),
                    before_sharpe,
                    after_sharpe,
                    before_oos_sharpe,
                    after_oos_sharpe,
                    before_tier,
                    after_tier,
                    now,
                ),
            )
        return get_strategy_param_override(strategy_id) or {}
    finally:
        conn.close()


def get_strategy_param_override(strategy_id: str) -> Optional[dict[str, Any]]:
    init_db()
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT * FROM strategy_param_overrides WHERE strategy_id = ?",
            (str(strategy_id),),
        ).fetchone()
        if not row:
            return None
        return {
            "strategy_id": row["strategy_id"],
            "params": json.loads(row["params_json"]),
            "reason_th": row["reason_th"] or "",
            "before_sharpe": row["before_sharpe"],
            "after_sharpe": row["after_sharpe"],
            "before_oos_sharpe": row["before_oos_sharpe"],
            "after_oos_sharpe": row["after_oos_sharpe"],
            "before_tier": row["before_tier"],
            "after_tier": row["after_tier"],
            "updated_at": row["updated_at"],
        }
    finally:
        conn.close()


def get_all_strategy_param_overrides() -> dict[str, dict[str, Any]]:
    init_db()
    conn = get_connection()
    try:
        rows = conn.execute("SELECT * FROM strategy_param_overrides ORDER BY updated_at DESC").fetchall()
        out: dict[str, dict[str, Any]] = {}
        for row in rows:
            out[row["strategy_id"]] = {
                "strategy_id": row["strategy_id"],
                "params": json.loads(row["params_json"]),
                "reason_th": row["reason_th"] or "",
                "before_sharpe": row["before_sharpe"],
                "after_sharpe": row["after_sharpe"],
                "before_oos_sharpe": row["before_oos_sharpe"],
                "after_oos_sharpe": row["after_oos_sharpe"],
                "before_tier": row["before_tier"],
                "after_tier": row["after_tier"],
                "updated_at": row["updated_at"],
            }
        return out
    finally:
        conn.close()


def get_alert_settings() -> dict[str, Any]:
    import webhook_alerts
    conn = get_connection()
    try:
        row = conn.execute("SELECT json_data FROM alert_settings WHERE id = 1").fetchone()
        if not row:
            return dict(webhook_alerts.DEFAULT_ALERT_SETTINGS)
        return webhook_alerts.merge_with_defaults(json.loads(row["json_data"]))
    except Exception:
        return dict(webhook_alerts.DEFAULT_ALERT_SETTINGS)
    finally:
        conn.close()


def save_alert_settings(patch: dict[str, Any]) -> dict[str, Any]:
    import webhook_alerts
    cur = get_alert_settings()
    # Keep existing secret if UI sends empty/masked value intentionally unchanged
    for sk in ("telegram_bot_token", "discord_webhook_url"):
        if sk in patch:
            val = str(patch[sk] or "").strip()
            if val.startswith("••••") or val == "__KEEP__":
                patch = {k: v for k, v in patch.items() if k != sk}
    merged = dict(cur)
    merged.update(patch)
    clean = webhook_alerts.merge_with_defaults(merged)
    conn = get_connection()
    try:
        with conn:
            conn.execute(
                """
                INSERT INTO alert_settings (id, json_data, updated_at) VALUES (1, ?, ?)
                ON CONFLICT(id) DO UPDATE SET json_data=excluded.json_data, updated_at=excluded.updated_at
                """,
                (json.dumps(clean), _utc_now()),
            )
        return clean
    finally:
        conn.close()


def record_alert_history(entry: dict[str, Any]) -> int:
    conn = get_connection()
    try:
        with conn:
            cur = conn.execute(
                """
                INSERT INTO alert_history (alert_type, severity, channel, message, status, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    str(entry.get("alert_type") or "INFO"),
                    str(entry.get("severity") or "INFO"),
                    str(entry.get("channel") or ""),
                    str(entry.get("message") or ""),
                    str(entry.get("status") or "logged"),
                    _utc_now(),
                ),
            )
            return int(cur.lastrowid or 0)
    finally:
        conn.close()


def list_alert_history(limit: int = 30) -> list[dict[str, Any]]:
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT * FROM alert_history ORDER BY id DESC LIMIT ?",
            (int(limit),),
        ).fetchall()
        return [
            {
                "id": int(r["id"]),
                "alert_type": r["alert_type"],
                "severity": r["severity"],
                "channel": r["channel"],
                "message": r["message"],
                "status": r["status"],
                "created_at": r["created_at"],
            }
            for r in rows
        ]
    finally:
        conn.close()


def delete_strategy_param_override(strategy_id: str) -> bool:
    init_db()
    conn = get_connection()
    try:
        with conn:
            cur = conn.execute(
                "DELETE FROM strategy_param_overrides WHERE strategy_id = ?",
                (str(strategy_id),),
            )
            return cur.rowcount > 0
    finally:
        conn.close()


def record_alpha_regen_event(
    strategy_id: str,
    action_type: str,
    summary_th: str,
    target_id: Optional[str] = None,
    before_payload: Optional[dict[str, Any]] = None,
    after_payload: Optional[dict[str, Any]] = None,
) -> int:
    init_db()
    conn = get_connection()
    try:
        with conn:
            cur = conn.execute(
                """
                INSERT INTO alpha_regen_history (
                    strategy_id, action_type, target_id, summary_th,
                    before_json, after_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    str(strategy_id),
                    str(action_type),
                    str(target_id) if target_id else None,
                    str(summary_th or ""),
                    json.dumps(before_payload) if before_payload is not None else None,
                    json.dumps(after_payload) if after_payload is not None else None,
                    _utc_now(),
                ),
            )
            return int(cur.lastrowid or 0)
    finally:
        conn.close()


def list_alpha_regen_history(limit: int = 50) -> list[dict[str, Any]]:
    init_db()
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT * FROM alpha_regen_history ORDER BY id DESC LIMIT ?",
            (int(limit),),
        ).fetchall()
        out: list[dict[str, Any]] = []
        for row in rows:
            out.append(
                {
                    "id": int(row["id"]),
                    "strategy_id": row["strategy_id"],
                    "action_type": row["action_type"],
                    "target_id": row["target_id"],
                    "summary_th": row["summary_th"],
                    "before": json.loads(row["before_json"]) if row["before_json"] else None,
                    "after": json.loads(row["after_json"]) if row["after_json"] else None,
                    "created_at": row["created_at"],
                }
            )
        return out
    finally:
        conn.close()


def get_alert_settings() -> dict[str, Any]:
    import webhook_alerts
    conn = get_connection()
    try:
        row = conn.execute("SELECT json_data FROM alert_settings WHERE id = 1").fetchone()
        if not row:
            return dict(webhook_alerts.DEFAULT_ALERT_SETTINGS)
        return webhook_alerts.merge_with_defaults(json.loads(row["json_data"]))
    except Exception:
        return dict(webhook_alerts.DEFAULT_ALERT_SETTINGS)
    finally:
        conn.close()


def save_alert_settings(patch: dict[str, Any]) -> dict[str, Any]:
    import webhook_alerts
    cur = get_alert_settings()
    # Keep existing secret if UI sends empty/masked value intentionally unchanged
    for sk in ("telegram_bot_token", "discord_webhook_url"):
        if sk in patch:
            val = str(patch[sk] or "").strip()
            if val.startswith("••••") or val == "__KEEP__":
                patch = {k: v for k, v in patch.items() if k != sk}
    merged = dict(cur)
    merged.update(patch)
    clean = webhook_alerts.merge_with_defaults(merged)
    conn = get_connection()
    try:
        with conn:
            conn.execute(
                """
                INSERT INTO alert_settings (id, json_data, updated_at) VALUES (1, ?, ?)
                ON CONFLICT(id) DO UPDATE SET json_data=excluded.json_data, updated_at=excluded.updated_at
                """,
                (json.dumps(clean), _utc_now()),
            )
        return clean
    finally:
        conn.close()


def record_alert_history(entry: dict[str, Any]) -> int:
    conn = get_connection()
    try:
        with conn:
            cur = conn.execute(
                """
                INSERT INTO alert_history (alert_type, severity, channel, message, status, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    str(entry.get("alert_type") or "INFO"),
                    str(entry.get("severity") or "INFO"),
                    str(entry.get("channel") or ""),
                    str(entry.get("message") or ""),
                    str(entry.get("status") or "logged"),
                    _utc_now(),
                ),
            )
            return int(cur.lastrowid or 0)
    finally:
        conn.close()


def list_alert_history(limit: int = 30) -> list[dict[str, Any]]:
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT * FROM alert_history ORDER BY id DESC LIMIT ?",
            (int(limit),),
        ).fetchall()
        return [
            {
                "id": int(r["id"]),
                "alert_type": r["alert_type"],
                "severity": r["severity"],
                "channel": r["channel"],
                "message": r["message"],
                "status": r["status"],
                "created_at": r["created_at"],
            }
            for r in rows
        ]
    finally:
        conn.close()


def get_all_forward_inceptions() -> dict[str, dict[str, Any]]:
    init_db()
    conn = get_connection()
    try:
        rows = conn.execute("SELECT * FROM forward_test_inception").fetchall()
        return {
            str(r["strategy_id"]): {
                "strategy_id": str(r["strategy_id"]),
                "inception_date": str(r["inception_date"]),
                "backtest_sharpe": float(r["backtest_sharpe"] or 0.0),
                "backtest_cagr_pct": float(r["backtest_cagr_pct"] or 0.0),
                "backtest_vol_pct": float(r["backtest_vol_pct"] or 0.0),
                "updated_at": str(r["updated_at"]),
            }
            for r in rows
        }
    finally:
        conn.close()


def ensure_forward_inceptions(records: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Insert missing shadow forward-test inception dates without overwriting existing rows."""
    init_db()
    now = _utc_now()
    conn = get_connection()
    try:
        with conn:
            for rec in records:
                conn.execute(
                    """
                    INSERT OR IGNORE INTO forward_test_inception (
                        strategy_id, inception_date, backtest_sharpe,
                        backtest_cagr_pct, backtest_vol_pct, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        str(rec["strategy_id"]),
                        str(rec.get("inception_date") or "2026-09-01"),
                        float(rec.get("backtest_sharpe") or 0.0),
                        float(rec.get("backtest_cagr_pct") or 0.0),
                        float(rec.get("backtest_vol_pct") or 0.0),
                        now,
                    ),
                )
    finally:
        conn.close()
    return get_all_forward_inceptions()
