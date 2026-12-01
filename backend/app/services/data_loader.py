from pathlib import Path
import pandas as pd

from app.core.config import AMLSIM_DIR, RAW_DIR, SYNTHETIC_DIR


def _read_csv(path: Path) -> pd.DataFrame:
    return pd.read_csv(path, encoding="utf-8-sig", dtype={"acct_id": "string", "orig_acct": "string", "bene_acct": "string"})


def _first(df: pd.DataFrame, names: list[str]):
    lookup = {str(c).lower(): c for c in df.columns}
    return next((lookup[n.lower()] for n in names if n.lower() in lookup), None)


def _column(df, names, default):
    col = _first(df, names)
    return df[col] if col else pd.Series([default] * len(df), index=df.index)


def _truthy(value):
    return str(value).strip().lower() in {"true", "1", "yes", "y", "t"}


def normalize_accounts(df: pd.DataFrame) -> pd.DataFrame:
    id_col = _first(df, ["account_id", "ACCOUNT_ID", "acct_id"])
    if not id_col:
        raise ValueError("accounts CSV must contain ACCOUNT_ID, account_id, or acct_id")

    out = pd.DataFrame(index=df.index)
    out["account_id"] = df[id_col].astype("string").fillna("").str.strip()
    out["customer_id"] = _column(df, ["PRIMARY_CUSTOMER_ID", "customer_id", "dsply_nm"], "").fillna("").astype(str)
    out["country"] = _column(df, ["country", "COUNTRY"], "").fillna("").astype(str)
    out["business"] = _column(df, ["business", "business_type", "type"], "").fillna("").astype(str)
    out["initial_balance"] = pd.to_numeric(
        _column(df, ["init_balance", "initial_balance", "initial_deposit"], 0), errors="coerce"
    ).fillna(0.0)

    # Source indicators are retained as metadata. They are deliberately NOT
    # used as risk-model inputs, avoiding label leakage from SAR/alert fields.
    out["prior_sar_flag"] = _column(df, ["prior_sar_count"], False).map(_truthy)
    out["source_suspicious"] = _column(df, ["suspicious"], False).map(_truthy)
    out["source_fraud"] = _column(df, ["isFraud", "is_fraud"], False).map(_truthy)

    out["account_type"] = _column(df, ["acct_type", "type", "ACCOUNT_TYPE"], "").fillna("").astype(str)
    out["account_status"] = _column(df, ["acct_stat", "account_status"], "").fillna("").astype(str)
    out["currency"] = _column(df, ["acct_rptng_crncy", "currency"], "").fillna("").astype(str)
    out["branch_id"] = _column(df, ["branch_id"], "").fillna("").astype(str)
    out["open_date"] = _column(df, ["open_dt", "open_date"], "").fillna("").astype(str)
    out["close_date"] = _column(df, ["close_dt", "close_date"], "").fillna("").astype(str)

    out = out[out.account_id.ne("") & out.account_id.ne("<NA>")].drop_duplicates("account_id")
    return out.reset_index(drop=True)


def normalize_transactions(df: pd.DataFrame):
    orig = _first(df, ["orig_acct", "source_account", "sender_account"])
    bene = _first(df, ["bene_acct", "target_account", "destination_account", "receiver_account"])

    if orig and bene:
        source = df[orig].astype("string").fillna("").str.strip()
        target = df[bene].astype("string").fillna("").str.strip()
        directed = True
    else:
        account = _first(df, ["ACCOUNT_ID", "account_id"])
        counterparty = _first(df, ["COUNTER_PARTY_ACCOUNT_NUM", "counterparty_account"])
        if not account or not counterparty:
            raise ValueError(
                "transactions CSV must contain orig_acct/bene_acct or ACCOUNT_ID/COUNTER_PARTY_ACCOUNT_NUM"
            )
        source = df[account].astype("string").fillna("").str.strip()
        target = df[counterparty].astype("string").fillna("").str.strip()
        directed = False

    amount_col = _first(df, ["base_amt", "TXN_AMOUNT_ORIG", "amount"])
    id_col = _first(df, ["tran_id", "TXN_ID", "transaction_id"])
    type_col = _first(df, ["tx_type", "TXN_SOURCE_TYPE_CODE", "transaction_type"])
    time_col = _first(df, ["tran_timestamp", "RUN_DATE", "start", "timestamp"])
    alert_id_col = _first(df, ["alert_id"])
    sar_col = _first(df, ["is_sar"])

    amount = (
        pd.to_numeric(df[amount_col], errors="coerce").fillna(0.0)
        if amount_col else pd.Series([0.0] * len(df), index=df.index)
    )

    if time_col:
        # Preserve ISO timestamps; coercing ISO strings to numbers silently
        # turned every AMLSim timestamp into zero in the previous loader.
        timestamp = df[time_col].fillna("").astype(str)
    else:
        timestamp = pd.Series([""] * len(df), index=df.index)

    out = pd.DataFrame({
        "transaction_id": df[id_col].astype("string").fillna("").astype(str) if id_col else [f"TX_{i:06d}" for i in range(len(df))],
        "source_account": source.astype(str),
        "target_account": target.astype(str),
        "amount": amount.clip(lower=0),
        "transaction_type": df[type_col].fillna("UNKNOWN").astype(str) if type_col else "UNKNOWN",
        "timestamp": timestamp,
        "source_is_sar": df[sar_col].map(_truthy) if sar_col else False,
        "source_alert_id": df[alert_id_col].fillna("-1").astype(str) if alert_id_col else "-1",
    })

    out = out[
        out.source_account.ne("") & out.target_account.ne("")
        & out.source_account.ne("<NA>") & out.target_account.ne("<NA>")
    ].reset_index(drop=True)
    return out, directed


