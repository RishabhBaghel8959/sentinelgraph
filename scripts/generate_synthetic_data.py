"""Generate a deterministic, entirely synthetic transaction dataset for demos/tests."""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd


def generate(rows: int, seed: int) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    account_count = max(30, rows // 8)
    senders = rng.integers(0, account_count, size=rows)
    receivers = (senders + rng.integers(1, account_count, size=rows)) % account_count
    amounts = rng.lognormal(mean=4.4, sigma=1.0, size=rows).round(2)
    timestamps = pd.date_range("2025-01-01", periods=rows, freq="15min", tz="UTC")
    suspicious = (amounts > np.quantile(amounts, 0.94)) | (
        (senders % 17 == 0) & (amounts > np.quantile(amounts, 0.78))
    )
    labels = suspicious.astype(int)
    return pd.DataFrame(
        {
            "transaction_id": [f"synthetic-{index:07d}" for index in range(rows)],
            "timestamp": timestamps.astype(str),
            "sender_id": [f"acct-{value:05d}" for value in senders],
            "receiver_id": [f"acct-{value:05d}" for value in receivers],
            "amount": amounts,
            "is_fraud": labels,
        }
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rows", type=int, default=1200)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--output", type=Path, default=Path("data/sample_transactions.csv"))
    args = parser.parse_args()
    if args.rows < 20:
        parser.error("--rows must be at least 20")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    generate(args.rows, args.seed).to_csv(args.output, index=False)
    print(f"Wrote {args.rows} synthetic transactions to {args.output}")


if __name__ == "__main__":
    main()
