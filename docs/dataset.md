# Dataset provenance and interpretation

## Default AMLSim export

The runtime default is `data/amlsim_10k/`:

| File | Rows | Purpose |
|---|---:|---|
| `accounts.csv` | 12,043 | Account metadata |
| `transactions.csv` | 197,905 | Directed transfers (`orig_acct` → `bene_acct`) |
| `alert_accounts.csv` | 742 | Account-to-alert relationships |
| `alert_transactions.csv` | 671 | Transactions linked to alert records |
| `sar_accounts.csv` | 737 | SAR-labelled account records |

These are synthetic AMLSim records, not real bank activity or evidence of criminal conduct. Identity-like fields in the account export are intentionally excluded from API payloads and AI evidence.

## Label and scoring policy

- Source alert and SAR labels are retained as provenance metadata only.
- Source labels are excluded from risk scoring to avoid target leakage.
- A SAR/alert label is not proof that an account is a mule account or that its holder acted knowingly.
- The score is a heuristic based on transaction structure and activity, not a probability of guilt or validated real-world detection accuracy.

## Direction

The full export contains `orig_acct` and `bene_acct`, so transactions are directed from originator to beneficiary. The older sample schema (`ACCOUNT_ID` plus `COUNTER_PARTY_ACCOUNT_NUM`) only establishes a relationship, not sender/beneficiary direction. The API exposes `directed` so clients can render the graph appropriately.

## Other datasets

- Bundled synthetic demo: `data/synthetic/demo/`.
- Older sample fallback: `data/raw/sample/accounts.csv` and `data/raw/sample/tx.csv`.
- User-uploaded datasets: `data/uploads/`, validated and normalized by the dataset ingestion pipeline.

Synthetic demo labels are stored separately for evaluation and are never returned by the analysis APIs or used as scoring features.
