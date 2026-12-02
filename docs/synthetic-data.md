# Synthetic data generation guide

Generator: `backend/app/synthetic/generator.py`. CLI: `python -m scripts.generate_data` (run from `backend/`).

```bash
python -m scripts.generate_data --out ../data/synthetic/demo \
    --accounts 500 --transactions 5000 --suspicious-ratio 0.08 --seed 42
```

The committed demo dataset in `data/synthetic/demo/` was produced with exactly this command.

## Options

| Option | Default | Meaning |
|---|---|---|
| `--accounts` | 1000 | Number of accounts (minimum 50) |
| `--transactions` | 10000 | Total transactions, exactly. Background traffic fills what the scenarios do not use |
| `--suspicious-ratio` | 0.05 | Fraction of accounts that are mules (up to 0.5) |
| `--lookalike-ratio` | 0.02 | Fraction of benign hub accounts (merchants and employers) |
| `--scenario-weights` | built-in mix | For example `fan_in=2,circular=1`. Normalized internally |
| `--start`, `--days` | 2026-01-01, 90 | Time window (at least 14 days) |
| `--seed` | 42 | Random seed. Identical config and seed give byte-identical files |

`GeneratorConfig.ensure_scenario_coverage` (default on) makes every enabled scenario type appear at least once before the remaining mules are assigned by weight, when the mule budget allows.

If the scenarios need more transactions than `--transactions`, generation stops with an error that says what to change.

## Scenarios

Each scenario consumes a number of mule accounts, and every mule belongs to exactly one scenario instance.

| Type | Mule roles | Pattern |
|---|---|---|
| `fan_in` | collector, exit | 8 to 25 senders pay one collector within days, which forwards 75 to 97% onward |
| `fan_out` | distributor, recipients | One large inbound, then 5 to 9 recipients paid over hours to days |
| `pass_through` | hub, beneficiaries | Repeated inbound, each forwarded within minutes to hours at 85 to 98% |
| `circular` | ring members | Value cycles through 3 to 6 accounts for 2 to 4 laps with small losses |
| `burst` | burst account | 30 to 80 transactions with mixed counterparties inside 1 to 3 hours |
| `aggregation` | aggregators, final collector | 15 to 40 sources into 3 to 5 aggregators, consolidated to one account |
| `layering_chain` | chain nodes | Victim to a chain of 4 to 7 accounts to a cash-out account, with decay at each hop |

Benign look-alikes are labelled as non-mules: `benign_merchant` (20 to 60 customers paying one hub, a few supplier payments out) and `benign_payroll` (one employer paying 10 to 40 employees on a 14-day cycle).

## How trivial separability is avoided

* Account ids are a random permutation, transaction ids are assigned after a time sort with random tie-breaking, and tables are sorted by id, so neither order nor identifier reveals a label.
* Transaction type, channel and status come from one shared rule applied to all traffic, with amount and account type as the only inputs.
* Scenario amounts come from the same log-normal family as normal traffic, with overlapping ranges.
* Mules also take part in ordinary background traffic and mostly look like normal accounts by type, category and country. Their status and age skew modestly, not completely.
* Legitimate hubs produce fan-in and fan-out among non-mules, so a fan-in count alone does not identify a mule. On the committed demo dataset (measured on completed transactions), 92 accounts have at least 8 distinct payers and only 13 of them are mules; 32 accounts have at least 15 distinct payers, 6 of them mules.
* Tests assert that attributes do not perfectly separate classes, that ids do not cluster by label, and that non-mule accounts with many payers exist.

This does not make the data realistic. It makes it non-trivial. Detection results on it do not transfer to real banking data.

## Known limitations

* Direction and structure of real mule networks are far more varied than seven templates.
* No account-level behaviour drift, no multi-currency conversion, no geographic logic, and amounts are independent of account category.
* Dormant or closed mules still carry scenario transactions, because status is a snapshot at the end of the window.
* All scenarios start and finish inside the window, so no pattern is censored at the edges.
