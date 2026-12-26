import json
from pathlib import Path
from typing import Annotated

import pandas as pd
import typer

from sentinelgraph.data.schema import validate_transactions
from sentinelgraph.models.elliptic_trainer import train_elliptic_model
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


@app.command("train-elliptic")
def train_elliptic(
    data_dir: Annotated[
        Path,
        typer.Option("--data-dir", exists=True, file_okay=False, dir_okay=True, readable=True),
    ],
    output: Annotated[Path, typer.Option("--output")] = Path(
        "artifacts/elliptic_model.joblib"
    ),
    train_through_step: Annotated[
        int, typer.Option("--train-through-step", min=1, max=48)
    ] = 34,
    threshold: Annotated[float, typer.Option("--threshold", min=0.0, max=1.0)] = 0.5,
) -> None:
    """Train and evaluate the offline Elliptic++ benchmark using chronological time steps."""
    result = train_elliptic_model(
        data_dir,
        output,
        train_through_step=train_through_step,
        threshold=threshold,
    )
    typer.echo(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    app()
