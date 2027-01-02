from collections.abc import Iterator
from pathlib import Path

from fastapi import HTTPException, Request, status
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine, make_url
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from sentinelgraph.models import cases as case_models
from sentinelgraph.models import records as record_models
from sentinelgraph.models import user as user_models


def initialize_database(database_url: str) -> tuple[Engine, sessionmaker[Session]]:
    """Create the configured SQL database and return its engine and session factory."""
    url = make_url(database_url)
    connect_args = {"check_same_thread": False} if url.get_backend_name() == "sqlite" else {}

    database_path: Path | None = None
    if url.get_backend_name() == "sqlite" and url.database not in (None, "", ":memory:"):
        database_path = Path(url.database).expanduser()
        database_path.parent.mkdir(parents=True, exist_ok=True)

    engine_options: dict[str, object] = {"pool_pre_ping": True, "connect_args": connect_args}
    if url.get_backend_name() == "sqlite" and url.database == ":memory:":
        engine_options["poolclass"] = StaticPool

    engine = create_engine(database_url, **engine_options)
    # Importing record_models registers transaction, assessment, and audit tables
    # on the shared metadata before create_all runs.
    _ = (record_models, case_models)
    user_models.Base.metadata.create_all(engine)

    if database_path is not None and database_path.exists():
        try:
            database_path.chmod(0o600)
        except OSError:
            # Windows and managed filesystems may not support POSIX file modes.
            pass

    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    return engine, factory


def get_db(request: Request) -> Iterator[Session]:
    factory = getattr(request.app.state, "session_factory", None)
    if factory is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="User database is not initialized",
        )
    with factory() as session:
        yield session
