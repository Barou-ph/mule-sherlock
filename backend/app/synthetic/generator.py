"""Configurable, reproducible synthetic data generator.

Design goals
------------
* Realistic overlap. Background traffic has heterogeneous activity, a fixed
  circle of regular counterparties per account and popularity hubs. Suspicious
  scenarios draw amounts, hours, types, channels and statuses from the same
  families of distributions as normal traffic, and mule accounts also carry
  ordinary background activity. Benign look-alikes (merchants with many
  inbound payers, employers paying many employees) are included and labelled
  as non-mule so that "fan-in" or "fan-out" alone is not a perfect signal.
* No label leakage in identifiers or ordering: account ids are a random
  permutation, transaction ids are assigned after a time sort with random
  tie-breaking, and labels live in separate files.
* Determinism: every random choice comes from one numpy Generator seeded by
  `GeneratorConfig.seed`, and output formatting is fixed.

This is synthetic data for development and demonstration. Behaviour on it says
nothing about performance on real banking data.
"""
from __future__ import annotations

import json
import logging
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Callable

import numpy as np
import pandas as pd

from app.data import schemas as S

logger = logging.getLogger(__name__)

GENERATOR_VERSION = "1.0"
SCENARIO_TYPES = ["fan_in", "fan_out", "pass_through", "circular", "burst", "aggregation", "layering_chain"]
# (min_members, max_members) of mule accounts consumed by one scenario instance
MEMBER_RANGE = {
    "fan_in": (2, 4),
    "fan_out": (6, 10),
    "pass_through": (2, 3),
    "circular": (3, 6),
    "burst": (1, 2),
    "aggregation": (4, 6),
    "layering_chain": (4, 7),
}


@dataclass
class GeneratorConfig:
    n_accounts: int = 1000
    n_transactions: int = 10000
    suspicious_account_ratio: float = 0.05
    scenario_weights: dict[str, float] = field(
        default_factory=lambda: {
            "fan_in": 0.18,
            "fan_out": 0.12,
            "pass_through": 0.20,
            "circular": 0.12,
            "burst": 0.14,
            "aggregation": 0.12,
            "layering_chain": 0.12,
        }
    )
    benign_lookalike_ratio: float = 0.02
    start: str = "2026-01-01"
    days: int = 90
    seed: int = 42
    currency: str = "USD"
    ensure_scenario_coverage: bool = True

    def validate(self) -> None:
        if self.n_accounts < 50:
            raise ValueError("n_accounts must be at least 50.")
        if self.n_transactions < 10 * 5:
            raise ValueError("n_transactions must be at least 50.")
        if not 0 < self.suspicious_account_ratio <= 0.5:
            raise ValueError("suspicious_account_ratio must be in (0, 0.5].")
        if not 0 <= self.benign_lookalike_ratio <= 0.2:
            raise ValueError("benign_lookalike_ratio must be in [0, 0.2].")
        if self.days < 14:
            raise ValueError("days must be at least 14 so multi-day scenarios fit.")
        unknown = set(self.scenario_weights) - set(SCENARIO_TYPES)
        if unknown:
            raise ValueError(f"Unknown scenario types: {sorted(unknown)}")
        if any(w < 0 for w in self.scenario_weights.values()) or sum(self.scenario_weights.values()) <= 0:
            raise ValueError("scenario_weights must be non-negative with a positive sum.")
        if self.currency not in S.ValidationConfig().allowed_currencies:
            raise ValueError(f"currency {self.currency!r} is not an allowed currency.")


@dataclass
class SyntheticDataset:
    accounts: pd.DataFrame
    transactions: pd.DataFrame
    label_accounts: pd.DataFrame
    label_transactions: pd.DataFrame
    scenarios: pd.DataFrame
    config: GeneratorConfig


# --------------------------------------------------------------------------- #
# Random helpers
# --------------------------------------------------------------------------- #
Event = tuple[float, str, str, float]  # (offset seconds, source, destination, amount)

