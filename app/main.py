from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
import re
import uuid

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
import structlog
from starlette.responses import Response

import app.db.models
from app.db.database import Base, engine, session_dependency
from app.logging_config import configure_logging
from app.routes.devices import router as devices_router
from app.services.device_service import DeviceAlreadyExistsError, DeviceNotFoundError

logger = structlog.get_logger(__name__)
_REQUEST_ID_PATTERN = re.compile(r"[A-Za-z0-9_-]{1,64}\Z")


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    configure_logging()
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="Netpulse Device API",
    version="0.1.0",
    lifespan=lifespan,
    dependencies=[session_dependency],
)
app.include_router(devices_router, prefix="/devices", tags=["devices"])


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
    status_code = 500
    try:
        response = await call_next(request)
        status_code = response.status_code
        response.headers["X-Request-ID"] = request_id
        return response
    finally:
        if status_code >= 500:
            logger.error("request_completed", status_code=status_code)
        elif status_code >= 400:
            logger.warning("request_completed", status_code=status_code)
        else:
            logger.info("request_completed", status_code=status_code)
        structlog.contextvars.clear_contextvars()


@app.exception_handler(DeviceAlreadyExistsError)
async def device_already_exists_handler(
    request: Request, error: DeviceAlreadyExistsError
) -> JSONResponse:
    return JSONResponse(status_code=409, content={"detail": str(error)})


@app.exception_handler(DeviceNotFoundError)
async def device_not_found_handler(
    request: Request, error: DeviceNotFoundError
) -> JSONResponse:
    return JSONResponse(status_code=404, content={"detail": str(error)})


@app.get("/health", tags=["health"])
def health_check() -> dict[str, str]:
    return {"status": "ok"}