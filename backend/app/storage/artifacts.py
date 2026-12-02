"""SQLite persistence for analysis runs and generated reports (same database file as investigation cases)."""
from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any, Iterator

from app.core.config import db_path

SCHEMA = """
CREATE TABLE IF NOT EXISTS analyses (
  id TEXT PRIMARY KEY, seq INTEGER UNIQUE NOT NULL, dataset_id TEXT NOT NULL, data_source TEXT NOT NULL,
  config TEXT NOT NULL, summary TEXT NOT NULL, results TEXT NOT NULL, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS reports (
  id TEXT PRIMARY KEY, seq INTEGER UNIQUE NOT NULL, account_id TEXT NOT NULL, data_source TEXT NOT NULL,
  investigation_id TEXT, body TEXT NOT NULL, created_at TEXT NOT NULL
);
"""


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


@contextmanager
def connect() -> Iterator[sqlite3.Connection]:
    target = db_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(target, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _next(conn: sqlite3.Connection, table: str) -> int:
    return int(conn.execute(f"SELECT COALESCE(MAX(seq), 0) + 1 FROM {table}").fetchone()[0])  # table is a constant below


def save_analysis(dataset_id: str, data_source: str, config: dict, summary: dict, results: list[dict]) -> dict[str, Any]:
    with connect() as conn:
        seq = _next(conn, "analyses")
        aid, created = f"AN-{seq:04d}", now()
        conn.execute("INSERT INTO analyses VALUES (?,?,?,?,?,?,?,?)",
                     (aid, seq, dataset_id, data_source, json.dumps(config), json.dumps(summary), json.dumps(results), created))
    return {"analysis_id": aid, "created_at": created}


def get_analysis_row(analysis_id: str) -> dict[str, Any] | None:
    with connect() as conn:
        r = conn.execute("SELECT * FROM analyses WHERE id=?", (analysis_id,)).fetchone()
    if r is None:
        return None
    return {"analysis_id": r["id"], "dataset_id": r["dataset_id"], "data_source": r["data_source"], "created_at": r["created_at"],
            "config": json.loads(r["config"]), "summary": json.loads(r["summary"]), "results": json.loads(r["results"])}


def save_report(account_id: str, data_source: str, investigation_id: str | None, body_builder) -> dict[str, Any]:
    """`body_builder(report_id, created_at)` returns the report dict, so the id is part of the stored body."""
    with connect() as conn:
        seq = _next(conn, "reports")
        rid, created = f"RPT-{seq:04d}", now()
        body = body_builder(rid, created)
        conn.execute("INSERT INTO reports VALUES (?,?,?,?,?,?,?)",
                     (rid, seq, account_id, data_source, investigation_id, json.dumps(body), created))
    return body


def get_report(report_id: str) -> dict[str, Any] | None:
    with connect() as conn:
        r = conn.execute("SELECT body FROM reports WHERE id=?", (report_id,)).fetchone()
    return None if r is None else json.loads(r["body"])


def list_reports(account_id: str | None = None, limit: int = 50) -> list[dict[str, Any]]:
    with connect() as conn:
        q, args = "SELECT id, account_id, data_source, investigation_id, created_at FROM reports", []
        if account_id:
            q += " WHERE account_id=?"
            args.append(account_id)
        rows = conn.execute(q + " ORDER BY seq DESC LIMIT ?", (*args, limit)).fetchall()
    return [dict(r) for r in rows]
