# Machine learning: account-level triage

Code: `backend/app/ml/`. Train with `cd backend && python -m scripts.train_model`. Tests: `backend/tests/test_ml.py`.
Latest evaluation (committed copy): [`docs/ml-evaluation/evaluation.md`](ml-evaluation/evaluation.md) with plots.

**Read this first.** Every number here comes from synthetic data produced by one generator. It shows that the pipeline works and how the models
compare on that data. It says nothing about how the models would perform on real bank data. A model score ranks accounts for human review.
It is not a probability of wrongdoing, and nothing in this project blocks accounts or accuses anyone.

## Tasks and targets

| Level | Unit | Target | Status |
|---|---|---|---|
| Account | one account | `is_mule` from the generator's label file | **Implemented** |
| Transaction | one transaction | `label_transactions.csv` | Not implemented. Rules and candidate paths give transaction-level evidence instead |
| Network | a connected group | scenario membership | Not implemented. `SUSPICIOUS_CLUSTER` is a heuristic, not a trained model |

## Features and leakage control

Features are the account features of `docs/graph-analytics.md` (22 columns, `app/ml/dataset.py:FEATURE_COLUMNS`). They are computed from transactions
and account attributes only. Labels live in separate files, are joined only to evaluate, and a test checks that no label or scenario column
can be a feature. Rule scores and flags are **not** features, so the Random Forest cannot simply copy the rule engine.
Because features are computed on the whole dataset's graph (PageRank, component size, counterparties), the setup is transductive within a dataset.

Undefined values (no incoming transactions, so no delay) are filled with -1 and the flow ratio is capped at 10.

## Splits

Labels are static per account, so there is no label time to split on and a temporal split does not apply. Instead three datasets are generated
with different seeds (train 101: 2,000 accounts; validation 202: 1,000; test 42: 500, identical to `data/synthetic/demo`). Accounts, amounts and scenario
placement differ, so no scenario is shared. This is a seed-held-out split inside one generator, which is easier than a real out-of-time holdout.
The test set has 25 mules, so single metrics are noisy: one account moves recall by 4 points.

## Models

| Model | Learns from labels | Output |
|---|---|---|
| Rule baseline | No | the 0-100 rule score |
| Isolation Forest | **No** (unsupervised) | anomaly score and percentile. A ranking of unusual behaviour, not a probability |
| Random Forest | Yes | probability-like score in [0, 1] under class weighting. Treat as a ranking score |

Class imbalance (5% positives): `class_weight="balanced_subsample"`, ranking metrics, and a fixed review budget. The Random Forest grid (trees, depth, leaf size)
is chosen on validation PR-AUC only. The test set is used once for the report. The decision threshold (0.39) is the F1-optimal value on validation data.

## Metrics, and why not accuracy

On the test set predicting "nobody is a mule" is 95% accurate. So the report uses precision, recall, F1, PR-AUC (random = prevalence, 0.05), ROC-AUC,
the confusion matrix, and precision@K / recall@K, which match how analysts work: a fixed number of accounts reviewed per day.

Test set, top 5% of accounts flagged (full tables in the evaluation report):

| Model | PR-AUC | ROC-AUC | Precision@10 | Precision = recall at 25 flagged |
|---|---|---|---|---|
| Rule baseline | 0.27 | 0.65 | 0.70 | 0.32 |
| Isolation Forest | 0.16 | 0.73 | 0.20 | 0.24 |
| Random Forest | 0.75 | 0.96 | 1.00 | 0.68 |

What the numbers do and do not mean:

- The Random Forest finds layering-chain nodes (5 of 5), which the rules cannot see, but misses "beneficiary" and "final collector" accounts that only receive money.
- `account_age_days` is the strongest feature. In this generator, mule accounts are opened more recently than ordinary ones, which real data may or may not show.
  Without it test PR-AUC falls from 0.75 to 0.60. Treat the headline number as partly a property of the generator.
- The rules were not trained on labels, and two of their defaults were adjusted after looking at synthetic results (see graph-analytics.md). A supervised
  model trained on labels should beat them on data that resembles its training data. That is expected, not a finding about the real world.
- Isolation Forest is unsupervised and ranks "unusual", which is not the same as "mule". It is weak here and is shown beside the other scores, not used for decisions.

## Explainability

`ModelBundle.explain` returns the top features for one account, ranked by `robust z-score x Random Forest importance`. This tells an analyst which
important features are unusual for the account compared with the training population. It is indicative, not an exact attribution such as SHAP,
and it does not say how the output would change. The API also returns the rule evidence (triggered rules, supporting transactions, related accounts), which is
the primary explanation. Network evidence comes from the graph module, not from the model.

## Serialization, versioning, reproducibility

`ModelBundle.save` writes `model.joblib` and `metadata.json` (version, feature list, configuration, training data description, selected parameters,
metrics, library versions, SHA-256 of the model file). The version is a hash of the configuration and feature list. `load` refuses a file whose checksum
does not match and a model trained with another feature set. Joblib files are pickles: load only models you trained, and keep `backend/models/` out of version control
(it is git-ignored). Seeds are fixed; a test verifies that training twice gives identical metrics.

Training (`app.ml.training`, `scripts/train_model.py`) is separate from inference (`app.ml.inference`), which only loads a saved bundle and scores
processed features. Set `MULE_MODEL_DIR` to use another directory. Without a model the API still works and reports `ml.available: false`.

## Comparison with published anti-money-laundering research

No literature search was done for this document and no paper is cited, to avoid citing anything unchecked. General observations only:
published work on transaction-graph methods commonly reports on public or simulated datasets (for example AMLSim-style simulators), with different
labels, prevalence, and splits, so its numbers cannot be compared with the figures above. Methods in that area include rule systems, tree ensembles on engineered
graph features (what is used here), and graph neural networks. This project does not implement graph neural networks. Results on real institutions depend on label quality,
which in practice is limited by how many cases investigators confirm.

## Limitations

- Synthetic data only; mule behaviour is whatever the generator implements, and the model learns those patterns, including generator artefacts.
- 25 test positives, one test dataset. No confidence intervals. Differences of a few points are not meaningful.
- No calibration. Scores must not be shown as probabilities.
- Feature distributions depend on dataset size and density (PageRank, component size). Applying the model to a dataset that looks different from training
  data (other amounts, currencies, time span) is unreliable. The anomaly percentile is relative to the scored dataset for that reason.
- No concept-drift handling, fairness analysis, or adversarial robustness analysis.
