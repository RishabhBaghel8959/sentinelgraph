from contextlib import asynccontextmanager

from fastapi import FastAPI, Response
from fastapi.middleware.cors import CORSMiddleware

from sentinelgraph import __version__
from sentinelgraph.api.auth import router as auth_router
from sentinelgraph.api.cases import router as cases_router
from sentinelgraph.api.routes import router
from sentinelgraph.core.config import Settings, get_settings
from sentinelgraph.core.database import initialize_database
from sentinelgraph.core.logging import configure_logging
from sentinelgraph.models.predictor import Predictor


def create_app(settings_override: Settings | None = None) -> FastAPI:
    settings = settings_override or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        configure_logging(settings.log_level)
        app.state.settings = settings
        engine, session_factory = initialize_database(settings.database_url)
        app.state.db_engine = engine
        app.state.session_factory = session_factory
        app.state.predictor = Predictor(
            settings.model_path,
            drift_threshold=settings.drift_threshold,
            drift_window_size=settings.drift_window_size,
            drift_min_samples=settings.drift_min_samples,
        )
        try:
            yield
        finally:
            engine.dispose()

    application = FastAPI(
        title="SentinelGraph API",
        description=(
            "Graph-informed transaction fraud risk scoring with JWT authentication and RBAC."
        ),
        version=__version__,
        lifespan=lifespan,
    )
    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PATCH"],
        allow_headers=["Content-Type", "Authorization"],
    )

    @application.get("/health/live", tags=["operations"])
    def liveness() -> dict:
        return {"status": "alive", "service": "sentinelgraph"}

    @application.get("/health/ready", tags=["operations"])
    def readiness(response: Response) -> dict:
        model_available = (
            getattr(application.state, "predictor", None) is not None
            and application.state.predictor.available
        )
        if not model_available:
            response.status_code = 503
        return {
            "status": "ready" if model_available else "not_ready",
            "model_available": model_available,
        }

    application.include_router(auth_router)
    application.include_router(router)
    application.include_router(cases_router)
    return application


app = create_app()
