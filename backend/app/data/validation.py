"""Validation and normalization of raw account and transaction tables.

Principles
----------
* Raw input frames are never mutated; normalized frames are new objects.
* Nothing is silently discarded. Every rejected row appears in a rejected
  table with its reasons, and every problem appears in the issue log.
* Checks are vectorized and independent, so one row can carry several reasons.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

from app.data import schemas as S

logger = logging.getLogger(__name__)

ISSUE_COLUMNS = ["table", "code", "severity", "row_number", "record_id", "field", "message"]
_MISSING_TOKENS = {"", "nan", "none", "null", "n/a", "na", "nat"}


class SchemaError(ValueError):
    """Raised when a table lacks required columns and cannot be processed."""


@dataclass
class PreprocessResult:
    accounts: pd.DataFrame
    transactions: pd.DataFrame
    excluded_transactions: pd.DataFrame
    rejected_accounts: pd.DataFrame
    rejected_transactions: pd.DataFrame
    issues: pd.DataFrame
    summary: dict = field(default_factory=dict)


# --------------------------------------------------------------------------- #
# I/O helpers
# --------------------------------------------------------------------------- #
def read_raw_csv(path: str | Path) -> pd.DataFrame:
    """Read a CSV with every column as text so nothing is coerced on load."""
    return pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8-sig")


def _clean_text(series: pd.Series) -> pd.Series:
    """Strip whitespace and convert blank / null-like tokens to NA."""
    s = series.astype("object")
    stripped = s.map(lambda v: v.strip() if isinstance(v, str) else v)
    return stripped.map(
        lambda v: pd.NA if (v is None or (isinstance(v, str) and v.lower() in _MISSING_TOKENS)) else v
    )


class _Collector:
    """Accumulates issues and per-row rejection reasons for one table."""

    def __init__(self, table: str, df: pd.DataFrame, id_col: str):
        self.table = table
        self.df = df
        self.id_col = id_col
        self.frames: list[pd.DataFrame] = []
        self.reject_masks: dict[str, pd.Series] = {}

    def flag(
        self,
        code: str,
        mask: pd.Series,
        field_name: str | None,
        message: str,
        *,
        reject: bool = True,
        severity: str | None = None,
    ) -> None:
        mask = mask.fillna(False).astype(bool)
        if not mask.any():
            return
        idx = mask[mask].index
        ids = self.df.loc[idx, self.id_col] if self.id_col in self.df.columns else pd.Series(pd.NA, index=idx)
        self.frames.append(
            pd.DataFrame(
                {
                    "table": self.table,
                    "code": code,
                    "severity": severity or ("error" if reject else "warning"),
                    "row_number": idx.to_numpy() + 2,  # CSV line number, header = line 1
                    "record_id": ids.to_numpy(),
                    "field": field_name,
                    "message": message,
                }
            )
        )
        if reject:
            # The same code may be flagged for several fields; combine, never overwrite.
            prev = self.reject_masks.get(code)
            self.reject_masks[code] = mask if prev is None else (prev | mask)

    def note(self, code: str, message: str, severity: str = "info", field_name: str | None = None) -> None:
        self.frames.append(
            pd.DataFrame(
                [
                    {
                        "table": self.table,
                        "code": code,
                        "severity": severity,
                        "row_number": pd.NA,
                        "record_id": pd.NA,
                        "field": field_name,
                        "message": message,
                    }
                ]
            )
        )

    def rejected_mask(self) -> pd.Series:
        if not self.reject_masks:
            return pd.Series(False, index=self.df.index)
        return pd.DataFrame(self.reject_masks).any(axis=1)

    def reasons(self, rejected: pd.Series) -> pd.Series:
        if not self.reject_masks:
            return pd.Series(dtype="object")
        matrix = pd.DataFrame(self.reject_masks).loc[rejected]
        return matrix.apply(lambda row: ";".join(c for c, v in row.items() if v), axis=1)

    def issues(self) -> pd.DataFrame:
        if not self.frames:
            return pd.DataFrame(columns=ISSUE_COLUMNS)
        return pd.concat(self.frames, ignore_index=True)[ISSUE_COLUMNS]


def _prepare(
    raw: pd.DataFrame, columns: list[str], required: list[str], table: str, collector_holder: list
) -> pd.DataFrame:
    """Check columns, add missing optional ones, and return a cleaned text copy."""
    missing_required = [c for c in required if c not in raw.columns]
    if missing_required:
        raise SchemaError(f"{table} table is missing required columns: {missing_required}")
    df = pd.DataFrame(index=raw.index)
    for col in columns:
        df[col] = _clean_text(raw[col]) if col in raw.columns else pd.Series(pd.NA, index=raw.index, dtype="object")
    collector_holder.append(
        {
            "absent_optional": [c for c in columns if c not in raw.columns],
            "extra": [c for c in raw.columns if c not in columns],
        }
    )
    return df


# --------------------------------------------------------------------------- #
# Accounts
# --------------------------------------------------------------------------- #
def validate_accounts(
    raw: pd.DataFrame, cfg: S.ValidationConfig | None = None
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Return (valid_accounts, rejected_accounts, issues)."""
    cfg = cfg or S.ValidationConfig()
    meta: list = []
    df = _prepare(raw, S.ACCOUNT_COLUMNS, S.ACCOUNT_REQUIRED, "accounts", meta)
    c = _Collector("accounts", df, S.ACCOUNT_ID)
    for col in meta[0]["absent_optional"]:
        c.note("OPTIONAL_COLUMN_ABSENT", f"Optional column '{col}' not present; filled with nulls.", field_name=col)
    for col in meta[0]["extra"]:
        c.note("UNKNOWN_COLUMN_IGNORED", f"Column '{col}' is not part of the schema and was ignored.", "warning", col)

    for col in S.ACCOUNT_REQUIRED:
        c.flag("MISSING_REQUIRED_VALUE", df[col].isna(), col, f"Required field '{col}' is missing.")
    ids = df[S.ACCOUNT_ID]
    c.flag("INVALID_ID_FORMAT", ids.notna() & (ids.astype("string").str.len() > cfg.max_id_length),
           S.ACCOUNT_ID, f"account_id longer than {cfg.max_id_length} characters.")
    c.flag("DUPLICATE_ACCOUNT_ID", ids.notna() & ids.duplicated(keep="first"), S.ACCOUNT_ID,
           "account_id already seen earlier in the file; first occurrence kept.")

    df[S.ACCOUNT_TYPE] = df[S.ACCOUNT_TYPE].map(lambda v: v.upper() if isinstance(v, str) else v)
    df[S.ACCOUNT_STATUS] = df[S.ACCOUNT_STATUS].map(lambda v: v.upper() if isinstance(v, str) else v)
    c.flag("INVALID_ACCOUNT_TYPE",
           df[S.ACCOUNT_TYPE].notna() & ~df[S.ACCOUNT_TYPE].isin([e.value for e in S.AccountType]),
           S.ACCOUNT_TYPE, "account_type is not one of the allowed values.")
    c.flag("INVALID_ACCOUNT_STATUS",
           df[S.ACCOUNT_STATUS].notna() & ~df[S.ACCOUNT_STATUS].isin([e.value for e in S.AccountStatus]),
           S.ACCOUNT_STATUS, "account_status is not one of the allowed values.")

    # Optional fields: invalid values are nulled with a warning, the row is kept.
    opened_raw = df[S.ACCOUNT_OPENED_AT]
    opened = pd.to_datetime(opened_raw, errors="coerce", utc=True, format="mixed")
    c.flag("INVALID_OPENED_AT", opened_raw.notna() & opened.isna(), S.ACCOUNT_OPENED_AT,
           "account_opened_at could not be parsed; set to null.", reject=False)
    df[S.ACCOUNT_OPENED_AT] = opened

    cc = df[S.COUNTRY_CODE].map(lambda v: v.upper() if isinstance(v, str) else v)
    bad_cc = cc.notna() & ~cc.astype("string").str.fullmatch(r"[A-Z]{2}").fillna(False)
    c.flag("INVALID_COUNTRY_CODE", bad_cc, S.COUNTRY_CODE,
           "country_code is not a 2-letter code; set to null.", reject=False)
    df[S.COUNTRY_CODE] = cc.mask(bad_cc, pd.NA)

    rejected = c.rejected_mask()
    valid = df.loc[~rejected, S.ACCOUNT_COLUMNS].reset_index(drop=True)
    rej = raw.loc[rejected].copy()
    rej["rejection_reasons"] = c.reasons(rejected)
    rej.insert(0, "row_number", rej.index.to_numpy() + 2)
    return valid, rej.reset_index(drop=True), c.issues()


