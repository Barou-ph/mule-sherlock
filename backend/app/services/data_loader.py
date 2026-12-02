from pathlib import Path
from dataclasses import dataclass
import json
import re
import pandas as pd

from app.core import config
from app.core.config import AMLSIM_DIR, RAW_DIR, SYNTHETIC_DIR, UPLOAD_DIR, DATASET_STATE_PATH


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
    out["customer_id"] = _column(df, ["PRIMARY_CUSTOMER_ID", "customer_id"], "").fillna("").astype(str)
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
    out["account_category"] = out["business"].replace("", pd.NA)
    out["country_code"] = out["country"].replace("", pd.NA)
    opened = _column(df, ["account_opened_at"], "")
    out["account_opened_at"] = pd.to_datetime(opened, utc=True, errors="coerce")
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
    out["timestamp"] = pd.to_datetime(out["timestamp"], utc=True, errors="coerce")
    out["source_account_id"] = out["source_account"].astype(str)
    out["destination_account_id"] = out["target_account"].astype(str)
    out["currency"] = "USD"
    out["transaction_channel"] = None
    out["transaction_status"] = "COMPLETED"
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


def _load_default_dataset():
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


# Dataset registry shared by dataset-management and analysis APIs.
DATASET_ID_RE = re.compile(r"^(?:amlsim_10k|amlsim_sample|synthetic_demo|ds_[a-f0-9]{12})$")

@dataclass(frozen=True)
class DatasetSpec:
    id: str
    name: str
    kind: str
    accounts_path: Path
    transactions_path: Path

def _builtin_specs():
    global UPLOAD_DIR
    UPLOAD_DIR = config.UPLOAD_DIR
    specs = []
    if (AMLSIM_DIR / "accounts.csv").exists() and (AMLSIM_DIR / "transactions.csv").exists():
        specs.append(DatasetSpec("amlsim_10k", "IBM AMLSim 10K", "builtin", AMLSIM_DIR / "accounts.csv", AMLSIM_DIR / "transactions.csv"))
    if (RAW_DIR / "accounts.csv").exists() and (RAW_DIR / "tx.csv").exists():
        specs.append(DatasetSpec("amlsim_sample", "IBM AMLSim Sample", "builtin", RAW_DIR / "accounts.csv", RAW_DIR / "tx.csv"))
    demo_dir = SYNTHETIC_DIR / "demo"
    if (demo_dir / "accounts.csv").exists() and (demo_dir / "transactions.csv").exists():
        specs.append(DatasetSpec("synthetic_demo", "Mule Sherlock Synthetic Demo", "synthetic", demo_dir / "accounts.csv", demo_dir / "transactions.csv"))
    elif (SYNTHETIC_DIR / "demo_accounts.csv").exists() and (SYNTHETIC_DIR / "demo_transactions.csv").exists():
        specs.append(DatasetSpec("synthetic_demo", "Mule Sherlock Synthetic Demo", "synthetic", SYNTHETIC_DIR / "demo_accounts.csv", SYNTHETIC_DIR / "demo_transactions.csv"))
    upload_dir = config.UPLOAD_DIR
    if upload_dir.exists():
        for folder in sorted(upload_dir.glob("ds_*")):
            meta = folder / "metadata.json"
            if (folder / "accounts.csv").exists() and (folder / "transactions.csv").exists():
                name = folder.name
                if meta.exists():
                    try: name = json.loads(meta.read_text(encoding="utf-8")).get("name") or name
                    except Exception: pass
                specs.append(DatasetSpec(folder.name, name, "upload", folder / "accounts.csv", folder / "transactions.csv"))
    return specs

def available_datasets():
    return _builtin_specs()

def get_spec(dataset_id):
    return next((s for s in available_datasets() if s.id == dataset_id), None)

def active_dataset_id():
    try:
        value = DATASET_STATE_PATH.read_text(encoding="utf-8").strip()
        if value and get_spec(value): return value
    except OSError: pass
    specs = available_datasets()
    return "amlsim_10k" if any(s.id == "amlsim_10k" for s in specs) else (specs[0].id if specs else None)

