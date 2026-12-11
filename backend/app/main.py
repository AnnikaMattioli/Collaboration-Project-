import logging
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from time import perf_counter
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy.exc import SQLAlchemyError
from starlette.exceptions import HTTPException

from app.config import get_settings
from app.db import check_database, get_engine

logger = logging.getLogger("news_api")


class HealthResponse(BaseModel):
    status: str
    database: str
    checked_at: datetime


def create_app() -> FastAPI:
    settings = get_settings()
    logging.basicConfig(
        level=settings.log_level,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        logger.info("API starting")
        yield
        get_engine().dispose()
        logger.info("API stopped")

    api = FastAPI(title="UK News Bias Checker", version="0.1.0", lifespan=lifespan)
    api.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=False,
        allow_methods=["GET"],
        allow_headers=["Accept", "Content-Type"],
        expose_headers=["X-Request-ID"],
    )

    def error(request: Request, status: int, code: str, message: str, details=None):
        return JSONResponse(
            status_code=status,
            content={
                "error": {
                    "code": code,
                    "message": message,
                    "details": details or [],
                    "request_id": request.state.request_id,
                }
            },
        )

    @api.middleware("http")
    async def log_request(request: Request, call_next):
        request.state.request_id = str(uuid4())
        started = perf_counter()
        try:
            response = await call_next(request)
        except Exception:  # noqa: BLE001 -- final HTTP error boundary
            # Do not log exception text, query parameters, credentials or article content.
            logger.error("Unhandled request error request_id=%s", request.state.request_id)
            response = error(request, 500, "internal_error", "An unexpected error occurred")
            origin = request.headers.get("origin")
            if origin in settings.cors_origins:
                response.headers["Access-Control-Allow-Origin"] = origin
                response.headers["Access-Control-Expose-Headers"] = "X-Request-ID"
                response.headers["Vary"] = "Origin"
        response.headers["X-Request-ID"] = request.state.request_id
        logger.info(
            "%s %s status=%s duration_ms=%.1f request_id=%s",
            request.method,
            request.url.path,
            response.status_code,
            (perf_counter() - started) * 1000,
            request.state.request_id,
        )
        return response

    @api.exception_handler(HTTPException)
    async def http_error(request: Request, exc: HTTPException):
        response = error(request, exc.status_code, f"http_{exc.status_code}", str(exc.detail))
        response.headers.update(exc.headers or {})
        return response

    @api.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError):
        details = [
            {"location": list(item["loc"]), "message": item["msg"], "type": item["type"]}
            for item in exc.errors()
        ]
        return error(request, 422, "validation_error", "Invalid request parameters", details)

    @api.get("/health", response_model=HealthResponse, responses={503: {"model": HealthResponse}})
    def health():
        checked_at = datetime.now(UTC)
        try:
            check_database()
        except SQLAlchemyError:
            logger.warning("Database health check failed")
            return JSONResponse(
                status_code=503,
                content={
                    "status": "degraded",
                    "database": "unavailable",
                    "checked_at": checked_at.isoformat(),
                },
            )
        return HealthResponse(status="ok", database="ok", checked_at=checked_at)

    return api


app = create_app()
