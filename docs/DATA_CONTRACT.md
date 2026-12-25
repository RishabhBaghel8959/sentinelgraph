# Data contract

Training CSV columns:

| Column | Type | Required | Meaning |
|---|---|---:|---|
| transaction_id | string | yes | Unique transaction identifier |
| timestamp | ISO-8601 | yes | Event time, normalized to UTC |
| sender_id | string | yes | Source account/entity pseudonym |
| receiver_id | string | yes | Destination account/entity pseudonym |
| amount | numeric | yes | Non-negative transaction amount |
| is_fraud | integer 0/1 | training only | Ground-truth label |

The API scoring payload omits `is_fraud`. Identifiers should be pseudonymous and stable within the permitted retention window. Do not use personal identifiers in fixtures, logs, screenshots, or public examples. Invalid timestamps, labels, or amounts are rejected; missing labels are never inferred.
