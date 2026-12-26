# Elliptic++ real-data benchmark

SentinelGraph includes a separate offline research benchmark for the public
[Elliptic++ dataset](https://github.com/git-disl/EllipticPlusPlus), a Bitcoin
transaction and wallet graph dataset released by researchers at Georgia Tech.

## Files

Place the three transaction-level CSVs in `data/elliptic/`:

- `txs_features.csv`
- `txs_classes.csv`
- `txs_edgelist.csv`

The loader validates transaction IDs across the feature and label files, checks
the graph edge schema, and reports edges whose endpoints are absent from the
feature table.

## Label mapping

| Dataset class | Meaning | SentinelGraph label |
|---|---|---|
| 1 | Illicit | `is_fraud = 1` |
| 2 | Licit | `is_fraud = 0` |
| 3 | Unknown | Excluded from supervised training and evaluation |

Unknown labels are not treated as licit.

## Train and evaluate

From the repository root, with the virtual environment activated:

```powershell
sentinelgraph train-elliptic --data-dir data/elliptic --output artifacts/elliptic_model.joblib
```

By default, time steps 1-34 are used for training and time steps 35-49 for
testing, following the time-based split described in the dataset authors'
classification notebook. The imputer is fitted on the training partition only.
The default decision threshold is 0.5 and can be changed with
`--threshold`; the training cutoff can be changed with
`--train-through-step`.

The output reports precision, recall, F1, ROC-AUC, average precision, confusion
matrix, class support, time-step ranges, feature count, unknown-label exclusions,
and graph-edge integrity.

## Important model boundary

This is an offline benchmark artifact. Its model expects the engineered
Elliptic++ transaction feature vector, not the existing SentinelGraph online
API's `transaction_id/timestamp/sender_id/receiver_id/amount` request. It is
saved separately as `elliptic_model.joblib` and must not replace
`artifacts/model.joblib` or be configured as `SENTINELGRAPH_MODEL_PATH`.

The first benchmark uses the numeric features supplied in `txs_features.csv`.
The separate `txs_edgelist.csv` is loaded and checked for endpoint integrity,
but is not directly converted into additional model features in this version.
Some supplied aggregate/augmented features are graph-derived. Their exact
point-in-time availability should be audited before making strong claims about
leakage-free real-time deployment. The chronological split prevents training on
later time-step rows, but does not independently prove that every precomputed
feature was available at prediction time.

## Dataset citation

If you use Elliptic++, cite:

Youssef Elmougy and Ling Liu. 2023. *Demystifying Fraudulent Transactions and
Illicit Nodes in the Bitcoin Network for Financial Forensics*. Proceedings of
the 29th ACM SIGKDD Conference on Knowledge Discovery and Data Mining (KDD '23).
https://doi.org/10.1145/3580305.3599803

Dataset repository: https://github.com/git-disl/EllipticPlusPlus