def _attach_amlsim_metadata(accounts: pd.DataFrame, tx: pd.DataFrame):
    alert_accounts_path = AMLSIM_DIR / "alert_accounts.csv"
    alert_transactions_path = AMLSIM_DIR / "alert_transactions.csv"
    sar_accounts_path = AMLSIM_DIR / "sar_accounts.csv"

    accounts = accounts.copy()
    tx = tx.copy()

    accounts["source_alert_count"] = 0
    accounts["source_alert_types"] = [[] for _ in range(len(accounts))]
    accounts["source_sar_flag"] = False
    accounts["source_alert_is_sar"] = False

    if alert_accounts_path.exists():
        alerts = _read_csv(alert_accounts_path)
        acct_col = _first(alerts, ["acct_id", "ACCOUNT_ID", "account_id"])
        alert_col = _first(alerts, ["alert_id", "ALERT_ID"])
        type_col = _first(alerts, ["alert_type", "ALERT_TYPE"])
        sar_col = _first(alerts, ["is_sar", "IS_SAR"])
        if acct_col:
            alerts = alerts.copy()
            alerts["_acct_id"] = alerts[acct_col].astype(str).str.strip()
            counts = alerts.groupby("_acct_id").size()
            types = alerts.groupby("_acct_id")[type_col].agg(lambda s: sorted(set(s.dropna().astype(str)))) if type_col else {}
            alert_sar_ids = set(alerts.loc[alerts[sar_col].map(_truthy), "_acct_id"]) if sar_col else set()
            accounts["source_alert_count"] = accounts.account_id.map(counts).fillna(0).astype(int)
            accounts["source_alert_types"] = accounts.account_id.map(types).apply(
                lambda x: x if isinstance(x, list) else []
            )
            accounts["source_alert_is_sar"] = accounts.account_id.isin(alert_sar_ids)

    if sar_accounts_path.exists():
        sar = _read_csv(sar_accounts_path)
        sar_id = _first(sar, ["ACCOUNT_ID", "acct_id", "account_id"])
        if sar_id:
            sar_ids = set(sar[sar_id].astype(str).str.strip())
            accounts["source_sar_flag"] = accounts.account_id.isin(sar_ids)

    tx["is_alert_transaction"] = False
    tx["alert_types"] = [[] for _ in range(len(tx))]
    if alert_transactions_path.exists():
        alert_tx = _read_csv(alert_transactions_path)
        id_col = _first(alert_tx, ["tran_id", "TXN_ID", "transaction_id"])
        type_col = _first(alert_tx, ["alert_type", "ALERT_TYPE"])
        if id_col:
            alert_tx = alert_tx.copy()
            alert_tx["_tran_id"] = alert_tx[id_col].astype(str).str.strip()
            alert_ids = set(alert_tx["_tran_id"])
            tx["is_alert_transaction"] = tx.transaction_id.astype(str).isin(alert_ids)
            if type_col:
                types = alert_tx.groupby("_tran_id")[type_col].agg(lambda s: sorted(set(s.dropna().astype(str))))
                tx["alert_types"] = tx.transaction_id.astype(str).map(types).apply(
                    lambda x: x if isinstance(x, list) else []
                )

    return accounts, tx


def load_dataset():
    # Prefer the full AMLSim export generated for this project.
    amlsim_accounts = AMLSIM_DIR / "accounts.csv"
    amlsim_transactions = AMLSIM_DIR / "transactions.csv"

    if amlsim_accounts.exists() and amlsim_transactions.exists():
        accounts = normalize_accounts(_read_csv(amlsim_accounts))
        tx, directed = normalize_transactions(_read_csv(amlsim_transactions))
        accounts, tx = _attach_amlsim_metadata(accounts, tx)
        source = "ibm_amlsim_10k"
    else:
        # Backward compatibility with the smaller AMLSim sample schema.
        accounts_path, tx_path = RAW_DIR / "accounts.csv", RAW_DIR / "tx.csv"
        if accounts_path.exists() and tx_path.exists():
            accounts = normalize_accounts(_read_csv(accounts_path))
            tx, directed = normalize_transactions(_read_csv(tx_path))
            source = "ibm_amlsim_sample"
        else:
            accounts_path = SYNTHETIC_DIR / "demo_accounts.csv"
            tx_path = SYNTHETIC_DIR / "demo_transactions.csv"
            if not accounts_path.exists() or not tx_path.exists():
                raise FileNotFoundError(
                    "Dataset missing. Add data/amlsim_10k CSVs, data/raw/sample AMLSim CSVs, "
                    "or the bundled synthetic demo dataset."
                )
            accounts = normalize_accounts(_read_csv(accounts_path))
            tx, directed = normalize_transactions(_read_csv(tx_path))
            source = "mule_sherlock_synthetic_demo"

    known = set(accounts.account_id.astype(str))
    tx = tx[
        tx.source_account.astype(str).isin(known)
        & tx.target_account.astype(str).isin(known)
    ].reset_index(drop=True)

    if accounts.empty:
        raise ValueError("Dataset contains no accounts.")

    return accounts, tx, source, directed
