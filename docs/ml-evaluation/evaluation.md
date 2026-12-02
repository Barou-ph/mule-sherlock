# Model evaluation (mule-rf-if-571fe869)

**All results are on synthetic data from one generator. They are not evidence of real-world detection accuracy.**

Train: 2000 accounts (100 mules, seed 101). Validation: 1000 (50, seed 202). Test: 500 (25, seed 42).

## Test set

| Model | PR-AUC | ROC-AUC | Precision | Recall | F1 | Precision@10/20/50 | Recall@50 |
|---|---|---|---|---|---|---|---|
| Rule baseline | 0.2716 | 0.6488 | 0.32 | 0.32 | 0.32 | 0.7 / 0.4 / 0.18 | 0.36 |
| Isolation Forest (unsupervised) | 0.1575 | 0.7295 | 0.24 | 0.24 | 0.24 | 0.2 / 0.2 / 0.2 | 0.4 |
| Random Forest (supervised) | 0.7498 | 0.956 | 0.68 | 0.68 | 0.68 | 1.0 / 0.75 / 0.42 | 0.84 |

Precision, recall and F1 are at a fixed review budget: the top 5% of accounts (25 accounts) flagged.

## Validation set

| Model | PR-AUC | ROC-AUC | Precision | Recall | F1 | Precision@10/20/50 | Recall@50 |
|---|---|---|---|---|---|---|---|
| Rule baseline | 0.2729 | 0.6491 | 0.32 | 0.32 | 0.32 | 0.7 / 0.6 / 0.32 | 0.32 |
| Isolation Forest (unsupervised) | 0.1097 | 0.6688 | 0.14 | 0.14 | 0.14 | 0.0 / 0.05 / 0.14 | 0.14 |
| Random Forest (supervised) | 0.6934 | 0.9201 | 0.64 | 0.64 | 0.64 | 1.0 / 0.95 / 0.64 | 0.64 |

Precision, recall and F1 are at a fixed review budget: the top 5% of accounts (50 accounts) flagged.

## Random Forest at the validation-tuned threshold (test set)

Threshold 0.3937: precision 0.7368, recall 0.56, F1 0.6364, TP 14, FP 5, FN 11, TN 470.

Why not accuracy: predicting "nobody is a mule" already gives accuracy 0.95 on the test set. A random ranking has PR-AUC about 0.05.

## Which mule roles were found (test set, top 5% budget)

| Role | Accounts | Random Forest flagged | Rule baseline flagged |
|---|---|---|---|
| aggregator | 3 | 3 | 1 |
| beneficiary | 2 | 0 | 0 |
| burst_account | 1 | 1 | 1 |
| chain_node | 5 | 5 | 0 |
| collector | 1 | 1 | 1 |
| distributor | 1 | 1 | 1 |
| exit | 1 | 1 | 0 |
| final_collector | 1 | 0 | 0 |
| pass_through_hub | 1 | 1 | 1 |
| recipient | 6 | 2 | 0 |
| ring_member | 3 | 2 | 3 |

## Feature importance (top 8)

| Feature | Impurity | Permutation PR-AUC drop (validation) |
|---|---|---|
| account_age_days | 0.1539 | 0.1576 |
| pagerank | 0.1314 | 0.0627 |
| in_amount | 0.0761 | 0.0508 |
| out_amount | 0.0731 | 0.0197 |
| avg_amount | 0.0703 | 0.0192 |
| max_amount | 0.0688 | -0.0035 |
| burstiness | 0.0646 | 0.0513 |
| flow_ratio | 0.0624 | 0.032 |

## Ablations (Random Forest PR-AUC)

| Removed features | Validation | Test |
|---|---|---|
| account_age_days | 0.6173 | 0.5998 |
| pagerank+in_scc_size | 0.6782 | 0.753 |

Selected Random Forest parameters (best validation PR-AUC of 18 settings): `{'max_depth': 16, 'min_samples_leaf': 3, 'n_estimators': 400}`.

Plots: `plots/precision_recall.png`, `plots/roc.png`, `plots/confusion_matrix.png`, `plots/feature_importance.png`.
