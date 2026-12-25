# Model card — SentinelGraph baseline v0.1.0

## Summary
A tabular Random Forest baseline augmented with causal account-activity features. The system estimates a transaction-level fraud-risk score and emits a review signal. It is intended for experimentation and engineering demonstration.

## Intended use
- Learning and demonstrating graph-informed fraud-risk feature engineering.
- Comparing temporal validation, class-imbalance strategies, and explainability approaches.
- Human-in-the-loop triage experiments on appropriately authorized, privacy-protected data.

## Out-of-scope use
- Autonomous denial, account closure, or law-enforcement decisions.
- Deployment on real customer data without privacy, legal, security, and model-risk approvals.
- Treating a model score as proof of fraud or as a calibrated probability without calibration analysis.

## Data and labels
The training contract requires transaction identifiers, event timestamp, pseudonymous sender and receiver identifiers, amount, and a binary fraud label. The included generator creates synthetic labels from deterministic rules; it is useful for smoke-testing the pipeline only and does not represent real-world fraud prevalence or behavior.

## Model and validation
The baseline uses a scikit-learn pipeline with median imputation and a class-weighted Random Forest. A chronological holdout is used. Features are built causally: events at the same timestamp are treated as simultaneous, and only earlier timestamp groups contribute prior-activity counts. Metrics include precision, recall, F1, ROC-AUC where both classes are present, average precision, and a confusion matrix.

## Limitations
- The baseline is not calibrated and uses a placeholder 0.5 threshold.
- Synthetic results are not evidence of generalization.
- Account-activity state in the API is in-memory and process-local; it is not suitable for multi-worker production use.
- The artifact contains pseudonymous graph-state counts and must be protected as sensitive data.
- No fairness, drift, adversarial robustness, or real-world validation claim is made.

## Required before use
Use representative, lawfully obtained data; define label provenance; create strict temporal and entity-disjoint validation as appropriate; assess calibration, subgroup performance, drift, and operational costs; choose thresholds with domain experts; document human review and appeals; perform privacy/security/model governance reviews.
