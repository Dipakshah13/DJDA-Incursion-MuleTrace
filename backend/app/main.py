"""FastAPI application entry point for MuleTrace India."""

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.database.connection import init_db
from app.routes.accounts import router as accounts_router
from app.routes.alerts import router as alerts_router
from app.routes.data import router as data_router
from app.routes.detection import router as detection_router
from app.routes.evidence import router as evidence_router
from app.routes.features import router as features_router
from app.routes.graph import router as graph_router
from app.routes.intelligence import router as intelligence_router
from app.routes.metrics import router as metrics_router
from app.routes.rescue import router as rescue_router
from app.routes.transactions import router as transactions_router


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Initialize database tables on application startup."""
    init_db()
    yield


def create_app() -> FastAPI:
    """Create and configure the FastAPI application instance."""
    application = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "Backend API for MuleTrace India — identifying potentially coordinated "
            "mule-account networks, tracing money movement, and surfacing investigation evidence."
        ),
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    application.include_router(data_router, prefix=settings.api_v1_prefix)
    application.include_router(accounts_router, prefix=settings.api_v1_prefix)
    application.include_router(transactions_router, prefix=settings.api_v1_prefix)
    application.include_router(alerts_router, prefix=settings.api_v1_prefix)
    application.include_router(detection_router, prefix=settings.api_v1_prefix)
    application.include_router(graph_router, prefix=settings.api_v1_prefix)
    application.include_router(evidence_router, prefix=settings.api_v1_prefix)
    application.include_router(metrics_router, prefix=settings.api_v1_prefix)
    application.include_router(intelligence_router, prefix=settings.api_v1_prefix)
    application.include_router(features_router, prefix=settings.api_v1_prefix)
    application.include_router(rescue_router, prefix=settings.api_v1_prefix)

    @application.get("/", tags=["System"])
    def read_root() -> dict[str, str]:
        """Return basic API metadata and documentation link."""
        return {
            "application": settings.app_name,
            "version": settings.app_version,
            "docs_url": "/docs",
            "health_url": "/health",
        }

    @application.get("/health", tags=["System"])
    def health_check() -> dict[str, str]:
        """Return service health status."""
        return {
            "status": "healthy",
            "application": settings.app_name,
        }

    return application


app = create_app()

