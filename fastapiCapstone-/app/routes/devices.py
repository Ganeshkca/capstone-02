from fastapi import APIRouter, Depends, Query, status

from app.auth import require_admin
from app.dependencies import get_device_service
from app.models import (
	DeviceCreate,
	DeviceResponse,
	DeviceStatus,
	DeviceSummary,
	DeviceType,
	StatusUpdate,
)
from app.services.device_service import DeviceService
from app.services.probe import simulate_device_probe


router = APIRouter(prefix="/devices", tags=["devices"])


@router.post(
	"",
	response_model=DeviceResponse,
	status_code=status.HTTP_201_CREATED,
	responses={409: {"description": "A device with this ID already exists"}},
	dependencies=[Depends(require_admin)],
)
def register_device(
	device: DeviceCreate,
	service: DeviceService = Depends(get_device_service),
) -> DeviceResponse:
	return service.register(device)


@router.get("", response_model=list[DeviceResponse])
def list_devices(
	search: str | None = Query(
		default=None,
		description="Case-insensitive match across device ID, name, and IP address",
	),
	status_filter: DeviceStatus | None = Query(default=None, alias="status"),
	device_type: DeviceType | None = None,
	limit: int | None = Query(default=None, ge=0),
	offset: int = Query(default=0, ge=0),
	service: DeviceService = Depends(get_device_service),
) -> list[DeviceResponse]:
	return service.list(
		search=search,
		status=status_filter,
		device_type=device_type,
		limit=limit,
		offset=offset,
	)


@router.get("/summary", response_model=DeviceSummary)
def get_device_summary(
	service: DeviceService = Depends(get_device_service),
) -> DeviceSummary:
	return service.get_device_summary()


@router.get(
	"/{device_id}",
	response_model=DeviceResponse,
	responses={404: {"description": "Device not found"}},
)
def get_device(
	device_id: str,
	service: DeviceService = Depends(get_device_service),
) -> DeviceResponse:
	return service.get_device(device_id)


@router.get(
	"/{device_id}/probe",
	responses={404: {"description": "Device not found"}},
)
async def probe_device(
	device_id: str,
	service: DeviceService = Depends(get_device_service),
) -> dict[str, str | bool]:
	service.get_device(device_id)
	return await simulate_device_probe(device_id)


@router.patch(
	"/{device_id}/status",
	response_model=DeviceResponse,
	responses={404: {"description": "Device not found"}},
	dependencies=[Depends(require_admin)],
)
def update_device_status(
	device_id: str,
	status_update: StatusUpdate,
	service: DeviceService = Depends(get_device_service),
) -> DeviceResponse:
	return service.update_status(device_id, status_update)
