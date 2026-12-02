"""FastAPI application entry point."""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.core.config import get_settings
from app.api.routes import patients, analytics, imports

settings = get_settings()
logging.basicConfig(level=settings.log_level)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting Patient Digital Twin API...")
    yield
    logger.info("Shutting down Patient Digital Twin API...")


app = FastAPI(
    title="AI-Based Patient Digital Twin API",
    description=(
        "Academic ADBMS project — Patient Digital Twin system with AI assistant. "
        "⚠️ Not for clinical or diagnostic use."
    ),
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    openapi_url="/api/openapi.json",
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Global exception handler ─────────────────────────────────────────────────

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error(f"Unhandled exception: {exc}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error", "type": type(exc).__name__},
    )


# ── Health ───────────────────────────────────────────────────────────────────

@app.get("/api/health", tags=["Health"])
def health_check():
    return {
        "status": "ok",
        "version": "1.0.0",
        "environment": settings.app_env,
    }


# ── Routers ──────────────────────────────────────────────────────────────────

app.include_router(patients.router, prefix="/api")
app.include_router(analytics.router, prefix="/api")
app.include_router(imports.router, prefix="/api")
