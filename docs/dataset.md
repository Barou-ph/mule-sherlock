# Dataset provenance and interpretation

## Default AMLSim export

The runtime default is `data/amlsim_10k/`, containing five generated CSVs:

| File | Rows | Purpose |
|---|---:|---|
| `accounts.csv` | 12,043 | Account metadata |
| `transactions.csv` | 197,905 | Directed transactions (`orig_acct` → `bene_acct`) |
| `alert_accounts.csv` | 742 | Account-to-alert relationships |
| `alert_transactions.csv` | 671 | Transactions linked to alert records |
| `sar_accounts.csv` | 737 | SAR-labelled account records |

There are 100 distinct alert IDs and 3 alert typologies in the account alert export. The transactions in this export use one transaction type (`TRANSFER`) and span 720 timestamps.

These are synthetic AMLSim records, not real bank activity, real customers, or evidence of criminal conduct. The generated export contains identity-like columns (for example names, addresses, birth dates, SSN-shaped values); the backend normalizer intentionally does not expose those fields through API responses or send them to the AI provider.

## Label and scoring policy

- `alert_accounts`, `alert_transactions`, `sar_accounts`, and source `is_sar` fields are retained as provenance / investigation metadata.
- Source SAR and alert labels are deliberately excluded from the heuristic risk score to avoid target leakage.
- A SAR/alert label is not proof that an account is a mule account or that its holder acted knowingly.
- The risk score is a review-priority heuristic based on transaction structure and activity, not a probability of guilt or validated detection accuracy.

## Transaction direction

The full export contains `orig_acct` and `bene_acct`, so the API treats each transaction as directed from originator to beneficiary. This is different from the older sample schema:
- `orig_acct` + `bene_acct`: directed.
- `ACCOUNT_ID` + `COUNTER_PARTY_ACCOUNT_NUM`: relationship only; sender/beneficiary direction is not established.
- `cash_tx.csv` is not merged into the current graph.

## Older AMLSim sample compatibility

Place compatible files at:
- `data/raw/sample/accounts.csv`
- `data/raw/sample/tx.csv`

The loader also supports the small project-generated fallback:
- `data/synthetic/demo_accounts.csv`
- `data/synthetic/demo_transactions.csv`
