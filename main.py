"""
Main entry point for the Contacts REST API.

This file initializes the FastAPI app, configures middleware,
routes, and error handling.
"""

from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi_limiter import FastAPILimiter
from redis.asyncio import from_url as redis_from_url
from sqlalchemy.exc import SQLAlchemyError

from src.api.contacts import router as contacts_router
from src.api.auth import router as auth_router
from src.api.users import router as users_router

from src.conf.config import settings
from src.core.logger import setup_logging, get_logger

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Executes startup and shutdown tasks for the application.

    This context manager creates and properly closes connections
    to external services such as Redis, which is used for request limiting.

    Args:
        app (FastAPI): FastAPI application instance.

    Yields:
        None: hands control back to the app lifecycle.
    """
    redis = redis_from_url(settings.REDIS_URL, encoding="utf-8", decode_responses=True)
    await FastAPILimiter.init(redis)
    try:
        yield
    finally:
        await redis.close()
        await redis.connection_pool.disconnect()


setup_logging()

app = FastAPI(
    title="Contacts REST API",
    version="1.0.0",
    description="Service for storing and managing contacts (FastAPI + SQLAlchemy + PostgreSQL).",
    lifespan=lifespan,
)


@app.exception_handler(SQLAlchemyError)
async def database_exception_handler(request: Request, exc: SQLAlchemyError):
    """
    Catches exceptions raised by SQLAlchemy.

    The error is logged, and the client receives a generic 500 response
    without exposing sensitive database details.

    Args:
        request (Request): the incoming request that triggered the error.
        exc (SQLAlchemyError): the raised SQLAlchemy exception.

    Returns:
        JSONResponse: JSON response with an error message and HTTP 500.
    """
    logger.error(f"Database error on {request.method} {request.url}: {exc}")
    return JSONResponse(
        status_code=500, content={"detail": "Database operation failed"}
    )


app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


app.include_router(contacts_router, prefix="/api", tags=["contacts"])
app.include_router(auth_router, prefix="/api", tags=["auth"])
app.include_router(users_router, prefix="/api", tags=["users"])


@app.get("/")
def health_check():
    """
    Simple health check endpoint.

    Used to confirm that the API is running and responsive.

    Returns:
        dict: a dictionary with status set to "ok".
    """
    return {"status": "ok"}
