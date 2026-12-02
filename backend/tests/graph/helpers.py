"""Small builders for hand-made transaction tables with known answers."""
from __future__ import annotations

import pandas as pd

from app.data import schemas as S

T0 = pd.Timestamp("2026-01-01T00:00:00Z")


def make_tx(rows: list[tuple[str, str, float, float]]) -> pd.DataFrame:
    """rows: (source, destination, amount, hours_after_T0). Transaction ids are T001, T002, ... in input order."""
    return pd.DataFrame({
        S.TRANSACTION_ID: [f"T{i + 1:03d}" for i in range(len(rows))],
        S.TIMESTAMP: [T0 + pd.Timedelta(hours=h) for _, _, _, h in rows],
        S.SOURCE: [r[0] for r in rows],
        S.DESTINATION: [r[1] for r in rows],
        S.AMOUNT: [float(r[2]) for r in rows],
        S.CURRENCY: "USD",
        S.TRANSACTION_STATUS: "COMPLETED",
    })


def make_accounts(ids: list[str], opened: str = "2020-01-01T00:00:00Z", types: dict[str, str] | None = None) -> pd.DataFrame:
    types = types or {}
    return pd.DataFrame({
        S.ACCOUNT_ID: ids,
        S.ACCOUNT_TYPE: [types.get(i, "PERSONAL") for i in ids],
        S.ACCOUNT_STATUS: "ACTIVE",
        S.ACCOUNT_OPENED_AT: pd.Timestamp(opened),
    })


def accounts_for(tx: pd.DataFrame, **kw) -> pd.DataFrame:
    ids = sorted(set(tx[S.SOURCE]) | set(tx[S.DESTINATION]))
    return make_accounts(ids, **kw)
