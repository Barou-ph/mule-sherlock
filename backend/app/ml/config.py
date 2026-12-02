"""Training configuration. Everything that affects a trained model lives here and is stored in its metadata."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass(frozen=True)
class DataSpec:
    """One synthetic dataset to generate in memory. Different seeds give different accounts, amounts and scenario placement."""

    name: str
    seed: int
    n_accounts: int
    n_transactions: int


@dataclass(frozen=True)
class MLConfig:
    train: DataSpec = DataSpec("train", seed=101, n_accounts=2000, n_transactions=20000)
    validation: DataSpec = DataSpec("validation", seed=202, n_accounts=1000, n_transactions=10000)
    #: Same generator settings as data/synthetic/demo, so the shipped demo data is the held-out test set.
    test: DataSpec = DataSpec("test", seed=42, n_accounts=500, n_transactions=5000)
    random_state: int = 7
    #: Fraction of accounts flagged when comparing models at a fixed review budget.
    alert_rate: float = 0.05
    top_k: tuple[int, ...] = (10, 20, 50)
    rf_grid: dict[str, list] = field(default_factory=lambda: {
        "n_estimators": [200, 400], "max_depth": [None, 8, 16], "min_samples_leaf": [1, 3, 5],
    })
    iforest_params: dict[str, Any] = field(default_factory=lambda: {"n_estimators": 300, "max_samples": "auto", "contamination": "auto"})
    explain_top_n: int = 5

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
