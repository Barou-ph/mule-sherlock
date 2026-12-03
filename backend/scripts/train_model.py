"""Train and evaluate the account-level models, then save them.

Run from the backend directory:
    python -m scripts.train_model
    python -m scripts.train_model --out models/current --docs-out ../docs/ml-evaluation

Generates three independently seeded synthetic datasets in memory (train, validation, test), so no data files are needed.
The same configuration and seeds always give the same model and metrics.
"""
from __future__ import annotations

import argparse
import logging
import shutil
import sys
from pathlib import Path

from app.core import config
from app.ml.config import MLConfig
from app.ml.training import train_and_evaluate


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--out", type=Path, default=None, help=f"model directory (default {config.model_dir()})")
    p.add_argument("--bundle-only", action="store_true", help="save the trained bundle without rendering the evaluation report")
    p.add_argument("--docs-out", type=Path, default=None, help="also copy evaluation.md and plots here (for committing)")
    args = p.parse_args(argv)
    if args.bundle_only and args.docs_out:
        p.error("--bundle-only and --docs-out cannot be used together")
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    out = args.out or config.model_dir()
    try:
        bundle, report = train_and_evaluate(MLConfig())
    except Exception as exc:  # noqa: BLE001 - report any failure as a CLI error
        logging.exception("Training failed")
        print(f"error: {exc}", file=sys.stderr)
        return 1
    bundle.save(out)
    if not args.bundle_only:
        from app.ml.report import write_report

        files = write_report(report, out)
    if args.docs_out:
        args.docs_out.mkdir(parents=True, exist_ok=True)
        (args.docs_out / "plots").mkdir(exist_ok=True)
        for f in files:
            if f.suffix == ".png":
                shutil.copy(f, args.docs_out / "plots" / f.name)
            elif f.name == "evaluation.md":
                shutil.copy(f, args.docs_out / f.name)
    test = report["models"]["test"]
    print(f"Saved {bundle.version} to {out}")
    for name, m in test.items():
        print(f"  test {name:17s} PR-AUC {m['pr_auc']:.3f}  ROC-AUC {m['roc_auc']:.3f}  P@10 {m['precision_at_k']['10']:.2f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