_HOUR_W = np.array([1, 1, 1, 1, 1, 1, 4, 4, 4, 7, 7, 7, 7, 7, 7, 7, 7, 7, 6, 6, 6, 6, 2, 2], dtype=float)
_HOUR_W = _HOUR_W / _HOUR_W.sum()


def _lognormal(rng: np.random.Generator, median: float, sigma: float, size, lo: float = 2.0, hi: float = 50000.0):
    return np.clip(rng.lognormal(np.log(median), sigma, size), lo, hi)


def _delay(rng: np.random.Generator, lo_s: float, hi_s: float) -> float:
    """Log-uniform delay in seconds."""
    return float(np.exp(rng.uniform(np.log(lo_s), np.log(hi_s))))


class _Ctx:
    """Shared context handed to scenario builders."""

    def __init__(self, rng: np.random.Generator, pool: np.ndarray, span_s: float, day_weights: np.ndarray):
        self.rng = rng
        self.pool = pool
        self.span_s = span_s
        self.day_weights = day_weights

    def pick(self, k: int, exclude: tuple[str, ...] = ()) -> list[str]:
        k = min(k, len(self.pool) - len(exclude))
        got = self.rng.choice(self.pool, size=k + len(exclude), replace=False)
        return [str(x) for x in got if x not in exclude][:k]

    def sample_times(self, n: int) -> np.ndarray:
        days = self.rng.choice(len(self.day_weights), size=n, p=self.day_weights)
        hours = self.rng.choice(24, size=n, p=_HOUR_W)
        return days * 86400.0 + hours * 3600.0 + self.rng.uniform(0, 3600, size=n)


# --------------------------------------------------------------------------- #
# Scenario builders: return (events, roles{account: role})
# --------------------------------------------------------------------------- #
def _fan_in(ctx: _Ctx, m: list[str]):
    rng = ctx.rng
    collector, exits = m[0], m[1:]
    senders = ctx.pick(int(rng.integers(8, 26)))
    amounts = _lognormal(rng, 350, 0.7, len(senders))
    offs = np.sort(rng.uniform(0, rng.uniform(1, 5) * 86400, len(senders)))
    ev: list[Event] = [(float(o), s, collector, float(a)) for o, s, a in zip(offs, senders, amounts)]
    total = float(amounts.sum()) * rng.uniform(0.75, 0.97)
    n_out = max(len(exits), int(rng.integers(1, 4)))
    parts = rng.dirichlet(np.ones(n_out)) * total
    for i, p in enumerate(parts):
        ev.append((float(offs[-1]) + _delay(rng, 1800, 72 * 3600), collector, exits[i % len(exits)], float(p)))
    return ev, {collector: "collector", **{e: "exit" for e in exits}}


def _fan_out(ctx: _Ctx, m: list[str]):
    rng = ctx.rng
    dist, recips = m[0], m[1:]
    source = ctx.pick(1)[0]
    n_in = int(rng.integers(1, 4))
    in_amt = _lognormal(rng, 4000, 0.6, n_in, lo=500)
    in_off = np.sort(rng.uniform(0, 12 * 3600, n_in))
    ev: list[Event] = [(float(o), source, dist, float(a)) for o, a in zip(in_off, in_amt)]
    parts = rng.dirichlet(np.ones(len(recips)) * 2) * float(in_amt.sum()) * rng.uniform(0.8, 0.97)
    for r, p in zip(recips, parts):
        ev.append((float(in_off[-1]) + _delay(rng, 3600, 96 * 3600), dist, r, float(p)))
    return ev, {dist: "distributor", **{r: "recipient" for r in recips}}


