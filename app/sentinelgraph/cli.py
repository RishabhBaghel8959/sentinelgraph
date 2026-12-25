from pathlib import Path
from typing import Annotated

import pandas as pd
import typer

from sentinelgraph.data.schema import validate_transactions
from sentinelgraph.models.trainer import train_model

app = typer.Typer(help="SentinelGraph command-line interface")


@app.callback()
def main() -> None:
    """Manage SentinelGraph training and operations."""


@app.command()
def train(
    input: Annotated[Path, typer.Option("--input", exists=True, readable=True)],
    output: Annotated[Path, typer.Option("--output")] = Path("artifacts/model.joblib"),
) -> None:
    """Validate a transaction CSV, train a baseline model, and save its artifact."""
    frame = validate_transactions(pd.read_csv(input), require_label=True)
    result = train_model(frame, output)
    typer.echo(pd.Series(result["metrics"]).to_json(indent=2))
    typer.echo(f"Model artifact: {result['artifact_path']}")


if __name__ == "__main__":
    app()
