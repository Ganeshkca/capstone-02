import logging

from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.auth import get_current_user
from app.config import CORS_ORIGINS
from app.database import SessionLocal, initialize_database
from app.repositories.sqlite_device_repository import SQLiteDeviceRepository
from app.routes.analytics import router as analytics_router
from app.routes.alerts import router as alerts_router
from app.routes.auth import router as auth_router
from app.routes.devices import router as devices_router
from app.routes.health import router as health_router
from app.services.device_service import DeviceAlreadyExistsError, DeviceNotFoundError


initialize_database()
app = FastAPI(title="Device API")
app.state.device_repository = SQLiteDeviceRepository(SessionLocal)
logger = logging.getLogger(__name__)


@app.middleware("http")
async def unexpected_error_handler(request: Request, call_next):
	try:
		return await call_next(request)
	except Exception:
		logger.error("Unhandled request error")
		return JSONResponse(status_code=500, content={"detail": "Internal server error"})


app.add_middleware(
	CORSMiddleware,
	allow_origins=CORS_ORIGINS,
	allow_methods=["GET", "POST", "PATCH"],
	allow_headers=["Authorization", "Content-Type"],
)


@app.middleware("http")
async def security_headers(request: Request, call_next):
	response = await call_next(request)
	response.headers["X-Content-Type-Options"] = "nosniff"
	response.headers["X-Frame-Options"] = "DENY"
	response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
	return response


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, error: RequestValidationError) -> JSONResponse:
	if request.url.path == "/auth/login":
		return JSONResponse(status_code=422, content={"detail": "Invalid login request"})
	errors = [
		{"type": item["type"], "loc": item["loc"], "msg": item["msg"]}
		for item in error.errors()
	]
	return JSONResponse(status_code=422, content={"detail": errors})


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


app.include_router(auth_router)
app.include_router(devices_router, dependencies=[Depends(get_current_user)])
app.include_router(alerts_router, dependencies=[Depends(get_current_user)])
app.include_router(health_router)
app.include_router(analytics_router, dependencies=[Depends(get_current_user)])
