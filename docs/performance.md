# Performance evaluation

Measured with `cd backend && python -m scripts.benchmark` on a cloud container (CPU count not recorded, single process). Synthetic data, default configuration. Compare stages with each other, not with other machines. Timings in seconds.

| Stage | 500 acc / 4.9k tx | 2k / 19k | 10k / 97k | 50k / 486k |
|---|---|---|---|---|
| Read CSV | 0.007 | 0.024 | 0.11 | 0.62 |
| Validate and preprocess | 0.056 | 0.15 | 0.75 | 3.6 |
| Graph (MultiDiGraph) | 0.017 | 0.073 | 0.49 | 2.9 |
| Account features | 0.092 | 0.27 | 1.4 | 7.5 |
| Fan-in/out | 0.043 | 0.20 | 0.79 | 4.1 |
| Pass-through | 0.072 | 0.30 | 10.5 | 12.2 |
| Circular (search not truncated at any size) | 0.047 | 0.17 | 0.89 | 5.4 |
| Burst | 0.033 | 0.12 | 0.60 | 3.3 |
| All detectors with clusters | 0.20 | 0.83 | 13.2 | 25.3 |
| Full analysis (features, detectors, scoring) | 0.30 | 1.2 | 14.5 | 33.4 |
| ML feature frame | 0.088 | 0.26 | 1.5 | 7.3 |
| ML inference | 0.055 | 0.094 | 0.32 | 1.3 |

## Findings

- **Bottleneck found and fixed.** The first run showed `detect_burst` growing faster than linearly (42 s at 97k transactions) because it filtered the whole event table once per account. A single groupby pass brought it to 0.6 s. No other optimisation was done.
- **Remaining bottleneck: pass-through.** It dominates from 100k transactions. A profile shows per-group pandas overhead in a Python loop. Its time is not monotonic in size (10.5 s at 97k, 12.2 s at 486k), so it depends on how transactions concentrate on busy accounts, not only on size. Not optimised, because 33 s for 486k transactions is acceptable for an offline analysis and the demo size takes 0.3 s.
- Model inference is cheap (1.3 s for 50k accounts). Feature computation is the larger ML cost.
- The whole dataset and analysis are held in memory. Millions of rows are untested.

## API response times (demo size, in-process test client, median of 15 calls, warm)

| Endpoint | Median |
|---|---|
| `GET /dashboard/summary` | 6.8 ms |
| `GET /accounts` (25 rows) | 7.2 ms |
| `GET /accounts/{id}/risk` | 36 ms |
| `GET /accounts/{id}/network` | 16 ms |
| `GET /network/overview` | 28 ms |
| `GET /transactions` (50 rows) | 10 ms |
| `POST /reports` | 88 ms |
| `POST /analysis` (full run, stored) | 398 ms |

These exclude network latency and the first request after a dataset change, which also runs the analysis (about 0.3 s here).

## Frontend graph rendering

Network page, production build, headless Chromium, three loads each, time from navigation until the Cytoscape canvas exists: 0.4 to 1.7 s (first load slowest) for the `max_nodes` values 30, 60 and 150, with a 150-node page at about 1.2 s. Layout-settling time and large graphs (hundreds of nodes) were not measured. Treat as indicative.
