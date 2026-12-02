"""Canonical dataset schemas for MULE SHERLOCK.

This module is the single source of truth for column names, enumerations and
validation settings. See docs/data-dictionary.md for semantics.

Ground-truth labels are NOT part of these schemas. They live in separate
files (see app.synthetic) and must never be used as model features.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

# --------------------------------------------------------------------------- #
# Account dataset
# --------------------------------------------------------------------------- #
ACCOUNT_ID = "account_id"
ACCOUNT_OPENED_AT = "account_opened_at"
ACCOUNT_TYPE = "account_type"
ACCOUNT_STATUS = "account_status"
ACCOUNT_CATEGORY = "account_category"
COUNTRY_CODE = "country_code"

ACCOUNT_COLUMNS: list[str] = [
    ACCOUNT_ID,
    ACCOUNT_OPENED_AT,
    ACCOUNT_TYPE,
    ACCOUNT_STATUS,
    ACCOUNT_CATEGORY,
    COUNTRY_CODE,
]
ACCOUNT_REQUIRED: list[str] = [ACCOUNT_ID, ACCOUNT_TYPE, ACCOUNT_STATUS]
ACCOUNT_NULLABLE: list[str] = [ACCOUNT_OPENED_AT, ACCOUNT_CATEGORY, COUNTRY_CODE]


class AccountType(str, Enum):
    PERSONAL = "PERSONAL"
    BUSINESS = "BUSINESS"


class AccountStatus(str, Enum):
    ACTIVE = "ACTIVE"
    DORMANT = "DORMANT"
    CLOSED = "CLOSED"


# --------------------------------------------------------------------------- #
# Transaction dataset
# --------------------------------------------------------------------------- #
TRANSACTION_ID = "transaction_id"
TIMESTAMP = "timestamp"
SOURCE = "source_account_id"
DESTINATION = "destination_account_id"
AMOUNT = "amount"
CURRENCY = "currency"
TRANSACTION_TYPE = "transaction_type"
TRANSACTION_CHANNEL = "transaction_channel"
TRANSACTION_STATUS = "transaction_status"

TRANSACTION_COLUMNS: list[str] = [
    TRANSACTION_ID,
    TIMESTAMP,
    SOURCE,
    DESTINATION,
    AMOUNT,
    CURRENCY,
    TRANSACTION_TYPE,
    TRANSACTION_CHANNEL,
    TRANSACTION_STATUS,
]
TRANSACTION_REQUIRED: list[str] = [
    TRANSACTION_ID,
    TIMESTAMP,
    SOURCE,
    DESTINATION,
    AMOUNT,
    CURRENCY,
    TRANSACTION_TYPE,
    TRANSACTION_STATUS,
]
TRANSACTION_NULLABLE: list[str] = [TRANSACTION_CHANNEL]


class TransactionType(str, Enum):
    TRANSFER = "TRANSFER"
    WIRE = "WIRE"
    PAYMENT = "PAYMENT"
    CASH_IN = "CASH_IN"
    CASH_OUT = "CASH_OUT"


class TransactionChannel(str, Enum):
    MOBILE = "MOBILE"
    WEB = "WEB"
    BRANCH = "BRANCH"
    ATM = "ATM"
    API = "API"


class TransactionStatus(str, Enum):
    COMPLETED = "COMPLETED"
    PENDING = "PENDING"
    FAILED = "FAILED"
    REVERSED = "REVERSED"


# --------------------------------------------------------------------------- #
# Ground-truth label files (synthetic data only, evaluation use only)
# --------------------------------------------------------------------------- #
LABEL_ACCOUNT_COLUMNS: list[str] = [
    "account_id",
    "is_mule",
    "scenario_id",
    "scenario_type",
    "role",
]
LABEL_TRANSACTION_COLUMNS: list[str] = [
    "transaction_id",
    "scenario_id",
    "scenario_type",
    "is_suspicious",
]

# Columns that must never be fed to a model or returned by analysis endpoints.
FORBIDDEN_FEATURE_COLUMNS: frozenset[str] = frozenset(
    {"is_mule", "scenario_id", "scenario_type", "role", "is_suspicious"}
)


# --------------------------------------------------------------------------- #
# Validation configuration
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class ValidationConfig:
    """Settings for the validation / preprocessing pipeline."""

    allowed_currencies: frozenset[str] = frozenset(
        {"USD", "EUR", "GBP", "JPY", "SGD", "THB", "VND", "AUD", "CAD", "CHF"}
    )
    # Statuses that enter the analysis tables. Everything else is retained in
    # the excluded table with a reason, never silently dropped.
    included_statuses: frozenset[str] = frozenset({TransactionStatus.COMPLETED.value})
    max_amount: float = 1e10
    allow_self_transfers: bool = False
    # Identifiers longer than this are rejected (guards against malformed rows).
    max_id_length: int = 64
