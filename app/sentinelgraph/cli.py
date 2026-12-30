from pathlib import Path
from typing import Annotated

import pandas as pd
import typer
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from sentinelgraph.core.config import get_settings
from sentinelgraph.core.database import initialize_database
from sentinelgraph.core.security import get_jwt_secret, hash_password
from sentinelgraph.data.schema import validate_transactions
from sentinelgraph.models.trainer import train_model
from sentinelgraph.models.user import User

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


@app.command("create-admin")
def create_admin(
    email: Annotated[str, typer.Option("--email", prompt=True)],
    full_name: Annotated[str, typer.Option("--name", prompt=True)],
) -> None:
    """Create the first administrator using an interactive password prompt."""
    settings = get_settings()
    try:
        get_jwt_secret(settings)
    except ValueError as exc:
        raise typer.BadParameter(str(exc)) from exc

    normalized_email = email.strip().lower()
    normalized_name = " ".join(full_name.split())
    if not normalized_email or "@" not in normalized_email:
        raise typer.BadParameter("Enter a valid email address")
    if len(normalized_name) < 2:
        raise typer.BadParameter("The administrator name must contain at least two characters")

    password = typer.prompt("Administrator password", hide_input=True)
    confirmation = typer.prompt("Confirm password", hide_input=True)
    if password != confirmation:
        raise typer.BadParameter("Passwords do not match")
    if len(password) < 12:
        raise typer.BadParameter("Password must contain at least 12 characters")

    engine, session_factory = initialize_database(settings.database_url)
    try:
        with session_factory() as db:
            existing = db.scalar(select(User).where(User.email == normalized_email))
            if existing is not None:
                raise typer.BadParameter("An account with this email already exists")
            db.add(
                User(
                    email=normalized_email,
                    full_name=normalized_name,
                    password_hash=hash_password(password),
                    role="admin",
                    is_active=True,
                )
            )
            try:
                db.commit()
            except IntegrityError as exc:
                db.rollback()
                raise typer.BadParameter("An account with this email already exists") from exc
    finally:
        engine.dispose()

    typer.echo(f"Administrator account created: {normalized_email}")


if __name__ == "__main__":
    app()
