"""In-memory chronological dataset split and live transaction stream replay for demos.

Splits the active dataset into an initial historical slice and a chronological
queue of upcoming transactions without modifying CSV files on disk.
"""
from __future__ import annotations

from datetime import datetime, timezone
import threading
import time
from typing import Any

import pandas as pd

from app.data import schemas as S
from app.graph.scoring import AnalysisResult
from app.services.serializers import iso

_lock = threading.Lock()

_session: dict[str, Any] = {
    "active": False,
    "dataset_id": None,
    "source": None,
    "directed": True,
    "accounts": None,
    "base_tx": None,
    "queue_tx": None,
    "live_tx": None,
    "cursor": 0,
    "initial_ratio": 0.9,
    "batch_size": 100,
    "started_at": None,
    "last_step_ms": None,
}


def is_active() -> bool:
    with _lock:
        return bool(_session["active"])


def current_dataset() -> tuple[pd.DataFrame, pd.DataFrame, str, bool] | None:
    """Return (accounts, live_tx, source, directed) if stream replay mode is active."""
    with _lock:
        if not _session["active"] or _session["accounts"] is None or _session["live_tx"] is None:
            return None
        return _session["accounts"], _session["live_tx"], _session["source"], bool(_session["directed"])


def _status_unlocked() -> dict[str, Any]:
    if not _session["active"] or _session["base_tx"] is None or _session["queue_tx"] is None:
        return {
            "active": False,
            "dataset_id": None,
            "data_source": None,
            "initial_count": 0,
            "streamed_count": 0,
            "remaining_count": 0,
            "current_count": 0,
            "total_count": 0,
            "progress_pct": 100.0,
            "initial_ratio": _session["initial_ratio"],
            "batch_size": _session["batch_size"],
            "latest_timestamp": None,
            "started_at": None,
            "last_step_ms": None,
            "completed": False,
        }
    initial_count = int(len(_session["base_tx"]))
    queue_len = int(len(_session["queue_tx"]))
    streamed_count = int(_session["cursor"])
    total_count = initial_count + queue_len
    current_count = initial_count + streamed_count
    remaining_count = max(0, queue_len - streamed_count)
    live_tx: pd.DataFrame = _session["live_tx"]
    latest_ts = None
    if not live_tx.empty and S.TIMESTAMP in live_tx.columns:
        latest_ts = iso(live_tx[S.TIMESTAMP].max())
    pct = round((current_count / total_count) * 100.0, 1) if total_count > 0 else 100.0
    return {
        "active": True,
        "dataset_id": _session["dataset_id"],
        "data_source": _session["source"],
        "initial_count": initial_count,
        "streamed_count": streamed_count,
        "remaining_count": remaining_count,
        "current_count": current_count,
        "total_count": total_count,
        "progress_pct": pct,
        "initial_ratio": float(_session["initial_ratio"]),
        "batch_size": int(_session["batch_size"]),
        "latest_timestamp": latest_ts,
        "started_at": _session["started_at"],
        "last_step_ms": _session["last_step_ms"],
        "completed": remaining_count == 0,
    }


def status() -> dict[str, Any]:
    with _lock:
        return _status_unlocked()


def start(
    accounts: pd.DataFrame,
    full_tx: pd.DataFrame,
    source: str,
    directed: bool,
    dataset_id: str | None,
    *,
    initial_ratio: float = 0.9,
    batch_size: int = 100,
) -> tuple[pd.DataFrame, pd.DataFrame, str, bool, dict[str, Any]]:
    """Split `full_tx` chronologically into base_tx + queue_tx and activate stream mode."""
    ordered = full_tx.sort_values([S.TIMESTAMP, S.TRANSACTION_ID], kind="mergesort").reset_index(drop=True)
    n = len(ordered)
    if n <= 1:
        split_idx = n
    else:
        split_idx = max(1, min(n - 1, int(round(n * initial_ratio))))
    base_tx = ordered.iloc[:split_idx].reset_index(drop=True)
    queue_tx = ordered.iloc[split_idx:].reset_index(drop=True)
    live_tx = base_tx.copy()

    with _lock:
        _session.update(
            active=True,
            dataset_id=dataset_id,
            source=source,
            directed=directed,
            accounts=accounts,
            base_tx=base_tx,
            queue_tx=queue_tx,
            live_tx=live_tx,
            cursor=0,
            initial_ratio=float(initial_ratio),
            batch_size=int(batch_size),
            started_at=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            last_step_ms=None,
        )
        st = _status_unlocked()
    return accounts, live_tx, source, directed, st


