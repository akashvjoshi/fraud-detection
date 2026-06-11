"""FastAPI application entrypoint"""
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse

from app import __version__
from app.core.config import settings
from app.core.logging import setup_logging

logger = setup_logging()
STATIC_DIR = Path(__file__).parent / "static"

app = FastAPI(
    title=settings.APP_NAME,
    version=__version__,
    debug=settings.DEBUG,
)


@app.get("/")
def frontend() -> FileResponse:
    """Serve frontend dashboard"""
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api")
def root() -> dict[str, str]:
    """Basic root API endpoint"""
    return {
        "message": settings.APP_NAME,
        "version": __version__,
        "status": "ok",
    }


@app.get("/health")
def health() -> dict[str, str]:
    """Basic health endpoint"""
    return {"status": "healthy"}


@app.on_event("startup")
def on_startup() -> None:
    """Application startup hook"""
    logger.info("Application startup complete")


@app.on_event("shutdown")
def on_shutdown() -> None:
    """Application shutdown hook"""
    logger.info("Application shutdown complete")

# Made with Bob
