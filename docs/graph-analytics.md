# Graph analytics and rule-based detection

Code: `backend/app/graph/` (`builder.py`, `features.py`, `patterns.py`, `scoring.py`, `config.py`, `paths.py`).
Tests: `backend/tests/graph/`.

The risk score produced here is a **review-priority signal**. It is not a probability of wrongdoing and not proof.
Nothing in this module blocks accounts or accuses anyone.

## Graph model

`build_transaction_graph` returns a `networkx.MultiDiGraph`. Nodes are accounts. Every transaction is its own edge, keyed by
transaction id, with `amount`, `timestamp`, `epoch`, `currency` and `status`, so repeated transfers between the same two accounts
are all kept. Structural algorithms (cycles, components, PageRank) use `build_aggregate_digraph`, which collapses parallel
transactions into one weighted edge (`count`, `amount`). Only transactions that passed validation with status `COMPLETED` enter the graph.

## Account features

Computed by `compute_account_features` from transactions and account attributes only. Ground-truth labels are never read, which makes the
frame safe to use for machine learning. In datasets without direction (the AMLSim sample), direction-dependent features are empty.

| Feature | Definition | Why it matters |
|---|---|---|
| `in_count` | Number of incoming transactions. | Mule accounts often receive many small payments. |
| `out_count` | Number of outgoing transactions. | Rapid cash-out shows as many outgoing transfers. |
| `transaction_count` | Incoming plus outgoing transactions. | Overall activity level. |
| `in_amount` | Total incoming amount. | Scale of value entering the account. |
| `out_amount` | Total outgoing amount. | Scale of value leaving the account. |
| `in_unique_counterparties` | Distinct accounts that paid this account. | Collection accounts have many distinct payers. **Caveat:** Legitimate merchants and landlords also have many payers. |
| `out_unique_counterparties` | Distinct accounts this account paid. | Distribution of funds to many recipients. **Caveat:** Payroll accounts also pay many recipients. |
| `counterparties` | Distinct accounts on either side. | Breadth of the account's network. |
| `in_degree` | Same as in_unique_counterparties (in-degree of the aggregated graph). | Structural hub score for inflow. |
| `out_degree` | Same as out_unique_counterparties (out-degree of the aggregated graph). | Structural hub score for outflow. |
| `weighted_degree` | Sum of the amounts on all edges touching the account. | Value-weighted version of degree; separates busy from large. |
| `flow_ratio` | Outgoing amount divided by incoming amount (empty when nothing came in). | Values near 1 mean value passes through instead of staying. **Caveat:** Normal accounts that spend what they earn can also be near 1. |
| `tx_per_day` | Transactions per day over the account's active span (at least one day). | Sustained versus short-lived activity. |
| `avg_amount` | Mean transaction amount. | Typical size of a transfer. |
| `max_amount` | Largest transaction amount. | One large inbound followed by distribution is a classic pattern. |
| `amount_cv` | Standard deviation of amounts divided by their mean. | Uniform amounts (low value) can indicate scripted activity. |
| `active_days` | Number of distinct UTC days with activity. | Spread of activity over time. |
| `activity_span_hours` | Hours between the first and last transaction. | Short spans with many transactions are suspicious. |
| `burstiness` | Goh-Barabasi burstiness (sigma - mu) / (sigma + mu) of gaps between transactions, from -1 (regular) to 1 (very bursty). | Bursts of activity separated by silence. **Caveat:** Needs at least three transactions; set to 0 otherwise. |
| `max_events_in_window` | Most transactions in any window of the configured length (default 60 minutes). | Concentrated activity. |
| `median_in_out_delay_hours` | Median time from the latest incoming transaction to each outgoing transaction. | Short delays mean funds are forwarded quickly. **Caveat:** Empty when the account has no incoming or no outgoing transactions. |
| `account_age_days` | Days between account opening and its last transaction. | Newly opened accounts with heavy activity are a common mule signal. **Caveat:** Empty when the opening date is unknown. |
| `pagerank` | Weighted PageRank on the aggregated account graph. | Accounts that receive from many well-connected accounts. **Caveat:** Skipped on very large graphs. |
| `in_scc_size` | Size of the strongly connected component the account belongs to (1 when none). | Value can only return to an account inside a component larger than 1. **Caveat:** Large components form around busy hubs. |

## Detectors

Each detector is a separate function with its own configuration block, returns `Finding` objects, and cites the transaction ids that
triggered it (capped at 200 per finding, with `evidence_truncated` and the full `transaction_count`).

| Rule | What it looks for | Main parameters |
|---|---|---|
| `FAN_IN` | At least `min_counterparties` distinct senders to one account inside a sliding window | `fan.window_hours`, `fan.min_counterparties` |
| `FAN_OUT` | The same for distinct recipients. Reports `funded_ratio`, the share of the window outflow covered by incoming value in the preceding `funding_lookback_hours` | `fan.*` |
| `MANY_COUNTERPARTIES` | Fan-in and fan-out pooled, used only when direction is unknown | `fan.*` |
| `RAPID_PASS_THROUGH` | Outgoing value matched first-in-first-out to earlier incoming value no older than `max_delay_hours`. Flags accounts where the forwarded share of all inflow is at least `min_forward_ratio` | `pass_through.*` |
| `CIRCULAR_FLOW` | Time-respecting simple cycles of `min_length` to `max_length` accounts, completed within `window_hours`. Each hop must be at or after the previous one | `circular.*` |
| `BURST_ACTIVITY` | At least `min_transactions` in `window_minutes` and at least `min_ratio_to_baseline` times the account's own average rate | `burst.*` |
| `SUSPICIOUS_CLUSTER` | Connected groups (ignoring direction) of at least `min_size` accounts directly linked and each flagged by another rule | `cluster.*` |
| Candidate paths | `find_candidate_paths` (see api-contract.md); an analyst tool, not a detector | per request |