def _pass_through(ctx: _Ctx, m: list[str]):
    rng = ctx.rng
    hub, benes = m[0], m[1:]
    senders = ctx.pick(int(rng.integers(6, 21)))
    offs = np.sort(rng.uniform(0, rng.uniform(5, 30) * 86400, len(senders)))
    amts = _lognormal(rng, 300, 0.8, len(senders))
    ev: list[Event] = []
    for i, (o, s, a) in enumerate(zip(offs, senders, amts)):
        bene = benes[i] if i < len(benes) else benes[int(rng.integers(len(benes)))]
        ev.append((float(o), s, hub, float(a)))
        ev.append((float(o) + _delay(rng, 300, 12 * 3600), hub, bene, float(a * rng.uniform(0.85, 0.98))))
    return ev, {hub: "pass_through_hub", **{b: "beneficiary" for b in benes}}


def _circular(ctx: _Ctx, m: list[str]):
    rng = ctx.rng
    amt = float(_lognormal(rng, 2500, 0.5, 1, lo=300)[0])
    t = 0.0
    ev: list[Event] = []
    for _ in range(int(rng.integers(2, 5))):
        for i, src in enumerate(m):
            ev.append((t, src, m[(i + 1) % len(m)], amt))
            amt *= float(rng.uniform(0.95, 0.99))
            t += _delay(rng, 3600, 36 * 3600)
    return ev, {a: "ring_member" for a in m}


def _burst(ctx: _Ctx, m: list[str]):
    rng = ctx.rng
    ev: list[Event] = []
    for acct in m:
        n = int(rng.integers(30, 81))
        cps = ctx.pick(min(n, 25))
        window = rng.uniform(1, 3) * 3600
        offs = rng.uniform(0, window, n)
        amts = _lognormal(rng, 150, 1.0, n)
        for o, a in zip(offs, amts):
            cp = cps[int(rng.integers(len(cps)))]
            ev.append((float(o), cp, acct, float(a)) if rng.random() < 0.5 else (float(o), acct, cp, float(a)))
    return ev, {a: "burst_account" for a in m}


def _aggregation(ctx: _Ctx, m: list[str]):
    rng = ctx.rng
    aggs, final = m[:-1], m[-1]
    sources = ctx.pick(int(rng.integers(15, 41)))
    amts = _lognormal(rng, 400, 0.7, len(sources))
    offs = np.sort(rng.uniform(0, 7 * 86400, len(sources)))
    owner = rng.permutation(np.concatenate([np.arange(len(aggs)), rng.integers(len(aggs), size=len(sources))])[: len(sources)])
    ev: list[Event] = []
    got = {a: [0.0, 0.0] for a in aggs}  # total, last offset
    for o, s, a, k in zip(offs, sources, amts, owner):
        ev.append((float(o), s, aggs[int(k)], float(a)))
        got[aggs[int(k)]][0] += float(a)
        got[aggs[int(k)]][1] = max(got[aggs[int(k)]][1], float(o))
    for agg, (total, last) in got.items():
        if total > 0:
            ev.append((last + _delay(rng, 7200, 24 * 3600), agg, final, total * float(rng.uniform(0.85, 0.97))))
    return ev, {**{a: "aggregator" for a in aggs}, final: "final_collector"}


def _layering_chain(ctx: _Ctx, m: list[str]):
    rng = ctx.rng
    victim, cashout = ctx.pick(2)
    amt = float(_lognormal(rng, 8000, 0.5, 1, lo=1500)[0])
    t = 0.0
    ev: list[Event] = [(t, victim, m[0], amt)]
    for i in range(len(m) - 1):
        t += _delay(rng, 1800, 48 * 3600)
        amt *= float(rng.uniform(0.9, 0.99))
        ev.append((t, m[i], m[i + 1], amt))
    t += _delay(rng, 1800, 48 * 3600)
    ev.append((t, m[-1], cashout, amt * float(rng.uniform(0.9, 0.99))))
    return ev, {a: "chain_node" for a in m}


_BUILDERS: dict[str, Callable] = {
    "fan_in": _fan_in,
    "fan_out": _fan_out,
    "pass_through": _pass_through,
    "circular": _circular,
    "burst": _burst,
    "aggregation": _aggregation,
    "layering_chain": _layering_chain,
}


