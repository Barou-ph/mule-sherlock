"""Generate a reproducible synthetic dataset.

Run from the backend directory:
    python -m scripts.generate_data --out ../data/synthetic/demo --accounts 500 --transactions 5000 --seed 42
"""
from __future__ import annotations

import argparse
import json
import logging
import sys

from app.synthetic.generator import SCENARIO_TYPES, GeneratorConfig, generate, write_dataset


def _weights(text: str) -> dict[str, float]:
    out = {}
    for part in text.split(","):
        key, _, val = part.partition("=")
        out[key.strip()] = float(val)
    return out


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--out", required=True, help="output directory")
    p.add_argument("--accounts", type=int, default=1000)
    p.add_argument("--transactions", type=int, default=10000)
    p.add_argument("--suspicious-ratio", type=float, default=0.05, help="fraction of accounts that are mules")
    p.add_argument("--lookalike-ratio", type=float, default=0.02, help="fraction of benign hub accounts")
    p.add_argument("--scenario-weights", type=_weights, default=None,
                   help=f"e.g. fan_in=2,circular=1 (types: {', '.join(SCENARIO_TYPES)})")
    p.add_argument("--start", default="2026-01-01")
    p.add_argument("--days", type=int, default=90)
    p.add_argument("--seed", type=int, default=42)
    args = p.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    kwargs = dict(
        n_accounts=args.accounts, n_transactions=args.transactions,
        suspicious_account_ratio=args.suspicious_ratio, benign_lookalike_ratio=args.lookalike_ratio,
        start=args.start, days=args.days, seed=args.seed,
    )
    if args.scenario_weights:
        kwargs["scenario_weights"] = args.scenario_weights
    try:
        ds = generate(GeneratorConfig(**kwargs))
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    paths = write_dataset(ds, args.out)
    print(json.dumps({k: str(v) for k, v in paths.items()}, indent=2))
    print("Synthetic data: labels are for evaluation only; results do not transfer to real banking data.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
