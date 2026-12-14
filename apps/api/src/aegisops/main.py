"""FastAPI application entrypoint for AegisOps."""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from aegisops import __version__
from aegisops.api.routes import router as api_v1_router
from aegisops.config import get_settings
from aegisops.observability.logging import configure_logging, correlation_id_var
from aegisops.persistence.database import get_session_factory, init_db
from aegisops.retrieval.hybrid_search import seed_default_knowledge
from aegisops.simulator.engine import seed_topology_and_scenarios


class HealthResponse(BaseModel):
    status: str
    service: str
    version: str
    environment: str
    demo_mode: bool
    production_execution_enabled: bool
    llm_provider: str
    embedding_provider: str
    timestamp: str


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    configure_logging(settings.log_level)
    init_db(settings.database_url)
    with get_session_factory(settings.database_url)() as db:
        seed_topology_and_scenarios(db)
        seed_default_knowledge(db)
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="OpsPilot API",
        version=__version__,
        description="Evidence-Driven AI SRE & Controlled Remediation Platform (Simulated Mode)",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def attach_correlation_id(request: Request, call_next) -> Response:  # type: ignore[no-untyped-def]
        corr_id = request.headers.get("X-Correlation-ID") or str(uuid.uuid4())
        token = correlation_id_var.set(corr_id)
        try:
            response: Response = await call_next(request)
            response.headers["X-Correlation-ID"] = corr_id
            return response
        finally:
            correlation_id_var.reset(token)

    @app.exception_handler(Exception)
    async def safe_unhandled_error(_request: Request, _exc: Exception) -> JSONResponse:
        return JSONResponse(
            status_code=500,
            content={
                "error": {
                    "code": "internal_error",
                    "message": "An internal error occurred.",
                    "correlation_id": correlation_id_var.get() or None,
                }
            },
        )

    @app.get("/api/v1/health", response_model=HealthResponse, tags=["health"])
    def health() -> HealthResponse:
        return HealthResponse(
            status="ok",
            service="opspilot-api",
            version=__version__,
            environment=settings.app_env,
            demo_mode=settings.demo_mode,
            production_execution_enabled=settings.production_execution_enabled,
            llm_provider=settings.llm_provider,
            embedding_provider=settings.embedding_provider,
            timestamp=datetime.now(UTC).isoformat(),
        )

    app.include_router(api_v1_router)
    return app


app = create_app()
