"""Measure each stage of the pipeline at several dataset sizes, to find bottlenecks before optimising anything.

Run from the backend directory:
    python -m scripts.benchmark                      # sizes 500x5k, 2k x 20k, 10k x 100k
    python -m scripts.benchmark --sizes 500:5000,50000:500000 --json out.json

Synthetic data only. Timings depend on the machine; compare stages with each other, not with other machines.
"""
from __future__ import annotations

import argparse
import json
import tempfile
import time
from pathlib import Path

from app.data.validation import read_raw_csv
from app.data.pipeline import preprocess
from app.graph.builder import build_transaction_graph
from app.graph.features import compute_account_features
from app.graph.patterns import detect_burst, detect_circular, detect_clusters, detect_fan, detect_pass_through, run_detectors
from app.graph.config import DetectionConfig
from app.graph.scoring import analyze
from app.ml.dataset import feature_frame
from app.ml.inference import get_bundle
from app.synthetic.generator import GeneratorConfig, generate, write_dataset


def timed(fn, *a, **k):
    t0 = time.perf_counter()
    out = fn(*a, **k)
    return out, round(time.perf_counter() - t0, 3)


def bench(n_accounts: int, n_tx: int) -> dict:
    cfg = DetectionConfig()
    ds = generate(GeneratorConfig(n_accounts=n_accounts, n_transactions=n_tx, seed=3))
    res: dict = {"accounts": n_accounts, "transactions_requested": n_tx, "stages_seconds": {}}
    st = res["stages_seconds"]
    with tempfile.TemporaryDirectory() as tmp:
        paths = write_dataset(ds, tmp)
        (raw_acc, raw_tx), st["read_csv"] = timed(lambda: (read_raw_csv(str(paths["accounts"])), read_raw_csv(str(paths["transactions"]))))
        result, st["validate_and_preprocess"] = timed(preprocess, raw_acc, raw_tx)
    accounts, tx = result.accounts, result.transactions
    res["transactions"] = int(len(tx))
    _, st["graph_multidigraph"] = timed(build_transaction_graph, tx, accounts)
    _, st["account_features"] = timed(compute_account_features, accounts, tx, True)
    _, st["detect_fan"] = timed(detect_fan, tx, cfg.fan)
    _, st["detect_pass_through"] = timed(detect_pass_through, tx, cfg.pass_through)
    (cyc, trunc), st["detect_circular"] = timed(detect_circular, tx, cfg.circular)
    res["circular_search_truncated"] = bool(trunc)
    _, st["detect_burst"] = timed(detect_burst, tx, cfg.burst)
    detection, st["all_detectors_with_clusters"] = timed(run_detectors, tx, True, cfg)
    analysis, st["analyze_total"] = timed(analyze, accounts, tx, True, "bench", cfg)
    bundle = get_bundle()
    if bundle is not None:
        feats, st["ml_feature_frame"] = timed(feature_frame, accounts, tx)
        _, st["ml_inference"] = timed(bundle.predict, feats)
    else:
        res["ml"] = "skipped: no trained model (run python -m scripts.train_model)"
    res["flagged_accounts"] = int((analysis.scored.risk_score > 0).sum())
    return res


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--sizes", default="500:5000,2000:20000,10000:100000", help="accounts:transactions pairs")
    p.add_argument("--json", type=Path, default=None)
    args = p.parse_args(argv)
    results = []
    for pair in args.sizes.split(","):
        a, t = (int(x) for x in pair.split(":"))
        r = bench(a, t)
        results.append(r)
        slowest = max(r["stages_seconds"].items(), key=lambda kv: kv[1])
        print(f"\n{a} accounts / {r['transactions']} transactions (slowest stage: {slowest[0]} {slowest[1]}s)")
        for k, v in r["stages_seconds"].items():
            print(f"  {k:30s} {v:8.3f}s")
    if args.json:
        args.json.write_text(json.dumps(results, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
