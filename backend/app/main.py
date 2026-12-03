from contextlib import asynccontextmanager
import logging
import os

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from starlette.concurrency import run_in_threadpool
from app.core.config import APP_NAME, APP_VERSION, CORS_ORIGINS
from app.api.routes import router
from app.api.routes_analysis import router as analysis_router
from app.api.routes_investigations import router as investigations_router
from app.api.routes_risk import router as risk_router
from app.api.routes_reports import router as reports_router
from app.api.routes_stream import router as stream_router
from app.services.state import get_analysis


@asynccontextmanager
async def lifespan(app: FastAPI):
    if os.getenv("MULE_PRELOAD_DATASET") == "1":
        await run_in_threadpool(get_analysis)
    yield


app = FastAPI(
    lifespan=lifespan,
    title=APP_NAME,
    version=APP_VERSION,
    description="Evidence-oriented mule-like transaction investigation API and copilot.",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)
logger = logging.getLogger(__name__)


@app.exception_handler(Exception)
async def unhandled_error(request: Request, exc: Exception):
    """Log the details server-side and return a generic body, so internals never reach the client."""
    logger.exception("Unhandled error on %s %s", request.method, request.url.path)
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})


app.include_router(router)
app.include_router(analysis_router)
app.include_router(investigations_router)
app.include_router(risk_router)
app.include_router(reports_router)
app.include_router(stream_router)

@app.get("/")
def root():
    return {"name": APP_NAME, "version": APP_VERSION, "docs": "/docs", "api_prefix": "/api/v1"}
