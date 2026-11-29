# Dataset notes

The current uploaded repository ZIP did not contain AMLSim CSV files. The backend
therefore ships with a deterministic synthetic demo generator for local and hosted
smoke tests. It is explicitly labeled `mule_sherlock_synthetic_demo`.

For AMLSim sample format, put `accounts.csv` and `tx.csv` in `data/raw/sample/`.
The sample transaction columns `ACCOUNT_ID` and `COUNTER_PARTY_ACCOUNT_NUM` do
not themselves establish direction, so the loader treats these links as
undirected. For standard AMLSim generated output using `orig_acct` and
`bene_acct`, the loader treats transactions as directed.

AMLSim's `suspicious` / `isFraud` fields and alert typologies are source metadata;
they are not automatically mule-account ground truth. The synthetic mule-like
scenarios generated here are separate and must not be represented as validated
real-world detection labels.
