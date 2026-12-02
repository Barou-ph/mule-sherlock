"""Configuration for pattern detection. No threshold is hardcoded inside a detector.

Every value can be overridden per analysis run (see `DetectionConfig.from_dict`),
so a deployment can tighten or loosen detection without code changes. The
defaults are starting points chosen for the synthetic demo data, not validated
thresholds for any real institution.
"""
from __future__ import annotations

from dataclasses import MISSING, asdict, dataclass, field, fields, is_dataclass
from typing import Any


@dataclass(frozen=True)
class FanConfig:
    """Fan-in and fan-out: many distinct counterparties within one time window."""

    window_hours: float = 72.0
    min_counterparties: int = 8
    #: Fan-out is only fully credible when the account was funded shortly before it paid out.
    funding_lookback_hours: float = 72.0


@dataclass(frozen=True)
class PassThroughConfig:
    """Incoming value forwarded again soon after it arrived."""

    max_delay_hours: float = 24.0
    min_forward_ratio: float = 0.5
    min_inflow: float = 500.0
    min_matched_pairs: int = 3


@dataclass(frozen=True)
class CircularConfig:
    """Value that returns to an account it already passed through."""

    min_length: int = 3
    max_length: int = 6
    window_hours: float = 168.0
    min_amount: float = 0.0
    #: Search budget per starting account (edge expansions). Keeps hub-heavy graphs bounded.
    max_expansions_per_start: int = 20_000
    #: Stop after this many distinct cycles; the result is then marked truncated.
    max_cycles: int = 2000


@dataclass(frozen=True)
class BurstConfig:
    """Transactions concentrated in a short window compared with the dataset period."""

    window_minutes: float = 60.0
    min_transactions: int = 12
    min_ratio_to_baseline: float = 5.0
    #: Incoming value this far before the burst counts as funding it.
    funding_lookback_hours: float = 72.0


@dataclass(frozen=True)
class ClusterConfig:
    """Connected groups of accounts that already show individual patterns."""

    min_size: int = 3
    max_reported_members: int = 50


@dataclass(frozen=True)
class FeatureConfig:
    #: Pagerank is skipped above this many distinct account pairs to keep large runs fast.
    max_edges_for_centrality: int = 200_000
    #: Window used for the "events in a short window" feature.
    burst_window_minutes: float = 60.0


@dataclass(frozen=True)
class ScoringConfig:
    """Points each triggered rule adds to the 0-100 review-priority score, plus context adjustments.

    Fan-in alone is common for legitimate merchants, so it is worth less than rules that show
    value moving onward. Points are heuristics chosen for readability and explainability.
    """

    weight_fan_in: float = 20.0
    weight_fan_out: float = 25.0
    weight_many_counterparties: float = 25.0
    weight_pass_through: float = 35.0
    weight_circular: float = 30.0
    weight_burst: float = 20.0
    weight_cluster: float = 10.0
    #: Added when collection (fan-in) and onward movement (fan-out or pass-through) are both present.
    bonus_collect_and_forward: float = 20.0
    #: Fan-out is scaled by this factor when it was not funded by incoming value (payroll-like).
    unfunded_fan_out_factor: float = 0.4
    #: funded_ratio below this counts as unfunded.
    unfunded_ratio_threshold: float = 0.2
    #: Added for an account opened recently that already shows a pattern.
    bonus_new_account: float = 5.0
    new_account_days: float = 90.0
    #: Added per source-data flag (AMLSim adapter columns).
    weight_source_flag: float = 10.0
    high_threshold: float = 60.0
    medium_threshold: float = 30.0


@dataclass(frozen=True)
class DetectionConfig:
    fan: FanConfig = field(default_factory=FanConfig)
    pass_through: PassThroughConfig = field(default_factory=PassThroughConfig)
    circular: CircularConfig = field(default_factory=CircularConfig)
    burst: BurstConfig = field(default_factory=BurstConfig)
    cluster: ClusterConfig = field(default_factory=ClusterConfig)
    features: FeatureConfig = field(default_factory=FeatureConfig)
    scoring: ScoringConfig = field(default_factory=ScoringConfig)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> "DetectionConfig":
        """Build a config from a partial nested dict. Unknown keys are rejected, not ignored."""
        return _build(cls, data or {})


def _build(klass, data: dict[str, Any]):
    known = {f.name: f for f in fields(klass)}
    unknown = set(data) - set(known)
    if unknown:
        raise ValueError(f"Unknown configuration keys for {klass.__name__}: {sorted(unknown)}")
    kwargs: dict[str, Any] = {}
    for name, value in data.items():
        fld = known[name]
        default = fld.default_factory() if fld.default_factory is not MISSING else fld.default
        if is_dataclass(default):
            if not isinstance(value, dict):
                raise ValueError(f"{klass.__name__}.{name} must be an object")
            kwargs[name] = _build(type(default), value)
        else:
            if isinstance(default, bool) or not isinstance(value, (int, float)) or isinstance(value, bool):
                raise ValueError(f"{klass.__name__}.{name} must be a number")
            if value < 0:
                raise ValueError(f"{klass.__name__}.{name} must not be negative")
            kwargs[name] = type(default)(value)
    return klass(**kwargs)