# --------------------------------------------------------------------------- #
# Benign look-alikes
# --------------------------------------------------------------------------- #
def _merchant(ctx: _Ctx, hub: str) -> list[Event]:
    rng = ctx.rng
    custs = ctx.pick(int(rng.integers(20, 61)), exclude=(hub,))
    n = int(rng.integers(60, 151))
    who = rng.integers(len(custs), size=n)
    amts = _lognormal(rng, 45, 0.8, n)
    times = ctx.sample_times(n)
    ev: list[Event] = [(float(t), custs[int(w)], hub, float(a)) for t, w, a in zip(times, who, amts)]
    suppliers = ctx.pick(int(rng.integers(1, 3)), exclude=(hub,))
    for k in range(int(rng.integers(4, 9))):
        t = float(ctx.sample_times(1)[0])
        ev.append((t, hub, suppliers[k % len(suppliers)], float(_lognormal(rng, 1800, 0.6, 1, lo=200)[0])))
    return ev


def _payroll(ctx: _Ctx, hub: str) -> list[Event]:
    rng = ctx.rng
    emps = ctx.pick(int(rng.integers(10, 41)), exclude=(hub,))
    base = rng.integers(0, 14)
    pay_days = [d for d in range(int(base), int(ctx.span_s // 86400), 14)][:4]
    salaries = _lognormal(rng, 1800, 0.35, len(emps), lo=300)
    ev: list[Event] = []
    for d in pay_days:
        for e, s in zip(emps, salaries):
            ev.append((d * 86400.0 + 9 * 3600 + float(rng.uniform(0, 7200)), hub, e, float(s * rng.uniform(0.97, 1.03))))
    return ev


# --------------------------------------------------------------------------- #
# Main entry point
# --------------------------------------------------------------------------- #
def generate(config: GeneratorConfig | None = None) -> SyntheticDataset:
    cfg = config or GeneratorConfig()
    cfg.validate()
    rng = np.random.default_rng(cfg.seed)
    start = pd.Timestamp(cfg.start, tz="UTC")
    span_s = cfg.days * 86400.0
    n = cfg.n_accounts

    # ---- accounts: random ids so identifiers carry no information ------------------
    ids = np.array([f"ACC{int(x):06d}" for x in rng.permutation(n) + 1])
    is_business = rng.random(n) < 0.2
    n_mules = max(1, int(round(cfg.suspicious_account_ratio * n)))
    order = rng.permutation(n)
    mule_idx = order[:n_mules]
    n_look = int(round(cfg.benign_lookalike_ratio * n))
    hub_idx = order[n_mules:n_mules + n_look]
    is_mule = np.zeros(n, bool)
    is_mule[mule_idx] = True
    is_hub = np.zeros(n, bool)
    is_hub[hub_idx] = True
    is_business[hub_idx] = True

    u = rng.random(n)
    status = np.where(
        is_mule,
        np.select([u < 0.80, u < 0.95], ["ACTIVE", "DORMANT"], "CLOSED"),
        np.select([u < 0.95, u < 0.99], ["ACTIVE", "DORMANT"], "CLOSED"),
    )
    status[is_hub] = "ACTIVE"

    age_days = 30 + rng.exponential(900, n)
    recent = is_mule & (rng.random(n) < 0.55)
    age_days = np.where(recent, rng.uniform(7, 180, n), age_days)
    age_days = np.where(is_hub, np.maximum(age_days, 365), np.minimum(age_days, 6000))
    opened = start - pd.to_timedelta(np.floor(age_days), unit="D")

    personal_cat = np.array(["salaried", "student", "retired", "self_employed"])
    business_cat = np.array(["retail", "services", "restaurant", "logistics"])
    category = np.where(is_business, rng.choice(business_cat, n), rng.choice(personal_cat, n))
    country = rng.choice(["US", "GB", "SG", "DE", "TH", "VN"], n, p=[0.55, 0.12, 0.1, 0.1, 0.07, 0.06])

    accounts = pd.DataFrame(
        {
            S.ACCOUNT_ID: ids,
            S.ACCOUNT_OPENED_AT: opened,
            S.ACCOUNT_TYPE: np.where(is_business, "BUSINESS", "PERSONAL"),
            S.ACCOUNT_STATUS: status,
            S.ACCOUNT_CATEGORY: category,
            S.COUNTRY_CODE: country,
        }
    )

    day_weights = np.array(
        [0.7 if (start + pd.Timedelta(days=d)).dayofweek >= 5 else 1.0 for d in range(cfg.days)]
    )
    day_weights = day_weights / day_weights.sum()
    open_ids = ids[(status != "CLOSED") & ~is_mule]
    ctx = _Ctx(rng, open_ids, span_s, day_weights)

    # ---- allocate mule accounts to scenario instances -----------------------------
    weights = {k: v for k, v in cfg.scenario_weights.items() if v > 0}
    types = sorted(weights)
    probs = np.array([weights[t] for t in types]) / sum(weights.values())
    mule_ids = [str(x) for x in ids[mule_idx]]
    cursor = 0
    plan: list[tuple[str, list[str]]] = []
    # Coverage pass: when the budget allows, every enabled scenario type appears at
    # least once (in random order) before the remaining mules are drawn by weight.
    coverage = [types[i] for i in rng.permutation(len(types))] if cfg.ensure_scenario_coverage else []
    while cursor < len(mule_ids):
        remaining = len(mule_ids) - cursor
        fits = [i for i, t in enumerate(types) if MEMBER_RANGE[t][0] <= remaining]
        if not fits:
            # Leftover mules too few for any chosen type: they form a burst scenario.
            plan.append(("burst", mule_ids[cursor:]))
            break
        forced = next((t for t in coverage if MEMBER_RANGE[t][0] <= remaining), None)
        if forced is not None:
            coverage.remove(forced)
            t = forced
        else:
            p = probs[fits] / probs[fits].sum()
            t = types[int(rng.choice(fits, p=p))]
        lo, hi = MEMBER_RANGE[t]
        k = int(rng.integers(lo, min(hi, remaining) + 1))
        plan.append((t, mule_ids[cursor:cursor + k]))
        cursor += k

    # ---- build suspicious scenarios --------------------------------------------------
    rows: list[tuple[float, str, str, float, str, str]] = []  # t, src, dst, amt, scenario_id, scenario_type
    role: dict[str, tuple[str, str, str]] = {}
    scen_rows = []
    for i, (stype, members) in enumerate(plan, 1):
        sid = f"SC{i:04d}"
        events, roles = _BUILDERS[stype](ctx, members)
        dur = max(e[0] for e in events)
        t0 = float(min(ctx.sample_times(1)[0], max(span_s - dur - 1, 0)))
        placed = [(min(t0 + o, span_s - 1), s, d, a, sid, stype) for o, s, d, a in events]
        rows += placed
        for acct, r in roles.items():
            role[acct] = (sid, stype, r)
        scen_rows.append(
            {"scenario_id": sid, "scenario_type": stype, "n_members": len(members),
             "n_transactions": len(placed), "members": "|".join(members),
             "first_event": start + pd.Timedelta(seconds=min(p[0] for p in placed)),
             "last_event": start + pd.Timedelta(seconds=max(p[0] for p in placed))}
        )

    # ---- benign look-alikes -----------------------------------------------------------
    hub_ids = [str(x) for x in ids[hub_idx]]
    for j, hub in enumerate(hub_ids, 1):
        kind = "benign_merchant" if rng.random() < 0.6 else "benign_payroll"
        events = (_merchant if kind == "benign_merchant" else _payroll)(ctx, hub)
        sid = f"BN{j:04d}"
        rows += [(min(o, span_s - 1), s, d, a, sid, kind) for o, s, d, a in events]
        role[hub] = (sid, kind, "hub")

    n_special = len(rows)
    n_bg = cfg.n_transactions - n_special
    if n_bg < 0:
        raise ValueError(
            f"Scenarios need {n_special} transactions but n_transactions={cfg.n_transactions}. "
            "Increase n_transactions or lower suspicious_account_ratio / benign_lookalike_ratio."
        )
    if n_bg < 0.3 * cfg.n_transactions:
        logger.warning("Background traffic is only %d of %d transactions; increase n_transactions.",
                       n_bg, cfg.n_transactions)

    # ---- background traffic (vectorized) -------------------------------------------------
    activity = rng.lognormal(0, 1.0, n) * np.where(is_business, 2.0, 1.0)
    activity = activity * np.select([status == "DORMANT", status == "CLOSED"], [0.05, 0.0], 1.0)
    popularity = rng.lognormal(0, 1.2, n) * (status != "CLOSED")
    ap, pp = activity / activity.sum(), popularity / popularity.sum()
    K = 5
    nb = rng.choice(n, size=(n, K), p=pp)
    for _ in range(20):
        bad = nb == np.arange(n)[:, None]
        if not bad.any():
            break
        nb[bad] = rng.choice(n, size=int(bad.sum()), p=pp)
    src = rng.choice(n, size=n_bg, p=ap)
    use_nb = rng.random(n_bg) < 0.65
    dst = np.where(use_nb, nb[src, rng.integers(0, K, n_bg)], rng.choice(n, size=n_bg, p=pp))
    for _ in range(50):
        bad = dst == src
        if not bad.any():
            break
        dst[bad] = rng.choice(n, size=int(bad.sum()), p=pp)
    big = rng.random(n_bg) < 0.15
    amt = np.where(big, _lognormal(rng, 600, 0.9, n_bg, hi=30000), _lognormal(rng, 80, 1.0, n_bg, hi=30000))
    t_bg = ctx.sample_times(n_bg)
    bg = pd.DataFrame(
        {"t": t_bg, S.SOURCE: ids[src], S.DESTINATION: ids[dst], S.AMOUNT: amt,
         "scenario_id": "", "scenario_type": "normal"}
    )

    sp = pd.DataFrame(rows, columns=["t", S.SOURCE, S.DESTINATION, S.AMOUNT, "scenario_id", "scenario_type"])
    all_tx = pd.concat([sp, bg], ignore_index=True)
    all_tx[S.AMOUNT] = all_tx[S.AMOUNT].round(2).clip(lower=1.0)
    all_tx["_tiebreak"] = rng.random(len(all_tx))
    all_tx = all_tx.sort_values(["t", "_tiebreak"], kind="stable").reset_index(drop=True)
    all_tx[S.TRANSACTION_ID] = [f"TX{i:09d}" for i in range(1, len(all_tx) + 1)]
    all_tx[S.TIMESTAMP] = start + pd.to_timedelta(np.floor(all_tx["t"]), unit="s")

    # ---- shared decoration: type / channel / status come from ONE rule for everyone -----
    biz = dict(zip(ids, is_business))
    dst_biz = all_tx[S.DESTINATION].map(biz).to_numpy(bool)
    src_biz = all_tx[S.SOURCE].map(biz).to_numpy(bool)
    m = len(all_tx)
    u1 = rng.random(m)
    p_wire = np.where(all_tx[S.AMOUNT] > 3000, 0.35, 0.05)
    p_pay = np.where(dst_biz, 0.6, 0.2)
    ttype = np.where(u1 < p_wire, "WIRE", np.where(u1 < p_wire + p_pay, "PAYMENT", "TRANSFER"))
    chan = np.where(
        src_biz,
        rng.choice(["API", "WEB", "MOBILE", "BRANCH"], m, p=[0.35, 0.3, 0.3, 0.05]),
        rng.choice(["MOBILE", "WEB", "BRANCH", "API"], m, p=[0.6, 0.3, 0.07, 0.03]),
    )
    stat = rng.choice(["COMPLETED", "PENDING", "FAILED", "REVERSED"], m, p=[0.972, 0.01, 0.013, 0.005])

    transactions = pd.DataFrame(
        {
            S.TRANSACTION_ID: all_tx[S.TRANSACTION_ID],
            S.TIMESTAMP: all_tx[S.TIMESTAMP],
            S.SOURCE: all_tx[S.SOURCE],
            S.DESTINATION: all_tx[S.DESTINATION],
            S.AMOUNT: all_tx[S.AMOUNT],
            S.CURRENCY: cfg.currency,
            S.TRANSACTION_TYPE: ttype,
            S.TRANSACTION_CHANNEL: chan,
            S.TRANSACTION_STATUS: stat,
        }
    )
    mule_scen = {"fan_in", "fan_out", "pass_through", "circular", "burst", "aggregation", "layering_chain"}
    label_tx = pd.DataFrame(
        {
            "transaction_id": all_tx[S.TRANSACTION_ID],
            "scenario_id": all_tx["scenario_id"],
            "scenario_type": all_tx["scenario_type"],
            "is_suspicious": all_tx["scenario_type"].isin(mule_scen),
        }
    )
    label_acc = pd.DataFrame(
        {
            "account_id": ids,
            "is_mule": is_mule,
            "scenario_id": [role.get(a, ("", "normal", "none"))[0] for a in ids],
            "scenario_type": [role.get(a, ("", "normal", "none"))[1] for a in ids],
            "role": [role.get(a, ("", "normal", "none"))[2] for a in ids],
        }
    )
    # Sort all tables by id so file order carries no scenario information.
    accounts = accounts.sort_values(S.ACCOUNT_ID).reset_index(drop=True)
    label_acc = label_acc.sort_values("account_id").reset_index(drop=True)
    scenarios = pd.DataFrame(scen_rows)
    return SyntheticDataset(accounts, transactions, label_acc, label_tx, scenarios, cfg)


# --------------------------------------------------------------------------- #
# Export
# --------------------------------------------------------------------------- #
def _fmt_ts(s: pd.Series) -> pd.Series:
    return s.dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def write_dataset(ds: SyntheticDataset, out_dir: str | Path) -> dict[str, Path]:
    """Write CSVs plus metadata with fixed formatting so output is byte-reproducible."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    acc = ds.accounts.copy()
    acc[S.ACCOUNT_OPENED_AT] = _fmt_ts(acc[S.ACCOUNT_OPENED_AT])
    tx = ds.transactions.copy()
    tx[S.TIMESTAMP] = _fmt_ts(tx[S.TIMESTAMP])
    tx[S.AMOUNT] = tx[S.AMOUNT].map(lambda v: f"{v:.2f}")
    scen = ds.scenarios.copy()
    for c in ("first_event", "last_event"):
        scen[c] = _fmt_ts(scen[c])

    paths = {
        "accounts": out / "accounts.csv",
        "transactions": out / "transactions.csv",
        "labels_accounts": out / "labels_accounts.csv",
        "labels_transactions": out / "labels_transactions.csv",
        "scenarios": out / "scenarios.csv",
        "metadata": out / "metadata.json",
    }
    acc.to_csv(paths["accounts"], index=False, lineterminator="\n")
    tx.to_csv(paths["transactions"], index=False, lineterminator="\n")
    ds.label_accounts.to_csv(paths["labels_accounts"], index=False, lineterminator="\n")
    ds.label_transactions.to_csv(paths["labels_transactions"], index=False, lineterminator="\n")
    scen.to_csv(paths["scenarios"], index=False, lineterminator="\n")
    meta = {
        "generator_version": GENERATOR_VERSION,
        "config": asdict(ds.config),
        "counts": {
            "accounts": len(ds.accounts),
            "transactions": len(ds.transactions),
            "mule_accounts": int(ds.label_accounts["is_mule"].sum()),
            "suspicious_transactions": int(ds.label_transactions["is_suspicious"].sum()),
            "scenario_instances": len(ds.scenarios),
        },
        "notice": "Synthetic data. Label files are for evaluation only and must never be used as model features.",
    }
    with open(paths["metadata"], "w", encoding="utf-8") as fh:
        json.dump(meta, fh, indent=2, sort_keys=True)
        fh.write("\n")
    return paths