def set_active_dataset(dataset_id):
    if get_spec(dataset_id) is None: raise ValueError("Dataset not found")
    DATASET_STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    DATASET_STATE_PATH.write_text(dataset_id, encoding="utf-8")

def load_quality_report():
    dataset_id = active_dataset_id()
    spec = get_spec(dataset_id) if dataset_id else None
    if spec is None: raise FileNotFoundError("No active dataset")
    report_path = spec.accounts_path.parent / "quality_report.json"
    assumptions = []
    direction_known = spec.id != "amlsim_sample"
    if report_path.exists():
        payload = json.loads(report_path.read_text(encoding="utf-8"))
        stored_dataset = payload.get("dataset") or {}
        assumptions = stored_dataset.get("adapter_assumptions", [])
        direction_known = stored_dataset.get("direction_known", direction_known)
    else:
        from app.data.pipeline import preprocess
        from app.data.quality import build_quality_report
        if spec.id == "amlsim_10k" or spec.id == "amlsim_sample":
            from app.data.adapters import amlsim_to_canonical
            raw_acc, raw_tx = _read_csv(spec.accounts_path), _read_csv(spec.transactions_path)
            canonical_acc, canonical_tx, directed, assumptions = amlsim_to_canonical(raw_acc, raw_tx)
            direction_known = directed
        else:
            raw_acc, raw_tx = _read_csv(spec.accounts_path), _read_csv(spec.transactions_path)
            canonical_acc, canonical_tx, directed, assumptions = raw_acc, raw_tx, True, []
            direction_known = directed
        result = preprocess(canonical_acc, canonical_tx)
        payload = build_quality_report(canonical_acc, canonical_tx, result)
        payload["class_distribution"] = None
        payload["dataset"] = {"id": spec.id, "name": spec.name, "kind": spec.kind,
            "direction_known": direction_known, "adapter_assumptions": assumptions}
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")
    payload["dataset"] = {"id": spec.id, "name": spec.name, "kind": spec.kind,
        "direction_known": direction_known, "adapter_assumptions": assumptions}
    payload["class_distribution"] = None
    return payload

def _load_uploaded_dataset(spec):
    acc_path = spec.accounts_path.parent / "accounts_normalized.csv"
    tx_path = spec.transactions_path.parent / "transactions_normalized.csv"
    if not acc_path.exists() or not tx_path.exists():
        raise ValueError("Uploaded dataset has not been normalized. Re-upload it using the dataset manager.")
    acc = pd.read_csv(acc_path, dtype=str, keep_default_na=False)
    tx = pd.read_csv(tx_path, dtype=str, keep_default_na=False)
    accounts = pd.DataFrame({
        "account_id": acc["account_id"].astype(str),
        "customer_id": "", "country": acc.get("country_code", ""),
        "business": acc.get("account_category", ""), "initial_balance": 0.0,
        "account_type": acc.get("account_type", "UNKNOWN"),
        "account_status": acc.get("account_status", "UNKNOWN"), "currency": "",
        "account_category": acc.get("account_category", pd.NA),
        "country_code": acc.get("country_code", pd.NA),
        "account_opened_at": pd.to_datetime(acc.get("account_opened_at", ""), utc=True, errors="coerce"),
        "open_date": acc.get("account_opened_at", ""), "close_date": "",
        "prior_sar_flag": False, "source_suspicious": False, "source_fraud": False,
    })
    transactions = pd.DataFrame({
        "transaction_id": tx["transaction_id"].astype(str),
        "source_account": tx["source_account_id"].astype(str),
        "target_account": tx["destination_account_id"].astype(str),
        "source_account_id": tx["source_account_id"].astype(str),
        "destination_account_id": tx["destination_account_id"].astype(str),
        "amount": pd.to_numeric(tx["amount"], errors="coerce").fillna(0.0),
        "transaction_type": tx["transaction_type"].astype(str),
        "timestamp": pd.to_datetime(tx["timestamp"], utc=True, errors="coerce"),
        "currency": tx["currency"].astype(str),
        "transaction_channel": tx.get("transaction_channel", ""),
        "transaction_status": tx["transaction_status"].astype(str),
    })
    return accounts, transactions, f"uploaded_{spec.id}", True

