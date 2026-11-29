from __future__ import annotations
from pathlib import Path
import pandas as pd
from app.core.config import RAW_DIR, SYNTHETIC_DIR

def _read_csv(path: Path) -> pd.DataFrame:
    # utf-8-sig handles common spreadsheet-exported CSVs.
    return pd.read_csv(path, encoding="utf-8-sig")

def load_dataset() -> tuple[pd.DataFrame, pd.DataFrame, str, bool]:
    """
    Returns accounts, transactions, source label, and whether transaction
    direction is known.

    AMLSim's sample output format (ACCOUNT_ID + COUNTER_PARTY_ACCOUNT_NUM)
    does not explicitly identify sender/beneficiary. We therefore retain it
    as an undirected relationship and do not invent inflow/outflow metrics.
    AMLSim's standard generated schema (orig_acct + bene_acct) is directed.
    """
    account_path = RAW_DIR / "accounts.csv"
    tx_path = RAW_DIR / "tx.csv"
    if account_path.exists() and tx_path.exists():
        accounts = _read_csv(account_path)
        tx = _read_csv(tx_path)
        accounts = _normalize_accounts(accounts)
        tx, directed = _normalize_transactions(tx)
        return accounts, tx, "ibm_amlsim_sample", directed

    # Deterministic demo data is generated and shipped in data/synthetic.
    demo_accounts = SYNTHETIC_DIR / "demo_accounts.csv"
    demo_tx = SYNTHETIC_DIR / "demo_transactions.csv"
    if demo_accounts.exists() and demo_tx.exists():
        accounts = _normalize_accounts(_read_csv(demo_accounts))
        tx, directed = _normalize_transactions(_read_csv(demo_tx))
        return accounts, tx, "mule_sherlock_synthetic_demo", directed

    raise FileNotFoundError(
        "No dataset found. Add AMLSim accounts.csv and tx.csv to data/raw/sample, "
        "or generate demo data with: python scripts/generate_demo_data.py"
    )

def _normalize_accounts(df: pd.DataFrame) -> pd.DataFrame:
    id_col = _first(df, ["account_id", "ACCOUNT_ID", "acct_id"])
    if not id_col:
        raise ValueError("accounts CSV must contain ACCOUNT_ID, account_id, or acct_id")
    out = pd.DataFrame()
    out["account_id"] = df[id_col].astype(str)
    out["customer_id"] = _column(df, ["PRIMARY_CUSTOMER_ID", "customer_id", "dsply_nm"], "")
    out["country"] = _column(df, ["country", "COUNTRY"], "")
    out["business"] = _column(df, ["business", "type"], "")
    out["initial_balance"] = pd.to_numeric(
        _column(df, ["init_balance", "initial_balance", "initial_deposit"], 0),
        errors="coerce"
    ).fillna(0.0)
    out["source_suspicious"] = _column(df, ["suspicious", "prior_sar_count", "is_sar"], False).map(_truthy)
    out["source_fraud"] = _column(df, ["isFraud", "is_fraud"], False).map(_truthy)
    return out.drop_duplicates("account_id").reset_index(drop=True)

def _normalize_transactions(df: pd.DataFrame) -> tuple[pd.DataFrame, bool]:
    # Prefer explicitly directed standard AMLSim output columns.
    orig = _first(df, ["orig_acct", "source_account", "sender_account"])
    bene = _first(df, ["bene_acct", "target_account", "destination_account", "receiver_account"])
    if orig and bene:
        source = df[orig].astype(str)
        target = df[bene].astype(str)
        directed = True
    else:
        account = _first(df, ["ACCOUNT_ID", "account_id"])
        counterparty = _first(df, ["COUNTER_PARTY_ACCOUNT_NUM", "counterparty_account"])
        if not account or not counterparty:
            raise ValueError(
                "transactions CSV must contain orig_acct/bene_acct or "
                "ACCOUNT_ID/COUNTER_PARTY_ACCOUNT_NUM"
            )
        # The sample schema does not establish direction. Keep endpoints as-is.
        source = df[account].astype(str)
        target = df[counterparty].astype(str)
        directed = False

    amount_col = _first(df, ["base_amt", "TXN_AMOUNT_ORIG", "amount"])
    id_col = _first(df, ["tran_id", "TXN_ID", "transaction_id"])
    type_col = _first(df, ["tx_type", "TXN_SOURCE_TYPE_CODE", "transaction_type"])
    time_col = _first(df, ["tran_timestamp", "start", "timestamp"])
    amount = pd.to_numeric(df[amount_col], errors="coerce").fillna(0.0) if amount_col else 0.0
    out = pd.DataFrame({
        "transaction_id": df[id_col].astype(str) if id_col else [str(i) for i in range(len(df))],
        "source_account": source,
        "target_account": target,
        "amount": amount,
        "transaction_type": df[type_col].astype(str) if type_col else "UNKNOWN",
        "timestamp": pd.to_numeric(df[time_col], errors="coerce").fillna(0) if time_col else 0,
    })
    out = out[(out["source_account"] != "") & (out["target_account"] != "")]
    return out.reset_index(drop=True), directed

def _first(df: pd.DataFrame, names: list[str]) -> str | None:
    lookup = {str(c).lower(): c for c in df.columns}
    for name in names:
        if name.lower() in lookup:
            return lookup[name.lower()]
    return None

def _column(df: pd.DataFrame, names: list[str], default):
    col = _first(df, names)
    if col is None:
        return pd.Series([default] * len(df), index=df.index)
    return df[col]

def _truthy(value) -> bool:
    return str(value).strip().lower() in {"true", "1", "yes", "y", "t"}
