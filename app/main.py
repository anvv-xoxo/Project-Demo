from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

import app.db.models
from app.db.database import Base, engine, session_dependency
from app.routes.devices import router as devices_router
from app.services.device_service import DeviceAlreadyExistsError, DeviceNotFoundError


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="Netpulse Device API",
    version="0.1.0",
    lifespan=lifespan,
    dependencies=[session_dependency],
)
app.include_router(devices_router, prefix="/devices", tags=["devices"])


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