# --------------------------------------------------------------------------- #
# Transactions
# --------------------------------------------------------------------------- #
def validate_transactions(
    raw: pd.DataFrame,
    accounts: pd.DataFrame,
    cfg: S.ValidationConfig | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Return (valid_included, excluded_by_status, rejected, issues).

    `accounts` must be the *validated* account table; references to any other
    account id are rejected.
    """
    cfg = cfg or S.ValidationConfig()
    meta: list = []
    df = _prepare(raw, S.TRANSACTION_COLUMNS, S.TRANSACTION_REQUIRED, "transactions", meta)
    c = _Collector("transactions", df, S.TRANSACTION_ID)
    for col in meta[0]["absent_optional"]:
        c.note("OPTIONAL_COLUMN_ABSENT", f"Optional column '{col}' not present; filled with nulls.", field_name=col)
    for col in meta[0]["extra"]:
        c.note("UNKNOWN_COLUMN_IGNORED", f"Column '{col}' is not part of the schema and was ignored.", "warning", col)

    # --- required values -----------------------------------------------------
    for col in S.TRANSACTION_REQUIRED:
        c.flag("MISSING_REQUIRED_VALUE", df[col].isna(), col, f"Required field '{col}' is missing.")

    # --- identifiers & duplicates -------------------------------------------
    tid = df[S.TRANSACTION_ID]
    c.flag("INVALID_ID_FORMAT", tid.notna() & (tid.astype("string").str.len() > cfg.max_id_length),
           S.TRANSACTION_ID, f"transaction_id longer than {cfg.max_id_length} characters.")
    id_dup = tid.notna() & tid.duplicated(keep="first")
    exact_dup = df.duplicated(subset=S.TRANSACTION_COLUMNS, keep="first") & tid.notna()
    c.flag("DUPLICATE_RECORD", exact_dup, S.TRANSACTION_ID,
           "Row is an exact duplicate of an earlier row; first occurrence kept.")
    c.flag("DUPLICATE_ID_CONFLICT", id_dup & ~exact_dup, S.TRANSACTION_ID,
           "transaction_id already used by an earlier row with different content; first occurrence kept.")

    # --- amount ---------------------------------------------------------------
    amt_raw = df[S.AMOUNT]
    amt = pd.to_numeric(amt_raw, errors="coerce")
    c.flag("INVALID_AMOUNT_FORMAT", amt_raw.notna() & amt.isna(), S.AMOUNT, "amount is not numeric.")
    finite = amt.notna() & np.isfinite(amt.astype(float))
    c.flag("INVALID_AMOUNT_FORMAT", amt.notna() & ~finite, S.AMOUNT, "amount is not finite.")
    c.flag("NON_POSITIVE_AMOUNT", finite & (amt <= 0), S.AMOUNT, "amount must be greater than zero.")
    c.flag("AMOUNT_TOO_LARGE", finite & (amt > cfg.max_amount), S.AMOUNT,
           f"amount exceeds the configured maximum of {cfg.max_amount:g}.")

    # --- timestamp ------------------------------------------------------------
    ts_raw = df[S.TIMESTAMP]
    ts = pd.to_datetime(ts_raw, errors="coerce", utc=True, format="mixed")
    c.flag("INVALID_TIMESTAMP", ts_raw.notna() & ts.isna(), S.TIMESTAMP,
           "timestamp could not be parsed. Naive timestamps are interpreted as UTC.")

    # --- currency / enums -------------------------------------------------------
    cur = df[S.CURRENCY].map(lambda v: v.upper() if isinstance(v, str) else v)
    c.flag("INVALID_CURRENCY", cur.notna() & ~cur.isin(list(cfg.allowed_currencies)), S.CURRENCY,
           "currency is not in the configured allowed set.")
    ttype = df[S.TRANSACTION_TYPE].map(lambda v: v.upper() if isinstance(v, str) else v)
    c.flag("INVALID_TRANSACTION_TYPE", ttype.notna() & ~ttype.isin([e.value for e in S.TransactionType]),
           S.TRANSACTION_TYPE, "transaction_type is not one of the allowed values.")
    status = df[S.TRANSACTION_STATUS].map(lambda v: v.upper() if isinstance(v, str) else v)
    c.flag("INVALID_TRANSACTION_STATUS", status.notna() & ~status.isin([e.value for e in S.TransactionStatus]),
           S.TRANSACTION_STATUS, "transaction_status is not one of the allowed values.")
    chan = df[S.TRANSACTION_CHANNEL].map(lambda v: v.upper() if isinstance(v, str) else v)
    bad_chan = chan.notna() & ~chan.isin([e.value for e in S.TransactionChannel])
    c.flag("INVALID_CHANNEL", bad_chan, S.TRANSACTION_CHANNEL,
           "transaction_channel is not an allowed value; set to null.", reject=False)
    chan = chan.mask(bad_chan, pd.NA)

    # --- account references ------------------------------------------------------
    known = set(accounts[S.ACCOUNT_ID].astype(str))
    src, dst = df[S.SOURCE], df[S.DESTINATION]
    c.flag("UNKNOWN_SOURCE_ACCOUNT", src.notna() & ~src.isin(known), S.SOURCE,
           "source_account_id does not reference a valid account.")
    c.flag("UNKNOWN_DESTINATION_ACCOUNT", dst.notna() & ~dst.isin(known), S.DESTINATION,
           "destination_account_id does not reference a valid account.")
    if not cfg.allow_self_transfers:
        c.flag("SELF_TRANSFER", src.notna() & dst.notna() & (src == dst), S.SOURCE,
               "source and destination are the same account.")

    # --- plausibility warnings (rows kept) ---------------------------------------
    opened = accounts.set_index(S.ACCOUNT_ID)[S.ACCOUNT_OPENED_AT]
    src_opened = src.map(opened)
    before_open = ts.notna() & pd.to_datetime(src_opened, utc=True, errors="coerce").notna() & (
        ts < pd.to_datetime(src_opened, utc=True, errors="coerce")
    )
    c.flag("TRANSACTION_BEFORE_ACCOUNT_OPENED", before_open, S.TIMESTAMP,
           "transaction predates the source account's opening date.", reject=False)

    # --- assemble normalized output ----------------------------------------------
    norm = pd.DataFrame(
        {
            S.TRANSACTION_ID: tid,
            S.TIMESTAMP: ts,
            S.SOURCE: src,
            S.DESTINATION: dst,
            S.AMOUNT: amt.round(2),
            S.CURRENCY: cur,
            S.TRANSACTION_TYPE: ttype,
            S.TRANSACTION_CHANNEL: chan,
            S.TRANSACTION_STATUS: status,
        }
    )
    rejected = c.rejected_mask()
    rej = raw.loc[rejected].copy()
    rej["rejection_reasons"] = c.reasons(rejected)
    rej.insert(0, "row_number", rej.index.to_numpy() + 2)

    ok = norm.loc[~rejected]
    include = ok[S.TRANSACTION_STATUS].isin(list(cfg.included_statuses))
    excluded = ok.loc[~include].copy()
    excluded["exclusion_reason"] = "STATUS_NOT_INCLUDED"
    for st, n in excluded[S.TRANSACTION_STATUS].value_counts().items():
        c.note("STATUS_FILTERED", f"{n} valid transaction(s) with status {st} excluded from analysis tables.",
               field_name=S.TRANSACTION_STATUS)
    valid = ok.loc[include].sort_values([S.TIMESTAMP, S.TRANSACTION_ID], kind="stable").reset_index(drop=True)
    return valid, excluded.reset_index(drop=True), rej.reset_index(drop=True), c.issues()
