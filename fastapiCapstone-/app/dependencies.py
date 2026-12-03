from fastapi import Depends, Request

from app.repositories.contracts import DeviceRepository
from app.services.device_service import DeviceService


def get_device_repository(request: Request) -> DeviceRepository:
	return request.app.state.device_repository


def get_device_service(
	repository: DeviceRepository = Depends(get_device_repository),
) -> DeviceService:
	return DeviceService(repository)