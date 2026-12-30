from pathlib import Path
from typing import Iterator

from fastapi import HTTPException, Request, status
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from sentinelgraph.models.user import Base, User


def initialize_database(database_url: str) -> tuple[object, sessionmaker[Session]]:
    """Create the configured SQL database and return its engine and session factory."""
    url = make_url(database_url)
    connect_args = {"check_same_thread": False} if url.get_backend_name() == "sqlite" else {}

    if url.get_backend_name() == "sqlite" and url.database not in (None, "", ":memory:"):
        database_path = Path(url.database).expanduser()
        database_path.parent.mkdir(parents=True, exist_ok=True)

    engine_options: dict = {"pool_pre_ping": True, "connect_args": connect_args}
    if url.get_backend_name() == "sqlite" and url.database == ":memory:":
        engine_options["poolclass"] = StaticPool

    engine = create_engine(database_url, **engine_options)
    Base.metadata.create_all(engine)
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