def advance(batch_size: int | None = None) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, str, bool, dict[str, Any]]:
    """Advance stream cursor by `batch_size` rows and return (accounts, new_rows, live_tx, source, directed, status)."""
    with _lock:
        if not _session["active"] or _session["base_tx"] is None or _session["queue_tx"] is None:
            raise RuntimeError("Stream session is not active.")
        queue_tx: pd.DataFrame = _session["queue_tx"]
        base_tx: pd.DataFrame = _session["base_tx"]
        prev_cursor = int(_session["cursor"])
        step_n = int(batch_size or _session["batch_size"])
        new_cursor = min(len(queue_tx), prev_cursor + max(1, step_n))
        new_rows = queue_tx.iloc[prev_cursor:new_cursor].reset_index(drop=True)
        live_tx = (
            pd.concat([base_tx, queue_tx.iloc[:new_cursor]], ignore_index=True)
            if new_cursor > 0
            else base_tx.copy()
        )
        _session["cursor"] = new_cursor
        _session["live_tx"] = live_tx
        if batch_size is not None:
            _session["batch_size"] = int(batch_size)
        st = _status_unlocked()
        return _session["accounts"], new_rows, live_tx, _session["source"], bool(_session["directed"]), st


def record_step_timing(elapsed_ms: float) -> dict[str, Any]:
    with _lock:
        _session["last_step_ms"] = round(float(elapsed_ms), 1)
        return _status_unlocked()


def reset() -> dict[str, Any]:
    with _lock:
        _session.update(
            active=False,
            dataset_id=None,
            source=None,
            directed=True,
            accounts=None,
            base_tx=None,
            queue_tx=None,
            live_tx=None,
            cursor=0,
            started_at=None,
            last_step_ms=None,
        )
        return _status_unlocked()


def summarize_delta(
    prev_analysis: AnalysisResult | None,
    next_analysis: AnalysisResult,
    new_rows: pd.DataFrame,
    *,
    max_tx: int = 20,
    max_changes: int = 12,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], int]:
    """Compute newly ingested transaction samples and account risk escalations."""
    high_accounts = {
        aid for aid, sc in next_analysis.scores.items() if sc.risk_level == "HIGH"
    }
    tx_items: list[dict[str, Any]] = []
    if not new_rows.empty:
        # Show the newest transactions in the batch first for a crisp live feed.
        tail = new_rows.tail(max_tx).iloc[::-1]
        for r in tail.to_dict("records"):
            src = str(r.get(S.SOURCE, r.get("source_account", "")))
            dst = str(r.get(S.DESTINATION, r.get("target_account", "")))
            tx_items.append({
                "transaction_id": str(r.get(S.TRANSACTION_ID, "")),
                "timestamp": iso(r.get(S.TIMESTAMP)),
                "source_account_id": src,
                "destination_account_id": dst,
                "amount": round(float(r.get(S.AMOUNT, 0) or 0), 2),
                "currency": str(r.get(S.CURRENCY, "USD") or "USD"),
                "transaction_type": str(r.get(S.TRANSACTION_TYPE, "TRANSFER") or "TRANSFER"),
                "involves_high_risk": (src in high_accounts) or (dst in high_accounts),
            })

    rank_order = {"LOW": 0, "MEDIUM": 1, "HIGH": 2}
    changes: list[dict[str, Any]] = []
    escalated_count = 0

    if prev_analysis is not None:
        prev_scores = prev_analysis.scores
        for aid, cur in next_analysis.scores.items():
            old = prev_scores.get(aid)
            if old is None:
                continue
            cur_score = int(round(cur.risk_score))
            old_score = int(round(old.risk_score))
            delta = cur_score - old_score
            cur_rules = {h.code for h in cur.rules}
            old_rules = {h.code for h in old.rules}
            new_flags = sorted(cur_rules - old_rules)
            escalated = rank_order.get(cur.risk_level, 0) > rank_order.get(old.risk_level, 0)
            if escalated:
                escalated_count += 1
            if delta > 0 or escalated or new_flags:
                changes.append({
                    "account_id": aid,
                    "before_score": old_score,
                    "after_score": cur_score,
                    "delta": delta,
                    "before_level": old.risk_level,
                    "after_level": cur.risk_level,
                    "escalated": escalated,
                    "new_flags": new_flags,
                })
        changes.sort(
            key=lambda c: (not c["escalated"], -c["delta"], -c["after_score"], c["account_id"])
        )

    return tx_items, changes[:max_changes], escalated_count