_DATA_CACHE = {"key": None, "value": None}

def _load_synthetic_dataset(spec):
    from app.data.pipeline import preprocess
    raw_acc, raw_tx = _read_csv(spec.accounts_path), _read_csv(spec.transactions_path)
    result = preprocess(raw_acc, raw_tx)
    acc, tx = result.accounts, result.transactions
    accounts = pd.DataFrame({"account_id": acc["account_id"].astype(str), "customer_id": "",
        "country": acc.get("country_code", ""), "business": acc.get("account_category", ""),
        "initial_balance": 0.0, "account_type": acc.get("account_type", "UNKNOWN"),
        "account_status": acc.get("account_status", "UNKNOWN"), "currency": "USD",
        "account_category": acc.get("account_category", pd.NA),
        "country_code": acc.get("country_code", pd.NA),
        "account_opened_at": pd.to_datetime(acc.get("account_opened_at", ""), utc=True, errors="coerce"),
        "open_date": acc.get("account_opened_at", ""), "close_date": "",
        "prior_sar_flag": False, "source_suspicious": False, "source_fraud": False})
    transactions = pd.DataFrame({"transaction_id": tx["transaction_id"].astype(str),
        "source_account": tx["source_account_id"].astype(str), "target_account": tx["destination_account_id"].astype(str),
        "source_account_id": tx["source_account_id"].astype(str), "destination_account_id": tx["destination_account_id"].astype(str),
        "amount": pd.to_numeric(tx["amount"], errors="coerce").fillna(0.0),
        "transaction_type": tx["transaction_type"].astype(str),
        "timestamp": pd.to_datetime(tx["timestamp"], utc=True, errors="coerce"),
        "currency": tx["currency"].astype(str), "transaction_channel": tx.get("transaction_channel"),
        "transaction_status": tx["transaction_status"].astype(str)})
    return accounts, transactions, "mule_sherlock_synthetic_demo", True

def _load_spec_dataset(spec: DatasetSpec | None):
    if spec is not None and spec.kind == "upload":
        return _load_uploaded_dataset(spec)
    if spec is not None and spec.kind == "synthetic":
        return _load_synthetic_dataset(spec)
    if spec is not None and spec.id == "amlsim_sample":
        accounts = normalize_accounts(_read_csv(spec.accounts_path))
        tx, directed = normalize_transactions(_read_csv(spec.transactions_path))
        known = set(accounts.account_id.astype(str))
        tx = tx[tx.source_account.astype(str).isin(known) & tx.target_account.astype(str).isin(known)].reset_index(drop=True)
        return (accounts, tx, "ibm_amlsim_sample", directed)
    return _load_default_dataset()


def load_dataset():
    dataset_id = active_dataset_id()
    spec = get_spec(dataset_id) if dataset_id else None
    paths = ([spec.accounts_path, spec.transactions_path] if spec else
             [AMLSIM_DIR / "accounts.csv", AMLSIM_DIR / "transactions.csv"])
    stamps = tuple((p.stat().st_mtime_ns, p.stat().st_size) if p.exists() else None for p in paths)
    key = (dataset_id, stamps)
    if _DATA_CACHE["key"] == key and _DATA_CACHE["value"] is not None:
        return _DATA_CACHE["value"]
    value = _load_spec_dataset(spec)
    _DATA_CACHE["key"], _DATA_CACHE["value"] = key, value
    return value


def load_dataset_by_id(dataset_id: str) -> tuple[pd.DataFrame, pd.DataFrame, str, bool]:
    """Like `load_dataset` for any known dataset, without making it active. Raises KeyError for an unknown id."""
    spec = get_spec(dataset_id)
    if spec is None:
        raise KeyError(dataset_id)
    return _load_spec_dataset(spec)
