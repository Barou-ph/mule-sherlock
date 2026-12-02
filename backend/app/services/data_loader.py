"""Dataset discovery and loading for the API.

Every source goes through the same validation and normalization pipeline
(`app.data`), so downstream code only ever sees the canonical schema.

Datasets
--------
* ``amlsim``  AMLSim-style files in data/raw/sample (optional; the adapter is
  unverified against real AMLSim output, see app.data.adapters)
* ``demo``    the committed synthetic dataset in data/synthetic/demo
* ``ds_<id>`` datasets uploaded through the API (data/uploads/<id>/)

The active dataset is chosen by data/uploads/active.json; without it the
default is amlsim if present, otherwise demo.
"""
from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import pandas as pd

from app.core import config
from app.data.adapters import amlsim_to_canonical
from app.data.pipeline import preprocess
from app.data.quality import build_quality_report
from app.data.validation import PreprocessResult, read_raw_csv

logger = logging.getLogger(__name__)

DATASET_ID_RE = re.compile(r"^(demo|amlsim|ds_[0-9a-f]{12})$")


@dataclass(frozen=True)
class DatasetSpec:
    id: str
    name: str
    kind: str  # demo | amlsim | upload
    accounts_path: Path
    transactions_path: Path

    @property
    def source_label(self) -> str:
        return {"demo": "mule_sherlock_synthetic_demo", "amlsim": "ibm_amlsim_sample"}.get(
            self.kind, f"uploaded_{self.id}"
        )


def _mtime(path: Path) -> float:
    return path.stat().st_mtime if path.exists() else 0.0


def available_datasets() -> list[DatasetSpec]:
    specs: list[DatasetSpec] = []
    amlsim = (config.RAW_DIR / "accounts.csv", config.RAW_DIR / "tx.csv")
    if all(p.exists() for p in amlsim):
        specs.append(DatasetSpec("amlsim", "AMLSim sample", "amlsim", *amlsim))
    demo = (config.DEMO_DIR / "accounts.csv", config.DEMO_DIR / "transactions.csv")
    if all(p.exists() for p in demo):
        specs.append(DatasetSpec("demo", "Synthetic demo dataset", "demo", *demo))
    if config.UPLOAD_DIR.exists():
        for meta in sorted(config.UPLOAD_DIR.glob("ds_*/metadata.json")):
            try:
                info = json.loads(meta.read_text(encoding="utf-8"))
                folder = meta.parent
                if DATASET_ID_RE.match(folder.name):
                    specs.append(DatasetSpec(folder.name, info.get("name", folder.name), "upload",
                                             folder / "accounts.csv", folder / "transactions.csv"))
            except (OSError, ValueError):
                logger.warning("Ignoring unreadable upload metadata: %s", meta)
    return specs


def active_dataset_id() -> str | None:
    pointer = config.UPLOAD_DIR / "active.json"
    ids = [s.id for s in available_datasets()]
    if pointer.exists():
        try:
            wanted = json.loads(pointer.read_text(encoding="utf-8")).get("dataset_id")
            if wanted in ids:
                return wanted
        except (OSError, ValueError):
            logger.warning("Unreadable active dataset pointer; falling back to default.")
    for default in ("amlsim", "demo"):
        if default in ids:
            return default
    return ids[0] if ids else None


def set_active_dataset(dataset_id: str) -> None:
    if dataset_id not in [s.id for s in available_datasets()]:
        raise KeyError(dataset_id)
    config.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    (config.UPLOAD_DIR / "active.json").write_text(json.dumps({"dataset_id": dataset_id}), encoding="utf-8")


def get_spec(dataset_id: str) -> DatasetSpec | None:
    return next((s for s in available_datasets() if s.id == dataset_id), None)


def _active_spec() -> DatasetSpec:
    active = active_dataset_id()
    spec = get_spec(active) if active else None
    if spec is None:
        raise FileNotFoundError(
            "No dataset found. Generate one with: python -m scripts.generate_data --out ../data/synthetic/demo "
            "--accounts 500 --transactions 5000 --suspicious-ratio 0.08 --seed 42"
        )
    return spec


def load_dataset() -> tuple[pd.DataFrame, pd.DataFrame, str, bool]:
    """Return (accounts, transactions, source_label, direction_known) for the active dataset.

    Cached until the underlying files change. Callers must treat the frames as read-only.
    """
    spec = _active_spec()
    result, directed = _process(spec.kind, str(spec.accounts_path), str(spec.transactions_path),
                                _mtime(spec.accounts_path), _mtime(spec.transactions_path))[:2]
    return _finalize(result.accounts), result.transactions, spec.source_label, directed


def load_dataset_by_id(dataset_id: str) -> tuple[pd.DataFrame, pd.DataFrame, str, bool]:
    """Like `load_dataset` for any known dataset, without making it active. Raises KeyError for an unknown id."""
    spec = get_spec(dataset_id)
    if spec is None:
        raise KeyError(dataset_id)
    result, directed = _process(spec.kind, str(spec.accounts_path), str(spec.transactions_path),
                                _mtime(spec.accounts_path), _mtime(spec.transactions_path))[:2]
    return _finalize(result.accounts), result.transactions, spec.source_label, directed


def load_quality_report() -> dict:
    """Quality report for the active dataset (never includes ground-truth label statistics)."""
    spec = _active_spec()
    _, directed, report, assumptions = _process(spec.kind, str(spec.accounts_path), str(spec.transactions_path),
                                                _mtime(spec.accounts_path), _mtime(spec.transactions_path))
    return {**report, "dataset": {"id": spec.id, "name": spec.name, "kind": spec.kind,
                                  "direction_known": directed, "adapter_assumptions": assumptions}}


@lru_cache(maxsize=4)
def _process(kind: str, acc_path: str, tx_path: str, _acc_mtime: float, _tx_mtime: float):
    raw_acc, raw_tx = read_raw_csv(acc_path), read_raw_csv(tx_path)
    assumptions: list[str] = []
    directed = True
    if kind == "amlsim":
        raw_acc, raw_tx, directed, assumptions = amlsim_to_canonical(raw_acc, raw_tx)
        for note in assumptions:
            logger.warning("AMLSim adapter assumption: %s", note)
    result: PreprocessResult = preprocess(raw_acc, raw_tx)
    if result.summary["accounts_rejected"] or result.summary["transactions_rejected"]:
        logger.warning("Rejected records during load: %s", result.summary)
    report = build_quality_report(raw_acc, raw_tx, result)
    return result, directed, report, assumptions


def _finalize(accounts: pd.DataFrame) -> pd.DataFrame:
    out = accounts.copy()
    # Source-supplied flags are not part of the canonical schema; keep neutral
    # columns that the scorer reads (an adapter may set them for datasets that carry such flags).
    out["source_suspicious"] = False
    out["source_fraud"] = False
    return out
