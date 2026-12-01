"""Validate, preprocess and report on a dataset.

Run from the backend directory:
    python -m scripts.run_pipeline --accounts A.csv --transactions T.csv --out ../data/processed/demo [--labels L.csv]
"""
from __future__ import annotations

import argparse
import logging
import sys

from app.data.pipeline import run_pipeline
from app.data.validation import SchemaError


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--accounts", required=True)
    p.add_argument("--transactions", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--labels", help="labels_accounts.csv (synthetic data only)")
    p.add_argument("--labels-transactions", help="labels_transactions.csv (synthetic data only)")
    args = p.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    try:
        result, report = run_pipeline(
            args.accounts, args.transactions, args.out, args.labels, args.labels_transactions
        )
    except (SchemaError, FileNotFoundError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    t = report["totals"]
    print(f"accounts: {t['accounts_valid']}/{t['accounts_raw_rows']} valid, {t['accounts_rejected']} rejected")
    print(f"transactions: {t['transactions_valid_included']}/{t['transactions_raw_rows']} valid and included, "
          f"{t['transactions_excluded_by_status']} excluded by status, {t['transactions_rejected']} rejected")
    print(f"issues: {result.summary['errors']} errors, {result.summary['warnings']} warnings")
    print(f"outputs written to {args.out} (see quality_report.json and validation_issues.csv)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
