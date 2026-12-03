"""SQLite persistence for investigation cases (accounts, notes, evidence).

One short-lived connection per call keeps this safe for FastAPI's thread pool.
Evidence only ever stores references (transaction ids); the records themselves
are always resolved from the loaded dataset, never copied.
"""
from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator

from app.core.config import db_path

SCHEMA = """
CREATE TABLE IF NOT EXISTS investigations (
  id TEXT PRIMARY KEY,
  seq INTEGER UNIQUE NOT NULL,
  title TEXT NOT NULL,
  description TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL,
  data_source TEXT NOT NULL,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS investigation_accounts (
  investigation_id TEXT NOT NULL REFERENCES investigations(id) ON DELETE CASCADE,
  account_id TEXT NOT NULL,
  added_at TEXT NOT NULL,
  PRIMARY KEY (investigation_id, account_id)
);
CREATE TABLE IF NOT EXISTS investigation_notes (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  investigation_id TEXT NOT NULL REFERENCES investigations(id) ON DELETE CASCADE,
  body TEXT NOT NULL,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS investigation_evidence (
  evidence_id TEXT PRIMARY KEY,
  investigation_id TEXT NOT NULL REFERENCES investigations(id) ON DELETE CASCADE,
  evidence_no INTEGER NOT NULL,
  kind TEXT NOT NULL,
  transaction_ids TEXT NOT NULL,
  note TEXT NOT NULL DEFAULT '',
  added_at TEXT NOT NULL
);
"""


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


