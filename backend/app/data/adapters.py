"""Optional adapter for IBM AMLSim-style CSV files.

AMLSim output files are NOT shipped with this repository and this adapter has
only been exercised against small hand-written fixtures that follow the column
names documented by AMLSim, not against real AMLSim output. Treat it as
unverified until real files are supplied.

AMLSim does not provide several fields required by the canonical schema, so the
adapter fills documented defaults and reports every assumption it made.
"""
from __future__ import annotations

import pandas as pd

from app.data import schemas as S

EPOCH = pd.Timestamp("2000-01-01", tz="UTC")


def _first(df: pd.DataFrame, names: list[str]) -> str | None:
    lookup = {str(c).lower(): c for c in df.columns}
    for n in names:
        if n.lower() in lookup:
            return lookup[n.lower()]
    return None


def amlsim_to_canonical(
    accounts: pd.DataFrame,
    transactions: pd.DataFrame,
    default_currency: str = "USD",
) -> tuple[pd.DataFrame, pd.DataFrame, bool, list[str]]:
    """Map AMLSim-style raw (text) frames onto the canonical raw schema.

    Returns (accounts, transactions, directed, assumptions). `directed` is False
    for the sample layout (ACCOUNT_ID + COUNTER_PARTY_ACCOUNT_NUM) because it
    does not say which side sent the money.
    """
    assumptions: list[str] = []

    id_col = _first(accounts, ["account_id", "acct_id"])
    if id_col is None:
        raise ValueError("AMLSim accounts file needs an ACCOUNT_ID / acct_id column.")
    acc = pd.DataFrame({S.ACCOUNT_ID: accounts[id_col]})
    acc[S.ACCOUNT_TYPE] = "PERSONAL"
    acc[S.ACCOUNT_STATUS] = "ACTIVE"
    assumptions.append("account_type defaulted to PERSONAL and account_status to ACTIVE (not provided by AMLSim).")
    cc = _first(accounts, ["country", "country_code"])
    acc[S.COUNTRY_CODE] = accounts[cc] if cc else pd.NA
    cat = _first(accounts, ["type", "business", "account_category"])
    acc[S.ACCOUNT_CATEGORY] = accounts[cat] if cat else pd.NA
    acc[S.ACCOUNT_OPENED_AT] = pd.NA

    orig = _first(transactions, ["orig_acct", "source_account", "sender_account"])
    bene = _first(transactions, ["bene_acct", "target_account", "destination_account", "receiver_account"])
    if orig and bene:
        src, dst, directed = transactions[orig], transactions[bene], True
    else:
        a = _first(transactions, ["account_id"])
        b = _first(transactions, ["counter_party_account_num", "counterparty_account"])
        if not a or not b:
            raise ValueError("AMLSim transactions need orig_acct/bene_acct or ACCOUNT_ID/COUNTER_PARTY_ACCOUNT_NUM.")
        src, dst, directed = transactions[a], transactions[b], False
        assumptions.append("Direction is unknown: source/destination are endpoint order only, not sender/receiver.")

    amt = _first(transactions, ["base_amt", "txn_amount_orig", "amount"])
    tid = _first(transactions, ["tran_id", "txn_id", "transaction_id"])
    typ = _first(transactions, ["tx_type", "txn_source_type_code", "transaction_type"])
    tim = _first(transactions, ["tran_timestamp", "start", "timestamp"])
    if amt is None or tim is None:
        raise ValueError("AMLSim transactions need an amount and a timestamp/step column.")

    ts = transactions[tim]
    numeric = pd.to_numeric(ts, errors="coerce")
    if numeric.notna().all():
        ts = numeric.map(lambda n: (EPOCH + pd.Timedelta(days=float(n))).isoformat())
        assumptions.append("Integer step column converted to timestamps as days after 2000-01-01 UTC.")

    tx = pd.DataFrame(
        {
            S.TRANSACTION_ID: transactions[tid] if tid else [f"AML_{i:08d}" for i in range(len(transactions))],
            S.TIMESTAMP: ts,
            S.SOURCE: src,
            S.DESTINATION: dst,
            S.AMOUNT: transactions[amt],
            S.CURRENCY: default_currency,
            S.TRANSACTION_TYPE: transactions[typ].str.upper() if typ else "TRANSFER",
            S.TRANSACTION_CHANNEL: pd.NA,
            S.TRANSACTION_STATUS: "COMPLETED",
        }
    )
    assumptions.append(f"currency defaulted to {default_currency}; status defaulted to COMPLETED.")
    if typ:
        known = {e.value for e in S.TransactionType}
        if not set(tx[S.TRANSACTION_TYPE].dropna()) <= known:
            assumptions.append("Some AMLSim transaction types are not in the canonical enum and will be rejected.")
    return acc, tx, directed, assumptions
