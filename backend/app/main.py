from contextlib import asynccontextmanager
import logging
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.router import api_router
from app.core.config import settings
from app.core.logging import configure_logging
from app.database.init_db import init_db
from app.database.session import SessionLocal

configure_logging()
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings.storage_root  # ensure storage directories exist
    db = SessionLocal()
    try:
        init_db(db)
    finally:
        db.close()
    logger.info("%s backend started (env=%s)", settings.APP_NAME, settings.APP_ENV)
    yield


app = FastAPI(
    title=f"{settings.APP_NAME} API",
    description=(
        "Multimodal AI-Powered Thermal Inspection & Engineering Intelligence Platform. "
        "Note: Research and decision-support prototype; not certified fault diagnosis or medical software."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(Exception)
async def global_exception_handler(_request: Request, exc: Exception):
    logger.exception("Unhandled server exception: %s", exc)
    return JSONResponse(
        status_code=500,
        content={"detail": "An internal server error occurred. Check backend logs for details."},
    )


@app.get("/", tags=["Health"])
def root():
    return {
        "service": settings.APP_NAME,
        "status": "ok",
        "frontend_url": "http://localhost:5173",
        "docs_url": "/docs",
        "health_url": "/api/health",
    }


@app.get("/api/health", tags=["Health"])
def health_check():
    return {"status": "ok", "service": settings.APP_NAME, "version": "1.0.0"}


app.include_router(api_router, prefix="/api")