@contextmanager
def connect(path: Path | None = None) -> Iterator[sqlite3.Connection]:
    target = path or db_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(target, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(SCHEMA)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _hydrate(conn: sqlite3.Connection, row: sqlite3.Row) -> dict:
    iid = row["id"]
    accounts = [r["account_id"] for r in conn.execute(
        "SELECT account_id FROM investigation_accounts WHERE investigation_id=? ORDER BY rowid", (iid,))]
    notes = [dict(id=r["id"], body=r["body"], created_at=r["created_at"]) for r in conn.execute(
        "SELECT id, body, created_at FROM investigation_notes WHERE investigation_id=? ORDER BY id", (iid,))]
    evidence = [dict(evidence_id=r["evidence_id"], kind=r["kind"], transaction_ids=json.loads(r["transaction_ids"]),
                     note=r["note"], added_at=r["added_at"]) for r in conn.execute(
        "SELECT * FROM investigation_evidence WHERE investigation_id=? ORDER BY evidence_no", (iid,))]
    return {"id": iid, "title": row["title"], "description": row["description"], "status": row["status"],
            "data_source": row["data_source"], "created_at": row["created_at"], "updated_at": row["updated_at"],
            "account_ids": accounts, "notes": notes, "evidence": evidence}


def _touch(conn: sqlite3.Connection, iid: str) -> None:
    conn.execute("UPDATE investigations SET updated_at=? WHERE id=?", (_now(), iid))


def create(title: str, description: str, account_ids: list[str], data_source: str, *, evidence=()) -> dict:
    with connect() as conn:
        conn.execute("BEGIN IMMEDIATE")
        seq = conn.execute("SELECT COALESCE(MAX(seq), 0) + 1 FROM investigations").fetchone()[0]
        iid, now = f"INV-{seq:04d}", _now()
        conn.execute("INSERT INTO investigations VALUES (?,?,?,?,?,?,?,?)",
                     (iid, seq, title, description, "open", data_source, now, now))
        for acct in dict.fromkeys(account_ids):
            conn.execute("INSERT INTO investigation_accounts VALUES (?,?,?)", (iid, acct, now))
        for index, item in enumerate(evidence, start=1):
            conn.execute("INSERT INTO investigation_evidence VALUES (?,?,?,?,?,?,?)",
                         (f"{iid}-EV{index:03d}", iid, index, item.kind, json.dumps(item.transaction_ids), item.note, now))
        return _hydrate(conn, conn.execute("SELECT * FROM investigations WHERE id=?", (iid,)).fetchone())


def get(iid: str) -> dict | None:
    with connect() as conn:
        row = conn.execute("SELECT * FROM investigations WHERE id=?", (iid,)).fetchone()
        return _hydrate(conn, row) if row else None


def list_all(status: str | None, page: int, page_size: int) -> tuple[list[dict], int]:
    where, args = ("WHERE status=?", [status]) if status else ("", [])
    with connect() as conn:
        total = conn.execute(f"SELECT COUNT(*) FROM investigations {where}", args).fetchone()[0]
        rows = conn.execute(f"SELECT * FROM investigations {where} ORDER BY seq DESC LIMIT ? OFFSET ?",
                            [*args, page_size, (page - 1) * page_size]).fetchall()
        return [_hydrate(conn, r) for r in rows], int(total)


def update(iid: str, **fields: str | None) -> dict | None:
    with connect() as conn:
        if not conn.execute("SELECT 1 FROM investigations WHERE id=?", (iid,)).fetchone():
            return None
        for key in ("title", "description", "status"):
            if fields.get(key) is not None:
                conn.execute(f"UPDATE investigations SET {key}=? WHERE id=?", (fields[key], iid))
        _touch(conn, iid)
        return _hydrate(conn, conn.execute("SELECT * FROM investigations WHERE id=?", (iid,)).fetchone())


def delete(iid: str) -> bool:
    with connect() as conn:
        return conn.execute("DELETE FROM investigations WHERE id=?", (iid,)).rowcount > 0


def add_account(iid: str, account_id: str) -> dict | None:
    with connect() as conn:
        if not conn.execute("SELECT 1 FROM investigations WHERE id=?", (iid,)).fetchone():
            return None
        conn.execute("INSERT OR IGNORE INTO investigation_accounts VALUES (?,?,?)", (iid, account_id, _now()))
        _touch(conn, iid)
        return _hydrate(conn, conn.execute("SELECT * FROM investigations WHERE id=?", (iid,)).fetchone())


def remove_account(iid: str, account_id: str) -> dict | None:
    with connect() as conn:
        if not conn.execute("SELECT 1 FROM investigations WHERE id=?", (iid,)).fetchone():
            return None
        conn.execute("DELETE FROM investigation_accounts WHERE investigation_id=? AND account_id=?", (iid, account_id))
        _touch(conn, iid)
        return _hydrate(conn, conn.execute("SELECT * FROM investigations WHERE id=?", (iid,)).fetchone())


def add_note(iid: str, body: str) -> dict | None:
    with connect() as conn:
        if not conn.execute("SELECT 1 FROM investigations WHERE id=?", (iid,)).fetchone():
            return None
        conn.execute("INSERT INTO investigation_notes (investigation_id, body, created_at) VALUES (?,?,?)",
                     (iid, body, _now()))
        _touch(conn, iid)
        return _hydrate(conn, conn.execute("SELECT * FROM investigations WHERE id=?", (iid,)).fetchone())


def add_evidence(iid: str, kind: str, transaction_ids: list[str], note: str) -> dict | None:
    with connect() as conn:
        conn.execute("BEGIN IMMEDIATE")
        if not conn.execute("SELECT 1 FROM investigations WHERE id=?", (iid,)).fetchone():
            return None
        n = conn.execute("SELECT COALESCE(MAX(evidence_no), 0) + 1 FROM investigation_evidence WHERE investigation_id=?",
                         (iid,)).fetchone()[0]
        conn.execute("INSERT INTO investigation_evidence VALUES (?,?,?,?,?,?,?)",
                     (f"{iid}-EV{n:03d}", iid, n, kind, json.dumps(transaction_ids), note, _now()))
        _touch(conn, iid)
        return _hydrate(conn, conn.execute("SELECT * FROM investigations WHERE id=?", (iid,)).fetchone())


def remove_evidence(iid: str, evidence_id: str) -> dict | None:
    with connect() as conn:
        if not conn.execute("SELECT 1 FROM investigations WHERE id=?", (iid,)).fetchone():
            return None
        conn.execute("DELETE FROM investigation_evidence WHERE investigation_id=? AND evidence_id=?",
                     (iid, evidence_id))
        _touch(conn, iid)
        return _hydrate(conn, conn.execute("SELECT * FROM investigations WHERE id=?", (iid,)).fetchone())
