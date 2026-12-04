from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
import re
import time
import uuid

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import structlog
from starlette.responses import Response

import app.db.models
from app.config import CORS_ORIGINS
from app.db.database import Base, engine, session_dependency
from app.db.models import AlertRow
from app.logging_config import configure_logging
from app.routes.analytics import router as analytics_router
from app.routes.auth import router as auth_router
from app.routes.devices import router as devices_router
from app.services.device_service import DeviceAlreadyExistsError, DeviceNotFoundError

logger = structlog.get_logger(__name__)
_REQUEST_ID_PATTERN = re.compile(r"[A-Za-z0-9_-]{1,64}\Z")


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    configure_logging()
    Base.metadata.create_all(bind=engine)
    for index in AlertRow.__table__.indexes:
        index.create(bind=engine, checkfirst=True)
    yield


app = FastAPI(
    title="Netpulse Device API",
    version="0.1.0",
    lifespan=lifespan,
    dependencies=[session_dependency],
)
app.include_router(devices_router, prefix="/devices", tags=["devices"])
app.include_router(analytics_router)
app.include_router(auth_router)
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PATCH", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
    expose_headers=["X-Request-ID"],
)


@app.middleware("http")
async def request_context_middleware(
    request: Request,
    call_next: Callable[[Request], Awaitable[Response]],
) -> Response:
    structlog.contextvars.clear_contextvars()
    request_id = request.headers.get("X-Request-ID", "")
    if not _REQUEST_ID_PATTERN.fullmatch(request_id):
        request_id = uuid.uuid4().hex

    structlog.contextvars.bind_contextvars(request_id=request_id)
    started_at = time.perf_counter()
    status_code = 500
    try:
        response = await call_next(request)
        status_code = response.status_code
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        return response
    except Exception as error:
        logger.exception("request_failed", error_type=type(error).__name__)
        raise
    finally:
        route = request.scope.get("route")
        path = getattr(route, "path", request.url.path)
        logger.info(
            "request_completed",
            method=request.method,
            path=path,
            status_code=status_code,
            duration_ms=(time.perf_counter() - started_at) * 1000,
        )
        structlog.contextvars.clear_contextvars()


@app.exception_handler(DeviceAlreadyExistsError)
async def device_already_exists_handler(
    request: Request, error: DeviceAlreadyExistsError
) -> JSONResponse:
    logger.warning(
        "domain_error",
        error_type=type(error).__name__,
        device_id=str(error.device_id),
    )
    return JSONResponse(status_code=409, content={"detail": str(error)})


@app.exception_handler(DeviceNotFoundError)
async def device_not_found_handler(
    request: Request, error: DeviceNotFoundError
) -> JSONResponse:
    logger.warning(
        "domain_error",
        error_type=type(error).__name__,
        device_id=str(error.device_id),
    )
    return JSONResponse(status_code=404, content={"detail": str(error)})


@app.exception_handler(RequestValidationError)
async def request_validation_handler(
    request: Request, error: RequestValidationError
) -> JSONResponse:
    safe_errors = [
        {key: value for key, value in item.items() if key not in {"input", "ctx"}}
        for item in error.errors()
    ]
    return JSONResponse(status_code=422, content={"detail": safe_errors})


@app.get("/health", tags=["health"])
def health_check() -> dict[str, str]:
    return {"status": "ok"}