Circular search starts from each account, visits only accounts that sort after it (so each cycle is found once, from its smallest id), never
revisits an account, and stops at `max_expansions_per_start` and `max_cycles`. When a budget is hit the run reports `truncated`.

## Scoring

`score_account` adds the points of every triggered rule, applies the adjustments below and caps the total at 100. Levels: HIGH at 60 or more,
MEDIUM at 30 or more, otherwise LOW. All numbers live in `ScoringConfig`.

| Rule or adjustment | Points |
|---|---|
| `FAN_IN` | 20 |
| `FAN_OUT` / `MANY_COUNTERPARTIES` | 25 |
| `RAPID_PASS_THROUGH` | 35 |
| `CIRCULAR_FLOW` | 30 |
| `BURST_ACTIVITY` | 20 |
| `SUSPICIOUS_CLUSTER` | 10 |
| Collect and forward (fan-in plus fan-out or pass-through) | +20 |
| Unfunded fan-out, or an outgoing-only unfunded burst (payroll-like) | multiplied by 0.4 |
| Pattern on an account opened under 90 days before its last transaction | +5 |
| Each source-data flag (AMLSim adapter) | +10 |

Each account gets a `category` that names the dominant typology (`circular_flow`, `pass_through`, `collection_distribution`, `collection`,
`distribution`, `many_counterparties`, `burst_activity`, `network_cluster`, `source_flag`, `no_pattern`). It describes a pattern, not an intent.
`explain()` renders a deterministic explanation from the triggered rules only.

## Configuration

Every threshold is configurable through `DetectionConfig.from_dict` (unknown keys and negative or non-numeric values are rejected). Defaults:

```json
{
  "fan": {
    "window_hours": 72.0,
    "min_counterparties": 8,
    "funding_lookback_hours": 72.0
  },
  "pass_through": {
    "max_delay_hours": 24.0,
    "min_forward_ratio": 0.5,
    "min_inflow": 500.0,
    "min_matched_pairs": 3
  },
  "circular": {
    "min_length": 3,
    "max_length": 6,
    "window_hours": 168.0,
    "min_amount": 0.0,
    "max_expansions_per_start": 20000,
    "max_cycles": 2000
  },
  "burst": {
    "window_minutes": 60.0,
    "min_transactions": 12,
    "min_ratio_to_baseline": 5.0,
    "funding_lookback_hours": 72.0
  },
  "cluster": {
    "min_size": 3,
    "max_reported_members": 50
  },
  "features": {
    "max_edges_for_centrality": 200000,
    "burst_window_minutes": 60.0
  },
  "scoring": {
    "weight_fan_in": 20.0,
    "weight_fan_out": 25.0,
    "weight_many_counterparties": 25.0,
    "weight_pass_through": 35.0,
    "weight_circular": 30.0,
    "weight_burst": 20.0,
    "weight_cluster": 10.0,
    "bonus_collect_and_forward": 20.0,
    "unfunded_fan_out_factor": 0.4,
    "unfunded_ratio_threshold": 0.2,
    "bonus_new_account": 5.0,
    "new_account_days": 90.0,
    "weight_source_flag": 10.0,
    "high_threshold": 60.0,
    "medium_threshold": 30.0
  }
}
```

The defaults are starting points chosen by judgement for the synthetic demo data. They are not validated for any real institution.
Two defaults were adjusted after inspecting results on that synthetic data, and this is stated here so the numbers are not mistaken for
independently validated settings: `pass_through.min_forward_ratio` was lowered from 0.7 to 0.5 after one synthetic pass-through hub scored 0.57, and the
outgoing-only burst discount was added after payroll-like accounts triggered both fan-out and burst. Any evaluation on the same synthetic data
is therefore optimistic. Measure detectors on data you did not tune on.

## Limitations

- Rules look for patterns that are common in mule activity but also occur in legitimate accounts. Merchants (many senders), payroll (many recipients, often at once) and landlords or marketplaces can match. Fan-in alone scores LOW on purpose; on the demo data merchant hubs still reach MEDIUM through fan-in plus cluster links.
- A single-hop chain (victim to mule to cash-out) has too few transactions for any detector here. On the demo data the five layering-chain accounts stay LOW. Candidate paths and the machine-learning stage address this only partly.
- Pass-through uses first-in-first-out matching. Money is fungible, so a match shows timing consistent with forwarding, not that the same funds moved.
- Cluster detection joins directly linked flagged accounts only. On the demo data it produces one large group that mixes benign and suspicious accounts, because hubs connect many accounts. Treat clusters as a starting point for exploration.
- Circular search is budget-bounded and can miss cycles in very dense graphs; the result says when that happened. Cycles through very busy accounts occur by chance (seven ordinary demo accounts are flagged).
- Time windows are anchored on transaction timestamps as recorded. Time zones, settlement delays and batching are not modelled.
- Datasets without direction cannot run the pass-through and circular detectors. The run lists them in `skipped` with a reason.
- Performance: detectors are plain Python and pandas. They are fast on the demo size (500 accounts, 4,863 transactions in about 0.5 s) but have not been measured at millions of rows; see the performance section of the project report once measured.
